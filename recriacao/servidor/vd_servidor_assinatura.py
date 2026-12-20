"""Assinatura do vinculo ID + chave publica pela raiz do servidor.

Modulo original da recriacao, escrito a partir da ESPEC-02 secao 6:
o servidor de encontro ganha um par de chaves raiz proprio e assina
o vinculo de cada aparelho registrado. Quem recebe a chave de um par
confere a assinatura contra a chave raiz embutida no programa, e so
entao o vinculo vira prova, e nao declaracao.

Desenho:
- A mensagem canonica e texto deterministico (versao, id, uuid,
  chave publica, emitido em, expira em), um campo por linha.
- Assinar e verificar sao funcoes injetaveis: em producao entram a
  chave privada da raiz e a verificacao Ed25519 da fundacao; nos
  testes entra um dublê. Sem injetar, falha fechada.
- A assinatura nunca carrega segredo: visoes publicas so trazem os
  campos do vinculo e a assinatura em base64url.
- Prazo obrigatorio: vinculo sem expiracao ou ja vencido e recusado.
"""
from __future__ import annotations

import base64
import hashlib
import re
import time
from dataclasses import dataclass, field

VERSAO = "virtuxdesk-vinculo-v1"
_ID_OK = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_CHAVE_OK = re.compile(r"^[A-Za-z0-9_+/=-]{8,512}$")


def _b64u(dados: bytes) -> str:
    return base64.urlsafe_b64encode(dados).decode("ascii").rstrip("=")


def _deb64u(texto: str) -> bytes:
    if not isinstance(texto, str) or not texto:
        raise ValueError("base64url vazio")
    pad = "=" * (-len(texto) % 4)
    return base64.urlsafe_b64decode((texto + pad).encode("ascii"))


def mensagem_canonica(id_: str, uuid_: str, chave_publica: str,
                      emitido_em: int, expira_em: int) -> bytes:
    linhas = [VERSAO, str(id_), str(uuid_), str(chave_publica),
              str(int(emitido_em)), str(int(expira_em))]
    return ("\n".join(linhas) + "\n").encode("utf-8")


@dataclass
class ResultadoVerificacao:
    ok: bool
    motivo: str = ""
    vinculo: dict = field(default_factory=dict)


