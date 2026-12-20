# Virtux Desk - recriacao do assistente: retencao dos dados locais (original)
# Politica local de prazo dos arquivos que o assistente guarda na maquina
# do prestador (historico, notas, resumos, diagnosticos e afins): depois
# do prazo, a varredura apaga o que venceu. Configuracao, chave de API e
# a propria politica nunca sao apagadas. Nada sai da maquina, o modulo
# nunca le a chave e guarda a politica no diretorio de dados do usuario,
# fora do repositorio.
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta
from pathlib import Path

_ARQUIVO = "assistente-retencao.json"
_DIAS_PADRAO = 30
_DIAS_MINIMO = 7
_DIAS_MAXIMO = 365
_PREFIXO = "assistente-"
_EXTENSOES = {".json", ".jsonl", ".txt"}
_PROTEGIDOS_EXATOS = {_ARQUIVO, "assistente-config.json"}
_PROTEGIDO_RE = re.compile(r"(chave|segredo|secret|senha|password|credencial)", re.I)


def _agora_padrao() -> datetime:
    return datetime.now()


class RetencaoAssistente:
    """Prazo de guarda e limpeza dos dados locais do assistente."""

    def __init__(self, diretorio_dados, agora=None):
        self._dir = Path(diretorio_dados)
        self._caminho = self._dir / _ARQUIVO
        self._agora = agora or _agora_padrao
        self._dias = _DIAS_PADRAO
        self._carregar()

    # ---------- persistencia ----------
    def _carregar(self) -> None:
        try:
            bruto = json.loads(self._caminho.read_text(encoding="utf-8"))
        except Exception:
            return
        if isinstance(bruto, dict):
            dias = bruto.get("dias")
            if self._dias_validos(dias):
                self._dias = int(dias)

    def _salvar(self) -> None:
        self._dir.mkdir(parents=True, exist_ok=True)
        self._caminho.write_text(
            json.dumps({"dias": self._dias}, ensure_ascii=False, indent=1),
            encoding="utf-8",
        )

    # ---------- politica ----------
    @staticmethod
    def _dias_validos(dias) -> bool:
        return (
            isinstance(dias, int)
            and not isinstance(dias, bool)
            and (dias == 0 or _DIAS_MINIMO <= dias <= _DIAS_MAXIMO)
        )

    def dias(self) -> int:
        return self._dias

    def definir_dias(self, dias):
        """Define o prazo: 0 = guardar pra sempre, ou de 7 a 365 dias."""
        if not self._dias_validos(dias):
            return False, "Prazo invalido: use 0 (pra sempre) ou de 7 a 365 dias."
        self._dias = int(dias)
        self._salvar()
        return True, ""

    # ---------- varredura ----------
    def _protegido(self, caminho: Path) -> bool:
        nome = caminho.name
        return nome in _PROTEGIDOS_EXATOS or bool(_PROTEGIDO_RE.search(nome))

    def _candidatos(self):
        if not self._dir.is_dir():
            return []
        saida = []
        for caminho in sorted(self._dir.iterdir()):
            if not caminho.is_file():
                continue
            if not caminho.name.startswith(_PREFIXO):
                continue
            if caminho.suffix.lower() not in _EXTENSOES:
                continue
            if self._protegido(caminho):
                continue
            saida.append(caminho)
        return saida

    def varrer(self, aplicar: bool = False) -> dict:
        """Lista o que venceu; com aplicar=True, apaga de verdade.

        Sem prazo (dias = 0) nada vence. A idade vem da data de
        modificacao do arquivo, comparada com o relogio injetado.
        """
        resultado = {"prazo_dias": self._dias, "vencidos": [], "apagados": [],
                     "mantidos": 0, "bytes_liberados": 0}
        if self._dias == 0:
            resultado["mantidos"] = len(self._candidatos())
            return resultado
        limite = self._agora() - timedelta(days=self._dias)
        for caminho in self._candidatos():
            try:
                alterado = datetime.fromtimestamp(caminho.stat().st_mtime)
                tamanho = caminho.stat().st_size
            except OSError:
                continue
            if alterado >= limite:
                resultado["mantidos"] += 1
                continue
            item = {"arquivo": caminho.name, "bytes": tamanho,
                    "ultima_alteracao": alterado.date().isoformat()}
            resultado["vencidos"].append(item)
            if aplicar:
                try:
                    caminho.unlink()
                except OSError:
                    continue
                resultado["apagados"].append(item)
                resultado["bytes_liberados"] += tamanho
        return resultado

    def limpar(self) -> dict:
        return self.varrer(aplicar=True)

    # ---------- visoes ----------
    def resumo(self) -> dict:
        v = self.varrer()
        return {
            "dias": self._dias,
            "arquivos_guardados": v["mantidos"] + len(v["vencidos"]),
            "arquivos_vencidos": len(v["vencidos"]),
            "bytes_vencidos": sum(i["bytes"] for i in v["vencidos"]),
        }

    def texto_simples(self) -> str:
        r = self.resumo()
        if self._dias == 0:
            prazo = "sem prazo (nada e apagado sozinho)"
        else:
            prazo = f"{self._dias} dias"
        return (
            f"Retencao dos dados do assistente: {prazo}. "
            f"Arquivos guardados: {r['arquivos_guardados']}. "
            f"Vencidos esperando limpeza: {r['arquivos_vencidos']}."
        )
