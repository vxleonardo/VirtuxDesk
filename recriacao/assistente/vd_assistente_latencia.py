# Virtux Desk - recriacao do assistente: latencia do provedor (original)
# Medir so a media esconde a cauda: guias de SLO de agentes de IA
# (dev.to, "What SLOs and KPIs should we set for a customer-facing AI
# agent in production?", 2026; mmntm.net, Agent Operations Playbook)
# recomendam p95 do tempo de resposta como meta, com alerta quando o
# p95 passa do teto. Pro assistente do prestador isso vira guarda local
# no diretorio de dados do usuario, fora do repo: guarda as ultimas
# amostras de duracao por modelo, calcula media/p50/p95/maximo, diz
# rapido/dentro/lento em linguagem simples e so avisa - nunca bloqueia
# pedido, nunca chama o provedor e nunca le a chave de API.
from __future__ import annotations
import json, re
from pathlib import Path

_ARQUIVO = "assistente-latencia.json"
_TETO_PADRAO = 8000
_TETO_MIN, _TETO_MAX = 1000, 120000
_MIN_AMOSTRAS_PADRAO = 5
_MIN_MIN, _MIN_MAX = 1, 50
_MAX_AMOSTRAS = 200
_SEGREDO_RE = re.compile(r"(sk-[A-Za-z0-9_\-]{8,}|api[_ ]?key|senha\s*[:=]|password\s*[:=]|token\s*[:=]|bearer\s+[A-Za-z0-9._\-]{8,})", re.IGNORECASE)
_CAMPOS_SEGREDO = ("api_key", "chave", "senha", "token", "segredo")

def _parece_segredo(t): return isinstance(t, str) and bool(_SEGREDO_RE.search(t))
def _inteiro(v): return isinstance(v, int) and not isinstance(v, bool)

def _percentil(ordenados, p):
    if not ordenados: return 0
    # metodo do posto mais proximo (nearest-rank)
    import math
    k = max(1, math.ceil(p / 100 * len(ordenados)))
    return ordenados[min(k, len(ordenados)) - 1]

