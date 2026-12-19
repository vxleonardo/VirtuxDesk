"""Fila local de pedidos do assistente de IA do Virtux Desk.

Módulo original do projeto de recriação do Virtux Desk. Nos painéis de
suporte remoto (TeamViewer, comparativos de 2026), pedidos que chegam
com o canal ocupado não se perdem: entram numa fila de serviço e são
atendidos em ordem. Aqui a fila é local, na máquina do prestador, e
guarda só pedidos do assistente que ainda não puderam entrar na ponte
(assistente ocupado, sessão trocando ou prestador confirmando outro
pedido).

Regras desta camada:
- a fila mora no diretório de dados do usuário, fora do repo, em
  `assistente-fila.json`; nada de rede e nada de backend;
- `enfileirar()` só guarda: nunca executa. Quem executa é a ponte, pelo
  caminho normal, quando o prestador atender o próximo da fila;
- pedido vazio, longo demais (acima de 2000 caracteres) ou de origem
  desconhecida é recusado; pedido com a chave de API no texto é
  recusado, e qualquer texto guardado passa pela troca da chave pela
  máscara antes de gravar (defesa em profundidade);
- cada pedido nasce com prazo (padrão 15 minutos, faixa 1 a 120):
  vencido, ele sai da fila na leitura e nunca é atendido;
- `proximo()` só espia o mais antigo válido; `atender_proximo()`
  retira e devolve esse mesmo pedido; `cancelar()` retira um pelo
  identificador e `limpar()` esvazia a fila;
- o relógio é injetável pra teste: os métodos aceitam `agora` em
  segundos (epoch); sem ele, usa o relógio do sistema.
"""

from __future__ import annotations

import json
import time
import uuid
from pathlib import Path

from vd_assistente_config import ConfigAssistente

_ARQUIVO_FILA = "assistente-fila.json"
_ORIGENS_VALIDAS = ("texto", "voz", "atalho")
_TEXTO_MAXIMO = 2000
_PRAZO_PADRAO_MIN = 15
_PRAZO_MINIMO_MIN = 1
_PRAZO_MAXIMO_MIN = 120


def _agora_padrao() -> float:
    return time.time()


def _validar_prazo(valor) -> int:
    if isinstance(valor, bool) or not isinstance(valor, int):
        raise ValueError("prazo precisa ser um número inteiro de minutos: %r" % (valor,))
    if valor < _PRAZO_MINIMO_MIN or valor > _PRAZO_MAXIMO_MIN:
        raise ValueError(
            "prazo fora da faixa %d..%d minutos: %r"
            % (_PRAZO_MINIMO_MIN, _PRAZO_MAXIMO_MIN, valor))
    return valor


