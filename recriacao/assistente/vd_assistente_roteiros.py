"""Roteiros reutilizaveis do assistente do Virtux Desk.

Modulo original do projeto de recriacao do Virtux Desk. No TeamViewer,
a Tia passou a transformar atendimentos resolvidos em scripts e
automacoes reutilizaveis, revisados antes de rodar de novo. Aqui essa
ideia fica local e sob controle do prestador: um roteiro e so uma
receita guardada na maquina dele, com titulo, problema e passos
ordenados. Montar um roteiro devolve o texto pro caminho normal da
ponte; este modulo nunca executa passo, nunca chama o provedor e
nunca le a chave de API.

Regras desta camada:
- tudo mora no diretorio de dados do usuario, fora do repo;
- titulo de 3 a 120 caracteres, problema de ate 500, de 1 a 20
  passos, cada passo com texto de 1 a 500 caracteres e a marca
  opcional de que pede confirmacao;
- texto com cara de segredo e recusado em qualquer campo;
- `montar()` so monta o texto numerado, marcando os passos que
  pedem confirmacao; `registrar_uso()` conta o uso a parte;
- busca ignora maiusculas e acentos; listar mostra os mais
  usados primeiro; `resumo()` so consulta.
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

from vd_assistente_config import ConfigAssistente

_ARQUIVO = "assistente-roteiros.json"
_MAX_ROTEIROS = 100
_MAX_PASSOS = 20
_SEGREDO = re.compile(
    r"(senha|password|passwd|api[_-]?key|chave[_-]?api|token|segredo|secret)",
    re.IGNORECASE,
)


def _parece_segredo(texto: str) -> bool:
    return bool(_SEGREDO.search(texto or ""))


def _normalizar(texto: str) -> str:
    bruto = unicodedata.normalize("NFKD", texto or "")
    return "".join(c for c in bruto if not unicodedata.combining(c)).lower()


class RoteirosAssistente:
    """Roteiros locais revisaveis, sem execucao automatica."""

    def __init__(self, config: ConfigAssistente | None = None) -> None:
        self.config = config or ConfigAssistente.carregar()
        self._roteiros: list[dict] = []
        self._proximo = 1
        self._carregar()

    @property
    def _diretorio(self) -> Path:
        return self.config._diretorio

    @property
    def caminho(self) -> Path:
        return self._diretorio / _ARQUIVO

    def _salvar(self) -> None:
        self._diretorio.mkdir(parents=True, exist_ok=True)
        dados = {"proximo": self._proximo, "roteiros": self._roteiros}
        tmp = self.caminho.with_suffix(".tmp")
        tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        tmp.replace(self.caminho)

    def _carregar(self) -> None:
        try:
            dados = json.loads(self.caminho.read_text(encoding="utf-8"))
            bruto = dados.get("roteiros", [])
            if isinstance(bruto, list):
                self._roteiros = [r for r in bruto if isinstance(r, dict)]
            self._proximo = int(dados.get("proximo", len(self._roteiros) + 1))
        except Exception:
            self._roteiros = []
            self._proximo = 1

    # ----- validacao ---------------------------------------------------

    def _validar_passo(self, passo) -> dict:
        if isinstance(passo, str):
            passo = {"texto": passo}
        if not isinstance(passo, dict):
            raise ValueError("passo invalido")
        texto = str(passo.get("texto", "") or "").strip()
        if not texto:
            raise ValueError("passo vazio")
        if len(texto) > 500:
            raise ValueError("passo acima de 500 caracteres")
        if _parece_segredo(texto):
            raise ValueError("passo com cara de segredo")
        return {"texto": texto,
                "requer_confirmacao": bool(passo.get("requer_confirmacao"))}

    # ----- criar e editar ----------------------------------------------

    def criar(self, titulo: str, passos, problema: str = "") -> dict:
        titulo = str(titulo or "").strip()
        if not (3 <= len(titulo) <= 120):
            raise ValueError("titulo fora da faixa 3 a 120 caracteres")
        if _parece_segredo(titulo):
            raise ValueError("titulo com cara de segredo")
        problema = str(problema or "").strip()
        if len(problema) > 500:
            raise ValueError("problema acima de 500 caracteres")
        if _parece_segredo(problema):
            raise ValueError("problema com cara de segredo")
        if not isinstance(passos, (list, tuple)) or not passos:
            raise ValueError("roteiro precisa de pelo menos 1 passo")
        if len(passos) > _MAX_PASSOS:
            raise ValueError("roteiro acima de %d passos" % _MAX_PASSOS)
        if len(self._roteiros) >= _MAX_ROTEIROS:
            raise ValueError("limite de roteiros atingido")
        validados = [self._validar_passo(p) for p in passos]
        roteiro = {"id": "r%d" % self._proximo, "titulo": titulo,
                   "problema": problema, "passos": validados, "usos": 0}
        self._proximo += 1
        self._roteiros.append(roteiro)
        self._salvar()
        return self._copia(roteiro)

    def _copia(self, roteiro: dict) -> dict:
        return {"id": roteiro["id"], "titulo": roteiro["titulo"],
                "problema": roteiro.get("problema", ""),
                "passos": [dict(p) for p in roteiro.get("passos", [])],
                "usos": int(roteiro.get("usos", 0))}

    def obter(self, roteiro_id: str) -> dict:
        for roteiro in self._roteiros:
            if roteiro["id"] == roteiro_id:
                return self._copia(roteiro)
        raise ValueError("roteiro nao encontrado")

    def remover(self, roteiro_id: str) -> None:
        antes = len(self._roteiros)
        self._roteiros = [r for r in self._roteiros if r["id"] != roteiro_id]
        if len(self._roteiros) == antes:
            raise ValueError("roteiro nao encontrado")
        self._salvar()

    # ----- consulta ------------------------------------------------------

    def listar(self, busca: str = "") -> list[dict]:
        termo = _normalizar(str(busca or "").strip())
        saida = []
        for roteiro in self._roteiros:
            if termo:
                alvo = _normalizar(roteiro["titulo"] + " " +
                                   roteiro.get("problema", "") + " " +
                                   " ".join(p["texto"] for p in roteiro["passos"]))
                if termo not in alvo:
                    continue
            saida.append(self._copia(roteiro))
        saida.sort(key=lambda r: (-r["usos"], r["titulo"].lower()))
        return saida

    def resumo(self) -> dict:
        return {"roteiros": len(self._roteiros),
                "passos": sum(len(r["passos"]) for r in self._roteiros),
                "usos": sum(int(r.get("usos", 0)) for r in self._roteiros),
                "com_confirmacao": sum(
                    1 for r in self._roteiros for p in r["passos"]
                    if p.get("requer_confirmacao"))}

    # ----- uso -----------------------------------------------------------

    def montar(self, roteiro_id: str) -> str:
        roteiro = self.obter(roteiro_id)
        linhas = [roteiro["titulo"]]
        if roteiro["problema"]:
            linhas.append("Problema: " + roteiro["problema"])
        for i, passo in enumerate(roteiro["passos"], 1):
            marca = " [confirmar antes]" if passo["requer_confirmacao"] else ""
            linhas.append("%d. %s%s" % (i, passo["texto"], marca))
        return "\n".join(linhas)

    def registrar_uso(self, roteiro_id: str) -> dict:
        for roteiro in self._roteiros:
            if roteiro["id"] == roteiro_id:
                roteiro["usos"] = int(roteiro.get("usos", 0)) + 1
                self._salvar()
                return self._copia(roteiro)
        raise ValueError("roteiro nao encontrado")

    def texto_simples(self) -> str:
        itens = self.listar()
        if not itens:
            return "Nenhum roteiro guardado."
        linhas = ["Roteiros do assistente (%d):" % len(itens)]
        for roteiro in itens:
            linhas.append("- %s (%d passos, %d usos)" % (
                roteiro["titulo"], len(roteiro["passos"]), roteiro["usos"]))
        return "\n".join(linhas)
