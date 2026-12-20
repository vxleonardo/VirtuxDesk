# Virtux Desk - recriacao do assistente: troca segura de modelo (original)
# No TeamViewer, mexer na configuracao da IA passa por Admin settings,
# revisao e validacao do resultado antes de valer. Aqui a troca do
# modelo do assistente segue a mesma ideia, so que local: propor um
# modelo novo nao troca nada na hora. A troca fica pendente, precisa
# de um teste registrado depois da proposta e da confirmacao do
# prestador dentro do prazo; sem isso, vence sozinha. Confirmada, da
# pra desfazer uma vez e voltar pro modelo anterior. O estado fica no
# diretorio de dados do usuario, fora do repositorio, e o modulo
# nunca le a chave de API nem chama o provedor: so guarda a decisao.
from __future__ import annotations

import json
import re
import time
from pathlib import Path

_ARQUIVO = "assistente-troca.json"
_MIN_PRAZO_MIN = 5
_MAX_PRAZO_MIN = 240
_PADRAO_PRAZO_MIN = 60
_SEGREDO_RE = re.compile(
    r"(sk-[A-Za-z0-9_\-]{8,}|api[_ ]?key|senha\s*[:=]|password\s*[:=]|"
    r"token\s*[:=]|bearer\s+[A-Za-z0-9._\-]{8,})",
    re.IGNORECASE,
)
_MODELO_RE = re.compile(r"^[^:\s]{1,40}:[^:\s]{1,80}$")


def _parece_segredo(texto) -> bool:
    return isinstance(texto, str) and bool(_SEGREDO_RE.search(texto))


def _modelo_valido(modelo) -> bool:
    return (isinstance(modelo, str) and not _parece_segredo(modelo)
            and bool(_MODELO_RE.match(modelo.strip())))


