# -*- coding: utf-8 -*-
"""Prova de posse pra anexar ao relé do Virtux Desk (o nosso hbbr).

Código novo e original, escrito a partir da ESPEC-RECRIACAO-02 §4.4 e
da auditoria do núcleo do relé (`vd_servidor_rele`): no desenho
estudado, os dois lados chegam ao relé pelo pareamento do servidor de
encontro — o código de pareamento é de uso único e quem o apresenta
prova que passou pelo encontro. No núcleo recriado, porém, a
apresentação ao relé (`ServidorReleTcp`) era só
`{"sessao": ..., "aparelho": ...}` em texto claro, e
`ServidorRele.anexar` TROCA em silêncio o transporte de um lado que já
estava ligado. Na prática: qualquer um que soubesse (ou chutasse) o
código da sessão podia anexar como se fosse um dos lados, derrubar o
transporte legítimo e se pôr no meio do repasse — o relé é cego pro
conteúdo, mas o estrago (sessão sequestrada/derrubada) é real.

Este módulo é a guarda que fecha isso, sem mudar o núcleo:

- `registrar(sessao, lado_a, lado_b)`: registra a sessão no relé e
  emite UMA prova por lado (texto aleatório de 32 bytes, base64url).
  A guarda guarda só o RESUMO (sha256) de cada prova — a prova em
  claro sai uma única vez, no retorno, pra camada de pareamento
  distribuir a cada lado pelo canal de sinalização já cifrado.
- `anexar(sessao, aparelho, prova, transporte)`: só anexa no núcleo
  se a prova conferir com o resumo daquele lado (comparação em tempo
  constante). Prova errada, de outro lado, vencida ou de sessão
  desconhecida: falha fechada, e o núcleo NÃO é tocado — o transporte
  legítimo segue ligado, nada é substituído nem fechado.
- Troca de transporte do mesmo lado (reconexão) pede a prova de novo:
  com a prova certa, a troca acontece pelo caminho normal do núcleo;
  sem ela, é recusada antes de encostar no transporte atual.
- `reemitir(sessao, aparelho)`: a camada de pareamento pede uma prova
  nova pra um lado (ex.: o aparelho trocou de rede e vai religar);
  a prova antiga daquele lado morre na hora. Só quem já é a camada de
  pareamento chama isto — nunca um pedido vindo do fio do relé.
- Prazo curto por prova (padrão 120 s, faixa 10 a 3600): prova vencida
  não anexa. `esquecer(sessao)` apaga as provas quando a sessão
  termina; `varrer()` limpa as vencidas.
- `visao()` só traz contadores e a impressão curta (8 hex do resumo)
  de cada lado: prova nenhuma, nem em claro nem inteira, sai daqui.

O que este módulo NÃO faz: não abre soquete (a volta TCP/UDP do relé
passa a chamar `anexar` da guarda em vez do núcleo quando o integrador
ligar a guarda — passo registrado no README), não distribui as provas
(isso é da sinalização cifrada) e não muda o repasse: depois de
anexado, o tráfego segue pelo núcleo cego de sempre.

Biblioteca padrão apenas.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import time

try:  # import como módulo vizinho (uso real, dentro da pasta)
    from vd_servidor_rele import ErroRele, ServidorRele
except ImportError:  # pragma: no cover - caminho de pacote
    ErroRele = None  # type: ignore
    ServidorRele = None  # type: ignore

__all__ = ["ErroReleProva", "GuardaRele"]

_TAMANHO_PROVA = 32  # bytes aleatórios por prova


class ErroReleProva(Exception):
    """Recusa da guarda do relé, com o motivo em linguagem simples."""

    def __init__(self, motivo: str):
        super().__init__(motivo)
        self.motivo = motivo


def _resumo(prova: str) -> str:
    return hashlib.sha256(prova.encode("utf-8")).hexdigest()


class GuardaRele:
    """Guarda de prova de posse em volta de um `ServidorRele`.

    `relogio` é injetável pra teste. `ttl_prova` é o prazo de cada
    prova em segundos (padrão 120, faixa 10 a 3600).
    """

    def __init__(self, rele, relogio=None, ttl_prova: float = 120.0):
        if rele is None:
            raise ErroReleProva("rele_ausente")
        if isinstance(ttl_prova, bool) or \
                not isinstance(ttl_prova, (int, float)) or \
                not 10 <= float(ttl_prova) <= 3600:
            raise ErroReleProva("ttl_prova_fora_da_faixa")
        self._rele = rele
        self._relogio = relogio or time.monotonic
        self._ttl = float(ttl_prova)
        # sessao -> {aparelho: {"resumo": hex, "expira_em": float}}
        self._provas: dict = {}
        self.anexos_ok = 0
        self.recusas = 0

    # -- registro e emissão -------------------------------------------

    def registrar(self, sessao: str, lado_a: str, lado_b: str) -> dict:
        """Registra a sessão no núcleo e emite a prova de cada lado.

        Devolve {"lado_a": prova_a, "lado_b": prova_b} — as provas em
        claro saem SÓ aqui, uma vez, pra distribuição pela sinalização.
        Erro do núcleo (sessão em uso, mesmo aparelho...) sobe como
        está, sem emitir prova nenhuma.
        """
        self._rele.registrar_sessao(sessao, lado_a, lado_b)
        expira = self._relogio() + self._ttl
        provas = {}
        guardadas = {}
        for lado in (lado_a.strip(), lado_b.strip()):
            prova = secrets.token_urlsafe(_TAMANHO_PROVA)
            provas[lado] = prova
            guardadas[lado] = {"resumo": _resumo(prova),
                               "expira_em": expira}
        self._provas[sessao.strip()] = guardadas
        return {"lado_a": provas[lado_a.strip()], 
                "lado_b": provas[lado_b.strip()]}

    def reemitir(self, sessao: str, aparelho: str) -> str:
        """Prova nova pra um lado; a antiga morre na hora."""
        guardadas = self._provas.get((sessao or "").strip())
        if guardadas is None:
            raise ErroReleProva("sessao_desconhecida")
        aparelho = (aparelho or "").strip()
        if aparelho not in guardadas:
            raise ErroReleProva("nao_participante")
        prova = secrets.token_urlsafe(_TAMANHO_PROVA)
        guardadas[aparelho] = {"resumo": _resumo(prova),
                               "expira_em": self._relogio() + self._ttl}
        return prova

    # -- anexo com prova ------------------------------------------------

    def anexar(self, sessao: str, aparelho: str, prova, transporte):
        """Anexa no núcleo só com a prova certa daquele lado.

        Qualquer recusa acontece ANTES de tocar no núcleo: transporte
        já ligado de um lado nunca é substituído nem fechado por uma
        tentativa sem prova.
        """
        sessao = (sessao or "").strip()
        aparelho = (aparelho or "").strip()
        guardadas = self._provas.get(sessao)
        if guardadas is None:
            self.recusas += 1
            raise ErroReleProva("sessao_desconhecida")
        item = guardadas.get(aparelho)
        if item is None:
            self.recusas += 1
            raise ErroReleProva("nao_participante")
        if self._relogio() > item["expira_em"]:
            self.recusas += 1
            raise ErroReleProva("prova_vencida")
        if not isinstance(prova, str) or not prova or \
                not hmac.compare_digest(_resumo(prova), item["resumo"]):
            self.recusas += 1
            raise ErroReleProva("prova_invalida")
        resultado = self._rele.anexar(sessao, aparelho, transporte)
        self.anexos_ok += 1
        return resultado

    # -- limpeza e visão --------------------------------------------------

    def esquecer(self, sessao: str) -> bool:
        """Apaga as provas da sessão (fim de sessão)."""
        return self._provas.pop((sessao or "").strip(), None) is not None

    def varrer(self) -> int:
        """Apaga sessões cujas provas todas venceram. Devolve quantas."""
        agora = self._relogio()
        mortas = [s for s, g in self._provas.items()
                  if all(agora > i["expira_em"] for i in g.values())]
        for s in mortas:
            del self._provas[s]
        return len(mortas)

    def visao(self, sessao: str) -> dict:
        """Retrato seguro: contadores e impressão curta, nunca a prova."""
        guardadas = self._provas.get((sessao or "").strip())
        if guardadas is None:
            raise ErroReleProva("sessao_desconhecida")
        return {
            "sessao": (sessao or "").strip(),
            "lados": {a: i["resumo"][:8] for a, i in guardadas.items()},
            "anexos_ok": self.anexos_ok,
            "recusas": self.recusas,
        }

    def resumo(self) -> dict:
        return {"sessoes_guardadas": len(self._provas),
                "anexos_ok": self.anexos_ok,
                "recusas": self.recusas}
