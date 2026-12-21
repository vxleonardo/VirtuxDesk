#!/usr/bin/env python3
"""Virtux Desk — elevação de privilégio do host (recriado).

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir das especificações branding/ESPEC-RECRIACAO-02-protocolo.md
(§5.2: o Misc é o canivete da sessão e traz os comandos de sessão) e
ESPEC-RECRIACAO-05-interface.md (§3.7 item 1: "Pedir elevação
(conexão padrão, permissão de teclado, quando o menu de elevação se
aplica)"; §3.11: no CM, "Aceitar e elevar" quando a elevação é
possível e o botão Elevar com a sessão conectada; §6.5: sem
instalação — modo portátil — não há elevação).

Contrato do fio (protocolo interno da recriação):
- pedido do controlador: {"tipo": "elevar"} — sem credencial
  nenhuma: quem confirma é a pessoa no aparelho, na caixa de
  elevação do próprio sistema (UAC no Windows). Credencial do
  sistema recebida por mensagem não entra neste caminho: campo com
  cara de segredo recusa o pedido;
- resposta do host: {"tipo": "elevacao_estado",
  "estado": "elevado", "aceito": true} — só sai depois que o
  backend elevou de verdade; nunca sai um "elevado" de mentira.

Quem eleva é o backend injetável `elevar() -> bool`, que declara
`suportado` (a plataforma sabe elevar) e `instalado` (o programa
roda instalado/com serviço; em modo portátil não há o que elevar).
Sem suporte ou sem instalação, o pedido é recusado e nada muda. O
padrão é o BackendElevacaoSimulado, que só registra o pedido em
memória (dry-run honesto: nenhum processo é elevado de verdade sem
um backend de plataforma, que é prova de máquina real).

Regras de falha fechada:
- campo com cara de segredo em qualquer nível recusa o pedido sem
  tocar no backend;
- backend que levanta ou devolve falso não muda o estado: o estado
  segue "sem_elevacao" e a contagem de recusas sobe;
- já elevado, segundo pedido é recusado (não há o que elevar de
  novo) e tirar a permissão de teclado não desfaz a elevação já
  concedida — o processo do host já subiu; encerrar a sessão
  também não: a elevação é do processo, não da sessão;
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


class BackendElevacaoSimulado:
    """Backend de referência: registra o pedido, não eleva nada."""

    suportado = True
    instalado = True

    def __init__(self):
        self.chamadas = 0

    def elevar(self):
        self.chamadas += 1
        return True


class ElevacaoHost:
    """Estado da elevação de privilégio de uma sessão no host."""

    def __init__(self, backend=None):
        self.backend = backend or BackendElevacaoSimulado()
        self.estado = "sem_elevacao"  # sem_elevacao | elevado
        self.pedidos = 0
        self.aceitos = 0
        self.recusas = 0

    @property
    def suportado(self):
        return bool(getattr(self.backend, "suportado", True))

    @property
    def instalado(self):
        return bool(getattr(self.backend, "instalado", True))

    @property
    def elevado(self):
        return self.estado == "elevado"

    def _resposta(self):
        return {"tipo": "elevacao_estado", "estado": self.estado,
                "aceito": True}

    def receber(self, msg):
        """Pedido do controlador; devolve [resposta] ou None."""
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return None
        if msg.get("tipo") != "elevar":
            self.recusas += 1
            return None
        self.pedidos += 1
        if self.estado == "elevado":
            self.recusas += 1
            return None
        if not self.suportado or not self.instalado:
            self.recusas += 1
            return None
        try:
            ok = self.backend.elevar()
        except Exception:
            ok = False
        if not ok:
            self.recusas += 1
            return None
        self.estado = "elevado"
        self.aceitos += 1
        return [self._resposta()]

    def ajustar_permissao(self, tem_permissao):
        """Permissão de teclado tirada: elevação já concedida não
        se desfaz.

        Devolve sempre [] — não há estado pra reverter nem mensagem
        a emitir; pedidos novos já são barrados pela grade da
        sessão antes de chegar aqui."""
        return []

    def encerrar_sessao(self):
        """Fim da sessão: idem — a elevação é do processo do host
        e segue de pé pra próxima sessão do mesmo processo."""
        return []

    def visao(self):
        """Resumo seguro pro gerenciador de conexões (sem segredos)."""
        return {"estado": self.estado, "suportado": self.suportado,
                "instalado": self.instalado, "pedidos": self.pedidos,
                "aceitos": self.aceitos, "recusas": self.recusas}
