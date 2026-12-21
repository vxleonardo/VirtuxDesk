#!/usr/bin/env python3
"""Virtux Desk — caixa de mensagem do host pro controlador (recriado).

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir da especificação branding/ESPEC-RECRIACAO-02-protocolo.md
(§5.2: na família de exibição e sessão, `MessageBox` mostra uma caixa
de mensagem ao outro lado e `BackNotification` devolve a escolha de
quem viu a caixa).

Até esta rodada, nenhum dos dois núcleos da sessão conhecia a
família: um pedido de caixa caía em tipo_desconhecido e não havia
como o host avisar o controlador com uma pergunta simples (por
exemplo, confirmar uma ação no aparelho) esperando a resposta.
Este módulo é o lado do host.

Contrato do fio (protocolo interno da recriação):
- saída do host (pedido local do operador ou do próprio host):
  {"tipo": "caixa_mensagem", "id": 1, "titulo": "...",
   "texto": "...", "botoes": ["sim", "nao"], "icone": "pergunta"};
- volta do controlador (a BackNotification):
  {"tipo": "caixa_mensagem_resposta", "id": 1, "botao": "sim"};
- confirmação do host: {"tipo": "caixa_mensagem_confirmada",
  "id": 1, "botao": "sim"} — só sai com a resposta casada;
- cancelamento local do host: {"tipo": "caixa_mensagem_cancelada",
  "id": 1} — a caixa some do outro lado sem resposta.

Regras de falha fechada:
- uma caixa por vez: com uma pendente, mostrar outra recusa sem
  trocar a que está na tela;
- título de 1 a 120 caracteres, texto de 1 a 2000, botões de 1 a 3
  da lista ("ok", "cancelar", "sim", "nao") sem repetir, ícone em
  ("info", "aviso", "erro", "pergunta") com padrão "info";
- resposta com id diferente do pendente, botão fora dos oferecidos,
  campo desconhecido ou campo com cara de segredo recusa sem
  consumir a caixa;
- a visão só traz contadores, se há caixa pendente e o último botão
  confirmado: título e texto nunca entram na visão.
"""

_CAMPOS_SEGREDO = ("senha", "chave", "token", "segredo", "password",
                   "secret")
_CAMPOS_CAIXA = {"tipo", "id", "titulo", "texto", "botoes", "icone"}
_CAMPOS_RESPOSTA = {"tipo", "id", "botao"}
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


def validar_botoes(botoes):
    """Lista de botões válida (1 a 3, da lista, sem repetir) ou None."""
    if not isinstance(botoes, (list, tuple)) \
            or not 1 <= len(botoes) <= 3:
        return None
    saida = []
    for botao in botoes:
        if botao not in BOTOES_CAIXA or botao in saida:
            return None
        saida.append(botao)
    return saida


def montar_caixa(caixa_id, titulo, texto, botoes=None, icone=None):
    """Mensagem de caixa normalizada, ou None se algo estiver fora
    da régua (título/texto/botões/ícone)."""
    if not _inteiro(caixa_id) or caixa_id < 1:
        return None
    if not isinstance(titulo, str) or not 1 <= len(titulo) <= TITULO_MAX:
        return None
    if not isinstance(texto, str) or not 1 <= len(texto) <= TEXTO_MAX:
        return None
    lista = validar_botoes(botoes if botoes is not None else ["ok"])
    if lista is None:
        return None
    icone_final = icone if icone is not None else "info"
    if icone_final not in ICONES_CAIXA:
        return None
    return {"tipo": "caixa_mensagem", "id": caixa_id,
            "titulo": titulo, "texto": texto, "botoes": lista,
            "icone": icone_final}


class CaixaMensagemHost:
    """Caixa de mensagem de uma sessão, no lado do host."""

    def __init__(self):
        self._proximo_id = 1
        self._pendente = None
        self.mostradas = 0
        self.confirmadas = 0
        self.canceladas = 0
        self.recusas = 0
        self.ultimo_botao = None

    @property
    def pendente(self):
        return dict(self._pendente) if self._pendente else None

    def mostrar(self, titulo, texto, botoes=None, icone=None):
        """Pedido local: devolve [mensagem] pra enviar ao
        controlador, ou None (já há caixa pendente ou pedido
        inválido, sem trocar a caixa que está na tela)."""
        if self._pendente is not None:
            self.recusas += 1
            return None
        msg = montar_caixa(self._proximo_id, titulo, texto,
                           botoes=botoes, icone=icone)
        if msg is None:
            self.recusas += 1
            return None
        self._proximo_id += 1
        self._pendente = msg
        self.mostradas += 1
        return [dict(msg)]

    def receber(self, msg):
        """Volta do controlador (BackNotification): devolve
        [confirmação] com a caixa casada, ou None recusando sem
        consumir a pendente."""
        if not isinstance(msg, dict) or _tem_segredo(msg) \
                or set(msg) - _CAMPOS_RESPOSTA:
            self.recusas += 1
            return None
        if msg.get("tipo") != "caixa_mensagem_resposta":
            self.recusas += 1
            return None
        if self._pendente is None \
                or msg.get("id") != self._pendente["id"] \
                or msg.get("botao") not in self._pendente["botoes"]:
            self.recusas += 1
            return None
        caixa_id = self._pendente["id"]
        botao = msg["botao"]
        self._pendente = None
        self.confirmadas += 1
        self.ultimo_botao = botao
        return [{"tipo": "caixa_mensagem_confirmada",
                 "id": caixa_id, "botao": botao}]

    def cancelar_local(self):
        """Operador do host desiste da caixa: devolve [cancelada]
        pro controlador fechar a caixa, ou [] sem pendente."""
        if self._pendente is None:
            return []
        caixa_id = self._pendente["id"]
        self._pendente = None
        self.canceladas += 1
        return [{"tipo": "caixa_mensagem_cancelada", "id": caixa_id}]

    def encerrar_sessao(self):
        """Fim da sessão: a caixa pendente morre com ela."""
        self._pendente = None
        return []

    def visao(self):
        """Resumo seguro (sem título nem texto)."""
        return {"pendente": self._pendente is not None,
                "mostradas": self.mostradas,
                "confirmadas": self.confirmadas,
                "canceladas": self.canceladas,
                "recusas": self.recusas,
                "ultimo_botao": self.ultimo_botao}
