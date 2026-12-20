"""Impressora virtual do Virtux Desk recriado (extra).

Modulo original do projeto de recriacao. Nos programas de referencia
(AnyDesk Remote Print, TeamViewer Printing), imprimir de longe funciona
assim: no aparelho remoto aparece uma impressora virtual; o trabalho
chega ao aparelho local, que mostra um dialogo de entrada onde a pessoa
escolhe a impressora real (a padrao ou uma indicada) ou recusa. As
configuracoes tem tres modos pros trabalhos que chegam: recusar na
hora, imprimir na padrao ou imprimir numa impressora indicada, com a
opcao de executar sem perguntar. Instalar o driver exige administrador
e o modo portatil nao tem impressora.

Aqui fica so a politica e a fila, local e sem rede:

- modos de entrada: recusar, perguntar (padrao), padrao automatico e
  indicada automatico; automatico so vale com impressora escolhida;
- permissao da sessao manda primeiro: sem permissao de imprimir, todo
  trabalho e recusado, em qualquer modo;
- trabalho valido: titulo simples, paginas de 1 a 999, copias de 1 a 20,
  tamanho positivo ate o teto local (padrao 50 MB, faixa 1 a 200 MB);
- fila em ordem de chegada com estados esperando, aceito, imprimindo,
  concluido, recusado, cancelado e erro; cancelar so vale antes de
  concluir; concluir exige ter passado por imprimindo;
- a impressora real e injetavel: este modulo nunca instala driver,
  nunca fala com impressora de verdade e nunca guarda o documento,
  so os dados do trabalho (titulo, paginas, copias, tamanho);
- estado no diretorio de dados do usuario, fora do repo.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

_ARQUIVO = "impressora-virtual.json"
MODOS = ("recusar", "perguntar", "padrao", "indicada")
_TETO_PADRAO_MB = 50
_MAX_PAGINAS = 999
_MAX_COPIAS = 20


def _agora(agora=None):
    return time.time() if agora is None else float(agora)


class ImpressoraVirtual:
    def __init__(self, diretorio):
        self._dir = Path(diretorio)
        self._caminho = self._dir / _ARQUIVO
        self._dados = self._carregar()

    def _carregar(self):
        try:
            d = json.loads(self._caminho.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                return d
        except Exception:
            pass
        return {"modo": "perguntar", "indicada": "", "teto_mb": _TETO_PADRAO_MB,
                "proximo_id": 1, "trabalhos": []}

    def _salvar(self):
        self._dir.mkdir(parents=True, exist_ok=True)
        self._caminho.write_text(json.dumps(self._dados, ensure_ascii=False, indent=1), encoding="utf-8")

    # -- configuracao -------------------------------------------------
    def configurar(self, modo=None, indicada=None, teto_mb=None):
        if modo is not None:
            if modo not in MODOS:
                return {"ok": False, "motivo": "Modo desconhecido."}
            self._dados["modo"] = modo
        if indicada is not None:
            self._dados["indicada"] = str(indicada).strip()
        if teto_mb is not None:
            try:
                v = int(teto_mb)
            except Exception:
                return {"ok": False, "motivo": "Teto invalido."}
            if not 1 <= v <= 200:
                return {"ok": False, "motivo": "Teto fora da faixa de 1 a 200 MB."}
            self._dados["teto_mb"] = v
        if self._dados["modo"] == "indicada" and not self._dados["indicada"]:
            return {"ok": False, "motivo": "Modo indicada exige o nome da impressora."}
        self._salvar()
        return {"ok": True, "visao": self.visao()}

    def visao(self):
        return {"modo": self._dados["modo"], "indicada": self._dados["indicada"],
                "teto_mb": self._dados["teto_mb"],
                "na_fila": sum(1 for t in self._dados["trabalhos"] if t["estado"] in ("esperando", "aceito", "imprimindo"))}

    # -- fila -----------------------------------------------------------
    def receber(self, titulo, paginas, copias=1, tamanho_bytes=0, permissao=True, agora=None):
        titulo = " ".join(str(titulo or "").split())
        if not titulo or len(titulo) > 120:
            return {"ok": False, "motivo": "Titulo vazio ou longo demais."}
        try:
            paginas, copias, tamanho_bytes = int(paginas), int(copias), int(tamanho_bytes)
        except Exception:
            return {"ok": False, "motivo": "Paginas, copias ou tamanho invalidos."}
        if not 1 <= paginas <= _MAX_PAGINAS:
            return {"ok": False, "motivo": "Paginas fora da faixa de 1 a 999."}
        if not 1 <= copias <= _MAX_COPIAS:
            return {"ok": False, "motivo": "Copias fora da faixa de 1 a 20."}
        if tamanho_bytes <= 0 or tamanho_bytes > self._dados["teto_mb"] * 1024 * 1024:
            return {"ok": False, "motivo": "Tamanho fora do teto local."}
        tid = self._dados["proximo_id"]
        self._dados["proximo_id"] += 1
        trab = {"id": tid, "titulo": titulo, "paginas": paginas, "copias": copias,
                "tamanho_bytes": tamanho_bytes, "chegou_em": _agora(agora),
                "estado": "esperando", "impressora": ""}
        if not permissao:
            trab["estado"] = "recusado"; trab["motivo"] = "Sessao sem permissao de imprimir."
        elif self._dados["modo"] == "recusar":
            trab["estado"] = "recusado"; trab["motivo"] = "Modo recusar ligado."
        elif self._dados["modo"] in ("padrao", "indicada"):
            trab["estado"] = "aceito"
            trab["impressora"] = self._dados["indicada"] if self._dados["modo"] == "indicada" else "(padrao)"
        self._dados["trabalhos"].append(trab)
        self._salvar()
        return {"ok": True, "trabalho": dict(trab)}

    def _achar(self, tid):
        for t in self._dados["trabalhos"]:
            if t["id"] == tid:
                return t
        return None

    def decidir(self, tid, aceitar, impressora=""):
        t = self._achar(tid)
        if t is None or t["estado"] != "esperando":
            return {"ok": False, "motivo": "Trabalho nao esta esperando decisao."}
        if aceitar:
            t["estado"] = "aceito"; t["impressora"] = str(impressora).strip() or "(padrao)"
        else:
            t["estado"] = "recusado"; t["motivo"] = "Recusado por quem recebeu."
        self._salvar()
        return {"ok": True, "trabalho": dict(t)}

    def avancar(self, tid, novo):
        t = self._achar(tid)
        if t is None:
            return {"ok": False, "motivo": "Trabalho nao encontrado."}
        permitido = {"aceito": ("imprimindo", "cancelado", "erro"),
                     "imprimindo": ("concluido", "cancelado", "erro"),
                     "esperando": ("cancelado",)}
        if novo not in permitido.get(t["estado"], ()):
            return {"ok": False, "motivo": "Troca de estado nao permitida."}
        t["estado"] = novo
        self._salvar()
        return {"ok": True, "trabalho": dict(t)}

    def listar(self, estado=None):
        return [dict(t) for t in self._dados["trabalhos"] if estado is None or t["estado"] == estado]

    def resumo(self):
        r = {}
        for t in self._dados["trabalhos"]:
            r[t["estado"]] = r.get(t["estado"], 0) + 1
        return r
