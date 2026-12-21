# -*- coding: utf-8 -*-
"""Guarda da janela de pareamento do relé do Virtux Desk recriado.

Código novo e original, escrito a partir da ESPEC-RECRIACAO-02 §4.4
(passos 9 a 11): o controlador pede o relé nomeando um código de
sessão (UUID gerado na hora), os dois lados se ligam ao relé com o
mesmo código e o relé emparelha os dois fluxos. Parear é ato com
prazo: a oferta de relé vale por uma janela curta e, vencida a
janela, aquele código não pareia mais — um código velho ou vazado
não pode ressuscitar uma sessão que ninguém pediu agora.

Auditoria que motivou este módulo: o `ServidorRele` guardava
`expira_em` na sessão, mas só aplicava o prazo em `varrer()` — e
nada chamava `varrer()` sozinho. O `anexar()` aceitava um lado a
qualquer tempo depois do registro e a sessão virava ativa com a
janela vencida havia muito. Esta guarda é a régua única da janela,
consultada na hora de anexar:

  - `abrir(sessao)`: nasce a janela (prazo padrão ou o da abertura);
  - `anexar(sessao, aparelho)`: dentro da janela, registra o lado;
    com os dois lados, a janela vira "pareada" e o prazo de
    pareamento não corre mais (quem manda no fim é a sessão);
  - `verificar(sessao)`: diz o estado sem anexar, recusando janela
    desconhecida, encerrada ou vencida (vencida é marcada expirada
    na hora, não fica zumbi);
  - `encerrar(sessao, motivo)`: fecha a janela junto da sessão;
  - `varrer()`: expira as janelas ainda aguardando além do prazo e
    devolve os códigos vencidos pra quem chama encerrar a sessão.

Relógio injetável pra teste. Biblioteca padrão apenas.
"""

from __future__ import annotations

import time

__all__ = ["ErroGuardaRele", "GuardaPareamentoRele", "PRAZO_JANELA_PADRAO"]

# Janela padrão de pareamento, em segundos: tempo de os dois lados
# chegarem ao relé depois do pedido, nem folga pra código velho.
PRAZO_JANELA_PADRAO = 120.0
PRAZO_JANELA_MINIMO = 1.0
PRAZO_JANELA_MAXIMO = 3600.0
TETO_CODIGO = 128


class ErroGuardaRele(Exception):
    """Recusa da guarda, com o motivo em linguagem de protocolo."""

    def __init__(self, motivo: str):
        super().__init__(motivo)
        self.motivo = motivo


def _codigo_valido(sessao) -> str:
    if isinstance(sessao, bool) or not isinstance(sessao, str):
        raise ErroGuardaRele("sessao_invalida")
    sessao = sessao.strip()
    if not sessao or len(sessao) > TETO_CODIGO:
        raise ErroGuardaRele("sessao_invalida")
    if any(c.isspace() for c in sessao):
        raise ErroGuardaRele("sessao_invalida")
    return sessao


def _lado_valido(aparelho) -> str:
    if isinstance(aparelho, bool) or not isinstance(aparelho, str):
        raise ErroGuardaRele("aparelho_invalido")
    aparelho = aparelho.strip()
    if not aparelho or len(aparelho) > TETO_CODIGO:
        raise ErroGuardaRele("aparelho_invalido")
    return aparelho


def _prazo_valido(prazo) -> float:
    if isinstance(prazo, bool) or not isinstance(prazo, (int, float)):
        raise ErroGuardaRele("prazo_invalido")
    prazo = float(prazo)
    if not (PRAZO_JANELA_MINIMO <= prazo <= PRAZO_JANELA_MAXIMO):
        raise ErroGuardaRele("prazo_invalido")
    return prazo


