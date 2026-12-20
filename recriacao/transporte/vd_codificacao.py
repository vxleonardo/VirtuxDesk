# -*- coding: utf-8 -*-
"""Codificacao binaria das mensagens de sinalizacao do Virtux Desk.

Modulo original da recriacao (metodo REA), escrito do zero em Python
puro a partir do comportamento descrito na ESPEC-RECRIACAO-02: as
mensagens de sinalizacao viajam como registros binarios compactos
dentro do enquadramento, num envelope de escolha unica (um tipo de
mensagem por pacote).

Formato de fio (proprio deste modulo, compativel com a familia de
formatos tag/comprimento/valor):
- cada campo e um registro: etiqueta (varint) + valor;
- a etiqueta junta o numero do campo (a identidade permanente dele) e
  o tipo de fio nos 3 bits baixos: 0 = varint, 1 = 64 bits fixos,
  2 = delimitado por comprimento, 5 = 32 bits fixos;
- inteiros sem sinal vao como varint (7 bits por byte, grupo baixo
  primeiro, bit alto de continuacao);
- inteiros com sinal vao com zigzag antes do varint, pra numero
  negativo pequeno continuar pequeno;
- texto (UTF-8), bytes, mensagem aninhada e lista empacotada vao
  delimitados por comprimento (varint do tamanho + o conteudo);
- campo com valor padrao (0, falso, vazio) nao e escrito;
- na leitura, campo desconhecido e pulado pelo tipo de fio, entao
  esquema novo nao quebra leitor antigo; dado truncado, etiqueta
  invalida, varint longo demais ou comprimento que passa do pacote
  sao recusados (falha fechada).

Os esquemas abaixo seguem a tabela-contrato da ESPEC-RECRIACAO-02
§5.4: IDs e UUIDs sao texto, enderecos publicos citados (socket_addr)
sao bytes ofuscados pelo AddrMangle (§5.3) e chaves (pk) sao bytes.
Onde a §5.4 marca um campo com [numero a confirmar no .proto], o
numero atual deste modulo e MANTIDO (nao se inventa numero novo) ate
a conferencia contra o rendezvous.proto publico; isso vale em
especial para RegisterPeerResponse.configure_update,
PunchHoleRequest.switch_code, PunchHoleSent.nat_type,
PunchHoleResponse.failure, OnlineRequest.id e os campos version de
KeyExchange e KxParams. Os numeros de campo sao deste modulo e nao
mudam depois de publicados: renomear campo pode, reusar numero nao.
"""

from __future__ import annotations

import struct

FIO_VARINT = 0
FIO_64 = 1
FIO_DELIMITADO = 2
FIO_32 = 5
_FIOS_VALIDOS = (FIO_VARINT, FIO_64, FIO_DELIMITADO, FIO_32)

# Tipos de campo aceitos nos esquemas.
TIPOS = ("uint", "sint", "bool", "texto", "bytes", "fixo32", "fixo64",
         "duplo", "mensagem", "lista_uint", "lista_texto", "lista_bytes")

_LIMITE_VARINT_BYTES = 10
_LIMITE_TAMANHO = 2 ** 30 - 1


class ErroCodificacao(ValueError):
    """Dado fora do esquema ou pacote binario invalido."""


# ---------------------------------------------------------------- varint

def _escrever_varint(valor: int) -> bytes:
    if valor < 0:
        raise ErroCodificacao("varint nao aceita numero negativo")
    saida = bytearray()
    while True:
        parte = valor & 0x7F
        valor >>= 7
        if valor:
            saida.append(parte | 0x80)
        else:
            saida.append(parte)
            return bytes(saida)


def _ler_varint(dados: bytes, pos: int) -> tuple[int, int]:
    resultado = 0
    desloc = 0
    for _ in range(_LIMITE_VARINT_BYTES):
        if pos >= len(dados):
            raise ErroCodificacao("varint cortado no fim do pacote")
        byte = dados[pos]
        pos += 1
        resultado |= (byte & 0x7F) << desloc
        if not byte & 0x80:
            return resultado, pos
        desloc += 7
    raise ErroCodificacao("varint longo demais")


def _zigzag(valor: int) -> int:
    return (valor << 1) ^ (valor >> 63) if valor >= 0 else ((-valor) << 1) - 1


def _deszigzag(valor: int) -> int:
    return (valor >> 1) ^ -(valor & 1)


