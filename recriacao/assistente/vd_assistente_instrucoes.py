# Virtux Desk - recriacao do assistente: instrucoes fixas (original)
# Assistentes com painel de personalizacao (ChatGPT Custom
# Instructions, instrucoes de conta do Claude, painel avancado da
# Strategy, guias dez/2026) guardam um texto permanente que vale pra
# toda conversa: papel, contexto estavel, formato da resposta e
# limites. A recomendacao recorrente e manter curto, direto e sem
# contradicao, porque instrucao longa demais perde aderencia no meio.
# Pro assistente do prestador isso vira politica local: quatro blocos
# nomeados guardados no diretorio de dados do usuario, fora do repo,
# com teto total, montagem numa ordem fixa pro motor colocar no comeco
# de cada pedido e aviso quando dois blocos se contradizem em palavras
# opostas simples. O modulo nunca le a chave de API nem chama o
# provedor: ele so guarda, valida e monta o texto.
from __future__ import annotations
import json, re, unicodedata
from pathlib import Path

_ARQUIVO = "assistente-instrucoes.json"
BLOCOS = ("papel", "contexto", "formato", "limites")
ROTULOS = {"papel": "Papel", "contexto": "Contexto",
           "formato": "Formato", "limites": "Limites"}
_TETO_BLOCO = 800
_TETO_TOTAL = 2000
_SEGREDO_RE = re.compile(r"(sk-[A-Za-z0-9_\-]{8,}|api[_ ]?key|senha\s*[:=]|password\s*[:=]|token\s*[:=]|bearer\s+[A-Za-z0-9._\-]{8,})", re.IGNORECASE)
_CAMPOS_SEGREDO = ("api_key", "chave", "senha", "token", "segredo")
_OPOSTOS = (("curto", "longo"), ("curta", "longa"), ("detalhado", "resumido"),
            ("detalhada", "resumida"), ("rapido", "lento"))

def _parece_segredo(t): return isinstance(t, str) and bool(_SEGREDO_RE.search(t))
def _norm(t):
    t = unicodedata.normalize("NFD", str(t).lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")

class InstrucoesAssistente:
    """Instrucoes fixas do prestador, guardadas fora do repositorio."""
    def __init__(self, diretorio_dados):
        self._dir = Path(diretorio_dados); self._caminho = self._dir / _ARQUIVO
        self._blocos = {b: "" for b in BLOCOS}
        self._carregar()
    def _carregar(self):
        try: bruto = json.loads(self._caminho.read_text(encoding="utf-8"))
        except Exception: return
        if not isinstance(bruto, dict) or any(k in bruto for k in _CAMPOS_SEGREDO): return
        guardados = bruto.get("blocos")
        if not isinstance(guardados, dict): return
        for b in BLOCOS:
            v = guardados.get(b)
            if isinstance(v, str) and len(v) <= _TETO_BLOCO and not _parece_segredo(v):
                self._blocos[b] = v
    def _salvar(self):
        self._dir.mkdir(parents=True, exist_ok=True)
        self._caminho.write_text(json.dumps({"blocos": self._blocos},
            ensure_ascii=False, indent=2), encoding="utf-8")
    def _total(self): return sum(len(v) for v in self._blocos.values())
    def definir_bloco(self, bloco, texto):
        if bloco not in BLOCOS:
            raise ValueError("bloco desconhecido: use papel, contexto, formato ou limites")
        if not isinstance(texto, str): raise ValueError("texto do bloco precisa ser texto")
        texto = texto.strip()
        if _parece_segredo(texto): raise ValueError("texto com cara de segredo recusado")
        if len(texto) > _TETO_BLOCO:
            raise ValueError(f"bloco passa do teto de {_TETO_BLOCO} caracteres")
        novo_total = self._total() - len(self._blocos[bloco]) + len(texto)
        if novo_total > _TETO_TOTAL:
            raise ValueError(f"instrucoes passam do teto total de {_TETO_TOTAL} caracteres")
        self._blocos[bloco] = texto
        self._salvar()
        return self.estado()
    def limpar_bloco(self, bloco):
        if bloco not in BLOCOS:
            raise ValueError("bloco desconhecido: use papel, contexto, formato ou limites")
        self._blocos[bloco] = ""
        self._salvar()
        return self.estado()
    def limpar_tudo(self):
        self._blocos = {b: "" for b in BLOCOS}
        self._salvar()
        return self.estado()
    def avisos(self):
        lista = []
        tudo = _norm(" ".join(self._blocos.values()))
        palavras = set(re.findall(r"[a-z]+", tudo))
        for a, b in _OPOSTOS:
            if a in palavras and b in palavras:
                lista.append(f"possivel contradicao: '{a}' e '{b}' aparecem nas instrucoes")
        if self._total() > 1500:
            lista.append("instrucoes longas: a aderencia cai no meio; considere encurtar")
        if self._blocos["papel"] == "":
            lista.append("sem bloco de papel: os guias recomendam comecar pelo papel")
        return lista
    def montar(self):
        partes = []
        for b in BLOCOS:
            if self._blocos[b]:
                partes.append(f"{ROTULOS[b]}: {self._blocos[b]}")
        return "\n".join(partes)
    def estado(self):
        return {"blocos": dict(self._blocos), "total_caracteres": self._total(),
                "teto_total": _TETO_TOTAL, "preenchidos": [b for b in BLOCOS if self._blocos[b]],
                "avisos": self.avisos()}
    def texto_simples(self):
        e = self.estado()
        if not e["preenchidos"]:
            return "Sem instrucoes fixas: o assistente responde so pelo pedido de cada vez."
        base = (f"Instrucoes fixas em {len(e['preenchidos'])} bloco(s) "
                f"({', '.join(ROTULOS[b] for b in e['preenchidos'])}), "
                f"{e['total_caracteres']} de {_TETO_TOTAL} caracteres.")
        if e["avisos"]: return base + " Avisos: " + "; ".join(e["avisos"]) + "."
        return base
