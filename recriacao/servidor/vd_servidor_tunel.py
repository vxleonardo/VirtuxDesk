#!/usr/bin/env python3
"""Virtux Desk — túnel de portas da sessão no lado controlado (recriado).

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir das especificações branding/ESPEC-RECRIACAO-01-arquitetura.md
(§3.2: encaminhamento de portas entre os serviços da sessão; §3.4:
túneis TCP pelo canal da sessão, com multiplexação) e
ESPEC-RECRIACAO-02-protocolo.md (§4 e lista de serviços por conexão,
onde o túnel aparece ao lado de arquivo, terminal e câmera). Não é
compatível com o protocolo original de propósito: é o protocolo
interno da recriação, com mensagens em dict (JSON por linha no fio).

Contrato do serviço de túnel (aprofundado nesta rodada, porque as
especificações só descrevem o papel):

- o controlador abre canais lógicos multiplexados pelo canal da
  sessão: cada canal tem um identificador curto (texto de 1 a 32
  caracteres: letras, dígitos, hífen e sublinhado) e um destino na
  rede do host (nome ou endereço de 1 a 255 caracteres, sem espaços,
  e porta inteira de 1 a 65535); uma sessão abre no máximo 8 canais
  de uma vez;
- abrir responde tunel_aberto com o destino que vale; dados são
  bytes em hexadecimal de até 16384 bytes por mensagem, nos dois
  sentidos: tunel_dados do controlador pra conexão de destino e
  tunel_dados da conexão pro controlador; a saída é drenada por
  passo() (chamada local do laço do host), nunca empurrada no meio
  do tratamento de outra mensagem;
- fechar responde tunel_fechado; quando a conexão de destino
  encerra sozinha, o próximo passo emite tunel_fechado com motivo
  destino_encerrou;
- campo com cara de segredo (senha, chave, token, segredo) em
  qualquer nível da mensagem é recusado antes de tocar na rede:
  credencial não viaja como campo deste serviço;
- tirar a permissão de túnel, cancelar a assinatura do serviço ou
  encerrar a sessão fecha todos os canais da sessão na hora.

A conexão de verdade fica atrás de um backend injetável:
    conectar(destino_host, destino_porta) -> conexao
    conexao.enviar(bytes) / conexao.ler() -> bytes (drena o que
    chegou) / conexao.fechar() / conexao.encerrada (bool)
A ConexaoSimulada é o backend de referência pros testes: um destino
em memória que devolve o que recebe (eco). O backend real (soquete
TCP pro destino na rede do host) entra pela mesma fábrica, sem
mudar este módulo nem os núcleos de sessão; a prova com ele fica
pra máquina do prestador.
"""

import re

MAX_CANAIS = 8
MAX_DADOS = 16384
MAX_DESTINO = 255

_RE_ID = re.compile(r"^[A-Za-z0-9_-]{1,32}$")
_RE_HEX = re.compile(r"^([0-9a-fA-F]{2})*$")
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


def _destino(msg):
    host = msg.get("destino_host")
    porta = msg.get("destino_porta")
    if not isinstance(host, str) or not (1 <= len(host) <= MAX_DESTINO):
        return None
    if any(c.isspace() for c in host):
        return None
    if not _inteiro(porta) or not (1 <= porta <= 65535):
        return None
    return host, porta


def _dados(msg):
    bruto = msg.get("dados_hex")
    if not isinstance(bruto, str) or len(bruto) > MAX_DADOS * 2:
        return None
    if not _RE_HEX.match(bruto):
        return None
    return bytes.fromhex(bruto)


class ConexaoSimulada:
    """Destino de túnel em memória, pros testes e pro ensaio.

    Devolve o que recebe (eco) no próximo ler(); "fechar" vindo do
    controlador encerra pelo fechar(). Nada abre soquete de verdade.
    """

    def __init__(self, destino_host, destino_porta):
        self.destino_host = destino_host
        self.destino_porta = destino_porta
        self.encerrada = False
        self.recebidos = bytearray()
        self._saida = bytearray()

    def enviar(self, dados):
        if self.encerrada:
            return
        self.recebidos += dados
        self._saida += dados

    def ler(self):
        saida, self._saida = bytes(self._saida), bytearray()
        return saida

    def fechar(self):
        self.encerrada = True


