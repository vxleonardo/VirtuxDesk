#!/usr/bin/env python3
"""Virtux Desk — cliente da verificação de saúde do encontro (recriado).

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir da especificação branding/ESPEC-RECRIACAO-02-protocolo.md
(§3.5): o HealthCheck é a "mensagem de vivacidade com token, usada nas
verificações de saúde da conexão de sinalização".

Este é o lado de quem pergunta, par de vd_servidor_saude.py:

- `montar_pedido()` cria um token descartável novo (gerador injetável;
  padrão: 16 caracteres hexadecimais de `secrets`), guarda o pedido
  como pendente com o relógio injetável e devolve a mensagem
  {"tipo": "verificacao_saude", "token": ...} pra conexão de
  sinalização enviar;
- só há um pedido pendente por vez: montar outro substitui o anterior
  e conta a substituição (a resposta do antigo não casa mais);
- `receber_resposta()` só aceita {"tipo": "saude_resposta",
  "resultado": "ok", "token": <o token pendente>} dentro do prazo
  (padrão 10 s, faixa 0,1..120): token trocado, resultado diferente,
  campo com cara de segredo ou resposta atrasada são recusados sem
  fingir saúde, e a recusa por atraso limpa o pendente;
- uma resposta aceita registra a latência medida pelo relógio
  injetado (em milissegundos) e limpa o pendente;
- o resumo() só traz contadores e a última latência — nunca um token.

O que este módulo NÃO faz: não abre rede nem decide reconectar — quem
monta a conexão de sinalização usa o resultado pra isso.
"""

import secrets
import time

TETO_TOKEN = 128
_CAMPOS_SEGREDO = ("senha", "password", "segredo", "secret",
                   "api_key", "apikey", "chave_api", "credencial",
                   "chave_privada", "private_key")


def _campo_suspeito(nome):
    texto = str(nome).lower()
    return any(campo in texto for campo in _CAMPOS_SEGREDO)


class SaudeEncontroCliente:
    """Monta e confere verificações de saúde da sinalização."""

    def __init__(self, gerar_token=None, agora=None, prazo=10.0):
        if isinstance(prazo, bool) or not isinstance(prazo, (int, float)) \
                or not 0.1 <= float(prazo) <= 120.0:
            raise ValueError("prazo fora da faixa 0,1..120")
        self._gerar_token = gerar_token or (lambda: secrets.token_hex(8))
        self._agora = agora or time.monotonic
        self._prazo = float(prazo)
        self._pendente = None        # (token, instante do pedido)
        self._ultima_latencia_ms = None
        self._contadores = {"pedidos": 0, "confirmados": 0,
                            "recusados": 0, "substituidos": 0,
                            "expirados": 0}

    def montar_pedido(self):
        """Cria o pedido de saúde e o marca como pendente."""
        token = self._gerar_token()
        if not isinstance(token, str) or not token \
                or len(token) > TETO_TOKEN:
            raise ValueError("gerador de token devolveu token inválido")
        if self._pendente is not None:
            self._contadores["substituidos"] += 1
        self._pendente = (token, self._agora())
        self._contadores["pedidos"] += 1
        return {"tipo": "verificacao_saude", "token": token}

    def receber_resposta(self, mensagem):
        """Confere a resposta; devolve True só com saúde provada."""
        if self._pendente is None or not isinstance(mensagem, dict) \
                or mensagem.get("tipo") != "saude_resposta" \
                or any(_campo_suspeito(c) for c in mensagem
                       if c != "token"):
            self._contadores["recusados"] += 1
            return False
        token, instante = self._pendente
        decorrido = self._agora() - instante
        if decorrido > self._prazo:
            self._pendente = None
            self._contadores["expirados"] += 1
            self._contadores["recusados"] += 1
            return False
        if mensagem.get("resultado") != "ok" \
                or mensagem.get("token") != token:
            self._contadores["recusados"] += 1
            return False
        self._pendente = None
        self._ultima_latencia_ms = round(decorrido * 1000.0, 3)
        self._contadores["confirmados"] += 1
        return True

    def pendente_expirado(self):
        """True se há pedido pendente já fora do prazo."""
        if self._pendente is None:
            return False
        return (self._agora() - self._pendente[1]) > self._prazo

    def resumo(self):
        resumo = dict(self._contadores)
        resumo["pendente"] = self._pendente is not None
        resumo["ultima_latencia_ms"] = self._ultima_latencia_ms
        resumo["prazo"] = self._prazo
        return resumo
