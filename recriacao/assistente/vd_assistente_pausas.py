# Virtux Desk - recriacao do assistente: pausas do prestador (original)
# Ferramentas de suporte remoto deixam o atendente recusar ou adiar
# conexoes novas (TeamViewer: negar sessoes de entrada; foco/DND nos
# sistemas: silenciar por um tempo com excecoes). Aqui a pausa e local
# do prestador: por um periodo curto ele nao aceita pedido novo do
# assistente, mas parar uma execucao em andamento segue sempre
# liberado. A pausa fica no diretorio de dados do usuario, fora do
# repositorio, vence sozinha e o modulo nunca le a chave de API.
from __future__ import annotations

import json
import re
import time
from pathlib import Path

_ARQUIVO = "assistente-pausas.json"
_MIN_MIN = 5
_MAX_MIN = 480
_PADRAO_MIN = 30
_MAX_MOTIVO = 200
_SEGREDO_RE = re.compile(
    r"(sk-[A-Za-z0-9_\-]{8,}|api[_ ]?key|senha\s*[:=]|password\s*[:=]|"
    r"token\s*[:=]|bearer\s+[A-Za-z0-9._\-]{8,}|[A-Fa-f0-9]{32,})",
    re.IGNORECASE,
)


def _parece_segredo(texto) -> bool:
    return isinstance(texto, str) and bool(_SEGREDO_RE.search(texto))


class PausasAssistente:
    """Pausa temporaria de pedidos novos do assistente, local."""

    def __init__(self, diretorio_dados, agora=None):
        self._dir = Path(diretorio_dados)
        self._caminho = self._dir / _ARQUIVO
        self._agora = agora or time.time
        self._ate = 0.0
        self._motivo = ""
        self._total_pausas = 0
        self._carregar()

    def _carregar(self):
        try:
            bruto = json.loads(self._caminho.read_text(encoding="utf-8"))
        except Exception:
            return
        if not isinstance(bruto, dict):
            return
        if any(k in bruto for k in ("api_key", "chave", "senha", "token")):
            return
        ate = bruto.get("ate")
        if isinstance(ate, (int, float)) and ate > 0:
            self._ate = float(ate)
        motivo = bruto.get("motivo")
        if isinstance(motivo, str) and not _parece_segredo(motivo):
            self._motivo = motivo[:_MAX_MOTIVO]
        total = bruto.get("total_pausas")
        if isinstance(total, int) and total >= 0:
            self._total_pausas = total

    def _salvar(self):
        self._dir.mkdir(parents=True, exist_ok=True)
        dados = {"ate": self._ate, "motivo": self._motivo,
                 "total_pausas": self._total_pausas}
        tmp = self._caminho.with_suffix(".tmp")
        tmp.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self._caminho)

    def _ativa(self) -> bool:
        return self._ate > float(self._agora())

    def iniciar(self, minutos=_PADRAO_MIN, motivo=""):
        if isinstance(minutos, bool) or not isinstance(minutos, int):
            return {"ok": False, "motivo_recusa": "duracao_invalida"}
        if not (_MIN_MIN <= minutos <= _MAX_MIN):
            return {"ok": False, "motivo_recusa": "duracao_fora_da_faixa"}
        if not isinstance(motivo, str):
            return {"ok": False, "motivo_recusa": "motivo_invalido"}
        motivo = motivo.strip()
        if len(motivo) > _MAX_MOTIVO or _parece_segredo(motivo):
            return {"ok": False, "motivo_recusa": "motivo_invalido"}
        self._ate = float(self._agora()) + minutos * 60
        self._motivo = motivo
        self._total_pausas += 1
        self._salvar()
        return {"ok": True, "ate": self._ate, "minutos": minutos}

    def encerrar(self):
        estava = self._ativa()
        self._ate = 0.0
        self._motivo = ""
        self._salvar()
        return {"ok": True, "estava_em_pausa": estava}

    def prorrogar(self, minutos):
        if not self._ativa():
            return {"ok": False, "motivo_recusa": "sem_pausa_ativa"}
        if isinstance(minutos, bool) or not isinstance(minutos, int) \
                or not (_MIN_MIN <= minutos <= _MAX_MIN):
            return {"ok": False, "motivo_recusa": "duracao_fora_da_faixa"}
        self._ate += minutos * 60
        self._salvar()
        return {"ok": True, "ate": self._ate}

    def pode_pedir(self, tipo="pedido"):
        # Parar nunca e bloqueado pela pausa.
        if tipo == "parar":
            return {"pode": True, "motivo": "parar_sempre_liberado"}
        if self._ativa():
            restantes = int(self._ate - float(self._agora()))
            return {"pode": False, "motivo": "em_pausa",
                    "restantes_segundos": max(0, restantes),
                    "motivo_pausa": self._motivo}
        return {"pode": True, "motivo": "sem_pausa"}

    def visao(self):
        ativa = self._ativa()
        restantes = int(self._ate - float(self._agora())) if ativa else 0
        return {"em_pausa": ativa, "restantes_segundos": max(0, restantes),
                "motivo": self._motivo if ativa else "",
                "total_pausas": self._total_pausas}

    def texto_simples(self):
        v = self.visao()
        if not v["em_pausa"]:
            return "Assistente sem pausa: pedidos novos liberados."
        mins = (v["restantes_segundos"] + 59) // 60
        base = f"Assistente em pausa por mais {mins} min."
        return base + (f" Motivo: {v['motivo']}." if v["motivo"] else "")
