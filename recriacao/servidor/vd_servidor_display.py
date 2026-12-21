#!/usr/bin/env python3
"""Virtux Desk — display virtual do host (recriado).

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir das especificações branding/ESPEC-RECRIACAO-03-sessao-midia.md
(§2/§7: a sessão precisa de uma tela pra capturar; aparelho sem
monitor físico abre numa tela preta sem um monitor de software) e do
comportamento isolado já especificado em
recriacao/extras/vd_display_virtual.py (modos desligado,
quando_precisar e sempre; índice 0 reservado pro headless, só sem
monitor físico; extras a partir de 1; modo de tela validado; teto de
monitores virtuais; encerrar a sessão desliga o que ela criou no
modo quando_precisar).

Até esta rodada, nenhum dos dois núcleos da sessão tratava display
virtual: o módulo de extras vivia isolado, com estado em arquivo, e
nenhum tipo de mensagem da sessão o consumia — o pedido cairia em
tipo_desconhecido no host e a confirmação não tinha consumidor no
controlador. Este módulo é o lado do host.

Contrato do fio (protocolo interno da recriação):
- criar: {"tipo": "display_virtual", "acao": "criar",
  "finalidade": "extra", "largura": 1920, "altura": 1080,
  "hz": 60} — finalidade é headless, extra ou privacidade;
  largura, altura e hz são opcionais e valem 1920, 1080 e 60;
- trocar o modo: {"tipo": "display_virtual", "acao": "trocar_modo",
  "indice": 1, "largura": 1280, "altura": 720, "hz": 60} — os três
  valores são obrigatórios e o monitor precisa estar ligado;
- desligar: {"tipo": "display_virtual", "acao": "desligar",
  "indice": 1};
- resposta do host: {"tipo": "display_virtual_estado",
  "estado": "ligado"/"modo_trocado", "indice": 1,
  "finalidade": "extra", "largura": 1920, "altura": 1080,
  "hz": 60, "ligados": 1} ou, no desligar, {"estado": "desligado",
  "indice": 1, "ligados": 0} — só sai depois que o backend aceitou
  de verdade; nunca sai um monitor "ligado" de mentira.

Quem cria a tela é o backend injetável, que declara:
- `suportado` (bool): sem driver na plataforma, recusa;
- `tem_fisico` (bool): se o aparelho tem monitor físico; o índice 0
  (headless) só vale quando não tem;
- `ligar(indice, largura, altura, hz) -> bool`,
  `desligar(indice) -> bool` e
  `trocar_modo(indice, largura, altura, hz) -> bool`.
O padrão é o BackendDisplaySimulado, que só registra em memória
(dry-run honesto: criar tela de verdade pede o driver de exibição
indireto da plataforma e é prova de máquina real).

Regras de falha fechada:
- campo com cara de segredo ou campo desconhecido, em qualquer
  nível, recusa sem tocar no backend;
- modo desligado nas configurações, finalidade desconhecida, modo
  de tela fora das faixas (largura 640 a 7680, altura 480 a 4320,
  atualização 24 a 240 Hz), headless com monitor físico, teto de
  monitores (padrão 2, faixa 1 a 4) atingido, índice já ligado ou
  monitor não ligado recusam sem mudar nada;
- backend que levanta, devolve falso ou não suporta não liga
  monitor nenhum;
- no fim da sessão, o modo quando_precisar desliga pelo backend o
  que esta sessão criou; no modo sempre, os monitores ficam;
- a visão só traz suporte, modo, teto, presença de monitor físico e
  os monitores ligados com a geometria deles: segredo nenhum.
"""

_CAMPOS_SEGREDO = ("senha", "chave", "token", "segredo", "password",
                   "secret")

_CAMPOS_PEDIDO = ("tipo", "acao", "finalidade", "indice",
                  "largura", "altura", "hz")

FINALIDADES = ("headless", "extra", "privacidade")
MODOS = ("desligado", "quando_precisar", "sempre")
LARGURA_MIN, LARGURA_MAX = 640, 7680
ALTURA_MIN, ALTURA_MAX = 480, 4320
HZ_MIN, HZ_MAX = 24, 240
PADRAO_TELA = (1920, 1080, 60)
TETO_PADRAO = 2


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


class BackendDisplaySimulado:
    """Backend de referência: registra o pedido, não cria tela."""

    suportado = True
    tem_fisico = True

    def __init__(self):
        self.chamadas = []

    def ligar(self, indice, largura, altura, hz):
        self.chamadas.append(("ligar", indice, largura, altura, hz))
        return True

    def desligar(self, indice):
        self.chamadas.append(("desligar", indice))
        return True

    def trocar_modo(self, indice, largura, altura, hz):
        self.chamadas.append(
            ("trocar_modo", indice, largura, altura, hz))
        return True