# ---------------------------------------------------------------- esquemas

# nome -> {numero_do_campo: (nome_do_campo, tipo, subesquema_ou_None)}
ESQUEMAS: dict[str, dict[int, tuple[str, str, str | None]]] = {
    "RegisterPk": {
        1: ("id", "texto", None),
        2: ("uuid", "texto", None),
        3: ("pk", "bytes", None),
    },
    "RegisterPkResponse": {
        # result: 0 OK, 1 UUID_MISMATCH, 2 ID_EXISTS, 3 TOO_FREQUENT,
        # 4 INVALID_ID_FORMAT, 5 NOT_SUPPORT, 6 SERVER_ERROR,
        # 7 NOT_DEPLOYED [valores a confirmar no .proto]
        1: ("result", "uint", None),
        2: ("keep_alive", "uint", None),
    },
    "RegisterPeer": {
        1: ("id", "texto", None),
        2: ("serial", "sint", None),
    },
    "RegisterPeerResponse": {
        1: ("request_pk", "bool", None),
        # [numero a confirmar no .proto] - numero atual mantido
        2: ("configure_update", "mensagem", "ConfigUpdate"),
    },
    "TestNatRequest": {},
    "TestNatResponse": {
        # Contrato real (§3.4/§5.4): so a porta observada daquela
        # conexao; a classificacao junta duas respostas.
        1: ("port", "uint", None),
        2: ("configure_update", "mensagem", "ConfigUpdate"),
    },
    "ConfigUpdate": {
        1: ("rendezvous_servers", "lista_texto", None),
        2: ("serial", "sint", None),
    },
    "OnlineRequest": {
        # [numero a confirmar no .proto] - numero atual mantido
        1: ("id", "texto", None),
        2: ("peers", "lista_texto", None),
    },
    "OnlineResponse": {
        1: ("states", "bytes", None),
    },
    "PunchHoleRequest": {
        1: ("id", "texto", None),
        2: ("nat_type", "uint", None),
        3: ("conn_type", "uint", None),
        4: ("token", "texto", None),
        5: ("licence_key", "texto", None),
        # [numero a confirmar no .proto] - numero atual mantido
        6: ("switch_code", "texto", None),
        7: ("version", "texto", None),
        8: ("udp_port", "uint", None),
        9: ("upnp_port", "uint", None),
    },
    "PunchHole": {
        1: ("socket_addr", "bytes", None),
        2: ("nat_type", "uint", None),
        3: ("relay_server", "texto", None),
        4: ("udp_port", "uint", None),
        5: ("upnp_port", "uint", None),
    },
    "PunchHoleSent": {
        1: ("socket_addr", "bytes", None),
        2: ("id", "texto", None),
        3: ("relay_server", "texto", None),
        # [numero a confirmar no .proto] - numero atual mantido
        4: ("nat_type", "uint", None),
        5: ("version", "texto", None),
    },
    "PunchHoleResponse": {
        1: ("socket_addr", "bytes", None),
        2: ("pk", "bytes", None),
        3: ("nat_type", "uint", None),
        4: ("relay_server", "texto", None),
        # [numero a confirmar no .proto] - numero atual mantido
        5: ("failure", "uint", None),
        6: ("same_network", "bool", None),
    },
    "FetchLocalAddr": {
        1: ("socket_addr", "bytes", None),
        2: ("relay_server", "texto", None),
    },
    "LocalAddr": {
        1: ("id", "texto", None),
        # §5.4: socket_addr/local_addr como bytes [tipo a confirmar]
        2: ("socket_addr", "bytes", None),
        3: ("local_addr", "bytes", None),
        4: ("relay_server", "texto", None),
        5: ("version", "texto", None),
    },
    "RequestRelay": {
        1: ("id", "texto", None),
        2: ("uuid", "texto", None),
        3: ("socket_addr", "bytes", None),
        4: ("relay_server", "texto", None),
        5: ("conn_type", "uint", None),
        6: ("secure", "bool", None),
        7: ("licence_key", "texto", None),
    },
    "RelayResponse": {
        1: ("socket_addr", "bytes", None),
        2: ("pk", "bytes", None),
        3: ("refuse_reason", "texto", None),
        4: ("uuid", "texto", None),
        5: ("id", "texto", None),
        6: ("relay_server", "texto", None),
        7: ("version", "texto", None),
    },
    "HealthCheck": {
        1: ("token", "texto", None),
    },
    "IdPk": {
        # §6.1: exatamente id + pk; a assinatura do hbbs e prefixo cru
        # de 64 bytes fora do protobuf, nao um campo desta mensagem.
        1: ("id", "texto", None),
        2: ("pk", "bytes", None),
    },
    "KeyExchange": {
        1: ("keys", "lista_bytes", None),
        # [numero a confirmar no .proto] - numero atual mantido
        2: ("version", "sint", None),
    },
    "KxParams": {
        1: ("pk", "bytes", None),
        # [numero a confirmar no .proto] - numero atual mantido
        2: ("version", "sint", None),
    },
    "PeerDiscovery": {
        1: ("cmd", "texto", None),
        2: ("mac", "texto", None),
        3: ("id", "texto", None),
        4: ("hostname", "texto", None),
        5: ("username", "texto", None),
        6: ("platform", "texto", None),
    },
}

