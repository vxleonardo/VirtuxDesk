# -*- coding: utf-8 -*-
"""Ponte FFI recriada do Virtux Desk (original, a partir da especificacao).

Desenho proprio da fronteira entre a interface e o nucleo, seguindo a
ESPEC-RECRIACAO-01-arquitetura.md (secao 6): a superficie se organiza
pelos grupos main_* (janela principal e estado global), session_* (uma
sessao remota aberta), cm_* (gerenciador de conexoes) e utilitarias.

A ponte nao conhece o nucleo: quem executa e um backend injetavel com
metodos nomeados igual as funcoes. Isso deixa a fronteira testavel sem
nucleo real e impede a interface de tocar objetos internos.

Regras da fronteira:
- Toda chamada passa pelo inventario: funcao nao registrada falha.
- Sessao e referenciada por um identificador opaco; fechar a sessao
  invalida o identificador e qualquer chamada com ele falha fechada.
- Chamadas sincronas e assincronas sao marcadas no inventario; a ponte
  entrega assincronas a uma fila de tarefas com resultado recuperavel.
- Eventos do nucleo pra interface saem por uma fila com cursor
  (fluxo global e fluxo por sessao), igual ao padrao do projeto.
- Valores de opcoes sensiveis (senha, token, chave) nunca aparecem
  no registro de auditoria da ponte: entram so mascarados.
"""

from __future__ import annotations

import itertools
import threading
import time

GRUPOS = ("main", "session", "cm", "util")
_CHAVES_SENSIVEIS = ("password", "senha", "token", "secret", "chave", "api_key", "apikey")


class ErroPonte(Exception):
    """Erro da fronteira, com codigo estavel pra interface traduzir."""

    def __init__(self, codigo: str, mensagem: str = ""):
        super().__init__(mensagem or codigo)
        self.codigo = codigo
        self.mensagem = mensagem or codigo


def _sensivel(nome: str) -> bool:
    n = (nome or "").lower()
    return any(trecho in n for trecho in _CHAVES_SENSIVEIS)


def _mascarar(valor):
    if valor is None:
        return None
    texto = str(valor)
    if len(texto) <= 4:
        return "****"
    return texto[:2] + "****" + texto[-2:]


def _redigir(args: dict) -> dict:
    saida = {}
    for chave, valor in (args or {}).items():
        if _sensivel(chave):
            saida[chave] = _mascarar(valor)
        elif isinstance(valor, dict):
            saida[chave] = _redigir(valor)
        else:
            saida[chave] = valor
    return saida


class _Funcao:
    __slots__ = ("nome", "grupo", "sincrona", "de_sessao")

    def __init__(self, nome, sincrona, de_sessao):
        self.nome = nome
        self.grupo = nome.split("_", 1)[0] if "_" in nome else "util"
        self.sincrona = sincrona
        self.de_sessao = de_sessao


