# Virtux Desk - recriacao do assistente: trava anti-repeticao (original)
# Agentes de IA travam em repeticao: o mesmo pedido ou a mesma acao volta
# varias vezes, ou dois pedidos se alternam sem progresso (guarda de
# repeticao por impressao do pedido normalizado e deteccao de ciclo,
# learnaiengineering.dev, "AI agent loops: stopping conditions and
# guardrails"; bnxt.ai, "How to Stop AI Agent Loops", 2026). A correcao
# nao e um modelo mais esperto: e o codigo, fora do modelo, contando as
# repeticoes e parando. Pro assistente do prestador isso vira politica
# local no diretorio de dados do usuario, fora do repo: cada pedido da
# sessao ganha uma impressao do texto normalizado (sem caixa, sem acento,
# sem pontuacao), ao passar do teto de repeticoes iguais o pedido trava
# naquela sessao, e um ciclo de dois pedidos alternados seis vezes tambem
# trava. So o prestador libera, uma sessao por vez. O modulo nunca le a
# chave de API nem chama o provedor: ele so conta, decide e registra.
from __future__ import annotations

import hashlib
import json
import re
import time
import unicodedata
from pathlib import Path

_ARQUIVO = "assistente-repeticao.json"
_TETO_PADRAO = 3
_TETO_MIN = 2
_TETO_MAX = 10
_JANELA_PADRAO = 60
_JANELA_MIN = 6
_JANELA_MAX = 500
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


def normalizar(texto) -> str | None:
    """Texto comparavel: sem caixa, sem acento, sem pontuacao, espacos um so."""
    if not isinstance(texto, str) or _parece_segredo(texto):
        return None
    base = unicodedata.normalize("NFKD", texto)
    base = "".join(c for c in base if not unicodedata.combining(c))
    base = base.lower()
    base = re.sub(r"[^a-z0-9 ]+", " ", base)
    base = re.sub(r"\s+", " ", base).strip()
    return base or None


def impressao(texto) -> str | None:
    """Impressao curta do pedido normalizado. None se invalido/segredo."""
    norm = normalizar(texto)
    if norm is None:
        return None
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16]