# Envelope de escolha unica: numero do campo no envelope -> mensagem.
ENVELOPE: dict[int, str] = {
    1: "RegisterPeer", 2: "RegisterPeerResponse", 3: "RegisterPk",
    4: "RegisterPkResponse", 5: "TestNatRequest", 6: "TestNatResponse",
    7: "OnlineRequest", 8: "OnlineResponse", 9: "PunchHoleRequest",
    10: "PunchHole", 11: "PunchHoleSent", 12: "PunchHoleResponse",
    13: "FetchLocalAddr", 14: "LocalAddr", 15: "RequestRelay",
    16: "RelayResponse", 17: "HealthCheck", 18: "IdPk",
    19: "ConfigUpdate", 20: "KeyExchange", 21: "KxParams",
    22: "PeerDiscovery",
}
_ENVELOPE_POR_NOME = {v: k for k, v in ENVELOPE.items()}


def _fio_do_tipo(tipo: str) -> int:
    if tipo in ("uint", "sint", "bool"):
        return FIO_VARINT
    if tipo == "fixo64" or tipo == "duplo":
        return FIO_64
    if tipo == "fixo32":
        return FIO_32
    return FIO_DELIMITADO


def _padrao(tipo: str):
    if tipo in ("uint", "sint", "fixo32", "fixo64"):
        return 0
    if tipo == "bool":
        return False
    if tipo == "duplo":
        return 0.0
    if tipo == "texto":
        return ""
    if tipo == "bytes":
        return b""
    if tipo == "mensagem":
        return None
    return []


# ---------------------------------------------------------------- escrita

def codificar_mensagem(nome: str, valores: dict) -> bytes:
    """Codifica um dicionario pelos esquema nomeado. So biblioteca padrao."""
    esquema = ESQUEMAS.get(nome)
    if esquema is None:
        raise ErroCodificacao(f"mensagem desconhecida: {nome!r}")
    if not isinstance(valores, dict):
        raise ErroCodificacao("valores precisam ser um dicionario")
    por_nome = {campo[0]: (num, campo) for num, campo in esquema.items()}
    saida = bytearray()
    for chave, valor in valores.items():
        achado = por_nome.get(chave)
        if achado is None:
            raise ErroCodificacao(f"campo fora do esquema de {nome}: {chave!r}")
        numero, (_, tipo, sub) = achado
        if valor == _padrao(tipo) and tipo != "mensagem":
            continue
        if tipo == "mensagem" and valor is None:
            continue
        saida += _escrever_varint((numero << 3) | _fio_do_tipo(tipo))
        saida += _escrever_valor(tipo, sub, valor)
    return bytes(saida)


