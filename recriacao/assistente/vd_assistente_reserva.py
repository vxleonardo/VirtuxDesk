"""Modelo de reserva do assistente de IA do Virtux Desk.

Módulo original do projeto de recriação do Virtux Desk.

Quando o provedor do modelo principal pede pra esperar (limite), está
com problema ou a rede falha, o atendimento não precisa parar: o painel
pode oferecer um modelo de reserva que o próprio prestador escolheu
antes. Este módulo guarda essa fila local de reservas e decide, em
linguagem simples, se vale trocar e pra qual modelo.

Regras desta camada:
- a fila fica no diretório de dados do usuário, fora do repositório, e
  tem no máximo 3 reservas, na ordem que o prestador colocou;
- cada modelo passa pela análise do catálogo (fornecedor:modelo);
  fornecedor fora da lista é aviso, nunca bloqueio;
- trocar só faz sentido em falha passageira do provedor ou da rede:
  limite (429), erro do provedor (5xx), demora e falta de rede. Chave
  recusada (401/403) e modelo não achado (404) não trocam sozinhos,
  porque o problema é da configuração, não do provedor do momento;
- quem decide é o prestador: este módulo só sugere a próxima reserva
  que ainda não falhou nesta sessão e não está em espera. Ele nunca
  chama o provedor, nunca executa pedido e nunca lê a chave de API;
- depois de uma falha, o modelo fica em espera por um tempo (padrão
  5 minutos) pra não ficar tentando em círculo;
- texto com cara de segredo é recusado: modelo é nome, não cofre.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

from vd_assistente_config import diretorio_dados_usuario
from vd_assistente_modelos import analisar_modelo

_ARQUIVO = "assistente-reserva.json"
MAX_RESERVAS = 3
ESPERA_PADRAO_SEG = 300
ESPERA_MIN_SEG = 30
ESPERA_MAX_SEG = 3600

_RE_SEGREDO = re.compile(r"(sk-[A-Za-z0-9_-]{8,}|ghp_[A-Za-z0-9]{8,}|[A-Za-z0-9_-]{32,})")
_CAMPOS_SEGREDO = ("api_key", "chave", "chave_api", "senha", "token", "segredo")


def _limpar(texto: str) -> str:
    return " ".join((texto or "").split())


def falha_elegivel(codigo) -> bool:
    """True quando a falha é passageira e trocar de modelo pode ajudar.

    Aceita o código HTTP (int ou texto) ou os nomes "timeout" e
    "sem_rede", que é como a camada de teste chama a demora e a falta
    de rede. Qualquer outro valor não é elegível.
    """
    if isinstance(codigo, str):
        nome = codigo.strip().lower()
        if nome in ("timeout", "demora", "sem_rede", "sem rede", "rede"):
            return True
        if not nome.isdigit():
            return False
        codigo = int(nome)
    try:
        valor = int(codigo)
    except (TypeError, ValueError):
        return False
    return valor == 429 or valor >= 500


def motivo_da_falha(codigo) -> str:
    """A falha em linguagem simples, pro painel mostrar."""
    if isinstance(codigo, str) and not codigo.strip().isdigit():
        nome = codigo.strip().lower()
        if "time" in nome or "demora" in nome:
            return "O provedor demorou pra responder."
        return "Não deu pra falar com o provedor."
    try:
        valor = int(codigo)
    except (TypeError, ValueError):
        return "O provedor respondeu de um jeito inesperado."
    if valor == 429:
        return "O provedor pediu pra esperar: limite atingido por agora."
    if valor >= 500:
        return "O provedor está com problema agora."
    if valor in (401, 403):
        return "A chave foi recusada. Trocar de modelo não resolve; confira a chave."
    if valor == 404:
        return "O provedor não achou esse modelo. Confira o nome no painel."
    return "O provedor respondeu de um jeito inesperado."


@dataclass
class ReservaAssistente:
    """Fila local de modelos de reserva, guardada fora do repositório."""

    _diretorio: Path = field(default_factory=diretorio_dados_usuario, repr=False)
    _relogio: object = field(default=time.monotonic, repr=False)
    espera_seg: int = ESPERA_PADRAO_SEG

    def __post_init__(self) -> None:
        if not (ESPERA_MIN_SEG <= int(self.espera_seg) <= ESPERA_MAX_SEG):
            raise ValueError(
                "espera fora da faixa: use entre %d e %d segundos"
                % (ESPERA_MIN_SEG, ESPERA_MAX_SEG))

    @property
    def caminho(self) -> Path:
        return self._diretorio / _ARQUIVO

    # ----- persistência ---------------------------------------------

    def _ler(self) -> dict:
        padrao = {"principal": "", "reservas": [], "falhas": {}}
        if not self.caminho.exists():
            return padrao
        try:
            dados = json.loads(self.caminho.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return padrao
        if not isinstance(dados, dict):
            return padrao
        for campo in dados:
            if campo.lower() in _CAMPOS_SEGREDO:
                raise ValueError("arquivo de reserva com campo de segredo; recusei ler")
        return {
            "principal": str(dados.get("principal", "") or ""),
            "reservas": [str(x) for x in dados.get("reservas", []) if isinstance(x, str)],
            "falhas": dados.get("falhas", {}) if isinstance(dados.get("falhas"), dict) else {},
        }

    def _gravar(self, dados: dict) -> None:
        self._diretorio.mkdir(parents=True, exist_ok=True)
        texto = json.dumps(dados, ensure_ascii=False, indent=2)
        self.caminho.write_text(texto + "\n", encoding="utf-8")

    # ----- configuração da fila --------------------------------------

    def definir(self, principal: str, reservas: list) -> dict:
        """Guarda o modelo principal e a fila de reservas, na ordem dada.

        Recusa modelo fora do formato fornecedor:modelo, reserva igual
        ao principal, reserva repetida, mais reservas que o teto e
        qualquer texto com cara de segredo, sem gravar nada nesses casos.
        """
        principal = _limpar(principal)
        lista = [_limpar(x) for x in (reservas or [])]
        for texto in [principal] + lista:
            if _RE_SEGREDO.search(texto or ""):
                raise ValueError("o modelo parece conter um segredo; remova antes de guardar")
        analise = analisar_modelo(principal)
        if not analise["ok"]:
            raise ValueError(analise["avisos"][0] if analise["avisos"] else "Escolha o modelo principal.")
        if len(lista) > MAX_RESERVAS:
            raise ValueError("reservas demais: no máximo %d" % MAX_RESERVAS)
        vistos = {principal.lower()}
        for texto in lista:
            if not analisar_modelo(texto)["ok"]:
                raise ValueError("reserva fora do formato fornecedor:modelo: %s" % texto)
            if texto.lower() in vistos:
                raise ValueError("reserva repetida ou igual ao principal: %s" % texto)
            vistos.add(texto.lower())
        dados = {"principal": principal, "reservas": lista, "falhas": self._ler()["falhas"]}
        self._gravar(dados)
        return self.visao()

    def fila(self) -> list:
        """Modelos na ordem de tentativa: principal primeiro, reservas depois."""
        dados = self._ler()
        fila = [dados["principal"]] if dados["principal"] else []
        return fila + list(dados["reservas"])

    def visao(self) -> dict:
        """Retrato seguro pro painel: fila, avisos e totais, sem segredo."""
        dados = self._ler()
        avisos: list[str] = []
        for texto in self.fila():
            avisos.extend(analisar_modelo(texto)["avisos"])
        return {
            "principal": dados["principal"],
            "reservas": list(dados["reservas"]),
            "fila": self.fila(),
            "avisos": avisos,
            "tem_reserva": bool(dados["reservas"]),
        }

    # ----- falhas e espera -------------------------------------------

    def registrar_falha(self, modelo: str, codigo) -> dict:
        """Anota a falha do modelo agora; ele entra em espera."""
        modelo = _limpar(modelo)
        if modelo not in self.fila():
            raise ValueError("modelo fora da fila de tentativa: %s" % modelo)
        dados = self._ler()
        dados["falhas"][modelo] = {"quando": float(self._relogio()), "codigo": str(codigo)}
        self._gravar(dados)
        return {"modelo": modelo, "motivo": motivo_da_falha(codigo),
                "elegivel": falha_elegivel(codigo)}

    def em_espera(self, modelo: str) -> bool:
        """True se o modelo falhou há menos tempo que a espera definida."""
        falha = self._ler()["falhas"].get(_limpar(modelo))
        if not falha:
            return False
        return (float(self._relogio()) - float(falha.get("quando", 0))) < int(self.espera_seg)

    def limpar_falhas(self) -> None:
        """Esquece as falhas anotadas; a fila volta a valer inteira."""
        dados = self._ler()
        dados["falhas"] = {}
        self._gravar(dados)

    # ----- decisão ----------------------------------------------------

    def proxima_reserva(self, atual: str, ja_tentadas: list | None = None) -> str | None:
        """Próxima reserva depois do modelo atual, pulando tentadas e em espera."""
        fila = self.fila()
        atual = _limpar(atual)
        if atual not in fila:
            return None
        tentadas = {_limpar(x).lower() for x in (ja_tentadas or [])}
        tentadas.add(atual.lower())
        for modelo in fila[fila.index(atual) + 1:]:
            if modelo.lower() in tentadas:
                continue
            if self.em_espera(modelo):
                continue
            return modelo
        return None

    def escolher(self, atual: str, codigo, ja_tentadas: list | None = None) -> dict:
        """Decide a troca a partir da falha do modelo atual.

        Devolve trocar (sim/não), o modelo sugerido quando houver, e o
        motivo em linguagem simples. Sugerir não troca nada sozinho:
        quem confirma é o prestador, no painel.
        """
        motivo = motivo_da_falha(codigo)
        if not falha_elegivel(codigo):
            return {"trocar": False, "modelo": None, "motivo": motivo}
        proxima = self.proxima_reserva(atual, ja_tentadas)
        if proxima is None:
            return {"trocar": False, "modelo": None,
                    "motivo": motivo + " Não há reserva livre pra tentar agora."}
        return {"trocar": True, "modelo": proxima,
                "motivo": motivo + " Dá pra tentar a reserva %s." % proxima}

    def resumo(self) -> dict:
        """Totais simples pro painel."""
        dados = self._ler()
        em_espera = [m for m in self.fila() if self.em_espera(m)]
        return {"principal": dados["principal"], "reservas": len(dados["reservas"]),
                "em_espera": len(em_espera), "tem_reserva": bool(dados["reservas"])}
