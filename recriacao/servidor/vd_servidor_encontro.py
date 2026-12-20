#!/usr/bin/env python3
"""Virtux Desk — servidor de encontro (a nossa versão do papel do hbbs).

Código novo da recriação, escrito a partir da
branding/ESPEC-RECRIACAO-02-protocolo.md (atualizada no intensivo):
§2 (portas), §3.2–3.4 (registro de chave, presença leve, NAT),
§4.4 (relay), §5.4 (tabela-contrato das mensagens) e §6.1 (IdPk
assinado pela raiz).

Contrato: o núcleo troca dicts com os nomes de família e campos da
§5.4 — RegisterPk/RegisterPkResponse, RegisterPeer/
RegisterPeerResponse, PunchHoleRequest, PunchHole, PunchHoleSent,
FetchLocalAddr, LocalAddr, RequestRelay, RelayResponse,
PunchHoleResponse, TestNatRequest/TestNatResponse, OnlineRequest/
OnlineResponse, ConfigUpdate. O vocabulário JSON snake antigo
(registrar/pedir_furo/relay_entrar, código de relay de 6 caracteres)
saiu do caminho principal. No fio, quem codifica é
transporte/vd_codificacao (codificar_envelope/decodificar_envelope)
sobre o enquadramento de transporte/vd_enquadramento; a tradução
entre os campos da §5.4 e os campos do esquema do codec vive nas
tabelas de aliases deste módulo, num lugar só.

Regras deste núcleo (a regra ÚNICA: TCP, UDP e teste de NAT são só
voltas em torno daqui):

- RegisterPeer leve (id + serial de configuração) mantém presença
  sem chave; RegisterPk completo passa pelo pipeline de vínculo
  (trava uuid/chave, guid e created_at gerados pelo servidor,
  persistência atômica 0600 via vd_servidor_persistencia).
- Serial de configuração: serial do servidor maior que o do cliente
  empurra ConfigUpdate junto da resposta.
- Freio anti-abuso: RegisterPk por IP por janela e tentativas de
  relay por aparelho por janela têm teto; estourar devolve
  TOO_FREQUENT / recusa, sem derrubar os demais.
- Furo com estado: PunchHoleRequest guarda pendência; PunchHoleSent
  sem pendência é recusado; pendência vencida avisa o solicitante com
  falha em tempo finito. Mesma rede pública -> FetchLocalAddr/
  LocalAddr. NAT simétrico (do alvo, observado) ou pedido disfarçado
  (forçar relay) -> a resposta já é RelayResponse. O NAT devolvido
  é o OBSERVADO pelo servidor (via teste de NAT), nunca o declarado
  pelo aparelho na mensagem.
- RequestRelay (§4.4): valida, avisa o controlado pela sinalização
  dele, registra a sessão no ServidorRele (via LigacaoReleEncontro
  quando ligada) e devolve RelayResponse com o vínculo assinado.
- Troca de chaves da sinalização (§6.3): com `kx_identidade`
  injetada (a raiz), a conexão TCP abre com a oferta assinada e, se
  o cliente responder a troca, tudo nela é secretbox (a cifragem
  mora no EscritorCodecTcp da conexão). Sem identidade, ou cliente
  que não começa pela troca: sinalização em claro (degradação do
  item 6 da §6.3). Quem começa a troca e erra, cai.
- PunchHoleResponse e RelayResponse carregam o IdPk do alvo
  ASSINADO pela raiz (prefixo de 64 bytes + IdPk serializado, §6.1),
  produzido por vd_servidor_assinatura. Nunca a chave crua
  autodeclarada. Sem assinador configurado: falha fechada
  registrada em ultimo_erro_assinatura — o servidor não finge
  assinatura (o vd_servidor_principal sempre injeta a raiz real).

Uso (atalho; o desenho completo é o vd_servidor_principal):
    python3 vd_servidor_encontro.py [--host 0.0.0.0] [--porta 21116]
"""

import argparse
import asyncio
import sys
import time
import uuid as _uuid
from pathlib import Path

_PASTA = Path(__file__).resolve().parent
for _sub in ("fundacao", "transporte"):
    _caminho = str(_PASTA.parent / _sub)
    if _caminho not in sys.path:
        sys.path.insert(0, _caminho)

try:
    from vd_servidor_persistencia import PersistenciaEncontro
except ImportError:
    PersistenciaEncontro = None

try:
    from vd_servidor_assinatura import AssinaturaVinculo
except ImportError:
    AssinaturaVinculo = None

try:
    import vd_codificacao as _codec
except ImportError:
    _codec = None

try:
    import vd_cripto_sinalizacao as _kx
except ImportError:
    _kx = None

try:
    from vd_enquadramento import Decodificador as _DecodificadorQuadros
    from vd_enquadramento import codificar as _enquadrar
except ImportError:  # fundação tem o mesmo formato
    try:
        from vd_enquadramento import LeitorQuadros as _Leitor

        class _DecodificadorQuadros:  # adaptador mínimo
            def __init__(self):
                self._leitor = _Leitor()

            def alimentar(self, dados):
                return self._leitor.receber(dados)

        def _enquadrar(pacote):
            import vd_enquadramento as _f
            return _f.enquadrar(pacote)
    except ImportError:
        _DecodificadorQuadros = None
        _enquadrar = None

# ---------- enums da §5.4 (ordem em que a spec os lista) ----------

RESULTADO_PK = {"OK": 0, "UUID_MISMATCH": 1, "ID_EXISTS": 2,
                "TOO_FREQUENT": 3, "INVALID_ID_FORMAT": 4,
                "NOT_SUPPORT": 5, "SERVER_ERROR": 6, "NOT_DEPLOYED": 7}
NAT = {"UNKNOWN": 0, "ASYMMETRIC": 1, "SYMMETRIC": 2}
NAT_POR_VALOR = {v: k for k, v in NAT.items()}
FALHA_FURO = {"NONE": 0, "ID_NOT_EXIST": 1, "OFFLINE": 2,
              "LICENCE": 3, "ASSINATURA_INDISPONIVEL": 4,
              "SEM_PENDENCIA": 5, "TIMEOUT": 6, "NAO_REGISTRADO": 7}

