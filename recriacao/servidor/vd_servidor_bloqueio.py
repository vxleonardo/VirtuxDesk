#!/usr/bin/env python3
"""Virtux Desk — bloqueio da entrada local do host (recriado).

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir das especificações branding/ESPEC-RECRIACAO-02-protocolo.md
(§5.2: o Misc é o canivete da sessão e inclui o bloqueio de entrada;
ControlPermissions traz a permissão bloquear entrada) e
ESPEC-RECRIACAO-05-interface.md (§3.7 item 13: "Bloquear ou
desbloquear a entrada do usuário", com o rótulo mostrando o estado
real, só Windows, com a permissão).

Contrato do fio (protocolo interno da recriação):
- pedido do controlador: {"tipo": "bloquear_entrada",
  "bloquear": true|false} — só booleano de verdade vale; inteiro,
  texto ou campo faltando é forma inválida;
- resposta do host: {"tipo": "bloqueio_entrada",
  "bloqueado": true|false} — sempre o estado real depois do pedido,
  nunca o estado pedido sem conferir o backend.

O bloqueio trava o teclado e o mouse de quem está na frente do
aparelho controlado, sem tocar na entrada remota da sessão (o
prestador continua operando). Quem aplica é o backend injetável
`definir(bloqueado) -> bool`; o padrão é o BackendBloqueioSimulado,
que só guarda o estado em memória (dry-run honesto: nenhum bloqueio
real acontece sem um backend de plataforma, que é prova de máquina
real — no Windows, BlockInput).

Regras de falha fechada:
- campo com cara de segredo em qualquer nível recusa o pedido sem
  tocar no backend;
- backend que levanta ou devolve falso não muda o estado guardado;
- tirar a permissão ou encerrar a sessão desbloqueia na hora: o
  aparelho nunca fica travado atrás de uma sessão que acabou ou de
  uma permissão que sumiu;
- o operador do aparelho pode desbloquear localmente a qualquer
  momento (desbloquear_local()).
"""

_CAMPOS_SEGREDO = ("senha", "chave", "token", "segredo", "password",
                   "secret")


def _tem_segredo(valor):
    if isinstance(valor, dict):
        for chave, item in valor.items():
            nome = str(chave).lower()
            if any(s in nome for s in _CAMPOS_SEGREDO):
                return True
            if _tem_segredo(item):
                return True
    elif isinstance(valor, (list, tuple)):
        return any(_tem_segredo(item) for item in valor)
    return False


class BackendBloqueioSimulado:
    """Backend de referência: guarda o estado, não trava nada."""

    def __init__(self):
        self.bloqueado = False
        self.chamadas = 0

    def definir(self, bloqueado):
        self.chamadas += 1
        self.bloqueado = bool(bloqueado)
        return True


class BloqueioEntradaHost:
    """Estado do bloqueio da entrada local de uma sessão."""

    def __init__(self, backend=None):
        self.backend = backend or BackendBloqueioSimulado()
        self.bloqueado = False
        self.aplicacoes = 0
        self.recusas = 0

    def _aplicar(self, bloqueado):
        """Aplica no backend; só muda o estado se ele confirmar."""
        try:
            ok = self.backend.definir(bool(bloqueado))
        except Exception:
            ok = False
        if not ok:
            self.recusas += 1
            return None
        self.bloqueado = bool(bloqueado)
        self.aplicacoes += 1
        return {"tipo": "bloqueio_entrada", "bloqueado": self.bloqueado}

    def receber(self, msg):
        """Pedido do controlador; devolve [resposta] ou None."""
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return None
        if msg.get("tipo") != "bloquear_entrada":
            self.recusas += 1
            return None
        bloquear = msg.get("bloquear")
        if not isinstance(bloquear, bool):
            self.recusas += 1
            return None
        resposta = self._aplicar(bloquear)
        return [resposta] if resposta is not None else None

    def ajustar_permissao(self, tem_permissao):
        """Permissão tirada com a entrada bloqueada: desbloqueia.

        Devolve as mensagens a emitir (a confirmação do desbloqueio)
        ou [] quando nada mudou."""
        if tem_permissao or not self.bloqueado:
            return []
        resposta = self._aplicar(False)
        return [resposta] if resposta is not None else []

    def desbloquear_local(self):
        """Chamada local do operador do aparelho: desbloqueia já."""
        if not self.bloqueado:
            return []
        resposta = self._aplicar(False)
        return [resposta] if resposta is not None else []

    def encerrar_sessao(self):
        """Fim da sessão: o aparelho nunca fica travado."""
        return self.desbloquear_local()

    def visao(self):
        """Resumo seguro pro gerenciador de conexões (sem segredos)."""
        return {"bloqueado": self.bloqueado,
                "aplicacoes": self.aplicacoes,
                "recusas": self.recusas}
