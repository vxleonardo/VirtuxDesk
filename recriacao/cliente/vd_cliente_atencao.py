#!/usr/bin/env python3
"""Virtux Desk — atenção segura (Ctrl+Alt+Del) no controlador.

Código novo e original, em Python puro (biblioteca padrão), escrito
a partir das especificações branding/ESPEC-RECRIACAO-02-protocolo.md
(§5.2: comandos Misc da sessão) e
ESPEC-RECRIACAO-05-interface.md (§3.9 item 10: enviar Ctrl+Alt+Del
só com par Linux ou SAS habilitado e fora do modo só
visualização).

É o espelho do controlador pra AtencaoSeguraHost do servidor
(recriacao/servidor/vd_servidor_atencao.py):
- montar_pedido() monta {"tipo": "ctrl_alt_del"}, sem campo extra;
- marcar_pedido() registra que o pedido saiu, sem fingir entrega;
- tratar(msg) consome {"tipo": "ctrl_alt_del", "enviada": true} e
  só então a entrega passa a valer pro estado local.

Regras de falha fechada: resposta fora da forma (tipo errado,
enviada não booleano) ou com campo de cara de segredo é recusada
e o estado não muda; fechar a sessão limpa o pendente, mantendo
o total de entregas confirmadas pra interface mostrar.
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


class AtencaoSeguraRemota:
    """Estado local (confirmado pelo host) da atenção segura."""

    def __init__(self):
        self.ultima_enviada = None  # None = host ainda não confirmou
        self.pedido_pendente = False
        self.confirmadas = 0
        self.recusas = 0

    def montar_pedido(self):
        """Monta o pedido de atenção segura, sem campo extra."""
        return {"tipo": "ctrl_alt_del"}

    def marcar_pedido(self):
        """Chamada local: o pedido saiu pelo fio, sem confirmar."""
        self.pedido_pendente = True

    def tratar(self, msg):
        """Resposta vinda do host; devolve {"ok": bool, ...}."""
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        if msg.get("tipo") != "ctrl_alt_del" \
                or not isinstance(msg.get("enviada"), bool):
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        self.ultima_enviada = msg["enviada"]
        self.pedido_pendente = False
        if msg["enviada"]:
            self.confirmadas += 1
        return {"ok": True, "evento": "confirmado",
                "enviada": self.ultima_enviada}

    def encerrar_sessao(self):
        """Sessão fechada: pendente limpa, total confirmado fica."""
        self.ultima_enviada = None
        self.pedido_pendente = False

    def visao(self):
        """Resumo seguro pra interface (sem segredos)."""
        return {"ultima_enviada": self.ultima_enviada,
                "pedido_pendente": self.pedido_pendente,
                "confirmadas": self.confirmadas,
                "recusas": self.recusas}
