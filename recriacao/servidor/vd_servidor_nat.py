#!/usr/bin/env python3
"""Virtux Desk — teste de NAT assistido pelo servidor de encontro.

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir da ESPEC-RECRIACAO-02-protocolo.md §3.4: no desenho estudado,
quem mede o NAT é o servidor de encontro — o cliente pede o teste
(TestNatRequest) e o servidor devolve (TestNatResponse) o endereço
público que ELE observou naquela conexão; comparando o mapeamento
entre conexões e destinos, o tipo sai: assimétrico (cone, o mesmo
endereço público pra todo destino) ou simétrico (um mapeamento novo
por destino).

O que este módulo faz:

- `TesteNatServidor.registrar_pedido(aparelho_id, mensagem,
  endereco_observado)`: recebe o pedido de um aparelho registrado. O
  endereço público da resposta é SEMPRE o observado pelo servidor na
  conexão que trouxe o pedido — endereço declarado na mensagem é
  ignorado, porque NAT se mede do lado de fora, nunca da palavra do
  cliente;
- cada pedido traz `sonda` (rótulo curto da sondagem, ex. "a"/"b") e
  `destino` (o endpoint do servidor consultado, "ip:porta": o mesmo
  núcleo pode ser ouvido em duas portas, e é a comparação entre
  destinos que classifica). A observação fica guardada por aparelho e
  por sonda, com prazo curto (padrão 120 s, faixa 10 a 3600): sonda
  repetida substitui a observação anterior daquela sonda;
- a resposta `nat_resposta` devolve a sonda, o público observado
  ({ip, porta}), quantas observações válidas o aparelho tem e, quando
  já há pelo menos duas observações de destinos com IPs distintos, a
  `classificacao` no mesmo vocabulário do teste do cliente
  (`vd_encontro_nat.classificar`, reaproveitado quando o módulo está
  por perto; sem ele, cai numa classificação local com as mesmas
  regras). Com observação de menos, `classificacao` é None e o
  `motivo` diz "observacoes_insuficientes": o servidor nunca inventa
  tipo;
- `esquecer(aparelho_id)`: apaga as observações do aparelho (fim de
  sessão, troca de rede); `resumo()` traz só contadores, sem endereço
  de ninguém;
- campo com cara de segredo no pedido (sonda, destino ou qualquer
  chave extra) é recusado com motivo simples, sem guardar nada.

O que ele NÃO faz: não abre soquete (quem atende é o servidor de
encontro, TCP ou UDP, e passa o endereço observado da conexão), não
decide direto x relay (só devolve público e classificação) e não
guarda nada em arquivo.

Uso (dentro do ServidorEncontro):
    teste = TesteNatServidor()
    resposta = teste.registrar_pedido(
        "123456789", {"sonda": "a", "destino": "203.0.113.10:21116"},
        ("198.51.100.7", 54321))
    # {"tipo": "nat_resposta", "sonda": "a",
    #  "publico": {"ip": "198.51.100.7", "porta": 54321},
    #  "observacoes": 1, "classificacao": None,
    #  "motivo": "observacoes_insuficientes"}
"""

import time

try:
    from vd_encontro_nat import classificar as _classificar_cliente
except ImportError:  # módulo do cliente indisponível: regra local igual
    _classificar_cliente = None

_CAMPOS_SEGREDO = ("senha", "password", "token", "chave", "secret",
                   "api_key", "apikey", "credencial")


def _tem_cara_de_segredo(nome):
    texto = str(nome).lower()
    return any(trecho in texto for trecho in _CAMPOS_SEGREDO)


def _endpoint_valido(valor):
    """'ip:porta' simples: ip não vazio sem espaço, porta 1..65535."""
    if not isinstance(valor, str) or " " in valor:
        return False
    ip, sep, porta = valor.rpartition(":")
    if not sep or not ip or not porta.isdigit():
        return False
    return 1 <= int(porta) <= 65535


def _publico_de(endereco):
    """(ip, porta) observado -> 'ip:porta' ou None se inválido."""
    if not isinstance(endereco, (tuple, list)) or len(endereco) != 2:
        return None
    ip, porta = endereco
    if not isinstance(ip, str) or not ip or " " in ip:
        return None
    if isinstance(porta, bool) or not isinstance(porta, int):
        return None
    if not 1 <= porta <= 65535:
        return None
    return "%s:%d" % (ip, porta)


