# Virtux Desk - recriacao do assistente: politica de auditoria (original)
# O registro de eventos do assistente nao e automatico nem eterno:
# o prestador decide se ele fica ligado, quais categorias entram e
# por quantos dias cada linha fica guardada. Categoria desconhecida
# nao entra (falha fechada), linha vencida sai na limpeza e linha de
# categoria desligada nem e gravada. A politica fica no diretorio de
# dados do usuario, fora do repositorio, e o modulo nunca le a chave
# de API nem grava evento: ele so responde e filtra.
from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path

_ARQUIVO = "assistente-auditoria.json"
_RETENCAO_MIN = 1
_RETENCAO_MAX = 365
_RETENCAO_PADRAO = 90
CATEGORIAS = (
    "pedido",
    "acao",
    "confirmacao",
    "parada",
    "erro",
    "voz",
    "teste",
    "sistema",
)


def _agora_padrao() -> datetime:
    return datetime.now()


class AuditoriaAssistente:
    """Politica local de registro: ligado, categorias e retencao."""

    def __init__(self, diretorio_dados, agora=None):
        self._dir = Path(diretorio_dados)
        self._caminho = self._dir / _ARQUIVO
        self._agora = agora or _agora_padrao
        self._ligado = True
        self._retencao_dias = _RETENCAO_PADRAO
        self._categorias = {nome: True for nome in CATEGORIAS}
        self._carregar()

    # ---------- persistencia ----------
    def _carregar(self) -> None:
        try:
            bruto = json.loads(self._caminho.read_text(encoding="utf-8"))
        except Exception:
            return
        if not isinstance(bruto, dict):
            return
        if isinstance(bruto.get("ligado"), bool):
            self._ligado = bruto["ligado"]
        ret = bruto.get("retencao_dias")
        if isinstance(ret, int) and not isinstance(ret, bool):
            if _RETENCAO_MIN <= ret <= _RETENCAO_MAX:
                self._retencao_dias = ret
        cats = bruto.get("categorias")
        if isinstance(cats, dict):
            for nome in CATEGORIAS:
                if isinstance(cats.get(nome), bool):
                    self._categorias[nome] = cats[nome]

    def _salvar(self) -> None:
        self._dir.mkdir(parents=True, exist_ok=True)
        dados = {
            "ligado": self._ligado,
            "retencao_dias": self._retencao_dias,
            "categorias": dict(self._categorias),
        }
        self._caminho.write_text(
            json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8"
        )

    # ---------- configuracao ----------
    def configurar(self, ligado=None, retencao_dias=None, categorias=None) -> dict:
        if ligado is not None and not isinstance(ligado, bool):
            raise ValueError("ligado_invalido")
        if retencao_dias is not None:
            if (
                not isinstance(retencao_dias, int)
                or isinstance(retencao_dias, bool)
                or not (_RETENCAO_MIN <= retencao_dias <= _RETENCAO_MAX)
            ):
                raise ValueError("retencao_invalida")
        novas = None
        if categorias is not None:
            if not isinstance(categorias, dict):
                raise ValueError("categorias_invalidas")
            for nome, valor in categorias.items():
                if nome not in CATEGORIAS or not isinstance(valor, bool):
                    raise ValueError("categoria_invalida")
            novas = categorias
        if ligado is not None:
            self._ligado = ligado
        if retencao_dias is not None:
            self._retencao_dias = retencao_dias
        if novas:
            self._categorias.update(novas)
        self._salvar()
        return self.resumo()

    def resumo(self) -> dict:
        return {
            "ligado": self._ligado,
            "retencao_dias": self._retencao_dias,
            "categorias": dict(self._categorias),
            "categorias_ligadas": sum(1 for v in self._categorias.values() if v),
        }

    # ---------- consulta e filtro ----------
    def deve_registrar(self, categoria) -> bool:
        if not self._ligado:
            return False
        return self._categorias.get(categoria) is True

    def _vencido(self, evento) -> bool:
        try:
            quando = datetime.fromisoformat(evento["quando"])
        except Exception:
            return True
        limite = self._agora() - timedelta(days=self._retencao_dias)
        return quando < limite

    def filtrar(self, eventos):
        """Devolve (mantidos, descartados) aplicando categoria e retencao."""
        mantidos, descartados = [], 0
        for evento in eventos or []:
            if not isinstance(evento, dict):
                descartados += 1
                continue
            if not self.deve_registrar(evento.get("tipo")):
                descartados += 1
                continue
            if self._vencido(evento):
                descartados += 1
                continue
            mantidos.append(evento)
        return mantidos, descartados

    def limpar_vencidos(self, eventos):
        mantidos, _ = self.filtrar(eventos)
        return mantidos
