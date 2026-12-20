# Virtux Desk - recriacao do assistente: consentimento da sessao (original)
# Antes de o assistente olhar a tela ou agir no PC do cliente, alguem
# precisa autorizar: o prestador registra o motivo (ou o numero do
# chamado) ANTES de pedir, o cliente aceita ou recusa vendo o que foi
# pedido, e sem aceite valido o assistente nao age. Recusa nao tem
# desvio: encerra o pedido. O cliente pode revogar a qualquer momento
# e a revogacao vale na hora. O registro fica no diretorio de dados
# do usuario, fora do repositorio, e o modulo nunca le a chave de API.
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta
from pathlib import Path

_ARQUIVO = "assistente-consentimento.json"
_MOTIVO_MIN = 3
_MOTIVO_MAX = 500
_VALIDADE_MIN = 1
_VALIDADE_MAX = 60
_VALIDADE_PADRAO_MIN = 10
_TETO_ACEITE_HORAS = 12
_ESTADOS = ("nenhum", "aguardando", "aceito", "recusado", "revogado", "encerrado")
_SEGREDO_RE = re.compile(
    r"(sk-[A-Za-z0-9_-]{8,}|api[_ ]?key|senha\s*[:=]|password\s*[:=]|"
    r"token\s*[:=]|bearer\s+[A-Za-z0-9._-]{8,}|[A-Fa-f0-9]{32,})",
    re.IGNORECASE,
)


def _agora_padrao() -> datetime:
    return datetime.now()


def _parece_segredo(texto) -> bool:
    return isinstance(texto, str) and bool(_SEGREDO_RE.search(texto))


def _texto_valido(texto, minimo, maximo) -> bool:
    return isinstance(texto, str) and minimo <= len(texto.strip()) <= maximo


