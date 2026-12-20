# Virtux Desk - recriacao do assistente: disjuntor do provedor (original)
# Quando o provedor de IA esta fora do ar, repetir pedido em cima de
# pedido so gasta tempo, token e paciencia: o padrao de disjuntor
# (circuit breaker, aicassindra.com, "ADK circuit breaker architecture";
# aierrorhub.com, "Circuit Breakers for AI APIs", 2026) para de chamar
# depois de um numero de falhas seguidas, espera um tempo de resfriamento
# e so libera UMA sondagem pra conferir se voltou; sondagem boa fecha o
# disjuntor, sondagem ruim abre de novo e recomeca a espera. Diferente
# das novas tentativas (que decidem se UM pedido repete), o disjuntor
# decide se o provedor inteiro pode receber pedido agora. Pro
# assistente do prestador isso vira politica local no diretorio de
# dados do usuario, fora do repo, com rearmar manual so do prestador.
# O modulo nunca le a chave de API nem chama o provedor: ele so conta
# falhas e sucessos, decide e registra.
from __future__ import annotations

import json
import re
import time
from pathlib import Path

_ARQUIVO = "assistente-disjuntor.json"
_LIMIAR_PADRAO = 3
_LIMIAR_MIN = 2
_LIMIAR_MAX = 10
_ESPERA_PADRAO = 300
_ESPERA_MIN = 30
_ESPERA_MAX = 1800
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


