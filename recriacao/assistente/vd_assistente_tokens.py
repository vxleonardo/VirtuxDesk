# Virtux Desk - recriacao do assistente: teto de tokens por pedido (original)
# Orcamentos de tokens de IA sao aplicados no caminho do pedido, com teto
# por chamada e por periodo (Workato, set-token-budgets-by-team-model;
# Google Agent Gateway, politicas de orcamento de tokens com alerta antes
# do teto, dez/2026). Pro assistente do prestador a mesma ideia vira
# politica local: teto estimado de tokens por pedido e por sessao guardado
# no diretorio de dados do usuario, fora do repo. A estimativa e simples e
# declarada (cerca de 4 caracteres por token, arredondada pra cima) - nao
# e o contador do provedor, e uma trava local pra pedido gigante nao sair
# sem o prestador saber. Alerta ao passar da fracao configurada do teto da
# sessao. O modulo nunca le a chave de API nem chama o provedor: ele so
# estima, decide e conta.
from __future__ import annotations

import json
import math
import re
import time
from pathlib import Path

_ARQUIVO = "assistente-tokens.json"
_CHARS_POR_TOKEN = 4
_TETO_PEDIDO_PADRAO = 8000
_TETO_PEDIDO_MIN = 500
_TETO_PEDIDO_MAX = 128000
_TETO_SESSAO_PADRAO = 50000
_TETO_SESSAO_MIN = 1000
_TETO_SESSAO_MAX = 1000000
_ALERTA_PADRAO = 80
_ALERTA_MIN = 50
_ALERTA_MAX = 95
_SEGREDO_RE = re.compile(
    r"(sk-[A-Za-z0-9_\-]{8,}|api[_ ]?key|senha\s*[:=]|password\s*[:=]|"
    r"token\s*[:=]|bearer\s+[A-Za-z0-9._\-]{8,})",
    re.IGNORECASE,
)
_CAMPOS_SEGREDO = ("api_key", "chave", "senha", "token", "segredo")


def _parece_segredo(texto) -> bool:
    return isinstance(texto, str) and bool(_SEGREDO_RE.search(texto))


def _inteiro(valor) -> bool:
    return isinstance(valor, int) and not isinstance(valor, bool)


def estimar_tokens(texto) -> int | None:
    """Estimativa local declarada: ceil(caracteres / 4). None se invalido."""
    if not isinstance(texto, str) or _parece_segredo(texto):
        return None
    if not texto:
        return 0
    return math.ceil(len(texto) / _CHARS_POR_TOKEN)


