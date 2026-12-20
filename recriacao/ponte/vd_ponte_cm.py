# -*- coding: utf-8 -*-
"""Backend real do grupo cm da ponte FFI (original).

Liga o gerenciador de conexoes (CM) atras do inventario da ponte
(`vd_ponte_ffi.PonteFFI`), grupo por grupo como manda o README da
ponte: depois de `session_*` e `main_*`, este e o grupo `cm_*` — o
lado de quem ATENDE neste aparelho, na forma da ESPEC-RECRIACAO-01
secao 6 e da ESPEC-RECRIACAO-05 (painel do CM).

Desenho:
- O backend guarda o servidor de sessao recriado
  (`vd_servidor_sessao.ServidorSessao`), que e o nucleo que ja sabe
  listar as conexoes atendidas sem segredos (`listar_cm()` /
  `visao_cm()`), aprovar e recusar quem espera aprovacao local e
  encerrar. Quem chama pode injetar o servidor (testes); sem
  injecao, cria um com a configuracao padrao do nucleo.
- As funcoes cm_* NAO sao "de sessao" no sentido da ponte: o
  identificador opaco da ponte e da sessao do CONTROLADOR. Aqui a
  conexao atendida e enderecada pelo identificador que a propria
  `visao_cm()` publica (`sessao`), que nao da acesso a objeto
  nenhum: o backend resolve o identificador pra sessao real dele e
  identificador desconhecido ou ja encerrado falha fechado.
- Aceitar a CONEXAO e aceitar o ACESSO sao coisas separadas (regra
  da ESPEC-05): `cm_aprovar` so vale pra sessao em
  aguardando_aprovacao e usa o `aprovar()` do nucleo; fora desse
  estado, aprovar/recusar nao inventa resultado e devolve a visao
  real da sessao.
- As respostas que o nucleo gera pro par (login_ok, login_recusado,
  encerrada) saem pela funcao `entregar(sessao, mensagens)`
  injetavel, igual ao grupo session: quem chama decide o
  transporte; sem `entregar`, as mensagens so sao contadas no
  resumo devolvido.
- A grade de permissoes e editavel pelo operador com
  `cm_definir_permissoes` (assincrona): delega ao
  `definir_permissoes()` do nucleo, que so aceita permissao
  conhecida dentro do teto concedido no login — em
  aguardando_aprovacao edita o pendente, na ativa vale na hora e
  o aviso ao par sai pela mesma `entregar`.
- Nada de segredo passa: a visao do CM ja nasce sem senha/prova no
  nucleo, motivo de recusa/encerramento com cara de segredo e
  recusado antes de tocar na sessao, e a auditoria do nucleo nao
  entra crua — `cm_auditoria` devolve so as ultimas linhas, que por
  construcao do nucleo nao carregam senha nem prova.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(
    0,
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "servidor"),
)

from vd_servidor_sessao import ServidorSessao  # noqa: E402

_TRECHOS_SEGREDO = ("senha", "password", "token", "secret", "chave",
                    "api_key", "apikey", "privad", "prova")
_MOTIVO_MAX = 120
_AUDITORIA_MAX = 200


def _parece_segredo(texto: str) -> bool:
    n = (texto or "").lower()
    return any(t in n for t in _TRECHOS_SEGREDO)


def _validar_motivo(motivo) -> str:
    if motivo is None:
        return ""
    if not isinstance(motivo, str):
        raise ValueError("motivo precisa ser texto")
    motivo = motivo.strip()
    if len(motivo) > _MOTIVO_MAX:
        raise ValueError(f"motivo passa de {_MOTIVO_MAX} caracteres")
    if _parece_segredo(motivo):
        raise ValueError("motivo com cara de segredo nao passa pela ponte")
    return motivo


class BackendCM:
    """Metodos nomeados igual as funcoes cm_* do inventario."""

    def __init__(self, servidor: ServidorSessao | None = None, entregar=None):
        self._servidor = servidor or ServidorSessao()
        self._entregar = entregar

    # ---------- resolucao e saida ----------

    def _resolver(self, sessao_id):
        alvo = (sessao_id or "").strip() if isinstance(sessao_id, str) else ""
        if not alvo:
            raise ValueError("identificador da conexao vazio")
        if _parece_segredo(alvo):
            raise ValueError("identificador com cara de segredo recusado")
        for sessao in self._servidor.sessoes:
            if sessao.id == alvo:
                return sessao
        raise ValueError(f"conexao desconhecida ou ja encerrada: {alvo}")

    def _despachar(self, sessao, mensagens):
        msgs = list(mensagens or [])
        if msgs and self._entregar is not None:
            self._entregar(sessao, msgs)
        return len(msgs)

    def _visao(self, sessao, mensagens_saida=0):
        visao = sessao.visao_cm()
        visao["mensagens_saida"] = mensagens_saida
        return visao

    # ---------- leituras (sincronas) ----------

    def cm_listar(self):
        return {"conexoes": self._servidor.listar_cm()}

    def cm_estado(self):
        conexoes = self._servidor.listar_cm()
        por_estado: dict[str, int] = {}
        for conexao in conexoes:
            por_estado[conexao["estado"]] = por_estado.get(conexao["estado"], 0) + 1
        return {
            "total": len(conexoes),
            "por_estado": por_estado,
            "aguardando_aprovacao": por_estado.get("aguardando_aprovacao", 0),
            "ativas": por_estado.get("ativa", 0),
        }

    def cm_detalhe(self, sessao=""):
        return self._resolver(sessao).visao_cm()

    def cm_auditoria(self, limite=50):
        if isinstance(limite, bool) or not isinstance(limite, int):
            raise ValueError("limite precisa ser numero inteiro")
        if limite < 1 or limite > _AUDITORIA_MAX:
            raise ValueError(f"limite precisa ficar entre 1 e {_AUDITORIA_MAX}")
        linhas = [dict(linha) for linha in self._servidor.auditoria[-limite:]]
        return {"linhas": linhas, "total": len(self._servidor.auditoria)}

    # ---------- acoes do operador (assincronas) ----------

    def cm_aprovar(self, sessao=""):
        alvo = self._resolver(sessao)
        return self._visao(alvo, self._despachar(alvo, alvo.aprovar()))

    def cm_recusar(self, sessao="", motivo=""):
        alvo = self._resolver(sessao)
        motivo = _validar_motivo(motivo)
        mensagens = alvo.recusar(motivo or "recusado_no_aparelho")
        return self._visao(alvo, self._despachar(alvo, mensagens))

    def cm_definir_permissoes(self, sessao="", permissoes=None):
        alvo = self._resolver(sessao)
        mensagens = alvo.definir_permissoes(permissoes)
        return self._visao(alvo, self._despachar(alvo, mensagens))

    def cm_encerrar(self, sessao="", motivo=""):
        alvo = self._resolver(sessao)
        motivo = _validar_motivo(motivo) or "encerrado_no_aparelho"
        if alvo.estado == "encerrada":
            return self._visao(alvo, 0)
        mensagens = alvo.tratar({"tipo": "encerrar"})
        if alvo.estado != "encerrada":
            # aguardando_login ainda nao tem 'encerrar' no protocolo
            # do par; o operador encerra direto pelo nucleo.
            mensagens = list(mensagens or []) + list(
                alvo._encerrar(motivo))
        return self._visao(alvo, self._despachar(alvo, mensagens))

    def cm_encerrar_todas(self, motivo=""):
        motivo = _validar_motivo(motivo) or "servidor_parando"
        alvo = list(self._servidor.sessoes)
        self._servidor.encerrar_todas(motivo)
        for sessao in alvo:
            self._despachar(sessao, sessao.drenar_saida())
        return self.cm_estado()


# Funcoes do grupo: nome -> (sincrona, de_sessao)
FUNCOES_CM = {
    "cm_listar": (True, False),
    "cm_estado": (True, False),
    "cm_detalhe": (True, False),
    "cm_auditoria": (True, False),
    "cm_aprovar": (False, False),
    "cm_definir_permissoes": (False, False),
    "cm_recusar": (False, False),
    "cm_encerrar": (False, False),
    "cm_encerrar_todas": (False, False),
}


def registrar_grupo_cm(ponte) -> None:
    """Registra o grupo cm no inventario da ponte."""
    for nome, (sincrona, de_sessao) in FUNCOES_CM.items():
        ponte.registrar(nome, sincrona=sincrona, de_sessao=de_sessao)
