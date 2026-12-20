# Virtux Desk - recriacao do assistente: retorno agendado (original)
# Pendencia e o que falta fazer; retorno e quando conferir de novo.
# Depois de um atendimento, muita coisa so da pra saber depois:
# conferir se a correcao segurou, se o cliente testou, se a peca
# chegou. Sem um lembrete local, isso depende da memoria do prestador.
# Aqui o retorno fica agendado na maquina do prestador, no diretorio
# de dados do usuario, fora do repo: prazo em horas, vencido aparece
# sozinho, adiar empurra o prazo e concluir/cancelar encerram.
# O modulo nao le a chave, nao chama o provedor, nao manda mensagem
# pra ninguem e nao abre sessao: so guarda e responde.
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta
from pathlib import Path

_ARQUIVO = "assistente-retorno.json"
_VERSAO = 1
_SEGREDO_RE = re.compile(
    r"(sk-[A-Za-z0-9_-]{8,}|api[_ ]?key\s*[:=]|senha\s*[:=]|password\s*[:=]|"
    r"token\s*[:=]\s*\S{8,}|bearer\s+[A-Za-z0-9._-]{8,})",
    re.IGNORECASE,
)
_HORAS_MIN, _HORAS_MAX = 1, 720
_ADIAMENTOS_MAX = 10
_ESTADOS = ("pendente", "feito", "cancelado")


def _texto(valor, teto=300):
    if not isinstance(valor, str):
        return ""
    return " ".join(valor.split())[:teto]


def _horas(valor):
    if isinstance(valor, bool) or not isinstance(valor, int):
        return None
    if not (_HORAS_MIN <= valor <= _HORAS_MAX):
        return None
    return valor


