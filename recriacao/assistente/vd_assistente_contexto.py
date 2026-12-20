# Virtux Desk - recriacao do assistente: contexto minimo (original)
# O assistente nao varre o aparelho atendido por conta propria. Ele so
# recebe o contexto que o prestador liberar, categoria por categoria, e
# so na hora em que o prestador pedir a coleta: sistema, processos,
# servicos, registros (logs) e tela. Tres categorias nunca entram, nem
# ligadas na mao: o que foi digitado, documentos pessoais e a area de
# transferencia. Cada coleta vale por poucos minutos e montar o
# contexto com coleta vencida devolve vazio. Encerrar a sessao apaga
# as coletas dela. A politica fica no diretorio de dados do usuario,
# fora do repositorio, e o modulo nunca le a chave de API.
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta
from pathlib import Path

_ARQUIVO = "assistente-contexto.json"
_VALIDADE_MIN = 1
_VALIDADE_MAX = 30
_VALIDADE_PADRAO_MIN = 5
_TEXTO_MAX = 4000

CATEGORIAS_PERMITIDAS = ("sistema", "processos", "servicos", "registros", "tela")
CATEGORIAS_PROIBIDAS = ("teclas_digitadas", "documentos", "area_transferencia")

_SEGREDO_RE = re.compile(
    r"(sk-[A-Za-z0-9_-]{8,}|api[_ ]?key|senha\s*[:=]|password\s*[:=]|"
    r"token\s*[:=]|bearer\s+[A-Za-z0-9._-]{8,}|[A-Fa-f0-9]{32,})",
    re.IGNORECASE,
)


def _agora_padrao() -> datetime:
    return datetime.now()


def _parece_segredo(texto) -> bool:
    return isinstance(texto, str) and bool(_SEGREDO_RE.search(texto))


class ContextoAssistente:
    """Politica e coletas do contexto minimo que o assistente recebe."""

    def __init__(self, diretorio_dados, agora=None):
        self._dir = Path(diretorio_dados)
        self._caminho = self._dir / _ARQUIVO
        self._agora = agora or _agora_padrao
        self._validade_min = _VALIDADE_PADRAO_MIN
        self._liberadas = {nome: False for nome in CATEGORIAS_PERMITIDAS}
        # tela nasce desligada e continua desligada ate liberar na mao
        self._coletas = {}  # sessao -> {categoria: (texto, coletado_em)}
        self._carregar()

    # ---------- persistencia (so a politica; coleta e da sessao) ----------
    def _carregar(self) -> None:
        try:
            bruto = json.loads(self._caminho.read_text(encoding="utf-8"))
        except Exception:
            return
        if not isinstance(bruto, dict):
            return
        if any(k in bruto for k in ("api_key", "chave", "senha", "token")):
            return
        val = bruto.get("validade_min")
        if isinstance(val, int) and not isinstance(val, bool):
            if _VALIDADE_MIN <= val <= _VALIDADE_MAX:
                self._validade_min = val
        lib = bruto.get("liberadas")
        if isinstance(lib, dict):
            for nome in CATEGORIAS_PERMITIDAS:
                if isinstance(lib.get(nome), bool):
                    self._liberadas[nome] = lib[nome]

    def salvar(self) -> Path:
        self._dir.mkdir(parents=True, exist_ok=True)
        dados = {"validade_min": self._validade_min, "liberadas": dict(self._liberadas)}
        self._caminho.write_text(
            json.dumps(dados, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )
        return self._caminho

    # ---------- politica ----------
    def definir_validade(self, minutos) -> bool:
        if isinstance(minutos, bool) or not isinstance(minutos, int):
            return False
        if not (_VALIDADE_MIN <= minutos <= _VALIDADE_MAX):
            return False
        self._validade_min = minutos
        return True

    def liberar(self, categoria, ligado=True) -> bool:
        """Libera ou bloqueia uma categoria. Proibida nunca libera."""
        if categoria in CATEGORIAS_PROIBIDAS:
            return False
        if categoria not in CATEGORIAS_PERMITIDAS:
            return False
        self._liberadas[categoria] = bool(ligado)
        return True

    def liberada(self, categoria) -> bool:
        if categoria in CATEGORIAS_PROIBIDAS:
            return False
        return bool(self._liberadas.get(categoria, False))

    def politica(self) -> dict:
        return {
            "validade_min": self._validade_min,
            "liberadas": dict(self._liberadas),
            "proibidas": list(CATEGORIAS_PROIBIDAS),
        }

    # ---------- coleta (so sob pedido, so categoria liberada) ----------
    def registrar_coleta(self, sessao_id, categoria, texto) -> bool:
        if not isinstance(sessao_id, str) or not sessao_id.strip():
            return False
        if not self.liberada(categoria):
            return False
        if not isinstance(texto, str) or not texto.strip():
            return False
        if len(texto) > _TEXTO_MAX or _parece_segredo(texto):
            return False
        self._coletas.setdefault(sessao_id, {})[categoria] = (texto, self._agora())
        return True

    def _vigente(self, coletado_em) -> bool:
        return self._agora() <= coletado_em + timedelta(minutes=self._validade_min)

    def montar_contexto(self, sessao_id) -> dict:
        """So consulta: devolve as coletas vigentes da sessao, por categoria."""
        saida = {}
        for categoria, (texto, quando) in self._coletas.get(sessao_id, {}).items():
            if self.liberada(categoria) and self._vigente(quando):
                saida[categoria] = texto
        return saida

    def coletas(self, sessao_id) -> list:
        return sorted(self.montar_contexto(sessao_id).keys())

    def encerrar_sessao(self, sessao_id) -> int:
        return len(self._coletas.pop(sessao_id, {}))
