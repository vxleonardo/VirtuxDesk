# Virtux Desk - recriacao do assistente: marcadores de momento (original)
# No TeamViewer Assist AR o especialista marca pontos da sessao e
# comenta cada marcador pra revisar depois (teamviewer.com, base de
# suporte "Commenting markers & annotations"). Aqui o prestador
# marca instantes da sessao do assistente (segundos desde o inicio)
# com um tipo conhecido e uma nota curta, pra voltar naqueles
# momentos no resumo e na gravacao. Os marcadores ficam em
# assistente-marcadores.json no diretorio de dados do usuario, fora
# do repo, por sessao, com teto por sessao; nota com cara de segredo
# e recusada, arquivo com campo de segredo e ignorado na carga e o
# modulo nunca le a chave nem chama o provedor. So registra e lista:
# quem mostra na linha do tempo e a tela, quem pula pro instante e
# o tocador da gravacao.
from __future__ import annotations
import json, re
from pathlib import Path

_ARQUIVO = "assistente-marcadores.json"
_TIPOS = ("erro", "decisao", "confirmacao", "duvida", "destaque", "outro")
_TETO_POR_SESSAO = 100
_TETO_NOTA = 280
_TETO_INSTANTE = 86400
_SEGREDO_RE = re.compile(r"(sk-[A-Za-z0-9_\-]{8,}|api[_ ]?key|senha\s*[:=]|password\s*[:=]|token\s*[:=]|bearer\s+[A-Za-z0-9._\-]{8,})", re.IGNORECASE)
_CAMPOS_SEGREDO = ("api_key", "chave", "senha", "token", "segredo")

def _parece_segredo(t): return isinstance(t, str) and bool(_SEGREDO_RE.search(t))

def _sessao_valida(s):
    if not isinstance(s, str) or not s.strip() or len(s) > 80 or _parece_segredo(s):
        raise ValueError("sessao invalida")
    return s.strip()

def _instante_valido(i):
    if isinstance(i, bool) or not isinstance(i, (int, float)) or i < 0 or i > _TETO_INSTANTE:
        raise ValueError("instante fora da faixa 0 a %d" % _TETO_INSTANTE)
    return int(i)

def _nota_valida(n):
    if n is None: return ""
    if not isinstance(n, str) or len(n) > _TETO_NOTA or _parece_segredo(n):
        raise ValueError("nota invalida ou com cara de segredo")
    return n.strip()

class MarcadoresAssistente:
    """Marcadores de momento por sessao: marcar, listar, remover, limpar."""
    def __init__(self, diretorio_dados, agora=None):
        import time
        self._dir = Path(diretorio_dados); self._caminho = self._dir / _ARQUIVO
        self._agora = agora or time.time
        self._por_sessao = {}
        self._carregar()
    def _carregar(self):
        try: bruto = json.loads(self._caminho.read_text(encoding="utf-8"))
        except Exception: return
        if not isinstance(bruto, dict) or any(k in bruto for k in _CAMPOS_SEGREDO): return
        dados = bruto.get("sessoes")
        if not isinstance(dados, dict): return
        for sessao, itens in dados.items():
            if not isinstance(itens, list): continue
            limpos = []
            for m in itens:
                if not isinstance(m, dict) or any(k in m for k in _CAMPOS_SEGREDO): continue
                try:
                    limpos.append({"instante": _instante_valido(m.get("instante")),
                                   "tipo": m.get("tipo") if m.get("tipo") in _TIPOS else "outro",
                                   "nota": _nota_valida(m.get("nota")), "quando": m.get("quando")})
                except ValueError: continue
            if limpos: self._por_sessao[str(sessao)[:80]] = limpos[:_TETO_POR_SESSAO]
    def _salvar(self):
        self._dir.mkdir(parents=True, exist_ok=True)
        try: self._caminho.chmod(0o600)
        except Exception: pass
        self._caminho.write_text(json.dumps({"sessoes": self._por_sessao}, ensure_ascii=False, indent=2), encoding="utf-8")
        try: self._caminho.chmod(0o600)
        except Exception: pass
    def marcar(self, sessao, instante, tipo="destaque", nota=""):
        sessao = _sessao_valida(sessao); instante = _instante_valido(instante)
        if tipo not in _TIPOS: raise ValueError("tipo desconhecido: %s" % tipo)
        nota = _nota_valida(nota)
        itens = self._por_sessao.setdefault(sessao, [])
        if len(itens) >= _TETO_POR_SESSAO: raise ValueError("teto de marcadores da sessao atingido")
        m = {"instante": instante, "tipo": tipo, "nota": nota, "quando": float(self._agora())}
        itens.append(m); itens.sort(key=lambda x: x["instante"])
        self._salvar()
        return dict(m)
    def listar(self, sessao, tipo=None):
        sessao = _sessao_valida(sessao)
        if tipo is not None and tipo not in _TIPOS: raise ValueError("tipo desconhecido: %s" % tipo)
        itens = self._por_sessao.get(sessao, [])
        return [dict(m) for m in itens if tipo is None or m["tipo"] == tipo]
    def remover(self, sessao, instante, tipo=None):
        sessao = _sessao_valida(sessao); instante = _instante_valido(instante)
        itens = self._por_sessao.get(sessao, [])
        for i, m in enumerate(itens):
            if m["instante"] == instante and (tipo is None or m["tipo"] == tipo):
                del itens[i]
                if not itens: self._por_sessao.pop(sessao, None)
                self._salvar(); return True
        return False
    def limpar_sessao(self, sessao):
        sessao = _sessao_valida(sessao)
        n = len(self._por_sessao.pop(sessao, []))
        if n: self._salvar()
        return n
    def estado(self, sessao=None):
        if sessao is not None:
            itens = self.listar(sessao)
            por_tipo = {}
            for m in itens: por_tipo[m["tipo"]] = por_tipo.get(m["tipo"], 0) + 1
            return {"sessao": sessao, "total": len(itens), "por_tipo": por_tipo, "tipos": list(_TIPOS)}
        return {"sessoes": len(self._por_sessao), "total": sum(len(v) for v in self._por_sessao.values()), "tipos": list(_TIPOS)}
    def texto_simples(self, sessao=None):
        e = self.estado(sessao)
        if sessao is None: return "Marcadores: %d no total em %d sessoes." % (e["total"], e["sessoes"])
        if not e["total"]: return "Marcadores da sessao: nenhum."
        partes = ["%ds %s%s" % (m["instante"], m["tipo"], (" - " + m["nota"]) if m["nota"] else "") for m in self.listar(sessao)]
        return "Marcadores da sessao (%d): " % e["total"] + "; ".join(partes) + "."
