# Virtux Desk - recriacao do assistente: uso e custo estimado (original)
# Controle local de consumo do assistente de IA: o prestador cadastra o
# preco de cada modelo (centavos por 1.000 tokens de entrada e de saida),
# o uso e registrado por pedido e o custo e estimado a partir dos totais.
# Nenhum preco fica fixo no codigo, o modulo nunca chama o provedor,
# nunca le a chave de API e guarda tudo no diretorio de dados do
# usuario, fora do repositorio.
from __future__ import annotations

import json
import math
import re
import unicodedata
from datetime import datetime
from pathlib import Path

_ARQUIVO = "assistente-custo.json"
_TETO_MAXIMO_CENTAVOS = 10_000_000
_TOKENS_MAXIMO_POR_PEDIDO = 10_000_000
_MODELO_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,79}$")
_SUSPEITO_RE = re.compile(r"(sk-[a-z0-9]|api[_-]?key|senha|password|bearer\s)", re.I)


def _normalizar(texto: str) -> str:
    return unicodedata.normalize("NFKC", str(texto or "")).strip()


def _reais(centavos: int) -> str:
    return f"{centavos / 100:.2f}".replace(".", ",")


def _parece_segredo(texto: str) -> bool:
    return bool(_SUSPEITO_RE.search(str(texto or "")))


