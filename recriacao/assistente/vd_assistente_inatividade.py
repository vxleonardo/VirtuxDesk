"""Parada por inatividade do assistente de IA do Virtux Desk.

Modulo original do projeto de recriacao do Virtux Desk. Programas de
acesso remoto encerram sessao parada: o AnyDesk tem auto-disconnect
configuravel por tempo sem atividade e o TeamViewer tem timeout de
sessao inativa nas configuracoes avancadas. Aqui a mesma ideia vale so
pro assistente: se o prestador abrir uma sessao do assistente e ficar
sem dar pedido, voz, confirmacao ou acao por muito tempo, o painel
avisa antes e depois manda parar, em vez de deixar o assistente ligado
e esquecido na maquina do cliente.

Regras desta camada:
- tudo mora no diretorio de dados do usuario, fora do repo; nada de
  rede, nada de backend e o modulo nunca le a chave de API;
- politica local: ligada ou desligada, minutos sem atividade
  (5 a 480, padrao 30) e minutos de aviso antes de parar
  (1 a 10, padrao 2, sempre menor que o tempo total);
- atividade aceita: pedido, voz, confirmacao, acao e tela. Qualquer
  outra coisa e recusada, pra um nome errado nao fingir atividade;
- `estado()` so consulta: devolve em linguagem simples se esta ativo,
  se deve avisar e se deve parar, com os segundos que faltam;
- `consumir_parada()` e quem fecha: se o prazo venceu, marca a sessao
  como encerrada e devolve True uma unica vez; o painel chama o
  parar() do controlador quando ele devolver True;
- sem sessao aberta, nada avisa nem para, mesmo com a politica ligada;
- relogio injetavel nos metodos, pra testar sem esperar de verdade.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from vd_assistente_config import ConfigAssistente

_ARQUIVO = "assistente-inatividade.json"
_TIPOS_ATIVIDADE = ("pedido", "voz", "confirmacao", "acao", "tela")
_MINUTOS_MIN = 5
_MINUTOS_MAX = 480
_AVISO_MIN = 1
_AVISO_MAX = 10


class InatividadeAssistente:
    """Politica e relogio de inatividade do assistente, por sessao."""

    def __init__(self, config: ConfigAssistente | None = None) -> None:
        self.config = config or ConfigAssistente.carregar()
        self._politica = self._carregar_politica()
        self._sessao = ""
        self._ultima_atividade = 0.0
        self._parada_consumida = False

    # ----- caminhos e persistencia da politica ----------------------

    @property
    def _diretorio(self) -> Path:
        return self.config._diretorio

    @property
    def caminho(self) -> Path:
        return self._diretorio / _ARQUIVO

    def _padrao(self) -> dict:
        return {"ativada": False, "minutos": 30, "aviso_minutos": 2}

    def _validar(self, politica: dict) -> dict:
        minutos = int(politica.get("minutos", 30))
        aviso = int(politica.get("aviso_minutos", 2))
        if not (_MINUTOS_MIN <= minutos <= _MINUTOS_MAX):
            raise ValueError(
                "minutos fora da faixa %d a %d" % (_MINUTOS_MIN, _MINUTOS_MAX))
        if not (_AVISO_MIN <= aviso <= _AVISO_MAX):
            raise ValueError(
                "aviso_minutos fora da faixa %d a %d" % (_AVISO_MIN, _AVISO_MAX))
        if aviso >= minutos:
            raise ValueError("o aviso precisa vir antes do tempo total")
        return {
            "ativada": bool(politica.get("ativada", False)),
            "minutos": minutos,
            "aviso_minutos": aviso,
        }

    def _carregar_politica(self) -> dict:
        if not self.caminho.exists():
            return self._padrao()
        try:
            dados = json.loads(self.caminho.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return self._padrao()
        if not isinstance(dados, dict) or "api_key" in dados or "chave" in dados:
            return self._padrao()
        try:
            return self._validar(dados)
        except (TypeError, ValueError):
            return self._padrao()

    def _salvar_politica(self) -> Path:
        self._diretorio.mkdir(parents=True, exist_ok=True)
        texto = json.dumps(self._politica, ensure_ascii=False, indent=2)
        self.caminho.write_text(texto + "\n", encoding="utf-8")
        return self.caminho

    # ----- politica ---------------------------------------------------

    def politica(self) -> dict:
        return dict(self._politica)

    def definir_politica(self, ativada=None, minutos=None,
                         aviso_minutos=None) -> dict:
        nova = dict(self._politica)
        if ativada is not None:
            nova["ativada"] = bool(ativada)
        if minutos is not None:
            nova["minutos"] = minutos
        if aviso_minutos is not None:
            nova["aviso_minutos"] = aviso_minutos
        self._politica = self._validar(nova)
        self._salvar_politica()
        return self.politica()

    # ----- sessao e atividade -----------------------------------------

    def iniciar_sessao(self, sessao: str, quando: float | None = None) -> dict:
        sessao = str(sessao or "").strip()
        if not sessao:
            raise ValueError("sessao vazia nao abre o relogio")
        self._sessao = sessao
        self._parada_consumida = False
        self._ultima_atividade = float(quando if quando is not None else time.time())
        return self.estado(quando)

    def encerrar_sessao(self) -> None:
        self._sessao = ""
        self._ultima_atividade = 0.0
        self._parada_consumida = False

    def registrar_atividade(self, tipo: str = "pedido",
                            quando: float | None = None) -> dict:
        if tipo not in _TIPOS_ATIVIDADE:
            raise ValueError("tipo de atividade desconhecido: %r" % (tipo,))
        if not self._sessao:
            raise ValueError("sem sessao aberta, atividade nao conta")
        self._ultima_atividade = float(quando if quando is not None else time.time())
        self._parada_consumida = False
        return self.estado(quando)

    # ----- consulta e parada ------------------------------------------

    def estado(self, quando: float | None = None) -> dict:
        agora = float(quando if quando is not None else time.time())
        base = {
            "ativada": bool(self._politica["ativada"]),
            "minutos": self._politica["minutos"],
            "aviso_minutos": self._politica["aviso_minutos"],
            "sessao": self._sessao,
            "ativa": bool(self._sessao),
            "segundos_inativo": 0,
            "segundos_restantes": None,
            "deve_avisar": False,
            "deve_parar": False,
            "motivo": "sem sessao aberta",
        }
        if not self._sessao:
            return base
        if not self._politica["ativada"]:
            base["motivo"] = "parada por inatividade desligada"
            return base
        inativo = max(0, int(agora - self._ultima_atividade))
        limite = self._politica["minutos"] * 60
        restantes = limite - inativo
        base["segundos_inativo"] = inativo
        base["segundos_restantes"] = max(0, restantes)
        if restantes <= 0:
            base["deve_parar"] = True
            base["motivo"] = "tempo sem atividade acabou"
        elif restantes <= self._politica["aviso_minutos"] * 60:
            base["deve_avisar"] = True
            base["motivo"] = "vai parar em %d segundos se nada acontecer" % restantes
        else:
            base["motivo"] = "dentro do tempo"
        return base

    def consumir_parada(self, quando: float | None = None) -> bool:
        """True uma unica vez quando venceu; quem chama manda parar."""
        if self._parada_consumida:
            return False
        if not self.estado(quando)["deve_parar"]:
            return False
        self._parada_consumida = True
        self.encerrar_sessao()
        # encerrar limpa a marca; recoloca pra nao repetir nesta instancia
        self._parada_consumida = True
        return True

    def resumo(self, quando: float | None = None) -> dict:
        e = self.estado(quando)
        return {
            "ativada": e["ativada"],
            "minutos": e["minutos"],
            "aviso_minutos": e["aviso_minutos"],
            "ativa": e["ativa"],
            "deve_avisar": e["deve_avisar"],
            "deve_parar": e["deve_parar"],
            "motivo": e["motivo"],
        }
