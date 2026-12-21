#!/usr/bin/env python3
"""Virtux Desk — recaptura de monitores do host no lado controlador.

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir das especificações branding/ESPEC-RECRIACAO-02-protocolo.md
(§5.2: `CaptureDisplays` na família de exibição e sessão) e
ESPEC-RECRIACAO-03-sessao-midia.md (§8: o host anuncia a lista de
monitores e mudanças de conjunto geram exibição alterada).

É o espelho do controlador pra MonitoresHost do servidor
(recriacao/servidor/vd_servidor_monitores.py):
- montar_pedido() devolve a mensagem do fio
  {"tipo": "capturar_monitores"};
- tratar(msg) consome {"tipo": "monitores_estado", ...} com a mesma
  régua de validação do host e só então a lista local muda: estado
  não confirmado pelo host não aparece como lista atual;
- fechar a sessão limpa o confirmado, porque quem confirma a lista
  é a próxima sessão (a abertura anuncia de novo).

Regras de falha fechada: resposta fora da forma (tipo errado, lista
vazia, índice repetido, geometria fora das faixas) ou com campo de
cara de segredo é recusada e o estado não muda. A visão só traz a
lista confirmada e contadores.
"""

_CAMPOS_SEGREDO = ("senha", "chave", "token", "segredo", "password",
                   "secret")

LARGURA_MIN, LARGURA_MAX = 320, 7680
ALTURA_MIN, ALTURA_MAX = 200, 4320


def _tem_segredo(valor):
    if isinstance(valor, dict):
        for chave, item in valor.items():
            nome = str(chave).lower()
            if any(s in nome for s in _CAMPOS_SEGREDO):
                return True
            if _tem_segredo(item):
                return True
    elif isinstance(valor, (list, tuple)):
        return any(_tem_segredo(item) for item in valor)
    return False


def _inteiro(valor):
    return isinstance(valor, int) and not isinstance(valor, bool)


def normalizar_monitores(lista):
    """Mesma régua do host; devolve a lista normalizada ou None."""
    if not isinstance(lista, (list, tuple)) or not lista:
        return None
    vistos = set()
    saida = []
    for item in lista:
        if not isinstance(item, dict) or _tem_segredo(item):
            return None
        indice = item.get("indice")
        if not _inteiro(indice) or indice < 0 or indice in vistos:
            return None
        largura, altura = item.get("largura"), item.get("altura")
        if not _inteiro(largura) \
                or not LARGURA_MIN <= largura <= LARGURA_MAX \
                or not _inteiro(altura) \
                or not ALTURA_MIN <= altura <= ALTURA_MAX:
            return None
        x, y = item.get("x", 0), item.get("y", 0)
        if not _inteiro(x) or not _inteiro(y):
            return None
        escala = item.get("escala", 1.0)
        if isinstance(escala, bool) \
                or not isinstance(escala, (int, float)) or escala <= 0:
            return None
        vistos.add(indice)
        saida.append({"indice": indice, "x": x, "y": y,
                      "largura": largura, "altura": altura,
                      "escala": float(escala)})
    saida.sort(key=lambda m: m["indice"])
    return saida


class MonitoresRemotos:
    """Lista de monitores confirmada pelo host, no controlador."""

    def __init__(self):
        self._atuais = []
        self.pedidos = 0
        self.confirmacoes = 0
        self.recusas = 0

    def montar_pedido(self):
        """Monta o pedido do fio."""
        self.pedidos += 1
        return {"tipo": "capturar_monitores"}

    def tratar(self, msg):
        """Confirmação vinda do host; devolve {"ok": bool, ...}."""
        if not isinstance(msg, dict) or _tem_segredo(msg) \
                or msg.get("tipo") != "monitores_estado":
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        novos = normalizar_monitores(msg.get("monitores"))
        if novos is None:
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        self._atuais = novos
        self.confirmacoes += 1
        return {"ok": True, "evento": "confirmados",
                "monitores": [dict(m) for m in novos]}

    def atuais(self):
        """Lista confirmada (cópia), ou [] se nada foi confirmado."""
        return [dict(m) for m in self._atuais]

    def encerrar_sessao(self):
        """Sessão fechada: a lista confirmada deixa de valer."""
        self._atuais = []

    def visao(self):
        """Resumo seguro pra interface (sem segredos)."""
        return {"monitores": [dict(m) for m in self._atuais],
                "pedidos": self.pedidos,
                "confirmacoes": self.confirmacoes,
                "recusas": self.recusas}
