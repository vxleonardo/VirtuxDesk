# -*- coding: utf-8 -*-
"""Sinalizacao WebRTC do Virtux Desk (recriacao, metodo REA).

Codigo novo e original, escrito a partir da ESPEC-RECRIACAO-02: o WebRTC
entra como mais um corredor na corrida de transportes, ao lado do TCP
direto, do UDP e do relay. Este modulo cuida SO da sinalizacao e da
politica: oferta/resposta SDP e candidatos ICE trocados pelo canal de
sinalizacao que ja existe (o enquadrado), com backend injetavel.

Ele nao abre RTCPeerConnection de verdade, nao captura midia e nao fala
na rede sozinho: quem tem a biblioteca WebRTC pluga atras do backend.
Sem backend, o padrao apenas registra as mensagens (dry-run de
sinalizacao), entao nada conecta por acidente.

Regras:
- um lado oferece, o outro responde; oferta duplicada ou resposta sem
  oferta falha fechado;
- SDP precisa comecar com "v=0" e trazer fingerprint DTLS (a=fingerprint:);
- candidatos ICE sao validados (linha "candidate:"), deduplicados e
  ordenados pela preferencia host > srflx > prflx > relay;
- fim dos candidatos ("fim_de_candidatos") e marco explicito;
- prazo de negociacao (padrao 20 s): estourou, a tentativa cai e o
  chamador pode cair pro relay pelo caminho normal;
- reinicio ICE uma vez por tentativa (rede trocou), depois falha;
- fechar descarta SDP e candidatos; nada de segredo vive aqui.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

PRAZO_PADRAO_S = 20.0
TETO_SDP = 65536
TETO_CANDIDATOS = 64
TIPOS_CANDIDATO = ("host", "srflx", "prflx", "relay")
_PREF = {t: i for i, t in enumerate(TIPOS_CANDIDATO)}


class ErroWebRTC(Exception):
    pass


def _agora():
    return time.monotonic()


def validar_sdp(sdp, tipo):
    if tipo not in ("offer", "answer"):
        raise ErroWebRTC("tipo de descricao invalido")
    if not isinstance(sdp, str) or not sdp.startswith("v=0"):
        raise ErroWebRTC("SDP invalido: precisa comecar com v=0")
    if len(sdp) > TETO_SDP:
        raise ErroWebRTC("SDP grande demais")
    if "a=fingerprint:" not in sdp:
        raise ErroWebRTC("SDP sem fingerprint DTLS")
    return sdp


def validar_candidato(linha):
    if not isinstance(linha, str) or not linha.startswith("candidate:"):
        raise ErroWebRTC("candidato ICE invalido")
    partes = linha.split()
    tipo = None
    for i, p in enumerate(partes):
        if p == "typ" and i + 1 < len(partes):
            tipo = partes[i + 1]
    if tipo not in TIPOS_CANDIDATO:
        raise ErroWebRTC("candidato ICE sem tipo valido (typ host/srflx/prflx/relay)")
    return tipo


@dataclass
class TentativaWebRTC:
    """Uma negociacao WebRTC entre este aparelho e um par."""

    papel: str = "oferente"  # oferente | respondente
    estado: str = "ociosa"  # ociosa|oferecida|respondida|conectada|falhou|fechada
    sdp_local: str = ""
    sdp_remoto: str = ""
    candidatos_locais: list = field(default_factory=list)
    candidatos_remotos: list = field(default_factory=list)
    fim_candidatos_remoto: bool = False
    reinicios_ice: int = 0
    motivo_falha: str = ""
    _inicio: float = 0.0
    _backend: object = None
    _relogio: object = _agora

    def __post_init__(self):
        if self.papel not in ("oferente", "respondente"):
            raise ErroWebRTC("papel invalido")

    # -- backend ------------------------------------------------------
    def ligar_backend(self, backend):
        """backend: objeto com criar_oferta()->str, criar_resposta(sdp)->str,
        adicionar_candidato(linha)->None (todos opcionais)."""
        self._backend = backend

    def _chamar(self, nome, *args):
        fn = getattr(self._backend, nome, None) if self._backend else None
        return fn(*args) if callable(fn) else None

    # -- fluxo --------------------------------------------------------
    def oferecer(self, sdp=None):
        if self.estado != "ociosa" or self.papel != "oferente":
            raise ErroWebRTC("oferta fora de hora")
        if sdp is None:
            sdp = self._chamar("criar_oferta")
        if sdp is None:
            raise ErroWebRTC("sem backend pra criar a oferta")
        self.sdp_local = validar_sdp(sdp, "offer")
        self.estado = "oferecida"
        self._inicio = self._relogio()
        return {"tipo": "webrtc_oferta", "sdp": self.sdp_local}

    def receber_oferta(self, sdp):
        if self.estado != "ociosa" or self.papel != "respondente":
            raise ErroWebRTC("oferta recebida fora de hora")
        self.sdp_remoto = validar_sdp(sdp, "offer")
        self.estado = "oferecida"
        self._inicio = self._relogio()

    def responder(self, sdp=None):
        if self.estado != "oferecida" or self.papel != "respondente":
            raise ErroWebRTC("resposta fora de hora")
        if sdp is None:
            sdp = self._chamar("criar_resposta", self.sdp_remoto)
        if sdp is None:
            raise ErroWebRTC("sem backend pra criar a resposta")
        self.sdp_local = validar_sdp(sdp, "answer")
        self.estado = "respondida"
        return {"tipo": "webrtc_resposta", "sdp": self.sdp_local}

    def receber_resposta(self, sdp):
        if self.estado != "oferecida" or self.papel != "oferente":
            raise ErroWebRTC("resposta recebida fora de hora")
        self.sdp_remoto = validar_sdp(sdp, "answer")
        self.estado = "respondida"

    def adicionar_candidato_local(self, linha):
        validar_candidato(linha)
        if linha not in self.candidatos_locais:
            if len(self.candidatos_locais) >= TETO_CANDIDATOS:
                raise ErroWebRTC("candidatos demais")
            self.candidatos_locais.append(linha)
        return {"tipo": "webrtc_candidato", "candidato": linha}

    def receber_candidato(self, linha):
        if self.estado in ("falhou", "fechada", "conectada"):
            raise ErroWebRTC("candidato depois do fim da negociacao")
        validar_candidato(linha)
        if linha not in self.candidatos_remotos:
            if len(self.candidatos_remotos) >= TETO_CANDIDATOS:
                raise ErroWebRTC("candidatos demais")
            self.candidatos_remotos.append(linha)
            self._chamar("adicionar_candidato", linha)

    def fim_de_candidatos(self):
        self.fim_candidatos_remoto = True

    def candidatos_remotos_ordenados(self):
        return sorted(self.candidatos_remotos,
                      key=lambda l: _PREF[validar_candidato(l)])

    def informar_conectado(self):
        if self.estado not in ("oferecida", "respondida"):
            raise ErroWebRTC("conexao fora de hora")
        self.estado = "conectada"

    def reiniciar_ice(self):
        if self.estado not in ("oferecida", "respondida", "conectada"):
            raise ErroWebRTC("reinicio ICE fora de hora")
        if self.reinicios_ice >= 1:
            self.falhar("segundo reinicio ICE na mesma tentativa")
            raise ErroWebRTC("segundo reinicio ICE na mesma tentativa")
        self.reinicios_ice += 1
        self.estado = "oferecida" if self.papel == "oferente" else self.estado
        self._inicio = self._relogio()

    def verificar_prazo(self, prazo_s=PRAZO_PADRAO_S):
        if self.estado in ("oferecida", "respondida") and self._inicio:
            if self._relogio() - self._inicio > prazo_s:
                self.falhar("prazo de negociacao estourado")
                return False
        return self.estado != "falhou"

    def falhar(self, motivo):
        self.estado = "falhou"
        self.motivo_falha = str(motivo)[:200]

    def fechar(self):
        self.estado = "fechada"
        self.sdp_local = self.sdp_remoto = ""
        self.candidatos_locais.clear()
        self.candidatos_remotos.clear()

    def visao(self):
        return {
            "papel": self.papel, "estado": self.estado,
            "candidatos_locais": len(self.candidatos_locais),
            "candidatos_remotos": len(self.candidatos_remotos),
            "fim_candidatos_remoto": self.fim_candidatos_remoto,
            "reinicios_ice": self.reinicios_ice,
            "motivo_falha": self.motivo_falha,
            "deve_cair_pro_relay": self.estado == "falhou",
        }
