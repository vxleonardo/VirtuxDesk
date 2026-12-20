"""Passagem de atendimento do assistente de IA do Virtux Desk.

Módulo original do projeto de recriação do Virtux Desk.

Quando quem atende troca (fim de turno, pausa, outro prestador assume),
o caso não pode recomeçar do zero: a passagem junta o contexto da
sessão num registro só, endereçado ao próximo prestador, que aceita,
recusa com motivo ou conclui. As passagens ficam no diretório de
dados do usuário, fora do repositório, uma linha JSON por passagem.
Texto com cara de segredo (chave de API ou token longo) é recusado:
passagem é texto de atendimento, não cofre. Este módulo nunca lê a
chave de API guardada e nunca executa pedido nenhum.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from vd_assistente_config import diretorio_dados_usuario

_ARQUIVO = "assistente-passagens.jsonl"
CONTEXTO_MAX = 1000
NOME_MAX = 64
SESSAO_MAX = 64
MOTIVO_MAX = 300

ESTADOS = ("pendente", "aceita", "recusada", "concluida")

_RE_SEGREDO = re.compile(r"(sk-[A-Za-z0-9_-]{8,}|ghp_[A-Za-z0-9]{8,}|[A-Za-z0-9_-]{32,})")


def _agora() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _limpar(texto: str) -> str:
    return " ".join((texto or "").split())


@dataclass
class PassagemAssistente:
    """Passagens locais entre prestadores, guardadas fora do repo."""

    _diretorio: Path = field(default_factory=diretorio_dados_usuario, repr=False)
    _relogio: object = field(default=_agora, repr=False)

    @property
    def caminho(self) -> Path:
        return self._diretorio / _ARQUIVO

    def _ler(self) -> list:
        if not self.caminho.exists():
            return []
        itens = []
        try:
            linhas = self.caminho.read_text(encoding="utf-8").splitlines()
        except OSError:
            return []
        for linha in linhas:
            linha = linha.strip()
            if not linha:
                continue
            try:
                item = json.loads(linha)
            except ValueError:
                continue
            if isinstance(item, dict) and "id" in item and "sessao" in item:
                itens.append(item)
        return itens

    def _gravar(self, itens: list) -> None:
        self._diretorio.mkdir(parents=True, exist_ok=True)
        texto = "".join(json.dumps(n, ensure_ascii=False) + "\n" for n in itens)
        self.caminho.write_text(texto, encoding="utf-8")

    def _novo_id(self, itens: list) -> str:
        maior = 0
        for item in itens:
            bruto = str(item.get("id", ""))
            if bruto.startswith("p") and bruto[1:].isdigit():
                maior = max(maior, int(bruto[1:]))
        return "p%d" % (maior + 1)

    def _sem_segredo(self, texto: str, rotulo: str) -> None:
        if _RE_SEGREDO.search(texto or ""):
            raise ValueError("%s parece conter um segredo; remova antes de guardar" % rotulo)

    def criar(self, sessao: str, de: str, para: str, contexto: str) -> dict:
        """Cria uma passagem pendente. Devolve a passagem gravada.

        Recusa sessão, nomes ou contexto vazios, contexto acima do
        teto, passagem pra si mesmo e qualquer texto com cara de
        segredo, sem gravar nada nesses casos.
        """
        sessao = _limpar(sessao)[:SESSAO_MAX]
        de = _limpar(de)[:NOME_MAX]
        para = _limpar(para)[:NOME_MAX]
        contexto = _limpar(contexto)
        if not sessao:
            raise ValueError("sessão vazia: informe a sessão da passagem")
        if not de or not para:
            raise ValueError("informe quem passa e quem recebe o atendimento")
        if de.casefold() == para.casefold():
            raise ValueError("passagem pra si mesmo não faz sentido")
        if not contexto:
            raise ValueError("contexto vazio: escreva o que o próximo precisa saber")
        if len(contexto) > CONTEXTO_MAX:
            raise ValueError("contexto longo demais: máximo de %d caracteres" % CONTEXTO_MAX)
        self._sem_segredo(contexto, "o contexto")
        itens = self._ler()
        passagem = {
            "id": self._novo_id(itens),
            "sessao": sessao,
            "de": de,
            "para": para,
            "contexto": contexto,
            "estado": "pendente",
            "criada_em": self._relogio(),
            "atualizada_em": self._relogio(),
            "motivo": "",
        }
        itens.append(passagem)
        self._gravar(itens)
        return dict(passagem)

    def listar(self, estado: str | None = None, para: str | None = None) -> list:
        """Passagens em ordem de chegada, com filtro opcional."""
        itens = self._ler()
        if estado is not None:
            itens = [i for i in itens if i.get("estado") == estado]
        if para is not None:
            alvo = _limpar(para).casefold()
            itens = [i for i in itens if str(i.get("para", "")).casefold() == alvo]
        return itens

    def _mudar(self, id_: str, novo: str, motivo: str = "") -> dict:
        itens = self._ler()
        for item in itens:
            if item.get("id") == id_:
                atual = item.get("estado")
                permitido = {
                    "aceita": ("pendente",),
                    "recusada": ("pendente",),
                    "concluida": ("aceita",),
                }.get(novo, ())
                if atual not in permitido:
                    raise ValueError(
                        "passagem %s está %s e não pode virar %s" % (id_, atual, novo)
                    )
                item["estado"] = novo
                item["atualizada_em"] = self._relogio()
                if novo == "recusada":
                    item["motivo"] = motivo
                self._gravar(itens)
                return dict(item)
        raise ValueError("passagem não encontrada: %s" % id_)

    def aceitar(self, id_: str) -> dict:
        """Quem recebe confirma que assumiu. Só vale se pendente."""
        return self._mudar(id_, "aceita")

    def recusar(self, id_: str, motivo: str) -> dict:
        """Quem recebe devolve com motivo simples. Só vale se pendente."""
        motivo = _limpar(motivo)
        if not motivo:
            raise ValueError("recusa sem motivo: diga por que não dá pra assumir")
        if len(motivo) > MOTIVO_MAX:
            raise ValueError("motivo longo demais: máximo de %d caracteres" % MOTIVO_MAX)
        self._sem_segredo(motivo, "o motivo")
        return self._mudar(id_, "recusada", motivo)

    def concluir(self, id_: str) -> dict:
        """Fecha a passagem depois de aceita e atendida."""
        return self._mudar(id_, "concluida")

    def texto(self, id_: str) -> str:
        """Passagem em texto simples, pro chamado ou pra conversa."""
        for item in self._ler():
            if item.get("id") == id_:
                linhas = [
                    "Passagem %s (sessão %s): %s -> %s"
                    % (item["id"], item.get("sessao", ""), item.get("de", ""), item.get("para", "")),
                    "Estado: %s" % item.get("estado", ""),
                    "Contexto: %s" % item.get("contexto", ""),
                ]
                if item.get("motivo"):
                    linhas.append("Motivo: %s" % item["motivo"])
                return "\n".join(linhas)
        raise ValueError("passagem não encontrada: %s" % id_)

    def resumo(self) -> dict:
        """Totais simples pro painel, por estado."""
        itens = self._ler()
        totais = {e: 0 for e in ESTADOS}
        for item in itens:
            if item.get("estado") in totais:
                totais[item["estado"]] += 1
        return {"total": len(itens), **totais}
