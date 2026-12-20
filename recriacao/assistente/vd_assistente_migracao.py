# Virtux Desk - recriacao do assistente: migracao de estado (original)
# Guias de evolucao de agentes de IA em producao (versionamento de
# estado local): cada arquivo de estado do assistente carrega a
# versao do seu formato no campo "_versao"; quando um modulo muda o
# formato, a migracao sobe a versao passo a passo, com o passo
# registrado antes, nunca pulando versao nem inventando conversao.
# Diferente da integridade (resumo sha256 que so aponta mudanca) e
# da copia de seguranca (copia e volta), este modulo CONVERTE o
# formato: planejar() so lista o que falta, aplicar() roda os
# passos injetaveis um a um, grava atomico com permissao 0600 e
# registra o historico. Arquivo com campo de segredo nunca e lido
# nem escrito. O registro fica em assistente-migracao.json no
# diretorio de dados do usuario, fora do repo. O modulo nunca le a
# chave, nunca chama o provedor e nao conhece o formato de ninguem:
# quem conhece o formato registra o passo.
from __future__ import annotations
import json, re
from datetime import datetime
from pathlib import Path

_ARQUIVO = "assistente-migracao.json"
_SEGREDO_RE = re.compile(r"(sk-[A-Za-z0-9_\-]{8,}|api[_ ]?key|senha\s*[:=]|password\s*[:=]|token\s*[:=]|bearer\s+[A-Za-z0-9._\-]{8,})", re.IGNORECASE)
_CAMPOS_SEGREDO = ("api_key", "chave", "senha", "token", "segredo")
_NOME_RE = re.compile(r"^assistente-[a-z0-9_\-]+\.json$")
_TETO_HISTORICO = 100

def _parece_segredo(t): return isinstance(t, str) and bool(_SEGREDO_RE.search(t))

def _nome_ok(nome):
    if not isinstance(nome, str) or not _NOME_RE.match(nome) or nome == _ARQUIVO: raise ValueError("nome de arquivo de estado invalido: %s" % nome)
    if _parece_segredo(nome): raise ValueError("nome com cara de segredo: recusado")
    return nome

def _versao_ok(v, nome="versao"):
    if isinstance(v, bool) or not isinstance(v, int) or v < 1 or v > 1000: raise ValueError("%s invalida" % nome)
    return v

def _tem_segredo(obj):
    if isinstance(obj, dict):
        return any(k in _CAMPOS_SEGREDO or _tem_segredo(v) for k, v in obj.items())
    if isinstance(obj, list): return any(_tem_segredo(v) for v in obj)
    return False

