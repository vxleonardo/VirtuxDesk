#!/usr/bin/env python3
"""Virtux Desk — teste de NAT do servidor sob a troca Kx (porta 21115).

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir da ESPEC-RECRIACAO-02-protocolo.md §3.4, §4.1 passo 3 e §5.1:

- §3.4: quem mede o NAT é o servidor de encontro — o cliente pede
  (TestNatRequest) e recebe (TestNatResponse) o endereço público que
  o servidor observou naquela conexão;
- §4.1/§5.1: antes ou junto do registro, o canal com o servidor pode
  ser cifrado com a troca de chaves (KeyExchange/KxParams) quando há
  chave de servidor configurada. O núcleo do teste de NAT
  (`vd_servidor_nat.TesteNatServidor`) aceitava o pedido como dict em
  claro, sem essa fronteira: numa conexão do handler de 21115, um
  pedido em claro seria atendido mesmo com o servidor oferecendo
  cifragem, e a resposta (endereço público observado + classificação)
  voltaria em claro.

Este módulo é a guarda dessa fronteira, sem mudar o núcleo:

- `GuardaNatCanal(teste_nat, assinar=...)`: com `assinar` (a mesma
  família injetável de `vd_encontro_canal.CanalEncontroServidor`),
  cada conexão nova (`nova_conexao()`) abre com `parametros()`
  (kx_parametros assinados), só aceita `kx_troca` como mensagem em
  claro, e daí em diante só atende pedido dentro do envelope lacrado
  de `vd_encontro_canal_volta` ({"tipo": "lacrado", ...}); a resposta
  do núcleo volta lacrada pelo mesmo canal;
- pedido em claro antes da troca, em claro depois da troca, envelope
  adulterado/repetido/fora de ordem, parâmetros repetidos na mesma
  conexão e corpo aberto que não é um pedido de NAT: tudo recusado
  com motivo simples, e NADA chega ao núcleo (contador de pedidos do
  núcleo não anda, nenhuma observação é guardada);
- sem `assinar`, não há cifragem pra oferecer (como a especificação
  prevê pra servidor sem chave configurada): `oferece_cifragem` é
  False, `parametros()` falha fechado e a conexão atende o pedido em
  claro pelo núcleo, sem fingir proteção que não existe;
- o endereço público continua sendo SEMPRE o observado pelo handler
  na conexão (`endereco_observado` passado a `receber()`), nunca o
  declarado na mensagem — a guarda só transporta esse valor até o
  núcleo, não o lê da mensagem;
- `visao()` só traz estado, contadores e a impressão digital curta
  do canal: chave, efêmera privada e endereço de ninguém não saem.

O que ele NÃO faz: não abre soquete (quem atende a 21115 é o handler
do servidor principal, que cria uma conexão da guarda por conexão de
rede e entrega mensagem + endereço observado), não classifica NAT
(quem classifica é o núcleo) e não guarda nada em arquivo.
"""

import os
import sys

try:
    from vd_encontro_canal import CanalEncontroServidor
    from vd_encontro_canal_volta import abrir_mensagem, lacrar_mensagem
    from vd_servidor_nat import TesteNatServidor
except ImportError:  # pragma: no cover - caminho de teste local
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from vd_encontro_canal import CanalEncontroServidor
    from vd_encontro_canal_volta import abrir_mensagem, lacrar_mensagem
    from vd_servidor_nat import TesteNatServidor

__all__ = ["GuardaNatCanal", "ConexaoNatCanal"]