def _classificar_local(observacoes):
    """Mesmas regras do teste do cliente, sem depender dele.

    observacoes: lista de {"servidor": ..., "publico": ...} já válida.
    """
    ips = {o["servidor"].rpartition(":")[0] for o in observacoes}
    if len(observacoes) < 2 or len(ips) < 2:
        return {"tipo": "desconhecido", "detalhe": "indeterminado",
                "motivo": "observacoes_insuficientes"}
    if len({o["publico"] for o in observacoes}) == 1:
        return {"tipo": "assimetrico", "detalhe": "independente",
                "motivo": "mesmo_publico_pra_todo_destino"}
    por_ip = {}
    for obs in observacoes:
        ip = obs["servidor"].rpartition(":")[0]
        por_ip.setdefault(ip, set()).add(obs["publico"])
    detalhe = ("endereco_e_porta"
               if any(len(v) > 1 for v in por_ip.values())
               else "endereco")
    return {"tipo": "simetrico", "detalhe": detalhe,
            "motivo": "publico_muda_por_destino"}


def _classificar(observacoes):
    if _classificar_cliente is not None:
        return _classificar_cliente(observacoes)
    return _classificar_local(observacoes)


class TesteNatServidor:
    """Observações de NAT por aparelho, medidas pelo servidor."""

    def __init__(self, ttl_observacao=120.0, relogio=None):
        if isinstance(ttl_observacao, bool) or \
                not isinstance(ttl_observacao, (int, float)) or \
                not 10 <= float(ttl_observacao) <= 3600:
            raise ValueError("ttl_observacao fora da faixa 10..3600")
        self.ttl_observacao = float(ttl_observacao)
        self._relogio = relogio or time.monotonic
        # aparelho_id -> {sonda: {"servidor","publico","quando"}}
        self._observacoes = {}
        self.pedidos = 0
        self.recusados = 0
        self.classificacoes = 0

    # ---------- núcleo ----------

    def _validas(self, aparelho_id):
        """Observações dentro do prazo do aparelho (limpa as vencidas)."""
        agora = self._relogio()
        guardadas = self._observacoes.get(aparelho_id, {})
        vivas = {s: o for s, o in guardadas.items()
                 if agora - o["quando"] <= self.ttl_observacao}
        if vivas:
            self._observacoes[aparelho_id] = vivas
        else:
            self._observacoes.pop(aparelho_id, None)
        return vivas

    def registrar_pedido(self, aparelho_id, mensagem, endereco_observado):
        """Atende um pedido de teste de NAT e devolve a resposta.

        `endereco_observado` é o (ip, porta) que o servidor viu na
        conexão do pedido: é ele, e só ele, que vira o público da
        resposta e da observação guardada.
        """
        recusado = {"tipo": "nat_resposta", "resultado": "recusado"}
        if not isinstance(aparelho_id, str) or not aparelho_id.isdigit():
            self.recusados += 1
            return dict(recusado, motivo="aparelho_invalido")
        if not isinstance(mensagem, dict) or any(
                _tem_cara_de_segredo(campo) for campo in mensagem):
            self.recusados += 1
            return dict(recusado, motivo="pedido_com_segredo")
        sonda = mensagem.get("sonda")
        if not isinstance(sonda, str) or not 1 <= len(sonda) <= 32 \
                or " " in sonda or _tem_cara_de_segredo(sonda):
            self.recusados += 1
            return dict(recusado, motivo="sonda_invalida")
        destino = mensagem.get("destino")
        if not _endpoint_valido(destino):
            self.recusados += 1
            return dict(recusado, motivo="destino_invalido")
        publico = _publico_de(endereco_observado)
        if publico is None:
            self.recusados += 1
            return dict(recusado, motivo="endereco_observado_invalido")

        vivas = self._validas(aparelho_id)
        vivas[sonda] = {"servidor": destino, "publico": publico,
                        "quando": self._relogio()}
        self._observacoes[aparelho_id] = vivas
        self.pedidos += 1

        observacoes = [{"servidor": o["servidor"], "publico": o["publico"]}
                       for o in vivas.values()]
        classificacao = None
        motivo = "observacoes_insuficientes"
        ips = {o["servidor"].rpartition(":")[0] for o in observacoes}
        if len(observacoes) >= 2 and len(ips) >= 2:
            bruto = _classificar(observacoes)
            classificacao = {"tipo": bruto["tipo"],
                             "detalhe": bruto["detalhe"]}
            motivo = bruto["motivo"]
            self.classificacoes += 1
        ip, _, porta = publico.rpartition(":")
        return {"tipo": "nat_resposta", "resultado": "ok",
                "sonda": sonda,
                "publico": {"ip": ip, "porta": int(porta)},
                "observacoes": len(observacoes),
                "classificacao": classificacao,
                "motivo": motivo}

    def esquecer(self, aparelho_id):
        """Apaga as observações do aparelho. Devolve quantas havia."""
        return len(self._observacoes.pop(aparelho_id, {}))

    def resumo(self):
        """Só contadores: nenhum endereço sai daqui."""
        total = sum(len(self._validas(a)) for a in list(self._observacoes))
        return {"aparelhos": len(self._observacoes),
                "observacoes": total,
                "pedidos": self.pedidos,
                "recusados": self.recusados,
                "classificacoes": self.classificacoes}
