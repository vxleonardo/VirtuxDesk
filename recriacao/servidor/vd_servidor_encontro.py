#!/usr/bin/env python3
"""Virtux Desk — servidor de encontro (a nossa versão do papel do hbbs).

Código novo da recriação, escrito do zero em Python puro (asyncio) a
partir dos fluxos descritos em branding/ESPEC-RECRIACAO-02-protocolo.md.
Não é compatível com o protocolo original: é o protocolo interno da
recriação, com mensagens JSON, uma por linha, sobre TCP.

O que este servidor faz:

- registro de aparelhos: ID numérico, chave pública e UUID da máquina,
  com o endereço público observado na própria conexão;
- presença com expiração: cada aparelho renova com batimentos e some da
  lista quando para de renovar;
- consulta de presença de uma lista de IDs;
- coordenação de furo de NAT: avisa o aparelho chamado, recebe a
  confirmação dele e libera os dois lados ao mesmo tempo, cada um com o
  endereço público do outro;
- pareamento de relay: código curto de uso único, com prazo, que junta
  os dois lados de uma sessão quando a conexão direta não fecha.

O que ele NÃO faz (próximos passos, ver README): não repassa o tráfego
da sessão (relay de bytes), não fala UDP, não persiste em disco e ainda
não assina o vínculo ID + chave com a chave raiz do servidor.

Uso:
    python3 vd_servidor_encontro.py [--host 0.0.0.0] [--porta 21116]
        [--ttl-presenca 45] [--ttl-relay 120]
"""

import argparse
import asyncio
import json
import secrets
import string
import time
import uuid

# Alfabeto sem caracteres ambíguos (sem 0/O, 1/I/L) para o código de relay
# ser ditado por telefone sem erro.
ALFABETO_CODIGO = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
TAMANHO_CODIGO_RELAY = 6


class Aparelho:
    """Um aparelho registrado no servidor de encontro."""

    def __init__(self, id_aparelho, chave_publica, uuid_maquina, endereco):
        self.id = id_aparelho
        self.chave_publica = chave_publica
        self.uuid_maquina = uuid_maquina
        self.endereco = endereco  # (ip, porta) observados na conexão
        self.ultimo_visto = time.monotonic()
        # Canal de sinalização vivo (a conexão longa do aparelho).
        # É por ele que chegam avisos de furo e de relay.
        self.escritor = None

    def endereco_publico(self):
        if self.endereco is None:
            return None
        return {"ip": self.endereco[0], "porta": self.endereco[1]}


class CodigoRelay:
    """Um código de pareamento de relay aguardando o segundo lado."""

    def __init__(self, criador_id, sessao, ttl):
        self.criador_id = criador_id
        self.sessao = sessao
        self.expira_em = time.monotonic() + ttl


