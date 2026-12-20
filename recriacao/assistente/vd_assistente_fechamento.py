# Virtux Desk - recriacao do assistente: fechamento da sessao (original)
# O pre-voo confere antes de comecar; este modulo confere antes de
# encerrar. No fim do atendimento e facil esquecer um passo: o resumo
# nao foi gerado, as pendencias nao foram registradas, o consentimento
# continua valendo ou a sessao segue aberta. Aqui fica uma lista curta
# e fechada de itens, cada um pendente, feito ou nao se aplica, com os
# obrigatorios separando o que bloqueia o fechamento do que e so aviso.
# O estado fica em assistente-fechamento.json, no diretorio de dados
# do usuario, fora do repo. O modulo nao le a chave, nao chama o
# provedor e nao encerra nada sozinho: so registra e responde.
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

_ARQUIVO = "assistente-fechamento.json"
_VERSAO = 1
_SEGREDO_RE = re.compile(
    r"(sk-[A-Za-z0-9_-]{8,}|api[_ ]?key\s*[:=]|senha\s*[:=]|password\s*[:=]|"
    r"token\s*[:=]\s*\S{8,}|bearer\s+[A-Za-z0-9._-]{8,})",
    re.IGNORECASE,
)
# (chave, rotulo, obrigatorio)
_ITENS = (
    ("resumo", "Resumo da sessao gerado", True),
    ("notas", "Notas revisadas", True),
    ("pendencias", "Pendencias registradas", True),
    ("passagem", "Passagem pro proximo prestador", False),
    ("consentimento", "Consentimento encerrado", True),
    ("desconexao", "Sessao desconectada", True),
)
_CHAVES = {c for c, _, _ in _ITENS}
_ROTULOS = {c: r for c, r, _ in _ITENS}
_OBRIGATORIO = {c: o for c, _, o in _ITENS}
_ESTADOS = ("pendente", "feito", "nao_se_aplica")


def _texto(valor, teto=300):
    if not isinstance(valor, str):
        return ""
    return " ".join(valor.split())[:teto]


class FechamentoAssistente:
    """Fechamento local: lista de conferencia do fim da sessao."""

    def __init__(self, diretorio_dados, agora=None):
        self._dir = Path(diretorio_dados)
        self._caminho = self._dir / _ARQUIVO
        self._agora = agora or datetime.now
        self._sessao = ""
        self._itens = {c: {"estado": "pendente", "detalhe": ""} for c, _, _ in _ITENS}
        self._fechado_em = ""

    def iniciar(self, sessao):
        sessao = _texto(sessao, 80)
        if not sessao:
            return False, {"motivo": "a sessao precisa de um identificador"}
        if _SEGREDO_RE.search(sessao):
            return False, {"motivo": "identificador com cara de segredo"}
        self._sessao = sessao
        self._itens = {c: {"estado": "pendente", "detalhe": ""} for c, _, _ in _ITENS}
        self._fechado_em = ""
        return True, {"sessao": sessao}

    def marcar(self, chave, estado="feito", detalhe=""):
        if chave not in _CHAVES:
            return False, {"motivo": f"item desconhecido: {chave}"}
        if estado not in _ESTADOS:
            return False, {"motivo": "estado invalido"}
        detalhe = _texto(detalhe)
        if detalhe and _SEGREDO_RE.search(detalhe):
            return False, {"motivo": "detalhe com cara de segredo"}
        if self._fechado_em:
            return False, {"motivo": "fechamento ja encerrado"}
        self._itens[chave] = {"estado": estado, "detalhe": detalhe}
        return True, {"item": chave, "estado": estado}

    def retrato(self):
        itens = []
        for chave, rotulo, obrig in _ITENS:
            e = self._itens[chave]
            itens.append({"item": chave, "rotulo": rotulo, "obrigatorio": obrig,
                          "estado": e["estado"], "detalhe": e["detalhe"]})
        bloqueios = [i for i in itens if i["obrigatorio"] and i["estado"] == "pendente"]
        avisos = [i for i in itens if not i["obrigatorio"] and i["estado"] == "pendente"]
        return {"sessao": self._sessao, "pode_fechar": not bloqueios,
                "bloqueios": len(bloqueios), "avisos": len(avisos),
                "itens": itens, "fechado_em": self._fechado_em}

    def pode_fechar(self):
        r = self.retrato()
        motivos = [f"{i['rotulo']}" for i in r["itens"]
                   if i["obrigatorio"] and i["estado"] == "pendente"]
        return r["pode_fechar"], motivos

    def fechar(self):
        ok, motivos = self.pode_fechar()
        if not self._sessao:
            return False, {"motivo": "nenhuma sessao iniciada"}
        if not ok:
            return False, {"motivo": "faltam itens obrigatorios", "pendentes": motivos}
        self._fechado_em = self._agora().isoformat(timespec="seconds")
        return True, {"sessao": self._sessao, "fechado_em": self._fechado_em}

    def texto_simples(self):
        r = self.retrato()
        linhas = [f"Fechamento da sessao {self._sessao or '-'}:"]
        for i in r["itens"]:
            marca = {"feito": "ok", "pendente": "pendente",
                     "nao_se_aplica": "nao se aplica"}[i["estado"]]
            linhas.append(f"- {i['rotulo']}: {marca}")
        linhas.append("Pode fechar." if r["pode_fechar"] else "Ainda nao pode fechar.")
        if r["fechado_em"]:
            linhas.append(f"Fechado em {r['fechado_em']}.")
        return "\n".join(linhas)

    def resumo(self):
        r = self.retrato()
        return {"sessao": r["sessao"], "pode_fechar": r["pode_fechar"],
                "bloqueios": r["bloqueios"], "avisos": r["avisos"],
                "fechado": bool(r["fechado_em"])}

    def salvar(self):
        dados = {"versao": _VERSAO, "sessao": self._sessao,
                 "itens": self._itens, "fechado_em": self._fechado_em}
        bruto = json.dumps(dados, ensure_ascii=False)
        if _SEGREDO_RE.search(bruto):
            return False, {"motivo": "conteudo com cara de segredo"}
        self._dir.mkdir(parents=True, exist_ok=True)
        tmp = self._caminho.with_suffix(".tmp")
        tmp.write_text(bruto, encoding="utf-8")
        tmp.replace(self._caminho)
        return True, {"arquivo": _ARQUIVO}

    def carregar(self):
        if not self._caminho.exists():
            return False, {"motivo": "nenhum fechamento guardado"}
        try:
            dados = json.loads(self._caminho.read_text(encoding="utf-8"))
        except Exception:
            return False, {"motivo": "arquivo de fechamento invalido"}
        if not isinstance(dados, dict) or dados.get("versao") != _VERSAO:
            return False, {"motivo": "versao de fechamento nao suportada"}
        if _SEGREDO_RE.search(json.dumps(dados, ensure_ascii=False)):
            return False, {"motivo": "arquivo com cara de segredo"}
        itens = dados.get("itens") or {}
        for chave in _CHAVES:
            e = itens.get(chave)
            if isinstance(e, dict) and e.get("estado") in _ESTADOS:
                self._itens[chave] = {"estado": e["estado"],
                                      "detalhe": _texto(e.get("detalhe", ""))}
        self._sessao = _texto(dados.get("sessao", ""), 80)
        self._fechado_em = _texto(dados.get("fechado_em", ""), 40)
        return True, {"sessao": self._sessao}
