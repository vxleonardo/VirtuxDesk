# -*- coding: utf-8 -*-
"""Backend real do grupo session da ponte FFI (original).

Liga o cliente de sessao recriado (`vd_cliente_sessao.ClienteSessao`)
atras do inventario da ponte (`vd_ponte_ffi.PonteFFI`), grupo por
grupo como manda o README da ponte: este e o primeiro grupo ligado,
o `session_*`.

Desenho:
- Cada sessao da ponte guarda um contexto proprio: o ClienteSessao
  real e a funcao `entregar`, que leva as mensagens de saida do
  cliente pro transporte (quem chama decide o transporte; nos testes
  e o servidor de sessao recriado, no produto sera o canal TCP
  cifrado). A ponte continua sem conhecer o nucleo.
- Toda funcao do grupo devolve a visao local segura do cliente
  (estado, codec, permissoes, monitor, servicos), que e o que a
  interface mostra. Senha e prova nunca passam pela ponte: ficam
  dentro do ClienteSessao, e a auditoria da ponte mascara o resto.
- `session_receber` e a porta de entrada das mensagens do par: o
  transporte entrega a mensagem aqui e a resposta do cliente sai
  pelo `entregar`, no mesmo passo.
- Funcao de comando fora da sessao ativa nao inventa resultado:
  o cliente devolve lista vazia e registra o erro no historico, e
  a visao devolvida mostra o estado real.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(
    0,
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "cliente"),
)

from vd_cliente_sessao import ClienteSessao  # noqa: E402


class ContextoSessaoPonte:
    """O que a ponte guarda por sessao: cliente real + saida."""

    def __init__(self, cliente: ClienteSessao, entregar):
        self.cliente = cliente
        self.entregar = entregar


class BackendSessao:
    """Metodos nomeados igual as funcoes session_* do inventario."""

    def _rodar(self, ctx: ContextoSessaoPonte, mensagens):
        if mensagens:
            ctx.entregar(list(mensagens))
        return ctx.cliente.visao_local()

    def session_iniciar(self, ctx: ContextoSessaoPonte):
        return self._rodar(ctx, ctx.cliente.iniciar())

    def session_receber(self, ctx: ContextoSessaoPonte, mensagem=None):
        return self._rodar(ctx, ctx.cliente.tratar(mensagem or {}))

    def session_estado(self, ctx: ContextoSessaoPonte):
        return ctx.cliente.visao_local()

    def session_encerrar(self, ctx: ContextoSessaoPonte):
        return self._rodar(ctx, ctx.cliente.encerrar())

    def session_assinar_servico(self, ctx: ContextoSessaoPonte, servico=""):
        return self._rodar(ctx, ctx.cliente.assinar(servico))

    def session_cancelar_servico(self, ctx: ContextoSessaoPonte, servico=""):
        return self._rodar(ctx, ctx.cliente.cancelar_assinatura(servico))

    def session_trocar_monitor(self, ctx: ContextoSessaoPonte, indice=0):
        return self._rodar(ctx, ctx.cliente.trocar_monitor(indice))

    def session_test_delay(self, ctx: ContextoSessaoPonte):
        return self._rodar(ctx, ctx.cliente.test_delay())

    def session_enviar_entrada(self, ctx: ContextoSessaoPonte, evento=None):
        return self._rodar(ctx, ctx.cliente.enviar_entrada(evento or {}))

    def session_enviar_clipboard(self, ctx: ContextoSessaoPonte, conteudo=""):
        return self._rodar(ctx, ctx.cliente.enviar_clipboard(conteudo))

    def session_enviar_arquivo(self, ctx: ContextoSessaoPonte, acao=None):
        return self._rodar(ctx, ctx.cliente.enviar_arquivo(acao or {}))


# Funcoes do grupo: nome -> (sincrona, de_sessao)
FUNCOES_SESSAO = {
    "session_iniciar": (False, True),
    "session_receber": (False, True),
    "session_estado": (True, True),
    "session_encerrar": (False, True),
    "session_assinar_servico": (False, True),
    "session_cancelar_servico": (False, True),
    "session_trocar_monitor": (False, True),
    "session_test_delay": (False, True),
    "session_enviar_entrada": (False, True),
    "session_enviar_clipboard": (False, True),
    "session_enviar_arquivo": (False, True),
}


def registrar_grupo_sessao(ponte) -> None:
    """Registra o grupo session no inventario da ponte."""
    for nome, (sincrona, de_sessao) in FUNCOES_SESSAO.items():
        ponte.registrar(nome, sincrona=sincrona, de_sessao=de_sessao)


def abrir_sessao(ponte, cliente: ClienteSessao, entregar) -> str:
    """Cria o contexto e devolve o identificador opaco da ponte."""
    return ponte.abrir_sessao(ContextoSessaoPonte(cliente, entregar))
