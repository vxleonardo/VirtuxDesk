"""Enquadramento de pacotes da fundação Virtux Desk.

Código novo e original (método REA: entender → recriar), escrito a partir
do comportamento descrito em ``branding/ESPEC-RECRIACAO-01-arquitetura.md``
e ``branding/ESPEC-RECRIACAO-02-protocolo.md``. É a peça que faltava na
frente de fundação: identidade e configuração já existem neste pacote, e
todo o resto (transporte, servidor, cliente) conversa por pacotes
enquadrados por este formato.

Formato do quadro (fato de interface, não código de ninguém):

- Antes do pacote vai um cabeçalho de 1 a 4 bytes, em little-endian.
- Os 2 bits baixos do primeiro byte dizem quantos bytes o cabeçalho tem,
  menos um: dá pra saber o tamanho do cabeçalho lendo um byte só.
- Tirando esses 2 bits, o restante do cabeçalho é o comprimento do pacote.
- Comprimento máximo: ``2**30 - 1``. Quem codifica usa sempre o menor
  cabeçalho que comporta o comprimento (fronteiras em 64, 16.384 e
  4.194.304 bytes de pacote).

Uso típico::

    arame = enquadrar(b"ola")
    leitor = LeitorQuadros()
    pacotes = leitor.receber(arame)   # [b"ola"]

Somente biblioteca padrão.
"""

from __future__ import annotations

__all__ = [
    "LIMITE_PACOTE",
    "ErroQuadro",
    "enquadrar",
    "tamanho_cabecalho_para",
    "LeitorQuadros",
]

#: Maior pacote aceito: 2^30 - 1 bytes (o que cabe no cabeçalho de 4 bytes).
LIMITE_PACOTE = (1 << 30) - 1

# Com n bytes de cabeçalho sobram 8*n - 2 bits pro comprimento.
_TETOS = {1: (1 << 6) - 1, 2: (1 << 14) - 1, 3: (1 << 22) - 1, 4: LIMITE_PACOTE}


class ErroQuadro(ValueError):
    """Quadro fora do formato: pacote grande demais ou cabeçalho inválido."""


def tamanho_cabecalho_para(comprimento: int) -> int:
    """Quantos bytes de cabeçalho um pacote desse tamanho pede (1 a 4)."""
    if comprimento < 0:
        raise ErroQuadro("comprimento negativo não existe")
    if comprimento > LIMITE_PACOTE:
        raise ErroQuadro(
            f"pacote de {comprimento} bytes passa do limite de {LIMITE_PACOTE}"
        )
    for n in (1, 2, 3, 4):
        if comprimento <= _TETOS[n]:
            return n
    raise ErroQuadro("sem cabeçalho possível")  # inalcançável


def enquadrar(pacote: bytes) -> bytes:
    """Devolve cabeçalho + pacote, pronto pra ir pro fio."""
    n = tamanho_cabecalho_para(len(pacote))
    marca = (len(pacote) << 2) | (n - 1)
    return marca.to_bytes(n, "little") + bytes(pacote)


class LeitorQuadros:
    """Junta pedaços do fio e devolve os pacotes completos, em ordem.

    Aceita pedaço de qualquer tamanho: meio cabeçalho, meio pacote, ou
    vários quadros de uma vez. O que falta fica guardado até completar.
    ``pendentes`` diz quantos bytes estão parados esperando o resto.

    Se um cabeçalho declarar mais que o limite, levanta
    :class:`ErroQuadro` na hora — sem esperar o pacote chegar — e o leitor
    fica marcado como quebrado: fluxo dessincronizado não se reaproveita.
    """

    def __init__(self) -> None:
        self._resto = bytearray()
        self._falhou = False

    @property
    def pendentes(self) -> int:
        return len(self._resto)

    @property
    def falhou(self) -> bool:
        return self._falhou

    def receber(self, pedaco: bytes) -> list[bytes]:
        if self._falhou:
            raise ErroQuadro("leitor já falhou; descarte e comece outro")
        if pedaco:
            self._resto += pedaco
        prontos: list[bytes] = []
        while True:
            pacote = self._extrair_um()
            if pacote is None:
                return prontos
            prontos.append(pacote)

    def _extrair_um(self) -> bytes | None:
        if not self._resto:
            return None
        n = (self._resto[0] & 0b11) + 1
        if len(self._resto) < n:
            return None
        marca = int.from_bytes(self._resto[:n], "little")
        comprimento = marca >> 2
        if comprimento > LIMITE_PACOTE:
            self._falhou = True
            raise ErroQuadro(
                f"cabeçalho declara {comprimento} bytes, acima do limite "
                f"de {LIMITE_PACOTE}"
            )
        fim = n + comprimento
        if len(self._resto) < fim:
            return None
        pacote = bytes(self._resto[n:fim])
        del self._resto[:fim]
        return pacote
