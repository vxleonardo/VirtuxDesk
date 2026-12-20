# Virtux Desk - recriacao do assistente: idioma das respostas (original)
# O TeamViewer deixa trocar o idioma padrao dos resumos gerados pela IA
# nas Admin settings de TeamViewer AI (teamviewer.com, Session Insights:
# o padrao e ingles e da pra mudar). Pro assistente do prestador a mesma
# escolha vira politica local: idioma das respostas e dos resumos fica
# guardado no diretorio de dados do usuario, fora do repo, com pt-BR de
# padrao (a lingua do prestador), en e es aceitos, e qualquer outro
# idioma recusado com a lista de volta (falha fechada, nada de mandar
# pedido num idioma que o painel nao sabe mostrar). Seguir o sistema e
# uma opcao explicita que resolve na hora da consulta, nunca gravada
# como idioma. O modulo nunca le a chave de API nem chama o provedor:
# ele so decide e devolve o rotulo que a ponte usa no pedido.
from __future__ import annotations

import json
import re
import time
from pathlib import Path

_ARQUIVO = "assistente-idioma.json"
_PADRAO = "pt-BR"
_SUPORTADOS = ("pt-BR", "en", "es")
_ROTULOS = {
    "pt-BR": "Portugues (Brasil)",
    "en": "English",
    "es": "Espanol",
}
_ALIASES = {
    "pt": "pt-BR",
    "pt-br": "pt-BR",
    "portugues": "pt-BR",
    "en-us": "en",
    "english": "en",
    "es-es": "es",
    "espanol": "es",
    "spanish": "es",
}
_SEGREDO_RE = re.compile(
    r"(sk-[A-Za-z0-9_\-]{8,}|api[_ ]?key|senha\s*[:=]|password\s*[:=]|"
    r"token\s*[:=]|bearer\s+[A-Za-z0-9._\-]{8,})",
    re.IGNORECASE,
)
_CAMPOS_SEGREDO = ("api_key", "chave", "senha", "token", "segredo")


def _parece_segredo(texto) -> bool:
    return isinstance(texto, str) and bool(_SEGREDO_RE.search(texto))


def normalizar_idioma(valor):
    """Devolve o codigo canonico, 'sistema' ou None se nao suportado."""
    if not isinstance(valor, str) or _parece_segredo(valor):
        return None
    v = valor.strip()
    if not v:
        return None
    if v.lower() == "sistema":
        return "sistema"
    if v in _SUPORTADOS:
        return v
    return _ALIASES.get(v.lower())


class IdiomaAssistente:
    """Idioma local das respostas: decide e registra, nao chama ninguem."""

    def __init__(self, diretorio_dados, agora=None):
        self._dir = Path(diretorio_dados)
        self._caminho = self._dir / _ARQUIVO
        self._agora = agora or time.time
        self._idioma = _PADRAO
        self._seguir_sistema = False
        self._trocas = 0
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
        norm = normalizar_idioma(bruto.get("idioma"))
        if norm == "sistema":
            self._seguir_sistema = True
            self._idioma = _PADRAO
        elif norm is not None:
            self._idioma = norm
        t = bruto.get("trocas")
        if isinstance(t, int) and not isinstance(t, bool) and t >= 0:
            self._trocas = t

    def _salvar(self) -> None:
        self._dir.mkdir(parents=True, exist_ok=True)
        self._caminho.write_text(
            json.dumps(
                {
                    "idioma": "sistema" if self._seguir_sistema else self._idioma,
                    "trocas": self._trocas,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

    # ---------- consulta (so consulta, nao conta) ----------
    def idioma_efetivo(self, idioma_sistema=None) -> dict:
        if self._seguir_sistema:
            norm = normalizar_idioma(idioma_sistema)
            if norm is None or norm == "sistema":
                return {
                    "ok": True,
                    "idioma": _PADRAO,
                    "rotulo": _ROTULOS[_PADRAO],
                    "origem": "sistema_nao_suportado_caiu_pro_padrao",
                }
            return {
                "ok": True,
                "idioma": norm,
                "rotulo": _ROTULOS[norm],
                "origem": "sistema",
            }
        return {
            "ok": True,
            "idioma": self._idioma,
            "rotulo": _ROTULOS[self._idioma],
            "origem": "escolha_do_prestador",
        }

    def estado(self) -> dict:
        return {
            "idioma": "sistema" if self._seguir_sistema else self._idioma,
            "rotulo": (
                "Seguir o sistema"
                if self._seguir_sistema
                else _ROTULOS[self._idioma]
            ),
            "padrao": _PADRAO,
            "suportados": list(_SUPORTADOS),
            "trocas": self._trocas,
        }

    # ---------- troca (conta quando muda de verdade) ----------
    def definir(self, valor) -> dict:
        if _parece_segredo(valor):
            return {"ok": False, "motivo": "texto_com_cara_de_segredo"}
        norm = normalizar_idioma(valor)
        if norm is None:
            return {
                "ok": False,
                "motivo": "idioma_nao_suportado",
                "suportados": list(_SUPORTADOS) + ["sistema"],
            }
        atual = "sistema" if self._seguir_sistema else self._idioma
        if norm == atual:
            return {"ok": True, "mudou": False, **self.estado()}
        if norm == "sistema":
            self._seguir_sistema = True
        else:
            self._seguir_sistema = False
            self._idioma = norm
        self._trocas += 1
        self._salvar()
        return {"ok": True, "mudou": True, **self.estado()}

    def voltar_ao_padrao(self) -> dict:
        return self.definir(_PADRAO)
