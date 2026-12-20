#!/usr/bin/env python3
"""Virtux Desk — qualidade adaptativa (QoS) do servidor de sessão.

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir da especificação branding/ESPEC-RECRIACAO-03-sessao-midia.md
(§7, item 5 da ordem de dependência do §9).

Por que este módulo existe: a recriação já tinha ritmo local de
quadros (`vd_servidor_ritmo`), que sobe e desce o FPS pelo tempo que
cada passo demora na própria máquina, mas não tinha o controlador de
qualidade da especificação, que decide pelos atrasos de rede medidos
em cada espectador. Sem ele, ninguém transformava sonda de atraso em
taxa de bits e FPS do codificador, e a preferência de um espectador
não tinha onde valer.

O que este módulo faz:

- guarda, por monitor, os espectadores ligados, cada um com o seu
  último atraso medido, o tempo da última sonda e as suas escolhas
  próprias (FPS personalizado de 1 a 120 e qualidade fixa);
- FPS: a sessão começa em 15, o alvo padrão é 30 e a faixa é de 1 a
  120, como manda a especificação;
- qualidade em três níveis nomeados que viram multiplicador sobre a
  taxa base: melhor 1,5, equilibrada 0,67 e rápida 0,5; a taxa base
  escala com a resolução e telas muito grandes usam menos bits por
  pixel, pra não estrangular a rede;
- adaptação em ciclos de cerca de 3 segundos:
  - atraso bom (abaixo de 150 ms): FPS e qualidade sobem aos poucos;
  - congestionamento só vale com amostras ruins seguidas (histerese):
    primeiro cai a taxa (um nível de qualidade), persistindo cai o
    FPS, e depois de cair nada sobe até passar a guarda de
    restauração, voltando um degrau por vez;
  - sonda sem resposta por mais de 2 segundos: o FPS cai pela metade
    a cada novo ciclo de espera daquele espectador;
- com vários espectadores manda o pior caso: o menor FPS e a menor
  qualidade entre todos valem pro codificador único;
- FPS personalizado e qualidade fixa de um espectador têm precedência
  sobre a adaptação automática daquele espectador (e, pelo pior caso,
  limitam o codificador como a especificação prevê);
- relógio injetável, rótulo com cara de segredo recusado e resumo só
  com contadores e parâmetros: nenhum quadro, pixel ou pacote passa
  por aqui.

O que ele NÃO faz: não mede a rede sozinho (quem sonda entrega o
atraso com `registrar_sonda`), não codifica e não muda o codificador
de verdade — devolve os parâmetros em `parametros()` pra quem chama
aplicar no codificador e no ritmo.

Uso:
    qos = ControladorQos(largura=1920, altura=1080)
    qos.adicionar_espectador("prestador-1")
    qos.registrar_sonda("prestador-1", atraso_ms=80)
    qos.avaliar()
    qos.parametros()
"""

import time

_CAMPOS_SEGREDO = ("senha", "chave_api", "api_key", "token", "segredo",
                   "password", "secret")

NIVEIS_QUALIDADE = ("rapida", "equilibrada", "melhor")
MULTIPLICADOR_QUALIDADE = {"melhor": 1.5, "equilibrada": 0.67,
                           "rapida": 0.5}

FPS_MINIMO = 1
FPS_MAXIMO = 120
FPS_INICIAL = 15
FPS_ALVO_PADRAO = 30
LIMITE_ATRASO_BOM_MS = 150
LIMITE_SEM_RESPOSTA_S = 2.0
CICLO_PADRAO_S = 3.0
AMOSTRAS_RUINS_PRA_AGIR = 3
CICLOS_GUARDA_RESTAURACAO = 2
PASSO_FPS = 2
QUEDA_FPS_CONGESTIONAMENTO = 5


def _recusar_segredo(rotulo):
    if rotulo is None:
        return
    nome = str(rotulo).lower()
    if any(s in nome for s in _CAMPOS_SEGREDO):
        raise ValueError("rotulo com cara de segredo")


def _validar_fps(valor, campo):
    valor = int(valor)
    if not (FPS_MINIMO <= valor <= FPS_MAXIMO):
        raise ValueError(campo + " fora da faixa de 1 a 120")
    return valor


def taxa_base_bps(largura, altura):
    """Taxa base (antes do multiplicador de qualidade), em bits/s.

    Escala com a resolução: até 1080p vale 2 bits por pixel por
    quadro-alvo de referência; acima disso o valor por pixel cai por
    degrau, porque tela muito grande tem piso de taxa menor na
    especificação. O resultado fica preso entre 400 mil e 16 milhões.
    """
    largura = int(largura)
    altura = int(altura)
    if largura <= 0 or altura <= 0:
        raise ValueError("resolucao invalida")
    pixels = largura * altura
    if pixels <= 1920 * 1080:
        por_pixel = 2.0
    elif pixels <= 2560 * 1440:
        por_pixel = 1.5
    else:
        por_pixel = 1.2
    taxa = int(pixels * por_pixel)
    return max(400_000, min(16_000_000, taxa))


