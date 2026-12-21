#!/usr/bin/env python3
"""Virtux Desk — seguir cursor e janela remota, no controlador.

Código novo e original, em Python puro (biblioteca padrão), escrito
a partir das especificações branding/ESPEC-RECRIACAO-02-protocolo.md
(§5.2: comandos Misc da sessão) e ESPEC-RECRIACAO-05-interface.md
(§3.10: "seguir o cursor remoto" e "seguir a janela remota ativa"
no menu de exibição, com a seleção atual vindo sempre do estado
real da sessão).

É o espelho do controlador pra SeguirHost do servidor
(recriacao/servidor/vd_servidor_seguir.py):
- montar_definicao(cursor=None, janela=None) monta
  {"tipo": "seguir_definir", ...} só com os campos pedidos, cada
  um booleano de verdade (outro valor levanta ValueError);
- marcar_definicao() registra que o pedido saiu, sem fingir que
  a opção já vale;
- tratar(msg) consome a confirmação {"tipo": "seguir_estado",
  "cursor": ..., "janela": ...} e só então o estado local muda —
  é esse estado confirmado que a interface marca no menu.

Regras de falha fechada: confirmação fora da forma (tipo errado,
campo faltando, valor não booleano, campo extra) ou com campo de
cara de segredo é recusada e o estado não muda; fechar a sessão
limpa o pendente e volta as opções pro desligado (opção de
exibição morre com a sessão), mantendo os totais pra interface.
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


class SeguirRemoto:
    """Estado local (confirmado pelo host) das opções de seguir."""

    def __init__(self):
        self.cursor = None  # None = host ainda não confirmou
        self.janela = None
        self.pedido_pendente = False
        self.confirmadas = 0
        self.recusas = 0

    def montar_definicao(self, cursor=None, janela=None):
        """Monta a definição; pelo menos um campo, e cada campo
        booleano de verdade — outro valor levanta ValueError."""
        msg = {"tipo": "seguir_definir"}
        for campo, valor in (("cursor", cursor), ("janela", janela)):
            if valor is None:
                continue
            if not isinstance(valor, bool):
                raise ValueError(campo + "_invalido")
            msg[campo] = valor
        if len(msg) == 1:
            raise ValueError("sem_campo")
        return msg

    def marcar_definicao(self):
        """Chamada local: o pedido saiu pelo fio, sem confirmar."""
        self.pedido_pendente = True

    def tratar(self, msg):
        """Confirmação vinda do host; devolve {"ok": bool, ...}."""
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        if msg.get("tipo") != "seguir_estado" \
                or not isinstance(msg.get("cursor"), bool) \
                or not isinstance(msg.get("janela"), bool) \
                or any(c not in ("tipo", "cursor", "janela")
                       for c in msg):
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        self.cursor = msg["cursor"]
        self.janela = msg["janela"]
        self.pedido_pendente = False
        self.confirmadas += 1
        return {"ok": True, "evento": "confirmado",
                "cursor": self.cursor, "janela": self.janela}

    def encerrar_sessao(self):
        """Sessão fechada: pendente limpa e as opções voltam pro
        não confirmado; os totais ficam."""
        self.cursor = None
        self.janela = None
        self.pedido_pendente = False

    def visao(self):
        """Resumo seguro pra interface (sem segredos)."""
        return {"cursor": self.cursor,
                "janela": self.janela,
                "pedido_pendente": self.pedido_pendente,
                "confirmadas": self.confirmadas,
                "recusas": self.recusas}
