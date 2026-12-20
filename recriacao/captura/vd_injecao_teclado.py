"""Modos de teclado e vigia periódico do Virtux Desk — código novo.

Escrito do zero em Python puro (só biblioteca padrão), a partir da
especificação de comportamento em
``branding/ESPEC-RECRIACAO-03-sessao-midia.md`` (seção 4) e do
comportamento público dos modos de teclado do acesso remoto atual:
mapa, traduzido e legado. Nenhum trecho de outro projeto foi copiado.

O que este módulo entrega:

- ``ModosTeclado``: a preferência do prestador, guardada num arquivo
  JSON no diretório de dados do usuário, FORA do repositório. Vale um
  modo padrão e, se ele quiser, um modo por aparelho; o do aparelho
  vence o padrão. Modo desconhecido é recusado com a lista dos modos.
  Campo com cara de segredo no arquivo faz o arquivo inteiro ser
  ignorado (fica o padrão) e nunca é gravado de volta.
- ``traduzir()``: decide, pelo modo vigente, o que um evento de tecla
  vira no host — código físico (mapa), texto (traduzido, só pra tecla
  imprimível sem Ctrl/Alt/Meta, com queda pro mapa nas demais) ou
  caractere pra consulta no host (legado, com especiais por código).
- ``aplicar()``: entrega a decisão ao ``ServicoEntrada`` recriado,
  pelo caminho que ele já tem (``tecla_evento`` ou ``digitar_texto``).
- ``VigiaPeriodico``: o laço que chama ``vigia()`` do serviço de
  entrada de tempos em tempos, com dormir injetável e parada limpa;
  sem esse laço, tecla presa só soltaria no próximo evento.
"""

from __future__ import annotations

import json
import time
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

MODOS = ("mapa", "traduzido", "legado")
MODO_PADRAO = "mapa"

_ALIASES = {
    "mapa": "mapa", "map": "mapa", "mapear": "mapa",
    "traduzido": "traduzido", "translate": "traduzido",
    "traducao": "traduzido", "tradução": "traduzido",
    "legado": "legado", "legacy": "legado",
}

# Teclas que nunca viram texto, em nenhum modo: vão sempre por código.
ESPECIAIS = frozenset({
    "enter", "escape", "esc", "tab", "backspace", "delete", "insert",
    "home", "end", "pageup", "pagedown", "up", "down", "left", "right",
    "f1", "f2", "f3", "f4", "f5", "f6", "f7", "f8", "f9", "f10",
    "f11", "f12", "ctrl", "alt", "shift", "meta", "capslock",
    "numlock", "scrolllock", "printscreen", "pause",
})

_MODS_FORTES = frozenset({"ctrl", "alt", "meta"})

_PALAVRAS_SEGREDO = ("chave", "senha", "token", "segredo", "secret",
                     "password", "api_key", "apikey", "credencial")


class ErroModoTeclado(ValueError):
    """Modo desconhecido, evento sem o campo que o modo exige ou
    dado com cara de segredo."""


def _tem_segredo(texto) -> bool:
    t = str(texto).lower()
    return any(p in t for p in _PALAVRAS_SEGREDO)


def normalizar_modo(valor) -> str:
    chave = str(valor or "").strip().lower()
    if chave in _ALIASES:
        return _ALIASES[chave]
    raise ErroModoTeclado(
        f"modo de teclado desconhecido: {valor!r}; use um de {list(MODOS)}")


def _sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texto)
                   if unicodedata.category(c) != "Mn")


@dataclass
class DecisaoTecla:
    modo: str
    tipo: str            # "codigo", "texto" ou "caractere"
    valor: str
    caiu_para_mapa: bool = False

    def como_dict(self) -> dict:
        return {"modo": self.modo, "tipo": self.tipo, "valor": self.valor,
                "caiu_para_mapa": self.caiu_para_mapa}


def traduzir(evento, modo: str) -> DecisaoTecla:
    """Decide o que o evento vira no host, pelo modo. Só consulta.

    ``evento`` pode ser um ``EventoTecla`` do serviço de entrada ou um
    dict com codigo/caractere/modificadores/apertada.
    """
    modo = normalizar_modo(modo)
    if isinstance(evento, dict):
        codigo = str(evento.get("codigo") or "").strip()
        caractere = str(evento.get("caractere") or "")
        mods = frozenset(str(m).lower() for m in evento.get("modificadores") or ())
        apertada = bool(evento.get("apertada", True))
    else:
        codigo = str(getattr(evento, "codigo", "") or "").strip()
        caractere = str(getattr(evento, "caractere", "") or "")
        mods = frozenset(str(m).lower() for m in getattr(evento, "modificadores", ()))
        apertada = bool(getattr(evento, "apertada", True))
    if not codigo and not caractere:
        raise ErroModoTeclado("evento de tecla sem código nem caractere")
    especial = _sem_acento(codigo.lower()) in ESPECIAIS if codigo else False

    if modo == "mapa":
        if not codigo:
            raise ErroModoTeclado("modo mapa exige o código físico da tecla")
        return DecisaoTecla(modo, "codigo", codigo)

    if modo == "traduzido":
        imprimivel = bool(caractere) and all(c.isprintable() for c in caractere)
        if apertada and imprimivel and not especial and not (mods & _MODS_FORTES):
            return DecisaoTecla(modo, "texto", caractere)
        if codigo:
            return DecisaoTecla(modo, "codigo", codigo,
                                caiu_para_mapa=bool(caractere))
        # Soltar (ou atalho sem código) usa o próprio caractere como nome.
        return DecisaoTecla(modo, "codigo", caractere,
                            caiu_para_mapa=True)

    # legado: caractere é consultado no host; especial vai por código.
    if caractere and not especial:
        return DecisaoTecla(modo, "caractere", caractere)
    if codigo:
        return DecisaoTecla(modo, "codigo", codigo)
    return DecisaoTecla(modo, "caractere", caractere)


