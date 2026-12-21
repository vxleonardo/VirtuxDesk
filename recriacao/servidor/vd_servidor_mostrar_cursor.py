#!/usr/bin/env python3
"""Virtux Desk — mostrar cursor remoto, no host.

Código novo e original, em Python puro (biblioteca padrão), escrito
a partir das especificações branding/ESPEC-RECRIACAO-02-protocolo.md
(§5.2: o Misc é o canivete da sessão e traz os comandos menores de
exibição) e ESPEC-RECRIACAO-05-interface.md (§3.10: o menu de
exibição da sessão tem o item "Mostrar cursor remoto", e a seleção
atual vem sempre do estado real da sessão).

Por que este módulo existe: a opção morava só no menu de exibição
do controlador — nenhum tipo da sessão levava a escolha pelo fio
(a auditoria conferiu: cursor_mostrar_definir/cursor_mostrar_estado
não apareciam em nenhum dos dois núcleos), então o host seguia
mandando forma, posição e visibilidade do cursor mesmo com o
cursor "oculto" na tela, e a marca do menu não vinha de estado
real nenhum. Este módulo é a fronteira dessa definição no host:
com o cursor oculto, o passo do cursor desta conexão não emite
nada (o núcleo confere esta visão antes de emitir).

Contrato do fio (protocolo interno da recriação):
- pedido do controlador: {"tipo": "cursor_mostrar_definir",
  "visivel": ...} com visivel booleano de verdade (True = mostrar,
  False = ocultar); campo desconhecido recusa o pedido inteiro;
- resposta do host: {"tipo": "cursor_mostrar_estado",
  "visivel": ...} com o estado vigente — só sai depois que o
  backend aceitou a definição; nunca sai um estado que não vale.

A aplicação é delegada a um backend injetável (quem mostra/oculta
o cursor remoto na ponta do controlador, do lado do host da
sessão); sem backend, vale o backend simulado honesto, que apenas
guarda a definição em memória e declara isso na visão.

Regras de falha fechada:
- campo com cara de segredo em qualquer nível recusa sem tocar
  no backend;
- valor que não é booleano de verdade recusa sem mudar o estado;
- backend que levanta exceção ou devolve falso recusa sem mudar
  o estado vigente;
- encerrar a sessão volta o cursor pro visível (o padrão da
  sessão): ocultar o cursor morre com a sessão.
"""

_CAMPOS_SEGREDO = ("senha", "chave", "token", "segredo", "password",
                   "secret")
_CAMPOS_PEDIDO = ("tipo", "visivel")
PADRAO_VISIVEL = True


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


class BackendMostrarCursorSimulado:
    """Backend de referência: guarda em memória, sem efeito real."""

    simulado = True

    def __init__(self):
        self.aplicadas = []

    def aplicar(self, visivel):
        self.aplicadas.append({"visivel": visivel})
        return True


class MostrarCursorHost:
    """Definição de mostrar/ocultar o cursor de uma sessão, no host."""

    def __init__(self, backend=None):
        self.backend = backend if backend is not None \
            else BackendMostrarCursorSimulado()
        self.visivel = PADRAO_VISIVEL
        self.definicoes = 0
        self.recusas = 0

    def receber(self, msg):
        """Definição vinda do controlador; devolve [resposta]
        ou None recusando sem mudar o estado vigente."""
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return None
        if msg.get("tipo") != "cursor_mostrar_definir":
            self.recusas += 1
            return None
        if any(campo not in _CAMPOS_PEDIDO for campo in msg):
            self.recusas += 1
            return None
        if not isinstance(msg.get("visivel"), bool):
            self.recusas += 1
            return None
        visivel = msg["visivel"]
        try:
            aceitou = self.backend.aplicar(visivel)
        except Exception:
            self.recusas += 1
            return None
        if aceitou is not True:
            self.recusas += 1
            return None
        self.visivel = visivel
        self.definicoes += 1
        return [{"tipo": "cursor_mostrar_estado",
                 "visivel": self.visivel}]

    def encerrar_sessao(self):
        """Fim da sessão: o cursor volta pro visível (padrão)."""
        self.visivel = PADRAO_VISIVEL
        return []

    def visao(self):
        """Resumo seguro pro gerenciador de conexões (sem segredos)."""
        return {"visivel": self.visivel,
                "definicoes": self.definicoes,
                "recusas": self.recusas,
                "backend_simulado": bool(
                    getattr(self.backend, "simulado", False))}
