# Virtux Desk - recriacao do assistente: parametros de geracao (original)
# Guias de parametros de modelos de IA (documentacao de provedores e
# guias de inferenceConfig, dez/2026) tratam temperatura, top_p e o
# teto de saida como ajustes do painel, nao do pedido: temperatura
# baixa (0 a 0,3) deixa a resposta previsivel pra diagnostico e
# codigo, temperatura alta deixa variada, top_p limita o conjunto de
# candidatos e o teto de saida limita tamanho e custo. A recomendacao
# recorrente e mexer em temperatura OU top_p por vez, nao nos dois.
# Pro assistente do prestador isso vira politica local: tres perfis
# prontos (preciso, equilibrado, criativo) e ajuste fino validado,
# guardados no diretorio de dados do usuario, fora do repo. Mexer na
# mao vira perfil personalizado; temperatura e top_p longe do neutro
# ao mesmo tempo geram aviso, nunca bloqueio. O modulo nunca le a
# chave de API nem chama o provedor: ele so guarda, valida e entrega
# os parametros pro motor montar o pedido.
from __future__ import annotations
import json, re
from pathlib import Path

_ARQUIVO = "assistente-geracao.json"
_TEMP_MIN, _TEMP_MAX = 0.0, 2.0
_TOPP_MIN, _TOPP_MAX = 0.0, 1.0
_SAIDA_MIN, _SAIDA_MAX = 128, 32768
_SEMENTE_MIN, _SEMENTE_MAX = 0, 2147483647
_SEGREDO_RE = re.compile(r"(sk-[A-Za-z0-9_\-]{8,}|api[_ ]?key|senha\s*[:=]|password\s*[:=]|token\s*[:=]|bearer\s+[A-Za-z0-9._\-]{8,})", re.IGNORECASE)
_CAMPOS_SEGREDO = ("api_key", "chave", "senha", "token", "segredo")

PERFIS = {
    "preciso": {"rotulo": "Preciso", "temperatura": 0.0, "top_p": 1.0, "max_saida": 1024,
                "descricao": "Resposta previsivel, boa pra diagnostico e comando exato."},
    "equilibrado": {"rotulo": "Equilibrado", "temperatura": 0.3, "top_p": 1.0, "max_saida": 2048,
                    "descricao": "Padrao do painel: firme, com um pouco de folga na escrita."},
    "criativo": {"rotulo": "Criativo", "temperatura": 0.8, "top_p": 0.95, "max_saida": 4096,
                 "descricao": "Resposta mais variada, boa pra rascunho e texto livre."},
}
PERFIL_PADRAO = "equilibrado"

def _parece_segredo(t): return isinstance(t, str) and bool(_SEGREDO_RE.search(t))
def _inteiro(v): return isinstance(v, int) and not isinstance(v, bool)
def _numero(v): return isinstance(v, (int, float)) and not isinstance(v, bool)

def _temp_ok(v): return _numero(v) and _TEMP_MIN <= float(v) <= _TEMP_MAX
def _topp_ok(v): return _numero(v) and _TOPP_MIN <= float(v) <= _TOPP_MAX
def _saida_ok(v): return _inteiro(v) and _SAIDA_MIN <= v <= _SAIDA_MAX
def _semente_ok(v): return v is None or (_inteiro(v) and _SEMENTE_MIN <= v <= _SEMENTE_MAX)

