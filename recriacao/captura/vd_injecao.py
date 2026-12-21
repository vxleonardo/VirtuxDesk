"""Injeção de entrada do Virtux Desk — núcleo independente de plataforma.

Código novo, escrito do zero em Python puro (só biblioteca padrão), a
partir da especificação de comportamento em
``branding/ESPEC-RECRIACAO-03-sessao-midia.md`` (seção 4, entrada
remota). Nenhum trecho do projeto original foi copiado.

O que este módulo entrega:

- ``Injetor``: a interface que qualquer backend de injeção cumpre
  (mouse absoluto/relativo, botões, rolagem, teclas e texto). Backends
  reais entram por arquivo separado (SendInput no Windows, CGEvent no
  macOS, XTest no X11, uinput no Wayland).
- ``InjetorSimulado``: backend de mentira que só registra os eventos,
  para testes e desenvolvimento sem tocar na máquina de verdade.
- ``ServicoEntrada``: a camada de serviço que recebe os eventos do
  controlador e decide o que pode ser injetado:

  - permissão: sessão "somente ver" ou teclado desligado pelo host
    descarta a entrada — e solta na hora o que estava apertado;
  - sincronia de modificadores: antes de injetar, confere o estado
    real de Ctrl/Alt/Shift/Meta e das travas e corrige divergência;
    ao corrigir uma trava, espera um instante curto pra trava
    "pegar" no host e confere de novo, com uma segunda tentativa
    se o estado ainda divergir (ESPEC-03 §4);
  - vigia de teclas presas: tecla apertada por tempo demais é solta
    sozinha, e tudo é solto quando a sessão termina ou a conexão cai;
  - toque e caneta (ESPEC-02 §5.2, ESPEC-03 §4): eventos de toque
    multitoque por identificador (iniciar/mover/encerrar/cancelar) e
    de caneta (posição, pressão, inclinação e borracha) entram pelo
    mesmo serviço, com coordenadas convertidas como as do mouse,
    toques ativos vigiados e encerrados no fim da sessão — antes
    desta rodada eles nem existiam e cairiam recusados;
  - mouse relativo por conexão (só o deslocamento importa);
  - coordenadas absolutas convertidas da resolução remota para a do
    host, sempre presas dentro da tela.
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

# Botões de mouse aceitos. Qualquer outro nome é recusado.
BOTOES_MOUSE = ("esquerdo", "meio", "direito")

# Modificadores acompanhados pela sincronia e pelo vigia.
MODIFICADORES = ("ctrl", "alt", "shift", "meta")

# Travas acompanhadas pela sincronia (estado ligado/desligado).
TRAVAS = ("numlock", "capslock", "scrolllock")

# Limite de rolagem por evento, em "passos" de roda. Evita que um
# evento malformado role a tela por minutos.
ROLAGEM_MAXIMA = 120

# Fases de um contato de toque. Contato fora desta lista é recusado.
FASES_TOQUE = ("iniciar", "mover", "encerrar", "cancelar")

# Pressão da caneta em milésimos (0 = só pairando, 1000 = pressão
# máxima), como nos eventos de ponteiro das plataformas.
PRESSAO_CANETA_MAXIMA = 1000

# Inclinação da caneta em graus, nos dois eixos.
INCLINACAO_CANETA_MAXIMA = 90

# Tempo padrão até o vigia considerar uma tecla "presa" (segundos).
# Segue a ordem de grandeza da especificação: tempo demais apertada
# sem soltar, como quando a conexão cai no meio de um atalho.
TEMPO_TECLA_PRESA = 360.0

# Espera curta depois de clicar numa trava (NumLock/CapsLock/
# ScrollLock) pra o host registrar a troca antes da tecla seguinte.
ESPERA_TRAVA_SEG = 0.05


class ErroEntrada(ValueError):
    """Evento de entrada inválido ou recusado pela política da sessão."""


@dataclass
class EventoMouse:
    """Movimento de mouse. ``relativo=True`` ignora a posição e usa
    só o deslocamento (dx, dy)."""

    x: int = 0
    y: int = 0
    relativo: bool = False
    dx: int = 0
    dy: int = 0


@dataclass
class EventoBotao:
    """Apertar ou soltar um botão do mouse."""

    botao: str
    apertado: bool


@dataclass
class EventoRolagem:
    """Rolagem nos dois eixos, em passos de roda (positivo = para cima
    no eixo vertical, para a direita no horizontal)."""

    vertical: int = 0
    horizontal: int = 0


@dataclass
class EventoTecla:
    """Tecla por código físico (modo mapa) ou por caractere (modo
    traduzido). Um dos dois campos precisa vir preenchido.

    ``modificadores`` é o estado que o controlador espera encontrar
    no host ao injetar; o serviço corrige o host antes, se divergir.
    """

    apertada: bool
    codigo: str = ""
    caractere: str = ""
    modificadores: frozenset = frozenset()
    travas: frozenset = frozenset()


@dataclass
class EventoToque:
    """Um contato de toque na tela do controlador.

    ``identificador`` distingue contatos simultâneos (multitoque);
    ``fase`` é uma de FASES_TOQUE; x/y são absolutos no referencial
    remoto e convertidos como os do mouse.
    """

    identificador: int
    fase: str
    x: int = 0
    y: int = 0


@dataclass
class EventoCaneta:
    """Evento de caneta (ponteiro de precisão).

    ``pressao`` em milésimos (0..1000); ``apertada`` diz se a ponta
    toca a superfície; inclinações em graus (-90..90); ``borracha``
    usa a ponta de apagar em vez da ponta de escrever.
    """

    x: int = 0
    y: int = 0
    pressao: int = 0
    apertada: bool = False
    inclinacao_x: int = 0
    inclinacao_y: int = 0
    borracha: bool = False


class Injetor(ABC):
    """Interface de um backend de injeção de entrada."""

    @abstractmethod
    def mover_absoluto(self, x: int, y: int) -> None:
        raise NotImplementedError

    @abstractmethod
    def mover_relativo(self, dx: int, dy: int) -> None:
        raise NotImplementedError

    @abstractmethod
    def botao(self, botao: str, apertado: bool) -> None:
        raise NotImplementedError

    @abstractmethod
    def rolar(self, vertical: int, horizontal: int) -> None:
        raise NotImplementedError

    @abstractmethod
    def tecla(self, nome: str, apertada: bool) -> None:
        raise NotImplementedError

    @abstractmethod
    def texto(self, texto: str) -> None:
        raise NotImplementedError

    def toque(self, identificador: int, fase: str, x: int, y: int) -> None:
        """Toque: backend sem suporte falha fechado, nunca finge."""
        raise ErroEntrada("toque_indisponivel_neste_backend")

    def caneta(self, ev: "EventoCaneta", x: int, y: int) -> None:
        """Caneta: backend sem suporte falha fechado, nunca finge."""
        raise ErroEntrada("caneta_indisponivel_neste_backend")

    @abstractmethod
    def estado_tecla(self, nome: str) -> bool:
        """True se a tecla (ou trava) está ativa no host agora."""
        raise NotImplementedError


class InjetorSimulado(Injetor):
    """Backend que só registra, para testes. Nada é injetado de verdade.

    ``estado`` simula o estado real das teclas no "host": o serviço
    lê por ``estado_tecla`` e o simulado atualiza a cada ``tecla``,
    como um sistema operacional faria.
    """

    def __init__(self) -> None:
        self.eventos: list[tuple] = []
        self.estado: dict[str, bool] = {}

    def mover_absoluto(self, x: int, y: int) -> None:
        self.eventos.append(("mover", x, y))

    def mover_relativo(self, dx: int, dy: int) -> None:
        self.eventos.append(("mover_rel", dx, dy))

    def botao(self, botao: str, apertado: bool) -> None:
        self.eventos.append(("botao", botao, apertado))
        self.estado[f"mouse:{botao}"] = apertado

    def rolar(self, vertical: int, horizontal: int) -> None:
        self.eventos.append(("rolar", vertical, horizontal))

    def tecla(self, nome: str, apertada: bool) -> None:
        self.eventos.append(("tecla", nome, apertada))
        if nome in TRAVAS:
            # Trava alterna ao apertar, como no host real: o clique
            # completo liga se estava desligada e desliga se ligada.
            if apertada:
                self.estado[nome] = not bool(self.estado.get(nome, False))
        else:
            self.estado[nome] = apertada

    def texto(self, texto: str) -> None:
        self.eventos.append(("texto", texto))

    def toque(self, identificador: int, fase: str, x: int, y: int) -> None:
        self.eventos.append(("toque", identificador, fase, x, y))
        chave = f"toque:{identificador}"
        if fase in ("iniciar", "mover"):
            self.estado[chave] = True
        else:
            self.estado[chave] = False

    def caneta(self, ev: "EventoCaneta", x: int, y: int) -> None:
        self.eventos.append(("caneta", x, y, ev.pressao, ev.apertada,
                             ev.inclinacao_x, ev.inclinacao_y, ev.borracha))
        self.estado["caneta"] = bool(ev.apertada)

    def estado_tecla(self, nome: str) -> bool:
        return bool(self.estado.get(nome, False))


@dataclass
class _Apertado:
    nome: str
    desde: float


@dataclass
class ServicoEntrada:
    """Serviço de entrada do host: valida, sincroniza e injeta.

    ``relogio`` é injetável para testes (função sem argumentos que
    devolve segundos, como ``time.monotonic``).
    """

    injetor: Injetor
    largura_host: int = 1920
    altura_host: int = 1080
    largura_remota: int = 1920
    altura_remota: int = 1080
    permitir_entrada: bool = True
    permitir_teclado: bool = True
    mouse_relativo: bool = False
    tempo_tecla_presa: float = TEMPO_TECLA_PRESA
    espera_trava_seg: float = ESPERA_TRAVA_SEG
    relogio: object = field(default=time.monotonic, repr=False)
    dormir: object = field(default=time.sleep, repr=False)

    _teclas: dict = field(default_factory=dict, repr=False)
    _botoes: dict = field(default_factory=dict, repr=False)
    _toques: dict = field(default_factory=dict, repr=False)
    _caneta: dict = field(default_factory=dict, repr=False)
    descartados: int = field(default=0, repr=False)
    travas_divergentes: list = field(default_factory=list, repr=False)

    # -- política ---------------------------------------------------

    def definir_permissoes(self, entrada: bool, teclado: bool) -> None:
        """Atualiza as permissões da sessão. Se algo foi desligado,
        solta na hora o que a permissão desligada mantinha apertado:
        esperar o vigia deixaria a tecla presa por minutos."""
        self.permitir_entrada = bool(entrada)
        self.permitir_teclado = bool(teclado)
        if not self.permitir_entrada:
            self.soltar_tudo()
        elif not self.permitir_teclado:
            self._soltar_teclas()

    # -- mouse ------------------------------------------------------

    def mouse_mover(self, ev: EventoMouse) -> bool:
        if not self.permitir_entrada:
            self.descartados += 1
            return False
        if ev.relativo or self.mouse_relativo:
            self.injetor.mover_relativo(int(ev.dx), int(ev.dy))
            return True
        x = self._converter(ev.x, self.largura_remota, self.largura_host)
        y = self._converter(ev.y, self.altura_remota, self.altura_host)
        self.injetor.mover_absoluto(x, y)
        return True

    def mouse_botao(self, ev: EventoBotao) -> bool:
        if ev.botao not in BOTOES_MOUSE:
            raise ErroEntrada(f"botão de mouse desconhecido: {ev.botao!r}")
        if not self.permitir_entrada:
            self.descartados += 1
            return False
        self.injetor.botao(ev.botao, bool(ev.apertado))
        if ev.apertado:
            self._botoes[ev.botao] = _Apertado(ev.botao, self._agora())
        else:
            self._botoes.pop(ev.botao, None)
        return True

    def mouse_clicar(self, botao: str) -> bool:
        """Clique completo: aperta e solta em sequência."""
        if not self.mouse_botao(EventoBotao(botao, True)):
            return False
        return self.mouse_botao(EventoBotao(botao, False))

    def mouse_rolar(self, ev: EventoRolagem) -> bool:
        if not self.permitir_entrada:
            self.descartados += 1
            return False
        v = max(-ROLAGEM_MAXIMA, min(ROLAGEM_MAXIMA, int(ev.vertical)))
        h = max(-ROLAGEM_MAXIMA, min(ROLAGEM_MAXIMA, int(ev.horizontal)))
        if v == 0 and h == 0:
            return False
        self.injetor.rolar(v, h)
        return True

    # -- toque e caneta ----------------------------------------------

    def toque_evento(self, ev: EventoToque) -> bool:
        """Um contato de toque. Fase ou identificador inválidos são
        recusados com ErroEntrada; sem permissão de entrada, o evento
        é descartado e contado, como o mouse. Contato ativo é
        vigiado: fim de sessão, queda e vigia encerram o contato,
        porque nenhum "encerrar" chega depois disso."""
        if ev.fase not in FASES_TOQUE:
            raise ErroEntrada(f"fase de toque desconhecida: {ev.fase!r}")
        if not isinstance(ev.identificador, int) \
                or isinstance(ev.identificador, bool) \
                or ev.identificador < 0:
            raise ErroEntrada("identificador de toque inválido")
        if not self.permitir_entrada:
            self.descartados += 1
            return False
        x = self._converter(ev.x, self.largura_remota, self.largura_host)
        y = self._converter(ev.y, self.altura_remota, self.altura_host)
        self.injetor.toque(ev.identificador, ev.fase, x, y)
        nome = f"toque:{ev.identificador}"
        if ev.fase in ("iniciar", "mover"):
            self._toques[ev.identificador] = _Apertado(nome, self._agora())
        else:
            self._toques.pop(ev.identificador, None)
        return True

    def caneta_evento(self, ev: EventoCaneta) -> bool:
        """Um evento de caneta. Pressão ou inclinação fora da faixa
        são recusadas com ErroEntrada; sem permissão de entrada, o
        evento é descartado e contado. Caneta apertada entra no
        vigia e no soltar tudo, como tecla e botão."""
        if not isinstance(ev.pressao, int) \
                or isinstance(ev.pressao, bool) \
                or not 0 <= ev.pressao <= PRESSAO_CANETA_MAXIMA:
            raise ErroEntrada("pressão de caneta fora da faixa")
        for incl in (ev.inclinacao_x, ev.inclinacao_y):
            if not isinstance(incl, int) or isinstance(incl, bool) \
                    or not -INCLINACAO_CANETA_MAXIMA <= incl \
                    <= INCLINACAO_CANETA_MAXIMA:
                raise ErroEntrada("inclinação de caneta fora da faixa")
        if not self.permitir_entrada:
            self.descartados += 1
            return False
        x = self._converter(ev.x, self.largura_remota, self.largura_host)
        y = self._converter(ev.y, self.altura_remota, self.altura_host)
        self.injetor.caneta(ev, x, y)
        if ev.apertada:
            self._caneta["caneta"] = _Apertado("caneta", self._agora())
            self._caneta["posicao"] = (ev, x, y)
        else:
            self._caneta.pop("caneta", None)
            self._caneta.pop("posicao", None)
        return True

    def _soltar_toques_e_caneta(self) -> list:
        soltos = []
        for ident in list(self._toques):
            try:
                ultimo = self._toques[ident]
                self.injetor.toque(ident, "encerrar", 0, 0)
            except Exception:
                pass
            del self._toques[ident]
            soltos.append(ultimo.nome)
        if "caneta" in self._caneta:
            ev, x, y = self._caneta.get("posicao", (EventoCaneta(), 0, 0))
            solta = EventoCaneta(x=ev.x, y=ev.y, pressao=0, apertada=False,
                                 inclinacao_x=ev.inclinacao_x,
                                 inclinacao_y=ev.inclinacao_y,
                                 borracha=ev.borracha)
            try:
                self.injetor.caneta(solta, x, y)
            except Exception:
                pass
            self._caneta.pop("caneta", None)
            self._caneta.pop("posicao", None)
            soltos.append("caneta")
        return soltos

    # -- teclado ------------------------------------------------------

    def tecla_evento(self, ev: EventoTecla) -> bool:
        nome = (ev.codigo or ev.caractere or "").strip()
        if not nome:
            raise ErroEntrada("evento de tecla sem código nem caractere")
        if not (self.permitir_entrada and self.permitir_teclado):
            self.descartados += 1
            return False
        if ev.apertada:
            self._sincronizar(ev)
        self.injetor.tecla(nome, bool(ev.apertada))
        if ev.apertada:
            self._teclas[nome] = _Apertado(nome, self._agora())
        else:
            self._teclas.pop(nome, None)
        return True

    def tecla_clicar(self, codigo: str = "", caractere: str = "",
                     modificadores: frozenset = frozenset(),
                     travas: frozenset = frozenset()) -> bool:
        """Tecla completa: aperta e solta em sequência."""
        base = dict(codigo=codigo, caractere=caractere,
                    modificadores=modificadores, travas=travas)
        if not self.tecla_evento(EventoTecla(apertada=True, **base)):
            return False
        return self.tecla_evento(EventoTecla(apertada=False, **base))

    def digitar_texto(self, texto: str) -> bool:
        """Sequência de texto (modo traduzido), pelo backend."""
        if not texto:
            return False
        if not (self.permitir_entrada and self.permitir_teclado):
            self.descartados += 1
            return False
        self.injetor.texto(str(texto))
        return True

    # -- sincronia, vigia e encerramento ------------------------------

    def _sincronizar(self, ev: EventoTecla) -> None:
        """Corrige modificadores e travas divergentes antes de injetar.

        O controlador diz o estado esperado; o host diz o real. Quem
        diverge é apertado ou solto aqui, na ordem fixa das listas,
        para o atalho sair como o controlador mandou.
        """
        for nome in MODIFICADORES:
            esperado = nome in ev.modificadores
            if self.injetor.estado_tecla(nome) != esperado:
                self.injetor.tecla(nome, esperado)
                if esperado:
                    self._teclas[nome] = _Apertado(nome, self._agora())
                else:
                    self._teclas.pop(nome, None)
        for nome in TRAVAS:
            esperado = nome in ev.travas
            if self.injetor.estado_tecla(nome) != esperado:
                self._alternar_trava(nome, esperado)

    def _alternar_trava(self, nome: str, esperado: bool) -> None:
        """Clica na trava, espera pegar e confere; tenta mais uma vez.

        Trava muda com um clique completo, não com "segurar". Sem a
        espera curta, a tecla seguinte pode sair com a trava ainda no
        estado antigo em hosts lentos. Se nem a segunda tentativa
        fizer o estado bater, a divergência fica registrada em
        ``travas_divergentes`` pra sessão saber, sem ficar clicando
        em laço.
        """
        for _ in range(2):
            self.injetor.tecla(nome, True)
            self.injetor.tecla(nome, False)
            if self.espera_trava_seg > 0:
                self.dormir(float(self.espera_trava_seg))
            if self.injetor.estado_tecla(nome) == esperado:
                return
        self.travas_divergentes.append(nome)

    def vigia(self) -> list:
        """Solta o que está apertado há tempo demais. Devolve os nomes
        soltos. Chamado periodicamente pelo laço da sessão."""
        agora = self._agora()
        soltos = []
        for nome, ap in list(self._teclas.items()):
            if agora - ap.desde >= self.tempo_tecla_presa:
                self.injetor.tecla(nome, False)
                del self._teclas[nome]
                soltos.append(nome)
        for nome, ap in list(self._botoes.items()):
            if agora - ap.desde >= self.tempo_tecla_presa:
                self.injetor.botao(nome, False)
                del self._botoes[nome]
                soltos.append(f"mouse:{nome}")
        for ident, ap in list(self._toques.items()):
            if agora - ap.desde >= self.tempo_tecla_presa:
                try:
                    self.injetor.toque(ident, "encerrar", 0, 0)
                except Exception:
                    pass
                del self._toques[ident]
                soltos.append(ap.nome)
        ap = self._caneta.get("caneta")
        if ap is not None and agora - ap.desde >= self.tempo_tecla_presa:
            # Solta só a caneta, sem encerrar os toques junto.
            ev, x, y = self._caneta.get("posicao", (EventoCaneta(), 0, 0))
            solta = EventoCaneta(x=ev.x, y=ev.y, pressao=0,
                                 apertada=False,
                                 inclinacao_x=ev.inclinacao_x,
                                 inclinacao_y=ev.inclinacao_y,
                                 borracha=ev.borracha)
            try:
                self.injetor.caneta(solta, x, y)
            except Exception:
                pass
            self._caneta.pop("caneta", None)
            self._caneta.pop("posicao", None)
            soltos.append("caneta")
        return soltos

    def soltar_tudo(self) -> list:
        """Solta todas as teclas e botões registrados. Usado no fim da
        sessão e quando a conexão cai: nenhum "soltar" vai chegar
        depois disso, então o que ficar apertado fica preso."""
        soltos = self._soltar_teclas()
        for nome in list(self._botoes):
            self.injetor.botao(nome, False)
            del self._botoes[nome]
            soltos.append(f"mouse:{nome}")
        soltos.extend(self._soltar_toques_e_caneta())
        return soltos

    def encerrar_sessao(self) -> list:
        return self.soltar_tudo()

    def conexao_caiu(self) -> list:
        return self.soltar_tudo()

    def _soltar_teclas(self) -> list:
        soltos = []
        for nome in list(self._teclas):
            self.injetor.tecla(nome, False)
            del self._teclas[nome]
            soltos.append(nome)
        return soltos

    # -- utilidades ---------------------------------------------------

    def apertados(self) -> list:
        """Nomes do que está apertado agora (teclas e botões)."""
        nomes = list(self._teclas) + [f"mouse:{n}" for n in self._botoes]
        nomes += [f"toque:{i}" for i in self._toques]
        if "caneta" in self._caneta:
            nomes.append("caneta")
        return nomes

    def _agora(self) -> float:
        return float(self.relogio())

    @staticmethod
    def _converter(valor: int, remoto: int, host: int) -> int:
        if remoto <= 0 or host <= 0:
            raise ErroEntrada("resolução inválida para converter coordenada")
        convertido = round(int(valor) * host / remoto)
        return max(0, min(host - 1, convertido))
