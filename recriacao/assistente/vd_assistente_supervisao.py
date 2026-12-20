"""Supervisao e retomada de controle do assistente de IA do Virtux Desk.

Modulo original do projeto de recriacao do Virtux Desk. Servicos de
sessao assistida por IA (DeviceView, guias de pausa e retomada do
rdp-cli) seguem a mesma regra: a pessoa assiste e pode tomar o controle
a qualquer momento, e o assistente para na hora, sem discutir. Faltava
essa trava ligada aqui: o companheiro ja tinha parada total por botao
e por Esc duplo, mas mexer o mouse ou digitar nao parava nada.

Regras desta camada:
- tudo mora no diretorio de dados do usuario, fora do repo; nada de
  rede, nada de backend e o modulo nunca le a chave de API;
- politica local: ligada por padrao (e trava de seguranca), com a
  carencia em milissegundos depois de uma acao do proprio assistente
  (0 a 2000, padrao 300) pra um eco atrasado nao fingir retomada;
- evento humano aceito: tipo mouse, teclado ou toque, de origem
  prestador ou cliente. Entrada com a marca do proprio assistente
  (marca_propria=True) e eco: conta como eco e nunca para. Entrada
  injetada por outra ferramenta (controle remoto, teclado na tela)
  NAO traz a marca, entao vale como humana e para do mesmo jeito;
- na primeira retomada valida, o estado vira retomado, o retorno
  `ao_parar` e chamado uma unica vez e `deve_parar` sai True uma
  unica vez em `consumir_parada()`; quem chama manda o parar() do
  controlador;
- depois da retomada, `pode_continuar()` fica False ate
  `liberar_apos_nova_observacao()`: a tela mudou com a correcao da
  pessoa, entao o assistente so volta depois de olhar de novo;
- sem sessao aberta ou com a politica desligada, evento nenhum para;
- relogio injetavel nos metodos, pra testar sem esperar de verdade.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from vd_assistente_config import ConfigAssistente

_ARQUIVO = "assistente-supervisao.json"
_TIPOS_EVENTO = ("mouse", "teclado", "toque")
_ORIGENS_HUMANAS = ("prestador", "cliente")
_CARENCIA_MIN = 0
_CARENCIA_MAX = 2000


class SupervisaoAssistente:
    """Trava de supervisao: atividade humana retoma e para o assistente."""

    def __init__(self, config: ConfigAssistente | None = None,
                 ao_parar=None) -> None:
        self.config = config or ConfigAssistente.carregar()
        self._ao_parar = ao_parar
        self._politica = self._carregar_politica()
        self._sessao = ""
        self._retomado = False
        self._parada_consumida = False
        self._parada_notificada = False
        self._ultima_acao_assistente = 0.0
        self._ecos = 0
        self._eventos_humanos = 0
        self._motivo = ""

    # ----- caminhos e persistencia da politica ----------------------

    @property
    def _diretorio(self) -> Path:
        return self.config._diretorio

    @property
    def caminho(self) -> Path:
        return self._diretorio / _ARQUIVO

    def _padrao(self) -> dict:
        return {"ativada": True, "carencia_ms": 300}

    def _validar(self, politica: dict) -> dict:
        carencia = int(politica.get("carencia_ms", 300))
        if not (_CARENCIA_MIN <= carencia <= _CARENCIA_MAX):
            raise ValueError(
                "carencia_ms fora da faixa %d a %d"
                % (_CARENCIA_MIN, _CARENCIA_MAX))
        return {
            "ativada": bool(politica.get("ativada", True)),
            "carencia_ms": carencia,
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

    def definir_politica(self, ativada=None, carencia_ms=None) -> dict:
        nova = dict(self._politica)
        if ativada is not None:
            nova["ativada"] = bool(ativada)
        if carencia_ms is not None:
            nova["carencia_ms"] = carencia_ms
        self._politica = self._validar(nova)
        self._salvar_politica()
        return self.politica()

    # ----- sessao -----------------------------------------------------

    def iniciar_sessao(self, sessao: str) -> dict:
        sessao = str(sessao or "").strip()
        if not sessao:
            raise ValueError("sessao vazia nao abre a supervisao")
        self._sessao = sessao
        self._retomado = False
        self._parada_consumida = False
        self._parada_notificada = False
        self._ultima_acao_assistente = 0.0
        self._ecos = 0
        self._eventos_humanos = 0
        self._motivo = ""
        return self.estado()

    def encerrar_sessao(self) -> None:
        self._sessao = ""
        self._retomado = False
        self._motivo = ""

    def registrar_acao_assistente(self, quando: float | None = None) -> None:
        """Marca que o ultimo movimento foi do proprio assistente."""
        if not self._sessao:
            raise ValueError("sem sessao aberta, acao nao conta")
        self._ultima_acao_assistente = float(
            quando if quando is not None else time.time())

    # ----- eventos e retomada ------------------------------------------

    def registrar_evento(self, tipo: str, origem: str = "prestador",
                         marca_propria: bool = False,
                         quando: float | None = None) -> dict:
        if tipo not in _TIPOS_EVENTO:
            raise ValueError("tipo de evento desconhecido: %r" % (tipo,))
        agora = float(quando if quando is not None else time.time())
        if not self._sessao or not self._politica["ativada"] or self._retomado:
            return self.estado()
        if marca_propria:
            self._ecos += 1
            return self.estado()
        if origem not in _ORIGENS_HUMANAS:
            return self.estado()
        carencia = self._politica["carencia_ms"] / 1000.0
        if (self._ultima_acao_assistente
                and agora - self._ultima_acao_assistente < carencia):
            self._ecos += 1
            return self.estado()
        self._eventos_humanos += 1
        self._retomado = True
        self._motivo = "atividade de %s (%s) retomou o controle" % (origem, tipo)
        if self._ao_parar is not None and not self._parada_notificada:
            self._parada_notificada = True
            self._ao_parar(self._motivo)
        return self.estado()

    def consumir_parada(self) -> bool:
        """True uma unica vez apos a retomada; quem chama manda parar."""
        if self._parada_consumida or not self._retomado:
            return False
        self._parada_consumida = True
        return True

    def pode_continuar(self) -> bool:
        return bool(self._sessao) and not self._retomado

    def liberar_apos_nova_observacao(self) -> dict:
        """So depois de olhar a tela de novo o assistente pode voltar."""
        if not self._sessao:
            raise ValueError("sem sessao aberta, nada a liberar")
        self._retomado = False
        self._parada_consumida = False
        self._parada_notificada = False
        self._ultima_acao_assistente = 0.0
        self._motivo = ""
        return self.estado()

    # ----- consulta -----------------------------------------------------

    def estado(self) -> dict:
        if not self._sessao:
            motivo = "sem sessao aberta"
        elif not self._politica["ativada"]:
            motivo = "supervisao desligada"
        elif self._retomado:
            motivo = self._motivo
        else:
            motivo = "assistindo, sem retomada"
        return {
            "ativada": bool(self._politica["ativada"]),
            "carencia_ms": self._politica["carencia_ms"],
            "sessao": self._sessao,
            "ativa": bool(self._sessao),
            "retomado": self._retomado,
            "deve_parar": self._retomado and not self._parada_consumida,
            "pode_continuar": self.pode_continuar(),
            "ecos": self._ecos,
            "eventos_humanos": self._eventos_humanos,
            "motivo": motivo,
        }

    def resumo(self) -> dict:
        e = self.estado()
        return {
            "ativada": e["ativada"],
            "ativa": e["ativa"],
            "retomado": e["retomado"],
            "deve_parar": e["deve_parar"],
            "motivo": e["motivo"],
        }
