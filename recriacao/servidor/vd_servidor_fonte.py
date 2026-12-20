#!/usr/bin/env python3
"""Virtux Desk — fonte de captura real pra bomba de quadros (recriada).

Codigo novo e original, em Python puro (biblioteca padrao), escrito a
partir das especificacoes branding/ESPEC-RECRIACAO-03-sessao-midia.md
(§3 e §6) e ESPEC-RECRIACAO-01-arquitetura.md (§3.2). E a peca que
faltava entre a captura de verdade e a BombaQuadros: a bomba ja aceita
qualquer fonte com capturar(), mas nada ligava o backend real nela,
com ciclo de vida, recorte de monitor e falha fechada.

Ideia das referencias atuais de captura (Trame/OBS): no Windows o
caminho rapido e DXGI Desktop Duplication e o GDI BitBlt e a queda
universal quando a duplicacao nao esta disponivel. Nesta recriacao o
backend GDI ja existe (vd_captura_windows.CapturaGDIWindows); este
modulo NAO reimplementa captura nenhuma — ele liga um backend real
atras da fabrica injetavel, na ordem pedida, e entrega pra bomba um
contrato unico. Um backend DXGI futuro entra pela mesma fabrica, sem
a bomba mudar.

O que este modulo faz:

- fabrica injetavel: lista ordenada de fabricas (callables sem
  argumentos devolvendo um backend com dimensoes()/capturar(), e
  fechar() opcional). Tenta na ordem; a primeira que abrir vale e o
  nome dela fica em resumo(). Se todas falharem, a construcao levanta
  ErroFonte com os motivos por nome (sem dado sensivel) — falha
  fechada, nenhuma fonte fantasma;
- fabricas padrao, nesta ordem: `fabrica_dxgi_windows()` (o caminho
  rapido, vd_captura_dxgi_windows) e `fabrica_gdi_windows()` (a
  queda universal). Cada uma importa o backend de forma tardia
  (sys.path da pasta irma captura/ quando preciso); fora do Windows
  a ErroPlataforma do backend vira falha daquela fabrica e a
  proxima e tentada, nao da importacao deste modulo;
- recorte opcional (x, y, largura, altura): corta o quadro BGRA
  respeitando o stride, pra servir um monitor/regiao da tela virtual;
  recorte que nao intersecta o quadro e recusado na hora, e recorte
  maior que o quadro e cortado na borda (como janela fora da tela);
- capturar() valida o retorno do backend (objeto com largura/altura/
  dados/stride coerentes, ou dict largura/altura/pixels); quadro
  invalido conta `invalidos` e levanta ErroFonte, pra bomba contar
  captura_falhou — nunca entrega quadro torto pro codificador;
- fechar() idempotente: fecha o backend uma vez so, marca fechada e
  capturar() depois disso levanta ErroFonte('fonte_fechada');
  funciona como gerenciador de contexto;
- contadores em resumo(): capturados, invalidos, falhas, nome do
  backend ativo, dimensoes atuais (pelo backend, sem capturar) e
  fechada. Nenhum pixel, quadro ou segredo e guardado ou logado.

O que ele NAO faz: nao captura por conta propria, nao codifica,
nao publica e nao abre transporte.

Uso:
    fonte = FonteCapturaReal()              # DXGI primeiro, GDI de queda
    bomba = BombaQuadros(fonte, codificador, servidor.publicar_quadro)
    ...
    fonte.fechar()
"""

import sys


class ErroFonte(RuntimeError):
    """Falha fechada da fonte: sem backend, fechada ou quadro invalido."""


def fabrica_dxgi_windows():
    """Abre o backend DXGI real; importa de forma tardia e local."""
    try:
        from vd_captura_dxgi_windows import CapturaDXGIWindows
    except ImportError:
        import os
        base = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "..", "captura")
        if os.path.isdir(base) and base not in sys.path:
            sys.path.insert(0, base)
        from vd_captura_dxgi_windows import CapturaDXGIWindows
    return CapturaDXGIWindows()


def fabrica_gdi_windows():
    """Abre o backend GDI real; importa de forma tardia e local."""
    try:
        from vd_captura_windows import CapturaGDIWindows
    except ImportError:
        import os
        base = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "..", "captura")
        if os.path.isdir(base) and base not in sys.path:
            sys.path.insert(0, base)
        from vd_captura_windows import CapturaGDIWindows
    return CapturaGDIWindows()


def _dimensoes_de(backend):
    fn = getattr(backend, "dimensoes", None)
    if callable(fn):
        try:
            d = fn()
            return (int(d[0]), int(d[1]))
        except Exception:
            return None
    return None


