"""Backends de injecao macOS/Linux/Android — Virtux Desk recriado.

Codigo novo, original, biblioteca padrao apenas, a partir da
ESPEC-RECRIACAO-03 secao 4: cada plataforma entra atras da mesma
interface ``Injetor`` de ``vd_injecao.py``, com a camada baixa
injetavel (nos testes, uma camada falsa; na maquina real, a ponte
nativa da plataforma). Sem camada baixa, o backend nasce falhando
fechado: nada e fingido como injetado.

- macOS: CGEvent (mover/botao/rolagem/tecla/texto por codigo virtual).
- Linux X11: XTest (fake input por keycode X).
- Linux Wayland: uinput (dispositivo virtual, codigos evdev).
- Android: servico de acessibilidade (gestos e texto; tecla fisica
  nao existe nesse caminho e e recusada, nao fingida).

Tabelas de teclas (A9, adendo): valores publicos documentados, nada
inventado.

- macOS: ``kVK_*`` ANSI do Carbon/HIToolbox (Events.h).
- Linux: ``KEY_*`` do evdev (linux/input-event-codes.h), usados
  direto pelo uinput/Wayland.
- X11: keycode X = codigo evdev + 8, o deslocamento documentado do
  servidor X (a tabela X11 e DERIVADA da evdev por essa regra, nao
  uma segunda tabela digitada a mao).

Tecla sem valor publico conhecido numa plataforma fica FORA da
tabela dessa plataforma e falha fechado com erro nomeado, em vez de
receber um numero chutado.

Estado de tecla POSIX e SOMBRA: sem camada nativa real,
``estado_tecla`` devolve apenas o registro local do que este
injetor apertou/soltou (``estado_real_disponivel = False``). A
sincronia de modificadores no POSIX NAO detecta divergencia do
host (tecla apertada por outro meio) ate existir camada nativa.
"""
from __future__ import annotations
import sys
if __package__ in (None, ""):
    from vd_injecao import ErroEntrada, Injetor
else:
    from .vd_injecao import ErroEntrada, Injetor

class ErroPlataforma(RuntimeError):
    """Backend usado na plataforma errada."""

# --- macOS: kVK ANSI (Events.h) -------------------------------------
_TECLAS_MACOS = {
    # letras ANSI
    "a": 0, "s": 1, "d": 2, "f": 3, "h": 4, "g": 5, "z": 6, "x": 7,
    "c": 8, "v": 9, "b": 11, "q": 12, "w": 13, "e": 14, "r": 15,
    "y": 16, "t": 17, "o": 31, "u": 32, "i": 34, "p": 35, "l": 37,
    "j": 38, "k": 40, "n": 44, "m": 45,
    # digitos ANSI
    "1": 18, "2": 19, "3": 20, "4": 21, "6": 22, "5": 23, "9": 25,
    "7": 26, "8": 28, "0": 29,
    # especiais
    "enter": 36, "return": 36, "tab": 48, "espaco": 49, "space": 49,
    "backspace": 51, "esc": 53, "escape": 53, "delete": 117,
    "home": 115, "end": 119, "pageup": 116, "pagedown": 121,
    "seta_cima": 126, "seta_baixo": 125,
    "seta_esquerda": 123, "seta_direita": 124,
    "capslock": 57,
    "ctrl": 59, "control": 59, "ctrl_esq": 59, "ctrl_dir": 62,
    "alt": 58, "alt_esq": 58, "alt_dir": 61,
    "shift": 56, "shift_esq": 56, "shift_dir": 60,
    "meta": 55, "win": 55, "meta_esq": 55, "meta_dir": 54,
    "f1": 122, "f2": 120, "f3": 99, "f4": 118, "f5": 96, "f6": 97,
    "f7": 98, "f8": 100, "f9": 101, "f10": 109, "f11": 103,
    "f12": 111, "numpad_enter": 76,
    # sem kVK publico direto: numlock, scrolllock, insert, printscreen
    # ficam fora de proposito (falha fechado nomeado).
}

# --- Linux: KEY_* evdev (linux/input-event-codes.h) ------------------
_TECLAS_EVDEV = {
    # digitos (linha de numeros)
    "1": 2, "2": 3, "3": 4, "4": 5, "5": 6, "6": 7, "7": 8, "8": 9,
    "9": 10, "0": 11,
    # letras
    "q": 16, "w": 17, "e": 18, "r": 19, "t": 20, "y": 21, "u": 22,
    "i": 23, "o": 24, "p": 25, "a": 30, "s": 31, "d": 32, "f": 33,
    "g": 34, "h": 35, "j": 36, "k": 37, "l": 38, "z": 44, "x": 45,
    "c": 46, "v": 47, "b": 48, "n": 49, "m": 50,
    # especiais
    "esc": 1, "escape": 1, "backspace": 14, "tab": 15,
    "enter": 28, "return": 28, "espaco": 57, "space": 57,
    "capslock": 58, "numlock": 69, "scrolllock": 70,
    "home": 102, "end": 107, "pageup": 104, "pagedown": 109,
    "insert": 110, "delete": 111, "printscreen": 99,
    "seta_cima": 103, "seta_baixo": 108,
    "seta_esquerda": 105, "seta_direita": 106,
    "ctrl": 29, "control": 29, "ctrl_esq": 29, "ctrl_dir": 97,
    "alt": 56, "alt_esq": 56, "alt_dir": 100,
    "shift": 42, "shift_esq": 42, "shift_dir": 54,
    "meta": 125, "win": 125, "meta_esq": 125, "meta_dir": 126,
    "f1": 59, "f2": 60, "f3": 61, "f4": 62, "f5": 63, "f6": 64,
    "f7": 65, "f8": 66, "f9": 67, "f10": 68, "f11": 87, "f12": 88,
    "numpad_enter": 96,
}

