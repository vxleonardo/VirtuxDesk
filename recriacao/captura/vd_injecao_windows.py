"""Injeção de entrada no Windows via SendInput — Virtux Desk recriado.

Código novo, escrito do zero com ``ctypes`` e biblioteca padrão apenas,
a partir da especificação de comportamento em
``branding/ESPEC-RECRIACAO-03-sessao-midia.md`` (seção 4): no Windows a
injeção é feita pela API SendInput, atrás da interface ``Injetor`` de
``vd_injecao.py``.

Fora do Windows, instanciar levanta ``ErroPlataforma`` com mensagem
clara, como no backend de captura.
"""

from __future__ import annotations

import ctypes
import sys

if __package__ in (None, ""):
    from vd_injecao import ErroEntrada, Injetor
else:  # pragma: no cover
    from .vd_injecao import ErroEntrada, Injetor


class ErroPlataforma(RuntimeError):
    """Backend usado na plataforma errada."""


# Códigos virtuais (VK) das teclas com nome próprio. Letras e dígitos
# usam o próprio código ASCII maiúsculo, como define a API.
_VK_NOMES = {
    "ctrl": 0x11, "control": 0x11,
    "alt": 0x12, "shift": 0x10, "meta": 0x5B, "win": 0x5B,
    "numlock": 0x90, "capslock": 0x14, "scrolllock": 0x91,
    "enter": 0x0D, "return": 0x0D, "esc": 0x1B, "escape": 0x1B,
    "espaco": 0x20, "space": 0x20, "tab": 0x09, "backspace": 0x08,
    "delete": 0x2E, "insert": 0x2D, "home": 0x24, "end": 0x23,
    "pageup": 0x21, "pagedown": 0x22,
    "seta_cima": 0x26, "seta_baixo": 0x28,
    "seta_esquerda": 0x25, "seta_direita": 0x27,
    "f1": 0x70, "f2": 0x71, "f3": 0x72, "f4": 0x73, "f5": 0x74,
    "f6": 0x75, "f7": 0x76, "f8": 0x77, "f9": 0x78, "f10": 0x79,
    "f11": 0x7A, "f12": 0x7B,
}

_BOTOES = {  # botao -> (flag apertar, flag soltar)
    "esquerdo": (0x0002, 0x0004),
    "meio": (0x0020, 0x0040),
    "direito": (0x0008, 0x0010),
}

_FLAG_MOVER = 0x0001
_FLAG_ABSOLUTO = 0x8000
_FLAG_RODAR_V = 0x0800
_FLAG_RODAR_H = 0x01000
_PASSO_RODA = 120  # WHEEL_DELTA: um "passo" de roda por evento nosso

# Travas cujo estado se lê pelo bit de alternância do GetKeyState.
TRAVAS_VK = ("numlock", "capslock", "scrolllock")


def _codigo_virtual(nome: str) -> int:
    chave = (nome or "").strip().lower()
    if chave in _VK_NOMES:
        return _VK_NOMES[chave]
    if len(chave) == 1 and chave.isalnum():
        return ord(chave.upper())
    raise ErroEntrada(f"tecla sem código virtual conhecido: {nome!r}")


if sys.platform == "win32":
    _ULONG_PTR = ctypes.c_ulonglong if ctypes.sizeof(ctypes.c_void_p) == 8 \
        else ctypes.c_ulong

    class _MOUSEINPUT(ctypes.Structure):
        _fields_ = [("dx", ctypes.c_long), ("dy", ctypes.c_long),
                    ("mouseData", ctypes.c_ulong), ("dwFlags", ctypes.c_ulong),
                    ("time", ctypes.c_ulong), ("dwExtraInfo", _ULONG_PTR)]

    class _KEYBDINPUT(ctypes.Structure):
        _fields_ = [("wVk", ctypes.c_ushort), ("wScan", ctypes.c_ushort),
                    ("dwFlags", ctypes.c_ulong), ("time", ctypes.c_ulong),
                    ("dwExtraInfo", _ULONG_PTR)]

    class _INPUT_UNIAO(ctypes.Union):
        _fields_ = [("mi", _MOUSEINPUT), ("ki", _KEYBDINPUT)]

    class _INPUT(ctypes.Structure):
        _fields_ = [("type", ctypes.c_ulong), ("u", _INPUT_UNIAO)]


