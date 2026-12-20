# Virtux Desk - recriacao do assistente: reautenticacao do prestador (original)
# Servicos de suporte pedem confirmacao de identidade de novo antes de
# acao sensivel (trocar senha, mexer em seguranca), mesmo com a sessao ja
# aberta. Aqui vale pro assistente: antes de acao irreversivel, o
# prestador digita o PIN local dele; o PIN nunca e guardado, so o resumo
# com sal (sha256), a confirmacao vale por uma janela curta e erro
# repetido trava por alguns minutos. O estado fica no diretorio de
# dados do usuario, fora do repositorio, e o modulo nunca le a chave.
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import time
from pathlib import Path

_ARQUIVO = "assistente-reautenticacao.json"
_JANELA_MIN, _JANELA_MAX, _JANELA_PADRAO = 60, 1800, 300
_TETO_ERROS, _TRAVA_SEGUNDOS = 5, 300
_SEGREDO_RE = re.compile(
    r"(sk-[A-Za-z0-9_\-]{8,}|api[_ ]?key|senha\s*[:=]|password\s*[:=]|"
    r"token\s*[:=]|bearer\s+[A-Za-z0-9._\-]{8,}|[A-Fa-f0-9]{32,})",
    re.IGNORECASE,
)


def _parece_segredo(texto) -> bool:
    return isinstance(texto, str) and bool(_SEGREDO_RE.search(texto))


def _pin_valido(pin) -> bool:
    return (isinstance(pin, str) and 4 <= len(pin) <= 12
            and pin.isdigit() and not _parece_segredo(pin))


def _resumo(sal_hex: str, pin: str) -> str:
    return hashlib.sha256(bytes.fromhex(sal_hex) + pin.encode()).hexdigest()


class ReautenticacaoAssistente:
    """PIN local do prestador exigido antes de acao sensivel do assistente."""

    def __init__(self, diretorio_dados, agora=None):
        self._dir = Path(diretorio_dados)
        self._caminho = self._dir / _ARQUIVO
        self._agora = agora or time.time
        self._sal = ""
        self._hash = ""
        self._janela = _JANELA_PADRAO
        self._confirmado_ate = 0.0
        self._erros = 0
        self._travado_ate = 0.0
        self._totais = {"confirmacoes": 0, "erros": 0, "travas": 0}
        self._carregar()

    def _carregar(self):
        try:
            bruto = json.loads(self._caminho.read_text(encoding="utf-8"))
        except Exception:
            return
        if not isinstance(bruto, dict):
            return
        if any(k in bruto for k in ("api_key", "chave", "senha", "token", "pin")):
            return
        sal, h = bruto.get("sal"), bruto.get("resumo")
        if isinstance(sal, str) and isinstance(h, str) and len(h) == 64:
            try:
                bytes.fromhex(sal); bytes.fromhex(h)
            except ValueError:
                return
            self._sal, self._hash = sal, h
        janela = bruto.get("janela_segundos")
        if isinstance(janela, int) and _JANELA_MIN <= janela <= _JANELA_MAX:
            self._janela = janela
        totais = bruto.get("totais")
        if isinstance(totais, dict):
            for k in self._totais:
                if isinstance(totais.get(k), int) and totais[k] >= 0:
                    self._totais[k] = totais[k]

    def _salvar(self):
        self._dir.mkdir(parents=True, exist_ok=True)
        dados = {"sal": self._sal, "resumo": self._hash,
                 "janela_segundos": self._janela, "totais": self._totais}
        tmp = self._caminho.with_suffix(".tmp")
        tmp.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        tmp.replace(self._caminho)

    # ----- cadastro ---------------------------------------------------
    def tem_pin(self):
        return bool(self._hash)

    def definir_pin(self, pin, pin_atual=None):
        if not _pin_valido(pin):
            return {"ok": False, "motivo_recusa": "pin_invalido"}
        if self._hash:
            if not _pin_valido(pin_atual) or not hmac.compare_digest(
                    _resumo(self._sal, pin_atual), self._hash):
                return {"ok": False, "motivo_recusa": "pin_atual_incorreto"}
        self._sal = secrets.token_hex(16)
        self._hash = _resumo(self._sal, pin)
        self._confirmado_ate = 0.0
        self._erros = 0
        self._travado_ate = 0.0
        self._salvar()
        return {"ok": True}

    def remover_pin(self, pin_atual):
        if not self._hash:
            return {"ok": False, "motivo_recusa": "sem_pin"}
        if not _pin_valido(pin_atual) or not hmac.compare_digest(
                _resumo(self._sal, pin_atual), self._hash):
            return {"ok": False, "motivo_recusa": "pin_incorreto"}
        self._sal = ""; self._hash = ""; self._confirmado_ate = 0.0
        self._salvar()
        return {"ok": True}

    def definir_janela(self, segundos):
        if not isinstance(segundos, int) or isinstance(segundos, bool) \
                or not (_JANELA_MIN <= segundos <= _JANELA_MAX):
            return {"ok": False, "motivo_recusa": "janela_invalida"}
        self._janela = segundos
        self._salvar()
        return {"ok": True, "janela_segundos": self._janela}

    # ----- confirmacao --------------------------------------------------
    def confirmar(self, pin):
        agora = float(self._agora())
        if not self._hash:
            return {"ok": False, "motivo_recusa": "sem_pin"}
        if agora < self._travado_ate:
            return {"ok": False, "motivo_recusa": "travado",
                    "ate": self._travado_ate}
        if not _pin_valido(pin) or not hmac.compare_digest(
                _resumo(self._sal, pin), self._hash):
            self._erros += 1
            self._totais["erros"] += 1
            if self._erros >= _TETO_ERROS:
                self._travado_ate = agora + _TRAVA_SEGUNDOS
                self._totais["travas"] += 1
                self._erros = 0
                self._salvar()
                return {"ok": False, "motivo_recusa": "travado",
                        "ate": self._travado_ate}
            self._salvar()
            return {"ok": False, "motivo_recusa": "pin_incorreto",
                    "tentativas_restantes": _TETO_ERROS - self._erros}
        self._erros = 0
        self._confirmado_ate = agora + self._janela
        self._totais["confirmacoes"] += 1
        self._salvar()
        return {"ok": True, "confirmado_ate": self._confirmado_ate}

    def esquecer(self):
        self._confirmado_ate = 0.0
        return {"ok": True}

    # ----- consulta -----------------------------------------------------
    def pode_agir_sensivel(self):
        """So consulta: acao sensivel so com confirmacao dentro da janela."""
        if not self._hash:
            return {"pode": False, "motivo": "sem_pin_cadastrado"}
        if float(self._agora()) < self._confirmado_ate:
            return {"pode": True, "motivo": "confirmado",
                    "ate": self._confirmado_ate}
        return {"pode": False, "motivo": "confirmacao_vencida"}

    def visao(self):
        return {"tem_pin": self.tem_pin(), "janela_segundos": self._janela,
                "confirmado_ate": self._confirmado_ate,
                "travado_ate": self._travado_ate, "totais": dict(self._totais)}
