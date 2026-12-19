"""Teste de conexão do painel do assistente de IA do Virtux Desk.

Módulo original do projeto de recriação do Virtux Desk, escrito a partir
da especificação do assistente (ESPEC-RECRIACAO-04). É o passo que faltava
entre preencher o painel e usar o assistente na sessão: antes de atender,
o prestador aperta "testar" e descobre, em linguagem simples, se falta
modelo, se falta chave, se a chave foi recusada ou se o provedor não
respondeu.

Regras desta camada:
- a checagem local (modelo no formato fornecedor:modelo e chave guardada)
  roda sempre e nunca sai da máquina;
- a sondagem de rede é injetável: quem chama pode passar a função que
  fala com o provedor escolhido. Sem sondagem, o resultado diz com
  clareza que só a parte local foi conferida, sem inventar sucesso;
- a chave só é entregue à sondagem, em memória, pra ela montar a chamada
  ao provedor. Ela nunca entra no resultado, no log nem numa exceção
  reembalada por este módulo;
- cada resultado é uma etapa só, na ordem em que o prestador resolve:
  modelo, chave, formato, provedor.
"""

from __future__ import annotations

import time
from typing import Callable

from vd_assistente_config import ConfigAssistente

# Sondagem: recebe (modelo, chave) e devolve o código HTTP do provedor.
# Pode levantar TimeoutError ou OSError quando a rede falha.
Sondagem = Callable[[str, str], int]

CHAVE_MINIMA = 8


class TestadorConexaoAssistente:
    """Confere a configuração do assistente, local e, se der, no provedor."""

    def __init__(
        self,
        config: ConfigAssistente | None = None,
        sondar: Sondagem | None = None,
        relogio: Callable[[], float] = time.monotonic,
    ) -> None:
        self.config = config or ConfigAssistente.carregar()
        self._sondar = sondar
        self._relogio = relogio

    def _resultado(self, ok: bool, etapa: str, rotulo: str, ajuda: str, inicio: float) -> dict:
        return {
            "ok": bool(ok),
            "etapa": etapa,
            "rotulo": rotulo,
            "ajuda": ajuda,
            "modelo": self.config.model or "",
            "chave_api": self.config.chave_api_mascarada(),
            "rede_testada": etapa == "provedor",
            "duracao_ms": int(max(0.0, self._relogio() - inicio) * 1000),
        }

    def testar(self) -> dict:
        """Roda as checagens na ordem e devolve só a primeira falha."""
        inicio = self._relogio()
        config = self.config

        modelo = (config.model or "").strip()
        if not modelo or ":" not in modelo:
            return self._resultado(
                False, "modelo", "Falta escolher o modelo",
                "Escolha um modelo no formato fornecedor:modelo no painel.", inicio)

        chave = config._ler_chave_api()
        if not chave:
            return self._resultado(
                False, "chave", "Falta guardar a chave de API",
                "Cole a sua chave no painel. Ela fica só nesta máquina.", inicio)
        if len(chave) < CHAVE_MINIMA or any(c.isspace() for c in chave):
            return self._resultado(
                False, "formato", "A chave guardada parece incompleta",
                "Confira se copiou a chave inteira, sem espaços, e salve de novo.", inicio)

        if self._sondar is None:
            return self._resultado(
                True, "local", "Configuração local pronta",
                "Modelo e chave estão no lugar. A resposta do provedor "
                "só é conferida quando o motor do modelo estiver ligado.", inicio)

        try:
            codigo = int(self._sondar(modelo, chave))
        except TimeoutError:
            return self._resultado(
                False, "provedor", "O provedor demorou pra responder",
                "Confira a internet desta máquina e tente testar de novo.", inicio)
        except OSError:
            return self._resultado(
                False, "provedor", "Não deu pra falar com o provedor",
                "Confira a internet desta máquina e tente testar de novo.", inicio)
        except Exception:
            # Nunca reembalar a exceção: ela pode trazer a chave no texto.
            return self._resultado(
                False, "provedor", "O teste falhou de um jeito inesperado",
                "Tente de novo. Se seguir falhando, troque o modelo no painel.", inicio)

        if 200 <= codigo <= 299:
            return self._resultado(
                True, "provedor", "Conexão com o provedor confirmada",
                "", inicio)
        if codigo in (401, 403):
            return self._resultado(
                False, "provedor", "A chave foi recusada pelo provedor",
                "Gere uma chave nova no provedor e salve ela no painel.", inicio)
        if codigo == 404:
            return self._resultado(
                False, "provedor", "O provedor não achou esse modelo",
                "Confira o nome do modelo no painel, no formato fornecedor:modelo.", inicio)
        if codigo == 429:
            return self._resultado(
                False, "provedor", "O provedor pediu pra esperar",
                "Limite atingido por agora. Espere um pouco e teste de novo.", inicio)
        if codigo >= 500:
            return self._resultado(
                False, "provedor", "O provedor está com problema agora",
                "Isso é do lado do provedor. Espere um pouco e teste de novo.", inicio)
        return self._resultado(
            False, "provedor", "O provedor respondeu de um jeito inesperado",
            "Confira modelo e chave no painel e teste de novo.", inicio)


if __name__ == "__main__":
    print(TestadorConexaoAssistente().testar())
