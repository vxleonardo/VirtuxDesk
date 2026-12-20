# -*- coding: utf-8 -*-
"""Transporte de eventos em tempo real da ponte do Virtux Desk.

Codigo novo e original, a partir da ESPEC-RECRIACAO-01 (secao 6) e da
pendencia registrada no README da ponte: os eventos do nucleo pra
interface hoje saem por fila local com cursor (a tela pergunta de
tempos em tempos). Este modulo soma a entrega por empurrao, sem
trocar a fila: quem assina recebe na hora, e quem nao assina segue
lendo por cursor como antes.

Desenho (padrao pub/sub com retomada por cursor, o mesmo espirito do
Last-Event-ID das conexoes de eventos de servidor):

- `publicar()` delega a `PonteFFI.publicar_evento` (que ja redige
  valores com cara de segredo) e, em seguida, entrega a copia
  redigida aos assinantes que combinam tipo e sessao.
- Assinatura tem filtro por tipos (lista fechada de nomes nao
  vazios) e por sessao (None = fluxo global). Assinar com
  `replay_desde=cursor` entrega primeiro o atrasado daquele cursor,
  na ordem, e so depois o ao vivo: nada se perde na troca.
- `aguardar()` e a espera longa sobre a fila: bloqueia ate chegar
  evento novo a partir do cursor ou o prazo vencer, e devolve no
  mesmo formato de `ler_eventos()`. Publicacao feita direto na ponte
  (sem passar por aqui) nao acorda quem espera; ela aparece na
  leitura seguinte por cursor, como sempre.
- Entrega e sincrona e isolada: assinante que levanta excecao nao
  derruba o publicador nem os outros assinantes; o erro e contado
  e, ao atingir o teto de erros seguidos (padrao 3), a assinatura
  e cancelada sozinha (falha fechada, sem loop de erro).
- Tipo ou filtro com cara de segredo e recusado na assinatura e na
  publicacao. Fechar o transporte cancela tudo e qualquer uso
  depois disso falha fechado.

Sem dependencias alem da biblioteca padrao. A ponte e injetavel;
sem ponte ligada, nada publica nem assina.
"""

from __future__ import annotations

import threading

_TRECHOS_SEGREDO = ("password", "senha", "token", "secret", "chave", "api_key", "apikey")


class ErroEventos(Exception):
    """Erro do transporte de eventos, com codigo estavel."""

    def __init__(self, codigo: str, mensagem: str = ""):
        super().__init__(mensagem or codigo)
        self.codigo = codigo
        self.mensagem = mensagem or codigo


def _tem_cara_de_segredo(texto) -> bool:
    t = str(texto or "").lower()
    return any(trecho in t for trecho in _TRECHOS_SEGREDO)


def _validar_tipo(tipo) -> str:
    tipo = str(tipo or "").strip()
    if not tipo:
        raise ErroEventos("tipo_invalido", "tipo de evento vazio")
    if _tem_cara_de_segredo(tipo):
        raise ErroEventos("tipo_recusado", "tipo com cara de segredo")
    return tipo


class _Assinatura:
    __slots__ = ("id", "entregar", "tipos", "sessao", "erros_seguidos", "entregues")

    def __init__(self, id_, entregar, tipos, sessao):
        self.id = id_
        self.entregar = entregar
        self.tipos = tipos  # None = todos
        self.sessao = sessao  # None = global (inclui eventos de sessao)
        self.erros_seguidos = 0
        self.entregues = 0

    def combina(self, evento: dict) -> bool:
        if self.tipos is not None and evento.get("tipo") not in self.tipos:
            return False
        if self.sessao is not None and evento.get("sessao") not in (None, self.sessao):
            return False
        return True


