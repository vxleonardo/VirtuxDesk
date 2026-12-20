"""Descoberta de aparelhos na rede local (sondagem por difusao).

Modulo original da recriacao do Virtux Desk, escrito a partir da
ESPEC-02 e do comportamento publico de descoberta em rede local
dos programas de acesso remoto: um aparelho que aceita ser
descoberto escuta sondagens na rede local e responde com o basico
pra conexao (identificador, nome do aparelho, plataforma e porta
da sessao); quem procura manda uma sondagem e monta a lista dos
que responderam. E essa lista que alimenta a aba de descobertos
da interface e, mais tarde, as funcoes de descoberta da ponte.

Regras deste modulo:

- Descoberta e uma escolha: com `ligada=False` o aparelho nao
  responde sondagem nenhuma e nao anuncia nada (privacidade).
- So vai no anuncio o que e publico na rede local: identificador,
  nome, plataforma, porta e versao. Qualquer campo com cara de
  segredo e recusado antes de montar ou ao receber.
- O transporte e injetavel: um objeto com `enviar(dados, destino)`,
  onde destino None significa difusao pra rede local inteira.
  Sem transporte, sondar e responder falham fechado; receber e
  listar seguem funcionando sobre o que ja foi entregue.
- Resposta repetida do mesmo aparelho atualiza a mesma entrada
  (deduplicacao por identificador); entrada nao renovada vence
  pelo prazo (padrao 120 s) e some da lista sozinha.
- O proprio aparelho nunca entra na propria lista: anuncio ou
  sondagem com o identificador local sao ignorados.
- Mensagem invalida, truncada ou de tipo desconhecido e contada
  como descartada e nunca derruba a descoberta.
"""

import json
import secrets
import time

VERSAO_PROTOCOLO = 1
TIPO_SONDAGEM = "sondagem"
TIPO_ANUNCIO = "anuncio"
PLATAFORMAS = ("windows", "macos", "linux", "android", "ios",
               "desconhecida")
PRAZO_PADRAO = 120.0
TETO_MENSAGEM = 4096
TETO_NOME = 64

_PALAVRAS_SEGREDO = ("chave", "senha", "segredo", "token", "api_key",
                     "apikey", "password", "secret", "credencial",
                     "privada")


def _tem_cara_de_segredo(texto):
    if not isinstance(texto, str):
        return False
    baixo = texto.lower()
    return any(p in baixo for p in _PALAVRAS_SEGREDO)


def _recusar_se_segredo(valor, campo):
    if _tem_cara_de_segredo(valor):
        raise ValueError("campo com cara de segredo recusado: " + campo)


def validar_anuncio(dados):
    """Valida um anuncio e devolve o dict limpo; invalido levanta."""
    if not isinstance(dados, dict):
        raise ValueError("anuncio precisa ser um objeto")
    for campo in dados:
        _recusar_se_segredo(str(campo), "nome do campo")
    identificador = dados.get("id")
    if (not isinstance(identificador, str)
            or not identificador.isdigit()
            or not 6 <= len(identificador) <= 12):
        raise ValueError("identificador do aparelho invalido")
    nome = dados.get("nome")
    if not isinstance(nome, str) or not nome.strip():
        raise ValueError("nome do aparelho vazio")
    nome = nome.strip()
    if len(nome) > TETO_NOME:
        raise ValueError("nome do aparelho acima do teto")
    _recusar_se_segredo(nome, "nome")
    plataforma = dados.get("plataforma", "desconhecida")
    if plataforma not in PLATAFORMAS:
        raise ValueError("plataforma desconhecida recusada")
    porta = dados.get("porta")
    if (not isinstance(porta, int) or isinstance(porta, bool)
            or not 1 <= porta <= 65535):
        raise ValueError("porta da sessao invalida")
    versao = dados.get("versao", "")
    if not isinstance(versao, str) or len(versao) > 32:
        raise ValueError("versao invalida")
    _recusar_se_segredo(versao, "versao")
    return {"id": identificador, "nome": nome,
            "plataforma": plataforma, "porta": porta,
            "versao": versao}


def montar_sondagem(identificador_local, marca=None):
    """Monta a mensagem de sondagem que procura aparelhos."""
    if (not isinstance(identificador_local, str)
            or not identificador_local.isdigit()):
        raise ValueError("identificador local invalido")
    if marca is None:
        marca = secrets.token_hex(8)
    return {"versao_protocolo": VERSAO_PROTOCOLO, "tipo": TIPO_SONDAGEM,
            "de": identificador_local, "marca": marca}


def montar_anuncio(anuncio):
    limpo = validar_anuncio(anuncio)
    mensagem = {"versao_protocolo": VERSAO_PROTOCOLO, "tipo": TIPO_ANUNCIO}
    mensagem.update(limpo)
    return mensagem