class ConexaoNatCanal:
    """Uma conexão de teste de NAT, com ou sem canal cifrado."""

    def __init__(self, teste_nat, assinar=None, fabrica_canal=None):
        self._teste = teste_nat
        self._assinar = assinar
        self._fabrica = fabrica_canal
        self._canal = None
        self._troca_feita = False
        self.estado = "claro" if assinar is None and fabrica_canal is None \
            else "aguardando_troca"
        self.motivo_falha = ""
        self.atendidos = 0
        self.atendidos_lacrados = 0
        self.recusados = 0

    @property
    def oferece_cifragem(self):
        return self._assinar is not None or self._fabrica is not None

    @property
    def estabelecida(self):
        return self._troca_feita

    def parametros(self):
        """Primeira mensagem da conexão cifrada: kx_parametros."""
        if not self.oferece_cifragem:
            raise ValueError("servidor sem chave nao oferece cifragem")
        if self._canal is not None:
            raise ValueError("parametros ja oferecidos nesta conexao")
        canal = self._fabrica() if self._fabrica is not None else \
            CanalEncontroServidor(assinar=self._assinar)
        self._canal = canal
        return canal.parametros()

    def receber(self, mensagem, endereco_observado):
        """Atende uma mensagem da conexão e devolve a resposta ou None.

        Devolve None só pra `kx_troca` aceita (a troca não tem resposta
        de NAT: o canal fica estabelecido e o pedido vem lacrado em
        seguida). Recusa devolve {"tipo": "nat_resposta",
        "resultado": "recusado", "motivo": ...} sem tocar no núcleo.
        """
        if not self.oferece_cifragem:
            return self._atender(mensagem, endereco_observado, lacrado=False)
        tipo = mensagem.get("tipo") if isinstance(mensagem, dict) else None
        if tipo == "kx_troca":
            if self._troca_feita or self._canal is None:
                return self._recusar("troca_fora_de_ordem")
            try:
                self._canal.receber_troca(mensagem)
            except ValueError:
                return self._recusar("troca_recusada")
            self._troca_feita = True
            self.estado = "estabelecida"
            return None
        if tipo == "kx_parametros":
            return self._recusar("parametros_repetidos")
        if not self._troca_feita:
            return self._recusar("canal_obrigatorio")
        if tipo != "lacrado":
            return self._recusar("mensagem_em_claro_apos_troca")
        try:
            aberta = abrir_mensagem(self._canal, mensagem)
        except ValueError:
            return self._recusar("envelope_recusado")
        resposta = self._atender(aberta, endereco_observado, lacrado=True)
        if resposta.get("resultado") == "recusado":
            return resposta
        return lacrar_mensagem(self._canal, resposta)

    def _atender(self, mensagem, endereco_observado, lacrado):
        if not isinstance(mensagem, dict) or \
                mensagem.get("tipo") != "nat_pedido":
            return self._recusar("pedido_invalido")
        aparelho = mensagem.get("aparelho")
        pedido = {campo: mensagem[campo] for campo in ("sonda", "destino")
                  if campo in mensagem}
        # Campos extras (inclui qualquer cara de segredo) vão inteiros
        # pro núcleo na forma de chaves do pedido: o núcleo recusa
        # campo com cara de segredo; aqui repassamos as chaves extras
        # pra essa recusa continuar valendo dentro do envelope.
        for campo in mensagem:
            if campo not in ("tipo", "aparelho", "sonda", "destino"):
                pedido[campo] = mensagem[campo]
        resposta = self._teste.registrar_pedido(
            aparelho, pedido, endereco_observado)
        if resposta.get("resultado") == "ok":
            self.atendidos += 1
            if lacrado:
                self.atendidos_lacrados += 1
        return resposta

    def _recusar(self, motivo):
        self.recusados += 1
        return {"tipo": "nat_resposta", "resultado": "recusado",
                "motivo": motivo}

    def encerrar(self):
        if self._canal is not None:
            self._canal.encerrar()
            self._canal = None
        self.estado = "encerrada"

    def visao(self):
        return {"estado": self.estado,
                "oferece_cifragem": self.oferece_cifragem,
                "impressao_digital": (self._canal.impressao_digital()
                                      if self._canal is not None else ""),
                "atendidos": self.atendidos,
                "atendidos_lacrados": self.atendidos_lacrados,
                "recusados": self.recusados}


class GuardaNatCanal:
    """Fábrica de conexões de NAT sob a troca Kx, sobre o núcleo."""

    def __init__(self, teste_nat=None, assinar=None, fabrica_canal=None):
        self.teste_nat = teste_nat if teste_nat is not None \
            else TesteNatServidor()
        self._assinar = assinar
        self._fabrica = fabrica_canal
        self.conexoes = 0

    @property
    def oferece_cifragem(self):
        return self._assinar is not None or self._fabrica is not None

    def nova_conexao(self):
        self.conexoes += 1
        return ConexaoNatCanal(self.teste_nat, assinar=self._assinar,
                               fabrica_canal=self._fabrica)

    def resumo(self):
        resumo = self.teste_nat.resumo()
        resumo["conexoes"] = self.conexoes
        resumo["oferece_cifragem"] = self.oferece_cifragem
        return resumo