class RepeticaoAssistente:
    """Trava local anti-repeticao: conta e para, nao chama ninguem."""

    def __init__(self, diretorio_dados, agora=None):
        self._dir = Path(diretorio_dados)
        self._caminho = self._dir / _ARQUIVO
        self._agora = agora or time.time
        self._teto = _TETO_PADRAO
        self._janela = _JANELA_PADRAO
        # sessao -> {"historico": [imp,...], "travadas": [imp,...]}
        self._sessoes: dict[str, dict] = {}
        self._avaliados = 0
        self._bloqueados = 0
        self._liberacoes = 0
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
        t = bruto.get("teto_repeticoes")
        if _inteiro(t) and _TETO_MIN <= t <= _TETO_MAX:
            self._teto = t
        j = bruto.get("janela")
        if _inteiro(j) and _JANELA_MIN <= j <= _JANELA_MAX:
            self._janela = j
        for campo, attr in (
            ("avaliados", "_avaliados"),
            ("bloqueados", "_bloqueados"),
            ("liberacoes", "_liberacoes"),
        ):
            v = bruto.get(campo)
            if _inteiro(v) and v >= 0:
                setattr(self, attr, v)
        sessoes = bruto.get("sessoes")
        if isinstance(sessoes, dict):
            for nome, dados in sessoes.items():
                if not isinstance(nome, str) or not isinstance(dados, dict):
                    continue
                hist = dados.get("historico")
                trav = dados.get("travadas")
                if isinstance(hist, list) and isinstance(trav, list):
                    self._sessoes[nome] = {
                        "historico": [h for h in hist if isinstance(h, str)][-self._janela:],
                        "travadas": [h for h in trav if isinstance(h, str)],
                    }

    def _salvar(self) -> None:
        self._dir.mkdir(parents=True, exist_ok=True)
        self._caminho.write_text(
            json.dumps(
                {
                    "teto_repeticoes": self._teto,
                    "janela": self._janela,
                    "avaliados": self._avaliados,
                    "bloqueados": self._bloqueados,
                    "liberacoes": self._liberacoes,
                    "sessoes": self._sessoes,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

    # ---------- internos ----------
    def _sessao_valida(self, sessao) -> bool:
        return (
            isinstance(sessao, str)
            and 0 < len(sessao.strip()) <= 64
            and not _parece_segredo(sessao)
        )

    def _dados(self, sessao: str) -> dict:
        return self._sessoes.setdefault(sessao, {"historico": [], "travadas": []})

    def _contagem(self, dados: dict, imp: str) -> int:
        return dados["historico"].count(imp)

    def _ciclo(self, dados: dict, imp: str) -> bool:
        """True se imp fechar um ciclo A,B,A,B,A,B (dois pedidos, 3 voltas)."""
        seq = dados["historico"][-5:] + [imp]
        if len(seq) < 6:
            return False
        a, b = seq[0], seq[1]
        if a == b:
            return False
        return all(seq[i] == (a if i % 2 == 0 else b) for i in range(6))

    # ---------- estado ----------
    def estado(self, sessao=None) -> dict:
        base = {
            "teto_repeticoes": self._teto,
            "janela": self._janela,
            "avaliados": self._avaliados,
            "bloqueados": self._bloqueados,
            "liberacoes": self._liberacoes,
            "sessoes_abertas": len(self._sessoes),
        }
        if sessao is not None and self._sessao_valida(sessao):
            dados = self._sessoes.get(sessao)
            if dados:
                base["sessao"] = {
                    "passos": len(dados["historico"]),
                    "travadas": len(dados["travadas"]),
                    "distintos": len(set(dados["historico"])),
                }
            else:
                base["sessao"] = {"passos": 0, "travadas": 0, "distintos": 0}
        return base

    # ---------- consulta (so consulta, nao conta) ----------
    def avaliar(self, sessao, texto) -> dict:
        if not self._sessao_valida(sessao):
            return {"ok": False, "motivo": "sessao_invalida"}
        imp = impressao(texto)
        if imp is None:
            return {"ok": False, "motivo": "texto_invalido_ou_com_cara_de_segredo"}
        dados = self._sessoes.get(sessao)
        if not dados:
            return {"ok": True, "impressao": imp, "repeticoes": 0, **self.estado(sessao)}
        if imp in dados["travadas"]:
            return {
                "ok": False,
                "motivo": "repeticao_travada",
                "impressao": imp,
                "repeticoes": self._contagem(dados, imp),
                **self.estado(sessao),
            }
        if self._ciclo(dados, imp):
            return {
                "ok": False,
                "motivo": "ciclo_entre_dois_pedidos",
                "impressao": imp,
                "repeticoes": self._contagem(dados, imp),
                **self.estado(sessao),
            }
        return {
            "ok": True,
            "impressao": imp,
            "repeticoes": self._contagem(dados, imp),
            **self.estado(sessao),
        }

    def pode_pedir(self, sessao, texto) -> bool:
        return bool(self.avaliar(sessao, texto).get("ok"))

    # ---------- registro (conta; trava ao passar do teto) ----------
    def registrar(self, sessao, texto) -> dict:
        aval = self.avaliar(sessao, texto)
        self._avaliados += 1
        if not aval.get("ok"):
            if aval.get("motivo") in ("repeticao_travada", "ciclo_entre_dois_pedidos"):
                self._bloqueados += 1
                self._salvar()
            return aval
        dados = self._dados(sessao)
        dados["historico"].append(aval["impressao"])
        dados["historico"] = dados["historico"][-self._janela:]
        conta = self._contagem(dados, aval["impressao"])
        travou = False
        if conta >= self._teto and aval["impressao"] not in dados["travadas"]:
            dados["travadas"].append(aval["impressao"])
            travou = True
        self._salvar()
        return {
            "ok": True,
            "impressao": aval["impressao"],
            "repeticoes": conta,
            "travou_neste_passo": travou,
            **self.estado(sessao),
        }

    # ---------- liberacao pelo prestador ----------
    def liberar(self, sessao, texto) -> dict:
        if not self._sessao_valida(sessao):
            return {"ok": False, "motivo": "sessao_invalida"}
        imp = impressao(texto)
        if imp is None:
            return {"ok": False, "motivo": "texto_invalido_ou_com_cara_de_segredo"}
        dados = self._sessoes.get(sessao)
        if not dados or imp not in dados["travadas"]:
            return {"ok": False, "motivo": "pedido_nao_estava_travado", **self.estado(sessao)}
        dados["travadas"].remove(imp)
        dados["historico"] = [h for h in dados["historico"] if h != imp]
        self._liberacoes += 1
        self._salvar()
        return {"ok": True, "impressao": imp, **self.estado(sessao)}

    def encerrar_sessao(self, sessao) -> dict:
        if not self._sessao_valida(sessao):
            return {"ok": False, "motivo": "sessao_invalida"}
        existia = self._sessoes.pop(sessao, None) is not None
        if existia:
            self._salvar()
        return {"ok": True, "existia": existia, **self.estado()}

    # ---------- definicao da politica ----------
    def definir(self, teto_repeticoes=None, janela=None) -> dict:
        novo_teto = self._teto if teto_repeticoes is None else teto_repeticoes
        nova_janela = self._janela if janela is None else janela
        if not _inteiro(novo_teto) or not (_TETO_MIN <= novo_teto <= _TETO_MAX):
            return {"ok": False, "motivo": "teto_fora_da_faixa", "min": _TETO_MIN, "max": _TETO_MAX}
        if not _inteiro(nova_janela) or not (_JANELA_MIN <= nova_janela <= _JANELA_MAX):
            return {"ok": False, "motivo": "janela_fora_da_faixa", "min": _JANELA_MIN, "max": _JANELA_MAX}
        if nova_janela < novo_teto * 2:
            return {"ok": False, "motivo": "janela_menor_que_duas_voltas_do_teto"}
        mudou = (novo_teto, nova_janela) != (self._teto, self._janela)
        self._teto, self._janela = novo_teto, nova_janela
        if mudou:
            for dados in self._sessoes.values():
                dados["historico"] = dados["historico"][-self._janela:]
            self._salvar()
        return {"ok": True, "mudou": mudou, **self.estado()}

    # ---------- texto simples pro painel ----------
    def texto_simples(self, sessao=None) -> str:
        e = self.estado(sessao)
        linhas = [
            "Trava anti-repeticao do assistente",
            f"Pedido igual trava depois de {e['teto_repeticoes']} vezes na mesma sessao.",
            f"Bloqueados ate agora: {e['bloqueados']}. Liberacoes do prestador: {e['liberacoes']}.",
        ]
        if "sessao" in e:
            s = e["sessao"]
            linhas.append(
                f"Nesta sessao: {s['passos']} passos, {s['distintos']} pedidos diferentes, "
                f"{s['travadas']} travados."
            )
        return "\n".join(linhas)