class FilaAssistente:
    """Fila local e temporária de pedidos pendentes do assistente."""

    def __init__(self, config: ConfigAssistente | None = None) -> None:
        self.config = config or ConfigAssistente.carregar()
        self._itens: list[dict] = []
        self._carregar()

    # ----- caminhos e persistência -----------------------------------

    @property
    def caminho_fila(self) -> Path:
        return self.config._diretorio / _ARQUIVO_FILA

    def _carregar(self) -> None:
        if not self.caminho_fila.exists():
            self._itens = []
            return
        try:
            dados = json.loads(self.caminho_fila.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self._itens = []
            return
        brutos = dados.get("itens", []) if isinstance(dados, dict) else []
        itens = []
        for bruto in brutos if isinstance(brutos, list) else []:
            if not isinstance(bruto, dict):
                continue
            texto = str(bruto.get("texto", "")).strip()
            origem = str(bruto.get("origem", ""))
            if not texto or origem not in _ORIGENS_VALIDAS:
                continue
            try:
                criado = float(bruto.get("criado_em", 0))
                expira = float(bruto.get("expira_em", 0))
            except (TypeError, ValueError):
                continue
            itens.append({
                "id": str(bruto.get("id", "")) or uuid.uuid4().hex[:8],
                "texto": texto,
                "origem": origem,
                "criado_em": criado,
                "expira_em": expira,
            })
        self._itens = itens

    def _gravar(self) -> None:
        self.caminho_fila.parent.mkdir(parents=True, exist_ok=True)
        dados = {"itens": self._itens}
        self.caminho_fila.write_text(
            json.dumps(dados, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8")

    # ----- proteção da chave ------------------------------------------

    def _sem_chave(self, texto: str) -> str:
        chave = ""
        try:
            chave = self.config._ler_chave_api()
        except Exception:
            chave = ""
        if chave and chave in texto:
            return texto.replace(chave, self.config.chave_api_mascarada())
        return texto

    def _contem_chave(self, texto: str) -> bool:
        try:
            chave = self.config._ler_chave_api()
        except Exception:
            return False
        return bool(chave) and chave in texto

    # ----- validade -----------------------------------------------------

    def _vigentes(self, agora: float) -> list[dict]:
        return [i for i in self._itens if i["expira_em"] > agora]

    def _podar_expirados(self, agora: float) -> int:
        antes = len(self._itens)
        self._itens = self._vigentes(agora)
        podados = antes - len(self._itens)
        if podados:
            self._gravar()
        return podados

    # ----- operações ----------------------------------------------------

    def enfileirar(self, texto: str, origem: str = "texto",
                   prazo_min: int = _PRAZO_PADRAO_MIN,
                   agora: float | None = None) -> dict:
        """Guarda um pedido no fim da fila. Nunca executa nada."""
        agora = _agora_padrao() if agora is None else float(agora)
        texto = str(texto or "").strip()
        if not texto:
            raise ValueError("pedido vazio não entra na fila")
        if len(texto) > _TEXTO_MAXIMO:
            raise ValueError("pedido longo demais: %d caracteres" % len(texto))
        if origem not in _ORIGENS_VALIDAS:
            raise ValueError("origem desconhecida: %r" % (origem,))
        prazo = _validar_prazo(prazo_min)
        if self._contem_chave(texto):
            raise ValueError("pedido com a chave de API foi recusado")
        self._podar_expirados(agora)
        item = {
            "id": uuid.uuid4().hex[:8],
            "texto": texto,
            "origem": origem,
            "criado_em": agora,
            "expira_em": agora + prazo * 60,
        }
        self._itens.append(item)
        self._gravar()
        return dict(item)

    def listar(self, agora: float | None = None) -> list[dict]:
        """Pedidos vigentes, do mais antigo pro mais novo, sem a chave."""
        agora = _agora_padrao() if agora is None else float(agora)
        self._podar_expirados(agora)
        return [
            {**item, "texto": self._sem_chave(item["texto"])}
            for item in self._itens
        ]

    def proximo(self, agora: float | None = None) -> dict | None:
        """Espia o próximo pedido a atender, sem retirar da fila."""
        itens = self.listar(agora)
        return itens[0] if itens else None

    def atender_proximo(self, agora: float | None = None) -> dict | None:
        """Retira e devolve o pedido mais antigo válido, pra ponte executar."""
        agora = _agora_padrao() if agora is None else float(agora)
        self._podar_expirados(agora)
        if not self._itens:
            return None
        item = self._itens.pop(0)
        self._gravar()
        return {**item, "texto": self._sem_chave(item["texto"])}

    def cancelar(self, identificador: str) -> bool:
        """Retira um pedido pelo identificador. True se ele estava na fila."""
        alvo = str(identificador or "").strip()
        if not alvo:
            return False
        antes = len(self._itens)
        self._itens = [i for i in self._itens if i["id"] != alvo]
        if len(self._itens) == antes:
            return False
        self._gravar()
        return True

    def limpar(self) -> int:
        """Esvazia a fila e devolve quantos pedidos saíram."""
        total = len(self._itens)
        self._itens = []
        self._gravar()
        return total

    def resumo(self, agora: float | None = None) -> dict:
        agora = _agora_padrao() if agora is None else float(agora)
        itens = self.listar(agora)
        por_origem = {origem: 0 for origem in _ORIGENS_VALIDAS}
        for item in itens:
            por_origem[item["origem"]] += 1
        return {
            "pendentes": len(itens),
            "por_origem": por_origem,
            "proximo_id": itens[0]["id"] if itens else "",
            "espera_restante_s": (
                max(0, int(itens[0]["expira_em"] - agora)) if itens else 0),
        }
