#!/usr/bin/env python3
"""Virtux Desk — estilo de rolagem da sessão, no host.

Código novo e original, em Python puro (biblioteca padrão), escrito
a partir das especificações branding/ESPEC-RECRIACAO-05-interface.md
(§3.5: a aba Exibição traz o estilo de rolagem — automático, barra
ou bordas, com o controle de espessura da borda quando o estilo é
bordas — e §3.10: o menu de exibição da sessão tem o estilo de
rolagem, automática, barra ou bordas com a espessura da borda, e a
seleção atual vem sempre do estado real da sessão) e
ESPEC-RECRIACAO-02-protocolo.md (§5.2: o Misc é o canivete da
sessão e traz os comandos menores de exibição).

Por que este módulo existe: a opção morava só nos menus do
controlador — nenhum tipo da sessão levava a escolha pelo fio (a
auditoria conferiu: rolagem_definir e rolagem_estado não apareciam
em nenhum dos dois núcleos, e a palavra rolagem nem existia neles),
então o marcado no menu era o que a tela achava, sem estado real
da sessão. Este módulo é a fronteira dessa definição no host: o
estilo vigente da sessão é o que o host confirmou.

Contrato do fio (protocolo interno da recriação):
- pedido do controlador: {"tipo": "rolagem_definir",
  "estilo": "automatica"/"barra"/"bordas",
  "espessura": ...} — espessura é opcional (sem ela, vale a
  vigente) e, quando vem, é inteiro de verdade na faixa 1 a 500;
  campo desconhecido recusa o pedido inteiro;
- resposta do host: {"tipo": "rolagem_estado",
  "estilo": ..., "espessura": ...} — só sai depois que o backend
  aceitou a definição; nunca sai um estilo "vigente" de mentira.

A aplicação é delegada a um backend injetável (quem registra o
estilo de rolagem da sessão no host); sem backend, vale o backend
simulado honesto, que apenas guarda a definição em memória e
declara isso na visão.

Regras de falha fechada:
- campo com cara de segredo em qualquer nível recusa sem tocar
  no backend;
- estilo fora da lista ou espessura que não é inteiro de verdade
  na faixa recusa sem mudar o estado vigente;
- backend que levanta ou devolve falso recusa sem mudar o estado;
- encerrar a sessão volta pro padrão (automática, espessura 100):
  o estilo de rolagem morre com a sessão.
"""

_CAMPOS_SEGREDO = ("senha", "chave", "token", "segredo", "password",
                   "secret")
_CAMPOS_PEDIDO = ("tipo", "estilo", "espessura")
ESTILOS = ("automatica", "barra", "bordas")
PADRAO_ESTILO = "automatica"
PADRAO_ESPESSURA = 100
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


class BackendRolagemSimulado:
    """Backend de referência: guarda em memória, sem efeito real."""

    simulado = True

    def __init__(self):
        self.aplicadas = []

    def aplicar(self, estilo, espessura):
        self.aplicadas.append({"estilo": estilo,
                               "espessura": espessura})
        return True


class RolagemHost:
    """Estilo de rolagem de uma sessão, no host."""

    def __init__(self, backend=None):
        self.backend = backend if backend is not None \
            else BackendRolagemSimulado()
        self.estilo = PADRAO_ESTILO
        self.espessura = PADRAO_ESPESSURA
        self.definicoes = 0
        self.recusas = 0

    def _estado(self):
        return [{"tipo": "rolagem_estado",
                 "estilo": self.estilo,
                 "espessura": self.espessura}]

    def receber(self, msg):
        """Definição vinda do controlador; devolve [resposta]
        ou None recusando sem mudar o estado vigente."""
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return None
        if msg.get("tipo") != "rolagem_definir":
            self.recusas += 1
            return None
        if any(campo not in _CAMPOS_PEDIDO for campo in msg):
            self.recusas += 1
            return None
        if msg.get("estilo") not in ESTILOS:
            self.recusas += 1
            return None
        espessura = msg.get("espessura", self.espessura)
        if not _espessura_valida(espessura):
            self.recusas += 1
            return None
        try:
            aceitou = self.backend.aplicar(msg["estilo"], espessura)
        except Exception:
            self.recusas += 1
            return None
        if aceitou is not True:
            self.recusas += 1
            return None
        self.estilo = msg["estilo"]
        self.espessura = espessura
        self.definicoes += 1
        return self._estado()

    def encerrar_sessao(self):
        """Fim da sessão: o estilo volta pro padrão; nada sai
        pelo fio."""
        self.estilo = PADRAO_ESTILO
        self.espessura = PADRAO_ESPESSURA
        return []

    def visao(self):
        """Resumo seguro pro gerenciador de conexões."""
        return {"estilo": self.estilo,
                "espessura": self.espessura,
                "definicoes": self.definicoes,
                "recusas": self.recusas,
                "backend_simulado": bool(
                    getattr(self.backend, "simulado", False))}
