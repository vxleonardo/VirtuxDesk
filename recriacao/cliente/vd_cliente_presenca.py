#!/usr/bin/env python3
"""Virtux Desk — cliente da consulta de presença do encontro (recriado).

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir da especificação branding/ESPEC-RECRIACAO-02-protocolo.md
(§3.5): o `OnlineRequest`/`OnlineResponse` é a consulta com a qual o
cliente pergunta ao servidor de encontro quais IDs de uma lista estão
online; é o que alimenta os indicadores de presença da lista de
aparelhos.

O servidor recriado já responde essa consulta (tipo `consultar` ->
`presenca_resposta` com o mapa id -> online), mas nenhum módulo do
lado do cliente montava o pedido nem conferia a resposta. Este é
esse lado, par de `ServidorEncontro.consultar`:

- `montar_consulta(ids)` valida a lista (IDs numéricos de 4 a 12
  dígitos, como no registro da ESPEC-02 §3.2; inteiros são aceitos e
  normalizados pra texto; duplicados saem mantendo a ordem; lista
  vazia, ID fora do formato ou mais de `teto_ids` recusam), guarda
  um único pedido pendente com o relógio injetável e devolve
  {"tipo": "consultar", "ids": [...]};
- montar outra consulta substitui a pendente e conta a substituição
  (a resposta da antiga não casa mais);
- `receber_resposta()` só aceita {"tipo": "presenca_resposta",
  "online": {...}} dentro do prazo (padrão 10 s, faixa 0,1..120),
  com exatamente os IDs pedidos, valores booleanos de verdade e
  nenhum campo com cara de segredo; ID faltando, ID a mais, valor
  não booleano ou atraso recusam sem fingir presença, e a recusa
  por atraso limpa o pendente;
- uma resposta aceita fica guardada pra `esta_online(id)` e
  `ultimo_resultado()` (cópia), com a latência medida pelo relógio
  injetado; consultar um ID que não estava no último resultado
  devolve None (desconhecido), nunca False inventado;
- o resumo() só traz contadores, a última latência e quantos
  estavam online no último resultado — nunca a lista de IDs.

O que este módulo NÃO faz: não abre rede nem decide o ritmo de
atualização da lista — quem mantém a conexão de sinalização envia
a consulta e entrega a resposta aqui.
"""

import time

_CAMPOS_SEGREDO = ("senha", "password", "segredo", "secret",
                   "api_key", "apikey", "chave_api", "credencial",
                   "chave_privada", "private_key", "token")


def _campo_suspeito(nome):
    texto = str(nome).lower()
    return any(campo in texto for campo in _CAMPOS_SEGREDO)


def _normalizar_id(valor):
    if isinstance(valor, bool):
        return None
    if isinstance(valor, int):
        valor = str(valor)
    if not isinstance(valor, str):
        return None
    valor = valor.strip()
    if not valor.isdigit() or not 4 <= len(valor) <= 12:
        return None
    return valor


class ConsultaPresencaCliente:
    """Monta e confere consultas de presença (quem está online)."""

    def __init__(self, prazo=10.0, agora=None, teto_ids=200):
        if isinstance(prazo, bool) or not isinstance(prazo, (int, float)) \
                or not 0.1 <= float(prazo) <= 120.0:
            raise ValueError("prazo fora da faixa 0,1..120")
        if isinstance(teto_ids, bool) or not isinstance(teto_ids, int) \
                or not 1 <= teto_ids <= 1000:
            raise ValueError("teto_ids fora da faixa 1..1000")
        self._agora = agora or time.monotonic
        self._prazo = float(prazo)
        self._teto_ids = teto_ids
        self._pendente = None        # (tuple de ids, instante do pedido)
        self._ultimo = None          # dict id -> bool do resultado aceito
        self._ultima_latencia_ms = None
        self._contadores = {"pedidos": 0, "confirmados": 0,
                            "recusados": 0, "substituidos": 0,
                            "expirados": 0}

    def montar_consulta(self, ids):
        """Valida a lista, marca o pedido pendente e monta a mensagem."""
        if isinstance(ids, (str, bytes)) or not hasattr(ids, "__iter__"):
            raise ValueError("ids precisa ser uma lista de IDs")
        normalizados = []
        vistos = set()
        for valor in ids:
            id_ok = _normalizar_id(valor)
            if id_ok is None:
                raise ValueError("id fora do formato (4 a 12 dígitos)")
            if id_ok not in vistos:
                vistos.add(id_ok)
                normalizados.append(id_ok)
        if not normalizados:
            raise ValueError("consulta sem nenhum id")
        if len(normalizados) > self._teto_ids:
            raise ValueError("consulta acima do teto de ids")
        if self._pendente is not None:
            self._contadores["substituidos"] += 1
        self._pendente = (tuple(normalizados), self._agora())
        self._contadores["pedidos"] += 1
        return {"tipo": "consultar", "ids": list(normalizados)}

    def receber_resposta(self, mensagem):
        """Confere a resposta; devolve True só com presença provada."""
        if self._pendente is None or not isinstance(mensagem, dict) \
                or mensagem.get("tipo") != "presenca_resposta" \
                or any(_campo_suspeito(c) for c in mensagem):
            self._contadores["recusados"] += 1
            return False
        ids, instante = self._pendente
        decorrido = self._agora() - instante
        if decorrido > self._prazo:
            self._pendente = None
            self._contadores["expirados"] += 1
            self._contadores["recusados"] += 1
            return False
        online = mensagem.get("online")
        if not isinstance(online, dict) \
                or set(online.keys()) != set(ids) \
                or any(not isinstance(v, bool) for v in online.values()):
            self._contadores["recusados"] += 1
            return False
        self._pendente = None
        self._ultimo = {i: online[i] for i in ids}
        self._ultima_latencia_ms = round(decorrido * 1000.0, 3)
        self._contadores["confirmados"] += 1
        return True

    def esta_online(self, id_aparelho):
        """True/False do último resultado; None se o ID não foi consultado."""
        id_ok = _normalizar_id(id_aparelho)
        if id_ok is None or self._ultimo is None:
            return None
        return self._ultimo.get(id_ok)

    def ultimo_resultado(self):
        """Cópia do último mapa id -> online aceito (ou None)."""
        if self._ultimo is None:
            return None
        return dict(self._ultimo)

    def pendente_expirado(self):
        """True se há consulta pendente já fora do prazo."""
        if self._pendente is None:
            return False
        return (self._agora() - self._pendente[1]) > self._prazo

    def resumo(self):
        resumo = dict(self._contadores)
        resumo["pendente"] = self._pendente is not None
        resumo["ultima_latencia_ms"] = self._ultima_latencia_ms
        resumo["prazo"] = self._prazo
        resumo["ultimos_online"] = (
            None if self._ultimo is None
            else sum(1 for v in self._ultimo.values() if v))
        return resumo