# --- X11: keycode X = evdev + 8 (deslocamento documentado do X) -----
_TECLAS_X11 = {nome: codigo + 8 for nome, codigo in _TECLAS_EVDEV.items()}

_BOTOES = ("esquerdo", "meio", "direito")

class _Base(Injetor):
    """Base comum dos backends POSIX/Android: guarda de plataforma,
    posicao presa na tela e envio pela camada baixa injetavel.

    ``estado_real_disponivel = False``: o estado de tecla aqui e
    sombra local, nao leitura do host (ver docstring do modulo).
    """
    plataforma = ""
    tabela: dict = {}
    estado_real_disponivel = False

    def __init__(self, camada=None, largura=1920, altura=1080, plataforma_atual=None):
        atual = plataforma_atual if plataforma_atual is not None else sys.platform
        if self.plataforma == "darwin" and atual != "darwin":
            raise ErroPlataforma(f"backend macOS so no macOS; atual: {atual}")
        if self.plataforma in ("x11", "wayland") and not str(atual).startswith("linux"):
            raise ErroPlataforma(f"backend {self.plataforma} so no Linux; atual: {atual}")
        if self.plataforma == "android" and atual != "android":
            raise ErroPlataforma(f"backend Android so no Android; atual: {atual}")
        if largura <= 0 or altura <= 0:
            raise ErroEntrada("dimensoes invalidas")
        self._camada = camada
        self._largura = int(largura)
        self._altura = int(altura)
        self._x = 0
        self._y = 0
        self._estado = {}

    def _codigo(self, nome):
        """Codigo da tecla na tabela DESTA plataforma; desconhecida
        ou sem valor publico nela levanta ErroEntrada (falha fechado)."""
        c = (nome or "").strip().lower()
        if c in self.tabela:
            return self.tabela[c]
        raise ErroEntrada(f"tecla sem codigo conhecido neste backend: {nome!r}")

    def _enviar(self, tipo, **kw):
        if self._camada is None:
            raise ErroEntrada(f"camada_nativa_indisponivel:{self.plataforma}")
        fn = getattr(self._camada, "enviar", None)
        if not callable(fn):
            raise ErroEntrada("camada nativa sem enviar()")
        fn(tipo, **kw)

    def _presa(self, x, y):
        return max(0, min(self._largura - 1, int(x))), max(0, min(self._altura - 1, int(y)))

    def mover_absoluto(self, x, y):
        self._x, self._y = self._presa(x, y)
        self._enviar("mover", x=self._x, y=self._y, absoluto=True)

    def mover_relativo(self, dx, dy):
        self._x, self._y = self._presa(self._x + int(dx), self._y + int(dy))
        self._enviar("mover", x=self._x, y=self._y, absoluto=False, dx=int(dx), dy=int(dy))

    def botao(self, botao, apertado):
        if botao not in _BOTOES:
            raise ErroEntrada(f"botao desconhecido: {botao!r}")
        self._enviar("botao", botao=botao, apertado=bool(apertado))

    def rolar(self, vertical, horizontal):
        if vertical or horizontal:
            self._enviar("rolar", vertical=int(vertical), horizontal=int(horizontal))

    def tecla(self, nome, apertada):
        cod = self._codigo(nome)
        self._estado[(nome or "").strip().lower()] = bool(apertada)
        self._enviar("tecla", codigo=cod, apertada=bool(apertada))

    def texto(self, texto):
        for ch in str(texto):
            self._enviar("texto", caractere=ch)

    def estado_tecla(self, nome):
        """SOMBRA local: devolve so o que este injetor registrou.

        Nao le o host: a sincronia POSIX nao detecta divergencia
        real do host ate existir camada nativa de leitura
        (``estado_real_disponivel = False``).
        """
        return bool(self._estado.get((nome or "").strip().lower(), False))

class InjetorMacOS(_Base):
    """macOS via CGEvent, atras da camada baixa injetavel."""
    plataforma = "darwin"
    tabela = _TECLAS_MACOS

class InjetorX11(_Base):
    """Linux X11 via XTest, atras da camada baixa injetavel."""
    plataforma = "x11"
    tabela = _TECLAS_X11

class InjetorWayland(_Base):
    """Linux Wayland via uinput, atras da camada baixa injetavel."""
    plataforma = "wayland"
    tabela = _TECLAS_EVDEV

class InjetorAndroid(_Base):
    """Android via servico de acessibilidade: gestos e texto.
    Tecla fisica nao existe nesse caminho e e recusada."""
    plataforma = "android"
    tabela = {}
    def tecla(self, nome, apertada):
        raise ErroEntrada("android_acessibilidade_sem_tecla_fisica")

def fabrica_para(plataforma, camada=None, **kw):
    """Devolve o injetor da plataforma pedida; desconhecida e recusada."""
    mapa = {"darwin": InjetorMacOS, "macos": InjetorMacOS, "x11": InjetorX11,
            "wayland": InjetorWayland, "android": InjetorAndroid}
    cls = mapa.get(str(plataforma).strip().lower())
    if cls is None:
        raise ErroEntrada(f"plataforma sem backend de injecao: {plataforma!r}")
    return cls(camada=camada, **kw)
