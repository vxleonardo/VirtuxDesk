# Virtux Desk - recriacao do assistente: pre-voo da sessao (original)
# Antes do primeiro pedido de uma sessao, varios modulos locais ja
# sabem responder pedacos da pergunta "da pra comecar agora?": a
# prontidao diz se esta ligado, com modelo e chave; o consentimento diz
# se o cliente aceitou; o horario diz se esta dentro da janela; os
# limites e o custo dizem se ainda cabe pedido. Este modulo junta essas
# respostas num retrato unico, em linguagem simples, separando o que
# bloqueia de verdade do que e so aviso. As fontes sao injetaveis (o
# painel passa as funcoes ou os retratos que ja tem); o modulo nao le
# a chave, nao chama o provedor e nao executa pedido nenhum. O ultimo
# pre-voo fica guardado em assistente-prevoo.json, no diretorio de
# dados do usuario, fora do repo, recusando qualquer texto com cara
# de segredo.
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

_ARQUIVO = "assistente-prevoo.json"
_VERSAO = 1
_SEGREDO_RE = re.compile(
    r"(sk-[A-Za-z0-9_-]{8,}|api[_ ]?key\s*[:=]|senha\s*[:=]|password\s*[:=]|"
    r"token\s*[:=]\s*\S{8,}|bearer\s+[A-Za-z0-9._-]{8,})",
    re.IGNORECASE,
)
# Cada item: (chave, rotulo). A ordem e a ordem de exibicao no painel.
_ITENS = (
    ("ligado", "Assistente ligado"),
    ("modelo", "Modelo escolhido"),
    ("chave", "Chave guardada"),
    ("consentimento", "Consentimento do cliente"),
    ("horario", "Dentro da janela de uso"),
    ("limites", "Limite de pedidos"),
    ("custo", "Orcamento do mes"),
    ("sessao", "Sessao aberta"),
)
_CHAVES = {c for c, _ in _ITENS}
_ROTULOS = dict(_ITENS)
_NIVEIS = ("ok", "aviso", "bloqueio")


def _agora_padrao() -> datetime:
    return datetime.now()


def _texto(valor, teto=200):
    if not isinstance(valor, str):
        return ""
    return " ".join(valor.split())[:teto]


class PrevooAssistente:
    """Pre-voo local: junta as conferencias antes do primeiro pedido."""

    def __init__(self, diretorio_dados, agora=None):
        self._dir = Path(diretorio_dados)
        self._caminho = self._dir / _ARQUIVO
        self._agora = agora or _agora_padrao
        self._fontes = {}

    # ---------- fontes ----------
    def registrar_fonte(self, chave, fonte):
        """Registra a fonte de um item: funcao sem argumentos que
        devolve (nivel, detalhe) ou um dict {nivel, detalhe}."""
        if chave not in _CHAVES:
            return False, {"motivo": f"item desconhecido: {chave}"}
        if not callable(fonte):
            return False, {"motivo": "a fonte precisa ser uma funcao"}
        self._fontes[chave] = fonte
        return True, {"item": chave}

    def _avaliar_item(self, chave):
        fonte = self._fontes.get(chave)
        if fonte is None:
            return {"item": chave, "rotulo": _ROTULOS[chave],
                    "nivel": "aviso", "detalhe": "sem conferencia ligada"}
        try:
            bruto = fonte()
        except Exception:
            return {"item": chave, "rotulo": _ROTULOS[chave],
                    "nivel": "bloqueio", "detalhe": "a conferencia falhou"}
        if isinstance(bruto, dict):
            nivel, detalhe = bruto.get("nivel"), bruto.get("detalhe", "")
        elif isinstance(bruto, (tuple, list)) and len(bruto) == 2:
            nivel, detalhe = bruto
        else:
            nivel, detalhe = None, ""
        if nivel not in _NIVEIS:
            return {"item": chave, "rotulo": _ROTULOS[chave],
                    "nivel": "bloqueio", "detalhe": "resposta da conferencia invalida"}
        detalhe = _texto(detalhe)
        if detalhe and _SEGREDO_RE.search(detalhe):
            detalhe = "detalhe escondido por seguranca"
        return {"item": chave, "rotulo": _ROTULOS[chave],
                "nivel": nivel, "detalhe": detalhe}

    # ---------- avaliacao ----------
    def avaliar(self):
        """Confere todos os itens e devolve o retrato completo."""
        itens = [self._avaliar_item(c) for c, _ in _ITENS]
        bloqueios = [i for i in itens if i["nivel"] == "bloqueio"]
        avisos = [i for i in itens if i["nivel"] == "aviso"]
        return {
            "pode_iniciar": not bloqueios,
            "bloqueios": len(bloqueios),
            "avisos": len(avisos),
            "itens": itens,
            "avaliado_em": self._agora().isoformat(timespec="seconds"),
        }

    def pode_iniciar(self):
        """So consulta: (True/False, motivos de bloqueio em texto)."""
        retrato = self.avaliar()
        motivos = [f"{i['rotulo']}: {i['detalhe'] or 'nao conferido'}"
                   for i in retrato["itens"] if i["nivel"] == "bloqueio"]
        return retrato["pode_iniciar"], motivos

    # ---------- guardar / carregar ----------
    def salvar(self):
        """Grava o retrato atual. Recusa se algo tiver cara de segredo."""
        retrato = self.avaliar()
        pacote = {"versao": _VERSAO, "retrato": retrato}
        texto = json.dumps(pacote, ensure_ascii=False, indent=1)
        if _SEGREDO_RE.search(texto):
            return False, {"motivo": "o retrato tem texto com cara de segredo"}
        self._dir.mkdir(parents=True, exist_ok=True)
        self._caminho.write_text(texto, encoding="utf-8")
        return True, {"arquivo": _ARQUIVO, "pode_iniciar": retrato["pode_iniciar"],
                      "bloqueios": retrato["bloqueios"], "avisos": retrato["avisos"]}

    def carregar(self):
        """Le o ultimo pre-voo guardado; invalido devolve None."""
        try:
            pacote = json.loads(self._caminho.read_text(encoding="utf-8"))
        except Exception:
            return None
        if not isinstance(pacote, dict) or pacote.get("versao") != _VERSAO:
            return None
        retrato = pacote.get("retrato")
        if not isinstance(retrato, dict) or not isinstance(retrato.get("itens"), list):
            return None
        if _SEGREDO_RE.search(json.dumps(retrato, ensure_ascii=False)):
            return None
        return retrato

    # ---------- visoes ----------
    def resumo(self) -> dict:
        retrato = self.avaliar()
        return {"pode_iniciar": retrato["pode_iniciar"],
                "bloqueios": retrato["bloqueios"], "avisos": retrato["avisos"],
                "itens": len(retrato["itens"]),
                "fontes_ligadas": len(self._fontes)}

    def texto_simples(self) -> str:
        retrato = self.avaliar()
        if retrato["pode_iniciar"] and retrato["avisos"] == 0:
            return "Pre-voo do assistente: tudo certo, da pra comecar."
        if retrato["pode_iniciar"]:
            return (f"Pre-voo do assistente: da pra comecar, com "
                    f"{retrato['avisos']} aviso(s) pra olhar.")
        linhas = [f"Pre-voo do assistente: {retrato['bloqueios']} bloqueio(s) "
                  f"antes de comecar:"]
        for item in retrato["itens"]:
            if item["nivel"] == "bloqueio":
                linhas.append(f"- {item['rotulo']}: {item['detalhe'] or 'nao conferido'}")
        return "\n".join(linhas)
