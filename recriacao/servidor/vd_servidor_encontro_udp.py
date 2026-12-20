#!/usr/bin/env python3
"""Virtux Desk — servidor de encontro por UDP (recriação).

Volta UDP em torno do MESMO núcleo `vd_servidor_encontro.
ServidorEncontro` (nenhuma regra duplicada): no desenho da
ESPEC-RECRIACAO-02 §2/§3.3, a presença (RegisterPeer) chega por
datagrama UDP na mesma porta do encontro (21116) — é o datagrama
que revela o endereço público do aparelho atrás do NAT.

Fio: um datagrama = um pacote enquadrado (cabeçalho de comprimento
de transporte/vd_enquadramento) com um envelope de
transporte/vd_codificacao, igual ao TCP. A origem do datagrama é o
endereço público OBSERVADO do aparelho e entra no núcleo no lugar
do endereço da conexão TCP. Avisos do núcleo ao aparelho (PunchHole,
FetchLocalAddr, RequestRelay, respostas de pendência vencida) saem
como datagrama pra última origem conhecida dele, pelo escritor
adaptador abaixo — que fala a mesma interface `enviar(nome, dict)`
do escritor TCP do núcleo.

Datagrama inválido, que não decodifica ou acima do teto é contado
e descartado sem derrubar o atendimento dos outros. Aparelho é
identificado pela origem (mapa origem -> aparelho mantido a partir
dos RegisterPeer/RegisterPk que passaram).

Uso (atalho; o desenho completo é o vd_servidor_principal):
    python3 vd_servidor_encontro_udp.py [--host 0.0.0.0]
        [--porta 21116] [--ttl-presenca 45]
        [--persistencia caminho/encontro-vinculos.json]
"""

import argparse
import asyncio
import sys
from pathlib import Path

_PASTA = Path(__file__).resolve().parent
for _sub in ("fundacao", "transporte"):
    _caminho = str(_PASTA.parent / _sub)
    if _caminho not in sys.path:
        sys.path.insert(0, _caminho)

try:
    from vd_servidor_encontro import (
        ServidorEncontro, codificar_mensagem_envelope,
        decodificar_mensagem_envelope)
except ImportError:
    ServidorEncontro = None

try:
    from vd_enquadramento import Decodificador as _DecodificadorQuadros
    from vd_enquadramento import codificar as _enquadrar
except ImportError:
    _DecodificadorQuadros = None
    _enquadrar = None

TETO_DATAGRAMA = 16384


class EscritorUdp:
    """Adaptador com a interface de escritor que o núcleo espera.

    Cada enviar() vira UM datagrama enquadrado pra origem atual do
    aparelho, via transporte injetado.
    """

    def __init__(self, transporte, endereco):
        self._transporte = transporte
        self.endereco = endereco
        self._fechado = False

    def is_closing(self):
        return self._fechado or self._transporte is None

    async def enviar(self, nome, spec):
        if self.is_closing():
            return False
        try:
            dados = _enquadrar(codificar_mensagem_envelope(nome, spec))
            self._transporte.sendto(dados, self.endereco)
            return True
        except (OSError, ValueError, RuntimeError):
            self._fechado = True
            return False

    def fechar(self):
        self._fechado = True


class ProtocoloEncontroUdp(asyncio.DatagramProtocol):
    """Protocolo de datagramas que conduz as mensagens ao núcleo."""

    def __init__(self, nucleo, teto=TETO_DATAGRAMA):
        if nucleo is None:
            raise ValueError("nucleo_obrigatorio")
        self.nucleo = nucleo
        self.teto = int(teto)
        self.transporte = None
        self.por_origem = {}   # (ip, porta) -> Aparelho
        self.invalidos = 0
        self.acima_do_teto = 0
        self.recebidos = 0

    def connection_made(self, transporte):
        self.transporte = transporte

    def connection_lost(self, exc):
        self.transporte = None

    def error_received(self, exc):
        self.invalidos += 1

    def datagram_received(self, dados, endereco):
        self.recebidos += 1
        if len(dados) > self.teto:
            self.acima_do_teto += 1
            return
        if _DecodificadorQuadros is None:
            self.invalidos += 1
            return
        try:
            pacotes = _DecodificadorQuadros().alimentar(dados)
            if len(pacotes) != 1:
                raise ValueError("datagrama sem exatamente um pacote")
            nome, valores = decodificar_mensagem_envelope(pacotes[0])
        except Exception:
            self.invalidos += 1
            return
        asyncio.ensure_future(self._atender(nome, valores, endereco))

    async def _atender(self, nome, valores, endereco):
        nucleo = self.nucleo
        aparelho = self.por_origem.get(endereco)
        # Presença fantasma: origem de aparelho expirado/removido
        # não continua sendo atendida como se fosse ele.
        if aparelho is not None and \
                nucleo.aparelhos.get(aparelho.id) is not aparelho:
            self.por_origem.pop(endereco, None)
            aparelho = None
        escritor = EscritorUdp(self.transporte, endereco)
        if aparelho is not None and aparelho.escritor is not None \
                and hasattr(aparelho.escritor, "endereco"):
            escritor = aparelho.escritor
            escritor.endereco = endereco
        resposta, novo = await nucleo.tratar(
            nome, valores, endereco, escritor, aparelho=aparelho,
            porta_destino=21116)
        if novo is not None:
            self.por_origem[endereco] = novo
            if novo.escritor is None:
                novo.escritor = escritor
        if resposta is not None:
            await escritor.enviar(resposta[0], resposta[1])


async def criar_servidor_udp(nucleo, host="0.0.0.0", porta=21116,
                             teto=TETO_DATAGRAMA):
    """Sobe o atendimento UDP do núcleo. Devolve (transporte, protocolo)."""
    loop = asyncio.get_running_loop()
    transporte, protocolo = await loop.create_datagram_endpoint(
        lambda: ProtocoloEncontroUdp(nucleo, teto=teto),
        local_addr=(host, porta))
    return transporte, protocolo


async def main():
    parser = argparse.ArgumentParser(
        description="Servidor de encontro UDP do Virtux Desk (atalho)")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--porta", type=int, default=21116)
    parser.add_argument("--ttl-presenca", type=float, default=45.0)
    parser.add_argument("--persistencia", default=None)
    args = parser.parse_args()
    if ServidorEncontro is None:
        raise SystemExit("vd_servidor_encontro nao encontrado")
    nucleo = ServidorEncontro(ttl_presenca=args.ttl_presenca,
                              caminho_persistencia=args.persistencia)
    transporte, _protocolo = await criar_servidor_udp(
        nucleo, host=args.host, porta=args.porta)
    varredura = asyncio.create_task(nucleo.varredura())
    print(f"Servidor de encontro UDP ouvindo em {args.host}:{args.porta}")
    try:
        await asyncio.Event().wait()
    finally:
        varredura.cancel()
        transporte.close()
        nucleo.salvar_persistencia()


if __name__ == "__main__":
    asyncio.run(main())
