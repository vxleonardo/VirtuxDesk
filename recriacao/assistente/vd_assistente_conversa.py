"""Conversa da sessao do assistente do Virtux Desk.

Modulo original do projeto de recriacao do Virtux Desk. Assistentes
contextuais dentro da sessao, como o CoPilot/Tia do TeamViewer, so
acertam o diagnostico enquanto lembram o que ja foi dito e tentado
naquela sessao; sem um teto, a conversa cresce sem fim, custa cada vez
mais e empurra pra fora justamente o fato importante do comeco. Aqui a
conversa de cada sessao mora local, na maquina do prestador, com teto
de trocas e de caracteres: o que nao esta fixado sai pelo comeco quando
o teto chega, fato fixado pelo prestador nunca sai sozinho, e encerrar
a sessao apaga a conversa dela.

Regras desta camada:
- tudo mora no diretorio de dados do usuario, fora do repo; nada de
  rede, nada de backend e o modulo nunca le a chave de API;
- papel so pode ser "prestador" ou "assistente"; texto de 1 a 4000
  caracteres; texto com cara de segredo e recusado;
- limites locais validados: maximo de trocas por sessao de 10 a 200
  (padrao 60) e maximo de caracteres de 1000 a 100000 (padrao 20000);
- ao passar de um teto, saem as trocas nao fixadas mais antigas;
  se so restarem fixadas e o teto estiver cheio, a troca nova e
  recusada com motivo simples, nunca expulsa uma fixada;
- `contexto()` monta o texto pro motor com as fixadas primeiro
  (marcadas) e depois as recentes na ordem, dentro do teto de
  caracteres; `resumo()` so consulta;
- relogio injetavel nos metodos, pra testar sem esperar de verdade.
"""

from __future__ import annotations

import json
import re
import time
from pathlib import Path

from vd_assistente_config import ConfigAssistente

_ARQUIVO = "assistente-conversa.json"
_PAPEIS = ("prestador", "assistente")
_MAX_TEXTO = 4000
_SEGREDO = re.compile(
    r"(senha|password|passwd|api[_-]?key|chave[_-]?api|token|segredo|secret)",
    re.IGNORECASE,
)


def _parece_segredo(texto: str) -> bool:
    return bool(_SEGREDO.search(texto or ""))


