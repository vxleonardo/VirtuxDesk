"""Transporte UDP real do Virtux Desk (recriacao).

Codigo novo e original (metodo REA), a partir da ESPEC-RECRIACAO-02:
alem do TCP de sinalizacao, o encontro usa datagramas UDP pra presenca
e pro furo de NAT (punch hole): cada datagrama carrega UMA mensagem
inteira, sem enquadramento de fluxo (datagrama ja tem fronteira).

O que este modulo faz:
- liga um soquete UDP local (porta 0 = sistema escolhe) e le em fio
  separado, entregando cada mensagem decodificada ao destino com a
  origem (endereco, porta) de quem mandou;
- enviar() manda pra um destino padrao (servidor de encontro) ou pra
  um destino explicito (o par, no furo), seguro entre fios;
- datagrama invalido ou truncado e descartado e contado, nunca derruba
  a leitura; mensagem maior que o teto do datagrama e recusada no envio;
- presenca periodica opcional: enquanto ligado, repete uma mensagem de
  presenca pro destino padrao no intervalo dado (keep-alive de NAT);
- fechar() para leitura e presenca e fecha o soquete.

A codificacao mensagem<->bytes e injetavel: por padrao usa JSON UTF-8
so pra testes locais simples; em producao entra vd_codificacao.
Somente biblioteca padrao.
"""
from __future__ import annotations
import json, socket, threading, time

__all__ = ["ErroTransporteUdp", "TransporteUdp", "ServidorEcoUdp"]

TETO_DATAGRAMA = 65507


class ErroTransporteUdp(OSError):
    pass


def _cod_padrao(msg):
    return json.dumps(msg, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def _dec_padrao(dados):
    return json.loads(dados.decode("utf-8"))


class TransporteUdp:
    def __init__(self, endereco_local="0.0.0.0", porta_local=0, destino=None, *,
                 destino_padrao=None, codificar_msg=None, decodificar_msg=None,
                 presenca=None, intervalo_presenca_s=25.0, teto=TETO_DATAGRAMA):
        porta_local = int(porta_local)
        if not (0 <= porta_local <= 65535):
            raise ErroTransporteUdp("porta local invalida")
        if intervalo_presenca_s <= 0:
            raise ErroTransporteUdp("intervalo de presenca deve ser positivo")
        if not (1 <= int(teto) <= TETO_DATAGRAMA):
            raise ErroTransporteUdp("teto de datagrama invalido")
        self.endereco_local = endereco_local
        self.porta_local = porta_local
        self.destino = destino
        self.destino_padrao = destino_padrao
        self._cod = codificar_msg or _cod_padrao
        self._dec = decodificar_msg or _dec_padrao
        self.presenca = presenca
        self.intervalo_presenca_s = float(intervalo_presenca_s)
        self.teto = int(teto)
        self._sock = None
        self._fio = None
        self._fio_presenca = None
        self._trava = threading.Lock()
        self._parar = threading.Event()
        self.enviados = 0
        self.recebidos = 0
        self.descartados = 0

    @property
    def ligado(self):
        return self._sock is not None and not self._parar.is_set()

    @property
    def endereco_publico_local(self):
        if self._sock is None:
            return None
        return self._sock.getsockname()

    def iniciar(self):
        if self.ligado:
            return self
        self._parar.clear()
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.bind((self.endereco_local, self.porta_local))
        s.settimeout(0.5)
        with self._trava:
            self._sock = s
            self.porta_local = s.getsockname()[1]
        self._fio = threading.Thread(target=self._ler, daemon=True)
        self._fio.start()
        if self.presenca is not None and self.destino_padrao is not None:
            self._fio_presenca = threading.Thread(target=self._presenciar, daemon=True)
            self._fio_presenca.start()
        return self

    def enviar(self, mensagem, destino=None) -> None:
        alvo = destino or self.destino_padrao
        if alvo is None:
            raise ErroTransporteUdp("sem destino: informe o destino ou o destino padrao")
        dados = self._cod(mensagem)
        if len(dados) > self.teto:
            raise ErroTransporteUdp("mensagem maior que o teto do datagrama")
        with self._trava:
            if self._sock is None:
                raise ErroTransporteUdp("transporte desligado")
            try:
                self._sock.sendto(dados, (alvo[0], int(alvo[1])))
            except OSError as e:
                raise ErroTransporteUdp(f"falha ao enviar: {e}") from e
        self.enviados += 1

    def enviar_furo(self, destino) -> None:
        """Manda um datagrama curto pro par: e o pacote que abre o furo no NAT."""
        self.enviar({"tipo": "furo"}, destino=destino)

    def _ler(self):
        while not self._parar.is_set():
            try:
                dados, origem = self._sock.recvfrom(self.teto)
            except socket.timeout:
                continue
            except OSError:
                return
            try:
                msg = self._dec(dados)
            except Exception:
                self.descartados += 1
                continue
            self.recebidos += 1
            if self.destino is not None:
                self.destino.receber(msg, origem)

    def _presenciar(self):
        while not self._parar.wait(self.intervalo_presenca_s):
            try:
                self.enviar(self.presenca() if callable(self.presenca) else self.presenca)
            except ErroTransporteUdp:
                return

    def fechar(self):
        self._parar.set()
        with self._trava:
            s, self._sock = self._sock, None
        if s is not None:
            try:
                s.close()
            except OSError:
                pass


class ServidorEcoUdp:
    """Servidor local simples pra teste: devolve cada datagrama a quem mandou."""

    def __init__(self, porta=0):
        self._srv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._srv.bind(("127.0.0.1", porta))
        self._srv.settimeout(0.5)
        self.porta = self._srv.getsockname()[1]
        self._parar = threading.Event()
        self._fio = threading.Thread(target=self._atender, daemon=True)

    def iniciar(self):
        self._fio.start()
        return self

    def _atender(self):
        while not self._parar.is_set():
            try:
                dados, origem = self._srv.recvfrom(TETO_DATAGRAMA)
            except socket.timeout:
                continue
            except OSError:
                return
            try:
                self._srv.sendto(dados, origem)
            except OSError:
                return

    def fechar(self):
        self._parar.set()
        try:
            self._srv.close()
        except OSError:
            pass
