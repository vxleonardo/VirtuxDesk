"""Notas de sessão do assistente de IA do Virtux Desk.

Módulo original do projeto de recriação do Virtux Desk.

Durante o atendimento o prestador anota o que importa daquela sessão
(o que pediu, o que achou, o que ficou pendente) e revisa no fim, no
estilo dos comentários de sessão dos programas de suporte remoto. As
notas ficam no diretório de dados do usuário, fora do repositório, uma
linha JSON por nota. Nota com cara de segredo (chave de API ou token
longo) é recusada: nota é texto de atendimento, não cofre. Este módulo
nunca lê a chave de API guardada.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from vd_assistente_config import diretorio_dados_usuario

_ARQUIVO = "assistente-notas.jsonl"
TEXTO_MAX = 500
SESSAO_MAX = 64

_RE_SEGREDO = re.compile(r"(sk-[A-Za-z0-9_-]{8,}|ghp_[A-Za-z0-9]{8,}|[A-Za-z0-9_-]{32,})")


def _agora() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _limpar(texto: str) -> str:
    return " ".join((texto or "").split())


@dataclass
class NotasAssistente:
    """Notas locais por sessão, guardadas fora do repositório."""

    _diretorio: Path = field(default_factory=diretorio_dados_usuario, repr=False)
    _relogio: object = field(default=_agora, repr=False)

    @property
    def caminho(self) -> Path:
        return self._diretorio / _ARQUIVO

    def _ler(self) -> list:
        if not self.caminho.exists():
            return []
        notas = []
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
            if isinstance(item, dict) and "sessao" in item and "texto" in item:
                notas.append(item)
        return notas

    def _gravar(self, notas: list) -> None:
        self._diretorio.mkdir(parents=True, exist_ok=True)
        texto = "".join(json.dumps(n, ensure_ascii=False) + "\n" for n in notas)
        self.caminho.write_text(texto, encoding="utf-8")

    def adicionar(self, sessao: str, texto: str) -> dict:
        """Guarda uma nota da sessão. Devolve a nota gravada.

        Recusa sessão ou texto vazios, texto acima do teto e qualquer
        texto com cara de segredo, sem gravar nada nesses casos.
        """
        sessao = _limpar(sessao)[:SESSAO_MAX]
        texto = _limpar(texto)
        if not sessao:
            raise ValueError("sessão vazia: informe a sessão da nota")
        if not texto:
            raise ValueError("nota vazia: escreva o texto da nota")
        if len(texto) > TEXTO_MAX:
            raise ValueError("nota longa demais: máximo de %d caracteres" % TEXTO_MAX)
        if _RE_SEGREDO.search(texto):
            raise ValueError("a nota parece conter um segredo; remova antes de guardar")
        nota = {"sessao": sessao, "quando": self._relogio(), "texto": texto}
        notas = self._ler()
        notas.append(nota)
        self._gravar(notas)
        return dict(nota)

    def listar(self, sessao: str | None = None) -> list:
        """Notas em ordem de chegada, só da sessão pedida se vier uma."""
        notas = self._ler()
        if sessao is None:
            return notas
        alvo = _limpar(sessao)
        return [n for n in notas if n.get("sessao") == alvo]

    def texto_da_sessao(self, sessao: str) -> str:
        """Notas da sessão em texto simples, uma por linha, pro chamado."""
        notas = self.listar(sessao)
        if not notas:
            return "Sem notas nesta sessão."
        linhas = ["Notas da sessão %s:" % _limpar(sessao)]
        for n in notas:
            linhas.append("- [%s] %s" % (n.get("quando", ""), n.get("texto", "")))
        return "\n".join(linhas)

    def limpar_sessao(self, sessao: str) -> int:
        """Apaga só as notas da sessão. Devolve quantas saíram."""
        alvo = _limpar(sessao)
        notas = self._ler()
        ficam = [n for n in notas if n.get("sessao") != alvo]
        removidas = len(notas) - len(ficam)
        if removidas:
            self._gravar(ficam)
        return removidas

    def resumo(self) -> dict:
        """Totais simples pro painel: notas e sessões com nota."""
        notas = self._ler()
        sessoes = sorted({n.get("sessao", "") for n in notas if n.get("sessao")})
        return {"notas": len(notas), "sessoes": len(sessoes), "lista_sessoes": sessoes}