# ---------- tradução §5.4 <-> esquema do codec ----------

_ENTRADA = {
    "RegisterPk": {"id": "id", "uuid": "uuid", "pk": "pk"},
    "RegisterPeer": {"id": "id", "serial": "serial"},
    "RegisterPeerResponse": {"request_pk": "request_pk",
                             "config": "configure_update",
                             "configure_update": "configure_update"},
    "RegisterPkResponse": {"resultado": "result", "result": "result",
                           "keep_alive": "keep_alive"},
    "TestNatResponse": {"porta": "port", "port": "port",
                        "config": "configure_update",
                        "configure_update": "configure_update"},
    "ConfigUpdate": {"servidores": "rendezvous_servers",
                     "rendezvous_servers": "rendezvous_servers",
                     "serial": "serial"},
    "OnlineRequest": {"ids": "peers", "peers": "peers", "id": "id"},
    "OnlineResponse": {"mapa": "states", "states": "states"},
    "PunchHoleRequest": {"id": "id", "nat": "nat_type",
                         "nat_type": "nat_type",
                         "tipo_conexao": "conn_type",
                         "conn_type": "conn_type", "token": "token",
                         "versao": "version", "version": "version",
                         "porta_udp": "udp_port", "udp_port": "udp_port",
                         "forcar_relay": "forcar_relay",
                         "licence_key": "licence_key"},
    "PunchHole": {"endereco": "socket_addr", "socket_addr": "socket_addr",
                  "nat": "nat_type", "nat_type": "nat_type",
                  "relay": "relay_server", "relay_server": "relay_server",
                  "porta_udp": "udp_port", "udp_port": "udp_port"},
    "PunchHoleSent": {"endereco": "socket_addr",
                      "socket_addr": "socket_addr", "id": "id",
                      "relay": "relay_server",
                      "relay_server": "relay_server",
                      "nat": "nat_type", "nat_type": "nat_type",
                      "versao": "version", "version": "version"},
    "PunchHoleResponse": {"endereco": "socket_addr",
                          "socket_addr": "socket_addr",
                          "id_pk": "pk", "pk": "pk",
                          "nat": "nat_type", "nat_type": "nat_type",
                          "mesma_rede": "mesma_rede",
                          "relay": "relay_server",
                          "relay_server": "relay_server",
                          "falha": "failure", "failure": "failure"},
    "FetchLocalAddr": {"id": "id", "endereco": "socket_addr",
                       "socket_addr": "socket_addr",
                       "relay": "relay_server",
                       "relay_server": "relay_server"},
    "LocalAddr": {"endereco": "socket_addr", "socket_addr": "socket_addr",
                  "id": "id", "local_addr": "local_addr",
                  "relay": "relay_server",
                  "relay_server": "relay_server",
                  "versao": "version", "version": "version"},
    "RequestRelay": {"id": "id", "uuid": "uuid",
                     "endereco": "socket_addr",
                     "socket_addr": "socket_addr",
                     "relay": "relay_server",
                     "relay_server": "relay_server",
                     "secure": "secure",
                     "tipo_conexao": "conn_type",
                     "conn_type": "conn_type",
                     "licence_key": "licence_key"},
    "RelayResponse": {"endereco": "socket_addr",
                      "socket_addr": "socket_addr", "uuid": "uuid",
                      "id": "id", "id_pk": "pk", "pk": "pk",
                      "relay": "relay_server",
                      "relay_server": "relay_server",
                      "recusa": "refuse_reason",
                      "refuse_reason": "refuse_reason",
                      "versao": "version", "version": "version"},
    "HealthCheck": {"token": "token"},
    "IdPk": {"id": "id", "pk": "pk"},
}
_SAIDA = {}
for _msg, _mapa in _ENTRADA.items():
    _inv = {}
    for _codec_nome, _spec_nome in _mapa.items():
        _inv.setdefault(_spec_nome, _codec_nome)
    _SAIDA[_msg] = _inv
# RegisterPkResponse sai com o nome do esquema atual do codec.
_SAIDA["RegisterPkResponse"] = {"result": "resultado",
                                "keep_alive": "keep_alive"}
_SAIDA["TestNatResponse"] = {"port": "porta",
                             "configure_update": "config"}
_SAIDA["RegisterPeerResponse"] = {"request_pk": "request_pk",
                                  "configure_update": "config"}
_SAIDA["ConfigUpdate"] = {"rendezvous_servers": "servidores",
                          "serial": "serial"}
_SAIDA["OnlineRequest"] = {"peers": "ids"}
_SAIDA["OnlineResponse"] = {"states": "mapa"}


def _texto_endereco(endereco):
    if endereco is None:
        return ""
    if isinstance(endereco, (bytes, bytearray)):
        return bytes(endereco).decode("utf-8", "replace")
    if isinstance(endereco, (tuple, list)):
        return "%s:%d" % (endereco[0], int(endereco[1]))
    return str(endereco)


def _tupla_endereco(valor):
    if isinstance(valor, (tuple, list)) and len(valor) == 2:
        return (str(valor[0]), int(valor[1]))
    if isinstance(valor, str) and ":" in valor:
        ip, _, porta = valor.rpartition(":")
        try:
            return (ip, int(porta))
        except ValueError:
            return valor
    return valor


def normalizar_entrada(nome, valores):
    """Codec -> dict da §5.4 (o que o núcleo e os pares trocam)."""
    mapa = _ENTRADA.get(nome, {})
    saida = {}
    for campo, valor in (valores or {}).items():
        spec = mapa.get(campo, campo)
        if spec == "id" and isinstance(valor, int):
            valor = str(valor)
        elif spec == "uuid" and isinstance(valor, (bytes, bytearray)):
            try:
                valor = bytes(valor).decode("utf-8")
            except UnicodeDecodeError:
                valor = bytes(valor).hex()
        elif spec == "socket_addr":
            valor = _tupla_endereco(valor)
        elif spec == "configure_update" and isinstance(valor, dict):
            valor = normalizar_entrada("ConfigUpdate", valor)
        elif spec == "peers" and isinstance(valor, (list, tuple)):
            valor = [str(v) for v in valor]
        saida[spec] = valor
    return saida


