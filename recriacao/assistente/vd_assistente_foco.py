# Virtux Desk - recriacao do assistente: foco da sessao (original)
# O TeamViewer Tia Troubleshooting (teamviewer.com, set/2026) trabalha
# a partir do problema declarado da sessao: investiga aquela causa,
# propoe a correcao daquele caso e valida aquele resultado, com o
# especialista aprovando. Pro assistente do prestador a mesma ideia
# vira trava local: cada sessao nasce com um objetivo declarado, os
# pedidos precisam caber nos termos desse objetivo, e sair do foco
# exige ampliar o foco de forma explicita. Sem foco definido, nada
# entra (falha fechada). O estado fica no diretorio de dados do
# usuario, fora do repositorio, e o modulo nunca le a chave de API
# nem chama o provedor.
from __future__ import annotations

import json
import re
import time
import unicodedata
from pathlib import Path

_ARQUIVO = "assistente-foco.json"
_MAX_SESSOES = 20
_MAX_TERMOS = 12
_OBJ_MIN, _OBJ_MAX = 10, 300
_SEGREDO_RE = re.compile(
    r"(sk-[A-Za-z0-9_\-]{8,}|api[_ ]?key|senha\s*[:=]|password\s*[:=]|"
    r"token\s*[:=]|bearer\s+[A-Za-z0-9._\-]{8,})",
    re.IGNORECASE,
)
_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._\-]{0,79}$")
_TERMO_RE = re.compile(r"^[^\s][^,;]{1,39}$")


def _parece_segredo(texto) -> bool:
    return isinstance(texto, str) and bool(_SEGREDO_RE.search(texto))


def _norm(texto: str) -> str:
    s = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def _id_valido(v) -> bool:
    return isinstance(v, str) and bool(_ID_RE.match(v.strip())) and not _parece_segredo(v)


def _termo_valido(v) -> bool:
    return (isinstance(v, str) and bool(_TERMO_RE.match(v.strip()))
            and not _parece_segredo(v))