class ServidorEncontro:
    def __init__(self, ttl_presenca=45.0, ttl_relay=120.0):
        self.ttl_presenca = ttl_presenca
        self.ttl_relay = ttl_relay
        self.aparelhos = {}       # id -> Aparelho
        self.codigos_relay = {}   # codigo -> CodigoRelay

    # ---------- utilidades ----------

    @staticmethod
    async def enviar(escritor, mensagem):
        """Manda uma mensagem JSON por linha. Devolve False se o canal caiu."""
        if escritor is None or escritor.is_closing():
            return False
        try:
            escritor.write((json.dumps(mensagem) + "\n").encode("utf-8"))
            await escritor.drain()
            return True
        except (ConnectionError, asyncio.CancelledError):
            return False

    def _expirado(self, aparelho):
        return (time.monotonic() - aparelho.ultimo_visto) > self.ttl_presenca

    def aparelho_online(self, id_aparelho):
        aparelho = self.aparelhos.get(id_aparelho)
        if aparelho is None or self._expirado(aparelho):
            return None
        return aparelho

    async def varredura(self):
        """Apaga presenças vencidas e códigos de relay vencidos."""
        while True:
            await asyncio.sleep(1.0)
            agora = time.monotonic()
            for id_aparelho in [i for i, a in self.aparelhos.items()
                                if self._expirado(a)]:
                del self.aparelhos[id_aparelho]
            for codigo in [c for c, r in self.codigos_relay.items()
                           if agora > r.expira_em]:
                del self.codigos_relay[codigo]

    # ---------- operações do protocolo ----------

    def registrar(self, id_aparelho, chave_publica, uuid_maquina, endereco,
                  escritor):
        """Registra (ou re-registra) um aparelho.

        Resultados espelham os do fluxo estudado: ok, id_invalido,
        uuid_nao_confere (o ID já é de outra máquina).
        """
        if not (id_aparelho.isdigit() and 4 <= len(id_aparelho) <= 12):
            return {"tipo": "registrado", "resultado": "id_invalido"}
        if not chave_publica or not uuid_maquina:
            return {"tipo": "registrado", "resultado": "dados_faltando"}
        existente = self.aparelhos.get(id_aparelho)
        if existente is not None and not self._expirado(existente):
            if existente.uuid_maquina != uuid_maquina:
                return {"tipo": "registrado", "resultado": "uuid_nao_confere"}
            if existente.chave_publica != chave_publica:
                return {"tipo": "registrado", "resultado": "chave_nao_confere"}
            aparelho = existente
        else:
            aparelho = Aparelho(id_aparelho, chave_publica, uuid_maquina,
                                endereco)
            self.aparelhos[id_aparelho] = aparelho
        aparelho.endereco = endereco
        aparelho.ultimo_visto = time.monotonic()
        aparelho.escritor = escritor
        return {"tipo": "registrado", "resultado": "ok",
                "keep_alive": max(1, int(self.ttl_presenca // 3))}

    def tocar_presenca(self, aparelho):
        aparelho.ultimo_visto = time.monotonic()
        return {"tipo": "presenca_ok",
                "expira_em_segundos": int(self.ttl_presenca)}

    def consultar(self, ids):
        online = {}
        for id_aparelho in ids:
            online[str(id_aparelho)] = \
                self.aparelho_online(str(id_aparelho)) is not None
        return {"tipo": "presenca_resposta", "online": online}

    async def pedir_furo(self, solicitante, mensagem):
        """O controlador pede conexão com um alvo.

        O servidor avisa o alvo pelo canal de sinalização dele, com o
        endereço público do solicitante. A liberação dos dois lados
        acontece no furo_enviado, quando o alvo confirma.
        """
        alvo_id = str(mensagem.get("alvo", ""))
        alvo = self.aparelho_online(alvo_id)
        if alvo is None:
            return {"tipo": "furo_resposta", "resultado": "alvo_offline",
                    "alvo": alvo_id}
        if alvo.escritor is None:
            return {"tipo": "furo_resposta", "resultado": "alvo_sem_canal",
                    "alvo": alvo_id}
        aviso = {
            "tipo": "furo",
            "de": solicitante.id,
            "endereco": solicitante.endereco_publico(),
            "nat": mensagem.get("nat", "desconhecido"),
            "tipo_conexao": mensagem.get("tipo_conexao", "sessao"),
        }
        if not await self.enviar(alvo.escritor, aviso):
            return {"tipo": "furo_resposta", "resultado": "alvo_sem_canal",
                    "alvo": alvo_id}
        return {"tipo": "furo_a_caminho", "alvo": alvo_id}

    async def furo_enviado(self, alvo, mensagem):
        """O alvo confirma que disparou o furo.

        Agora o servidor libera os DOIS lados ao mesmo tempo: o
        controlador recebe endereço e chave pública do alvo, e o alvo
        recebe a confirmação com o endereço do controlador.
        """
        controlador_id = str(mensagem.get("para", ""))
        controlador = self.aparelho_online(controlador_id)
        if controlador is None:
            return {"tipo": "erro", "motivo": "controlador_offline"}
        resposta = {
            "tipo": "furo_resposta",
            "resultado": "ok",
            "alvo": alvo.id,
            "endereco": alvo.endereco_publico(),
            "chave_publica": alvo.chave_publica,
            "nat": mensagem.get("nat", "desconhecido"),
            "agora": time.time(),
        }
        confirmacao = {
            "tipo": "furo_confirmado",
            "para": controlador.id,
            "endereco": controlador.endereco_publico(),
            "agora": resposta["agora"],
        }
        await self.enviar(controlador.escritor, resposta)
        await self.enviar(alvo.escritor, confirmacao)
        return None  # a resposta ao alvo é a própria confirmação acima

    def relay_criar(self, aparelho):
        codigo = "".join(secrets.choice(ALFABETO_CODIGO)
                         for _ in range(TAMANHO_CODIGO_RELAY))
        while codigo in self.codigos_relay:
            codigo = "".join(secrets.choice(ALFABETO_CODIGO)
                             for _ in range(TAMANHO_CODIGO_RELAY))
        sessao = uuid.uuid4().hex
        self.codigos_relay[codigo] = CodigoRelay(aparelho.id, sessao,
                                                 self.ttl_relay)
        return {"tipo": "relay_codigo", "codigo": codigo,
                "sessao": sessao,
                "expira_em_segundos": int(self.ttl_relay)}

    async def relay_entrar(self, aparelho, mensagem):
        """O segundo lado apresenta o código: pareia ou recusa.

        O código é de uso único: pareou, ele deixa de existir.
        """
        codigo = str(mensagem.get("codigo", "")).strip().upper()
        registro = self.codigos_relay.get(codigo)
        if registro is None:
            return {"tipo": "relay_resposta", "resultado": "codigo_invalido"}
        if time.monotonic() > registro.expira_em:
            del self.codigos_relay[codigo]
            return {"tipo": "relay_resposta", "resultado": "codigo_expirado"}
        if registro.criador_id == aparelho.id:
            return {"tipo": "relay_resposta",
                    "resultado": "codigo_do_proprio_aparelho"}
        criador = self.aparelho_online(registro.criador_id)
        if criador is None:
            del self.codigos_relay[codigo]
            return {"tipo": "relay_resposta", "resultado": "par_offline"}
        del self.codigos_relay[codigo]  # uso único: consumiu, acabou
        pareado_criador = {
            "tipo": "relay_pareado",
            "sessao": registro.sessao,
            "par": aparelho.id,
            "chave_publica_par": aparelho.chave_publica,
        }
        pareado_segundo = {
            "tipo": "relay_pareado",
            "sessao": registro.sessao,
            "par": criador.id,
            "chave_publica_par": criador.chave_publica,
        }
        await self.enviar(criador.escritor, pareado_criador)
        return pareado_segundo

    # ---------- atendimento de conexão ----------

    async def atender(self, leitor, escritor):
        endereco = escritor.get_extra_info("peername")
        aparelho = None
        try:
            while True:
                linha = await leitor.readline()
                if not linha:
                    break
                try:
                    mensagem = json.loads(linha.decode("utf-8"))
                except (ValueError, UnicodeDecodeError):
                    await self.enviar(escritor,
                                      {"tipo": "erro",
                                       "motivo": "json_invalido"})
                    continue
                tipo = mensagem.get("tipo")
                if tipo == "registrar":
                    resposta = self.registrar(
                        str(mensagem.get("id", "")),
                        str(mensagem.get("chave_publica", "")),
                        str(mensagem.get("uuid", "")),
                        endereco, escritor)
                    if resposta.get("resultado") == "ok":
                        aparelho = self.aparelhos[str(mensagem.get("id"))]
                    await self.enviar(escritor, resposta)
                    continue
                if aparelho is None:
                    await self.enviar(escritor,
                                      {"tipo": "erro",
                                       "motivo": "nao_registrado"})
                    continue
                # Qualquer mensagem de aparelho registrado renova a presença,
                # igual ao desenho estudado (o canal vivo é o batimento).
                aparelho.ultimo_visto = time.monotonic()
                if tipo == "presenca":
                    await self.enviar(escritor,
                                      self.tocar_presenca(aparelho))
                elif tipo == "consultar":
                    await self.enviar(
                        escritor,
                        self.consultar(mensagem.get("ids", [])))
                elif tipo == "pedir_furo":
                    await self.enviar(escritor,
                                      await self.pedir_furo(aparelho, mensagem))
                elif tipo == "furo_enviado":
                    resposta = await self.furo_enviado(aparelho, mensagem)
                    if resposta is not None:
                        await self.enviar(escritor, resposta)
                elif tipo == "relay_criar":
                    await self.enviar(escritor, self.relay_criar(aparelho))
                elif tipo == "relay_entrar":
                    await self.enviar(escritor,
                                      await self.relay_entrar(aparelho,
                                                              mensagem))
                elif tipo == "sair":
                    break
                else:
                    await self.enviar(escritor,
                                      {"tipo": "erro",
                                       "motivo": "tipo_desconhecido"})
        except (ConnectionError, asyncio.CancelledError):
            pass
        finally:
            # O canal caiu: a presença continua valendo até o prazo vencer
            # (é o prazo que manda), mas o aparelho fica sem canal de avisos.
            if aparelho is not None and aparelho.escritor is escritor:
                aparelho.escritor = None
            try:
                escritor.close()
            except Exception:
                pass


async def main():
    parser = argparse.ArgumentParser(
        description="Servidor de encontro do Virtux Desk (recriação)")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--porta", type=int, default=21116)
    parser.add_argument("--ttl-presenca", type=float, default=45.0,
                        help="segundos sem batimento até a presença expirar")
    parser.add_argument("--ttl-relay", type=float, default=120.0,
                        help="segundos de validade do código de relay")
    args = parser.parse_args()

    servidor = ServidorEncontro(ttl_presenca=args.ttl_presenca,
                                ttl_relay=args.ttl_relay)
    escuta = await asyncio.start_server(servidor.atender, args.host,
                                        args.porta, limit=65536)
    tarefa_varredura = asyncio.create_task(servidor.varredura())
    enderecos = ", ".join(str(s.getsockname()) for s in escuta.sockets)
    print(f"Servidor de encontro ouvindo em {enderecos} "
          f"(presença expira em {args.ttl_presenca}s, "
          f"código de relay vale {args.ttl_relay}s)")
    try:
        await escuta.serve_forever()
    finally:
        tarefa_varredura.cancel()


if __name__ == "__main__":
    asyncio.run(main())
