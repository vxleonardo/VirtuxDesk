#!/usr/bin/env python3
"""Virtux Desk — sonda de atraso da sessão ligada ao QoS (servidor).

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir da especificação branding/ESPEC-RECRIACAO-03-sessao-midia.md
(§7 e item 5 do §9: sonda de atraso → taxa de bits → FPS, com
histerese).

Por que este módulo existe: o QoS adaptativo já existia
(`vd_servidor_qos.ControladorQos`) e a ligação que aplica o resultado
no ritmo e no codificador também (`vd_servidor_qos_ligacao.LigacaoQos`,
cujo texto diz que ela se alimenta "a partir do test_delay da
sessão"), mas a sessão nunca alimentava essa sonda: o controlador
media o atraso do test_delay só pra si, guardava em `ultimo_atraso` e
o valor morria ali — nunca voltava pro host. Sem esta peça, a
adaptação automática da especificação não tinha entrada real.

O que este módulo faz:

- recebe do controlador, já com a sessão ativa, a mensagem
  `qos_sonda` com o atraso de ida e volta medido no test_delay
  (`atraso_ms`, número de 0 a 120000 ms); campo desconhecido, campo
  com cara de segredo, atraso fora da faixa ou em formato errado
  recusam a sonda inteira, sem tocar no QoS;
- entrega a sonda pra `LigacaoQos` com o nome de espectador desta
  sessão (o mesmo nome que as opções de exibição usam, "sessao", pra
  sonda e preferência valerem sobre o mesmo espectador) e roda um
  ciclo na hora: avaliar e aplicar FPS no ritmo e taxa no
  codificador, pelos destinos reais da ligação;
- responde `qos_estado` com os parâmetros vigentes e o resumo da
  ligação (aplicações, sondas, taxas aplicadas/sem destino, falhas):
  nenhum quadro, pixel ou pacote passa por aqui;
- aceita o passo local `passo_sem_resposta()`, chamado pelo laço do
  host quando um test_delay fica sem resposta: registra a espera na
  ligação e roda o ciclo, que é onde o corte de FPS por sonda muda
  da especificação acontece;
- no fim da sessão, tira o espectador do controlador: espectador
  que saiu não segura o pior caso do codificador.

O que ele NÃO faz: não mede a rede sozinho (quem mede é o
test_delay do controlador), não codifica e não inventa destino —
ritmo e codificador são os da `LigacaoQos`, que registra taxa sem
destino em vez de fingir aplicação.

Uso:
    sonda = SondaQosHost(controlador, ritmo=ritmo,
                         codificador=codificador)
    sonda.receber({"tipo": "qos_sonda", "atraso_ms": 80})
"""

import re

_SEGREDO = re.compile(
    r"(senha|password|passwd|token|segredo|secret|api[_-]?key|"
    r"chave\s+de\s+api|bearer\s)", re.IGNORECASE)

ATRASO_MAXIMO_MS = 120000.0
_CAMPOS_SONDA = frozenset({"tipo", "atraso_ms"})


def _tem_segredo(texto):
    return isinstance(texto, str) and _SEGREDO.search(texto) is not None


class SondaQosHost:
    """Sonda de atraso desta conexão: test_delay -> QoS -> destinos."""

    def __init__(self, controlador, ritmo=None, codificador=None,
                 espectador="sessao", ligacao=None):
        if controlador is None:
            raise ValueError("controlador de QoS e obrigatorio")
        if _tem_segredo(espectador):
            raise ValueError("espectador com cara de segredo recusado")
        self.espectador = str(espectador).strip() or "sessao"
        self.controlador = controlador
        if ligacao is None:
            # Import tardio pra quem injeta a ligação pronta não
            # precisar do módulo irmão, e vice-versa.
            from vd_servidor_qos_ligacao import LigacaoQos
            ligacao = LigacaoQos(controlador, ritmo=ritmo,
                                 codificador=codificador)
        self.ligacao = ligacao
        # O espectador nasce junto da sonda: sem ele o controlador
        # recusa a sonda como espectador desconhecido.
        self.controlador.adicionar_espectador(self.espectador)
        self.sondas = 0
        self.sondas_recusadas = 0
        self.sem_resposta = 0
        self._ultimo_estado = None

    # -- entrada do controlador -------------------------------------

    def receber(self, msg):
        """Mensagem qos_sonda do controlador. Devolve [qos_estado]
        ou None recusando (a sessão traduz pra erro no fio)."""
        if not isinstance(msg, dict) or msg.get("tipo") != "qos_sonda":
            self.sondas_recusadas += 1
            return None
        if any(_tem_segredo(str(campo)) for campo in msg):
            self.sondas_recusadas += 1
            return None
        if set(msg) - _CAMPOS_SONDA:
            self.sondas_recusadas += 1
            return None
        atraso = msg.get("atraso_ms")
        if isinstance(atraso, bool) or not isinstance(atraso, (int, float)):
            self.sondas_recusadas += 1
            return None
        atraso = float(atraso)
        if not (0.0 <= atraso <= ATRASO_MAXIMO_MS):
            self.sondas_recusadas += 1
            return None
        try:
            self.ligacao.registrar_atraso(self.espectador, atraso)
            resultado = self.ligacao.ciclo()
        except Exception:
            self.sondas_recusadas += 1
            return None
        self.sondas += 1
        return [self._estado(resultado)]

    def passo_sem_resposta(self):
        """Passo local do laço do host: um test_delay sem resposta
        registra a espera e roda o ciclo (corte por sonda muda)."""
        try:
            self.ligacao.registrar_sem_resposta(self.espectador)
            resultado = self.ligacao.ciclo()
        except Exception:
            return None
        self.sem_resposta += 1
        return self._estado(resultado)

    # -- saída --------------------------------------------------------

    def _estado(self, resultado):
        estado = {"tipo": "qos_estado",
                  "parametros": dict(resultado.get("parametros") or {}),
                  "destinos": dict(resultado.get("destinos") or {}),
                  "resumo": self.visao()}
        self._ultimo_estado = estado
        return estado

    def visao(self):
        """Resumo sem segredos pra visão da sessão/CM."""
        resumo = self.ligacao.resumo()
        resumo["espectador"] = self.espectador
        resumo["sondas_sessao"] = self.sondas
        resumo["sondas_recusadas"] = self.sondas_recusadas
        resumo["sem_resposta"] = self.sem_resposta
        return resumo

    def encerrar_sessao(self):
        """Fim da sessão: o espectador sai do controlador na hora."""
        try:
            self.controlador.remover_espectador(self.espectador)
        except Exception:
            pass
        return []
