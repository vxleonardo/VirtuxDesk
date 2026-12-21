#!/usr/bin/env python3
"""Virtux Desk — display virtual do host no lado controlador.

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir das especificações branding/ESPEC-RECRIACAO-03-sessao-midia.md
(§2/§7) e do comportamento isolado de
recriacao/extras/vd_display_virtual.py.

É o espelho do controlador pra DisplayHost do servidor
(recriacao/servidor/vd_servidor_display.py):
- montar_pedido(acao, ...) valida o pedido local com a mesma régua
  do host (finalidade conhecida; modo de tela dentro das faixas
  largura 640 a 7680, altura 480 a 4320, atualização 24 a 240 Hz;
  índice inteiro não negativo) e devolve a mensagem do fio, ou None
  quando a forma é inválida — teto, monitor físico e driver são
  conferidos pelo host, que é quem conhece o aparelho;
- tratar(msg) consome {"tipo": "display_virtual_estado", ...} e só
  então o monitor entra nos ligados locais: estado não confirmado
  pelo host não aparece como tela ligada;
- fechar a sessão limpa os ligados locais e o pedido pendente: no
  modo padrão do host (quando_precisar) o que a sessão criou sai
  junto com ela, e uma sessão nova recomeça sem tela herdada.

Regras de falha fechada: resposta fora da forma (tipo ou estado
errados, índice, finalidade ou modo de tela inválidos, ligados
negativo ou não inteiro) ou com campo de cara de segredo ou campo
desconhecido é recusada e o estado não muda. A visão só traz os
monitores confirmados e contadores.
"""

_CAMPOS_SEGREDO = ("senha", "chave", "token", "segredo", "password",
                   "secret")

_CAMPOS_RESPOSTA = ("tipo", "estado", "indice", "finalidade",
                    "largura", "altura", "hz", "ligados")

FINALIDADES = ("headless", "extra", "privacidade")
LARGURA_MIN, LARGURA_MAX = 640, 7680
ALTURA_MIN, ALTURA_MAX = 480, 4320
HZ_MIN, HZ_MAX = 24, 240
PADRAO_TELA = (1920, 1080, 60)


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


def _inteiro(valor):
    return isinstance(valor, int) and not isinstance(valor, bool)


def _modo_tela_valido(largura, altura, hz):
    return _inteiro(largura) and LARGURA_MIN <= largura <= LARGURA_MAX \
        and _inteiro(altura) and ALTURA_MIN <= altura <= ALTURA_MAX \
        and _inteiro(hz) and HZ_MIN <= hz <= HZ_MAX


def _ligados_valido(valor):
    return _inteiro(valor) and valor >= 0


class DisplayRemoto:
    """Monitores virtuais confirmados pelo host, no controlador."""

    def __init__(self):
        self._monitores = {}  # indice -> monitor confirmado
        self.pedidos = 0
        self.confirmacoes = 0
        self.recusas = 0
        self.pedido_pendente = False

    def montar_pedido(self, acao, finalidade="extra", indice=None,
                      largura=None, altura=None, hz=None):
        """Valida e monta o pedido do fio; None se inválido."""
        if acao == "criar":
            if finalidade not in FINALIDADES:
                self.recusas += 1
                return None
            largura = PADRAO_TELA[0] if largura is None else largura
            altura = PADRAO_TELA[1] if altura is None else altura
            hz = PADRAO_TELA[2] if hz is None else hz
            if not _modo_tela_valido(largura, altura, hz):
                self.recusas += 1
                return None
            msg = {"tipo": "display_virtual", "acao": "criar",
                   "finalidade": finalidade, "largura": largura,
                   "altura": altura, "hz": hz}
        elif acao == "trocar_modo":
            if not _inteiro(indice) or indice < 0 \
                    or not _modo_tela_valido(largura, altura, hz):
                self.recusas += 1
                return None
            msg = {"tipo": "display_virtual", "acao": "trocar_modo",
                   "indice": indice, "largura": largura,
                   "altura": altura, "hz": hz}
        elif acao == "desligar":
            if not _inteiro(indice) or indice < 0:
                self.recusas += 1
                return None
            msg = {"tipo": "display_virtual", "acao": "desligar",
                   "indice": indice}
        else:
            self.recusas += 1
            return None
        self.pedidos += 1
        self.pedido_pendente = True
        return msg

    def tratar(self, msg):
        """Confirmação vinda do host; devolve {"ok": bool, ...}."""
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        if any(campo not in _CAMPOS_RESPOSTA for campo in msg) \
                or msg.get("tipo") != "display_virtual_estado" \
                or not _inteiro(msg.get("indice")) \
                or msg.get("indice") < 0 \
                or not _ligados_valido(msg.get("ligados")):
            self.recusas += 1
            return {"ok": False, "motivo": "forma_invalida"}
        estado = msg.get("estado")
        indice = msg["indice"]
        if estado in ("ligado", "modo_trocado"):
            if msg.get("finalidade") not in FINALIDADES \
                    or not _modo_tela_valido(msg.get("largura"),
                                             msg.get("altura"),
                                             msg.get("hz")):
                self.recusas += 1
                return {"ok": False, "motivo": "forma_invalida"}
            monitor = {"indice": indice,
                       "finalidade": msg["finalidade"],
                       "largura": msg["largura"],
                       "altura": msg["altura"], "hz": msg["hz"]}
            self._monitores[indice] = monitor
            self.pedido_pendente = False
            self.confirmacoes += 1
            return {"ok": True, "evento": estado, **monitor,
                    "ligados": msg["ligados"]}
        if estado == "desligado":
            self._monitores.pop(indice, None)
            self.pedido_pendente = False
            self.confirmacoes += 1
            return {"ok": True, "evento": "desligado",
                    "indice": indice, "ligados": msg["ligados"]}
        self.recusas += 1
        return {"ok": False, "motivo": "forma_invalida"}

    def encerrar_sessao(self):
        """Sessão fechada: os ligados locais são desta sessão e
        saem com ela; só os contadores ficam."""
        self._monitores.clear()
        self.pedido_pendente = False

    def visao(self):
        """Resumo seguro pra interface (só monitores confirmados)."""
        return {"monitores": [dict(self._monitores[i])
                              for i in sorted(self._monitores)],
                "pedidos": self.pedidos,
                "confirmacoes": self.confirmacoes,
                "recusas": self.recusas,
                "pedido_pendente": self.pedido_pendente}
