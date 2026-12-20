"""Base de conhecimento local do assistente de IA do Virtux Desk.

Módulo original do projeto de recriação do Virtux Desk.

O prestador guarda as soluções que já funcionaram com ele (passos de um
conserto, comando de diagnóstico, texto padrão de retorno) e o painel
entrega os trechos certos como contexto pro assistente, no estilo dos
resumos de sessão que viram referência pros próximos atendimentos. A
base fica no diretório de dados do usuário, fora do repositório, uma
linha JSON por trecho. Trecho com cara de segredo (chave de API ou
token longo) é recusado: conhecimento é texto de atendimento, não
cofre. Este módulo nunca lê a chave de API guardada nem chama o
provedor; ele só guarda, busca e monta o contexto.
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from vd_assistente_config import diretorio_dados_usuario

_ARQUIVO = "assistente-conhecimento.jsonl"
TITULO_MAX = 120
TEXTO_MAX = 2000
ETIQUETAS_MAX = 8
ETIQUETA_MAX = 32
CONTEXTO_MAX = 6000

_RE_SEGREDO = re.compile(r"(sk-[A-Za-z0-9_-]{8,}|ghp_[A-Za-z0-9]{8,}|[A-Za-z0-9_-]{32,})")


def _agora() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _limpar(texto: str) -> str:
    return " ".join((texto or "").split())


def _normalizar(texto: str) -> str:
    """Minúsculas sem acento, pra busca não depender de digitação."""
    bruto = unicodedata.normalize("NFD", (texto or "").lower())
    return "".join(c for c in bruto if unicodedata.category(c) != "Mn")


def _etiquetas_validas(etiquetas) -> list:
    saida = []
    for bruto in etiquetas or []:
        etq = _limpar(str(bruto)).lower()[:ETIQUETA_MAX]
        if etq and etq not in saida:
            saida.append(etq)
    if len(saida) > ETIQUETAS_MAX:
        raise ValueError("etiquetas demais: máximo de %d por trecho" % ETIQUETAS_MAX)
    return saida


@dataclass
class ConhecimentoAssistente:
    """Trechos de solução guardados localmente, fora do repositório."""

    _diretorio: Path = field(default_factory=diretorio_dados_usuario, repr=False)
    _relogio: object = field(default=_agora, repr=False)

    @property
    def caminho(self) -> Path:
        return self._diretorio / _ARQUIVO

    def _ler(self) -> list:
        if not self.caminho.exists():
            return []
        trechos = []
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
            if isinstance(item, dict) and "titulo" in item and "texto" in item:
                trechos.append(item)
        return trechos

    def _gravar(self, trechos: list) -> None:
        self._diretorio.mkdir(parents=True, exist_ok=True)
        texto = "".join(json.dumps(t, ensure_ascii=False) + "\n" for t in trechos)
        self.caminho.write_text(texto, encoding="utf-8")

    def _novo_id(self, trechos: list) -> int:
        maior = 0
        for t in trechos:
            try:
                maior = max(maior, int(t.get("id", 0)))
            except (TypeError, ValueError):
                continue
        return maior + 1

    def adicionar(self, titulo: str, texto: str, etiquetas=None) -> dict:
        """Guarda um trecho novo. Devolve o trecho gravado, com o id.

        Recusa título ou texto vazios, texto acima do teto e qualquer
        campo com cara de segredo, sem gravar nada nesses casos.
        """
        titulo = _limpar(titulo)[:TITULO_MAX]
        texto = _limpar(texto)
        etiquetas = _etiquetas_validas(etiquetas)
        if not titulo:
            raise ValueError("título vazio: dê um nome ao trecho")
        if not texto:
            raise ValueError("texto vazio: escreva a solução do trecho")
        if len(texto) > TEXTO_MAX:
            raise ValueError("texto longo demais: máximo de %d caracteres" % TEXTO_MAX)
        if _RE_SEGREDO.search(titulo) or _RE_SEGREDO.search(texto):
            raise ValueError("o trecho parece conter um segredo; remova antes de guardar")
        trechos = self._ler()
        trecho = {
            "id": self._novo_id(trechos),
            "titulo": titulo,
            "texto": texto,
            "etiquetas": etiquetas,
            "quando": self._relogio(),
            "usos": 0,
        }
        trechos.append(trecho)
        self._gravar(trechos)
        return dict(trecho)

    def listar(self, etiqueta: str | None = None) -> list:
        """Trechos em ordem de chegada, só os da etiqueta se vier uma."""
        trechos = self._ler()
        if etiqueta is None:
            return trechos
        alvo = _limpar(etiqueta).lower()
        return [t for t in trechos if alvo in (t.get("etiquetas") or [])]

    def buscar(self, termo: str) -> list:
        """Busca por palavra no título, no texto e nas etiquetas.

        A comparação ignora maiúsculas e acentos. Termo vazio devolve
        a base inteira. O resultado vem com os trechos mais usados
        primeiro, porque são os que já provaram que funcionam.
        """
        alvo = _normalizar(_limpar(termo))
        trechos = self._ler()
        if not alvo:
            achados = list(trechos)
        else:
            palavras = alvo.split()
            achados = []
            for t in trechos:
                fardo = _normalizar(
                    "%s %s %s"
                    % (t.get("titulo", ""), t.get("texto", ""), " ".join(t.get("etiquetas") or []))
                )
                if all(p in fardo for p in palavras):
                    achados.append(t)
        achados.sort(key=lambda t: (-int(t.get("usos", 0)), int(t.get("id", 0))))
        return achados

    def montar_contexto(self, ids) -> str:
        """Junta os trechos pedidos num texto só, pro painel colar no pedido.

        Cada trecho entra com o título na frente. O total respeita o
        teto de contexto: trecho que não couber inteiro fica de fora e
        é avisado no fim. Marcar uso é separado: quem monta decide se
        conta, chamando `registrar_uso()`.
        """
        trechos = {t.get("id"): t for t in self._ler()}
        linhas = []
        faltando = []
        usado = 0
        for bruto in ids or []:
            try:
                trecho = trechos.get(int(bruto))
            except (TypeError, ValueError):
                trecho = None
            if trecho is None:
                faltando.append(str(bruto))
                continue
            bloco = "## %s\n%s" % (trecho.get("titulo", ""), trecho.get("texto", ""))
            if usado + len(bloco) > CONTEXTO_MAX:
                faltando.append(str(trecho.get("id")))
                continue
            linhas.append(bloco)
            usado += len(bloco)
        if not linhas:
            return "Sem trechos de conhecimento neste pedido."
        saida = "\n\n".join(linhas)
        if faltando:
            saida += "\n\n(Trechos fora do contexto: %s.)" % ", ".join(faltando)
        return saida

    def registrar_uso(self, trecho_id: int) -> dict:
        """Conta mais um uso do trecho. Devolve o trecho atualizado."""
        trechos = self._ler()
        for t in trechos:
            if t.get("id") == trecho_id:
                t["usos"] = int(t.get("usos", 0)) + 1
                self._gravar(trechos)
                return dict(t)
        raise ValueError("trecho não encontrado: %s" % trecho_id)

    def remover(self, trecho_id: int) -> bool:
        """Apaga um trecho pelo id. Devolve True se ele existia."""
        trechos = self._ler()
        ficam = [t for t in trechos if t.get("id") != trecho_id]
        if len(ficam) == len(trechos):
            return False
        self._gravar(ficam)
        return True

    def resumo(self) -> dict:
        """Totais simples da base, pro painel mostrar sem abrir trecho."""
        trechos = self._ler()
        etiquetas = set()
        for t in trechos:
            etiquetas.update(t.get("etiquetas") or [])
        return {
            "trechos": len(trechos),
            "etiquetas": len(etiquetas),
            "usos": sum(int(t.get("usos", 0)) for t in trechos),
        }

    def texto_simples(self) -> str:
        """Resumo em texto simples, pro painel ou pro chamado."""
        r = self.resumo()
        return (
            "Base de conhecimento do assistente: %d trecho(s), "
            "%d etiqueta(s), %d uso(s) registrado(s)."
            % (r["trechos"], r["etiquetas"], r["usos"])
        )
