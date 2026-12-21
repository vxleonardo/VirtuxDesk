#!/usr/bin/env python3
"""Virtux Desk — troca de lado da sessão no host (recriado).

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir das especificações branding/ESPEC-RECRIACAO-02-protocolo.md
(§5.2: o Misc é o canivete da sessão) e
ESPEC-RECRIACAO-05-interface.md (§3.7 item 14: "Trocar de lado (com
confirmação; exige uma sessão só daquele par, versão mínima do par e
permissão de teclado)").

Trocar de lado inverte os papéis: quem controlava passa a ser
controlado e o aparelho controlado passa a controlar. A sessão atual
não muda de dono no meio do caminho — ela é encerrada com o motivo
troca_lado e os dois lados reabrem invertidos. Este módulo decide
SÓ a aceitação; quem encerra é o núcleo da sessão.

Contrato do fio (protocolo interno da recriação):
- pedido do controlador: {"tipo": "trocar_lado",
  "confirmar": true, "versao": <int>} — a confirmação é o booleano
  literal True (a interface confirma antes de enviar) e "versao" é a
  versão de protocolo do par, inteiro de verdade;
- resposta do host: {"tipo": "troca_lado", "aceita": true} — só
  sai quando TODAS as condições da especificação valem juntas:
  confirmação literal, versão do par >= VERSAO_MINIMA_TROCA e uma
  única sessão ativa daquele par no servidor (a contagem vem do
  núcleo, que é quem enxerga as sessões do mesmo endereço). A
  permissão de teclado é conferida pelo núcleo antes de despachar.

Regras de falha fechada:
- campo com cara de segredo em qualquer nível recusa o pedido;
- confirmar diferente de True, versão faltando, não inteira ou
  abaixo da mínima, ou mais de uma sessão ativa do par: recusa,
  nada muda;
- troca já aceita não aceita de novo: um segundo pedido é recusado.
"""

_CAMPOS_SEGREDO = ("senha", "chave", "token", "segredo", "password",
                   "secret")

VERSAO_MINIMA_TROCA = 1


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


class TrocaLadoHost:
    """Decisão de troca de lado de uma sessão."""

    def __init__(self, versao_minima=VERSAO_MINIMA_TROCA):
        self.versao_minima = int(versao_minima)
        self.aceita = False
        self.pedidos = 0
        self.recusas = 0

    def receber(self, msg, sessoes_do_par):
        """Pedido do controlador; devolve [resposta] ou None.

        sessoes_do_par: quantas sessões ATIVAS daquele par o
        servidor tem agora (incluindo esta). A especificação exige
        exatamente 1."""
        self.pedidos += 1
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return None
        if msg.get("tipo") != "trocar_lado":
            self.recusas += 1
            return None
        if self.aceita:
            self.recusas += 1
            return None
        if msg.get("confirmar") is not True:
            self.recusas += 1
            return None
        versao = msg.get("versao")
        if isinstance(versao, bool) or not isinstance(versao, int) \
                or versao < self.versao_minima:
            self.recusas += 1
            return None
        if isinstance(sessoes_do_par, bool) \
                or not isinstance(sessoes_do_par, int) \
                or sessoes_do_par != 1:
            self.recusas += 1
            return None
        self.aceita = True
        return [{"tipo": "troca_lado", "aceita": True}]

    def encerrar_sessao(self):
        """Fim da sessão: nada fica pendente atrás da troca."""
        return []

    def visao(self):
        """Resumo seguro pro gerenciador de conexões (sem segredos)."""
        return {"aceita": self.aceita,
                "pedidos": self.pedidos,
                "recusas": self.recusas}
