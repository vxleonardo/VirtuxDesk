"""Resumo de sessão do assistente de IA do Virtux Desk.

Módulo original do projeto de recriação do Virtux Desk. O TeamViewer
gera, com o Session Insights, um resumo curto de cada sessão de suporte
pra revisão depois do atendimento, com os passos do agente de IA
registrados. Aqui o resumo é local e simples: junta o histórico que já
mora na máquina do prestador e monta um texto curto, em português, pra
ele colar no chamado ou guardar junto do atendimento.

Regras desta camada:
- tudo é local e sem rede: lê o histórico e a configuração que já estão
  no diretório de dados do usuário, fora do repo;
- a chave de API nunca entra no resumo: qualquer detalhe que contenha
  a chave sai com ela trocada pela máscara, como no histórico;
- histórico vazio não é erro: o resumo diz que nada foi registrado;
- salvar grava `assistente-resumo.txt` no diretório de dados do
  usuário, nunca no repositório.
"""

from __future__ import annotations

from pathlib import Path

from vd_assistente_config import ConfigAssistente
from vd_assistente_historico import HistoricoAssistente, TIPOS_VALIDOS

_ARQUIVO_RESUMO = "assistente-resumo.txt"
_LIMITE_ITENS = 50
_ROTULOS = {
    "ligado": "ligado",
    "desligado": "desligado",
    "pedido": "pedidos",
    "confirmacao": "confirmações",
    "parada": "paradas",
    "teste": "testes",
    "voz": "pedidos por voz",
    "erro": "erros",
}


class ResumoAssistente:
    """Resumo curto e seguro das ações do assistente numa sessão."""

    def __init__(self, config: ConfigAssistente | None = None,
                 historico: HistoricoAssistente | None = None) -> None:
        self.config = config or ConfigAssistente.carregar()
        self.historico = historico or HistoricoAssistente(self.config)

    @property
    def caminho(self) -> Path:
        return self.config._diretorio / _ARQUIVO_RESUMO

    def _redigir(self, texto: str) -> str:
        chave = self.config._ler_chave_api()
        if chave and chave in texto:
            return texto.replace(chave, self.config.chave_api_mascarada()
                                 or "••••")
        return texto

    def gerar(self, limite: int = _LIMITE_ITENS) -> dict:
        """Monta o resumo em dict, pronto pra tela ou pra virar texto."""
        limite = max(1, min(int(limite or _LIMITE_ITENS), _LIMITE_ITENS))
        resumo_hist = self.historico.resumo()
        itens = self.historico.listar(limite=limite)
        por_tipo = {t: int(resumo_hist.get("por_tipo", {}).get(t, 0))
                    for t in TIPOS_VALIDOS}
        return {
            "modelo": self.config.model or "",
            "modo": self.config.mode,
            "ligado": bool(self.config.enabled),
            "voz_ligada": bool(self.config.voice_enabled),
            "tem_chave_api": self.config.tem_chave_api(),
            "chave_api": self.config.chave_api_mascarada(),
            "total": int(resumo_hist.get("total", 0)),
            "por_tipo": por_tipo,
            "primeira_em": resumo_hist.get("primeira_em", ""),
            "ultima_em": resumo_hist.get("ultima_em", ""),
            "itens": [
                {"em": i["em"], "tipo": i["tipo"],
                 "detalhe": self._redigir(i["detalhe"])}
                for i in itens
            ],
        }

    def texto(self, limite: int = _LIMITE_ITENS) -> str:
        """Resumo em texto simples, uma informação por linha."""
        dados = self.gerar(limite=limite)
        linhas = ["Resumo do assistente — Virtux Desk"]
        modelo = dados["modelo"] or "nenhum modelo escolhido"
        linhas.append("Modelo: %s (%s)" % (modelo, dados["modo"]))
        linhas.append("Assistente: %s" % (
            "ligado" if dados["ligado"] else "desligado"))
        linhas.append("Voz: %s" % (
            "ligada, pt-BR" if dados["voz_ligada"] else "desligada"))
        if dados["total"] == 0:
            linhas.append("Nenhuma ação registrada ainda.")
            return "\n".join(linhas) + "\n"
        linhas.append("Período: %s a %s" % (
            dados["primeira_em"] or "-", dados["ultima_em"] or "-"))
        partes = ["%s %s" % (dados["por_tipo"][t], _ROTULOS[t])
                  for t in TIPOS_VALIDOS if dados["por_tipo"][t]]
        linhas.append("Ações: %d no total (%s)." % (
            dados["total"], ", ".join(partes)))
        linhas.append("Últimas ações:")
        for item in dados["itens"]:
            detalhe = item["detalhe"]
            sufixo = " — %s" % detalhe if detalhe else ""
            linhas.append("- [%s] %s%s" % (
                item["em"], item["tipo"], sufixo))
        return "\n".join(linhas) + "\n"

    def salvar(self, limite: int = _LIMITE_ITENS) -> Path:
        """Grava o texto do resumo no diretório de dados do usuário."""
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        self.caminho.write_text(self.texto(limite=limite),
                                encoding="utf-8")
        return self.caminho