class TokensAssistente:
    """Teto local de tokens: estima e decide, nao chama ninguem."""

    def __init__(self, diretorio_dados, agora=None):
        self._dir = Path(diretorio_dados)
        self._caminho = self._dir / _ARQUIVO
        self._agora = agora or time.time
        self._teto_pedido = _TETO_PEDIDO_PADRAO
        self._teto_sessao = _TETO_SESSAO_PADRAO
        self._alerta_pct = _ALERTA_PADRAO
        self._usado_sessao = 0
        self._pedidos = 0
        self._recusados = 0
        self._sessoes = 0
        self._carregar()

    # ---------- persistencia ----------
    def _carregar(self) -> None:
        try:
            bruto = json.loads(self._caminho.read_text(encoding="utf-8"))
        except Exception:
            return
        if not isinstance(bruto, dict):
            return
        if any(k in bruto for k in _CAMPOS_SEGREDO):
            return
        tp = bruto.get("teto_por_pedido")
        if _inteiro(tp) and (tp == 0 or _TETO_PEDIDO_MIN <= tp <= _TETO_PEDIDO_MAX):
            self._teto_pedido = tp
        ts = bruto.get("teto_por_sessao")
        if _inteiro(ts) and (ts == 0 or _TETO_SESSAO_MIN <= ts <= _TETO_SESSAO_MAX):
            self._teto_sessao = ts
        a = bruto.get("alerta_pct")
        if _inteiro(a) and _ALERTA_MIN <= a <= _ALERTA_MAX:
            self._alerta_pct = a
        for campo, attr in (
            ("usado_sessao", "_usado_sessao"),
            ("pedidos", "_pedidos"),
            ("recusados", "_recusados"),
            ("sessoes", "_sessoes"),
        ):
            v = bruto.get(campo)
            if _inteiro(v) and v >= 0:
                setattr(self, attr, v)

    def _salvar(self) -> None:
        self._dir.mkdir(parents=True, exist_ok=True)
        self._caminho.write_text(
            json.dumps(
                {
                    "teto_por_pedido": self._teto_pedido,
                    "teto_por_sessao": self._teto_sessao,
                    "alerta_pct": self._alerta_pct,
                    "usado_sessao": self._usado_sessao,
                    "pedidos": self._pedidos,
                    "recusados": self._recusados,
                    "sessoes": self._sessoes,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

    # ---------- estado ----------
    def estado(self) -> dict:
        return {
            "teto_por_pedido": self._teto_pedido,
            "teto_por_sessao": self._teto_sessao,
            "alerta_pct": self._alerta_pct,
            "usado_sessao": self._usado_sessao,
            "restante_sessao": (
                None
                if self._teto_sessao == 0
                else max(0, self._teto_sessao - self._usado_sessao)
            ),
            "pedidos": self._pedidos,
            "recusados": self._recusados,
            "sessoes": self._sessoes,
            "chars_por_token": _CHARS_POR_TOKEN,
        }

    # ---------- consulta (so consulta, nao conta) ----------
    def avaliar(self, texto, contexto="") -> dict:
        est_texto = estimar_tokens(texto)
        est_ctx = estimar_tokens(contexto)
        if est_texto is None or est_ctx is None:
            return {"ok": False, "motivo": "texto_invalido_ou_com_cara_de_segredo"}
        total = est_texto + est_ctx
        if self._teto_pedido and total > self._teto_pedido:
            return {
                "ok": False,
                "motivo": "acima_do_teto_por_pedido",
                "estimativa": total,
                **self.estado(),
            }
        if self._teto_sessao and self._usado_sessao + total > self._teto_sessao:
            return {
                "ok": False,
                "motivo": "acima_do_teto_da_sessao",
                "estimativa": total,
                **self.estado(),
            }
        nivel = "ok"
        if self._teto_sessao:
            usado_depois = self._usado_sessao + total
            if usado_depois * 100 >= self._teto_sessao * self._alerta_pct:
                nivel = "alerta"
        return {"ok": True, "estimativa": total, "nivel": nivel, **self.estado()}

    def pode_enviar(self, texto, contexto="") -> bool:
        return bool(self.avaliar(texto, contexto).get("ok"))

    # ---------- registro (conta so se couber) ----------
    def registrar(self, texto, contexto="") -> dict:
        aval = self.avaliar(texto, contexto)
        if not aval.get("ok"):
            self._recusados += 1
            self._salvar()
            return aval
        self._usado_sessao += aval["estimativa"]
        self._pedidos += 1
        self._salvar()
        return {"ok": True, "estimativa": aval["estimativa"], "nivel": aval["nivel"], **self.estado()}

    def encerrar_sessao(self) -> dict:
        self._sessoes += 1
        self._usado_sessao = 0
        self._salvar()
        return {"ok": True, **self.estado()}

    # ---------- definicao dos tetos ----------
    def definir(self, teto_por_pedido=None, teto_por_sessao=None, alerta_pct=None) -> dict:
        novo_pedido = self._teto_pedido if teto_por_pedido is None else teto_por_pedido
        novo_sessao = self._teto_sessao if teto_por_sessao is None else teto_por_sessao
        novo_alerta = self._alerta_pct if alerta_pct is None else alerta_pct
        if not _inteiro(novo_pedido) or not (
            novo_pedido == 0 or _TETO_PEDIDO_MIN <= novo_pedido <= _TETO_PEDIDO_MAX
        ):
            return {"ok": False, "motivo": "teto_por_pedido_fora_da_faixa", "min": _TETO_PEDIDO_MIN, "max": _TETO_PEDIDO_MAX}
        if not _inteiro(novo_sessao) or not (
            novo_sessao == 0 or _TETO_SESSAO_MIN <= novo_sessao <= _TETO_SESSAO_MAX
        ):
            return {"ok": False, "motivo": "teto_por_sessao_fora_da_faixa", "min": _TETO_SESSAO_MIN, "max": _TETO_SESSAO_MAX}
        if novo_pedido and novo_sessao and novo_sessao < novo_pedido:
            return {"ok": False, "motivo": "teto_da_sessao_menor_que_o_do_pedido"}
        if not _inteiro(novo_alerta) or not (_ALERTA_MIN <= novo_alerta <= _ALERTA_MAX):
            return {"ok": False, "motivo": "alerta_fora_da_faixa", "min": _ALERTA_MIN, "max": _ALERTA_MAX}
        mudou = (novo_pedido, novo_sessao, novo_alerta) != (
            self._teto_pedido,
            self._teto_sessao,
            self._alerta_pct,
        )
        self._teto_pedido, self._teto_sessao, self._alerta_pct = novo_pedido, novo_sessao, novo_alerta
        if mudou:
            self._salvar()
        return {"ok": True, "mudou": mudou, **self.estado()}
