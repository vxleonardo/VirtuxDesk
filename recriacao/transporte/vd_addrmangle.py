# -*- coding: utf-8 -*-
"""Ofuscacao de endereco (AddrMangle) do Virtux Desk - ESPEC-02 §5.3.

Modulo original da recriacao (metodo REA).

IPv4: IP (4 bytes) + porta (2 bytes) sao juntados num inteiro de 48 bits
``empacotado = (ip_u32 << 16) | porta`` e misturados com um timestamp em
microssegundos usando deslocamentos (shifts) e XOR:

    a = empacotado XOR (t & 0xFFFFFFFFFFFF)
    b = t XOR mistura(a)          # mistura(x) = ((x << 3) ^ (x >> 5)) mascarado
    valor = (b << 48) | a

O timestamp viaja recuperavel dentro da propria mistura (em ``b``), entao
quem decodifica desfaz na ordem inversa sem precisar conhecer ``t``:
recupera ``a``, deriva ``t`` de ``b`` e des-XOR o empacotado. O mesmo
endereco gera bytes diferentes a cada codificacao (o timestamp muda).

Serializacao: ``valor`` em little-endian com os zeros a direita (bytes
0x00 finais) cortados; quem decodifica completa com zeros.

NOTA DE DIVERGENCIA: a §5.3 descreve o mecanismo (shifts/XOR + timestamp
em micros + LE sem zeros a direita) mas nao publica os deslocamentos
exatos da implementacao de referencia. Os deslocamentos acima sao a
escolha documentada desta recriacao; ida e volta sao exatas, mas os
bytes nao sao intercambiaveis com a implementacao de referencia ate os
shifts dela serem confirmados no fonte.

IPv6: sem mistura - 16 bytes crus do endereco seguidos dos 2 bytes da
porta em ordem de rede (big-endian), 18 bytes no total. Quem decodifica
distingue IPv4 de IPv6 pelo comprimento do campo (18 = IPv6).
"""

from __future__ import annotations

import ipaddress
import time

__all__ = ["AddrMangle", "ErroAddrMangle", "codificar", "decodificar",
           "codificar_endereco", "decodificar_endereco"]

_MASC48 = (1 << 48) - 1


class ErroAddrMangle(ValueError):
    """Endereco invalido ou bytes que nao decodificam."""


def _mistura(x: int) -> int:
    return ((x << 3) ^ (x >> 5)) & _MASC48


def _normalizar(endereco):
    """Aceita (host, porta), 'ip:porta', '[v6]:porta' ou (ipaddress, porta)."""
    if isinstance(endereco, (tuple, list)):
        if len(endereco) != 2:
            raise ErroAddrMangle("endereco precisa ser (host, porta)")
        host, porta = endereco
    elif isinstance(endereco, str):
        texto = endereco.strip()
        if texto.startswith("["):
            fim = texto.find("]")
            if fim < 0 or texto[fim + 1:fim + 2] != ":":
                raise ErroAddrMangle("endereco IPv6 precisa ser [v6]:porta")
            host, porta = texto[1:fim], texto[fim + 2:]
        else:
            host, _, porta = texto.rpartition(":")
            if not host or not _:
                raise ErroAddrMangle("endereco precisa ser host:porta")
    else:
        raise ErroAddrMangle("endereco precisa ser (host, porta) ou texto")
    try:
        porta = int(porta)
    except (TypeError, ValueError) as exc:
        raise ErroAddrMangle("porta invalida") from exc
    if not 0 <= porta <= 65535:
        raise ErroAddrMangle("porta fora da faixa de 0 a 65535")
    try:
        ip = ipaddress.ip_address(str(host))
    except ValueError as exc:
        raise ErroAddrMangle(f"IP invalido: {host!r}") from exc
    return ip, porta


def codificar(endereco, *, timestamp_micros: int | None = None) -> bytes:
    """Codifica um endereco de socket; ver o docstring do modulo."""
    ip, porta = _normalizar(endereco)
    if isinstance(ip, ipaddress.IPv6Address):
        return ip.packed + porta.to_bytes(2, "big")
    t = int(time.time() * 1_000_000) if timestamp_micros is None \
        else int(timestamp_micros)
    if t < 0:
        raise ErroAddrMangle("timestamp nao pode ser negativo")
    empacotado = (int(ip) << 16) | porta
    a = empacotado ^ (t & _MASC48)
    b = t ^ _mistura(a)
    valor = (b << 48) | a
    bruto = valor.to_bytes((valor.bit_length() + 7) // 8 or 1, "little")
    return bruto.rstrip(b"\x00") or b"\x00"


def decodificar(dados: bytes):
    """Decodifica os bytes e devolve (host, porta) como texto e inteiro."""
    if not isinstance(dados, (bytes, bytearray)) or not dados:
        raise ErroAddrMangle("campo de endereco vazio ou nao bytes")
    dados = bytes(dados)
    if len(dados) == 18:
        ip = ipaddress.IPv6Address(dados[:16])
        return str(ip), int.from_bytes(dados[16:18], "big")
    if len(dados) > 16:
        raise ErroAddrMangle("campo de endereco longo demais para IPv4")
    valor = int.from_bytes(dados, "little")
    a = valor & _MASC48
    b = valor >> 48
    t = b ^ _mistura(a)
    empacotado = a ^ (t & _MASC48)
    ip = ipaddress.IPv4Address(empacotado >> 16)
    return str(ip), empacotado & 0xFFFF


codificar_endereco = codificar
decodificar_endereco = decodificar


class AddrMangle:
    """Mesma interface estatica da implementacao de referencia."""

    @staticmethod
    def encode(endereco, **kw) -> bytes:
        return codificar(endereco, **kw)

    @staticmethod
    def decode(dados: bytes):
        return decodificar(dados)
