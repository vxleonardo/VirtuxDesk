"""Alertas do painel do assistente de IA do Virtux Desk.

Módulo original do projeto de recriação do Virtux Desk. No TeamViewer
Monitoring, o painel junta os alertas num lugar só, com estado
(detectado, reconhecido, resolvido), histórico e totais de abertos e
de novos nas últimas 24 horas, pra quem administra não precisar caçar
problema tela por tela. Aqui a mesma ideia vale pro assistente, na
máquina do prestador e sem rede:

- as fontes são injetáveis: cada fonte é uma função que devolve uma
  lista de achados ``{"tipo": ..., "gravidade": ..., "texto": ...}``;
  este módulo não sabe de onde o achado veio e não lê nenhum outro
  arquivo além do seu próprio estado;
- alertas nascem de achados de prontidão (problema ou aviso), de
  limites de uso perto do teto ou já atingidos, de pedidos da fila
  perto de vencer e de pendências abertas de prioridade alta;
- cada alerta tem identificador estável, montado do tipo e do texto:
  o mesmo achado em duas coletas é o mesmo alerta, sem duplicar;
- o estado de cada alerta (novo, reconhecido, resolvido) e o
  histórico das trocas moram em `assistente-alertas.json`, no
  diretório de dados do usuário, fora do repo;
- alerta resolvido que volta a aparecer numa coleta nova reabre
  sozinho como novo; alerta que some da coleta não é resolvido por
  conta própria, quem resolve é o prestador;
- texto com cara de segredo (chave de API, senha declarada) é
  recusado: alerta nenhum guarda segredo, e este módulo nunca lê a
  chave de API.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from vd_assistente_config import ConfigAssistente

_ARQUIVO_ALERTAS = "assistente-alertas.json"

GRAVIDADES = ("info", "aviso", "critico")
ESTADOS = ("novo", "reconhecido", "resolvido")

_ORDEM_GRAVIDADE = {"critico": 0, "aviso": 1, "info": 2}

# Texto com cara de segredo nunca vira alerta.
_RE_SEGREDO = re.compile(
    r"(sk-[A-Za-z0-9_-]{8,}|ghp_[A-Za-z0-9]{8,}|senha\s*[:=]\s*\S+"
    r"|api[-_ ]?key\s*[:=]\s*\S+)",
    re.IGNORECASE)


def _agora_padrao() -> datetime:
    return datetime.now(timezone.utc)


def _instante(texto: str) -> datetime | None:
    try:
        valor = datetime.fromisoformat(str(texto))
    except ValueError:
        return None
    if valor.tzinfo is None:
        valor = valor.replace(tzinfo=timezone.utc)
    return valor


def _identificador(tipo: str, texto: str) -> str:
    base = "%s|%s" % (tipo.strip().lower(), " ".join(texto.split()).lower())
    return hashlib.sha256(base.encode("utf-8")).hexdigest()[:16]


class AlertasAssistente:
    """Central local de alertas do painel do assistente."""

    def __init__(self, config: ConfigAssistente | None = None,
                 agora=None) -> None:
        self.config = config or ConfigAssistente.carregar()
        self._agora = agora or _agora_padrao
        # id -> {"estado": ..., "visto_em": ..., "historico": [...]}
        self._registros: dict = {}
        self._carregar()

    # ----- caminho e persistência ------------------------------------

    @property
    def caminho(self) -> Path:
        return self.config._diretorio / _ARQUIVO_ALERTAS

    def _carregar(self) -> None:
        if not self.caminho.exists():
            return
        try:
            dados = json.loads(self.caminho.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if isinstance(dados, dict) and isinstance(dados.get("alertas"), dict):
            self._registros = dados["alertas"]

    def _gravar(self) -> None:
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        self.caminho.write_text(
            json.dumps({"alertas": self._registros},
                       ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8")

    # ----- validação de achados ---------------------------------------

    @staticmethod
    def _validar_achado(achado) -> dict:
        if not isinstance(achado, dict):
            raise ValueError("achado precisa ser um mapa: %r" % (achado,))
        tipo = str(achado.get("tipo", "")).strip()
        texto = str(achado.get("texto", "")).strip()
        gravidade = str(achado.get("gravidade", "aviso")).strip().lower()
        if not tipo:
            raise ValueError("achado sem tipo")
        if not texto:
            raise ValueError("achado sem texto")
        if gravidade not in GRAVIDADES:
            raise ValueError("gravidade fora da lista: %r" % (gravidade,))
        if _RE_SEGREDO.search(texto) or _RE_SEGREDO.search(tipo):
            raise ValueError("achado com cara de segredo foi recusado")
        return {"tipo": tipo, "gravidade": gravidade, "texto": texto}

    # ----- fontes prontas (a partir de retratos já calculados) --------

    @staticmethod
    def achados_de_prontidao(prontidao: dict | None) -> list:
        """Problemas viram críticos e avisos viram avisos."""
        if not isinstance(prontidao, dict):
            return []
        achados = []
        for texto in prontidao.get("problemas", []) or []:
            achados.append({"tipo": "prontidao", "gravidade": "critico",
                            "texto": str(texto)})
        for texto in prontidao.get("avisos", []) or []:
            achados.append({"tipo": "prontidao", "gravidade": "aviso",
                            "texto": str(texto)})
        return achados

    @staticmethod
    def achados_de_limites(consulta: dict | None) -> list:
        """Teto atingido é crítico; restando 20% ou menos é aviso."""
        if not isinstance(consulta, dict):
            return []
        achados = []
        if not consulta.get("permitido", True):
            motivo = str(consulta.get("motivo", "")).strip() \
                or "limite de pedidos atingido"
            achados.append({"tipo": "limites", "gravidade": "critico",
                            "texto": motivo})
            return achados
        for rotulo, resta, uso, teto in (
                ("do dia", consulta.get("restam_no_dia"),
                 (consulta.get("uso") or {}).get("no_dia"),
                 (consulta.get("limites") or {}).get("por_dia")),
                ("da sessão", consulta.get("restam_na_sessao"),
                 (consulta.get("uso") or {}).get("na_sessao"),
                 (consulta.get("limites") or {}).get("por_sessao"))):
            if resta is None or not teto:
                continue
            if isinstance(uso, int) and uso + resta > 0 \
                    and resta * 5 <= (uso + resta):
                achados.append({
                    "tipo": "limites", "gravidade": "aviso",
                    "texto": "limite de pedidos %s perto do fim: "
                             "restam %d" % (rotulo, resta)})
        return achados

    @staticmethod
    def achados_de_fila(resumo_fila: dict | None) -> list:
        """Pedido da fila a menos de 5 minutos de vencer é aviso."""
        if not isinstance(resumo_fila, dict):
            return []
        prestes = int(resumo_fila.get("prestes_a_vencer", 0) or 0)
        if prestes > 0:
            return [{"tipo": "fila", "gravidade": "aviso",
                     "texto": "%d pedido(s) da fila perto de vencer"
                              % prestes}]
        return []

    @staticmethod
    def achados_de_pendencias(resumo_pendencias: dict | None) -> list:
        """Pendência aberta de prioridade alta é aviso."""
        if not isinstance(resumo_pendencias, dict):
            return []
        altas = int(resumo_pendencias.get("abertas_alta", 0) or 0)
        if altas > 0:
            return [{"tipo": "pendencias", "gravidade": "aviso",
                     "texto": "%d pendência(s) aberta(s) de prioridade "
                              "alta" % altas}]
        return []

    # ----- coleta ------------------------------------------------------

    def coletar(self, *listas_de_achados) -> list:
        """Junta os achados das fontes, grava o estado e devolve a lista.

        Cada argumento é uma lista de achados (de uma fonte injetável ou
        de um dos ajudantes ``achados_de_*``). Achado inválido levanta
        ValueError antes de qualquer gravação.
        """
        achados = []
        for lista in listas_de_achados:
            for achado in lista or []:
                achados.append(self._validar_achado(achado))
        agora = self._agora().isoformat()
        vistos = set()
        for achado in achados:
            ident = _identificador(achado["tipo"], achado["texto"])
            if ident in vistos:
                continue
            vistos.add(ident)
            registro = self._registros.get(ident)
            if registro is None:
                registro = {"estado": "novo", "visto_em": agora,
                            "historico": [{"estado": "novo", "em": agora}]}
                self._registros[ident] = registro
            else:
                registro["visto_em"] = agora
                if registro.get("estado") == "resolvido":
                    registro["estado"] = "novo"
                    registro["historico"].append(
                        {"estado": "novo", "em": agora,
                         "motivo": "o achado voltou numa coleta nova"})
            registro["tipo"] = achado["tipo"]
            registro["gravidade"] = achado["gravidade"]
            registro["texto"] = achado["texto"]
        self._gravar()
        return self.listar()

    # ----- consulta e estados ------------------------------------------

    def _visao(self, ident: str, registro: dict) -> dict:
        return {
            "id": ident,
            "tipo": registro.get("tipo", ""),
            "gravidade": registro.get("gravidade", "aviso"),
            "texto": registro.get("texto", ""),
            "estado": registro.get("estado", "novo"),
            "visto_em": registro.get("visto_em", ""),
            "aberto": registro.get("estado", "novo") != "resolvido",
        }

    def listar(self, estado: str | None = None,
               so_abertos: bool = False) -> list:
        """Alertas conhecidos, críticos primeiro e mais recentes antes."""
        if estado is not None and estado not in ESTADOS:
            raise ValueError("estado fora da lista: %r" % (estado,))
        itens = [self._visao(ident, registro)
                 for ident, registro in self._registros.items()]
        if estado is not None:
            itens = [i for i in itens if i["estado"] == estado]
        if so_abertos:
            itens = [i for i in itens if i["aberto"]]
        itens.sort(key=lambda i: (_ORDEM_GRAVIDADE.get(i["gravidade"], 1),
                                  -(_instante(i["visto_em"]).timestamp()
                                    if _instante(i["visto_em"]) else 0)))
        return itens

    def _mudar_estado(self, ident: str, novo: str) -> dict:
        registro = self._registros.get(str(ident))
        if registro is None:
            raise ValueError("alerta desconhecido: %r" % (ident,))
        agora = self._agora().isoformat()
        registro["estado"] = novo
        registro["historico"].append({"estado": novo, "em": agora})
        self._gravar()
        return self._visao(str(ident), registro)

    def reconhecer(self, ident: str) -> dict:
        """Marca que o prestador viu o alerta; ele segue aberto."""
        return self._mudar_estado(ident, "reconhecido")

    def resolver(self, ident: str) -> dict:
        return self._mudar_estado(ident, "resolvido")

    def reabrir(self, ident: str) -> dict:
        return self._mudar_estado(ident, "novo")

    def historico(self, ident: str) -> list:
        registro = self._registros.get(str(ident))
        if registro is None:
            raise ValueError("alerta desconhecido: %r" % (ident,))
        return list(registro.get("historico", []))

    # ----- resumo --------------------------------------------------------

    def resumo(self) -> dict:
        """Totais do painel: abertos, novos nas últimas 24h, por gravidade."""
        agora = self._agora()
        corte = agora - timedelta(hours=24)
        abertos = 0
        novos_24h = 0
        por_gravidade = {g: 0 for g in GRAVIDADES}
        por_estado = {e: 0 for e in ESTADOS}
        for registro in self._registros.values():
            estado = registro.get("estado", "novo")
            por_estado[estado] = por_estado.get(estado, 0) + 1
            if estado != "resolvido":
                abertos += 1
                gravidade = registro.get("gravidade", "aviso")
                por_gravidade[gravidade] = \
                    por_gravidade.get(gravidade, 0) + 1
            for marco in registro.get("historico", []):
                if marco.get("estado") == "novo":
                    quando = _instante(marco.get("em", ""))
                    if quando is not None and quando >= corte:
                        novos_24h += 1
                    break
        return {
            "total": len(self._registros),
            "abertos": abertos,
            "novos_ultimas_24h": novos_24h,
            "por_gravidade_abertos": por_gravidade,
            "por_estado": por_estado,
            "tem_critico_aberto": por_gravidade.get("critico", 0) > 0,
        }
