"""Ponte do painel de administração do assistente de IA do Virtux Desk.

Módulo original do projeto de recriação do Virtux Desk. É a camada que o
painel do app usa pra mostrar e editar o assistente sem tocar direto nos
arquivos de configuração.

Regras desta camada:
- a chave de API nunca volta pra tela: só entra, só sai mascarada;
- toda edição passa pela validação da configuração antes de salvar;
- a prontidão é uma lista curta, em linguagem simples, do que falta
  pra o assistente poder atender um pedido.
"""

from __future__ import annotations

from vd_assistente import ControladorAssistente
from vd_assistente_config import ConfigAssistente

IDIOMA_VOZ_PADRAO = "pt-BR"


class PainelAssistente:
    """Visão segura e edição da configuração, feita pro painel do app."""

    def __init__(self, config: ConfigAssistente | None = None) -> None:
        self.config = config or ConfigAssistente.carregar()
        self._controle = ControladorAssistente(self.config)

    # ----- leitura pra tela ----------------------------------------

    def prontidao(self) -> list[dict]:
        """Checagens de prontidão, na ordem em que o prestador resolve."""
        config = self.config
        modelo_ok = bool((config.model or "").strip()) and ":" in config.model
        return [
            {
                "id": "ligado",
                "rotulo": "Assistente ligado",
                "ok": bool(config.enabled),
                "ajuda": "" if config.enabled else "Ligue o assistente pra ele atender pedidos.",
            },
            {
                "id": "modelo",
                "rotulo": "Modelo escolhido",
                "ok": modelo_ok,
                "ajuda": "" if modelo_ok else "Escolha um modelo no formato fornecedor:modelo.",
            },
            {
                "id": "chave",
                "rotulo": "Chave de API guardada",
                "ok": config.tem_chave_api(),
                "ajuda": "" if config.tem_chave_api() else "Cole a sua chave. Ela fica só nesta máquina, fora do programa.",
            },
            {
                "id": "modo-seguro",
                "rotulo": "Modo de operação",
                "ok": config.mode in ("dry-run", "ativo"),
                "ajuda": "Dry-run simula e não mexe na máquina do cliente." if config.mode == "dry-run" else "",
            },
            {
                "id": "voz",
                "rotulo": "Voz em português",
                "ok": True,
                "ajuda": "Voz ligada, idioma pt-BR." if config.voice_enabled else "Voz desligada. Ligar usa o idioma pt-BR.",
            },
        ]

    def pronto(self) -> bool:
        obrigatorios = {"ligado", "modelo", "chave"}
        return all(item["ok"] for item in self.prontidao() if item["id"] in obrigatorios)

    def visao(self) -> dict:
        """Tudo que a tela pode mostrar. Sem a chave de API em texto."""
        return {
            "enabled": bool(self.config.enabled),
            "model": self.config.model,
            "mode": self.config.mode,
            "voice_enabled": bool(self.config.voice_enabled),
            "voice_language": IDIOMA_VOZ_PADRAO if self.config.voice_enabled else "",
            "capture_scope": self.config.capture_scope,
            "tem_chave_api": self.config.tem_chave_api(),
            "chave_api": self.config.chave_api_mascarada(),
            "pronto": self.pronto(),
            "prontidao": self.prontidao(),
            "status": self._controle.status(),
            "ultimas_linhas_log": self._controle.ultimas_linhas_log(20),
        }

    # ----- edição pelo painel ---------------------------------------

    def aplicar_edicao(self, campos: dict, nova_chave: str | None = None, remover_chave: bool = False) -> dict:
        """Aplica os campos editados, valida, salva e devolve a visão.

        Só os campos conhecidos do painel são aceitos. A chave nova, se
        vier, vai direto pro arquivo separado e não volta na resposta.
        """
        permitidos = ("enabled", "model", "mode", "voice_enabled", "capture_scope")
        for nome in permitidos:
            if nome in campos:
                setattr(self.config, nome, campos[nome])
        self.config.validar()
        self.config.salvar()
        if remover_chave:
            self.config.remover_chave_api()
        elif nova_chave is not None and str(nova_chave).strip():
            self.config.definir_chave_api(str(nova_chave))
        return self.visao()

    def alternar(self, ligado: bool) -> dict:
        return self.aplicar_edicao({"enabled": bool(ligado)})

    def definir_voz(self, ligada: bool) -> dict:
        return self.aplicar_edicao({"voice_enabled": bool(ligada)})
