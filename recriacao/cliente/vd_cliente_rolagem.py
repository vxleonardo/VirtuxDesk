#!/usr/bin/env python3
"""Virtux Desk — estilo de rolagem da sessão, no controlador.

Código novo e original, em Python puro (biblioteca padrão), escrito
a partir das especificações branding/ESPEC-RECRIACAO-05-interface.md
(§3.5 e §3.10: estilo de rolagem automática, barra ou bordas, com a
espessura da borda quando o estilo é bordas, e a seleção atual
vindo sempre do estado real da sessão) e
ESPEC-RECRIACAO-02-protocolo.md (§5.2: comandos Misc da sessão).

É o espelho do controlador pra RolagemHost do servidor
(recriacao/servidor/vd_servidor_rolagem.py):
- montar_definicao(estilo, espessura=None) monta
  {"tipo": "rolagem_definir", ...} validando local com a mesma
  régua do host (estilo na lista; espessura, quando vem, inteiro
  de verdade na faixa 1 a 500) — forma inválida levanta ValueError
  e nenhum pedido sai;
- marcar_definicao() registra que o pedido saiu, sem fingir que
  já vale;
- tratar(msg) consome a confirmação {"tipo": "rolagem_estado",
  ...} e só então o estado local muda — é esse estado confirmado,
  nunca o que o controlador pediu, que o menu de exibição marca.

Regras de falha fechada: confirmação fora da forma (tipo errado,
campo faltando ou extra, estilo fora da lista, espessura fora da
faixa ou com cara de segredo) é recusada e o estado não muda;
fechar a sessão limpa o pendente e volta o estilo pro não
confirmado (o estilo de rolagem morre com a sessão), mantendo os
totais.
"""

_CAMPOS_SEGREDO = ("senha", "chave", "token", "segredo", "password",
                   "secret")
ESTILOS = ("automatica", "barra", "bordas")
ESPESSURA_MIN, ESPESSURA_MAX = 1, 500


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


def _espessura_valida(valor):
    return isinstance(valor, int) and not isinstance(valor, bool) \
        and ESPESSURA_MIN <= valor <= ESPESSURA_MAX


class RolagemRemota:
    """Estado local (confirmado pelo host) do estilo de rolagem
    da sessão."""

    def __init__(self):
        self.estilo = None  # None = host ainda não confirmou
        self.espessura = None
        self.pedido_pendente = False
        self.confirmadas = 0
        self.recusas = 0

    def montar_definicao(self, estilo, espessura=None):
        """Monta a definição; estilo fora da lista ou espessura
        fora da faixa levantam ValueError."""
        if estilo not in ESTILOS:
            raise ValueError("estilo_invalido")
        pedido = {"tipo": "rolagem_definir", "estilo": estilo}
        if espessura is not None:
            if not _espessura_valida(espessura):
                raise ValueError("espessura_invalida")
            pedido["espessura"] = espessura
        return pedido

    def marcar_definicao(self):
        """Chamada local: o pedido saiu pelo fio, sem confirmar."""
        self.pedido_pendente = True

    def tratar(self, msg):
        """Confirmação vinda do host; devolve {"ok": bool, ...}."""
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        if msg.get("tipo") != "rolagem_estado" \
                or msg.get("estilo") not in ESTILOS \
                or not _espessura_valida(msg.get("espessura")) \
                or any(c not in ("tipo", "estilo", "espessura")
                       for c in msg):
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        self.estilo = msg["estilo"]
        self.espessura = msg["espessura"]
        self.pedido_pendente = False
        self.confirmadas += 1
        return {"ok": True, "evento": "confirmado",
                "estilo": self.estilo}

    def encerrar_sessao(self):
        """Sessão fechada: pendente limpa e o estilo volta pro
        não confirmado, sem espessura; os totais ficam."""
        self.estilo = None
        self.espessura = None
        self.pedido_pendente = False

    def visao(self):
        """Resumo seguro pra interface (o estilo confirmado e a
        espessura, que não são segredo)."""
        return {"estilo": self.estilo,
                "espessura": self.espessura,
                "pedido_pendente": self.pedido_pendente,
                "confirmadas": self.confirmadas,
                "recusas": self.recusas}
