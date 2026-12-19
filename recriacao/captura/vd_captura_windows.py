"""Backend de captura do Windows via GDI (BitBlt), usando só ctypes.

Código novo, escrito do zero. Este é o caminho de captura simples e
universal do Windows: funciona em qualquer sessão gráfica, sem
hardware específico. Na arquitetura da especificação (ESPEC-03), o
caminho principal no Windows é o DXGI Desktop Duplication e o GDI é a
queda quando o DXGI falha (troca de sessão, UAC, driver antigo); este
esqueleto entrega o caminho GDI completo e testável em estrutura.

Sem nenhuma biblioteca externa: tudo é chamada direta à API do Windows
(user32/gdi32) por ctypes.

Guarda de plataforma: importar o módulo é seguro em qualquer sistema
(útil para documentação e testes), mas INSTANCIAR ``CapturaGDIWindows``
fora do Windows levanta ``ErroPlataforma`` com mensagem clara.
"""

from __future__ import annotations

import sys

from vd_captura import BYTES_POR_PIXEL, FonteQuadro, Quadro


class ErroPlataforma(RuntimeError):
    """Levantado ao tentar usar o backend GDI fora do Windows."""


class ErroCaptura(RuntimeError):
    """Levantado quando uma chamada da API do Windows falha."""


# Constantes da API do Windows usadas aqui (valores públicos e estáveis).
SRCCOPY = 0x00CC0020          # BitBlt: copia a origem sem transformação
CAPTUREBLT = 0x40000000       # BitBlt: inclui janelas em camadas (layered)
DIB_RGB_COLORS = 0            # GetDIBits: tabela de cores em RGB
BI_RGB = 0                    # BITMAPINFOHEADER: sem compressão
SM_XVIRTUALSCREEN = 76        # GetSystemMetrics: origem X da tela virtual
SM_YVIRTUALSCREEN = 77        # GetSystemMetrics: origem Y da tela virtual
SM_CXVIRTUALSCREEN = 78       # GetSystemMetrics: largura da tela virtual
SM_CYVIRTUALSCREEN = 79       # GetSystemMetrics: altura da tela virtual


