#!/usr/bin/env python3
"""Virtux Desk — opções de exibição da sessão no lado controlador.

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir das especificações branding/ESPEC-RECRIACAO-02-protocolo.md
(§5.2: qualidade de imagem e opções viajam no Misc/OptionMessage da
sessão) e ESPEC-RECRIACAO-03-sessao-midia.md (§7: qualidade
automática, melhor, equilibrada, rápida ou personalizada, FPS
personalizado de 1 a 120, codec preferido e croma I444 quando
disponível).

É o espelho do controlador pra OpcoesSessaoHost do servidor
(recriacao/servidor/vd_servidor_opcoes.py), com a mesma validação:
- montar_pedido(...) valida localmente e devolve a mensagem pronta
  pro fio, ou None sem fingir que o pedido saiu;
- tratar(msg) consome {"tipo": "opcoes_estado", "opcoes": {...}}
  e só então as opções locais passam a valer — o estado confirmado
  é o que o host disse, nunca o que o controlador pediu;
- fechar a sessão volta o estado pra desconhecido (None), porque
  quem confirma é a próxima sessão.

Regras de falha fechada: resposta fora da forma (tipo errado,
opções com valor fora das faixas, campo desconhecido ou com cara
de segredo) é recusada e o estado não muda.
"""

_CAMPOS_SEGREDO = ("senha", "chave", "token", "segredo", "password",
                   "secret")
_CAMPOS = ("qualidade", "fps", "codec", "croma")
QUALIDADES = ("automatica", "melhor", "equilibrada", "rapida",
              "personalizada")
CODECS = ("automatico", "VP8", "VP9", "AV1", "H264", "H265")
CROMAS = ("I420", "I444")
_SEM_I444 = ("VP8", "H264")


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


def _opcoes_validas(opcoes):
    if not isinstance(opcoes, dict) or _tem_segredo(opcoes):
        return False
    if any(c not in _CAMPOS for c in opcoes):
        return False
    if set(opcoes) != set(_CAMPOS):
        return False
    if opcoes["qualidade"] not in QUALIDADES:
        return False
    fps = opcoes["fps"]
    if fps is not None and (isinstance(fps, bool)
                            or not isinstance(fps, int)
                            or not (1 <= fps <= 120)):
        return False
    if opcoes["codec"] not in CODECS:
        return False
    if opcoes["croma"] not in CROMAS:
        return False
    if opcoes["croma"] == "I444" and opcoes["codec"] in _SEM_I444:
        return False
    return True


class OpcoesRemotas:
    """Estado local (confirmado pelo host) das opções da sessão."""

    def __init__(self):
        self.opcoes = None  # None = host ainda não confirmou
        self.pedido_pendente = False
        self.confirmacoes = 0
        self.recusas = 0

    def montar_pedido(self, qualidade=None, fps=None, codec=None,
                      croma=None):
        """Pedido local validado; devolve a mensagem ou None."""
        msg = {"tipo": "opcoes"}
        if qualidade is not None:
            if qualidade not in QUALIDADES:
                self.recusas += 1
                return None
            msg["qualidade"] = qualidade
        if fps is not None:
            if isinstance(fps, bool) or not isinstance(fps, int) \
                    or not (1 <= fps <= 120):
                self.recusas += 1
                return None
            msg["fps"] = fps
        if codec is not None:
            if codec not in CODECS:
                self.recusas += 1
                return None
            msg["codec"] = codec
        if croma is not None:
            if croma not in CROMAS:
                self.recusas += 1
                return None
            msg["croma"] = croma
        if len(msg) == 1:
            self.recusas += 1
            return None
        base = self.opcoes or {"qualidade": "automatica", "fps": None,
                               "codec": "automatico", "croma": "I420"}
        efetivo = dict(base)
        for campo in _CAMPOS:
            if campo in msg:
                efetivo[campo] = msg[campo]
        if efetivo["croma"] == "I444" and efetivo["codec"] in _SEM_I444:
            self.recusas += 1
            return None
        self.pedido_pendente = True
        return msg

    def tratar(self, msg):
        """Resposta vinda do host; devolve {"ok": bool, ...}."""
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        if msg.get("tipo") != "opcoes_estado" \
                or not _opcoes_validas(msg.get("opcoes")):
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        self.opcoes = dict(msg["opcoes"])
        self.pedido_pendente = False
        self.confirmacoes += 1
        return {"ok": True, "evento": "confirmado",
                "opcoes": dict(self.opcoes)}

    def encerrar_sessao(self):
        """Sessão fechada: o estado confirmado deixa de valer."""
        self.opcoes = None
        self.pedido_pendente = False

    def visao(self):
        """Resumo seguro pra interface (sem segredos)."""
        return {"opcoes": (dict(self.opcoes) if self.opcoes else None),
                "pedido_pendente": self.pedido_pendente,
                "confirmacoes": self.confirmacoes,
                "recusas": self.recusas}
