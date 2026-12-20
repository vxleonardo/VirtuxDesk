# Virtux Desk - recriacao do assistente: revisao do plano (original)
# Antes de executar, o assistente mostra o plano passo a passo e o
# prestador aprova, edita ou rejeita cada passo. Passo editado volta
# pra pendente (a aprovacao era do texto antigo), passo rejeitado
# trava a liberacao, e plano vencido nao libera. A conferencia mora
# aqui, em codigo, fora do modelo: sem liberacao, nada executa.
# O estado fica em assistente-revisao.json no diretorio de dados do
# usuario, fora do repo. O modulo nao le a chave, nao chama o
# provedor e nao executa nada: so guarda a revisao.
from __future__ import annotations

import json
import re
import time
from pathlib import Path

_ARQUIVO = "assistente-revisao.json"
_VERSAO = 1
_SEGREDO_RE = re.compile(
    r"(sk-[A-Za-z0-9_-]{8,}|api[_ ]?key\s*[:=]|senha\s*[:=]|password\s*[:=]|"
    r"token\s*[:=]\s*\S{8,}|bearer\s+[A-Za-z0-9._-]{8,})",
    re.IGNORECASE,
)
_PASSOS_MAX = 20
_RISCOS = ("leitura", "acao", "irreversivel")
_ESTADOS = ("pendente", "aprovado", "rejeitado")
_PRAZO_MIN = 5
_PRAZO_MAX = 120
_PRAZO_PADRAO = 30


def _texto(valor, teto=300):
    if not isinstance(valor, str):
        return ""
    return " ".join(valor.split())[:teto]