class PonteFFI:
    """Fronteira interface <-> nucleo, com backend injetavel."""

    def __init__(self, backend, relogio=time.monotonic):
        self._backend = backend
        self._relogio = relogio
        self._funcoes: dict[str, _Funcao] = {}
        self._sessoes: dict[str, object] = {}
        self._seq_sessao = itertools.count(1)
        self._seq_tarefa = itertools.count(1)
        self._tarefas: dict[str, dict] = {}
        self._eventos: list[dict] = []
        self._auditoria: list[dict] = []
        self._trava = threading.Lock()

    # ---------- inventario ----------

    def registrar(self, nome: str, *, sincrona: bool = False, de_sessao: bool = False) -> None:
        nome = (nome or "").strip()
        if not nome or not all(c.isalnum() or c == "_" for c in nome):
            raise ErroPonte("nome_invalido", "nome de funcao invalido")
        grupo = nome.split("_", 1)[0] if "_" in nome else "util"
        if grupo not in GRUPOS:
            raise ErroPonte("grupo_desconhecido", f"grupo fora do inventario: {grupo}")
        if de_sessao and grupo != "session":
            raise ErroPonte("sessao_fora_do_grupo", "funcao de sessao precisa do grupo session")
        with self._trava:
            if nome in self._funcoes:
                raise ErroPonte("duplicada", f"funcao ja registrada: {nome}")
            self._funcoes[nome] = _Funcao(nome, sincrona, de_sessao)

    def inventario(self) -> dict:
        """Lista de verificacao da superficie, por grupo, sem handlers."""
        por_grupo = {g: [] for g in GRUPOS}
        for f in self._funcoes.values():
            por_grupo[f.grupo].append(
                {"nome": f.nome, "sincrona": f.sincrona, "de_sessao": f.de_sessao}
            )
        for lista in por_grupo.values():
            lista.sort(key=lambda item: item["nome"])
        return por_grupo

    def total_funcoes(self) -> int:
        return len(self._funcoes)

    # ---------- sessoes (identificadores opacos) ----------

    def abrir_sessao(self, contexto) -> str:
        """Guarda o objeto real do nucleo e devolve so o identificador."""
        with self._trava:
            sid = f"vd-sessao-{next(self._seq_sessao)}"
            self._sessoes[sid] = contexto
            return sid

    def fechar_sessao(self, sid: str) -> bool:
        with self._trava:
            return self._sessoes.pop(sid, None) is not None

    def sessao_aberta(self, sid: str) -> bool:
        return sid in self._sessoes

    # ---------- chamada ----------

    def _resolver(self, nome: str) -> _Funcao:
        f = self._funcoes.get(nome)
        if f is None:
            raise ErroPonte("nao_registrada", f"funcao fora do inventario: {nome}")
        return f

    def _executar(self, f: _Funcao, args: dict):
        metodo = getattr(self._backend, f.nome, None)
        if metodo is None or not callable(metodo):
            raise ErroPonte("sem_backend", f"backend nao implementa: {f.nome}")
        chamada = dict(args or {})
        if f.de_sessao:
            sid = chamada.pop("sessao", None)
            with self._trava:
                contexto = self._sessoes.get(sid)
            if contexto is None:
                raise ErroPonte("sessao_fechada", "sessao desconhecida ou ja encerrada")
            return metodo(contexto, **chamada)
        return metodo(**chamada)

    def _registrar_auditoria(self, nome, args, ok, codigo=""):
        self._auditoria.append(
            {
                "quando": self._relogio(),
                "funcao": nome,
                "args": _redigir(args or {}),
                "ok": ok,
                "codigo": codigo,
            }
        )

    def chamar(self, nome: str, args: dict | None = None):
        """Chamada sincrona: so pra funcoes marcadas como sincronas."""
        f = self._resolver(nome)
        if not f.sincrona:
            raise ErroPonte("use_assincrona", f"{nome} e assincrona; use chamar_async")
        try:
            resultado = self._executar(f, args or {})
        except ErroPonte as erro:
            self._registrar_auditoria(nome, args, False, erro.codigo)
            raise
        except Exception as erro:  # backend falhou: fronteira traduz, sem vazar segredo
            self._registrar_auditoria(nome, args, False, "erro_backend")
            raise ErroPonte("erro_backend", type(erro).__name__) from None
        self._registrar_auditoria(nome, args, True)
        return resultado

    def chamar_async(self, nome: str, args: dict | None = None) -> str:
        """Enfileira a chamada e devolve o identificador da tarefa."""
        f = self._resolver(nome)
        if f.sincrona:
            raise ErroPonte("use_sincrona", f"{nome} e sincrona; use chamar")
        with self._trava:
            tid = f"vd-tarefa-{next(self._seq_tarefa)}"
            self._tarefas[tid] = {"estado": "pendente", "resultado": None, "codigo": ""}
        try:
            resultado = self._executar(f, args or {})
        except ErroPonte as erro:
            self._tarefas[tid] = {"estado": "erro", "resultado": None, "codigo": erro.codigo}
            self._registrar_auditoria(nome, args, False, erro.codigo)
            return tid
        except Exception as erro:
            self._tarefas[tid] = {"estado": "erro", "resultado": None, "codigo": "erro_backend"}
            self._registrar_auditoria(nome, args, False, "erro_backend")
            return tid
        self._tarefas[tid] = {"estado": "pronta", "resultado": resultado, "codigo": ""}
        self._registrar_auditoria(nome, args, True)
        return tid

    def resultado_async(self, tid: str) -> dict:
        with self._trava:
            tarefa = self._tarefas.get(tid)
        if tarefa is None:
            raise ErroPonte("tarefa_desconhecida", f"tarefa desconhecida: {tid}")
        return dict(tarefa)

    # ---------- eventos (nucleo -> interface) ----------

    def publicar_evento(self, tipo: str, dados: dict | None = None, sessao: str | None = None) -> int:
        """Backend publica; a interface le por cursor, so o que e novo."""
        with self._trava:
            evento = {
                "seq": len(self._eventos),
                "tipo": tipo,
                "sessao": sessao,
                "dados": _redigir(dados or {}),
            }
            self._eventos.append(evento)
            return evento["seq"]

    def ler_eventos(self, cursor: int = 0, sessao: str | None = None) -> dict:
        """Devolve eventos a partir do cursor; cursor velho demais avisa."""
        with self._trava:
            total = len(self._eventos)
            if cursor < 0 or cursor > total:
                return {"eventos": [], "cursor": total, "recomecou": True}
            novos = [
                dict(e)
                for e in self._eventos[cursor:]
                if sessao is None or e["sessao"] in (None, sessao)
            ]
            return {"eventos": novos, "cursor": total, "recomecou": False}

    # ---------- auditoria ----------

    def auditoria(self) -> list[dict]:
        return [dict(item) for item in self._auditoria]
