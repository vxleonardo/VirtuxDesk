#!/usr/bin/env python3
"""Virtux Desk — eleição compartilhada de codec entre espectadores.

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir da especificação branding/ESPEC-RECRIACAO-03-sessao-midia.md
(§3): cada lado anuncia o que sabe decodificar e pode declarar um
codec preferido; "com vários espectadores, vale a preferência mais
frequente que o host consiga codificar e todos consigam decodificar";
sem preferência válida, o padrão é VP9 e, se o encoder escolhido
falhar, o sistema cai pra VP9 software antes de desistir.

Auditoria desta rodada: a negociação no servidor de sessão era só
individual — `negociar_codec()` olhava um login de cada vez, sem
nenhum estado entre sessões. Dois espectadores podiam sair com
codecs diferentes (um VP8, outro AV1) embora o serviço de vídeo seja
um só por monitor (§1 da spec), e a preferência da maioria nunca
valia. Este módulo é a eleição que faltava, usada pelo servidor de
sessão na hora do login.

O que este módulo faz:

- guarda o voto de cada sessão ativa (o que ela decodifica e o codec
  que prefere), registrado na ativação e removido no encerramento;
- `negociar()` decide o codec de um login novo considerando os votos
  ativos: candidatos são os codecs que o host codifica E o login
  novo decodifica E todos os espectadores ativos decodificam;
- entre os candidatos, vence a preferência mais frequente (votos
  ativos + o login novo); empate resolve pela preferência do login
  novo, depois pelo padrão VP9, depois pela ordem do host;
- a criação do encoder é conferida pelo retorno injetável: escolhido
  que não cria cai pra VP9 se ele for candidato; sem candidato ou
  sem encoder, falha fechada (`sem_codec_comum` / `encoder_falhou`),
  nos mesmos motivos da negociação individual;
- `eleger()` devolve a decisão pura (sem criar encoder) pra visão do
  servidor, e `visao()` só traz contadores e preferências — nunca
  dado de sessão além do codec.

O que ele NÃO faz: não troca o codec de uma sessão já ativa no meio
do caminho (reconstruir o encoder é da montagem, ESPEC-03 §8) e não
cria encoder de verdade — quem cria é o retorno injetável do host.

Uso:
    eleicao = EleicaoCodec()
    codec, falha = eleicao.negociar(codecs_do_host, criar_encoder,
                                    decodifica_do_login, prefere)
    eleicao.registrar(sessao_id, decodifica_do_login, prefere)
    ...
    eleicao.remover(sessao_id)
"""

CODEC_PADRAO = "VP9"
_CAMPOS_SEGREDO = ("senha", "password", "token", "segredo", "secret",
                   "api_key", "apikey", "chave_api", "credencial")


def _tem_cara_de_segredo(texto):
    texto = str(texto or "").lower()
    return any(campo in texto for campo in _CAMPOS_SEGREDO)


def _lista_codecs(valor):
    """Normaliza uma lista de codecs: só textos limpos, sem repetir."""
    if valor is None or isinstance(valor, (str, bytes)):
        return []
    try:
        itens = list(valor)
    except TypeError:
        return []
    limpos = []
    for item in itens:
        if isinstance(item, str) and item and not _tem_cara_de_segredo(item):
            if item not in limpos:
                limpos.append(item)
    return limpos


def _preferencia(valor):
    if isinstance(valor, str) and valor and not _tem_cara_de_segredo(valor):
        return valor
    return None


