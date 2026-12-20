"""Pendências pós-sessão do assistente de IA do Virtux Desk.

Módulo original do projeto de recriação do Virtux Desk.

No fim do atendimento quase sempre sobra um próximo passo: voltar pra
conferir, mandar um arquivo, reagendar. Programas de suporte remoto com
IA, como o Session Insights do TeamViewer, sugerem esses próximos
passos a partir do que aconteceu na sessão. Aqui eles viram uma lista
local de pendências por sessão, guardada no diretório de dados do
usuário, fora do repositório, uma linha JSON por pendência. Cada item
nasce aberto, pode ser concluído e reaberto, e tem prioridade simples
(baixa, normal ou alta). Texto com cara de segredo (chave de API ou
token longo) é recusado: pendência é texto de atendimento, não cofre.
Este módulo nunca lê a chave de API guardada.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from vd_assistente_config import diretorio_dados_usuario

_ARQUIVO = "assistente-pendencias.jsonl"
TEXTO_MAX = 200
SESSAO_MAX = 64
PRIORIDADES = ("baixa", "normal", "alta")
_ORDEM = {"alta": 0, "normal": 1, "baixa": 2}

_RE_SEGREDO = re.compile(r"(sk-[A-Za-z0-9_-]{8,}|ghp_[A-Za-z0-9]{8,}|[A-Za-z0-9_-]{32,})")


def _agora() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _limpar(texto: str) -> str:
    return " ".join((texto or "").split())


@dataclass
class PendenciasAssistente:
    """Pendências locais por sessão, guardadas fora do repositório."""

    _diretorio: Path = field(default_factory=diretorio_dados_usuario, repr=False)
    _relogio: object = field(default=_agora, repr=False)

    @property
    def caminho(self) -> Path:
        return self._diretorio / _ARQUIVO

    def _ler(self) -> list:
        if not self.caminho.exists():
            return []
        itens = []
        try:
            linhas = self.caminho.read_text(encoding="utf-8").splitlines()
        except OSError:
            return []
        for linha in linhas:
            linha = linha.strip()
            if not linha:
                continue
            try:
                item = json.loads(linha)
            except ValueError:
                continue
            if isinstance(item, dict) and "id" in item and "texto" in item:
                itens.append(item)
        return itens

    def _gravar(self, itens: list) -> None:
        self._diretorio.mkdir(parents=True, exist_ok=True)
        texto = "".join(json.dumps(i, ensure_ascii=False) + "\n" for i in itens)
        self.caminho.write_text(texto, encoding="utf-8")

    def adicionar(self, sessao: str, texto: str, prioridade: str = "normal") -> dict:
        """Guarda uma pendência aberta da sessão. Devolve a pendência.

        Recusa sessão ou texto vazios, texto acima do teto, prioridade
        fora da lista e qualquer texto com cara de segredo, sem gravar
        nada nesses casos.
        """
        sessao = _limpar(sessao)[:SESSAO_MAX]
        texto = _limpar(texto)
        prioridade = _limpar(prioridade).lower() or "normal"
        if not sessao:
            raise ValueError("sessão vazia: informe a sessão da pendência")
        if not texto:
            raise ValueError("pendência vazia: escreva o próximo passo")
        if len(texto) > TEXTO_MAX:
            raise ValueError("pendência longa demais: máximo de %d caracteres" % TEXTO_MAX)
        if prioridade not in PRIORIDADES:
            raise ValueError("prioridade inválida: use baixa, normal ou alta")
        if _RE_SEGREDO.search(texto):
            raise ValueError("a pendência parece conter um segredo; remova antes de guardar")
        itens = self._ler()
        novo_id = max([int(i.get("id", 0)) for i in itens], default=0) + 1
        item = {"id": novo_id, "sessao": sessao, "quando": self._relogio(),
                "texto": texto, "prioridade": prioridade, "feita": False}
        itens.append(item)
        self._gravar(itens)
        return dict(item)

    def listar(self, sessao: str | None = None, so_abertas: bool = False) -> list:
        """Pendências por prioridade (alta primeiro) e depois por chegada."""
        itens = self._ler()
        if sessao is not None:
            alvo = _limpar(sessao)
            itens = [i for i in itens if i.get("sessao") == alvo]
        if so_abertas:
            itens = [i for i in itens if not i.get("feita")]
        return sorted(itens, key=lambda i: (_ORDEM.get(i.get("prioridade"), 1), int(i.get("id", 0))))

    def _mudar(self, item_id: int, feita: bool) -> dict:
        itens = self._ler()
        for item in itens:
            if int(item.get("id", 0)) == int(item_id):
                item["feita"] = feita
                item["mudou_em"] = self._relogio()
                self._gravar(itens)
                return dict(item)
        raise ValueError("pendência não encontrada: %s" % item_id)

    def concluir(self, item_id: int) -> dict:
        """Marca a pendência como feita."""
        return self._mudar(item_id, True)

    def reabrir(self, item_id: int) -> dict:
        """Volta a pendência pra aberta."""
        return self._mudar(item_id, False)

    def texto_da_sessao(self, sessao: str) -> str:
        """Pendências abertas da sessão em texto simples, pro chamado."""
        abertas = self.listar(sessao, so_abertas=True)
        if not abertas:
            return "Sem pendências abertas nesta sessão."
        linhas = ["Próximos passos da sessão %s:" % _limpar(sessao)]
        for i in abertas:
            linhas.append("- [%s] %s" % (i.get("prioridade", "normal"), i.get("texto", "")))
        return "\n".join(linhas)

    def resumo(self) -> dict:
        """Totais simples pro painel: abertas, feitas e altas abertas."""
        itens = self._ler()
        abertas = [i for i in itens if not i.get("feita")]
        return {"total": len(itens), "abertas": len(abertas),
                "feitas": len(itens) - len(abertas),
                "altas_abertas": len([i for i in abertas if i.get("prioridade") == "alta"])}
