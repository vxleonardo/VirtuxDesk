# Virtux Desk - recriacao do assistente: verificacao de ambiente (original)
# Guias de pre-voo de suporte remoto (TeamViewer, base de suporte:
# conferir o aparelho antes de conectar; guias de readiness de
# agentes de IA, 2026) mostram que a maioria das falhas de sessao
# e ambiente local: sem rede, sem espaco, sem permissao de captura
# ou sem a ferramenta auxiliar. Este modulo confere a maquina DO
# PRESTADOR antes do primeiro pedido, por sondas injetaveis com
# nome conhecido: cada item e obrigatorio ou opcional, sonda que
# falta ou explode conta como falha (falha fechada), obrigatorio
# falhando bloqueia e opcional falhando so avisa. O retrato fica
# em assistente-ambiente.json no diretorio de dados do usuario,
# fora do repo, so com nome/situacao de cada item; detalhe com
# cara de segredo e recusado e o modulo nunca le a chave nem
# chama o provedor.
from __future__ import annotations
import json, re
from pathlib import Path

_ARQUIVO = "assistente-ambiente.json"
_ITENS_CONHECIDOS = ("rede", "espaco_disco", "captura_tela", "microfone", "ferramenta_video", "escrita_dados")
_SEGREDO_RE = re.compile(r"(sk-[A-Za-z0-9_\-]{8,}|api[_ ]?key|senha\s*[:=]|password\s*[:=]|token\s*[:=]|bearer\s+[A-Za-z0-9._\-]{8,})", re.IGNORECASE)
_CAMPOS_SEGREDO = ("api_key", "chave", "senha", "token", "segredo")

def _parece_segredo(t): return isinstance(t, str) and bool(_SEGREDO_RE.search(t))

class AmbienteAssistente:
    """Pre-voo de ambiente local: confere sondas nomeadas antes da sessao."""
    def __init__(self, diretorio_dados, sondas=None, obrigatorios=None, agora=None):
        import time
        self._dir = Path(diretorio_dados); self._caminho = self._dir / _ARQUIVO
        self._agora = agora or time.time
        self._sondas = {}
        for nome, sonda in (sondas or {}).items():
            self.registrar_sonda(nome, sonda)
        self._obrigatorios = set(_ITENS_CONHECIDOS[:3])
        for nome in (obrigatorios or []):
            if nome not in _ITENS_CONHECIDOS: raise ValueError("item desconhecido: %s" % nome)
            self._obrigatorios.add(nome)
        self._ultimo = None
        self._carregar()
    def registrar_sonda(self, nome, sonda):
        if nome not in _ITENS_CONHECIDOS: raise ValueError("item desconhecido: %s" % nome)
        if not callable(sonda): raise ValueError("sonda precisa ser chamavel")
        self._sondas[nome] = sonda
        return nome
    def definir_obrigatorio(self, nome, obrigatorio=True):
        if nome not in _ITENS_CONHECIDOS: raise ValueError("item desconhecido: %s" % nome)
        if obrigatorio: self._obrigatorios.add(nome)
        else: self._obrigatorios.discard(nome)
        return sorted(self._obrigatorios)
    def _carregar(self):
        try: bruto = json.loads(self._caminho.read_text(encoding="utf-8"))
        except Exception: return
        if not isinstance(bruto, dict) or any(k in bruto for k in _CAMPOS_SEGREDO): return
        u = bruto.get("ultimo")
        if isinstance(u, dict) and isinstance(u.get("itens"), dict):
            itens = {k: v for k, v in u["itens"].items() if k in _ITENS_CONHECIDOS and v in ("ok", "falhou", "sem_sonda")}
            if itens: self._ultimo = {"quando": u.get("quando"), "itens": itens}
    def _salvar(self):
        self._dir.mkdir(parents=True, exist_ok=True)
        self._caminho.write_text(json.dumps({"ultimo": self._ultimo}, ensure_ascii=False, indent=2), encoding="utf-8")
    def verificar(self):
        itens = {}
        for nome in _ITENS_CONHECIDOS:
            sonda = self._sondas.get(nome)
            if sonda is None:
                itens[nome] = "sem_sonda"; continue
            try:
                resultado = sonda()
            except Exception:
                itens[nome] = "falhou"; continue
            if isinstance(resultado, dict):
                if any(_parece_segredo(str(v)) for v in resultado.values()):
                    raise ValueError("detalhe com cara de segredo recusado")
                ok = resultado.get("ok") is True
            else:
                ok = resultado is True
            itens[nome] = "ok" if ok else "falhou"
        self._ultimo = {"quando": float(self._agora()), "itens": itens}
        self._salvar()
        return self.estado()
    def _bloqueios(self):
        if not self._ultimo: return ["ambiente ainda nao verificado"]
        return [n for n in sorted(self._obrigatorios) if self._ultimo["itens"].get(n) != "ok"]
    def _avisos(self):
        if not self._ultimo: return []
        return [n for n in _ITENS_CONHECIDOS if n not in self._obrigatorios and self._ultimo["itens"].get(n) != "ok"]
    def pode_iniciar(self):
        return not self._bloqueios()
    def estado(self):
        return {"verificado": self._ultimo is not None, "quando": (self._ultimo or {}).get("quando"),
                "itens": dict((self._ultimo or {}).get("itens") or {}),
                "obrigatorios": sorted(self._obrigatorios),
                "bloqueios": self._bloqueios(), "avisos": self._avisos(),
                "pode_iniciar": self.pode_iniciar()}
    def texto_simples(self):
        e = self.estado()
        if not e["verificado"]: return "Ambiente: ainda nao verificado."
        partes = ["%s: %s" % (n, e["itens"].get(n, "sem_sonda")) for n in _ITENS_CONHECIDOS]
        linha = "Ambiente: " + ("pronto pra iniciar." if e["pode_iniciar"] else "bloqueado por " + ", ".join(e["bloqueios"]) + ".")
        if e["avisos"]: linha += " Avisos: " + ", ".join(e["avisos"]) + "."
        return linha + " Itens: " + "; ".join(partes) + "."