class FocoAssistente:
    """Objetivo declarado por sessao: pedido fora do foco nao entra."""

    def __init__(self, diretorio_dados, agora=None):
        self._dir = Path(diretorio_dados)
        self._caminho = self._dir / _ARQUIVO
        self._agora = agora or time.time
        self._sessoes = {}  # sessao -> {"objetivo","termos","desde","ampliacoes"}
        self._totais = {"definidos": 0, "ampliados": 0, "dentro": 0,
                        "fora": 0, "encerrados": 0}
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
        itens = bruto.get("sessoes")
        if isinstance(itens, dict):
            for sid, reg in itens.items():
                if not _id_valido(sid) or not isinstance(reg, dict):
                    continue
                obj = reg.get("objetivo")
                termos = reg.get("termos")
                if not (isinstance(obj, str) and _OBJ_MIN <= len(obj.strip()) <= _OBJ_MAX
                        and not _parece_segredo(obj)):
                    continue
                if not (isinstance(termos, list) and termos
                        and all(_termo_valido(t) for t in termos)):
                    continue
                desde = reg.get("desde")
                if not (isinstance(desde, (int, float)) and not isinstance(desde, bool)):
                    desde = 0.0
                amp = reg.get("ampliacoes")
                if not (isinstance(amp, int) and not isinstance(amp, bool) and amp >= 0):
                    amp = 0
                self._sessoes[sid.strip()] = {
                    "objetivo": obj.strip(), "termos": [t.strip() for t in termos[:_MAX_TERMOS]],
                    "desde": float(desde), "ampliacoes": amp}
        tot = bruto.get("totais")
        if isinstance(tot, dict):
            for nome in self._totais:
                v = tot.get(nome)
                if isinstance(v, int) and not isinstance(v, bool) and v >= 0:
                    self._totais[nome] = v

    def _salvar(self):
        self._dir.mkdir(parents=True, exist_ok=True)
        dados = {"sessoes": {k: dict(v) for k, v in self._sessoes.items()},
                 "totais": dict(self._totais)}
        tmp = self._caminho.with_suffix(".tmp")
        tmp.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
        try:
            tmp.chmod(0o600)
        except Exception:
            pass
        tmp.replace(self._caminho)

    def definir(self, sessao, objetivo, termos):
        if not _id_valido(sessao):
            return {"ok": False, "motivo_recusa": "sessao_invalida"}
        if not (isinstance(objetivo, str) and _OBJ_MIN <= len(objetivo.strip()) <= _OBJ_MAX
                and not _parece_segredo(objetivo)):
            return {"ok": False, "motivo_recusa": "objetivo_invalido"}
        if not (isinstance(termos, (list, tuple)) and 1 <= len(termos) <= _MAX_TERMOS
                and all(_termo_valido(t) for t in termos)):
            return {"ok": False, "motivo_recusa": "termos_invalidos"}
        sid = sessao.strip()
        if sid not in self._sessoes and len(self._sessoes) >= _MAX_SESSOES:
            return {"ok": False, "motivo_recusa": "limite_de_sessoes"}
        vistos, lista = set(), []
        for t in termos:
            chave = _norm(t.strip())
            if chave not in vistos:
                vistos.add(chave); lista.append(t.strip())
        self._sessoes[sid] = {"objetivo": objetivo.strip(), "termos": lista,
                              "desde": float(self._agora()), "ampliacoes": 0}
        self._totais["definidos"] += 1
        self._salvar()
        return {"ok": True, "sessao": sid, "termos": list(lista)}

    def ampliar(self, sessao, termo):
        if not _id_valido(sessao):
            return {"ok": False, "motivo_recusa": "sessao_invalida"}
        sid = sessao.strip()
        reg = self._sessoes.get(sid)
        if reg is None:
            return {"ok": False, "motivo_recusa": "foco_nao_definido"}
        if not _termo_valido(termo):
            return {"ok": False, "motivo_recusa": "termo_invalido"}
        if _norm(termo.strip()) in {_norm(t) for t in reg["termos"]}:
            return {"ok": True, "sessao": sid, "ja_estava": True}
        if len(reg["termos"]) >= _MAX_TERMOS:
            return {"ok": False, "motivo_recusa": "limite_de_termos"}
        reg["termos"].append(termo.strip()); reg["ampliacoes"] += 1
        self._totais["ampliados"] += 1
        self._salvar()
        return {"ok": True, "sessao": sid, "termos": list(reg["termos"])}

    def pode_pedir(self, sessao, texto):
        """So consulta o encaixe; registrar_pedido() e quem conta."""
        if not _id_valido(sessao):
            return {"pode": False, "motivo": "sessao_invalida"}
        if not (isinstance(texto, str) and texto.strip()) or _parece_segredo(texto):
            return {"pode": False, "motivo": "pedido_invalido"}
        reg = self._sessoes.get(sessao.strip())
        if reg is None:
            return {"pode": False, "motivo": "foco_nao_definido"}
        alvo = _norm(texto)
        for termo in reg["termos"]:
            if _norm(termo) in alvo:
                return {"pode": True, "motivo": "dentro_do_foco", "termo": termo}
        return {"pode": False, "motivo": "fora_do_foco",
                "objetivo": reg["objetivo"]}

    def registrar_pedido(self, sessao, texto):
        r = self.pode_pedir(sessao, texto)
        self._totais["dentro" if r["pode"] else "fora"] += 1
        self._salvar()
        return r

    def encerrar(self, sessao):
        if not _id_valido(sessao):
            return {"ok": False, "motivo_recusa": "sessao_invalida"}
        sid = sessao.strip()
        if sid in self._sessoes:
            del self._sessoes[sid]
            self._totais["encerrados"] += 1
            self._salvar()
            return {"ok": True, "sessao": sid, "encerrado": True}
        return {"ok": True, "sessao": sid, "encerrado": False}

    def estado(self, sessao=None):
        if sessao is not None:
            if not _id_valido(sessao):
                return {"ok": False, "motivo_recusa": "sessao_invalida"}
            reg = self._sessoes.get(sessao.strip())
            if reg is None:
                return {"sessao": sessao.strip(), "tem_foco": False}
            return {"sessao": sessao.strip(), "tem_foco": True,
                    "objetivo": reg["objetivo"], "termos": list(reg["termos"]),
                    "ampliacoes": reg["ampliacoes"]}
        return {"sessoes": sorted(self._sessoes), "totais": dict(self._totais)}

    def visao(self, sessao):
        e = self.estado(sessao)
        if not e.get("tem_foco"):
            return {"tem_foco": False,
                    "resumo": "Sem foco definido: o assistente nao aceita pedidos nesta sessao."}
        return {"tem_foco": True, "objetivo": e["objetivo"],
                "resumo": "Foco desta sessao: " + e["objetivo"]}