class RetornoAssistente:
    """Retorno agendado local: conferir de novo, na hora combinada."""

    def __init__(self, diretorio_dados, agora=None):
        self._dir = Path(diretorio_dados)
        self._caminho = self._dir / _ARQUIVO
        self._agora = agora or datetime.now
        self._itens = []
        self._seq = 0

    def _novo_id(self):
        self._seq += 1
        return f"R{self._seq}"

    def _achar(self, ident):
        for item in self._itens:
            if item["id"] == ident:
                return item
        return None

    def _vencido(self, item):
        return (item["estado"] == "pendente"
                and self._agora() > datetime.fromisoformat(item["prazo"]))

    def _visao(self, item):
        visao = dict(item)
        visao["vencido"] = self._vencido(item)
        return visao

    def agendar(self, sessao, motivo, horas=24):
        sessao = _texto(sessao, 80)
        motivo = _texto(motivo)
        if not sessao:
            return False, {"motivo": "o retorno precisa da sessao de origem"}
        if len(motivo) < 3:
            return False, {"motivo": "o motivo do retorno precisa de 3+ caracteres"}
        if _SEGREDO_RE.search(sessao) or _SEGREDO_RE.search(motivo):
            return False, {"motivo": "texto com cara de segredo"}
        horas = _horas(horas)
        if horas is None:
            return False, {"motivo": f"prazo fora da faixa {_HORAS_MIN} a {_HORAS_MAX} horas"}
        agora = self._agora()
        item = {"id": self._novo_id(), "sessao": sessao, "motivo": motivo,
                "criado_em": agora.isoformat(timespec="seconds"),
                "prazo": (agora + timedelta(hours=horas)).isoformat(timespec="seconds"),
                "estado": "pendente", "adiamentos": 0, "fechado_em": ""}
        self._itens.append(item)
        return True, {"id": item["id"], "prazo": item["prazo"]}

    def adiar(self, ident, horas=24):
        item = self._achar(ident)
        if item is None:
            return False, {"motivo": "retorno nao encontrado"}
        if item["estado"] != "pendente":
            return False, {"motivo": "so retorno pendente pode ser adiado"}
        if item["adiamentos"] >= _ADIAMENTOS_MAX:
            return False, {"motivo": "limite de adiamentos atingido"}
        horas = _horas(horas)
        if horas is None:
            return False, {"motivo": f"prazo fora da faixa {_HORAS_MIN} a {_HORAS_MAX} horas"}
        base = max(self._agora(), datetime.fromisoformat(item["prazo"]))
        item["prazo"] = (base + timedelta(hours=horas)).isoformat(timespec="seconds")
        item["adiamentos"] += 1
        return True, {"id": ident, "prazo": item["prazo"], "adiamentos": item["adiamentos"]}

    def _fechar(self, ident, estado):
        item = self._achar(ident)
        if item is None:
            return False, {"motivo": "retorno nao encontrado"}
        if item["estado"] != "pendente":
            return False, {"motivo": "retorno ja encerrado"}
        item["estado"] = estado
        item["fechado_em"] = self._agora().isoformat(timespec="seconds")
        return True, {"id": ident, "estado": estado}

    def concluir(self, ident):
        return self._fechar(ident, "feito")

    def cancelar(self, ident):
        return self._fechar(ident, "cancelado")

    def listar(self, filtro="pendentes"):
        if filtro not in ("todos", "pendentes", "vencidos", "proximos", "feitos", "encerrados"):
            return []
        agora = self._agora()
        saida = []
        for item in self._itens:
            visao = self._visao(item)
            if filtro == "pendentes" and item["estado"] != "pendente":
                continue
            if filtro == "vencidos" and not visao["vencido"]:
                continue
            if filtro == "feitos" and item["estado"] != "feito":
                continue
            if filtro == "encerrados" and item["estado"] == "pendente":
                continue
            if filtro == "proximos":
                if item["estado"] != "pendente":
                    continue
                prazo = datetime.fromisoformat(item["prazo"])
                if not (agora <= prazo <= agora + timedelta(hours=24)):
                    continue
            saida.append(visao)
        saida.sort(key=lambda i: i["prazo"])
        return saida

    def resumo(self):
        pendentes = [i for i in self._itens if i["estado"] == "pendente"]
        return {"total": len(self._itens), "pendentes": len(pendentes),
                "vencidos": sum(1 for i in pendentes if self._vencido(i)),
                "feitos": sum(1 for i in self._itens if i["estado"] == "feito"),
                "cancelados": sum(1 for i in self._itens if i["estado"] == "cancelado")}

    def texto_simples(self):
        r = self.resumo()
        linhas = [f"Retornos do assistente: {r['pendentes']} pendente(s), "
                  f"{r['vencidos']} vencido(s), {r['feitos']} feito(s)."]
        for i in self.listar("pendentes"):
            marca = "VENCIDO " if i["vencido"] else ""
            linhas.append(f"- {marca}[{i['id']}] sessao {i['sessao']} ate "
                          f"{i['prazo']}: {i['motivo']}")
        return "\n".join(linhas)

    def salvar(self):
        dados = {"versao": _VERSAO, "seq": self._seq, "itens": self._itens}
        bruto = json.dumps(dados, ensure_ascii=False)
        if _SEGREDO_RE.search(bruto):
            return False, {"motivo": "conteudo com cara de segredo"}
        self._dir.mkdir(parents=True, exist_ok=True)
        tmp = self._caminho.with_suffix(".tmp")
        tmp.write_text(bruto, encoding="utf-8")
        tmp.replace(self._caminho)
        return True, {"arquivo": _ARQUIVO}

    def carregar(self):
        if not self._caminho.exists():
            return False, {"motivo": "nenhum retorno guardado"}
        try:
            dados = json.loads(self._caminho.read_text(encoding="utf-8"))
        except Exception:
            return False, {"motivo": "arquivo de retornos invalido"}
        if not isinstance(dados, dict) or dados.get("versao") != _VERSAO:
            return False, {"motivo": "versao de retornos nao suportada"}
        if _SEGREDO_RE.search(json.dumps(dados, ensure_ascii=False)):
            return False, {"motivo": "arquivo com cara de segredo"}
        itens = []
        for bruto in dados.get("itens") or []:
            if not isinstance(bruto, dict):
                continue
            if bruto.get("estado") not in _ESTADOS:
                continue
            sessao = _texto(bruto.get("sessao", ""), 80)
            motivo = _texto(bruto.get("motivo", ""))
            prazo = _texto(bruto.get("prazo", ""), 40)
            try:
                datetime.fromisoformat(prazo)
            except Exception:
                continue
            if not sessao or len(motivo) < 3:
                continue
            itens.append({"id": _texto(bruto.get("id", ""), 20) or "?",
                          "sessao": sessao, "motivo": motivo,
                          "criado_em": _texto(bruto.get("criado_em", ""), 40),
                          "prazo": prazo, "estado": bruto["estado"],
                          "adiamentos": int(bruto.get("adiamentos") or 0),
                          "fechado_em": _texto(bruto.get("fechado_em", ""), 40)})
        self._itens = itens
        self._seq = int(dados.get("seq") or len(itens))
        return True, {"total": len(itens)}