class CustoAssistente:
    """Uso e custo estimado do assistente, guardados localmente."""

    def __init__(self, diretorio_dados):
        self._dir = Path(diretorio_dados)
        self._caminho = self._dir / _ARQUIVO
        self._precos: dict[str, tuple[int, int]] = {}
        self._teto_mensal = 0
        self._uso: list[dict] = []
        self._carregar()

    # ---------- persistencia ----------
    def _carregar(self) -> None:
        try:
            bruto = json.loads(self._caminho.read_text(encoding="utf-8"))
        except Exception:
            return
        if not isinstance(bruto, dict):
            return
        precos = bruto.get("precos")
        if isinstance(precos, dict):
            for modelo, par in precos.items():
                ok, _ = self._validar_preco(modelo, par)
                if ok:
                    self._precos[_normalizar(modelo)] = (int(par[0]), int(par[1]))
        teto = bruto.get("teto_mensal_centavos")
        if isinstance(teto, int) and 0 <= teto <= _TETO_MAXIMO_CENTAVOS:
            self._teto_mensal = teto
        uso = bruto.get("uso")
        if isinstance(uso, list):
            for item in uso:
                if self._uso_valido(item):
                    self._uso.append(item)

    def _salvar(self) -> None:
        self._dir.mkdir(parents=True, exist_ok=True)
        dados = {
            "precos": {m: [p[0], p[1]] for m, p in sorted(self._precos.items())},
            "teto_mensal_centavos": self._teto_mensal,
            "uso": self._uso,
        }
        self._caminho.write_text(
            json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8"
        )

    # ---------- validacao ----------
    @staticmethod
    def _validar_preco(modelo, par):
        nome = _normalizar(modelo)
        if not nome or not _MODELO_RE.match(nome) or _parece_segredo(nome):
            return False, "Nome de modelo invalido."
        if (
            not isinstance(par, (list, tuple))
            or len(par) != 2
            or not all(isinstance(v, int) and not isinstance(v, bool) for v in par)
            or not all(0 <= v <= 1_000_000 for v in par)
        ):
            return False, "Preco precisa de dois valores em centavos por 1.000 tokens, de 0 a 1.000.000."
        return True, ""

    @staticmethod
    def _uso_valido(item) -> bool:
        return (
            isinstance(item, dict)
            and isinstance(item.get("modelo"), str)
            and bool(_MODELO_RE.match(item["modelo"]))
            and isinstance(item.get("entrada"), int)
            and isinstance(item.get("saida"), int)
            and 0 <= item["entrada"] <= _TOKENS_MAXIMO_POR_PEDIDO
            and 0 <= item["saida"] <= _TOKENS_MAXIMO_POR_PEDIDO
            and isinstance(item.get("quando"), str)
            and len(item["quando"]) >= 7
        )

    # ---------- configuracao ----------
    def definir_preco(self, modelo, entrada_cent_por_1k, saida_cent_por_1k):
        par = (entrada_cent_por_1k, saida_cent_por_1k)
        ok, motivo = self._validar_preco(modelo, par)
        if not ok:
            return False, motivo
        self._precos[_normalizar(modelo)] = (int(par[0]), int(par[1]))
        self._salvar()
        return True, "Preco guardado."

    def remover_preco(self, modelo) -> bool:
        nome = _normalizar(modelo)
        if nome not in self._precos:
            return False
        del self._precos[nome]
        self._salvar()
        return True

    def precos(self) -> dict:
        return {m: (p[0], p[1]) for m, p in sorted(self._precos.items())}

    def definir_teto_mensal(self, centavos):
        if (
            not isinstance(centavos, int)
            or isinstance(centavos, bool)
            or not 0 <= centavos <= _TETO_MAXIMO_CENTAVOS
        ):
            return False, "Teto mensal precisa ser de 0 (sem teto) a 10.000.000 centavos."
        self._teto_mensal = centavos
        self._salvar()
        return True, "Teto mensal guardado."

    def teto_mensal_centavos(self) -> int:
        return self._teto_mensal

    # ---------- registro de uso ----------
    def registrar(self, modelo, tokens_entrada, tokens_saida, quando=None):
        nome = _normalizar(modelo)
        if not nome or not _MODELO_RE.match(nome) or _parece_segredo(nome):
            return False, "Nome de modelo invalido."
        for valor in (tokens_entrada, tokens_saida):
            if (
                not isinstance(valor, int)
                or isinstance(valor, bool)
                or not 0 <= valor <= _TOKENS_MAXIMO_POR_PEDIDO
            ):
                return False, "Tokens precisam ser numeros de 0 a 10.000.000 por pedido."
        if tokens_entrada == 0 and tokens_saida == 0:
            return False, "Pedido sem tokens nao entra no uso."
        instante = quando or datetime.now()
        item = {
            "modelo": nome,
            "entrada": int(tokens_entrada),
            "saida": int(tokens_saida),
            "quando": instante.isoformat(timespec="seconds"),
        }
        self._uso.append(item)
        self._salvar()
        return True, "Uso registrado."

    # ---------- calculo ----------
    @staticmethod
    def _custo_centavos(preco, entrada: int, saida: int) -> int:
        if preco is None:
            return 0
        bruto = entrada * preco[0] + saida * preco[1]
        return math.ceil(bruto / 1000) if bruto > 0 else 0

    def _totais(self, mes: str | None):
        totais: dict[str, dict] = {}
        for item in self._uso:
            if mes and not item["quando"].startswith(mes):
                continue
            atual = totais.setdefault(
                item["modelo"], {"entrada": 0, "saida": 0, "pedidos": 0}
            )
            atual["entrada"] += item["entrada"]
            atual["saida"] += item["saida"]
            atual["pedidos"] += 1
        for modelo, atual in totais.items():
            atual["custo_centavos"] = self._custo_centavos(
                self._precos.get(modelo), atual["entrada"], atual["saida"]
            )
            atual["sem_preco"] = modelo not in self._precos
        return totais

    def resumo(self, mes: str | None = None) -> dict:
        mes_ref = mes or datetime.now().strftime("%Y-%m")
        totais = self._totais(mes_ref)
        custo = sum(t["custo_centavos"] for t in totais.values())
        entrada = sum(t["entrada"] for t in totais.values())
        saida = sum(t["saida"] for t in totais.values())
        pedidos = sum(t["pedidos"] for t in totais.values())
        percentual = None
        if self._teto_mensal > 0:
            percentual = round(custo * 100 / self._teto_mensal, 1)
        return {
            "mes": mes_ref,
            "pedidos": pedidos,
            "tokens_entrada": entrada,
            "tokens_saida": saida,
            "custo_centavos": custo,
            "teto_mensal_centavos": self._teto_mensal,
            "percentual_do_teto": percentual,
            "nivel": self.nivel(mes_ref),
            "por_modelo": totais,
            "modelos_sem_preco": sorted(
                m for m, t in totais.items() if t["sem_preco"]
            ),
        }

    def nivel(self, mes: str | None = None) -> str:
        if self._teto_mensal <= 0:
            return "sem_teto"
        mes_ref = mes or datetime.now().strftime("%Y-%m")
        custo = sum(
            t["custo_centavos"] for t in self._totais(mes_ref).values()
        )
        if custo >= self._teto_mensal:
            return "atingido"
        if custo >= self._teto_mensal * 0.8:
            return "atencao"
        return "ok"

    def pode_pedir(self, modelo):
        """So consulta: diz se o teto do mes ainda deixa pedir."""
        nome = _normalizar(modelo)
        if self.nivel() == "atingido":
            return False, "Teto mensal de custo atingido. Ajuste o teto no painel pra continuar."
        if nome and nome not in self._precos:
            return True, "Sem preco cadastrado pra este modelo: o uso entra sem custo estimado."
        return True, "Dentro do teto do mes."

    def limpar_uso(self, mes: str | None = None) -> int:
        if not mes:
            quantidade = len(self._uso)
            self._uso = []
        else:
            antes = len(self._uso)
            self._uso = [i for i in self._uso if not i["quando"].startswith(mes)]
            quantidade = antes - len(self._uso)
        self._salvar()
        return quantidade

    def texto_simples(self, mes: str | None = None) -> str:
        r = self.resumo(mes)
        linhas = [
            f"Uso do assistente em {r['mes']}: {r['pedidos']} pedido(s), "
            f"{r['tokens_entrada']} tokens de entrada e {r['tokens_saida']} de saida.",
            f"Custo estimado: R$ {_reais(r['custo_centavos'])}.",
        ]
        if r["teto_mensal_centavos"] > 0:
            linhas.append(
                f"Teto do mes: R$ {_reais(r['teto_mensal_centavos'])} "
                f"({r['percentual_do_teto']}% usado, nivel {r['nivel']})."
            )
        else:
            linhas.append("Sem teto mensal definido.")
        for modelo in r["modelos_sem_preco"]:
            linhas.append(f"Modelo sem preco cadastrado: {modelo} (custo nao estimado).")
        return "\n".join(linhas)
