#!/usr/bin/env python3
"""Virtux Desk — caixa de mensagem recebida do host (recriado).

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir da especificação branding/ESPEC-RECRIACAO-02-protocolo.md
(§5.2: na família de exibição e sessão, `MessageBox` mostra uma caixa
de mensagem ao outro lado e `BackNotification` devolve a escolha de
quem viu a caixa).

Este módulo é o lado do controlador: recebe a caixa que o host
mandou, guarda a pendente pra interface desenhar e monta a resposta
com o botão que a pessoa apertou. A caixa só é aceita na forma
exata do contrato; a resposta só sai com um botão que a caixa
ofereceu, e cada caixa é respondida uma vez só.

Contrato do fio (protocolo interno da recriação):
- entrada do host: {"tipo": "caixa_mensagem", "id": 1,
  "titulo": "...", "texto": "...", "botoes": ["sim", "nao"],
  "icone": "pergunta"};
- cancelamento do host: {"tipo": "caixa_mensagem_cancelada",
  "id": 1} — a pendente some sem resposta;
- confirmação do host: {"tipo": "caixa_mensagem_confirmada",
  "id": 1, "botao": "sim"} — fecha o ciclo da resposta enviada;
- saída do controlador: {"tipo": "caixa_mensagem_resposta",
  "id": 1, "botao": "sim"}.

Regras de falha fechada:
- forma fechada: campo desconhecido ou com cara de segredo recusa;
  título de 1 a 120 caracteres, texto de 1 a 2000, botões de 1 a 3
  da lista ("ok", "cancelar", "sim", "nao") sem repetir, ícone em
  ("info", "aviso", "erro", "pergunta");
- caixa nova com outra pendente recusa sem trocar a que está na
  tela; cancelamento ou confirmação com id diferente do esperado
  recusa sem tocar na pendente;
- responder sem pendente ou com botão não oferecido devolve None e
  não consome a caixa;
- o resumo só traz contadores e o último botão: título e texto
  nunca entram nele.
"""

_CAMPOS_SEGREDO = ("senha", "chave", "token", "segredo", "password",
                   "secret")
_CAMPOS_CAIXA = {"tipo", "id", "titulo", "texto", "botoes", "icone"}
_CAMPOS_ID = {"tipo", "id"}
_CAMPOS_CONFIRMACAO = {"tipo", "id", "botao"}
BOTOES_CAIXA = ("ok", "cancelar", "sim", "nao")
ICONES_CAIXA = ("info", "aviso", "erro", "pergunta")
TITULO_MAX = 120
TEXTO_MAX = 2000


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


def _inteiro(valor):
    return isinstance(valor, int) and not isinstance(valor, bool)


def _validar_botoes(botoes):
    if not isinstance(botoes, (list, tuple)) \
            or not 1 <= len(botoes) <= 3:
        return None
    saida = []
    for botao in botoes:
        if botao not in BOTOES_CAIXA or botao in saida:
            return None
        saida.append(botao)
    return saida


class CaixaMensagemCliente:
    """Caixa de mensagem de uma sessão, no lado do controlador."""

    def __init__(self):
        self._pendente = None
        self._aguardando = None  # id já respondido, esperando confirmação
        self.recebidas = 0
        self.respondidas = 0
        self.confirmadas = 0
        self.canceladas = 0
        self.recusas = 0
        self.ultimo_botao = None

    @property
    def pendente(self):
        return dict(self._pendente) if self._pendente else None

    def tratar(self, msg):
        """Mensagem do host: {"ok": True, ...} ou {"ok": False,
        "motivo": ...}, sem nunca trocar a pendente numa recusa."""
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return {"ok": False, "motivo": "caixa_invalida"}
        tipo = msg.get("tipo")
        if tipo == "caixa_mensagem":
            return self._receber_caixa(msg)
        if tipo == "caixa_mensagem_cancelada":
            return self._receber_cancelada(msg)
        if tipo == "caixa_mensagem_confirmada":
            return self._receber_confirmada(msg)
        self.recusas += 1
        return {"ok": False, "motivo": "caixa_invalida"}

    def _receber_caixa(self, msg):
        if set(msg) - _CAMPOS_CAIXA \
                or not _inteiro(msg.get("id")) or msg["id"] < 1 \
                or not isinstance(msg.get("titulo"), str) \
                or not 1 <= len(msg["titulo"]) <= TITULO_MAX \
                or not isinstance(msg.get("texto"), str) \
                or not 1 <= len(msg["texto"]) <= TEXTO_MAX \
                or msg.get("icone", "info") not in ICONES_CAIXA:
            self.recusas += 1
            return {"ok": False, "motivo": "caixa_invalida"}
        botoes = _validar_botoes(msg.get("botoes"))
        if botoes is None:
            self.recusas += 1
            return {"ok": False, "motivo": "caixa_invalida"}
        if self._pendente is not None or self._aguardando is not None:
            self.recusas += 1
            return {"ok": False, "motivo": "caixa_ja_pendente"}
        self._pendente = {"tipo": "caixa_mensagem", "id": msg["id"],
                          "titulo": msg["titulo"],
                          "texto": msg["texto"], "botoes": botoes,
                          "icone": msg.get("icone", "info")}
        self.recebidas += 1
        return {"ok": True, "caixa": dict(self._pendente)}

    def _receber_cancelada(self, msg):
        if set(msg) - _CAMPOS_ID or not _inteiro(msg.get("id")) \
                or self._pendente is None \
                or msg["id"] != self._pendente["id"]:
            self.recusas += 1
            return {"ok": False, "motivo": "caixa_invalida"}
        caixa_id = self._pendente["id"]
        self._pendente = None
        self.canceladas += 1
        return {"ok": True, "cancelada": caixa_id}

    def _receber_confirmada(self, msg):
        if set(msg) - _CAMPOS_CONFIRMACAO \
                or not _inteiro(msg.get("id")) \
                or self._aguardando is None \
                or msg["id"] != self._aguardando \
                or msg.get("botao") != self.ultimo_botao:
            self.recusas += 1
            return {"ok": False, "motivo": "caixa_invalida"}
        caixa_id = self._aguardando
        self._aguardando = None
        self.confirmadas += 1
        return {"ok": True, "confirmada": caixa_id}

    def responder(self, botao):
        """Escolha de quem viu a caixa: devolve a mensagem de
        resposta (a BackNotification) consumindo a pendente, ou
        None sem pendente ou com botão não oferecido."""
        if self._pendente is None \
                or botao not in self._pendente["botoes"]:
            self.recusas += 1
            return None
        resposta = {"tipo": "caixa_mensagem_resposta",
                    "id": self._pendente["id"], "botao": botao}
        self._aguardando = self._pendente["id"]
        self._pendente = None
        self.respondidas += 1
        self.ultimo_botao = botao
        return resposta

    def encerrar_sessao(self):
        """Fim da sessão: pendente e espera morrem com ela."""
        self._pendente = None
        self._aguardando = None
        return []

    def resumo(self):
        """Resumo seguro (sem título nem texto)."""
        return {"pendente": self._pendente is not None,
                "recebidas": self.recebidas,
                "respondidas": self.respondidas,
                "confirmadas": self.confirmadas,
                "canceladas": self.canceladas,
                "recusas": self.recusas,
                "ultimo_botao": self.ultimo_botao}
