# Virtux Desk - recriacao do assistente: portao de confianca (original)
# Guias atuais de suporte com IA (playbook de atendimento 2026 e
# TeamViewer Tia Troubleshooting, teamviewer.com) separam o que a IA faz
# sozinha do que precisa de gente pela confianca da resposta: acima de
# ~90% segue, entre 70% e 89% vira rascunho que o prestador confirma
# antes de valer, e abaixo de 70% escala pra humano com a melhor
# tentativa anexada como nota, nunca como resposta pronta. Aqui isso
# vira politica local do prestador: os dois limiares ficam guardados no
# diretorio de dados do usuario, fora do repo, a categoria de risco
# aperta o limiar de agir (acao soma 5, irreversivel soma 10) e a
# decisao e so consulta; registrar a avaliacao e um passo separado e
# contado. O modulo nunca le a chave de API nem chama o provedor.
from __future__ import annotations

import json
import re
import time
from pathlib import Path

_ARQUIVO = "assistente-confianca.json"
_LIMIAR_AGIR_PADRAO = 90
_LIMIAR_RASCUNHO_PADRAO = 70
_APERTO = {"leitura": 0, "acao": 5, "irreversivel": 10}
_CATEGORIAS = tuple(_APERTO)
_SEGREDO_RE = re.compile(
    r"(sk-[A-Za-z0-9_\-]{8,}|api[_ ]?key|senha\s*[:=]|password\s*[:=]|"
    r"token\s*[:=]|bearer\s+[A-Za-z0-9._\-]{8,})",
    re.IGNORECASE,
)
_CAMPOS_SEGREDO = ("api_key", "chave", "senha", "token", "segredo")


def _parece_segredo(texto) -> bool:
    return isinstance(texto, str) and bool(_SEGREDO_RE.search(texto))


def _inteiro(valor, minimo, maximo):
    if isinstance(valor, bool) or not isinstance(valor, int):
        return None
    return valor if minimo <= valor <= maximo else None


def _confianca_valida(valor):
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        return None
    v = float(valor)
    return v if 0.0 <= v <= 100.0 else None


class ConfiancaAssistente:
    """Portao de confianca local: decide seguir/confirmar/escalar."""

    def __init__(self, diretorio_dados, agora=None):
        self._dir = Path(diretorio_dados)
        self._caminho = self._dir / _ARQUIVO
        self._agora = agora or time.time
        self._limiar_agir = _LIMIAR_AGIR_PADRAO
        self._limiar_rascunho = _LIMIAR_RASCUNHO_PADRAO
        self._avaliacoes = 0
        self._por_decisao = {"seguir": 0, "confirmar": 0, "escalar": 0}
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
        agir = _inteiro(bruto.get("limiar_agir"), 50, 99)
        rasc = _inteiro(bruto.get("limiar_rascunho"), 10, 98)
        if agir is not None and rasc is not None and rasc < agir:
            self._limiar_agir = agir
            self._limiar_rascunho = rasc
        total = bruto.get("avaliacoes")
        if isinstance(total, int) and not isinstance(total, bool) and total >= 0:
            self._avaliacoes = total
        por = bruto.get("por_decisao")
        if isinstance(por, dict):
            for chave in self._por_decisao:
                v = por.get(chave)
                if isinstance(v, int) and not isinstance(v, bool) and v >= 0:
                    self._por_decisao[chave] = v

    def _salvar(self) -> None:
        self._dir.mkdir(parents=True, exist_ok=True)
        self._caminho.write_text(
            json.dumps(
                {
                    "limiar_agir": self._limiar_agir,
                    "limiar_rascunho": self._limiar_rascunho,
                    "avaliacoes": self._avaliacoes,
                    "por_decisao": dict(self._por_decisao),
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

    # ---------- politica ----------
    def definir_limiares(self, limiar_agir=None, limiar_rascunho=None) -> dict:
        agir = self._limiar_agir if limiar_agir is None else _inteiro(limiar_agir, 50, 99)
        rasc = (
            self._limiar_rascunho
            if limiar_rascunho is None
            else _inteiro(limiar_rascunho, 10, 98)
        )
        if agir is None or rasc is None or rasc >= agir:
            return {"ok": False, "motivo": "limiares_invalidos"}
        self._limiar_agir = agir
        self._limiar_rascunho = rasc
        self._salvar()
        return {"ok": True, "limiar_agir": agir, "limiar_rascunho": rasc}

    def limiar_efetivo(self, categoria="leitura"):
        if categoria not in _APERTO:
            return None
        return min(99, self._limiar_agir + _APERTO[categoria])

    # ---------- decisao (so consulta, nao conta) ----------
    def avaliar(self, confianca, categoria="leitura", referencia=None) -> dict:
        if _parece_segredo(referencia):
            return {"ok": False, "motivo": "referencia_com_segredo"}
        valor = _confianca_valida(confianca)
        if valor is None:
            return {"ok": False, "motivo": "confianca_invalida"}
        efetivo = self.limiar_efetivo(categoria)
        if efetivo is None:
            return {"ok": False, "motivo": "categoria_desconhecida"}
        if valor >= efetivo:
            decisao, motivo = "seguir", "confianca_acima_do_limiar"
        elif valor >= self._limiar_rascunho:
            decisao, motivo = "confirmar", "rascunho_precisa_de_confirmacao"
        else:
            decisao, motivo = "escalar", "confianca_baixa_escalar_pra_humano"
        return {
            "ok": True,
            "decisao": decisao,
            "motivo": motivo,
            "confianca": valor,
            "categoria": categoria,
            "limiar_agir": efetivo,
            "limiar_rascunho": self._limiar_rascunho,
        }

    def pode_agir(self, confianca, categoria="leitura") -> dict:
        resultado = self.avaliar(confianca, categoria=categoria)
        if not resultado.get("ok"):
            return resultado
        return {
            "ok": True,
            "pode": resultado["decisao"] == "seguir",
            "decisao": resultado["decisao"],
            "motivo": resultado["motivo"],
        }

    # ---------- registro (conta) ----------
    def registrar(self, confianca, categoria="leitura", referencia=None) -> dict:
        resultado = self.avaliar(confianca, categoria=categoria, referencia=referencia)
        if not resultado.get("ok"):
            return resultado
        self._avaliacoes += 1
        self._por_decisao[resultado["decisao"]] += 1
        self._salvar()
        resultado = dict(resultado)
        resultado["avaliacoes"] = self._avaliacoes
        return resultado

    # ---------- visoes ----------
    def resumo(self) -> dict:
        return {
            "limiar_agir": self._limiar_agir,
            "limiar_rascunho": self._limiar_rascunho,
            "categorias": list(_CATEGORIAS),
            "avaliacoes": self._avaliacoes,
            "por_decisao": dict(self._por_decisao),
        }

    def texto_simples(self) -> str:
        r = self.resumo()
        return (
            f"Confianca do assistente: agir a partir de {r['limiar_agir']}%, "
            f"rascunho pra confirmar a partir de {r['limiar_rascunho']}%, "
            f"abaixo disso escala pra humano. "
            f"Avaliacoes registradas: {r['avaliacoes']} "
            f"(seguir {r['por_decisao']['seguir']}, "
            f"confirmar {r['por_decisao']['confirmar']}, "
            f"escalar {r['por_decisao']['escalar']})."
        )
