"""Primitivas NaCl em Python puro pro Virtux Desk recriado.

Codigo novo e original (metodo REA), escrito a partir das descricoes
publicas dos algoritmos, que sao o desenho da ESPEC-RECRIACAO-02
secao 6: NaCl box (Curve25519 + XSalsa20-Poly1305) e NaCl secretbox
(XSalsa20-Poly1305). A biblioteca padrao do Python nao traz nenhuma
das duas, entao a matematica esta aqui, primitiva por primitiva:

- X25519 (RFC 7748): a escada de Montgomery em Curve25519;
- Salsa20/HSalsa20/XSalsa20: o nucleo de 20 rodadas da especificacao
  publica do Salsa20 (artigo do XSalsa20 pro HSalsa20);
- Poly1305 (RFC 8439): autenticador de uso unico;
- box e secretbox: as construcoes do NaCl sobre essas pecas.

Nada aqui e rapido (Python puro nao e caminho quente de video); e a
cripto de aperto de mao e de sinalizacao, que roda por mensagem de
controle, e o lacre da sessao nesta recriacao em Python. Correcao
antes de velocidade: cada primitiva e conferida contra vetores
publicados e contra uma implementacao de referencia independente
nos scripts de validacao da frente de cripto.

Somente biblioteca padrao.
"""

from __future__ import annotations

import hashlib
import hmac
import os

__all__ = [
    "ErroNacl",
    "gerar_par_x25519",
    "x25519",
    "hsalsa20",
    "xsalsa20_xor",
    "poly1305_mac",
    "secretbox_lacrar",
    "secretbox_abrir",
    "box_lacrar",
    "box_abrir",
    "dividir_chaves_kx1",
    "FluxoSecretbox",
    "NONCE_ZERO_24",
]

NONCE_ZERO_24 = b"\x00" * 24

_M32 = 0xFFFFFFFF


class ErroNacl(ValueError):
    """Etiqueta que nao confere, chave invalida ou pacote malformado."""


# ------------------------------------------------------------------ X25519

_P = 2 ** 255 - 19
_A24 = 121665


def x25519(k_bytes: bytes, u_bytes: bytes) -> bytes:
    """X25519 do RFC 7748: escada de Montgomery em Curve25519."""
    if len(k_bytes) != 32 or len(u_bytes) != 32:
        raise ErroNacl("X25519 pede 32 bytes de cada lado")
    k = bytearray(k_bytes)
    k[0] &= 248
    k[31] &= 127
    k[31] |= 64
    escalar = int.from_bytes(k, "little")
    x1 = int.from_bytes(u_bytes, "little") & ((1 << 255) - 1)
    x2, z2, x3, z3, troca = 1, 0, x1, 1, 0
    for t in range(254, -1, -1):
        bit = (escalar >> t) & 1
        troca ^= bit
        if troca:
            x2, x3 = x3, x2
            z2, z3 = z3, z2
        troca = bit
        a = (x2 + z2) % _P
        aa = a * a % _P
        b = (x2 - z2) % _P
        bb = b * b % _P
        e = (aa - bb) % _P
        c = (x3 + z3) % _P
        d = (x3 - z3) % _P
        da = d * a % _P
        cb = c * b % _P
        x3 = (da + cb) ** 2 % _P
        z3 = x1 * ((da - cb) ** 2) % _P
        x2 = aa * bb % _P
        z2 = e * (aa + _A24 * e) % _P
    if troca:
        x2, x3 = x3, x2
        z2, z3 = z3, z2
    resultado = x2 * pow(z2, _P - 2, _P) % _P
    return resultado.to_bytes(32, "little")


def gerar_par_x25519(aleatorio=os.urandom):
    """Devolve (privada, publica) efemeras X25519 de 32 bytes cada."""
    privada = aleatorio(32)
    return privada, x25519(privada, (9).to_bytes(32, "little"))


def _segredo_box(minha_privada: bytes, publica_remota: bytes) -> bytes:
    segredo = x25519(minha_privada, publica_remota)
    if segredo == b"\x00" * 32:
        raise ErroNacl("chave publica remota invalida")
    return segredo


# ------------------------------------------------------- Salsa20 e familia

_SIGMA = (0x61707865, 0x3320646E, 0x79622D32, 0x6B206574)


def _rotl(v: int, n: int) -> int:
    return ((v << n) | (v >> (32 - n))) & _M32


def _rodada_quarta(x, a, b, c, d):
    """Um quarter-round do Salsa20 sobre as posicoes a, b, c, d."""
    x[b] ^= _rotl((x[a] + x[d]) & _M32, 7)
    x[c] ^= _rotl((x[b] + x[a]) & _M32, 9)
    x[d] ^= _rotl((x[c] + x[b]) & _M32, 13)
    x[a] ^= _rotl((x[d] + x[c]) & _M32, 18)


