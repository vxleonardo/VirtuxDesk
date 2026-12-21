#!/usr/bin/env python3
"""Virtux Desk — troca de lado da sessão no lado controlador.

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir das especificações branding/ESPEC-RECRIACAO-02-protocolo.md
(§5.2: troca de lado entre os comandos Misc da sessão) e
ESPEC-RECRIACAO-05-interface.md (§3.7 item 14: trocar de lado pede
confirmação e exige sessão única do par, versão mínima e permissão
de teclado).

É o espelho do controlador pra TrocaLadoHost do servidor
(recriacao/servidor/vd_servidor_troca_lado.py):
- montar_pedido(versao) monta o pedido já confirmado (a confirmação
  aconteceu na interface, antes do envio) com a versão de protocolo
  deste lado;
- marcar_pedido() registra que o pedido saiu, sem fingir aceitação;
- tratar(msg) consome {"tipo": "troca_lado", "aceita": true} e só
  então a troca passa a valer — com ela, a sessão atual se encerra
  (o host responde e fecha com o motivo troca_lado) e os papéis
  reabrem invertidos.

Regras de falha fechada: resposta fora da forma (tipo errado,
aceita não booleano) ou com campo de cara de segredo é recusada e
o estado não muda; fechar a sessão volta o estado pra desconhecido.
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


class TrocaLadoRemota:
    """Estado local (confirmado pelo host) da troca de lado."""

    def __init__(self):
        self.aceita = None  # None = host ainda não confirmou
        self.pedido_pendente = False
        self.confirmacoes = 0
        self.recusas = 0

    def montar_pedido(self, versao):
        """Monta o pedido confirmado com a versão deste lado."""
        if isinstance(versao, bool) or not isinstance(versao, int) \
                or versao < 1:
            return None
        return {"tipo": "trocar_lado", "confirmar": True,
                "versao": versao}

    def marcar_pedido(self):
        """Chamada local: o pedido saiu pelo fio, sem confirmar."""
        self.pedido_pendente = True

    def tratar(self, msg):
        """Resposta vinda do host; devolve {"ok": bool, ...}."""
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        if msg.get("tipo") != "troca_lado" \
                or not isinstance(msg.get("aceita"), bool):
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        self.aceita = msg["aceita"]
        self.pedido_pendente = False
        self.confirmacoes += 1
        return {"ok": True, "evento": "confirmado",
                "aceita": self.aceita}

    def encerrar_sessao(self):
        """Sessão fechada: o estado confirmado deixa de valer."""
        self.aceita = None
        self.pedido_pendente = False

    def visao(self):
        """Resumo seguro pra interface (sem segredos)."""
        return {"aceita": self.aceita,
                "pedido_pendente": self.pedido_pendente,
                "confirmacoes": self.confirmacoes,
                "recusas": self.recusas}
