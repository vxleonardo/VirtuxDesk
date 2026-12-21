#!/usr/bin/env python3
"""Virtux Desk — volta de rede TCP do teste de NAT (porta 21115).

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir da ESPEC-RECRIACAO-02-protocolo.md §3.4, §4.1 passo 1 e §5.1:

- §3.4: o cliente descobre o tipo de NAT pedindo ao servidor, que
  devolve o endereço público observado naquela conexão;
- §4.1 passo 1: descobrir o NAT é uma conexão TCP NOVA, separada da
  conexão longa de sinalização (21116) — é a porta 21115;
- §5.1: com chave de servidor configurada, o canal dessa conexão
  também nasce da troca de chaves (KeyExchange/KxParams).

O que faltava na recriação: o núcleo (`vd_servidor_nat`) não abre
soquete, a guarda da fronteira Kx (`vd_servidor_nat_canal`) também
não, e o servidor principal só ouvia a 21116 — ninguém criava a
conexão da guarda por conexão de rede na 21115. Este módulo é essa
volta, sem regra nova de NAT nem de cripto:

- `ServidorNatTcp(guarda=...)`: a cada conexão TCP aceita, pede UMA
  conexão nova à guarda (`guarda.nova_conexao()`): canal efêmero é
  por conexão, nunca compartilhado — replay de envelope de uma
  conexão na outra é recusado pela própria guarda/canal;
- com cifragem oferecida, a primeira linha enviada é o
  `kx_parametros` daquela conexão; a primeira linha recebida tem que
  ser a `kx_troca` dela (a guarda recusa o resto, sem tocar no
  núcleo). Sem chave configurada (guarda sem `assinar`), a volta roda
  em claro honesto: nenhum parâmetro é oferecido e nada finge
  proteção que não existe;
- cada linha seguinte é um objeto JSON entregue a
  `conexao.receber(mensagem, endereco_observado)`, onde o endereço
  observado é o `peername` DESTA conexão de rede — nunca o declarado
  na mensagem; a resposta da guarda volta como uma linha JSON
  (lacrada quando o canal está estabelecido, pela própria guarda);
- linha que não é JSON devolve {"tipo": "erro", "motivo":
  "json_invalido"} e a conexão segue; {"tipo": "sair"} encerra a
  conexão sem passar pela guarda; leitura parada além do prazo
  (padrão 30 s, faixa 1 a 300) encerra só aquela conexão;
- ao cair/encerrar, `conexao.encerrar()` apaga o canal daquela
  conexão e as outras seguem intactas;
- `resumo()` junta os contadores da guarda com as conexões ativas:
  nenhum endereço de ninguém sai daqui.

Uso:
    guarda = GuardaNatCanal(assinar=assinar_da_raiz)  # ou sem assinar
    volta = ServidorNatTcp(guarda=guarda)
    await volta.iniciar("0.0.0.0", 21115)   # ou: python3 <modulo>

Somente biblioteca padrão (asyncio).
"""

import argparse
import asyncio
import json
import os
import sys

try:
    from vd_servidor_nat_canal import GuardaNatCanal
except ImportError:  # pragma: no cover - caminho de teste local
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from vd_servidor_nat_canal import GuardaNatCanal

__all__ = ["ServidorNatTcp", "PORTA_NAT"]


PORTA_NAT = 21115
_LIMITE_LINHA = 65536


class ServidorNatTcp:
    """Escuta TCP da 21115: uma conexão da guarda por conexão."""

    def __init__(self, guarda=None, teste_nat=None, assinar=None,
                 fabrica_canal=None, prazo_leitura=30.0):
        if isinstance(prazo_leitura, bool) or \
                not isinstance(prazo_leitura, (int, float)) or \
                not 1 <= float(prazo_leitura) <= 300:
            raise ValueError("prazo_leitura fora da faixa 1..300")
        if guarda is None:
            guarda = GuardaNatCanal(teste_nat=teste_nat, assinar=assinar,
                                    fabrica_canal=fabrica_canal)
        elif any(x is not None for x in (teste_nat, assinar, fabrica_canal)):
            raise ValueError("passe a guarda pronta ou os ingredientes dela")
        self.guarda = guarda
        self.prazo_leitura = float(prazo_leitura)
        self._escuta = None
        self._ativas = set()
        self.encerradas = 0

    @property
    def oferece_cifragem(self):
        return self.guarda.oferece_cifragem

    @property
    def ouvindo(self):
        return self._escuta is not None

    async def _enviar(self, escritor, mensagem):
        try:
            escritor.write((json.dumps(mensagem, ensure_ascii=False) +
                            "\n").encode("utf-8"))
            await escritor.drain()
            return True
        except (ConnectionError, asyncio.CancelledError):
            return False

    async def atender(self, leitor, escritor):
        """Atende uma conexão de rede com uma conexão nova da guarda."""
        endereco = escritor.get_extra_info("peername")
        conexao = self.guarda.nova_conexao()
        self._ativas.add(escritor)
        try:
            if conexao.oferece_cifragem:
                try:
                    parametros = conexao.parametros()
                except ValueError:
                    return
                if not await self._enviar(escritor, parametros):
                    return
            while True:
                try:
                    linha = await asyncio.wait_for(
                        leitor.readline(), timeout=self.prazo_leitura)
                except asyncio.TimeoutError:
                    break
                if not linha:
                    break
                try:
                    mensagem = json.loads(linha.decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    if not await self._enviar(
                            escritor, {"tipo": "erro",
                                       "motivo": "json_invalido"}):
                        break
                    continue
                if isinstance(mensagem, dict) and \
                        mensagem.get("tipo") == "sair":
                    break
                resposta = conexao.receber(mensagem, endereco)
                if resposta is not None and \
                        not await self._enviar(escritor, resposta):
                    break
        except (ConnectionError, asyncio.CancelledError):
            pass
        finally:
            conexao.encerrar()
            self._ativas.discard(escritor)
            self.encerradas += 1
            try:
                escritor.close()
            except Exception:
                pass

    async def iniciar(self, host="0.0.0.0", porta=PORTA_NAT):
        if self._escuta is not None:
            raise ValueError("a volta de NAT ja esta ouvindo")
        self._escuta = await asyncio.start_server(
            self.atender, host, porta, limit=_LIMITE_LINHA)
        return self._escuta

    async def parar(self):
        if self._escuta is not None:
            self._escuta.close()
            await self._escuta.wait_closed()
            self._escuta = None
        for escritor in list(self._ativas):
            try:
                escritor.close()
            except Exception:
                pass

    def resumo(self):
        resumo = self.guarda.resumo()
        resumo["ativas"] = len(self._ativas)
        resumo["encerradas"] = self.encerradas
        resumo["ouvindo"] = self.ouvindo
        return resumo


async def _main_async(args):
    volta = ServidorNatTcp(prazo_leitura=args.prazo)
    escuta = await volta.iniciar(args.host, args.porta)
    enderecos = ", ".join(str(s.getsockname()) for s in escuta.sockets)
    print(f"Teste de NAT ouvindo em {enderecos} "
          f"(sem chave de servidor nesta volta: modo claro, "
          f"prazo de leitura {args.prazo}s)")
    try:
        await escuta.serve_forever()
    finally:
        await volta.parar()


def main():
    parser = argparse.ArgumentParser(
        description="Volta TCP do teste de NAT do Virtux Desk (21115)")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--porta", type=int, default=PORTA_NAT)
    parser.add_argument("--prazo", type=float, default=30.0,
                        help="segundos sem linha até encerrar a conexão")
    args = parser.parse_args()
    asyncio.run(_main_async(args))


if __name__ == "__main__":
    main()
