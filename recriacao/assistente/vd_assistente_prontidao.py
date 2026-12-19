"""Prontidão do assistente de IA do Virtux Desk.

Módulo original do projeto de recriação. Gera o retrato de prontidão que
o painel e um comando de diagnóstico leem: o que já está certo e o que
falta, em linguagem simples, sem nenhum segredo.

O arquivo de prontidão mora no diretório de dados do usuário, fora do
repositório. Ele traz só estados e marcas sim/não: a chave de API entra
apenas como "presente ou não", nunca como valor, nem mascarada aqui —
máscara é coisa de tela, não de arquivo de estado.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from vd_assistente_config import ConfigAssistente

_ARQUIVO_PRONTIDAO = "assistente-prontidao.json"
_CAMPOS_PROIBIDOS = ("api_key", "chave", "senha", "token", "secret")


class ProntidaoAssistente:
    """Avalia a configuração e diz, sem segredos, se dá pra usar."""

    def __init__(self, config: ConfigAssistente) -> None:
        self._config = config

    def avaliar(self) -> dict:
        cfg = self._config
        problemas: list[str] = []
        avisos: list[str] = []
        modelo = (cfg.model or "").strip()
        formato_ok = bool(modelo) and ":" in modelo
        chave_presente = cfg.tem_chave_api()
        if not cfg.enabled:
            problemas.append("O assistente está desligado. Ligue no painel pra usar.")
        if not modelo:
            problemas.append("Falta escolher o modelo (fornecedor:modelo).")
        elif not formato_ok:
            problemas.append("O modelo não está no formato fornecedor:modelo.")
        if modelo and not chave_presente:
            problemas.append("Falta guardar a chave de API do fornecedor.")
        if cfg.mode == "ativo":
            avisos.append("Modo ativo ligado: confira antes de cada pedido, o padrão seguro é dry-run.")
        if cfg.voice_enabled:
            avisos.append("Voz ligada: o pedido por voz pede confirmação antes de executar.")
        if cfg.capture_scope == "full-screen":
            avisos.append("Captura em tela inteira: o combinado é só a janela da sessão.")
        pronto = cfg.enabled and formato_ok and chave_presente
        return {
            "pronto": bool(pronto),
            "estado": "pronto" if pronto else "faltando ajuste",
            "problemas": problemas,
            "avisos": avisos,
            "checagens": {
                "ligado": bool(cfg.enabled),
                "modelo_definido": bool(modelo),
                "modelo_formato_ok": bool(formato_ok),
                "chave_presente": bool(chave_presente),
                "modo": cfg.mode,
                "voz_ligada": bool(cfg.voice_enabled),
                "escopo_captura": cfg.capture_scope,
            },
            "gerado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }

    def salvar(self) -> Path:
        dados = self.avaliar()
        texto = json.dumps(dados, ensure_ascii=False, indent=2)
        chave = self._config._ler_chave_api()
        if chave and chave in texto:
            raise ValueError("a prontidão nunca grava a chave de API")
        destino_dir = self._config.caminho_config.parent
        destino_dir.mkdir(parents=True, exist_ok=True)
        destino = destino_dir / _ARQUIVO_PRONTIDAO
        destino.write_text(texto + "\n", encoding="utf-8")
        return destino

    @staticmethod
    def carregar(diretorio: Path) -> dict | None:
        caminho = Path(diretorio) / _ARQUIVO_PRONTIDAO
        if not caminho.exists():
            return None
        dados = json.loads(caminho.read_text(encoding="utf-8"))
        ProntidaoAssistente._recusar_segredo(dados)
        return dados

    @staticmethod
    def _recusar_segredo(valor, caminho: str = "") -> None:
        if isinstance(valor, dict):
            for chave, item in valor.items():
                nome = str(chave).lower()
                if any(p in nome for p in _CAMPOS_PROIBIDOS) and nome != "chave_presente":
                    raise ValueError("campo de segredo na prontidão: %s" % (caminho + str(chave)))
                ProntidaoAssistente._recusar_segredo(item, caminho + str(chave) + ".")
        elif isinstance(valor, list):
            for item in valor:
                ProntidaoAssistente._recusar_segredo(item, caminho)
