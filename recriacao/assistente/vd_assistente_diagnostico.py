"""Diagnóstico seguro do assistente de IA do Virtux Desk.

Módulo original do projeto de recriação do Virtux Desk. Junta, num pacote
só, o que o suporte precisa pra entender por que o assistente não está
pronto: configuração em visão segura, prontidão e últimas linhas do log.

Regras desta camada:
- a chave de API nunca entra no pacote: só a versão mascarada, e qualquer
  linha de log que contenha a chave sai com ela trocada pela máscara;
- nada sai da máquina por aqui: coletar só monta o dict e salvar grava
  no diretório de dados do usuário, fora do repositório;
- sem sondagem de rede: o diagnóstico é local e instantâneo.
"""

from __future__ import annotations

import json
import platform
from datetime import datetime, timezone
from pathlib import Path

from vd_assistente_painel import PainelAssistente
from vd_assistente_config import ConfigAssistente

_ARQUIVO_DIAGNOSTICO = "assistente-diagnostico.json"
_LIMITE_LOG = 50


def _agora_padrao() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _redigir(texto: str, chave: str, mascara: str) -> str:
    if chave and chave in texto:
        return texto.replace(chave, mascara or "••••")
    return texto


class DiagnosticoAssistente:
    """Coleta segura pro suporte, a partir do painel existente."""

    def __init__(self, painel: PainelAssistente | None = None,
                 config: ConfigAssistente | None = None) -> None:
        self.painel = painel or PainelAssistente(config)

    def coletar(self, agora: str | None = None,
                sistema: dict | None = None) -> dict:
        config = self.painel.config
        chave = config._ler_chave_api()
        mascara = config.chave_api_mascarada()
        visao = self.painel.visao()
        log = [_redigir(str(linha), chave, mascara)
               for linha in visao.get("ultimas_linhas_log", [])][-_LIMITE_LOG:]
        info = sistema if sistema is not None else {
            "sistema": platform.system(),
            "versao_sistema": platform.version(),
            "maquina": platform.machine(),
            "python": platform.python_version(),
        }
        pacote = {
            "gerado_em": agora or _agora_padrao(),
            "sistema": dict(info),
            "assistente": {
                "enabled": visao["enabled"],
                "model": visao["model"],
                "mode": visao["mode"],
                "voice_enabled": visao["voice_enabled"],
                "voice_language": visao["voice_language"],
                "capture_scope": visao["capture_scope"],
                "tem_chave_api": visao["tem_chave_api"],
                "chave_api": mascara,
                "pronto": visao["pronto"],
                "status": visao["status"],
            },
            "prontidao": visao["prontidao"],
            "ultimas_linhas_log": log,
            "avisos": self._avisos(visao),
        }
        # Defesa em profundidade: a chave crua não pode aparecer em
        # nenhum canto do pacote serializado.
        serializado = json.dumps(pacote, ensure_ascii=False)
        if chave and chave in serializado:
            pacote["ultimas_linhas_log"] = [
                _redigir(linha, chave, mascara) for linha in log
            ]
            pacote["avisos"] = [
                _redigir(a, chave, mascara) for a in pacote["avisos"]
            ]
        return pacote

    @staticmethod
    def _avisos(visao: dict) -> list[str]:
        avisos = []
        for item in visao.get("prontidao", []):
            if not item.get("ok") and item.get("ajuda"):
                avisos.append("%s: %s" % (item["rotulo"], item["ajuda"]))
        if visao.get("mode") == "dry-run":
            avisos.append("Modo dry-run: o assistente simula e não mexe "
                          "na máquina do cliente.")
        return avisos

    def salvar(self, agora: str | None = None,
               sistema: dict | None = None) -> Path:
        pacote = self.coletar(agora=agora, sistema=sistema)
        destino_dir = self.painel.config._diretorio
        destino_dir.mkdir(parents=True, exist_ok=True)
        destino = destino_dir / _ARQUIVO_DIAGNOSTICO
        destino.write_text(
            json.dumps(pacote, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8")
        return destino
