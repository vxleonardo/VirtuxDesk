"""Modos de trabalho do assistente de IA do Virtux Desk.

Módulo original do projeto de recriação do Virtux Desk.

O prestador escolhe, no painel, o quanto o assistente pode fazer na
sessão: só orientar por conversa, diagnosticar com leitura da tela sem
mexer em nada, ou resolver agindo na máquina. O padrão é o modo mais
seguro, orientar. A escolha fica no diretório de dados do usuário, fora
do repositório, e este módulo nunca lê a chave de API.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from vd_assistente_config import diretorio_dados_usuario

_ARQUIVO = "assistente-modo-trabalho.json"

# Cada modo: rótulo, descrição, pode ler a tela, pode executar ação.
MODOS_TRABALHO = {
    "orientar": {
        "rotulo": "Orientar",
        "descricao": "Só conversa e sugere os passos. Não lê a tela e não mexe na máquina.",
        "pode_ler_tela": False,
        "pode_executar": False,
    },
    "diagnosticar": {
        "rotulo": "Diagnosticar",
        "descricao": "Lê a tela da sessão e analisa o problema. Não mexe na máquina.",
        "pode_ler_tela": True,
        "pode_executar": False,
    },
    "resolver": {
        "rotulo": "Resolver",
        "descricao": "Lê a tela e age na máquina pelo caminho normal, com confirmação nas ações que não têm volta.",
        "pode_ler_tela": True,
        "pode_executar": True,
    },
}

MODO_PADRAO = "orientar"

ACOES = ("conversar", "ler_tela", "executar", "irreversivel")


@dataclass
class ModosAssistente:
    """Escolha do modo de trabalho, guardada fora do repositório."""

    modo: str = MODO_PADRAO
    _diretorio: Path = field(default_factory=diretorio_dados_usuario, repr=False)

    def __post_init__(self) -> None:
        self.validar()

    def validar(self) -> None:
        if self.modo not in MODOS_TRABALHO:
            raise ValueError(
                "modo de trabalho inválido: %r (esperado um de %s)"
                % (self.modo, tuple(MODOS_TRABALHO))
            )

    @property
    def caminho(self) -> Path:
        return self._diretorio / _ARQUIVO

    # ----- persistência ---------------------------------------------

    def salvar(self) -> Path:
        self.validar()
        self._diretorio.mkdir(parents=True, exist_ok=True)
        texto = json.dumps({"modo_trabalho": self.modo}, ensure_ascii=False, indent=2)
        self.caminho.write_text(texto + "\n", encoding="utf-8")
        return self.caminho

    @classmethod
    def carregar(cls, diretorio: Path | None = None) -> "ModosAssistente":
        base = diretorio or diretorio_dados_usuario()
        caminho = base / _ARQUIVO
        if not caminho.exists():
            return cls(_diretorio=base)
        try:
            dados = json.loads(caminho.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return cls(_diretorio=base)
        if not isinstance(dados, dict) or "api_key" in dados or "chave" in dados:
            return cls(_diretorio=base)
        modo = dados.get("modo_trabalho", MODO_PADRAO)
        if modo not in MODOS_TRABALHO:
            return cls(_diretorio=base)
        return cls(modo=modo, _diretorio=base)

    def definir(self, modo: str) -> dict:
        """Troca o modo, salva e devolve a visão segura da escolha."""
        anterior = self.modo
        self.modo = modo
        self.validar()
        self.salvar()
        visao = self.visao()
        visao["anterior"] = anterior
        return visao

    # ----- consulta ---------------------------------------------------

    def visao(self) -> dict:
        """Visão segura pro painel: modo, rótulo e o que ele permite."""
        info = MODOS_TRABALHO[self.modo]
        return {
            "modo": self.modo,
            "rotulo": info["rotulo"],
            "descricao": info["descricao"],
            "pode_ler_tela": info["pode_ler_tela"],
            "pode_executar": info["pode_executar"],
        }

    @staticmethod
    def catalogo() -> list:
        """Lista dos modos pro painel montar a escolha, na ordem segura."""
        return [
            {"modo": chave, **info} for chave, info in MODOS_TRABALHO.items()
        ]

    def pode(self, acao: str) -> tuple:
        """Diz se a ação cabe no modo atual. Devolve (permitido, motivo).

        Ação irreversível só cabe em resolver e mesmo assim pede a
        confirmação do prestador no caminho normal da ponte.
        """
        if acao not in ACOES:
            return (False, "Ação desconhecida: %s." % acao)
        info = MODOS_TRABALHO[self.modo]
        if acao == "conversar":
            return (True, "")
        if acao == "ler_tela":
            if info["pode_ler_tela"]:
                return (True, "")
            return (
                False,
                "No modo Orientar o assistente não lê a tela. Troque pra Diagnosticar ou Resolver.",
            )
        if acao == "executar":
            if info["pode_executar"]:
                return (True, "")
            return (
                False,
                "No modo %s o assistente não mexe na máquina. Troque pra Resolver pra ele agir."
                % info["rotulo"],
            )
        # irreversivel
        if not info["pode_executar"]:
            return (
                False,
                "No modo %s o assistente não mexe na máquina. Troque pra Resolver pra ele agir."
                % info["rotulo"],
            )
        return (True, "requer_confirmacao")
