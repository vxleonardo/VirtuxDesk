#!/usr/bin/env python3
"""Virtux Desk — reinício remoto do host (recriado).

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir das especificações branding/ESPEC-RECRIACAO-02-protocolo.md
(§5.2: o Misc é o canivete da sessão e traz os comandos de sessão;
ControlPermissions traz a permissão reiniciar) e
ESPEC-RECRIACAO-05-interface.md (§3.5: permissão "reiniciar
remotamente" na grade; §3.7 item 11: "Reiniciar dispositivo remoto
(abre confirmação com aviso)" no menu de ações da sessão).

Contrato do fio (protocolo interno da recriação):
- pedido do controlador: {"tipo": "reiniciar", "confirmar": true}
  — a confirmação é literal: só o booleano True vale. confirmar
  ausente, False, inteiro ou texto é pedido não confirmado e nada
  acontece (a confirmação com aviso da interface não é enfeite:
  reiniciar derruba a sessão e interrompe quem usa o aparelho);
- resposta do host: {"tipo": "reiniciar_estado",
  "estado": "reiniciando", "aceito": true} — só sai depois que o
  backend aceitou de verdade; nunca sai um "reiniciando" de mentira.

Quem reinicia é o backend injetável `reiniciar() -> bool`, que
também declara `suportado` (bool): sem implementação suportada na
plataforma, o pedido é recusado e nada muda. O padrão é o
BackendReinicioSimulado, que só registra o pedido em memória
(dry-run honesto: nenhum aparelho reinicia de verdade sem um
backend de plataforma, que é prova de máquina real).

Regras de falha fechada:
- campo com cara de segredo em qualquer nível recusa o pedido sem
  tocar no backend;
- backend que levanta, devolve falso ou não suporta não muda o
  estado: o estado segue "parado" e a contagem de recusas sobe;
- aceito uma vez, o reinício não se desfaz: segundo pedido com o
  estado "reiniciando" é recusado, tirar a permissão não cancela
  um reinício já aceito e encerrar a sessão também não — a sessão
  cai porque o aparelho reinicia, não o contrário;
- a resposta e a visão nunca carregam segredo: só estado e
  contadores.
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


class BackendReinicioSimulado:
    """Backend de referência: registra o pedido, não reinicia nada."""

    suportado = True

    def __init__(self):
        self.chamadas = 0

    def reiniciar(self):
        self.chamadas += 1
        return True


class ReinicioHost:
    """Estado do reinício remoto de uma sessão no host."""

    def __init__(self, backend=None):
        self.backend = backend or BackendReinicioSimulado()
        self.estado = "parado"  # parado | reiniciando
        self.pedidos = 0
        self.aceitos = 0
        self.recusas = 0

    @property
    def suportado(self):
        return bool(getattr(self.backend, "suportado", True))

    def _resposta(self):
        return {"tipo": "reiniciar_estado", "estado": self.estado,
                "aceito": True}

    def receber(self, msg):
        """Pedido do controlador; devolve [resposta] ou None."""
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return None
        if msg.get("tipo") != "reiniciar":
            self.recusas += 1
            return None
        self.pedidos += 1
        # Confirmação literal (ESPEC-05 §3.7 item 11): sem o True
        # booleano, o pedido não confirmado é recusado.
        if msg.get("confirmar") is not True:
            self.recusas += 1
            return None
        if self.estado == "reiniciando":
            self.recusas += 1
            return None
        if not self.suportado:
            self.recusas += 1
            return None
        try:
            ok = self.backend.reiniciar()
        except Exception:
            ok = False
        if not ok:
            self.recusas += 1
            return None
        self.estado = "reiniciando"
        self.aceitos += 1
        return [self._resposta()]

    def ajustar_permissao(self, tem_permissao):
        """Permissão tirada: reinício já aceito não se cancela.

        Devolve sempre [] — não há estado pra reverter nem mensagem
        a emitir; pedidos novos já são barrados pela grade da
        sessão antes de chegar aqui."""
        return []

    def encerrar_sessao(self):
        """Fim da sessão: idem — reinício aceito segue de pé."""
        return []

    def visao(self):
        """Resumo seguro pro gerenciador de conexões (sem segredos)."""
        return {"estado": self.estado, "suportado": self.suportado,
                "pedidos": self.pedidos, "aceitos": self.aceitos,
                "recusas": self.recusas}
