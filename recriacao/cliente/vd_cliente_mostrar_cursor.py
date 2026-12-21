#!/usr/bin/env python3
"""Virtux Desk — mostrar cursor remoto, no controlador.

Código novo e original, em Python puro (biblioteca padrão), escrito
a partir das especificações branding/ESPEC-RECRIACAO-02-protocolo.md
(§5.2: comandos Misc da sessão) e ESPEC-RECRIACAO-05-interface.md
(§3.10: "Mostrar cursor remoto" no menu de exibição, com a seleção
atual vindo sempre do estado real da sessão).

É o espelho do controlador pra MostrarCursorHost do servidor
(recriacao/servidor/vd_servidor_mostrar_cursor.py):
- montar_definicao(visivel) monta {"tipo":
  "cursor_mostrar_definir", "visivel": ...} com visivel booleano
  de verdade (outro valor levanta ValueError);
- marcar_definicao() registra que o pedido saiu, sem fingir que
  a definição já vale;
- tratar(msg) consome a confirmação {"tipo":
  "cursor_mostrar_estado", "visivel": ...} e só então o estado
  local muda — é esse estado confirmado que a interface marca.

Regras de falha fechada: confirmação fora da forma ou com campo
de cara de segredo é recusada e o estado não muda; fechar a
sessão limpa o pendente e volta pro não confirmado, mantendo os
totais pra interface.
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


class MostrarCursorRemoto:
    """Estado local (confirmado pelo host) do cursor da sessão."""

    def __init__(self):
        self.visivel = None  # None = host ainda não confirmou
        self.pedido_pendente = False
        self.confirmadas = 0
        self.recusas = 0

    def montar_definicao(self, visivel):
        if not isinstance(visivel, bool):
            raise ValueError("visivel_invalido")
        return {"tipo": "cursor_mostrar_definir", "visivel": visivel}

    def marcar_definicao(self):
        self.pedido_pendente = True

    def tratar(self, msg):
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        if msg.get("tipo") != "cursor_mostrar_estado" \
                or not isinstance(msg.get("visivel"), bool) \
                or any(c not in ("tipo", "visivel") for c in msg):
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        self.visivel = msg["visivel"]
        self.pedido_pendente = False
        self.confirmadas += 1
        return {"ok": True, "evento": "confirmado",
                "visivel": self.visivel}

    def encerrar_sessao(self):
        self.visivel = None
        self.pedido_pendente = False

    def visao(self):
        return {"visivel": self.visivel,
                "pedido_pendente": self.pedido_pendente,
                "confirmadas": self.confirmadas,
                "recusas": self.recusas}
