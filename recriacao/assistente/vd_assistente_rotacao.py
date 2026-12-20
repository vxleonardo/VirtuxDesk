# Virtux Desk - recriacao do assistente: rotacao da chave de API (original)
# Guias de seguranca de chaves de API (OWASP API Security e guias
# de provedores de IA, 2026) recomendam trocar a chave de tempos
# em tempos (referencia comum: 90 dias) e nunca deixar uma chave
# velha esquecida valendo. Este modulo guarda SO a data em que a
# chave atual foi guardada (carimbo de tempo, sem nenhum pedaco
# da chave) no diretorio de dados do usuario, fora do repo, e
# avisa quando a idade passa do prazo configurado (padrao 90
# dias, faixa 7 a 365; 0 = sem aviso). avaliar()/situacao() so
# consultam; registrar_troca() marca a troca feita pelo prestador;
# o modulo nunca le, recebe ou guarda a chave, e texto com cara
# de segredo e recusado.
from __future__ import annotations
import json, re
from pathlib import Path

_ARQUIVO = "assistente-rotacao.json"
_PRAZO_PADRAO_DIAS = 90
_PRAZO_MIN, _PRAZO_MAX = 0, 365
_DIA = 86400.0
_SEGREDO_RE = re.compile(r"(sk-[A-Za-z0-9_\-]{8,}|api[_ ]?key|senha\s*[:=]|password\s*[:=]|token\s*[:=]|bearer\s+[A-Za-z0-9._\-]{8,})", re.IGNORECASE)
_CAMPOS_SEGREDO = ("api_key", "chave", "senha", "token", "segredo")

def _parece_segredo(t): return isinstance(t, str) and bool(_SEGREDO_RE.search(t))
def _inteiro(v): return isinstance(v, int) and not isinstance(v, bool)
def _numero(v): return isinstance(v, (int, float)) and not isinstance(v, bool)

class RotacaoChaveAssistente:
    """Guarda local da idade da chave: avisa a hora de trocar, sem ver a chave."""
    def __init__(self, diretorio_dados, agora=None):
        import time
        self._dir = Path(diretorio_dados); self._caminho = self._dir / _ARQUIVO
        self._agora = agora or time.time
        self._prazo_dias = _PRAZO_PADRAO_DIAS
        self._guardada_em = None
        self._trocas = 0
        self._carregar()
    def _carregar(self):
        try: bruto = json.loads(self._caminho.read_text(encoding="utf-8"))
        except Exception: return
        if not isinstance(bruto, dict) or any(k in bruto for k in _CAMPOS_SEGREDO): return
        p = bruto.get("prazo_dias")
        if _inteiro(p) and _PRAZO_MIN <= p <= _PRAZO_MAX: self._prazo_dias = p
        g = bruto.get("guardada_em")
        if _numero(g) and g > 0: self._guardada_em = float(g)
        t = bruto.get("trocas")
        if _inteiro(t) and t >= 0: self._trocas = t
    def _salvar(self):
        self._dir.mkdir(parents=True, exist_ok=True)
        self._caminho.write_text(json.dumps({"prazo_dias": self._prazo_dias, "guardada_em": self._guardada_em, "trocas": self._trocas}, ensure_ascii=False, indent=2), encoding="utf-8")
    def definir(self, prazo_dias=None):
        if prazo_dias is not None:
            if not _inteiro(prazo_dias) or not (_PRAZO_MIN <= prazo_dias <= _PRAZO_MAX):
                raise ValueError("prazo_dias fora da faixa (0 a 365)")
            self._prazo_dias = prazo_dias
        self._salvar()
        return self.estado()
    def registrar_troca(self, nota=None):
        if nota is not None and _parece_segredo(nota):
            raise ValueError("texto com cara de segredo recusado")
        self._guardada_em = float(self._agora()); self._trocas += 1
        self._salvar()
        return self.estado()
    def registrar_primeira(self):
        if self._guardada_em is None:
            self._guardada_em = float(self._agora()); self._salvar()
        return self.estado()
    def esquecer(self):
        self._guardada_em = None; self._salvar()
        return self.estado()
    def _idade_dias(self):
        if self._guardada_em is None: return None
        return max(0.0, (float(self._agora()) - self._guardada_em) / _DIA)
    def situacao(self):
        if self._guardada_em is None: return "sem_registro"
        if self._prazo_dias == 0: return "sem_aviso"
        idade = self._idade_dias()
        if idade >= self._prazo_dias: return "vencida"
        if idade >= self._prazo_dias * 0.8: return "perto_de_vencer"
        return "em_dia"
    def avaliar(self): return self.situacao() in ("vencida", "perto_de_vencer")
    def estado(self):
        idade = self._idade_dias()
        resta = None
        if idade is not None and self._prazo_dias > 0: resta = round(self._prazo_dias - idade, 1)
        return {"situacao": self.situacao(), "prazo_dias": self._prazo_dias,
                "idade_dias": (round(idade, 1) if idade is not None else None),
                "dias_restantes": resta, "trocas": self._trocas,
                "guardada_em": self._guardada_em}
    def texto_simples(self):
        s = self.situacao(); e = self.estado()
        if s == "sem_registro": return "Chave sem data registrada: marque quando ela foi guardada pra eu avisar a troca."
        if s == "sem_aviso": return "Aviso de troca da chave desligado."
        if s == "vencida": return f"Chave com {e['idade_dias']} dias: ja passou do prazo de {self._prazo_dias} dias, vale trocar."
        if s == "perto_de_vencer": return f"Chave com {e['idade_dias']} dias: faltam {e['dias_restantes']} dias pro prazo de troca."
        return f"Chave em dia: {e['idade_dias']} dias de uso, troca em {e['dias_restantes']} dias."
