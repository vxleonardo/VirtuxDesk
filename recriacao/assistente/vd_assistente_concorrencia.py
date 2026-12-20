# Virtux Desk - recriacao do assistente: trava de sessoes simultaneas (original)
# AnyDesk e TeamViewer tratam sessao simultanea como recurso contado:
# os planos de entrada incluem uma unica conexao ativa por vez e as
# demais so entram com canal extra (rustdesk.com/blog, comparativo de
# MSPs; spotsaas, planos 2026). Pro assistente do prestador a regra e
# ainda mais simples: ele ve uma tela e age numa sessao por vez, entao
# duas sessoes com assistente ao mesmo tempo na mesma maquina viram
# confusao de foco e de confirmacao. Aqui isso vira trava local: no
# maximo N sessoes com assistente (padrao 1), cada uma com dono,
# inicio e batimento; batimento vencido libera a vaga sozinha, e
# liberar e sempre do dono. O estado fica no diretorio de dados do
# usuario, fora do repositorio, e o modulo nunca le a chave de API.
from __future__ import annotations

import json
import re
import time
from pathlib import Path

_ARQUIVO = "assistente-concorrencia.json"
_MIN_MAX, _MAX_MAX, _PADRAO_MAX = 1, 4, 1
_MIN_BATIMENTO_S, _MAX_BATIMENTO_S, _PADRAO_BATIMENTO_S = 30, 600, 120
_SEGREDO_RE = re.compile(
    r"(sk-[A-Za-z0-9_\-]{8,}|api[_ ]?key|senha\s*[:=]|password\s*[:=]|"
    r"token\s*[:=]|bearer\s+[A-Za-z0-9._\-]{8,})",
    re.IGNORECASE,
)


def _parece_segredo(texto) -> bool:
    return isinstance(texto, str) and bool(_SEGREDO_RE.search(texto))


def _inteiro(valor, minimo, maximo):
    return (isinstance(valor, int) and not isinstance(valor, bool)
            and minimo <= valor <= maximo)


def _id_valido(valor) -> bool:
    return (isinstance(valor, str) and 1 <= len(valor.strip()) <= 80
            and not _parece_segredo(valor))


