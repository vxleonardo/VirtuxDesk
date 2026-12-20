#!/usr/bin/env python3
"""Virtux Desk — servidor de encontro por UDP (recriação).

Código novo e original, escrito do zero a partir da
ESPEC-RECRIACAO-02: no desenho estudado, o registro e o batimento
chegam por datagrama UDP na mesma porta do encontro (21116) — é o
datagrama que revela o endereço público do aparelho atrás do NAT e é
dele que o furo sai. Este módulo é a volta UDP em torno do núcleo
`vd_servidor_encontro.ServidorEncontro`: nenhuma regra de registro,
presença, furo ou relay é reimplementada aqui.

Como funciona:

- um datagrama carrega UMA mensagem JSON inteira (datagrama já tem
  fronteira; nada de enquadramento de fluxo nem de linha);
- a origem do datagrama (IP, porta) é o endereço público observado do
  aparelho e entra no núcleo no lugar do endereço da conexão TCP;
- cada aparelho registrado por UDP ganha um escritor adaptador: o que
  o núcleo escreve nele (avisos de furo, confirmações, pareamento de
  relay) sai como datagrama pra última origem conhecida do aparelho;
- aparelho que muda de origem (NAT que trocou a porta, rede nova)
  passa a receber na origem nova a partir do datagrama seguinte;
- datagrama inválido, que não é objeto JSON ou acima do teto é
  contado e descartado (com erro de volta quando dá pra responder),
  sem derrubar o atendimento dos outros;
- mensagem de quem não registrou recebe `nao_registrado`, igual ao
  TCP; a presença continua valendo pelo prazo do núcleo, e a
  varredura dele segue rodando ao lado.

O que ele NÃO faz: não é o furo em si (quem fura são os aparelhos,
com o endereço que o encontro devolve) e não substitui o TCP — os
dois atendem o mesmo núcleo, na mesma porta, como no desenho.

Uso:
    python3 vd_servidor_encontro_udp.py [--host 0.0.0.0]
        [--porta 21116] [--ttl-presenca 45] [--ttl-relay 120]
        [--persistencia caminho/encontro-vinculos.json]
"""

import argparse
import asyncio
import json

try:
    from vd_servidor_encontro import ServidorEncontro
except ImportError:  # pragma: no cover - executado fora da pasta
    ServidorEncontro = None

TETO_DATAGRAMA = 16384


class EscritorUdp:
    """Adaptador com a cara do escritor TCP que o núcleo espera.

    O núcleo chama write(bytes) + drain(); aqui cada write vira um
    datagrama pra origem atual do aparelho, via transporte injetado.
    """

    def __init__(self, transporte, endereco):
        self._transporte = transporte
        self.endereco = endereco
        self._fechado = False

    def is_closing(self):
        return self._fechado or self._transporte is None

    def write(self, dados):
        if self.is_closing():
            return
        try:
            self._transporte.sendto(dados.rstrip(b"\n"), self.endereco)
        except (OSError, ValueError):
            self._fechado = True

    async def drain(self):
        return None

    def close(self):
        self._fechado = True