def fabrica_tunel_simulado(destino_host, destino_porta):
    """Fábrica de referência: uma ConexaoSimulada por canal."""
    return ConexaoSimulada(destino_host, destino_porta)


class GerenciadorTuneis:
    """Os canais de túnel de UMA sessão: abre, valida e drena.

    Criado pela fábrica injetada no ServidorSessao; sem fábrica,
    nenhum canal abre (os núcleos respondem tunel_indisponivel).
    receber() devolve a lista de mensagens de resposta, ou None
    quando a forma é recusada."""

    def __init__(self, conectar):
        self._conectar = conectar
        self._canais = {}  # id -> {"conexao", "destino_host", "destino_porta"}
        self.abertos_total = 0
        self.fechados_total = 0
        self.bytes_controlador = 0
        self.bytes_destino = 0

    # ---------- mensagens do controlador ----------
    def receber(self, msg):
        if not isinstance(msg, dict) or _tem_segredo(msg):
            return None
        tipo = msg.get("tipo")
        cid = msg.get("canal")
        if not isinstance(cid, str) or not _RE_ID.match(cid):
            return None
        if tipo == "tunel_abrir":
            return self._abrir(cid, msg)
        if tipo == "tunel_dados":
            return self._dados(cid, msg)
        if tipo == "tunel_fechar":
            return self._fechar(cid, "pedido_do_par")
        return None

    def _abrir(self, cid, msg):
        if cid in self._canais:
            return None
        if len(self._canais) >= MAX_CANAIS:
            return None
        destino = _destino(msg)
        if destino is None:
            return None
        host, porta = destino
        try:
            conexao = self._conectar(host, porta)
        except Exception:
            return None
        if conexao is None:
            return None
        self._canais[cid] = {"conexao": conexao, "destino_host": host,
                             "destino_porta": porta}
        self.abertos_total += 1
        return [{"tipo": "tunel_aberto", "canal": cid,
                 "destino_host": host, "destino_porta": porta}]

    def _dados(self, cid, msg):
        item = self._canais.get(cid)
        dados = _dados(msg)
        if item is None or dados is None:
            return None
        try:
            item["conexao"].enviar(dados)
        except Exception:
            return None
        self.bytes_controlador += len(dados)
        return [{"tipo": "tunel_ok", "canal": cid}]

    def _fechar(self, cid, motivo):
        item = self._canais.pop(cid, None)
        if item is None:
            return None
        try:
            item["conexao"].fechar()
        except Exception:
            pass
        self.fechados_total += 1
        return [{"tipo": "tunel_fechado", "canal": cid,
                 "motivo": motivo}]

    # ---------- chamadas locais do host ----------
    def passo(self):
        """Drena a saída das conexões: tunel_dados pelo que chegou
        e tunel_fechado pelo que encerrou sozinho."""
        mensagens = []
        for cid in list(self._canais):
            item = self._canais[cid]
            try:
                saida = item["conexao"].ler()
            except Exception:
                saida = b""
            if saida:
                self.bytes_destino += len(saida)
                mensagens.append({"tipo": "tunel_dados",
                                  "canal": cid,
                                  "dados_hex": saida.hex()})
            if getattr(item["conexao"], "encerrada", False):
                mensagens += self._fechar(cid, "destino_encerrou") \
                    or []
        return mensagens

    def fechar_todos(self, motivo="sessao_encerrada"):
        """Fecha tudo na hora; devolve os avisos pro controlador."""
        mensagens = []
        for cid in list(self._canais):
            mensagens += self._fechar(cid, motivo) or []
        return mensagens

    def ajustar_permissao(self, tem_permissao):
        """Tirar a permissão fecha todos os canais na hora."""
        if tem_permissao:
            return []
        return self.fechar_todos("sem_permissao_tunel")

    def visao(self):
        """Resumo seguro (só destinos e contadores, sem dados)."""
        return {"abertos": len(self._canais),
                "canais": {cid: {"destino_host": item["destino_host"],
                                 "destino_porta": item["destino_porta"]}
                           for cid, item in self._canais.items()},
                "abertos_total": self.abertos_total,
                "fechados_total": self.fechados_total,
                "bytes_controlador": self.bytes_controlador,
                "bytes_destino": self.bytes_destino}
