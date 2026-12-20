"""Cursor remoto do cliente de sessao - recriacao original.

A partir de branding/ESPEC-RECRIACAO-03-sessao-midia.md (secoes 3, 4 e 8):
o cursor viaja em mensagens separadas do video - forma e posicao - pra
interface desenhar o cursor local sem esperar o proximo quadro. A forma
fica em cache por identificador, com limite de formas guardadas; a
posicao tem sequencia propria e, na troca de monitor, e reenviada ja no
referencial do novo monitor.

Modulo puro, sem rede e sem desenho: ele valida, guarda e devolve o
estado que a interface usa pra desenhar. Nada aqui injeta entrada nem
mexe no cursor do sistema.
"""
from __future__ import annotations

import re
from collections import OrderedDict

__all__ = ["CursorRemoto", "FORMAS_DO_SISTEMA"]

FORMAS_DO_SISTEMA = frozenset({
    "seta", "texto", "espera", "mao", "cruz", "mover",
    "redimensionar_horizontal", "redimensionar_vertical",
    "redimensionar_diagonal1", "redimensionar_diagonal2",
    "proibido", "ajuda", "ocupado",
})
_CAMPOS_SEGREDO = ("senha", "password", "token", "segredo", "secret",
                   "api_key", "apikey", "chave_api", "credencial")
_LIMITE_PADRAO = 32
_TETO_DIMENSAO = 256


def _tem_cara_de_segredo(valor) -> bool:
    if isinstance(valor, dict):
        for chave, item in valor.items():
            nome = str(chave).lower()
            if any(m in nome for m in _CAMPOS_SEGREDO):
                return True
            if _tem_cara_de_segredo(item):
                return True
    elif isinstance(valor, (list, tuple)):
        return any(_tem_cara_de_segredo(i) for i in valor)
    return False


def _inteiro(valor) -> bool:
    return isinstance(valor, int) and not isinstance(valor, bool)