class MigracaoAssistente:
    """Versao de formato dos arquivos de estado + passos de migracao."""
    def __init__(self, diretorio_dados, agora=None):
        self._dir = Path(diretorio_dados); self._caminho = self._dir / _ARQUIVO
        self._agora = agora or datetime.now
        self._esperados = {}
        self._historico = []
        self._passos = {}
        self._carregar()
    def _carregar(self):
        try: bruto = json.loads(self._caminho.read_text(encoding="utf-8"))
        except Exception: return
        if not isinstance(bruto, dict) or _tem_segredo(bruto): return
        esp = bruto.get("esperados")
        if isinstance(esp, dict):
            for nome, v in esp.items():
                try: self._esperados[_nome_ok(nome)] = _versao_ok(v)
                except Exception: continue
        hist = bruto.get("historico")
        if isinstance(hist, list):
            for h in hist[-_TETO_HISTORICO:]:
                if isinstance(h, dict) and isinstance(h.get("arquivo"), str): self._historico.append(h)
    def _salvar(self):
        self._dir.mkdir(parents=True, exist_ok=True)
        self._caminho.write_text(json.dumps({"esperados": self._esperados, "historico": self._historico[-_TETO_HISTORICO:]}, ensure_ascii=False, indent=2), encoding="utf-8")
        try: self._caminho.chmod(0o600)
        except Exception: pass
    # --- configuracao ---
    def definir_esperado(self, arquivo, versao):
        nome = _nome_ok(arquivo); v = _versao_ok(versao)
        self._esperados[nome] = v; self._salvar(); return self.estado()
    def registrar_passo(self, arquivo, de_versao, funcao):
        nome = _nome_ok(arquivo); de = _versao_ok(de_versao, "versao de origem")
        if not callable(funcao): raise ValueError("passo deve ser chamavel")
        self._passos[(nome, de)] = funcao; return self.estado()
    # --- leitura de versao ---
    def _ler_estado(self, nome):
        caminho = self._dir / nome
        try: bruto = json.loads(caminho.read_text(encoding="utf-8"))
        except Exception: return None
        if not isinstance(bruto, dict) or _tem_segredo(bruto): return None
        return bruto
    def versao_de(self, arquivo):
        nome = _nome_ok(arquivo)
        bruto = self._ler_estado(nome)
        if bruto is None: return None
        v = bruto.get("_versao", 1)
        return v if isinstance(v, int) and not isinstance(v, bool) and v >= 1 else None
    def pendentes(self):
        out = []
        for nome, esperado in sorted(self._esperados.items()):
            atual = self.versao_de(nome)
            if atual is None: out.append({"arquivo": nome, "de": None, "para": esperado, "motivo": "arquivo ausente, invalido ou com segredo"})
            elif atual < esperado: out.append({"arquivo": nome, "de": atual, "para": esperado, "motivo": "versao antiga"})
            elif atual > esperado: out.append({"arquivo": nome, "de": atual, "para": esperado, "motivo": "versao mais nova que a esperada: nao mexer"})
        return out
    # --- aplicacao ---
    def aplicar(self, arquivo=None):
        nomes = [ _nome_ok(arquivo) ] if arquivo else sorted(self._esperados)
        resultados = []
        for nome in nomes:
            esperado = self._esperados.get(nome)
            if esperado is None: resultados.append({"arquivo": nome, "ok": False, "erro": "sem versao esperada definida"}); continue
            atual = self.versao_de(nome)
            if atual is None: resultados.append({"arquivo": nome, "ok": False, "erro": "arquivo ausente, invalido ou com segredo"}); continue
            if atual >= esperado: resultados.append({"arquivo": nome, "ok": True, "de": atual, "para": atual, "passos": 0}); continue
            bruto = self._ler_estado(nome); passos = 0; erro = None; partida = atual
            while atual < esperado:
                passo = self._passos.get((nome, atual))
                if passo is None: erro = "sem passo registrado de %d para %d" % (atual, atual + 1); break
                try: novo = passo(dict(bruto))
                except Exception as exc: erro = "passo de %d falhou: %s" % (atual, type(exc).__name__); break
                if not isinstance(novo, dict) or _tem_segredo(novo): erro = "passo de %d devolveu estado invalido ou com segredo" % atual; break
                novo["_versao"] = atual + 1
                bruto = novo; atual += 1; passos += 1
            if erro is None:
                tmp = self._dir / (nome + ".tmp")
                self._dir.mkdir(parents=True, exist_ok=True)
                tmp.write_text(json.dumps(bruto, ensure_ascii=False, indent=2), encoding="utf-8")
                try: tmp.chmod(0o600)
                except Exception: pass
                tmp.replace(self._dir / nome)
            self._historico.append({"arquivo": nome, "de": partida, "para": atual, "passos": passos, "ok": erro is None, "erro": erro, "quando": self._agora().isoformat(timespec="seconds")})
            resultados.append({"arquivo": nome, "ok": erro is None, "de": partida, "para": atual, "passos": passos, "erro": erro})
        self._salvar()
        return resultados
    def estado(self):
        return {"esperados": dict(self._esperados), "versoes": {n: self.versao_de(n) for n in sorted(self._esperados)}, "pendentes": self.pendentes(), "historico": list(self._historico[-10:]), "total_historico": len(self._historico)}
    def texto_simples(self):
        p = self.pendentes()
        if not self._esperados: return "Migracao de estado: nenhuma versao esperada definida."
        if not p: return "Migracao de estado: todos os arquivos conhecidos estao na versao esperada."
        partes = ["%s (%s -> %s)" % (x["arquivo"], x["de"], x["para"]) for x in p]
        return "Migracao de estado: %d pendente(s): %s." % (len(p), ", ".join(partes))
