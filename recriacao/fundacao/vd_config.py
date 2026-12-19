"""Configuração do aparelho no Virtux Desk (recriação).

Módulo original da fundação recriada, escrito a partir do comportamento
descrito em branding/ESPEC-RECRIACAO-01-arquitetura.md e
branding/ESPEC-RECRIACAO-02-protocolo.md:

- cada aparelho tem um ID numérico exibido (o número que o usuário digita
  pra conectar) e um UUID que o servidor usa pra reconhecer a máquina;
- o aparelho aponta pra um servidor de encontro próprio (no produto, o
  endereço e a chave do servidor da Virtux nascem embutidos na compilação;
  aqui o campo pode ficar vazio, que significa "usar o embutido");
- as opções básicas do aparelho (qualidade padrão da sessão, gravar
  sessão) moram aqui, com valores padrão e validação simples.

A configuração vive em JSON no diretório de dados do usuário, nunca
dentro do repositório. A chave privada da identidade NÃO fica aqui:
ela é da vd_identidade, em arquivo separado.
"""

from __future__ import annotations

import json
import os
import random
import uuid
from pathlib import Path

QUALIDADES = ("rapida", "equilibrada", "nitida")

_ARQUIVO_CONFIG = "config.json"


def diretorio_dados() -> Path:
    """Onde ficam os dados locais do Virtux Desk nesta máquina."""
    override = os.environ.get("VIRTUX_DESK_DATA_DIR")
    if override:
        base = Path(override)
    elif os.name == "nt":
        raiz = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        base = Path(raiz) / "VirtuxDesk"
    elif os.uname().sysname == "Darwin":  # type: ignore[attr-defined]
        base = Path.home() / "Library" / "Application Support" / "VirtuxDesk"
    else:
        raiz = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
        base = Path(raiz) / "VirtuxDesk"
    base.mkdir(parents=True, exist_ok=True)
    return base


def _novo_id() -> int:
    """ID numérico de 9 dígitos, como o exibido na tela do aparelho."""
    return random.SystemRandom().randint(100_000_000, 999_999_999)


class ConfigAparelho:
    """Configuração persistente do aparelho, com padrões e validação."""

    def __init__(
        self,
        servidor: str = "",
        id_exibido: int | None = None,
        uuid_aparelho: str | None = None,
        qualidade_padrao: str = "equilibrada",
        gravar_sessao: bool = False,
    ) -> None:
        self.servidor = servidor
        self.id_exibido = id_exibido if id_exibido is not None else _novo_id()
        self.uuid_aparelho = uuid_aparelho or str(uuid.uuid4())
        self.qualidade_padrao = qualidade_padrao
        self.gravar_sessao = gravar_sessao
        self.validar()

    # -- validação -----------------------------------------------------------

    def validar(self) -> None:
        if not isinstance(self.servidor, str):
            raise ValueError("servidor precisa ser texto")
        servidor = self.servidor.strip()
        if servidor:
            host = servidor.split("://", 1)[-1].split("/", 1)[0]
            if not host or " " in host:
                raise ValueError("endereço de servidor com formato estranho")
        if not isinstance(self.id_exibido, int) or isinstance(self.id_exibido, bool):
            raise ValueError("ID exibido precisa ser número inteiro")
        if not (1 <= self.id_exibido <= 999_999_999):
            raise ValueError("ID exibido fora do intervalo aceito")
        try:
            uuid.UUID(str(self.uuid_aparelho))
        except (ValueError, AttributeError, TypeError) as erro:
            raise ValueError("UUID do aparelho inválido") from erro
        if self.qualidade_padrao not in QUALIDADES:
            raise ValueError(
                f"qualidade padrão precisa ser uma de: {', '.join(QUALIDADES)}"
            )
        if not isinstance(self.gravar_sessao, bool):
            raise ValueError("gravar_sessao precisa ser verdadeiro ou falso")

    # -- persistência ----------------------------------------------------------

    def para_dict(self) -> dict:
        return {
            "versao": 1,
            "servidor": self.servidor,
            "id_exibido": self.id_exibido,
            "uuid_aparelho": self.uuid_aparelho,
            "qualidade_padrao": self.qualidade_padrao,
            "gravar_sessao": self.gravar_sessao,
        }

    @classmethod
    def de_dict(cls, dados: dict) -> "ConfigAparelho":
        """Monta a partir do JSON; campo ausente cai no valor padrão."""
        if not isinstance(dados, dict):
            raise ValueError("configuração precisa ser um objeto JSON")
        config = cls(
            servidor=dados.get("servidor", ""),
            id_exibido=dados.get("id_exibido"),
            uuid_aparelho=dados.get("uuid_aparelho"),
            qualidade_padrao=dados.get("qualidade_padrao", "equilibrada"),
            gravar_sessao=dados.get("gravar_sessao", False),
        )
        return config

    @classmethod
    def carregar(cls, pasta: Path | None = None) -> "ConfigAparelho":
        """Lê a configuração guardada. FileNotFoundError se ainda não há."""
        caminho = (pasta or diretorio_dados()) / _ARQUIVO_CONFIG
        dados = json.loads(caminho.read_text(encoding="utf-8"))
        return cls.de_dict(dados)

    @classmethod
    def carregar_ou_criar(cls, pasta: Path | None = None) -> "ConfigAparelho":
        """Primeira execução cria com padrões (e ID/UUID novos) e guarda."""
        try:
            return cls.carregar(pasta)
        except FileNotFoundError:
            config = cls()
            config.salvar(pasta)
            return config

    def salvar(self, pasta: Path | None = None) -> Path:
        self.validar()
        destino = pasta or diretorio_dados()
        destino.mkdir(parents=True, exist_ok=True)
        caminho = destino / _ARQUIVO_CONFIG
        caminho.write_text(
            json.dumps(self.para_dict(), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        return caminho

    def __repr__(self) -> str:
        return (
            f"ConfigAparelho(id={self.id_exibido}, servidor={self.servidor!r}, "
            f"qualidade={self.qualidade_padrao!r}, gravar={self.gravar_sessao})"
        )
