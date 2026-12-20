"""Dois fatores (2FA) do Virtux Desk recriado (extra).

Modulo original do projeto de recriacao do Virtux Desk. Nos programas
de acesso remoto (RustDesk com TOTP nas sessoes de entrada, TeamViewer
com TOTP na conta), a segunda etapa e um codigo de 6 digitos que muda
a cada 30 segundos (TOTP, RFC 6238), gerado por um aplicativo
autenticador a partir de um segredo combinado na ativacao. Aqui essa
logica fica local, simples e sem rede:

- o segredo mora em arquivo separado no diretorio de dados do
  usuario, fora do repo (`dois-fatores-segredo.json`), e nunca sai
  inteiro nas visoes: so aparece uma vez, no retorno da ativacao,
  pra ser cadastrado no aplicativo autenticador;
- verificar aceita a janela atual e um passo pra cada lado (30 s),
  pra tolerar relogio um pouco fora do lugar, e nada mais que isso;
- codigos de recuperacao: 8 codigos gerados na ativacao, mostrados
  uma unica vez; guardados so como sha256, cada um vale uma vez;
- freio de tentativas: depois de 5 erros seguidos, espera de 60 s
  antes de tentar de novo; acertar zera a contagem;
- desligar exige um codigo valido (do autenticador ou de
  recuperacao): sem codigo, o 2FA continua ligado;
- dispositivo confiavel e decisao de fora: este modulo so diz se o
  codigo confere; quem marca um aparelho como confiavel e a sessao.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import struct
import time
from pathlib import Path

_ARQUIVO_SEGREDO = "dois-fatores-segredo.json"
_ARQUIVO_ESTADO = "dois-fatores-estado.json"
_PASSO_SEGUNDOS = 30
_DIGITOS = 6
_JANELA_PASSOS = 1
_MAX_ERROS = 5
_ESPERA_SEGUNDOS = 60
_QTD_RECUPERACAO = 8


def gerar_segredo() -> str:
    """Segredo novo em base32 (20 bytes), sem espacos."""
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def _decodificar_segredo(segredo: str) -> bytes:
    texto = "".join(str(segredo).split()).upper()
    texto += "=" * ((8 - len(texto) % 8) % 8)
    return base64.b32decode(texto)


def codigo_no_instante(segredo: str, instante: float, digitos: int = _DIGITOS) -> str:
    """Codigo TOTP (RFC 6238, HMAC-SHA1) de um instante em segundos."""
    contador = int(instante // _PASSO_SEGUNDOS)
    digest = hmac.new(_decodificar_segredo(segredo), struct.pack(">Q", contador), hashlib.sha1).digest()
    desloc = digest[-1] & 0x0F
    valor = struct.unpack(">I", digest[desloc:desloc + 4])[0] & 0x7FFFFFFF
    return str(valor % (10 ** digitos)).zfill(digitos)


def codigo_atual(segredo: str, agora: float | None = None) -> str:
    return codigo_no_instante(segredo, time.time() if agora is None else agora)


def conferir_codigo(segredo: str, codigo, agora: float | None = None) -> bool:
    """Confere um codigo de 6 digitos na janela de um passo pra cada lado."""
    texto = "".join(ch for ch in str(codigo or "") if ch.isdigit())
    if len(texto) != _DIGITOS:
        return False
    instante = time.time() if agora is None else agora
    for delta in range(-_JANELA_PASSOS, _JANELA_PASSOS + 1):
        esperado = codigo_no_instante(segredo, instante + delta * _PASSO_SEGUNDOS)
        if hmac.compare_digest(esperado, texto):
            return True
    return False


def uri_provisionamento(segredo: str, conta: str, emissor: str = "VirtuxDesk") -> str:
    """URI otpauth pra QR code / cadastro manual no autenticador."""
    rotulo = "%s:%s" % (emissor, conta)
    return ("otpauth://totp/%s?secret=%s&issuer=%s&digits=%d&period=%d"
            % (rotulo, "".join(str(segredo).split()), emissor, _DIGITOS, _PASSO_SEGUNDOS))


def _hash_recuperacao(codigo: str) -> str:
    return hashlib.sha256("".join(str(codigo).split()).upper().encode("utf-8")).hexdigest()


def _novo_codigo_recuperacao() -> str:
    bruto = secrets.token_hex(5).upper()
    return "%s-%s" % (bruto[:5], bruto[5:])


class DoisFatores:
    """Estado local do 2FA: ativacao, verificacao e recuperacao."""

    def __init__(self, diretorio_dados, agora=None):
        self._dir = Path(diretorio_dados)
        self._agora = agora or time.time

    # -- arquivos -------------------------------------------------
    def _ler(self, nome):
        try:
            return json.loads((self._dir / nome).read_text(encoding="utf-8"))
        except Exception:
            return {}

    def _gravar(self, nome, dados, restrito=False):
        self._dir.mkdir(parents=True, exist_ok=True)
        alvo = self._dir / nome
        alvo.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
        if restrito:
            try:
                alvo.chmod(0o600)
            except Exception:
                pass

    def _segredo(self):
        return self._ler(_ARQUIVO_SEGREDO)

    def _estado(self):
        bruto = self._ler(_ARQUIVO_ESTADO)
        return {"erros_seguidos": int(bruto.get("erros_seguidos", 0) or 0),
                "esperar_ate": float(bruto.get("esperar_ate", 0) or 0)}

    # -- visao segura ----------------------------------------------
    def visao(self) -> dict:
        segredo = self._segredo()
        ligado = bool(segredo.get("segredo"))
        estado = self._estado()
        restante = max(0, int(estado["esperar_ate"] - self._agora()))
        return {"ligado": ligado,
                "conta": segredo.get("conta", "") if ligado else "",
                "codigos_recuperacao_restantes": len(segredo.get("recuperacao", [])) if ligado else 0,
                "em_espera": restante > 0,
                "espera_restante_segundos": restante}

    # -- ativacao ---------------------------------------------------
    def ativar(self, conta: str, codigo_confirmacao, segredo_pendente=None) -> dict:
        conta = str(conta or "").strip()
        if not conta:
            raise ValueError("conta obrigatoria pra ativar o 2FA")
        if self._segredo().get("segredo"):
            raise ValueError("2FA ja esta ligado; desligue antes de ativar de novo")
        segredo = str(segredo_pendente).strip() if segredo_pendente else gerar_segredo()
        if not conferir_codigo(segredo, codigo_confirmacao, agora=self._agora()):
            raise ValueError("codigo de confirmacao nao confere")
        codigos = [_novo_codigo_recuperacao() for _ in range(_QTD_RECUPERACAO)]
        self._gravar(_ARQUIVO_SEGREDO,
                     {"segredo": segredo, "conta": conta,
                      "recuperacao": [_hash_recuperacao(c) for c in codigos]},
                     restrito=True)
        self._gravar(_ARQUIVO_ESTADO, {"erros_seguidos": 0, "esperar_ate": 0})
        return {"segredo": segredo,
                "uri": uri_provisionamento(segredo, conta),
                "codigos_recuperacao": codigos}

    def preparar_ativacao(self, conta: str) -> dict:
        """Mostra segredo/URI de um cadastro ainda NAO gravado."""
        conta = str(conta or "").strip()
        if not conta:
            raise ValueError("conta obrigatoria pra ativar o 2FA")
        segredo = gerar_segredo()
        return {"segredo_pendente": segredo, "uri": uri_provisionamento(segredo, conta)}

    # -- verificacao --------------------------------------------------
    def _registrar_erro(self):
        estado = self._estado()
        estado["erros_seguidos"] += 1
        if estado["erros_seguidos"] >= _MAX_ERROS:
            estado["esperar_ate"] = self._agora() + _ESPERA_SEGUNDOS
            estado["erros_seguidos"] = 0
        self._gravar(_ARQUIVO_ESTADO, estado)

    def verificar(self, codigo) -> dict:
        segredo = self._segredo()
        if not segredo.get("segredo"):
            return {"ok": False, "motivo": "2FA nao esta ligado"}
        estado = self._estado()
        if estado["esperar_ate"] > self._agora():
            return {"ok": False, "motivo": "muitas tentativas; espere um pouco",
                    "espera_restante_segundos": int(estado["esperar_ate"] - self._agora())}
        if conferir_codigo(segredo["segredo"], codigo, agora=self._agora()):
            self._gravar(_ARQUIVO_ESTADO, {"erros_seguidos": 0, "esperar_ate": 0})
            return {"ok": True, "motivo": "codigo conferido", "via": "autenticador"}
        texto = "".join(str(codigo or "").split()).upper()
        hashes = list(segredo.get("recuperacao", []))
        alvo = _hash_recuperacao(texto)
        if texto and alvo in hashes:
            hashes.remove(alvo)
            segredo["recuperacao"] = hashes
            self._gravar(_ARQUIVO_SEGREDO, segredo, restrito=True)
            self._gravar(_ARQUIVO_ESTADO, {"erros_seguidos": 0, "esperar_ate": 0})
            return {"ok": True, "motivo": "codigo de recuperacao usado",
                    "via": "recuperacao", "recuperacao_restantes": len(hashes)}
        self._registrar_erro()
        return {"ok": False, "motivo": "codigo nao confere"}

    # -- desligar -----------------------------------------------------
    def desligar(self, codigo) -> dict:
        resultado = self.verificar(codigo)
        if not resultado["ok"]:
            return {"desligado": False, "motivo": resultado["motivo"]}
        for nome in (_ARQUIVO_SEGREDO, _ARQUIVO_ESTADO):
            try:
                (self._dir / nome).unlink()
            except FileNotFoundError:
                pass
        return {"desligado": True, "motivo": "2FA desligado"}