class DisjuntorAssistente:
    """Disjuntor local do provedor: fechado, aberto e meio-aberto."""

    def __init__(self, diretorio_dados, agora=None):
        self._dir = Path(diretorio_dados)
        self._caminho = self._dir / _ARQUIVO
        self._agora = agora or time.time
        self._limiar = _LIMIAR_PADRAO
        self._espera = _ESPERA_PADRAO
        self._falhas_seguidas = 0
        self._aberto_em = None
        self._sondagem_em_curso = False
        self._aberturas = 0
        self._falhas = 0
        self._sucessos = 0
        self._sondagens = 0
        self._rearmes = 0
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
        v = bruto.get("limiar_falhas")
        if _inteiro(v) and _LIMIAR_MIN <= v <= _LIMIAR_MAX:
            self._limiar = v
        v = bruto.get("espera_segundos")
        if _inteiro(v) and _ESPERA_MIN <= v <= _ESPERA_MAX:
            self._espera = v
        v = bruto.get("falhas_seguidas")
        if _inteiro(v) and v >= 0:
            self._falhas_seguidas = v
        v = bruto.get("aberto_em")
        if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0:
            self._aberto_em = float(v)
        if bruto.get("sondagem_em_curso") is True:
            self._sondagem_em_curso = True
        for campo, attr in (
            ("aberturas", "_aberturas"),
            ("falhas", "_falhas"),
            ("sucessos", "_sucessos"),
            ("sondagens", "_sondagens"),
            ("rearmes", "_rearmes"),
        ):
            v = bruto.get(campo)
            if _inteiro(v) and v >= 0:
                setattr(self, attr, v)

    def _salvar(self) -> None:
        self._dir.mkdir(parents=True, exist_ok=True)
        self._caminho.write_text(
            json.dumps(
                {
                    "limiar_falhas": self._limiar,
                    "espera_segundos": self._espera,
                    "falhas_seguidas": self._falhas_seguidas,
                    "aberto_em": self._aberto_em,
                    "sondagem_em_curso": self._sondagem_em_curso,
                    "aberturas": self._aberturas,
                    "falhas": self._falhas,
                    "sucessos": self._sucessos,
                    "sondagens": self._sondagens,
                    "rearmes": self._rearmes,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

    # ---------- internos ----------
    def _situacao(self) -> str:
        if self._aberto_em is None:
            return "fechado"
        if self._agora() - self._aberto_em >= self._espera:
            return "meio_aberto"
        return "aberto"

    def _restantes(self) -> int:
        if self._aberto_em is None:
            return 0
        falta = self._espera - (self._agora() - self._aberto_em)
        return max(0, int(falta + 0.999))

    # ---------- estado ----------
    def estado(self) -> dict:
        return {
            "situacao": self._situacao(),
            "limiar_falhas": self._limiar,
            "espera_segundos": self._espera,
            "falhas_seguidas": self._falhas_seguidas,
            "segundos_restantes": self._restantes(),
            "sondagem_em_curso": self._sondagem_em_curso,
            "aberturas": self._aberturas,
            "falhas": self._falhas,
            "sucessos": self._sucessos,
            "sondagens": self._sondagens,
            "rearmes": self._rearmes,
        }

    # ---------- consulta (so consulta, nao conta) ----------
    def avaliar(self, detalhe=None) -> dict:
        if detalhe is not None and _parece_segredo(detalhe):
            return {"ok": False, "motivo": "detalhe_com_cara_de_segredo", **self.estado()}
        sit = self._situacao()
        if sit == "fechado":
            return {"ok": True, "motivo": "disjuntor_fechado", **self.estado()}
        if sit == "aberto":
            return {"ok": False, "motivo": "disjuntor_aberto", **self.estado()}
        if self._sondagem_em_curso:
            return {"ok": False, "motivo": "sondagem_ja_em_curso", **self.estado()}
        return {"ok": True, "motivo": "sondagem_liberada", "sondagem": True, **self.estado()}

    def pode_pedir(self, detalhe=None) -> bool:
        return bool(self.avaliar(detalhe).get("ok"))

    # ---------- sondagem (meio-aberto: uma so por vez) ----------
    def iniciar_sondagem(self) -> dict:
        aval = self.avaliar()
        if not aval.get("ok") or not aval.get("sondagem"):
            return {"ok": False, "motivo": aval.get("motivo", "sondagem_nao_liberada"), **self.estado()}
        self._sondagem_em_curso = True
        self._sondagens += 1
        self._salvar()
        return {"ok": True, "sondagem": True, **self.estado()}

    # ---------- registro (conta; abre/fecha de verdade) ----------
    def registrar_sucesso(self, detalhe=None) -> dict:
        if detalhe is not None and _parece_segredo(detalhe):
            return {"ok": False, "motivo": "detalhe_com_cara_de_segredo", **self.estado()}
        sit = self._situacao()
        if sit == "aberto":
            return {"ok": False, "motivo": "disjuntor_aberto_sem_sondagem", **self.estado()}
        if sit == "meio_aberto" and not self._sondagem_em_curso:
            return {"ok": False, "motivo": "sucesso_sem_sondagem_no_meio_aberto", **self.estado()}
        self._sucessos += 1
        self._falhas_seguidas = 0
        self._aberto_em = None
        self._sondagem_em_curso = False
        self._salvar()
        return {"ok": True, "fechou": sit == "meio_aberto", **self.estado()}

    def registrar_falha(self, detalhe=None) -> dict:
        if detalhe is not None and _parece_segredo(detalhe):
            return {"ok": False, "motivo": "detalhe_com_cara_de_segredo", **self.estado()}
        sit = self._situacao()
        if sit == "aberto":
            return {"ok": False, "motivo": "disjuntor_aberto", **self.estado()}
        self._falhas += 1
        self._falhas_seguidas += 1
        abriu = False
        if sit == "meio_aberto":
            self._aberto_em = self._agora()
            self._sondagem_em_curso = False
            self._aberturas += 1
            abriu = True
        elif self._falhas_seguidas >= self._limiar:
            self._aberto_em = self._agora()
            self._aberturas += 1
            abriu = True
        self._salvar()
        return {"ok": True, "abriu": abriu, **self.estado()}

    # ---------- rearmar manual, so do prestador ----------
    def rearmar(self) -> dict:
        estava = self._situacao()
        self._aberto_em = None
        self._falhas_seguidas = 0
        self._sondagem_em_curso = False
        self._rearmes += 1
        self._salvar()
        return {"ok": True, "estava": estava, **self.estado()}

    # ---------- definicao da politica ----------
    def definir(self, limiar_falhas=None, espera_segundos=None) -> dict:
        novo_limiar = self._limiar if limiar_falhas is None else limiar_falhas
        nova_espera = self._espera if espera_segundos is None else espera_segundos
        if not _inteiro(novo_limiar) or not (_LIMIAR_MIN <= novo_limiar <= _LIMIAR_MAX):
            return {"ok": False, "motivo": "limiar_fora_da_faixa", "min": _LIMIAR_MIN, "max": _LIMIAR_MAX}
        if not _inteiro(nova_espera) or not (_ESPERA_MIN <= nova_espera <= _ESPERA_MAX):
            return {"ok": False, "motivo": "espera_fora_da_faixa", "min": _ESPERA_MIN, "max": _ESPERA_MAX}
        mudou = (novo_limiar, nova_espera) != (self._limiar, self._espera)
        self._limiar, self._espera = novo_limiar, nova_espera
        if mudou:
            self._salvar()
        return {"ok": True, "mudou": mudou, **self.estado()}

    # ---------- texto simples pro painel ----------
    def texto_simples(self) -> str:
        e = self.estado()
        nomes = {"fechado": "fechado (pedidos passam)", "aberto": "aberto (pedidos param)", "meio_aberto": "meio-aberto (uma sondagem pode passar)"}
        linhas = [
            "Disjuntor do provedor do assistente",
            f"Agora: {nomes[e['situacao']]}.",
            f"Abre depois de {e['limiar_falhas']} falhas seguidas e espera {e['espera_segundos']} s.",
        ]
        if e["situacao"] == "aberto":
            linhas.append(f"Faltam {e['segundos_restantes']} s pra liberar a sondagem.")
        linhas.append(f"Aberturas ate agora: {e['aberturas']}. Rearmes do prestador: {e['rearmes']}.")
        return "\n".join(linhas)