class RevisaoAssistente:
    """Revisao passo a passo do plano do assistente, pelo prestador."""

    def __init__(self, diretorio_dados, agora=None):
        self._dir = Path(diretorio_dados)
        self._caminho = self._dir / _ARQUIVO
        self._agora = agora or time.time
        self._plano = None  # {"id","sessao","criado_em","prazo_min","passos":[...]}

    # ---------- criar ----------
    def criar_plano(self, sessao, passos, prazo_min=_PRAZO_PADRAO):
        sessao = _texto(sessao, 80)
        if not sessao:
            return False, {"motivo": "a sessao do plano e obrigatoria"}
        if not isinstance(passos, (list, tuple)) or not passos:
            return False, {"motivo": "o plano precisa de pelo menos 1 passo"}
        if len(passos) > _PASSOS_MAX:
            return False, {"motivo": f"o plano tem no maximo {_PASSOS_MAX} passos"}
        try:
            prazo = int(prazo_min)
        except (TypeError, ValueError):
            return False, {"motivo": "prazo invalido"}
        if prazo < _PRAZO_MIN or prazo > _PRAZO_MAX:
            return False, {"motivo": f"prazo entre {_PRAZO_MIN} e {_PRAZO_MAX} minutos"}
        limpos = []
        for i, bruto in enumerate(passos, 1):
            if isinstance(bruto, str):
                texto, risco = _texto(bruto), "acao"
            elif isinstance(bruto, dict):
                texto = _texto(bruto.get("texto", ""))
                risco = str(bruto.get("risco", "acao")).strip().lower()
            else:
                return False, {"motivo": f"passo {i} invalido"}
            if len(texto) < 3:
                return False, {"motivo": f"passo {i} precisa de 3+ caracteres"}
            if _SEGREDO_RE.search(texto):
                return False, {"motivo": f"passo {i} com cara de segredo"}
            if risco not in _RISCOS:
                return False, {"motivo": f"passo {i} com risco desconhecido"}
            limpos.append({"id": f"S{i}", "texto": texto, "risco": risco,
                           "estado": "pendente"})
        self._plano = {"id": f"plano-{int(self._agora())}",
                       "sessao": sessao, "criado_em": float(self._agora()),
                       "prazo_min": prazo, "passos": limpos}
        return True, {"id": self._plano["id"], "passos": len(limpos)}

    # ---------- revisar ----------
    def _achar(self, passo_id):
        if not self._plano:
            return None
        for p in self._plano["passos"]:
            if p["id"] == passo_id:
                return p
        return None

    def aprovar(self, passo_id):
        p = self._achar(passo_id)
        if p is None:
            return False, {"motivo": "passo nao encontrado"}
        p["estado"] = "aprovado"
        return True, {"id": passo_id, "estado": "aprovado"}

    def rejeitar(self, passo_id, motivo=""):
        p = self._achar(passo_id)
        if p is None:
            return False, {"motivo": "passo nao encontrado"}
        motivo = _texto(motivo, 200)
        if motivo and _SEGREDO_RE.search(motivo):
            return False, {"motivo": "motivo com cara de segredo"}
        p["estado"] = "rejeitado"
        p["motivo_rejeicao"] = motivo
        return True, {"id": passo_id, "estado": "rejeitado"}

    def aprovar_todos_leitura(self):
        """Aprova em lote so os passos de leitura; acao/irreversivel e um a um."""
        if not self._plano:
            return False, {"motivo": "nenhum plano em revisao"}
        n = 0
        for p in self._plano["passos"]:
            if p["risco"] == "leitura" and p["estado"] == "pendente":
                p["estado"] = "aprovado"
                n += 1
        return True, {"aprovados": n}

    def editar(self, passo_id, novo_texto):
        p = self._achar(passo_id)
        if p is None:
            return False, {"motivo": "passo nao encontrado"}
        novo_texto = _texto(novo_texto)
        if len(novo_texto) < 3:
            return False, {"motivo": "o passo editado precisa de 3+ caracteres"}
        if _SEGREDO_RE.search(novo_texto):
            return False, {"motivo": "passo editado com cara de segredo"}
        p["texto"] = novo_texto
        p["estado"] = "pendente"  # aprovacao era do texto antigo
        p.pop("motivo_rejeicao", None)
        return True, {"id": passo_id, "estado": "pendente"}

    # ---------- consulta ----------
    def vencido(self):
        if not self._plano:
            return True
        limite = self._plano["criado_em"] + self._plano["prazo_min"] * 60
        return float(self._agora()) > limite

    def proximo_pendente(self):
        if not self._plano:
            return None
        for p in self._plano["passos"]:
            if p["estado"] == "pendente":
                return dict(p)
        return None

    def pode_liberar(self):
        """So consulta: (liberado, detalhe). Rejeitado ou pendente trava."""
        if not self._plano:
            return False, {"motivo": "nenhum plano em revisao"}
        if self.vencido():
            return False, {"motivo": "plano vencido, monte um novo"}
        for p in self._plano["passos"]:
            if p["estado"] == "rejeitado":
                return False, {"motivo": f"passo {p['id']} rejeitado",
                               "passo": p["id"]}
            if p["estado"] != "aprovado":
                return False, {"motivo": f"passo {p['id']} ainda pendente",
                               "passo": p["id"]}
        return True, {"motivo": "todos os passos aprovados"}

    def liberar(self):
        ok, detalhe = self.pode_liberar()
        if not ok:
            return False, detalhe
        return True, {"id": self._plano["id"],
                      "passos": [dict(p) for p in self._plano["passos"]]}

    def cancelar(self):
        tinha = self._plano is not None
        self._plano = None
        return True, {"havia_plano": tinha}

    def resumo(self):
        if not self._plano:
            return {"plano": None, "pendentes": 0, "aprovados": 0, "rejeitados": 0}
        c = {e: 0 for e in _ESTADOS}
        for p in self._plano["passos"]:
            c[p["estado"]] = c.get(p["estado"], 0) + 1
        return {"plano": self._plano["id"], "sessao": self._plano["sessao"],
                "pendentes": c["pendente"], "aprovados": c["aprovado"],
                "rejeitados": c["rejeitado"], "vencido": self.vencido()}

    def texto_simples(self):
        if not self._plano:
            return "Revisao do assistente: nenhum plano em revisao."
        r = self.resumo()
        linhas = [f"Revisao do plano {r['plano']} (sessao {r['sessao']}): "
                  f"{r['aprovados']} aprovado(s), {r['pendentes']} pendente(s), "
                  f"{r['rejeitados']} rejeitado(s)"
                  + (" - VENCIDO" if r["vencido"] else "") + "."]
        for p in self._plano["passos"]:
            linhas.append(f"- [{p['estado']}] {p['id']} ({p['risco']}) {p['texto']}")
        return "\n".join(linhas)

    # ---------- persistencia ----------
    def salvar(self):
        if not self._plano:
            return False, {"motivo": "nenhum plano pra guardar"}
        dados = {"versao": _VERSAO, "plano": self._plano}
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
            return False, {"motivo": "nenhuma revisao guardada"}
        try:
            dados = json.loads(self._caminho.read_text(encoding="utf-8"))
        except Exception:
            return False, {"motivo": "arquivo de revisao invalido"}
        if not isinstance(dados, dict) or dados.get("versao") != _VERSAO:
            return False, {"motivo": "versao de revisao nao suportada"}
        if _SEGREDO_RE.search(json.dumps(dados, ensure_ascii=False)):
            return False, {"motivo": "arquivo com cara de segredo"}
        plano = dados.get("plano")
        if not isinstance(plano, dict) or not isinstance(plano.get("passos"), list):
            return False, {"motivo": "plano guardado invalido"}
        passos = []
        for bruto in plano["passos"]:
            if not isinstance(bruto, dict):
                continue
            estado = bruto.get("estado") if bruto.get("estado") in _ESTADOS else "pendente"
            risco = bruto.get("risco") if bruto.get("risco") in _RISCOS else "acao"
            item = {"id": _texto(bruto.get("id", ""), 20) or "?",
                    "texto": _texto(bruto.get("texto", "")), "risco": risco,
                    "estado": estado}
            if bruto.get("motivo_rejeicao"):
                item["motivo_rejeicao"] = _texto(bruto["motivo_rejeicao"], 200)
            passos.append(item)
        if not passos:
            return False, {"motivo": "plano guardado sem passos"}
        self._plano = {"id": _texto(plano.get("id", ""), 40) or "?",
                       "sessao": _texto(plano.get("sessao", ""), 80),
                       "criado_em": float(plano.get("criado_em") or 0),
                       "prazo_min": int(plano.get("prazo_min") or _PRAZO_PADRAO),
                       "passos": passos[:_PASSOS_MAX]}
        return True, {"id": self._plano["id"], "passos": len(passos)}
