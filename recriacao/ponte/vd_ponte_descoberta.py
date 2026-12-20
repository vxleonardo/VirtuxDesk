# -*- coding: utf-8 -*-
"""Backend de descoberta LAN do grupo main da ponte FFI (original).

Liga o nucleo de descoberta na rede local ja recriado
(`vd_descoberta_lan.DescobertaLan`) atras do inventario da ponte
(`vd_ponte_ffi.PonteFFI`), na forma da ESPEC-RECRIACAO-01 §6 e da
ESPEC-02: a interface ve aparelhos descobertos pela aba de
descobertos, mas nunca toca o nucleo nem o transporte direto.

Desenho:
- O backend guarda um nucleo de descoberta injetavel. Sem nucleo,
  toda funcao falha fechada com motivo simples: descoberta nao
  inventa aparelho, nao sonda e nao finge lista vazia pronta.
- So sai pela ponte o que o nucleo ja considera publico na rede
  local: identificador, nome, plataforma, porta, versao e origem
  observada. Nada de segredo entra: identificador fora do formato
  (digitos, 6 a 12) e recusado antes de tocar no nucleo.
- Leituras sao sincronas (estado e lista de descobertos); sondar,
  ligar/desligar, esquecer um par e limpar a lista sao escritas
  assincronas, no mesmo padrao dos outros grupos da ponte.
- Ligar/desligar delega a escolha ao nucleo (`definir_ligada`):
  desligada, a descoberta nao sonda nem responde, e a lista que a
  interface ve continua sendo so o que o nucleo devolver.
- Toda leitura devolve dict novo, pra interface nao segurar nem
  mutar o objeto interno.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(
    0,
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "transporte"),
)

try:
    from vd_descoberta_lan import DescobertaLan  # noqa: F401  (contrato)
except Exception:  # nucleo ausente: backend nasce, mas falha fechado
    DescobertaLan = None


def _identificador_valido(identificador) -> bool:
    return (
        isinstance(identificador, str)
        and identificador.isdigit()
        and 6 <= len(identificador) <= 12
    )


class BackendDescoberta:
    """Metodos nomeados igual as funcoes main_* de descoberta."""

    def __init__(self, descoberta=None):
        self._descoberta = descoberta

    # ---------- interno ----------

    def _nucleo(self):
        if self._descoberta is None:
            raise RuntimeError("descoberta sem nucleo ligado")
        return self._descoberta

    def _estado(self) -> dict:
        nucleo = self._nucleo()
        pares = nucleo.listar()
        return {
            "ligada": bool(nucleo.ligada),
            "total_descobertos": len(pares),
            "descartados": int(getattr(nucleo, "descartados", 0)),
            "sondagens_respondidas": int(
                getattr(nucleo, "sondagens_respondidas", 0)),
        }

    # ---------- leituras (sincronas) ----------

    def main_descoberta_estado(self):
        return self._estado()

    def main_pares_descobertos(self):
        nucleo = self._nucleo()
        pares = [dict(p) for p in nucleo.listar()]
        return {"pares": pares, "total": len(pares)}

    # ---------- escritas (assincronas) ----------

    def main_sondar_descoberta(self):
        nucleo = self._nucleo()
        marca = nucleo.sondar()
        estado = self._estado()
        estado["marca"] = marca
        return estado

    def main_definir_descoberta(self, ligada=None):
        if not isinstance(ligada, bool):
            raise ValueError("ligada precisa ser verdadeiro ou falso")
        nucleo = self._nucleo()
        nucleo.definir_ligada(ligada)
        return self._estado()

    def main_esquecer_par(self, identificador=""):
        if not _identificador_valido(identificador):
            raise ValueError("identificador do par invalido")
        nucleo = self._nucleo()
        removido = bool(nucleo.esquecer(identificador))
        estado = self._estado()
        estado["removido"] = removido
        estado["identificador"] = identificador
        return estado

    def main_limpar_descobertos(self):
        nucleo = self._nucleo()
        nucleo.limpar()
        return self._estado()


# Funcoes do grupo: nome -> (sincrona, de_sessao)
FUNCOES_DESCOBERTA = {
    "main_descoberta_estado": (True, False),
    "main_pares_descobertos": (True, False),
    "main_sondar_descoberta": (False, False),
    "main_definir_descoberta": (False, False),
    "main_esquecer_par": (False, False),
    "main_limpar_descobertos": (False, False),
}


def registrar_grupo_descoberta(ponte) -> None:
    """Registra as funcoes de descoberta do grupo main na ponte."""
    for nome, (sincrona, de_sessao) in FUNCOES_DESCOBERTA.items():
        ponte.registrar(nome, sincrona=sincrona, de_sessao=de_sessao)
