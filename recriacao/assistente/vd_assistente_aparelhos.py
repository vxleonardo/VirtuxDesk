# Virtux Desk - recriacao do assistente: lista de aparelhos (original)
# O TeamViewer organiza o acesso por aparelho com lista de bloqueio e
# lista de permissao (teamviewer.com, Block and allowlist): quem esta
# bloqueado nao conecta, e no modo so permitidos so quem esta na lista
# entra. Pro assistente do prestador a mesma ideia vale por aparelho
# atendido: ele pode agir nos aparelhos comuns, nunca num aparelho
# bloqueado, e no modo restrito so nos aparelhos permitidos. A lista
# fica no diretorio de dados do usuario, fora do repositorio, a
# decisao `pode_agir()` so consulta, bloqueio vence permissao, e o
# modulo nunca le a chave de API nem chama o provedor.
from __future__ import annotations

import json
import re
import time
from pathlib import Path

_ARQUIVO = "assistente-aparelhos.json"
_MODOS = ("bloqueados", "permitidos")
_PADRAO_MODO = "bloqueados"
_MAX_ITENS = 200
_SEGREDO_RE = re.compile(
    r"(sk-[A-Za-z0-9_\-]{8,}|api[_ ]?key|senha\s*[:=]|password\s*[:=]|"
    r"token\s*[:=]|bearer\s+[A-Za-z0-9._\-]{8,})",
    re.IGNORECASE,
)
_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._\-]{0,79}$")


def _parece_segredo(texto) -> bool:
    return isinstance(texto, str) and bool(_SEGREDO_RE.search(texto))


def _id_valido(valor) -> bool:
    return (isinstance(valor, str) and bool(_ID_RE.match(valor.strip()))
            and not _parece_segredo(valor))


def _texto_valido(valor, teto=120) -> bool:
    return (isinstance(valor, str) and len(valor.strip()) <= teto
            and not _parece_segredo(valor))


