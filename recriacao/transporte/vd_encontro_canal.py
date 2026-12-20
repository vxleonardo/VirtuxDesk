"""Canal cifrado entre o aparelho e o servidor de encontro.

Codigo novo e original (metodo REA), escrito a partir do comportamento
descrito na ESPEC-RECRIACAO-02:

- secao 4.1, passo 3: antes ou junto do registro, o canal com o
  servidor de encontro pode ser cifrado com a troca de chaves da
  secao 6.3, quando ha chave de servidor configurada;
- secao 5.1, "Seguranca do canal": `KeyExchange` carrega as chaves
  efemeras da cifragem do proprio canal de sinalizacao, com versao e
  parametros assinados, e `KxParams` e a chave efemera do servidor
  acompanhada da assinatura dela.

Desenho desta recriacao:

- o servidor abre a troca com os parametros dele (`parametros`):
  versao, a efemera X25519 dele e um nonce, tudo coberto por uma
  assinatura sobre a mensagem canonica (versao + efemera + nonce).
  Assinar e verificar sao injetaveis: quem monta o programa liga a
  chave de identidade do servidor (a mesma familia da assinatura do
  vinculo); sem assinador, o servidor nao oferece canal cifrado;
- o aparelho so segue se a assinatura conferir contra a chave do
  servidor que ele ja conhece (verificador injetavel amarrado a ela).
  Sem verificador, com assinatura ruim, versao nao suportada ou
  parametros vencidos, a troca falha fechada: nada de cair pro texto
  claro em silencio quando o servidor ofereceu cifragem;
- o aparelho responde com a efemera e o nonce dele (`troca`), os dois
  lados derivam a mesma chave com HKDF-SHA256 (RFC 5869) sobre o
  segredo X25519 (RFC 7748) e a transcricao da troca, reaproveitando
  as primitivas de `vd_cripto_sessao`;
- depois da troca, cada mensagem viaja lacrada: fluxo HMAC-SHA256 com
  contador proprio por direcao (o servidor comeca em 2**31+1, igual
  ao canal cifrado da sessao) e etiqueta HMAC; pacote adulterado,
  repetido ou fora de ordem e recusado;
- a troca tem prazo (padrao 30 s) e nonce repetido no mesmo processo
  e recusado. A chave nunca aparece em `visao()`, repr ou log: so a
  impressao digital curta (8 hex) pra conferencia;
- sem chave de servidor configurada, nao ha troca nenhuma e o
  encontro segue em claro, como a especificacao preve ("quando ha
  chave de servidor configurada"): `oferece_cifragem` diz isso e
  nenhum dos lados finge o contrario.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import sys
import time
from dataclasses import dataclass, field
from enum import Enum

# As primitivas X25519/HKDF sao as mesmas do aperto de mao da sessao:
# importar pelo caminho do arquivo irmao funciona tanto no repo quanto
# nos testes locais, sem depender da ordem do sys.path.
try:
    from vd_cripto_sessao import gerar_par_efemero, hkdf_sha256, segredo_compartilhado
except ImportError:  # pragma: no cover - caminho de teste local
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from vd_cripto_sessao import gerar_par_efemero, hkdf_sha256, segredo_compartilhado

VERSOES_SUPORTADAS = (1,)
_INFO_CHAVE = b"virtux-desk-encontro-v1"
_BASE_NONCE_SERVIDOR = 2 ** 31 + 1
_CAMPOS_SEGREDO = ("senha", "password", "token", "segredo", "chave_privada",
                   "chave_sessao", "api_key", "apikey")


def _tem_cara_de_segredo(mensagem) -> bool:
    if isinstance(mensagem, dict):
        for chave, valor in mensagem.items():
            nome = str(chave).lower()
            if any(trecho in nome for trecho in _CAMPOS_SEGREDO):
                return True
            if _tem_cara_de_segredo(valor):
                return True
    elif isinstance(mensagem, (list, tuple)):
        return any(_tem_cara_de_segredo(item) for item in mensagem)
    return False


def mensagem_canonica_parametros(versao: int, efemera_hex: str, nonce_hex: str) -> bytes:
    """Bytes exatos que a assinatura dos parametros cobre."""
    return ("vd-encontro-kx-v1|%d|%s|%s" % (versao, efemera_hex, nonce_hex)).encode("ascii")


class Estado(Enum):
    INICIAL = "inicial"
    PARAMETROS_ENVIADOS = "parametros_enviados"
    AGUARDANDO_TROCA = "aguardando_troca"
    ESTABELECIDA = "estabelecida"
    FALHOU = "falhou"
    ENCERRADA = "encerrada"


@dataclass
class _Base:
    prazo_s: float = 30.0
    _relogio: object = field(default=time.monotonic, repr=False)
    _aleatorio: object = field(default=os.urandom, repr=False)
    estado: Estado = field(default=Estado.INICIAL, init=False)
    motivo_falha: str = field(default="", init=False)
    _privada: bytes = field(default=b"", repr=False)
    _publica: bytes = field(default=b"", repr=False)
    _meu_nonce: bytes = field(default=b"", repr=False)
    _chave: bytes = field(default=b"", repr=False)
    _inicio: float = field(default=0.0, repr=False)
    _nonces_vistos: set = field(default_factory=set, repr=False)
    _contador_envio: int = field(default=0, init=False, repr=False)
    _ultimo_recebido: int = field(default=0, init=False, repr=False)
    _base_envio: int = field(default=0, init=False, repr=False)
    _base_recebimento: int = field(default=0, init=False, repr=False)

    # -- lacre ------------------------------------------------------
    def lacrar(self, dados: bytes) -> bytes:
        self._exigir_estabelecida()
        if not isinstance(dados, (bytes, bytearray)):
            raise ValueError("lacrar pede bytes")
        self._contador_envio += 1
        nonce = (self._base_envio + self._contador_envio).to_bytes(8, "big")
        cifrado = self._fluxo(nonce, bytes(dados))
        etiqueta = hmac.new(self._chave, b"etiqueta" + nonce + cifrado,
                            hashlib.sha256).digest()[:16]
        return nonce + etiqueta + cifrado

    def abrir(self, pacote: bytes) -> bytes:
        self._exigir_estabelecida()
        if not isinstance(pacote, (bytes, bytearray)) or len(pacote) < 24:
            raise ValueError("pacote lacrado curto demais")
        pacote = bytes(pacote)
        nonce, etiqueta, cifrado = pacote[:8], pacote[8:24], pacote[24:]
        numero = int.from_bytes(nonce, "big")
        if numero <= self._base_recebimento or numero - self._base_recebimento <= self._ultimo_recebido:
            raise ValueError("pacote repetido ou fora de ordem")
        esperada = hmac.new(self._chave, b"etiqueta" + nonce + cifrado,
                            hashlib.sha256).digest()[:16]
        if not hmac.compare_digest(etiqueta, esperada):
            raise ValueError("etiqueta do pacote nao confere")
        self._ultimo_recebido = numero - self._base_recebimento
        return self._fluxo(nonce, cifrado)

    def encerrar(self) -> None:
        self._chave = b""
        self._privada = b""
        self.estado = Estado.ENCERRADA

    def visao(self) -> dict:
        """Retrato seguro: nunca traz chave nem efemera privada."""
        return {"estado": self.estado.value, "motivo_falha": self.motivo_falha,
                "impressao_digital": self.impressao_digital(),
                "pacotes_enviados": self._contador_envio,
                "pacotes_recebidos": self._ultimo_recebido}

    def impressao_digital(self) -> str:
        if not self._chave:
            return ""
        return hashlib.sha256(self._chave).hexdigest()[:8]

    # -- internos ---------------------------------------------------
    def _preparar(self):
        self._privada, self._publica = gerar_par_efemero(self._aleatorio)
        self._meu_nonce = self._aleatorio(16)
        if self._meu_nonce in self._nonces_vistos:
            self._falhar("nonce repetido neste processo")
            raise ValueError(self.motivo_falha)
        self._nonces_vistos.add(self._meu_nonce)
        self._inicio = self._relogio()

    def _fechar_troca(self, efemera_remota_hex, nonce_remoto_hex):
        try:
            publica_remota = bytes.fromhex(str(efemera_remota_hex))
            nonce_remoto = bytes.fromhex(str(nonce_remoto_hex))
        except ValueError:
            self._falhar("mensagem remota malformada")
            raise ValueError(self.motivo_falha)
        if len(publica_remota) != 32 or len(nonce_remoto) != 16:
            self._falhar("efemera ou nonce remoto fora do tamanho")
            raise ValueError(self.motivo_falha)
        if nonce_remoto in self._nonces_vistos:
            self._falhar("nonce remoto repetido")
            raise ValueError(self.motivo_falha)
        self._nonces_vistos.add(nonce_remoto)
        transcricao = hashlib.sha256()
        for pedaco in sorted([self._publica, publica_remota]):
            transcricao.update(pedaco)
        for pedaco in sorted([self._meu_nonce, nonce_remoto]):
            transcricao.update(pedaco)
        try:
            segredo = segredo_compartilhado(self._privada, publica_remota)
        except ValueError:
            self._falhar("chave efemera remota invalida")
            raise ValueError(self.motivo_falha)
        self._chave = hkdf_sha256(segredo, transcricao.digest(), _INFO_CHAVE)
        self._privada = b""
        self.estado = Estado.ESTABELECIDA

    def _fluxo(self, nonce: bytes, dados: bytes) -> bytes:
        saida = bytearray()
        contador = 0
        while len(saida) < len(dados):
            bloco = hmac.new(self._chave, b"fluxo" + nonce + contador.to_bytes(4, "big"),
                             hashlib.sha256).digest()
            saida.extend(bloco)
            contador += 1
        return bytes(a ^ b for a, b in zip(dados, saida))

    def _conferir_tipo(self, mensagem, tipo):
        if not isinstance(mensagem, dict) or mensagem.get("tipo") != tipo:
            self._falhar("mensagem inesperada na troca de chaves")
            raise ValueError(self.motivo_falha)
        if _tem_cara_de_segredo(mensagem):
            self._falhar("mensagem com campo de segredo recusada")
            raise ValueError(self.motivo_falha)

    def _conferir_prazo(self):
        if self._inicio and self._relogio() - self._inicio > self.prazo_s:
            self._falhar("troca de chaves passou do prazo")
            raise ValueError(self.motivo_falha)

    def _exigir_estabelecida(self):
        if self.estado is not Estado.ESTABELECIDA or not self._chave:
            raise ValueError("canal cifrado ainda nao estabelecido")

    def _falhar(self, motivo):
        self.motivo_falha = motivo
        self.estado = Estado.FALHOU
        self._chave = b""


@dataclass
class CanalEncontroServidor(_Base):
    """Lado do servidor de encontro: oferece os parametros assinados.

    assinar: callable(bytes) -> bytes com a assinatura da chave de
    identidade do servidor sobre a mensagem canonica. Sem assinador,
    `oferece_cifragem` e False e `parametros()` falha fechado.
    """

    assinar: object = field(default=None, repr=False)
    versao: int = 1
    _base_envio: int = field(default=_BASE_NONCE_SERVIDOR, init=False, repr=False)
    _base_recebimento: int = field(default=0, init=False, repr=False)

    @property
    def oferece_cifragem(self) -> bool:
        return self.assinar is not None

    def parametros(self) -> dict:
        """Primeira mensagem: versao, efemera e nonce, tudo assinado."""
        if not self.oferece_cifragem:
            self._falhar("servidor sem chave configurada nao oferece cifragem")
            raise ValueError(self.motivo_falha)
        if self.versao not in VERSOES_SUPORTADAS:
            self._falhar("versao do canal nao suportada")
            raise ValueError(self.motivo_falha)
        self._preparar()
        efemera_hex = self._publica.hex()
        nonce_hex = self._meu_nonce.hex()
        assinatura = self.assinar(mensagem_canonica_parametros(self.versao, efemera_hex, nonce_hex))
        if not isinstance(assinatura, (bytes, bytearray)) or not assinatura:
            self._falhar("assinador do servidor nao devolveu assinatura")
            raise ValueError(self.motivo_falha)
        self.estado = Estado.PARAMETROS_ENVIADOS
        return {"tipo": "kx_parametros", "versao": self.versao,
                "efemera": efemera_hex, "nonce": nonce_hex,
                "assinatura": bytes(assinatura).hex()}

    def receber_troca(self, mensagem: dict) -> None:
        """Fecha a troca com a efemera do aparelho e deriva a chave."""
        self._conferir_prazo()
        self._conferir_tipo(mensagem, "kx_troca")
        if self.estado is not Estado.PARAMETROS_ENVIADOS:
            self._falhar("troca fora de ordem")
            raise ValueError(self.motivo_falha)
        if mensagem.get("versao") != self.versao:
            self._falhar("versao da troca nao confere com os parametros")
            raise ValueError(self.motivo_falha)
        self._fechar_troca(mensagem.get("efemera", ""), mensagem.get("nonce", ""))


@dataclass
class CanalEncontroAparelho(_Base):
    """Lado do aparelho: confere os parametros assinados e responde.

    verificar: callable(bytes, bytes) -> bool conferindo a assinatura
    contra a chave do servidor que o aparelho ja conhece. Sem
    verificador, a troca falha fechada.
    """

    verificar: object = field(default=None, repr=False)
    _base_envio: int = field(default=0, init=False, repr=False)
    _base_recebimento: int = field(default=_BASE_NONCE_SERVIDOR, init=False, repr=False)

    def receber_parametros(self, mensagem: dict) -> dict:
        """Confere versao, prazo e assinatura; devolve a troca."""
        self._conferir_tipo(mensagem, "kx_parametros")
        if self.verificar is None:
            self._falhar("sem verificador da chave do servidor configurado")
            raise ValueError(self.motivo_falha)
        versao = mensagem.get("versao")
        if versao not in VERSOES_SUPORTADAS:
            self._falhar("versao do canal nao suportada")
            raise ValueError(self.motivo_falha)
        efemera_hex = str(mensagem.get("efemera", ""))
        nonce_hex = str(mensagem.get("nonce", ""))
        try:
            assinatura = bytes.fromhex(str(mensagem.get("assinatura", "")))
        except ValueError:
            assinatura = b""
        canonica = mensagem_canonica_parametros(versao, efemera_hex, nonce_hex)
        try:
            confere = bool(assinatura) and bool(self.verificar(canonica, assinatura))
        except Exception:
            confere = False
        if not confere:
            self._falhar("assinatura dos parametros do servidor nao confere")
            raise ValueError(self.motivo_falha)
        self._preparar()
        self._fechar_troca(efemera_hex, nonce_hex)
        return {"tipo": "kx_troca", "versao": versao,
                "efemera": self._publica.hex(), "nonce": self._meu_nonce.hex()}
