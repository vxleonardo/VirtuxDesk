#!/usr/bin/env python3
"""Virtux Desk — área de transferência da sessão, no controlador.

Código novo e original, em Python puro (biblioteca padrão), escrito
a partir das especificações branding/ESPEC-RECRIACAO-02-protocolo.md
(§5.2: comandos Misc da sessão), ESPEC-RECRIACAO-03-sessao-midia.md
(§5: sincronizar clipboard pode ser desligado) e
ESPEC-RECRIACAO-05-interface.md (§3.10: "Permitir copiar e colar
arquivos" e "Desabilitar área de transferência" no menu de
exibição, com a seleção vindo sempre do estado real da sessão).

É o espelho do controlador pra AreaTransferenciaHost do servidor
(recriacao/servidor/vd_servidor_area_transferencia.py):
- montar_definicao(ativa=None, arquivos=None) monta
  {"tipo": "clipboard_definir", ...} com pelo menos um campo,
  só booleano de verdade (outro valor levanta ValueError);
- marcar_definicao() registra que o pedido saiu, sem fingir que
  a definição já vale;
- tratar(msg) consome a confirmação {"tipo": "clipboard_estado",
  "ativa": ..., "arquivos": ...} e só então o estado local muda —
  é esse estado confirmado que a interface marca.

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


class AreaTransferenciaRemota:
    """Estado local (confirmado pelo host) da área da sessão."""

    def __init__(self):
        self.ativa = None  # None = host ainda não confirmou
        self.arquivos = None
        self.pedido_pendente = False
        self.confirmadas = 0
        self.recusas = 0

    def montar_definicao(self, ativa=None, arquivos=None):
        if ativa is None and arquivos is None:
            raise ValueError("definicao_vazia")
        msg = {"tipo": "clipboard_definir"}
        if ativa is not None:
            if not isinstance(ativa, bool):
                raise ValueError("ativa_invalida")
            msg["ativa"] = ativa
        if arquivos is not None:
            if not isinstance(arquivos, bool):
                raise ValueError("arquivos_invalido")
            msg["arquivos"] = arquivos
        return msg

    def marcar_definicao(self):
        self.pedido_pendente = True

    def tratar(self, msg):
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        if msg.get("tipo") != "clipboard_estado" \
                or not isinstance(msg.get("ativa"), bool) \
                or not isinstance(msg.get("arquivos"), bool) \
                or any(c not in ("tipo", "ativa", "arquivos")
                       for c in msg):
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        self.ativa = msg["ativa"]
        self.arquivos = msg["arquivos"]
        self.pedido_pendente = False
        self.confirmadas += 1
        return {"ok": True, "evento": "confirmado",
                "ativa": self.ativa, "arquivos": self.arquivos}

    def encerrar_sessao(self):
        self.ativa = None
        self.arquivos = None
        self.pedido_pendente = False

    def visao(self):
        return {"ativa": self.ativa, "arquivos": self.arquivos,
                "pedido_pendente": self.pedido_pendente,
                "confirmadas": self.confirmadas,
                "recusas": self.recusas}
