"""Sinais de saude do aparelho atendido, pro assistente do Virtux Desk.

Modulo original do projeto de recriacao do Virtux Desk. O TeamViewer
Monitoring confere o aparelho com checagens de uso de CPU, memoria
disponivel e espaco em disco, cada uma com um limiar: quando a media
passa do limiar por um periodo, sai um alerta. Aqui a mesma ideia vale
so dentro da sessao do assistente: o painel registra amostras que o
motor da sessao ja mediu (CPU, memoria, disco, bateria e latencia) e
este modulo guarda um historico curto, calcula a media das ultimas
amostras e aponta o que esta no limite antes de o aparelho travar no
meio do atendimento.

Regras desta camada:
- tudo mora no diretorio de dados do usuario, fora do repo; nada de
  rede, nada de backend e o modulo nunca le a chave de API;
- limiares locais do prestador, validados: CPU e memoria em uso ate
  100% (padrao 90), disco livre minimo em % (padrao 10), bateria
  minima em % (padrao 20) e latencia maxima em ms (padrao 300);
- cada amostra so traz os sinais medidos na hora; sinal ausente nao
  entra na media nem gera alerta, e valor fora da faixa e recusado;
- alerta sai da media das ultimas amostras (janela padrao 5), nao de
  um pico isolado, igual as checagens de monitoramento;
- historico curto: guarda no maximo 120 amostras por sessao, as mais
  antigas saem sozinhas; encerrar a sessao limpa o historico dela;
- rotulo de aparelho com cara de segredo e recusado, pra nenhum dado
  sensivel parar no historico por engano;
- `estado()` so consulta; relogio injetavel nos metodos, pra testar
  sem esperar de verdade.
"""

from __future__ import annotations

import json
import re
import time
from pathlib import Path

from vd_assistente_config import ConfigAssistente

_ARQUIVO = "assistente-sinais.json"
_SINAIS = ("cpu", "memoria", "disco_livre", "bateria", "latencia_ms")
_MAX_AMOSTRAS = 120
_JANELA_PADRAO = 5
_SEGREDO = re.compile(
    r"(senha|password|passwd|api[_-]?key|chave[_-]?api|token|segredo|secret)",
    re.IGNORECASE,
)


def _parece_segredo(texto: str) -> bool:
    return bool(_SEGREDO.search(texto or ""))


