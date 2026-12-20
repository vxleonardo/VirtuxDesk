# -*- coding: utf-8 -*-
"""Backend do servidor de API do grupo main da ponte (original).

Liga o nucleo ja recriado (`vd_servidor_api.ServidorApi`) atras do
inventario da ponte (`vd_ponte_ffi.PonteFFI`), na forma da
ESPEC-RECRIACAO-01 §6. Desenho:
- Sem nucleo ligado, toda funcao falha fechada.
- Leituras sincronas: estado e visao. Escritas assincronas: definir,
  definir/limpar token, iniciar, parar, limpar e testar.
- O token so entra por main_definir_token_api, fica so na memoria
  do nucleo e nunca volta nas respostas (so tem_token); passar
  token junto de main_definir_api e recusado antes do nucleo.
- Iniciar/testar delegam ao executor/sonda injetaveis do nucleo;
  sem eles, falha fechada, nunca um ok inventado.
"""
from __future__ import annotations
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "transporte"))
try:
    from vd_servidor_api import ServidorApi  # noqa: F401
except Exception:
    ServidorApi = None

class BackendApi:
    def __init__(self, nucleo=None):
        self._nucleo_cfg = nucleo
    def _nucleo(self):
        if self._nucleo_cfg is None:
            raise RuntimeError("servidor de API sem nucleo ligado")
        return self._nucleo_cfg
    def main_api_estado(self):
        return dict(self._nucleo().estado())
    def main_api_visao(self):
        return dict(self._nucleo().visao())
    def main_definir_api(self, ativo=None, endereco=None, porta=None, **extra):
        if extra:
            raise ValueError("campo nao aceito nesta funcao: " + ", ".join(sorted(extra)))
        return dict(self._nucleo().definir(ativo=ativo, endereco=endereco, porta=porta))
    def main_definir_token_api(self, token=""):
        return dict(self._nucleo().definir_token(token))
    def main_limpar_token_api(self):
        return dict(self._nucleo().limpar_token())
    def main_iniciar_api(self):
        return dict(self._nucleo().iniciar())
    def main_parar_api(self):
        return dict(self._nucleo().parar())
    def main_limpar_api(self):
        return dict(self._nucleo().limpar())
    def main_testar_api(self):
        nucleo = self._nucleo()
        return {**nucleo.testar(), **nucleo.estado()}

FUNCOES_API = {
    "main_api_estado": (True, False),
    "main_api_visao": (True, False),
    "main_definir_api": (False, False),
    "main_definir_token_api": (False, False),
    "main_limpar_token_api": (False, False),
    "main_iniciar_api": (False, False),
    "main_parar_api": (False, False),
    "main_limpar_api": (False, False),
    "main_testar_api": (False, False),
}

def registrar_funcoes_api(ponte, backend=None):
    backend = backend or BackendApi()
    for nome, (sincrona, de_sessao) in FUNCOES_API.items():
        ponte.registrar(nome, sincrona=sincrona, de_sessao=de_sessao)
    return backend