def _extrair(quadro):
    """(largura, altura, dados, stride) ou None se invalido."""
    if quadro is None:
        return None
    if isinstance(quadro, dict):
        largura = quadro.get("largura", 0) or 0
        altura = quadro.get("altura", 0) or 0
        dados = quadro.get("pixels", quadro.get("dados"))
        stride = quadro.get("stride", 0) or 0
    else:
        largura = getattr(quadro, "largura", 0) or 0
        altura = getattr(quadro, "altura", 0) or 0
        dados = getattr(quadro, "dados", None)
        stride = getattr(quadro, "stride", 0) or 0
    if not (isinstance(largura, int) and isinstance(altura, int)):
        return None
    if largura <= 0 or altura <= 0:
        return None
    if isinstance(dados, (bytearray, memoryview)):
        dados = bytes(dados)
    if not isinstance(dados, bytes):
        return None
    if not stride:
        stride = largura * 4
    if stride < largura * 4 or len(dados) < stride * altura:
        return None
    return (largura, altura, dados, stride)


def _recortar(ext, recorte):
    """Aplica o recorte (x, y, w, h) cortado na borda; None se fora."""
    largura, altura, dados, stride = ext
    x, y, w, h = recorte
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(largura, x + w), min(altura, y + h)
    if x1 <= x0 or y1 <= y0:
        return None
    linha = (x1 - x0) * 4
    partes = []
    for yy in range(y0, y1):
        ini = yy * stride + x0 * 4
        partes.append(dados[ini:ini + linha])
    return (x1 - x0, y1 - y0, b"".join(partes), linha)


class _QuadroSaida:
    __slots__ = ("largura", "altura", "dados", "stride")

    def __init__(self, largura, altura, dados, stride):
        self.largura = largura
        self.altura = altura
        self.dados = dados
        self.stride = stride


class FonteCapturaReal:
    def __init__(self, fabricas=None, recorte=None):
        if fabricas is None:
            fabricas = [("dxgi_windows", fabrica_dxgi_windows),
                        ("gdi_windows", fabrica_gdi_windows)]
        fabricas = list(fabricas)
        if not fabricas:
            raise ValueError("ao menos uma fabrica e obrigatoria")
        if recorte is not None:
            recorte = tuple(int(v) for v in recorte)
            if len(recorte) != 4 or recorte[2] <= 0 or recorte[3] <= 0:
                raise ValueError("recorte deve ser (x, y, largura>0, altura>0)")
        self._recorte = recorte
        self._backend = None
        self.backend_nome = None
        self.tentativas = {}
        erros = []
        for item in fabricas:
            if isinstance(item, (tuple, list)) and len(item) == 2:
                nome, fabrica = str(item[0]), item[1]
            else:
                nome, fabrica = getattr(item, "__name__", "fabrica"), item
            if not callable(fabrica):
                self.tentativas[nome] = "nao_chamavel"
                erros.append(nome)
                continue
            try:
                backend = fabrica()
            except Exception as exc:
                self.tentativas[nome] = type(exc).__name__
                erros.append(nome)
                continue
            if backend is None or not callable(getattr(backend, "capturar", None)):
                self.tentativas[nome] = "backend_invalido"
                erros.append(nome)
                continue
            self._backend = backend
            self.backend_nome = nome
            self.tentativas[nome] = "ok"
            break
        if self._backend is None:
            raise ErroFonte("nenhum backend de captura abriu: "
                            + ", ".join(erros))
        self._fechada = False
        self.capturados = 0
        self.invalidos = 0
        self.falhas = 0
        self.ultimo_erro = None

    def dimensoes(self):
        d = _dimensoes_de(self._backend)
        if d is None:
            return None
        if self._recorte is None:
            return d
        x, y, w, h = self._recorte
        return (max(0, min(w, d[0] - max(0, x))),
                max(0, min(h, d[1] - max(0, y))))

    def capturar(self):
        if self._fechada:
            self.ultimo_erro = "fonte_fechada"
            raise ErroFonte("fonte_fechada")
        try:
            quadro = self._backend.capturar()
        except Exception:
            self.falhas += 1
            self.ultimo_erro = "captura_falhou"
            raise
        ext = _extrair(quadro)
        if ext is None:
            self.invalidos += 1
            self.ultimo_erro = "quadro_invalido"
            raise ErroFonte("quadro_invalido")
        if self._recorte is not None:
            ext = _recortar(ext, self._recorte)
            if ext is None:
                self.invalidos += 1
                self.ultimo_erro = "recorte_fora_do_quadro"
                raise ErroFonte("recorte_fora_do_quadro")
        self.capturados += 1
        largura, altura, dados, stride = ext
        return _QuadroSaida(largura, altura, dados, stride)

    def fechar(self):
        if self._fechada:
            return
        self._fechada = True
        fechar = getattr(self._backend, "fechar", None)
        if callable(fechar):
            try:
                fechar()
            except Exception:
                self.ultimo_erro = "fechar_falhou"

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.fechar()

    def resumo(self):
        return {"backend": self.backend_nome,
                "tentativas": dict(self.tentativas),
                "dimensoes": self.dimensoes(),
                "recorte": self._recorte,
                "capturados": self.capturados,
                "invalidos": self.invalidos,
                "falhas": self.falhas,
                "ultimo_erro": self.ultimo_erro,
                "fechada": self._fechada}
