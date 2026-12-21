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
        return list(self._teclas) + [f"mouse:{n}" for n in self._botoes]

    def _agora(self) -> float:
        return float(self.relogio())

    @staticmethod
    def _converter(valor: int, remoto: int, host: int) -> int:
        if remoto <= 0 or host <= 0:
            raise ErroEntrada("resolução inválida para converter coordenada")
        convertido = round(int(valor) * host / remoto)
        return max(0, min(host - 1, convertido))
