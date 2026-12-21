#!/usr/bin/env python3
"""Virtux Desk — bloqueio da entrada do host no lado controlador.

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir das especificações branding/ESPEC-RECRIACAO-02-protocolo.md
(§5.2: bloqueio de entrada entre os comandos Misc da sessão) e
ESPEC-RECRIACAO-05-interface.md (§3.7 item 13: o rótulo do menu
mostra o estado real — por isso este módulo só muda o estado com a
confirmação do host, nunca com o pedido que saiu).

É o espelho do controlador pro BloqueioEntradaHost do servidor
(recriacao/servidor/vd_servidor_bloqueio.py):
- marcar_pedido(bloquear) registra o que foi pedido, sem fingir que
  já valeu;
- tratar(msg) consome {"tipo": "bloqueio_entrada",
  "bloqueado": bool} e só então o estado passa a ser o real;
- estado desconhecido (nenhuma confirmação ainda) é None, não False:
  a interface não mostra "desbloqueado" sem o host ter dito.

Regras de falha fechada: resposta fora da forma (tipo errado,
bloqueado não booleano) ou com campo de cara de segredo é recusada
e o estado não muda; fechar a sessão volta o estado pra
desconhecido, porque quem confirma é a próxima sessão.
"""

_CAMPOS_SEGREDO = ("senha", "chave", "token", "segredo", "password",
                   "secret")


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


class BloqueioRemoto:
    """Estado local (confirmado pelo host) do bloqueio de entrada."""

    def __init__(self):
        self.bloqueado = None  # None = host ainda não confirmou
        self.pedido_pendente = None
        self.confirmacoes = 0
        self.recusas = 0

    def marcar_pedido(self, bloquear):
        """Chamada local: o pedido saiu pelo fio, sem confirmar."""
        if isinstance(bloquear, bool):
            self.pedido_pendente = bloquear

    def tratar(self, msg):
        """Resposta vinda do host; devolve {"ok": bool, ...}."""
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        if msg.get("tipo") != "bloqueio_entrada" \
                or not isinstance(msg.get("bloqueado"), bool):
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        self.bloqueado = msg["bloqueado"]
        self.pedido_pendente = None
        self.confirmacoes += 1
        return {"ok": True, "evento": "confirmado",
                "bloqueado": self.bloqueado}

    def encerrar_sessao(self):
        """Sessão fechada: o estado confirmado deixa de valer."""
        self.bloqueado = None
        self.pedido_pendente = None

    def visao(self):
        """Resumo seguro pra interface (sem segredos)."""
        return {"bloqueado": self.bloqueado,
                "pedido_pendente": self.pedido_pendente,
                "confirmacoes": self.confirmacoes,
                "recusas": self.recusas}
