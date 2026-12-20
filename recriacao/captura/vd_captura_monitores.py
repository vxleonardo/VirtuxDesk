"""Capturador por monitor do Virtux Desk — um capturador por indice.

Codigo novo, escrito do zero em Python puro (so biblioteca padrao), a
partir da especificacao de comportamento em
``branding/ESPEC-RECRIACAO-03-sessao-midia.md`` e do comportamento
publico de troca de monitor do AnyDesk/RustDesk: cada monitor remoto
tem um numero, a sessao captura um monitor por vez e trocar de monitor
nao derruba a sessao.

O que este modulo entrega:

- ``Monitor``: geometria de um monitor (indice, origem x/y na tela
  virtual, largura, altura, principal e nome publico).
- ``GerenciadorCapturaMonitores``: enumera os monitores por uma
  enumeracao injetavel, cria a fonte de captura de cada monitor sob
  demanda por uma fabrica injetavel, guarda a fonte aberta por indice,
  seleciona o monitor atual, captura so dele e fecha as fontes dos
  monitores que sumiram quando a topologia muda.
- Sem fabrica de fonte, capturar falha fechado: nada e inventado.

Nenhum dado de segredo entra: nome ou campo com cara de segredo
(senha, chave, token, segredo) recusa a enumeracao inteira.
"""
from __future__ import annotations
from dataclasses import dataclass

TETO_MONITORES = 16
_CAMPOS_SEGREDO = ("senha", "chave", "token", "segredo", "api_key", "apikey", "password", "secret")

def _tem_segredo(obj) -> bool:
    if isinstance(obj, dict):
        return any(_tem_segredo(k) or _tem_segredo(v) for k, v in obj.items())
    if isinstance(obj, (list, tuple)):
        return any(_tem_segredo(v) for v in obj)
    if isinstance(obj, str):
        baixo = obj.lower()
        return any(c in baixo for c in _CAMPOS_SEGREDO)
    return False

@dataclass(frozen=True)
class Monitor:
    indice: int
    x: int = 0
    y: int = 0
    largura: int = 1920
    altura: int = 1080
    principal: bool = False
    nome: str = ""
    # Escala/DPI do monitor (A10.2): sem ela, tamanho em pixels e
    # tamanho logico divergem com DPI misto e o cursor erra o alvo.
    escala: float = 1.0
    def __post_init__(self):
        if not isinstance(self.indice, int) or isinstance(self.indice, bool) or self.indice < 0:
            raise ValueError("indice do monitor deve ser inteiro >= 0")
        if self.largura <= 0 or self.altura <= 0:
            raise ValueError("dimensoes do monitor devem ser positivas")
        if isinstance(self.escala, bool) or not isinstance(self.escala, (int, float)) or not (self.escala > 0):
            raise ValueError("escala do monitor deve ser numero > 0")
        object.__setattr__(self, "escala", float(self.escala))
        if _tem_segredo(self.nome):
            raise ValueError("nome do monitor com cara de segredo recusado")
    def visao(self):
        return {"indice": self.indice, "x": self.x, "y": self.y, "largura": self.largura, "altura": self.altura, "principal": bool(self.principal), "nome": self.nome, "escala": self.escala}
    def contem_ponto(self, px, py):
        return self.x <= px < self.x + self.largura and self.y <= py < self.y + self.altura

