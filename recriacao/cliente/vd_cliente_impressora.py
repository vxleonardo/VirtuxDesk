#!/usr/bin/env python3
"""Virtux Desk — impressora remota do host no lado controlador.

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir das especificações branding/ESPEC-RECRIACAO-02-protocolo.md
(§5.2: impressora remota entre as permissões de ControlPermissions
e os comandos Misc da sessão).

É o espelho do controlador pra ImpressoraHost do servidor
(recriacao/servidor/vd_servidor_impressora.py):
- montar_pedido(documento, formato, copias, impressora) valida o
  pedido local com a mesma régua do host (documento só nome, de 1
  a 120 caracteres; formato entre os aceitos; copias inteiras de
  1 a 20; impressora, quando pedida, texto simples) e devolve a
  mensagem do fio, ou None quando a forma é inválida — a escolha
  entre as impressoras disponíveis é conferida pelo host, que é
  quem conhece a lista do aparelho;
- tratar(msg) consome {"tipo": "impressora_estado", ...} e só
  então o trabalho entra nos aceitos locais: estado não
  confirmado pelo host não aparece como impressão aceita;
- fechar a sessão não desfaz trabalho aceito: o trabalho já está
  com o backend do aparelho, então os aceitos confirmados ficam
  registrados; só o pedido pendente é limpo.

Regras de falha fechada: resposta fora da forma (tipo errado,
estado diferente de "aceito", aceito diferente de True, trabalho,
documento, formato, copias ou impressora inválidos) ou com campo
de cara de segredo ou campo desconhecido é recusada e o estado
não muda. A visão só traz contadores e os metadados do último
trabalho confirmado, nunca conteúdo de documento.
"""

_CAMPOS_SEGREDO = ("senha", "chave", "token", "segredo", "password",
                   "secret")

_CAMPOS_RESPOSTA = ("tipo", "estado", "aceito", "trabalho",
                    "documento", "formato", "copias", "impressora")

FORMATOS = ("pdf", "texto", "imagem", "bruto")
COPIAS_MIN, COPIAS_MAX = 1, 20
DOCUMENTO_MAX = 120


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


def _documento_valido(valor):
    return isinstance(valor, str) and bool(valor.strip()) \
        and len(valor.strip()) <= DOCUMENTO_MAX


def _copias_validas(valor):
    return isinstance(valor, int) and not isinstance(valor, bool) \
        and COPIAS_MIN <= valor <= COPIAS_MAX


class ImpressoraRemota:
    """Trabalhos confirmados pelo host, no lado do controlador."""

    def __init__(self):
        self._aceitos = []  # metadados confirmados, sem conteúdo
        self.pedidos = 0
        self.confirmacoes = 0
        self.recusas = 0
        self.pedido_pendente = False

    def montar_pedido(self, documento, formato="pdf", copias=1,
                      impressora=None):
        """Valida e monta o pedido do fio; None se inválido."""
        if isinstance(documento, str):
            documento = documento.strip()
        if not _documento_valido(documento) \
                or formato not in FORMATOS \
                or not _copias_validas(copias):
            self.recusas += 1
            return None
        if impressora is not None and (
                not isinstance(impressora, str)
                or not impressora.strip()):
            self.recusas += 1
            return None
        self.pedidos += 1
        self.pedido_pendente = True
        msg = {"tipo": "imprimir", "documento": documento,
               "formato": formato, "copias": copias}
        if impressora is not None:
            msg["impressora"] = impressora.strip()
        return msg

    def tratar(self, msg):
        """Confirmação vinda do host; devolve {"ok": bool, ...}."""
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        if any(campo not in _CAMPOS_RESPOSTA for campo in msg) \
                or msg.get("tipo") != "impressora_estado" \
                or msg.get("estado") != "aceito" \
                or msg.get("aceito") is not True \
                or not isinstance(msg.get("trabalho"), int) \
                or isinstance(msg.get("trabalho"), bool) \
                or msg.get("trabalho") < 1 \
                or not _documento_valido(msg.get("documento")) \
                or msg.get("formato") not in FORMATOS \
                or not _copias_validas(msg.get("copias")) \
                or not isinstance(msg.get("impressora"), str) \
                or not msg.get("impressora", "").strip():
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        trabalho = {"trabalho": msg["trabalho"],
                    "documento": msg["documento"].strip(),
                    "formato": msg["formato"],
                    "copias": msg["copias"],
                    "impressora": msg["impressora"].strip()}
        self._aceitos.append(trabalho)
        self.pedido_pendente = False
        self.confirmacoes += 1
        return {"ok": True, "evento": "confirmado", **trabalho}

    def encerrar_sessao(self):
        """Sessão fechada: trabalho aceito não se desfaz (já está
        com o backend do host); só o pedido pendente é limpo."""
        self.pedido_pendente = False

    def visao(self):
        """Resumo seguro pra interface (sem conteúdo de documento)."""
        return {"aceitos": len(self._aceitos),
                "ultimo": (dict(self._aceitos[-1])
                           if self._aceitos else None),
                "pedidos": self.pedidos,
                "confirmacoes": self.confirmacoes,
                "recusas": self.recusas,
                "pedido_pendente": self.pedido_pendente}
