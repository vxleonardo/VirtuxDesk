#!/usr/bin/env python3
"""Virtux Desk — terminal da sessão no lado controlador (recriado).

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir das especificações branding/ESPEC-RECRIACAO-01-arquitetura.md
(§3.2), ESPEC-RECRIACAO-02-protocolo.md (TerminalAction e
TerminalResponse com abrir, redimensionar, dados e fechar) e
ESPEC-RECRIACAO-05-interface.md (§3.13: janela de terminal com abas,
vários terminais por sessão).

É o espelho do controlador pro GerenciadorTerminais do servidor
(recriacao/servidor/vd_servidor_terminal.py): guarda, por terminal,
o tamanho confirmado pelo host, o estado (aguardando_abertura,
aberto, fechado) e o texto que já saiu do processo, pra interface
desenhar sem precisar do fio. O texto guardado tem teto por
terminal (200 mil caracteres): o que passa disso corta o começo,
como um terminal real que rola e perde o topo.

Regras de falha fechada: mensagem de terminal desconhecido é
ignorada, saída fora do tamanho ou com campo de cara de segredo é
recusada, e fechar a sessão marca todos os terminais como fechados
sem inventar conteúdo.
"""

MAX_TEXTO = 200_000

_TIPOS = ("terminal_aberto", "terminal_saida", "terminal_fechado")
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


class TerminalRemoto:
    """Estado local dos terminais de uma sessão, pro controlador."""

    def __init__(self):
        self._terminais = {}  # id -> estado/tamanho/texto/motivo
        self.saidas_recebidas = 0

    def marcar_abrindo(self, tid, linhas, colunas):
        """Chamada local: o pedido de abertura saiu pelo fio."""
        self._terminais[tid] = {"estado": "aguardando_abertura",
                                "linhas": linhas, "colunas": colunas,
                                "texto": "", "motivo_fim": None}

    def tratar(self, msg):
        """Mensagem vinda do host; devolve {"ok": bool, ...}."""
        if not isinstance(msg, dict) or _tem_segredo(msg):
            return {"ok": False, "motivo": "forma_invalida"}
        tipo = msg.get("tipo")
        tid = msg.get("terminal")
        if tipo not in _TIPOS or not isinstance(tid, str) or not tid:
            return {"ok": False, "motivo": "forma_invalida"}
        if tipo == "terminal_aberto":
            linhas, colunas = msg.get("linhas"), msg.get("colunas")
            if not isinstance(linhas, int) \
                    or isinstance(linhas, bool) \
                    or not isinstance(colunas, int) \
                    or isinstance(colunas, bool):
                return {"ok": False, "motivo": "tamanho_invalido"}
            item = self._terminais.setdefault(
                tid, {"estado": "aguardando_abertura", "texto": "",
                      "motivo_fim": None})
            item.update({"estado": "aberto", "linhas": linhas,
                         "colunas": colunas})
            return {"ok": True, "evento": "aberto", "terminal": tid}
        item = self._terminais.get(tid)
        if item is None or item["estado"] != "aberto":
            return {"ok": False, "motivo": "terminal_nao_aberto"}
        if tipo == "terminal_saida":
            dados = msg.get("dados")
            if not isinstance(dados, str):
                return {"ok": False, "motivo": "dados_invalidos"}
            item["texto"] = (item["texto"] + dados)[-MAX_TEXTO:]
            self.saidas_recebidas += 1
            return {"ok": True, "evento": "saida", "terminal": tid}
        item["estado"] = "fechado"
        item["motivo_fim"] = msg.get("motivo") or "fechado"
        return {"ok": True, "evento": "fechado", "terminal": tid}

    def visao(self, tid=None):
        """Estado de um terminal (com o texto) ou de todos (sem o
        texto, só o resumo), pra interface desenhar."""
        if tid is not None:
            item = self._terminais.get(tid)
            return dict(item) if item is not None else None
        return {tid: {"estado": item["estado"],
                      "linhas": item.get("linhas"),
                      "colunas": item.get("colunas"),
                      "motivo_fim": item["motivo_fim"]}
                for tid, item in self._terminais.items()}

    def fechar_todos(self):
        """Fim da sessão: tudo que estava aberto vira fechado."""
        for item in self._terminais.values():
            if item["estado"] != "fechado":
                item["estado"] = "fechado"
                item["motivo_fim"] = "sessao_encerrada"
