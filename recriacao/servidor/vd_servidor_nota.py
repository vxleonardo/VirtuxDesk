#!/usr/bin/env python3
"""Virtux Desk — nota (anotação) da sessão, no host.

Código novo e original, em Python puro (biblioteca padrão), escrito
a partir das especificações branding/ESPEC-RECRIACAO-02-protocolo.md
(§5.2: o Misc é o canivete da sessão) e
ESPEC-RECRIACAO-05-interface.md (§3.9 item 9: "Anotações: abre o
diálogo de nota da sessão, com o texto anterior carregado e envio
ao outro lado").

O host guarda o texto atual da nota desta sessão. Abrir o diálogo
carrega o texto anterior (pedido de leitura) e enviar grava o novo
texto no host, que só confirma depois de gravar. Texto vazio limpa
a nota. A nota é da sessão: nasce vazia (ou com o texto inicial
injetado) e morre com a sessão; nada é persistido em disco aqui.

Contrato do fio (protocolo interno da recriação):
- leitura do controlador: {"tipo": "nota_pedir"} — sem campo extra;
- envio do controlador: {"tipo": "nota_sessao", "texto": "..."};
- resposta do host (leitura e confirmação do envio, mesma forma):
  {"tipo": "nota_sessao", "texto": "..."} — só sai com o texto
  gravado no host.

Regras de falha fechada:
- campo com cara de segredo ou campo desconhecido recusa o pedido;
- texto que não é texto, ou que passa do teto de 4000 caracteres,
  recusa o envio e a nota vigente não muda;
- a visão pro gerenciador de conexões traz só contagens e o
  tamanho do texto, nunca o texto da nota.
"""

_CAMPOS_SEGREDO = ("senha", "chave", "token", "segredo", "password",
                   "secret")
_CAMPOS_ENVIO = ("tipo", "texto")
_CAMPOS_LEITURA = ("tipo",)
TETO_TEXTO = 4000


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


def texto_valido(texto):
    """Texto de nota aceitável: texto de verdade, até o teto."""
    return isinstance(texto, str) and len(texto) <= TETO_TEXTO


class NotaSessaoHost:
    """Nota da sessão guardada no host, por conexão."""

    def __init__(self, texto_inicial=""):
        if not texto_valido(texto_inicial):
            raise ValueError("texto_inicial_invalido")
        self.texto = texto_inicial
        self.envios = 0
        self.leituras = 0
        self.pedidos = 0
        self.recusas = 0

    def receber(self, msg):
        """Pedido do controlador; devolve [resposta] ou None."""
        self.pedidos += 1
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return None
        tipo = msg.get("tipo")
        if tipo == "nota_pedir":
            if any(campo not in _CAMPOS_LEITURA for campo in msg):
                self.recusas += 1
                return None
            self.leituras += 1
            return [{"tipo": "nota_sessao", "texto": self.texto}]
        if tipo == "nota_sessao":
            if any(campo not in _CAMPOS_ENVIO for campo in msg):
                self.recusas += 1
                return None
            if not texto_valido(msg.get("texto")):
                self.recusas += 1
                return None
            self.texto = msg["texto"]
            self.envios += 1
            return [{"tipo": "nota_sessao", "texto": self.texto}]
        self.recusas += 1
        return None

    def visao(self):
        """Resumo seguro pro gerenciador de conexões (sem o texto)."""
        return {"tem_nota": bool(self.texto),
                "tamanho": len(self.texto),
                "envios": self.envios,
                "leituras": self.leituras,
                "pedidos": self.pedidos,
                "recusas": self.recusas}
