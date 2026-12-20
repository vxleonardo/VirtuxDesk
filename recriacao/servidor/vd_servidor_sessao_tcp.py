#!/usr/bin/env python3
"""Transporte TCP real do servidor de sessao do Virtux Desk (recriacao).

Codigo novo e original (metodo REA), a partir da ESPEC-RECRIACAO-01
SS3.2 e da ESPEC-RECRIACAO-02 SS5.2: no aparelho controlado, cada
conexao que chega e uma tarefa propria em volta de um fluxo
enquadrado; este modulo e essa volta. Ele liga o nucleo
vd_servidor_sessao (que nao sabe nada de rede) a soquetes TCP de
verdade.

O que este modulo faz:
- escuta num endereco/porta e aceita conexoes, uma fio por conexao;
- cada mensagem viaja enquadrada por vd_enquadramento e o corpo e um
  JSON UTF-8 com o campo "tipo" que o nucleo entende;
- a saida da sessao (as respostas de tratar() e os quadros que
  publicar_quadro() emite) sai pela mesma conexao, na ordem em que o
  nucleo emitiu, por uma fio de envio que drena a fila da sessao;
- mensagem que nao e JSON, nao e objeto ou estoura o teto do pacote
  recebe um erro simples e a conexao fecha: falha fechada, sem
  derrubar as outras sessoes;
- quando o par some (fim do fluxo, erro de rede), a sessao e
  encerrada no nucleo com o motivo conexao_caiu, pra nao sobrar
  sessao fantasma na lista do gerenciador de conexoes;
- a cada estouro do prazo do soquete, o laco chama
  sessao.verificar_prazos(): e dai que sai a sonda test_delay
  periodica do host e o encerramento por silencio de 30 s (A1),
  nos caminhos em claro e cifrado;
- servidor cheio (max_sessoes do nucleo) recusa a conexao nova com
  um erro simples antes de fechar, sem tocar nas sessoes abertas;
- fechar() encerra todas as sessoes pelo nucleo, fecha as conexoes
  e para de escutar.

Cifragem opcional (ciclo de 20/12/2026 06:42): quem chama pode passar
fabrica_aperto=, um callable(endereco) que devolve um ApertoDeMao novo
de vd_cripto_sessao (com o assinador do vinculo deste aparelho) pra
cada conexao; ai o aceite faz o aperto pelo vd_canal_cifrado ANTES de
qualquer mensagem de sessao, e dai em diante tudo viaja lacrado — o
login e os quadros nunca aparecem em claro no fio. Aperto que falha
encerra aquela conexao com o motivo aperto_falhou, sem tocar nas
outras. Sem fabrica_aperto=, o comportamento e o de antes, em claro.

O que este modulo NAO faz:
- nao captura tela nem codifica video: quem chama publicar_quadro()
  no ServidorSessao e o integrador, e os quadros saem por aqui;
- nao decide nada de login, codec ou permissao: isso e do nucleo.

Uso:
    servidor = ServidorSessao(ConfigSessao(senha_hash=hash_senha("...")))
    tcp = ServidorSessaoTcp(servidor, endereco="0.0.0.0", porta=21118)
    tcp.iniciar()
    ...
    tcp.fechar()

Somente biblioteca padrao.
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import socket
import threading

__all__ = ["ErroSessaoTcp", "ServidorSessaoTcp", "TETO_PACOTE_PADRAO"]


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
_ses = _carregar("vd_servidor_sessao", _AQUI / "vd_servidor_sessao.py")
_canal = _carregar("vd_canal_cifrado", _AQUI / ".." / "transporte" /
                   "vd_canal_cifrado.py")

enquadrar = _enq.enquadrar
LeitorQuadros = _enq.LeitorQuadros
ErroQuadro = _enq.ErroQuadro
ServidorSessao = _ses.ServidorSessao
CanalCifrado = _canal.CanalCifrado
ErroCanalCifrado = _canal.ErroCanalCifrado

TETO_PACOTE_PADRAO = 4 * 1024 * 1024
_INTERVALO_ENVIO_S = 0.02


class ErroSessaoTcp(ValueError):
    pass


class _QuadrosTcp:
    """Transporte de quadros pro CanalCifrado sobre o soquete aceito.

    enviar() enquadra e manda; receber() junta pedacos partidos com o
    LeitorQuadros e devolve um quadro por vez, ou None quando o
    servidor esta parando ou o par some.
    """

    def __init__(self, soquete, teto_pacote, deve_parar):
        self._soquete = soquete
        self._teto = int(teto_pacote)
        self._deve_parar = deve_parar
        self._leitor = LeitorQuadros()
        self._fila = []
        self._trava = threading.Lock()

    def enviar(self, corpo):
        if len(corpo) > self._teto:
            raise ErroCanalCifrado("pacote acima do teto do canal")
        with self._trava:
            self._soquete.sendall(enquadrar(bytes(corpo)))

    def receber(self):
        while not self._fila:
            if self._deve_parar():
                return None
            try:
                pedaco = self._soquete.recv(65536)
            except socket.timeout:
                continue
            except OSError:
                return None
            if not pedaco:
                return None
            self._fila.extend(self._leitor.receber(pedaco))
        pacote = self._fila.pop(0)
        if len(pacote) > self._teto:
            raise ErroCanalCifrado("pacote acima do teto do canal")
        return pacote


class ServidorSessaoTcp:
    """Sobe o ServidorSessao (nucleo) em TCP enquadrado."""

    def __init__(self, servidor=None, *, endereco="127.0.0.1", porta=0,
                 config=None, teto_pacote=TETO_PACOTE_PADRAO,
                 backlog=16, fabrica_aperto=None):
        if servidor is not None and config is not None:
            raise ErroSessaoTcp("passe o servidor ou a config, nao os dois")
        if not endereco:
            raise ErroSessaoTcp("endereco de escuta e obrigatorio")
        if not (0 <= int(porta) <= 65535):
            raise ErroSessaoTcp("porta fora da faixa")
        if int(teto_pacote) <= 0:
            raise ErroSessaoTcp("teto do pacote deve ser positivo")
        if fabrica_aperto is not None and not callable(fabrica_aperto):
            raise ErroSessaoTcp("fabrica_aperto deve ser chamavel")
        self.fabrica_aperto = fabrica_aperto
        self.servidor = servidor or ServidorSessao(config)
        self.endereco = endereco
        self.porta = int(porta)
        self.teto_pacote = int(teto_pacote)
        self.backlog = int(backlog)
        self.porta_real = None
        self.erros = []          # (endereco, motivo) das conexoes recusadas
        self._escutando = None
        self._fio_aceite = None
        self._parar = threading.Event()
        self._conexoes = set()
        self._trava = threading.Lock()

    # ---------- ciclo de vida ----------

    def iniciar(self):
        if self._escutando is not None:
            return self
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((self.endereco, self.porta))
        s.listen(self.backlog)
        s.settimeout(0.5)
        self._escutando = s
        self.porta_real = s.getsockname()[1]
        self._parar.clear()
        self._fio_aceite = threading.Thread(target=self._aceitar,
                                             daemon=True)
        self._fio_aceite.start()
        return self

    def fechar(self):
        self._parar.set()
        if self._escutando is not None:
            try:
                self._escutando.close()
            except OSError:
                pass
            self._escutando = None
        self.servidor.encerrar_todas("servidor_parando")
        with self._trava:
            conexoes = list(self._conexoes)
        for cli in conexoes:
            try:
                cli.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                cli.close()
            except OSError:
                pass

    def __enter__(self):
        return self.iniciar()

    def __exit__(self, *exc):
        self.fechar()

    # ---------- aceite e atendimento ----------

    def _aceitar(self):
        while not self._parar.is_set():
            try:
                cli, endereco = self._escutando.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            threading.Thread(target=self._atender, args=(cli, endereco),
                             daemon=True).start()

    def _enviar(self, cli, trava, msg):
        dados = enquadrar(json.dumps(
            msg, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        with trava:
            cli.sendall(dados)

    def _registrar_erro(self, endereco, motivo):
        with self._trava:
            self.erros.append((endereco, motivo))

    def _atender(self, cli, endereco):
        cli.settimeout(0.5)
        with self._trava:
            self._conexoes.add(cli)
        trava_envio = threading.Lock()
        sessao = self.servidor.nova_sessao(endereco=endereco)
        if sessao is None:
            try:
                self._enviar(cli, trava_envio,
                             {"tipo": "erro", "motivo": "servidor_cheio"})
            except OSError:
                pass
            self._registrar_erro(endereco, "servidor_cheio")
            self._soltar(cli)
            return
        def _encerrar_sessao():
            if sessao.estado == "encerrada":
                return
            if sessao.estado == "aguardando_login":
                sessao._encerrar("conexao_caiu")
            else:
                sessao.tratar({"tipo": "encerrar"})
                if sessao.estado != "encerrada":
                    sessao._encerrar("conexao_caiu")

        canal = None
        if self.fabrica_aperto is not None:
            try:
                aperto = self.fabrica_aperto(endereco)
            except Exception:
                aperto = None
            if aperto is not None:
                quadros = _QuadrosTcp(
                    cli, self.teto_pacote,
                    lambda: self._parar.is_set()
                    or sessao.verificar_prazos())
                canal = CanalCifrado(aperto, quadros.enviar,
                                     quadros.receber)
                try:
                    canal.aceitar()
                except (ErroCanalCifrado, ValueError, OSError):
                    canal = None
            if canal is None:
                self._registrar_erro(endereco, "aperto_falhou")
                _encerrar_sessao()
                self._soltar(cli)
                return
        parar_envio = threading.Event()

        def _empurrar():
            while not parar_envio.is_set():
                for msg in sessao.drenar_saida():
                    try:
                        if canal is not None:
                            corpo = json.dumps(
                                msg, ensure_ascii=False,
                                separators=(",", ":")).encode("utf-8")
                            with trava_envio:
                                canal.enviar(corpo)
                        else:
                            self._enviar(cli, trava_envio, msg)
                    except (OSError, ErroCanalCifrado, ValueError):
                        return
                parar_envio.wait(_INTERVALO_ENVIO_S)

        fio_envio = threading.Thread(target=_empurrar, daemon=True)
        fio_envio.start()
        if canal is not None:
            try:
                while not self._parar.is_set():
                    try:
                        dados = canal.receber()
                    except ErroCanalCifrado:
                        self._registrar_erro(endereco, "canal_invalido")
                        break
                    if dados is None:
                        break
                    if len(dados) > self.teto_pacote:
                        self._registrar_erro(endereco,
                                             "pacote_muito_grande")
                        break
                    try:
                        msg = json.loads(dados.decode("utf-8"))
                    except (ValueError, UnicodeDecodeError):
                        msg = None
                    if not isinstance(msg, dict) or "tipo" not in msg:
                        self._registrar_erro(endereco,
                                             "mensagem_invalida")
                        break
                    sessao.tratar(msg)
                    if sessao.estado == "encerrada":
                        parar_envio.wait(0.1)
                        break
            finally:
                parar_envio.set()
                _encerrar_sessao()
                canal.fechar()
                self._soltar(cli)
            return
        leitor = LeitorQuadros()
        try:
            while not self._parar.is_set():
                try:
                    pedaco = cli.recv(65536)
                except socket.timeout:
                    # Sonda periódica do host e silêncio de 30 s
                    # (A1) são vigiados aqui, a cada meio segundo.
                    if sessao.verificar_prazos():
                        parar_envio.wait(0.1)
                        break
                    if sessao.estado == "encerrada":
                        break
                    continue
                except OSError:
                    break
                if not pedaco:
                    break
                try:
                    pacotes = leitor.receber(pedaco)
                except ErroQuadro:
                    self._falhar(cli, trava_envio, endereco,
                                 "quadro_invalido")
                    break
                seguir = True
                for pacote in pacotes:
                    if len(pacote) > self.teto_pacote:
                        self._falhar(cli, trava_envio, endereco,
                                     "pacote_muito_grande")
                        seguir = False
                        break
                    try:
                        msg = json.loads(pacote.decode("utf-8"))
                    except (ValueError, UnicodeDecodeError):
                        msg = None
                    if not isinstance(msg, dict) or "tipo" not in msg:
                        self._falhar(cli, trava_envio, endereco,
                                     "mensagem_invalida")
                        seguir = False
                        break
                    sessao.tratar(msg)
                if not seguir or sessao.estado == "encerrada":
                    # Da tempo da fio de envio entregar a resposta final.
                    parar_envio.wait(0.1)
                    break
        finally:
            parar_envio.set()
            if sessao.estado != "encerrada":
                if sessao.estado == "aguardando_login":
                    sessao._encerrar("conexao_caiu")
                else:
                    sessao.tratar({"tipo": "encerrar"})
                    if sessao.estado != "encerrada":
                        sessao._encerrar("conexao_caiu")
            self._soltar(cli)

    def _falhar(self, cli, trava, endereco, motivo):
        try:
            self._enviar(cli, trava, {"tipo": "erro", "motivo": motivo})
        except OSError:
            pass
        self._registrar_erro(endereco, motivo)

    def _soltar(self, cli):
        with self._trava:
            self._conexoes.discard(cli)
        try:
            cli.close()
        except OSError:
            pass