def _vinte_rodadas(estado):
    """As 10 rodadas duplas (colunas e linhas) do Salsa20."""
    x = list(estado)
    for _ in range(10):
        _rodada_quarta(x, 0, 4, 8, 12)
        _rodada_quarta(x, 5, 9, 13, 1)
        _rodada_quarta(x, 10, 14, 2, 6)
        _rodada_quarta(x, 15, 3, 7, 11)
        _rodada_quarta(x, 0, 1, 2, 3)
        _rodada_quarta(x, 5, 6, 7, 4)
        _rodada_quarta(x, 10, 11, 8, 9)
        _rodada_quarta(x, 15, 12, 13, 14)
    return x


def _palavras(dados: bytes):
    return [int.from_bytes(dados[i:i + 4], "little")
            for i in range(0, len(dados), 4)]


def _salsa20_bloco(chave: bytes, nonce8: bytes, contador: int) -> bytes:
    """Um bloco de 64 bytes do fluxo Salsa20 (com realimentacao)."""
    k = _palavras(chave)
    n = _palavras(nonce8)
    estado = [_SIGMA[0], k[0], k[1], k[2],
              k[3], _SIGMA[1], n[0], n[1],
              contador & _M32, (contador >> 32) & _M32, _SIGMA[2],
              k[4], k[5], k[6], k[7], _SIGMA[3]]
    x = _vinte_rodadas(estado)
    return b"".join(((x[i] + estado[i]) & _M32).to_bytes(4, "little")
                    for i in range(16))


def hsalsa20(chave: bytes, entrada16: bytes) -> bytes:
    """HSalsa20: deriva a subchave de 32 bytes (sem realimentacao)."""
    if len(chave) != 32 or len(entrada16) != 16:
        raise ErroNacl("HSalsa20 pede chave de 32 e entrada de 16 bytes")
    k = _palavras(chave)
    n = _palavras(entrada16)
    estado = [_SIGMA[0], k[0], k[1], k[2],
              k[3], _SIGMA[1], n[0], n[1],
              n[2], n[3], _SIGMA[2],
              k[4], k[5], k[6], k[7], _SIGMA[3]]
    x = _vinte_rodadas(estado)
    posicoes = (0, 5, 10, 15, 6, 7, 8, 9)
    return b"".join(x[i].to_bytes(4, "little") for i in posicoes)