class GeracaoAssistente:
    """Parametros de geracao do modelo, guardados fora do repositorio."""
    def __init__(self, diretorio_dados):
        self._dir = Path(diretorio_dados); self._caminho = self._dir / _ARQUIVO
        p = PERFIS[PERFIL_PADRAO]
        self._perfil = PERFIL_PADRAO
        self._temperatura = p["temperatura"]; self._top_p = p["top_p"]
        self._max_saida = p["max_saida"]; self._semente = None
        self._carregar()
    def _carregar(self):
        try: bruto = json.loads(self._caminho.read_text(encoding="utf-8"))
        except Exception: return
        if not isinstance(bruto, dict) or any(k in bruto for k in _CAMPOS_SEGREDO): return
        perfil = bruto.get("perfil")
        if perfil in PERFIS or perfil == "personalizado": self._perfil = perfil
        if _temp_ok(bruto.get("temperatura")): self._temperatura = float(bruto["temperatura"])
        if _topp_ok(bruto.get("top_p")): self._top_p = float(bruto["top_p"])
        if _saida_ok(bruto.get("max_saida")): self._max_saida = int(bruto["max_saida"])
        if _semente_ok(bruto.get("semente")): self._semente = bruto.get("semente")
    def _salvar(self):
        self._dir.mkdir(parents=True, exist_ok=True)
        self._caminho.write_text(json.dumps({"perfil": self._perfil, "temperatura": self._temperatura,
            "top_p": self._top_p, "max_saida": self._max_saida, "semente": self._semente},
            ensure_ascii=False, indent=2), encoding="utf-8")
    def aplicar_perfil(self, perfil):
        if _parece_segredo(perfil): raise ValueError("texto com cara de segredo recusado")
        if perfil not in PERFIS: raise ValueError("perfil desconhecido: use preciso, equilibrado ou criativo")
        p = PERFIS[perfil]
        self._perfil = perfil; self._temperatura = p["temperatura"]
        self._top_p = p["top_p"]; self._max_saida = p["max_saida"]
        self._salvar()
        return self.estado()
    def definir(self, temperatura=None, top_p=None, max_saida=None, semente="manter"):
        if temperatura is not None:
            if not _temp_ok(temperatura): raise ValueError("temperatura fora da faixa (0 a 2)")
            self._temperatura = float(temperatura)
        if top_p is not None:
            if not _topp_ok(top_p): raise ValueError("top_p fora da faixa (0 a 1)")
            self._top_p = float(top_p)
        if max_saida is not None:
            if not _saida_ok(max_saida): raise ValueError("max_saida fora da faixa (128 a 32768)")
            self._max_saida = int(max_saida)
        if semente != "manter":
            if not _semente_ok(semente): raise ValueError("semente fora da faixa (0 a 2147483647 ou None)")
            self._semente = semente
        self._perfil = self._perfil_se_bater() or "personalizado"
        self._salvar()
        return self.estado()
    def _perfil_se_bater(self):
        for nome, p in PERFIS.items():
            if (self._temperatura == p["temperatura"] and self._top_p == p["top_p"]
                    and self._max_saida == p["max_saida"]):
                return nome
        return None
    def avisos(self):
        lista = []
        if self._temperatura > 0.5 and self._top_p < 1.0:
            lista.append("temperatura e top_p mexidos juntos: os guias recomendam ajustar um de cada vez")
        if self._temperatura >= 1.5:
            lista.append("temperatura bem alta: a resposta pode sair variada demais pro suporte")
        if self._max_saida >= 16384:
            lista.append("teto de saida alto: resposta longa custa mais e demora mais")
        return lista
    def parametros(self):
        return {"temperatura": self._temperatura, "top_p": self._top_p,
                "max_saida": self._max_saida, "semente": self._semente}
    def estado(self):
        return {"perfil": self._perfil, "rotulo": (PERFIS[self._perfil]["rotulo"] if self._perfil in PERFIS else "Personalizado"),
                "temperatura": self._temperatura, "top_p": self._top_p,
                "max_saida": self._max_saida, "semente": self._semente,
                "avisos": self.avisos()}
    def texto_simples(self):
        e = self.estado()
        base = (f"Geracao no perfil {e['rotulo']}: temperatura {e['temperatura']}, "
                f"top_p {e['top_p']}, saida ate {e['max_saida']} tokens.")
        if e["avisos"]: return base + " Avisos: " + "; ".join(e["avisos"]) + "."
        return base
