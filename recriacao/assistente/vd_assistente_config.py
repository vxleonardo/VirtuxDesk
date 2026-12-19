"""Configuração do assistente de IA do Virtux Desk.

Módulo original do projeto de recriação do Virtux Desk. Cuida só das
preferências do assistente: liga e desliga, modelo, modo de operação,
voz e escopo de captura. A chave de API fica num arquivo separado, com
permissão restrita, e nunca aparece em log, em repr ou na configuração
comum.

Os arquivos vivem no diretório de dados do usuário, fora do repositório
e fora da pasta do programa.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

MODOS_VALIDOS = ("dry-run", "ativo")
ESCOPOS_VALIDOS = ("session-window", "full-screen")

_ARQUIVO_CONFIG = "assistente-config.json"
_ARQUIVO_CHAVE = "assistente-chave.json"


def diretorio_dados_usuario() -> Path:
    """Diretório de dados do Virtux Desk na máquina do prestador."""
    override = os.environ.get("VIRTUX_DESK_DATA_DIR", "").strip()
    if override:
        return Path(override).expanduser()
    sistema = os.name
    if sistema == "nt":
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        return Path(base) / "VirtuxDesk"
    if os.uname().sysname == "Darwin":
        return Path.home() / "Library" / "Application Support" / "VirtuxDesk"
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "VirtuxDesk"


@dataclass
class ConfigAssistente:
    """Preferências do assistente de IA.

    A chave de API não é um campo desta classe de propósito: ela mora em
    arquivo próprio e só entra e sai pelos métodos definir_chave_api e
    chave_api_mascarada.
    """

    enabled: bool = False
    model: str = ""
    mode: str = "dry-run"
    voice_enabled: bool = False
    capture_scope: str = "session-window"
    log_file: str = "assistente.log"
    _diretorio: Path = field(default_factory=diretorio_dados_usuario, repr=False)

    def __post_init__(self) -> None:
        self.validar()

    def validar(self) -> None:
        if self.mode not in MODOS_VALIDOS:
            raise ValueError(
                "mode inválido: %r (esperado um de %s)" % (self.mode, MODOS_VALIDOS)
            )
        if self.capture_scope not in ESCOPOS_VALIDOS:
            raise ValueError(
                "capture_scope inválido: %r (esperado um de %s)"
                % (self.capture_scope, ESCOPOS_VALIDOS)
            )
        modelo = (self.model or "").strip()
        if modelo and ":" not in modelo:
            raise ValueError(
                "model fora do formato vendor:modelo: %r" % (self.model,)
            )

    # ----- caminhos -------------------------------------------------

    @property
    def caminho_config(self) -> Path:
        return self._diretorio / _ARQUIVO_CONFIG

    @property
    def caminho_chave(self) -> Path:
        return self._diretorio / _ARQUIVO_CHAVE

    @property
    def caminho_log(self) -> Path:
        return self._diretorio / self.log_file

    # ----- persistência da configuração comum -----------------------

    def como_dict(self) -> dict:
        """Configuração comum em dict. Nunca inclui a chave de API."""
        return {
            "enabled": bool(self.enabled),
            "model": self.model,
            "mode": self.mode,
            "voice_enabled": bool(self.voice_enabled),
            "capture_scope": self.capture_scope,
            "log_file": self.log_file,
        }

    def salvar(self) -> Path:
        self.validar()
        self._diretorio.mkdir(parents=True, exist_ok=True)
        texto = json.dumps(self.como_dict(), ensure_ascii=False, indent=2)
        self.caminho_config.write_text(texto + "\n", encoding="utf-8")
        return self.caminho_config

    @classmethod
    def carregar(cls, diretorio: Path | None = None) -> "ConfigAssistente":
        """Lê a configuração do disco. Sem arquivo, volta os padrões."""
        base = diretorio or diretorio_dados_usuario()
        caminho = base / _ARQUIVO_CONFIG
        if not caminho.exists():
            return cls(_diretorio=base)
        dados = json.loads(caminho.read_text(encoding="utf-8"))
        conhecidos = {
            chave: dados[chave]
            for chave in (
                "enabled",
                "model",
                "mode",
                "voice_enabled",
                "capture_scope",
                "log_file",
            )
            if chave in dados
        }
        return cls(_diretorio=base, **conhecidos)

    # ----- chave de API (arquivo separado, nunca exposta) -----------

    def definir_chave_api(self, chave: str) -> None:
        """Guarda a chave de API no arquivo próprio, com acesso restrito."""
        chave = (chave or "").strip()
        self._diretorio.mkdir(parents=True, exist_ok=True)
        texto = json.dumps({"api_key": chave}, ensure_ascii=False)
        self.caminho_chave.write_text(texto + "\n", encoding="utf-8")
        if os.name != "nt":
            try:
                self.caminho_chave.chmod(0o600)
            except OSError:
                pass

    def _ler_chave_api(self) -> str:
        """Uso interno do controlador. Não chamar em log nem em tela."""
        if not self.caminho_chave.exists():
            return ""
        try:
            dados = json.loads(self.caminho_chave.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return ""
        return str(dados.get("api_key", ""))

    def tem_chave_api(self) -> bool:
        return bool(self._ler_chave_api())

    def chave_api_mascarada(self) -> str:
        """Versão segura pra exibir: vazio ou só os 4 últimos caracteres."""
        chave = self._ler_chave_api()
        if not chave:
            return ""
        if len(chave) <= 4:
            return "••••"
        return "••••" + chave[-4:]

    def remover_chave_api(self) -> None:
        try:
            self.caminho_chave.unlink()
        except FileNotFoundError:
            pass
