#!/usr/bin/env python3
"""Virtux Desk — bomba de quadros do servidor de sessão (recriada).

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir das especificações branding/ESPEC-RECRIACAO-03-sessao-midia.md
(§3 e §6) e ESPEC-RECRIACAO-01-arquitetura.md (§3.2). É a ligação que
faltava entre a captura e o resto do servidor de sessão: puxa o quadro
bruto da fonte de captura, pula o quadro que não mudou, entrega o resto
pro codificador e distribui o pacote pras sessões pela publicação.

O que este módulo faz:

- fonte injetável: qualquer objeto com `capturar()` devolvendo o
  quadro da captura (o `Quadro` de `vd_captura`, com largura, altura,
  dados e stride, ou um dict com largura/altura/pixels), ou uma função
  simples sem argumentos com o mesmo retorno. Fonte que levanta ou
  devolve quadro inválido conta como `captura_falhou`/`invalido` e
  nada é publicado: falha fechada, sem derrubar a bomba;
- normaliza o stride: quadro com enchimento por linha vira pixels
  BGRA contíguos, no tamanho exato que o codificador exige, e quadro
  com campo com cara de segredo é recusado antes de codificar;
- detector de mudanças injetável e opcional (o `DetectorMudancas` de
  `vd_captura`): quadro sem nenhum bloco alterado e que não é o
  primeiro nem troca de resolução é pulado como `sem_mudanca`, sem
  gastar o codificador — tela parada não manda nada, como nas
  referências atuais de streaming remoto. Sem detector, quem pula o
  idêntico é o próprio codificador;
- codificador injetável no contrato de `CodificadorServidor`: recebe
  o dict bruto (largura, altura, pixels, monitor, carimbo) e devolve
  o pacote ou None; None conta pelo motivo que o resumo do
  codificador indicar (pulado ou recusado) e nada é publicado;
- publicação injetável no contrato de `ServidorSessao.publicar_quadro`:
  o pacote sai uma vez e o retorno (quantas sessões receberam) é
  contado; pacote sem nenhuma sessão pronta conta `sem_receptor`,
  sem ser erro — a sessão pode entrar depois e pede chave de novo;
- `passo()` faz um ciclo só e devolve o resultado em linguagem
  simples; `bombear(n)` repete até n ciclos, até `parar()` ou até o
  teto de falhas seguidas de captura (padrão 3, faixa 1 a 100), pra
  uma fonte morta não girar pra sempre. Carimbo vem do relógio
  injetável e só anda pra frente.

O que ele NÃO faz: não captura de verdade (a fonte captura), não
codifica (o codificador codifica), não negocia codec nem abre
transporte, e não guarda quadro, pixel nem pacote em arquivo ou log.

Uso:
    bomba = BombaQuadros(fonte, codificador, servidor.publicar_quadro)
    bomba.passo()
    bomba.bombear(10)
    bomba.resumo()
"""

import time

_CAMPOS_SEGREDO = ("senha", "chave_api", "api_key", "token", "segredo",
                   "password", "secret")


def _tem_cara_de_segredo(quadro):
    if isinstance(quadro, dict):
        for campo in quadro:
            nome = str(campo).lower()
            if any(s in nome for s in _CAMPOS_SEGREDO):
                return True
    return False


def _normalizar(quadro, monitor, carimbo):
    """Quadro da captura -> dict bruto do codificador, ou None."""
    if quadro is None or _tem_cara_de_segredo(quadro):
        return None
    if isinstance(quadro, dict):
        largura = quadro.get("largura", 0) or 0
        altura = quadro.get("altura", 0) or 0
        pixels = quadro.get("pixels", quadro.get("dados"))
        stride = quadro.get("stride", 0) or 0
    else:
        largura = getattr(quadro, "largura", 0) or 0
        altura = getattr(quadro, "altura", 0) or 0
        pixels = getattr(quadro, "dados", None)
        stride = getattr(quadro, "stride", 0) or 0
    if not (isinstance(largura, int) and isinstance(altura, int)):
        return None
    if largura <= 0 or altura <= 0:
        return None
    if isinstance(pixels, (bytearray, memoryview)):
        pixels = bytes(pixels)
    if not isinstance(pixels, bytes):
        return None
    linha = largura * 4
    if stride and stride != linha:
        if len(pixels) < stride * altura:
            return None
        pixels = b"".join(
            pixels[i * stride:i * stride + linha] for i in range(altura))
    if len(pixels) != linha * altura:
        return None
    bruto = {"largura": largura, "altura": altura, "pixels": pixels,
             "monitor": monitor}
    if carimbo is not None:
        bruto["carimbo"] = carimbo
    return bruto


