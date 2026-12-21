#!/usr/bin/env python3
"""Virtux Desk — rajada de furo do lado controlado (recriado).

Codigo novo e original, em Python puro (biblioteca padrao), escrito a
partir da ESPEC-RECRIACAO-02-protocolo.md secao 4.3 (passo 7):

- ao receber o aviso de furo (``{"tipo": "furo", "de": <id do
  controlador>, "endereco": "ip:porta publico do controlador",
  "nat": ..., "tipo_conexao": ...}``, o mesmo aviso que o
  ServidorEncontro entrega ao alvo), o controlado dispara rajadas
  de pacotes pro endereco publico do controlador, em UDP e em TCP,
  com repeticoes em intervalos crescentes (backoff): essas rajadas
  abrem o mapeamento no NAT do controlado e avisam o NAT do
  controlador;
- terminadas as rajadas, o controlado responde ao servidor de
  encontro com a confirmacao ``{"tipo": "furo_enviado", "para": <id
  do controlador>, "nat": <meu tipo de NAT>}`` — os campos que o
  ``furo_enviado`` do servidor espera pra liberar os dois lados.

O que este modulo faz:
- valida o aviso de forma fechada: tipo errado, controlador vazio,
  endereco que nao e "ip:porta" com porta 1..65535, tipo de conexao
  fora da lista da spec ou qualquer campo com cara de segredo
  recusam sem disparar nada;
- plano de intervalos crescente e deterministico: intervalo inicial
  (padrao 0,2 s) multiplicado pelo fator (padrao 2,0) a cada rajada,
  com teto (padrao 5,0 s); ``plano_intervalos()`` devolve a lista
  sem executar nada;
- ``executar()`` roda as rajadas pelos remetentes injetaveis
  ``enviar_udp``/``enviar_tcp`` (em producao, os transportes reais;
  sem um remetente, aquele canal e contado como indisponivel e nao
  e fingido), dormindo entre rajadas pela funcao ``dormir``
  injetavel; falha de um envio e contada e nao derruba a rajada
  seguinte;
- ``parar()`` cancela entre rajadas: a rajada em curso termina e
  nenhuma outra comeca, e a confirmacao nao e montada como sucesso;
- ``montar_confirmacao()`` so devolve o furo_enviado depois de pelo
  menos uma rajada executada com pelo menos um pacote aceito por um
  remetente; sem isso, levanta ErroRajada (falha fechada);
- ``resumo()`` expoe contadores (rajadas, pacotes por canal, falhas,
  intervalos usados) sem endereco completo nem segredo.

O que ele NAO faz: nao abre soquete (os remetentes reais entram por
injecao), nao fala com o servidor de encontro (a confirmacao volta
como dict pra quem chamou enviar pelo canal de sinalizacao) e nao
decide direto x relay — isso e da corrida de transportes do
controlador (ESPEC-02 secao 4.4).

Uso:
    rajada = RajadaFuro(aviso, meu_nat="assimetrico",
                        enviar_udp=transporte.enviar,
                        enviar_tcp=tentativa_tcp)
    rajada.executar()
    sinalizacao.enviar(rajada.montar_confirmacao())
"""
from __future__ import annotations

import time

__all__ = ["ErroRajada", "RajadaFuro", "TIPOS_CONEXAO"]

TIPOS_CONEXAO = ("sessao", "arquivo", "porta", "rdp", "camera", "terminal")
_CAMPOS_SEGREDO = ("senha", "password", "token", "chave", "secret",
                   "api_key", "apikey", "credencial", "privada")


class ErroRajada(RuntimeError):
    pass


def _tem_segredo(obj):
    if isinstance(obj, dict):
        for nome, valor in obj.items():
            texto = str(nome).lower()
            if any(t in texto for t in _CAMPOS_SEGREDO):
                return True
            if _tem_segredo(valor):
                return True
    elif isinstance(obj, (list, tuple)):
        return any(_tem_segredo(v) for v in obj)
    return False


def _endpoint(valor):
    if not isinstance(valor, str) or " " in valor or ":" not in valor:
        return None
    ip, _, porta = valor.rpartition(":")
    if not ip:
        return None
    try:
        p = int(porta)
    except ValueError:
        return None
    if not (1 <= p <= 65535):
        return None
    return (ip, p)


def _num(valor, nome):
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        raise ErroRajada(f"{nome} invalido")
    return float(valor)


