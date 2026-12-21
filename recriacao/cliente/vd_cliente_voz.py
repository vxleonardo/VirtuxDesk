#!/usr/bin/env python3
"""Virtux Desk — chamada de voz pedida pelo controlador (recriado).

Código novo e original, em Python puro (biblioteca padrão), escrito
a partir do comportamento público da chamada de voz do software
original: durante uma sessão, o controlador pode iniciar uma
chamada de voz; o host recebe o pedido, aceita ou recusa, e a
chamada pode ser encerrada por qualquer lado. Sem aceite não há
canal de voz. Este módulo é o lado do controlador e cuida só do
estado da chamada — microfone, alto-falante e o transporte do
áudio da conversa são frente de máquina real, fora daqui.

Não confundir com o áudio de reprodução (vd_cliente_audio.py):
aquele é o som do host que o controlador escuta; este é a conversa
entre as duas pessoas.

Contrato do fio (protocolo interno da recriação):
- saída do controlador: pedir() gera
  {"tipo": "chamada_voz_pedir"} e encerrar() gera
  {"tipo": "chamada_voz_encerrar"};
- entrada do host: {"tipo": "chamada_voz_estado",
  "estado": "ativa" / "recusada" / "encerrada"} — "ativa" e
  "recusada" só valem com um pedido aguardando, e "encerrada" só
  com uma chamada aguardando, ativa ou encerrada por aqui
  esperando a confirmação do host.

Regras de falha fechada:
- estados: "aguardando", "ativa", "recusada" e "encerrada"; uma
  chamada por vez — pedir outra com uma aguardando ou ativa
  recusa sem trocar a que está em curso;
- estado fora da lista, transição que não casa com o estado
  atual, campo desconhecido ou campo com cara de segredo recusa
  sem mudar o estado;
- o resumo só traz o estado e contadores, sem conteúdo nenhum.
"""

_CAMPOS_SEGREDO = ("senha", "chave", "token", "segredo", "password",
                   "secret")
_CAMPOS_ESTADO = {"tipo", "estado"}
ESTADOS_VOZ = ("aguardando", "ativa", "recusada", "encerrada")
_ESTADOS_DO_HOST = ("ativa", "recusada", "encerrada")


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


class ChamadaVozRemota:
    """Chamada de voz de uma sessão, no lado do controlador."""

    def __init__(self):
        self.estado = "encerrada"
        self.pedidos = 0
        self.aceitas = 0
        self.recusadas = 0
        self.encerradas = 0
        self.recusas = 0
        self._confirmar_encerrada = False

    def pedir(self):
        """Pedido local de quem controla: devolve a mensagem de
        pedido consumindo a vez, ou None com uma chamada
        aguardando ou ativa."""
        if self.estado in ("aguardando", "ativa"):
            self.recusas += 1
            return None
        self.estado = "aguardando"
        self._confirmar_encerrada = False
        self.pedidos += 1
        return {"tipo": "chamada_voz_pedir"}

    def receber(self, msg):
        """Estado vindo do host: {"ok": True, "estado": ...} ou
        {"ok": False, "motivo": ...}, sem nunca mudar o estado
        numa recusa."""
        if not isinstance(msg, dict) or _tem_segredo(msg) \
                or set(msg) - _CAMPOS_ESTADO \
                or msg.get("tipo") != "chamada_voz_estado" \
                or msg.get("estado") not in _ESTADOS_DO_HOST:
            self.recusas += 1
            return {"ok": False, "motivo": "voz_invalida"}
        novo = msg["estado"]
        if novo in ("ativa", "recusada"):
            if self.estado != "aguardando":
                self.recusas += 1
                return {"ok": False, "motivo": "voz_invalida"}
            self.estado = novo
            if novo == "ativa":
                self.aceitas += 1
            else:
                self.recusadas += 1
            return {"ok": True, "estado": novo}
        # encerrada pelo host (ou confirmação do nosso encerramento)
        if self.estado in ("aguardando", "ativa"):
            self.estado = "encerrada"
            self.encerradas += 1
            return {"ok": True, "estado": novo}
        if self.estado == "encerrada" and self._confirmar_encerrada:
            self._confirmar_encerrada = False
            return {"ok": True, "estado": novo}
        self.recusas += 1
        return {"ok": False, "motivo": "voz_invalida"}

    # Nome no mesmo estilo dos outros módulos do cliente.
    tratar = receber

    def encerrar(self):
        """Pedido local de quem controla: devolve a mensagem de
        encerramento pro host, ou None sem chamada aguardando ou
        ativa. O estado fecha na hora por aqui; a confirmação do
        host (estado encerrada) é aceita uma vez depois disso."""
        if self.estado not in ("aguardando", "ativa"):
            self.recusas += 1
            return None
        self.estado = "encerrada"
        self._confirmar_encerrada = True
        self.encerradas += 1
        return {"tipo": "chamada_voz_encerrar"}

    def encerrar_sessao(self):
        """Fim da sessão: a chamada morre com ela."""
        self.estado = "encerrada"
        self._confirmar_encerrada = False
        return []

    def resumo(self):
        """Resumo seguro (só estado e contadores)."""
        return {"estado": self.estado,
                "pedidos": self.pedidos,
                "aceitas": self.aceitas,
                "recusadas": self.recusadas,
                "encerradas": self.encerradas,
                "recusas": self.recusas}

    # Visão no mesmo nome do lado do host.
    visao = resumo