class SinaisAssistente:
    """Limiares e historico curto dos sinais do aparelho atendido."""

    def __init__(self, config: ConfigAssistente | None = None) -> None:
        self.config = config or ConfigAssistente.carregar()
        self._limiares = self._carregar_limiares()
        self._amostras: dict[str, list[dict]] = self._carregar_amostras()

    # ----- caminhos e persistencia -----------------------------------

    @property
    def _diretorio(self) -> Path:
        return self.config._diretorio

    @property
    def caminho(self) -> Path:
        return self._diretorio / _ARQUIVO

    def _salvar(self) -> None:
        self._diretorio.mkdir(parents=True, exist_ok=True)
        dados = {"limiares": self._limiares, "amostras": self._amostras}
        tmp = self.caminho.with_suffix(".tmp")
        tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        tmp.replace(self.caminho)

    def _padrao(self) -> dict:
        return {"cpu_max": 90, "memoria_max": 90, "disco_livre_min": 10,
                "bateria_min": 20, "latencia_max_ms": 300,
                "janela": _JANELA_PADRAO}

    def _validar(self, limiares: dict) -> dict:
        saida = self._padrao()
        for chave in ("cpu_max", "memoria_max", "disco_livre_min",
                      "bateria_min"):
            if chave in limiares:
                valor = int(limiares[chave])
                if not (1 <= valor <= 100):
                    raise ValueError("%s fora da faixa 1 a 100" % chave)
                saida[chave] = valor
        if "latencia_max_ms" in limiares:
            valor = int(limiares["latencia_max_ms"])
            if not (10 <= valor <= 10000):
                raise ValueError("latencia_max_ms fora da faixa 10 a 10000")
            saida["latencia_max_ms"] = valor
        if "janela" in limiares:
            valor = int(limiares["janela"])
            if not (1 <= valor <= 20):
                raise ValueError("janela fora da faixa 1 a 20")
            saida["janela"] = valor
        return saida

    def _carregar_limiares(self) -> dict:
        try:
            dados = json.loads(self.caminho.read_text(encoding="utf-8"))
            return self._validar(dados.get("limiares", {}))
        except Exception:
            return self._padrao()

    def _carregar_amostras(self) -> dict:
        try:
            dados = json.loads(self.caminho.read_text(encoding="utf-8"))
            bruto = dados.get("amostras", {})
            if not isinstance(bruto, dict):
                return {}
            return {str(k): list(v)[-_MAX_AMOSTRAS:]
                    for k, v in bruto.items() if isinstance(v, list)}
        except Exception:
            return {}

    # ----- limiares ----------------------------------------------------

    def limiares(self) -> dict:
        return dict(self._limiares)

    def definir_limiares(self, **novos) -> dict:
        candidato = dict(self._limiares)
        candidato.update(novos)
        self._limiares = self._validar(candidato)
        self._salvar()
        return self.limiares()

    # ----- amostras ------------------------------------------------------

    def registrar(self, sessao: str, amostra: dict,
                  agora: float | None = None) -> dict:
        sessao = (sessao or "").strip()
        if not sessao:
            raise ValueError("sessao obrigatoria")
        if _parece_segredo(sessao):
            raise ValueError("identificacao da sessao recusada")
        if not isinstance(amostra, dict) or not amostra:
            raise ValueError("amostra vazia")
        limpa: dict[str, float] = {}
        for sinal, valor in amostra.items():
            if sinal not in _SINAIS:
                raise ValueError("sinal desconhecido: %s" % sinal)
            numero = float(valor)
            teto = 10000.0 if sinal == "latencia_ms" else 100.0
            if not (0.0 <= numero <= teto):
                raise ValueError("%s fora da faixa 0 a %d" % (sinal, teto))
            limpa[sinal] = numero
        registro = {"quando": float(agora if agora is not None
                                    else time.time()), **limpa}
        lista = self._amostras.setdefault(sessao, [])
        lista.append(registro)
        del lista[:-_MAX_AMOSTRAS]
        self._salvar()
        return dict(registro)

    def amostras(self, sessao: str) -> list[dict]:
        return [dict(a) for a in self._amostras.get(sessao, [])]

    def encerrar_sessao(self, sessao: str) -> bool:
        if sessao in self._amostras:
            del self._amostras[sessao]
            self._salvar()
            return True
        return False

    # ----- leitura e alertas --------------------------------------------

    def _medias(self, sessao: str) -> dict:
        lista = self._amostras.get(sessao, [])
        janela = self._limiares["janela"]
        recentes = lista[-janela:]
        medias: dict[str, float] = {}
        for sinal in _SINAIS:
            valores = [a[sinal] for a in recentes if sinal in a]
            if valores:
                medias[sinal] = sum(valores) / len(valores)
        return medias

    def alertas(self, sessao: str) -> list[dict]:
        medias = self._medias(sessao)
        lim = self._limiares
        saida: list[dict] = []
        if "cpu" in medias and medias["cpu"] >= lim["cpu_max"]:
            saida.append({"sinal": "cpu", "nivel": "critico",
                          "mensagem": "CPU no limite (media %.0f%%)"
                                      % medias["cpu"]})
        if "memoria" in medias and medias["memoria"] >= lim["memoria_max"]:
            saida.append({"sinal": "memoria", "nivel": "critico",
                          "mensagem": "Memoria no limite (media %.0f%%)"
                                      % medias["memoria"]})
        if "disco_livre" in medias and medias["disco_livre"] <= lim["disco_livre_min"]:
            saida.append({"sinal": "disco_livre", "nivel": "critico",
                          "mensagem": "Pouco espaco em disco (media %.0f%% livre)"
                                      % medias["disco_livre"]})
        if "bateria" in medias and medias["bateria"] <= lim["bateria_min"]:
            saida.append({"sinal": "bateria", "nivel": "aviso",
                          "mensagem": "Bateria baixa (media %.0f%%)"
                                      % medias["bateria"]})
        if "latencia_ms" in medias and medias["latencia_ms"] >= lim["latencia_max_ms"]:
            saida.append({"sinal": "latencia_ms", "nivel": "aviso",
                          "mensagem": "Rede lenta (media %.0f ms)"
                                      % medias["latencia_ms"]})
        return saida

    def estado(self, sessao: str) -> dict:
        lista = self._amostras.get(sessao, [])
        alertas = self.alertas(sessao)
        if not lista:
            situacao = "sem_amostras"
        elif any(a["nivel"] == "critico" for a in alertas):
            situacao = "critico"
        elif alertas:
            situacao = "atencao"
        else:
            situacao = "saudavel"
        return {"sessao": sessao, "amostras": len(lista),
                "medias": {k: round(v, 1)
                           for k, v in self._medias(sessao).items()},
                "alertas": alertas, "situacao": situacao}

    def resumo(self) -> dict:
        sessoes = {s: self.estado(s)["situacao"]
                   for s in self._amostras}
        return {"sessoes": len(sessoes),
                "criticas": sum(1 for v in sessoes.values()
                                if v == "critico"),
                "por_sessao": sessoes}

    def texto_simples(self, sessao: str) -> str:
        est = self.estado(sessao)
        linhas = ["Sinais do aparelho (sessao %s): %s, %d amostras."
                  % (sessao, est["situacao"], est["amostras"])]
        for sinal, media in sorted(est["medias"].items()):
            linhas.append("- %s: media %.0f" % (sinal, media))
        for alerta in est["alertas"]:
            linhas.append("! %s" % alerta["mensagem"])
        return "\n".join(linhas)
