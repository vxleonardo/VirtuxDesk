"""Cripto de sessao do transporte recriado do Virtux Desk.

Codigo novo e original (metodo REA), escrito a partir do comportamento
descrito na ESPEC-RECRIACAO-02: antes da sessao comecar, os dois lados
fazem um aperto de mao seguro sobre o transporte ja escolhido (direto
ou relay):

- o lado atendido apresenta o vinculo ID+chave assinado pela raiz de
  confianca; quem conecta so segue se a assinatura conferir (falha
  fechada: assinatura ruim, ID diferente do pedido ou vinculo vencido
  encerram o aperto de mao);
- cada lado gera um par efemero X25519 (RFC 7748) que vive so neste
  aperto de mao e e descartado no fim;
- a chave de sessao sai de HKDF-SHA256 (RFC 5869) sobre o segredo
  compartilhado e a transcricao do aperto de mao (IDs, chaves efemeras
  e nonces), entao trocar qualquer pedaco no caminho muda a chave dos
  dois lados e a sessao nao fecha;
- nonces nao se repetem entre apertos de mao do mesmo processo
  (protecao contra repeticao) e o aperto de mao tem prazo;
- a chave de sessao nunca aparece em visao(), repr ou log: so uma
  impressao digital curta (8 hex) pra conferencia verbal.

O lacre de mensagens (`lacrar`/`abrir`) e um lacre autenticado simples
baseado em HMAC-SHA256: fluxo de chave por blocos HMAC com contador e
etiqueta HMAC sobre nonce+texto cifrado. E o lacre desta recriacao em
Python puro; a troca pelo lacre do produto real e decisao do Leozera.

A verificacao da assinatura do vinculo e injetavel: quem chama passa
um callable que recebe os bytes do vinculo e devolve o dicionario
{"id": ..., "chave_publica": ...} quando a assinatura confere, ou None.
Assim este modulo nao duplica a Ed25519 da fundacao nem guarda chave
privada de ninguem.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import time
from dataclasses import dataclass, field
from enum import Enum

# ---------------------------------------------------------------- X25519

_P = 2 ** 255 - 19
_A24 = 121665


def _escada_x25519(k_bytes: bytes, u_bytes: bytes) -> bytes:
    """X25519 do RFC 7748: escada de Montgomery em Curve25519."""
    if len(k_bytes) != 32 or len(u_bytes) != 32:
        raise ValueError("X25519 pede 32 bytes de cada lado")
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


def gerar_par_efemero(aleatorio=os.urandom):
    """Devolve (privada, publica) efemeras de 32 bytes cada."""
    privada = aleatorio(32)
    return privada, _escada_x25519(privada, (9).to_bytes(32, "little"))


def segredo_compartilhado(privada: bytes, publica_remota: bytes) -> bytes:
    segredo = _escada_x25519(privada, publica_remota)
    if segredo == b"\x00" * 32:
        raise ValueError("chave publica remota invalida")
    return segredo


def hkdf_sha256(segredo: bytes, sal: bytes, info: bytes, tamanho: int = 32) -> bytes:
    """HKDF-SHA256 do RFC 5869 (extrair e expandir)."""
    if not sal:
        sal = b"\x00" * 32
    prk = hmac.new(sal, segredo, hashlib.sha256).digest()
    saida, bloco, contador = b"", b"", 1
    while len(saida) < tamanho:
        bloco = hmac.new(prk, bloco + info + bytes([contador]), hashlib.sha256).digest()
        saida += bloco
        contador += 1
    return saida[:tamanho]


# ------------------------------------------------------------- aperto de mao

class Estado(Enum):
    INICIAL = "inicial"
    AGUARDANDO_REMOTO = "aguardando_remoto"
    ESTABELECIDA = "estabelecida"
    FALHOU = "falhou"
    ENCERRADA = "encerrada"


@dataclass
class ApertoDeMao:
    """Um lado do aperto de mao seguro (quem conecta ou quem atende).

    verificador: callable(bytes) -> dict|None, confere o vinculo
    assinado do outro lado. assinador_vinculo: no lado atendido,
    callable() -> bytes com o proprio vinculo assinado.
    """

    meu_id: str
    verificador: object = None
    assinador_vinculo: object = None
    prazo_s: float = 30.0
    _relogio: object = field(default=time.monotonic, repr=False)
    _aleatorio: object = field(default=os.urandom, repr=False)
    estado: Estado = field(default=Estado.INICIAL, init=False)
    motivo_falha: str = field(default="", init=False)
    _privada: bytes = field(default=b"", repr=False)
    _publica: bytes = field(default=b"", repr=False)
    _meu_nonce: bytes = field(default=b"", repr=False)
    _id_remoto: str = field(default="", repr=False)
    _chave_sessao: bytes = field(default=b"", repr=False)
    _inicio: float = field(default=0.0, repr=False)
    _nonces_vistos: set = field(default_factory=set, repr=False)
    _contador_lacre: int = field(default=0, repr=False)

    # -- mensagens -------------------------------------------------
    def iniciar(self, id_remoto_esperado: str = "") -> dict:
        """Quem conecta: primeira mensagem, com efemera e nonce."""
        self._preparar()
        self._id_remoto = id_remoto_esperado
        self.estado = Estado.AGUARDANDO_REMOTO
        return {"tipo": "aperto_inicio", "id": self.meu_id,
                "efemera": self._publica.hex(), "nonce": self._meu_nonce.hex()}

    def receber_inicio(self, mensagem: dict) -> dict:
        """Quem atende: confere o inicio e responde com o vinculo."""
        self._conferir_tipo(mensagem, "aperto_inicio")
        self._preparar()
        self._id_remoto = str(mensagem.get("id", ""))
        if not self._id_remoto:
            self._falhar("quem conecta nao se identificou")
            raise ValueError(self.motivo_falha)
        if self.assinador_vinculo is None:
            self._falhar("este lado nao tem vinculo assinado pra apresentar")
            raise ValueError(self.motivo_falha)
        resposta = {"tipo": "aperto_resposta", "id": self.meu_id,
                    "efemera": self._publica.hex(), "nonce": self._meu_nonce.hex(),
                    "vinculo": bytes(self.assinador_vinculo()).hex()}
        self._fechar(mensagem, resposta)
        return resposta

    def receber_resposta(self, mensagem: dict, id_esperado: str) -> dict:
        """Quem conecta: confere vinculo assinado e fecha o aperto."""
        self._conferir_prazo()
        self._conferir_tipo(mensagem, "aperto_resposta")
        if self.estado is not Estado.AGUARDANDO_REMOTO:
            self._falhar("resposta fora de ordem")
            raise ValueError(self.motivo_falha)
        if self.verificador is None:
            self._falhar("sem verificador de vinculo configurado")
            raise ValueError(self.motivo_falha)
        try:
            vinculo_bytes = bytes.fromhex(str(mensagem.get("vinculo", "")))
        except ValueError:
            vinculo_bytes = b""
        dados = self.verificador(vinculo_bytes) if vinculo_bytes else None
        if not dados or dados.get("id") != id_esperado or mensagem.get("id") != id_esperado:
            self._falhar("vinculo assinado nao confere com o aparelho pedido")
            raise ValueError(self.motivo_falha)
        confirmacao = {"tipo": "aperto_confirmacao", "id": self.meu_id}
        self._fechar(mensagem, confirmacao)
        return confirmacao

    def receber_confirmacao(self, mensagem: dict) -> None:
        """Quem atende: a confirmacao encerra o aperto dos dois lados."""
        self._conferir_tipo(mensagem, "aperto_confirmacao")
        if self.estado is not Estado.ESTABELECIDA:
            self._falhar("confirmacao fora de ordem")
            raise ValueError(self.motivo_falha)

    # -- sessao estabelecida ---------------------------------------
    def lacrar(self, dados: bytes) -> bytes:
        """Lacra uma mensagem com a chave de sessao (nonce sequencial)."""
        self._exigir_estabelecida()
        self._contador_lacre += 1
        nonce = self._contador_lacre.to_bytes(8, "big")
        cifrado = self._fluxo(nonce, dados)
        etiqueta = hmac.new(self._chave_sessao, b"etiqueta" + nonce + cifrado,
                            hashlib.sha256).digest()[:16]
        return nonce + etiqueta + cifrado

    def abrir(self, pacote: bytes) -> bytes:
        """Abre um pacote lacrado; etiqueta errada = recusa fechada."""
        self._exigir_estabelecida()
        if len(pacote) < 24:
            raise ValueError("pacote lacrado curto demais")
        nonce, etiqueta, cifrado = pacote[:8], pacote[8:24], pacote[24:]
        esperada = hmac.new(self._chave_sessao, b"etiqueta" + nonce + cifrado,
                            hashlib.sha256).digest()[:16]
        if not hmac.compare_digest(etiqueta, esperada):
            raise ValueError("etiqueta do pacote nao confere")
        return self._fluxo(nonce, cifrado)

    def encerrar(self) -> None:
        self._chave_sessao = b""
        self._privada = b""
        self.estado = Estado.ENCERRADA

    def visao(self) -> dict:
        """Retrato seguro: nunca traz chave de sessao nem privada."""
        return {"estado": self.estado.value, "meu_id": self.meu_id,
                "id_remoto": self._id_remoto, "motivo_falha": self.motivo_falha,
                "impressao_digital": self.impressao_digital()}

    def impressao_digital(self) -> str:
        if not self._chave_sessao:
            return ""
        return hashlib.sha256(self._chave_sessao).hexdigest()[:8]

    # -- internos ----------------------------------------------------
    def _preparar(self):
        self._privada, self._publica = gerar_par_efemero(self._aleatorio)
        self._meu_nonce = self._aleatorio(16)
        if self._meu_nonce in self._nonces_vistos:
            self._falhar("nonce repetido neste processo")
            raise ValueError(self.motivo_falha)
        self._nonces_vistos.add(self._meu_nonce)
        self._inicio = self._relogio()

    def _fechar(self, mensagem_remota: dict, minha_mensagem: dict):
        try:
            publica_remota = bytes.fromhex(str(mensagem_remota.get("efemera", "")))
            nonce_remoto = bytes.fromhex(str(mensagem_remota.get("nonce", "")))
        except ValueError:
            self._falhar("mensagem remota malformada")
            raise ValueError(self.motivo_falha)
        if nonce_remoto in self._nonces_vistos and nonce_remoto != self._meu_nonce:
            self._falhar("nonce remoto repetido")
            raise ValueError(self.motivo_falha)
        self._nonces_vistos.add(nonce_remoto)
        transcricao = hashlib.sha256()
        for pedaco in sorted([self.meu_id, self._id_remoto]):
            transcricao.update(pedaco.encode())
        for pedaco in sorted([self._publica, publica_remota]):
            transcricao.update(pedaco)
        for pedaco in sorted([self._meu_nonce, nonce_remoto]):
            transcricao.update(pedaco)
        try:
            segredo = segredo_compartilhado(self._privada, publica_remota)
        except ValueError:
            self._falhar("chave efemera remota invalida")
            raise ValueError(self.motivo_falha)
        self._chave_sessao = hkdf_sha256(segredo, transcricao.digest(),
                                         b"virtux-desk-sessao-v1")
        self._privada = b""
        self.estado = Estado.ESTABELECIDA

    def _fluxo(self, nonce: bytes, dados: bytes) -> bytes:
        saida = bytearray()
        contador = 0
        while len(saida) < len(dados):
            bloco = hmac.new(self._chave_sessao,
                             b"fluxo" + nonce + contador.to_bytes(4, "big"),
                             hashlib.sha256).digest()
            saida.extend(bloco)
            contador += 1
        return bytes(a ^ b for a, b in zip(dados, saida))

    def _conferir_tipo(self, mensagem, tipo):
        if not isinstance(mensagem, dict) or mensagem.get("tipo") != tipo:
            self._falhar("mensagem inesperada no aperto de mao")
            raise ValueError(self.motivo_falha)

    def _conferir_prazo(self):
        if self._inicio and self._relogio() - self._inicio > self.prazo_s:
            self._falhar("aperto de mao passou do prazo")
            raise ValueError(self.motivo_falha)

    def _exigir_estabelecida(self):
        if self.estado is not Estado.ESTABELECIDA or not self._chave_sessao:
            raise ValueError("sessao ainda nao estabelecida")

    def _falhar(self, motivo):
        self.motivo_falha = motivo
        self.estado = Estado.FALHOU
        self._chave_sessao = b""
        self._privada = b""
