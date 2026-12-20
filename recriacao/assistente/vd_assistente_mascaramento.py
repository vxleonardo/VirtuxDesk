# Virtux Desk - recriacao do assistente: mascaramento de dados (original)
# Guias de privacidade de IA em suporte (LGPD art. 6 e guias 2026 de
# redacao antes do envio ao provedor): dado pessoal que nao precisa
# sair da maquina do prestador nao sai. Este modulo confere o texto
# do pedido e do contexto ANTES de ir pro provedor e mascara os
# padroes conhecidos ligados na politica (e-mail, CPF, CNPJ,
# telefone brasileiro e cartao), contando por tipo. Texto com cara
# de segredo (chave de API, senha declarada) NAO e mascarado: e
# recusado, falha fechada, pra ninguem achar que mascarar resolve.
# A politica e as contagens ficam em assistente-mascaramento.json
# no diretorio de dados do usuario, fora do repo. O modulo nunca
# le a chave, nunca chama o provedor e nunca guarda o texto original.
from __future__ import annotations
import json, re
from pathlib import Path

_ARQUIVO = "assistente-mascaramento.json"
_CATEGORIAS = ("email", "cpf", "cnpj", "telefone", "cartao")
_SEGREDO_RE = re.compile(r"(sk-[A-Za-z0-9_\-]{8,}|api[_ ]?key|senha\s*[:=]|password\s*[:=]|token\s*[:=]|bearer\s+[A-Za-z0-9._\-]{8,})", re.IGNORECASE)
_CAMPOS_SEGREDO = ("api_key", "chave", "senha", "token", "segredo")
_PADROES = {
    "cartao": re.compile(r"\b(?:\d[ -]?){13,19}\b"),
    "cnpj": re.compile(r"\b\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}\b"),
    "cpf": re.compile(r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b|\b\d{11}\b"),
    "telefone": re.compile(r"(?:\+55\s?)?\(?\d{2}\)?\s?9?\d{4}[- ]\d{4}\b"),
    "email": re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}"),
}
_ORDEM = ("cartao", "cnpj", "cpf", "telefone", "email")

def _parece_segredo(t): return isinstance(t, str) and bool(_SEGREDO_RE.search(t))

def _mascara_email(m):
    local, _, dom = m.group(0).partition("@")
    return (local[:1] or "*") + "***@" + dom

def _mascara_digitos(m):
    s = m.group(0)
    digitos = [c for c in s if c.isdigit()]
    manter = set(range(len(digitos)-2, len(digitos)))
    out, idx = [], 0
    for c in s:
        if c.isdigit():
            out.append(c if idx in manter else "*"); idx += 1
        else:
            out.append(c)
    return "".join(out)

_MASCARAS = {"email": _mascara_email, "cpf": _mascara_digitos, "cnpj": _mascara_digitos, "telefone": _mascara_digitos, "cartao": _mascara_digitos}

class MascaramentoAssistente:
    """Politica local de mascaramento + mascarar() com contagem por tipo."""
    def __init__(self, diretorio_dados):
        self._dir = Path(diretorio_dados); self._caminho = self._dir / _ARQUIVO
        self._ligado = True
        self._categorias = {c: True for c in _CATEGORIAS}
        self._totais = {c: 0 for c in _CATEGORIAS}
        self._textos = 0
        self._carregar()
    def _carregar(self):
        try: bruto = json.loads(self._caminho.read_text(encoding="utf-8"))
        except Exception: return
        if not isinstance(bruto, dict) or any(k in bruto for k in _CAMPOS_SEGREDO): return
        if isinstance(bruto.get("ligado"), bool): self._ligado = bruto["ligado"]
        cats = bruto.get("categorias")
        if isinstance(cats, dict):
            for c in _CATEGORIAS:
                if isinstance(cats.get(c), bool): self._categorias[c] = cats[c]
        tot = bruto.get("totais")
        if isinstance(tot, dict):
            for c in _CATEGORIAS:
                v = tot.get(c)
                if isinstance(v, int) and not isinstance(v, bool) and v >= 0: self._totais[c] = v
        if isinstance(bruto.get("textos"), int) and bruto["textos"] >= 0: self._textos = bruto["textos"]
    def _salvar(self):
        self._dir.mkdir(parents=True, exist_ok=True)
        self._caminho.write_text(json.dumps({"ligado": self._ligado, "categorias": self._categorias, "totais": self._totais, "textos": self._textos}, ensure_ascii=False, indent=2), encoding="utf-8")
        try: self._caminho.chmod(0o600)
        except Exception: pass
    def definir_ligado(self, ligado):
        if not isinstance(ligado, bool): raise ValueError("ligado deve ser verdadeiro ou falso")
        self._ligado = ligado; self._salvar(); return self.estado()
    def definir_categoria(self, categoria, ligada):
        if categoria not in _CATEGORIAS: raise ValueError("categoria desconhecida: %s" % categoria)
        if not isinstance(ligada, bool): raise ValueError("ligada deve ser verdadeiro ou falso")
        self._categorias[categoria] = ligada; self._salvar(); return self.estado()
    def mascarar(self, texto):
        if not isinstance(texto, str): raise ValueError("texto invalido")
        if _parece_segredo(texto): raise ValueError("texto com cara de segredo: recusado, nao mascarado")
        if not self._ligado:
            return {"texto": texto, "achados": {}, "total": 0, "ligado": False}
        achados = {}
        saida = texto
        for cat in _ORDEM:
            if not self._categorias.get(cat): continue
            saida, n = _PADROES[cat].subn(_MASCARAS[cat], saida)
            if n: achados[cat] = n
        if achados:
            for c, n in achados.items(): self._totais[c] += n
            self._textos += 1; self._salvar()
        return {"texto": saida, "achados": achados, "total": sum(achados.values()), "ligado": True}
    def pode_enviar(self, texto):
        # So consulta: True se nao ha segredo e (desligado ou nada seria achado).
        if not isinstance(texto, str) or _parece_segredo(texto): return False
        if not self._ligado: return True
        return all(not (self._categorias.get(c) and _PADROES[c].search(texto)) for c in _ORDEM)
    def estado(self):
        return {"ligado": self._ligado, "categorias": dict(self._categorias), "totais": dict(self._totais), "total": sum(self._totais.values()), "textos_com_mascara": self._textos, "categorias_conhecidas": list(_CATEGORIAS)}
    def texto_simples(self):
        e = self.estado()
        if not e["ligado"]: return "Mascaramento desligado: nenhum dado e mascarado antes do envio."
        if not e["total"]: return "Mascaramento ligado: nenhum dado mascarado ate agora."
        partes = ["%s %d" % (c, e["totais"][c]) for c in _CATEGORIAS if e["totais"][c]]
        return "Mascaramento ligado: %d dados mascarados (%s) em %d textos." % (e["total"], ", ".join(partes), e["textos_com_mascara"])