class AssinaturaVinculo:
    """Emite e confere vinculos assinados pela raiz (injetavel)."""

    def __init__(self, assinar=None, verificar=None, agora=None,
                 validade_padrao_seg: int = 7 * 24 * 3600,
                 validade_max_seg: int = 30 * 24 * 3600):
        # assinar: callable(bytes) -> bytes (assinatura crua)
        # verificar: callable(bytes mensagem, bytes assinatura) -> bool
        self._assinar = assinar
        self._verificar = verificar
        self._agora = agora or (lambda: int(time.time()))
        if not (60 <= int(validade_padrao_seg) <= int(validade_max_seg)):
            raise ValueError("validade padrao fora da faixa")
        self.validade_padrao_seg = int(validade_padrao_seg)
        self.validade_max_seg = int(validade_max_seg)

    def emitir(self, id_: str, uuid_: str, chave_publica: str,
               validade_seg: int | None = None) -> dict:
        if self._assinar is None:
            raise RuntimeError("assinador da raiz nao configurado")
        if not isinstance(id_, str) or not _ID_OK.match(id_):
            raise ValueError("id invalido")
        if not isinstance(uuid_, str) or not (1 <= len(uuid_) <= 128) or any(c in uuid_ for c in "\r\n"):
            raise ValueError("uuid invalido")
        if not isinstance(chave_publica, str) or not _CHAVE_OK.match(chave_publica):
            raise ValueError("chave publica invalida")
        agora = int(self._agora())
        validade = self.validade_padrao_seg if validade_seg is None else int(validade_seg)
        if not (60 <= validade <= self.validade_max_seg):
            raise ValueError("validade fora da faixa")
        expira = agora + validade
        msg = mensagem_canonica(id_, uuid_, chave_publica, agora, expira)
        assinatura = self._assinar(msg)
        if not isinstance(assinatura, (bytes, bytearray)) or not assinatura:
            raise RuntimeError("assinatura vazia")
        return {
            "versao": VERSAO,
            "id": id_,
            "uuid": uuid_,
            "chave_publica": chave_publica,
            "emitido_em": agora,
            "expira_em": expira,
            "assinatura": _b64u(bytes(assinatura)),
        }

    def verificar(self, vinculo, id_esperado: str | None = None) -> ResultadoVerificacao:
        def nao(motivo, v=None):
            return ResultadoVerificacao(False, motivo, v or {})
        if self._verificar is None:
            return nao("verificador_nao_configurado")
        if not isinstance(vinculo, dict):
            return nao("vinculo_invalido")
        campos = ("versao", "id", "uuid", "chave_publica", "emitido_em", "expira_em", "assinatura")
        if any(c not in vinculo for c in campos):
            return nao("campos_faltando")
        if vinculo.get("versao") != VERSAO:
            return nao("versao_desconhecida")
        id_ = vinculo.get("id")
        if not isinstance(id_, str) or not _ID_OK.match(id_):
            return nao("id_invalido")
        if id_esperado is not None and id_ != id_esperado:
            return nao("id_nao_confere")
        chave = vinculo.get("chave_publica")
        if not isinstance(chave, str) or not _CHAVE_OK.match(chave):
            return nao("chave_invalida")
        try:
            emitido = int(vinculo["emitido_em"]); expira = int(vinculo["expira_em"])
        except Exception:
            return nao("prazo_invalido")
        if expira <= emitido or expira - emitido > self.validade_max_seg:
            return nao("prazo_invalido")
        agora = int(self._agora())
        if agora >= expira:
            return nao("vinculo_expirado")
        if emitido > agora + 300:
            return nao("vinculo_no_futuro")
        try:
            assinatura = _deb64u(str(vinculo["assinatura"]))
        except Exception:
            return nao("assinatura_invalida")
        msg = mensagem_canonica(id_, str(vinculo["uuid"]), chave, emitido, expira)
        try:
            ok = bool(self._verificar(msg, assinatura))
        except Exception:
            return nao("assinatura_invalida")
        if not ok:
            return nao("assinatura_invalida")
        publico = {c: vinculo[c] for c in campos}
        return ResultadoVerificacao(True, "", publico)

    # ---------- vínculo IdPk da ESPEC-02 §6.1 ----------

    def assinar_bruto(self, mensagem: bytes) -> bytes:
        """Assinatura crua da raiz sobre bytes arbitrários (o IdPk)."""
        if self._assinar is None:
            raise RuntimeError("assinador da raiz nao configurado")
        assinatura = self._assinar(bytes(mensagem))
        if not isinstance(assinatura, (bytes, bytearray)) \
                or len(assinatura) != 64:
            raise RuntimeError("assinatura da raiz fora do formato (64 bytes)")
        return bytes(assinatura)

    def verificar_bruto(self, mensagem: bytes, assinatura: bytes) -> bool:
        if self._verificar is None:
            return False
        try:
            return bool(self._verificar(bytes(mensagem), bytes(assinatura)))
        except Exception:
            return False

    def emitir_blob_idpk(self, idpk_serializado: bytes) -> bytes:
        """Formato de fio da §6.1: assinatura(64) || protobuf(IdPk).

        O conteúdo assinado é SÓ o IdPk serializado (id + chave pública):
        sem uuid, sem expiração, sem carimbo — a confiança vem da
        assinatura da raiz e de mais nada.
        """
        if not idpk_serializado:
            raise ValueError("idpk vazio")
        return self.assinar_bruto(bytes(idpk_serializado)) \
            + bytes(idpk_serializado)

    @staticmethod
    def abrir_blob_idpk(blob, verificar) -> bytes | None:
        """Confere um blob §6.1 e devolve o IdPk serializado, ou None.

        `verificar(mensagem, assinatura) -> bool` é a verificação contra
        a chave pública do servidor que quem recebe conhece.
        """
        if not isinstance(blob, (bytes, bytearray)) or len(blob) <= 64:
            return None
        assinatura, conteudo = bytes(blob[:64]), bytes(blob[64:])
        try:
            if not verificar(conteudo, assinatura):
                return None
        except Exception:
            return None
        return conteudo

    @staticmethod
    def impressao_curta(vinculo: dict) -> str:
        """Resumo curto e nao secreto pra conferir por telefone."""
        msg = mensagem_canonica(str(vinculo.get("id", "")), str(vinculo.get("uuid", "")),
                                str(vinculo.get("chave_publica", "")),
                                int(vinculo.get("emitido_em", 0)), int(vinculo.get("expira_em", 0)))
        return hashlib.sha256(msg).hexdigest()[:12]
