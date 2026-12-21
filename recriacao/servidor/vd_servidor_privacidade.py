#!/usr/bin/env python3
"""Virtux Desk — modo privacidade do host (recriado).

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir das especificações branding/ESPEC-RECRIACAO-01-arquitetura.md
(modo de privacidade: tela preta no lado controlado),
ESPEC-RECRIACAO-02-protocolo.md (§5.2: o Misc é o canivete da sessão
e inclui o modo de privacidade; ControlPermissions traz a permissão
privacidade) e ESPEC-RECRIACAO-05-interface.md (§3.5: permissão de
modo privacidade "quando há implementação suportada"; §3.7: a
privacidade mora no menu de exibição, não no menu de ações).

Contrato do fio (protocolo interno da recriação):
- pedido do controlador: {"tipo": "privacidade", "ativar": true|false}
  — só booleano de verdade vale; inteiro, texto ou campo faltando é
  forma inválida;
- resposta do host: {"tipo": "privacidade_estado", "ativa": bool,
  "suportada": bool} — sempre o estado real depois do pedido, nunca
  o estado pedido sem conferir o backend.

Com o modo ligado, quem está na frente do aparelho controlado vê só
a tela preta: não enxerga o conteúdo da sessão. O vídeo remoto do
prestador continua normal — a privacidade cobre a tela local, não o
canal da sessão. Quem aplica é o backend injetável
`definir(ativa) -> bool`, que também declara `suportado` (bool): sem
implementação suportada na plataforma, o pedido de ligar é recusado
e nada muda. O padrão é o BackendPrivacidadeSimulado, que só guarda
o estado em memória (dry-run honesto: nenhuma tela real é coberta
sem um backend de plataforma, que é prova de máquina real).

Regras de falha fechada:
- campo com cara de segredo em qualquer nível recusa o pedido sem
  tocar no backend;
- backend que levanta, devolve falso ou não suporta o modo não muda
  o estado guardado;
- tirar a permissão ou encerrar a sessão desliga o modo na hora: a
  tela do aparelho nunca fica preta atrás de uma sessão que acabou
  ou de uma permissão que sumiu;
- o operador do aparelho pode desligar localmente a qualquer
  momento (desativar_local()).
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


class BackendPrivacidadeSimulado:
    """Backend de referência: guarda o estado, não cobre tela."""

    suportado = True

    def __init__(self):
        self.ativa = False
        self.chamadas = 0

    def definir(self, ativa):
        self.chamadas += 1
        self.ativa = bool(ativa)
        return True


class PrivacidadeHost:
    """Estado do modo privacidade de uma sessão no host."""

    def __init__(self, backend=None):
        self.backend = backend or BackendPrivacidadeSimulado()
        self.ativa = False
        self.aplicacoes = 0
        self.recusas = 0

    @property
    def suportada(self):
        return bool(getattr(self.backend, "suportado", True))

    def _resposta(self):
        return {"tipo": "privacidade_estado", "ativa": self.ativa,
                "suportada": self.suportada}

    def _aplicar(self, ativa):
        """Aplica no backend; só muda o estado se ele confirmar."""
        if ativa and not self.suportada:
            self.recusas += 1
            return None
        try:
            ok = self.backend.definir(bool(ativa))
        except Exception:
            ok = False
        if not ok:
            self.recusas += 1
            return None
        self.ativa = bool(ativa)
        self.aplicacoes += 1
        return self._resposta()

    def receber(self, msg):
        """Pedido do controlador; devolve [resposta] ou None."""
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return None
        if msg.get("tipo") != "privacidade":
            self.recusas += 1
            return None
        ativar = msg.get("ativar")
        if not isinstance(ativar, bool):
            self.recusas += 1
            return None
        resposta = self._aplicar(ativar)
        return [resposta] if resposta is not None else None

    def ajustar_permissao(self, tem_permissao):
        """Permissão tirada com o modo ligado: desliga na hora.

        Devolve as mensagens a emitir (a confirmação do desligamento)
        ou [] quando nada mudou."""
        if tem_permissao or not self.ativa:
            return []
        resposta = self._aplicar(False)
        return [resposta] if resposta is not None else []

    def desativar_local(self):
        """Chamada local do operador do aparelho: desliga já."""
        if not self.ativa:
            return []
        resposta = self._aplicar(False)
        return [resposta] if resposta is not None else []

    def encerrar_sessao(self):
        """Fim da sessão: a tela local nunca fica preta sozinha."""
        return self.desativar_local()

    def visao(self):
        """Resumo seguro pro gerenciador de conexões (sem segredos)."""
        return {"ativa": self.ativa, "suportada": self.suportada,
                "aplicacoes": self.aplicacoes,
                "recusas": self.recusas}
