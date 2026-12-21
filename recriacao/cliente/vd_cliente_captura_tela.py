#!/usr/bin/env python3
"""Virtux Desk — captura de tela pedida pelo controlador.

Código novo e original, em Python puro (biblioteca padrão), escrito
a partir do comportamento público da captura de tela do software
original: durante uma sessão, o controlador pode pedir uma foto
instantânea do monitor que está vendo; o host devolve a imagem
parada daquele monitor, sem mexer no fluxo contínuo de vídeo. A
ESPEC-RECRIACAO-01 §6 lista a captura de tela entre as funções de
sessão (grupo session_*).

Este módulo é o lado do controlador e cuida só do pedido e da
validação da foto recebida — salvar ou mostrar a imagem é papel
da interface.

Contrato do fio (protocolo interno da recriação):
- saída do controlador: pedir(monitor) gera
  {"tipo": "captura_tela_pedir", "monitor": <int >= 0>};
- entrada do host: {"tipo": "captura_tela", "monitor": <int>,
  "largura": <int>, "altura": <int>, "formato": "png"|"jpeg",
  "dados_base64": <base64>} — só vale casando com o monitor do
  pedido pendente.

Regras de falha fechada:
- um pedido por vez: pedir com outro pendente recusa sem trocar
  o pendente; a foto só é aceita casando com ele;
- dimensões fora de 1..16384, formato fora da lista, base64
  inválido, imagem maior que 20 MiB, campo desconhecido ou com
  cara de segredo recusam sem mudar o estado;
- o resumo só traz os metadados da última foto, nunca os dados;
  os dados saem só por dados_ultima(), pra interface salvar.
"""

import base64
import binascii

_CAMPOS_SEGREDO = ("senha", "chave", "token", "segredo", "password",
                   "secret")
_CAMPOS_FOTO = {"tipo", "monitor", "largura", "altura", "formato",
                "dados_base64"}
FORMATOS_FOTO = ("png", "jpeg")
TAMANHO_MAXIMO = 20 * 1024 * 1024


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


class CapturaTelaRemota:
    """Captura de tela de uma sessão, no lado do controlador."""

    def __init__(self):
        self.pendente = None
        self.ultima = None
        self.pedidos = 0
        self.recebidas = 0
        self.recusas = 0

    def pedir(self, monitor=0):
        """Pedido local de quem controla: devolve a mensagem pro
        host, ou None com outro pedido pendente ou monitor fora
        da forma."""
        if isinstance(monitor, bool) or not isinstance(monitor, int) \
                or monitor < 0:
            self.recusas += 1
            return None
        if self.pendente is not None:
            self.recusas += 1
            return None
        self.pendente = monitor
        self.pedidos += 1
        return {"tipo": "captura_tela_pedir", "monitor": monitor}

    def receber(self, msg):
        """Foto vindo do host: {"ok": True, ...metadados} ou
        {"ok": False, "motivo": ...}, sem mudar o estado numa
        recusa."""
        invalida = {"ok": False, "motivo": "captura_tela_invalida"}
        if not isinstance(msg, dict) or _tem_segredo(msg) \
                or set(msg) - _CAMPOS_FOTO \
                or msg.get("tipo") != "captura_tela" \
                or self.pendente is None \
                or msg.get("monitor") != self.pendente:
            self.recusas += 1
            return invalida
        largura = msg.get("largura")
        altura = msg.get("altura")
        formato = msg.get("formato")
        dados = msg.get("dados_base64")
        if isinstance(largura, bool) or not isinstance(largura, int) \
                or not 1 <= largura <= 16384 \
                or isinstance(altura, bool) \
                or not isinstance(altura, int) \
                or not 1 <= altura <= 16384 \
                or formato not in FORMATOS_FOTO \
                or not isinstance(dados, str) or not dados:
            self.recusas += 1
            return invalida
        try:
            bruto = base64.b64decode(dados, validate=True)
        except (binascii.Error, ValueError):
            self.recusas += 1
            return invalida
        if not bruto or len(bruto) > TAMANHO_MAXIMO:
            self.recusas += 1
            return invalida
        self.ultima = {"monitor": msg["monitor"],
                       "largura": largura, "altura": altura,
                       "formato": formato, "bytes": len(bruto),
                       "dados_base64": dados}
        self.pendente = None
        self.recebidas += 1
        return {"ok": True, "monitor": msg["monitor"],
                "largura": largura, "altura": altura,
                "formato": formato, "bytes": len(bruto)}

    # Nome no mesmo estilo dos outros módulos do cliente.
    tratar = receber

    def dados_ultima(self):
        """Base64 da última foto pra interface salvar, ou None."""
        if self.ultima is None:
            return None
        return self.ultima["dados_base64"]

    def encerrar_sessao(self):
        """Fim da sessão: o pedido pendente morre com ela; a última
        foto recebida fica com o controlador."""
        self.pendente = None
        return []

    def resumo(self):
        """Resumo seguro (metadados e contadores, sem dados)."""
        ultima = None
        if self.ultima is not None:
            ultima = {k: self.ultima[k] for k in
                      ("monitor", "largura", "altura", "formato",
                       "bytes")}
        return {"pendente": self.pendente, "ultima": ultima,
                "pedidos": self.pedidos,
                "recebidas": self.recebidas,
                "recusas": self.recusas}

    # Visão no mesmo nome do lado do host.
    visao = resumo
