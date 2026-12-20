#!/usr/bin/env python3
"""Transporte TCP real do cliente de sessao do Virtux Desk (recriacao).

Codigo novo e original (metodo REA), a partir da ESPEC-RECRIACAO-01
SS3.1 e da ESPEC-RECRIACAO-02 SS5.2: no aparelho controlador, quem
conduz a sessao e um laco de entrada e saida (o io_loop) em volta do
fluxo enquadrado; este modulo e essa volta. Ele liga o nucleo
vd_cliente_sessao (que nao sabe nada de rede) a um soquete TCP de
verdade, e e a contraparte de vd_servidor_sessao_tcp.

O que este modulo faz:
- conecta no endereco/porta do aparelho controlado com prazo de
  conexao, ja envia o iniciar() do nucleo e segue o login sozinho:
  desafio que chega vira login, login_ok ativa, sem a interface
  precisar empurrar mensagem por mensagem;
- cada mensagem viaja enquadrada por vd_enquadramento e o corpo e um
  JSON UTF-8 com o campo "tipo" que o nucleo entende; as saidas de
  tratar() voltam pelo mesmo soquete, na ordem, com trava de envio
  pra chamadas de varios fios nao se atropelarem;
- os pedidos da sessao ativa (assinar, cancelar, trocar de monitor,
  test_delay, entrada, clipboard e arquivo) sao delegados ao nucleo
  e o que ele liberar sai na hora; o que a permissao efetiva barra
  nem chega ao fio, como o nucleo ja decidia;
- mensagem que nao e JSON, nao e objeto, nao tem "tipo" ou estoura o
  teto do pacote encerra a sessao no nucleo com motivo de transporte
  e fecha o soquete: falha fechada, sem tentar reaproveitar um fluxo
  dessincronizado;
- espera que passa do prazo do nucleo (expirada()) fecha a conexao
  com o motivo prazo_esgotado, sem ficar pendurada pra sempre;
- quando o par some (fim do fluxo, erro de rede), a sessao e
  encerrada no nucleo com o motivo conexao_caiu;
- encerrar() manda o encerramento do nucleo antes de fechar;
  fechar() fecha o soquete e, se a sessao ainda estava aberta, marca
  o fim no nucleo com transporte_fechado. Os dois sao idempotentes.

O que este modulo NAO faz:
- nao cifra o canal: a cifragem de ponta a ponta continua sendo a
  frente do transporte (vd_cripto_sessao), ligada numa rodada futura;
- nao descobre o aparelho nem atravessa NAT: quem chama passa o
  endereco ja resolvido (direto, relay pareado ou LAN); a descoberta
  e o encontro sao das frentes de transporte e encontro;
- nao decodifica video nem desenha nada: o quadro conferido pelo
  nucleo segue pro retorno ao_receber_quadro da config do nucleo;
- nao reconecta sozinho: uma queda encerra a sessao no nucleo, e
  reconectar com retomada e pendencia registrada no README.

Uso:
    cliente = ClienteSessao(ConfigCliente(senha="..."))
    tcp = ClienteSessaoTcp(cliente, endereco="192.0.2.10", porta=21118)
    tcp.conectar()          # login acontece pelo fio de leitura
    ...                     # esperar tcp.cliente.estado == "ativa"
    tcp.assinar("video")
    tcp.encerrar()

Somente biblioteca padrao.
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import socket
import threading

__all__ = ["ErroClienteTcp", "ClienteSessaoTcp", "TETO_PACOTE_PADRAO"]


def _carregar(nome, *caminhos):
    """Importa pelo nome; se falhar, carrega do caminho ao lado."""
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
_enq = _carregar("vd_enquadramento", _AQUI / ".." / "fundacao" /
                 "vd_enquadramento.py", _AQUI / "vd_enquadramento.py")
_cli = _carregar("vd_cliente_sessao", _AQUI / "vd_cliente_sessao.py")

enquadrar = _enq.enquadrar
LeitorQuadros = _enq.LeitorQuadros
ErroQuadro = _enq.ErroQuadro
ClienteSessao = _cli.ClienteSessao

TETO_PACOTE_PADRAO = 4 * 1024 * 1024


class ErroClienteTcp(ValueError):
    pass


class ClienteSessaoTcp:
    """Liga o ClienteSessao (nucleo) a um TCP enquadrado de verdade."""

    def __init__(self, cliente=None, *, endereco, porta, config=None,
                 teto_pacote=TETO_PACOTE_PADRAO, prazo_conexao=10.0):
        if cliente is not None and config is not None:
            raise ErroClienteTcp("passe o cliente ou a config, nao os dois")
        if not endereco:
            raise ErroClienteTcp("endereco do aparelho e obrigatorio")
        if not (1 <= int(porta) <= 65535):
            raise ErroClienteTcp("porta fora da faixa")
        if int(teto_pacote) <= 0:
            raise ErroClienteTcp("teto do pacote deve ser positivo")
        if float(prazo_conexao) <= 0:
            raise ErroClienteTcp("prazo de conexao deve ser positivo")
        self.cliente = cliente or ClienteSessao(config)
        self.endereco = endereco
        self.porta = int(porta)
        self.teto_pacote = int(teto_pacote)
        self.prazo_conexao = float(prazo_conexao)
        self.erros = []          # motivos de transporte, em ordem
        self._soquete = None
        self._fio_leitura = None
        self._parar = threading.Event()
        self._trava_envio = threading.Lock()
        self._fechado = False

    # ---------- ciclo de vida ----------

    @property
    def conectado(self):
        return self._soquete is not None and not self._fechado

    def conectar(self):
        if self._soquete is not None:
            return self
        s = socket.create_connection((self.endereco, self.porta),
                                     timeout=self.prazo_conexao)
        s.settimeout(0.5)
        self._soquete = s
        self._fechado = False
        self._parar.clear()
        self._fio_leitura = threading.Thread(target=self._ler,
                                             daemon=True)
        self._fio_leitura.start()
        try:
            self._enviar_msgs(self.cliente.iniciar())
        except OSError:
            self._marcar_fim("conexao_caiu")
            self._fechar_soquete()
            raise
        return self

    def __enter__(self):
        return self.conectar()

    def __exit__(self, *exc):
        self.fechar()

    def encerrar(self):
        """Manda o encerramento do nucleo e depois fecha o soquete."""
        if self._fechado:
            return
        try:
            self._enviar_msgs(self.cliente.encerrar())
        except OSError:
            pass
        self.fechar()

    def fechar(self):
        if self._fechado:
            return
        self._fechado = True
        self._parar.set()
        if self.cliente.estado != "encerrada":
            self._marcar_fim("transporte_fechado")
        self._fechar_soquete()

    def _fechar_soquete(self):
        s, self._soquete = self._soquete, None
        if s is not None:
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                s.close()
            except OSError:
                pass

    def _marcar_fim(self, motivo):
        if self.cliente.estado != "encerrada":
            self.cliente.tratar({"tipo": "encerrada", "motivo": motivo})

    def _registrar_erro(self, motivo):
        self.erros.append(motivo)
        self._marcar_fim(motivo)

    # ---------- envio ----------

    def _enviar_msgs(self, msgs):
        s = self._soquete
        if s is None:
            raise OSError("transporte nao conectado")
        for msg in msgs or []:
            dados = enquadrar(json.dumps(
                msg, ensure_ascii=False,
                separators=(",", ":")).encode("utf-8"))
            with self._trava_envio:
                s.sendall(dados)

    def _delegar(self, metodo, *args):
        """Chama o nucleo e envia na hora o que ele liberar."""
        msgs = getattr(self.cliente, metodo)(*args)
        if msgs:
            try:
                self._enviar_msgs(msgs)
            except OSError:
                self._registrar_erro("conexao_caiu")
                self._fechado = True
                self._parar.set()
                self._fechar_soquete()
        return msgs

    def assinar(self, servico):
        return self._delegar("assinar", servico)

    def cancelar_assinatura(self, servico):
        return self._delegar("cancelar_assinatura", servico)

    def trocar_monitor(self, indice):
        return self._delegar("trocar_monitor", indice)

    def test_delay(self):
        return self._delegar("test_delay")

    def enviar_entrada(self, evento):
        return self._delegar("enviar_entrada", evento)

    def enviar_clipboard(self, conteudo):
        return self._delegar("enviar_clipboard", conteudo)

    def enviar_arquivo(self, acao):
        return self._delegar("enviar_arquivo", acao)

    # ---------- leitura ----------

    def _ler(self):
        leitor = LeitorQuadros()
        s = self._soquete
        try:
            while not self._parar.is_set():
                try:
                    pedaco = s.recv(65536)
                except socket.timeout:
                    if self.cliente.expirada():
                        self._registrar_erro("prazo_esgotado")
                        break
                    if self.cliente.estado == "encerrada":
                        break
                    continue
                except OSError:
                    break
                if not pedaco:
                    break
                try:
                    pacotes = leitor.receber(pedaco)
                except ErroQuadro:
                    self._registrar_erro("quadro_invalido")
                    break
                seguir = True
                for pacote in pacotes:
                    if len(pacote) > self.teto_pacote:
                        self._registrar_erro("pacote_muito_grande")
                        seguir = False
                        break
                    try:
                        msg = json.loads(pacote.decode("utf-8"))
                    except (ValueError, UnicodeDecodeError):
                        msg = None
                    if not isinstance(msg, dict) or "tipo" not in msg:
                        self._registrar_erro("mensagem_invalida")
                        seguir = False
                        break
                    try:
                        self._enviar_msgs(self.cliente.tratar(msg))
                    except OSError:
                        seguir = False
                        break
                    if self.cliente.estado == "encerrada":
                        seguir = False
                        break
                if not seguir:
                    break
        finally:
            if not self._fechado:
                self._fechado = True
                self._parar.set()
                if self.cliente.estado != "encerrada":
                    self._marcar_fim("conexao_caiu")
                self._fechar_soquete()
