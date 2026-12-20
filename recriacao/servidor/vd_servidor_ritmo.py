#!/usr/bin/env python3
"""Virtux Desk — ritmo de quadros do servidor de sessão (recriado).

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir das especificações branding/ESPEC-RECRIACAO-03-sessao-midia.md
(§3 e §6). É o laço que faltava em volta da bomba de quadros
(`vd_servidor_pipeline.BombaQuadros`): em vez de girar sem pausa ou
travar num ritmo fixo, ele chama `passo()` da bomba, espera só o que
falta pro intervalo do ritmo atual e ajusta esse ritmo pelo que a
bomba realmente entregou — a mesma ideia dos monitores de qualidade
atuais de acesso remoto, que mostram FPS/atraso e baixam a taxa de
quadros quando o caminho aperta, em vez de insistir nela.

O que este módulo faz:

- ritmo na faixa de 1 a 120 quadros por segundo (A4): alvo
  configurável (padrão 30) e mínimo (1 até o alvo, padrão 5); o
  ritmo atual COMEÇA em 15 fps (não no alvo) e acelera se o caminho
  responder bem;
- informar_atraso(ms) alimenta a adaptação com o atraso medido da
  sessão (test_delay, A1): atraso bom (< 150 ms) sobe o FPS
  gradualmente em direção ao alvo; atraso ruim sustentado desce,
  com histerese simples (amostras boas/ruins consecutivas antes de
  mexer). A decisão de BITRATE é do codec/encoder (QoS de
  qualidade), não deste módulo: aqui só se decide o FPS;
- adaptação simples e explicável: passo que demora mais que o
  intervalo (ou que falha na captura/publicação) baixa o ritmo um
  degrau (padrão 5, faixa 1 a 30); passos rápidos e publicados sobem
  o ritmo um degrau depois de uma sequência boa (padrão 3 passos,
  faixa 1 a 60); `sem_mudanca`/`sem_receptor` contam como passo
  saudável, porque tela parada não é caminho apertado;
- `executar(ciclos)` roda o laço: mede cada passo pelo relógio
  injetável, dorme só o resto do intervalo pela função de dormir
  injetável (padrão `time.sleep`), para em `parar()`, no teto de
  ciclos ou quando a bomba devolve `parado`;
- relógio que anda pra trás é preso no último valor (carimbo só pra
  frente, como na bomba);
- rótulo com cara de segredo é recusado e nada de quadro, pixel ou
  pacote é guardado aqui: só contadores e o ritmo.

O que ele NÃO faz: não captura, não codifica, não publica (isso é da
bomba), não abre transporte e não decide codec nem qualidade de
imagem — só o ritmo em que a bomba é chamada.

Uso:
    ritmo = RitmoQuadros(bomba, fps_alvo=30)
    ritmo.executar(300)
    ritmo.resumo()
"""

import time

_CAMPOS_SEGREDO = ("senha", "chave_api", "api_key", "token", "segredo",
                   "password", "secret")

_RESULTADOS_BONS = ("publicado", "sem_mudanca", "sem_receptor")
_RESULTADOS_RUINS = ("captura_falhou", "publicacao_falhou")


def _recusar_segredo(rotulo):
    if rotulo is None:
        return
    nome = str(rotulo).lower()
    if any(s in nome for s in _CAMPOS_SEGREDO):
        raise ValueError("rotulo com cara de segredo")


