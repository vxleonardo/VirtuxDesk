# -*- coding: utf-8 -*-
"""Backend de proxy do grupo main da ponte (original).

Liga a configuracao de proxy ja recriada (`vd_proxy.ConfigProxy`)
atras do inventario da ponte (`vd_ponte_ffi.PonteFFI`), na forma da
ESPEC-RECRIACAO-01 §6: a interface edita o proxy de saida, mas nunca
toca o arquivo de configuracao direto.

Desenho:
- Sem nucleo ligado, toda funcao falha fechada: a ponte nao inventa
  proxy nem finge configuracao pronta.
- Leituras sincronas: estado e visao. Escritas assincronas: definir
  o proxy, definir/limpar a senha, limpar tudo e testar, no padrao
  dos outros grupos da ponte.
- A senha so entra por main_definir_senha_proxy, fica so na
  memoria do nucleo e nunca volta: nenhuma resposta carrega a
  senha, so o sinal tem_senha. Quem tentar passar senha junto de
  main_definir_proxy e recusado antes de tocar no nucleo.
- O teste delega a sonda injetavel do nucleo; sem sonda, o
  resultado e falha fechada (sem_sonda), nunca um ok inventado.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "transporte"))
try:
    from vd_proxy import ConfigProxy  # noqa: F401
except Exception:
    ConfigProxy = None


class BackendProxy:
    def __init__(self, nucleo=None):
        self._nucleo_cfg = nucleo

    def _nucleo(self):
        if self._nucleo_cfg is None:
            raise RuntimeError("proxy sem nucleo ligado")
        return self._nucleo_cfg

    def main_proxy_estado(self):
        return dict(self._nucleo().estado())

    def main_proxy_visao(self):
        return dict(self._nucleo().visao())

    def main_definir_proxy(self, ativo=None, tipo=None, endereco=None, porta=None, usuario=None, **extra):
        if extra:
            raise ValueError("campo nao aceito nesta funcao: " + ", ".join(sorted(extra)))
        return dict(self._nucleo().definir(ativo=ativo, tipo=tipo, endereco=endereco,
                                           porta=porta, usuario=usuario))

    def main_definir_senha_proxy(self, senha=""):
        return dict(self._nucleo().definir_senha(senha))

    def main_limpar_senha_proxy(self):
        return dict(self._nucleo().limpar_senha())

    def main_limpar_proxy(self):
        return dict(self._nucleo().limpar())

    def main_testar_proxy(self):
        nucleo = self._nucleo()
        return {**nucleo.testar(), **nucleo.estado()}


FUNCOES_PROXY = {
    "main_proxy_estado": (True, False),
    "main_proxy_visao": (True, False),
    "main_definir_proxy": (False, False),
    "main_definir_senha_proxy": (False, False),
    "main_limpar_senha_proxy": (False, False),
    "main_limpar_proxy": (False, False),
    "main_testar_proxy": (False, False),
}


def registrar_funcoes_proxy(ponte, backend=None):
    backend = backend or BackendProxy()
    for nome, (sincrona, de_sessao) in FUNCOES_PROXY.items():
        ponte.registrar(nome, sincrona=sincrona, de_sessao=de_sessao)
    return backend
