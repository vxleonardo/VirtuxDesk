# -*- coding: utf-8 -*-
"""Backend de pares recentes/favoritos do grupo main da ponte (original).

Liga o catalogo local ja recriado (`vd_pares.CatalogoPares`) atras do
inventario da ponte (`vd_ponte_ffi.PonteFFI`), na forma da
ESPEC-RECRIACAO-01 §6: a interface ve recentes e favoritos, mas nunca
toca o arquivo do catalogo direto.

Desenho:
- Sem catalogo ligado, toda funcao falha fechada: a ponte nao inventa
  par, nao finge lista vazia pronta e nao guarda nada em memoria.
- Leituras sincronas: estado, recentes e favoritos (com busca).
  Escritas assincronas: registrar uso, definir favorito, remover do
  catalogo e limpar recentes, no padrao dos outros grupos da ponte.
- So sai dado publico do aparelho: identificador, apelido, grupo,
  plataforma, favorito, usos e ultimo uso. Identificador fora do
  formato (digitos, 6 a 12) e recusado antes de tocar no catalogo.
- Toda leitura devolve dict novo.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "transporte"))
try:
    from vd_pares import CatalogoPares  # noqa: F401
except Exception:
    CatalogoPares = None


def _id_valido(v) -> bool:
    return isinstance(v, str) and v.isdigit() and 6 <= len(v) <= 12


class BackendPares:
    def __init__(self, catalogo=None):
        self._catalogo = catalogo

    def _nucleo(self):
        if self._catalogo is None:
            raise RuntimeError("catalogo de pares sem nucleo ligado")
        return self._catalogo

    def main_pares_estado(self):
        return dict(self._nucleo().estado())

    def main_pares_recentes(self, busca=""):
        itens = self._nucleo().listar("recentes", busca or "")
        return {"pares": itens, "total": len(itens)}

    def main_pares_favoritos(self, busca=""):
        itens = self._nucleo().listar("favoritos", busca or "")
        return {"pares": itens, "total": len(itens)}

    def main_registrar_uso_par(self, identificador="", apelido=None, grupo=None, plataforma=None):
        if not _id_valido(identificador):
            raise ValueError("identificador do par invalido")
        par = self._nucleo().registrar_uso(identificador, apelido=apelido, grupo=grupo, plataforma=plataforma)
        return {"par": par, **self._nucleo().estado()}

    def main_definir_favorito_par(self, identificador="", favorito=None):
        if not _id_valido(identificador):
            raise ValueError("identificador do par invalido")
        if not isinstance(favorito, bool):
            raise ValueError("favorito precisa ser verdadeiro ou falso")
        par = self._nucleo().definir_favorito(identificador, favorito)
        return {"par": par, **self._nucleo().estado()}

    def main_remover_par_catalogo(self, identificador=""):
        if not _id_valido(identificador):
            raise ValueError("identificador do par invalido")
        removido = self._nucleo().esquecer(identificador)
        return {"removido": bool(removido), "identificador": identificador, **self._nucleo().estado()}

    def main_limpar_recentes(self):
        removidos = self._nucleo().limpar_recentes()
        return {"removidos": int(removidos), **self._nucleo().estado()}


FUNCOES_PARES = {
    "main_pares_estado": (True, False),
    "main_pares_recentes": (True, False),
    "main_pares_favoritos": (True, False),
    "main_registrar_uso_par": (False, False),
    "main_definir_favorito_par": (False, False),
    "main_remover_par_catalogo": (False, False),
    "main_limpar_recentes": (False, False),
}


def registrar_funcoes_pares(ponte, backend=None):
    backend = backend or BackendPares()
    for nome, (sincrona, de_sessao) in FUNCOES_PARES.items():
        ponte.registrar(nome, sincrona=sincrona, de_sessao=de_sessao)
    return backend