class RitmoQuadros:
    def __init__(self, bomba, fps_alvo=30, fps_minimo=5, degrau=5,
                 sequencia_boa=3, relogio=None, dormir=None, rotulo=None):
        passo = getattr(bomba, "passo", None)
        if not callable(passo):
            if callable(bomba):
                passo = bomba
                bomba = None
            else:
                raise ValueError("bomba sem passo()")
        _recusar_segredo(rotulo)
        fps_alvo = int(fps_alvo)
        fps_minimo = int(fps_minimo)
        degrau = int(degrau)
        sequencia_boa = int(sequencia_boa)
        if not (1 <= fps_alvo <= 120):
            raise ValueError("fps_alvo fora da faixa")
        if not (1 <= fps_minimo <= fps_alvo):
            raise ValueError("fps_minimo fora da faixa")
        if not (1 <= degrau <= 30):
            raise ValueError("degrau fora da faixa")
        if not (1 <= sequencia_boa <= 60):
            raise ValueError("sequencia_boa fora da faixa")
        self._bomba = bomba
        self._passo = passo
        self.fps_alvo = fps_alvo
        self.fps_minimo = fps_minimo
        self.degrau = degrau
        self.sequencia_boa = sequencia_boa
        self.rotulo = rotulo
        self._relogio = relogio or time.monotonic
        self._dormir = dormir or time.sleep
        # A4: a sessão começa em 15 fps e acelera — nunca no alvo.
        self.fps_inicial = max(fps_minimo, min(15, fps_alvo))
        self.fps_atual = self.fps_inicial
        self.ultimo_atraso_ms = None
        self._atraso_bom_seguidos = 0
        self._atraso_ruim_seguidos = 0
        self._parado = False
        self._ultimo_carimbo = None
        self._bons_seguidos = 0
        self.passos = 0
        self.dormidos = 0
        self.tempo_dormido = 0.0
        self.subidas = 0
        self.descidas = 0
        self.por_resultado = {}
        self.ultimo_resultado = None
        self.ultima_duracao = None

    def intervalo(self):
        """Segundos entre passos no ritmo atual."""
        return 1.0 / self.fps_atual

    def informar_atraso(self, atraso_ms):
        """Adaptação pelo atraso medido (A4, só o FPS daqui).

        Bom (< 150 ms): conta amostra boa; com sequencia_boa
        amostras boas seguidas, sobe um degrau em direção ao alvo.
        Ruim (>= 150 ms): conta amostra ruim; com sequencia_boa
        ruins seguidas, desce um degrau (histerese: amostra isolada
        não mexe em nada). O bitrate continua decisão do codec.
        Devolve o fps atual."""
        try:
            atraso = float(atraso_ms)
        except (TypeError, ValueError):
            return self.fps_atual
        self.ultimo_atraso_ms = atraso
        if atraso < 150.0:
            self._atraso_bom_seguidos += 1
            self._atraso_ruim_seguidos = 0
            if (self._atraso_bom_seguidos >= self.sequencia_boa
                    and self.fps_atual < self.fps_alvo):
                self.fps_atual = min(self.fps_alvo,
                                     self.fps_atual + self.degrau)
                self.subidas += 1
                self._atraso_bom_seguidos = 0
        else:
            self._atraso_ruim_seguidos += 1
            self._atraso_bom_seguidos = 0
            if self._atraso_ruim_seguidos >= self.sequencia_boa:
                novo = max(self.fps_minimo, self.fps_atual - self.degrau)
                if novo < self.fps_atual:
                    self.fps_atual = novo
                    self.descidas += 1
                self._atraso_ruim_seguidos = 0
        return self.fps_atual

    def _agora(self):
        try:
            agora = float(self._relogio())
        except Exception:
            return self._ultimo_carimbo
        if self._ultimo_carimbo is not None and agora < self._ultimo_carimbo:
            agora = self._ultimo_carimbo
        self._ultimo_carimbo = agora
        return agora

    def _contar(self, resultado):
        self.por_resultado[resultado] = self.por_resultado.get(resultado, 0) + 1

    def _adaptar(self, resultado, duracao):
        if resultado in _RESULTADOS_RUINS or (
                duracao is not None and duracao > self.intervalo()):
            self._bons_seguidos = 0
            novo = max(self.fps_minimo, self.fps_atual - self.degrau)
            if novo < self.fps_atual:
                self.fps_atual = novo
                self.descidas += 1
            return
        if resultado in _RESULTADOS_BONS:
            self._bons_seguidos += 1
            if (self._bons_seguidos >= self.sequencia_boa
                    and self.fps_atual < self.fps_alvo):
                self.fps_atual = min(self.fps_alvo, self.fps_atual + self.degrau)
                self.subidas += 1
                self._bons_seguidos = 0
            return
        # Resultado neutro (invalido, pulos do codificador): nem sobe
        # nem desce, mas quebra a sequência boa.
        self._bons_seguidos = 0

    def passo_com_ritmo(self):
        """Um passo medido, com adaptação do ritmo. Não dorme."""
        inicio = self._agora()
        try:
            saida = self._passo()
        except Exception:
            saida = {"resultado": "captura_falhou"}
        fim = self._agora()
        duracao = None
        if inicio is not None and fim is not None:
            duracao = max(0.0, fim - inicio)
        resultado = "desconhecido"
        if isinstance(saida, dict):
            resultado = str(saida.get("resultado", "desconhecido"))
        self.passos += 1
        self.ultimo_resultado = resultado
        self.ultima_duracao = duracao
        self._contar(resultado)
        self._adaptar(resultado, duracao)
        return saida

    def executar(self, ciclos):
        """Roda até `ciclos` passos, dormindo o resto de cada intervalo."""
        feitos = 0
        ciclos = int(ciclos)
        while feitos < ciclos and not self._parado:
            inicio = self._agora()
            saida = self.passo_com_ritmo()
            feitos += 1
            if isinstance(saida, dict) and saida.get("resultado") == "parado":
                break
            if feitos >= ciclos or self._parado:
                break
            fim = self._agora()
            if inicio is None or fim is None:
                continue
            restante = self.intervalo() - max(0.0, fim - inicio)
            if restante > 0:
                try:
                    self._dormir(restante)
                except Exception:
                    break
                self.dormidos += 1
                self.tempo_dormido += restante
        return feitos

    def parar(self):
        self._parado = True

    def resumo(self):
        return {"fps_alvo": self.fps_alvo, "fps_minimo": self.fps_minimo,
                "fps_inicial": self.fps_inicial,
                "fps_atual": self.fps_atual, "intervalo": self.intervalo(),
                "ultimo_atraso_ms": self.ultimo_atraso_ms,
                "passos": self.passos, "dormidos": self.dormidos,
                "tempo_dormido": round(self.tempo_dormido, 6),
                "subidas": self.subidas, "descidas": self.descidas,
                "por_resultado": dict(self.por_resultado),
                "ultimo_resultado": self.ultimo_resultado,
                "ultima_duracao": self.ultima_duracao,
                "parado": self._parado}
