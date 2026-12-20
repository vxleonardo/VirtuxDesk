# Virtux Desk - recriacao do assistente: duracao maxima da sessao (original)
# Ferramentas de suporte remoto tem teto de duracao da sessao
# (TeamViewer: toda sessao encerra em 48 h, e o timeout por
# inatividade e configuravel nas opcoes avancadas). Aqui o teto e
# local do prestador e vale pro assistente: tempo total corrido da
# sessao, com ou sem atividade, aviso antes de vencer e encerramento
# consumido uma unica vez. Diferente da inatividade, que mede o
# silencio: esta mede o relogio desde o inicio. A politica fica no
# diretorio de dados do usuario, fora do repositorio, e o modulo
# nunca le a chave de API.
from __future__ import annotations

import json
import re
import time
from pathlib import Path

_ARQUIVO = "assistente-duracao.json"
_MIN_MIN = 15
_MAX_MIN = 2880
_PADRAO_MIN = 480
_MIN_AVISO = 1
_MAX_AVISO = 60
_PADRAO_AVISO = 10
_MAX_ROTULO = 120
_SEGREDO_RE = re.compile(
    r"(sk-[A-Za-z0-9_\-]{8,}|api[_ ]?key|senha\s*[:=]|password\s*[:=]|"
    r"token\s*[:=]|bearer\s+[A-Za-z0-9._\-]{8,}|[A-Fa-f0-9]{32,})",
    re.IGNORECASE,
)


def _parece_segredo(texto) -> bool:
    return isinstance(texto, str) and bool(_SEGREDO_RE.search(texto))


class DuracaoAssistente:
    """Teto de tempo corrido da sessao do assistente, local."""

    def __init__(self, diretorio_dados, agora=None):
        self._dir = Path(diretorio_dados)
        self._caminho = self._dir / _ARQUIVO
        self._agora = agora or time.time
        self._ligado = True
        self._max_min = _PADRAO_MIN
        self._aviso_min = _PADRAO_AVISO
        self._inicio = 0.0
        self._sessao = ""
        self._encerramento_consumido = False
        self._total_encerradas = 0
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
        mm = bruto.get("max_min")
        if isinstance(mm, int) and not isinstance(mm, bool) and _MIN_MIN <= mm <= _MAX_MIN:
            self._max_min = mm
        av = bruto.get("aviso_min")
        if isinstance(av, int) and not isinstance(av, bool) and _MIN_AVISO <= av <= _MAX_AVISO:
            self._aviso_min = av
        total = bruto.get("total_encerradas")
        if isinstance(total, int) and total >= 0:
            self._total_encerradas = total

    def _salvar(self):
        self._dir.mkdir(parents=True, exist_ok=True)
        dados = {"ligado": self._ligado, "max_min": self._max_min,
                 "aviso_min": self._aviso_min,
                 "total_encerradas": self._total_encerradas}
        tmp = self._caminho.with_suffix(".tmp")
        tmp.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self._caminho)

    def configurar(self, ligado=None, max_min=None, aviso_min=None):
        if ligado is not None and not isinstance(ligado, bool):
            return {"ok": False, "motivo_recusa": "ligado_invalido"}
        if max_min is not None:
            if isinstance(max_min, bool) or not isinstance(max_min, int) \
                    or not (_MIN_MIN <= max_min <= _MAX_MIN):
                return {"ok": False, "motivo_recusa": "max_fora_da_faixa"}
        if aviso_min is not None:
            if isinstance(aviso_min, bool) or not isinstance(aviso_min, int) \
                    or not (_MIN_AVISO <= aviso_min <= _MAX_AVISO):
                return {"ok": False, "motivo_recusa": "aviso_fora_da_faixa"}
            teto = max_min if max_min is not None else self._max_min
            if aviso_min >= teto:
                return {"ok": False, "motivo_recusa": "aviso_maior_que_o_teto"}
        if ligado is not None:
            self._ligado = ligado
        if max_min is not None:
            self._max_min = max_min
        if aviso_min is not None:
            self._aviso_min = aviso_min
        self._salvar()
        return {"ok": True}

    def iniciar_sessao(self, sessao):
        if not isinstance(sessao, str) or not sessao.strip():
            return {"ok": False, "motivo_recusa": "sessao_invalida"}
        sessao = sessao.strip()
        if len(sessao) > _MAX_ROTULO or _parece_segredo(sessao):
            return {"ok": False, "motivo_recusa": "sessao_invalida"}
        self._sessao = sessao
        self._inicio = float(self._agora())
        self._encerramento_consumido = False
        return {"ok": True, "sessao": sessao}

    def encerrar_sessao(self):
        estava = bool(self._sessao)
        self._sessao = ""
        self._inicio = 0.0
        self._encerramento_consumido = False
        return {"ok": True, "estava_aberta": estava}

    def _decorridos(self):
        if not self._sessao:
            return 0
        return max(0, int(float(self._agora()) - self._inicio))

    def _restantes(self):
        return self._max_min * 60 - self._decorridos()

    def estado(self):
        if not self._sessao:
            return {"ativa": False, "motivo": "sem_sessao"}
        if not self._ligado:
            return {"ativa": True, "motivo": "teto_desligado",
                    "decorridos_segundos": self._decorridos()}
        restantes = self._restantes()
        if restantes <= 0:
            return {"ativa": True, "motivo": "vencida",
                    "decorridos_segundos": self._decorridos(),
                    "restantes_segundos": 0}
        if restantes <= self._aviso_min * 60:
            return {"ativa": True, "motivo": "avisando",
                    "decorridos_segundos": self._decorridos(),
                    "restantes_segundos": restantes}
        return {"ativa": True, "motivo": "dentro_do_teto",
                "decorridos_segundos": self._decorridos(),
                "restantes_segundos": restantes}

    def pode_continuar(self):
        e = self.estado()
        if not e["ativa"]:
            return {"pode": False, "motivo": "sem_sessao"}
        return {"pode": e["motivo"] != "vencida", "motivo": e["motivo"]}

    def consumir_encerramento(self):
        if self.estado().get("motivo") != "vencida":
            return False
        if self._encerramento_consumido:
            return False
        self._encerramento_consumido = True
        self._total_encerradas += 1
        self._salvar()
        return True

    def visao(self):
        e = self.estado()
        return {"ligado": self._ligado, "max_min": self._max_min,
                "aviso_min": self._aviso_min, "sessao": self._sessao,
                "estado": e["motivo"],
                "decorridos_segundos": e.get("decorridos_segundos", 0),
                "restantes_segundos": e.get("restantes_segundos"),
                "total_encerradas": self._total_encerradas}

    def texto_simples(self):
        v = self.visao()
        if not v["sessao"]:
            return "Sem sessao do assistente aberta."
        if not v["ligado"]:
            return "Sessao sem teto de duracao."
        if v["estado"] == "vencida":
            return "Sessao passou do teto de duracao e deve encerrar."
        mins = (v["restantes_segundos"] + 59) // 60
        if v["estado"] == "avisando":
            return f"Faltam {mins} min pro teto da sessao."
        return f"Sessao dentro do teto: faltam {mins} min."
