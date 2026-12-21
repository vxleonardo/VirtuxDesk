#!/usr/bin/env python3
"""Virtux Desk — desativar som da sessão, no host.

Código novo e original, em Python puro (biblioteca padrão), escrito
a partir das especificações branding/ESPEC-RECRIACAO-02-protocolo.md
(§5.2: o Misc é o canivete da sessão e traz os comandos menores de
exibição) e ESPEC-RECRIACAO-05-interface.md (§3.10: o menu de
exibição da sessão tem o item "Desativar som", e a seleção atual
vem sempre do estado real da sessão).

Por que este módulo existe: a opção morava só no menu de exibição
do controlador — nenhum tipo da sessão levava a escolha pelo fio
(a auditoria conferiu: som_definir/som_estado não apareciam em
nenhum dos dois núcleos), então o host seguia capturando e
mandando o áudio da sessão mesmo com o som "desativado" na tela,
e a marca do menu não vinha de estado real nenhum. Este módulo é
a fronteira dessa definição no host: com o som desativado, é o
backend de áudio da sessão que para de entregar o áudio desta
conexão.

Contrato do fio (protocolo interno da recriação):
- pedido do controlador: {"tipo": "som_definir", "ativo": ...}
  com ativo booleano de verdade (True = som ligado, False =
  desativado); campo desconhecido recusa o pedido inteiro;
- resposta do host: {"tipo": "som_estado", "ativo": ...} com o
  estado vigente — só sai depois que o backend aceitou a
  definição; nunca sai um estado que não vale de verdade.

A aplicação é delegada a um backend injetável (quem liga/desliga
a entrega do áudio da sessão no host); sem backend, vale o
backend simulado honesto, que apenas guarda a definição em
memória (pra teste e desenvolvimento) e declara isso na visão.

Regras de falha fechada:
- campo com cara de segredo em qualquer nível recusa sem tocar
  no backend;
- valor que não é booleano de verdade (inteiro ou texto no
  lugar) recusa sem mudar o estado vigente;
- backend que levanta exceção ou devolve falso recusa sem
  mudar o estado vigente;
- encerrar a sessão volta o som pro ligado (o padrão da
  sessão): desativar som morre com a sessão.
"""

_CAMPOS_SEGREDO = ("senha", "chave", "token", "segredo", "password",
                   "secret")
_CAMPOS_PEDIDO = ("tipo", "ativo")
PADRAO_ATIVO = True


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


class BackendSomSimulado:
    """Backend de referência: guarda em memória, sem efeito real."""

    simulado = True

    def __init__(self):
        self.aplicadas = []

    def aplicar(self, ativo):
        self.aplicadas.append({"ativo": ativo})
        return True


class SomHost:
    """Definição de som (ligado/desativado) de uma sessão, no host."""

    def __init__(self, backend=None):
        self.backend = backend if backend is not None \
            else BackendSomSimulado()
        self.ativo = PADRAO_ATIVO
        self.definicoes = 0
        self.recusas = 0

    def receber(self, msg):
        """Definição vinda do controlador; devolve [resposta]
        ou None recusando sem mudar o estado vigente."""
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return None
        if msg.get("tipo") != "som_definir":
            self.recusas += 1
            return None
        if any(campo not in _CAMPOS_PEDIDO for campo in msg):
            self.recusas += 1
            return None
        if not isinstance(msg.get("ativo"), bool):
            self.recusas += 1
            return None
        ativo = msg["ativo"]
        try:
            aceitou = self.backend.aplicar(ativo)
        except Exception:
            self.recusas += 1
            return None
        if aceitou is not True:
            self.recusas += 1
            return None
        self.ativo = ativo
        self.definicoes += 1
        return [{"tipo": "som_estado", "ativo": self.ativo}]

    def encerrar_sessao(self):
        """Fim da sessão: o som volta pro ligado (padrão) e nada
        sai pelo fio (a sessão acabou)."""
        self.ativo = PADRAO_ATIVO
        return []

    def visao(self):
        """Resumo seguro pro gerenciador de conexões (sem segredos)."""
        return {"ativo": self.ativo,
                "definicoes": self.definicoes,
                "recusas": self.recusas,
                "backend_simulado": bool(
                    getattr(self.backend, "simulado", False))}
