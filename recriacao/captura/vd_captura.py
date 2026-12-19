"""Captura de tela do Virtux Desk — núcleo independente de plataforma.

Código novo, escrito do zero em Python puro (só biblioteca padrão), a
partir da especificação de comportamento em
``branding/ESPEC-RECRIACAO-03-sessao-midia.md``.

O que este módulo entrega:

- ``Quadro``: um quadro bruto em BGRA (4 bytes por pixel), com stride.
- ``FonteQuadro``: a interface que qualquer backend de captura cumpre
  (dimensões + capturar). Backends reais (GDI/DXGI no Windows, Quartz no
  macOS, X11/Wayland no Linux) entram depois, um por arquivo.
- ``FonteSimulada``: fonte sintética para testes e desenvolvimento sem
  tela de verdade. Gera quadros determinísticos e permite pintar regiões
  para provocar mudanças localizadas.
- ``DetectorMudancas``: divide o quadro numa grade de blocos, guarda o
  hash de cada bloco do quadro anterior e devolve só os blocos que
  mudaram, com estatísticas. É a peça que evita codificar e enviar a
  tela inteira quando quase nada mudou.
"""

from __future__ import annotations

import hashlib
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

BYTES_POR_PIXEL = 4  # BGRA


@dataclass
class Quadro:
    """Um quadro bruto capturado, em BGRA, linhas de cima para baixo."""

    largura: int
    altura: int
    dados: bytes
    stride: int = 0  # bytes por linha; 0 = largura * 4, sem enchimento

    def __post_init__(self) -> None:
        if self.stride <= 0:
            self.stride = self.largura * BYTES_POR_PIXEL
        esperado = self.stride * self.altura
        if len(self.dados) < esperado:
            raise ValueError(
                f"quadro incompleto: {len(self.dados)} bytes, "
                f"esperados pelo menos {esperado}"
            )


class FonteQuadro(ABC):
    """Interface de uma fonte de quadros (um monitor, uma janela, etc.)."""

    @abstractmethod
    def dimensoes(self) -> tuple[int, int]:
        """Devolve (largura, altura) em pixels da superfície capturada."""
        raise NotImplementedError

    @abstractmethod
    def capturar(self) -> Quadro:
        """Captura e devolve o quadro atual."""
        raise NotImplementedError


class FonteSimulada(FonteQuadro):
    """Fonte sintética determinística, para testes e desenvolvimento.

    O quadro nasce com um fundo em grade suave (varia por posição, para
    os hashes dos blocos não serem todos iguais). ``pintar_retangulo``
    altera uma região do quadro seguinte, simulando uma janela que se
    moveu ou um texto que mudou. Sem pintar nada, quadros seguidos são
    idênticos byte a byte.
    """

    def __init__(self, largura: int = 320, altura: int = 240) -> None:
        if largura <= 0 or altura <= 0:
            raise ValueError("dimensões da fonte simulada devem ser positivas")
        self._largura = largura
        self._altura = altura
        self._buffer = bytearray(self._fundo_inicial(largura, altura))
        self._quadros_gerados = 0

    @staticmethod
    def _fundo_inicial(largura: int, altura: int) -> bytes:
        """Fundo em grade: cada pixel depende da posição (x, y)."""
        dados = bytearray(largura * altura * BYTES_POR_PIXEL)
        for y in range(altura):
            base_linha = y * largura * BYTES_POR_PIXEL
            for x in range(largura):
                i = base_linha + x * BYTES_POR_PIXEL
                dados[i] = (x * 255) // max(largura - 1, 1)      # azul
                dados[i + 1] = (y * 255) // max(altura - 1, 1)    # verde
                dados[i + 2] = ((x + y) * 255) // max(largura + altura - 2, 1)
                dados[i + 3] = 255                               # alfa
        return bytes(dados)

    def dimensoes(self) -> tuple[int, int]:
        return (self._largura, self._altura)

    def pintar_retangulo(
        self, x: int, y: int, largura: int, altura: int, cor: tuple[int, int, int, int]
    ) -> None:
        """Pinta um retângulo sólido (B, G, R, A) no próximo quadro.

        Coordenadas fora da superfície são cortadas sem erro, como
        aconteceria com uma janela parcialmente fora da tela.
        """
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self._largura, x + largura)
        y1 = min(self._altura, y + altura)
        if x1 <= x0 or y1 <= y0:
            return
        pixel = bytes(cor)
        for linha in range(y0, y1):
            inicio = (linha * self._largura + x0) * BYTES_POR_PIXEL
            fim = (linha * self._largura + x1) * BYTES_POR_PIXEL
            self._buffer[inicio:fim] = pixel * (x1 - x0)

    def capturar(self) -> Quadro:
        self._quadros_gerados += 1
        return Quadro(
            largura=self._largura,
            altura=self._altura,
            dados=bytes(self._buffer),
        )

    @property
    def quadros_gerados(self) -> int:
        return self._quadros_gerados


