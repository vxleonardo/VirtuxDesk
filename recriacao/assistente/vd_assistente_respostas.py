"""Preferencias de resposta do assistente do Virtux Desk.

Modulo original do projeto de recriacao do Virtux Desk. Nos produtos
de suporte com IA, como a Tia do TeamViewer, o administrador define
nas Admin Settings como o assistente trabalha na sessao. Aqui essa
escolha fica local e sob controle do prestador: quanto detalhe a
resposta traz, em que idioma, se lista os passos, se explica antes
de agir e qual o teto de tamanho. Este modulo so guarda a preferencia
e monta a instrucao curta que a ponte anexa ao pedido; ele nunca
chama o provedor, nunca executa nada e nunca le a chave de API.

Regras desta camada:
- tudo mora no diretorio de dados do usuario, fora do repo;
- detalhe em curto, normal ou detalhado; idioma em pt-BR, en ou es;
- teto de caracteres de 200 a 8000, padrao 2000;
- instrucao extra do prestador de ate 300 caracteres, sem segredo;
- campo desconhecido ou valor fora da faixa e recusado sem gravar;
- `instrucao()` so monta o texto; `resumo()` so consulta.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from vd_assistente_config import ConfigAssistente

_ARQUIVO = "assistente-respostas.json"
_DETALHES = ("curto", "normal", "detalhado")
_IDIOMAS = ("pt-BR", "en", "es")
_TETO_MIN, _TETO_MAX, _TETO_PADRAO = 200, 8000, 2000
_SEGREDO = re.compile(
    r"(senha|password|passwd|api[_-]?key|chave[_-]?api|token|segredo|secret)",
    re.IGNORECASE,
)

_PADRAO = {
    "detalhe": "normal",
    "idioma": "pt-BR",
    "listar_passos": True,
    "explicar_antes": True,
    "mostrar_incerteza": True,
    "teto_caracteres": _TETO_PADRAO,
    "instrucao_extra": "",
}

_ROTULO_DETALHE = {
    "curto": "Responda de forma curta, direto ao ponto.",
    "normal": "Responda com o detalhe necessario, sem enrolar.",
    "detalhado": "Responda com detalhe, incluindo o porque de cada passo.",
}
_ROTULO_IDIOMA = {
    "pt-BR": "Responda em portugues do Brasil.",
    "en": "Respond in English.",
    "es": "Responda en espanol.",
}


def _parece_segredo(texto: str) -> bool:
    return bool(_SEGREDO.search(texto or ""))


class RespostasAssistente:
    """Preferencias locais de como o assistente responde."""

    def __init__(self, config: ConfigAssistente | None = None) -> None:
        self.config = config or ConfigAssistente.carregar()
        self._prefs: dict = dict(_PADRAO)
        self._carregar()

    @property
    def _diretorio(self) -> Path:
        return self.config._diretorio

    @property
    def caminho(self) -> Path:
        return self._diretorio / _ARQUIVO

    def _salvar(self) -> None:
        self._diretorio.mkdir(parents=True, exist_ok=True)
        tmp = self.caminho.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._prefs, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        tmp.replace(self.caminho)

    def _carregar(self) -> None:
        try:
            dados = json.loads(self.caminho.read_text(encoding="utf-8"))
            if isinstance(dados, dict):
                limpas = self._validar(dados, parcial=True)
                self._prefs = {**_PADRAO, **limpas}
        except Exception:
            self._prefs = dict(_PADRAO)

    # ----- validacao ---------------------------------------------------

    def _validar(self, dados: dict, parcial: bool = False) -> dict:
        if not isinstance(dados, dict):
            raise ValueError("preferencias invalidas")
        saida: dict = {}
        for campo, valor in dados.items():
            if campo not in _PADRAO:
                raise ValueError("campo desconhecido: %s" % campo)
            if campo == "detalhe":
                valor = str(valor or "").strip().lower()
                if valor not in _DETALHES:
                    raise ValueError("detalhe fora das opcoes")
            elif campo == "idioma":
                valor = str(valor or "").strip()
                if valor not in _IDIOMAS:
                    raise ValueError("idioma fora das opcoes")
            elif campo in ("listar_passos", "explicar_antes",
                           "mostrar_incerteza"):
                if not isinstance(valor, bool):
                    raise ValueError("%s precisa ser verdadeiro ou falso" % campo)
            elif campo == "teto_caracteres":
                if isinstance(valor, bool) or not isinstance(valor, int):
                    raise ValueError("teto precisa ser um numero inteiro")
                if not (_TETO_MIN <= valor <= _TETO_MAX):
                    raise ValueError("teto fora da faixa %d a %d"
                                     % (_TETO_MIN, _TETO_MAX))
            elif campo == "instrucao_extra":
                valor = str(valor or "").strip()
                if len(valor) > 300:
                    raise ValueError("instrucao extra acima de 300 caracteres")
                if _parece_segredo(valor):
                    raise ValueError("instrucao extra com cara de segredo")
            saida[campo] = valor
        if not parcial:
            for campo in _PADRAO:
                saida.setdefault(campo, _PADRAO[campo])
        return saida

    # ----- leitura e escrita --------------------------------------------

    def obter(self) -> dict:
        return dict(self._prefs)

    def definir(self, **dados) -> dict:
        limpas = self._validar(dados, parcial=True)
        if not limpas:
            raise ValueError("nada para definir")
        self._prefs = {**self._prefs, **limpas}
        self._salvar()
        return self.obter()

    def restaurar_padrao(self) -> dict:
        self._prefs = dict(_PADRAO)
        self._salvar()
        return self.obter()

    def resumo(self) -> dict:
        return dict(self._prefs)

    # ----- uso -----------------------------------------------------------

    def instrucao(self) -> str:
        p = self._prefs
        linhas = [_ROTULO_IDIOMA[p["idioma"]], _ROTULO_DETALHE[p["detalhe"]]]
        if p["listar_passos"]:
            linhas.append("Liste os passos em ordem numerada.")
        if p["explicar_antes"]:
            linhas.append("Explique o que vai fazer antes de qualquer acao.")
        if p["mostrar_incerteza"]:
            linhas.append("Se nao tiver certeza, diga isso em vez de inventar.")
        linhas.append("Limite a resposta a %d caracteres."
                      % p["teto_caracteres"])
        if p["instrucao_extra"]:
            linhas.append(p["instrucao_extra"])
        return " ".join(linhas)

    def cabe_no_teto(self, texto: str) -> bool:
        return len(str(texto or "")) <= self._prefs["teto_caracteres"]

    def texto_simples(self) -> str:
        p = self._prefs
        return ("Respostas do assistente: detalhe %s, idioma %s, "
                "teto de %d caracteres, passos listados: %s, "
                "explicar antes: %s." % (
                    p["detalhe"], p["idioma"], p["teto_caracteres"],
                    "sim" if p["listar_passos"] else "nao",
                    "sim" if p["explicar_antes"] else "nao"))