def _escrever_valor(tipo: str, sub: str | None, valor) -> bytes:
    if tipo == "uint":
        if not isinstance(valor, int) or isinstance(valor, bool) or valor < 0:
            raise ErroCodificacao("uint pede inteiro sem sinal")
        return _escrever_varint(valor)
    if tipo == "sint":
        if not isinstance(valor, int) or isinstance(valor, bool):
            raise ErroCodificacao("sint pede inteiro")
        return _escrever_varint(_zigzag(valor))
    if tipo == "bool":
        return _escrever_varint(1 if valor else 0)
    if tipo == "texto":
        if not isinstance(valor, str):
            raise ErroCodificacao("texto pede str")
        bruto = valor.encode("utf-8")
        return _escrever_varint(len(bruto)) + bruto
    if tipo == "bytes":
        if not isinstance(valor, (bytes, bytearray)):
            raise ErroCodificacao("bytes pede bytes")
        bruto = bytes(valor)
        return _escrever_varint(len(bruto)) + bruto
    if tipo == "fixo32":
        return struct.pack("<I", int(valor) & 0xFFFFFFFF)
    if tipo == "fixo64":
        return struct.pack("<Q", int(valor) & 0xFFFFFFFFFFFFFFFF)
    if tipo == "duplo":
        return struct.pack("<d", float(valor))
    if tipo == "mensagem":
        if sub is None:
            raise ErroCodificacao("campo mensagem sem subesquema")
        bruto = codificar(sub, valor)
        return _escrever_varint(len(bruto)) + bruto
    if tipo == "lista_uint":
        bruto = b"".join(_escrever_varint(int(v)) for v in valor)
        return _escrever_varint(len(bruto)) + bruto
    if tipo in ("lista_texto", "lista_bytes"):
        # Listas delimitadas nao empacotam: cada item vira um registro
        # proprio e quem chama repete a etiqueta (caminho de repeticao
        # em codificar()).
        raise ErroCodificacao(f"{tipo} usa o caminho de repeticao")
    raise ErroCodificacao(f"tipo desconhecido: {tipo!r}")


def codificar(nome: str, valores: dict) -> bytes:
    """Como codificar_mensagem, tratando lista_texto por repeticao."""
    esquema = ESQUEMAS.get(nome)
    if esquema is None:
        raise ErroCodificacao(f"mensagem desconhecida: {nome!r}")
    simples = {}
    repetidos: list[tuple[int, bytes]] = []
    for num, (campo, tipo, _sub) in esquema.items():
        if campo not in valores:
            continue
        if tipo == "lista_texto":
            for item in valores[campo]:
                if not isinstance(item, str):
                    raise ErroCodificacao("lista_texto pede str")
                repetidos.append((num, item.encode("utf-8")))
        elif tipo == "lista_bytes":
            for item in valores[campo]:
                if not isinstance(item, (bytes, bytearray)):
                    raise ErroCodificacao("lista_bytes pede bytes")
                repetidos.append((num, bytes(item)))
        else:
            simples[campo] = valores[campo]
    desconhecidos = set(valores) - {c[0] for c in esquema.values()}
    if desconhecidos:
        raise ErroCodificacao(
            f"campos fora do esquema de {nome}: {sorted(desconhecidos)}")
    saida = bytearray(codificar_mensagem(nome, simples))
    for num, bruto in repetidos:
        saida += _escrever_varint((num << 3) | FIO_DELIMITADO)
        saida += _escrever_varint(len(bruto)) + bruto
    return bytes(saida)


# ---------------------------------------------------------------- leitura

def _ler_delimitado(dados: bytes, pos: int) -> tuple[bytes, int]:
    tamanho, pos = _ler_varint(dados, pos)
    if tamanho > _LIMITE_TAMANHO or pos + tamanho > len(dados):
        raise ErroCodificacao("comprimento passa do fim do pacote")
    return dados[pos:pos + tamanho], pos + tamanho


def _pular(dados: bytes, pos: int, fio: int) -> int:
    if fio == FIO_VARINT:
        _, pos = _ler_varint(dados, pos)
        return pos
    if fio == FIO_64:
        if pos + 8 > len(dados):
            raise ErroCodificacao("campo de 64 bits cortado")
        return pos + 8
    if fio == FIO_32:
        if pos + 4 > len(dados):
            raise ErroCodificacao("campo de 32 bits cortado")
        return pos + 4
    if fio == FIO_DELIMITADO:
        _, pos = _ler_delimitado(dados, pos)
        return pos
    raise ErroCodificacao(f"tipo de fio invalido: {fio}")


