#!/usr/bin/env python3
"""Virtux Desk — área de transferência da sessão, no host.

Código novo e original, em Python puro (biblioteca padrão), escrito
a partir das especificações branding/ESPEC-RECRIACAO-02-protocolo.md
(§5.2: o Misc é o canivete da sessão), ESPEC-RECRIACAO-03-sessao-midia.md
(§5: sincronizar clipboard pode ser desligado, e o clipboard de
arquivos tem canal próprio) e ESPEC-RECRIACAO-05-interface.md
(§3.10: o menu de exibição da sessão tem os itens "Permitir copiar
e colar arquivos" e "Desabilitar área de transferência", e a
seleção atual vem sempre do estado real da sessão).

Por que este módulo existe: a permissão de clipboard da grade é do
host, mas a escolha do controlador de desligar a área de
transferência nesta sessão não tinha tipo nenhum no fio
(clipboard_definir/clipboard_estado não apareciam em nenhum dos
dois núcleos), então o host seguia aceitando e observando
clipboard mesmo com a área "desabilitada" na tela. Este módulo é
a fronteira dessa definição no host: com a área desativada, o
núcleo recusa os tipos de clipboard do par e não emite nada por
observar_clipboard(); com arquivos desligados, só os tipos de
clipboard de arquivos são recusados.

Contrato do fio (protocolo interno da recriação):
- pedido do controlador: {"tipo": "clipboard_definir", ...} com
  pelo menos um de "ativa" ou "arquivos", booleanos de verdade
  (ativa=False desabilita tudo; arquivos=False desliga só o
  copiar/colar de arquivos); campo desconhecido recusa tudo;
- resposta do host: {"tipo": "clipboard_estado", "ativa": ...,
  "arquivos": ...} com o estado completo vigente — só sai depois
  que o backend aceitou; nunca sai um estado que não vale.

Regras de falha fechada:
- campo com cara de segredo em qualquer nível recusa sem tocar
  no backend;
- valor que não é booleano de verdade recusa sem mudar o estado;
- backend que levanta exceção ou devolve falso recusa sem mudar
  o estado vigente;
- encerrar a sessão volta pro padrão (área ativa e arquivos
  permitidos): desabilitar morre com a sessão.
"""

_CAMPOS_SEGREDO = ("senha", "chave", "token", "segredo", "password",
                   "secret")
_CAMPOS_PEDIDO = ("tipo", "ativa", "arquivos")
PADRAO_ATIVA = True
PADRAO_ARQUIVOS = True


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


class BackendAreaTransferenciaSimulado:
    """Backend de referência: guarda em memória, sem efeito real."""

    simulado = True

    def __init__(self):
        self.aplicadas = []

    def aplicar(self, ativa, arquivos):
        self.aplicadas.append({"ativa": ativa, "arquivos": arquivos})
        return True


class AreaTransferenciaHost:
    """Definição da área de transferência de uma sessão, no host."""

    def __init__(self, backend=None):
        self.backend = backend if backend is not None \
            else BackendAreaTransferenciaSimulado()
        self.ativa = PADRAO_ATIVA
        self.arquivos = PADRAO_ARQUIVOS
        self.definicoes = 0
        self.recusas = 0

    def receber(self, msg):
        """Definição vinda do controlador; devolve [resposta]
        ou None recusando sem mudar o estado vigente."""
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return None
        if msg.get("tipo") != "clipboard_definir":
            self.recusas += 1
            return None
        if any(campo not in _CAMPOS_PEDIDO for campo in msg):
            self.recusas += 1
            return None
        if "ativa" not in msg and "arquivos" not in msg:
            self.recusas += 1
            return None
        for campo in ("ativa", "arquivos"):
            if campo in msg and not isinstance(msg[campo], bool):
                self.recusas += 1
                return None
        ativa = msg.get("ativa", self.ativa)
        arquivos = msg.get("arquivos", self.arquivos)
        try:
            aceitou = self.backend.aplicar(ativa, arquivos)
        except Exception:
            self.recusas += 1
            return None
        if aceitou is not True:
            self.recusas += 1
            return None
        self.ativa = ativa
        self.arquivos = arquivos
        self.definicoes += 1
        return [{"tipo": "clipboard_estado",
                 "ativa": self.ativa, "arquivos": self.arquivos}]

    def encerrar_sessao(self):
        """Fim da sessão: volta pro padrão (ativa e arquivos)."""
        self.ativa = PADRAO_ATIVA
        self.arquivos = PADRAO_ARQUIVOS
        return []

    def visao(self):
        """Resumo seguro pro gerenciador de conexões (sem segredos)."""
        return {"ativa": self.ativa, "arquivos": self.arquivos,
                "definicoes": self.definicoes,
                "recusas": self.recusas,
                "backend_simulado": bool(
                    getattr(self.backend, "simulado", False))}