def xsalsa20_xor(chave: bytes, nonce24: bytes, dados: bytes,
                 deslocamento: int = 0) -> bytes:
    """XOR dos dados com o fluxo XSalsa20 a partir do deslocamento.

    O deslocamento permite pegar o fluxo do meio (o secretbox usa os
    primeiros 32 bytes como chave do Poly1305 e cifra do 32 em diante).
    """
    if len(chave) != 32 or len(nonce24) != 24:
        raise ErroNacl("XSalsa20 pede chave de 32 e nonce de 24 bytes")
    if not dados:
        return b""
    subchave = hsalsa20(chave, nonce24[:16])
    nonce8 = nonce24[16:24]
    saida = bytearray()
    posicao = deslocamento
    restantes = bytes(dados)
    while restantes:
        bloco = _salsa20_bloco(subchave, nonce8, posicao // 64)
        pedaco = bloco[posicao % 64:posicao % 64 + len(restantes)]
        saida.extend(a ^ b for a, b in zip(restantes, pedaco))
        restantes = restantes[len(pedaco):]
        posicao += len(pedaco)
    return bytes(saida)


# ---------------------------------------------------------------- Poly1305

_P1305 = (1 << 130) - 5
_CLAMP = 0x0FFFFFFC0FFFFFFC0FFFFFFC0FFFFFFF


def poly1305_mac(chave: bytes, dados: bytes) -> bytes:
    """Etiqueta Poly1305 de 16 bytes (RFC 8439) sobre os dados."""
    if len(chave) != 32:
        raise ErroNacl("Poly1305 pede chave de 32 bytes")
    r = int.from_bytes(chave[:16], "little") & _CLAMP
    s = int.from_bytes(chave[16:], "little")
    acumulador = 0
    for i in range(0, len(dados), 16):
        bloco = dados[i:i + 16]
        n = int.from_bytes(bloco, "little") + (1 << (8 * len(bloco)))
        acumulador = ((acumulador + n) * r) % _P1305
    etiqueta = (acumulador + s) % (1 << 128)
    return etiqueta.to_bytes(16, "little")


# ------------------------------------------------------- secretbox e box

def secretbox_lacrar(chave: bytes, nonce24: bytes, dados: bytes) -> bytes:
    """NaCl secretbox: devolve etiqueta(16) || texto cifrado."""
    if len(chave) != 32:
        raise ErroNacl("secretbox pede chave de 32 bytes")
    fluxo = xsalsa20_xor(chave, nonce24, b"\x00" * 32 + bytes(dados))
    chave_poly, cifrado = fluxo[:32], fluxo[32:]
    return poly1305_mac(chave_poly, cifrado) + cifrado


def secretbox_abrir(chave: bytes, nonce24: bytes, pacote: bytes) -> bytes:
    """Abre um secretbox; etiqueta errada = ErroNacl (falha fechada)."""
    if len(chave) != 32:
        raise ErroNacl("secretbox pede chave de 32 bytes")
    if len(pacote) < 16:
        raise ErroNacl("pacote secretbox curto demais")
    etiqueta, cifrado = pacote[:16], pacote[16:]
    fluxo = xsalsa20_xor(chave, nonce24, b"\x00" * 32 + cifrado)
    chave_poly = fluxo[:32]
    esperada = poly1305_mac(chave_poly, cifrado)
    if not hmac.compare_digest(etiqueta, esperada):
        raise ErroNacl("etiqueta do secretbox nao confere")
    # fluxo[32:] ja e o texto claro: e a chave de fluxo XOR o cifrado.
    return fluxo[32:]


def box_lacrar(minha_privada: bytes, publica_remota: bytes,
               nonce24: bytes, dados: bytes) -> bytes:
    """NaCl box: lacra pros dois lados do par X25519 (etiqueta||cifrado)."""
    chave = hsalsa20(_segredo_box(minha_privada, publica_remota),
                     b"\x00" * 16)
    return secretbox_lacrar(chave, nonce24, dados)


def box_abrir(minha_privada: bytes, publica_remota: bytes,
              nonce24: bytes, pacote: bytes) -> bytes:
    """Abre um NaCl box; qualquer divergencia = ErroNacl."""
    chave = hsalsa20(_segredo_box(minha_privada, publica_remota),
                     b"\x00" * 16)
    return secretbox_abrir(chave, nonce24, pacote)


# ------------------------------------------- divisao de chaves da troca v1

def dividir_chaves_kx1(chave_simetrica: bytes, efemera_a: bytes,
                       efemera_b: bytes):
    """Divide a chave unica em uma por direcao (troca v1, ESPEC-02 6.2/6.3).

    Construcao fixada no registro da frente de cripto da ESPEC-02:
    BLAKE2b-256 chaveado com a chave simetrica sobre rotulo + as duas
    efemeras, sempre na mesma ordem (quem a spec chama de controlador
    primeiro). Definicao propria da recriacao, sem intercambio
    confirmado com a referencia.
    """
    if len(chave_simetrica) != 32:
        raise ErroNacl("a divisao v1 pede a chave simetrica de 32 bytes")
    base = bytes(efemera_a) + bytes(efemera_b)
    ida = hashlib.blake2b(b"vd-kx1-ida" + base, key=chave_simetrica,
                          digest_size=32).digest()
    volta = hashlib.blake2b(b"vd-kx1-volta" + base, key=chave_simetrica,
                            digest_size=32).digest()
    return ida, volta


# ------------------------------------------------- fluxo secretbox da spec

class FluxoSecretbox:
    """O fluxo cifrado da ESPEC-02 6.2 item 4 sobre uma chave por direcao.

    Nonce de 24 bytes: contador u64 little-endian PRE-incrementado
    (o primeiro quadro usa 1) seguido de 16 bytes zero. Contadores
    independentes por direcao: lacrar usa o de envio, abrir o de
    recebimento. Quadro recebido com 1 byte ou menos e ignorado SEM
    avancar o contador de recebimento (devolve None); qualquer outro
    quadro que nao abre derruba o fluxo (falha fechada).
    """

    def __init__(self, chave_envio: bytes, chave_recebimento: bytes):
        if len(chave_envio) != 32 or len(chave_recebimento) != 32:
            raise ErroNacl("o fluxo pede chaves de 32 bytes por direcao")
        self._chave_envio = bytes(chave_envio)
        self._chave_recebimento = bytes(chave_recebimento)
        self._contador_envio = 0
        self._contador_recebimento = 0
        self._morto = False

    @staticmethod
    def _nonce(contador: int) -> bytes:
        return contador.to_bytes(8, "little") + b"\x00" * 16

    def lacrar(self, dados: bytes) -> bytes:
        if self._morto:
            raise ErroNacl("fluxo encerrado")
        self._contador_envio += 1
        return secretbox_lacrar(self._chave_envio,
                                self._nonce(self._contador_envio),
                                bytes(dados))

    def abrir(self, pacote: bytes):
        """Bytes do quadro, ou None se o quadro e ignoravel (<= 1 byte)."""
        if len(pacote) <= 1:
            return None
        if self._morto:
            raise ErroNacl("fluxo encerrado")
        self._contador_recebimento += 1
        try:
            return secretbox_abrir(
                self._chave_recebimento,
                self._nonce(self._contador_recebimento), bytes(pacote))
        except ErroNacl:
            self._morto = True
            raise

    def encerrar(self) -> None:
        self._chave_envio = b""
        self._chave_recebimento = b""
        self._morto = True

    @property
    def contador_envio(self) -> int:
        return self._contador_envio

    @property
    def contador_recebimento(self) -> int:
        return self._contador_recebimento
