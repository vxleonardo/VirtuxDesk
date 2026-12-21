#!/usr/bin/env python3
"""Virtux Desk — pastas do host no lado controlador (recriado).

Espelho do controlador pra PastasHost: monta listar/remover/
renomear com a mesma régua do host (caminho válido, remover só
com confirmar=True) e só muda o estado local com pasta_estado
confirmado pelo host. Resposta fora da forma, com segredo ou
campo desconhecido é recusada sem mudar nada.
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

_CAMPOS_RESPOSTA = ("tipo", "acao", "caminho", "itens", "removido", "novo_caminho", "renomeado")

class PastasRemotas:
    def __init__(self):
        self.pedidos = 0; self.confirmacoes = 0; self.recusas = 0
        self.ultima_listagem = None; self.ultima_acao = None
    def _montar(self, tipo, **campos):
        if not caminho_valido(campos.get("caminho")):
            self.recusas += 1; return None
        campos["caminho"] = normalizar(campos["caminho"])
        if "novo_caminho" in campos:
            if not caminho_valido(campos["novo_caminho"]):
                self.recusas += 1; return None
            campos["novo_caminho"] = normalizar(campos["novo_caminho"])
        self.pedidos += 1
        return {"tipo": tipo, **campos}
    def montar_listar(self, caminho):
        return self._montar("pasta_listar", caminho=caminho)
    def montar_remover(self, caminho, confirmar=False):
        if confirmar is not True:
            self.recusas += 1; return None
        return self._montar("pasta_remover", caminho=caminho, confirmar=True)
    def montar_renomear(self, caminho, novo_caminho):
        return self._montar("pasta_renomear", caminho=caminho, novo_caminho=novo_caminho)
    def tratar(self, msg):
        if not isinstance(msg, dict) or _tem_segredo(msg) or any(c not in _CAMPOS_RESPOSTA for c in msg) or msg.get("tipo") != "pasta_estado" or not caminho_valido(msg.get("caminho")):
            self.recusas += 1; return {"ok": False, "motivo": "forma_invalida"}
        acao = msg.get("acao"); caminho = normalizar(msg["caminho"])
        if acao == "listar":
            itens = msg.get("itens")
            if not isinstance(itens, list) or any(not isinstance(i, dict) or set(i) != {"nome", "tipo_item", "tamanho"} or i.get("tipo_item") not in ("arquivo", "pasta") or not isinstance(i.get("nome"), str) or not i["nome"].strip() or not isinstance(i.get("tamanho"), int) or isinstance(i.get("tamanho"), bool) or i["tamanho"] < 0 for i in itens):
                self.recusas += 1; return {"ok": False, "motivo": "forma_invalida"}
            self.ultima_listagem = {"caminho": caminho, "itens": [dict(i) for i in itens]}
            self.ultima_acao = "listar"; self.confirmacoes += 1
            return {"ok": True, "evento": "confirmado", "acao": acao, "caminho": caminho, "itens": len(itens)}
        if acao == "remover" and msg.get("removido") is True:
            self.ultima_acao = "remover"; self.confirmacoes += 1
            return {"ok": True, "evento": "confirmado", "acao": acao, "caminho": caminho}
        if acao == "renomear" and msg.get("renomeado") is True and caminho_valido(msg.get("novo_caminho")):
            self.ultima_acao = "renomear"; self.confirmacoes += 1
            return {"ok": True, "evento": "confirmado", "acao": acao, "caminho": caminho, "novo_caminho": normalizar(msg["novo_caminho"])}
        self.recusas += 1; return {"ok": False, "motivo": "forma_invalida"}
    def encerrar_sessao(self):
        self.ultima_acao = None
    def visao(self):
        return {"pedidos": self.pedidos, "confirmacoes": self.confirmacoes, "recusas": self.recusas, "ultima_acao": self.ultima_acao, "ultima_listagem": self.ultima_listagem}
