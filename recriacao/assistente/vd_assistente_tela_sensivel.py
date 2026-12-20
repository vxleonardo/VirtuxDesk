# Virtux Desk - recriacao do assistente: pausa por tela sensivel (original)
# No AnyDesk, o Screen Privacy (Privacy Mode) esconde o conteudo da
# sessao e bloqueia entrada quando ha informacao sensivel na tela
# (support.anydesk.com/screen-privacy). Aqui a ideia e aplicada ao
# assistente: se a janela em foco parece de banco, login, pagamento ou
# outro termo sensivel, o assistente pausa sozinho, nao captura nem
# age, e so volta com a retomada explicita do prestador depois que a
# tela sensivel saiu de foco. O estado fica no diretorio de dados do
# usuario, fora do repositorio, guarda so o termo que casou (nunca o
# titulo da janela) e o modulo nunca le a chave de API.
from __future__ import annotations

import json
import re
import time
import unicodedata
from pathlib import Path

_ARQUIVO = "assistente-tela-sensivel.json"
_MAX_TERMOS_PROPRIOS = 50
_MAX_TERMO = 60
_SEGREDO_RE = re.compile(
    r"(sk-[A-Za-z0-9_\-]{8,}|api[_ ]?key|senha\s*[:=]|password\s*[:=]|"
    r"token\s*[:=]|bearer\s+[A-Za-z0-9._\-]{8,}|[A-Fa-f0-9]{32,})",
    re.IGNORECASE,
)
TERMOS_FABRICA = (
    "banco", "internet banking", "login", "entrar na conta",
    "pagamento", "pix", "cartao de credito", "carteira digital",
    "autenticacao", "verificacao em duas etapas",
)


def _parece_segredo(texto) -> bool:
    return isinstance(texto, str) and bool(_SEGREDO_RE.search(texto))


def _normalizar(texto) -> str:
    if not isinstance(texto, str):
        return ""
    sem_acento = unicodedata.normalize("NFKD", texto)
    sem_acento = "".join(c for c in sem_acento if not unicodedata.combining(c))
    return " ".join(sem_acento.lower().split())


