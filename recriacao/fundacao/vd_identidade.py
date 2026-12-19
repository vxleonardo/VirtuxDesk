"""Identidade criptográfica do aparelho no Virtux Desk (recriação).

Módulo original da fundação recriada, escrito a partir do comportamento
descrito em branding/ESPEC-RECRIACAO-01-arquitetura.md e
branding/ESPEC-RECRIACAO-02-protocolo.md:

- na primeira execução o aparelho ganha um par de chaves de assinatura
  Ed25519, que é a identidade permanente dele;
- a chave pública é o que se registra no servidor de encontro e o que os
  parceiros usam pra conferir assinaturas;
- a chave privada fica guardada só nesta máquina, em arquivo com
  permissão restrita, e nunca sai daqui.

A stdlib do Python não traz Ed25519, então a matemática da curva está
implementada aqui em Python puro, seguindo a RFC 8032. É código de
identidade (assina e verifica de vez em quando), não de caminho quente:
prioriza clareza e correção, não velocidade.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
from pathlib import Path

# ---------------------------------------------------------------------------
# Matemática da curva Ed25519 (RFC 8032)
# ---------------------------------------------------------------------------

_Q = 2**255 - 19  # primo do campo
_L = 2**252 + 27742317777372353535851937790883648493  # ordem do grupo
_D = (-121665 * pow(121666, _Q - 2, _Q)) % _Q  # constante da curva
_I = pow(2, (_Q - 1) // 4, _Q)  # raiz de -1 no campo


def _inv(x: int) -> int:
    return pow(x % _Q, _Q - 2, _Q)


def _x_da_curva(y: int) -> int:
    """Recupera um x válido para o y dado (sem escolher o sinal)."""
    xx = (y * y - 1) * _inv(_D * y * y + 1) % _Q
    x = pow(xx, (_Q + 3) // 8, _Q)
    if (x * x - xx) % _Q != 0:
        x = (x * _I) % _Q
    return x


# Ponto base da curva.
_BY = (4 * _inv(5)) % _Q
_BX = _x_da_curva(_BY)
if _BX & 1:
    _BX = _Q - _BX
_BASE = (_BX, _BY)
_NEUTRO = (0, 1)


def _somar(p1: tuple[int, int], p2: tuple[int, int]) -> tuple[int, int]:
    """Soma de pontos na curva torcida de Edwards com a = -1."""
    x1, y1 = p1
    x2, y2 = p2
    t = _D * x1 * x2 * y1 * y2 % _Q
    x3 = (x1 * y2 + x2 * y1) * _inv(1 + t) % _Q
    y3 = (y1 * y2 + x1 * x2) * _inv(1 - t) % _Q
    return x3, y3


def _multiplicar(ponto: tuple[int, int], escalar: int) -> tuple[int, int]:
    resultado = _NEUTRO
    atual = ponto
    e = escalar
    while e > 0:
        if e & 1:
            resultado = _somar(resultado, atual)
        atual = _somar(atual, atual)
        e >>= 1
    return resultado


def _codificar_ponto(ponto: tuple[int, int]) -> bytes:
    x, y = ponto
    bits = [(y >> i) & 1 for i in range(255)] + [x & 1]
    return bytes(
        sum(bits[i * 8 + j] << j for j in range(8)) for i in range(32)
    )


def _decodificar_ponto(dados: bytes) -> tuple[int, int]:
    if len(dados) != 32:
        raise ValueError("ponto codificado precisa de 32 bytes")
    bits = [(dados[i // 8] >> (i % 8)) & 1 for i in range(256)]
    y = sum(bits[i] << i for i in range(255))
    sinal = bits[255]
    if y >= _Q:
        raise ValueError("coordenada y fora do campo")
    x = _x_da_curva(y)
    if (x & 1) != sinal:
        x = _Q - x
    # Confere que o ponto está mesmo na curva.
    if (-x * x + y * y - 1 - _D * x * x * y * y) % _Q != 0:
        raise ValueError("ponto fora da curva")
    return x, y


def _hash(dados: bytes) -> bytes:
    return hashlib.sha512(dados).digest()


def _segredo_expandido(semente: bytes) -> tuple[int, bytes]:
    """Da semente de 32 bytes saem o escalar podado e o prefixo de nonce."""
    h = _hash(semente)
    a = int.from_bytes(h[:32], "little")
    a &= (1 << 254) - 8  # poda: limpa os 3 bits baixos e o bit 255
    a |= 1 << 254
    return a, h[32:]


# ---------------------------------------------------------------------------
# Diretório de dados do usuário (mesma convenção dos demais módulos)
# ---------------------------------------------------------------------------


def diretorio_dados() -> Path:
    """Onde ficam os dados locais do Virtux Desk nesta máquina."""
    override = os.environ.get("VIRTUX_DESK_DATA_DIR")
    if override:
        base = Path(override)
    elif os.name == "nt":
        raiz = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        base = Path(raiz) / "VirtuxDesk"
    elif os.uname().sysname == "Darwin":  # type: ignore[attr-defined]
        base = Path.home() / "Library" / "Application Support" / "VirtuxDesk"
    else:
        raiz = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
        base = Path(raiz) / "VirtuxDesk"
    base.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        try:
            base.chmod(0o700)
        except OSError:
            pass
    return base


_ARQUIVO_IDENTIDADE = "identidade.json"


# ---------------------------------------------------------------------------
# Identidade do aparelho
# ---------------------------------------------------------------------------


class Identidade:
    """Par de chaves Ed25519 do aparelho: gera, guarda, assina, verifica."""

    def __init__(self, semente: bytes) -> None:
        if len(semente) != 32:
            raise ValueError("a semente da identidade precisa de 32 bytes")
        self._semente = semente
        escalar, _ = _segredo_expandido(semente)
        self._publica = _codificar_ponto(_multiplicar(_BASE, escalar))

    # -- criação e guarda ---------------------------------------------------

    @classmethod
    def gerar(cls) -> "Identidade":
        """Nasce uma identidade nova, com aleatoriedade do sistema."""
        return cls(os.urandom(32))

    @classmethod
    def carregar(cls, pasta: Path | None = None) -> "Identidade":
        """Lê a identidade guardada. Levanta FileNotFoundError se não há."""
        caminho = (pasta or diretorio_dados()) / _ARQUIVO_IDENTIDADE
        dados = json.loads(caminho.read_text(encoding="utf-8"))
        semente = bytes.fromhex(dados["semente_hex"])
        identidade = cls(semente)
        if identidade.chave_publica_hex != dados.get("chave_publica_hex"):
            raise ValueError("arquivo de identidade inconsistente")
        return identidade

    @classmethod
    def carregar_ou_gerar(cls, pasta: Path | None = None) -> "Identidade":
        """Primeira execução gera e guarda; nas demais, só carrega."""
        try:
            return cls.carregar(pasta)
        except FileNotFoundError:
            identidade = cls.gerar()
            identidade.salvar(pasta)
            return identidade

    def salvar(self, pasta: Path | None = None) -> Path:
        """Guarda a identidade em arquivo com permissão restrita."""
        destino = pasta or diretorio_dados()
        destino.mkdir(parents=True, exist_ok=True)
        caminho = destino / _ARQUIVO_IDENTIDADE
        dados = {
            "versao": 1,
            "algoritmo": "Ed25519",
            "semente_hex": self._semente.hex(),
            "chave_publica_hex": self.chave_publica_hex,
        }
        caminho.write_text(
            json.dumps(dados, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        if os.name != "nt":
            caminho.chmod(0o600)
        return caminho

    # -- chaves --------------------------------------------------------------

    @property
    def chave_publica(self) -> bytes:
        return self._publica

    @property
    def chave_publica_hex(self) -> str:
        return self._publica.hex()

    @property
    def chave_publica_base64(self) -> str:
        return base64.b64encode(self._publica).decode("ascii")

    # -- assinatura ------------------------------------------------------------

    def assinar(self, mensagem: bytes) -> bytes:
        """Assina e devolve a assinatura de 64 bytes (RFC 8032)."""
        escalar, prefixo = _segredo_expandido(self._semente)
        r = int.from_bytes(_hash(prefixo + mensagem), "little") % _L
        ponto_r = _multiplicar(_BASE, r)
        r_cod = _codificar_ponto(ponto_r)
        k = int.from_bytes(_hash(r_cod + self._publica + mensagem), "little") % _L
        s = (r + k * escalar) % _L
        return r_cod + s.to_bytes(32, "little")

    @staticmethod
    def verificar(chave_publica: bytes, mensagem: bytes, assinatura: bytes) -> bool:
        """Confere uma assinatura. Qualquer problema vira False, sem exceção."""
        try:
            if len(chave_publica) != 32 or len(assinatura) != 64:
                return False
            ponto_a = _decodificar_ponto(chave_publica)
            r_cod = assinatura[:32]
            ponto_r = _decodificar_ponto(r_cod)
            s = int.from_bytes(assinatura[32:], "little")
            if s >= _L:
                return False
            k = (
                int.from_bytes(_hash(r_cod + chave_publica + mensagem), "little")
                % _L
            )
            return _multiplicar(_BASE, s) == _somar(
                ponto_r, _multiplicar(ponto_a, k)
            )
        except (ValueError, ZeroDivisionError):
            return False

    def __repr__(self) -> str:
        # A semente (segredo) nunca aparece em representação.
        return f"Identidade(chave_publica={self.chave_publica_hex[:16]}...)"
