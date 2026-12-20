#!/usr/bin/env python3
"""Virtux Desk — teste de NAT do encontro (recriado).

Codigo novo e original, em Python puro (biblioteca padrao), escrito a
partir da ESPEC-RECRIACAO-02-protocolo.md (teste de NAT do cliente de
encontro) e do comportamento de mapeamento descrito na RFC 5780
(testes de mapeamento: consultar dois servidores diferentes a partir
do MESMO soquete local e comparar o endereco publico devolvido).

O que este modulo faz:

- `classificar(observacoes)`: recebe as observacoes de sondagem
  (servidor consultado -> endereco publico visto por ele) e devolve o
  tipo no vocabulario do `vd_encontro.NatType`: "assimetrico" (cone:
  mesmo ip:porta publico pra todo destino, mapeamento independente
  do destino), "simetrico" (um mapeamento novo por destino) ou
  "desconhecido" (observacao de menos, invalida ou contraditoria);
- detalhe do mapeamento simetrico: "endereco" quando a porta muda
  por IP de destino e "endereco_e_porta" quando muda ate pro mesmo
  IP em porta diferente; no cone o detalhe e "independente";
- `prever_direto(meu, outro)`: previsao simples de furo a partir dos
  dois tipos — cone x cone "provavel", um cone "possivel", dois
  simetricos "improvavel" (vai de relay), qualquer desconhecido
  "incerto";
- `TesteNat`: conduz a sondagem com a funcao `sondar` injetavel
  (em producao, a sondagem UDP real; nos testes, um duble). Exige
  pelo menos dois servidores com IPs distintos (servidor repetido ou
  mesmo IP nao classifica nada), guarda o resultado em cache por um
  prazo (padrao 300 s, faixa 0 a 3600; 0 desliga o cache), conta
  falhas de sondagem sem derrubar e nunca inventa tipo: sem duas
  observacoes validas de destinos distintos, o resultado e
  "desconhecido" com o motivo em linguagem simples;
- observacao ou servidor com campo com cara de segredo e recusado;
  o resumo nao carrega segredo nenhum.

O que ele NAO faz: nao abre soquete (a sondagem real entra pela
injecao), nao decide sozinho entre direto e relay (so devolve o tipo
e a previsao pro cliente de encontro decidir) e nao guarda nada em
arquivo.

Uso:
    teste = TesteNat(servidores=["203.0.113.10:21116",
                                 "198.51.100.20:21116"],
                     sondar=minha_sondagem_udp)
    resultado = teste.executar()   # {"tipo": "assimetrico", ...}
    teste.previsao("simetrico")    # "possivel"
"""

import time

TIPOS = ("assimetrico", "simetrico", "desconhecido")
DETALHES = ("independente", "endereco", "endereco_e_porta",
            "indeterminado")
PREVISOES = ("provavel", "possivel", "improvavel", "incerto")
_CAMPOS_SEGREDO = ("senha", "password", "token", "chave", "secret",
                   "api_key", "apikey", "credencial")


def _tem_cara_de_segredo(nome):
    texto = str(nome).lower()
    return any(trecho in texto for trecho in _CAMPOS_SEGREDO)


def _endpoint_valido(valor):
    """'ip:porta' simples: ip nao vazio sem espaco, porta 1..65535."""
    if not isinstance(valor, str) or " " in valor:
        return False
    ip, sep, porta = valor.rpartition(":")
    if not sep or not ip or not porta.isdigit():
        return False
    return 1 <= int(porta) <= 65535


def _observacao_valida(obs):
    if not isinstance(obs, dict):
        return False
    if any(_tem_cara_de_segredo(campo) for campo in obs):
        return False
    return (_endpoint_valido(obs.get("servidor"))
            and _endpoint_valido(obs.get("publico")))


