"""Backends de captura macOS/Linux — Virtux Desk recriado.

Codigo novo, original, biblioteca padrao apenas, a partir da
ESPEC-RECRIACAO-03 secao 3: cada plataforma entra atras da mesma
interface ``FonteQuadro`` de ``vd_captura.py``, com a camada baixa
injetavel (nos testes, uma camada falsa; na maquina real, a ponte
nativa da plataforma). Sem camada baixa, o backend nasce falhando
fechado: nenhum quadro e fingido.

- macOS: Quartz/CoreGraphics (CGDisplayStream / imagem do display);
  exige a permissao de gravacao de tela do sistema.
- Linux X11: XGetImage/XShmGetImage sobre a janela raiz (BGRA).
- Linux Wayland: portal xdg-desktop-portal ScreenCast + PipeWire;
  sem a sessao do portal autorizada pelo usuario, nada e capturado
  (o desenho do Wayland nao permite captura direta).

Sem quadro novo (tela parada no macOS/X11, portal sem frame), a
camada devolve None: o backend devolve o ultimo quadro bom, como o
DXGI faz no WAIT_TIMEOUT; sem nenhum quadro bom, falha fechado com
``quadro_nao_pronto``.
"""
from __future__ import annotations
import sys
if __package__ in (None, ""):
    from vd_captura import FonteQuadro, Quadro
else:
    from .vd_captura import FonteQuadro, Quadro

class ErroPlataforma(RuntimeError):
    """Backend usado na plataforma errada."""

class ErroCapturaPosix(RuntimeError):
    """Falha fechada de captura POSIX."""

def compactar_bgra(largura, altura, dados, pitch):
    """Remove o enchimento por linha (pitch) e devolve BGRA compacto."""
    if largura <= 0 or altura <= 0:
        raise ErroCapturaPosix("dimensoes invalidas")
    linha = int(largura) * 4
    pitch = int(pitch) if pitch else linha
    if pitch < linha:
        raise ErroCapturaPosix("pitch menor que a linha")
    if len(dados) < pitch * (int(altura) - 1) + linha:
        raise ErroCapturaPosix("dados menores que o quadro")
    if pitch == linha:
        return bytes(dados[: linha * int(altura)])
    out = bytearray(linha * int(altura))
    for y in range(int(altura)):
        out[y * linha:(y + 1) * linha] = dados[y * pitch:y * pitch + linha]
    return bytes(out)

class _Base(FonteQuadro):
    """Base comum: guarda de plataforma/sessao, camada baixa injetavel,
    ultimo quadro bom e fechar idempotente."""
    plataforma = ""
    sessao = ""
    def __init__(self, camada=None, plataforma_atual=None, sessao_atual=None):
        atual = plataforma_atual if plataforma_atual is not None else sys.platform
        if self.plataforma == "darwin" and atual != "darwin":
            raise ErroPlataforma(f"backend macOS so no macOS; atual: {atual}")
        if self.plataforma in ("x11", "wayland") and not str(atual).startswith("linux"):
            raise ErroPlataforma(f"backend {self.plataforma} so no Linux; atual: {atual}")
        if self.sessao:
            sessao = (sessao_atual or "").strip().lower()
            if sessao and sessao != self.sessao:
                raise ErroPlataforma(
                    f"backend {self.plataforma} exige sessao {self.sessao}; atual: {sessao}")
        self._camada = camada
        self._ultimo = None
        self._fechado = False
        self._capturas = 0
        self._repetidos = 0
    def _pedir(self):
        if self._fechado:
            raise ErroCapturaPosix("captura fechada")
        if self._camada is None:
            raise ErroCapturaPosix(f"camada_nativa_indisponivel:{self.plataforma}")
        fn = getattr(self._camada, "capturar", None)
        if not callable(fn):
            raise ErroCapturaPosix("camada nativa sem capturar()")
        return fn()
    def dimensoes(self):
        if self._ultimo is not None:
            return (self._ultimo.largura, self._ultimo.altura)
        bruto = self._pedir()
        if bruto is None:
            raise ErroCapturaPosix("quadro_nao_pronto")
        q = self._converter(bruto)
        self._ultimo = q
        return (q.largura, q.altura)
    def _converter(self, bruto):
        if not isinstance(bruto, dict):
            raise ErroCapturaPosix("camada devolveu quadro invalido")
        try:
            largura = int(bruto["largura"]); altura = int(bruto["altura"])
            dados = bytes(bruto["dados"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ErroCapturaPosix(f"quadro invalido da camada: {exc}") from exc
        pitch = int(bruto.get("pitch") or bruto.get("stride") or 0)
        compacto = compactar_bgra(largura, altura, dados, pitch)
        return Quadro(largura=largura, altura=altura, dados=compacto)
    def capturar(self):
        bruto = self._pedir()
        if bruto is None:
            if self._ultimo is None:
                raise ErroCapturaPosix("quadro_nao_pronto")
            self._repetidos += 1
            return self._ultimo
        q = self._converter(bruto)
        self._ultimo = q
        self._capturas += 1
        return q
    def fechar(self):
        if self._fechado:
            return
        self._fechado = True
        fn = getattr(self._camada, "fechar", None) if self._camada else None
        if callable(fn):
            fn()
    def __enter__(self):
        return self
    def __exit__(self, *exc):
        self.fechar()
    def resumo(self):
        return {"plataforma": self.plataforma, "capturas": self._capturas,
                "repetidos": self._repetidos, "fechado": self._fechado,
                "tem_quadro": self._ultimo is not None}

class CapturaMacOSQuartz(_Base):
    """macOS via Quartz/CoreGraphics, atras da camada baixa injetavel."""
    plataforma = "darwin"

class CapturaX11(_Base):
    """Linux X11 via XGetImage/XShm, atras da camada baixa injetavel."""
    plataforma = "x11"
    sessao = "x11"

class CapturaWaylandPortal(_Base):
    """Linux Wayland via portal ScreenCast + PipeWire.

    O portal so entrega quadros depois que o usuario autoriza a
    sessao no seletor do sistema; sem ``portal_autorizado`` a captura
    falha fechado antes de pedir qualquer quadro.
    """
    plataforma = "wayland"
    sessao = "wayland"
    def __init__(self, camada=None, portal_autorizado=False, **kw):
        super().__init__(camada=camada, **kw)
        self._portal_autorizado = bool(portal_autorizado)
    def autorizar_portal(self):
        self._portal_autorizado = True
    def _pedir(self):
        if not self._portal_autorizado:
            raise ErroCapturaPosix("portal_nao_autorizado")
        return super()._pedir()
    def resumo(self):
        r = super().resumo()
        r["portal_autorizado"] = self._portal_autorizado
        return r

def fabrica_captura_posix(plataforma, camada=None, **kw):
    """Devolve a fonte de captura da plataforma/sessao pedida;
    desconhecida e recusada."""
    mapa = {"darwin": CapturaMacOSQuartz, "macos": CapturaMacOSQuartz,
            "quartz": CapturaMacOSQuartz, "x11": CapturaX11,
            "wayland": CapturaWaylandPortal}
    cls = mapa.get(str(plataforma).strip().lower())
    if cls is None:
        raise ErroCapturaPosix(f"plataforma sem backend de captura: {plataforma!r}")
    return cls(camada=camada, **kw)
