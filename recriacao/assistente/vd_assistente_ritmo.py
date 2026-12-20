# Virtux Desk - recriacao do assistente: ritmo de pedidos (original)
# Guias de limite de taxa de APIs de IA (OpenAI rate-limit guide;
# codenicelystudio.com, "Rate-Limit an LLM API Without Dropping
# Requests", 2026) recomendam decidir ANTES de enviar se o pedido
# cabe na janela de pedidos por minuto do provedor, com janela
# deslizante de 60 s, em vez de descobrir pelo 429 e repetir em
# rajada. Pro assistente do prestador isso vira guarda local no
# diretorio de dados do usuario, fora do repo: teto de pedidos por
# janela (padrao 20, faixa 0 a 600, 0 = sem limite) e janela em
# segundos (padrao 60, faixa 10 a 300). avaliar()/pode_pedir() so
# consultam; registrar() so conta se couber e devolve a espera
# sugerida quando nao cabe; recusado conta a parte. Diferente dos
# limites por dia/sessao (quantidade total) e dos tokens (tamanho),
# este modulo cuida da VELOCIDADE. Nunca le a chave, nunca chama
# o provedor e texto com cara de segredo e recusado.
from __future__ import annotations
import json, re
from pathlib import Path

_ARQUIVO = "assistente-ritmo.json"
_JANELA_PADRAO = 60
_JANELA_MIN, _JANELA_MAX = 10, 300
_TETO_PADRAO = 20
_TETO_MIN, _TETO_MAX = 0, 600
_MAX_MARCAS = 1200
_SEGREDO_RE = re.compile(r"(sk-[A-Za-z0-9_\-]{8,}|api[_ ]?key|senha\s*[:=]|password\s*[:=]|token\s*[:=]|bearer\s+[A-Za-z0-9._\-]{8,})", re.IGNORECASE)
_CAMPOS_SEGREDO = ("api_key", "chave", "senha", "token", "segredo")

def _parece_segredo(t): return isinstance(t, str) and bool(_SEGREDO_RE.search(t))
def _inteiro(v): return isinstance(v, int) and not isinstance(v, bool)

class RitmoAssistente:
    """Guarda local de ritmo: janela deslizante de pedidos."""
    def __init__(self, diretorio_dados, agora=None):
        import time
        self._dir = Path(diretorio_dados); self._caminho = self._dir / _ARQUIVO
        self._agora = agora or time.time
        self._teto = _TETO_PADRAO; self._janela = _JANELA_PADRAO
        self._marcas = []; self._recusados = 0
        self._carregar()
    def _carregar(self):
        try: bruto = json.loads(self._caminho.read_text(encoding="utf-8"))
        except Exception: return
        if not isinstance(bruto, dict) or any(k in bruto for k in _CAMPOS_SEGREDO): return
        t = bruto.get("teto_por_janela")
        if _inteiro(t) and _TETO_MIN <= t <= _TETO_MAX: self._teto = t
        j = bruto.get("janela_segundos")
        if _inteiro(j) and _JANELA_MIN <= j <= _JANELA_MAX: self._janela = j
        lista = bruto.get("marcas")
        if isinstance(lista, list):
            self._marcas = sorted(float(x) for x in lista if isinstance(x, (int, float)) and not isinstance(x, bool))[-_MAX_MARCAS:]
        r = bruto.get("recusados")
        if _inteiro(r) and r >= 0: self._recusados = r
    def _salvar(self):
        self._dir.mkdir(parents=True, exist_ok=True)
        self._caminho.write_text(json.dumps({"teto_por_janela": self._teto, "janela_segundos": self._janela, "marcas": self._marcas[-_MAX_MARCAS:], "recusados": self._recusados}, ensure_ascii=False, indent=2), encoding="utf-8")
    def _ativas(self):
        corte = float(self._agora()) - self._janela
        return [m for m in self._marcas if m > corte]
    def definir(self, teto_por_janela=None, janela_segundos=None):
        if teto_por_janela is not None:
            if not _inteiro(teto_por_janela) or not (_TETO_MIN <= teto_por_janela <= _TETO_MAX):
                return {"ok": False, "motivo": "teto_fora_da_faixa", "faixa": [_TETO_MIN, _TETO_MAX], **self.estado()}
            self._teto = teto_por_janela
        if janela_segundos is not None:
            if not _inteiro(janela_segundos) or not (_JANELA_MIN <= janela_segundos <= _JANELA_MAX):
                return {"ok": False, "motivo": "janela_fora_da_faixa", "faixa": [_JANELA_MIN, _JANELA_MAX], **self.estado()}
            self._janela = janela_segundos
        self._salvar()
        return {"ok": True, **self.estado()}
    def estado(self):
        ativas = self._ativas()
        usado = len(ativas)
        if self._teto == 0:
            situacao, espera = "sem_limite", 0.0
            restantes = None
        else:
            restantes = max(0, self._teto - usado)
            if usado < self._teto:
                situacao, espera = "dentro", 0.0
            else:
                situacao = "cheio"
                espera = round(ativas[0] + self._janela - float(self._agora()), 3) if ativas else 0.0
                espera = max(0.0, espera)
        return {"teto_por_janela": self._teto, "janela_segundos": self._janela,
                "na_janela": usado, "restantes": restantes,
                "situacao": situacao, "espera_sugerida_s": espera,
                "recusados": self._recusados}
    def avaliar(self): return self.estado()
    def pode_pedir(self): return self.estado()["situacao"] in ("dentro", "sem_limite")
    def registrar(self, rotulo=None):
        if _parece_segredo(rotulo):
            return {"ok": False, "motivo": "texto_com_cara_de_segredo", **self.estado()}
        e = self.estado()
        if e["situacao"] == "cheio":
            self._recusados += 1; self._salvar()
            return {"ok": False, "motivo": "janela_cheia", **self.estado()}
        self._marcas = self._ativas()
        self._marcas.append(float(self._agora()))
        self._marcas = self._marcas[-_MAX_MARCAS:]
        self._salvar()
        return {"ok": True, **self.estado()}
    def limpar(self):
        n = len(self._marcas); self._marcas = []; self._recusados = 0; self._salvar()
        return {"ok": True, "removidos": n, **self.estado()}
    def texto_simples(self):
        e = self.estado()
        if e["teto_por_janela"] == 0:
            return "Ritmo do assistente: sem limite de pedidos por janela."
        return (f"Ritmo do assistente: {e['na_janela']} de {e['teto_por_janela']} "
                f"pedidos nos ultimos {e['janela_segundos']} s "
                f"({e['situacao']}, espera sugerida {e['espera_sugerida_s']} s, "
                f"recusados {e['recusados']}).")