class AparelhosAssistente:
    """Lista local de aparelhos bloqueados e permitidos pro assistente."""

    def __init__(self, diretorio_dados, agora=None):
        self._dir = Path(diretorio_dados)
        self._caminho = self._dir / _ARQUIVO
        self._agora = agora or time.time
        self._modo = _PADRAO_MODO
        self._bloqueados = {}   # id -> {"motivo", "desde"}
        self._permitidos = {}   # id -> {"rotulo", "desde"}
        self._totais = {"bloqueios": 0, "permissoes": 0, "remocoes": 0,
                        "consultas_negadas": 0}
        self._carregar()

    def _carregar(self):
        try:
            bruto = json.loads(self._caminho.read_text(encoding="utf-8"))
        except Exception:
            return
        if not isinstance(bruto, dict):
            return
        if any(k in bruto for k in ("api_key", "chave", "senha", "token")):
            return
        if bruto.get("modo") in _MODOS:
            self._modo = bruto["modo"]
        for nome, destino, campo in (
                ("bloqueados", self._bloqueados, "motivo"),
                ("permitidos", self._permitidos, "rotulo")):
            itens = bruto.get(nome)
            if isinstance(itens, dict):
                for aid, reg in itens.items():
                    if not _id_valido(aid) or not isinstance(reg, dict):
                        continue
                    texto = reg.get(campo, "")
                    desde = reg.get("desde")
                    if not _texto_valido(texto if isinstance(texto, str) else ""):
                        continue
                    if not (isinstance(desde, (int, float))
                            and not isinstance(desde, bool)):
                        desde = 0.0
                    destino[aid.strip()] = {campo: str(texto)[:120],
                                            "desde": float(desde)}
        tot = bruto.get("totais")
        if isinstance(tot, dict):
            for nome in self._totais:
                v = tot.get(nome)
                if isinstance(v, int) and not isinstance(v, bool) and v >= 0:
                    self._totais[nome] = v

    def _salvar(self):
        self._dir.mkdir(parents=True, exist_ok=True)
        dados = {"modo": self._modo,
                 "bloqueados": {k: dict(v) for k, v in self._bloqueados.items()},
                 "permitidos": {k: dict(v) for k, v in self._permitidos.items()},
                 "totais": dict(self._totais)}
        tmp = self._caminho.with_suffix(".tmp")
        tmp.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
        try:
            tmp.chmod(0o600)
        except Exception:
            pass
        tmp.replace(self._caminho)

    def configurar(self, modo=None):
        """Troca o modo: 'bloqueados' (padrao) ou 'permitidos' (so a lista)."""
        if modo is not None and modo not in _MODOS:
            return {"ok": False, "motivo_recusa": "modo_invalido"}
        if modo is not None:
            self._modo = modo
            self._salvar()
        return {"ok": True, "modo": self._modo}

    def bloquear(self, aparelho, motivo=""):
        if not _id_valido(aparelho):
            return {"ok": False, "motivo_recusa": "aparelho_invalido"}
        if not _texto_valido(motivo):
            return {"ok": False, "motivo_recusa": "motivo_invalido"}
        aid = aparelho.strip()
        if aid not in self._bloqueados and len(self._bloqueados) >= _MAX_ITENS:
            return {"ok": False, "motivo_recusa": "lista_cheia"}
        self._bloqueados[aid] = {"motivo": motivo.strip(),
                                 "desde": float(self._agora())}
        self._totais["bloqueios"] += 1
        self._salvar()
        return {"ok": True, "aparelho": aid, "bloqueado": True}

    def permitir(self, aparelho, rotulo=""):
        if not _id_valido(aparelho):
            return {"ok": False, "motivo_recusa": "aparelho_invalido"}
        if not _texto_valido(rotulo):
            return {"ok": False, "motivo_recusa": "rotulo_invalido"}
        aid = aparelho.strip()
        if aid not in self._permitidos and len(self._permitidos) >= _MAX_ITENS:
            return {"ok": False, "motivo_recusa": "lista_cheia"}
        self._permitidos[aid] = {"rotulo": rotulo.strip(),
                                 "desde": float(self._agora())}
        self._totais["permissoes"] += 1
        self._salvar()
        return {"ok": True, "aparelho": aid, "permitido": True}

    def remover(self, aparelho):
        """Tira o aparelho das duas listas; remover quem nao esta e ok."""
        if not _id_valido(aparelho):
            return {"ok": False, "motivo_recusa": "aparelho_invalido"}
        aid = aparelho.strip()
        saiu = False
        for lista in (self._bloqueados, self._permitidos):
            if aid in lista:
                del lista[aid]
                saiu = True
        if saiu:
            self._totais["remocoes"] += 1
            self._salvar()
        return {"ok": True, "aparelho": aid, "removido": saiu}

    def pode_agir(self, aparelho):
        """So consulta: bloqueio vence, e no modo permitidos so a lista entra."""
        if not _id_valido(aparelho):
            return {"pode": False, "motivo": "aparelho_invalido"}
        aid = aparelho.strip()
        if aid in self._bloqueados:
            self._totais["consultas_negadas"] += 1
            self._salvar()
            return {"pode": False, "motivo": "aparelho_bloqueado",
                    "detalhe": self._bloqueados[aid].get("motivo", "")}
        if self._modo == "permitidos" and aid not in self._permitidos:
            self._totais["consultas_negadas"] += 1
            self._salvar()
            return {"pode": False, "motivo": "fora_da_lista_permitidos"}
        return {"pode": True, "motivo": "liberado"}

    def estado(self):
        return {"modo": self._modo,
                "bloqueados": sorted(self._bloqueados),
                "permitidos": sorted(self._permitidos),
                "total_bloqueados": len(self._bloqueados),
                "total_permitidos": len(self._permitidos),
                "totais": dict(self._totais)}

    def visao(self):
        e = self.estado()
        if e["modo"] == "permitidos":
            resumo = ("Modo restrito: o assistente so age nos aparelhos "
                      "permitidos.")
        else:
            resumo = ("Modo aberto: o assistente age em qualquer aparelho, "
                      "menos nos bloqueados.")
        return {"modo": e["modo"], "resumo": resumo,
                "bloqueados": e["total_bloqueados"],
                "permitidos": e["total_permitidos"]}
