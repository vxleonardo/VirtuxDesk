#!/usr/bin/env python3
"""Virtux Desk — modo privacidade do host no lado controlador.

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir das especificações branding/ESPEC-RECRIACAO-02-protocolo.md
(§5.2: modo de privacidade entre os comandos Misc da sessão) e
ESPEC-RECRIACAO-05-interface.md (§3.5/§3.7: a privacidade mora no
menu de exibição e só aparece quando o outro lado suporta — por isso
este módulo guarda também o `suportada` confirmado pelo host).

É o espelho do controlador pra PrivacidadeHost do servidor
(recriacao/servidor/vd_servidor_privacidade.py):
- marcar_pedido(ativar) registra o que foi pedido, sem fingir que
  já valeu;
- tratar(msg) consome {"tipo": "privacidade_estado", "ativa": bool,
  "suportada": bool} e só então o estado passa a ser o real;
- estado desconhecido (nenhuma confirmação ainda) é None, não False:
  a interface não mostra "desligada" sem o host ter dito, nem oferece
  o modo sem saber se ele é suportado.

Regras de falha fechada: resposta fora da forma (tipo errado, ativa
ou suportada não booleanos) ou com campo de cara de segredo é
recusada e o estado não muda; fechar a sessão volta o estado pra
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


class PrivacidadeRemota:
    """Estado local (confirmado pelo host) do modo privacidade."""

    def __init__(self):
        self.ativa = None  # None = host ainda não confirmou
        self.suportada = None
        self.pedido_pendente = None
        self.confirmacoes = 0
        self.recusas = 0

    def marcar_pedido(self, ativar):
        """Chamada local: o pedido saiu pelo fio, sem confirmar."""
        if isinstance(ativar, bool):
            self.pedido_pendente = ativar

    def tratar(self, msg):
        """Resposta vinda do host; devolve {"ok": bool, ...}."""
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        if msg.get("tipo") != "privacidade_estado" \
                or not isinstance(msg.get("ativa"), bool) \
                or not isinstance(msg.get("suportada"), bool):
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        self.ativa = msg["ativa"]
        self.suportada = msg["suportada"]
        self.pedido_pendente = None
        self.confirmacoes += 1
        return {"ok": True, "evento": "confirmado",
                "ativa": self.ativa, "suportada": self.suportada}

    def encerrar_sessao(self):
        """Sessão fechada: o estado confirmado deixa de valer."""
        self.ativa = None
        self.suportada = None
        self.pedido_pendente = None

    def visao(self):
        """Resumo seguro pra interface (sem segredos)."""
        return {"ativa": self.ativa, "suportada": self.suportada,
                "pedido_pendente": self.pedido_pendente,
                "confirmacoes": self.confirmacoes,
                "recusas": self.recusas}