class GuardaPareamentoRele:
    """Janelas de pareamento do relé, uma por código de sessão."""

    def __init__(self, agora=time.monotonic, prazo_padrao: float = PRAZO_JANELA_PADRAO):
        self._agora = agora
        self._prazo_padrao = _prazo_valido(prazo_padrao)
        self._janelas: dict[str, dict] = {}
        self._expiradas_total = 0

    # -- ciclo de vida da janela --------------------------------------

    def abrir(self, sessao: str, prazo: float | None = None) -> dict:
        """Abre a janela do código; reabrir janela viva devolve a mesma."""
        sessao = _codigo_valido(sessao)
        atual = self._janelas.get(sessao)
        if atual is not None and atual["estado"] in ("aguardando", "pareada"):
            return self._retrato(atual)
        agora = self._agora()
        efetivo = self._prazo_padrao if prazo is None else _prazo_valido(prazo)
        nova = {
            "sessao": sessao,
            "aberta_em": agora,
            "expira_em": agora + efetivo,
            "estado": "aguardando",  # aguardando -> pareada -> encerrada|expirada
            "lados": set(),
            "motivo_fim": "",
        }
        self._janelas[sessao] = nova
        return self._retrato(nova)

    def verificar(self, sessao: str) -> dict:
        """Retrato da janela, marcando expirada se o prazo venceu."""
        return self._retrato(self._janela_viva(sessao))

    def anexar(self, sessao: str, aparelho: str) -> dict:
        """Registra um lado dentro da janela; dois lados pareiam."""
        sessao = _codigo_valido(sessao)
        aparelho = _lado_valido(aparelho)
        janela = self._janela_viva(sessao)
        janela["lados"].add(aparelho)
        if len(janela["lados"]) >= 2:
            janela["estado"] = "pareada"
        return self._retrato(janela)

    def encerrar(self, sessao: str, motivo: str = "encerrada") -> None:
        sessao = _codigo_valido(sessao)
        janela = self._janelas.get(sessao)
        if janela is None or janela["estado"] in ("encerrada", "expirada"):
            return
        janela["estado"] = "encerrada"
        janela["motivo_fim"] = str(motivo or "encerrada")

    def varrer(self) -> list:
        """Expira as janelas aguardando além do prazo; devolve os códigos."""
        agora = self._agora()
        vencidas = []
        for janela in self._janelas.values():
            if janela["estado"] == "aguardando" and agora > janela["expira_em"]:
                self._expirar(janela)
                vencidas.append(janela["sessao"])
        return vencidas

    # -- visão ----------------------------------------------------------

    def visao(self, sessao: str) -> dict:
        sessao = _codigo_valido(sessao)
        janela = self._janelas.get(sessao)
        if janela is None:
            raise ErroGuardaRele("janela_desconhecida")
        return self._retrato(janela)

    def resumo(self) -> dict:
        contagem = {"aguardando": 0, "pareada": 0, "encerrada": 0, "expirada": 0}
        for janela in self._janelas.values():
            contagem[janela["estado"]] += 1
        return {
            "janelas": len(self._janelas),
            "aguardando": contagem["aguardando"],
            "pareadas": contagem["pareada"],
            "encerradas": contagem["encerrada"],
            "expiradas": contagem["expirada"],
            "expiradas_total": self._expiradas_total,
            "prazo_padrao": self._prazo_padrao,
        }

    # -- internos -------------------------------------------------------

    def _janela_viva(self, sessao: str) -> dict:
        sessao = _codigo_valido(sessao)
        janela = self._janelas.get(sessao)
        if janela is None:
            raise ErroGuardaRele("janela_desconhecida")
        if janela["estado"] == "encerrada":
            raise ErroGuardaRele("janela_encerrada")
        if janela["estado"] == "expirada":
            raise ErroGuardaRele("prazo_expirado")
        if janela["estado"] == "aguardando" and self._agora() > janela["expira_em"]:
            self._expirar(janela)
            raise ErroGuardaRele("prazo_expirado")
        return janela

    def _expirar(self, janela: dict) -> None:
        janela["estado"] = "expirada"
        janela["motivo_fim"] = "prazo_pareamento"
        self._expiradas_total += 1

    @staticmethod
    def _retrato(janela: dict) -> dict:
        return {
            "sessao": janela["sessao"],
            "estado": janela["estado"],
            "lados": sorted(janela["lados"]),
            "aberta_em": janela["aberta_em"],
            "expira_em": janela["expira_em"],
            "motivo_fim": janela["motivo_fim"],
        }