class EleicaoCodec:
    """Votos dos espectadores ativos e a decisão compartilhada."""

    def __init__(self):
        self._votos = {}   # sessao_id -> {"decodifica": [...], "prefere": str|None}
        self.decisoes = 0
        self.sem_codec = 0

    # ---------- votos ----------

    def registrar(self, sessao_id, decodifica, prefere):
        """Registra (ou troca) o voto de uma sessão que ativou."""
        if not isinstance(sessao_id, str) or not sessao_id:
            return False
        self._votos[sessao_id] = {
            "decodifica": _lista_codecs(decodifica),
            "prefere": _preferencia(prefere),
        }
        return True

    def remover(self, sessao_id):
        return self._votos.pop(sessao_id, None) is not None

    def total_votos(self):
        return len(self._votos)

    # ---------- decisão ----------

    def _candidatos(self, codecs_host, decodifica_novo):
        """Host ∩ login novo ∩ todos os espectadores ativos."""
        candidatos = [c for c in _lista_codecs(codecs_host)
                      if c in (decodifica_novo or [])]
        for voto in self._votos.values():
            candidatos = [c for c in candidatos
                          if c in voto["decodifica"]]
        return candidatos

    def _contagem(self, candidatos, prefere_novo):
        contagem = {}
        for voto in self._votos.values():
            pref = voto["prefere"]
            if pref in candidatos:
                contagem[pref] = contagem.get(pref, 0) + 1
        if prefere_novo in candidatos:
            contagem[prefere_novo] = contagem.get(prefere_novo, 0) + 1
        return contagem

    def eleger(self, codecs_host, decodifica, prefere):
        """Decisão pura, sem criar encoder.

        Devolve (codec, falha, detalhes); codec None = falha fechada.
        """
        decodifica_novo = _lista_codecs(decodifica)
        prefere_novo = _preferencia(prefere)
        candidatos = self._candidatos(codecs_host, decodifica_novo)
        if not candidatos:
            return None, "sem_codec_comum", {"candidatos": []}
        contagem = self._contagem(candidatos, prefere_novo)
        detalhes = {"candidatos": list(candidatos),
                    "preferencias": dict(contagem),
                    "votos": len(self._votos) + 1}
        if contagem:
            maior = max(contagem.values())
            empatados = [c for c, n in contagem.items() if n == maior]
            if prefere_novo in empatados:
                return prefere_novo, None, detalhes
            if CODEC_PADRAO in empatados:
                return CODEC_PADRAO, None, detalhes
            return empatados[0], None, detalhes
        if CODEC_PADRAO in candidatos:
            return CODEC_PADRAO, None, detalhes
        return candidatos[0], None, detalhes

    def negociar(self, codecs_host, criar_encoder, decodifica, prefere):
        """Decide o codec de um login novo; devolve (codec, falha).

        Nos mesmos motivos da negociação individual: sem candidato,
        `sem_codec_comum`; encoder do escolhido falhando, cai pra
        VP9 candidato ou `encoder_falhou`.
        """
        codec, falha, _ = self.eleger(codecs_host, decodifica, prefere)
        if codec is None:
            self.sem_codec += 1
            return None, falha
        criar = criar_encoder or (lambda c: True)
        try:
            ok = bool(criar(codec))
        except Exception:
            ok = False
        if ok:
            self.decisoes += 1
            return codec, None
        candidatos = self._candidatos(codecs_host,
                                      _lista_codecs(decodifica))
        if codec != CODEC_PADRAO and CODEC_PADRAO in candidatos:
            try:
                ok_vp9 = bool(criar(CODEC_PADRAO))
            except Exception:
                ok_vp9 = False
            if ok_vp9:
                self.decisoes += 1
                return CODEC_PADRAO, "fallback_vp9"
        self.sem_codec += 1
        return None, "encoder_falhou"

    def codec_compartilhado(self, codecs_host):
        """O codec que vale pros espectadores ativos agora.

        Sem espectador ativo, None (nada pra compartilhar)."""
        if not self._votos:
            return None
        candidatos = _lista_codecs(codecs_host)
        for voto in self._votos.values():
            candidatos = [c for c in candidatos
                          if c in voto["decodifica"]]
        if not candidatos:
            return None
        contagem = {}
        for voto in self._votos.values():
            pref = voto["prefere"]
            if pref in candidatos:
                contagem[pref] = contagem.get(pref, 0) + 1
        if contagem:
            maior = max(contagem.values())
            empatados = [c for c, n in contagem.items() if n == maior]
            if CODEC_PADRAO in empatados:
                return CODEC_PADRAO
            return empatados[0]
        if CODEC_PADRAO in candidatos:
            return CODEC_PADRAO
        return candidatos[0]

    def visao(self):
        """Resumo seguro pra visão do servidor: contadores e votos
        por codec, sem identificador de sessão."""
        preferencias = {}
        for voto in self._votos.values():
            if voto["prefere"]:
                preferencias[voto["prefere"]] = \
                    preferencias.get(voto["prefere"], 0) + 1
        return {"votos": len(self._votos),
                "preferencias": preferencias,
                "decisoes": self.decisoes,
                "sem_codec": self.sem_codec}