class LatenciaAssistente:
    """Guarda local de latencia: amostras, p95 e aviso de lentidao."""
    def __init__(self, diretorio_dados, agora=None):
        import time
        self._dir = Path(diretorio_dados); self._caminho = self._dir / _ARQUIVO
        self._agora = agora or time.time
        self._teto = _TETO_PADRAO; self._min_amostras = _MIN_AMOSTRAS_PADRAO
        self._amostras = []; self._registros = 0; self._lentos = 0
        self._carregar()
    def _carregar(self):
        try: bruto = json.loads(self._caminho.read_text(encoding="utf-8"))
        except Exception: return
        if not isinstance(bruto, dict) or any(k in bruto for k in _CAMPOS_SEGREDO): return
        v = bruto.get("teto_p95_ms")
        if _inteiro(v) and _TETO_MIN <= v <= _TETO_MAX: self._teto = v
        v = bruto.get("min_amostras")
        if _inteiro(v) and _MIN_MIN <= v <= _MIN_MAX: self._min_amostras = v
        lista = bruto.get("amostras")
        if isinstance(lista, list):
            for a in lista[-_MAX_AMOSTRAS:]:
                if isinstance(a, dict) and _inteiro(a.get("ms")) and 1 <= a["ms"] <= 600000 and isinstance(a.get("modelo"), str) and not _parece_segredo(a["modelo"]):
                    self._amostras.append({"ms": a["ms"], "modelo": a["modelo"][:120], "ok": a.get("ok") is not False, "t": a.get("t") if isinstance(a.get("t"), (int, float)) else 0})
        for campo, attr in (("registros", "_registros"), ("lentos", "_lentos")):
            v = bruto.get(campo)
            if _inteiro(v) and v >= 0: setattr(self, attr, v)
    def _salvar(self):
        self._dir.mkdir(parents=True, exist_ok=True)
        self._caminho.write_text(json.dumps({"teto_p95_ms": self._teto, "min_amostras": self._min_amostras, "amostras": self._amostras[-_MAX_AMOSTRAS:], "registros": self._registros, "lentos": self._lentos}, ensure_ascii=False, indent=2), encoding="utf-8")
    def _stats(self, modelo=None):
        vals = sorted(a["ms"] for a in self._amostras if modelo is None or a["modelo"] == modelo)
        if not vals: return {"amostras": 0, "media_ms": 0, "p50_ms": 0, "p95_ms": 0, "max_ms": 0}
        return {"amostras": len(vals), "media_ms": round(sum(vals) / len(vals)), "p50_ms": _percentil(vals, 50), "p95_ms": _percentil(vals, 95), "max_ms": vals[-1]}
    def _situacao(self, stats):
        if stats["amostras"] == 0: return "sem_amostras"
        if stats["amostras"] < self._min_amostras: return "insuficiente"
        return "lento" if stats["p95_ms"] > self._teto else "dentro_do_teto"
    def estado(self, modelo=None):
        s = self._stats(modelo)
        return {"situacao": self._situacao(s), "teto_p95_ms": self._teto, "min_amostras": self._min_amostras, "modelo": modelo, "registros": self._registros, "avisos_lento": self._lentos, **s}
    def avaliar(self, modelo=None):
        e = self.estado(modelo)
        return {"ok": e["situacao"] != "lento", "motivo": e["situacao"], **e}
    def pode_seguir(self, modelo=None): return bool(self.avaliar(modelo)["ok"])
    def registrar(self, modelo, duracao_ms, ok=True, detalhe=None):
        if _parece_segredo(modelo) or _parece_segredo(detalhe): return {"ok": False, "motivo": "texto_com_cara_de_segredo", **self.estado()}
        if not isinstance(modelo, str) or not modelo.strip(): return {"ok": False, "motivo": "modelo_vazio", **self.estado()}
        if not _inteiro(duracao_ms) or not (1 <= duracao_ms <= 600000): return {"ok": False, "motivo": "duracao_fora_da_faixa", "min": 1, "max": 600000, **self.estado()}
        antes = self._situacao(self._stats(modelo.strip()))
        self._amostras.append({"ms": duracao_ms, "modelo": modelo.strip()[:120], "ok": bool(ok), "t": float(self._agora())})
        self._amostras = self._amostras[-_MAX_AMOSTRAS:]; self._registros += 1
        depois = self.estado(modelo.strip())
        if depois["situacao"] == "lento" and antes != "lento": self._lentos += 1
        self._salvar()
        return {"ok": True, "situacao": depois["situacao"], **depois}
    def definir(self, teto_p95_ms=None, min_amostras=None):
        nt = self._teto if teto_p95_ms is None else teto_p95_ms
        nm = self._min_amostras if min_amostras is None else min_amostras
        if not _inteiro(nt) or not (_TETO_MIN <= nt <= _TETO_MAX): return {"ok": False, "motivo": "teto_fora_da_faixa", "min": _TETO_MIN, "max": _TETO_MAX}
        if not _inteiro(nm) or not (_MIN_MIN <= nm <= _MIN_MAX): return {"ok": False, "motivo": "min_amostras_fora_da_faixa", "min": _MIN_MIN, "max": _MIN_MAX}
        mudou = (nt, nm) != (self._teto, self._min_amostras); self._teto, self._min_amostras = nt, nm
        if mudou: self._salvar()
        return {"ok": True, "mudou": mudou, **self.estado()}
    def limpar(self, modelo=None):
        if modelo is None: n = len(self._amostras); self._amostras = []
        else:
            n = sum(1 for a in self._amostras if a["modelo"] == modelo); self._amostras = [a for a in self._amostras if a["modelo"] != modelo]
        if n: self._salvar()
        return {"ok": True, "removidas": n, **self.estado(modelo)}
    def texto_simples(self, modelo=None):
        e = self.estado(modelo)
        nomes = {"sem_amostras": "sem amostras ainda", "insuficiente": "amostras insuficientes pra julgar", "dentro_do_teto": "dentro do teto", "lento": "lento (p95 acima do teto)"}
        linhas = ["Latencia do provedor do assistente", f"Agora: {nomes[e['situacao']]}.", f"Teto do p95: {e['teto_p95_ms']} ms. Amostras: {e['amostras']} (minimo {e['min_amostras']})."]
        if e["amostras"]: linhas.append(f"Media {e['media_ms']} ms, p50 {e['p50_ms']} ms, p95 {e['p95_ms']} ms, maximo {e['max_ms']} ms.")
        return "\n".join(linhas)
