#!/usr/bin/env python3
"""Canal cifrado de ponta a ponta da sessao recriada do Virtux Desk.

Codigo novo e original (metodo REA), a partir da ESPEC-RECRIACAO-02:
depois que o transporte foi escolhido (direto ou relay) e antes de
qualquer mensagem de sessao, os dois lados fazem o aperto de mao de
vd_cripto_sessao sobre esse transporte e, dai em diante, tudo viaja
lacrado. O rele, se houver, so ve pacotes opacos: nao tem a chave de
sessao e nao abre nada.

O que este modulo faz:
- conduz o aperto de mao pelos dois papeis (quem conecta e quem
  atende) trocando as mensagens do aperto como JSON enquadrado;
- quem conecta so segue se o vinculo assinado conferir com o aparelho
  pedido (o verificador vem de vd_cripto_sessao, normalmente amarrado
  a raiz embutida de vd_raiz_cliente); quem atende sem vinculo pra
  apresentar falha fechado;
- depois do aperto, enviar()/receber() lacram e abrem cada mensagem
  com a chave da sessao; pacote adulterado e recusado e o canal fecha;
- os nonces do lacre tem espaco proprio por direcao (quem conecta
  comeca em 1, quem atende em 2**31+1), pra os dois lados nunca
  reusarem o mesmo nonce com a mesma chave;
- receber() recusa pacote repetido ou fora de ordem (nonce que nao
  avanca), protecao contra repeticao dentro do canal;
- fechar() apaga a chave da sessao (via encerrar() do aperto) e o
  canal nao envia nem recebe mais nada.

O que este modulo NAO faz:
- nao escolhe transporte: quem chama entrega duas funcoes, uma que
  manda um quadro de bytes e outra que devolve o proximo quadro;
  canal_de_soquete() monta essas funcoes sobre um soquete com o
  enquadramento da fundacao;
- nao faz login nem decide permissao: a sessao (vd_servidor_sessao /
  vd_cliente_sessao) roda por cima deste canal quando o integrador
  ligar os transportes TCP nele, passo que fica registrado no README;
- nao guarda chave em arquivo nem em log: a chave vive so na memoria
  do aperto e a visao() so traz a impressao digital curta.

Somente biblioteca padrao.
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import threading

__all__ = ["ErroCanalCifrado", "CanalCifrado", "canal_de_soquete"]


def _carregar(nome, *caminhos):
    try:
        return __import__(nome)
    except ImportError:
        pass
    for caminho in caminhos:
        if caminho.is_file():
            spec = importlib.util.spec_from_file_location(nome, caminho)
            modulo = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(modulo)
            return modulo
    raise ImportError(nome)


_AQUI = pathlib.Path(__file__).resolve().parent
_cripto = _carregar("vd_cripto_sessao", _AQUI / "vd_cripto_sessao.py")
_enq = _carregar("vd_enquadramento", _AQUI / ".." / "fundacao" /
                 "vd_enquadramento.py", _AQUI / "vd_enquadramento.py")

ApertoDeMao = _cripto.ApertoDeMao
enquadrar = _enq.enquadrar
LeitorQuadros = _enq.LeitorQuadros

_BASE_NONCE_ATENDENTE = 1 << 31


class ErroCanalCifrado(ValueError):
    pass


class CanalCifrado:
    """Um canal lacrado sobre um transporte de quadros de bytes.

    enviar_quadro(bytes) manda um quadro; receber_quadro() devolve o
    proximo quadro (bytes) ou None se o transporte acabou.
    aperto: um ApertoDeMao ja configurado (verificador de quem
    conecta, assinador_vinculo de quem atende).
    """

    def __init__(self, aperto, enviar_quadro, receber_quadro):
        if aperto is None:
            raise ErroCanalCifrado("o canal pede um aperto de mao")
        if not callable(enviar_quadro) or not callable(receber_quadro):
            raise ErroCanalCifrado("transporte de quadros invalido")
        self._aperto = aperto
        self._enviar_quadro = enviar_quadro
        self._receber_quadro = receber_quadro
        self._estabelecido = False
        self._fechado = False
        self._ultimo_nonce_recebido = 0

    # ---------- aperto de mao ----------

    def conectar(self, id_esperado):
        """Papel de quem conecta: inicio, resposta conferida, confirmacao."""
        self._exigir_aberto()
        if not id_esperado:
            raise ErroCanalCifrado("o canal pede o id esperado do aparelho")
        try:
            self._mandar_json(self._aperto.iniciar(id_esperado))
            resposta = self._receber_json()
            confirmacao = self._aperto.receber_resposta(resposta, id_esperado)
            self._mandar_json(confirmacao)
        except ErroCanalCifrado:
            self._avisar_erro()
            self.fechar()
            raise
        except ValueError as exc:
            self._avisar_erro()
            self.fechar()
            raise ErroCanalCifrado(str(exc)) from exc
        self._estabelecido = True
        return self

    def aceitar(self):
        """Papel de quem atende: inicio, resposta com vinculo, confirmacao."""
        self._exigir_aberto()
        try:
            inicio = self._receber_json()
            resposta = self._aperto.receber_inicio(inicio)
            self._mandar_json(resposta)
            confirmacao = self._receber_json()
            self._aperto.receber_confirmacao(confirmacao)
        except ErroCanalCifrado:
            self._avisar_erro()
            self.fechar()
            raise
        except ValueError as exc:
            self._avisar_erro()
            self.fechar()
            raise ErroCanalCifrado(str(exc)) from exc
        # Espaco de nonces proprio de quem atende, antes do primeiro lacre.
        self._aperto._contador_lacre = _BASE_NONCE_ATENDENTE
        self._estabelecido = True
        return self

    # ---------- mensagens lacradas ----------

    def enviar(self, dados):
        self._exigir_estabelecido()
        if not isinstance(dados, (bytes, bytearray)):
            raise ErroCanalCifrado("o canal lacra bytes, nao texto")
        self._enviar_quadro(self._aperto.lacrar(bytes(dados)))

    def receber(self):
        """Devolve os bytes da proxima mensagem, ou None se o canal acabou."""
        self._exigir_estabelecido()
        pacote = self._receber_quadro()
        if pacote is None:
            self.fechar()
            return None
        if len(pacote) < 8:
            self.fechar()
            raise ErroCanalCifrado("pacote lacrado curto demais")
        nonce = int.from_bytes(pacote[:8], "big")
        if nonce <= self._ultimo_nonce_recebido:
            self.fechar()
            raise ErroCanalCifrado("pacote repetido ou fora de ordem")
        try:
            dados = self._aperto.abrir(pacote)
        except ValueError as exc:
            self.fechar()
            raise ErroCanalCifrado(str(exc)) from exc
        self._ultimo_nonce_recebido = nonce
        return dados

    # ---------- estado ----------

    def fechar(self):
        if self._fechado:
            return
        self._fechado = True
        self._estabelecido = False
        try:
            self._aperto.encerrar()
        except Exception:
            pass

    def visao(self):
        visao = self._aperto.visao()
        visao["canal"] = "estabelecido" if self._estabelecido else (
            "fechado" if self._fechado else "aguardando_aperto")
        return visao

    def impressao_digital(self):
        return self._aperto.impressao_digital()

    # ---------- internos ----------

    def _mandar_json(self, mensagem):
        corpo = json.dumps(mensagem, ensure_ascii=False,
                           separators=(",", ":")).encode("utf-8")
        self._enviar_quadro(corpo)

    def _receber_json(self):
        pacote = self._receber_quadro()
        if pacote is None:
            raise ErroCanalCifrado("o transporte acabou no meio do aperto")
        try:
            mensagem = json.loads(pacote.decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            raise ErroCanalCifrado("mensagem do aperto invalida") from exc
        if not isinstance(mensagem, dict):
            raise ErroCanalCifrado("mensagem do aperto invalida")
        if mensagem.get("tipo") == "aperto_erro":
            raise ErroCanalCifrado("o outro lado recusou o aperto de mao")
        return mensagem

    def _avisar_erro(self):
        """Avisa o outro lado da recusa, pra ninguem ficar esperando."""
        try:
            self._mandar_json({"tipo": "aperto_erro"})
        except Exception:
            pass

    def _exigir_aberto(self):
        if self._fechado:
            raise ErroCanalCifrado("canal fechado")

    def _exigir_estabelecido(self):
        self._exigir_aberto()
        if not self._estabelecido:
            raise ErroCanalCifrado("aperto de mao ainda nao terminou")


def canal_de_soquete(soquete, aperto, *, teto_pacote=4 * 1024 * 1024):
    """Monta um CanalCifrado sobre um soquete ja conectado.

    Os quadros viajam com o enquadramento da fundacao; a leitura junta
    pedacos partidos e devolve um quadro por vez, na ordem.
    """
    leitor = LeitorQuadros()
    fila = []
    trava_envio = threading.Lock()

    def enviar_quadro(corpo):
        if len(corpo) > teto_pacote:
            raise ErroCanalCifrado("pacote acima do teto do canal")
        with trava_envio:
            soquete.sendall(enquadrar(corpo))

    def receber_quadro():
        while not fila:
            pedaco = soquete.recv(65536)
            if not pedaco:
                return None
            fila.extend(leitor.receber(pedaco))
        pacote = fila.pop(0)
        if len(pacote) > teto_pacote:
            raise ErroCanalCifrado("pacote acima do teto do canal")
        return pacote

    return CanalCifrado(aperto, enviar_quadro, receber_quadro)
