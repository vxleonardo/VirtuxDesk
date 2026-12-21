#!/usr/bin/env python3
"""Virtux Desk — pastas do host: listar, remover e renomear (recriado).

Código novo e original, em Python puro, escrito a partir da
ESPEC-RECRIACAO-02-protocolo.md §5.2: FileAction/FileResponse
incluem leitura de diretórios, remoção e renomeação, além do envio
em blocos. Até esta rodada, a sessão só movia blocos: nenhum tipo
listava uma pasta do host, removia ou renomeava um item — o pedido
cairia em tipo_desconhecido nos dois núcleos.

Contrato do fio:
- {"tipo": "pasta_listar", "caminho": "docs"} -> {"tipo":
  "pasta_estado", "acao": "listar", "caminho": "docs", "itens":
  [{"nome": "a.txt", "tipo_item": "arquivo", "tamanho": 12}]}
- {"tipo": "pasta_remover", "caminho": "docs/a.txt",
  "confirmar": true} -> pasta_estado acao remover, removido true.
  Remover é destrutivo: sem a confirmação literal True, recusa.
- {"tipo": "pasta_renomear", "caminho": "docs/a.txt",
  "novo_caminho": "docs/b.txt"} -> pasta_estado acao renomear.

Backend injetável declara `suportado` e listar/remover/renomear.
O simulado guarda uma árvore em memória (dry-run honesto: nada no
disco real; prova de máquina real pendente).
Falha fechada: segredo ou campo desconhecido recusa; caminho vazio,
longo, absoluto ou com ".." recusa; backend que levanta/devolve
falso/não suporta recusa sem mudar o estado. A visão do host só
traz suporte e contadores, sem nome de arquivo.
"""

_CAMPOS_SEGREDO = ("senha", "chave", "token", "segredo", "password", "secret")
CAMINHO_MAX = 300

def _tem_segredo(valor):
    if isinstance(valor, dict):
        for chave, item in valor.items():
            if any(s in str(chave).lower() for s in _CAMPOS_SEGREDO):
                return True
            if _tem_segredo(item):
                return True
    elif isinstance(valor, (list, tuple)):
        return any(_tem_segredo(i) for i in valor)
    return False

def caminho_valido(valor):
    if not isinstance(valor, str):
        return False
    v = valor.strip()
    if not v or len(v) > CAMINHO_MAX or v.startswith(("/", "\\")):
        return False
    partes = [p for p in v.replace("\\", "/").split("/") if p not in ("", ".")]
    return bool(partes) and ".." not in partes

def normalizar(valor):
    return "/".join(p for p in valor.strip().replace("\\", "/").split("/") if p not in ("", "."))

class BackendPastasSimulado:
    """Árvore em memória: {caminho_pasta: {nome: (tipo_item, tamanho)}}."""
    suportado = True
    def __init__(self, arvore=None):
        self.arvore = {k: dict(v) for k, v in (arvore or {"docs": {"a.txt": ("arquivo", 12), "fotos": ("pasta", 0)}}).items()}
    def listar(self, caminho):
        if caminho not in self.arvore:
            return None
        return [{"nome": n, "tipo_item": t, "tamanho": tam} for n, (t, tam) in sorted(self.arvore[caminho].items())]
    def remover(self, caminho):
        pasta, _, nome = caminho.rpartition("/")
        if pasta in self.arvore and nome in self.arvore[pasta]:
            del self.arvore[pasta][nome]
            return True
        return False
    def renomear(self, caminho, novo):
        pasta, _, nome = caminho.rpartition("/")
        npasta, _, nnome = novo.rpartition("/")
        if pasta == npasta and pasta in self.arvore and nome in self.arvore[pasta] and nnome not in self.arvore[pasta]:
            self.arvore[pasta][nnome] = self.arvore[pasta].pop(nome)
            return True
        return False

class PastasHost:
    def __init__(self, backend=None):
        self.backend = backend or BackendPastasSimulado()
        self.pedidos = 0; self.aceitos = 0; self.recusas = 0
    @property
    def suportado(self):
        return bool(getattr(self.backend, "suportado", True))
    def _recusar(self):
        self.recusas += 1; return None
    def receber(self, msg):
        if not isinstance(msg, dict) or _tem_segredo(msg) or not self.suportado:
            return self._recusar()
        tipo = msg.get("tipo")
        permitidos = {"pasta_listar": ("tipo", "caminho"), "pasta_remover": ("tipo", "caminho", "confirmar"), "pasta_renomear": ("tipo", "caminho", "novo_caminho")}
        if tipo not in permitidos or any(c not in permitidos[tipo] for c in msg):
            return self._recusar()
        if not caminho_valido(msg.get("caminho")):
            return self._recusar()
        caminho = normalizar(msg["caminho"])
        self.pedidos += 1
        try:
            if tipo == "pasta_listar":
                itens = self.backend.listar(caminho)
                if not isinstance(itens, list):
                    return self._recusar()
                limpos = []
                for i in itens:
                    if not isinstance(i, dict) or i.get("tipo_item") not in ("arquivo", "pasta") or not isinstance(i.get("nome"), str) or not i["nome"].strip() or not isinstance(i.get("tamanho"), int) or isinstance(i.get("tamanho"), bool) or i["tamanho"] < 0:
                        return self._recusar()
                    limpos.append({"nome": i["nome"].strip(), "tipo_item": i["tipo_item"], "tamanho": i["tamanho"]})
                self.aceitos += 1
                return [{"tipo": "pasta_estado", "acao": "listar", "caminho": caminho, "itens": limpos}]
            if tipo == "pasta_remover":
                if msg.get("confirmar") is not True:
                    return self._recusar()
                if not self.backend.remover(caminho):
                    return self._recusar()
                self.aceitos += 1
                return [{"tipo": "pasta_estado", "acao": "remover", "caminho": caminho, "removido": True}]
            if not caminho_valido(msg.get("novo_caminho")):
                return self._recusar()
            novo = normalizar(msg["novo_caminho"])
            if not self.backend.renomear(caminho, novo):
                return self._recusar()
            self.aceitos += 1
            return [{"tipo": "pasta_estado", "acao": "renomear", "caminho": caminho, "novo_caminho": novo, "renomeado": True}]
        except Exception:
            return self._recusar()
    def ajustar_permissao(self, tem):
        return []
    def encerrar_sessao(self):
        return []
    def visao(self):
        return {"suportado": self.suportado, "pedidos": self.pedidos, "aceitos": self.aceitos, "recusas": self.recusas}
