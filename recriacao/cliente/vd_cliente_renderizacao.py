#!/usr/bin/env python3
"""Virtux Desk — renderizacao do cliente (recriado).

Codigo novo e original, em Python puro (biblioteca padrao), escrito a
partir das especificacoes branding/ESPEC-RECRIACAO-03-sessao-midia.md
(§3 e §6, ultimo passo da cadeia: exibicao) e
ESPEC-RECRIACAO-01-arquitetura.md (§3.1). Fica depois do
decodificador (`vd_cliente_decodificador.py`): recebe o quadro bruto
ja decodificado e decide ONDE e EM QUE TAMANHO ele aparece na
superficie local, sem desenhar pixel nenhum aqui.

O que este modulo faz:

- modos de exibicao no espirito do View Mode do AnyDesk (Original,
  Optimize display/shrink, Optimize screen usage/stretch):
  "ajustar" mantem a proporcao e centraliza com faixas (letterbox),
  "original" e 1:1 ancorado no canto com recorte do que nao cabe,
  "esticar" preenche a superficie inteira mesmo distorcendo, e
  "inteiro" usa o maior fator inteiro que cabe (1:1 quando nem 1x
  cabe), pra quem quer pixel nitido sem interpolacao;
- `calcular_destino()` puro: dado quadro x superficie x modo, devolve
  escala(s), retangulo de destino preso na superficie e as faixas;
  dimensao invalida ou modo desconhecido recusa (falha fechada);
- quadro validado antes de apresentar: dict com largura/altura
  positivas dentro do teto, formato BGRA e pixels com o tamanho
  exato (largura*altura*4); campo com cara de segredo no quadro e
  recusado e nunca entra no resumo;
- superficie injetavel: objeto com `apresentar(quadro, destino,
  cursor)` e, se tiver, `fechar()`. Sem superficie, o padrao e
  dry-run: so registra o ultimo quadro apresentado (metadados, sem
  guardar os pixels) — nenhuma janela e fingida aqui; a superficie
  real (Flutter/textura) entra atras dessa injecao;
- cursor por cima: `aplicar_cursor()` guarda a ultima forma/posicao
  no referencial remoto (compativel com o evento de
  `vd_cliente_cursor.como_callback()`); a cada apresentacao a
  posicao e traduzida pro referencial da superficie pelo destino
  atual e so acompanha se o cursor estiver visivel e dentro do
  retangulo de destino;
- caminho de volta do clique: `ponto_para_remoto(x, y)` traduz um
  ponto da superficie pro referencial remoto usando o ultimo
  destino; ponto na faixa (letterbox) ou fora devolve None — clique
  na faixa nunca vira clique no remoto;
- ordem de apresentacao guardada na ultima milha: o quadro bruto
  do decodificador traz `seq` e `monitor`; quadro com `seq` menor
  ou igual a ultima apresentada DAQUELE monitor e atrasado ou
  repetido e e descartado sem tocar na superficie
  (`fora_de_ordem` no resumo) — sem isso, um quadro velho do
  monitor anterior chegando depois da troca (ESPEC-03 §8) era
  desenhado por cima do novo e devolvia destino/cursor pro
  referencial errado. Troca de monitor recomeca a sequencia
  daquele monitor (cada servico de video tem a sua); quadro sem
  `seq` segue aceito (quadro bruto direto), `seq` que nao e
  inteiro e recusada, e `seq`/`monitor`/`carimbo` validos ficam
  registrados em `ultimo_apresentado`, sem pixels;
- o campo `chave` da saida do decodificador NAO e segredo: e a
  flag booleana de quadro-chave (keyframe, ESPEC-03 §3) que ele
  entrega em todo quadro bruto. So esse nome exato, com valor
  bool, e aceito e fica registrado em `ultimo_apresentado`;
  `chave` com outro tipo, e qualquer nome composto com cara de
  segredo (`chave_api`, `minha_chave`, `senha`, `token`...),
  segue recusado como `quadro_com_segredo` — sem essa distincao
  a ligacao decodificador -> renderizador recusava 100% dos
  quadros decodificados;
- troca de superficie (resize) ou de modo recalcula no proximo
  quadro, sem derrubar a sessao; erro da superficie encerra o
  renderizador fechado e o motivo fica em `ultimo_erro`;
- conta apresentados, recusados e trocas em `resumo()`, sem pixels
  e sem segredo.

O que ele NAO faz: nao decodifica (isso e do decodificador), nao
desenha (isso e da superficie injetada) e nao envia entrada (a
traducao so devolve a coordenada; quem manda e o cliente).

Uso:
    rend = RenderizadorCliente(largura=1280, altura=800,
                               modo="ajustar", superficie=tela_real)
    rend.receber(quadro_bruto)          # saida do decodificador
    rend.aplicar_cursor(evento_cursor)  # saida do vd_cliente_cursor
    rend.ponto_para_remoto(640, 400)    # clique -> coord. remota
    rend.fechar()
"""