class GerenciadorCapturaMonitores:
    """Um capturador por monitor, criado sob demanda e reutilizado."""
    def __init__(self, enumerar=None, fabrica_fonte=None):
        self._enumerar = enumerar
        self._fabrica = fabrica_fonte
        self._monitores = {}   # indice -> Monitor
        self._fontes = {}      # indice -> FonteQuadro aberta
        self._atual = None
        self._fechado = False
        self.erros_fechamento = []

    # enumeracao / topologia
    def atualizar(self):
        if self._fechado:
            raise RuntimeError("gerenciador fechado")
        if self._enumerar is None:
            raise RuntimeError("sem enumerador de monitores: falha fechado")
        brutos = self._enumerar()
        if brutos is None:
            raise RuntimeError("enumerador devolveu None")
        novos = {}
        for item in list(brutos):
            mon = self._para_monitor(item)
            if mon.indice in novos:
                raise ValueError(f"indice de monitor duplicado: {mon.indice}")
            novos[mon.indice] = mon
            if len(novos) > TETO_MONITORES:
                raise ValueError("monitores acima do teto")
        antigos = set(self._monitores)
        # fecha fontes de monitores que sumiram ou mudaram de tamanho
        for indice in list(self._fontes):
            if indice not in novos or (novos[indice].largura, novos[indice].altura) != (self._monitores[indice].largura, self._monitores[indice].altura):
                self._fechar_fonte(indice)
        self._monitores = novos
        if self._atual is not None and self._atual not in novos:
            self._atual = self._padrao()
        elif self._atual is None:
            self._atual = self._padrao()
        return self.listar()
    def _para_monitor(self, item):
        if isinstance(item, Monitor):
            return item
        if isinstance(item, dict):
            if _tem_segredo(item):
                raise ValueError("enumeracao com campo de segredo recusada")
            permitidos = {"indice", "x", "y", "largura", "altura", "principal", "nome", "escala"}
            desconhecidos = set(item) - permitidos
            if desconhecidos:
                raise ValueError(f"campos de monitor desconhecidos: {sorted(desconhecidos)}")
            if "indice" not in item:
                raise ValueError("monitor sem indice")
            return Monitor(**item)
        raise ValueError("item de enumeracao de monitor invalido")
    def _padrao(self):
        for mon in self._monitores.values():
            if mon.principal:
                return mon.indice
        return min(self._monitores) if self._monitores else None
    def listar(self):
        return [self._monitores[i].visao() for i in sorted(self._monitores)]
    def monitor(self, indice):
        if indice not in self._monitores:
            raise KeyError(f"monitor desconhecido: {indice}")
        return self._monitores[indice]
    def monitor_no_ponto(self, px, py):
        for i in sorted(self._monitores):
            if self._monitores[i].contem_ponto(px, py):
                return i
        return None
    # selecao e captura
    @property
    def atual(self):
        return self._atual
    def selecionar(self, indice):
        if self._fechado:
            raise RuntimeError("gerenciador fechado")
        self.monitor(indice)  # valida
        self._atual = indice
        return indice
    def fonte(self, indice=None):
        if self._fechado:
            raise RuntimeError("gerenciador fechado")
        alvo = self._atual if indice is None else indice
        if alvo is None:
            raise RuntimeError("nenhum monitor selecionado")
        self.monitor(alvo)
        if alvo not in self._fontes:
            if self._fabrica is None:
                raise RuntimeError("sem fabrica de fonte de captura: falha fechado")
            fonte = self._fabrica(self._monitores[alvo])
            if fonte is None or not hasattr(fonte, "capturar") or not hasattr(fonte, "dimensoes"):
                raise RuntimeError("fabrica devolveu fonte invalida")
            dims = fonte.dimensoes()
            if tuple(dims) != (self._monitores[alvo].largura, self._monitores[alvo].altura):
                raise RuntimeError("fonte com dimensoes diferentes do monitor")
            self._fontes[alvo] = fonte
        return self._fontes[alvo]
    def capturar(self, indice=None):
        return self.fonte(indice).capturar()
    def capturar_atual(self):
        return self.capturar(None)
    # fechamento
    def _fechar_fonte(self, indice):
        fonte = self._fontes.pop(indice, None)
        if fonte is not None and hasattr(fonte, "fechar"):
            try:
                fonte.fechar()
            except Exception as exc:  # fecha os outros mesmo assim
                self.erros_fechamento.append(str(exc))
    def fechar(self):
        if self._fechado:
            return
        self._fechado = True
        for indice in list(self._fontes):
            self._fechar_fonte(indice)
    def __enter__(self):
        return self
    def __exit__(self, *exc):
        self.fechar()
        return False
