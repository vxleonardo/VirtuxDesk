#!/usr/bin/env python3
"""Virtux Desk — troca de resolução do host no lado controlador.

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir das especificações branding/ESPEC-RECRIACAO-02-protocolo.md
(§5.2: resolução entre os comandos de exibição do Misc/SwitchDisplay)
e ESPEC-RECRIACAO-03-sessao-midia.md (§7/§8).

É o espelho do controlador pra ResolucaoHost do servidor
(recriacao/servidor/vd_servidor_resolucao.py):
- montar_pedido(monitor, largura, altura) valida o pedido local com a
  mesma régua do host (índice inteiro, faixas 320..7680 x 200..4320)
  e devolve a mensagem do fio, ou None quando a forma é inválida;
- tratar(msg) consome {"tipo": "resolucao_estado", ...} e só então a
  geometria local daquele monitor muda: estado não confirmado pelo
  host não aparece como resolução atual;
- fechar a sessão limpa o confirmado, porque quem confirma a
  geometria é a próxima sessão (o host restaura a original no fim).

Regras de falha fechada: resposta fora da forma (tipo errado, monitor
ou dimensão inválidos, aplicada diferente de True) ou com campo de
cara de segredo é recusada e o estado não muda. A visão só traz
geometria confirmada e contadores.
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


def _dimensao_valida(valor, minimo, maximo):
    return isinstance(valor, int) and not isinstance(valor, bool) \
        and minimo <= valor <= maximo


def _indice_valido(valor):
    return isinstance(valor, int) and not isinstance(valor, bool) \
        and valor >= 0


class ResolucaoRemota:
    """Geometria confirmada pelo host, por monitor, no controlador."""

    def __init__(self):
        self._atuais = {}  # indice -> {"largura","altura"} confirmados
        self.pedidos = 0
        self.confirmacoes = 0
        self.recusas = 0

    def montar_pedido(self, monitor, largura, altura):
        """Valida e monta o pedido do fio; None se a forma é inválida."""
        if not _indice_valido(monitor) \
                or not _dimensao_valida(largura, LARGURA_MIN, LARGURA_MAX) \
                or not _dimensao_valida(altura, ALTURA_MIN, ALTURA_MAX):
            self.recusas += 1
            return None
        self.pedidos += 1
        return {"tipo": "resolucao", "monitor": monitor,
                "largura": largura, "altura": altura}

    def tratar(self, msg):
        """Confirmação vinda do host; devolve {"ok": bool, ...}."""
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        if msg.get("tipo") != "resolucao_estado" \
                or msg.get("aplicada") is not True \
                or not _indice_valido(msg.get("monitor")) \
                or not _dimensao_valida(msg.get("largura"),
                                        LARGURA_MIN, LARGURA_MAX) \
                or not _dimensao_valida(msg.get("altura"),
                                        ALTURA_MIN, ALTURA_MAX):
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        indice = msg["monitor"]
        self._atuais[indice] = {"largura": msg["largura"],
                                "altura": msg["altura"]}
        self.confirmacoes += 1
        return {"ok": True, "evento": "confirmada", "monitor": indice,
                "largura": msg["largura"], "altura": msg["altura"]}

    def atual(self, monitor):
        """Geometria confirmada de um monitor, ou None."""
        geometria = self._atuais.get(monitor)
        return dict(geometria) if geometria else None

    def encerrar_sessao(self):
        """Sessão fechada: a geometria confirmada deixa de valer."""
        self._atuais.clear()

    def visao(self):
        """Resumo seguro pra interface (sem segredos)."""
        return {"monitores": {str(i): dict(self._atuais[i])
                               for i in sorted(self._atuais)},
                "pedidos": self.pedidos,
                "confirmacoes": self.confirmacoes,
                "recusas": self.recusas}
