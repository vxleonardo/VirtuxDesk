"""Avaliação das respostas do assistente de IA do Virtux Desk.

Módulo original do projeto de recriação do Virtux Desk.

Sem avaliar as respostas, o prestador não sabe se o modelo escolhido
está ajudando ou atrapalhando. Aqui ele marca cada resposta com bom
ou ruim, num toque; voto ruim pede um motivo da lista, porque "ruim"
sozinho não diz o que corrigir. Vale uma avaliação por referência
(pedido ou resposta): registrar de novo na mesma referência troca o
voto, e trocar pra bom descarta o motivo do voto ruim. As avaliações
ficam no diretório de dados do usuário, fora do repositório, e o
resumo por modelo mostra totais e a fração de boas pra ajudar a
decidir se mantém ou troca o modelo. Comentário com cara de segredo
(chave de API ou token longo) é recusado: avaliação é retorno de
qualidade, não cofre. Este módulo nunca lê a chave de API guardada
e nunca chama o provedor.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from vd_assistente_config import diretorio_dados_usuario

_ARQUIVO = "assistente-avaliacoes.json"
REFERENCIA_MAX = 64
MODELO_MAX = 120
COMENTARIO_MAX = 300

VOTOS = ("bom", "ruim")

MOTIVOS_RUIM = {
    "resposta_errada": "Resposta errada ou inventada",
    "nao_entendeu": "Não entendeu o pedido",
    "acao_errada": "Fez ou sugeriu a ação errada",
    "demorou": "Demorou demais",
    "incompleta": "Resposta incompleta",
    "outro": "Outro motivo",
}

_RE_SEGREDO = re.compile(r"(sk-[A-Za-z0-9_-]{8,}|ghp_[A-Za-z0-9]{8,}|[A-Za-z0-9_-]{32,})")


def _agora() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _limpar(texto: str) -> str:
    return " ".join((texto or "").split())


@dataclass
class AvaliacaoAssistente:
    """Avaliações locais das respostas, guardadas fora do repo."""

    _diretorio: Path = field(default_factory=diretorio_dados_usuario, repr=False)
    _relogio: object = field(default=_agora, repr=False)

    @property
    def caminho(self) -> Path:
        return self._diretorio / _ARQUIVO

    def _ler(self) -> list:
        if not self.caminho.exists():
            return []
        try:
            dados = json.loads(self.caminho.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        if not isinstance(dados, list):
            return []
        return [d for d in dados if isinstance(d, dict) and "referencia" in d]

    def _gravar(self, itens: list) -> None:
        self._diretorio.mkdir(parents=True, exist_ok=True)
        texto = json.dumps(itens, ensure_ascii=False, indent=2)
        self.caminho.write_text(texto + "\n", encoding="utf-8")

    def _sem_segredo(self, texto: str, rotulo: str) -> None:
        if _RE_SEGREDO.search(texto or ""):
            raise ValueError("%s parece conter um segredo; remova antes de guardar" % rotulo)

    def registrar(self, referencia: str, modelo: str, voto: str,
                  motivo: str = "", comentario: str = "") -> dict:
        """Registra ou troca a avaliação de uma referência.

        Voto bom não leva motivo nem precisa dele. Voto ruim exige um
        motivo de MOTIVOS_RUIM. Registrar de novo na mesma referência
        substitui a avaliação anterior, sem duplicar.
        """
        referencia = _limpar(referencia)[:REFERENCIA_MAX]
        modelo = _limpar(modelo)[:MODELO_MAX]
        voto = _limpar(voto).casefold()
        motivo = _limpar(motivo).casefold()
        comentario = _limpar(comentario)
        if not referencia:
            raise ValueError("referência vazia: diga qual resposta está avaliando")
        if not modelo:
            raise ValueError("modelo vazio: diga qual modelo respondeu")
        if voto not in VOTOS:
            raise ValueError("voto inválido: %r (esperado um de %s)" % (voto, VOTOS))
        if voto == "ruim":
            if motivo not in MOTIVOS_RUIM:
                raise ValueError(
                    "voto ruim pede um motivo: %s" % ", ".join(MOTIVOS_RUIM)
                )
        else:
            motivo = ""
        if len(comentario) > COMENTARIO_MAX:
            raise ValueError(
                "comentário longo demais: máximo de %d caracteres" % COMENTARIO_MAX
            )
        self._sem_segredo(comentario, "o comentário")
        itens = self._ler()
        registro = {
            "referencia": referencia,
            "modelo": modelo,
            "voto": voto,
            "motivo": motivo,
            "comentario": comentario,
            "avaliada_em": self._relogio(),
        }
        for indice, item in enumerate(itens):
            if item.get("referencia") == referencia:
                itens[indice] = registro
                self._gravar(itens)
                return dict(registro)
        itens.append(registro)
        self._gravar(itens)
        return dict(registro)

    def remover(self, referencia: str) -> bool:
        """Apaga a avaliação de uma referência. True se havia uma."""
        referencia = _limpar(referencia)[:REFERENCIA_MAX]
        itens = self._ler()
        novos = [i for i in itens if i.get("referencia") != referencia]
        if len(novos) == len(itens):
            return False
        self._gravar(novos)
        return True

    def listar(self, modelo: str | None = None, voto: str | None = None) -> list:
        """Avaliações em ordem de registro, com filtros opcionais."""
        itens = self._ler()
        if modelo is not None:
            alvo = _limpar(modelo).casefold()
            itens = [i for i in itens if str(i.get("modelo", "")).casefold() == alvo]
        if voto is not None:
            itens = [i for i in itens if i.get("voto") == voto]
        return itens

    def _totais(self, itens: list) -> dict:
        boas = sum(1 for i in itens if i.get("voto") == "bom")
        ruins = sum(1 for i in itens if i.get("voto") == "ruim")
        total = boas + ruins
        return {
            "total": total,
            "boas": boas,
            "ruins": ruins,
            "fracao_boas": round(boas / total, 3) if total else None,
        }

    def resumo(self) -> dict:
        """Totais gerais pro painel."""
        return self._totais(self._ler())

    def resumo_por_modelo(self) -> list:
        """Um retrato por modelo, do mais avaliado pro menos."""
        por_modelo: dict = {}
        for item in self._ler():
            por_modelo.setdefault(str(item.get("modelo", "")), []).append(item)
        retratos = []
        for modelo, itens in por_modelo.items():
            retrato = {"modelo": modelo}
            retrato.update(self._totais(itens))
            retratos.append(retrato)
        retratos.sort(key=lambda r: (-r["total"], r["modelo"]))
        return retratos

    def motivos_ruins(self, modelo: str | None = None) -> dict:
        """Contagem dos motivos dos votos ruins, pra ver o que corrigir."""
        contagem = {chave: 0 for chave in MOTIVOS_RUIM}
        for item in self.listar(modelo=modelo, voto="ruim"):
            if item.get("motivo") in contagem:
                contagem[item["motivo"]] += 1
        return contagem

    def texto(self, modelo: str | None = None) -> str:
        """Resumo em texto simples, pro chamado ou pra conversa."""
        if modelo is not None:
            alvo = _limpar(modelo)
            retratos = [r for r in self.resumo_por_modelo()
                        if r["modelo"].casefold() == alvo.casefold()]
            if not retratos:
                return "Sem avaliações pro modelo %s." % alvo
            r = retratos[0]
            linhas = [
                "Avaliações de %s: %d no total, %d boas e %d ruins."
                % (r["modelo"], r["total"], r["boas"], r["ruins"])
            ]
            motivos = self.motivos_ruins(modelo=r["modelo"])
            for chave, quantidade in motivos.items():
                if quantidade:
                    linhas.append("- %s: %d" % (MOTIVOS_RUIM[chave], quantidade))
            return "\n".join(linhas)
        geral = self.resumo()
        if not geral["total"]:
            return "Sem avaliações ainda."
        linhas = [
            "Avaliações do assistente: %d no total, %d boas e %d ruins."
            % (geral["total"], geral["boas"], geral["ruins"])
        ]
        for r in self.resumo_por_modelo():
            linhas.append(
                "- %s: %d avaliações, %d boas" % (r["modelo"], r["total"], r["boas"])
            )
        return "\n".join(linhas)
