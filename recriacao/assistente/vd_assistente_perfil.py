"""Exportar e importar as preferências do assistente, sem a chave.

Módulo original do projeto de recriação do Virtux Desk. Segue a ideia
que TeamViewer e AnyDesk usam pra levar as configurações de uma
máquina pra outra (exportar ajustes / copiar a pasta de configuração):
o prestador exporta um arquivo só com as preferências e importa na
outra máquina.

Regras desta camada:
- a chave de API nunca entra no arquivo exportado: ela fica na máquina
  de origem, no arquivo separado dela, e importar não apaga nem troca
  a chave que já existe na máquina de destino;
- arquivo com qualquer campo de chave (api_key, chave, token, secret)
  em qualquer nível é recusado inteiro, sem aplicar nada;
- importar valida tudo pela ConfigAssistente antes de salvar: valor
  fora do permitido não entra e a configuração atual fica intacta;
- nada sai pela rede: exportar monta o dict, salvar/importar usam só
  arquivos locais escolhidos pelo prestador.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from vd_assistente_config import ConfigAssistente

VERSAO_PERFIL = 1
_ARQUIVO_PERFIL = "assistente-perfil.json"
_CAMPOS = ("enabled", "model", "mode", "voice_enabled",
           "capture_scope", "log_file")
_CAMPOS_PROIBIDOS = ("api_key", "api-key", "chave", "chave_api",
                     "token", "secret", "senha", "password")


def _agora_padrao() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _contem_campo_proibido(obj) -> str:
    if isinstance(obj, dict):
        for chave, valor in obj.items():
            if str(chave).strip().lower() in _CAMPOS_PROIBIDOS:
                return str(chave)
            achado = _contem_campo_proibido(valor)
            if achado:
                return achado
    elif isinstance(obj, (list, tuple)):
        for item in obj:
            achado = _contem_campo_proibido(item)
            if achado:
                return achado
    return ""


class PerfilAssistente:
    """Exportação e importação seguras das preferências."""

    def __init__(self, config: ConfigAssistente | None = None) -> None:
        self.config = config or ConfigAssistente.carregar()

    def exportar(self, agora: str | None = None) -> dict:
        pacote = {
            "versao": VERSAO_PERFIL,
            "tipo": "virtux-desk-assistente-perfil",
            "exportado_em": agora or _agora_padrao(),
            "tem_chave_na_origem": bool(self.config.tem_chave_api()),
            "config": self.config.como_dict(),
        }
        # Defesa em profundidade: a chave crua não pode aparecer.
        chave = self.config._ler_chave_api()
        if chave and chave in json.dumps(pacote, ensure_ascii=False):
            raise ValueError("exportação recusada: chave vazaria no arquivo")
        return pacote

    def salvar(self, destino: Path | None = None,
               agora: str | None = None) -> Path:
        pacote = self.exportar(agora=agora)
        alvo = Path(destino) if destino else (
            self.config._diretorio / _ARQUIVO_PERFIL)
        alvo.parent.mkdir(parents=True, exist_ok=True)
        alvo.write_text(json.dumps(pacote, ensure_ascii=False, indent=2)
                        + "\n", encoding="utf-8")
        return alvo

    def importar(self, pacote: dict) -> dict:
        """Valida e aplica um perfil. Devolve a configuração aplicada.

        A chave local não é tocada: importar preferências nunca apaga
        nem substitui a chave guardada nesta máquina.
        """
        if not isinstance(pacote, dict):
            raise ValueError("perfil inválido: esperado um objeto")
        proibido = _contem_campo_proibido(pacote)
        if proibido:
            raise ValueError(
                "perfil recusado: contém campo de segredo %r" % proibido)
        if pacote.get("tipo") not in (None,
                                      "virtux-desk-assistente-perfil"):
            raise ValueError("perfil inválido: tipo desconhecido")
        if pacote.get("versao") not in (None, VERSAO_PERFIL):
            raise ValueError("perfil inválido: versão não suportada")
        dados = pacote.get("config")
        if not isinstance(dados, dict):
            raise ValueError("perfil inválido: falta a seção config")
        desconhecidos = set(dados) - set(_CAMPOS)
        if desconhecidos:
            raise ValueError(
                "perfil recusado: campos desconhecidos %s"
                % sorted(desconhecidos))
        # Constrói e valida a nova config antes de tocar na atual.
        nova = ConfigAssistente(_diretorio=self.config._diretorio,
                                **{k: dados[k] for k in _CAMPOS
                                   if k in dados})
        nova.validar()
        for campo in _CAMPOS:
            if campo in dados:
                setattr(self.config, campo, getattr(nova, campo))
        self.config.validar()
        self.config.salvar()
        return self.config.como_dict()

    def importar_arquivo(self, origem: Path) -> dict:
        texto = Path(origem).read_text(encoding="utf-8")
        try:
            pacote = json.loads(texto)
        except ValueError as exc:
            raise ValueError("perfil inválido: JSON quebrado") from exc
        return self.importar(pacote)
