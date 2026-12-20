"""Troca de chaves do canal de sinalizacao (ESPEC-02 secao 6.3).

Codigo novo e original (metodo REA), sobre as primitivas de vd_nacl.
O desenho e o da especificacao:

1. Oferta: ao abrir a conexao TCP, o servidor gera um par efemero
   Curve25519 so pra conexao e envia um KeyExchange cuja keys[0] e o
   blob KxParams ASSINADO: assinatura Ed25519 de longo prazo do
   servidor (64 bytes) || conteudo. No caso base o conteudo e a
   efemera em claro (32 bytes; blob de 96) e a versao e 0; com versao
   ou campos extras, o conteudo e o KxParams serializado como
   protobuf (leituras fixadas no registro da frente de cripto da
   ESPEC-02, incluindo a do prefixo de dominio: sem prefixo, os bytes
   assinados sao exatamente os do conteudo).
2. O cliente confere a assinatura com a chave publica do servidor
   ANTES de usar qualquer campo. Assinatura invalida com chave
   configurada = recusar (nada de degradar em silencio).
3. Resposta: o cliente gera a efemera dele e a chave simetrica
   aleatoria de 32 bytes, e responde KeyExchange com keys[0] =
   efemera dele e keys[1] = a simetrica selada em NaCl box pra
   efemera do servidor (nonce de 24 zeros, caixa de 48 bytes).
4. Fluxo: secretbox com a regra de nonce da secao 6.2. Na versao 1 a
   chave e dividida por direcao (BLAKE2b chaveado, vd_nacl); a versao
   que vale e a de dentro do blob assinado, nunca a de um campo solto
   — por isso concluir_oferta() decide pela versao da OFERTA que o
   servidor fez, e responder_oferta() recusa oferta maior que a maior
   versao suportada pelo cliente.
5/6. O filtro de KeyExchange intercalado e a degradacao em claro sao
   dos lacos de leitura de quem consome este modulo (cliente e
   servidor de encontro), nao daqui: aqui so mora a troca em si.

Este modulo nao sabe de socket nem de enquadramento: trabalha com os
dicts do envelope (vd_codificacao) e devolve o fluxo pronto.
"""

from __future__ import annotations

import importlib.util
import os
import pathlib
from dataclasses import dataclass, field


def _carregar(nome, *caminhos):
    try:
        return __import__(nome)
    except ImportError:
        pass
    for caminho in caminhos:
        if caminho.is_file():
            spec = importlib.util.spec_from_file_location(nome, caminho)
            modulo = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(modulo)
            return modulo
    raise ImportError(nome)


_AQUI = pathlib.Path(__file__).resolve().parent
_nacl = _carregar("vd_nacl", _AQUI / "vd_nacl.py")
_cod = _carregar("vd_codificacao", _AQUI / "vd_codificacao.py")
_ident = _carregar("vd_identidade",
                   _AQUI.parent / "fundacao" / "vd_identidade.py")

ErroNacl = _nacl.ErroNacl
FluxoSecretbox = _nacl.FluxoSecretbox
NONCE_ZERO_24 = _nacl.NONCE_ZERO_24
Identidade = _ident.Identidade

VERSAO_MAXIMA = 1


class ErroSinalizacao(ValueError):
    """A troca de chaves da sinalizacao falhou (falha fechada)."""


# ------------------------------------------------------------- oferta

@dataclass
class EstadoOferta:
    """Lado do servidor: guarda a efemera privada ate a resposta."""

    versao: int = 0
    _privada: bytes = field(default=b"", repr=False)
    _publica: bytes = field(default=b"", repr=False)

    def encerrar(self) -> None:
        self._privada = b""


def gerar_oferta(identidade_servidor, kx_versao: int = 0,
                 aleatorio=os.urandom):
    """Monta a oferta do servidor: devolve (EstadoOferta, KeyExchange).

    identidade_servidor e a Identidade (fundacao) de longo prazo do
    servidor: e a chave dela que assina o blob.
    """
    if not 0 <= int(kx_versao) <= VERSAO_MAXIMA:
        raise ErroSinalizacao("versao de troca fora das implementadas")
    privada, publica = _nacl.gerar_par_x25519(aleatorio)
    if int(kx_versao) == 0:
        conteudo = publica
    else:
        conteudo = _cod.codificar(
            "KxParams", {"pk": publica, "version": int(kx_versao)})
    blob = identidade_servidor.assinar(conteudo) + conteudo
    estado = EstadoOferta(versao=int(kx_versao), _privada=privada,
                          _publica=publica)
    mensagem = {"tipo": "KeyExchange", "keys": [blob],
                "version": int(kx_versao)}
    return estado, mensagem


