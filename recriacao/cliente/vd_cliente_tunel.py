#!/usr/bin/env python3
"""Virtux Desk — túnel de portas da sessão no lado controlador (recriado).

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir das especificações branding/ESPEC-RECRIACAO-01-arquitetura.md
(§3.2 e §3.4: encaminhamento de portas e túneis TCP multiplexados
pelo canal da sessão) e ESPEC-RECRIACAO-02-protocolo.md (túnel entre
os serviços por conexão).

É o espelho do controlador pro GerenciadorTuneis do servidor
(recriacao/servidor/vd_servidor_tunel.py): guarda, por canal, o
destino confirmado pelo host, o estado (aguardando_abertura, aberto,
fechado) e os bytes que voltaram do destino, pra quem consome o
canal (a escuta local do controlador) drenar sem precisar do fio.
Os bytes guardados têm teto por canal (256 mil): o que passa disso
corta o começo e conta o descarte, como um buffer real que não
cresce sem fim.

Regras de falha fechada: mensagem de canal desconhecido é ignorada,
dados fora da forma (hexadecimal inválido ou acima do teto) ou com
campo de cara de segredo são recusados, e fechar a sessão marca
todos os canais como fechados sem inventar conteúdo.
"""

import re

MAX_DADOS = 16384
MAX_BUFFER = 262144

_TIPOS = ("tunel_aberto", "tunel_dados", "tunel_fechado")
_RE_HEX = re.compile(r"^([0-9a-fA-F]{2})*$")
_CAMPOS_SEGREDO = ("senha", "chave", "token", "segredo", "password",
                   "secret")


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


class TunelRemoto:
    """Estado local dos canais de túnel de uma sessão."""

    def __init__(self):
        self._canais = {}  # id -> estado/destino/buffer/contadores
        self.mensagens_recebidas = 0
        self.bytes_descartados = 0

    def marcar_abrindo(self, cid, destino_host, destino_porta):
        """Chamada local: o pedido de abertura saiu pelo fio."""
        self._canais[cid] = {"estado": "aguardando_abertura",
                             "destino_host": destino_host,
                             "destino_porta": destino_porta,
                             "buffer": bytearray(),
                             "bytes_recebidos": 0,
                             "motivo_fim": None}

    def tratar(self, msg):
        """Mensagem vinda do host; devolve {"ok": bool, ...}."""
        if not isinstance(msg, dict) or _tem_segredo(msg):
            return {"ok": False, "motivo": "forma_invalida"}
        tipo = msg.get("tipo")
        cid = msg.get("canal")
        if tipo not in _TIPOS or not isinstance(cid, str) or not cid:
            return {"ok": False, "motivo": "forma_invalida"}
        if tipo == "tunel_aberto":
            host = msg.get("destino_host")
            porta = msg.get("destino_porta")
            if not isinstance(host, str) or not host \
                    or not isinstance(porta, int) \
                    or isinstance(porta, bool) \
                    or not (1 <= porta <= 65535):
                return {"ok": False, "motivo": "destino_invalido"}
            item = self._canais.setdefault(
                cid, {"estado": "aguardando_abertura",
                      "buffer": bytearray(), "bytes_recebidos": 0,
                      "motivo_fim": None})
            item.update({"estado": "aberto", "destino_host": host,
                         "destino_porta": porta})
            self.mensagens_recebidas += 1
            return {"ok": True, "evento": "aberto", "canal": cid}
        item = self._canais.get(cid)
        if item is None or item["estado"] != "aberto":
            return {"ok": False, "motivo": "canal_nao_aberto"}
        if tipo == "tunel_dados":
            bruto = msg.get("dados_hex")
            if not isinstance(bruto, str) \
                    or len(bruto) > MAX_DADOS * 2 \
                    or not _RE_HEX.match(bruto):
                return {"ok": False, "motivo": "dados_invalidos"}
            dados = bytes.fromhex(bruto)
            item["buffer"] += dados
            item["bytes_recebidos"] += len(dados)
            if len(item["buffer"]) > MAX_BUFFER:
                excesso = len(item["buffer"]) - MAX_BUFFER
                del item["buffer"][:excesso]
                self.bytes_descartados += excesso
            self.mensagens_recebidas += 1
            return {"ok": True, "evento": "dados", "canal": cid,
                    "bytes": len(dados)}
        item["estado"] = "fechado"
        item["motivo_fim"] = msg.get("motivo") or "fechado"
        self.mensagens_recebidas += 1
        return {"ok": True, "evento": "fechado", "canal": cid}

    def receber_dados(self, cid):
        """Drena os bytes que voltaram do destino neste canal."""
        item = self._canais.get(cid)
        if item is None:
            return b""
        dados, item["buffer"] = bytes(item["buffer"]), bytearray()
        return dados

    def visao(self, cid=None):
        """Estado de um canal (sem os bytes) ou de todos, pra
        interface e pra escuta local conferirem."""
        if cid is not None:
            item = self._canais.get(cid)
            if item is None:
                return None
            return {"estado": item["estado"],
                    "destino_host": item.get("destino_host"),
                    "destino_porta": item.get("destino_porta"),
                    "bytes_recebidos": item["bytes_recebidos"],
                    "bytes_na_buffer": len(item["buffer"]),
                    "motivo_fim": item["motivo_fim"]}
        return {cid: {"estado": item["estado"],
                      "destino_host": item.get("destino_host"),
                      "destino_porta": item.get("destino_porta"),
                      "bytes_recebidos": item["bytes_recebidos"],
                      "motivo_fim": item["motivo_fim"]}
                for cid, item in self._canais.items()}

    def fechar_todos(self):
        """Fim da sessão: tudo que estava aberto vira fechado."""
        for item in self._canais.values():
            if item["estado"] != "fechado":
                item["estado"] = "fechado"
                item["motivo_fim"] = "sessao_encerrada"