def classificar(observacoes):
    """Classifica o mapeamento a partir das observacoes de sondagem.

    Cada observacao e um dict {"servidor": "ip:porta",
    "publico": "ip:porta"}: o endereco publico que aquele servidor
    viu pra sondagem saida do mesmo soquete local. Devolve
    {"tipo": ..., "detalhe": ..., "motivo": ...}.
    """
    validas = [o for o in (observacoes or []) if _observacao_valida(o)]
    if len(validas) != len(observacoes or []):
        return {"tipo": "desconhecido", "detalhe": "indeterminado",
                "motivo": "observacao_invalida"}
    ips_servidor = {o["servidor"].rpartition(":")[0] for o in validas}
    if len(validas) < 2 or len(ips_servidor) < 2:
        return {"tipo": "desconhecido", "detalhe": "indeterminado",
                "motivo": "observacoes_insuficientes"}
    publicos = {o["publico"] for o in validas}
    if len(publicos) == 1:
        return {"tipo": "assimetrico", "detalhe": "independente",
                "motivo": "mesmo_publico_pra_todo_destino"}
    # Simetrico: a porta publica muda por destino. Se muda ate pro
    # mesmo IP de servidor (porta diferente), e endereco_e_porta.
    por_ip = {}
    for obs in validas:
        ip = obs["servidor"].rpartition(":")[0]
        por_ip.setdefault(ip, set()).add(obs["publico"])
    if any(len(v) > 1 for v in por_ip.values()):
        detalhe = "endereco_e_porta"
    else:
        detalhe = "endereco"
    return {"tipo": "simetrico", "detalhe": detalhe,
            "motivo": "publico_muda_por_destino"}


def prever_direto(meu_tipo, outro_tipo):
    """Previsao simples de conexao direta entre dois tipos de NAT."""
    if meu_tipo not in TIPOS or outro_tipo not in TIPOS:
        return "incerto"
    if "desconhecido" in (meu_tipo, outro_tipo):
        return "incerto"
    if meu_tipo == "assimetrico" and outro_tipo == "assimetrico":
        return "provavel"
    if meu_tipo == "simetrico" and outro_tipo == "simetrico":
        return "improvavel"
    return "possivel"


class TesteNat:
    """Conduz o teste de NAT com sondagem injetavel e cache curto."""

    def __init__(self, servidores, sondar, cache_segundos=300,
                 relogio=None):
        if not callable(sondar):
            raise ValueError("sondar precisa ser chamavel")
        if not isinstance(servidores, (list, tuple)) or not servidores:
            raise ValueError("servidores vazios")
        for servidor in servidores:
            if isinstance(servidor, dict) and any(
                    _tem_cara_de_segredo(c) for c in servidor):
                raise ValueError("servidor com cara de segredo")
            if not _endpoint_valido(servidor):
                raise ValueError("servidor invalido: %r" % (servidor,))
        if (not isinstance(cache_segundos, int)
                or isinstance(cache_segundos, bool)
                or not 0 <= cache_segundos <= 3600):
            raise ValueError("cache_segundos fora da faixa 0..3600")
        self._servidores = list(servidores)
        self._sondar = sondar
        self._cache = cache_segundos
        self._relogio = relogio or time.monotonic
        self._resultado = None
        self._quando = None
        self.falhas_sondagem = 0

    def executar(self, forcar=False):
        """Roda (ou reaproveita) o teste e devolve o resultado."""
        agora = self._relogio()
        if (not forcar and self._resultado is not None
                and self._cache > 0
                and agora - self._quando < self._cache):
            return dict(self._resultado)
        observacoes = []
        for servidor in self._servidores:
            try:
                publico = self._sondar(servidor)
            except Exception:
                publico = None
            if publico is None:
                self.falhas_sondagem += 1
                continue
            observacoes.append({"servidor": servidor,
                                "publico": publico})
        base = classificar(observacoes)
        self._resultado = {
            "tipo": base["tipo"],
            "detalhe": base["detalhe"],
            "motivo": base["motivo"],
            "observacoes": len(observacoes),
            "falhas": self.falhas_sondagem,
        }
        self._quando = agora
        return dict(self._resultado)

    def previsao(self, outro_tipo):
        """Previsao de direto contra outro tipo, usando o meu tipo."""
        if self._resultado is None:
            self.executar()
        return prever_direto(self._resultado["tipo"], outro_tipo)

    def resumo(self):
        if self._resultado is None:
            return {"tipo": "desconhecido", "executado": False}
        saida = dict(self._resultado)
        saida["executado"] = True
        return saida