class CapturaGDIWindows(FonteQuadro):
    """Captura a tela virtual inteira (todos os monitores) via GDI.

    Uso típico::

        with CapturaGDIWindows() as fonte:
            largura, altura = fonte.dimensoes()
            quadro = fonte.capturar()

    Os recursos GDI (DC de tela, DC de memória, bitmap) são criados na
    abertura e liberados em ``fechar`` na ordem inversa. O bitmap é
    reutilizado entre capturas enquanto as dimensões não mudarem; se a
    resolução mudar no meio da sessão, ele é recriado.
    """

    def __init__(self) -> None:
        if sys.platform != "win32":
            raise ErroPlataforma(
                "CapturaGDIWindows só funciona no Windows "
                f"(plataforma atual: {sys.platform}). "
                "Use o backend da sua plataforma ou a FonteSimulada."
            )
        # Importação tardia: ctypes.windll só existe no Windows, e a
        # guarda acima garante que nunca chegamos aqui fora dele.
        import ctypes
        from ctypes import wintypes

        self._ctypes = ctypes
        self._wintypes = wintypes
        self._user32 = ctypes.windll.user32
        self._gdi32 = ctypes.windll.gdi32
        self._configurar_assinaturas()

        self._dc_tela = None        # HDC da tela (GetDC(None))
        self._dc_memoria = None     # HDC compatível, em memória
        self._bitmap = None         # HBITMAP onde o BitBlt desenha
        self._bitmap_anterior = None  # objeto que já estava no DC
        self._largura = 0
        self._altura = 0
        self._origem_x = 0
        self._origem_y = 0
        self._abrir()

    # ------------------------------------------------------------------
    # Assinaturas das funções: declarar argtypes/restype evita truncar
    # handles de 64 bits para int de 32, erro clássico de ctypes.
    # ------------------------------------------------------------------
    def _configurar_assinaturas(self) -> None:
        ctypes, wintypes = self._ctypes, self._wintypes
        HDC = wintypes.HDC
        HWND = wintypes.HWND
        HBITMAP = wintypes.HBITMAP
        HGDIOBJ = wintypes.HGDIOBJ

        self._user32.GetDC.argtypes = [HWND]
        self._user32.GetDC.restype = HDC
        self._user32.ReleaseDC.argtypes = [HWND, HDC]
        self._user32.ReleaseDC.restype = ctypes.c_int
        self._user32.GetSystemMetrics.argtypes = [ctypes.c_int]
        self._user32.GetSystemMetrics.restype = ctypes.c_int

        self._gdi32.CreateCompatibleDC.argtypes = [HDC]
        self._gdi32.CreateCompatibleDC.restype = HDC
        self._gdi32.CreateCompatibleBitmap.argtypes = [HDC, ctypes.c_int, ctypes.c_int]
        self._gdi32.CreateCompatibleBitmap.restype = HBITMAP
        self._gdi32.SelectObject.argtypes = [HDC, HGDIOBJ]
        self._gdi32.SelectObject.restype = HGDIOBJ
        self._gdi32.DeleteObject.argtypes = [HGDIOBJ]
        self._gdi32.DeleteObject.restype = wintypes.BOOL
        self._gdi32.DeleteDC.argtypes = [HDC]
        self._gdi32.DeleteDC.restype = wintypes.BOOL
        self._gdi32.BitBlt.argtypes = [
            HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
            HDC, ctypes.c_int, ctypes.c_int, wintypes.DWORD,
        ]
        self._gdi32.BitBlt.restype = wintypes.BOOL
        self._gdi32.GetDIBits.argtypes = [
            HDC, HBITMAP, ctypes.c_uint, ctypes.c_uint,
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint,
        ]
        self._gdi32.GetDIBits.restype = ctypes.c_int

    # ------------------------------------------------------------------
    # Ciclo de vida dos recursos GDI
    # ------------------------------------------------------------------
    def _medir_tela_virtual(self) -> tuple[int, int, int, int]:
        """Devolve (origem_x, origem_y, largura, altura) da tela virtual."""
        m = self._user32.GetSystemMetrics
        return (
            m(SM_XVIRTUALSCREEN),
            m(SM_YVIRTUALSCREEN),
            m(SM_CXVIRTUALSCREEN),
            m(SM_CYVIRTUALSCREEN),
        )

    def _abrir(self) -> None:
        self._dc_tela = self._user32.GetDC(None)
        if not self._dc_tela:
            raise ErroCaptura("GetDC devolveu 0: sem acesso à tela")
        self._dc_memoria = self._gdi32.CreateCompatibleDC(self._dc_tela)
        if not self._dc_memoria:
            self.fechar()
            raise ErroCaptura("CreateCompatibleDC falhou")
        self._recriar_bitmap()

    def _recriar_bitmap(self) -> None:
        """(Re)cria o bitmap de destino com o tamanho atual da tela."""
        if self._bitmap:
            # Antes de apagar o bitmap, devolve ao DC o objeto que
            # estava nele, senão o Windows recusa a exclusão.
            self._gdi32.SelectObject(self._dc_memoria, self._bitmap_anterior)
            self._gdi32.DeleteObject(self._bitmap)
            self._bitmap = None
        x, y, largura, altura = self._medir_tela_virtual()
        self._origem_x, self._origem_y = x, y
        self._largura, self._altura = largura, altura
        self._bitmap = self._gdi32.CreateCompatibleBitmap(
            self._dc_tela, largura, altura
        )
        if not self._bitmap:
            raise ErroCaptura("CreateCompatibleBitmap falhou")
        self._bitmap_anterior = self._gdi32.SelectObject(
            self._dc_memoria, self._bitmap
        )

    def fechar(self) -> None:
        """Libera todos os recursos GDI, na ordem inversa da criação."""
        if self._bitmap and self._dc_memoria:
            self._gdi32.SelectObject(self._dc_memoria, self._bitmap_anterior)
            self._gdi32.DeleteObject(self._bitmap)
            self._bitmap = None
        if self._dc_memoria:
            self._gdi32.DeleteDC(self._dc_memoria)
            self._dc_memoria = None
        if self._dc_tela:
            self._user32.ReleaseDC(None, self._dc_tela)
            self._dc_tela = None

    def __enter__(self) -> "CapturaGDIWindows":
        return self

    def __exit__(self, *exc) -> None:
        self.fechar()

    # ------------------------------------------------------------------
    # FonteQuadro
    # ------------------------------------------------------------------
    def dimensoes(self) -> tuple[int, int]:
        return (self._largura, self._altura)

    def capturar(self) -> Quadro:
        """Copia a tela para o bitmap e lê os pixels em BGRA.

        O GetDIBits é chamado com altura negativa no cabeçalho, o que
        pede as linhas de cima para baixo (top-down), o mesmo sentido
        que o restante do pipeline usa, sem precisar inverter depois.
        """
        if not self._dc_tela:
            raise ErroCaptura("captura já foi fechada")

        # Se a resolução mudou desde a abertura, o bitmap não serve.
        _, _, largura, altura = self._medir_tela_virtual()
        if (largura, altura) != (self._largura, self._altura):
            self._recriar_bitmap()

        ok = self._gdi32.BitBlt(
            self._dc_memoria, 0, 0, self._largura, self._altura,
            self._dc_tela, self._origem_x, self._origem_y,
            SRCCOPY | CAPTUREBLT,
        )
        if not ok:
            raise ErroCaptura("BitBlt falhou ao copiar a tela")

        ctypes, wintypes = self._ctypes, self._wintypes

        class BITMAPINFOHEADER(ctypes.Structure):
            _fields_ = [
                ("biSize", wintypes.DWORD),
                ("biWidth", wintypes.LONG),
                ("biHeight", wintypes.LONG),
                ("biPlanes", wintypes.WORD),
                ("biBitCount", wintypes.WORD),
                ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD),
                ("biXPelsPerMeter", wintypes.LONG),
                ("biYPelsPerMeter", wintypes.LONG),
                ("biClrUsed", wintypes.DWORD),
                ("biClrImportant", wintypes.DWORD),
            ]

        cabecalho = BITMAPINFOHEADER()
        cabecalho.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        cabecalho.biWidth = self._largura
        cabecalho.biHeight = -self._altura  # negativo = linhas top-down
        cabecalho.biPlanes = 1
        cabecalho.biBitCount = 32           # BGRA, 4 bytes por pixel
        cabecalho.biCompression = BI_RGB

        stride = self._largura * BYTES_POR_PIXEL
        buffer = ctypes.create_string_buffer(stride * self._altura)
        linhas = self._gdi32.GetDIBits(
            self._dc_memoria, self._bitmap, 0, self._altura,
            buffer, ctypes.byref(cabecalho), DIB_RGB_COLORS,
        )
        if linhas != self._altura:
            raise ErroCaptura(
                f"GetDIBits leu {linhas} de {self._altura} linhas"
            )
        return Quadro(
            largura=self._largura,
            altura=self._altura,
            dados=buffer.raw,
            stride=stride,
        )