class ConcorrenciaAssistente:
    """Trava local de sessoes simultaneas do assistente, por dono e batimento."""

    def __init__(self, diretorio_dados, agora=None):
        self._dir = Path(diretorio_dados)
        self._caminho = self._dir / _ARQUIVO
        self._agora = agora or time.time
        self._ligado = True
        self._max_simultaneas = _PADRAO_MAX
        self._batimento_s = _PADRAO_BATIMENTO_S
        self._ativas = {}  # sessao_id -> {"aparelho","inicio","batimento"}
        self._totais = {"adquiridas": 0, "recusadas": 0,
                        "liberadas": 0, "assumidas_apos_expiracao": 0}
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
        if isinstance(bruto.get("ligado"), bool):
            self._ligado = bruto["ligado"]
        if _inteiro(bruto.get("max_simultaneas"), _MIN_MAX, _MAX_MAX):
            self._max_simultaneas = bruto["max_simultaneas"]
        if _inteiro(bruto.get("batimento_s"), _MIN_BATIMENTO_S, _MAX_BATIMENTO_S):
            self._batimento_s = bruto["batimento_s"]
        ativas = bruto.get("ativas")
        if isinstance(ativas, dict):
            for sid, reg in ativas.items():
                if not _id_valido(sid) or not isinstance(reg, dict):
                    continue
                ini, bat = reg.get("inicio"), reg.get("batimento")
                apa = reg.get("aparelho")
                if (isinstance(ini, (int, float)) and not isinstance(ini, bool)
                        and isinstance(bat, (int, float))
                        and not isinstance(bat, bool)
                        and isinstance(apa, str) and not _parece_segredo(apa)):
                    self._ativas[sid.strip()] = {
                        "aparelho": apa[:80], "inicio": float(ini),
                        "batimento": float(bat)}
        tot = bruto.get("totais")
        if isinstance(tot, dict):
            for nome in self._totais:
                v = tot.get(nome)
                if isinstance(v, int) and not isinstance(v, bool) and v >= 0:
                    self._totais[nome] = v

    def _salvar(self):
        self._dir.mkdir(parents=True, exist_ok=True)
        dados = {"ligado": self._ligado,
                 "max_simultaneas": self._max_simultaneas,
                 "batimento_s": self._batimento_s,
                 "ativas": {k: dict(v) for k, v in self._ativas.items()},
                 "totais": dict(self._totais)}
        tmp = self._caminho.with_suffix(".tmp")
        tmp.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self._caminho)

    def _expiradas(self, agora):
        return [sid for sid, reg in self._ativas.items()
                if agora - reg["batimento"] > self._batimento_s]

    def _purgar_expiradas(self, agora):
        vencidas = self._expiradas(agora)
        for sid in vencidas:
            del self._ativas[sid]
        return vencidas

    def configurar(self, ligado=None, max_simultaneas=None, batimento_s=None):
        """Troca a politica com validacao; nada muda se algo vier fora da faixa."""
        if ligado is not None and not isinstance(ligado, bool):
            return {"ok": False, "motivo_recusa": "ligado_invalido"}
        if max_simultaneas is not None and not _inteiro(
                max_simultaneas, _MIN_MAX, _MAX_MAX):
            return {"ok": False, "motivo_recusa": "max_fora_da_faixa"}
        if batimento_s is not None and not _inteiro(
                batimento_s, _MIN_BATIMENTO_S, _MAX_BATIMENTO_S):
            return {"ok": False, "motivo_recusa": "batimento_fora_da_faixa"}
        if ligado is not None:
            self._ligado = ligado
        if max_simultaneas is not None:
            self._max_simultaneas = max_simultaneas
        if batimento_s is not None:
            self._batimento_s = batimento_s
        self._salvar()
        return {"ok": True}

    def pode_iniciar(self, sessao_id):
        """So consulta: diz se a sessao poderia pegar uma vaga agora."""
        if not _id_valido(sessao_id):
            return {"pode": False, "motivo_recusa": "sessao_invalida"}
        if not self._ligado:
            return {"pode": True, "motivo_recusa": None}
        sid = sessao_id.strip()
        if sid in self._ativas:
            return {"pode": True, "motivo_recusa": None}
        agora = float(self._agora())
        livres = self._max_simultaneas - (
            len(self._ativas) - len(self._expiradas(agora)))
        if livres > 0:
            return {"pode": True, "motivo_recusa": None}
        return {"pode": False, "motivo_recusa": "limite_de_sessoes"}

    def adquirir(self, sessao_id, aparelho=""):
        """Pega a vaga da sessao; a mesma sessao so renova o batimento."""
        if not _id_valido(sessao_id):
            return {"ok": False, "motivo_recusa": "sessao_invalida"}
        if not isinstance(aparelho, str) or _parece_segredo(aparelho):
            return {"ok": False, "motivo_recusa": "aparelho_invalido"}
        sid = sessao_id.strip()
        agora = float(self._agora())
        if sid in self._ativas:
            self._ativas[sid]["batimento"] = agora
            if aparelho.strip():
                self._ativas[sid]["aparelho"] = aparelho.strip()[:80]
            self._salvar()
            return {"ok": True, "renovada": True}
        if self._ligado:
            vencidas = self._purgar_expiradas(agora)
            if len(self._ativas) >= self._max_simultaneas:
                self._totais["recusadas"] += 1
                self._salvar()
                return {"ok": False, "motivo_recusa": "limite_de_sessoes",
                        "ativas": sorted(self._ativas)}
            if vencidas:
                self._totais["assumidas_apos_expiracao"] += len(vencidas)
        self._ativas[sid] = {"aparelho": aparelho.strip()[:80],
                             "inicio": agora, "batimento": agora}
        self._totais["adquiridas"] += 1
        self._salvar()
        return {"ok": True, "renovada": False}

    def batimento(self, sessao_id):
        """Renova o batimento do dono; sessao sem vaga nao ganha uma aqui."""
        if not _id_valido(sessao_id):
            return {"ok": False, "motivo_recusa": "sessao_invalida"}
        sid = sessao_id.strip()
        if sid not in self._ativas:
            return {"ok": False, "motivo_recusa": "sem_vaga"}
        self._ativas[sid]["batimento"] = float(self._agora())
        self._salvar()
        return {"ok": True}

    def liberar(self, sessao_id):
        """Solta a vaga; liberar sessao sem vaga e recusado, nunca de outro."""
        if not _id_valido(sessao_id):
            return {"ok": False, "motivo_recusa": "sessao_invalida"}
        sid = sessao_id.strip()
        if sid not in self._ativas:
            return {"ok": False, "motivo_recusa": "sem_vaga"}
        del self._ativas[sid]
        self._totais["liberadas"] += 1
        self._salvar()
        return {"ok": True}

    def estado(self):
        agora = float(self._agora())
        ativas = []
        for sid in sorted(self._ativas):
            reg = self._ativas[sid]
            ativas.append({
                "sessao": sid, "aparelho": reg["aparelho"],
                "inicio": reg["inicio"], "batimento": reg["batimento"],
                "expirada": agora - reg["batimento"] > self._batimento_s})
        return {"ligado": self._ligado,
                "max_simultaneas": self._max_simultaneas,
                "batimento_s": self._batimento_s,
                "ativas": ativas, "totais": dict(self._totais)}

    def resumo(self):
        e = self.estado()
        vivas = sum(1 for a in e["ativas"] if not a["expirada"])
        return {"ligado": e["ligado"], "max_simultaneas": e["max_simultaneas"],
                "ativas_agora": vivas, "totais": e["totais"]}

    def texto(self):
        r = self.resumo()
        return "\n".join([
            f"Sessoes simultaneas do assistente: "
            f"{'travadas' if r['ligado'] else 'sem trava'}",
            f"Maximo ao mesmo tempo: {r['max_simultaneas']}",
            f"Ativas agora: {r['ativas_agora']}",
        ])
