# -*- coding: utf-8 -*-
"""Ponte asyncio do WebRTC do Virtux Desk (recriacao, metodo REA).

Codigo novo e original, escrito a partir da ESPEC-RECRIACAO-02 e da
documentacao publica do aiortc: a biblioteca WebRTC em Python puro e
assincrona (corrotinas em asyncio), enquanto o contrato do backend de
`vd_webrtc_backend.py` e sincrono (criar_oferta/criar_resposta/
adicionar_candidato/fechar). Esta ponte e a peca que faltava entre os
dois mundos:

- um fio dedicado roda o laco de eventos (asyncio) so desta conexao;
- cada chamada sincrona entrega a corrotina pro laco e espera o
  resultado com prazo (padrao 30 s); estourou, falha fechado e a
  corrotina e cancelada;
- o par assincrono nasce de uma fabrica injetavel: em producao, a
  fabrica padrao importa o aiortc e monta o RTCPeerConnection; sem a
  biblioteca instalada, falha fechado com motivo claro e nada
  conecta por acidente;
- candidato ICE de texto ("candidate:...") e convertido pro objeto
  da biblioteca por um conversor injetavel; o padrao usa o parser
  publico do proprio aiortc quando ele existe;
- segredo recusado antes de qualquer chamada assincrona;
- fechar e idempotente: fecha o par no laco, para o laco e junta o
  fio; depois de fechado, toda chamada falha fechado.
"""
from __future__ import annotations

import asyncio
import threading

__all__ = ["PonteAiortc", "ParAiortc", "ErroPonteAiortc",
           "fabrica_par_aiortc", "converter_candidato_padrao"]

PRAZO_PADRAO_S = 30.0

_CARA_SEGREDO = ("api_key", "apikey", "senha", "password", "token",
                 "secret", "chave_privada", "private_key", "bearer")


class ErroPonteAiortc(Exception):
    pass


def _recusar_segredo(texto, campo):
    if isinstance(texto, str):
        baixo = texto.lower()
        for marca in _CARA_SEGREDO:
            if marca in baixo:
                raise ErroPonteAiortc(f"{campo} com cara de segredo recusado")


def converter_candidato_padrao(linha):
    """Converte a linha 'candidate:...' pro objeto da biblioteca.

    Usa o parser publico do aiortc (sdp.candidate_from_sdp) quando a
    biblioteca esta presente; sem ela, falha fechado. Quem injeta um
    par de outra biblioteca injeta tambem o conversor.
    """
    try:
        from aiortc.sdp import candidate_from_sdp
    except Exception as exc:
        raise ErroPonteAiortc(
            "sem conversor de candidato: aiortc nao instalado") from exc
    corpo = linha[len("candidate:"):] if linha.startswith("candidate:") else linha
    try:
        cand = candidate_from_sdp(corpo)
    except Exception as exc:
        raise ErroPonteAiortc(f"candidato nao convertido: {exc}") from exc
    if cand is None:
        raise ErroPonteAiortc("candidato nao convertido")
    cand.sdpMid = "0"
    cand.sdpMLineIndex = 0
    return cand


class PonteAiortc:
    """Um laco asyncio dedicado, num fio proprio, com chamadas sincronas."""

    def __init__(self, prazo_s=PRAZO_PADRAO_S):
        if not (1.0 <= float(prazo_s) <= 300.0):
            raise ErroPonteAiortc("prazo da ponte fora da faixa (1 a 300 s)")
        self._prazo = float(prazo_s)
        self._laco = asyncio.new_event_loop()
        self._pronto = threading.Event()
        self._fechado = False
        self._trava = threading.Lock()
        self.chamadas = 0
        self.falhas = 0
        self._fio = threading.Thread(target=self._rodar, daemon=True,
                                     name="vd-webrtc-aiortc")
        self._fio.start()
        if not self._pronto.wait(timeout=5.0):
            raise ErroPonteAiortc("o laco da ponte nao subiu")

    def _rodar(self):
        asyncio.set_event_loop(self._laco)
        self._pronto.set()
        try:
            self._laco.run_forever()
        finally:
            try:
                self._laco.close()
            except Exception:
                pass

    def executar(self, corrotina_factory, descricao="chamada"):
        """Roda uma corrotina (criada pela factory no fio chamador nao:
        a factory e chamada aqui so pra montar a corrotina) e espera."""
        with self._trava:
            if self._fechado:
                raise ErroPonteAiortc("ponte ja fechada")
            try:
                coro = corrotina_factory()
            except Exception as exc:
                self.falhas += 1
                raise ErroPonteAiortc(f"{descricao}: fabrica falhou: {exc}") from exc
            futuro = asyncio.run_coroutine_threadsafe(coro, self._laco)
            try:
                resultado = futuro.result(timeout=self._prazo)
            except Exception as exc:
                futuro.cancel()
                self.falhas += 1
                raise ErroPonteAiortc(
                    f"{descricao} falhou ou estourou o prazo: {exc}") from exc
            self.chamadas += 1
            return resultado

    def fechar(self):
        with self._trava:
            if self._fechado:
                return
            self._fechado = True
        try:
            self._laco.call_soon_threadsafe(self._laco.stop)
        except Exception:
            pass
        self._fio.join(timeout=5.0)

    def visao(self):
        return {"fechado": self._fechado, "chamadas": self.chamadas,
                "falhas": self.falhas, "prazo_s": self._prazo}


