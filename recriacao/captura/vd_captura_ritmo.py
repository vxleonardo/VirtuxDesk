"""Laco de captura com 'tente de novo' e ritmo adaptativo do Virtux Desk.

Codigo novo, escrito do zero em Python puro (so biblioteca padrao), a
partir da especificacao de comportamento em
``branding/ESPEC-RECRIACAO-03-sessao-midia.md`` e do comportamento
publico da duplicacao de tela DXGI: ``DXGI_ERROR_WAIT_TIMEOUT`` nao e
erro, e o sinal normal de que a tela nao mudou dentro do prazo. Tratar
isso como falha faz o laco girar sem parar numa tela parada, gastando
CPU para recapturar o mesmo quadro.

O que este modulo entrega:

- ``LacoCaptura``: envolve qualquer ``FonteQuadro`` (objeto com
  ``capturar()``) e, opcionalmente, um ``DetectorMudancas``.
- Sinal de "nao pronto" reconhecido de tres jeitos, sem depender do
  backend: retorno ``None``, excecao com ``motivo`` igual a
  ``quadro_nao_pronto`` ou excecao cujo texto e ``quadro_nao_pronto``.
  Qualquer outra excecao e erro de verdade: conta, fica em
  ``ultimo_erro`` e sobe de novo (falha fechada).
- Espera crescente (backoff) entre tentativas sem quadro: comeca em
  ``espera_inicial_s``, dobra a cada "nao pronto" seguido e para no
  teto ``espera_maxima_s``; quadro novo zera a espera.
- FPS adaptativo: comeca no ``fps_alvo``; quadro identico ao anterior
  (zero blocos alterados, quando ha detector) conta pra sequencia de
  tela parada e, ao completar ``sequencia_parada``, o ritmo desce um
  ``degrau`` ate o ``fps_minimo``; quadro com mudanca relevante
  (fracao alterada >= ``fracao_relevante``) volta direto pro alvo.
  Sem detector, todo quadro conta como mudanca.
- ``passo_com_ritmo()`` dorme so o que falta do intervalo atual
  (descontando o tempo que a captura levou), pelo dormir injetavel;
  relogio tambem injetavel, pra teste sem espera de verdade.
- ``resumo()`` so com contadores e o ritmo atual: nenhum pixel,
  nenhum dado do quadro e nenhum segredo sai por ele.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

_CAMPOS_SEGREDO = ("senha", "password", "token", "segredo", "secret",
                   "api_key", "apikey", "chave_api", "credencial")


def _recusar_segredo(rotulo):
    if rotulo is None:
        return
    nome = str(rotulo).lower()
    if any(s in nome for s in _CAMPOS_SEGREDO):
        raise ValueError("rotulo com cara de segredo")


def _eh_nao_pronto(exc):
    motivo = getattr(exc, "motivo", None)
    if motivo == "quadro_nao_pronto":
        return True
    return str(exc) == "quadro_nao_pronto"


@dataclass
class PassoCaptura:
    """Resultado de um passo do laco."""

    tipo: str  # "quadro" ou "nao_pronto"
    quadro: object = None
    deteccao: object = None
    fracao_alterada: float = 0.0
    espera_sugerida_s: float = 0.0
    fps_atual: int = 0


class LacoCaptura:
    """Ritmo e 'tente de novo' em volta de uma fonte de quadros."""

    def __init__(self, fonte, detector=None, fps_alvo=30, fps_minimo=5,
                 degrau=5, sequencia_parada=3, fracao_relevante=0.25,
                 espera_inicial_s=0.01, espera_maxima_s=0.25,
                 relogio=None, dormir=None, rotulo=None):
        capturar = getattr(fonte, "capturar", None)
        if not callable(capturar):
            raise ValueError("fonte sem capturar()")
        if detector is not None and not callable(getattr(detector, "analisar", None)):
            raise ValueError("detector sem analisar()")
        _recusar_segredo(rotulo)
        fps_alvo = int(fps_alvo)
        fps_minimo = int(fps_minimo)
        degrau = int(degrau)
        sequencia_parada = int(sequencia_parada)
        if not (1 <= fps_alvo <= 240):
            raise ValueError("fps_alvo fora da faixa")
        if not (1 <= fps_minimo <= fps_alvo):
            raise ValueError("fps_minimo fora da faixa")
        if not (1 <= degrau <= 60):
            raise ValueError("degrau fora da faixa")
        if not (1 <= sequencia_parada <= 120):
            raise ValueError("sequencia_parada fora da faixa")
        fracao_relevante = float(fracao_relevante)
        if not (0.0 < fracao_relevante <= 1.0):
            raise ValueError("fracao_relevante fora da faixa")
        espera_inicial_s = float(espera_inicial_s)
        espera_maxima_s = float(espera_maxima_s)
        if not (0.0 < espera_inicial_s <= espera_maxima_s <= 5.0):
            raise ValueError("esperas fora da faixa")
        self._fonte = fonte
        self._capturar = capturar
        self._detector = detector
        self.fps_alvo = fps_alvo
        self.fps_minimo = fps_minimo
        self.degrau = degrau
        self.sequencia_parada = sequencia_parada
        self.fracao_relevante = fracao_relevante
        self.espera_inicial_s = espera_inicial_s
        self.espera_maxima_s = espera_maxima_s
        self.rotulo = rotulo
        self._relogio = relogio or time.monotonic
        self._dormir = dormir or time.sleep
        self.fps_atual = fps_alvo
        self._parado = False
        self._nao_prontos_seguidos = 0
        self._parados_seguidos = 0
        self.passos = 0
        self.quadros = 0
        self.nao_prontos = 0
        self.identicos = 0
        self.erros = 0
        self.dormidos = 0
        self.tempo_dormido = 0.0
        self.subidas = 0
        self.descidas = 0
        self.ultimo_erro = None
        self.ultimo_tipo = None

    def intervalo(self):
        """Segundos entre quadros no ritmo atual."""
        return 1.0 / self.fps_atual

    def _espera_atual(self):
        if self._nao_prontos_seguidos <= 0:
            return self.espera_inicial_s
        espera = self.espera_inicial_s * (2 ** (self._nao_prontos_seguidos - 1))
        return min(espera, self.espera_maxima_s)

    def _adaptar(self, fracao):
        if fracao >= self.fracao_relevante:
            self._parados_seguidos = 0
            if self.fps_atual < self.fps_alvo:
                self.fps_atual = self.fps_alvo
                self.subidas += 1
            return
        if fracao == 0.0:
            self.identicos += 1
            self._parados_seguidos += 1
            if (self._parados_seguidos >= self.sequencia_parada
                    and self.fps_atual > self.fps_minimo):
                self.fps_atual = max(self.fps_minimo, self.fps_atual - self.degrau)
                self.descidas += 1
                self._parados_seguidos = 0
            return
        self._parados_seguidos = 0

    def passo(self):
        """Um passo sem dormir: captura, classifica e adapta o ritmo."""
        self.passos += 1
        try:
            quadro = self._capturar()
        except Exception as exc:
            if _eh_nao_pronto(exc):
                quadro = None
            else:
                self.erros += 1
                self.ultimo_erro = type(exc).__name__
                raise
        if quadro is None:
            self.nao_prontos += 1
            self._nao_prontos_seguidos += 1
            self.ultimo_tipo = "nao_pronto"
            return PassoCaptura(
                tipo="nao_pronto",
                espera_sugerida_s=self._espera_atual(),
                fps_atual=self.fps_atual,
            )
        self._nao_prontos_seguidos = 0
        self.quadros += 1
        deteccao = None
        fracao = 1.0
        if self._detector is not None:
            deteccao = self._detector.analisar(quadro)
            fracao = float(getattr(deteccao, "fracao_alterada", 1.0))
            if getattr(deteccao, "quadro_inteiro", False):
                fracao = 1.0
        self._adaptar(fracao)
        self.ultimo_tipo = "quadro"
        return PassoCaptura(
            tipo="quadro", quadro=quadro, deteccao=deteccao,
            fracao_alterada=fracao, fps_atual=self.fps_atual,
        )

    def passo_com_ritmo(self):
        """Um passo dormindo so o resto do intervalo (ou o backoff)."""
        inicio = self._relogio()
        resultado = self.passo()
        decorrido = max(0.0, self._relogio() - inicio)
        if resultado.tipo == "nao_pronto":
            dormir_s = resultado.espera_sugerida_s
        else:
            dormir_s = max(0.0, self.intervalo() - decorrido)
        if dormir_s > 0:
            self._dormir(dormir_s)
            self.dormidos += 1
            self.tempo_dormido += dormir_s
        return resultado

    def executar(self, ciclos):
        """Roda ``ciclos`` passos com ritmo e devolve os resultados."""
        ciclos = int(ciclos)
        if ciclos < 0:
            raise ValueError("ciclos fora da faixa")
        resultados = []
        while len(resultados) < ciclos and not self._parado:
            resultados.append(self.passo_com_ritmo())
        return resultados

    def parar(self):
        self._parado = True

    def resumo(self):
        return {
            "passos": self.passos,
            "quadros": self.quadros,
            "nao_prontos": self.nao_prontos,
            "identicos": self.identicos,
            "erros": self.erros,
            "fps_atual": self.fps_atual,
            "fps_alvo": self.fps_alvo,
            "fps_minimo": self.fps_minimo,
            "dormidos": self.dormidos,
            "tempo_dormido_s": round(self.tempo_dormido, 6),
            "subidas": self.subidas,
            "descidas": self.descidas,
            "ultimo_tipo": self.ultimo_tipo,
            "ultimo_erro": self.ultimo_erro,
        }
