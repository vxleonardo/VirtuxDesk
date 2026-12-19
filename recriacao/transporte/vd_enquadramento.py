"""Enquadramento de pacotes do transporte Virtux Desk.

Recriação própria (método REA) a partir do comportamento descrito na
ESPEC-RECRIACAO-02: cada pacote que viaja no canal TCP de sinalização (e
cada datagrama de sinalização) é precedido de um cabeçalho de comprimento
variável de 1 a 4 bytes.

Desenho do cabeçalho:

- O cabeçalho inteiro, lido em little-endian, é um número ``V``.
- Os dois bits baixos do primeiro byte guardam ``tamanho_do_cabecalho - 1``
  (0, 1, 2 ou 3), ou seja, dá pra saber quantos bytes ler só com o primeiro.
- O comprimento do pacote é ``V >> 2``.
- O comprimento máximo de pacote é ``2**30 - 1`` bytes, que é exatamente o
  que cabe em 4 bytes de cabeçalho depois do deslocamento.

O codificador escolhe sempre o menor cabeçalho que comporta o comprimento:

- até ``2**6 - 1`` bytes de pacote: 1 byte de cabeçalho;
- até ``2**14 - 1``: 2 bytes;
- até ``2**22 - 1``: 3 bytes;
- até ``2**30 - 1``: 4 bytes.

Somente biblioteca padrão. Nenhuma linha copiada de implementação anterior:
o formato é um fato de interface; este código é uma escrita nova dele.
"""

from __future__ import annotations

__all__ = [
    "COMPRIMENTO_MAXIMO",
    "ErroEnquadramento",
    "codificar",
    "Decodificador",
]

#: Maior comprimento de pacote aceito (2^30 - 1), conforme a especificação.
COMPRIMENTO_MAXIMO = (1 << 30) - 1

# Limites de comprimento por tamanho de cabeçalho: com ``n`` bytes de
# cabeçalho sobram ``8*n - 2`` bits para o comprimento.
_LIMITES = (1 << 6, 1 << 14, 1 << 22, 1 << 30)


class ErroEnquadramento(ValueError):
    """Pacote ou cabeçalho fora do formato de enquadramento."""


def codificar(pacote: bytes) -> bytes:
    """Enquadra ``pacote`` devolvendo cabeçalho + pacote.

    Levanta :class:`ErroEnquadramento` se o pacote passar do limite máximo.
    """
    comprimento = len(pacote)
    if comprimento > COMPRIMENTO_MAXIMO:
        raise ErroEnquadramento(
            f"pacote de {comprimento} bytes passa do limite de "
            f"{COMPRIMENTO_MAXIMO}"
        )
    for tamanho in (1, 2, 3, 4):
        if comprimento < _LIMITES[tamanho - 1]:
            valor = (comprimento << 2) | (tamanho - 1)
            return valor.to_bytes(tamanho, "little") + pacote
    # Inalcançável: o limite máximo garante vaga no cabeçalho de 4 bytes.
    raise ErroEnquadramento("comprimento sem cabeçalho possível")


class Decodificador:
    """Leitor incremental de fluxo enquadrado.

    Recebe pedaços arbitrários do fluxo (inclusive no meio de um cabeçalho
    ou de um pacote) e devolve a lista de pacotes que ficaram completos
    naquele pedaço, na ordem em que apareceram. O que estiver incompleto
    fica guardado no buffer interno até o restante chegar.

    Depois de um :class:`ErroEnquadramento` o fluxo está dessincronizado e
    o decodificador não deve ser reutilizado.
    """

    def __init__(self) -> None:
        self._buffer = bytearray()
        # Comprimento do pacote esperado quando o cabeçalho já foi lido;
        # None enquanto o cabeçalho (ou parte dele) ainda não chegou.
        self._esperado: int | None = None
        self._cabecalho: int = 0  # quantos bytes tem o cabeçalho atual

    @property
    def bytes_em_espera(self) -> int:
        """Quantos bytes estão parados no buffer esperando o restante."""
        return len(self._buffer)

    def alimentar(self, dados: bytes) -> list[bytes]:
        """Alimenta o fluxo e devolve os pacotes completos encontrados."""
        if dados:
            self._buffer += dados
        pacotes: list[bytes] = []
        while True:
            if self._esperado is None:
                if not self._ler_cabecalho():
                    break
            if len(self._buffer) < self._esperado:
                break
            pacotes.append(bytes(self._buffer[: self._esperado]))
            del self._buffer[: self._esperado]
            self._esperado = None
        return pacotes

    def _ler_cabecalho(self) -> bool:
        """Tenta consumir o cabeçalho do buffer. False se ainda falta byte."""
        if not self._buffer:
            return False
        self._cabecalho = (self._buffer[0] & 0b11) + 1
        if len(self._buffer) < self._cabecalho:
            return False
        valor = int.from_bytes(self._buffer[: self._cabecalho], "little")
        comprimento = valor >> 2
        if comprimento > COMPRIMENTO_MAXIMO:
            raise ErroEnquadramento(
                f"cabeçalho declara {comprimento} bytes, acima do limite "
                f"de {COMPRIMENTO_MAXIMO}"
            )
        del self._buffer[: self._cabecalho]
        self._esperado = comprimento
        return True
