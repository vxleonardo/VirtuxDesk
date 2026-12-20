# Virtux Desk - recriacao do assistente: escalacao pra humano (original)
# Guias de passagem pra humano em suporte com IA (pairhelp.com,
# "When and how your AI agent hands off to a person"; echatai.com,
# guia 2026 de circuit breakers e SLA de handoff) recomendam
# escalar por SINAIS observaveis decididos antes, nao pela
# confianca que o modelo declara: pedido explicito de uma pessoa,
# falhas repetidas no mesmo passo, acao arriscada ou sem volta,
# assunto fora do que o assistente pode fazer, urgencia e o
# proprio provedor quebrado. Pro assistente do prestador isso
# vira guarda local no diretorio de dados do usuario, fora do
# repo: sinais imediatos escalam no primeiro registro; sinais
# contaveis escalam ao atingir o teto de repeticoes da sessao
# (padrao 3, faixa 2 a 10). avaliar()/deve_escalar() so consultam;
# registrar_sinal() conta; escalar() congela o contexto curto da
# sessao pra pessoa assumir sem recomecar; resolver() encerra a
# escalacao. Nunca le a chave, nunca chama o provedor e texto
# com cara de segredo e recusado.
from __future__ import annotations
import json, re
from pathlib import Path

_ARQUIVO = "assistente-escalacao.json"
_TETO_PADRAO = 3
_TETO_MIN, _TETO_MAX = 2, 10
_MAX_REGISTROS = 200
_MAX_POR_SESSAO = 50
_SINAIS_IMEDIATOS = ("pedido_explicito", "acao_irreversivel", "urgencia")
_SINAIS_CONTAVEIS = ("falhas_repetidas", "baixa_confianca", "fora_de_escopo", "provedor_quebrado")
_SINAIS = _SINAIS_IMEDIATOS + _SINAIS_CONTAVEIS
_SEGREDO_RE = re.compile(r"(sk-[A-Za-z0-9_\-]{8,}|api[_ ]?key|senha\s*[:=]|password\s*[:=]|token\s*[:=]|bearer\s+[A-Za-z0-9._\-]{8,})", re.IGNORECASE)
_CAMPOS_SEGREDO = ("api_key", "chave", "senha", "token", "segredo")

def _parece_segredo(t): return isinstance(t, str) and bool(_SEGREDO_RE.search(t))
def _inteiro(v): return isinstance(v, int) and not isinstance(v, bool)
def _sessao_ok(s): return isinstance(s, str) and 1 <= len(s.strip()) <= 80 and not _parece_segredo(s)

