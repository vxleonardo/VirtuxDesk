# -*- coding: utf-8 -*-
"""Ligação da raiz do cliente à Ed25519 da fundação e ao aperto de mão.

Código novo e original, escrito a partir da ESPEC-RECRIACAO-02 §6 e
da auditoria da frente de cripto registrada no progresso do ciclo:

- o emissor existe no servidor (`vd_servidor_assinatura`:
  `AssinaturaVinculo` assina o vínculo ID + uuid + chave pública com
  a raiz do servidor, com assinar/verificar injetáveis);
- o conferente do cliente existe no transporte (`vd_raiz_cliente`:
  `RaizCliente` confere o vínculo contra a chave pública da raiz
  embutida e oferece `verificador()` no contrato exato que o aperto
  de mão de sessão pede — callable(bytes) -> {id, chave_publica} ou
  None);
- o aperto de mão existe (`vd_cripto_sessao.ApertoDeMao`, com
  `verificador=` injetável, e o `ClienteSessaoTcp` já aceita
  `aperto=` pronto com o verificador do vínculo).

O que NÃO existia — a lacuna desta rodada: nenhum consumidor ligava
as três pontas. A `RaizCliente` nascia sempre sem `verificar` (a
conferência morria em `verificador_nao_configurado`), porque ninguém
amarrrava a chave embutida à verificação Ed25519 real da fundação
(`Identidade.verificar`), e nenhuma fábrica montava o aperto de mão
do cliente com esse verificador. Na prática o módulo da raiz era
código sem consumidor: a sessão cifrada do cliente não tinha como
nascer conferindo vínculo de verdade.

Este módulo é essa ligação, sem regra nova de cripto:

- `decodificar_chave_raiz(valor)`: a chave pública da raiz chega
  como texto da montagem do programa — aceita base64/base64url (com
  ou sem preenchimento) ou hexadecimal, e só vale se decodificar
  pra exatamente 32 bytes; qualquer outra coisa é ValueError na
  montagem, nunca conferência frouxa depois.
- `verificar_com_raiz(chave)`: devolve o callable
  (mensagem, assinatura) -> bool amarrado àquela chave, usando a
  Ed25519 pura da fundação (`Identidade.verificar`, que já devolve
  False sem exceção pra qualquer problema).
- `criar_raiz(chave_publica_raiz=None, agora=None)`: monta a
  `RaizCliente` já com o verificador real. Sem chave (nem a passada
  nem a constante embutida) levanta ValueError("raiz_nao_embutida")
  na montagem — cliente sem raiz não monta aperto, em vez de
  descobrir isso no meio da sessão.
- `criar_verificador(...)`: o callable pronto pro aperto de mão.
- `criar_aperto(meu_id, ...)`: devolve um `ApertoDeMao` de
  `vd_cripto_sessao` já com esse verificador — é o `aperto=` que o
  `ClienteSessaoTcp` espera pra sessão nascer lacrada.

A chave privada da raiz nunca passa por aqui: só a pública, e ela
não aparece em `visao()` de nada — a `RaizCliente` só expõe a
impressão curta (12 hex) pra conferência por voz.

Biblioteca padrão apenas (a Ed25519 vem da fundação da recriação).
"""

from __future__ import annotations

import base64
import binascii
import importlib.util
import pathlib

__all__ = ["decodificar_chave_raiz", "verificar_com_raiz", "criar_raiz",
           "criar_verificador", "criar_aperto"]


def _carregar(nome, *caminhos):
    """Importa pelo nome; se falhar, carrega do caminho indicado."""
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


def _identidade_mod():
    return _carregar("vd_identidade",
                     _AQUI / "vd_identidade.py",
                     _AQUI.parent / "fundacao" / "vd_identidade.py")


def _raiz_mod():
    return _carregar("vd_raiz_cliente", _AQUI / "vd_raiz_cliente.py")


def _cripto_mod():
    return _carregar("vd_cripto_sessao", _AQUI / "vd_cripto_sessao.py")


def decodificar_chave_raiz(valor) -> bytes:
    """Texto da montagem (b64/b64url ou hex) -> 32 bytes da raiz."""
    if isinstance(valor, (bytes, bytearray)):
        bruto = bytes(valor)
        if len(bruto) != 32:
            raise ValueError("chave_da_raiz_precisa_de_32_bytes")
        return bruto
    if not isinstance(valor, str) or not valor.strip():
        raise ValueError("chave_da_raiz_vazia")
    texto = valor.strip()
    if len(texto) == 64:
        try:
            bruto = bytes.fromhex(texto)
            if len(bruto) == 32:
                return bruto
        except ValueError:
            pass
    pad = "=" * (-len(texto) % 4)
    for decodificar in (base64.urlsafe_b64decode, base64.b64decode):
        try:
            bruto = decodificar((texto + pad).encode("ascii"))
        except (binascii.Error, ValueError, UnicodeEncodeError):
            continue
        if len(bruto) == 32:
            return bruto
    raise ValueError("chave_da_raiz_nao_decodifica_pra_32_bytes")


def verificar_com_raiz(chave_publica_raiz) -> callable:
    """Callable (mensagem, assinatura) -> bool amarrado à raiz."""
    chave = decodificar_chave_raiz(chave_publica_raiz)
    identidade = _identidade_mod()
    verificar = identidade.Identidade.verificar

    def _verificar(mensagem: bytes, assinatura: bytes) -> bool:
        return bool(verificar(chave, bytes(mensagem), bytes(assinatura)))

    return _verificar


def criar_raiz(chave_publica_raiz=None, agora=None):
    """RaizCliente já com o verificador Ed25519 real da fundação."""
    raiz_mod = _raiz_mod()
    chave = (raiz_mod.CHAVE_PUBLICA_RAIZ_EMBUTIDA
             if chave_publica_raiz is None else chave_publica_raiz)
    if isinstance(chave, (bytes, bytearray)):
        chave_texto = base64.urlsafe_b64encode(bytes(chave)).decode("ascii")
    else:
        chave_texto = str(chave or "")
    if not chave_texto.strip():
        raise ValueError("raiz_nao_embutida")
    # Valida a decodificação já na montagem: chave que não é uma
    # pública Ed25519 de 32 bytes não vira raiz silenciosamente.
    decodificar_chave_raiz(chave_texto)
    return raiz_mod.RaizCliente(
        chave_publica_raiz=chave_texto,
        verificar=verificar_com_raiz(chave_texto),
        agora=agora)


def criar_verificador(chave_publica_raiz=None, agora=None):
    """Callable(bytes do vínculo) -> {id, chave_publica} | None."""
    return criar_raiz(chave_publica_raiz, agora=agora).verificador()


def criar_aperto(meu_id, chave_publica_raiz=None, agora=None,
                 prazo_s: float = 30.0):
    """ApertoDeMao do cliente já com o verificador da raiz ligada."""
    cripto = _cripto_mod()
    return cripto.ApertoDeMao(
        meu_id=str(meu_id),
        verificador=criar_verificador(chave_publica_raiz, agora=agora),
        prazo_s=float(prazo_s))
