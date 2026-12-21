#!/usr/bin/env python3
"""Virtux Desk — chamada de voz do host (recriado).

Código novo e original, em Python puro (biblioteca padrão), escrito
a partir do comportamento público da chamada de voz do software
original: durante uma sessão, o controlador pode iniciar uma
chamada de voz; o host recebe o pedido, aceita ou recusa, e a
chamada pode ser encerrada por qualquer lado. Sem aceite não há
canal de voz. Este módulo é o lado do host e cuida só do estado da
chamada — microfone, alto-falante e o transporte do áudio da
conversa são frente de máquina real, fora daqui.

Não confundir com o áudio de reprodução (vd_servidor_audio.py):
aquele é o som do host que o controlador escuta; este é a conversa
entre as duas pessoas.

Contrato do fio (protocolo interno da recriação):
- pedido do controlador: {"tipo": "chamada_voz_pedir"};
- decisão local do host: aceitar_local() / recusar_local() gera
  {"tipo": "chamada_voz_estado", "estado": "ativa"} ou
  {"tipo": "chamada_voz_estado", "estado": "recusada"};
- encerramento pelo controlador: {"tipo": "chamada_voz_encerrar"}
  — o host confirma com o estado "encerrada";
- encerramento local do host: encerrar_local() gera
  {"tipo": "chamada_voz_estado", "estado": "encerrada"}.

Regras de falha fechada:
- estados: "aguardando", "ativa", "recusada" e "encerrada"; uma
  chamada por vez — pedido com uma aguardando ou ativa recusa sem
  trocar a que está em curso;
- aceitar ou recusar só vale com uma chamada aguardando;
- encerrar só vale com uma chamada aguardando ou ativa;
- campo desconhecido ou campo com cara de segredo recusa sem
  mudar o estado;
- a visão só traz o estado e contadores, sem conteúdo nenhum.
"""

_CAMPOS_SEGREDO = ("senha", "chave", "token", "segredo", "password",
                   "secret")
_CAMPOS_PEDIDO = {"tipo"}
ESTADOS_VOZ = ("aguardando", "ativa", "recusada", "encerrada")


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


class ChamadaVozHost:
    """Chamada de voz de uma sessão, no lado do host."""

    def __init__(self):
        self.estado = "encerrada"
        self.pedidos = 0
        self.aceitas = 0
        self.recusadas = 0
        self.encerradas = 0
        self.recusas = 0

    def receber(self, msg):
        """Mensagem do controlador (pedido ou encerramento):
        devolve a lista de mensagens pra enviar, ou None
        recusando sem mudar o estado. O pedido aceito devolve []
        — a resposta sai da decisão local do host."""
        if not isinstance(msg, dict) or _tem_segredo(msg) \
                or set(msg) - _CAMPOS_PEDIDO:
            self.recusas += 1
            return None
        tipo = msg.get("tipo")
        if tipo == "chamada_voz_pedir":
            return self._receber_pedido()
        if tipo == "chamada_voz_encerrar":
            return self._receber_encerrar()
        self.recusas += 1
        return None

    def _receber_pedido(self):
        if self.estado in ("aguardando", "ativa"):
            self.recusas += 1
            return None
        self.estado = "aguardando"
        self.pedidos += 1
        return []

    def _receber_encerrar(self):
        if self.estado not in ("aguardando", "ativa"):
            self.recusas += 1
            return None
        self.estado = "encerrada"
        self.encerradas += 1
        return [{"tipo": "chamada_voz_estado",
                 "estado": "encerrada"}]

    def aceitar_local(self):
        """Pessoa no aparelho aceita a chamada: devolve [estado
        ativa] pro controlador, ou None sem pedido aguardando."""
        if self.estado != "aguardando":
            self.recusas += 1
            return None
        self.estado = "ativa"
        self.aceitas += 1
        return [{"tipo": "chamada_voz_estado", "estado": "ativa"}]

    def recusar_local(self):
        """Pessoa no aparelho recusa a chamada: devolve [estado
        recusada] pro controlador, ou None sem pedido aguardando."""
        if self.estado != "aguardando":
            self.recusas += 1
            return None
        self.estado = "recusada"
        self.recusadas += 1
        return [{"tipo": "chamada_voz_estado",
                 "estado": "recusada"}]

    def encerrar_local(self):
        """Pessoa no aparelho encerra a chamada: devolve [estado
        encerrada] pro controlador, ou [] sem chamada em curso."""
        if self.estado not in ("aguardando", "ativa"):
            return []
        self.estado = "encerrada"
        self.encerradas += 1
        return [{"tipo": "chamada_voz_estado",
                 "estado": "encerrada"}]

    def encerrar_sessao(self):
        """Fim da sessão: a chamada morre com ela."""
        self.estado = "encerrada"
        return []

    def visao(self):
        """Resumo seguro (só estado e contadores)."""
        return {"estado": self.estado,
                "pedidos": self.pedidos,
                "aceitas": self.aceitas,
                "recusadas": self.recusadas,
                "encerradas": self.encerradas,
                "recusas": self.recusas}