class ConsentimentoAssistente:
    """Portao de consentimento do cliente para o assistente agir."""

    def __init__(self, diretorio_dados, agora=None):
        self._dir = Path(diretorio_dados)
        self._caminho = self._dir / _ARQUIVO
        self._agora = agora or _agora_padrao
        self._registro = None
        self._carregar()

    # ---------- persistencia ----------
    def _carregar(self) -> None:
        try:
            bruto = json.loads(self._caminho.read_text(encoding="utf-8"))
        except Exception:
            return
        if isinstance(bruto, dict) and bruto.get("estado") in _ESTADOS:
            self._registro = bruto

    def _salvar(self) -> None:
        self._dir.mkdir(parents=True, exist_ok=True)
        self._caminho.write_text(
            json.dumps(self._registro, ensure_ascii=False, indent=1),
            encoding="utf-8",
        )

    # ---------- estado derivado ----------
    def _expirado(self, registro) -> bool:
        if not registro:
            return False
        agora = self._agora()
        try:
            if registro["estado"] == "aguardando":
                limite = datetime.fromisoformat(registro["expira_em"])
                return agora > limite
            if registro["estado"] == "aceito":
                limite = datetime.fromisoformat(registro["aceito_em"]) + timedelta(
                    hours=_TETO_ACEITE_HORAS
                )
                return agora > limite
        except Exception:
            return True
        return False

    def estado(self) -> str:
        if not self._registro:
            return "nenhum"
        if self._expirado(self._registro):
            if self._registro["estado"] in ("aguardando", "aceito"):
                return "expirado"
        return self._registro["estado"]

    # ---------- fluxo ----------
    def solicitar(self, sessao_id, motivo, chamado=None, validade_min=_VALIDADE_PADRAO_MIN):
        """Cria o pedido. Motivo obrigatorio, registrado antes de qualquer aceite."""
        if not _texto_valido(sessao_id, 1, 120):
            return {"ok": False, "motivo": "sessao invalida"}
        if not _texto_valido(motivo, _MOTIVO_MIN, _MOTIVO_MAX):
            return {"ok": False, "motivo": "motivo obrigatorio (3 a 500 caracteres)"}
        if _parece_segredo(motivo) or (chamado and _parece_segredo(chamado)):
            return {"ok": False, "motivo": "texto com cara de segredo recusado"}
        if chamado is not None and not _texto_valido(chamado, 1, 60):
            return {"ok": False, "motivo": "chamado invalido"}
        if (
            not isinstance(validade_min, int)
            or isinstance(validade_min, bool)
            or not (_VALIDADE_MIN <= validade_min <= _VALIDADE_MAX)
        ):
            return {"ok": False, "motivo": "validade fora da faixa (1 a 60 min)"}
        if self.estado() in ("aguardando", "aceito"):
            return {"ok": False, "motivo": "ja existe pedido ativo nesta sessao"}
        agora = self._agora()
        self._registro = {
            "sessao_id": sessao_id.strip(),
            "motivo": motivo.strip(),
            "chamado": chamado.strip() if chamado else None,
            "estado": "aguardando",
            "pedido_em": agora.isoformat(timespec="seconds"),
            "expira_em": (agora + timedelta(minutes=validade_min)).isoformat(timespec="seconds"),
            "aceito_em": None,
            "respondido_por": None,
            "encerrado_em": None,
            "motivo_fim": None,
        }
        self._salvar()
        return {"ok": True, "estado": "aguardando"}

    def responder(self, aceita, nome=None):
        """Resposta do cliente: aceita ou recusa. Recusa encerra, sem desvio."""
        if self.estado() != "aguardando":
            return {"ok": False, "motivo": "nenhum pedido aguardando resposta"}
        if nome is not None:
            if not _texto_valido(nome, 1, 80) or _parece_segredo(nome):
                return {"ok": False, "motivo": "nome invalido"}
        agora = self._agora()
        self._registro["respondido_por"] = nome.strip() if nome else None
        if aceita:
            self._registro["estado"] = "aceito"
            self._registro["aceito_em"] = agora.isoformat(timespec="seconds")
        else:
            self._registro["estado"] = "recusado"
            self._registro["encerrado_em"] = agora.isoformat(timespec="seconds")
            self._registro["motivo_fim"] = "cliente recusou"
        self._salvar()
        return {"ok": True, "estado": self._registro["estado"]}

    def revogar(self, motivo=None):
        """Cliente ou prestador revogam na hora um aceite (ou pedido) ativo."""
        if self.estado() not in ("aguardando", "aceito"):
            return {"ok": False, "motivo": "nada ativo para revogar"}
        if motivo is not None and (not _texto_valido(motivo, 1, 200) or _parece_segredo(motivo)):
            return {"ok": False, "motivo": "motivo de revogacao invalido"}
        agora = self._agora()
        self._registro["estado"] = "revogado"
        self._registro["encerrado_em"] = agora.isoformat(timespec="seconds")
        self._registro["motivo_fim"] = motivo.strip() if motivo else "revogado"
        self._salvar()
        return {"ok": True, "estado": "revogado"}

    def encerrar(self):
        if self.estado() in ("nenhum", "encerrado"):
            return {"ok": False, "motivo": "nada para encerrar"}
        agora = self._agora()
        self._registro["estado"] = "encerrado"
        self._registro["encerrado_em"] = agora.isoformat(timespec="seconds")
        self._salvar()
        return {"ok": True, "estado": "encerrado"}

    # ---------- consulta ----------
    def pode_agir(self) -> dict:
        """So consulta: o assistente so age com aceite valido e dentro do teto."""
        estado = self.estado()
        if estado == "aceito":
            return {"pode": True, "motivo": "cliente aceitou"}
        motivos = {
            "nenhum": "nenhum pedido de consentimento nesta sessao",
            "aguardando": "aguardando a resposta do cliente",
            "recusado": "cliente recusou; sem desvio",
            "revogado": "consentimento revogado",
            "encerrado": "sessao encerrada",
            "expirado": "pedido ou aceite expirado; peca de novo",
        }
        return {"pode": False, "motivo": motivos.get(estado, estado)}

    def visao(self) -> dict:
        if not self._registro:
            return {"estado": "nenhum"}
        visao = dict(self._registro)
        visao["estado"] = self.estado()
        return visao

    def resumo(self) -> dict:
        estado = self.estado()
        return {
            "estado": estado,
            "pode_agir": self.pode_agir()["pode"],
            "com_chamado": bool(self._registro and self._registro.get("chamado")),
            "sessao_id": self._registro.get("sessao_id") if self._registro else None,
        }

    def texto_simples(self) -> str:
        v = self.visao()
        if v["estado"] == "nenhum":
            return "Consentimento: nenhum pedido nesta sessao."
        linhas = [f"Consentimento: {v['estado']} (sessao {v['sessao_id']})"]
        linhas.append(f"Motivo: {v['motivo']}")
        if v.get("chamado"):
            linhas.append(f"Chamado: {v['chamado']}")
        if v.get("respondido_por"):
            linhas.append(f"Respondido por: {v['respondido_por']}")
        linhas.append(f"Pode agir: {'sim' if self.pode_agir()['pode'] else 'nao'}")
        return "\n".join(linhas)
