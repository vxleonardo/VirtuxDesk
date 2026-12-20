"""Privacidade do assistente de IA do Virtux Desk.

Módulo original do projeto de recriação do Virtux Desk.

Antes de qualquer texto ou leitura de tela sair da máquina do prestador
pro provedor do modelo, este módulo confere o conteúdo: CPF, número de
cartão, chave de API e senha dita no texto são achados na hora. Pela
política guardada no painel, o conteúdo sensível é bloqueado (padrão)
ou mascarado antes do envio. O envio também pede o consentimento da
sessão: sem o prestador liberar nesta sessão, nada sai. A escolha da
política fica no diretório de dados do usuário, fora do repositório, e
este módulo nunca guarda a chave de API.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from vd_assistente_config import diretorio_dados_usuario

_ARQUIVO = "assistente-privacidade.json"

POLITICAS = ("bloquear", "mascarar")
POLITICA_PADRAO = "bloquear"

_RE_CPF = re.compile(r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b|\b\d{11}\b")
_RE_CARTAO = re.compile(r"\b(?:\d[ -]?){13,19}\b")
_RE_CHAVE = re.compile(r"\b(?:sk|rk|pk)-[A-Za-z0-9_-]{8,}\b|\b[A-Za-z0-9_-]{32,}\b")
_RE_SENHA = re.compile(r"(?i)\b(senha|password|passwd)\b\s*[:=]?\s*(\S+)")


def _so_digitos(texto: str) -> str:
    return re.sub(r"\D", "", texto)


def _cartao_valido(trecho: str) -> bool:
    digitos = _so_digitos(trecho)
    return 13 <= len(digitos) <= 19


@dataclass
class PrivacidadeAssistente:
    """Política de privacidade e consentimento da sessão, fora do repo."""

    politica: str = POLITICA_PADRAO
    exigir_consentimento: bool = True
    _consentimento_sessao: bool = field(default=False, repr=False)
    _diretorio: Path = field(default_factory=diretorio_dados_usuario, repr=False)

    def __post_init__(self) -> None:
        self.validar()

    def validar(self) -> None:
        if self.politica not in POLITICAS:
            raise ValueError(
                "política inválida: %r (esperado uma de %s)"
                % (self.politica, POLITICAS)
            )

    @property
    def caminho(self) -> Path:
        return self._diretorio / _ARQUIVO

    # ----- persistência (só a política; consentimento é da sessão) ---

    def salvar(self) -> Path:
        self.validar()
        self._diretorio.mkdir(parents=True, exist_ok=True)
        dados = {
            "politica": self.politica,
            "exigir_consentimento": bool(self.exigir_consentimento),
        }
        self.caminho.write_text(
            json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        return self.caminho

    @classmethod
    def carregar(cls, diretorio: Path | None = None) -> "PrivacidadeAssistente":
        base = diretorio or diretorio_dados_usuario()
        caminho = base / _ARQUIVO
        if not caminho.exists():
            return cls(_diretorio=base)
        try:
            dados = json.loads(caminho.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return cls(_diretorio=base)
        if not isinstance(dados, dict):
            return cls(_diretorio=base)
        if any(k in dados for k in ("api_key", "chave", "senha", "token")):
            return cls(_diretorio=base)
        politica = dados.get("politica", POLITICA_PADRAO)
        if politica not in POLITICAS:
            return cls(_diretorio=base)
        return cls(
            politica=politica,
            exigir_consentimento=bool(dados.get("exigir_consentimento", True)),
            _diretorio=base,
        )

    def definir_politica(self, politica: str) -> dict:
        anterior = self.politica
        self.politica = politica
        self.validar()
        self.salvar()
        visao = self.visao()
        visao["anterior"] = anterior
        return visao

    # ----- consentimento da sessão ------------------------------------

    def registrar_consentimento(self) -> dict:
        self._consentimento_sessao = True
        return self.visao()

    def revogar_consentimento(self) -> dict:
        self._consentimento_sessao = False
        return self.visao()

    def encerrar_sessao(self) -> dict:
        """Fim da sessão apaga o consentimento: a próxima pede de novo."""
        self._consentimento_sessao = False
        return self.visao()

    # ----- análise e máscara -------------------------------------------

    def analisar(self, texto: str) -> dict:
        """Acha os tipos sensíveis no texto, sem devolver os valores."""
        texto = texto or ""
        achados: list[str] = []
        if _RE_CPF.search(texto):
            achados.append("cpf")
        if any(_cartao_valido(m.group(0)) for m in _RE_CARTAO.finditer(texto)):
            # CPF de 11 dígitos já conta como cpf, não como cartão.
            if not (len(_so_digitos(texto)) == 11 and _RE_CPF.search(texto)):
                achados.append("cartao")
        if _RE_CHAVE.search(texto):
            achados.append("chave_ou_token")
        if _RE_SENHA.search(texto):
            achados.append("senha_no_texto")
        return {
            "sensivel": bool(achados),
            "achados": achados,
            "texto_seguro": self.mascarar(texto),
        }

    def mascarar(self, texto: str) -> str:
        """Troca cada valor sensível por máscara, mantendo o resto."""
        saida = texto or ""
        saida = _RE_SENHA.sub(lambda m: "%s: ***" % m.group(1), saida)
        saida = _RE_CPF.sub("***.***.***-**", saida)

        def _mascara_cartao(m: re.Match) -> str:
            trecho = m.group(0)
            if not _cartao_valido(trecho):
                return trecho
            digitos = _so_digitos(trecho)
            if len(digitos) == 11:
                return trecho  # já tratado como CPF acima quando formatado
            return "**** **** **** " + digitos[-4:]

        saida = _RE_CARTAO.sub(_mascara_cartao, saida)
        saida = _RE_CHAVE.sub("***", saida)
        return saida

    # ----- portão de envio ----------------------------------------------

    def pode_enviar(self, texto: str, sessao_ativa: bool = True) -> dict:
        """Decide se o conteúdo pode sair pro provedor, e em que forma."""
        if not sessao_ativa:
            return {
                "permitido": False,
                "motivo": "Sem sessão ativa: nada sai da máquina.",
                "texto_envio": "",
            }
        if self.exigir_consentimento and not self._consentimento_sessao:
            return {
                "permitido": False,
                "motivo": "Falta o consentimento desta sessão no painel.",
                "texto_envio": "",
            }
        analise = self.analisar(texto)
        if not analise["sensivel"]:
            return {"permitido": True, "motivo": "", "texto_envio": texto or ""}
        if self.politica == "bloquear":
            return {
                "permitido": False,
                "motivo": (
                    "Conteúdo sensível achado (%s): envio bloqueado pela política."
                    % ", ".join(analise["achados"])
                ),
                "texto_envio": "",
            }
        return {
            "permitido": True,
            "motivo": "Conteúdo sensível mascarado antes do envio.",
            "texto_envio": analise["texto_seguro"],
        }

    def visao(self) -> dict:
        """Visão segura pro painel: política e consentimento, sem valores."""
        return {
            "politica": self.politica,
            "exigir_consentimento": bool(self.exigir_consentimento),
            "consentimento_sessao": bool(self._consentimento_sessao),
        }
