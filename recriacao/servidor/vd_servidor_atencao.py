#!/usr/bin/env python3
"""Virtux Desk — atenção segura (Ctrl+Alt+Del) no host (recriado).

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir das especificações branding/ESPEC-RECRIACAO-02-protocolo.md
(§5.2: o Misc é o canivete da sessão, e enviar a sequência de
atenção segura é um dos comandos menores dele),
ESPEC-RECRIACAO-03-sessao-midia.md (§4: entrada remota) e
ESPEC-RECRIACAO-05-interface.md (§3.9 item 10: "Enviar
Ctrl+Alt+Del (par Linux ou SAS habilitado, fora do modo só
visualização)").

Ctrl+Alt+Del NÃO é uma tecla comum: é a sequência de atenção
segura do sistema, que o teclado normal não injeta — quem entrega
é um mecanismo do próprio sistema (SAS no Windows, caminho do
sistema no Linux). Por isso este módulo nunca finge a entrega com
eventos de tecla: ele só aceita o pedido quando o aparelho declara
suporte (plataforma Linux OU SAS habilitado) e delega a entrega a
um backend injetável; a resposta só sai depois que o backend
aceita. Sem backend, vale o backend simulado honesto, que apenas
registra o pedido (pra teste e desenvolvimento) e declara isso.

Contrato do fio (protocolo interno da recriação):
- pedido do controlador: {"tipo": "ctrl_alt_del"} — sem campo
  extra nenhum;
- resposta do host: {"tipo": "ctrl_alt_del", "enviada": true} —
  só sai com suporte declarado E backend aceitando a entrega.

Regras de falha fechada:
- campo com cara de segredo ou campo desconhecido recusa o pedido;
- plataforma sem suporte (não Linux e SAS desligado): recusa, o
  backend nem é chamado;
- backend que levanta exceção ou devolve falso: recusa, e a
  entrega não é contada como feita.
"""

_CAMPOS_SEGREDO = ("senha", "chave", "token", "segredo", "password",
                   "secret")
_CAMPOS_PEDIDO = ("tipo",)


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


class BackendAtencaoSimulado:
    """Backend de referência: registra, sem tocar no sistema."""

    simulado = True

    def __init__(self):
        self.entregas = []

    def enviar(self):
        self.entregas.append(True)
        return True


class AtencaoSeguraHost:
    """Entrega da atenção segura de uma sessão, no host."""

    def __init__(self, plataforma=None, sas_habilitado=False,
                 backend=None):
        self.plataforma = (str(plataforma).lower()
                           if isinstance(plataforma, str) else "")
        self.sas_habilitado = sas_habilitado is True
        self.backend = backend if backend is not None \
            else BackendAtencaoSimulado()
        self.enviadas = 0
        self.pedidos = 0
        self.recusas = 0

    @property
    def suportado(self):
        """Suporte da especificação: Linux ou SAS habilitado."""
        return self.plataforma == "linux" or self.sas_habilitado

    def receber(self, msg):
        """Pedido do controlador; devolve [resposta] ou None."""
        self.pedidos += 1
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return None
        if msg.get("tipo") != "ctrl_alt_del":
            self.recusas += 1
            return None
        if any(campo not in _CAMPOS_PEDIDO for campo in msg):
            self.recusas += 1
            return None
        if not self.suportado:
            self.recusas += 1
            return None
        try:
            aceitou = self.backend.enviar()
        except Exception:
            self.recusas += 1
            return None
        if aceitou is not True:
            self.recusas += 1
            return None
        self.enviadas += 1
        return [{"tipo": "ctrl_alt_del", "enviada": True}]

    def encerrar_sessao(self):
        """Fim da sessão: nenhum estado pendente fica atrás."""
        return []

    def visao(self):
        """Resumo seguro pro gerenciador de conexões (sem segredos)."""
        return {"suportado": self.suportado,
                "enviadas": self.enviadas,
                "pedidos": self.pedidos,
                "recusas": self.recusas,
                "backend_simulado": bool(
                    getattr(self.backend, "simulado", False))}
