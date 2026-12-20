# Virtux Desk - recriacao do assistente: posse do controle (original)
# Quando pessoa e agente dividem a mesma tela, so um detem o
# controle por vez (guias de takeover de agentes, rdp-cli e
# AgentConnect): a entrada da pessoa toma o controle na hora e a
# entrada do agente e recusada enquanto isso; ao devolver, o
# agente precisa observar a tela de novo antes de agir, porque a
# correcao da pessoa pode ter mudado tudo. Aqui a regra e local
# do prestador e vale pro assistente: a posse e um aluguel curto
# renovavel, qualquer entrada do prestador (mouse ou teclado)
# toma a posse e bloqueia o assistente por uma janela curta, e a
# devolucao marca observacao obrigatoria. O modulo so decide e
# registra: quem injeta entrada de verdade e o servico de
# entrada, que consulta o pode_agir() antes de cada acao. A
# politica fica no diretorio de dados do usuario, fora do
# repositorio, e o modulo nunca le a chave de API.
from __future__ import annotations

import json
import re
import time
from pathlib import Path

_ARQUIVO = "assistente-controle.json"
_MIN_POSSE_SEG = 60
_MAX_POSSE_SEG = 3600
_PADRAO_POSSE_SEG = 600
_MIN_BLOQUEIO_SEG = 5
_MAX_BLOQUEIO_SEG = 300
_PADRAO_BLOQUEIO_SEG = 30
_MAX_ROTULO = 120
_SEGREDO_RE = re.compile(
    r"(sk-[A-Za-z0-9_\-]{8,}|api[_ ]?key|senha\s*[:=]|password\s*[:=]|"
    r"token\s*[:=]|bearer\s+[A-Za-z0-9._\-]{8,}|[A-Fa-f0-9]{32,})",
    re.IGNORECASE,
)


def _parece_segredo(texto) -> bool:
    return isinstance(texto, str) and bool(_SEGREDO_RE.search(texto))


