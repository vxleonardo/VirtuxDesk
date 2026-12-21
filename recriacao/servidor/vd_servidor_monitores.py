#!/usr/bin/env python3
"""Virtux Desk — recaptura da lista de monitores do host (recriado).

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir das especificações branding/ESPEC-RECRIACAO-02-protocolo.md
(§5.2: na família de exibição e sessão, `CaptureDisplays` é o pedido
de recapturar o conjunto de monitores do controlado) e
ESPEC-RECRIACAO-03-sessao-midia.md (§8: o host anuncia a lista de
monitores — posição, tamanho, escala — e mudanças de conjunto de
monitores no host geram uma mensagem de exibição alterada com a nova
geometria).

Até esta rodada, nenhum dos dois núcleos da sessão tratava esse
pedido: se um monitor fosse ligado ou desligado no host no meio da
sessão, o controlador ficava com a lista da abertura até reconectar,
e um pedido de recaptura cairia em tipo_desconhecido. Este módulo é
o lado do host.

Contrato do fio (protocolo interno da recriação):
- pedido do controlador: {"tipo": "capturar_monitores"};
- resposta do host: {"tipo": "monitores_estado", "monitores":
  [{"indice": 0, "x": 0, "y": 0, "largura": 1920, "altura": 1080,
  "escala": 1.0}, ...]} — só sai depois que o backend recapturou de
  verdade; nunca sai uma lista "recapturada" de mentira.

Quem recaptura é o backend injetável, que declara:
- `suportado` (bool): sem implementação na plataforma, recusa;
- `capturar() -> list[dict]`: a lista atual de monitores do aparelho.
O padrão é o BackendMonitoresSimulado, que devolve a lista anunciada
na abertura (dry-run honesto: enumerar os monitores de verdade é
prova de máquina real, com o backend de plataforma do aparelho).

Regras de falha fechada:
- campo com cara de segredo em qualquer nível recusa sem tocar no
  backend;
- backend que levanta, devolve algo que não é lista, lista vazia,
  índice repetido ou geometria fora das faixas recusa sem mudar a
  lista conhecida;
- a visão só traz a última lista confirmada e contadores, segredo
  nenhum.
"""

_CAMPOS_SEGREDO = ("senha", "chave", "token", "segredo", "password",
                   "secret")

LARGURA_MIN, LARGURA_MAX = 320, 7680
ALTURA_MIN, ALTURA_MAX = 200, 4320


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


def _dimensao_valida(valor, minimo, maximo):
    return _inteiro(valor) and minimo <= valor <= maximo


def normalizar_monitores(lista):
    """Valida e normaliza uma lista de monitores; None se inválida.

    Cada monitor vira {"indice", "x", "y", "largura", "altura",
    "escala"}: índice inteiro >= 0 e único, posição inteira (padrão
    0), largura/altura dentro das faixas e escala numérica positiva
    (padrão 1.0)."""
    if not isinstance(lista, (list, tuple)) or not lista:
        return None
    vistos = set()
    saida = []
    for item in lista:
        if not isinstance(item, dict) or _tem_segredo(item):
            return None
        indice = item.get("indice")
        if not _inteiro(indice) or indice < 0 or indice in vistos:
            return None
        if not _dimensao_valida(item.get("largura"),
                                 LARGURA_MIN, LARGURA_MAX) \
                or not _dimensao_valida(item.get("altura"),
                                        ALTURA_MIN, ALTURA_MAX):
            return None
        x, y = item.get("x", 0), item.get("y", 0)
        if not _inteiro(x) or not _inteiro(y):
            return None
        escala = item.get("escala", 1.0)
        if isinstance(escala, bool) \
                or not isinstance(escala, (int, float)) or escala <= 0:
            return None
        vistos.add(indice)
        saida.append({"indice": indice, "x": x, "y": y,
                      "largura": item["largura"],
                      "altura": item["altura"],
                      "escala": float(escala)})
    saida.sort(key=lambda m: m["indice"])
    return saida


class BackendMonitoresSimulado:
    """Backend de referência: devolve a lista anunciada na abertura.

    Não enumera hardware nenhum: é o dry-run honesto até o backend
    de plataforma (prova de máquina real) entrar."""

    suportado = True

    def __init__(self, monitores=None):
        self._monitores = [dict(m) for m in monitores or []]
        self.chamadas = 0

    def capturar(self):
        self.chamadas += 1
        return [dict(m) for m in self._monitores]


class MonitoresHost:
    """Recaptura dos monitores de uma sessão, no lado do host."""

    def __init__(self, backend=None, monitores=None):
        iniciais = normalizar_monitores(monitores) if monitores else None
        self.backend = backend or BackendMonitoresSimulado(iniciais)
        self._atuais = iniciais or []
        self.pedidos = 0
        self.capturas = 0
        self.recusas = 0

    @property
    def suportado(self):
        return bool(getattr(self.backend, "suportado", True))

    def receber(self, msg):
        """Pedido do controlador; devolve [resposta] ou None."""
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return None
        if msg.get("tipo") != "capturar_monitores":
            self.recusas += 1
            return None
        self.pedidos += 1
        if not self.suportado:
            self.recusas += 1
            return None
        try:
            brutos = self.backend.capturar()
        except Exception:
            brutos = None
        novos = normalizar_monitores(brutos)
        if novos is None:
            self.recusas += 1
            return None
        self._atuais = novos
        self.capturas += 1
        return [{"tipo": "monitores_estado",
                 "monitores": [dict(m) for m in novos]}]

    def encerrar_sessao(self):
        """Fim da sessão: nada a desfazer nem a emitir."""
        return []

    def visao(self):
        """Resumo seguro pro gerenciador de conexões (sem segredos)."""
        return {"suportado": self.suportado,
                "monitores": [dict(m) for m in self._atuais],
                "pedidos": self.pedidos, "capturas": self.capturas,
                "recusas": self.recusas}