def _converter_saida(nome, campo_spec, valor, tipo, sub):
    if campo_spec == "socket_addr":
        if tipo == "texto":
            return _texto_endereco(valor)
        if tipo == "bytes":
            return _texto_endereco(valor).encode("utf-8")
        return valor
    if campo_spec == "local_addr":
        if tipo == "texto":
            return _texto_endereco(valor)
        if tipo == "bytes":
            return _texto_endereco(valor).encode("utf-8")
        return valor
    if tipo in ("uint", "sint"):
        if isinstance(valor, str):
            for tabela in (RESULTADO_PK, NAT, FALHA_FURO):
                if valor in tabela:
                    return tabela[valor]
            return int(valor) if valor.isdigit() else 0
        return int(valor)
    if tipo == "bool":
        return bool(valor)
    if tipo == "texto":
        return "" if valor is None else str(valor)
    if tipo == "bytes":
        if isinstance(valor, (bytes, bytearray)):
            return bytes(valor)
        return ("" if valor is None else str(valor)).encode("utf-8")
    if tipo == "mensagem":
        return preparar_saida(sub, valor) if isinstance(valor, dict) else valor
    if tipo == "lista_uint":
        return [int(v) if str(v).isdigit() else 0 for v in valor]
    if tipo == "lista_texto":
        return [str(v) for v in valor]
    return valor


# Nomes alternativos por campo da §5.4: o esquema do codec está
# sendo alinhado por outra frente; a saída tenta o nome mapeado, o
# nome da §5.4 e estes sinônimos, nesta ordem, e usa o primeiro que
# o esquema vigente tiver.
_ALTERNATIVAS_SAIDA = {
    "result": ["resultado", "result"],
    "port": ["porta", "port"],
    "configure_update": ["config", "configure_update", "config_update"],
    "rendezvous_servers": ["servidores", "rendezvous_servers"],
    "states": ["mapa", "states"],
    "peers": ["ids", "peers"],
    "socket_addr": ["endereco", "socket_addr"],
    "nat_type": ["nat", "nat_type"],
    "relay_server": ["relay", "relay_server"],
    "pk": ["id_pk", "pk"],
    "failure": ["falha", "failure"],
    "refuse_reason": ["recusa", "refuse_reason"],
    "conn_type": ["tipo_conexao", "conn_type"],
    "udp_port": ["porta_udp", "udp_port"],
    "version": ["versao", "version"],
}


def preparar_saida(nome, spec):
    """Dict da §5.4 -> dict nos campos do esquema atual do codec.

    Campo que o esquema não tem é descartado AQUI (o codec recusa
    campo fora do esquema); o dict interno continua com todos os
    campos da §5.4.
    """
    if _codec is None:
        return dict(spec or {})
    esquema = _codec.ESQUEMAS.get(nome)
    if esquema is None:
        return dict(spec or {})
    por_nome = {c[0]: c for c in esquema.values()}
    mapa = _SAIDA.get(nome, {})
    saida = {}
    for campo_spec, valor in (spec or {}).items():
        if valor is None:
            continue
        candidatos = [mapa.get(campo_spec, campo_spec), campo_spec]
        candidatos += _ALTERNATIVAS_SAIDA.get(campo_spec, [])
        codec_nome, achado = None, None
        for candidato in candidatos:
            if candidato in por_nome:
                codec_nome, achado = candidato, por_nome[candidato]
                break
        if achado is None:
            continue
        _, tipo, sub = achado
        saida[codec_nome] = _converter_saida(nome, campo_spec, valor,
                                             tipo, sub)
    return saida


def codificar_mensagem_envelope(nome, spec):
    if _codec is None:
        raise RuntimeError("vd_codificacao indisponivel")
    return _codec.codificar_envelope(nome, preparar_saida(nome, spec))


def decodificar_mensagem_envelope(dados):
    if _codec is None:
        raise RuntimeError("vd_codificacao indisponivel")
    nome, valores = _codec.decodificar_envelope(dados)
    return nome, normalizar_entrada(nome, valores)


def _serializar_idpk(id_aparelho, pk_bytes):
    """Serializa o IdPk (só id + pk) pelo esquema do codec."""
    if _codec is not None and "IdPk" in _codec.ESQUEMAS:
        return _codec.codificar("IdPk", preparar_saida(
            "IdPk", {"id": id_aparelho, "pk": pk_bytes}))
    # Queda mínima, mesmo formato tag/comprimento/valor do codec:
    # campo 1 varint (id), campo 2 delimitado (pk).
    def varint(v):
        out = bytearray()
        while True:
            parte = v & 0x7F
            v >>= 7
            if v:
                out.append(parte | 0x80)
            else:
                out.append(parte)
                return bytes(out)
    bruto = varint((1 << 3) | 0) + varint(int(id_aparelho))
    bruto += varint((2 << 3) | 2) + varint(len(pk_bytes)) + pk_bytes
    return bruto


def _pk_bytes_de(texto):
    if texto is None:
        return None
    if isinstance(texto, (bytes, bytearray)):
        return bytes(texto)
    texto = str(texto)
    if len(texto) >= 32 and len(texto) % 2 == 0:
        try:
            return bytes.fromhex(texto)
        except ValueError:
            pass
    return texto.encode("utf-8")


def _pk_texto_de(pk):
    if pk is None:
        return ""
    if isinstance(pk, (bytes, bytearray)):
        return bytes(pk).hex()
    return str(pk)


# ---------- escritores (canal de sinalização de um aparelho) ----------