class CursorRemoto:
    """Estado do cursor remoto: forma em cache + posicao atual."""

    def __init__(self, limite_formas: int = _LIMITE_PADRAO):
        if not _inteiro(limite_formas) or not (1 <= limite_formas <= 256):
            raise ValueError("limite_formas fora da faixa 1..256")
        self._limite = limite_formas
        self._cache: "OrderedDict[object, dict]" = OrderedDict()
        self._forma_atual = None
        self._x = 0
        self._y = 0
        self._monitor = 0
        self._visivel = True
        self._sequencia = -1
        self.ignoradas = 0
        self.formas_recebidas = 0

    # -- forma ---------------------------------------------------------
    def _validar_forma(self, msg: dict):
        fid = msg.get("id")
        if fid is None or (isinstance(fid, str) and not fid.strip()):
            return None, "forma_sem_id"
        if isinstance(fid, bool) or not isinstance(fid, (str, int)):
            return None, "forma_id_invalido"
        nome = msg.get("nome")
        if nome is not None:
            if nome not in FORMAS_DO_SISTEMA:
                return None, "forma_nome_desconhecido"
            forma = {"id": fid, "nome": nome, "largura": int(msg.get("largura", 0) or 0),
                     "altura": int(msg.get("altura", 0) or 0),
                     "hotspot_x": int(msg.get("hotspot_x", 0) or 0),
                     "hotspot_y": int(msg.get("hotspot_y", 0) or 0), "dados_hex": ""}
            return forma, ""
        largura, altura = msg.get("largura"), msg.get("altura")
        if not _inteiro(largura) or not _inteiro(altura):
            return None, "forma_dimensao_invalida"
        if not (1 <= largura <= _TETO_DIMENSAO and 1 <= altura <= _TETO_DIMENSAO):
            return None, "forma_dimensao_fora_da_faixa"
        hx, hy = msg.get("hotspot_x", 0), msg.get("hotspot_y", 0)
        if not _inteiro(hx) or not _inteiro(hy) or not (0 <= hx < largura and 0 <= hy < altura):
            return None, "hotspot_fora_da_forma"
        dados = msg.get("dados_hex", "")
        if not isinstance(dados, str) or not re.fullmatch(r"([0-9a-fA-F]{2})*", dados or ""):
            return None, "forma_dados_invalidos"
        esperado = largura * altura * 4 * 2
        if len(dados) != esperado:
            return None, "forma_dados_tamanho_errado"
        return {"id": fid, "nome": None, "largura": largura, "altura": altura,
                "hotspot_x": hx, "hotspot_y": hy, "dados_hex": dados.lower()}, ""

    # -- mensagens -----------------------------------------------------
    def tratar(self, msg) -> dict:
        """Recebe uma mensagem de cursor e devolve o evento pra interface."""
        if not isinstance(msg, dict) or _tem_cara_de_segredo(msg):
            self.ignoradas += 1
            return {"ok": False, "motivo": "mensagem_invalida"}
        tipo = msg.get("tipo")
        if tipo == "cursor_forma":
            forma, motivo = self._validar_forma(msg)
            if forma is None:
                self.ignoradas += 1
                return {"ok": False, "motivo": motivo}
            self._cache[forma["id"]] = forma
            self._cache.move_to_end(forma["id"])
            while len(self._cache) > self._limite:
                removido, _ = self._cache.popitem(last=False)
                if removido == forma["id"]:
                    pass
            self._forma_atual = forma["id"]
            self.formas_recebidas += 1
            return {"ok": True, "evento": "forma", **self.visao()}
        if tipo == "cursor_usar":
            fid = msg.get("id")
            if fid not in self._cache:
                self.ignoradas += 1
                return {"ok": False, "motivo": "forma_nao_guardada"}
            self._cache.move_to_end(fid)
            self._forma_atual = fid
            return {"ok": True, "evento": "forma", **self.visao()}
        if tipo == "cursor_posicao":
            x, y = msg.get("x"), msg.get("y")
            seq = msg.get("sequencia", self._sequencia + 1)
            if not _inteiro(x) or not _inteiro(y) or x < 0 or y < 0:
                self.ignoradas += 1
                return {"ok": False, "motivo": "posicao_invalida"}
            if not _inteiro(seq) or seq <= self._sequencia:
                self.ignoradas += 1
                return {"ok": False, "motivo": "posicao_atrasada"}
            monitor = msg.get("monitor", self._monitor)
            if not _inteiro(monitor) or monitor < 0:
                self.ignoradas += 1
                return {"ok": False, "motivo": "monitor_invalido"}
            self._x, self._y, self._monitor, self._sequencia = x, y, monitor, seq
            if isinstance(msg.get("visivel"), bool):
                self._visivel = msg["visivel"]
            return {"ok": True, "evento": "posicao", **self.visao()}
        if tipo == "cursor_visivel":
            if not isinstance(msg.get("visivel"), bool):
                self.ignoradas += 1
                return {"ok": False, "motivo": "visibilidade_invalida"}
            self._visivel = msg["visivel"]
            return {"ok": True, "evento": "visibilidade", **self.visao()}
        self.ignoradas += 1
        return {"ok": False, "motivo": "tipo_desconhecido"}

    def ao_trocar_monitor(self, monitor: int, largura: int, altura: int) -> dict:
        """Posicao reenviada no referencial do novo monitor (ESPEC-03 sec. 8)."""
        if not _inteiro(monitor) or monitor < 0:
            raise ValueError("monitor invalido")
        if not _inteiro(largura) or not _inteiro(altura) or largura < 1 or altura < 1:
            raise ValueError("geometria do monitor invalida")
        self._monitor = monitor
        self._x = min(self._x, largura - 1)
        self._y = min(self._y, altura - 1)
        return {"ok": True, "evento": "posicao", **self.visao()}

    def forma_atual(self):
        if self._forma_atual is None:
            return None
        forma = self._cache.get(self._forma_atual)
        return dict(forma) if forma else None

    def visao(self) -> dict:
        return {"forma_id": self._forma_atual, "x": self._x, "y": self._y,
                "monitor": self._monitor, "visivel": self._visivel,
                "sequencia": self._sequencia, "formas_guardadas": len(self._cache)}

    def como_callback(self):
        def _cb(msg):
            return self.tratar(msg)
        return _cb