class TrocaAssistente:
    """Troca de modelo em duas etapas: propor, testar, confirmar."""

    def __init__(self, diretorio_dados, agora=None):
        self._dir = Path(diretorio_dados)
        self._caminho = self._dir / _ARQUIVO
        self._agora = agora or time.time
        self._atual = None
        self._pendente = None  # {anterior, novo, proposto_em, prazo_min, teste}
        self._anterior = None  # ultimo modelo antes da troca confirmada
        self._totais = {"propostas": 0, "confirmadas": 0,
                        "canceladas": 0, "vencidas": 0, "desfeitas": 0}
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
        if _modelo_valido(bruto.get("atual")):
            self._atual = bruto["atual"].strip()
        if _modelo_valido(bruto.get("anterior")):
            self._anterior = bruto["anterior"].strip()
        pen = bruto.get("pendente")
        if isinstance(pen, dict) and _modelo_valido(pen.get("novo")):
            prazo = pen.get("prazo_min")
            if not (isinstance(prazo, int) and not isinstance(prazo, bool)
                    and _MIN_PRAZO_MIN <= prazo <= _MAX_PRAZO_MIN):
                prazo = _PADRAO_PRAZO_MIN
            em = pen.get("proposto_em")
            if isinstance(em, (int, float)) and not isinstance(em, bool):
                self._pendente = {
                    "anterior": pen.get("anterior") if _modelo_valido(pen.get("anterior")) else None,
                    "novo": pen["novo"].strip(),
                    "proposto_em": float(em),
                    "prazo_min": prazo,
                    "teste": pen.get("teste") if pen.get("teste") in ("ok", "falhou") else None,
                }
        tot = bruto.get("totais")
        if isinstance(tot, dict):
            for nome in self._totais:
                v = tot.get(nome)
                if isinstance(v, int) and not isinstance(v, bool) and v >= 0:
                    self._totais[nome] = v

    def _salvar(self):
        self._dir.mkdir(parents=True, exist_ok=True)
        dados = {"atual": self._atual, "anterior": self._anterior,
                 "pendente": self._pendente, "totais": dict(self._totais)}
        tmp = self._caminho.with_suffix(".tmp")
        tmp.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self._caminho)

    def _expirar_se_venceu(self):
        if self._pendente is None:
            return False
        limite = self._pendente["proposto_em"] + self._pendente["prazo_min"] * 60
        if self._agora() >= limite:
            self._pendente = None
            self._totais["vencidas"] += 1
            self._salvar()
            return True
        return False

    def definir_atual(self, modelo):
        """Marca o modelo em uso hoje (sem troca pendente no meio)."""
        if not _modelo_valido(modelo):
            return {"ok": False, "motivo_recusa": "modelo_invalido"}
        if self._pendente is not None:
            return {"ok": False, "motivo_recusa": "troca_pendente"}
        self._atual = modelo.strip()
        self._salvar()
        return {"ok": True}

    def propor(self, novo_modelo, prazo_min=_PADRAO_PRAZO_MIN):
        if not _modelo_valido(novo_modelo):
            return {"ok": False, "motivo_recusa": "modelo_invalido"}
        novo = novo_modelo.strip()
        if isinstance(prazo_min, bool) or not isinstance(prazo_min, int) \
                or not (_MIN_PRAZO_MIN <= prazo_min <= _MAX_PRAZO_MIN):
            return {"ok": False, "motivo_recusa": "prazo_fora_da_faixa"}
        self._expirar_se_venceu()
        if self._pendente is not None:
            return {"ok": False, "motivo_recusa": "troca_pendente"}
        if self._atual is not None and novo == self._atual:
            return {"ok": False, "motivo_recusa": "mesmo_modelo"}
        self._pendente = {"anterior": self._atual, "novo": novo,
                          "proposto_em": float(self._agora()),
                          "prazo_min": prazo_min, "teste": None}
        self._totais["propostas"] += 1
        self._salvar()
        return {"ok": True}

    def registrar_teste(self, passou):
        """Registra o resultado do teste feito depois da proposta."""
        if not isinstance(passou, bool):
            return {"ok": False, "motivo_recusa": "resultado_invalido"}
        if self._expirar_se_venceu():
            return {"ok": False, "motivo_recusa": "troca_vencida"}
        if self._pendente is None:
            return {"ok": False, "motivo_recusa": "sem_troca_pendente"}
        self._pendente["teste"] = "ok" if passou else "falhou"
        self._salvar()
        return {"ok": True}

    def confirmar(self):
        if self._expirar_se_venceu():
            return {"ok": False, "motivo_recusa": "troca_vencida"}
        if self._pendente is None:
            return {"ok": False, "motivo_recusa": "sem_troca_pendente"}
        if self._pendente["teste"] is None:
            return {"ok": False, "motivo_recusa": "sem_teste"}
        if self._pendente["teste"] != "ok":
            return {"ok": False, "motivo_recusa": "teste_falhou"}
        self._anterior = self._pendente["anterior"]
        self._atual = self._pendente["novo"]
        self._pendente = None
        self._totais["confirmadas"] += 1
        self._salvar()
        return {"ok": True, "modelo": self._atual}

    def cancelar(self):
        if self._expirar_se_venceu():
            return {"ok": False, "motivo_recusa": "troca_vencida"}
        if self._pendente is None:
            return {"ok": False, "motivo_recusa": "sem_troca_pendente"}
        self._pendente = None
        self._totais["canceladas"] += 1
        self._salvar()
        return {"ok": True}

    def desfazer(self):
        """Volta pro modelo anterior a ultima troca confirmada, uma vez."""
        if self._pendente is not None:
            return {"ok": False, "motivo_recusa": "troca_pendente"}
        if self._anterior is None:
            return {"ok": False, "motivo_recusa": "sem_anterior"}
        self._atual, self._anterior = self._anterior, None
        self._totais["desfeitas"] += 1
        self._salvar()
        return {"ok": True, "modelo": self._atual}

    def estado(self):
        venceu = self._expirar_se_venceu()
        if self._pendente is None:
            fase = "sem_troca"
        elif self._pendente["teste"] == "ok":
            fase = "aguardando_confirmacao"
        elif self._pendente["teste"] == "falhou":
            fase = "teste_falhou"
        else:
            fase = "aguardando_teste"
        return {"atual": self._atual, "anterior": self._anterior,
                "fase": fase, "venceu_agora": venceu,
                "pendente": dict(self._pendente) if self._pendente else None,
                "totais": dict(self._totais)}

    def pode_trocar(self):
        self._expirar_se_venceu()
        return {"ok": self._pendente is None,
                "motivo_recusa": None if self._pendente is None else "troca_pendente"}

    def resumo(self):
        e = self.estado()
        return {"modelo_atual": e["atual"], "fase": e["fase"],
                "modelo_pendente": e["pendente"]["novo"] if e["pendente"] else None,
                "totais": e["totais"]}

    def texto(self):
        e = self.estado()
        linhas = [f"Modelo atual: {e['atual'] or 'nenhum definido'}",
                  f"Fase: {e['fase']}"]
        if e["pendente"]:
            linhas.append(f"Modelo pendente: {e['pendente']['novo']} "
                          f"(teste: {e['pendente']['teste'] or 'nao feito'})")
        if e["anterior"]:
            linhas.append(f"Da pra voltar pra: {e['anterior']}")
        return "\n".join(linhas)