MODOS = ("ajustar", "original", "esticar", "inteiro")
TETO_LARGURA = 7680
TETO_ALTURA = 4320
_CAMPOS_SEGREDO = ("senha", "password", "token", "chave", "secret",
                   "api_key", "apikey", "credencial")


def _tem_cara_de_segredo(chave):
    nome = str(chave).lower()
    return any(trecho in nome for trecho in _CAMPOS_SEGREDO)


def _segredo_no_quadro(quadro):
    """True se algum campo do quadro tem cara de segredo.

    Unica excecao: o campo exato `chave` com valor bool, que e a
    flag de quadro-chave da saida do decodificador, nao um segredo.
    `chave` com valor de outro tipo volta a ser segredo.
    """
    for nome, valor in quadro.items():
        if nome == "chave" and isinstance(valor, bool):
            continue
        if _tem_cara_de_segredo(nome):
            return True
    return False


def _dimensao_valida(valor, teto):
    return (isinstance(valor, int) and not isinstance(valor, bool)
            and 0 < valor <= teto)


def calcular_destino(largura_quadro, altura_quadro, largura_tela,
                     altura_tela, modo="ajustar"):
    """Retangulo de destino do quadro na superficie (funcao pura).

    Devolve dict com escala_x/escala_y, x/y/largura/altura do
    retangulo (sempre dentro da superficie) e `faixas` True quando
    sobra superficie fora do retangulo. Levanta ValueError com
    motivo curto se qualquer dimensao ou o modo for invalido.
    """
    if modo not in MODOS:
        raise ValueError("modo_invalido")
    if not _dimensao_valida(largura_quadro, TETO_LARGURA):
        raise ValueError("largura_quadro_invalida")
    if not _dimensao_valida(altura_quadro, TETO_ALTURA):
        raise ValueError("altura_quadro_invalida")
    if not _dimensao_valida(largura_tela, TETO_LARGURA):
        raise ValueError("largura_tela_invalida")
    if not _dimensao_valida(altura_tela, TETO_ALTURA):
        raise ValueError("altura_tela_invalida")

    if modo == "esticar":
        escala_x = largura_tela / largura_quadro
        escala_y = altura_tela / altura_quadro
        dest_w, dest_h = largura_tela, altura_tela
    elif modo == "original":
        escala_x = escala_y = 1.0
        dest_w = min(largura_quadro, largura_tela)
        dest_h = min(altura_quadro, altura_tela)
    elif modo == "inteiro":
        fator = min(largura_tela // largura_quadro,
                    altura_tela // altura_quadro)
        if fator < 1:
            fator = 1
            escala_x = escala_y = 1.0
            dest_w = min(largura_quadro, largura_tela)
            dest_h = min(altura_quadro, altura_tela)
        else:
            escala_x = escala_y = float(fator)
            dest_w = largura_quadro * fator
            dest_h = altura_quadro * fator
    else:  # ajustar
        escala = min(largura_tela / largura_quadro,
                     altura_tela / altura_quadro)
        escala_x = escala_y = escala
        dest_w = max(1, int(largura_quadro * escala))
        dest_h = max(1, int(altura_quadro * escala))

    x = (largura_tela - dest_w) // 2 if modo != "original" else 0
    y = (altura_tela - dest_h) // 2 if modo != "original" else 0
    return {
        "modo": modo,
        "escala_x": escala_x,
        "escala_y": escala_y,
        "x": x, "y": y, "largura": dest_w, "altura": dest_h,
        "faixas": dest_w < largura_tela or dest_h < altura_tela,
    }


class RenderizadorCliente:
    """Apresenta quadros brutos numa superficie injetavel."""

    def __init__(self, largura, altura, modo="ajustar",
                 superficie=None):
        if not _dimensao_valida(largura, TETO_LARGURA):
            raise ValueError("largura_tela_invalida")
        if not _dimensao_valida(altura, TETO_ALTURA):
            raise ValueError("altura_tela_invalida")
        if modo not in MODOS:
            raise ValueError("modo_invalido")
        self._largura_tela = largura
        self._altura_tela = altura
        self._modo = modo
        self._superficie = superficie
        self._fechado = False
        self.ultimo_erro = None
        self._destino = None
        self._quadro_dim = None
        self._cursor = None
        self._apresentados = 0
        self._recusados = 0
        self._fora_de_ordem = 0
        self._ultima_seq = {}
        self._ultimo_monitor = None
        self._trocas = 0
        self.ultimo_apresentado = None

    # -- configuracao -------------------------------------------------
    def redimensionar(self, largura, altura):
        if self._fechado:
            return False
        if (not _dimensao_valida(largura, TETO_LARGURA)
                or not _dimensao_valida(altura, TETO_ALTURA)):
            self._recusados += 1
            self.ultimo_erro = "superficie_invalida"
            return False
        if (largura, altura) != (self._largura_tela, self._altura_tela):
            self._largura_tela, self._altura_tela = largura, altura
            self._trocas += 1
            self._destino = None
        return True

    def definir_modo(self, modo):
        if self._fechado or modo not in MODOS:
            if not self._fechado:
                self._recusados += 1
                self.ultimo_erro = "modo_invalido"
            return False
        if modo != self._modo:
            self._modo = modo
            self._trocas += 1
            self._destino = None
        return True

    # -- cursor --------------------------------------------------------
    def aplicar_cursor(self, evento):
        """Guarda o ultimo cursor (referencial remoto)."""
        if self._fechado or not isinstance(evento, dict):
            return False
        if any(_tem_cara_de_segredo(k) for k in evento):
            self._recusados += 1
            self.ultimo_erro = "cursor_com_segredo"
            return False
        try:
            x = int(evento.get("x", 0))
            y = int(evento.get("y", 0))
        except (TypeError, ValueError):
            self._recusados += 1
            self.ultimo_erro = "cursor_invalido"
            return False
        self._cursor = {
            "x": x, "y": y,
            "visivel": bool(evento.get("visivel", True)),
            "forma_id": evento.get("forma_id"),
        }
        return True

    def _cursor_na_tela(self):
        if not self._cursor or not self._cursor["visivel"]:
            return None
        if not self._destino or not self._quadro_dim:
            return None
        dest = self._destino
        qw, qh = self._quadro_dim
        rx, ry = self._cursor["x"], self._cursor["y"]
        if not (0 <= rx < qw and 0 <= ry < qh):
            return None
        tx = dest["x"] + int(rx * dest["escala_x"])
        ty = dest["y"] + int(ry * dest["escala_y"])
        if not (dest["x"] <= tx < dest["x"] + dest["largura"]
                and dest["y"] <= ty < dest["y"] + dest["altura"]):
            return None
        return {"x": tx, "y": ty, "forma_id": self._cursor["forma_id"]}

    # -- quadros -------------------------------------------------------
    def receber(self, quadro):
        """Valida e apresenta um quadro bruto. True se apresentou."""
        if self._fechado:
            return False
        motivo = self._validar_quadro(quadro)
        if motivo is not None:
            self._recusados += 1
            self.ultimo_erro = motivo
            return False
        seq = quadro.get("seq")
        if seq is not None and (not isinstance(seq, int)
                                or isinstance(seq, bool)):
            self._recusados += 1
            self.ultimo_erro = "seq_invalida"
            return False
        monitor = quadro.get("monitor", 0)
        if not isinstance(monitor, int) or isinstance(monitor, bool):
            monitor = 0
        if seq is not None:
            ultima = self._ultima_seq.get(monitor)
            if ultima is not None and seq <= ultima:
                self._recusados += 1
                self._fora_de_ordem += 1
                self.ultimo_erro = "quadro_fora_de_ordem"
                return False
        qw, qh = quadro["largura"], quadro["altura"]
        destino = calcular_destino(qw, qh, self._largura_tela,
                                   self._altura_tela, self._modo)
        self._destino = destino
        self._quadro_dim = (qw, qh)
        cursor = self._cursor_na_tela()
        if self._superficie is not None:
            try:
                self._superficie.apresentar(quadro, destino, cursor)
            except Exception:
                self.ultimo_erro = "superficie_falhou"
                self.fechar()
                return False
        self._apresentados += 1
        if seq is not None:
            self._ultima_seq[monitor] = seq
        self._ultimo_monitor = monitor
        self.ultimo_apresentado = {
            "largura": qw, "altura": qh, "destino": dict(destino),
            "cursor": cursor, "seq": seq, "monitor": monitor,
            "carimbo": quadro.get("carimbo"),
            "chave": quadro.get("chave"),
        }
        return True

    @staticmethod
    def _validar_quadro(quadro):
        if not isinstance(quadro, dict):
            return "quadro_invalido"
        if _segredo_no_quadro(quadro):
            return "quadro_com_segredo"
        if not _dimensao_valida(quadro.get("largura"), TETO_LARGURA):
            return "largura_quadro_invalida"
        if not _dimensao_valida(quadro.get("altura"), TETO_ALTURA):
            return "altura_quadro_invalida"
        if quadro.get("formato", "BGRA") != "BGRA":
            return "formato_invalido"
        pixels = quadro.get("pixels")
        if not isinstance(pixels, (bytes, bytearray)):
            return "pixels_invalidos"
        esperado = quadro["largura"] * quadro["altura"] * 4
        if len(pixels) != esperado:
            return "pixels_divergentes"
        return None

    def como_callback(self):
        """Callback pro `ao_entregar` do decodificador."""
        return self.receber

    # -- caminho de volta ----------------------------------------------
    def ponto_para_remoto(self, x, y):
        """Ponto da superficie -> referencial remoto, ou None."""
        if self._fechado or not self._destino or not self._quadro_dim:
            return None
        dest = self._destino
        if not (dest["x"] <= x < dest["x"] + dest["largura"]
                and dest["y"] <= y < dest["y"] + dest["altura"]):
            return None
        qw, qh = self._quadro_dim
        rx = int((x - dest["x"]) / dest["escala_x"])
        ry = int((y - dest["y"]) / dest["escala_y"])
        return {"x": min(max(rx, 0), qw - 1),
                "y": min(max(ry, 0), qh - 1)}

    # -- vida util -------------------------------------------------------
    def resumo(self):
        return {
            "modo": self._modo,
            "superficie": [self._largura_tela, self._altura_tela],
            "apresentados": self._apresentados,
            "recusados": self._recusados,
            "fora_de_ordem": self._fora_de_ordem,
            "ultimo_monitor": self._ultimo_monitor,
            "ultimas_seq": dict(self._ultima_seq),
            "trocas": self._trocas,
            "fechado": self._fechado,
            "ultimo_erro": self.ultimo_erro,
        }

    def fechar(self):
        if self._fechado:
            return
        self._fechado = True
        self._destino = None
        if self._superficie is not None:
            fechar = getattr(self._superficie, "fechar", None)
            if callable(fechar):
                try:
                    fechar()
                except Exception:
                    pass
            self._superficie = None
