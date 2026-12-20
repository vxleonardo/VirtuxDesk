# Virtux Desk - recriacao do assistente: politica de captura (original)
# O assistente so enxerga a janela da sessao, mas o prestador decide
# quanta tela sai por pedido: escala da imagem, intervalo minimo entre
# capturas, teto de capturas por pedido e se areas marcadas como
# sensiveis entram borradas. Captura fora da janela da sessao nunca
# e permitida por esta politica. A politica fica no diretorio de
# dados do usuario, fora do repositorio, e o modulo nunca le a
# chave de API nem faz captura de verdade: so decide e registra.
from __future__ import annotations

import json
import re
from pathlib import Path

_ARQUIVO = "assistente-captura.json"
_ESCALAS = (25, 50, 75, 100)
_INTERVALO_MIN_S = 1
_INTERVALO_MAX_S = 60
_INTERVALO_PADRAO_S = 3
_TETO_MIN = 1
_TETO_MAX = 20
_TETO_PADRAO = 5
_SEGREDO_RE = re.compile(
    r"(sk-[A-Za-z0-9_\-]{8,}|api[_ ]?key|senha\s*[:=]|password\s*[:=]|"
    r"token\s*[:=]|bearer\s+[A-Za-z0-9._\-]{8,}|[A-Fa-f0-9]{32,})",
    re.IGNORECASE,
)


def _parece_segredo(texto) -> bool:
    return isinstance(texto, str) and bool(_SEGREDO_RE.search(texto))


class CapturaAssistente:
    """Politica local de captura de tela pro assistente."""

    def __init__(self, diretorio_dados):
        self._dir = Path(diretorio_dados)
        self._caminho = self._dir / _ARQUIVO
        self._escala = 50
        self._intervalo_s = _INTERVALO_PADRAO_S
        self._teto_por_pedido = _TETO_PADRAO
        self._borrar_sensiveis = True
        self._feitas = {}  # sessao -> int
        self._carregar()

    # ---------- persistencia (so a politica) ----------
    def _carregar(self):
        try:
            bruto = json.loads(self._caminho.read_text(encoding="utf-8"))
        except Exception:
            return
        if not isinstance(bruto, dict):
            return
        if any(k in bruto for k in ("api_key", "chave", "senha", "token")):
            return
        if bruto.get("escala") in _ESCALAS:
            self._escala = int(bruto["escala"])
        iv = bruto.get("intervalo_s")
        if isinstance(iv, int) and _INTERVALO_MIN_S <= iv <= _INTERVALO_MAX_S:
            self._intervalo_s = iv
        teto = bruto.get("teto_por_pedido")
        if isinstance(teto, int) and _TETO_MIN <= teto <= _TETO_MAX:
            self._teto_por_pedido = teto
        if isinstance(bruto.get("borrar_sensiveis"), bool):
            self._borrar_sensiveis = bruto["borrar_sensiveis"]

    def _salvar(self):
        self._dir.mkdir(parents=True, exist_ok=True)
        dados = {
            "escala": self._escala,
            "intervalo_s": self._intervalo_s,
            "teto_por_pedido": self._teto_por_pedido,
            "borrar_sensiveis": self._borrar_sensiveis,
        }
        texto = json.dumps(dados, ensure_ascii=False, indent=2)
        if _parece_segredo(texto):
            raise ValueError("politica com cara de segredo nao grava")
        tmp = self._caminho.with_suffix(".tmp")
        tmp.write_text(texto, encoding="utf-8")
        tmp.replace(self._caminho)

    # ---------- edicao validada ----------
    def definir(self, escala=None, intervalo_s=None, teto_por_pedido=None,
                borrar_sensiveis=None):
        if escala is not None:
            if escala not in _ESCALAS:
                raise ValueError("escala deve ser 25, 50, 75 ou 100")
            self._escala = int(escala)
        if intervalo_s is not None:
            if not isinstance(intervalo_s, int) or not (
                    _INTERVALO_MIN_S <= intervalo_s <= _INTERVALO_MAX_S):
                raise ValueError("intervalo deve ficar entre 1 e 60 segundos")
            self._intervalo_s = intervalo_s
        if teto_por_pedido is not None:
            if not isinstance(teto_por_pedido, int) or not (
                    _TETO_MIN <= teto_por_pedido <= _TETO_MAX):
                raise ValueError("teto por pedido deve ficar entre 1 e 20")
            self._teto_por_pedido = teto_por_pedido
        if borrar_sensiveis is not None:
            if not isinstance(borrar_sensiveis, bool):
                raise ValueError("borrar_sensiveis deve ser verdadeiro ou falso")
            self._borrar_sensiveis = borrar_sensiveis
        self._salvar()
        return self.visao()

    # ---------- decisao ----------
    def pode_capturar(self, sessao, dentro_da_janela=True, rotulo=""):
        """So consulta: devolve (pode, motivo simples)."""
        if _parece_segredo(rotulo):
            return False, "rotulo com cara de segredo"
        if not dentro_da_janela:
            return False, "fora da janela da sessao"
        if self._feitas.get(sessao, 0) >= self._teto_por_pedido:
            return False, "teto de capturas deste pedido atingido"
        return True, "ok"

    def registrar_captura(self, sessao, dentro_da_janela=True, rotulo=""):
        pode, motivo = self.pode_capturar(sessao, dentro_da_janela, rotulo)
        if not pode:
            return {"ok": False, "motivo": motivo}
        self._feitas[sessao] = self._feitas.get(sessao, 0) + 1
        return {"ok": True, "motivo": "ok",
                "escala": self._escala,
                "borrar_sensiveis": self._borrar_sensiveis,
                "feitas": self._feitas[sessao],
                "restantes": self._teto_por_pedido - self._feitas[sessao]}

    def novo_pedido(self, sessao):
        self._feitas.pop(sessao, None)

    def encerrar_sessao(self, sessao):
        self._feitas.pop(sessao, None)

    # ---------- visao pro painel ----------
    def visao(self):
        return {
            "escala": self._escala,
            "intervalo_s": self._intervalo_s,
            "teto_por_pedido": self._teto_por_pedido,
            "borrar_sensiveis": self._borrar_sensiveis,
            "so_janela_da_sessao": True,
        }

    def resumo(self):
        return {
            "politica": self.visao(),
            "sessoes_com_captura": len(self._feitas),
            "total_feitas": sum(self._feitas.values()),
        }

    def texto_simples(self):
        v = self.visao()
        borrar = "ligado" if v["borrar_sensiveis"] else "desligado"
        return (f"Captura do assistente: escala {v['escala']}%, "
                f"intervalo minimo {v['intervalo_s']} s, "
                f"maximo {v['teto_por_pedido']} por pedido, "
                f"borrar areas sensiveis {borrar}, "
                f"somente a janela da sessao.")
