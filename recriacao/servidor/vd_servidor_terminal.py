#!/usr/bin/env python3
"""Virtux Desk — terminal da sessão no lado controlado (recriado).

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir das especificações branding/ESPEC-RECRIACAO-01-arquitetura.md
(§3.2: terminal_service entre os serviços por conexão),
ESPEC-RECRIACAO-02-protocolo.md (TerminalAction e TerminalResponse
com abrir, redimensionar, dados e fechar) e
ESPEC-RECRIACAO-05-interface.md (§3.13: janela de terminal com abas,
vários terminais por sessão). Não é compatível com o protocolo
original de propósito: é o protocolo interno da recriação, com
mensagens em dict (JSON por linha no fio).

Contrato do serviço de terminal (aprofundado nesta rodada, porque a
ESPEC-02 só lista as ações):

- cada terminal tem um identificador curto escolhido pelo
  controlador (texto de 1 a 32 caracteres: letras, dígitos, hífen e
  sublinhado); uma sessão abre no máximo 4 terminais de uma vez;
- abrir pede linhas e colunas (colunas de 20 a 500, linhas de 5 a
  200, inteiros de verdade); o host responde terminal_aberto com o
  tamanho que vale de verdade (o backend pode limitar);
- dados são texto UTF-8 de até 8192 caracteres por mensagem, nos
  dois sentidos: terminal_dados do controlador pro processo e
  terminal_saida do processo pro controlador; a saída é drenada por
  passo_terminal() (chamada local do laço do host), nunca empurrada
  no meio do tratamento de outra mensagem;
- redimensionar muda linhas/colunas do terminal aberto e responde
  terminal_ok; fechar responde terminal_fechado; quando o processo
  encerra sozinho, o próximo passo emite terminal_fechado com
  motivo processo_encerrou;
- campo com cara de segredo (senha, chave, token, segredo) em
  qualquer nível da mensagem é recusado antes de tocar no processo:
  credencial de terminal administrativo não viaja neste serviço;
- tirar a permissão de terminal, cancelar a assinatura do serviço
  ou encerrar a sessão fecha todos os terminais da sessão na hora.

O processo de verdade fica atrás de um backend injetável:
    criar(linhas, colunas) -> processo
    processo.escrever(texto) / processo.ler_saida() -> texto
    processo.redimensionar(linhas, colunas)
    processo.fechar() / processo.encerrado (bool)
O TerminalSimulado é o backend de referência pros testes: um casco
em memória que ecoa o que recebe, entende "eco <texto>" e encerra
com "sair". O backend real (pseudo-terminal por plataforma) entra
pela mesma fábrica, sem mudar este módulo nem os núcleos de sessão;
a prova com ele fica pra máquina do prestador.
"""

import re

MAX_TERMINAIS = 4
MAX_DADOS = 8192
COLUNAS_MIN, COLUNAS_MAX = 20, 500
LINHAS_MIN, LINHAS_MAX = 5, 200

_RE_ID = re.compile(r"^[A-Za-z0-9_-]{1,32}$")
_CAMPOS_SEGREDO = ("senha", "chave", "token", "segredo", "password",
                   "secret")


def _tem_segredo(valor):
    if isinstance(valor, dict):
        for chave, item in valor.items():
            nome = str(chave).lower()
            if any(s in nome for s in _CAMPOS_SEGREDO):
                return True
            if _tem_segredo(item):
                return True
    elif isinstance(valor, (list, tuple)):
        return any(_tem_segredo(item) for item in valor)
    return False


def _inteiro(valor):
    return isinstance(valor, int) and not isinstance(valor, bool)


def _tamanho(msg):
    linhas, colunas = msg.get("linhas"), msg.get("colunas")
    if not _inteiro(linhas) or not _inteiro(colunas):
        return None
    if not (LINHAS_MIN <= linhas <= LINHAS_MAX):
        return None
    if not (COLUNAS_MIN <= colunas <= COLUNAS_MAX):
        return None
    return linhas, colunas


class TerminalSimulado:
    """Processo de terminal em memória, pros testes e pro ensaio.

    Ecoa cada linha recebida de volta com o prefixo do prompt e
    entende dois comandos: "eco <texto>" devolve só o texto e
    "sair" encerra o processo. Nada executa de verdade."""

    def __init__(self, linhas=24, colunas=80):
        self.linhas = linhas
        self.colunas = colunas
        self.encerrado = False
        self._saida = ["virtux-terminal pronto\r\n$ "]
        self._pendente = ""

    def escrever(self, texto):
        if self.encerrado:
            return
        self._pendente += texto
        while "\n" in self._pendente:
            linha, self._pendente = self._pendente.split("\n", 1)
            linha = linha.rstrip("\r")
            self._saida.append(linha + "\r\n")
            if linha == "sair":
                self.encerrado = True
                self._saida.append("sessao de terminal encerrada\r\n")
                return
            if linha.startswith("eco "):
                self._saida.append(linha[4:] + "\r\n")
            elif linha:
                self._saida.append(f"simulado: {linha}\r\n")
            self._saida.append("$ ")

    def ler_saida(self):
        saida, self._saida = "".join(self._saida), []
        return saida

    def redimensionar(self, linhas, colunas):
        self.linhas, self.colunas = linhas, colunas

    def fechar(self):
        self.encerrado = True


