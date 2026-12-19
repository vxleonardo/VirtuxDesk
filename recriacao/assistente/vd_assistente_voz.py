"""Modo de voz do prestador do assistente de IA do Virtux Desk.

Módulo original do projeto de recriação do Virtux Desk, escrito a partir
da especificação do assistente (ESPEC-RECRIACAO-04). Cuida só da escuta
por voz, no modelo apertar pra falar (push-to-talk):

- a escuta só abre com a voz ligada na configuração e com uma sessão
  ativa informada pela tela; sem sessão, nada é ouvido;
- quem fala é sempre o prestador, nunca o cliente: a origem é fixa
  neste módulo e não vem de parâmetro;
- a transcrição em pt-BR vira um pedido candidato e NÃO executa na
  hora: o prestador confere o texto e confirma, ou cancela;
- confirmar entrega o candidato à ponte do painel, pelo mesmo caminho
  do pedido de texto; cancelar e parar descartam o candidato;
- escuta parada por tempo demais expira sozinha (relógio injetável
  nos testes) e o candidato também tem prazo pra ser confirmado.

Segurança: a transcrição nunca é registrada com a chave de API; se o
texto contiver a chave guardada, ele é recusado antes de virar pedido.
Áudio nunca passa por aqui, só o texto já transcrito.
"""

from __future__ import annotations

import time
from typing import Callable

from vd_assistente_config import ConfigAssistente
from vd_assistente_painel import IDIOMA_VOZ_PADRAO
from vd_assistente_ponte import PontePainelApp

LIMITE_CARACTERES = 500
PRAZO_ESCUTA_S = 30.0
PRAZO_CONFIRMACAO_S = 60.0


class ModoVozPrestador:
    """Máquina de estados da voz: desligada, pronta, ouvindo, conferindo."""

    def __init__(
        self,
        config: ConfigAssistente | None = None,
        ponte: PontePainelApp | None = None,
        relogio: Callable[[], float] = time.monotonic,
    ) -> None:
        self.config = config or (ponte.config if ponte else ConfigAssistente.carregar())
        self.ponte = ponte or PontePainelApp(self.config)
        self._relogio = relogio
        self._ouvindo_desde: float | None = None
        self._candidato: str = ""
        self._candidato_em: float | None = None

    # ----- estado ---------------------------------------------------

    def _expirar(self) -> None:
        agora = self._relogio()
        if self._ouvindo_desde is not None and agora - self._ouvindo_desde > PRAZO_ESCUTA_S:
            self._ouvindo_desde = None
        if self._candidato and self._candidato_em is not None and agora - self._candidato_em > PRAZO_CONFIRMACAO_S:
            self._candidato = ""
            self._candidato_em = None

    def estado(self) -> dict:
        self._expirar()
        if not self.config.voice_enabled:
            codigo, rotulo = "desligada", "Voz desligada"
        elif self._candidato:
            codigo, rotulo = "conferindo", "Confira o pedido antes de confirmar"
        elif self._ouvindo_desde is not None:
            codigo, rotulo = "ouvindo", "Ouvindo o prestador"
        else:
            codigo, rotulo = "pronta", "Voz pronta: segure pra falar"
        return {
            "estado": codigo,
            "rotulo": rotulo,
            "origem": "prestador",
            "idioma": IDIOMA_VOZ_PADRAO if self.config.voice_enabled else "",
            "ouvindo": self._ouvindo_desde is not None,
            "candidato": self._candidato,
        }

    # ----- escuta (apertar pra falar) --------------------------------

    def iniciar_escuta(self, sessao_ativa: bool) -> dict:
        self._expirar()
        if not self.config.voice_enabled:
            return {"ok": False, "motivo": "voz desligada", "estado": self.estado()["estado"]}
        if not sessao_ativa:
            return {"ok": False, "motivo": "sem sessão ativa", "estado": self.estado()["estado"]}
        if self._ouvindo_desde is not None:
            return {"ok": False, "motivo": "já está ouvindo", "estado": self.estado()["estado"]}
        self._candidato = ""
        self._candidato_em = None
        self._ouvindo_desde = self._relogio()
        return {"ok": True, "estado": self.estado()["estado"]}

    def receber_transcricao(self, texto: str, idioma: str = IDIOMA_VOZ_PADRAO) -> dict:
        """Recebe o texto transcrito e guarda como candidato, sem executar."""
        self._expirar()
        if self._ouvindo_desde is None:
            return {"ok": False, "motivo": "não está ouvindo", "estado": self.estado()["estado"]}
        self._ouvindo_desde = None
        if (idioma or "").strip() != IDIOMA_VOZ_PADRAO:
            return {"ok": False, "motivo": "idioma da voz deve ser pt-BR", "estado": self.estado()["estado"]}
        candidato = (texto or "").strip()
        if not candidato:
            return {"ok": False, "motivo": "transcrição vazia", "estado": self.estado()["estado"]}
        if len(candidato) > LIMITE_CARACTERES:
            return {"ok": False, "motivo": "transcrição longa demais", "estado": self.estado()["estado"]}
        chave = self.config._ler_chave_api()
        if chave and chave in candidato:
            return {"ok": False, "motivo": "transcrição recusada", "estado": self.estado()["estado"]}
        self._candidato = candidato
        self._candidato_em = self._relogio()
        return {"ok": True, "candidato": candidato, "estado": self.estado()["estado"]}

    # ----- confirmação / descarte -------------------------------------

    def confirmar(self) -> dict:
        """Confirma o candidato e entrega à ponte, como pedido de voz."""
        self._expirar()
        if not self._candidato:
            return {"ok": False, "motivo": "nada pra confirmar", "estado": self.estado()["estado"]}
        candidato, self._candidato, self._candidato_em = self._candidato, "", None
        resultado = dict(self.ponte.enviar_pedido_voz(candidato))
        resultado["candidato"] = candidato
        resultado["estado_voz"] = self.estado()["estado"]
        return resultado

    def cancelar(self) -> dict:
        self._ouvindo_desde = None
        self._candidato = ""
        self._candidato_em = None
        return {"ok": True, "estado": self.estado()["estado"]}

    def parar(self) -> dict:
        """Parada total: descarta escuta e candidato e para o assistente."""
        self.cancelar()
        resultado = dict(self.ponte.parar())
        resultado["estado_voz"] = self.estado()["estado"]
        return resultado


if __name__ == "__main__":
    voz = ModoVozPrestador()
    print(voz.estado())
    print(voz.iniciar_escuta(sessao_ativa=True))
