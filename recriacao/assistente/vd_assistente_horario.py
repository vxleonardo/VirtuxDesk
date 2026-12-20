# Virtux Desk - recriacao do assistente: janela de horario permitido (original)
# Politica local de quando o assistente pode ser usado na maquina do
# prestador: janelas por dia da semana e faixa de hora, no espirito da
# opcao de horario do acesso condicional (TeamViewer Tensor). Fora da
# janela o painel recusa o pedido com motivo simples; janela que cruza
# a meia-noite vale. A politica fica no diretorio de dados do usuario,
# fora do repositorio, e o modulo nunca le a chave de API.
from __future__ import annotations

import json
import re
from datetime import datetime, time, timedelta
from pathlib import Path

_ARQUIVO = "assistente-horario.json"
_MAX_JANELAS = 10
_HORA_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
_DIAS_TODOS = list(range(7))  # 0 = segunda ... 6 = domingo


def _agora_padrao() -> datetime:
    return datetime.now()


def _parse_hora(texto):
    if not isinstance(texto, str):
        return None
    m = _HORA_RE.match(texto.strip())
    if not m:
        return None
    return time(int(m.group(1)), int(m.group(2)))


def _hora_valida(texto) -> bool:
    return _parse_hora(texto) is not None


def _dias_validos(dias) -> bool:
    return (
        isinstance(dias, list)
        and len(dias) > 0
        and all(isinstance(d, int) and not isinstance(d, bool) and 0 <= d <= 6 for d in dias)
    )


class HorarioAssistente:
    """Janelas de horario em que o assistente pode ser usado."""

    def __init__(self, diretorio_dados, agora=None):
        self._dir = Path(diretorio_dados)
        self._caminho = self._dir / _ARQUIVO
        self._agora = agora or _agora_padrao
        self._ligada = False
        self._janelas = []
        self._carregar()

    # ---------- persistencia ----------
    def _carregar(self) -> None:
        try:
            bruto = json.loads(self._caminho.read_text(encoding="utf-8"))
        except Exception:
            return
        if not isinstance(bruto, dict):
            return
        if isinstance(bruto.get("ligada"), bool):
            self._ligada = bruto["ligada"]
        janelas = bruto.get("janelas")
        if isinstance(janelas, list):
            for j in janelas[:_MAX_JANELAS]:
                limpa = self._janela_limpa(j)
                if limpa is not None:
                    self._janelas.append(limpa)

    def _salvar(self) -> None:
        self._dir.mkdir(parents=True, exist_ok=True)
        self._caminho.write_text(
            json.dumps(
                {"ligada": self._ligada, "janelas": self._janelas},
                ensure_ascii=False,
                indent=1,
            ),
            encoding="utf-8",
        )

    # ---------- janelas ----------
    @staticmethod
    def _janela_limpa(janela):
        if not isinstance(janela, dict):
            return None
        dias = janela.get("dias")
        inicio = janela.get("inicio")
        fim = janela.get("fim")
        if not _dias_validos(dias):
            return None
        if not _hora_valida(inicio) or not _hora_valida(fim):
            return None
        if _parse_hora(inicio) == _parse_hora(fim):
            return None
        return {"dias": sorted(set(int(d) for d in dias)),
                "inicio": inicio.strip(), "fim": fim.strip()}

    def janelas(self):
        return [dict(j, dias=list(j["dias"])) for j in self._janelas]

    def adicionar_janela(self, dias, inicio, fim):
        """Adiciona uma janela. Dias: 0=segunda ... 6=domingo."""
        limpa = self._janela_limpa({"dias": dias, "inicio": inicio, "fim": fim})
        if limpa is None:
            return False, "Janela invalida: confira os dias e os horarios (HH:MM, inicio diferente do fim)."
        if len(self._janelas) >= _MAX_JANELAS:
            return False, f"Limite de {_MAX_JANELAS} janelas atingido."
        if limpa in self._janelas:
            return False, "Essa janela ja existe."
        self._janelas.append(limpa)
        self._salvar()
        return True, ""

    def remover_janela(self, indice):
        if not isinstance(indice, int) or isinstance(indice, bool):
            return False, "Janela nao encontrada."
        if indice < 0 or indice >= len(self._janelas):
            return False, "Janela nao encontrada."
        del self._janelas[indice]
        self._salvar()
        return True, ""

    def limpar_janelas(self):
        self._janelas = []
        self._salvar()
        return True, ""

    # ---------- politica ----------
    def ligada(self) -> bool:
        return self._ligada

    def definir_ligada(self, ligada):
        if not isinstance(ligada, bool):
            return False, "Valor invalido pra ligar ou desligar a janela de horario."
        if ligada and not self._janelas:
            return False, "Adicione pelo menos uma janela antes de ligar."
        self._ligada = ligada
        self._salvar()
        return True, ""

    # ---------- consulta ----------
    @staticmethod
    def _dentro(janela, momento: datetime) -> bool:
        inicio = _parse_hora(janela["inicio"])
        fim = _parse_hora(janela["fim"])
        atual = momento.time().replace(second=0, microsecond=0)
        hoje = momento.weekday()
        ontem = (hoje - 1) % 7
        if inicio < fim:
            return hoje in janela["dias"] and inicio <= atual < fim
        # janela cruza a meia-noite: comeca num dia e termina no seguinte
        if hoje in janela["dias"] and atual >= inicio:
            return True
        return ontem in janela["dias"] and atual < fim

    def pode_usar(self, momento=None):
        """So consulta: (True, '') dentro, (False, motivo) fora."""
        if not self._ligada:
            return True, ""
        m = momento or self._agora()
        if any(self._dentro(j, m) for j in self._janelas):
            return True, ""
        return False, "Fora da janela de horario permitida pro assistente."

    def proximo_inicio(self, momento=None):
        """Proximo comeco de janela a partir do momento, ou None."""
        if not self._ligada or not self._janelas:
            return None
        m = (momento or self._agora()).replace(second=0, microsecond=0)
        melhor = None
        for delta in range(0, 8):
            dia = m + timedelta(days=delta)
            for j in self._janelas:
                if dia.weekday() not in j["dias"]:
                    continue
                ini = _parse_hora(j["inicio"])
                candidato = datetime.combine(dia.date(), ini)
                if candidato > m and (melhor is None or candidato < melhor):
                    melhor = candidato
        return melhor

    # ---------- visoes ----------
    def resumo(self) -> dict:
        ok, motivo = self.pode_usar()
        prox = self.proximo_inicio()
        return {
            "ligada": self._ligada,
            "janelas": len(self._janelas),
            "pode_usar_agora": ok,
            "motivo": motivo,
            "proximo_inicio": prox.isoformat(timespec="minutes") if prox else None,
        }

    def texto_simples(self) -> str:
        r = self.resumo()
        if not self._ligada:
            return "Janela de horario do assistente: desligada (uso livre)."
        estado = "dentro do horario agora" if r["pode_usar_agora"] else "fora do horario agora"
        prox = f" Proxima janela: {r['proximo_inicio']}." if r["proximo_inicio"] and not r["pode_usar_agora"] else ""
        return (f"Janela de horario do assistente: ligada, "
                f"{r['janelas']} janela(s), {estado}.{prox}")