class EscritorCodecTcp:
    """Escritor TCP: envelope do codec + enquadramento, com trava.

    Com o fluxo da §6.3 instalado (definir_fluxo), o envelope sai
    lacrado em secretbox: quem empurra mensagem pra um aparelho pela
    sinalização dele (furo, relay, ConfigUpdate) passa pelo mesmo
    escritor, então a cifragem mora aqui, num lugar só.
    """

    def __init__(self, escritor):
        self._escritor = escritor
        self._trava = asyncio.Lock()
        self.fechado = False
        self._fluxo = None

    def definir_fluxo(self, fluxo):
        self._fluxo = fluxo

    def is_closing(self):
        return self.fechado or self._escritor.is_closing()

    async def enviar(self, nome, spec):
        if self.is_closing():
            return False
        try:
            pacote = codificar_mensagem_envelope(nome, spec)
            if self._fluxo is not None:
                pacote = self._fluxo.lacrar(pacote)
            dados = _enquadrar(pacote)
            async with self._trava:
                self._escritor.write(dados)
                await self._escritor.drain()
            return True
        except (ConnectionError, asyncio.CancelledError, RuntimeError,
                ValueError):
            self.fechado = True
            return False

    def fechar(self):
        self.fechado = True
        try:
            self._escritor.close()
        except Exception:
            pass


# ---------- núcleo ----------

class Aparelho:
    """Um aparelho conhecido do servidor de encontro."""

    def __init__(self, id_aparelho, chave_publica="", uuid_maquina="",
                 endereco=None):
        self.id = str(id_aparelho)
        self.chave_publica = chave_publica or ""
        self.uuid_maquina = uuid_maquina or ""
        self.endereco = endereco
        self.ultimo_visto = time.monotonic()
        self.escritor = None
        self.guid = ""
        self.created_at = 0.0
        self.serial = 0
        self.nat_observado = NAT["UNKNOWN"]
        self.presenca_leve = False

    def endereco_publico(self):
        if self.endereco is None:
            return None
        return {"ip": self.endereco[0], "porta": self.endereco[1]}

    @property
    def pk_bytes(self):
        return _pk_bytes_de(self.chave_publica) if self.chave_publica \
            else None


