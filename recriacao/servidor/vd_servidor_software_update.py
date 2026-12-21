"""Anúncio de nova versão (SoftwareUpdate) do servidor de encontro.

Recriação própria (método REA) a partir da ESPEC-RECRIACAO-02 §5.1:
entre as famílias de sinalização está `SoftwareUpdate`, o endereço de
nova versão que o servidor de encontro entrega aos aparelhos, pra
frota saber que existe versão nova sem cada aparelho sondar um site
qualquer por conta própria.

Este módulo é só a regra do lado do servidor, sem rede:

- o operador define versão e endereço uma vez (`definir`); sem
  definição, `mensagem()` devolve None e nada é anunciado — nunca se
  inventa versão nem endereço;
- versão tem que estar no formato numérico simples (1, 1.5, 1.5.5);
- endereço tem que ser https, sem credencial embutida, sem espaços e
  com tamanho limitado;
- `resumo()` mostra só a versão: o endereço completo não vai pra
  log nem pra resumo.

Somente biblioteca padrão. Código novo, sem cópia de código anterior.
"""

from __future__ import annotations

import re
from urllib.parse import urlparse

__all__ = ["AnuncioSoftwareUpdate", "ErroSoftwareUpdate"]

_RE_VERSAO = re.compile(r"^\d+(\.\d+){0,3}$")
_TAMANHO_MAX_ENDERECO = 512


class ErroSoftwareUpdate(ValueError):
    """Definição de anúncio fora do formato aceito."""


def _validar_versao(versao):
    if isinstance(versao, bool) or not isinstance(versao, str):
        raise ErroSoftwareUpdate("versao_invalida")
    versao = versao.strip()
    if not _RE_VERSAO.match(versao):
        raise ErroSoftwareUpdate("versao_invalida")
    return versao


def _validar_endereco(endereco):
    if isinstance(endereco, bool) or not isinstance(endereco, str):
        raise ErroSoftwareUpdate("endereco_invalido")
    endereco = endereco.strip()
    if not endereco or len(endereco) > _TAMANHO_MAX_ENDERECO:
        raise ErroSoftwareUpdate("endereco_invalido")
    if any(c.isspace() for c in endereco):
        raise ErroSoftwareUpdate("endereco_invalido")
    partes = urlparse(endereco)
    if partes.scheme != "https" or not partes.netloc or not partes.hostname:
        raise ErroSoftwareUpdate("endereco_invalido")
    if partes.username or partes.password:
        raise ErroSoftwareUpdate("endereco_com_credencial")
    return endereco


class AnuncioSoftwareUpdate:
    """Anúncio de nova versão configurado pelo operador."""

    def __init__(self, versao=None, endereco=None):
        self._versao = None
        self._endereco = None
        self._definicoes = 0
        if versao is not None or endereco is not None:
            self.definir(versao, endereco)

    def definir(self, versao, endereco):
        """Define (ou troca) o anúncio. Fora do formato, recusa inteiro."""
        versao_ok = _validar_versao(versao)
        endereco_ok = _validar_endereco(endereco)
        self._versao = versao_ok
        self._endereco = endereco_ok
        self._definicoes += 1
        return self.mensagem()

    def limpar(self):
        self._versao = None
        self._endereco = None

    def mensagem(self):
        """Mensagem de sinalização pronta, ou None sem definição."""
        if self._versao is None:
            return None
        return {
            "tipo": "SoftwareUpdate",
            "versao": self._versao,
            "endereco": self._endereco,
        }

    def resumo(self):
        return {
            "definido": self._versao is not None,
            "versao": self._versao,
            "definicoes": self._definicoes,
        }
