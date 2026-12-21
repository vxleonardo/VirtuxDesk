#!/usr/bin/env python3
"""Virtux Desk — gravação automática do host no lado controlador.

Código novo e original, em Python puro (biblioteca padrão), escrito
a partir das especificações branding/ESPEC-RECRIACAO-03-sessao-midia.md
(§7: "gravação automática de sessões recebidas (lado host)", com o
host permitindo ou não pela permissão `gravacao`) e
branding/ESPEC-RECRIACAO-02-protocolo.md (§5.2: gravação entre os
comandos Misc da sessão).

É o espelho do controlador pra GravacaoHost do servidor
(recriacao/servidor/vd_servidor_gravacao.py): a gravação é política
do aparelho — o controlador não pede, não liga e não desliga; ele
só fica sabendo, pelo aviso gravacao_host_estado, que o host está
gravando a sessão (e com quais totais ela parou). Sem esse aviso,
quem está sendo atendido não tinha como saber que a sessão estava
sendo gravada no aparelho.

- tratar(msg) consome {"tipo": "gravacao_host_estado", ...} e só
  então o estado local muda: gravando, codec e totais só valem com
  o aviso do host, na forma exata;
- aviso de parada carrega pacotes e bytes finais; aviso de início
  não carrega totais;
- fechar a sessão marca o estado como encerrado: os últimos
  totais confirmados ficam, mas nada segue "gravando".

Regras de falha fechada: aviso fora da forma (tipo errado,
gravando não booleano, codec fora da negociação, totais não
inteiros ou negativos) ou com campo de cara de segredo ou campo
desconhecido é recusado e o estado não muda. A visão só traz o
estado confirmado e contadores — nenhum dado de quadro existe
neste lado.
"""

_CAMPOS_SEGREDO = ("senha", "chave", "token", "segredo", "password",
                   "secret")

_CAMPOS_AVISO = ("tipo", "gravando", "automatica", "codec",
                 "pacotes", "bytes")

_CODECS = ("VP8", "VP9", "AV1", "H264", "H265", "CRU")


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


def _total_valido(valor):
    return isinstance(valor, int) and not isinstance(valor, bool) \
        and valor >= 0


class GravacaoHostRemota:
    """Estado da gravação automática do host, no lado controlador."""

    def __init__(self):
        self.gravando = False
        self.automatica = None
        self.codec = None
        self.pacotes = 0
        self.bytes_gravados = 0
        self.avisos = 0
        self.recusas = 0
        self.encerrada = False

    def tratar(self, msg):
        """Aviso vindo do host; devolve {"ok": bool, ...}."""
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        if any(campo not in _CAMPOS_AVISO for campo in msg) \
                or msg.get("tipo") != "gravacao_host_estado" \
                or not isinstance(msg.get("gravando"), bool) \
                or not isinstance(msg.get("automatica"), bool) \
                or msg.get("codec") not in _CODECS:
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        gravando = msg["gravando"]
        if gravando:
            if "pacotes" in msg or "bytes" in msg:
                self.recusas += 1
                return {"ok": False, "motivo": "forma_invalida"}
        else:
            if not _total_valido(msg.get("pacotes")) \
                    or not _total_valido(msg.get("bytes")):
                self.recusas += 1
                return {"ok": False, "motivo": "forma_invalida"}
        self.gravando = gravando
        self.automatica = msg["automatica"]
        self.codec = msg["codec"]
        self.encerrada = False
        if not gravando:
            self.pacotes = msg["pacotes"]
            self.bytes_gravados = msg["bytes"]
        self.avisos += 1
        return {"ok": True, "evento": "confirmado",
                "gravando": gravando, "codec": self.codec}

    def encerrar_sessao(self):
        """Sessão fechada: nada segue gravando; os últimos totais
        confirmados ficam registrados."""
        self.gravando = False
        self.encerrada = True

    def visao(self):
        """Resumo seguro pra interface: só o estado confirmado."""
        return {"gravando": self.gravando,
                "automatica": self.automatica,
                "codec": self.codec,
                "pacotes": self.pacotes,
                "bytes": self.bytes_gravados,
                "avisos": self.avisos,
                "recusas": self.recusas,
                "encerrada": self.encerrada}