class ProtocoloEncontroUdp(asyncio.DatagramProtocol):
    """Protocolo de datagramas que conduz as mensagens ao núcleo."""

    def __init__(self, nucleo, teto=TETO_DATAGRAMA):
        if nucleo is None:
            raise ValueError("nucleo_obrigatorio")
        self.nucleo = nucleo
        self.teto = int(teto)
        self.transporte = None
        self.por_origem = {}   # (ip, porta) -> id do aparelho
        self.escritores = {}   # id -> EscritorUdp
        self.invalidos = 0
        self.acima_do_teto = 0
        self.recebidos = 0

    def connection_made(self, transporte):
        self.transporte = transporte

    def connection_lost(self, exc):
        self.transporte = None

    def error_received(self, exc):
        # Erro de rede de um datagrama (ex.: porta inalcançável da
        # volta) não derruba o atendimento: só conta como inválido.
        self.invalidos += 1

    # ---------- envio ----------

    def _responder(self, endereco, mensagem):
        if self.transporte is None:
            return False
        try:
            dados = json.dumps(mensagem).encode("utf-8")
            self.transporte.sendto(dados, endereco)
            return True
        except (OSError, ValueError):
            return False

    def _escritor_de(self, id_aparelho, endereco):
        # Escritor NOVO a cada datagrama de registro: o núcleo só
        # atribui o escritor ao aparelho quando o registro passa na
        # validação, então uma tentativa recusada vinda de outra
        # origem não sequestra o endereço de avisos do dono do ID.
        escritor = EscritorUdp(self.transporte, endereco)
        self.escritores[id_aparelho] = escritor
        return escritor

    # ---------- atendimento ----------

    def datagram_received(self, dados, endereco):
        self.recebidos += 1
        if len(dados) > self.teto:
            self.acima_do_teto += 1
            self._responder(endereco, {"tipo": "erro",
                                       "motivo": "datagrama_muito_grande"})
            return
        try:
            mensagem = json.loads(dados.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            self.invalidos += 1
            self._responder(endereco, {"tipo": "erro",
                                       "motivo": "json_invalido"})
            return
        if not isinstance(mensagem, dict):
            self.invalidos += 1
            self._responder(endereco, {"tipo": "erro",
                                       "motivo": "mensagem_invalida"})
            return
        asyncio.ensure_future(self._atender(mensagem, endereco))

    async def _atender(self, mensagem, endereco):
        nucleo = self.nucleo
        tipo = mensagem.get("tipo")
        id_conhecido = self.por_origem.get(endereco)
        if tipo == "registrar":
            id_aparelho = str(mensagem.get("id", ""))
            escritor = self._escritor_de(id_aparelho, endereco)
            resposta = nucleo.registrar(
                id_aparelho,
                str(mensagem.get("chave_publica", "")),
                str(mensagem.get("uuid", "")),
                endereco, escritor)
            if resposta.get("resultado") == "ok":
                self.por_origem[endereco] = id_aparelho
            self._responder(endereco, resposta)
            return
        if id_conhecido is None:
            self._responder(endereco, {"tipo": "erro",
                                       "motivo": "nao_registrado"})
            return
        aparelho = nucleo.aparelhos.get(id_conhecido)
        if aparelho is None:
            self.por_origem.pop(endereco, None)
            self._responder(endereco, {"tipo": "erro",
                                       "motivo": "nao_registrado"})
            return
        # Origem pode ter mudado desde o registro: o endereço público
        # observado agora é o que vale pra presença e pro furo.
        aparelho.endereco = endereco
        if isinstance(aparelho.escritor, EscritorUdp):
            aparelho.escritor.endereco = endereco
        import time
        aparelho.ultimo_visto = time.monotonic()
        if tipo == "presenca":
            self._responder(endereco, nucleo.tocar_presenca(aparelho))
        elif tipo == "consultar":
            self._responder(endereco,
                            nucleo.consultar(mensagem.get("ids", [])))
        elif tipo == "pedir_furo":
            resposta = await nucleo.pedir_furo(aparelho, mensagem)
            if resposta is not None:
                self._responder(endereco, resposta)
        elif tipo == "furo_enviado":
            resposta = await nucleo.furo_enviado(aparelho, mensagem)
            if resposta is not None:
                self._responder(endereco, resposta)
        elif tipo == "relay_criar":
            self._responder(endereco, nucleo.relay_criar(aparelho))
        elif tipo == "relay_entrar":
            resposta = await nucleo.relay_entrar(aparelho, mensagem)
            if resposta is not None:
                self._responder(endereco, resposta)
        elif tipo == "sair":
            aparelho.escritor = None
            self.escritores.pop(id_conhecido, None)
            self.por_origem.pop(endereco, None)
        else:
            self._responder(endereco, {"tipo": "erro",
                                       "motivo": "tipo_desconhecido"})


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
        description="Servidor de encontro UDP do Virtux Desk (recriação)")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--porta", type=int, default=21116)
    parser.add_argument("--ttl-presenca", type=float, default=45.0)
    parser.add_argument("--ttl-relay", type=float, default=120.0)
    parser.add_argument("--persistencia", default=None)
    args = parser.parse_args()
    if ServidorEncontro is None:
        raise SystemExit("vd_servidor_encontro nao encontrado")
    nucleo = ServidorEncontro(ttl_presenca=args.ttl_presenca,
                              ttl_relay=args.ttl_relay,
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
