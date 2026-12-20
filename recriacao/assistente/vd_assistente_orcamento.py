# Virtux Desk - recriacao do assistente: orcamento de creditos (original)
# Planos de IA de suporte cobram por sessao atendida com credito mensal
# (ex.: pacotes mensais de creditos de IA, um credito por sessao). Aqui
# o prestador define o proprio teto local: quantos creditos por mes e
# quantos creditos cada sessao com assistente custa. O uso fica no
# diretorio de dados do usuario, fora do repositorio, vira sozinho na
# troca do mes e cada sessao conta uma unica vez. O modulo so decide e
# registra: nunca chama o provedor e nunca le a chave de API.
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

_ARQUIVO = "assistente-orcamento.json"
_TETO_MIN = 0
_TETO_MAX = 10000
_TETO_PADRAO = 100
_CUSTO_MIN = 1
_CUSTO_MAX = 100
_CUSTO_PADRAO = 1
_ALERTA_PCT = 80
_SEGREDO_RE = re.compile(
    r"(sk-[A-Za-z0-9_\-]{8,}|api[_ ]?key|senha\s*[:=]|password\s*[:=]|"
    r"token\s*[:=]|bearer\s+[A-Za-z0-9._\-]{8,}|[A-Fa-f0-9]{32,})",
    re.IGNORECASE,
)


def _parece_segredo(texto) -> bool:
    return isinstance(texto, str) and bool(_SEGREDO_RE.search(texto))


def _mes_de(hoje) -> str:
    return f"{hoje.year:04d}-{hoje.month:02d}"


class OrcamentoAssistente:
    """Teto mensal de creditos do assistente, local do prestador."""

    def __init__(self, diretorio_dados, hoje=None):
        self._dir = Path(diretorio_dados)
        self._caminho = self._dir / _ARQUIVO
        self._hoje = hoje or date.today
        self._teto_mensal = _TETO_PADRAO
        self._custo_por_sessao = _CUSTO_PADRAO
        self._mes = _mes_de(self._hoje())
        self._usados = 0
        self._sessoes = []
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
        teto = bruto.get("teto_mensal")
        if isinstance(teto, int) and _TETO_MIN <= teto <= _TETO_MAX:
            self._teto_mensal = teto
        custo = bruto.get("custo_por_sessao")
        if isinstance(custo, int) and _CUSTO_MIN <= custo <= _CUSTO_MAX:
            self._custo_por_sessao = custo
        if bruto.get("mes") == self._mes:
            usados = bruto.get("usados")
            if isinstance(usados, int) and usados >= 0:
                self._usados = usados
            sessoes = bruto.get("sessoes")
            if isinstance(sessoes, list):
                self._sessoes = [s for s in sessoes
                                  if isinstance(s, str) and not _parece_segredo(s)]

    def _salvar(self):
        self._dir.mkdir(parents=True, exist_ok=True)
        dados = {
            "teto_mensal": self._teto_mensal,
            "custo_por_sessao": self._custo_por_sessao,
            "mes": self._mes,
            "usados": self._usados,
            "sessoes": list(self._sessoes),
        }
        texto = json.dumps(dados, ensure_ascii=False, indent=2)
        if _parece_segredo(texto):
            raise ValueError("orcamento com cara de segredo nao grava")
        tmp = self._caminho.with_suffix(".tmp")
        tmp.write_text(texto, encoding="utf-8")
        tmp.replace(self._caminho)

    def _virar_mes_se_preciso(self):
        mes = _mes_de(self._hoje())
        if mes != self._mes:
            self._mes = mes
            self._usados = 0
            self._sessoes = []
            self._salvar()

    def definir(self, teto_mensal=None, custo_por_sessao=None):
        self._virar_mes_se_preciso()
        if teto_mensal is not None:
            if not isinstance(teto_mensal, int) or not (
                    _TETO_MIN <= teto_mensal <= _TETO_MAX):
                raise ValueError("teto mensal deve ficar entre 0 e 10000 (0 = sem limite)")
            self._teto_mensal = teto_mensal
        if custo_por_sessao is not None:
            if not isinstance(custo_por_sessao, int) or not (
                    _CUSTO_MIN <= custo_por_sessao <= _CUSTO_MAX):
                raise ValueError("custo por sessao deve ficar entre 1 e 100")
            self._custo_por_sessao = custo_por_sessao
        self._salvar()
        return self.visao()

    def pode_usar(self, sessao):
        """So consulta: devolve (pode, motivo simples)."""
        self._virar_mes_se_preciso()
        if _parece_segredo(sessao):
            return False, "sessao com cara de segredo"
        if sessao in self._sessoes:
            return True, "sessao ja contada neste mes"
        if self._teto_mensal == 0:
            return True, "ok"
        if self._usados + self._custo_por_sessao > self._teto_mensal:
            return False, "teto de creditos do mes atingido"
        return True, "ok"

    def registrar_uso(self, sessao):
        pode, motivo = self.pode_usar(sessao)
        if not pode:
            return {"ok": False, "motivo": motivo}
        if sessao in self._sessoes:
            return {"ok": True, "motivo": "ja contado", "usados": self._usados,
                    "restantes": self._restantes()}
        self._sessoes.append(sessao)
        self._usados += self._custo_por_sessao
        self._salvar()
        return {"ok": True, "motivo": "ok", "usados": self._usados,
                "restantes": self._restantes()}

    def _restantes(self):
        if self._teto_mensal == 0:
            return None
        return max(0, self._teto_mensal - self._usados)

    def visao(self):
        self._virar_mes_se_preciso()
        restantes = self._restantes()
        alerta = (self._teto_mensal > 0
                  and self._usados * 100 >= self._teto_mensal * _ALERTA_PCT)
        return {
            "teto_mensal": self._teto_mensal,
            "custo_por_sessao": self._custo_por_sessao,
            "mes": self._mes,
            "usados": self._usados,
            "restantes": restantes,
            "sessoes_no_mes": len(self._sessoes),
            "perto_do_teto": bool(alerta),
            "sem_limite": self._teto_mensal == 0,
        }

    def resumo(self):
        return {"orcamento": self.visao()}

    def texto_simples(self):
        v = self.visao()
        if v["sem_limite"]:
            return (f"Creditos do assistente: sem teto mensal, "
                    f"{v['usados']} usados em {v['mes']} "
                    f"({v['sessoes_no_mes']} sessoes).")
        return (f"Creditos do assistente: {v['usados']} de "
                f"{v['teto_mensal']} no mes {v['mes']}, "
                f"restam {v['restantes']}, "
                f"custo {v['custo_por_sessao']} por sessao.")
