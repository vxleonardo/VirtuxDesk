#!/usr/bin/env python3
"""Virtux Desk — bloquear o computador remoto, no controlador.

Código novo e original, em Python puro (biblioteca padrão), escrito
a partir das especificações branding/ESPEC-RECRIACAO-02-protocolo.md
(§5.2: comandos Misc da sessão) e
ESPEC-RECRIACAO-05-interface.md (§3.9 item 12: "Bloquear
computador"; §3.10: opção de bloquear ao fim da sessão).

É o espelho do controlador pra BloqueioTelaHost do servidor
(recriacao/servidor/vd_servidor_bloqueio_tela.py):
- montar_pedido() monta {"tipo": "bloquear_tela"}, sem campo extra;
- marcar_pedido() registra que o pedido saiu, sem fingir bloqueio;
- tratar(msg) consome {"tipo": "bloquear_tela", "bloqueada": true}
  e só então o bloqueio passa a valer pro estado local — inclusive
  quando a confirmação chega porque o host bloqueou ao encerrar a
  sessão pela opção do menu de exibição;
- montar_definicao(ativo) monta {"tipo": "bloqueio_fim_definir",
  "ativo": ...} pra essa opção do menu de exibição (ESPEC-05
  §3.10) e tratar_definicao(msg) consome a confirmação
  {"tipo": "bloqueio_fim_estado", "ativo": ...}: o estado local
  da opção só muda com a confirmação do host.

Regras de falha fechada: resposta fora da forma (tipo errado,
bloqueada não booleano) ou com campo de cara de segredo é recusada
e o estado não muda; fechar a sessão limpa o pendente, mantendo o
total de bloqueios confirmados pra interface mostrar.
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


class BloqueioTelaRemota:
    """Estado local (confirmado pelo host) do bloqueio de tela."""

    def __init__(self):
        self.ultima_bloqueada = None  # None = host não confirmou
        self.pedido_pendente = False
        self.confirmados = 0
        self.recusas = 0
        self.bloqueio_fim_ativo = None  # None = host não confirmou
        self.pedido_fim_pendente = False
        self.definicoes_confirmadas = 0

    def montar_pedido(self):
        """Monta o pedido de bloqueio do computador, sem extras."""
        return {"tipo": "bloquear_tela"}

    def marcar_pedido(self):
        """Chamada local: o pedido saiu pelo fio, sem confirmar."""
        self.pedido_pendente = True

    def tratar(self, msg):
        """Resposta vinda do host; devolve {"ok": bool, ...}."""
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        if msg.get("tipo") != "bloquear_tela" \
                or not isinstance(msg.get("bloqueada"), bool):
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        self.ultima_bloqueada = msg["bloqueada"]
        self.pedido_pendente = False
        if msg["bloqueada"]:
            self.confirmados += 1
        return {"ok": True, "evento": "confirmado",
                "bloqueada": self.ultima_bloqueada}

    def montar_definicao(self, ativo):
        """Monta a definição do bloquear-ao-fim; ativo que não é
        booleano de verdade levanta ValueError."""
        if not isinstance(ativo, bool):
            raise ValueError("ativo_invalido")
        return {"tipo": "bloqueio_fim_definir", "ativo": ativo}

    def marcar_definicao(self):
        """Chamada local: a definição saiu pelo fio, sem confirmar."""
        self.pedido_fim_pendente = True

    def tratar_definicao(self, msg):
        """Confirmação da definição vinda do host."""
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        if msg.get("tipo") != "bloqueio_fim_estado" \
                or not isinstance(msg.get("ativo"), bool) \
                or any(c not in ("tipo", "ativo") for c in msg):
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        self.bloqueio_fim_ativo = msg["ativo"]
        self.pedido_fim_pendente = False
        self.definicoes_confirmadas += 1
        return {"ok": True, "evento": "confirmado",
                "ativo": self.bloqueio_fim_ativo}

    def encerrar_sessao(self):
        """Sessão fechada: pendentes limpam, totais ficam."""
        self.ultima_bloqueada = None
        self.pedido_pendente = False
        self.bloqueio_fim_ativo = None
        self.pedido_fim_pendente = False

    def visao(self):
        """Resumo seguro pra interface (sem segredos)."""
        return {"ultima_bloqueada": self.ultima_bloqueada,
                "pedido_pendente": self.pedido_pendente,
                "confirmados": self.confirmados,
                "bloqueio_fim_ativo": self.bloqueio_fim_ativo,
                "pedido_fim_pendente": self.pedido_fim_pendente,
                "definicoes_confirmadas": self.definicoes_confirmadas,
                "recusas": self.recusas}
