"""Controlador do assistente de IA do Virtux Desk.

Módulo original do projeto de recriação do Virtux Desk. Recebe o pedido
do prestador, registra tudo em log com data e hora, e responde pelo
estado do assistente.

Nesta fase ele roda em modo dry-run: simula o atendimento do pedido e
anota no log cada ação que executaria, sem tocar em nada na máquina do
cliente. O modo ativo existe na configuração, mas a execução real ainda
não está ligada; pedir ativação nele devolve recusa explicada no log.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from vd_assistente_config import ConfigAssistente

_PASSOS_SIMULADOS = (
    "interpretar o pedido do prestador",
    "capturar a tela da sessão dentro do escopo configurado",
    "planejar a sequência de ações",
    "executar cliques e digitação na máquina do cliente",
    "aguardar a supervisão do prestador a cada passo",
)


class ControladorAssistente:
    """Liga, desliga e acompanha o assistente durante a sessão."""

    def __init__(self, config: ConfigAssistente | None = None) -> None:
        self.config = config or ConfigAssistente.carregar()
        self._rodando = False
        self._pedido_atual = ""
        self._iniciado_em = ""

    # ----- log ------------------------------------------------------

    def _agora(self) -> str:
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def _registrar(self, mensagem: str) -> None:
        caminho = self.config.caminho_log
        caminho.parent.mkdir(parents=True, exist_ok=True)
        linha = "[%s] %s\n" % (self._agora(), mensagem)
        with caminho.open("a", encoding="utf-8") as arquivo:
            arquivo.write(linha)

    def ultimas_linhas_log(self, quantidade: int = 20) -> list[str]:
        caminho = self.config.caminho_log
        if not caminho.exists():
            return []
        linhas = caminho.read_text(encoding="utf-8").splitlines()
        return linhas[-quantidade:]

    # ----- estado ---------------------------------------------------

    def status(self) -> dict:
        return {
            "enabled": bool(self.config.enabled),
            "model": self.config.model or "não definido",
            "mode": self.config.mode,
            "voice_enabled": bool(self.config.voice_enabled),
            "capture_scope": self.config.capture_scope,
            "tem_chave_api": self.config.tem_chave_api(),
            "chave_api": self.config.chave_api_mascarada(),
            "rodando": self._rodando,
            "pedido_atual": self._pedido_atual,
            "iniciado_em": self._iniciado_em,
            "log_file": str(self.config.caminho_log),
        }

    # ----- ações ----------------------------------------------------

    def ativar(self, pedido: str) -> dict:
        """Atende um pedido do prestador, simulando no modo dry-run."""
        pedido = (pedido or "").strip()
        if not pedido:
            self._registrar("ativar recusado: pedido vazio")
            return {"ok": False, "motivo": "pedido vazio"}
        if not self.config.enabled:
            self._registrar("ativar recusado: assistente desligado na configuração")
            return {"ok": False, "motivo": "assistente desligado"}
        if self._rodando:
            self._registrar("ativar recusado: já existe um pedido em andamento")
            return {"ok": False, "motivo": "já está rodando"}
        if self.config.mode == "ativo":
            self._registrar(
                "ativar recusado: modo ativo ainda não ligado neste módulo"
            )
            return {"ok": False, "motivo": "modo ativo ainda não ligado"}

        self._rodando = True
        self._pedido_atual = pedido
        self._iniciado_em = self._agora()
        self._registrar("pedido recebido (dry-run): %s" % pedido)
        if not self.config.model:
            self._registrar("aviso: nenhum modelo definido, simulação sem modelo")
        if not self.config.tem_chave_api():
            self._registrar("aviso: nenhuma chave de API guardada")
        for indice, passo in enumerate(_PASSOS_SIMULADOS, start=1):
            self._registrar("ação pretendida %d/%d: %s" % (indice, len(_PASSOS_SIMULADOS), passo))
        self._registrar("simulação concluída, nada foi executado")
        self._rodando = False
        self._pedido_atual = ""
        self._iniciado_em = ""
        return {"ok": True, "modo": "dry-run", "acoes_registradas": len(_PASSOS_SIMULADOS)}

    def parar(self) -> dict:
        """Interrompe o assistente. Mexer no mouse ou no teclado chama isto."""
        if not self._rodando:
            self._registrar("parar chamado sem nada rodando")
            return {"ok": True, "rodando": False}
        self._registrar("assistente interrompido pelo prestador")
        self._rodando = False
        self._pedido_atual = ""
        self._iniciado_em = ""
        return {"ok": True, "rodando": False}


if __name__ == "__main__":
    controle = ControladorAssistente()
    print(controle.status())
    print(controle.ativar("abre o navegador e entra no site da Virtux"))
    print(controle.parar())