def decodificar(nome: str, dados: bytes) -> dict:
    """Decodifica bytes pro dicionario do esquema, com padroes aplicados."""
    esquema = ESQUEMAS.get(nome)
    if esquema is None:
        raise ErroCodificacao(f"mensagem desconhecida: {nome!r}")
    if not isinstance(dados, (bytes, bytearray)):
        raise ErroCodificacao("dados precisam ser bytes")
    dados = bytes(dados)
    resultado: dict = {}
    for _num, (campo, tipo, _sub) in esquema.items():
        resultado[campo] = [] if tipo in (
            "lista_uint", "lista_texto", "lista_bytes") else _padrao(tipo)
    pos = 0
    while pos < len(dados):
        etiqueta, pos = _ler_varint(dados, pos)
        numero, fio = etiqueta >> 3, etiqueta & 7
        if numero == 0 or fio not in _FIOS_VALIDOS:
            raise ErroCodificacao("etiqueta invalida")
        achado = esquema.get(numero)
        if achado is None:
            pos = _pular(dados, pos, fio)
            continue
        campo, tipo, sub = achado
        if fio != _fio_do_tipo(tipo):
            pos = _pular(dados, pos, fio)
            continue
        valor, pos = _ler_valor(tipo, sub, dados, pos)
        if tipo in ("lista_uint", "lista_texto", "lista_bytes"):
            resultado[campo].extend(valor) if tipo == "lista_uint" \
                else resultado[campo].append(valor)
        else:
            resultado[campo] = valor
    return resultado


def _ler_valor(tipo: str, sub: str | None, dados: bytes, pos: int):
    if tipo == "uint":
        return _ler_varint(dados, pos)
    if tipo == "sint":
        bruto, pos = _ler_varint(dados, pos)
        return _deszigzag(bruto), pos
    if tipo == "bool":
        bruto, pos = _ler_varint(dados, pos)
        return bruto != 0, pos
    if tipo == "texto":
        bruto, pos = _ler_delimitado(dados, pos)
        try:
            return bruto.decode("utf-8"), pos
        except UnicodeDecodeError as exc:
            raise ErroCodificacao("texto nao e UTF-8 valido") from exc
    if tipo == "bytes":
        return _ler_delimitado(dados, pos)
    if tipo == "fixo32":
        if pos + 4 > len(dados):
            raise ErroCodificacao("fixo32 cortado")
        return struct.unpack_from("<I", dados, pos)[0], pos + 4
    if tipo == "fixo64":
        if pos + 8 > len(dados):
            raise ErroCodificacao("fixo64 cortado")
        return struct.unpack_from("<Q", dados, pos)[0], pos + 8
    if tipo == "duplo":
        if pos + 8 > len(dados):
            raise ErroCodificacao("duplo cortado")
        return struct.unpack_from("<d", dados, pos)[0], pos + 8
    if tipo == "mensagem":
        bruto, pos = _ler_delimitado(dados, pos)
        return decodificar(sub, bruto), pos
    if tipo == "lista_uint":
        bruto, pos = _ler_delimitado(dados, pos)
        valores = []
        dentro = 0
        while dentro < len(bruto):
            v, dentro = _ler_varint(bruto, dentro)
            valores.append(v)
        return valores, pos
    if tipo == "lista_texto":
        bruto, pos = _ler_delimitado(dados, pos)
        try:
            return bruto.decode("utf-8"), pos
        except UnicodeDecodeError as exc:
            raise ErroCodificacao("texto nao e UTF-8 valido") from exc
    if tipo == "lista_bytes":
        return _ler_delimitado(dados, pos)
    raise ErroCodificacao(f"tipo desconhecido: {tipo!r}")


# ---------------------------------------------------------------- envelope

def codificar_envelope(nome: str, valores: dict) -> bytes:
    """Empacota uma mensagem no envelope de escolha unica da sinalizacao."""
    numero = _ENVELOPE_POR_NOME.get(nome)
    if numero is None:
        raise ErroCodificacao(f"mensagem fora do envelope: {nome!r}")
    bruto = codificar(nome, valores)
    return _escrever_varint((numero << 3) | FIO_DELIMITADO) + \
        _escrever_varint(len(bruto)) + bruto


def decodificar_envelope(dados: bytes) -> tuple[str, dict]:
    """Abre o envelope e devolve (nome_da_mensagem, valores)."""
    if not dados:
        raise ErroCodificacao("envelope vazio")
    etiqueta, pos = _ler_varint(dados, 0)
    numero, fio = etiqueta >> 3, etiqueta & 7
    if fio != FIO_DELIMITADO or numero not in ENVELOPE:
        raise ErroCodificacao("envelope com tipo desconhecido")
    bruto, pos = _ler_delimitado(dados, pos)
    if pos != len(dados):
        raise ErroCodificacao("sobra de bytes depois do envelope")
    nome = ENVELOPE[numero]
    return nome, decodificar(nome, bruto)
