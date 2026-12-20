# Virtux Desk - recriacao do assistente: politica de novas tentativas (original)
# Guias atuais de chamadas a APIs de IA (qoraapi.com; aliahmed.si, 2026)
# separam a falha que vale repetir da que nao vale: 429 por limite,
# 5xx, 529 de sobrecarga, timeout e falta de rede costumam passar;
# 401, 403 e 404 nao se resolvem repetindo o mesmo pedido. Quando vale,
# a espera cresce dobrando, com jitter pra nao repetir em bloco, e o
# Retry-After do provedor manda quando vem. Aqui isso vira politica
# local do prestador: quantas tentativas no maximo, espera base e teto,
# e um orcamento total de espera por pedido. O estado fica no diretorio
# de dados do usuario, fora do repositorio, e o modulo nunca le a chave
# de API nem chama o provedor: so classifica e decide a espera.
from __future__ import annotations

import json
import random
import re
import time
from pathlib import Path

_ARQUIVO = "assistente-tentativas.json"
_MIN_TENTATIVAS, _MAX_TENTATIVAS, _PADRAO_TENTATIVAS = 1, 5, 3
_MIN_BASE_S, _MAX_BASE_S, _PADRAO_BASE_S = 1, 30, 2
_MIN_TETO_S, _MAX_TETO_S, _PADRAO_TETO_S = 1, 120, 30
_MIN_ORCAMENTO_S, _MAX_ORCAMENTO_S, _PADRAO_ORCAMENTO_S = 10, 300, 90
_SEGREDO_RE = re.compile(
    r"(sk-[A-Za-z0-9_\-]{8,}|api[_ ]?key|senha\s*[:=]|password\s*[:=]|"
    r"token\s*[:=]|bearer\s+[A-Za-z0-9._\-]{8,})",
    re.IGNORECASE,
)
# Categorias no vocabulario do teste de conexao e do motor.
_REPETIVEIS = {"limite", "sobrecarga", "erro_provedor", "timeout", "sem_rede"}
_NAO_REPETIVEIS = {"ok", "sem_chave", "chave_recusada", "sem_permissao",
                   "modelo_nao_encontrado", "pedido_invalido", "sem_cota"}
_STATUS_REPETIVEIS = {408, 429, 500, 502, 503, 504, 529}


def _parece_segredo(texto) -> bool:
    return isinstance(texto, str) and bool(_SEGREDO_RE.search(texto))


def _inteiro(valor, minimo, maximo):
    return (isinstance(valor, int) and not isinstance(valor, bool)
            and minimo <= valor <= maximo)


def classificar(falha) -> str:
    """Devolve 'repetivel', 'nao_repetivel' ou 'desconhecida' pra uma falha.

    Aceita o status numerico (int) ou a categoria em texto usada pelo
    teste de conexao. Qualquer outra coisa falha fechado como
    desconhecida, que nunca repete.
    """
    if isinstance(falha, bool):
        return "desconhecida"
    if isinstance(falha, int):
        return "repetivel" if falha in _STATUS_REPETIVEIS else "nao_repetivel"
    if isinstance(falha, str) and not _parece_segredo(falha):
        nome = falha.strip().lower()
        if nome in _REPETIVEIS:
            return "repetivel"
        if nome in _NAO_REPETIVEIS:
            return "nao_repetivel"
    return "desconhecida"