class BombaQuadros:
    def __init__(self, fonte, codificador, publicar, monitor=0,
                 detector=None, relogio=None, teto_falhas_seguidas=3):
        if fonte is None or codificador is None or publicar is None:
            raise ValueError("fonte, codificador e publicar sao obrigatorios")
        if not (1 <= int(teto_falhas_seguidas) <= 100):
            raise ValueError("teto_falhas_seguidas fora da faixa")
        self._fonte = fonte
        self._codificador = codificador
        self._publicar = publicar
        self.monitor = int(monitor)
        self._detector = detector
        self._relogio = relogio or time.monotonic
        self.teto_falhas_seguidas = int(teto_falhas_seguidas)
        self.ultimo_erro = None
        self._parado = False
        self._falhas_seguidas = 0
        self._ultimo_carimbo = None
        self.capturados = 0
        self.publicados = 0
        self.receptores = 0
        self.pulados = {}
        self.recusados = {}

    def _contar(self, mapa, motivo):
        mapa[motivo] = mapa.get(motivo, 0) + 1

    def _capturar(self):
        capturar = getattr(self._fonte, "capturar", None)
        if callable(capturar):
            return capturar()
        if callable(self._fonte):
            return self._fonte()
        raise TypeError("fonte sem capturar()")

    def _carimbo(self):
        try:
            agora = float(self._relogio())
        except Exception:
            return self._ultimo_carimbo
        if self._ultimo_carimbo is not None and agora < self._ultimo_carimbo:
            agora = self._ultimo_carimbo
        self._ultimo_carimbo = agora
        return agora

    def _mudou(self, quadro):
        """True/False pelo detector; None quando não dá pra usar."""
        if self._detector is None:
            return None
        analisar = getattr(self._detector, "analisar", None)
        if not callable(analisar):
            return None
        try:
            resultado = analisar(quadro)
        except Exception:
            return None
        if getattr(resultado, "quadro_inteiro", False):
            return True
        total = getattr(resultado, "total_alterados", None)
        if total is None:
            return None
        return total > 0

    def passo(self):
        """Um ciclo captura -> (muda?) -> codifica -> publica."""
        if self._parado:
            return {"resultado": "parado"}
        try:
            quadro = self._capturar()
        except Exception:
            self.ultimo_erro = "captura_falhou"
            self._falhas_seguidas += 1
            self._contar(self.recusados, "captura_falhou")
            return {"resultado": "captura_falhou"}
        self._falhas_seguidas = 0
        bruto = _normalizar(quadro, self.monitor, self._carimbo())
        if bruto is None:
            self.ultimo_erro = "quadro_invalido"
            self._contar(self.recusados, "invalido")
            return {"resultado": "invalido"}
        self.capturados += 1
        if self._mudou(quadro) is False:
            self._contar(self.pulados, "sem_mudanca")
            return {"resultado": "sem_mudanca"}
        antes = None
        resumo_cod = getattr(self._codificador, "resumo", None)
        if callable(resumo_cod):
            try:
                antes = resumo_cod()
            except Exception:
                antes = None
        pacote = self._codificador.codificar(bruto)
        if pacote is None:
            motivo = "codificador_pulou"
            if isinstance(antes, dict):
                try:
                    depois = resumo_cod()
                    for nome in ("pulados", "recusados"):
                        for chave, valor in depois.get(nome, {}).items():
                            if valor > antes.get(nome, {}).get(chave, 0):
                                motivo = chave
                except Exception:
                    pass
            mapa = self.pulados if motivo == "sem_mudanca" else self.recusados
            if motivo != "sem_mudanca":
                self.ultimo_erro = motivo
            self._contar(mapa, motivo)
            return {"resultado": motivo}
        try:
            recebidos = int(self._publicar(pacote))
        except Exception:
            self.ultimo_erro = "publicacao_falhou"
            self._contar(self.recusados, "publicacao_falhou")
            return {"resultado": "publicacao_falhou"}
        self.publicados += 1
        self.receptores += recebidos
        if recebidos == 0:
            self._contar(self.pulados, "sem_receptor")
            return {"resultado": "sem_receptor", "pacote": pacote}
        return {"resultado": "publicado", "receptores": recebidos,
                "pacote": pacote}

    def bombear(self, ciclos):
        """Repete passo() até n ciclos, parar() ou o teto de falhas."""
        feitos = 0
        while feitos < int(ciclos) and not self._parado:
            resultado = self.passo()
            feitos += 1
            if (resultado["resultado"] == "captura_falhou"
                    and self._falhas_seguidas >= self.teto_falhas_seguidas):
                break
        return feitos

    def parar(self):
        self._parado = True

    def resumo(self):
        return {"capturados": self.capturados,
                "publicados": self.publicados,
                "receptores": self.receptores,
                "pulados": dict(self.pulados),
                "recusados": dict(self.recusados),
                "falhas_seguidas": self._falhas_seguidas,
                "ultimo_erro": self.ultimo_erro,
                "parado": self._parado, "monitor": self.monitor}
