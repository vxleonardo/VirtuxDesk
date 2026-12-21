"""Candidatos ICE (IceCandidate) no cliente de encontro.

Recriação própria (método REA) a partir da ESPEC-RECRIACAO-02 §4.4 e
§5.1: no caminho WebRTC, os candidatos ICE trocam pelo próprio canal
de sinalização, na mensagem `IceCandidate`. Quem recebe não aceita
qualquer candidato:

- o tipo tem que ser exatamente `IceCandidate` e os únicos campos são
  `tipo`, `de`, `candidato`, `sdp_mid`, `sdp_mline_index` e `fim` —
  campo desconhecido ou com cara de segredo recusa a mensagem inteira;
- `candidato` tem que ser uma linha `candidate:` com tipo válido
  (host, srflx, prflx ou relay), com tamanho limitado;
- candidato repetido do mesmo remetente é recusado como duplicado e
  o total por remetente tem teto (64);
- o fim dos candidatos é um marco explícito (`fim=True`, sem linha):
  depois dele, candidato novo do mesmo remetente é recusado;
- `candidatos()` devolve os aceitos na preferência host > srflx >
  prflx > relay, na ordem de chegada dentro de cada tipo;
- `resumo()` traz só contadores e tipos, sem linha nem endereço.

Este módulo só valida e guarda. Abrir a conexão WebRTC é do backend
de mídia (vd_webrtc), fora daqui.

Somente biblioteca padrão. Código novo, sem cópia de código anterior.
"""

from __future__ import annotations

__all__ = ["ColetorIceCandidate"]

_CAMPOS = {"tipo", "de", "candidato", "sdp_mid", "sdp_mline_index", "fim"}
_TRECHOS_SEGREDO = ("senha", "chave", "token", "segredo", "password",
                    "secret", "api_key", "apikey", "credencial")
_TIPOS = ("host", "srflx", "prflx", "relay")
_PREF = {t: i for i, t in enumerate(_TIPOS)}
_TETO_LINHA = 512
_TETO_POR_REMETENTE = 64
_TETO_MID = 32


def _tipo_candidato(linha):
    partes = linha.split()
    for i, parte in enumerate(partes):
        if parte == "typ" and i + 1 < len(partes):
            return partes[i + 1] if partes[i + 1] in _TIPOS else None
    return None


class ColetorIceCandidate:
    """Confere e guarda os candidatos ICE recebidos pela sinalização."""

    def __init__(self):
        self._por_remetente = {}
        self._fim = set()
        self.recusas = 0
        self.ultimo_motivo_recusa = None

    def aplicar(self, mensagem):
        """Devolve (ok, motivo, registro). Sem ok, nada muda."""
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
        remetente = mensagem.get("de")
        if not isinstance(remetente, str) or not remetente.strip():
            return recusar("remetente_invalido")
        remetente = remetente.strip()
        mid = mensagem.get("sdp_mid")
        if mid is not None and (not isinstance(mid, str)
                                or len(mid) > _TETO_MID):
            return recusar("sdp_mid_invalido")
        indice = mensagem.get("sdp_mline_index")
        if indice is not None and (isinstance(indice, bool)
                                   or not isinstance(indice, int)
                                   or not 0 <= indice <= 16):
            return recusar("sdp_mline_index_invalido")
        if mensagem.get("fim") is True:
            if mensagem.get("candidato"):
                return recusar("fim_com_candidato")
            self._fim.add(remetente)
            self.ultimo_motivo_recusa = None
            return (True, None, {"de": remetente, "fim": True})
        if remetente in self._fim:
            return recusar("candidato_apos_fim")
        linha = mensagem.get("candidato")
        if not isinstance(linha, str) or not linha.startswith("candidate:"):
            return recusar("candidato_invalido")
        if len(linha) > _TETO_LINHA:
            return recusar("candidato_invalido")
        tipo = _tipo_candidato(linha)
        if tipo is None:
            return recusar("candidato_invalido")
        guardados = self._por_remetente.setdefault(remetente, [])
        if any(g["candidato"] == linha for g in guardados):
            return recusar("candidato_duplicado")
        if len(guardados) >= _TETO_POR_REMETENTE:
            return recusar("teto_candidatos")
        registro = {"de": remetente, "candidato": linha, "tipo_ice": tipo,
                    "sdp_mid": mid, "sdp_mline_index": indice}
        guardados.append(registro)
        self.ultimo_motivo_recusa = None
        return (True, None, dict(registro))

    def candidatos(self, remetente=None):
        """Aceitos na preferência host > srflx > prflx > relay."""
        if remetente is not None:
            lista = list(self._por_remetente.get(remetente, []))
        else:
            lista = [g for gs in self._por_remetente.values() for g in gs]
        lista.sort(key=lambda g: _PREF[g["tipo_ice"]])
        return [dict(g) for g in lista]

    def fim_recebido(self, remetente):
        return remetente in self._fim

    def resumo(self):
        return {
            "remetentes": len(self._por_remetente),
            "aceitos": sum(len(v) for v in self._por_remetente.values()),
            "com_fim": len(self._fim),
            "recusas": self.recusas,
            "ultimo_motivo_recusa": self.ultimo_motivo_recusa,
        }
