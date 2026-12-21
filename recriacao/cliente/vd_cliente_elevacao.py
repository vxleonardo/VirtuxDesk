#!/usr/bin/env python3
"""Virtux Desk — elevação de privilégio do host no lado controlador.

Código novo e original, em Python puro (biblioteca padrão), escrito
a partir das especificações branding/ESPEC-RECRIACAO-02-protocolo.md
(§5.2: elevação entre os comandos Misc da sessão) e
ESPEC-RECRIACAO-05-interface.md (§3.7 item 1: pedir elevação com a
permissão de teclado, quando o menu de elevação se aplica).

É o espelho do controlador pra ElevacaoHost do servidor
(recriacao/servidor/vd_servidor_elevacao.py):
- marcar_pedido() registra que o pedido saiu pelo fio, sem fingir
  que o host já elevou;
- tratar(msg) consome {"tipo": "elevacao_estado",
  "estado": "elevado", "aceito": true} e só então o estado passa a
  "elevado";
- estado desconhecido (nenhuma confirmação ainda) é None, não
  "sem_elevacao": a interface não mostra estado que o host não
  disse.

Regras de falha fechada: resposta fora da forma (tipo errado,
estado diferente de "elevado", aceito não booleano True) ou com
campo de cara de segredo é recusada e o estado não muda; fechar a
sessão volta o estado pra desconhecido, porque quem confirma é a
próxima sessão.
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


class ElevacaoRemota:
    """Estado local (confirmado pelo host) da elevação remota."""

    def __init__(self):
        self.estado = None  # None = host ainda não confirmou
        self.pedido_pendente = False
        self.confirmacoes = 0
        self.recusas = 0

    def marcar_pedido(self):
        """Chamada local: o pedido saiu pelo fio, sem confirmar."""
        self.pedido_pendente = True

    def tratar(self, msg):
        """Resposta vinda do host; devolve {"ok": bool, ...}."""
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        if msg.get("tipo") != "elevacao_estado" \
                or msg.get("estado") != "elevado" \
                or msg.get("aceito") is not True:
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        self.estado = "elevado"
        self.pedido_pendente = False
        self.confirmacoes += 1
        return {"ok": True, "evento": "confirmado",
                "estado": self.estado}

    def encerrar_sessao(self):
        """Sessão fechada: o estado confirmado deixa de valer."""
        self.estado = None
        self.pedido_pendente = False

    def visao(self):
        """Resumo seguro pra interface (sem segredos)."""
        return {"estado": self.estado,
                "pedido_pendente": self.pedido_pendente,
                "confirmacoes": self.confirmacoes,
                "recusas": self.recusas}