class ControleAssistente:
    """Posse do controle da sessao: assistente ou prestador."""

    def __init__(self, diretorio_dados, agora=None):
        self._dir = Path(diretorio_dados)
        self._caminho = self._dir / _ARQUIVO
        self._agora = agora or time.time
        self._posse_seg = _PADRAO_POSSE_SEG
        self._bloqueio_seg = _PADRAO_BLOQUEIO_SEG
        self._sessao = ""
        self._dono = "ninguem"  # ninguem | assistente | prestador
        self._posse_ate = 0.0
        self._bloqueado_ate = 0.0
        self._precisa_observar = True
        self._total_posses = 0
        self._total_retomadas = 0
        self._total_observacoes = 0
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
        ps = bruto.get("posse_seg")
        if isinstance(ps, int) and not isinstance(ps, bool) and _MIN_POSSE_SEG <= ps <= _MAX_POSSE_SEG:
            self._posse_seg = ps
        bs = bruto.get("bloqueio_seg")
        if isinstance(bs, int) and not isinstance(bs, bool) and _MIN_BLOQUEIO_SEG <= bs <= _MAX_BLOQUEIO_SEG:
            self._bloqueio_seg = bs
        for nome in ("total_posses", "total_retomadas", "total_observacoes"):
            v = bruto.get(nome)
            if isinstance(v, int) and not isinstance(v, bool) and v >= 0:
                setattr(self, "_" + nome, v)

    def _salvar(self):
        self._dir.mkdir(parents=True, exist_ok=True)
        dados = {"posse_seg": self._posse_seg,
                 "bloqueio_seg": self._bloqueio_seg,
                 "total_posses": self._total_posses,
                 "total_retomadas": self._total_retomadas,
                 "total_observacoes": self._total_observacoes}
        tmp = self._caminho.with_suffix(".tmp")
        tmp.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
        try:
            tmp.chmod(0o600)
        except Exception:
            pass
        tmp.replace(self._caminho)

    def configurar(self, posse_seg=None, bloqueio_seg=None):
        if posse_seg is not None:
            if isinstance(posse_seg, bool) or not isinstance(posse_seg, int) \
                    or not (_MIN_POSSE_SEG <= posse_seg <= _MAX_POSSE_SEG):
                return {"ok": False, "motivo_recusa": "posse_fora_da_faixa"}
        if bloqueio_seg is not None:
            if isinstance(bloqueio_seg, bool) or not isinstance(bloqueio_seg, int) \
                    or not (_MIN_BLOQUEIO_SEG <= bloqueio_seg <= _MAX_BLOQUEIO_SEG):
                return {"ok": False, "motivo_recusa": "bloqueio_fora_da_faixa"}
        if posse_seg is not None:
            self._posse_seg = posse_seg
        if bloqueio_seg is not None:
            self._bloqueio_seg = bloqueio_seg
        self._salvar()
        return {"ok": True}

    def iniciar_sessao(self, sessao):
        if not isinstance(sessao, str) or not sessao.strip():
            return {"ok": False, "motivo_recusa": "sessao_invalida"}
        sessao = sessao.strip()
        if len(sessao) > _MAX_ROTULO or _parece_segredo(sessao):
            return {"ok": False, "motivo_recusa": "sessao_invalida"}
        self._sessao = sessao
        self._dono = "ninguem"
        self._posse_ate = 0.0
        self._bloqueado_ate = 0.0
        self._precisa_observar = True
        return {"ok": True, "sessao": sessao}

    def encerrar_sessao(self):
        estava = bool(self._sessao)
        self._sessao = ""
        self._dono = "ninguem"
        self._posse_ate = 0.0
        self._bloqueado_ate = 0.0
        self._precisa_observar = True
        return {"ok": True, "estava_aberta": estava}

    def _agora_f(self):
        return float(self._agora())

    def _posse_vencida(self):
        return self._dono == "assistente" and self._agora_f() > self._posse_ate

    def _bloqueado(self):
        return self._agora_f() < self._bloqueado_ate

    def pedir_posse(self):
        if not self._sessao:
            return {"ok": False, "motivo_recusa": "sem_sessao"}
        if self._dono == "prestador":
            return {"ok": False, "motivo_recusa": "prestador_no_controle"}
        if self._bloqueado():
            return {"ok": False, "motivo_recusa": "bloqueado_pelo_prestador"}
        renovando = self._dono == "assistente" and not self._posse_vencida()
        self._dono = "assistente"
        self._posse_ate = self._agora_f() + self._posse_seg
        if not renovando:
            self._total_posses += 1
            self._salvar()
        return {"ok": True, "renovada": renovando}

    def registrar_entrada_prestador(self):
        if not self._sessao:
            return {"ok": False, "motivo_recusa": "sem_sessao"}
        estava_com_assistente = self._dono == "assistente"
        self._dono = "prestador"
        self._posse_ate = 0.0
        self._bloqueado_ate = self._agora_f() + self._bloqueio_seg
        self._precisa_observar = True
        if estava_com_assistente:
            self._total_retomadas += 1
            self._salvar()
        return {"ok": True, "tomou_do_assistente": estava_com_assistente}

    def devolver(self):
        if not self._sessao:
            return {"ok": False, "motivo_recusa": "sem_sessao"}
        if self._dono != "prestador":
            return {"ok": False, "motivo_recusa": "prestador_nao_esta_no_controle"}
        self._dono = "ninguem"
        self._precisa_observar = True
        return {"ok": True}

    def marcar_observado(self):
        if not self._sessao:
            return {"ok": False, "motivo_recusa": "sem_sessao"}
        if self._precisa_observar:
            self._precisa_observar = False
            self._total_observacoes += 1
            self._salvar()
        return {"ok": True}

    def estado(self):
        if not self._sessao:
            return {"ativa": False, "motivo": "sem_sessao"}
        if self._posse_vencida():
            return {"ativa": True, "motivo": "posse_vencida", "dono": "ninguem",
                    "precisa_observar": self._precisa_observar}
        if self._bloqueado() and self._dono != "prestador":
            return {"ativa": True, "motivo": "bloqueado", "dono": self._dono,
                    "precisa_observar": self._precisa_observar}
        return {"ativa": True, "motivo": "com_" + self._dono,
                "dono": self._dono,
                "precisa_observar": self._precisa_observar}

    def pode_agir(self):
        e = self.estado()
        if not e["ativa"]:
            return {"pode": False, "motivo": "sem_sessao"}
        if e["motivo"] == "posse_vencida":
            return {"pode": False, "motivo": "posse_vencida"}
        if self._dono != "assistente":
            return {"pode": False, "motivo": "sem_posse"}
        if self._bloqueado():
            return {"pode": False, "motivo": "bloqueado_pelo_prestador"}
        if self._precisa_observar:
            return {"pode": False, "motivo": "precisa_observar"}
        return {"pode": True, "motivo": "com_o_assistente"}

    def visao(self):
        e = self.estado()
        restantes = None
        if self._dono == "assistente" and not self._posse_vencida():
            restantes = max(0, int(self._posse_ate - self._agora_f()))
        return {"sessao": self._sessao, "estado": e["motivo"],
                "dono": e.get("dono", "ninguem"),
                "precisa_observar": self._precisa_observar,
                "posse_seg": self._posse_seg,
                "bloqueio_seg": self._bloqueio_seg,
                "posse_restantes_segundos": restantes,
                "total_posses": self._total_posses,
                "total_retomadas": self._total_retomadas,
                "total_observacoes": self._total_observacoes}

    def texto_simples(self):
        v = self.visao()
        if not v["sessao"]:
            return "Sem sessao do assistente aberta."
        if v["estado"] == "posse_vencida":
            return "A posse do assistente venceu: peca a posse de novo pra agir."
        if v["dono"] == "prestador":
            return "O prestador esta no controle: o assistente nao age."
        if v["dono"] == "assistente":
            if v["precisa_observar"]:
                return "Assistente com a posse, mas precisa olhar a tela antes de agir."
            return "Assistente no controle da sessao."
        return "Ninguem esta no controle agora."