class _Espectador:
    __slots__ = ("nome", "fps_personalizado", "qualidade_fixa",
                 "atraso_ms", "ultima_sonda_em", "sem_resposta_desde",
                 "ultimo_corte_sem_resposta_em")

    def __init__(self, nome, fps_personalizado, qualidade_fixa):
        self.nome = nome
        self.fps_personalizado = fps_personalizado
        self.qualidade_fixa = qualidade_fixa
        self.atraso_ms = None
        self.ultima_sonda_em = None
        self.sem_resposta_desde = None
        self.ultimo_corte_sem_resposta_em = None


class ControladorQos:
    def __init__(self, largura=1920, altura=1080, fps_alvo=FPS_ALVO_PADRAO,
                 ciclo_s=CICLO_PADRAO_S, relogio=None, rotulo=None):
        _recusar_segredo(rotulo)
        self.largura = int(largura)
        self.altura = int(altura)
        if self.largura <= 0 or self.altura <= 0:
            raise ValueError("resolucao invalida")
        self.fps_alvo = _validar_fps(fps_alvo, "fps_alvo")
        ciclo_s = float(ciclo_s)
        if not (0.5 <= ciclo_s <= 30.0):
            raise ValueError("ciclo fora da faixa")
        self.ciclo_s = ciclo_s
        self.rotulo = rotulo
        self._relogio = relogio or time.monotonic
        self._espectadores = {}
        self.fps_auto = FPS_INICIAL
        self._indice_qualidade_auto = NIVEIS_QUALIDADE.index("equilibrada")
        self._ruins_seguidas = 0
        self._boas_seguidas = 0
        self._ciclos_desde_queda = CICLOS_GUARDA_RESTAURACAO
        self._etapa_congestionamento = 0
        self._ultima_avaliacao_em = None
        self.ciclos = 0
        self.subidas_fps = 0
        self.quedas_fps = 0
        self.quedas_qualidade = 0
        self.subidas_qualidade = 0
        self.cortes_sem_resposta = 0
        self.sondas = 0

    # -- espectadores -------------------------------------------------
    def adicionar_espectador(self, nome, fps_personalizado=None,
                             qualidade_fixa=None):
        _recusar_segredo(nome)
        nome = str(nome).strip()
        if not nome:
            raise ValueError("espectador sem nome")
        if fps_personalizado is not None:
            fps_personalizado = _validar_fps(fps_personalizado,
                                             "fps_personalizado")
        if qualidade_fixa is not None:
            qualidade_fixa = str(qualidade_fixa).lower()
            if qualidade_fixa not in MULTIPLICADOR_QUALIDADE:
                raise ValueError("qualidade_fixa desconhecida")
        atual = self._espectadores.get(nome)
        if atual is not None:
            atual.fps_personalizado = fps_personalizado
            atual.qualidade_fixa = qualidade_fixa
            return atual
        esp = _Espectador(nome, fps_personalizado, qualidade_fixa)
        self._espectadores[nome] = esp
        return esp

    def remover_espectador(self, nome):
        return self._espectadores.pop(str(nome), None) is not None

    # -- sondas --------------------------------------------------------
    def _agora(self, agora):
        if agora is not None:
            return float(agora)
        return float(self._relogio())

    def registrar_sonda(self, nome, atraso_ms, agora=None):
        esp = self._espectadores.get(str(nome))
        if esp is None:
            raise ValueError("espectador desconhecido")
        atraso = float(atraso_ms)
        if atraso < 0:
            raise ValueError("atraso negativo")
        momento = self._agora(agora)
        esp.atraso_ms = atraso
        esp.ultima_sonda_em = momento
        esp.sem_resposta_desde = None
        esp.ultimo_corte_sem_resposta_em = None
        self.sondas += 1
        return atraso

    def registrar_sem_resposta(self, nome, agora=None):
        esp = self._espectadores.get(str(nome))
        if esp is None:
            raise ValueError("espectador desconhecido")
        momento = self._agora(agora)
        if esp.sem_resposta_desde is None:
            base = esp.ultima_sonda_em
            esp.sem_resposta_desde = base if base is not None else momento
        return momento - esp.sem_resposta_desde

    # -- adaptação -----------------------------------------------------
    def _pior_atraso(self):
        valores = [e.atraso_ms for e in self._espectadores.values()
                   if e.atraso_ms is not None]
        return max(valores) if valores else None

    def _cortar_por_sem_resposta(self, momento):
        cortou = False
        for esp in self._espectadores.values():
            if esp.sem_resposta_desde is None:
                continue
            espera = momento - esp.sem_resposta_desde
            if espera <= LIMITE_SEM_RESPOSTA_S:
                continue
            ultimo = esp.ultimo_corte_sem_resposta_em
            if ultimo is not None and momento - ultimo < self.ciclo_s:
                continue
            esp.ultimo_corte_sem_resposta_em = momento
            novo = max(FPS_MINIMO, self.fps_auto // 2)
            if novo < self.fps_auto:
                self.fps_auto = novo
                self.quedas_fps += 1
            self.cortes_sem_resposta += 1
            cortou = True
        return cortou

    def _agir_congestionamento(self):
        # Primeira ação confirmada: cai a taxa (qualidade). Persistindo,
        # cai o FPS. Depois volta a alternar, um degrau por ação.
        if (self._etapa_congestionamento % 2 == 0
                and self._indice_qualidade_auto > 0):
            self._indice_qualidade_auto -= 1
            self.quedas_qualidade += 1
        else:
            novo = max(FPS_MINIMO,
                       self.fps_auto - QUEDA_FPS_CONGESTIONAMENTO)
            if novo < self.fps_auto:
                self.fps_auto = novo
                self.quedas_fps += 1
            elif self._indice_qualidade_auto > 0:
                self._indice_qualidade_auto -= 1
                self.quedas_qualidade += 1
        self._etapa_congestionamento += 1
        self._ciclos_desde_queda = 0
        self._ruins_seguidas = 0

    def _melhorar(self):
        if self._ciclos_desde_queda <= CICLOS_GUARDA_RESTAURACAO:
            return
        if self.fps_auto < self.fps_alvo:
            self.fps_auto = min(self.fps_alvo, self.fps_auto + PASSO_FPS)
            self.subidas_fps += 1
            return
        teto = NIVEIS_QUALIDADE.index("melhor")
        if self._indice_qualidade_auto < teto:
            self._indice_qualidade_auto += 1
            self.subidas_qualidade += 1

    def avaliar(self, agora=None):
        """Um ciclo de ajuste. Fora do ciclo, só devolve os parâmetros."""
        momento = self._agora(agora)
        if (self._ultima_avaliacao_em is not None
                and momento - self._ultima_avaliacao_em < self.ciclo_s):
            return self.parametros()
        self._ultima_avaliacao_em = momento
        self.ciclos += 1
        self._ciclos_desde_queda += 1
        if self._cortar_por_sem_resposta(momento):
            return self.parametros()
        pior = self._pior_atraso()
        if pior is None:
            return self.parametros()
        if pior < LIMITE_ATRASO_BOM_MS:
            self._boas_seguidas += 1
            self._ruins_seguidas = 0
            if self._boas_seguidas >= 2:
                self._melhorar()
                self._boas_seguidas = 0
        else:
            self._ruins_seguidas += 1
            self._boas_seguidas = 0
            if self._ruins_seguidas >= AMOSTRAS_RUINS_PRA_AGIR:
                self._agir_congestionamento()
        return self.parametros()

    # -- saída -----------------------------------------------------------
    def parametros(self):
        """Parâmetros efetivos pro codificador único (pior caso)."""
        qualidade_auto = NIVEIS_QUALIDADE[self._indice_qualidade_auto]
        if not self._espectadores:
            fps = self.fps_auto
            qualidade = qualidade_auto
        else:
            fps = min(
                e.fps_personalizado if e.fps_personalizado is not None
                else self.fps_auto
                for e in self._espectadores.values())
            qualidade = min(
                [e.qualidade_fixa if e.qualidade_fixa is not None
                 else qualidade_auto
                 for e in self._espectadores.values()],
                key=lambda nome_q: MULTIPLICADOR_QUALIDADE[nome_q])
        multiplicador = MULTIPLICADOR_QUALIDADE[qualidade]
        base = taxa_base_bps(self.largura, self.altura)
        return {"fps": fps, "fps_auto": self.fps_auto,
                "fps_alvo": self.fps_alvo, "qualidade": qualidade,
                "qualidade_auto": qualidade_auto,
                "multiplicador": multiplicador, "taxa_base_bps": base,
                "taxa_bps": int(base * multiplicador),
                "espectadores": len(self._espectadores)}

    def resumo(self):
        dados = self.parametros()
        dados.update({"ciclos": self.ciclos, "sondas": self.sondas,
                      "subidas_fps": self.subidas_fps,
                      "quedas_fps": self.quedas_fps,
                      "subidas_qualidade": self.subidas_qualidade,
                      "quedas_qualidade": self.quedas_qualidade,
                      "cortes_sem_resposta": self.cortes_sem_resposta,
                      "ruins_seguidas": self._ruins_seguidas})
        return dados