class TransporteEventos:
    """Empurrao de eventos sobre a fila com cursor da PonteFFI."""

    def __init__(self, ponte=None, *, teto_erros: int = 3):
        if isinstance(teto_erros, bool) or not isinstance(teto_erros, int) or not (1 <= teto_erros <= 20):
            raise ErroEventos("teto_invalido", "teto de erros deve ser inteiro de 1 a 20")
        self._ponte = ponte
        self._teto_erros = teto_erros
        self._cond = threading.Condition()
        self._assinaturas: dict[int, _Assinatura] = {}
        self._seq_assinatura = 0
        self._publicados = 0
        self._entregues = 0
        self._erros_entrega = 0
        self._canceladas_por_erro = 0
        self._fechado = False

    # ---------- base ----------

    def _exigir_aberto(self):
        if self._fechado:
            raise ErroEventos("fechado", "transporte de eventos fechado")
        if self._ponte is None:
            raise ErroEventos("sem_ponte", "nenhuma ponte ligada")

    # ---------- publicacao ----------

    def publicar(self, tipo: str, dados: dict | None = None, sessao: str | None = None) -> int:
        """Publica na fila da ponte e empurra pros assinantes."""
        self._exigir_aberto()
        tipo = _validar_tipo(tipo)
        seq = self._ponte.publicar_evento(tipo, dados or {}, sessao)
        leitura = self._ponte.ler_eventos(seq)
        evento = leitura["eventos"][0] if leitura["eventos"] else {
            "seq": seq, "tipo": tipo, "sessao": sessao, "dados": {},
        }
        with self._cond:
            self._publicados += 1
            alvo = [a for a in self._assinaturas.values() if a.combina(evento)]
            self._cond.notify_all()
        for assinatura in alvo:
            self._entregar(assinatura, evento)
        return seq

    def _entregar(self, assinatura: _Assinatura, evento: dict) -> None:
        try:
            assinatura.entregar(dict(evento))
        except Exception:
            with self._cond:
                self._erros_entrega += 1
                assinatura.erros_seguidos += 1
                if assinatura.erros_seguidos >= self._teto_erros:
                    if self._assinaturas.pop(assinatura.id, None) is not None:
                        self._canceladas_por_erro += 1
            return
        with self._cond:
            assinatura.erros_seguidos = 0
            assinatura.entregues += 1
            self._entregues += 1

    # ---------- assinaturas ----------

    def assinar(self, entregar, *, tipos=None, sessao: str | None = None,
                replay_desde: int | None = None) -> int:
        """Assina o fluxo; devolve o identificador da assinatura."""
        self._exigir_aberto()
        if not callable(entregar):
            raise ErroEventos("entrega_invalida", "entregar precisa ser chamavel")
        filtro = None
        if tipos is not None:
            if isinstance(tipos, (str, bytes)) or not tipos:
                raise ErroEventos("tipos_invalidos", "tipos precisa ser lista nao vazia ou None")
            filtro = {_validar_tipo(t) for t in tipos}
        with self._cond:
            self._seq_assinatura += 1
            assinatura = _Assinatura(self._seq_assinatura, entregar, filtro, sessao)
            self._assinaturas[assinatura.id] = assinatura
        if replay_desde is not None:
            leitura = self._ponte.ler_eventos(int(replay_desde), sessao)
            for evento in leitura["eventos"]:
                if assinatura.combina(evento):
                    self._entregar(assinatura, evento)
        return assinatura.id

    def cancelar(self, assinatura_id: int) -> bool:
        with self._cond:
            return self._assinaturas.pop(assinatura_id, None) is not None

    def cancelar_tudo(self) -> int:
        with self._cond:
            total = len(self._assinaturas)
            self._assinaturas.clear()
            return total

    # ---------- espera longa sobre a fila ----------

    def aguardar(self, cursor: int = 0, prazo: float = 5.0, sessao: str | None = None) -> dict:
        """Espera evento novo a partir do cursor ou o prazo vencer.

        Devolve o mesmo formato de `ler_eventos()` da ponte. So a
        publicacao feita por este transporte acorda a espera na hora;
        o que entrar direto pela ponte aparece quando o prazo vence.
        """
        self._exigir_aberto()
        if prazo is None or float(prazo) < 0:
            raise ErroEventos("prazo_invalido", "prazo nao pode ser negativo")
        leitura = self._ponte.ler_eventos(int(cursor), sessao)
        if leitura["eventos"] or leitura["recomecou"]:
            return leitura
        with self._cond:
            self._cond.wait(timeout=float(prazo))
        return self._ponte.ler_eventos(int(cursor), sessao)

    # ---------- visao e fechamento ----------

    def visao(self) -> dict:
        with self._cond:
            return {
                "fechado": self._fechado,
                "tem_ponte": self._ponte is not None,
                "assinaturas_ativas": len(self._assinaturas),
                "publicados": self._publicados,
                "entregues": self._entregues,
                "erros_entrega": self._erros_entrega,
                "canceladas_por_erro": self._canceladas_por_erro,
                "teto_erros": self._teto_erros,
            }

    def fechar(self) -> None:
        with self._cond:
            self._fechado = True
            self._assinaturas.clear()
            self._cond.notify_all()
