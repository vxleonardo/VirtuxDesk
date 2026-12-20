"""Transporte TCP real do Virtux Desk (recriacao).

Codigo novo e original (metodo REA), a partir da ESPEC-RECRIACAO-02:
o canal de sinalizacao com o servidor de encontro e um soquete TCP
onde cada mensagem viaja enquadrada por vd_enquadramento.

O que este modulo faz:
- conecta com prazo, le em fio separado e entrega cada pacote completo
  ao destino (cliente.receber, depois de decodificar a mensagem);
- enviar() e seguro entre fios e falha fechado sem conexao;
- vigia de atividade: se nada chega dentro de 1,5x o intervalo de
  keep-alive (§3.3), chama o retorno de queda (o cliente expoe
  sinalizacao_caiu()); o keep-alive pode ser ajustado em runtime com
  ajustar_keep_alive() (valor aprendido do RegisterPkResponse);
- reconexao automatica opcional com espera crescente (1s ate 30s),
  avisando quando volta; fechar() para tudo e nao reconecta.

A codificacao mensagem<->bytes e injetavel: por padrao usa JSON UTF-8
so pra testes locais simples; em producao entra vd_codificacao.
Somente biblioteca padrao.
"""
from __future__ import annotations
import json, socket, threading, time
from vd_enquadramento import codificar, Decodificador

__all__ = ["ErroTransporte", "TransporteTcp", "ServidorEcoTcp"]


class ErroTransporte(OSError):
    pass


def _cod_padrao(msg):
    return json.dumps(msg, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def _dec_padrao(dados):
    return json.loads(dados.decode("utf-8"))


class TransporteTcp:
    def __init__(self, endereco, porta, destino=None, *, codificar_msg=None,
                 decodificar_msg=None, prazo_conexao=10.0, keep_alive_s=30.0,
                 reconectar=True, espera_max_s=30.0, ao_cair=None, ao_voltar=None,
                 relogio=time.monotonic):
        if not endereco or not (1 <= int(porta) <= 65535):
            raise ErroTransporte("endereco e porta validos sao obrigatorios")
        if keep_alive_s <= 0:
            raise ErroTransporte("keep-alive deve ser positivo")
        self.endereco, self.porta = endereco, int(porta)
        self.destino = destino
        self._cod = codificar_msg or _cod_padrao
        self._dec = decodificar_msg or _dec_padrao
        self.prazo_conexao, self.keep_alive_s = float(prazo_conexao), float(keep_alive_s)
        self.reconectar, self.espera_max_s = bool(reconectar), float(espera_max_s)
        self.ao_cair, self.ao_voltar, self._relogio = ao_cair, ao_voltar, relogio
        self._sock = None; self._fio = None; self._vigia = None
        self._trava = threading.Lock(); self._parar = threading.Event()
        self._ultima_atividade = relogio(); self.tentativas_reconexao = 0

    @property
    def conectado(self):
        return self._sock is not None and not self._parar.is_set()

    def conectar(self):
        if self.conectado:
            return
        self._parar.clear()
        self._abrir()
        self._fio = threading.Thread(target=self._ler, daemon=True); self._fio.start()
        self._vigia = threading.Thread(target=self._vigiar, daemon=True); self._vigia.start()

    def _abrir(self):
        s = socket.create_connection((self.endereco, self.porta), timeout=self.prazo_conexao)
        s.settimeout(0.5)
        with self._trava:
            self._sock = s
        self._ultima_atividade = self._relogio()

    def enviar(self, mensagem) -> None:
        dados = codificar(self._cod(mensagem))
        with self._trava:
            if self._sock is None:
                raise ErroTransporte("sem conexao")
            try:
                self._sock.sendall(dados)
            except OSError as e:
                raise ErroTransporte(f"falha ao enviar: {e}") from e

    def _ler(self):
        dec = Decodificador()
        while not self._parar.is_set():
            try:
                pedaco = self._sock.recv(65536)
            except socket.timeout:
                continue
            except OSError:
                pedaco = b""
            if not pedaco:
                self._caiu(); return
            self._ultima_atividade = self._relogio()
            for pacote in dec.alimentar(pedaco):
                msg = self._dec(pacote)
                if self.destino is not None:
                    self.destino.receber(msg)

    def ajustar_keep_alive(self, segundos):
        """Ajuste aprendido do RegisterPkResponse (ESPEC-02 §3.2/§3.3)."""
        segundos = float(segundos)
        if segundos <= 0:
            raise ErroTransporte("keep-alive deve ser positivo")
        self.keep_alive_s = segundos
        self._ultima_atividade = self._relogio()

    def _vigiar(self):
        # Vigia de 1,5x o keep-alive (§3.3): so derruba depois de uma
        # vez e meia o intervalo sem mensagem nenhuma.
        while not self._parar.wait(0.5):
            if self._relogio() - self._ultima_atividade > 1.5 * self.keep_alive_s:
                self._caiu(); return

    def _caiu(self):
        with self._trava:
            s, self._sock = self._sock, None
        if s is not None:
            try: s.close()
            except OSError: pass
        if self._parar.is_set():
            return
        if self.ao_cair is not None:
            self.ao_cair()
        elif self.destino is not None and hasattr(self.destino, "sinalizacao_caiu"):
            self.destino.sinalizacao_caiu()
        if self.reconectar and not self._parar.is_set():
            espera = 1.0
            while not self._parar.is_set():
                self.tentativas_reconexao += 1
                if self._parar.wait(espera):
                    return
                try:
                    self._abrir(); break
                except OSError:
                    espera = min(self.espera_max_s, espera * 2)
            else:
                return
            self.tentativas_reconexao = 0
            self._fio = threading.Thread(target=self._ler, daemon=True); self._fio.start()
            self._vigia = threading.Thread(target=self._vigiar, daemon=True); self._vigia.start()
            if self.ao_voltar is not None:
                self.ao_voltar()

    def fechar(self):
        self._parar.set()
        with self._trava:
            s, self._sock = self._sock, None
        if s is not None:
            try: s.close()
            except OSError: pass


class ServidorEcoTcp:
    """Servidor local simples pra teste: devolve cada pacote recebido."""
    def __init__(self, porta=0):
        self._srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._srv.bind(("127.0.0.1", porta)); self._srv.listen(5)
        self.porta = self._srv.getsockname()[1]
        self._parar = threading.Event()
        self._fio = threading.Thread(target=self._aceitar, daemon=True)

    def iniciar(self):
        self._fio.start(); return self

    def _aceitar(self):
        self._srv.settimeout(0.5)
        while not self._parar.is_set():
            try: cli, _ = self._srv.accept()
            except socket.timeout: continue
            except OSError: return
            threading.Thread(target=self._atender, args=(cli,), daemon=True).start()

    def _atender(self, cli):
        dec = Decodificador(); cli.settimeout(0.5)
        while not self._parar.is_set():
            try: pedaco = cli.recv(65536)
            except socket.timeout: continue
            except OSError: break
            if not pedaco: break
            for pacote in dec.alimentar(pedaco):
                try: cli.sendall(codificar(pacote))
                except OSError: return
        try: cli.close()
        except OSError: pass

    def fechar(self):
        self._parar.set()
        try: self._srv.close()
        except OSError: pass