class EscalacaoAssistente:
    """Guarda local de escalacao: sinais por sessao ate passar pra humano."""
    def __init__(self, diretorio_dados, agora=None):
        import time
        self._dir = Path(diretorio_dados); self._caminho = self._dir / _ARQUIVO
        self._agora = agora or time.time
        self._teto = _TETO_PADRAO
        self._registros = []  # {sessao, sinal, detalhe, em}
        self._escaladas = {}  # sessao -> {sinal, em, contexto}
        self._resolvidas = 0
        self._carregar()
    def _carregar(self):
        try: bruto = json.loads(self._caminho.read_text(encoding="utf-8"))
        except Exception: return
        if not isinstance(bruto, dict) or any(k in bruto for k in _CAMPOS_SEGREDO): return
        t = bruto.get("teto_repeticoes")
        if _inteiro(t) and _TETO_MIN <= t <= _TETO_MAX: self._teto = t
        lista = bruto.get("registros")
        if isinstance(lista, list):
            limpos = []
            for r in lista:
                if isinstance(r, dict) and r.get("sinal") in _SINAIS and _sessao_ok(r.get("sessao")) and isinstance(r.get("em"), (int, float)):
                    limpos.append({"sessao": r["sessao"], "sinal": r["sinal"], "detalhe": str(r.get("detalhe") or "")[:200], "em": float(r["em"])})
            self._registros = limpos[-_MAX_REGISTROS:]
        esc = bruto.get("escaladas")
        if isinstance(esc, dict):
            self._escaladas = {k: v for k, v in esc.items() if _sessao_ok(k) and isinstance(v, dict) and v.get("sinal") in _SINAIS}
        r = bruto.get("resolvidas")
        if _inteiro(r) and r >= 0: self._resolvidas = r
    def _salvar(self):
        self._dir.mkdir(parents=True, exist_ok=True)
        self._caminho.write_text(json.dumps({"teto_repeticoes": self._teto, "registros": self._registros[-_MAX_REGISTROS:], "escaladas": self._escaladas, "resolvidas": self._resolvidas}, ensure_ascii=False, indent=2), encoding="utf-8")
    def definir(self, teto_repeticoes=None):
        if teto_repeticoes is not None:
            if not _inteiro(teto_repeticoes) or not (_TETO_MIN <= teto_repeticoes <= _TETO_MAX):
                return {"ok": False, "motivo": "teto_fora_da_faixa", "faixa": [_TETO_MIN, _TETO_MAX], **self.estado()}
            self._teto = teto_repeticoes; self._salvar()
        return {"ok": True, **self.estado()}
    def _contagem(self, sessao, sinal=None):
        return sum(1 for r in self._registros if r["sessao"] == sessao and (sinal is None or r["sinal"] == sinal))
    def _motivo_escalacao(self, sessao):
        if sessao in self._escaladas: return self._escaladas[sessao]["sinal"]
        regs = [r for r in self._registros if r["sessao"] == sessao]
        for r in regs:
            if r["sinal"] in _SINAIS_IMEDIATOS: return r["sinal"]
        for s in _SINAIS_CONTAVEIS:
            if self._contagem(sessao, s) >= self._teto: return s
        return None
    def registrar_sinal(self, sessao, sinal, detalhe=None):
        if not _sessao_ok(sessao): return {"ok": False, "motivo": "sessao_invalida", **self.estado()}
        if sinal not in _SINAIS: return {"ok": False, "motivo": "sinal_desconhecido", "sinais": list(_SINAIS), **self.estado()}
        if _parece_segredo(detalhe): return {"ok": False, "motivo": "texto_com_cara_de_segredo", **self.estado()}
        if sessao in self._escaladas: return {"ok": False, "motivo": "sessao_ja_escalada", **self.estado(sessao)}
        por_sessao = [r for r in self._registros if r["sessao"] == sessao]
        if len(por_sessao) >= _MAX_POR_SESSAO: return {"ok": False, "motivo": "teto_por_sessao", **self.estado(sessao)}
        self._registros.append({"sessao": sessao, "sinal": sinal, "detalhe": str(detalhe or "")[:200], "em": float(self._agora())})
        self._registros = self._registros[-_MAX_REGISTROS:]; self._salvar()
        return {"ok": True, "deve_escalar": self._motivo_escalacao(sessao) is not None, **self.estado(sessao)}
    def avaliar(self, sessao):
        if not _sessao_ok(sessao): return {"ok": False, "motivo": "sessao_invalida", "deve_escalar": False}
        motivo = self._motivo_escalacao(sessao)
        return {"ok": True, "sessao": sessao, "deve_escalar": motivo is not None, "motivo_sinal": motivo,
                "escalada": sessao in self._escaladas, "sinais_na_sessao": self._contagem(sessao)}
    def deve_escalar(self, sessao): return bool(self.avaliar(sessao).get("deve_escalar"))
    def escalar(self, sessao, contexto=None):
        if not _sessao_ok(sessao): return {"ok": False, "motivo": "sessao_invalida", **self.estado()}
        if _parece_segredo(contexto): return {"ok": False, "motivo": "texto_com_cara_de_segredo", **self.estado(sessao)}
        motivo = self._motivo_escalacao(sessao)
        if motivo is None: return {"ok": False, "motivo": "sem_sinal_suficiente", **self.estado(sessao)}
        if sessao not in self._escaladas:
            self._escaladas[sessao] = {"sinal": motivo, "em": float(self._agora()), "contexto": str(contexto or "")[:500]}
            self._salvar()
        return {"ok": True, **self.estado(sessao)}
    def resolver(self, sessao):
        if sessao not in self._escaladas: return {"ok": False, "motivo": "sessao_nao_escalada", **self.estado()}
        del self._escaladas[sessao]
        self._registros = [r for r in self._registros if r["sessao"] != sessao]
        self._resolvidas += 1; self._salvar()
        return {"ok": True, **self.estado()}
    def encerrar_sessao(self, sessao):
        n = self._contagem(sessao)
        self._registros = [r for r in self._registros if r["sessao"] != sessao]
        self._escaladas.pop(sessao, None); self._salvar()
        return {"ok": True, "removidos": n, **self.estado()}
    def estado(self, sessao=None):
        base = {"teto_repeticoes": self._teto, "sinais_imediatos": list(_SINAIS_IMEDIATOS),
                "sinais_contaveis": list(_SINAIS_CONTAVEIS), "escaladas_abertas": len(self._escaladas),
                "resolvidas": self._resolvidas, "registros_guardados": len(self._registros)}
        if sessao is not None: base.update({k: v for k, v in self.avaliar(sessao).items() if k != "ok"})
        return base
    def texto_simples(self, sessao=None):
        e = self.estado(sessao)
        if sessao is not None and e.get("deve_escalar"):
            return f"Escalacao do assistente: sessao {sessao} deve passar pra uma pessoa (sinal: {e.get('motivo_sinal')})."
        return (f"Escalacao do assistente: {e['escaladas_abertas']} escalada(s) aberta(s), "
                f"{e['resolvidas']} resolvida(s), teto de {e['teto_repeticoes']} repeticoes por sinal.")
