"""Injeção de entrada no Windows via SendInput — Virtux Desk recriado.

Código novo, escrito do zero com ``ctypes`` e biblioteca padrão apenas,
a partir da especificação de comportamento em
``branding/ESPEC-RECRIACAO-03-sessao-midia.md`` (seção 4 e adendo A9/A10):
no Windows a injeção é feita pela API SendInput, atrás da interface
``Injetor`` de ``vd_injecao.py``.

Regras do adendo implementadas aqui:

- **Teclado por scancode (A9.1):** o VK é convertido pra scancode por
  ``MapVirtualKeyExW`` (MAPVK_VK_TO_VSC_EX) no layout do host e o
  evento sai com ``KEYEVENTF_SCANCODE`` e ``wVk = 0``. Teclas das
  famílias E0/E1 (conjunto ``TECLAS_ESTENDIDAS``) levam também
  ``KEYEVENTF_EXTENDEDKEY``; sem a flag, a estendida vira a gêmea não
  estendida, o que é erro.
- **Modificadores L/R distintos (A9.1.3):** ctrl/alt/shift/meta têm
  nomes por lado (``ctrl_esq``/``ctrl_dir`` etc., VK_L*/VK_R* reais);
  o nome genérico continua como alias do esquerdo. AltGr NÃO é um VK:
  é o par ctrl_esq+alt_dir, tratado no ``ServicoEntrada``.
- **Mouse absoluto na área virtual (A10.2):** a normalização
  0..65535 é sobre a área virtual inteira (origem pode ser negativa,
  SM_XVIRTUALSCREEN etc.), com ``MOUSEEVENTF_VIRTUALDESK``.

Camada baixa injetável: ``InjetorWindows(camada=...)`` aceita uma
camada com ``mapear_codigo_virtual(vk, estendido) -> int``,
``enviar(evento: dict)``, ``area_virtual() -> (x, y, larg, alt)`` e
``estado(vk, trava) -> bool``. A camada padrão (``_CamadaCtypes``)
faz o SendInput/MapVirtualKeyExW de verdade via ctypes e só nasce
no Windows: sem camada injetada, instanciar fora do Windows levanta
``ErroPlataforma`` (falha fechado). Os testes usam a camada falsa e
conferem os flags/scan que SERIAM enviados.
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
    # genéricos = alias do esquerdo (A9.1.3)
    "ctrl": 0xA2, "control": 0xA2,
    "alt": 0xA4, "shift": 0xA0, "meta": 0x5B, "win": 0x5B,
    # lados nomeados: VK_L*/VK_R* reais
    "ctrl_esq": 0xA2, "ctrl_dir": 0xA3,
    "alt_esq": 0xA4, "alt_dir": 0xA5,
    "shift_esq": 0xA0, "shift_dir": 0xA1,
    "meta_esq": 0x5B, "meta_dir": 0x5C,
    "numlock": 0x90, "capslock": 0x14, "scrolllock": 0x91,
    "enter": 0x0D, "return": 0x0D, "numpad_enter": 0x0D,
    "esc": 0x1B, "escape": 0x1B,
    "espaco": 0x20, "space": 0x20, "tab": 0x09, "backspace": 0x08,
    "delete": 0x2E, "insert": 0x2D, "home": 0x24, "end": 0x23,
    "pageup": 0x21, "pagedown": 0x22, "printscreen": 0x2C,
    "seta_cima": 0x26, "seta_baixo": 0x28,
    "seta_esquerda": 0x25, "seta_direita": 0x27,
    "f1": 0x70, "f2": 0x71, "f3": 0x72, "f4": 0x73, "f5": 0x74,
    "f6": 0x75, "f7": 0x76, "f8": 0x77, "f9": 0x78, "f10": 0x79,
    "f11": 0x7A, "f12": 0x7B,
}

# Teclas estendidas (prefixo E0/E1 no scancode): levam
# KEYEVENTF_EXTENDEDKEY junto do KEYEVENTF_SCANCODE (A9.1.2).
TECLAS_ESTENDIDAS = frozenset({
    "seta_cima", "seta_baixo", "seta_esquerda", "seta_direita",
    "home", "end", "insert", "delete", "pageup", "pagedown",
    "ctrl_dir", "alt_dir", "meta_dir", "numpad_enter", "printscreen",
})

_BOTOES = {  # botao -> (flag apertar, flag soltar)
    "esquerdo": (0x0002, 0x0004),
    "meio": (0x0020, 0x0040),
    "direito": (0x0008, 0x0010),
}

_FLAG_MOVER = 0x0001          # MOUSEEVENTF_MOVE
_FLAG_ABSOLUTO = 0x8000       # MOUSEEVENTF_ABSOLUTE
_FLAG_VIRTUALDESK = 0x4000    # MOUSEEVENTF_VIRTUALDESK
_FLAG_RODAR_V = 0x0800
_FLAG_RODAR_H = 0x01000
_PASSO_RODA = 120  # WHEEL_DELTA: um "passo" de roda por evento nosso

KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
KEYEVENTF_SCANCODE = 0x0008
MAPVK_VK_TO_VSC_EX = 4

SM_XVIRTUALSCREEN = 76
SM_YVIRTUALSCREEN = 77
SM_CXVIRTUALSCREEN = 78
SM_CYVIRTUALSCREEN = 79

# Travas cujo estado se lê pelo bit de alternância do GetKeyState.
TRAVAS_VK = ("numlock", "capslock", "scrolllock")


def _nome(nome: str) -> str:
    return (nome or "").strip().lower()


def _codigo_virtual(nome: str) -> int:
    chave = _nome(nome)
    if chave in _VK_NOMES:
        return _VK_NOMES[chave]
    if len(chave) == 1 and chave.isalnum():
        return ord(chave.upper())
    raise ErroEntrada(f"tecla sem código virtual conhecido: {nome!r}")


def _eh_estendida(nome: str) -> bool:
    return _nome(nome) in TECLAS_ESTENDIDAS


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


class _CamadaCtypes:
    """Camada baixa real: SendInput/MapVirtualKeyExW via ctypes.

    Só nasce no Windows; fora dele levanta ``ErroPlataforma``.
    """

    def __init__(self) -> None:
        if sys.platform != "win32":
            raise ErroPlataforma(
                "InjetorWindows só funciona no Windows; "
                f"plataforma atual: {sys.platform}")
        self._user32 = ctypes.windll.user32  # type: ignore[attr-defined]

    def mapear_codigo_virtual(self, vk: int, estendido: bool = False) -> int:
        """VK -> scancode no layout do host (MapVirtualKeyExW).

        Com MAPVK_VK_TO_VSC_EX, teclas estendidas voltam com o byte
        alto em 0xE0/0xE1; quem chama separa o byte baixo pro wScan e
        usa a flag EXTENDEDKEY. ``estendido`` fica na assinatura pra
        camada ser trocável; o _EX já distingue os lados sozinho.
        """
        layout = self._user32.GetKeyboardLayout(0)
        return int(self._user32.MapVirtualKeyExW(
            int(vk), MAPVK_VK_TO_VSC_EX, layout))

    def area_virtual(self) -> tuple:
        """(origem_x, origem_y, largura, altura) da área virtual."""
        m = self._user32.GetSystemMetrics
        return (int(m(SM_XVIRTUALSCREEN)), int(m(SM_YVIRTUALSCREEN)),
                int(m(SM_CXVIRTUALSCREEN)), int(m(SM_CYVIRTUALSCREEN)))

    def estado(self, vk: int, trava: bool = False) -> bool:
        if trava:
            return bool(self._user32.GetKeyState(vk) & 0x0001)
        return bool(self._user32.GetAsyncKeyState(vk) & 0x8000)

    def enviar(self, evento: dict) -> None:
        if evento["tipo"] == "mouse":
            ev = _INPUT(type=0, u=_INPUT_UNIAO(mi=_MOUSEINPUT(
                evento["dx"], evento["dy"], evento["dados"],
                evento["flags"], 0, 0)))
        else:
            ev = _INPUT(type=1, u=_INPUT_UNIAO(ki=_KEYBDINPUT(
                evento["wVk"], evento["wScan"], evento["flags"], 0, 0)))
        enviados = self._user32.SendInput(1, ctypes.byref(ev),
                                          ctypes.sizeof(_INPUT))
        if enviados != 1:
            raise ErroEntrada("SendInput recusou o evento de entrada")


class InjetorWindows(Injetor):
    """Backend Windows: SendInput para mouse e teclado."""

    def __init__(self, camada=None, largura: int = 0, altura: int = 0,
                 area_virtual=None) -> None:
        if camada is None:
            camada = _CamadaCtypes()  # levanta ErroPlataforma fora do Win
        self._camada = camada
        # Área virtual injetável: origem pode ser negativa (monitor
        # secundário à esquerda/acima). Sem área explícita, pergunta
        # à camada; sem resposta, cai pra largura/altura primários.
        area = area_virtual
        if area is None and callable(getattr(camada, "area_virtual", None)):
            try:
                area = camada.area_virtual()
            except Exception:
                area = None
        if area is not None:
            ax, ay, aw, ah = (int(v) for v in area)
            if aw <= 0 or ah <= 0:
                raise ErroEntrada("área virtual com tamanho inválido")
            self._area_virtual = (ax, ay, aw, ah)
        else:
            w = int(largura) or 1920
            h = int(altura) or 1080
            self._area_virtual = (0, 0, w, h)
        self._largura = self._area_virtual[2]
        self._altura = self._area_virtual[3]

    # -- envio base ---------------------------------------------------

    def _enviar_mouse(self, dx: int, dy: int, dados: int, flags: int) -> None:
        self._camada.enviar({"tipo": "mouse", "dx": int(dx), "dy": int(dy),
                             "dados": int(dados), "flags": int(flags)})

    def _enviar_tecla(self, nome: str, apertada: bool) -> None:
        """Tecla por scancode: wVk=0, wScan do MapVirtualKeyExW e
        EXTENDEDKEY pras estendidas (A9.1)."""
        vk = _codigo_virtual(nome)
        estendida = _eh_estendida(nome)
        bruto = int(self._camada.mapear_codigo_virtual(vk, estendida))
        if bruto == 0:
            raise ErroEntrada(
                f"MapVirtualKeyExW sem scancode pra tecla: {nome!r}")
        # Retorno _EX de estendida traz 0xE0xx/0xE1xx: wScan é o byte
        # baixo e a distinção vai na flag EXTENDEDKEY.
        w_scan = bruto & 0xFF if bruto > 0xFF else bruto
        flags = KEYEVENTF_SCANCODE
        if estendida:
            flags |= KEYEVENTF_EXTENDEDKEY
        if not apertada:
            flags |= KEYEVENTF_KEYUP
        self._camada.enviar({"tipo": "teclado", "wVk": 0, "wScan": w_scan,
                             "flags": flags})

    # -- interface ------------------------------------------------------

    def mover_absoluto(self, x: int, y: int) -> None:
        # SendInput absoluto usa coordenadas normalizadas 0..65535
        # sobre a ÁREA VIRTUAL inteira (origem pode ser negativa).
        ax, ay, aw, ah = self._area_virtual
        px = min(max(int(x), ax), ax + aw - 1)
        py = min(max(int(y), ay), ay + ah - 1)
        nx = round((px - ax) * 65535 / max(1, aw - 1)) if aw > 1 else 0
        ny = round((py - ay) * 65535 / max(1, ah - 1)) if ah > 1 else 0
        nx = max(0, min(65535, nx))
        ny = max(0, min(65535, ny))
        self._enviar_mouse(nx, ny, 0,
                           _FLAG_MOVER | _FLAG_ABSOLUTO | _FLAG_VIRTUALDESK)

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
        self._enviar_tecla(nome, bool(apertada))

    def texto(self, texto: str) -> None:
        # Texto vai como eventos Unicode (KEYEVENTF_UNICODE), um par
        # apertar/soltar por unidade UTF-16 (pares de surrogates pra
        # fora do BMP: nada é truncado pra 16 bits nem partido).
        dados = str(texto).encode("utf-16-le")
        for i in range(0, len(dados), 2):
            unidade = dados[i] | (dados[i + 1] << 8)
            for apertada in (True, False):
                flags = KEYEVENTF_UNICODE | (0 if apertada else KEYEVENTF_KEYUP)
                self._camada.enviar({"tipo": "teclado", "wVk": 0,
                                     "wScan": unidade, "flags": flags})

    def estado_tecla(self, nome: str) -> bool:
        vk = _codigo_virtual(nome)
        return bool(self._camada.estado(vk, _nome(nome) in TRAVAS_VK))
