#!/usr/bin/env python3
"""Virtux Desk — servidor principal (recriação): UM núcleo, três portas.

Sobe, sobre a MESMA instância de ServidorEncontro (a regra única):

- TCP 21116: sinalização (RegisterPk, PunchHoleRequest, RequestRelay,
  TestNatRequest, OnlineRequest);
- UDP 21116: presença leve (RegisterPeer) e o mesmo despacho;
- TCP 21115: teste de NAT (§3.4) — TestNatRequest/TestNatResponse com
  a porta pública observada daquela conexão;
- TCP 21117: o ServidorRele (hbbr), pareado pelo próprio núcleo via
  LigacaoReleEncontro quando um RequestRelay é aceito.

Ligado por padrão:
- persistência dos vínculos em <diretorio-dados>/encontro-vinculos.json
  (atômica, 0600, via vd_servidor_persistencia);
- a chave raiz Ed25519 do servidor em <diretorio-dados>/id_ed25519
  (+ .pub), carregada ou gerada na primeira subida por
  vd_servidor_chave e injetada no núcleo como assinador/verificador
  real: PunchHoleResponse e RelayResponse saem com o IdPk assinado
  da §6.1, nunca com a chave crua declarada.

Os mains antigos (vd_servidor_encontro, vd_servidor_encontro_udp,
vd_servidor_rele) são atalhos de uma volta só sobre estas mesmas
peças; o desenho de produção é este aqui.

Uso:
    python3 vd_servidor_principal.py [--host 0.0.0.0]
        [--porta-encontro 21116] [--porta-nat 21115]
        [--porta-rele 21117] [--diretorio-dados dados]
        [--ttl-presenca 45] [--serial-config 0]
        [--servidores-rendezvous host1,host2] [--sem-persistencia]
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

from vd_servidor_assinatura import AssinaturaVinculo
from vd_servidor_chave import ChaveRaiz
from vd_servidor_encontro import ServidorEncontro
from vd_servidor_encontro_udp import criar_servidor_udp
from vd_servidor_rele import ServidorRele, ServidorReleTcp
from vd_servidor_rele_encontro import LigacaoReleEncontro

try:
    from vd_identidade import Identidade
except ImportError:
    Identidade = None


class ServidorPrincipal:
    """O conjunto inteiro: núcleo + TCP/UDP/NAT + relé + raiz."""

    def __init__(self, host="0.0.0.0", porta_encontro=21116,
                 porta_nat=21115, porta_rele=21117, diretorio_dados=None,
                 ttl_presenca=45.0, ttl_pendencia_furo=10.0,
                 serial_config=0, servidores_rendezvous=None,
                 persistencia=True, prazo_pareamento_rele=30.0,
                 relay_server=None, kx_versao=1):
        self.host = host
        self.porta_encontro = int(porta_encontro)
        self.porta_nat = int(porta_nat)
        self.porta_rele = int(porta_rele)
        if diretorio_dados is None:
            diretorio_dados = _PASTA / "dados"
        self.diretorio_dados = Path(diretorio_dados)
        self.diretorio_dados.mkdir(parents=True, exist_ok=True)
        # Chave raiz: carrega ou gera; injeta assinador/verificador.
        self.raiz = ChaveRaiz(self.diretorio_dados)
        publica_raiz = self.raiz.chave_publica

        def verificar(mensagem, assinatura):
            if Identidade is None:
                return False
            return Identidade.verificar(publica_raiz, mensagem,
                                        assinatura)

        assinatura = AssinaturaVinculo(assinar=self.raiz.assinar,
                                       verificar=verificar)
        caminho_persistencia = None
        if persistencia:
            caminho_persistencia = str(
                self.diretorio_dados / "encontro-vinculos.json")
        if relay_server is None:
            relay_server = "%s:%d" % (host if host not in ("0.0.0.0", "")
                                      else "127.0.0.1", self.porta_rele)
        self.relay_server = relay_server
        self.nucleo = ServidorEncontro(
            ttl_presenca=ttl_presenca,
            ttl_pendencia_furo=ttl_pendencia_furo,
            caminho_persistencia=caminho_persistencia,
            assinatura=assinatura,
            serial_config=serial_config,
            servidores_rendezvous=servidores_rendezvous or [],
            relay_server=relay_server,
            kx_identidade=self.raiz,
            kx_versao=kx_versao)
        self.rele = ServidorRele(prazo_pareamento=prazo_pareamento_rele)
        self.ligacao = LigacaoReleEncontro(self.nucleo, self.rele,
                                           endereco_rele=relay_server)
        self.nucleo.definir_rele(ligacao_rele=self.ligacao,
                                 rele=self.rele)
        self._tcp = None
        self._nat = None
        self._udp_transporte = None
        self._udp_protocolo = None
        self._rele_tcp = None
        self._tarefas = []

    # ---------- teste de NAT (21115) ----------

    async def _atender_nat(self, leitor, escritor):
        """Uma conexão de teste de NAT: lê UM envelope e responde."""
        from vd_servidor_encontro import EscritorCodecTcp
        endereco = escritor.get_extra_info("peername")
        escritor_codec = EscritorCodecTcp(escritor)
        try:
            from vd_enquadramento import Decodificador
            from vd_servidor_encontro import \
                decodificar_mensagem_envelope
            decodificador = Decodificador()
            dados = await asyncio.wait_for(leitor.read(65536),
                                           timeout=10.0)
            if not dados:
                return
            for pacote in decodificador.alimentar(dados):
                nome, valores = decodificar_mensagem_envelope(pacote)
                if nome != "TestNatRequest":
                    continue
                resposta, _ = await self.nucleo.tratar(
                    nome, valores, endereco, escritor_codec,
                    porta_destino=self.porta_nat)
                if resposta is not None:
                    await escritor_codec.enviar(resposta[0], resposta[1])
        except (asyncio.TimeoutError, ConnectionError, Exception):
            pass
        finally:
            escritor_codec.fechar()

    # ---------- subida / descida ----------

    async def iniciar(self):
        self._tcp = await asyncio.start_server(
            self.nucleo.atender, self.host, self.porta_encontro,
            limit=65536)
        self._nat = await asyncio.start_server(
            self._atender_nat, self.host, self.porta_nat, limit=65536)
        self._udp_transporte, self._udp_protocolo = \
            await criar_servidor_udp(self.nucleo, host=self.host,
                                     porta=self.porta_encontro)
        self._rele_tcp = ServidorReleTcp(self.rele, host=self.host,
                                         porta=self.porta_rele)
        self._rele_tcp.iniciar()
        self.porta_rele = self._rele_tcp.porta
        self._tarefas.append(asyncio.create_task(self.nucleo.varredura()))
        return self

    async def parar(self):
        for tarefa in self._tarefas:
            tarefa.cancel()
        if self._rele_tcp is not None:
            self._rele_tcp.parar()
        if self._udp_transporte is not None:
            self._udp_transporte.close()
        for servidor in (self._tcp, self._nat):
            if servidor is not None:
                servidor.close()
        self.nucleo.salvar_persistencia()

    async def servir(self):
        await self.iniciar()
        print(f"Virtux Desk servidor: encontro TCP/UDP "
              f"{self.host}:{self.porta_encontro}, NAT TCP "
              f"{self.host}:{self.porta_nat}, rele TCP "
              f"{self.host}:{self.porta_rele}")
        print(f"Dados em {self.diretorio_dados} "
              f"(raiz {'gerada agora' if self.raiz.gerada_agora else 'carregada'}, "
              f"{len(self.nucleo.vinculos)} vinculos carregados, "
              f"relay {self.relay_server})")
        try:
            await asyncio.Event().wait()
        finally:
            await self.parar()


async def main():
    parser = argparse.ArgumentParser(
        description="Servidor principal do Virtux Desk (recriacao): "
                    "encontro + NAT + rele sobre o mesmo nucleo")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--porta-encontro", type=int, default=21116)
    parser.add_argument("--porta-nat", type=int, default=21115)
    parser.add_argument("--porta-rele", type=int, default=21117)
    parser.add_argument("--diretorio-dados", default=None)
    parser.add_argument("--ttl-presenca", type=float, default=45.0)
    parser.add_argument("--ttl-pendencia-furo", type=float, default=10.0)
    parser.add_argument("--serial-config", type=int, default=0)
    parser.add_argument("--prazo-pareamento-rele", type=float,
                        default=30.0)
    parser.add_argument("--servidores-rendezvous", default="")
    parser.add_argument("--sem-persistencia", action="store_true")
    args = parser.parse_args()
    servidores = [s.strip() for s in args.servidores_rendezvous.split(",")
                  if s.strip()]
    principal = ServidorPrincipal(
        host=args.host, porta_encontro=args.porta_encontro,
        porta_nat=args.porta_nat, porta_rele=args.porta_rele,
        diretorio_dados=args.diretorio_dados,
        ttl_presenca=args.ttl_presenca,
        ttl_pendencia_furo=args.ttl_pendencia_furo,
        serial_config=args.serial_config,
        servidores_rendezvous=servidores,
        persistencia=not args.sem_persistencia,
        prazo_pareamento_rele=args.prazo_pareamento_rele)
    await principal.servir()


if __name__ == "__main__":
    asyncio.run(main())