class InjetorWindows(Injetor):
    """Backend Windows: SendInput para mouse e teclado."""

    def __init__(self, largura: int = 0, altura: int = 0) -> None:
        if sys.platform != "win32":
            raise ErroPlataforma(
                "InjetorWindows só funciona no Windows; "
                f"plataforma atual: {sys.platform}")
        self._user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        if largura <= 0 or altura <= 0:
            largura = int(self._user32.GetSystemMetrics(0)) or 1920
            altura = int(self._user32.GetSystemMetrics(1)) or 1080
        self._largura = largura
        self._altura = altura

    # -- envio base ---------------------------------------------------

    def _enviar_mouse(self, dx: int, dy: int, dados: int, flags: int) -> None:
        ev = _INPUT(type=0, u=_INPUT_UNIAO(mi=_MOUSEINPUT(
            dx, dy, dados, flags, 0, 0)))
        self._enviar(ev)

    def _enviar_tecla(self, vk: int, flags: int) -> None:
        ev = _INPUT(type=1, u=_INPUT_UNIAO(ki=_KEYBDINPUT(
            vk, 0, flags, 0, 0)))
        self._enviar(ev)

    def _enviar(self, ev) -> None:
        enviados = self._user32.SendInput(1, ctypes.byref(ev),
                                          ctypes.sizeof(_INPUT))
        if enviados != 1:
            raise ErroEntrada("SendInput recusou o evento de entrada")

    # -- interface ------------------------------------------------------

    def mover_absoluto(self, x: int, y: int) -> None:
        # SendInput absoluto usa coordenadas normalizadas 0..65535.
        nx = round(max(0, min(self._largura - 1, x)) * 65535
                   / max(1, self._largura - 1))
        ny = round(max(0, min(self._altura - 1, y)) * 65535
                   / max(1, self._altura - 1))
        self._enviar_mouse(nx, ny, 0, _FLAG_MOVER | _FLAG_ABSOLUTO)

    def mover_relativo(self, dx: int, dy: int) -> None:
        self._enviar_mouse(int(dx), int(dy), 0, _FLAG_MOVER)

    def botao(self, botao: str, apertado: bool) -> None:
        if botao not in _BOTOES:
            raise ErroEntrada(f"botão de mouse desconhecido: {botao!r}")
        descer, subir = _BOTOES[botao]
        self._enviar_mouse(0, 0, 0, descer if apertado else subir)

    def rolar(self, vertical: int, horizontal: int) -> None:
        if vertical:
            self._enviar_mouse(0, 0, int(vertical) * _PASSO_RODA,
                               _FLAG_RODAR_V)
        if horizontal:
            self._enviar_mouse(0, 0, int(horizontal) * _PASSO_RODA,
                               _FLAG_RODAR_H)

    def tecla(self, nome: str, apertada: bool) -> None:
        vk = _codigo_virtual(nome)
        self._enviar_tecla(vk, 0 if apertada else 0x0002)  # KEYUP=0x0002

    def texto(self, texto: str) -> None:
        # Texto vai como eventos Unicode (KEYEVENTF_UNICODE), um par
        # apertar/soltar por unidade UTF-16.
        for ch in str(texto):
            for apertada in (True, False):
                flags = 0x0004 | (0 if apertada else 0x0002)
                ev = _INPUT(type=1, u=_INPUT_UNIAO(ki=_KEYBDINPUT(
                    0, ord(ch), flags, 0, 0)))
                self._enviar(ev)

    def estado_tecla(self, nome: str) -> bool:
        vk = _codigo_virtual(nome)
        if nome.strip().lower() in TRAVAS_VK:
            return bool(self._user32.GetKeyState(vk) & 0x0001)
        return bool(self._user32.GetAsyncKeyState(vk) & 0x8000)
