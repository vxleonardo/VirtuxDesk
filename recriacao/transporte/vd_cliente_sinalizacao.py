"""Cliente TCP da sinalizacao com a troca de chaves da secao 6.3.

Codigo novo e original (metodo REA). E o par do ServidorEncontro no
nivel dos bytes: envelope binario (vd_codificacao) enquadrado
(vd_enquadramento), com a troca de chaves de vd_cripto_sinalizacao
por cima quando o chamador entrega a chave publica do servidor.

Comportamento:
- COM a chave publica do servidor: este cliente EXIGE a troca. Le o
  primeiro quadro esperando a oferta assinada; confere a assinatura
  antes de qualquer campo (secao 6.3 item 2); responde o KeyExchange
  e dai em diante tudo e secretbox. Oferta ausente, ilegivel ou com
  assinatura invalida = ErroSinalizacao (falha fechada: com chave
  configurada, nao degrada em silencio — a degradacao da secao 6.3
  item 6 e a chamada SEM a chave).
- SEM a chave: sinalizacao em claro (degradacao prevista no item 6).
  Mesmo assim, a oferta de um servidor com troca e consumida e
  ignorada na leitura, pra conversa em claro continuar possivel.
- receber() nunca devolve KeyExchange/KxParams: mensagem da troca
  intercalada enquanto se espera outra resposta e consumida aqui
  dentro (item 5), e quadro ignoravel (<= 1 byte) idem.

A maquina de estados do encontro (vd_encontro.ClienteEncontro) fala
dicts internos; quem cola os dois traduz dict<->envelope como o
servidor faz nas tabelas dele. Este canal trabalha no nivel do
envelope: enviar(nome, valores) / receber() -> (nome, valores).
"""

from __future__ import annotations

import importlib.util
import pathlib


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


def _carregar_enquadramento_transporte():
    """Carrega o vd_enquadramento DESTA pasta sob nome proprio.

    Existe um segundo vd_enquadramento na fundacao, com o mesmo
    formato de fio mas outra API (enquadrar/LeitorQuadros); quem
    carrega pelo nome pelado recebe o que o sys.modules tiver
    amarrado primeiro. Aqui a API usada e a desta pasta
    (codificar/Decodificador), entao o modulo entra por caminho e
    nome distintos, sem disputar o nome comum.
    """
    caminho = _AQUI / "vd_enquadramento.py"
    spec = importlib.util.spec_from_file_location(
        "vd_enquadramento_transporte", caminho)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


_enq = _carregar_enquadramento_transporte()
_cod = _carregar("vd_codificacao", _AQUI / "vd_codificacao.py")
_kx = _carregar("vd_cripto_sinalizacao",
                _AQUI / "vd_cripto_sinalizacao.py")

ErroSinalizacao = _kx.ErroSinalizacao


class CanalSinalizacao:
    """Uma conexao TCP de sinalizacao, com ou sem a troca da §6.3."""

    def __init__(self, sock, chave_publica_servidor=None, kx_versao=1):
        self._sock = sock
        self._chave_servidor = chave_publica_servidor
        self._kx_versao = int(kx_versao)
        self._decodificador = _enq.Decodificador()
        self._fila = []
        self._fluxo = None
        self._estado_resposta = None
        self.cifrado = False

    # ---------- abertura ----------

    def conectar(self):
        """Faz a troca da §6.3 quando ha chave configurada."""
        if self._chave_servidor is None:
            return self
        pacote = self._receber_pacote()
        if pacote is None:
            raise ErroSinalizacao(
                "o servidor fechou antes da oferta da §6.3")
        nome, valores = _cod.decodificar_envelope(pacote)
        if nome != "KeyExchange":
            raise ErroSinalizacao(
                "com a chave configurada, a primeira mensagem tinha "
                "que ser a oferta (KeyExchange)")
        efemera, versao = _kx.abrir_oferta(
            {"tipo": nome, **valores}, self._chave_servidor)
        self._estado_resposta, resposta = _kx.responder_oferta(
            efemera, versao, kx_versao_suportada=self._kx_versao)
        self._enviar_pacote(_cod.codificar_envelope(
            "KeyExchange", {"keys": resposta["keys"],
                            "version": resposta["version"]}))
        self._fluxo = self._estado_resposta.fluxo
        self.cifrado = True
        return self

    # ---------- mensagens ----------

    def enviar(self, nome, valores):
        pacote = _cod.codificar_envelope(nome, valores)
        if self._fluxo is not None:
            pacote = self._fluxo.lacrar(pacote)
        self._enviar_pacote(pacote)

    def receber(self):
        """Proxima (nome, valores) util; None quando a conexao acaba.

        KeyExchange/KxParams intercalados sao consumidos aqui dentro
        (§6.3 item 5); pacote que nao abre derruba o canal.
        """
        while True:
            pacote = self._receber_pacote()
            if pacote is None:
                return None
            if self._fluxo is not None:
                pacote = self._fluxo.abrir(pacote)
                if pacote is None:
                    continue
            nome, valores = _cod.decodificar_envelope(pacote)
            if nome in ("KeyExchange", "KxParams"):
                continue
            return nome, valores

    def fechar(self):
        if self._fluxo is not None:
            self._fluxo.encerrar()
            self._fluxo = None
        if self._estado_resposta is not None:
            self._estado_resposta.encerrar()
            self._estado_resposta = None
        try:
            self._sock.close()
        except OSError:
            pass

    # ---------- quadros ----------

    def _enviar_pacote(self, pacote):
        self._sock.sendall(_enq.codificar(pacote))

    def _receber_pacote(self):
        while not self._fila:
            pedaco = self._sock.recv(65536)
            if not pedaco:
                return None
            self._fila.extend(self._decodificador.alimentar(pedaco))
        return self._fila.pop(0)