class DisplayHost:
    """Monitores virtuais de uma sessão, no lado do host."""

    def __init__(self, backend=None, modo="quando_precisar",
                 teto=TETO_PADRAO):
        self.backend = backend or BackendDisplaySimulado()
        self.modo = modo if modo in MODOS else "quando_precisar"
        self.teto = teto if _inteiro(teto) and 1 <= teto <= 4 \
            else TETO_PADRAO
        self.pedidos = 0
        self.ligados_total = 0
        self.desligados_total = 0
        self.recusas = 0
        self._monitores = {}  # indice -> monitor desta sessão

    @property
    def suportado(self):
        return bool(getattr(self.backend, "suportado", True))

    @property
    def tem_fisico(self):
        return bool(getattr(self.backend, "tem_fisico", True))

    def _resposta(self, estado, monitor):
        return {"tipo": "display_virtual_estado", "estado": estado,
                "indice": monitor["indice"],
                "finalidade": monitor["finalidade"],
                "largura": monitor["largura"],
                "altura": monitor["altura"], "hz": monitor["hz"],
                "ligados": len(self._monitores)}

    def receber(self, msg):
        """Pedido do controlador; devolve [resposta] ou None."""
        if not isinstance(msg, dict) or _tem_segredo(msg):
            self.recusas += 1
            return None
        if msg.get("tipo") != "display_virtual":
            self.recusas += 1
            return None
        if any(campo not in _CAMPOS_PEDIDO for campo in msg):
            self.recusas += 1
            return None
        acao = msg.get("acao")
        if acao == "criar":
            return self._criar(msg)
        if acao == "trocar_modo":
            return self._trocar_modo(msg)
        if acao == "desligar":
            return self._desligar(msg)
        self.recusas += 1
        return None

    def _criar(self, msg):
        self.pedidos += 1
        if self.modo == "desligado" or not self.suportado:
            self.recusas += 1
            return None
        finalidade = msg.get("finalidade", "extra")
        if finalidade not in FINALIDADES:
            self.recusas += 1
            return None
        largura = msg.get("largura", PADRAO_TELA[0])
        altura = msg.get("altura", PADRAO_TELA[1])
        hz = msg.get("hz", PADRAO_TELA[2])
        if not _modo_tela_valido(largura, altura, hz):
            self.recusas += 1
            return None
        if len(self._monitores) >= self.teto:
            self.recusas += 1
            return None
        if finalidade == "headless":
            if self.tem_fisico or 0 in self._monitores:
                self.recusas += 1
                return None
            indice = 0
        else:
            livres = [i for i in range(1, self.teto + 1)
                      if i not in self._monitores]
            if not livres:
                self.recusas += 1
                return None
            indice = livres[0]
        try:
            ok = self.backend.ligar(indice, largura, altura, hz)
        except Exception:
            ok = False
        if not ok:
            self.recusas += 1
            return None
        monitor = {"indice": indice, "finalidade": finalidade,
                   "largura": largura, "altura": altura, "hz": hz}
        self._monitores[indice] = monitor
        self.ligados_total += 1
        return [self._resposta("ligado", monitor)]

    def _trocar_modo(self, msg):
        self.pedidos += 1
        indice = msg.get("indice")
        monitor = self._monitores.get(indice) if _inteiro(indice) \
            else None
        if monitor is None:
            self.recusas += 1
            return None
        largura, altura, hz = msg.get("largura"), msg.get("altura"), \
            msg.get("hz")
        if not _modo_tela_valido(largura, altura, hz):
            self.recusas += 1
            return None
        try:
            ok = self.backend.trocar_modo(indice, largura, altura, hz)
        except Exception:
            ok = False
        if not ok:
            self.recusas += 1
            return None
        monitor.update({"largura": largura, "altura": altura,
                        "hz": hz})
        return [self._resposta("modo_trocado", monitor)]

    def _desligar(self, msg):
        self.pedidos += 1
        indice = msg.get("indice")
        monitor = self._monitores.get(indice) if _inteiro(indice) \
            else None
        if monitor is None:
            self.recusas += 1
            return None
        try:
            ok = self.backend.desligar(indice)
        except Exception:
            ok = False
        if not ok:
            self.recusas += 1
            return None
        del self._monitores[indice]
        self.desligados_total += 1
        return [{"tipo": "display_virtual_estado",
                 "estado": "desligado", "indice": indice,
                 "ligados": len(self._monitores)}]

    def desligar_local(self):
        """Chamada local do operador: desliga todos os monitores
        virtuais desta sessão pelo backend. Devolve as
        confirmações de cada um que desligou."""
        respostas = []
        for indice in sorted(list(self._monitores)):
            resultado = self._desligar(
                {"tipo": "display_virtual", "acao": "desligar",
                 "indice": indice})
            if resultado:
                respostas.extend(resultado)
        return respostas

    def encerrar_sessao(self):
        """Fim da sessão: no modo quando_precisar, desliga pelo
        backend o que esta sessão criou; no modo sempre, os
        monitores ficam ligados. Não há mensagem a emitir: a
        sessão já acabou e o desligamento fica contado na visão."""
        if self.modo == "quando_precisar":
            for indice in sorted(list(self._monitores)):
                try:
                    self.backend.desligar(indice)
                except Exception:
                    pass
                del self._monitores[indice]
                self.desligados_total += 1
        return []

    def visao(self):
        """Resumo seguro pro gerenciador de conexões (sem segredos)."""
        return {"suportado": self.suportado, "modo": self.modo,
                "teto": self.teto, "tem_fisico": self.tem_fisico,
                "monitores": [dict(self._monitores[i])
                              for i in sorted(self._monitores)],
                "pedidos": self.pedidos,
                "ligados": self.ligados_total,
                "desligados": self.desligados_total,
                "recusas": self.recusas}