@dataclass
class ModosTeclado:
    """Preferência de modo de teclado, guardada fora do repositório."""

    diretorio_dados: object = None
    _padrao: str = field(default=MODO_PADRAO, repr=False)
    _por_aparelho: dict = field(default_factory=dict, repr=False)
    avisos: list = field(default_factory=list, repr=False)

    ARQUIVO = "injecao-teclado.json"

    def __post_init__(self):
        self._padrao = normalizar_modo(self._padrao)
        if self.diretorio_dados is not None:
            self._carregar()

    # -- consulta ---------------------------------------------------
    def modo_para(self, aparelho=None) -> str:
        if aparelho is not None and str(aparelho) in self._por_aparelho:
            return self._por_aparelho[str(aparelho)]
        return self._padrao

    def resumo(self) -> dict:
        return {"padrao": self._padrao,
                "por_aparelho": dict(self._por_aparelho),
                "modos": list(MODOS)}

    # -- mudança ------------------------------------------------------
    def definir_padrao(self, modo) -> str:
        self._padrao = normalizar_modo(modo)
        self._salvar()
        return self._padrao

    def definir_para(self, aparelho, modo) -> str:
        aparelho = str(aparelho or "").strip()
        if not aparelho:
            raise ErroModoTeclado("aparelho vazio")
        if _tem_segredo(aparelho):
            raise ErroModoTeclado("identificador de aparelho recusado")
        self._por_aparelho[aparelho] = normalizar_modo(modo)
        self._salvar()
        return self._por_aparelho[aparelho]

    def limpar_para(self, aparelho) -> bool:
        if self._por_aparelho.pop(str(aparelho), None) is None:
            return False
        self._salvar()
        return True

    # -- decisão e aplicação -------------------------------------------
    def traduzir_para(self, evento, aparelho=None) -> DecisaoTecla:
        return traduzir(evento, self.modo_para(aparelho))

    def aplicar(self, servico, evento, aparelho=None) -> bool:
        """Entrega o evento ao ServicoEntrada pelo caminho do modo.

        Texto só serve pra apertar: soltar sempre vai por código, pra
        não deixar tecla presa do outro lado.
        """
        decisao = self.traduzir_para(evento, aparelho)
        if isinstance(evento, dict):
            apertada = bool(evento.get("apertada", True))
            mods = frozenset(evento.get("modificadores") or ())
            travas = frozenset(evento.get("travas") or ())
        else:
            apertada = bool(getattr(evento, "apertada", True))
            mods = frozenset(getattr(evento, "modificadores", ()))
            travas = frozenset(getattr(evento, "travas", ()))
        if decisao.tipo == "texto" and apertada:
            return bool(servico.digitar_texto(decisao.valor))
        from vd_injecao import EventoTecla
        return bool(servico.tecla_evento(EventoTecla(
            apertada=apertada, codigo=decisao.valor, modificadores=mods,
            travas=travas)))

    # -- arquivo --------------------------------------------------------
    def _caminho(self):
        return Path(self.diretorio_dados) / self.ARQUIVO

    def _salvar(self) -> None:
        if self.diretorio_dados is None:
            return
        caminho = self._caminho()
        caminho.parent.mkdir(parents=True, exist_ok=True)
        dados = {"versao": 1, "padrao": self._padrao,
                 "por_aparelho": dict(self._por_aparelho)}
        tmp = caminho.with_suffix(".tmp")
        tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        tmp.replace(caminho)

    def _carregar(self) -> None:
        caminho = self._caminho()
        if not caminho.exists():
            return
        try:
            dados = json.loads(caminho.read_text(encoding="utf-8"))
        except Exception:
            self.avisos.append("arquivo de modos de teclado ilegível; padrão usado")
            return
        if not isinstance(dados, dict) or any(
                _tem_segredo(k) for k in dados):
            self.avisos.append("arquivo com campo de segredo ignorado")
            return
        try:
            if dados.get("padrao"):
                self._padrao = normalizar_modo(dados["padrao"])
            for ap, modo in (dados.get("por_aparelho") or {}).items():
                if _tem_segredo(ap):
                    continue
                self._por_aparelho[str(ap)] = normalizar_modo(modo)
        except ErroModoTeclado:
            self._por_aparelho.clear()
            self.avisos.append("modo inválido no arquivo; padrão usado")


@dataclass
class VigiaPeriodico:
    """Laço que chama o vigia do serviço de entrada sem parar a sessão.

    ``dormir`` é injetável (padrão: ``time.sleep``); ``rodar`` devolve
    quantas passagens fez e quantas teclas soltou no total.
    """

    servico: object
    intervalo: float = 10.0
    dormir: object = field(default=time.sleep, repr=False)
    _parado: bool = field(default=False, repr=False)

    def __post_init__(self):
        if not (1.0 <= float(self.intervalo) <= 300.0):
            raise ErroModoTeclado("intervalo do vigia fora da faixa 1 a 300 s")

    def parar(self) -> None:
        self._parado = True

    def passo(self) -> list:
        return list(self.servico.vigia())

    def rodar(self, max_passos=None) -> dict:
        self._parado = False
        passos = 0
        soltos = 0
        while not self._parado:
            soltos += len(self.passo())
            passos += 1
            if max_passos is not None and passos >= int(max_passos):
                break
            self.dormir(float(self.intervalo))
        return {"passos": passos, "soltos": soltos}
