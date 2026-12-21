#!/usr/bin/env python3
"""Virtux Desk — verificação de saúde do encontro (recriado).

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir da especificação branding/ESPEC-RECRIACAO-02-protocolo.md
(§3.5): entre as consultas auxiliares do servidor de encontro está o
HealthCheck, "mensagem de vivacidade com token, usada nas verificações
de saúde da conexão de sinalização".

Auditoria desta rodada: o núcleo do encontro
(vd_servidor_encontro.py) não conhecia nenhum tipo de verificação de
saúde — um pedido assim caía em `nao_registrado` (antes do registro)
ou em `tipo_desconhecido` (depois dele), então não havia como provar
que a conexão de sinalização estava viva sem registrar um aparelho
ou bater presença.

Especificação desta peça (aprofundada aqui, a partir do §3.5):

- o pedido é {"tipo": "verificacao_saude", "token": <texto>}; o token
  é um valor descartável escolhido por quem pergunta, de 1 a 128
  caracteres, e nenhum outro campo é aceito;
- a resposta é {"tipo": "saude_resposta", "resultado": "ok",
  "token": <o mesmo token>} — devolver o token exato é a prova de
  que quem respondeu é o servidor daquela conexão, e não um eco
  qualquer;
- a verificação vale ANTES do registro (é saúde da conexão, não do
  aparelho) e também depois dele, e NÃO renova presença: presença é
  papel do batimento próprio, e misturar os dois esconderia um
  aparelho que parou de bater mas segue sondando a saúde;
- campo desconhecido, campo com cara de segredo ou token fora da
  régua recusam o pedido com resultado próprio, sem responder "ok";
- o resumo() só traz contadores — nunca um token.

O que este módulo NÃO faz: não abre rede, não registra aparelho e
não guarda tokens entre pedidos (cada verificação é independente).
"""

TETO_TOKEN = 128
_CAMPOS_SEGREDO = ("senha", "password", "segredo", "secret",
                   "api_key", "apikey", "chave_api", "credencial",
                   "chave_privada", "private_key")


def _campo_suspeito(nome):
    texto = str(nome).lower()
    return any(campo in texto for campo in _CAMPOS_SEGREDO)


class VerificacaoSaudeEncontro:
    """Responde verificações de saúde da conexão de sinalização."""

    def __init__(self):
        self._contadores = {"pedidos": 0, "respondidos": 0,
                            "recusados": 0}

    def responder(self, mensagem):
        """Valida o pedido e devolve a resposta (sempre um dict)."""
        self._contadores["pedidos"] += 1
        if not isinstance(mensagem, dict) \
                or mensagem.get("tipo") != "verificacao_saude":
            return self._recusar("tipo_invalido")
        for campo in mensagem:
            if campo not in ("tipo", "token"):
                if _campo_suspeito(campo):
                    return self._recusar("campo_com_segredo")
                return self._recusar("campo_desconhecido")
        token = mensagem.get("token")
        if not isinstance(token, str) or isinstance(token, bool) \
                or not token or len(token) > TETO_TOKEN:
            return self._recusar("token_invalido")
        self._contadores["respondidos"] += 1
        return {"tipo": "saude_resposta", "resultado": "ok",
                "token": token}

    def _recusar(self, motivo):
        self._contadores["recusados"] += 1
        return {"tipo": "saude_resposta", "resultado": motivo}

    def resumo(self):
        return dict(self._contadores)