@dataclass
class BlocoAlterado:
    """Um bloco da grade cujo conteúdo mudou desde o quadro anterior."""

    coluna: int
    linha: int
    x: int       # pixel inicial do bloco no quadro
    y: int
    largura: int  # já cortado na borda direita/inferior do quadro
    altura: int


@dataclass
class ResultadoDeteccao:
    """Saída do detector para um quadro analisado."""

    blocos: list[BlocoAlterado] = field(default_factory=list)
    total_blocos: int = 0
    quadro_inteiro: bool = False  # True no 1º quadro ou troca de tamanho

    @property
    def total_alterados(self) -> int:
        return len(self.blocos)

    @property
    def fracao_alterada(self) -> float:
        if self.total_blocos == 0:
            return 0.0
        return self.total_alterados / self.total_blocos


class DetectorMudancas:
    """Detecta quais blocos da grade mudaram entre quadros seguidos.

    A grade é fixa (``tamanho_bloco`` x ``tamanho_bloco``, 64x64 por
    padrão). Para cada bloco, calculamos um hash rápido (BLAKE2b curto)
    das suas linhas no quadro atual e comparamos com o hash guardado do
    quadro anterior. Só os blocos com hash diferente são devolvidos.

    Troca de dimensões (resolução ou monitor) zera o estado: o próximo
    quadro é tratado como inteiro, porque a grade antiga não serve mais.
    """

    def __init__(self, tamanho_bloco: int = 64) -> None:
        if tamanho_bloco <= 0:
            raise ValueError("tamanho do bloco deve ser positivo")
        self.tamanho_bloco = tamanho_bloco
        self._hashes: dict[tuple[int, int], bytes] = {}
        self._dimensoes: tuple[int, int] | None = None

    def esquecer(self) -> None:
        """Zera o estado; o próximo quadro conta como inteiro."""
        self._hashes.clear()
        self._dimensoes = None

    def _hash_bloco(self, quadro: Quadro, x: int, y: int, w: int, h: int) -> bytes:
        """Hash das linhas do bloco, respeitando o stride do quadro."""
        digest = hashlib.blake2b(digest_size=16)
        bytes_bloco = w * BYTES_POR_PIXEL
        for linha in range(y, y + h):
            inicio = linha * quadro.stride + x * BYTES_POR_PIXEL
            digest.update(quadro.dados[inicio : inicio + bytes_bloco])
        return digest.digest()

    def analisar(self, quadro: Quadro) -> ResultadoDeteccao:
        dimensoes = (quadro.largura, quadro.altura)
        inteiro = dimensoes != self._dimensoes
        if inteiro:
            self._hashes.clear()
            self._dimensoes = dimensoes

        tb = self.tamanho_bloco
        colunas = (quadro.largura + tb - 1) // tb
        linhas = (quadro.altura + tb - 1) // tb

        resultado = ResultadoDeteccao(
            total_blocos=colunas * linhas,
            quadro_inteiro=inteiro,
        )
        for linha in range(linhas):
            for coluna in range(colunas):
                x = coluna * tb
                y = linha * tb
                w = min(tb, quadro.largura - x)
                h = min(tb, quadro.altura - y)
                novo = self._hash_bloco(quadro, x, y, w, h)
                chave = (coluna, linha)
                if inteiro or self._hashes.get(chave) != novo:
                    resultado.blocos.append(
                        BlocoAlterado(
                            coluna=coluna, linha=linha, x=x, y=y,
                            largura=w, altura=h,
                        )
                    )
                self._hashes[chave] = novo
        return resultado
