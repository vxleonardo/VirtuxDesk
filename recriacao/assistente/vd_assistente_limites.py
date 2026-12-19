"""Limites de uso do assistente de IA do Virtux Desk.

Módulo original do projeto de recriação do Virtux Desk. Nos painéis de
IA de suporte (TeamViewer AI, datasheet de segurança), quem administra
define as fronteiras antes da sessão: o que pode ser usado, por quem e
até onde. Aqui a fronteira é local e simples, na máquina do prestador:
um teto de pedidos por dia e um teto de pedidos por sessão.

Regras desta camada:
- os limites e a contagem moram no diretório de dados do usuário, fora
  do repo: `assistente-limites.json` (os tetos) e `assistente-uso.json`
  (a contagem do dia e da sessão aberta);
- teto 0 quer dizer sem limite naquele recorte; teto negativo, texto
  ou acima do máximo é recusado na gravação e na leitura;
- a contagem do dia vira sozinha quando a data muda; a da sessão só
  anda com `iniciar_sessao()` e zera com `encerrar_sessao()`;
- `pode_pedir()` só consulta; `registrar_pedido()` consulta e, se
  couber, conta um. Pedido acima do teto não conta e volta recusado
  em linguagem simples, com quanto ainda resta em cada recorte;
- nada de rede, nada de chave de API: este módulo nem lê a chave.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from vd_assistente_config import ConfigAssistente

_ARQUIVO_LIMITES = "assistente-limites.json"
_ARQUIVO_USO = "assistente-uso.json"
_TETO_MAXIMO = 1000


def _hoje_padrao() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def _validar_teto(nome: str, valor) -> int:
    if isinstance(valor, bool) or not isinstance(valor, int):
        raise ValueError("%s precisa ser um número inteiro: %r" % (nome, valor))
    if valor < 0 or valor > _TETO_MAXIMO:
        raise ValueError(
            "%s fora da faixa 0..%d: %r" % (nome, _TETO_MAXIMO, valor))
    return valor


class LimitesAssistente:
    """Tetos de uso e contagem local do assistente."""

    def __init__(self, config: ConfigAssistente | None = None) -> None:
        self.config = config or ConfigAssistente.carregar()
        self._tetos = {"por_dia": 0, "por_sessao": 0}
        self._uso = {"dia": "", "no_dia": 0, "sessao": "", "na_sessao": 0}
        self._carregar()

    # ----- caminhos -------------------------------------------------

    @property
    def caminho_limites(self) -> Path:
        return self.config._diretorio / _ARQUIVO_LIMITES

    @property
    def caminho_uso(self) -> Path:
        return self.config._diretorio / _ARQUIVO_USO

    # ----- persistência ---------------------------------------------

    def _ler_json(self, caminho: Path) -> dict:
        if not caminho.exists():
            return {}
        try:
            dados = json.loads(caminho.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return dados if isinstance(dados, dict) else {}

    def _gravar(self, caminho: Path, dados: dict) -> None:
        caminho.parent.mkdir(parents=True, exist_ok=True)
        caminho.write_text(
            json.dumps(dados, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8")

    def _carregar(self) -> None:
        brutos = self._ler_json(self.caminho_limites)
        for nome in ("por_dia", "por_sessao"):
            if nome in brutos:
                try:
                    self._tetos[nome] = _validar_teto(nome, brutos[nome])
                except ValueError:
                    self._tetos[nome] = 0
        uso = self._ler_json(self.caminho_uso)
        self._uso = {
            "dia": str(uso.get("dia", "")),
            "no_dia": max(0, int(uso.get("no_dia", 0) or 0)),
            "sessao": str(uso.get("sessao", "")),
            "na_sessao": max(0, int(uso.get("na_sessao", 0) or 0)),
        }

    def _virar_o_dia(self, hoje: str) -> None:
        if self._uso["dia"] != hoje:
            self._uso["dia"] = hoje
            self._uso["no_dia"] = 0

    # ----- tetos ------------------------------------------------------

    def definir_limites(self, por_dia=None, por_sessao=None) -> dict:
        """Grava os tetos pedidos (0 = sem limite) e devolve os atuais."""
        novos = dict(self._tetos)
        if por_dia is not None:
            novos["por_dia"] = _validar_teto("por_dia", por_dia)
        if por_sessao is not None:
            novos["por_sessao"] = _validar_teto("por_sessao", por_sessao)
        self._tetos = novos
        self._gravar(self.caminho_limites, dict(self._tetos))
        return self.limites()

    def limites(self) -> dict:
        return {
            "por_dia": self._tetos["por_dia"],
            "por_sessao": self._tetos["por_sessao"],
            "sem_limite": not self._tetos["por_dia"]
            and not self._tetos["por_sessao"],
        }

    # ----- sessão e contagem ------------------------------------------

    def iniciar_sessao(self, sessao: str) -> dict:
        sessao = str(sessao or "").strip()
        if not sessao:
            raise ValueError("sessão sem identificador")
        if self._uso["sessao"] != sessao:
            self._uso["sessao"] = sessao
            self._uso["na_sessao"] = 0
            self._gravar(self.caminho_uso, dict(self._uso))
        return self.uso()

    def encerrar_sessao(self) -> dict:
        self._uso["sessao"] = ""
        self._uso["na_sessao"] = 0
        self._gravar(self.caminho_uso, dict(self._uso))
        return self.uso()

    def uso(self, hoje: str | None = None) -> dict:
        hoje = hoje or _hoje_padrao()
        dia = self._uso["no_dia"] if self._uso["dia"] == hoje else 0
        return {
            "dia": hoje,
            "no_dia": dia,
            "sessao": self._uso["sessao"],
            "na_sessao": self._uso["na_sessao"] if self._uso["sessao"] else 0,
        }

    @staticmethod
    def _restante(teto: int, usado: int):
        return None if teto == 0 else max(0, teto - usado)

    def pode_pedir(self, hoje: str | None = None) -> dict:
        """Consulta sem contar: pode pedir agora? Quanto resta?"""
        atual = self.uso(hoje)
        resta_dia = self._restante(self._tetos["por_dia"], atual["no_dia"])
        resta_sessao = None
        if atual["sessao"]:
            resta_sessao = self._restante(
                self._tetos["por_sessao"], atual["na_sessao"])
        motivos = []
        if resta_dia == 0:
            motivos.append("limite de pedidos do dia atingido")
        if resta_sessao == 0:
            motivos.append("limite de pedidos desta sessão atingido")
        return {
            "permitido": not motivos,
            "motivo": "; ".join(motivos),
            "restam_no_dia": resta_dia,
            "restam_na_sessao": resta_sessao,
            "uso": atual,
            "limites": self.limites(),
        }

    def registrar_pedido(self, hoje: str | None = None) -> dict:
        """Conta um pedido se couber nos tetos; senão recusa sem contar."""
        hoje = hoje or _hoje_padrao()
        self._virar_o_dia(hoje)
        consulta = self.pode_pedir(hoje)
        if not consulta["permitido"]:
            consulta["contado"] = False
            return consulta
        self._uso["no_dia"] += 1
        if self._uso["sessao"]:
            self._uso["na_sessao"] += 1
        self._gravar(self.caminho_uso, dict(self._uso))
        resultado = self.pode_pedir(hoje)
        resultado["contado"] = True
        return resultado
