"""Exportação de auditoria do assistente de IA do Virtux Desk.

Módulo original do projeto de recriação do Virtux Desk. TeamViewer e
AnyDesk permitem exportar o registro da sessão (auditoria e relatório
de conexão) pra anexar ao chamado e revisar depois. Aqui o mesmo vale
pro histórico local do assistente do prestador: exportar o recorte
escolhido em CSV ou JSON, pronto pra anexar.

Regras desta camada:
- a fonte é só o histórico local (`vd_assistente_historico.py`); nada
  sai pela rede e nada novo é coletado da máquina;
- filtro por período (de/até, texto ISO) e por tipo, sempre opcional;
  tipo fora da lista é recusado, igual na escrita do histórico;
- a chave de API nunca entra: as linhas já vêm redigidas do histórico
  e, por defesa, se a chave crua aparecer no texto final a exportação
  é recusada em vez de gravar;
- salvar grava `assistente-auditoria.csv` ou
  `assistente-auditoria.json` no diretório de dados do usuário, fora
  do repositório.
"""

from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone
from pathlib import Path

from vd_assistente_config import ConfigAssistente
from vd_assistente_historico import TIPOS_VALIDOS, HistoricoAssistente

FORMATOS_VALIDOS = ("csv", "json")
_ARQUIVOS = {"csv": "assistente-auditoria.csv",
             "json": "assistente-auditoria.json"}


def _agora_padrao() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class ExportacaoAssistente:
    """Exporta o histórico local do assistente pra anexar ao chamado."""

    def __init__(self, config: ConfigAssistente | None = None,
                 historico: HistoricoAssistente | None = None) -> None:
        self.config = config or ConfigAssistente.carregar()
        self.historico = historico or HistoricoAssistente(self.config)

    def coletar(self, de: str | None = None, ate: str | None = None,
                tipo: str | None = None) -> list[dict]:
        """Recorte do histórico, da ação mais antiga pra mais nova."""
        if tipo is not None:
            tipo = str(tipo).strip().lower()
            if tipo not in TIPOS_VALIDOS:
                raise ValueError(
                    "tipo inválido: %r (esperado um de %s)"
                    % (tipo, TIPOS_VALIDOS))
        de = str(de).strip() if de else ""
        ate = str(ate).strip() if ate else ""
        if de and ate and de > ate:
            raise ValueError("período invertido: de depois de até")
        linhas = self.historico._ler_todas()
        if tipo:
            linhas = [l for l in linhas if l["tipo"] == tipo]
        if de:
            linhas = [l for l in linhas if l["em"] >= de]
        if ate:
            linhas = [l for l in linhas if l["em"] <= ate]
        return linhas

    def _conferir_sem_chave(self, texto: str) -> str:
        chave = self.config._ler_chave_api()
        if chave and chave in texto:
            raise ValueError(
                "exportação recusada: a chave de API apareceria no arquivo")
        return texto

    def gerar(self, formato: str = "csv", de: str | None = None,
              ate: str | None = None, tipo: str | None = None,
              agora: str | None = None) -> str:
        """Texto da exportação no formato pedido, já conferido."""
        formato = str(formato or "").strip().lower()
        if formato not in FORMATOS_VALIDOS:
            raise ValueError(
                "formato inválido: %r (esperado um de %s)"
                % (formato, FORMATOS_VALIDOS))
        linhas = self.coletar(de=de, ate=ate, tipo=tipo)
        if formato == "csv":
            saida = io.StringIO()
            autor = csv.writer(saida, lineterminator="\n")
            autor.writerow(["em", "tipo", "detalhe"])
            for linha in linhas:
                autor.writerow([linha["em"], linha["tipo"],
                                linha["detalhe"]])
            return self._conferir_sem_chave(saida.getvalue())
        por_tipo = {t: 0 for t in TIPOS_VALIDOS}
        for linha in linhas:
            por_tipo[linha["tipo"]] += 1
        pacote = {
            "gerado_em": agora or _agora_padrao(),
            "total": len(linhas),
            "por_tipo": por_tipo,
            "itens": linhas,
        }
        texto = json.dumps(pacote, ensure_ascii=False, indent=2) + "\n"
        return self._conferir_sem_chave(texto)

    def salvar(self, formato: str = "csv", de: str | None = None,
               ate: str | None = None, tipo: str | None = None,
               agora: str | None = None) -> Path:
        """Grava a exportação no diretório de dados e devolve o caminho."""
        formato = str(formato or "").strip().lower()
        texto = self.gerar(formato, de=de, ate=ate, tipo=tipo, agora=agora)
        destino = self.config._diretorio / _ARQUIVOS[formato]
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(texto, encoding="utf-8")
        return destino
