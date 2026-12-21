#!/usr/bin/env python3
"""Virtux Desk — captura de tela (foto instantânea) do host.

Código novo e original, em Python puro (biblioteca padrão), escrito
a partir do comportamento público da captura de tela do software
original: durante uma sessão, o controlador pode pedir uma foto
instantânea do monitor que está vendo; o host captura aquele
monitor uma única vez e devolve a imagem parada, sem mexer no
fluxo contínuo de vídeo. A ESPEC-RECRIACAO-01 §6 lista a captura
de tela entre as funções de sessão (grupo session_*).

Este módulo é o lado do host e cuida só do pedido e da validação
da foto — a captura de verdade (DXGI, X11, Wayland) é frente de
máquina real, atrás de um backend injetável.

Contrato do fio (protocolo interno da recriação):
- pedido do controlador: {"tipo": "captura_tela_pedir",
  "monitor": <int >= 0>};
- resposta do host: {"tipo": "captura_tela", "monitor": <int>,
  "largura": <int>, "altura": <int>, "formato": "png"|"jpeg",
  "dados_base64": <base64 da imagem>}.

Regras de falha fechada:
- monitor precisa ser inteiro >= 0 (bool não vale); campo
  desconhecido ou com cara de segredo recusa sem capturar;
- backend ausente, sem suporte declarado ou que devolve foto fora
  da forma (dimensões fora de 1..16384, formato fora da lista,
  base64 inválido ou imagem maior que 20 MiB) recusa sem mudar
  contadores de atendidas;
- a visão só traz suporte e contadores, nunca os dados da foto.
"""

import base64
import binascii

_CAMPOS_SEGREDO = ("senha", "chave", "token", "segredo", "password",
                   "secret")
_CAMPOS_PEDIDO = {"tipo", "monitor"}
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


def _foto_valida(foto):
    """Foto do backend na forma fechada, ou None."""
    if not isinstance(foto, dict):
        return None
    largura = foto.get("largura")
    altura = foto.get("altura")
    formato = foto.get("formato")
    dados = foto.get("dados_base64")
    if isinstance(largura, bool) or not isinstance(largura, int) \
            or not 1 <= largura <= 16384:
        return None
    if isinstance(altura, bool) or not isinstance(altura, int) \
            or not 1 <= altura <= 16384:
        return None
    if formato not in FORMATOS_FOTO:
        return None
    if not isinstance(dados, str) or not dados:
        return None
    try:
        bruto = base64.b64decode(dados, validate=True)
    except (binascii.Error, ValueError):
        return None
    if not bruto or len(bruto) > TAMANHO_MAXIMO:
        return None
    return {"largura": largura, "altura": altura,
            "formato": formato, "dados_base64": dados}


class BackendCapturaSimulado:
    """Backend de teste: devolve a foto injetada, sem capturar nada
    de verdade. Declarado simulado pra nunca fingir captura real."""

    def __init__(self, foto=None):
        self.suportado = foto is not None
        self._foto = foto
        self.monitores_pedidos = []

    def capturar(self, monitor):
        self.monitores_pedidos.append(monitor)
        return self._foto


class CapturaTelaHost:
    """Captura de tela de uma sessão, no lado do host."""

    def __init__(self, backend=None):
        self.backend = backend
        self.pedidos = 0
        self.atendidas = 0
        self.recusas = 0

    @property
    def suportado(self):
        return bool(self.backend is not None
                    and getattr(self.backend, "suportado", False))

    def receber(self, msg):
        """Pedido do controlador: devolve [foto] ou None recusando
        sem capturar fora da forma. Sem suporte, None."""
        if not isinstance(msg, dict) or _tem_segredo(msg) \
                or set(msg) - _CAMPOS_PEDIDO \
                or msg.get("tipo") != "captura_tela_pedir":
            self.recusas += 1
            return None
        monitor = msg.get("monitor")
        if isinstance(monitor, bool) or not isinstance(monitor, int) \
                or monitor < 0:
            self.recusas += 1
            return None
        if not self.suportado:
            self.recusas += 1
            return None
        self.pedidos += 1
        try:
            foto = self.backend.capturar(monitor)
        except Exception:
            self.recusas += 1
            return None
        foto = _foto_valida(foto)
        if foto is None:
            self.recusas += 1
            return None
        self.atendidas += 1
        return [{"tipo": "captura_tela", "monitor": monitor, **foto}]

    def encerrar_sessao(self):
        """Fim da sessão: nada fica pendente (a foto é instantânea)."""
        return []

    def visao(self):
        """Resumo seguro (só suporte e contadores, sem dados)."""
        return {"suportado": self.suportado,
                "pedidos": self.pedidos,
                "atendidas": self.atendidas,
                "recusas": self.recusas}