class ServidorEncontro:
    def __init__(self, ttl_presenca=45.0, ttl_relay=120.0,
                 persistencia=None, caminho_persistencia=None,
                 intervalo_salvar=5.0, assinatura=None, assinar=None,
                 verificar=None, ttl_pendencia_furo=10.0,
                 serial_config=0, servidores_rendezvous=None,
                 relay_server="", limite_pk_ip=5, janela_pk=60.0,
                 limite_relay_aparelho=10, janela_relay=60.0,
                 timeout_silencio=None, rele=None, ligacao_rele=None,
                 kx_identidade=None, kx_versao=1):
        self.ttl_presenca = float(ttl_presenca)
        self.ttl_relay = float(ttl_relay)
        self.ttl_pendencia_furo = float(ttl_pendencia_furo)
        self.aparelhos = {}
        self.pendencias = {}   # (solicitante, alvo) -> dict
        self.serial_config = int(serial_config)
        self.servidores_rendezvous = list(servidores_rendezvous or [])
        self.relay_server = relay_server or ""
        self.limite_pk_ip = int(limite_pk_ip)
        self.janela_pk = float(janela_pk)
        self.limite_relay_aparelho = int(limite_relay_aparelho)
        self.janela_relay = float(janela_relay)
        self._tentativas_pk = {}     # ip -> [monotonic]
        self._tentativas_relay = {}  # id -> [monotonic]
        self._nat_por_ip = {}        # ip -> NAT observado
        self._nat_destinos = {}      # ip -> {porta_destino: porta_origem}
        self.recusas_sem_pendencia = 0
        keep_alive = max(1, int(self.ttl_presenca // 3))
        self.keep_alive = keep_alive
        self.timeout_silencio = float(timeout_silencio) \
            if timeout_silencio else max(2.0, 1.5 * keep_alive)
        self.rele = rele
        self.ligacao_rele = ligacao_rele
        # Troca de chaves da sinalização (§6.3): com kx_identidade
        # (objeto com assinar(), a raiz do servidor), cada conexão TCP
        # abre com a oferta assinada; sem ela, sinalização em claro.
        self.kx_identidade = kx_identidade
        self.kx_versao = int(kx_versao)
        if persistencia is None and caminho_persistencia is not None \
                and PersistenciaEncontro is not None:
            persistencia = PersistenciaEncontro(
                caminho_persistencia, ttl_presenca=ttl_presenca)
        self.persistencia = persistencia
        self.intervalo_salvar = float(intervalo_salvar)
        self.vinculos = {}
        self._detalhe_vinculos = {}
        self._persistencia_suja = False
        self._ultimo_salvamento = 0.0
        self.avisos_persistencia = []
        self.ultimo_erro_persistencia = None
        if assinatura is None and assinar is not None \
                and AssinaturaVinculo is not None:
            assinatura = AssinaturaVinculo(assinar=assinar,
                                           verificar=verificar)
        self.assinatura = assinatura
        self.ultimo_erro_assinatura = None
        if self.assinatura is None:
            self.ultimo_erro_assinatura = "assinador_nao_configurado"
        if self.persistencia is not None:
            self.carregar_persistencia()

    def definir_rele(self, ligacao_rele=None, rele=None):
        if ligacao_rele is not None:
            self.ligacao_rele = ligacao_rele
        if rele is not None:
            self.rele = rele

    # ---------- assinatura do vínculo (§6.1) ----------

    def blob_idpk(self, aparelho):
        """assinatura(64) || IdPk do aparelho, ou None (falha fechada)."""
        if self.assinatura is None or \
                not hasattr(self.assinatura, "emitir_blob_idpk"):
            self.ultimo_erro_assinatura = "assinador_nao_configurado"
            return None
        pk = aparelho.pk_bytes
        if not pk:
            self.ultimo_erro_assinatura = "aparelho_sem_chave"
            return None
        try:
            blob = self.assinatura.emitir_blob_idpk(
                _serializar_idpk(aparelho.id, pk))
        except Exception as exc:
            self.ultimo_erro_assinatura = str(exc)
            return None
        if not isinstance(blob, (bytes, bytearray)) or len(blob) <= 64:
            self.ultimo_erro_assinatura = "blob_idpk_invalido"
            return None
        self.ultimo_erro_assinatura = None
        return bytes(blob)

    # ---------- persistência dos vínculos ----------

    def carregar_persistencia(self):
        if self.persistencia is None:
            return 0, []
        registros, avisos = self.persistencia.carregar()
        self.avisos_persistencia = list(avisos)
        agora_wall = time.time()
        agora_mono = time.monotonic()
        for reg in registros:
            rid = str(reg["id"])
            self.vinculos[rid] = {"uuid": reg["uuid"],
                                  "chave_publica": reg["chave_publica"]}
            self._detalhe_vinculos[rid] = dict(reg)
            endereco = reg.get("endereco")
            end_tupla = (endereco["ip"], endereco["porta"]) \
                if endereco else None
            aparelho = Aparelho(rid, reg["chave_publica"], reg["uuid"],
                                end_tupla)
            aparelho.guid = str(reg.get("guid") or "")
            aparelho.created_at = float(reg.get("created_at")
                                         or reg.get("visto_em")
                                         or agora_wall)
            aparelho.ultimo_visto = agora_mono - max(
                0.0, agora_wall - float(reg.get("visto_em", agora_wall)))
            self.aparelhos[rid] = aparelho
        return len(registros), avisos

    def _registro_persistivel(self, aparelho):
        decorrido = time.monotonic() - aparelho.ultimo_visto
        return {
            "id": aparelho.id,
            "chave_publica": aparelho.chave_publica,
            "uuid": aparelho.uuid_maquina,
            "guid": aparelho.guid,
            "created_at": aparelho.created_at or time.time(),
            "endereco": aparelho.endereco,
            "visto_em": time.time() - max(0.0, decorrido),
        }

    def salvar_persistencia(self):
        if self.persistencia is None:
            return 0
        registros = {rid: dict(reg)
                     for rid, reg in self._detalhe_vinculos.items()}
        for aparelho in self.aparelhos.values():
            if not aparelho.uuid_maquina or not aparelho.chave_publica:
                continue  # presença leve não vira vínculo
            reg = self._registro_persistivel(aparelho)
            registros[aparelho.id] = reg
            self._detalhe_vinculos[aparelho.id] = dict(reg)
            self.vinculos[aparelho.id] = {
                "uuid": aparelho.uuid_maquina,
                "chave_publica": aparelho.chave_publica}
        try:
            total = self.persistencia.salvar(list(registros.values()))
        except Exception as exc:
            self.ultimo_erro_persistencia = str(exc)
            self._persistencia_suja = True
            return 0
        self.ultimo_erro_persistencia = None
        self._persistencia_suja = False
        self._ultimo_salvamento = time.monotonic()
        return total

    def _salvar_se_sujo(self):
        if not self._persistencia_suja or self.persistencia is None:
            return
        if time.monotonic() - self._ultimo_salvamento \
                < self.intervalo_salvar:
            return
        self.salvar_persistencia()

    # ---------- utilidades ----------

    def _expirado(self, aparelho):
        return (time.monotonic() - aparelho.ultimo_visto) \
            > self.ttl_presenca

    def aparelho_online(self, id_aparelho):
        aparelho = self.aparelhos.get(str(id_aparelho))
        if aparelho is None or self._expirado(aparelho):
            return None
        return aparelho

    async def _enviar(self, aparelho, nome, spec):
        if aparelho is None or aparelho.escritor is None:
            return False
        enviar = getattr(aparelho.escritor, "enviar", None)
        if enviar is None:
            return False
        try:
            return bool(await enviar(nome, spec))
        except Exception:
            return False

    def _config_update_para(self, serial_cliente):
        try:
            serial_cliente = int(serial_cliente or 0)
        except (TypeError, ValueError):
            serial_cliente = 0
        if self.serial_config > serial_cliente:
            return {"serial": self.serial_config,
                    "rendezvous_servers": list(self.servidores_rendezvous)}
        return None

    def _freio(self, balde, chave, limite, janela):
        agora = time.monotonic()
        lista = [t for t in balde.get(chave, []) if agora - t < janela]
        lista.append(agora)
        balde[chave] = lista
        return len(lista) > limite

    # ---------- NAT observado (§3.4) ----------

    def registrar_test_nat(self, endereco, porta_destino):
        """Observa o mapeamento desta conexão e classifica o NAT do IP.

        Mesmo IP visto com a MESMA porta de origem falando com dois
        destinos do servidor -> cone (assimétrico). Porta de origem
        diferente por destino -> simétrico. É observação do servidor,
        não declaração do aparelho.
        """
        if endereco is None:
            return self._nat_por_ip.get(None, NAT["UNKNOWN"])
        ip, porta_origem = endereco[0], int(endereco[1])
        destinos = self._nat_destinos.setdefault(ip, {})
        destinos[int(porta_destino)] = porta_origem
        if len(destinos) >= 2:
            portas = set(destinos.values())
            nat = NAT["ASYMMETRIC"] if len(portas) == 1 \
                else NAT["SYMMETRIC"]
            self._nat_por_ip[ip] = nat
            for aparelho in self.aparelhos.values():
                if aparelho.endereco and aparelho.endereco[0] == ip:
                    aparelho.nat_observado = nat
            return nat
        return self._nat_por_ip.get(ip, NAT["UNKNOWN"])

    # ---------- registro: presença leve e chave (§3.2/§3.3) ----------

    def registrar_presenca(self, id_aparelho, serial, endereco, escritor):
        """RegisterPeer: presença leve, sem chave nem uuid."""
        id_aparelho = str(id_aparelho or "")
        resposta = {"request_pk": True}
        if not (id_aparelho.isdigit() and 4 <= len(id_aparelho) <= 12):
            return resposta, None
        aparelho = self.aparelhos.get(id_aparelho)
        if aparelho is None or self._expirado(aparelho):
            aparelho = Aparelho(id_aparelho, endereco=endereco)
            aparelho.presenca_leve = True
            self.aparelhos[id_aparelho] = aparelho
        aparelho.endereco = endereco
        aparelho.ultimo_visto = time.monotonic()
        # Presença UDP não rouba o canal de sinalização TCP de quem já
        # tem um: ela só vira o canal de quem ainda não tem nenhum.
        if escritor is not None and aparelho.escritor is None:
            aparelho.escritor = escritor
        try:
            aparelho.serial = int(serial or 0)
        except (TypeError, ValueError):
            aparelho.serial = 0
        if endereco is not None:
            aparelho.nat_observado = self._nat_por_ip.get(
                endereco[0], aparelho.nat_observado)
        resposta["request_pk"] = not bool(aparelho.chave_publica)
        config = self._config_update_para(aparelho.serial)
        if config is not None:
            resposta["configure_update"] = config
        return resposta, aparelho

    def registrar(self, id_aparelho, pk, uuid_maquina, endereco, escritor,
                  ip_origem=None):
        """RegisterPk completo: pipeline do vínculo ID/uuid/chave."""
        id_aparelho = str(id_aparelho or "")
        uuid_maquina = str(uuid_maquina or "")
        chave_texto = _pk_texto_de(pk)
        base = {"result": "SERVER_ERROR", "keep_alive": self.keep_alive}
        ip = ip_origem or (endereco[0] if endereco else "?")
        if self._freio(self._tentativas_pk, ip, self.limite_pk_ip,
                       self.janela_pk):
            return dict(base, result="TOO_FREQUENT"), None
        if not (id_aparelho.isdigit() and 4 <= len(id_aparelho) <= 12):
            return dict(base, result="INVALID_ID_FORMAT"), None
        if not chave_texto or not uuid_maquina:
            return dict(base, result="NOT_SUPPORT"), None
        existente = self.aparelhos.get(id_aparelho)
        vivo = existente is not None and not self._expirado(existente) \
            and existente.uuid_maquina
        vinculo = None if vivo else self.vinculos.get(id_aparelho)
        dono_uuid = existente.uuid_maquina if vivo else \
            (vinculo or {}).get("uuid")
        dono_chave = existente.chave_publica if vivo else \
            (vinculo or {}).get("chave_publica")
        if dono_uuid is not None and dono_uuid != uuid_maquina:
            return dict(base, result="UUID_MISMATCH"), None
        if dono_chave and dono_chave != chave_texto:
            return dict(base, result="ID_EXISTS"), None
        if vivo:
            aparelho = existente
        else:
            aparelho = Aparelho(id_aparelho, chave_texto, uuid_maquina,
                                endereco)
            if existente is not None:  # presença leve ou vencida
                aparelho.guid = existente.guid
                aparelho.created_at = existente.created_at
            self.aparelhos[id_aparelho] = aparelho
        aparelho.chave_publica = chave_texto
        aparelho.uuid_maquina = uuid_maquina
        aparelho.presenca_leve = False
        if not aparelho.guid:
            aparelho.guid = _uuid.uuid4().hex
        if not aparelho.created_at:
            aparelho.created_at = time.time()
        aparelho.endereco = endereco
        aparelho.ultimo_visto = time.monotonic()
        if escritor is not None:
            aparelho.escritor = escritor
        if endereco is not None:
            aparelho.nat_observado = self._nat_por_ip.get(
                endereco[0], aparelho.nat_observado)
        self.vinculos[id_aparelho] = {"uuid": uuid_maquina,
                                      "chave_publica": chave_texto}
        self._detalhe_vinculos[id_aparelho] = \
            self._registro_persistivel(aparelho)
        self._persistencia_suja = True
        self.salvar_persistencia()
        return dict(base, result="OK",
                    guid=aparelho.guid,
                    created_at=aparelho.created_at), aparelho

    def tocar_presenca(self, aparelho):
        aparelho.ultimo_visto = time.monotonic()
        return {"request_pk": not bool(aparelho.chave_publica)}

    def consultar(self, ids):
        estados = bytearray()
        online = {}
        bits = 0
        for i, id_aparelho in enumerate(ids or []):
            ok = self.aparelho_online(str(id_aparelho)) is not None
            online[str(id_aparelho)] = ok
            if ok:
                bits |= (1 << (i % 8))
            if i % 8 == 7 or i == len(ids) - 1:
                estados.append(bits)
                bits = 0
        return {"states": bytes(estados), "online": online}

    # ---------- furo com estado (§4.1–4.3) ----------

    async def pedir_furo(self, solicitante, mensagem):
        alvo_id = str(mensagem.get("id", ""))
        alvo = self.aparelho_online(alvo_id)
        if alvo is None:
            return ("PunchHoleResponse",
                    {"failure": "OFFLINE", "nat_type": NAT["UNKNOWN"],
                     "relay_server": self.relay_server})
        if alvo.escritor is None:
            return ("PunchHoleResponse",
                    {"failure": "OFFLINE", "nat_type": NAT["UNKNOWN"],
                     "relay_server": self.relay_server})
        nat_pedido = mensagem.get("nat_type", NAT["UNKNOWN"])
        try:
            nat_pedido = int(nat_pedido or 0)
        except (TypeError, ValueError):
            nat_pedido = NAT["UNKNOWN"]
        # Forçar relay = disfarce de simétrico (§4.4) ou NAT simétrico
        # OBSERVADO do alvo: a resposta já empurra o relay.
        if nat_pedido == NAT["SYMMETRIC"] \
                or alvo.nat_observado == NAT["SYMMETRIC"]:
            blob = self.blob_idpk(alvo)
            if blob is None:
                return ("RelayResponse",
                        {"id": alvo_id, "relay_server": self.relay_server,
                         "refuse_reason": "assinatura_indisponivel"})
            return ("RelayResponse",
                    {"id": alvo_id, "pk": blob, "uuid": "",
                     "relay_server": self.relay_server,
                     "socket_addr": alvo.endereco,
                     "relay_sugerido": True})
        mesma_rede = solicitante.endereco is not None \
            and alvo.endereco is not None \
            and solicitante.endereco[0] == alvo.endereco[0]
        chave = (solicitante.id, alvo_id)
        self.pendencias[chave] = {
            "solicitante": solicitante.id, "alvo": alvo_id,
            "tipo": "local" if mesma_rede else "furo",
            "expira": time.monotonic() + self.ttl_pendencia_furo,
            "escritor": solicitante.escritor,
        }
        if mesma_rede:
            await self._enviar(alvo, "FetchLocalAddr",
                               {"id": alvo_id,
                                "socket_addr": solicitante.endereco,
                                "relay_server": self.relay_server})
        else:
            await self._enviar(alvo, "PunchHole",
                               {"socket_addr": solicitante.endereco,
                                "nat_type": nat_pedido,
                                "relay_server": self.relay_server,
                                "udp_port": mensagem.get("udp_port", 0)})
        return None  # a resposta vem no PunchHoleSent/LocalAddr

    def _pendencia_de(self, alvo_id, tipo):
        for chave, pend in list(self.pendencias.items()):
            if pend["alvo"] == str(alvo_id) and pend["tipo"] == tipo:
                return chave, pend
        return None, None

    async def furo_enviado(self, alvo, mensagem):
        chave, pend = self._pendencia_de(alvo.id, "furo")
        if pend is None:
            self.recusas_sem_pendencia += 1
            return ("PunchHoleResponse",
                    {"failure": "SEM_PENDENCIA",
                     "nat_type": alvo.nat_observado,
                     "relay_server": self.relay_server})
        del self.pendencias[chave]
        controlador = self.aparelho_online(pend["solicitante"])
        if controlador is None:
            return ("PunchHoleResponse", {"failure": "OFFLINE"})
        blob = self.blob_idpk(alvo)
        if blob is None:
            await self._enviar(controlador, "PunchHoleResponse",
                               {"failure": "ASSINATURA_INDISPONIVEL",
                                "relay_server": self.relay_server})
            return None
        # NAT da resposta: o OBSERVADO do alvo, nunca o declarado
        # nesta mensagem (mensagem["nat_type"] é ignorado de propósito).
        await self._enviar(controlador, "PunchHoleResponse",
                           {"socket_addr": alvo.endereco, "pk": blob,
                            "nat_type": alvo.nat_observado,
                            "mesma_rede": False,
                            "relay_server": self.relay_server})
        return None

    async def addr_local(self, alvo, mensagem):
        chave, pend = self._pendencia_de(alvo.id, "local")
        if pend is None:
            self.recusas_sem_pendencia += 1
            return None  # LocalAddr não solicitado: descarta, contado
        del self.pendencias[chave]
        controlador = self.aparelho_online(pend["solicitante"])
        if controlador is None:
            return None
        await self._enviar(controlador, "LocalAddr",
                           {"id": alvo.id,
                            "socket_addr": alvo.endereco,
                            "local_addr": mensagem.get("local_addr"),
                            "relay_server": self.relay_server,
                            "version": mensagem.get("version", "")})
        return None

    # ---------- relay (§4.4) ----------

    async def pedir_relay(self, solicitante, mensagem):
        alvo_id = str(mensagem.get("id", ""))
        sessao_uuid = str(mensagem.get("uuid", "") or "")
        if self._freio(self._tentativas_relay, solicitante.id,
                       self.limite_relay_aparelho, self.janela_relay):
            return ("RelayResponse",
                    {"id": alvo_id, "uuid": sessao_uuid,
                     "refuse_reason": "too_frequent"})
        alvo = self.aparelho_online(alvo_id)
        if alvo is None or alvo.escritor is None:
            return ("RelayResponse",
                    {"id": alvo_id, "uuid": sessao_uuid,
                     "refuse_reason": "alvo_offline"})
        if not sessao_uuid:
            return ("RelayResponse",
                    {"id": alvo_id, "refuse_reason": "uuid_faltando"})
        blob = self.blob_idpk(alvo)
        if blob is None:
            return ("RelayResponse",
                    {"id": alvo_id, "uuid": sessao_uuid,
                     "refuse_reason": "assinatura_indisponivel"})
        # Registra a sessão no relé de verdade antes de confirmar.
        try:
            if self.ligacao_rele is not None:
                self.ligacao_rele.registrar_direto(
                    sessao_uuid, solicitante.id, alvo_id)
            elif self.rele is not None:
                self.rele.registrar_sessao(sessao_uuid, solicitante.id,
                                           alvo_id)
        except Exception as exc:
            motivo = getattr(exc, "motivo", None) or str(exc)
            return ("RelayResponse",
                    {"id": alvo_id, "uuid": sessao_uuid,
                     "refuse_reason": "rele_indisponivel:%s" % motivo})
        aviso = dict(mensagem)
        aviso["socket_addr"] = solicitante.endereco
        await self._enviar(alvo, "RequestRelay", aviso)
        return ("RelayResponse",
                {"socket_addr": alvo.endereco, "uuid": sessao_uuid,
                 "id": alvo_id, "pk": blob,
                 "relay_server": mensagem.get("relay_server")
                 or self.relay_server,
                 "version": ""})

    # ---------- despacho único (TCP, UDP e NAT chamam aqui) ----------

    async def tratar(self, nome, mensagem, endereco, escritor,
                     aparelho=None, porta_destino=21116):
        """Despacha uma mensagem da §5.4. Devolve (resposta, aparelho).

        resposta é (nome, dict) a enviar a quem chamou, ou None quando
        a resposta vai (ou já foi) a outro aparelho pela sinalização.
        """
        if nome == "RegisterPk":
            resposta, novo = self.registrar(
                mensagem.get("id"), mensagem.get("pk"),
                mensagem.get("uuid"), endereco, escritor,
                ip_origem=endereco[0] if endereco else None)
            return ("RegisterPkResponse", resposta), novo or aparelho
        if nome == "RegisterPeer":
            resposta, novo = self.registrar_presenca(
                mensagem.get("id"), mensagem.get("serial", 0),
                endereco, escritor)
            return ("RegisterPeerResponse", resposta), novo or aparelho
        if nome == "TestNatRequest":
            porta = endereco[1] if endereco else 0
            self.registrar_test_nat(endereco, porta_destino)
            resposta = {"port": porta}
            config = self._config_update_para(0) \
                if self.servidores_rendezvous else None
            if config is not None:
                resposta["configure_update"] = config
            return ("TestNatResponse", resposta), aparelho
        if nome == "OnlineRequest":
            return ("OnlineResponse",
                    self.consultar(mensagem.get("peers", []))), aparelho
        if nome == "HealthCheck":
            return None, aparelho
        if aparelho is None:
            if nome in ("PunchHoleRequest", "RequestRelay"):
                return (("PunchHoleResponse" if nome == "PunchHoleRequest"
                         else "RelayResponse"),
                        {"failure": "NAO_REGISTRADO",
                         "refuse_reason": "nao_registrado"}), None
            return None, None
        aparelho.ultimo_visto = time.monotonic()
        if endereco is not None:
            aparelho.endereco = endereco
        if nome == "PunchHoleRequest":
            return await self.pedir_furo(aparelho, mensagem), aparelho
        if nome == "PunchHoleSent":
            return await self.furo_enviado(aparelho, mensagem), aparelho
        if nome == "LocalAddr":
            return await self.addr_local(aparelho, mensagem), aparelho
        if nome == "RequestRelay":
            return await self.pedir_relay(aparelho, mensagem), aparelho
        return None, aparelho

    # ---------- varredura ----------

    async def _falhar_pendencia(self, pend, motivo):
        alvo = self.aparelhos.get(pend["solicitante"])
        escritor = pend.get("escritor") or \
            (alvo.escritor if alvo else None)
        if escritor is None:
            return
        falso = Aparelho(pend["solicitante"])
        falso.escritor = escritor
        await self._enviar(falso, "PunchHoleResponse",
                           {"failure": motivo,
                            "relay_server": self.relay_server})

    async def varredura(self):
        """Expira presenças, pendências de furo e salva vínculos."""
        while True:
            await asyncio.sleep(0.5)
            agora = time.monotonic()
            expirados = [i for i, a in self.aparelhos.items()
                         if self._expirado(a)]
            for id_aparelho in expirados:
                del self.aparelhos[id_aparelho]
            for chave, pend in list(self.pendencias.items()):
                vencida = agora > pend["expira"]
                sem_lado = pend["solicitante"] in expirados \
                    or pend["alvo"] in expirados
                if vencida or sem_lado:
                    del self.pendencias[chave]
                    await self._falhar_pendencia(
                        pend, "TIMEOUT" if vencida else "OFFLINE")
            self._salvar_se_sujo()

    # ---------- atendimento TCP ----------

    async def atender(self, leitor, escritor_stream):
        endereco = escritor_stream.get_extra_info("peername")
        escritor = EscritorCodecTcp(escritor_stream)
        if _DecodificadorQuadros is None:
            escritor.fechar()
            return
        decodificador = _DecodificadorQuadros()
        aparelho = None
        # §6.3: com a raiz injetada, a conexão abre com a oferta
        # assinada (KeyExchange com o blob KxParams). Quem não começa
        # pela troca segue em claro (degradação do item 6); quem
        # começa e erra, cai (falha fechada).
        kx_estado = None
        kx_fluxo = None
        if self.kx_identidade is not None and _kx is not None:
            try:
                kx_estado, oferta = _kx.gerar_oferta(
                    self.kx_identidade, self.kx_versao)
                await escritor.enviar(
                    "KeyExchange", {"keys": oferta["keys"],
                                    "version": oferta["version"]})
            except Exception:
                kx_estado = None
        primeiro_pacote = True
        try:
            while True:
                try:
                    pedaco = await asyncio.wait_for(
                        leitor.read(65536),
                        timeout=self.timeout_silencio)
                except asyncio.TimeoutError:
                    break  # silêncio além de 1,5x o keep_alive: encerra
                if not pedaco:
                    break
                # Presença fantasma: conexão de aparelho cuja presença
                # expirou não é atendida pra sempre.
                if aparelho is not None and \
                        self.aparelhos.get(aparelho.id) is not aparelho:
                    break
                if aparelho is not None and self._expirado(aparelho):
                    break
                try:
                    pacotes = decodificador.alimentar(pedaco)
                except Exception:
                    break
                for pacote in pacotes:
                    if kx_fluxo is not None:
                        try:
                            pacote = kx_fluxo.abrir(pacote)
                        except Exception:
                            return
                        if pacote is None:
                            continue  # quadro <= 1 byte: §6.3 item 4
                    try:
                        nome, valores = decodificar_mensagem_envelope(
                            pacote)
                    except Exception:
                        return
                    if nome == "KeyExchange":
                        # A troca só conclui como PRIMEIRO pacote;
                        # KeyExchange intercalado depois disso é
                        # consumido e ignorado (§6.3 item 5), nunca
                        # chega ao núcleo.
                        if primeiro_pacote and kx_estado is not None:
                            try:
                                kx_fluxo = _kx.concluir_oferta(
                                    kx_estado, {"tipo": nome, **valores})
                            except Exception:
                                return
                            kx_estado = None
                            escritor.definir_fluxo(kx_fluxo)
                        primeiro_pacote = False
                        continue
                    primeiro_pacote = False
                    resposta, aparelho = await self.tratar(
                        nome, valores, endereco, escritor,
                        aparelho=aparelho, porta_destino=21116)
                    if resposta is not None:
                        await escritor.enviar(resposta[0], resposta[1])
        except (ConnectionError, asyncio.CancelledError):
            pass
        finally:
            if kx_fluxo is not None:
                kx_fluxo.encerrar()
            if aparelho is not None and aparelho.escritor is escritor:
                aparelho.escritor = None
            escritor.fechar()


async def main():
    parser = argparse.ArgumentParser(
        description="Servidor de encontro do Virtux Desk (atalho: só "
                    "o TCP do encontro; o desenho completo sobe pelo "
                    "vd_servidor_principal)")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--porta", type=int, default=21116)
    parser.add_argument("--ttl-presenca", type=float, default=45.0)
    parser.add_argument("--persistencia", default=None)
    args = parser.parse_args()
    servidor = ServidorEncontro(
        ttl_presenca=args.ttl_presenca,
        caminho_persistencia=args.persistencia)
    escuta = await asyncio.start_server(servidor.atender, args.host,
                                        args.porta, limit=65536)
    tarefa = asyncio.create_task(servidor.varredura())
    print(f"Servidor de encontro (TCP) ouvindo em {args.host}:{args.porta}")
    try:
        await escuta.serve_forever()
    finally:
        tarefa.cancel()
        servidor.salvar_persistencia()


if __name__ == "__main__":
    asyncio.run(main())
