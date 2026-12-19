"""Histórico local de ações do assistente de IA do Virtux Desk.

Módulo original do projeto de recriação do Virtux Desk. TeamViewer e
AnyDesk guardam um registro de auditoria das sessões (o que aconteceu,
quando e por quanto tempo) pra revisão depois do atendimento. Aqui o
mesmo cuidado vale pras ações do assistente do prestador: cada pedido,
confirmação, parada e teste fica anotado num histórico local.

Regras desta camada:
- o histórico mora no diretório de dados do usuário, fora do repo, em
  arquivo de linhas JSON (uma ação por linha, só acrescenta no fim);
- a chave de API nunca entra: detalhe que contenha a chave sai com ela
  trocada pela máscara, e registrar devolve já a linha redigida;
- tipo fora da lista, detalhe vazio demais ou linha quebrada no arquivo
  nunca quebram a leitura: tipo inválido é recusado na escrita e linha
  quebrada é ignorada na leitura;
- nada sai pela rede: registrar, listar, resumir e limpar são locais.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from vd_assistente_config import ConfigAssistente

TIPOS_VALIDOS = ("ligado", "desligado", "pedido", "confirmacao",
                 "parada", "teste", "voz", "erro")
_ARQUIVO_HISTORICO = "assistente-historico.jsonl"
_LIMITE_DETALHE = 500
_LIMITE_LISTA = 200


def _agora_padrao() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class HistoricoAssistente:
    """Histórico local e seguro das ações do assistente."""

    def __init__(self, config: ConfigAssistente | None = None) -> None:
        self.config = config or ConfigAssistente.carregar()

    @property
    def caminho(self) -> Path:
        return self.config._diretorio / _ARQUIVO_HISTORICO

    def _redigir(self, texto: str) -> str:
        chave = self.config._ler_chave_api()
        if chave and chave in texto:
            return texto.replace(chave, self.config.chave_api_mascarada()
                                 or "••••")
        return texto

    def registrar(self, tipo: str, detalhe: str = "",
                  agora: str | None = None) -> dict:
        """Anota uma ação e devolve a linha gravada (já redigida)."""
        tipo = (tipo or "").strip().lower()
        if tipo not in TIPOS_VALIDOS:
            raise ValueError(
                "tipo inválido: %r (esperado um de %s)"
                % (tipo, TIPOS_VALIDOS))
        detalhe = self._redigir(str(detalhe or "").strip())
        if len(detalhe) > _LIMITE_DETALHE:
            detalhe = detalhe[:_LIMITE_DETALHE]
        linha = {"em": agora or _agora_padrao(), "tipo": tipo,
                 "detalhe": detalhe}
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        with self.caminho.open("a", encoding="utf-8") as arq:
            arq.write(json.dumps(linha, ensure_ascii=False) + "\n")
        return dict(linha)

    def _ler_todas(self) -> list[dict]:
        if not self.caminho.exists():
            return []
        linhas = []
        try:
            texto = self.caminho.read_text(encoding="utf-8")
        except OSError:
            return []
        for bruto in texto.splitlines():
            bruto = bruto.strip()
            if not bruto:
                continue
            try:
                item = json.loads(bruto)
            except ValueError:
                continue
            if not isinstance(item, dict):
                continue
            if item.get("tipo") not in TIPOS_VALIDOS:
                continue
            linhas.append({"em": str(item.get("em", "")),
                           "tipo": item["tipo"],
                           "detalhe": self._redigir(
                               str(item.get("detalhe", "")))})
        return linhas

    def listar(self, limite: int = 50, tipo: str | None = None) -> list[dict]:
        """Últimas ações, da mais antiga pra mais nova do recorte."""
        if tipo is not None:
            tipo = str(tipo).strip().lower()
            if tipo not in TIPOS_VALIDOS:
                raise ValueError(
                    "tipo inválido: %r (esperado um de %s)"
                    % (tipo, TIPOS_VALIDOS))
        linhas = self._ler_todas()
        if tipo:
            linhas = [l for l in linhas if l["tipo"] == tipo]
        limite = max(1, min(int(limite or 50), _LIMITE_LISTA))
        return linhas[-limite:]

    def resumo(self) -> dict:
        """Totais por tipo, com primeira e última ação anotadas."""
        linhas = self._ler_todas()
        por_tipo = {t: 0 for t in TIPOS_VALIDOS}
        for linha in linhas:
            por_tipo[linha["tipo"]] += 1
        return {
            "total": len(linhas),
            "por_tipo": por_tipo,
            "primeira_em": linhas[0]["em"] if linhas else "",
            "ultima_em": linhas[-1]["em"] if linhas else "",
            "ultimo_tipo": linhas[-1]["tipo"] if linhas else "",
        }

    def limpar(self) -> int:
        """Apaga o histórico local e devolve quantas linhas saíram."""
        total = len(self._ler_todas())
        try:
            self.caminho.unlink()
        except FileNotFoundError:
            return 0
        return total
