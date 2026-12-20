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
"""
from __future__ import annotations
import sys
if __package__ in (None, ""):
    from vd_injecao import ErroEntrada, Injetor
else:
    from .vd_injecao import ErroEntrada, Injetor

class ErroPlataforma(RuntimeError):
    """Backend usado na plataforma errada."""

_TECLAS = {
 "ctrl":1,"control":1,"alt":2,"shift":3,"meta":4,"enter":10,"return":10,
 "esc":11,"escape":11,"espaco":12,"space":12,"tab":13,"backspace":14,
 "delete":15,"insert":16,"home":17,"end":18,"pageup":19,"pagedown":20,
 "seta_cima":21,"seta_baixo":22,"seta_esquerda":23,"seta_direita":24,
 "numlock":25,"capslock":26,"scrolllock":27,
}
_TECLAS.update({f"f{i}": 40+i for i in range(1,13)})
_BOTOES = ("esquerdo","meio","direito")

def _codigo(nome):
    """Codigo interno da tecla pelo nome; desconhecida levanta ErroEntrada."""
    c=(nome or "").strip().lower()
    if c in _TECLAS: return _TECLAS[c]
    if len(c)==1 and c.isalnum(): return 100+ord(c.upper())
    raise ErroEntrada(f"tecla sem codigo conhecido neste backend: {nome!r}")

class _Base(Injetor):
    """Base comum dos backends POSIX/Android: guarda de plataforma,
    posicao presa na tela e envio pela camada baixa injetavel."""
    plataforma=""
    def __init__(self, camada=None, largura=1920, altura=1080, plataforma_atual=None):
        atual = plataforma_atual if plataforma_atual is not None else sys.platform
        if self.plataforma=="darwin" and atual!="darwin":
            raise ErroPlataforma(f"backend macOS so no macOS; atual: {atual}")
        if self.plataforma in ("x11","wayland") and not str(atual).startswith("linux"):
            raise ErroPlataforma(f"backend {self.plataforma} so no Linux; atual: {atual}")
        if self.plataforma=="android" and atual!="android":
            raise ErroPlataforma(f"backend Android so no Android; atual: {atual}")
        if largura<=0 or altura<=0: raise ErroEntrada("dimensoes invalidas")
        self._camada=camada; self._largura=int(largura); self._altura=int(altura)
        self._x=0; self._y=0; self._estado={}
    def _enviar(self, tipo, **kw):
        if self._camada is None:
            raise ErroEntrada(f"camada_nativa_indisponivel:{self.plataforma}")
        fn=getattr(self._camada,"enviar",None)
        if not callable(fn): raise ErroEntrada("camada nativa sem enviar()")
        fn(tipo, **kw)
    def _presa(self,x,y):
        return max(0,min(self._largura-1,int(x))), max(0,min(self._altura-1,int(y)))
    def mover_absoluto(self,x,y):
        self._x,self._y=self._presa(x,y); self._enviar("mover",x=self._x,y=self._y,absoluto=True)
    def mover_relativo(self,dx,dy):
        self._x,self._y=self._presa(self._x+int(dx),self._y+int(dy))
        self._enviar("mover",x=self._x,y=self._y,absoluto=False,dx=int(dx),dy=int(dy))
    def botao(self,botao,apertado):
        if botao not in _BOTOES: raise ErroEntrada(f"botao desconhecido: {botao!r}")
        self._enviar("botao",botao=botao,apertado=bool(apertado))
    def rolar(self,vertical,horizontal):
        if vertical or horizontal: self._enviar("rolar",vertical=int(vertical),horizontal=int(horizontal))
    def tecla(self,nome,apertada):
        cod=_codigo(nome); self._estado[(nome or "").strip().lower()]=bool(apertada)
        self._enviar("tecla",codigo=cod,apertada=bool(apertada))
    def texto(self,texto):
        for ch in str(texto): self._enviar("texto",caractere=ch)
    def estado_tecla(self,nome):
        return bool(self._estado.get((nome or "").strip().lower(),False))

class InjetorMacOS(_Base):
    """macOS via CGEvent, atras da camada baixa injetavel."""
    plataforma="darwin"
class InjetorX11(_Base):
    """Linux X11 via XTest, atras da camada baixa injetavel."""
    plataforma="x11"
class InjetorWayland(_Base):
    """Linux Wayland via uinput, atras da camada baixa injetavel."""
    plataforma="wayland"
class InjetorAndroid(_Base):
    """Android via servico de acessibilidade: gestos e texto.
    Tecla fisica nao existe nesse caminho e e recusada."""
    plataforma="android"
    def tecla(self,nome,apertada):
        raise ErroEntrada("android_acessibilidade_sem_tecla_fisica")

def fabrica_para(plataforma, camada=None, **kw):
    """Devolve o injetor da plataforma pedida; desconhecida e recusada."""
    mapa={"darwin":InjetorMacOS,"macos":InjetorMacOS,"x11":InjetorX11,
          "wayland":InjetorWayland,"android":InjetorAndroid}
    cls=mapa.get(str(plataforma).strip().lower())
    if cls is None: raise ErroEntrada(f"plataforma sem backend de injecao: {plataforma!r}")
    return cls(camada=camada, **kw)