class ParAiortc:
    """Par sincrono no contrato de vd_webrtc_backend sobre um par asyncio.

    O par assincrono precisa de: createOffer(), createAnswer(),
    setLocalDescription(desc), setRemoteDescription(desc),
    addIceCandidate(cand) e close() como corrotinas, atributos
    localDescription com .sdp, e uma fabrica de descricao
    descricao(tipo, sdp) devolvendo o objeto de descricao da
    biblioteca. Tudo injetavel pra teste e pra outra biblioteca.
    """

    def __init__(self, par_async, ponte=None, descricao_factory=None,
                 conversor_candidato=None):
        if par_async is None:
            raise ErroPonteAiortc("par assincrono vazio")
        if descricao_factory is None or not callable(descricao_factory):
            raise ErroPonteAiortc("fabrica de descricao obrigatoria")
        self._par = par_async
        self._ponte = ponte or PonteAiortc()
        self._descricao = descricao_factory
        self._conversor = conversor_candidato or converter_candidato_padrao
        self._fechado = False

    # -- contrato sincrono --------------------------------------------
    def criar_oferta(self):
        if self._fechado:
            raise ErroPonteAiortc("par ja fechado")

        async def _fluxo():
            oferta = await self._par.createOffer()
            await self._par.setLocalDescription(oferta)
            return self._par.localDescription.sdp

        return self._ponte.executar(_fluxo, "criar_oferta")

    def criar_resposta(self, sdp_remoto):
        _recusar_segredo(sdp_remoto, "sdp_remoto")
        if self._fechado:
            raise ErroPonteAiortc("par ja fechado")

        async def _fluxo():
            await self._par.setRemoteDescription(
                self._descricao("offer", sdp_remoto))
            resposta = await self._par.createAnswer()
            await self._par.setLocalDescription(resposta)
            return self._par.localDescription.sdp

        return self._ponte.executar(_fluxo, "criar_resposta")

    def adicionar_candidato(self, linha):
        _recusar_segredo(linha, "candidato")
        if self._fechado:
            raise ErroPonteAiortc("par ja fechado")
        try:
            cand = self._conversor(linha)
        except ErroPonteAiortc:
            raise
        except Exception as exc:
            raise ErroPonteAiortc(f"candidato nao convertido: {exc}") from exc

        async def _fluxo():
            await self._par.addIceCandidate(cand)

        self._ponte.executar(_fluxo, "adicionar_candidato")

    def fechar(self):
        if self._fechado:
            return
        self._fechado = True
        try:
            async def _fluxo():
                await self._par.close()
            self._ponte.executar(_fluxo, "fechar")
        except ErroPonteAiortc:
            pass
        finally:
            self._ponte.fechar()
            self._par = None


def fabrica_par_aiortc(ponte=None):
    """Fabrica padrao pro BackendWebRTCReal: monta o par via aiortc.

    Sem o aiortc instalado, falha fechado com o motivo. Com ele, cria
    o RTCPeerConnection no laco da ponte e devolve o ParAiortc.
    """
    try:
        from aiortc import RTCPeerConnection, RTCSessionDescription
    except Exception as exc:
        raise ErroPonteAiortc(
            "biblioteca WebRTC (aiortc) nao instalada nesta maquina") from exc
    ponte = ponte or PonteAiortc()
    caixa = {}

    async def _criar():
        caixa["par"] = RTCPeerConnection()
        return caixa["par"]

    ponte.executar(_criar, "criar par")
    return ParAiortc(caixa["par"], ponte=ponte,
                     descricao_factory=lambda tipo, sdp: RTCSessionDescription(
                         sdp=sdp, type=tipo))
