# -*- coding: utf-8 -*-
"""Backend real do grupo util da ponte FFI (original).

Liga as funcoes utilitarias atras do inventario da ponte
(`vd_ponte_ffi.PonteFFI`), fechando o ultimo grupo: depois de
`session_*`, `main_*` e `cm_*`, este e o grupo `util_*` da
ESPEC-RECRIACAO-01 secao 6 — verificacoes (`is_*` no original),
instalacao, inicio/parada de servico, traducao e versao.

Desenho:
- Verificacoes sao sondas injetaveis: quem chama pode passar um
  dict nome -> valor ou funcao sem argumentos. Sem sonda, a
  plataforma sai do sistema real (`sys.platform`) e as demais
  verificacoes nascem False (falha fechada: nao afirmar instalado,
  rodando ou administrador sem prova).
- Acoes de servico/instalacao sao delegadas a um executor
  injetavel `executar(acao, detalhes)`. O executor padrao e
  dry-run: so registra a acao pedida e devolve `dry_run: True` —
  nada e instalado, iniciado ou parado de verdade por este modulo.
  Ligar o executor real de cada plataforma e decisao separada.
- Traducao usa um catalogo injetavel {idioma: {chave: texto}}; sem
  o idioma ou a chave, devolve a propria chave marcada como nao
  encontrada, sem inventar texto.
- Variaveis da ponte (`util_ambiente`) so saem de uma lista fechada
  de nomes nao sensiveis; nome com cara de segredo e recusado.
"""

from __future__ import annotations

import sys

_VERSAO_PADRAO = "1.5.5"
_VERIFICACOES = ("instalado", "servico_rodando", "administrador", "portatil")
_PLATAFORMAS = {"win32": "windows", "darwin": "macos", "linux": "linux",
                "android": "android", "ios": "ios"}
_ACOES = ("instalar", "desinstalar", "iniciar_servico", "parar_servico",
          "reiniciar_servico")
_AMBIENTE_OK = ("versao", "plataforma", "idioma", "modo")
_TRECHOS_SEGREDO = ("senha", "password", "token", "secret", "chave",
                    "api_key", "apikey", "privad", "prova")


def _parece_segredo(texto: str) -> bool:
    n = (texto or "").lower()
    return any(t in n for t in _TRECHOS_SEGREDO)


class BackendUtil:
    """Metodos nomeados igual as funcoes util_* do inventario."""

    def __init__(self, sondas=None, executar=None, traducoes=None,
                 versao=_VERSAO_PADRAO, idioma="pt-BR"):
        self._sondas = dict(sondas or {})
        self._executar = executar
        self._traducoes = traducoes or {}
        self._versao = str(versao or _VERSAO_PADRAO)
        self._idioma = idioma or "pt-BR"
        self.acoes_registradas: list[dict] = []

    # ---------- leituras (sincronas) ----------

    def util_versao(self):
        return {"versao": self._versao}

    def util_plataforma(self):
        sonda = self._sondas.get("plataforma")
        if sonda is not None:
            valor = sonda() if callable(sonda) else sonda
            return {"plataforma": str(valor)}
        bruto = sys.platform
        for prefixo, nome in _PLATAFORMAS.items():
            if bruto.startswith(prefixo):
                return {"plataforma": nome}
        return {"plataforma": bruto or "desconhecida"}

    def util_verificar(self, nome=""):
        nome = (nome or "").strip().lower() if isinstance(nome, str) else ""
        if nome not in _VERIFICACOES:
            raise ValueError(
                f"verificacao desconhecida: {nome or '(vazia)'}; "
                f"use uma de {', '.join(_VERIFICACOES)}")
        sonda = self._sondas.get(nome)
        if sonda is None:
            return {"nome": nome, "valor": False, "fonte": "padrao_fechado"}
        valor = sonda() if callable(sonda) else sonda
        return {"nome": nome, "valor": bool(valor), "fonte": "sonda"}

    def util_traduzir(self, chave="", idioma=""):
        if not isinstance(chave, str) or not chave.strip():
            raise ValueError("chave de traducao vazia")
        if _parece_segredo(chave):
            raise ValueError("chave com cara de segredo recusada")
        idioma = (idioma or self._idioma).strip()
        catalogo = self._traducoes.get(idioma) or {}
        if chave in catalogo:
            return {"chave": chave, "idioma": idioma,
                    "texto": catalogo[chave], "encontrada": True}
        return {"chave": chave, "idioma": idioma,
                "texto": chave, "encontrada": False}

    def util_ambiente(self, nome=""):
        nome = (nome or "").strip().lower() if isinstance(nome, str) else ""
        if _parece_segredo(nome):
            raise ValueError("variavel com cara de segredo nao passa pela ponte")
        if nome not in _AMBIENTE_OK:
            raise ValueError(
                f"variavel fora da lista fechada: {nome or '(vazia)'}")
        if nome == "versao":
            valor = self._versao
        elif nome == "plataforma":
            valor = self.util_plataforma()["plataforma"]
        elif nome == "idioma":
            valor = self._idioma
        else:
            valor = "recriacao"
        return {"nome": nome, "valor": valor}

    # ---------- acoes (assincronas, via executor) ----------

    def _acao(self, acao, detalhes=None):
        detalhes = dict(detalhes or {})
        for chave in detalhes:
            if _parece_segredo(str(chave)):
                raise ValueError("detalhe com cara de segredo recusado")
        if self._executar is not None:
            resultado = self._executar(acao, detalhes)
            return {"acao": acao, "dry_run": False,
                    "resultado": resultado if isinstance(resultado, dict) else {}}
        registro = {"acao": acao, "detalhes": detalhes}
        self.acoes_registradas.append(registro)
        return {"acao": acao, "dry_run": True, "resultado": {}}

    def util_instalar(self, detalhes=None):
        return self._acao("instalar", detalhes)

    def util_desinstalar(self, detalhes=None):
        return self._acao("desinstalar", detalhes)

    def util_iniciar_servico(self, detalhes=None):
        return self._acao("iniciar_servico", detalhes)

    def util_parar_servico(self, detalhes=None):
        return self._acao("parar_servico", detalhes)

    def util_reiniciar_servico(self, detalhes=None):
        return self._acao("reiniciar_servico", detalhes)


# Funcoes do grupo: nome -> (sincrona, de_sessao)
FUNCOES_UTIL = {
    "util_versao": (True, False),
    "util_plataforma": (True, False),
    "util_verificar": (True, False),
    "util_traduzir": (True, False),
    "util_ambiente": (True, False),
    "util_instalar": (False, False),
    "util_desinstalar": (False, False),
    "util_iniciar_servico": (False, False),
    "util_parar_servico": (False, False),
    "util_reiniciar_servico": (False, False),
}


def registrar_grupo_util(ponte) -> None:
    """Registra o grupo util no inventario da ponte."""
    for nome, (sincrona, de_sessao) in FUNCOES_UTIL.items():
        ponte.registrar(nome, sincrona=sincrona, de_sessao=de_sessao)