class TentativasAssistente:
    """Politica local de repetir pedido ao provedor: se vale e quanto esperar."""

    def __init__(self, diretorio_dados, agora=None, aleatorio=None):
        self._dir = Path(diretorio_dados)
        self._caminho = self._dir / _ARQUIVO
        self._agora = agora or time.time
        self._aleatorio = aleatorio or random.random
        self._ligado = True
        self._max_tentativas = _PADRAO_TENTATIVAS
        self._base_s = _PADRAO_BASE_S
        self._teto_s = _PADRAO_TETO_S
        self._orcamento_s = _PADRAO_ORCAMENTO_S
        self._respeitar_retry_after = True
        self._totais = {"permitidas": 0, "recusadas": 0, "espera_total_s": 0}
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
        if isinstance(bruto.get("ligado"), bool):
            self._ligado = bruto["ligado"]
        if _inteiro(bruto.get("max_tentativas"), _MIN_TENTATIVAS, _MAX_TENTATIVAS):
            self._max_tentativas = bruto["max_tentativas"]
        if _inteiro(bruto.get("base_s"), _MIN_BASE_S, _MAX_BASE_S):
            self._base_s = bruto["base_s"]
        if _inteiro(bruto.get("teto_s"), _MIN_TETO_S, _MAX_TETO_S):
            self._teto_s = bruto["teto_s"]
        if _inteiro(bruto.get("orcamento_s"), _MIN_ORCAMENTO_S, _MAX_ORCAMENTO_S):
            self._orcamento_s = bruto["orcamento_s"]
        if isinstance(bruto.get("respeitar_retry_after"), bool):
            self._respeitar_retry_after = bruto["respeitar_retry_after"]
        if self._teto_s < self._base_s:
            self._teto_s = self._base_s
        tot = bruto.get("totais")
        if isinstance(tot, dict):
            for nome in self._totais:
                v = tot.get(nome)
                if isinstance(v, int) and not isinstance(v, bool) and v >= 0:
                    self._totais[nome] = v

    def _salvar(self):
        self._dir.mkdir(parents=True, exist_ok=True)
        dados = {"ligado": self._ligado,
                 "max_tentativas": self._max_tentativas,
                 "base_s": self._base_s, "teto_s": self._teto_s,
                 "orcamento_s": self._orcamento_s,
                 "respeitar_retry_after": self._respeitar_retry_after,
                 "totais": dict(self._totais)}
        tmp = self._caminho.with_suffix(".tmp")
        tmp.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self._caminho)

    def configurar(self, ligado=None, max_tentativas=None, base_s=None,
                   teto_s=None, orcamento_s=None, respeitar_retry_after=None):
        """Troca a politica com validacao; nada muda se algo vier fora da faixa."""
        if ligado is not None and not isinstance(ligado, bool):
            return {"ok": False, "motivo_recusa": "ligado_invalido"}
        if max_tentativas is not None and not _inteiro(
                max_tentativas, _MIN_TENTATIVAS, _MAX_TENTATIVAS):
            return {"ok": False, "motivo_recusa": "max_tentativas_fora_da_faixa"}
        if base_s is not None and not _inteiro(base_s, _MIN_BASE_S, _MAX_BASE_S):
            return {"ok": False, "motivo_recusa": "base_fora_da_faixa"}
        if teto_s is not None and not _inteiro(teto_s, _MIN_TETO_S, _MAX_TETO_S):
            return {"ok": False, "motivo_recusa": "teto_fora_da_faixa"}
        if orcamento_s is not None and not _inteiro(
                orcamento_s, _MIN_ORCAMENTO_S, _MAX_ORCAMENTO_S):
            return {"ok": False, "motivo_recusa": "orcamento_fora_da_faixa"}
        if respeitar_retry_after is not None and not isinstance(respeitar_retry_after, bool):
            return {"ok": False, "motivo_recusa": "retry_after_invalido"}
        nova_base = self._base_s if base_s is None else base_s
        novo_teto = self._teto_s if teto_s is None else teto_s
        if novo_teto < nova_base:
            return {"ok": False, "motivo_recusa": "teto_menor_que_a_base"}
        if ligado is not None:
            self._ligado = ligado
        if max_tentativas is not None:
            self._max_tentativas = max_tentativas
        if base_s is not None:
            self._base_s = base_s
        if teto_s is not None:
            self._teto_s = teto_s
        if orcamento_s is not None:
            self._orcamento_s = orcamento_s
        if respeitar_retry_after is not None:
            self._respeitar_retry_after = respeitar_retry_after
        self._salvar()
        return {"ok": True}

    def decidir(self, tentativa_atual, falha, retry_after_s=None, decorrido_s=0):
        """So consulta: diz se pode tentar de novo e quanto esperar.

        tentativa_atual e a tentativa que acabou de falhar, comecando em 1.
        A espera usa jitter completo sobre o teto exponencial; o
        Retry-After, quando respeitado e maior, manda no lugar dela.
        Nada e contado aqui: quem chama usa registrar() ao agir.
        """
        base = {"pode_tentar": False, "espera_s": 0, "motivo_recusa": None,
                "classe": classificar(falha)}
        if not self._ligado:
            base["motivo_recusa"] = "politica_desligada"
            return base
        if not _inteiro(tentativa_atual, 1, 999):
            base["motivo_recusa"] = "tentativa_invalida"
            return base
        if base["classe"] != "repetivel":
            base["motivo_recusa"] = ("falha_desconhecida"
                                     if base["classe"] == "desconhecida"
                                     else "falha_nao_repetivel")
            return base
        if tentativa_atual >= self._max_tentativas:
            base["motivo_recusa"] = "limite_de_tentativas"
            return base
        if isinstance(decorrido_s, bool) or not isinstance(decorrido_s, (int, float)) \
                or decorrido_s < 0:
            base["motivo_recusa"] = "decorrido_invalido"
            return base
        teto_exponencial = min(self._teto_s,
                               self._base_s * (2 ** (tentativa_atual - 1)))
        fracao = self._aleatorio()
        if isinstance(fracao, bool) or not isinstance(fracao, (int, float)) \
                or not (0 <= fracao <= 1):
            fracao = 0.5
        espera = round(float(fracao) * teto_exponencial, 3)
        if self._respeitar_retry_after and retry_after_s is not None:
            if isinstance(retry_after_s, bool) \
                    or not isinstance(retry_after_s, (int, float)) \
                    or retry_after_s < 0:
                base["motivo_recusa"] = "retry_after_invalido"
                return base
            if retry_after_s > espera:
                espera = round(min(float(retry_after_s), float(self._teto_s)), 3)
        if decorrido_s + espera > self._orcamento_s:
            base["motivo_recusa"] = "orcamento_esgotado"
            return base
        base["pode_tentar"] = True
        base["espera_s"] = espera
        return base

    def registrar(self, decisao):
        """Conta uma decisao ja tomada; recusada nao ganha espera."""
        if not isinstance(decisao, dict) or "pode_tentar" not in decisao:
            return {"ok": False, "motivo_recusa": "decisao_invalida"}
        if decisao["pode_tentar"]:
            espera = decisao.get("espera_s")
            if isinstance(espera, bool) or not isinstance(espera, (int, float)) \
                    or espera < 0:
                return {"ok": False, "motivo_recusa": "espera_invalida"}
            self._totais["permitidas"] += 1
            self._totais["espera_total_s"] += int(round(float(espera)))
        else:
            self._totais["recusadas"] += 1
        self._salvar()
        return {"ok": True}

    def estado(self):
        return {"ligado": self._ligado,
                "max_tentativas": self._max_tentativas,
                "base_s": self._base_s, "teto_s": self._teto_s,
                "orcamento_s": self._orcamento_s,
                "respeitar_retry_after": self._respeitar_retry_after,
                "totais": dict(self._totais)}

    def resumo(self):
        e = self.estado()
        return {"ligado": e["ligado"], "max_tentativas": e["max_tentativas"],
                "espera": f'{e["base_s"]}s ate {e["teto_s"]}s',
                "orcamento_s": e["orcamento_s"], "totais": e["totais"]}

    def texto(self):
        e = self.estado()
        return "\n".join([
            f"Novas tentativas: {'ligadas' if e['ligado'] else 'desligadas'}",
            f"Maximo por pedido: {e['max_tentativas']} tentativas",
            f"Espera: comeca em {e['base_s']}s, dobra ate {e['teto_s']}s, "
            f"orcamento total de {e['orcamento_s']}s",
            f"Retry-After do provedor: "
            f"{'respeitado' if e['respeitar_retry_after'] else 'ignorado'}",
        ])
