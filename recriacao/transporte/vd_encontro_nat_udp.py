"""Sondagem UDP real do teste de NAT (pedido de ligacao STUN).

Modulo original da recriacao do Virtux Desk, escrito a partir da
ESPEC-02 e dos RFC 5389 (STUN) e RFC 5780 (comportamento de NAT):
a classificacao do `vd_encontro_nat` compara o endereco publico que
dois servidores distintos enxergam a partir do MESMO soquete local;
faltava quem falasse UDP de verdade atras da injecao `sondar`.

Este modulo e essa peca: monta o pedido de ligacao (cabecalho de
20 bytes, cookie magico, identificador de transacao aleatorio de
12 bytes), manda pelo soquete compartilhado e le da resposta o
endereco mapeado (XOR-MAPPED-ADDRESS preferido, MAPPED-ADDRESS como
queda), devolvendo "ip:porta" no formato que o TesteNat espera.

O soquete nasce de uma fabrica injetavel; a padrao cria um UDP real
ligado numa porta local qualquer. Qualquer falha (sem rede, tempo
esgotado, resposta de outra transacao, pacote truncado) devolve
None, que o TesteNat conta como falha de sondagem sem derrubar o
teste. Nada aqui guarda segredo: servidor com cara de segredo e
recusado antes de qualquer envio.
"""

import secrets
import socket
import struct

COOKIE_MAGICO = 0x2112A442
TIPO_PEDIDO_LIGACAO = 0x0001
TIPO_RESPOSTA_LIGACAO = 0x0101
ATRIBUTO_ENDERECO_MAPEADO = 0x0001
ATRIBUTO_ENDERECO_MAPEADO_XOR = 0x0020
TAMANHO_CABECALHO = 20
TETO_RESPOSTA = 2048

_PALAVRAS_SEGREDO = ("chave", "senha", "segredo", "token", "api_key",
                     "apikey", "password", "secret", "credencial")


def _tem_cara_de_segredo(texto):
    if not isinstance(texto, str):
        return False
    baixo = texto.lower()
    return any(p in baixo for p in _PALAVRAS_SEGREDO)


def montar_pedido(transacao=None):
    """Monta o pedido de ligacao; devolve (pacote, transacao)."""
    if transacao is None:
        transacao = secrets.token_bytes(12)
    if not isinstance(transacao, (bytes, bytearray)) or len(transacao) != 12:
        raise ValueError("transacao precisa ter 12 bytes")
    transacao = bytes(transacao)
    pacote = struct.pack(">HHI", TIPO_PEDIDO_LIGACAO, 0, COOKIE_MAGICO)
    return pacote + transacao, transacao


def _decodificar_endereco(valor, transacao, com_xor):
    if len(valor) < 4:
        return None
    familia = valor[1]
    if familia != 0x01:  # so IPv4 nesta sondagem
        return None
    porta = struct.unpack(">H", valor[2:4])[0]
    bruto = valor[4:8]
    if len(bruto) < 4:
        return None
    if com_xor:
        mascara = struct.pack(">I", COOKIE_MAGICO)
        ip_bytes = bytes(b ^ m for b, m in zip(bruto, mascara))
        porta ^= (COOKIE_MAGICO >> 16) & 0xFFFF
    else:
        ip_bytes = bytes(bruto)
    return "%s:%d" % (socket.inet_ntoa(ip_bytes), porta)


def analisar_resposta(pacote, transacao):
    """Le o endereco publico da resposta; None se nao conferir."""
    if not isinstance(pacote, (bytes, bytearray)):
        return None
    pacote = bytes(pacote)
    if len(pacote) < TAMANHO_CABECALHO:
        return None
    tipo, tamanho, cookie = struct.unpack(">HHI", pacote[:8])
    if tipo != TIPO_RESPOSTA_LIGACAO or cookie != COOKIE_MAGICO:
        return None
    if pacote[8:20] != bytes(transacao):
        return None
    if tamanho != len(pacote) - TAMANHO_CABECALHO:
        return None
    corpo = pacote[TAMANHO_CABECALHO:]
    achado_xor = None
    achado_simples = None
    pos = 0
    while pos + 4 <= len(corpo):
        atipo, atam = struct.unpack(">HH", corpo[pos:pos + 4])
        valor = corpo[pos + 4:pos + 4 + atam]
        if len(valor) < atam:
            return None
        if atipo == ATRIBUTO_ENDERECO_MAPEADO_XOR and achado_xor is None:
            achado_xor = _decodificar_endereco(valor, transacao, True)
        elif atipo == ATRIBUTO_ENDERECO_MAPEADO and achado_simples is None:
            achado_simples = _decodificar_endereco(valor, transacao, False)
        pos += 4 + atam + ((4 - atam % 4) % 4)
    return achado_xor or achado_simples


def _resolver(servidor):
    """Aceita "ip:porta" ou dict com servidor/endereco; devolve (ip, porta)."""
    if isinstance(servidor, dict):
        for chave in ("servidor", "endereco", "stun"):
            if chave in servidor:
                return _resolver(servidor[chave])
        return None
    if not isinstance(servidor, str) or _tem_cara_de_segredo(servidor):
        return None
    ip, sep, porta = servidor.rpartition(":")
    if not sep or not ip:
        return None
    try:
        porta_int = int(porta)
    except ValueError:
        return None
    if not 1 <= porta_int <= 65535:
        return None
    return ip, porta_int


class SondagemUdpReal:
    """Sonda servidores STUN por um unico soquete UDP compartilhado."""

    def __init__(self, fabrica_soquete=None, tempo_limite=2.0,
                 tentativas=2):
        if (not isinstance(tempo_limite, (int, float))
                or isinstance(tempo_limite, bool)
                or not 0.1 <= float(tempo_limite) <= 30.0):
            raise ValueError("tempo_limite fora da faixa 0.1..30")
        if (not isinstance(tentativas, int) or isinstance(tentativas, bool)
                or not 1 <= tentativas <= 5):
            raise ValueError("tentativas fora da faixa 1..5")
        self._fabrica = fabrica_soquete or self._soquete_real
        self._tempo = float(tempo_limite)
        self._tentativas = tentativas
        self._soquete = None
        self.sondagens = 0
        self.falhas = 0

    @staticmethod
    def _soquete_real():
        return socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def _abrir(self):
        if self._soquete is None:
            soquete = self._fabrica()
            soquete.bind(("", 0))
            soquete.settimeout(self._tempo)
            self._soquete = soquete
        return self._soquete

    def sondar(self, servidor):
        """Contrato do TesteNat: devolve "ip:porta" publico ou None."""
        destino = _resolver(servidor)
        if destino is None:
            self.falhas += 1
            return None
        try:
            soquete = self._abrir()
        except Exception:
            self.falhas += 1
            return None
        for _ in range(self._tentativas):
            pacote, transacao = montar_pedido()
            try:
                soquete.sendto(pacote, destino)
                while True:
                    dados, _origem = soquete.recvfrom(TETO_RESPOSTA)
                    publico = analisar_resposta(dados, transacao)
                    if publico is not None:
                        self.sondagens += 1
                        return publico
            except Exception:
                continue
        self.falhas += 1
        return None

    def fechar(self):
        if self._soquete is not None:
            try:
                self._soquete.close()
            except Exception:
                pass
            self._soquete = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.fechar()
        return False

    def resumo(self):
        return {"sondagens": self.sondagens, "falhas": self.falhas,
                "aberto": self._soquete is not None}
