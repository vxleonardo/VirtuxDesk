#!/usr/bin/env python3
"""Virtux Desk — troca de resolução do monitor do host (recriado).

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir das especificações branding/ESPEC-RECRIACAO-02-protocolo.md
(§5.2: o Misc é o canivete da sessão e traz, entre os comandos de
exibição, a resolução; SwitchDisplay carrega a geometria do monitor) e
ESPEC-RECRIACAO-03-sessao-midia.md (§7/§8: a exibição que o controlador
vê é a geometria anunciada do monitor).

Até esta rodada, nenhum dos dois núcleos da sessão tratava resolução:
o pedido cairia em tipo_desconhecido no host e a confirmação não tinha
consumidor no controlador. Este módulo é o lado do host.

Contrato do fio (protocolo interno da recriação):
- pedido do controlador: {"tipo": "resolucao", "monitor": 0,
  "largura": 1280, "altura": 720} — monitor é o índice anunciado na
  abertura da sessão; largura e altura são inteiros dentro das faixas
  320..7680 e 200..4320;
- resposta do host: {"tipo": "resolucao_estado", "monitor": 0,
  "largura": 1280, "altura": 720, "aplicada": true} — só sai depois
  que o backend aplicou de verdade; nunca sai uma resolução "aplicada"
  de mentira.

Quem aplica é o backend injetável, que declara:
- `suportado` (bool): sem implementação na plataforma, recusa;
- `resolucoes` (lista de {"largura","altura"} ou None): modos que o
  monitor aceita; None ou vazia = qualquer modo dentro das faixas;
- `aplicar(monitor, largura, altura) -> bool`.
O padrão é o BackendResolucaoSimulado, que só registra em memória
(dry-run honesto: trocar o modo de vídeo de verdade é prova de
máquina real, com o backend de plataforma do aparelho).

Regras de falha fechada:
- campo com cara de segredo em qualquer nível recusa sem tocar no
  backend;
- monitor fora da lista anunciada, dimensão fora da faixa, dimensão
  não inteira ou modo fora da lista do backend recusam sem mudar nada;
- backend que levanta ou devolve falso não muda a resolução atual;
- a resolução original de cada monitor fica guardada e
  `restaurar_local()` (chamada do operador) e o fim da sessão tentam
  voltar pra ela pelo backend; a visão só traz geometria e contadores,
  segredo nenhum.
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


def _dimensao_valida(valor, minimo, maximo):
    return isinstance(valor, int) and not isinstance(valor, bool) \
        and minimo <= valor <= maximo


class BackendResolucaoSimulado:
    """Backend de referência: registra o pedido, não muda modo nenhum."""

    suportado = True
    resolucoes = None

    def __init__(self):
        self.chamadas = []

    def aplicar(self, monitor, largura, altura):
        self.chamadas.append((monitor, largura, altura))
        return True


class ResolucaoHost:
    """Resoluções dos monitores de uma sessão, no lado do host."""

    def __init__(self, backend=None, monitores=None):
        self.backend = backend or BackendResolucaoSimulado()
        # Geometria anunciada: {indice: {"largura","altura"}}.
        self._originais = {}
        self._atuais = {}
        for m in monitores or []:
            indice = m.get("indice")
            if isinstance(indice, int) and not isinstance(indice, bool) \
                    and _dimensao_valida(m.get("largura"),
                                         LARGURA_MIN, LARGURA_MAX) \
                    and _dimensao_valida(m.get("altura"),
                                         ALTURA_MIN, ALTURA_MAX):
                self._originais[indice] = {"largura": m["largura"],
                                           "altura": m["altura"]}
                self._atuais[indice] = dict(self._originais[indice])
        self.pedidos = 0
        self.aplicadas = 0
        self.recusas = 0
        self.restauracoes = 0

    @property
    def suportado(self):
        return bool(getattr(self.backend, "suportado", True))

    def _modos(self):
        modos = getattr(self.backend, "resolucoes", None)
        if not modos:
            return None
        return {(m.get("largura"), m.get("altura")) for m in modos
                if isinstance(m, dict)}

    def _resposta(self, indice):
        atual = self._atuais[indice]
        return {"tipo": "resolucao_estado", "monitor": indice,
                "largura": atual["largura"], "altura": atual["altura"],
                "aplicada": True}

    def receber(self, msg):
        """Pedido do controlador; devolve [resposta] ou None."""
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return None
        if msg.get("tipo") != "resolucao":
            self.recusas += 1
            return None
        self.pedidos += 1
        indice = msg.get("monitor")
        if indice not in self._atuais:
            self.recusas += 1
            return None
        largura, altura = msg.get("largura"), msg.get("altura")
        if not _dimensao_valida(largura, LARGURA_MIN, LARGURA_MAX) \
                or not _dimensao_valida(altura, ALTURA_MIN, ALTURA_MAX):
            self.recusas += 1
            return None
        modos = self._modos()
        if modos is not None and (largura, altura) not in modos:
            self.recusas += 1
            return None
        if not self.suportado:
            self.recusas += 1
            return None
        if self._atuais[indice] == {"largura": largura, "altura": altura}:
            # Já está nesse modo: confirma sem chamar o backend.
            return [self._resposta(indice)]
        try:
            ok = self.backend.aplicar(indice, largura, altura)
        except Exception:
            ok = False
        if not ok:
            self.recusas += 1
            return None
        self._atuais[indice] = {"largura": largura, "altura": altura}
        self.aplicadas += 1
        return [self._resposta(indice)]

    def restaurar_local(self):
        """Chamada local do operador: volta cada monitor trocado pra
        resolução original pelo backend. Devolve as confirmações."""
        respostas = []
        for indice in sorted(self._atuais):
            if self._atuais[indice] == self._originais[indice]:
                continue
            original = self._originais[indice]
            try:
                ok = self.backend.aplicar(
                    indice, original["largura"], original["altura"])
            except Exception:
                ok = False
            if ok:
                self._atuais[indice] = dict(original)
                self.restauracoes += 1
                respostas.append(self._resposta(indice))
        return respostas

    def encerrar_sessao(self):
        """Fim da sessão: tenta restaurar os monitores trocados.

        A sessão já acabou, então não há mensagem a emitir: a
        restauração é só pelo backend e fica contada na visão."""
        self.restaurar_local()
        return []

    def visao(self):
        """Resumo seguro pro gerenciador de conexões (sem segredos)."""
        return {"suportado": self.suportado,
                "monitores": {str(i): dict(self._atuais[i])
                              for i in sorted(self._atuais)},
                "pedidos": self.pedidos, "aplicadas": self.aplicadas,
                "recusas": self.recusas,
                "restauracoes": self.restauracoes}
