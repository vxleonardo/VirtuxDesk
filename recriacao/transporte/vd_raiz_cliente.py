"""Chave publica da raiz embutida no cliente — conferencia do vinculo.

Modulo original da recriacao, escrito a partir da ESPEC-02 secao 6:
o servidor de encontro assina o vinculo ID + uuid + chave publica de
cada aparelho com a chave privada da raiz. O cliente carrega a chave
PUBLICA dessa raiz embutida no programa e confere a assinatura antes
de confiar no vinculo: vinculo adulterado, vencido ou de outro ID
nao vira prova, vira recusa.

Desenho:
- So a chave publica mora aqui. Chave privada da raiz nunca entra no
  cliente, em arquivo do repo ou em log.
- A constante CHAVE_PUBLICA_RAIZ_EMBUTIDA nasce vazia nesta recriacao:
  ela e preenchida na hora de montar o programa, com a chave publica
  gerada junto do servidor. Enquanto estiver vazia, TODA conferencia
  falha fechada com o motivo raiz_nao_embutida — cliente sem raiz
  embutida nao confia em ninguem.
- A verificacao criptografica em si e injetavel (callable que recebe
  mensagem e assinatura e devolve True/False, ja amarrado a chave
  publica embutida — em producao, a Ed25519 pura da fundacao). Sem
  verificador, falha fechada.
- A mensagem canonica e a mesma da emissao (versao, um campo por
  linha), pra emissor e cliente falarem byte a byte a mesma lingua.
- A chave embutida nao pode ser trocada depois de montada: trocar a
  raiz e trocar o programa.
"""
from __future__ import annotations

import base64
import hashlib
import json
import re
import time
from dataclasses import dataclass, field

VERSAO = "virtuxdesk-vinculo-v1"

# Preenchida na montagem do programa com a chave publica da raiz do
# servidor (base64url). Vazia = nenhuma raiz embutida = falha fechada.
CHAVE_PUBLICA_RAIZ_EMBUTIDA = ""

_ID_OK = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_CHAVE_OK = re.compile(r"^[A-Za-z0-9_+/=-]{8,512}$")
_VALIDADE_MAX_SEG = 30 * 24 * 3600


def _deb64u(texto):
    if not isinstance(texto, str) or not texto:
        raise ValueError("base64url vazio")
    pad = "=" * (-len(texto) % 4)
    return base64.urlsafe_b64decode((texto + pad).encode("ascii"))


def mensagem_canonica(id_, uuid_, chave_publica, emitido_em, expira_em):
    """Mesma mensagem canonica que a raiz assina ao emitir o vinculo."""
    linhas = [VERSAO, str(id_), str(uuid_), str(chave_publica),
              str(int(emitido_em)), str(int(expira_em))]
    return ("\n".join(linhas) + "\n").encode("utf-8")


def impressao_da_chave(chave_publica_raiz):
    """Impressao curta (12 hex) da chave da raiz, pra conferir por voz."""
    if not chave_publica_raiz:
        return ""
    return hashlib.sha256(str(chave_publica_raiz).encode("utf-8")).hexdigest()[:12]


@dataclass
class ResultadoConferencia:
    ok: bool
    motivo: str = ""
    vinculo: dict = field(default_factory=dict)


class RaizCliente:
    """Confere vinculos assinados contra a raiz embutida no cliente."""

    def __init__(self, chave_publica_raiz=None, verificar=None, agora=None):
        # chave_publica_raiz=None usa a constante embutida; passar outra
        # chave so serve pra teste/montagem — depois de criada, nao muda.
        self._chave = (CHAVE_PUBLICA_RAIZ_EMBUTIDA
                       if chave_publica_raiz is None
                       else str(chave_publica_raiz))
        self._verificar = verificar
        self._agora = agora or (lambda: int(time.time()))

    # -- visao segura ------------------------------------------------
    @property
    def tem_raiz(self):
        return bool(self._chave)

    @property
    def impressao_raiz(self):
        return impressao_da_chave(self._chave)

    def visao(self):
        return {"tem_raiz_embutida": self.tem_raiz,
                "impressao_raiz": self.impressao_raiz,
                "tem_verificador": self._verificar is not None}

    # -- conferencia ---------------------------------------------------
    def conferir(self, vinculo, id_esperado=None):
        def nao(motivo, v=None):
            return ResultadoConferencia(False, motivo, v or {})
        if not self._chave:
            return nao("raiz_nao_embutida")
        if self._verificar is None:
            return nao("verificador_nao_configurado")
        if not isinstance(vinculo, dict):
            return nao("vinculo_invalido")
        campos = ("versao", "id", "uuid", "chave_publica",
                  "emitido_em", "expira_em", "assinatura")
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
            emitido = int(vinculo["emitido_em"])
            expira = int(vinculo["expira_em"])
        except Exception:
            return nao("prazo_invalido")
        if expira <= emitido or expira - emitido > _VALIDADE_MAX_SEG:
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
        msg = mensagem_canonica(id_, str(vinculo["uuid"]), chave,
                                emitido, expira)
        try:
            ok = bool(self._verificar(msg, assinatura))
        except Exception:
            return nao("assinatura_invalida")
        if not ok:
            return nao("assinatura_invalida")
        return ResultadoConferencia(
            True, "", {c: vinculo[c] for c in campos})

    def conferir_bytes(self, dados, id_esperado=None):
        """Ponte pro aperto de mao (vd_cripto_sessao): recebe os bytes
        do vinculo (JSON UTF-8) e devolve {id, chave_publica} quando a
        assinatura confere, ou None — o contrato do verificador la."""
        try:
            vinculo = json.loads(bytes(dados).decode("utf-8"))
        except Exception:
            return None
        r = self.conferir(vinculo, id_esperado)
        if not r.ok:
            return None
        return {"id": r.vinculo["id"],
                "chave_publica": r.vinculo["chave_publica"]}

    def verificador(self):
        """Devolve o callable(bytes) -> dict|None pro aperto de mao."""
        return self.conferir_bytes

    @staticmethod
    def impressao_curta(vinculo):
        msg = mensagem_canonica(str(vinculo.get("id", "")),
                                str(vinculo.get("uuid", "")),
                                str(vinculo.get("chave_publica", "")),
                                int(vinculo.get("emitido_em", 0)),
                                int(vinculo.get("expira_em", 0)))
        return hashlib.sha256(msg).hexdigest()[:12]