def _para_bytes(mensagem):
    return json.dumps(mensagem, ensure_ascii=False,
                      separators=(",", ":")).encode("utf-8")


def _de_bytes(dados):
    if isinstance(dados, (bytes, bytearray)):
        if len(dados) > TETO_MENSAGEM:
            return None
        try:
            dados = bytes(dados).decode("utf-8")
        except UnicodeDecodeError:
            return None
    if not isinstance(dados, str) or len(dados) > TETO_MENSAGEM:
        return None
    try:
        mensagem = json.loads(dados)
    except ValueError:
        return None
    if not isinstance(mensagem, dict):
        return None
    if mensagem.get("versao_protocolo") != VERSAO_PROTOCOLO:
        return None
    return mensagem


class DescobertaLan:
    """Procura e responde na rede local atras de um transporte.

    `anuncio_local` e o dict publico deste aparelho (ver
    `validar_anuncio`). `transporte` e injetavel e precisa ter
    `enviar(dados, destino)`; destino None e difusao. `relogio`
    e injetavel pra teste (padrao: time.monotonic).
    """

    def __init__(self, anuncio_local, transporte=None, ligada=True,
                 prazo=PRAZO_PADRAO, relogio=None):
        self._anuncio = validar_anuncio(anuncio_local)
        if (not isinstance(prazo, (int, float))
                or isinstance(prazo, bool) or not 10 <= prazo <= 3600):
            raise ValueError("prazo fora da faixa de 10 a 3600 s")
        self._transporte = transporte
        self._ligada = bool(ligada)
        self._prazo = float(prazo)
        self._relogio = relogio or time.monotonic
        self._achados = {}
        self.descartados = 0
        self.sondagens_respondidas = 0
        self.ultima_marca = None

    @property
    def ligada(self):
        return self._ligada

    def definir_ligada(self, ligada):
        self._ligada = bool(ligada)

    def sondar(self):
        """Manda uma sondagem por difusao; devolve a marca dela."""
        if not self._ligada:
            raise RuntimeError("descoberta desligada nao sonda")
        if self._transporte is None:
            raise RuntimeError("descoberta sem transporte nao sonda")
        mensagem = montar_sondagem(self._anuncio["id"])
        self._transporte.enviar(_para_bytes(mensagem), None)
        self.ultima_marca = mensagem["marca"]
        return mensagem["marca"]

    def receber(self, dados, origem=None):
        """Entrega uma mensagem recebida da rede local.

        Devolve ("respondido", destino) pra sondagem atendida,
        ("registrado", visao) pra anuncio novo, ("atualizado",
        visao) pra anuncio repetido e None pro resto (invalido,
        proprio, desligado ou vencido de proposito).
        """
        mensagem = _de_bytes(dados)
        if mensagem is None:
            self.descartados += 1
            return None
        tipo = mensagem.get("tipo")
        if tipo == TIPO_SONDAGEM:
            return self._atender_sondagem(mensagem, origem)
        if tipo == TIPO_ANUNCIO:
            return self._registrar_anuncio(mensagem, origem)
        self.descartados += 1
        return None

    def _atender_sondagem(self, mensagem, origem):
        if not self._ligada:
            return None
        if mensagem.get("de") == self._anuncio["id"]:
            return None
        if self._transporte is None:
            return None
        resposta = montar_anuncio(self._anuncio)
        self._transporte.enviar(_para_bytes(resposta), origem)
        self.sondagens_respondidas += 1
        return ("respondido", origem)

    def _registrar_anuncio(self, mensagem, origem):
        try:
            limpo = validar_anuncio(mensagem)
        except ValueError:
            self.descartados += 1
            return None
        if limpo["id"] == self._anuncio["id"]:
            return None
        agora = self._relogio()
        novo = limpo["id"] not in self._achados
        entrada = dict(limpo)
        entrada["origem"] = origem
        entrada["visto_em"] = agora
        self._achados[limpo["id"]] = entrada
        return ("registrado" if novo else "atualizado", self._visao(entrada))

    def _visao(self, entrada):
        return {"id": entrada["id"], "nome": entrada["nome"],
                "plataforma": entrada["plataforma"],
                "porta": entrada["porta"], "versao": entrada["versao"],
                "origem": entrada["origem"]}

    def listar(self):
        """Aparelhos descobertos ainda dentro do prazo, ordenados."""
        agora = self._relogio()
        vencidos = [i for i, e in self._achados.items()
                    if agora - e["visto_em"] > self._prazo]
        for i in vencidos:
            del self._achados[i]
        visoes = [self._visao(e) for e in self._achados.values()]
        visoes.sort(key=lambda v: (v["nome"].lower(), v["id"]))
        return visoes

    def esquecer(self, identificador):
        return self._achados.pop(identificador, None) is not None

    def limpar(self):
        self._achados.clear()