class RajadaFuro:
    def __init__(self, aviso, *, meu_nat="desconhecido",
                 enviar_udp=None, enviar_tcp=None,
                 max_rajadas=6, intervalo_inicial_s=0.2, fator=2.0,
                 teto_intervalo_s=5.0, dormir=None):
        if not isinstance(aviso, dict):
            raise ErroRajada("aviso de furo invalido")
        if _tem_segredo(aviso):
            raise ErroRajada("aviso com campo de segredo recusado")
        if aviso.get("tipo") != "furo":
            raise ErroRajada("aviso nao e de furo")
        de = aviso.get("de")
        if not isinstance(de, str) or not de.strip():
            raise ErroRajada("controlador do aviso vazio")
        destino = _endpoint(aviso.get("endereco"))
        if destino is None:
            raise ErroRajada("endereco publico do controlador invalido")
        tipo_conexao = aviso.get("tipo_conexao", "sessao")
        if tipo_conexao not in TIPOS_CONEXAO:
            raise ErroRajada("tipo de conexao fora da lista da spec")
        if isinstance(max_rajadas, bool) or not isinstance(max_rajadas, int) \
                or not (1 <= max_rajadas <= 20):
            raise ErroRajada("max_rajadas fora da faixa 1..20")
        ini = _num(intervalo_inicial_s, "intervalo inicial")
        fat = _num(fator, "fator")
        teto = _num(teto_intervalo_s, "teto do intervalo")
        if not (0 < ini <= 60):
            raise ErroRajada("intervalo inicial fora da faixa")
        if not (1.0 <= fat <= 10.0):
            raise ErroRajada("fator fora da faixa 1..10")
        if not (ini <= teto <= 60):
            raise ErroRajada("teto do intervalo invalido")
        self.controlador = de
        self.destino = destino
        self.tipo_conexao = tipo_conexao
        self.meu_nat = str(meu_nat) if meu_nat else "desconhecido"
        self._enviar_udp = enviar_udp
        self._enviar_tcp = enviar_tcp
        self.max_rajadas = max_rajadas
        self.intervalo_inicial_s = ini
        self.fator = fat
        self.teto_intervalo_s = teto
        self._dormir = dormir or time.sleep
        self._parado = False
        self.rajadas = 0
        self.pacotes_udp = 0
        self.pacotes_tcp = 0
        self.falhas = 0
        self.intervalos_usados = []

    def plano_intervalos(self):
        """Intervalos entre rajadas (max_rajadas - 1 valores), crescente."""
        valores = []
        atual = self.intervalo_inicial_s
        for _ in range(self.max_rajadas - 1):
            valores.append(atual)
            atual = min(atual * self.fator, self.teto_intervalo_s)
        return valores

    def parar(self):
        self._parado = True

    @property
    def parado(self):
        return self._parado

    def _disparar(self, remetente, canal, seq):
        if remetente is None:
            return False
        pacote = {"tipo": "furo", "seq": seq,
                  "tipo_conexao": self.tipo_conexao}
        try:
            remetente(pacote, self.destino)
        except Exception:
            self.falhas += 1
            return False
        if canal == "udp":
            self.pacotes_udp += 1
        else:
            self.pacotes_tcp += 1
        return True

    def executar(self):
        if self._enviar_udp is None and self._enviar_tcp is None:
            raise ErroRajada("sem remetente: rajada nao pode ser fingida")
        intervalos = self.plano_intervalos()
        for seq in range(self.max_rajadas):
            if self._parado:
                break
            self._disparar(self._enviar_udp, "udp", seq)
            self._disparar(self._enviar_tcp, "tcp", seq)
            self.rajadas += 1
            if seq < len(intervalos) and not self._parado:
                espera = intervalos[seq]
                self.intervalos_usados.append(espera)
                self._dormir(espera)
        return self.resumo()

    def montar_confirmacao(self):
        if self._parado:
            raise ErroRajada("rajada parada: confirmacao nao e sucesso")
        if self.rajadas < 1 or (self.pacotes_udp + self.pacotes_tcp) < 1:
            raise ErroRajada("nenhum pacote da rajada foi aceito")
        return {"tipo": "furo_enviado", "para": self.controlador,
                "nat": self.meu_nat, "rajadas": self.rajadas}

    def resumo(self):
        return {"controlador": self.controlador,
                "tipo_conexao": self.tipo_conexao,
                "rajadas": self.rajadas,
                "pacotes_udp": self.pacotes_udp,
                "pacotes_tcp": self.pacotes_tcp,
                "falhas": self.falhas,
                "intervalos_usados": list(self.intervalos_usados),
                "parado": self._parado}