class ConversaAssistente:
    """Conversa por sessao com teto, fatos fixados e limpeza no fim."""

    def __init__(self, config: ConfigAssistente | None = None) -> None:
        self.config = config or ConfigAssistente.carregar()
        self._limites = self._padrao()
        self._sessoes: dict[str, list[dict]] = {}
        self._carregar()

    # ----- caminhos e persistencia -----------------------------------

    @property
    def _diretorio(self) -> Path:
        return self.config._diretorio

    @property
    def caminho(self) -> Path:
        return self._diretorio / _ARQUIVO

    def _salvar(self) -> None:
        self._diretorio.mkdir(parents=True, exist_ok=True)
        dados = {"limites": self._limites, "sessoes": self._sessoes}
        tmp = self.caminho.with_suffix(".tmp")
        tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        tmp.replace(self.caminho)

    def _carregar(self) -> None:
        try:
            dados = json.loads(self.caminho.read_text(encoding="utf-8"))
            self._limites = self._validar(dados.get("limites", {}))
            bruto = dados.get("sessoes", {})
            if isinstance(bruto, dict):
                self._sessoes = {
                    str(k): [t for t in v if isinstance(t, dict)]
                    for k, v in bruto.items() if isinstance(v, list)}
        except Exception:
            self._limites = self._padrao()
            self._sessoes = {}

    # ----- limites -----------------------------------------------------

    def _padrao(self) -> dict:
        return {"max_trocas": 60, "max_caracteres": 20000}

    def _validar(self, limites: dict) -> dict:
        saida = self._padrao()
        if "max_trocas" in limites:
            valor = int(limites["max_trocas"])
            if not (10 <= valor <= 200):
                raise ValueError("max_trocas fora da faixa 10 a 200")
            saida["max_trocas"] = valor
        if "max_caracteres" in limites:
            valor = int(limites["max_caracteres"])
            if not (1000 <= valor <= 100000):
                raise ValueError("max_caracteres fora da faixa 1000 a 100000")
            saida["max_caracteres"] = valor
        return saida

    def limites(self) -> dict:
        return dict(self._limites)

    def definir_limites(self, max_trocas=None, max_caracteres=None) -> dict:
        novo = dict(self._limites)
        if max_trocas is not None:
            novo["max_trocas"] = max_trocas
        if max_caracteres is not None:
            novo["max_caracteres"] = max_caracteres
        self._limites = self._validar(novo)
        for sessao in list(self._sessoes):
            self._aparar(sessao)
        self._salvar()
        return self.limites()

    # ----- trocas ------------------------------------------------------

    def _caracteres(self, sessao: str) -> int:
        return sum(len(t.get("texto", "")) for t in self._sessoes.get(sessao, []))

    def _aparar(self, sessao: str) -> None:
        trocas = self._sessoes.get(sessao, [])
        while (len(trocas) > self._limites["max_trocas"]
               or self._caracteres(sessao) > self._limites["max_caracteres"]):
            for i, troca in enumerate(trocas):
                if not troca.get("fixada"):
                    trocas.pop(i)
                    break
            else:
                break

    def adicionar(self, sessao: str, papel: str, texto: str,
                  agora: float | None = None) -> dict:
        sessao = str(sessao or "").strip()
        if not sessao:
            raise ValueError("sessao vazia")
        if _parece_segredo(sessao):
            raise ValueError("sessao com cara de segredo")
        if papel not in _PAPEIS:
            raise ValueError("papel deve ser prestador ou assistente")
        texto = str(texto or "").strip()
        if not texto:
            raise ValueError("texto vazio")
        if len(texto) > _MAX_TEXTO:
            raise ValueError("texto acima de %d caracteres" % _MAX_TEXTO)
        if _parece_segredo(texto):
            raise ValueError("texto com cara de segredo foi recusado")
        trocas = self._sessoes.setdefault(sessao, [])
        troca = {"papel": papel, "texto": texto,
                 "quando": agora if agora is not None else time.time(),
                 "fixada": False}
        trocas.append(troca)
        antes = len(trocas)
        self._aparar(sessao)
        if troca not in trocas:
            raise ValueError(
                "conversa cheia so com fatos fixados; desafixe ou encerre")
        self._salvar()
        return {"sessao": sessao, "trocas": len(trocas),
                "descartadas": antes - len(trocas),
                "caracteres": self._caracteres(sessao)}

    def _troca(self, sessao: str, indice: int) -> dict:
        trocas = self._sessoes.get(str(sessao), [])
        if not (0 <= indice < len(trocas)):
            raise ValueError("troca nao encontrada")
        return trocas[indice]

    def fixar(self, sessao: str, indice: int) -> dict:
        troca = self._troca(sessao, indice)
        troca["fixada"] = True
        self._salvar()
        return dict(troca)

    def desafixar(self, sessao: str, indice: int) -> dict:
        troca = self._troca(sessao, indice)
        troca["fixada"] = False
        self._aparar(str(sessao))
        self._salvar()
        return dict(troca)

    def listar(self, sessao: str) -> list[dict]:
        return [dict(t) for t in self._sessoes.get(str(sessao), [])]

    def contexto(self, sessao: str) -> str:
        trocas = self._sessoes.get(str(sessao), [])
        fixadas = [t for t in trocas if t.get("fixada")]
        recentes = [t for t in trocas if not t.get("fixada")]
        linhas = []
        for t in fixadas:
            linhas.append("[fixado] %s: %s" % (t["papel"], t["texto"]))
        for t in recentes:
            linhas.append("%s: %s" % (t["papel"], t["texto"]))
        texto = "\n".join(linhas)
        teto = self._limites["max_caracteres"]
        if len(texto) > teto:
            texto = texto[-teto:]
        return texto

    def encerrar(self, sessao: str) -> int:
        trocas = self._sessoes.pop(str(sessao), [])
        if trocas:
            self._salvar()
        return len(trocas)

    def resumo(self) -> dict:
        return {
            "sessoes": len(self._sessoes),
            "trocas": sum(len(v) for v in self._sessoes.values()),
            "fixadas": sum(1 for v in self._sessoes.values()
                           for t in v if t.get("fixada")),
            "limites": self.limites(),
        }
