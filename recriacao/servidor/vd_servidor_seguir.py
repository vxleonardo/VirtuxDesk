#!/usr/bin/env python3
"""Virtux Desk — seguir cursor e janela remota, no host.

Código novo e original, em Python puro (biblioteca padrão), escrito
a partir das especificações branding/ESPEC-RECRIACAO-02-protocolo.md
(§5.2: o Misc é o canivete da sessão e traz os comandos menores de
exibição) e ESPEC-RECRIACAO-05-interface.md (§3.10: o menu de
exibição da sessão tem "seguir o cursor remoto" e "seguir a janela
remota ativa", e a seleção atual vem sempre do estado real da
sessão).

Por que este módulo existe: as duas opções moravam só no menu de
exibição do controlador — nenhum tipo da sessão levava a escolha
pelo fio, então o host não sabia o que o controlador tinha marcado
e a "seleção atual" não vinha de estado real nenhum (a auditoria
conferiu: a palavra seguir não aparecia em nenhum dos dois
núcleos). Este módulo é a fronteira dessa definição no host.

Contrato do fio (protocolo interno da recriação):
- pedido do controlador: {"tipo": "seguir_definir", ...} com pelo
  menos um dos campos cursor ou janela, cada um booleano de
  verdade; campo desconhecido recusa o pedido inteiro, sem
  aplicar metade;
- resposta do host: {"tipo": "seguir_estado", "cursor": ...,
  "janela": ...} com o estado completo vigente — só sai depois
  que o backend aceitou a definição; nunca sai um estado que não
  vale de verdade.

A aplicação é delegada a um backend injetável (quem registra a
preferência da sessão no host); sem backend, vale o backend
simulado honesto, que apenas guarda a preferência em memória (pra
teste e desenvolvimento) e declara isso na visão.

Regras de falha fechada:
- campo com cara de segredo em qualquer nível recusa sem tocar
  no backend;
- valor que não é booleano de verdade (inteiro ou texto no lugar)
  recusa sem mudar o estado vigente;
- backend que levanta exceção ou devolve falso recusa sem mudar
  o estado vigente;
- encerrar a sessão volta as duas opções pro desligado: opção de
  exibição morre com a sessão.
"""

_CAMPOS_SEGREDO = ("senha", "chave", "token", "segredo", "password",
                   "secret")
_CAMPOS_PEDIDO = ("tipo", "cursor", "janela")
PADRAO = {"cursor": False, "janela": False}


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


class BackendSeguirSimulado:
    """Backend de referência: guarda em memória, sem efeito real."""

    simulado = True

    def __init__(self):
        self.aplicadas = []

    def aplicar(self, cursor, janela):
        self.aplicadas.append({"cursor": cursor, "janela": janela})
        return True


class SeguirHost:
    """Opções de seguir (cursor/janela) de uma sessão, no host."""

    def __init__(self, backend=None):
        self.backend = backend if backend is not None \
            else BackendSeguirSimulado()
        self.cursor = PADRAO["cursor"]
        self.janela = PADRAO["janela"]
        self.definicoes = 0
        self.recusas = 0

    def receber(self, msg):
        """Definição vinda do controlador; devolve [resposta]
        ou None recusando sem mudar o estado vigente."""
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return None
        if msg.get("tipo") != "seguir_definir":
            self.recusas += 1
            return None
        if any(campo not in _CAMPOS_PEDIDO for campo in msg):
            self.recusas += 1
            return None
        novos = {}
        for campo in ("cursor", "janela"):
            if campo in msg:
                if not isinstance(msg[campo], bool):
                    self.recusas += 1
                    return None
                novos[campo] = msg[campo]
        if not novos:
            self.recusas += 1
            return None
        cursor = novos.get("cursor", self.cursor)
        janela = novos.get("janela", self.janela)
        try:
            aceitou = self.backend.aplicar(cursor, janela)
        except Exception:
            self.recusas += 1
            return None
        if aceitou is not True:
            self.recusas += 1
            return None
        self.cursor = cursor
        self.janela = janela
        self.definicoes += 1
        return [{"tipo": "seguir_estado", "cursor": self.cursor,
                 "janela": self.janela}]

    def encerrar_sessao(self):
        """Fim da sessão: as opções voltam pro desligado e nada
        sai pelo fio (a sessão acabou)."""
        self.cursor = PADRAO["cursor"]
        self.janela = PADRAO["janela"]
        return []

    def visao(self):
        """Resumo seguro pro gerenciador de conexões (sem segredos)."""
        return {"cursor": self.cursor,
                "janela": self.janela,
                "definicoes": self.definicoes,
                "recusas": self.recusas,
                "backend_simulado": bool(
                    getattr(self.backend, "simulado", False))}