def fabrica_terminal_simulado(linhas, colunas):
    """Fábrica de referência: um TerminalSimulado por terminal."""
    return TerminalSimulado(linhas=linhas, colunas=colunas)


class GerenciadorTerminais:
    """Os terminais de UMA sessão: abre, valida e drena a saída.

    Criado pela fábrica injetada no ServidorSessao; sem fábrica,
    nenhum terminal abre (os núcleos respondem
    terminal_indisponivel). receber() devolve a lista de mensagens
    de resposta, ou None quando a forma é recusada."""

    def __init__(self, criar_processo):
        self._criar = criar_processo
        self._terminais = {}  # id -> {"processo", "linhas", "colunas"}
        self.abertos_total = 0
        self.fechados_total = 0

    # ---------- mensagens do controlador ----------
    def receber(self, msg):
        if not isinstance(msg, dict) or _tem_segredo(msg):
            return None
        tipo = msg.get("tipo")
        tid = msg.get("terminal")
        if not isinstance(tid, str) or not _RE_ID.match(tid):
            return None
        if tipo == "terminal_abrir":
            return self._abrir(tid, msg)
        if tipo == "terminal_dados":
            return self._dados(tid, msg)
        if tipo == "terminal_redimensionar":
            return self._redimensionar(tid, msg)
        if tipo == "terminal_fechar":
            return self._fechar(tid, "pedido_do_par")
        return None

    def _abrir(self, tid, msg):
        if tid in self._terminais:
            return None
        if len(self._terminais) >= MAX_TERMINAIS:
            return None
        tamanho = _tamanho(msg)
        if tamanho is None:
            return None
        linhas, colunas = tamanho
        try:
            processo = self._criar(linhas, colunas)
        except Exception:
            return None
        if processo is None:
            return None
        self._terminais[tid] = {"processo": processo,
                                "linhas": getattr(processo, "linhas",
                                                  linhas),
                                "colunas": getattr(processo, "colunas",
                                                   colunas)}
        self.abertos_total += 1
        item = self._terminais[tid]
        return [{"tipo": "terminal_aberto", "terminal": tid,
                 "linhas": item["linhas"], "colunas": item["colunas"]}]

    def _dados(self, tid, msg):
        item = self._terminais.get(tid)
        dados = msg.get("dados")
        if item is None or not isinstance(dados, str) \
                or len(dados) > MAX_DADOS:
            return None
        try:
            item["processo"].escrever(dados)
        except Exception:
            return None
        return [{"tipo": "terminal_ok", "terminal": tid}]

    def _redimensionar(self, tid, msg):
        item = self._terminais.get(tid)
        tamanho = _tamanho(msg)
        if item is None or tamanho is None:
            return None
        linhas, colunas = tamanho
        try:
            item["processo"].redimensionar(linhas, colunas)
        except Exception:
            return None
        item["linhas"] = getattr(item["processo"], "linhas", linhas)
        item["colunas"] = getattr(item["processo"], "colunas", colunas)
        return [{"tipo": "terminal_ok", "terminal": tid,
                 "linhas": item["linhas"], "colunas": item["colunas"]}]

    def _fechar(self, tid, motivo):
        item = self._terminais.pop(tid, None)
        if item is None:
            return None
        try:
            item["processo"].fechar()
        except Exception:
            pass
        self.fechados_total += 1
        return [{"tipo": "terminal_fechado", "terminal": tid,
                 "motivo": motivo}]

    # ---------- chamadas locais do host ----------
    def passo(self):
        """Drena a saída dos processos: terminal_saida pelo que
        saiu e terminal_fechado pelo que encerrou sozinho."""
        mensagens = []
        for tid in list(self._terminais):
            item = self._terminais[tid]
            try:
                saida = item["processo"].ler_saida()
            except Exception:
                saida = ""
            if saida:
                mensagens.append({"tipo": "terminal_saida",
                                  "terminal": tid, "dados": saida})
            if getattr(item["processo"], "encerrado", False):
                mensagens += self._fechar(tid, "processo_encerrou") \
                    or []
        return mensagens

    def fechar_todos(self, motivo="sessao_encerrada"):
        """Fecha tudo na hora; devolve os avisos pro controlador."""
        mensagens = []
        for tid in list(self._terminais):
            mensagens += self._fechar(tid, motivo) or []
        return mensagens

    def ajustar_permissao(self, tem_permissao):
        """Tirar a permissão fecha todos os terminais na hora."""
        if tem_permissao:
            return []
        return self.fechar_todos("sem_permissao_terminal")

    def visao(self):
        """Resumo seguro (só contadores e tamanhos, sem conteúdo)."""
        return {"abertos": len(self._terminais),
                "terminais": {tid: {"linhas": item["linhas"],
                                    "colunas": item["colunas"]}
                              for tid, item in self._terminais.items()},
                "abertos_total": self.abertos_total,
                "fechados_total": self.fechados_total}
