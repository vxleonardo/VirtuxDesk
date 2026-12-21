"""Roteamento de candidatos ICE (IceCandidate) do servidor de encontro.

Recriação própria (método REA) a partir da ESPEC-RECRIACAO-02 §4.4 e
§5.1: os candidatos ICE trocam pelo próprio canal de sinalização. O
servidor de encontro não interpreta o candidato: ele confere a forma
e repassa ao aparelho de destino, e só a ele.

Regras deste módulo, sem rede:

- a mensagem tem que ser `IceCandidate`, com `de` igual ao remetente
  autenticado da conexão (ninguém manda candidato em nome de outro)
  e `para` diferente do remetente e presente;
- a linha do candidato é conferida pela mesma regra do cliente
  (linha `candidate:` com tipo host/srflx/prflx/relay, tamanho
  limitado); campo desconhecido ou com cara de segredo recusa;
- candidato repetido no mesmo par (de → para) é recusado como
  duplicado e o total por par tem teto (64);
- o marco de fim (`fim=True`, sem linha) também é repassado, uma
  vez; depois dele, candidato novo no mesmo par é recusado;
- alvo offline não recebe nada: devolve motivo `alvo_offline` e
  nada é guardado como entregue;
- `resumo()` traz só contadores, sem linha nem endereço.

Somente biblioteca padrão. Código novo, sem cópia de código anterior.
"""

from __future__ import annotations

__all__ = ["RoteadorIce", "ErroIce"]

_CAMPOS = {"tipo", "de", "para", "candidato", "sdp_mid",
           "sdp_mline_index", "fim"}
_TRECHOS_SEGREDO = ("senha", "chave", "token", "segredo", "password",
                    "secret", "api_key", "apikey", "credencial")
_TIPOS = ("host", "srflx", "prflx", "relay")
_TETO_LINHA = 512
_TETO_POR_PAR = 64
_TETO_MID = 32


class ErroIce(ValueError):
    """Mensagem ICE fora do formato aceito."""


def _tipo_candidato(linha):
    partes = linha.split()
    for i, parte in enumerate(partes):
        if parte == "typ" and i + 1 < len(partes):
            return partes[i + 1] if partes[i + 1] in _TIPOS else None
    return None


class RoteadorIce:
    """Confere e prepara a entrega de candidatos ICE entre aparelhos."""

    def __init__(self):
        self._vistos = {}
        self._fim = set()
        self.encaminhados = 0
        self.recusas = 0
        self.ultimo_motivo_recusa = None

    def encaminhar(self, mensagem, remetente, alvo_online):
        """Devolve (ok, motivo, entrega). Sem ok, nada é entregue."""
        def recusar(motivo):
            self.recusas += 1
            self.ultimo_motivo_recusa = motivo
            return (False, motivo, None)

        if not isinstance(mensagem, dict):
            return recusar("mensagem_invalida")
        if mensagem.get("tipo") != "IceCandidate":
            return recusar("tipo_invalido")
        for campo in mensagem:
            nome = str(campo).lower()
            if any(t in nome for t in _TRECHOS_SEGREDO):
                return recusar("campo_segredo")
            if campo not in _CAMPOS:
                return recusar("campo_desconhecido")
        de = mensagem.get("de")
        para = mensagem.get("para")
        if not isinstance(de, str) or de.strip() != str(remetente):
            return recusar("remetente_divergente")
        if not isinstance(para, str) or not para.strip():
            return recusar("destino_invalido")
        de, para = de.strip(), para.strip()
        if para == de:
            return recusar("destino_invalido")
        if not alvo_online:
            return recusar("alvo_offline")
        mid = mensagem.get("sdp_mid")
        if mid is not None and (not isinstance(mid, str)
                                or len(mid) > _TETO_MID):
            return recusar("sdp_mid_invalido")
        indice = mensagem.get("sdp_mline_index")
        if indice is not None and (isinstance(indice, bool)
                                   or not isinstance(indice, int)
                                   or not 0 <= indice <= 16):
            return recusar("sdp_mline_index_invalido")
        par = (de, para)
        if mensagem.get("fim") is True:
            if mensagem.get("candidato"):
                return recusar("fim_com_candidato")
            if par in self._fim:
                return recusar("fim_duplicado")
            self._fim.add(par)
            self.encaminhados += 1
            self.ultimo_motivo_recusa = None
            return (True, None, {"tipo": "IceCandidate", "de": de,
                                 "fim": True, "sdp_mid": mid,
                                 "sdp_mline_index": indice})
        if par in self._fim:
            return recusar("candidato_apos_fim")
        linha = mensagem.get("candidato")
        if not isinstance(linha, str) or not linha.startswith("candidate:"):
            return recusar("candidato_invalido")
        if len(linha) > _TETO_LINHA or _tipo_candidato(linha) is None:
            return recusar("candidato_invalido")
        vistos = self._vistos.setdefault(par, set())
        if linha in vistos:
            return recusar("candidato_duplicado")
        if len(vistos) >= _TETO_POR_PAR:
            return recusar("teto_candidatos")
        vistos.add(linha)
        self.encaminhados += 1
        self.ultimo_motivo_recusa = None
        return (True, None, {"tipo": "IceCandidate", "de": de,
                             "candidato": linha, "sdp_mid": mid,
                             "sdp_mline_index": indice})

    def resumo(self):
        return {
            "pares": len(self._vistos),
            "encaminhados": self.encaminhados,
            "recusas": self.recusas,
            "ultimo_motivo_recusa": self.ultimo_motivo_recusa,
        }
