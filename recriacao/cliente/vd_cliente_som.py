#!/usr/bin/env python3
"""Virtux Desk — desativar som da sessão, no controlador.

Código novo e original, em Python puro (biblioteca padrão), escrito
a partir das especificações branding/ESPEC-RECRIACAO-02-protocolo.md
(§5.2: comandos Misc da sessão) e ESPEC-RECRIACAO-05-interface.md
(§3.10: "Desativar som" no menu de exibição, com a seleção atual
vindo sempre do estado real da sessão).

É o espelho do controlador pra SomHost do servidor
(recriacao/servidor/vd_servidor_som.py):
- montar_definicao(ativo) monta {"tipo": "som_definir",
  "ativo": ...} com ativo booleano de verdade (outro valor
  levanta ValueError);
- marcar_definicao() registra que o pedido saiu, sem fingir que
  a definição já vale;
- tratar(msg) consome a confirmação {"tipo": "som_estado",
  "ativo": ...} e só então o estado local muda — é esse estado
  confirmado que a interface marca no menu.

Regras de falha fechada: confirmação fora da forma (tipo errado,
campo faltando, valor não booleano, campo extra) ou com campo de
cara de segredo é recusada e o estado não muda; fechar a sessão
limpa o pendente e volta o som pro não confirmado (desativar som
morre com a sessão), mantendo os totais pra interface.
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


class SomRemoto:
    """Estado local (confirmado pelo host) do som da sessão."""

    def __init__(self):
        self.ativo = None  # None = host ainda não confirmou
        self.pedido_pendente = False
        self.confirmadas = 0
        self.recusas = 0

    def montar_definicao(self, ativo):
        """Monta a definição; ativo booleano de verdade — outro
        valor levanta ValueError."""
        if not isinstance(ativo, bool):
            raise ValueError("ativo_invalido")
        return {"tipo": "som_definir", "ativo": ativo}

    def marcar_definicao(self):
        """Chamada local: o pedido saiu pelo fio, sem confirmar."""
        self.pedido_pendente = True

    def tratar(self, msg):
        """Confirmação vinda do host; devolve {"ok": bool, ...}."""
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        if msg.get("tipo") != "som_estado" \
                or not isinstance(msg.get("ativo"), bool) \
                or any(c not in ("tipo", "ativo") for c in msg):
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        self.ativo = msg["ativo"]
        self.pedido_pendente = False
        self.confirmadas += 1
        return {"ok": True, "evento": "confirmado",
                "ativo": self.ativo}

    def encerrar_sessao(self):
        """Sessão fechada: pendente limpa e o som volta pro não
        confirmado; os totais ficam."""
        self.ativo = None
        self.pedido_pendente = False

    def visao(self):
        """Resumo seguro pra interface (sem segredos)."""
        return {"ativo": self.ativo,
                "pedido_pendente": self.pedido_pendente,
                "confirmadas": self.confirmadas,
                "recusas": self.recusas}
