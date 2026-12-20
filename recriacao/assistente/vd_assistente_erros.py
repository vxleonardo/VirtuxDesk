# Virtux Desk - recriacao do assistente: erros do provedor (original)
# Guias de analise de erros de agentes de IA (botgauge.com, "Error
# Analysis for AI Agents", 2026; joinai.com, taxonomia de falhas em
# producao) recomendam agrupar cada falha num tipo nomeado, contar
# quantas vezes cada tipo acontece e ranquear pelo mais frequente,
# em vez de olhar erro solto. Pro assistente do prestador isso vira
# guarda local no diretorio de dados do usuario, fora do repo: cada
# erro do provedor entra numa categoria conhecida (as mesmas do teste
# de conexao), com contagem por categoria e por modelo, ultima
# ocorrencia e o tipo mais frequente em linguagem simples. So
# registra e resume - nunca bloqueia pedido, nunca chama o provedor
# e nunca le a chave de API.
from __future__ import annotations
import json, re
from pathlib import Path

_ARQUIVO = "assistente-erros.json"
_MAX_REGISTROS = 200
_CATEGORIAS = ("sem_rede", "tempo_esgotado", "limite", "credencial",
               "modelo_nao_encontrado", "servidor", "pedido_invalido",
               "desconhecido")
_NOMES = {"sem_rede": "sem rede", "tempo_esgotado": "tempo esgotado",
          "limite": "limite do provedor (429)",
          "credencial": "credencial recusada (401/403)",
          "modelo_nao_encontrado": "modelo nao encontrado (404)",
          "servidor": "erro do servidor do provedor (5xx)",
          "pedido_invalido": "pedido invalido",
          "desconhecido": "erro desconhecido"}
_SEGREDO_RE = re.compile(r"(sk-[A-Za-z0-9_\-]{8,}|api[_ ]?key|senha\s*[:=]|password\s*[:=]|token\s*[:=]|bearer\s+[A-Za-z0-9._\-]{8,})", re.IGNORECASE)
_CAMPOS_SEGREDO = ("api_key", "chave", "senha", "token", "segredo")

def _parece_segredo(t): return isinstance(t, str) and bool(_SEGREDO_RE.search(t))
def _inteiro(v): return isinstance(v, int) and not isinstance(v, bool)

def classificar_status(status):
    """Traduz um status HTTP do provedor pra categoria conhecida."""
    if status is None: return "sem_rede"
    if not _inteiro(status): return "desconhecido"
    if status in (401, 403): return "credencial"
    if status == 404: return "modelo_nao_encontrado"
    if status == 408 or status == 504: return "tempo_esgotado"
    if status == 429: return "limite"
    if status == 400 or status == 422: return "pedido_invalido"
    if 500 <= status <= 599: return "servidor"
    return "desconhecido"

class ErrosAssistente:
    """Guarda local de erros: categorias, contagens e o mais frequente."""
    def __init__(self, diretorio_dados, agora=None):
        import time
        self._dir = Path(diretorio_dados); self._caminho = self._dir / _ARQUIVO
        self._agora = agora or time.time
        self._registros_lista = []; self._total = 0
        self._carregar()
    def _carregar(self):
        try: bruto = json.loads(self._caminho.read_text(encoding="utf-8"))
        except Exception: return
        if not isinstance(bruto, dict) or any(k in bruto for k in _CAMPOS_SEGREDO): return
        lista = bruto.get("registros")
        if isinstance(lista, list):
            for r in lista[-_MAX_REGISTROS:]:
                if (isinstance(r, dict) and r.get("categoria") in _CATEGORIAS
                        and isinstance(r.get("modelo"), str)
                        and not _parece_segredo(r["modelo"])
                        and not _parece_segredo(r.get("detalhe"))):
                    self._registros_lista.append({
                        "categoria": r["categoria"],
                        "modelo": r["modelo"][:120],
                        "detalhe": (r.get("detalhe") or "")[:200] if isinstance(r.get("detalhe"), str) else "",
                        "t": r.get("t") if isinstance(r.get("t"), (int, float)) else 0})
        v = bruto.get("total")
        if _inteiro(v) and v >= 0: self._total = v
    def _salvar(self):
        self._dir.mkdir(parents=True, exist_ok=True)
        self._caminho.write_text(json.dumps({"registros": self._registros_lista[-_MAX_REGISTROS:], "total": self._total}, ensure_ascii=False, indent=2), encoding="utf-8")
    def _contagens(self, modelo=None):
        c = {k: 0 for k in _CATEGORIAS}
        for r in self._registros_lista:
            if modelo is None or r["modelo"] == modelo: c[r["categoria"]] += 1
        return c
    def estado(self, modelo=None):
        c = self._contagens(modelo)
        guardados = sum(c.values())
        mais = None
        for k in _CATEGORIAS:
            if c[k] and (mais is None or c[k] > c[mais]): mais = k
        ultimo = None
        for r in reversed(self._registros_lista):
            if modelo is None or r["modelo"] == modelo:
                ultimo = {"categoria": r["categoria"], "modelo": r["modelo"], "t": r["t"]}
                break
        return {"total": self._total, "guardados": guardados,
                "por_categoria": c, "mais_frequente": mais,
                "mais_frequente_nome": _NOMES[mais] if mais else None,
                "ultimo": ultimo, "modelo": modelo}
    def registrar(self, categoria, modelo, detalhe=None):
        if categoria not in _CATEGORIAS:
            return {"ok": False, "motivo": "categoria_desconhecida",
                    "categorias": list(_CATEGORIAS), **self.estado()}
        if _parece_segredo(modelo) or _parece_segredo(detalhe):
            return {"ok": False, "motivo": "texto_com_cara_de_segredo", **self.estado()}
        if not isinstance(modelo, str) or not modelo.strip():
            return {"ok": False, "motivo": "modelo_vazio", **self.estado()}
        self._registros_lista.append({"categoria": categoria,
            "modelo": modelo.strip()[:120],
            "detalhe": (detalhe or "")[:200] if isinstance(detalhe, str) else "",
            "t": float(self._agora())})
        self._registros_lista = self._registros_lista[-_MAX_REGISTROS:]
        self._total += 1; self._salvar()
        return {"ok": True, **self.estado(modelo.strip())}
    def registrar_status(self, status, modelo, detalhe=None):
        return self.registrar(classificar_status(status), modelo, detalhe)
    def limpar(self, modelo=None):
        if modelo is None:
            n = len(self._registros_lista); self._registros_lista = []
        else:
            n = sum(1 for r in self._registros_lista if r["modelo"] == modelo)
            self._registros_lista = [r for r in self._registros_lista if r["modelo"] != modelo]
        if n: self._salvar()
        return {"ok": True, "removidos": n, **self.estado(modelo)}
    def texto_simples(self, modelo=None):
        e = self.estado(modelo)
        linhas = ["Erros do provedor do assistente",
                  f"Total registrado: {e['total']} (guardados: {e['guardados']})."]
        if e["mais_frequente"]:
            linhas.append(f"Mais frequente: {e['mais_frequente_nome']} "
                          f"({e['por_categoria'][e['mais_frequente']]}x).")
            for k in _CATEGORIAS:
                if e["por_categoria"][k]:
                    linhas.append(f"- {_NOMES[k]}: {e['por_categoria'][k]}")
        else:
            linhas.append("Nenhum erro guardado.")
        return "\n".join(linhas)
