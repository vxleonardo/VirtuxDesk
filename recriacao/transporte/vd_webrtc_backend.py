# -*- coding: utf-8 -*-
"""Backend WebRTC real do Virtux Desk (recriacao, metodo REA).

Codigo novo e original, escrito a partir da ESPEC-RECRIACAO-02 e da
documentacao publica do aiortc (RTCPeerConnection, RTCSessionDescription
e RTCIceCandidate, API em asyncio espelhando a W3C): liga uma biblioteca
WebRTC de verdade atras do backend injetavel de `vd_webrtc.py`, que ate
aqui so tinha o dry-run de sinalizacao.

A camada baixa e injetavel: um "par" com os metodos sincronos
criar_oferta()->str, criar_resposta(sdp)->str,
adicionar_candidato(linha)->None e fechar()->None. A fabrica padrao
tenta importar o aiortc e falha fechado com motivo claro: a API dele e
assincrona (corrotinas), entao plugar de verdade pede uma ponte
asyncio dedicada na maquina do prestador — sem ela, nada conecta por
acidente e a sinalizacao continua caindo pro relay pelo caminho normal.

Regras:
- SDP de saida e de entrada validados pelo proprio vd_webrtc
  (v=0 + fingerprint DTLS); candidato idem;
- campo com cara de segredo recusado antes de tocar na camada baixa;
- estatisticas simples (ofertas, respostas, candidatos, falhas);
- fechar e idempotente e descarta o par;
- este modulo nunca guarda chave, SDP depois do fechar, nem chama rede
  sozinho: quem cria o par e a fabrica injetada.
"""
from __future__ import annotations

from vd_webrtc import ErroWebRTC, validar_candidato, validar_sdp

__all__ = ["BackendWebRTCReal", "ErroBackendWebRTC", "fabrica_par_padrao"]


class ErroBackendWebRTC(Exception):
    pass


_CARA_SEGREDO = ("api_key", "apikey", "senha", "password", "token",
                 "secret", "chave_privada", "private_key", "bearer")


def _recusar_segredo(texto, campo):
    if isinstance(texto, str):
        baixo = texto.lower()
        for marca in _CARA_SEGREDO:
            if marca in baixo:
                raise ErroBackendWebRTC(f"{campo} com cara de segredo recusado")


def fabrica_par_padrao():
    """Fabrica padrao: falha fechado explicando o que falta.

    O aiortc existe e e a escolha natural em Python puro, mas a API
    dele e asyncio; ligar exige a ponte assincrona dedicada. Sem a
    fabrica injetada, este backend nao inventa conexao.
    """
    try:
        import aiortc  # noqa: F401
    except Exception:
        raise ErroBackendWebRTC(
            "biblioteca WebRTC (aiortc) nao instalada nesta maquina")
    raise ErroBackendWebRTC(
        "aiortc presente, mas a ponte asyncio dedicada ainda nao foi "
        "ligada; injete fabrica_par= com o par ja conduzido")


class BackendWebRTCReal:
    """Backend de vd_webrtc.TentativaWebRTC sobre um par real injetado."""

    def __init__(self, fabrica_par=None):
        self._fabrica = fabrica_par or fabrica_par_padrao
        self._par = None
        self._fechado = False
        self.ofertas = 0
        self.respostas = 0
        self.candidatos = 0
        self.falhas = 0

    # -- ciclo de vida -------------------------------------------------
    def _garantir_par(self):
        if self._fechado:
            raise ErroBackendWebRTC("backend ja fechado")
        if self._par is None:
            try:
                par = self._fabrica()
            except ErroBackendWebRTC:
                self.falhas += 1
                raise
            except Exception as exc:
                self.falhas += 1
                raise ErroBackendWebRTC(f"fabrica do par falhou: {exc}") from exc
            if par is None:
                self.falhas += 1
                raise ErroBackendWebRTC("fabrica do par devolveu None")
            self._par = par
        return self._par

    def fechar(self):
        if self._fechado:
            return
        self._fechado = True
        par, self._par = self._par, None
        if par is not None:
            fn = getattr(par, "fechar", None)
            if callable(fn):
                try:
                    fn()
                except Exception:
                    pass

    # -- contrato do backend de vd_webrtc ------------------------------
    def criar_oferta(self):
        par = self._garantir_par()
        fn = getattr(par, "criar_oferta", None)
        if not callable(fn):
            self.falhas += 1
            raise ErroBackendWebRTC("par sem criar_oferta")
        try:
            sdp = fn()
        except Exception as exc:
            self.falhas += 1
            raise ErroBackendWebRTC(f"criar_oferta falhou: {exc}") from exc
        try:
            validar_sdp(sdp, "offer")
        except ErroWebRTC as exc:
            self.falhas += 1
            raise ErroBackendWebRTC(str(exc)) from exc
        self.ofertas += 1
        return sdp

    def criar_resposta(self, sdp_remoto):
        _recusar_segredo(sdp_remoto, "sdp_remoto")
        try:
            validar_sdp(sdp_remoto, "offer")
        except ErroWebRTC as exc:
            raise ErroBackendWebRTC(str(exc)) from exc
        par = self._garantir_par()
        fn = getattr(par, "criar_resposta", None)
        if not callable(fn):
            self.falhas += 1
            raise ErroBackendWebRTC("par sem criar_resposta")
        try:
            sdp = fn(sdp_remoto)
        except Exception as exc:
            self.falhas += 1
            raise ErroBackendWebRTC(f"criar_resposta falhou: {exc}") from exc
        try:
            validar_sdp(sdp, "answer")
        except ErroWebRTC as exc:
            self.falhas += 1
            raise ErroBackendWebRTC(str(exc)) from exc
        self.respostas += 1
        return sdp

    def adicionar_candidato(self, linha):
        _recusar_segredo(linha, "candidato")
        try:
            validar_candidato(linha)
        except ErroWebRTC as exc:
            raise ErroBackendWebRTC(str(exc)) from exc
        par = self._garantir_par()
        fn = getattr(par, "adicionar_candidato", None)
        if not callable(fn):
            self.falhas += 1
            raise ErroBackendWebRTC("par sem adicionar_candidato")
        try:
            fn(linha)
        except Exception as exc:
            self.falhas += 1
            raise ErroBackendWebRTC(f"adicionar_candidato falhou: {exc}") from exc
        self.candidatos += 1

    # -- visao -----------------------------------------------------------
    def visao(self):
        return {
            "pronto": self._par is not None and not self._fechado,
            "fechado": self._fechado,
            "ofertas": self.ofertas,
            "respostas": self.respostas,
            "candidatos": self.candidatos,
            "falhas": self.falhas,
        }