def abrir_oferta(mensagem: dict, chave_publica_servidor: bytes):
    """Confere a oferta e devolve (efemera do servidor, versao).

    Levanta ErroSinalizacao pra qualquer desvio: nao e KeyExchange,
    blob curto, assinatura que nao confere ou conteudo ilegivel.
    """
    if not isinstance(mensagem, dict) \
            or mensagem.get("tipo") != "KeyExchange":
        raise ErroSinalizacao("a oferta nao e um KeyExchange")
    chaves = mensagem.get("keys") or []
    if not chaves:
        raise ErroSinalizacao("a oferta veio sem o blob assinado")
    blob = bytes(chaves[0])
    if len(blob) <= 64:
        raise ErroSinalizacao("blob da oferta curto demais")
    assinatura, conteudo = blob[:64], blob[64:]
    if not Identidade.verificar(bytes(chave_publica_servidor),
                                conteudo, assinatura):
        raise ErroSinalizacao("a assinatura da oferta nao confere")
    if len(conteudo) == 32:
        return conteudo, 0
    try:
        valores = _cod.decodificar("KxParams", conteudo)
    except Exception as exc:
        raise ErroSinalizacao("o conteudo da oferta nao decodifica") \
            from exc
    publica = valores.get("pk") or b""
    if len(publica) != 32:
        raise ErroSinalizacao("a oferta nao traz efemera valida")
    return bytes(publica), int(valores.get("version") or 0)


# ------------------------------------------------------------ resposta

@dataclass
class EstadoResposta:
    """Lado do cliente: o fluxo pronto e a impressao da troca."""

    versao: int = 0
    fluxo: object = None
    _chave_base: bytes = field(default=b"", repr=False)

    def encerrar(self) -> None:
        if self.fluxo is not None:
            self.fluxo.encerrar()
            self.fluxo = None
        self._chave_base = b""


def responder_oferta(efemera_servidor: bytes, versao_ofertada: int,
                     kx_versao_suportada: int = VERSAO_MAXIMA,
                     aleatorio=os.urandom):
    """Monta a resposta do cliente: devolve (EstadoResposta, KeyExchange).

    A versao negociada e a ofertada (a de dentro do blob assinado);
    oferta maior que a suportada aqui e recusada.
    """
    versao = int(versao_ofertada)
    if versao < 0 or versao > int(kx_versao_suportada) \
            or versao > VERSAO_MAXIMA:
        raise ErroSinalizacao("versao de troca ofertada nao suportada")
    if len(efemera_servidor) != 32:
        raise ErroSinalizacao("efemera do servidor fora do tamanho")
    privada, publica = _nacl.gerar_par_x25519(aleatorio)
    chave = aleatorio(32)
    try:
        selada = _nacl.box_lacrar(privada, bytes(efemera_servidor),
                                  NONCE_ZERO_24, chave)
    except ErroNacl as exc:
        raise ErroSinalizacao("nao deu pra selar a chave pro servidor") \
            from exc
    fluxo = _fluxo(versao, chave, publica, bytes(efemera_servidor),
                   sou_cliente=True)
    estado = EstadoResposta(versao=versao, fluxo=fluxo,
                            _chave_base=chave)
    mensagem = {"tipo": "KeyExchange", "keys": [publica, selada],
                "version": versao}
    return estado, mensagem


def concluir_oferta(estado: EstadoOferta, mensagem: dict):
    """Lado do servidor: abre a caixa da resposta e devolve o fluxo.

    A versao do fluxo e a da oferta (estado.versao); o campo solto da
    resposta nao manda em nada (secao 6.3 item 4).
    """
    if not isinstance(mensagem, dict) \
            or mensagem.get("tipo") != "KeyExchange":
        raise ErroSinalizacao("a resposta nao e um KeyExchange")
    chaves = mensagem.get("keys") or []
    if len(chaves) < 2:
        raise ErroSinalizacao("a resposta veio incompleta")
    publica_cliente, selada = bytes(chaves[0]), bytes(chaves[1])
    if len(publica_cliente) != 32:
        raise ErroSinalizacao("efemera do cliente fora do tamanho")
    try:
        chave = _nacl.box_abrir(estado._privada, publica_cliente,
                                NONCE_ZERO_24, selada)
    except ErroNacl as exc:
        raise ErroSinalizacao("a caixa da resposta nao abriu") from exc
    if len(chave) != 32:
        raise ErroSinalizacao("chave simetrica fora do tamanho")
    fluxo = _fluxo(estado.versao, chave, publica_cliente,
                   estado._publica, sou_cliente=False)
    estado.encerrar()
    return fluxo


def _fluxo(versao, chave_base, efemera_cliente, efemera_servidor,
           sou_cliente):
    if int(versao) >= 1:
        ida, volta = _nacl.dividir_chaves_kx1(
            chave_base, efemera_cliente, efemera_servidor)
        if sou_cliente:
            return FluxoSecretbox(ida, volta)
        return FluxoSecretbox(volta, ida)
    return FluxoSecretbox(chave_base, chave_base)


def eh_mensagem_de_troca(mensagem) -> bool:
    """True pra KeyExchange/KxParams: o filtro da secao 6.3 item 5."""
    return isinstance(mensagem, dict) \
        and mensagem.get("tipo") in ("KeyExchange", "KxParams")
