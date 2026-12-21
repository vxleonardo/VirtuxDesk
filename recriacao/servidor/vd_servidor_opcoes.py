#!/usr/bin/env python3
"""Virtux Desk — opções de exibição da sessão no host (recriado).

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir das especificações branding/ESPEC-RECRIACAO-02-protocolo.md
(§5.2: o Misc é o canivete da sessão e traz qualidade de imagem e os
comandos menores de exibição; OptionMessage é a mensagem de opções da
sessão) e ESPEC-RECRIACAO-03-sessao-midia.md (§7: o que o usuário
controla na sessão é qualidade de imagem — automática, melhor,
equilibrada, rápida ou personalizada —, FPS personalizado de 1 a 120,
codec preferido e croma I444 quando disponível; FPS personalizado e
qualidade fixa têm precedência sobre a adaptação automática).

Por que este módulo existe: o ControladorQos já decidia taxa e FPS a
partir de sondas, mas nenhum tipo da sessão recebia o pedido do
controlador — mudar a qualidade no meio da sessão caía em
tipo_desconhecido nos dois núcleos. Este módulo é a fronteira desse
pedido no host.

Contrato do fio (protocolo interno da recriação):
- pedido do controlador: {"tipo": "opcoes", ...} com pelo menos um
  dos campos qualidade, fps, codec ou croma; campo desconhecido
  recusa o pedido inteiro, sem aplicar metade;
- resposta do host: {"tipo": "opcoes_estado", "opcoes": {...},
  "parametros": {...} ou None} — só sai depois que o backend aceitou
  e, havendo QoS ligado, depois que a escolha virou espectador dele;
  nunca sai um estado que não vale de verdade.

Regras:
- qualidade em ("automatica", "melhor", "equilibrada", "rapida",
  "personalizada"); fps inteiro (booleano não vale) de 1 a 120;
  codec em ("automatico", "VP8", "VP9", "AV1", "H264", "H265");
  croma em ("I420", "I444"), e I444 é recusado quando o codec
  efetivo (o do pedido ou o já vigente) é VP8 ou H264, que não
  sustentam I444 na negociação da ESPEC-03 §3;
- campo com cara de segredo em qualquer nível recusa sem tocar em
  backend nem QoS;
- backend que levanta, devolve falso ou não suporta recusa sem
  mudar o estado vigente;
- com QoS injetado, a escolha desta sessão entra como espectador:
  qualidade fixa e FPS personalizado limitam o codificador único
  pelo pior caso, como manda a ESPEC-03 §7; qualidade automática
  ou personalizada sem qualidade fixa devolve o espectador à
  adaptação (personalizada vale pelo FPS);
- encerrar a sessão tira o espectador do QoS e volta as escolhas
  pro padrão: opção de sessão morre com a sessão.
"""

_CAMPOS_SEGREDO = ("senha", "chave", "token", "segredo", "password",
                   "secret")
_CAMPOS = ("qualidade", "fps", "codec", "croma")
QUALIDADES = ("automatica", "melhor", "equilibrada", "rapida",
              "personalizada")
CODECS = ("automatico", "VP8", "VP9", "AV1", "H264", "H265")
CROMAS = ("I420", "I444")
_SEM_I444 = ("VP8", "H264")
PADRAO = {"qualidade": "automatica", "fps": None,
          "codec": "automatico", "croma": "I420"}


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


def validar_opcoes(msg, vigentes):
    """Valida o pedido contra as vigentes; devolve o novo dict ou None."""
    if not isinstance(msg, dict) or _tem_segredo(msg):
        return None
    if msg.get("tipo") != "opcoes":
        return None
    presentes = [c for c in _CAMPOS if c in msg]
    if not presentes:
        return None
    if any(c not in _CAMPOS and c != "tipo" for c in msg):
        return None
    novas = dict(vigentes)
    if "qualidade" in msg:
        if msg["qualidade"] not in QUALIDADES:
            return None
        novas["qualidade"] = msg["qualidade"]
    if "fps" in msg:
        fps = msg["fps"]
        if isinstance(fps, bool) or not isinstance(fps, int):
            return None
        if not (1 <= fps <= 120):
            return None
        novas["fps"] = fps
    if "codec" in msg:
        if msg["codec"] not in CODECS:
            return None
        novas["codec"] = msg["codec"]
    if "croma" in msg:
        if msg["croma"] not in CROMAS:
            return None
        novas["croma"] = msg["croma"]
    if novas["croma"] == "I444" and novas["codec"] in _SEM_I444:
        return None
    return novas


class BackendOpcoesSimulado:
    """Backend de referência: registra o pedido, não mexe em encoder."""

    suportado = True

    def __init__(self):
        self.chamadas = 0
        self.ultimas = None

    def aplicar(self, opcoes):
        self.chamadas += 1
        self.ultimas = dict(opcoes)
        return True


class OpcoesSessaoHost:
    """Opções de exibição vigentes de uma sessão no host."""

    def __init__(self, backend=None, qos=None, espectador="sessao"):
        self.backend = backend or BackendOpcoesSimulado()
        self.qos = qos
        self.espectador = str(espectador)
        self.opcoes = dict(PADRAO)
        self.pedidos = 0
        self.aceitos = 0
        self.recusas = 0

    @property
    def suportado(self):
        return bool(getattr(self.backend, "suportado", True))

    def _parametros(self):
        if self.qos is None:
            return None
        try:
            return self.qos.parametros()
        except Exception:
            return None

    def _resposta(self):
        return {"tipo": "opcoes_estado", "opcoes": dict(self.opcoes),
                "parametros": self._parametros()}

    def _aplicar_no_qos(self):
        if self.qos is None:
            return
        fixa = self.opcoes["qualidade"]
        fixa = fixa if fixa in ("melhor", "equilibrada", "rapida") else None
        self.qos.adicionar_espectador(
            self.espectador, fps_personalizado=self.opcoes["fps"],
            qualidade_fixa=fixa)

    def receber(self, msg):
        """Pedido do controlador; devolve [resposta] ou None."""
        novas = validar_opcoes(msg, self.opcoes)
        if novas is None:
            self.recusas += 1
            return None
        self.pedidos += 1
        if not self.suportado:
            self.recusas += 1
            return None
        try:
            ok = self.backend.aplicar(dict(novas))
        except Exception:
            ok = False
        if not ok:
            self.recusas += 1
            return None
        self.opcoes = novas
        try:
            self._aplicar_no_qos()
        except Exception:
            self.recusas += 1
            return None
        self.aceitos += 1
        return [self._resposta()]

    def ajustar_permissao(self, tem_permissao):
        """Opções de exibição não têm permissão própria na grade:
        são preferência de quem assiste (ESPEC-03 §7). Nada muda."""
        return []

    def encerrar_sessao(self):
        """Fim da sessão: espectador sai do QoS e tudo volta ao padrão."""
        if self.qos is not None:
            try:
                self.qos.remover_espectador(self.espectador)
            except Exception:
                pass
        self.opcoes = dict(PADRAO)
        return []

    def visao(self):
        """Resumo seguro pro gerenciador de conexões (sem segredos)."""
        return {"opcoes": dict(self.opcoes),
                "suportado": self.suportado,
                "parametros": self._parametros(),
                "pedidos": self.pedidos, "aceitos": self.aceitos,
                "recusas": self.recusas}