class TelaSensivelAssistente:
    """Pausa automatica do assistente quando a tela em foco e sensivel."""

    def __init__(self, diretorio_dados, agora=None):
        self._dir = Path(diretorio_dados)
        self._caminho = self._dir / _ARQUIVO
        self._agora = agora or time.time
        self._ligada = True
        self._termos_proprios = []
        self._pausado = False
        self._termo = ""
        self._origem = ""
        self._desde = 0.0
        self._total_pausas = 0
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
        if isinstance(bruto.get("ligada"), bool):
            self._ligada = bruto["ligada"]
        proprios = bruto.get("termos_proprios")
        if isinstance(proprios, list):
            for termo in proprios:
                norm = _normalizar(termo)
                if norm and len(norm) <= _MAX_TERMO and not _parece_segredo(termo):
                    if norm not in self._termos_proprios:
                        self._termos_proprios.append(norm)
            self._termos_proprios = self._termos_proprios[:_MAX_TERMOS_PROPRIOS]
        if isinstance(bruto.get("pausado"), bool):
            self._pausado = bruto["pausado"]
        termo = bruto.get("termo")
        if isinstance(termo, str) and not _parece_segredo(termo):
            self._termo = _normalizar(termo)[:_MAX_TERMO]
        origem = bruto.get("origem")
        if origem in ("fabrica", "proprio", "segredo"):
            self._origem = origem
        desde = bruto.get("desde")
        if isinstance(desde, (int, float)) and desde > 0:
            self._desde = float(desde)
        total = bruto.get("total_pausas")
        if isinstance(total, int) and total >= 0:
            self._total_pausas = total

    def _salvar(self):
        self._dir.mkdir(parents=True, exist_ok=True)
        dados = {"ligada": self._ligada, "termos_proprios": self._termos_proprios,
                 "pausado": self._pausado, "termo": self._termo,
                 "origem": self._origem, "desde": self._desde,
                 "total_pausas": self._total_pausas}
        tmp = self._caminho.with_suffix(".tmp")
        tmp.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self._caminho)

    # ----- politica -------------------------------------------------
    def definir_ligada(self, ligada):
        if not isinstance(ligada, bool):
            return {"ok": False, "motivo_recusa": "valor_invalido"}
        self._ligada = ligada
        if not ligada:
            self._pausado = False
            self._termo = ""
            self._origem = ""
            self._desde = 0.0
        self._salvar()
        return {"ok": True, "ligada": self._ligada}

    def adicionar_termo(self, termo):
        norm = _normalizar(termo)
        if not norm or len(norm) > _MAX_TERMO or _parece_segredo(termo):
            return {"ok": False, "motivo_recusa": "termo_invalido"}
        if norm in TERMOS_FABRICA:
            return {"ok": False, "motivo_recusa": "termo_de_fabrica"}
        if norm in self._termos_proprios:
            return {"ok": True, "ja_existia": True}
        if len(self._termos_proprios) >= _MAX_TERMOS_PROPRIOS:
            return {"ok": False, "motivo_recusa": "limite_de_termos"}
        self._termos_proprios.append(norm)
        self._salvar()
        return {"ok": True, "ja_existia": False}

    def remover_termo(self, termo):
        norm = _normalizar(termo)
        if norm in TERMOS_FABRICA:
            return {"ok": False, "motivo_recusa": "termo_de_fabrica"}
        if norm not in self._termos_proprios:
            return {"ok": False, "motivo_recusa": "termo_desconhecido"}
        self._termos_proprios.remove(norm)
        self._salvar()
        return {"ok": True}

    def termos(self):
        return {"fabrica": list(TERMOS_FABRICA),
                "proprios": list(self._termos_proprios)}

    # ----- deteccao ---------------------------------------------------
    def conferir(self, titulo="", processo=""):
        """So consulta: diz se a tela em foco parece sensivel."""
        if _parece_segredo(titulo) or _parece_segredo(processo):
            return {"sensivel": True, "termo": "", "origem": "segredo",
                    "motivo": "texto_com_cara_de_segredo"}
        if not self._ligada:
            return {"sensivel": False, "termo": "", "origem": "",
                    "motivo": "protecao_desligada"}
        alvo = _normalizar((titulo or "") + " " + (processo or ""))
        if not alvo:
            return {"sensivel": False, "termo": "", "origem": "",
                    "motivo": "sem_tela_informada"}
        for termo in TERMOS_FABRICA:
            if termo in alvo:
                return {"sensivel": True, "termo": termo, "origem": "fabrica",
                        "motivo": "termo_sensivel"}
        for termo in self._termos_proprios:
            if termo in alvo:
                return {"sensivel": True, "termo": termo, "origem": "proprio",
                        "motivo": "termo_sensivel"}
        return {"sensivel": False, "termo": "", "origem": "",
                "motivo": "nada_sensivel"}

    def registrar_deteccao(self, titulo="", processo=""):
        """Se a tela e sensivel, entra em pausa e conta. Nunca guarda o titulo."""
        achado = self.conferir(titulo, processo)
        if not achado["sensivel"]:
            return {"ok": True, "pausou": False, **achado}
        if not self._pausado:
            self._pausado = True
            self._termo = achado["termo"]
            self._origem = achado["origem"]
            self._desde = float(self._agora())
            self._total_pausas += 1
            self._salvar()
        return {"ok": True, "pausou": True, **achado}

    def retomar(self, titulo="", processo=""):
        """Retomada explicita do prestador, so com a tela sensivel fora de foco."""
        if not self._pausado:
            return {"ok": False, "motivo_recusa": "sem_pausa"}
        achado = self.conferir(titulo, processo)
        if achado["sensivel"]:
            return {"ok": False, "motivo_recusa": "tela_ainda_sensivel",
                    "termo": achado["termo"]}
        self._pausado = False
        self._termo = ""
        self._origem = ""
        self._desde = 0.0
        self._salvar()
        return {"ok": True}

    # ----- consulta ---------------------------------------------------
    def pode_agir(self, tipo="pedido"):
        if tipo == "parar":
            return {"pode": True, "motivo": "parar_sempre_liberado"}
        if self._pausado:
            return {"pode": False, "motivo": "tela_sensivel",
                    "termo": self._termo}
        return {"pode": True, "motivo": "tela_liberada"}

    def visao(self):
        duracao = 0
        if self._pausado and self._desde > 0:
            duracao = max(0, int(float(self._agora()) - self._desde))
        return {"ligada": self._ligada, "pausado": self._pausado,
                "termo": self._termo if self._pausado else "",
                "origem": self._origem if self._pausado else "",
                "pausado_ha_segundos": duracao,
                "total_pausas": self._total_pausas,
                "termos_proprios": len(self._termos_proprios)}

    def texto_simples(self):
        v = self.visao()
        if not v["ligada"]:
            return "Protecao de tela sensivel desligada."
        if not v["pausado"]:
            return "Assistente liberado: nenhuma tela sensivel em foco."
        if v["termo"]:
            return (f"Assistente pausado: tela sensivel em foco "
                    f"({v['termo']}). Retome depois de sair dessa tela.")
        return "Assistente pausado: tela sensivel em foco. Retome depois de sair dessa tela."
