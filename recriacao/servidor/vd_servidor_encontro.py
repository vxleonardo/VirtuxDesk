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
- verificação de saúde da conexão de sinalização (ESPEC-02 §3.5):
  {"tipo": "verificacao_saude", "token": ...} recebe `saude_resposta`
  com o mesmo token, vale antes e depois do registro e NÃO renova
  presença — a regra mora em vd_servidor_saude.VerificacaoSaudeEncontro;
  sem o módulo vizinho, responde saude_indisponivel;
- consulta de presença de uma lista de IDs;
- proxy HTTP pela sinalização (ESPEC-02 §5.1): o aparelho registrado
  pede com {"tipo": "proxy_http", "pedido": ..., "metodo": ...,
  "caminho": ...} e recebe `proxy_http_resposta` — a validação e a
  execução moram em vd_encontro_proxy_http.ProxyHttpEncontro, com o
  executor HTTP injetável (parâmetro executor_http= ou
  definir_executor_http()); sem o módulo vizinho ou sem executor,
  responde proxy_indisponivel/executor_indisponivel, nunca um
  resultado fingido, e cabeçalho de segredo recusa antes de executar;
- coordenação de furo de NAT: avisa o aparelho chamado, recebe a
  confirmação dele e libera os dois lados ao mesmo tempo, cada um com o
  endereço público do outro;
- pareamento de relay: código curto de uso único, com prazo, que junta
  os dois lados de uma sessão quando a conexão direta não fecha;
- distribuição das provas do relé pela sinalização (ESPEC-02 §4.4):
  com um distribuidor injetado (parâmetro distribuidor_rele= ou
  definir_distribuidor_rele(); a montagem usa
  vd_servidor_rele_sinalizacao.ligar), o relay_entrar registra o
  pareamento pela guarda do relé ANTES de avisar qualquer lado e
  cada relay_pareado leva só a prova daquele lado no campo
  prova_rele — é com ela que o aparelho se apresenta às voltas
  guardadas do relé. Falha do registro: nenhum pareado sai, os dois
  lados recebem relay_resposta com rele_prova_indisponivel. Sem
  distribuidor, o pareamento é o de antes, sem prova;
- trava do relé nomeado (ESPEC-02 §4.4): quando o pedido de relay
  nomeia um servidor de relay (campo "rele" no relay_criar), o
  mediador só aceita se ele mesmo tiver oferecido aquele relé
  recentemente — a regra mora em vd_servidor_rele_oferta.OfertasRele,
  alimentada pelo parâmetro rele_sugerido= (ou ofertas_rele=) da
  montagem; relé não oferecido, oferta vencida ou endereço inválido
  recusa sem criar código nenhum. Pedido sem nomear relé segue como
  antes;
- atalho de mesma rede (ESPEC-02 §4.2 passo 6): quando o servidor
  observou o mesmo IP público nas conexões dos dois lados, em vez de
  coordenar o furo ele pede o endereço local do alvo
  ({"tipo": "pedir_endereco_local"}) e, na resposta dele
  ({"tipo": "endereco_local"}), entrega ao controlador um
  furo_resposta com mesma_rede e endereco_local — a regra mora em
  vd_servidor_rede_local.AtalhoMesmaRede;
- teste de NAT assistido (ESPEC-02 §3.4): o aparelho pede com
  {"tipo": "testar_nat", "sonda": ..., "destino": ...} e recebe em
  `nat_resposta` o endereço público observado NESTA conexão (nunca o
  declarado), com a classificação cone/simétrico quando já há
  observações de destinos distintos — a regra mora em
  vd_servidor_nat.TesteNatServidor;
- ConfigUpdate na resposta do NAT (ESPEC-02 §3.4 e §5.1): com uma
  lista de servidores de encontro definida pelo operador (parâmetro
  config_update= já definido, ou servidores_encontro= com a lista), a
  nat_resposta com resultado ok carrega também o campo config_update
  ({"servidores": [...], "serial": n}), pra frota aprender os
  servidores novos sem recompilar — a regra mora em
  vd_servidor_config_update.ConfiguracaoEncontro, com serial que só
  anda pra frente. Sem definição, a resposta é a de antes, sem o
  campo; sem o módulo vizinho, idem;
- canal cifrado com o aparelho (ESPEC-02 §4.1 passo 3 e §5.1): com
  um assinador do canal injetado (parâmetro canal_assinar= ou
  fabrica_canal=), cada conexão TCP abre com a troca de chaves de
  vd_encontro_canal — o servidor manda kx_parametros assinados, a
  primeira linha do aparelho tem que ser a kx_troca e, daí em
  diante, tudo viaja no envelope lacrado de
  vd_encontro_canal_volta, inclusive os avisos que saem pelo escritor
  do aparelho (o escritor guardado é o adaptador que lacra). Linha
  em claro ou pacote lacrado inválido depois da troca encerra a
  conexão: com chave configurada, nada cai pro claro em silêncio.
  Sem assinador, o atendimento é o de antes, em claro, como a
  especificação prevê. A volta UDP (vd_servidor_encontro_udp) usa o
  mesmo núcleo e a mesma regra.

Persistência: com um caminho de dados (argumento --persistencia ou o
parâmetro de mesmo nome), os vínculos ID -> uuid/chave são carregados
na subida por vd_servidor_persistencia e salvos a cada registro novo e
na varredura quando algo mudou. A trava uuid/chave sobrevive ao
reinício; a presença, não: vínculo vencido volta conhecido, mas fora
de presença, até o aparelho bater de novo. Sem caminho, o servidor
roda só em memória, como antes.

Assinatura do vínculo: com um assinador da raiz injetado
(parâmetro assinatura= ou assinar=), cada registro com resultado ok
devolve também vinculo_assinado, emitido por vd_servidor_assinatura
com o vínculo ID + uuid + chave pública e prazo. Sem assinador, a
resposta é a de antes, sem o campo. Falha ao assinar não derruba o
registro: fica em ultimo_erro_assinatura e o campo não sai.

UDP: este núcleo é TCP; quem o atende por datagrama é
vd_servidor_encontro_udp.py, na mesma porta, sem regra duplicada.

Uso:
    python3 vd_servidor_encontro.py [--host 0.0.0.0] [--porta 21116]
        [--ttl-presenca 45] [--ttl-relay 120]
        [--persistencia caminho/encontro-vinculos.json]
"""

import argparse
import asyncio
import importlib.util
import json
import pathlib
import secrets
import time
import uuid

try:
    from vd_servidor_persistencia import PersistenciaEncontro
except ImportError:  # módulo vizinho indisponível: roda só em memória
    PersistenciaEncontro = None

try:
    from vd_servidor_assinatura import AssinaturaVinculo
except ImportError:  # módulo vizinho indisponível: registro sem assinatura
    AssinaturaVinculo = None

try:
    from vd_servidor_nat import TesteNatServidor
except ImportError:  # módulo vizinho indisponível: sem teste de NAT
    TesteNatServidor = None

try:
    from vd_servidor_rede_local import AtalhoMesmaRede
except ImportError:  # módulo vizinho indisponível: sem atalho de LAN
    AtalhoMesmaRede = None

try:
    from vd_servidor_saude import VerificacaoSaudeEncontro
except ImportError:  # módulo vizinho indisponível: sem verificação de saúde
    VerificacaoSaudeEncontro = None

try:
    from vd_servidor_config_update import ConfiguracaoEncontro
except ImportError:  # módulo vizinho indisponível: sem ConfigUpdate
    ConfiguracaoEncontro = None

try:
    from vd_servidor_software_update import AnuncioSoftwareUpdate
except ImportError:  # módulo vizinho indisponível: sem SoftwareUpdate
    AnuncioSoftwareUpdate = None

try:
    from vd_servidor_ice import RoteadorIce
except ImportError:  # módulo vizinho indisponível: sem roteamento ICE
    RoteadorIce = None

try:
    from vd_servidor_rele_oferta import OfertasRele
except ImportError:  # módulo vizinho indisponível: sem trava de oferta
    OfertasRele = None


def _carregar(nome, *caminhos):
    """Importa pelo nome; se falhar, carrega do caminho indicado.

    Devolve None quando o módulo não existe em nenhum caminho: o
    canal cifrado é opcional e a ausência dele desliga a cifragem,
    nunca derruba o servidor.
    """
    try:
        return __import__(nome)
    except ImportError:
        pass
    for caminho in caminhos:
        if caminho.is_file():
            spec = importlib.util.spec_from_file_location(nome, caminho)
            modulo = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(modulo)
            return modulo
    return None


_AQUI = pathlib.Path(__file__).resolve().parent
_mod_canal = _carregar(
    "vd_encontro_canal", _AQUI / "vd_encontro_canal.py",
    _AQUI / ".." / "transporte" / "vd_encontro_canal.py")
CanalEncontroServidor = getattr(_mod_canal, "CanalEncontroServidor", None) \
    if _mod_canal is not None else None
_mod_volta = _carregar(
    "vd_encontro_canal_volta", _AQUI / "vd_encontro_canal_volta.py",
    _AQUI / ".." / "transporte" / "vd_encontro_canal_volta.py")
lacrar_mensagem = getattr(_mod_volta, "lacrar_mensagem", None) \
    if _mod_volta is not None else None
abrir_mensagem = getattr(_mod_volta, "abrir_mensagem", None) \
    if _mod_volta is not None else None
_mod_proxy_http = _carregar(
    "vd_encontro_proxy_http", _AQUI / "vd_encontro_proxy_http.py",
    _AQUI / ".." / "transporte" / "vd_encontro_proxy_http.py")
ProxyHttpEncontro = getattr(_mod_proxy_http, "ProxyHttpEncontro", None) \
    if _mod_proxy_http is not None else None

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

    def __init__(self, criador_id, sessao, ttl, rele=None):
        self.criador_id = criador_id
        self.sessao = sessao
        self.expira_em = time.monotonic() + ttl
        self.rele = rele  # relé nomeado e validado na criação (ou None)


class _EscritorCanal:
    """Adaptador que lacra tudo que o núcleo escreve numa conexão.

    O núcleo fala com o escritor por write(bytes) + drain(): aqui
    cada linha JSON em claro vira o envelope lacrado do canal daquela
    conexão antes de sair pelo escritor de verdade. Como o aparelho
    guarda ESTE adaptador como escritor, os avisos de furo e de relay
    que outro aparelho provoca também saem lacrados, sem o núcleo
    precisar saber que o canal existe. Falha ao lacrar marca o
    adaptador como fechado e nada sai em claro no lugar.
    """

    def __init__(self, escritor, canal):
        self._escritor = escritor
        self._canal = canal
        self._fechado = False

    def is_closing(self):
        return self._fechado or self._escritor.is_closing()

    def write(self, dados):
        if self.is_closing():
            return
        try:
            mensagem = json.loads(bytes(dados).decode("utf-8"))
            envelope = lacrar_mensagem(self._canal, mensagem)
            corpo = (json.dumps(envelope) + "\n").encode("utf-8")
        except (ValueError, UnicodeDecodeError):
            self._fechado = True
            return
        self._escritor.write(corpo)

    async def drain(self):
        await self._escritor.drain()

    def close(self):
        self._fechado = True
        try:
            self._escritor.close()
        except Exception:
            pass

    def get_extra_info(self, nome, padrao=None):
        return self._escritor.get_extra_info(nome, padrao)


class ServidorEncontro:
    def __init__(self, ttl_presenca=45.0, ttl_relay=120.0,
                 persistencia=None, caminho_persistencia=None,
                 intervalo_salvar=5.0, assinatura=None, assinar=None,
                 verificar=None, teste_nat=None, rede_local=None,
                 canal_assinar=None, fabrica_canal=None,
                 ofertas_rele=None, rele_sugerido=None,
                 distribuidor_rele=None, saude=None,
                 config_update=None, servidores_encontro=None,
                 software_update=None, anuncio_software=None,
                 roteador_ice=None, proxy_http=None,
                 executor_http=None):
        self.ttl_presenca = ttl_presenca
        self.ttl_relay = ttl_relay
        self.aparelhos = {}       # id -> Aparelho
        self.codigos_relay = {}   # codigo -> CodigoRelay
        # Persistência dos vínculos (opcional). `persistencia` aceita um
        # objeto com salvar()/carregar() (o PersistenciaEncontro real ou
        # um dublê de teste); `caminho_persistencia` cria o real.
        if persistencia is None and caminho_persistencia is not None \
                and PersistenciaEncontro is not None:
            persistencia = PersistenciaEncontro(caminho_persistencia,
                                                ttl_presenca=ttl_presenca)
        self.persistencia = persistencia
        self.intervalo_salvar = float(intervalo_salvar)
        self.vinculos = {}          # id -> {"uuid":..., "chave_publica":...}
        self._detalhe_vinculos = {}  # id -> registro persistível completo
        self._persistencia_suja = False
        self._ultimo_salvamento = 0.0
        self.avisos_persistencia = []
        self.ultimo_erro_persistencia = None
        # Assinatura do vínculo pela raiz (opcional e injetável):
        # `assinatura` aceita um AssinaturaVinculo pronto (ou dublê com
        # emitir()); `assinar`/`verificar` montam um a partir das funções.
        if assinatura is None and assinar is not None \
                and AssinaturaVinculo is not None:
            assinatura = AssinaturaVinculo(assinar=assinar,
                                           verificar=verificar)
        self.assinatura = assinatura
        self.ultimo_erro_assinatura = None
        # Teste de NAT assistido (injetável; sem o módulo vizinho, o
        # pedido testar_nat responde indisponível, nunca inventa tipo).
        if teste_nat is None and TesteNatServidor is not None:
            teste_nat = TesteNatServidor()
        self.teste_nat = teste_nat
        # Atalho de mesma rede (injetável; sem o módulo vizinho, o
        # pedir_furo segue o caminho do furo, como antes).
        if rede_local is None and AtalhoMesmaRede is not None:
            rede_local = AtalhoMesmaRede()
        self.rede_local = rede_local
        # Trava do relé nomeado (§4.4): instância injetável; sem ela,
        # nasce uma vazia e a montagem oferece os relés dela com
        # rele_sugerido= (um endereço ou uma lista). Sem módulo vizinho,
        # fica None e nomear relé responde oferta indisponível.
        if ofertas_rele is None and OfertasRele is not None:
            ofertas_rele = OfertasRele()
        self.ofertas_rele = ofertas_rele
        if rele_sugerido is not None and self.ofertas_rele is not None:
            if isinstance(rele_sugerido, (list, tuple)):
                self.ofertas_rele.oferecer_varios(rele_sugerido)
            else:
                self.ofertas_rele.oferecer(rele_sugerido)
        # Distribuição das provas do relé (injetável): chamável
        # (sessao, criador, segundo) -> {aparelho: prova} que registra
        # o pareamento pela guarda; ver vd_servidor_rele_sinalizacao.
        # Sem distribuidor, o pareamento segue sem prova, como antes.
        self.distribuidor_rele = distribuidor_rele
        self.ultimo_erro_distribuicao_rele = None
        # Verificação de saúde da sinalização (ESPEC-02 §3.5,
        # injetável; sem o módulo vizinho, o pedido responde
        # saude_indisponivel, nunca um ok fingido).
        if saude is None and VerificacaoSaudeEncontro is not None:
            saude = VerificacaoSaudeEncontro()
        self.saude = saude
        # ConfigUpdate do teste de NAT (§3.4, injetável): aceita uma
        # ConfiguracaoEncontro pronta (ou dublê com atual());
        # servidores_encontro= define a lista inicial (serial 1).
        # Sem o módulo vizinho, fica None e a nat_resposta segue sem
        # o campo, nunca com uma lista inventada.
        if config_update is None and ConfiguracaoEncontro is not None:
            config_update = ConfiguracaoEncontro()
        self.config_update = config_update
        if servidores_encontro is not None and \
                self.config_update is not None:
            self.config_update.definir(servidores_encontro)
        # SoftwareUpdate (§5.1, injetável): aceita um
        # AnuncioSoftwareUpdate pronto (ou dublê com mensagem());
        # anuncio_software=(versao, endereco) define na hora. Sem
        # definição, nenhum anúncio sai; sem o módulo vizinho, idem.
        if software_update is None and AnuncioSoftwareUpdate is not None:
            software_update = AnuncioSoftwareUpdate()
        self.software_update = software_update
        if anuncio_software is not None and \
                self.software_update is not None:
            self.software_update.definir(*anuncio_software)
        # Roteamento de candidatos ICE (§4.4/§5.1, injetável): o
        # servidor só confere a forma e repassa ao destino, e só a
        # ele. Sem o módulo vizinho, fica None e o pedido responde
        # ice_indisponivel, nunca um repasse sem conferência.
        if roteador_ice is None and RoteadorIce is not None:
            roteador_ice = RoteadorIce()
        self.roteador_ice = roteador_ice
        # Proxy HTTP da sinalização (§5.1, injetável): aceita um
        # ProxyHttpEncontro pronto (ou dublê com executar());
        # executor_http= é o chamável que faz a chamada HTTP de
        # verdade. Sem o módulo vizinho, fica None e o pedido responde
        # proxy_indisponivel; sem executor, executor_indisponivel.
        if proxy_http is None and ProxyHttpEncontro is not None:
            proxy_http = ProxyHttpEncontro(executor_http)
        elif proxy_http is not None and executor_http is not None \
                and hasattr(proxy_http, "definir_executor"):
            proxy_http.definir_executor(executor_http)
        self.proxy_http = proxy_http
        # Canal cifrado com o aparelho (injetável): `canal_assinar` é
        # o assinador da chave de identidade do servidor sobre a
        # mensagem canônica da troca; `fabrica_canal` devolve um canal
        # novo por conexão (dublê de teste ou montagem própria). Sem
        # nenhum dos dois — ou sem os módulos do canal — o encontro
        # segue em claro, como a especificação prevê pra servidor sem
        # chave configurada.
        self.canal_assinar = canal_assinar
        self.fabrica_canal = fabrica_canal
        if self.persistencia is not None:
            self.carregar_persistencia()

    # ---------- canal cifrado do encontro ----------

    @property
    def oferece_canal_cifrado(self):
        """True quando a montagem configurou a troca de chaves."""
        if lacrar_mensagem is None or abrir_mensagem is None:
            return False
        return self.fabrica_canal is not None or (
            self.canal_assinar is not None
            and CanalEncontroServidor is not None)

    def criar_canal(self):
        """Um canal de servidor novo pra uma conexão, ou None."""
        if not self.oferece_canal_cifrado:
            return None
        if self.fabrica_canal is not None:
            return self.fabrica_canal()
        return CanalEncontroServidor(assinar=self.canal_assinar)

    # ---------- assinatura do vínculo ----------

    def _emitir_vinculo(self, aparelho):
        """Emite o vínculo assinado do aparelho, ou None sem assinador.

        Erro de emissão fica em ultimo_erro_assinatura e devolve None:
        o registro não cai por causa da assinatura, mas nenhum vínculo
        pela metade sai na resposta.
        """
        if self.assinatura is None:
            return None
        try:
            vinculo = self.assinatura.emitir(aparelho.id,
                                             aparelho.uuid_maquina,
                                             aparelho.chave_publica)
        except Exception as exc:
            self.ultimo_erro_assinatura = str(exc)
            return None
        if not isinstance(vinculo, dict) or not vinculo.get("assinatura"):
            self.ultimo_erro_assinatura = "vinculo_sem_assinatura"
            return None
        self.ultimo_erro_assinatura = None
        return vinculo

    # ---------- persistência dos vínculos ----------

    def carregar_persistencia(self):
        """Carrega os vínculos salvos. Presença recente volta online pelo
        tempo que falta; vínculo vencido volta só como trava conhecida."""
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
            # Desloca o relógio monotônico pelo tempo já passado: quem
            # estava presente há pouco continua pelo resto do prazo;
            # quem venceu nasce expirado e a varredura limpa a presença,
            # mas o vínculo acima continua valendo como trava.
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
            "endereco": aparelho.endereco,
            "visto_em": time.time() - max(0.0, decorrido),
        }

    def salvar_persistencia(self):
        """Grava vínculos conhecidos + aparelhos atuais. Devolve quantos
        registros foram. Erro de gravação fica registrado e não derruba
        o atendimento: quem chama decide, o servidor continua de pé."""
        if self.persistencia is None:
            return 0
        registros = {rid: dict(reg)
                     for rid, reg in self._detalhe_vinculos.items()}
        for aparelho in self.aparelhos.values():
            reg = self._registro_persistivel(aparelho)
            registros[aparelho.id] = reg
            self._detalhe_vinculos[aparelho.id] = dict(reg)
            self.vinculos[aparelho.id] = {
                "uuid": aparelho.uuid_maquina,
                "chave_publica": aparelho.chave_publica}
        try:
            total = self.persistencia.salvar(list(registros.values()))
        except Exception as exc:  # disco cheio, permissão, segredo, etc.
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
        if time.monotonic() - self._ultimo_salvamento < self.intervalo_salvar:
            return
        self.salvar_persistencia()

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
            self._salvar_se_sujo()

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
            # Sem presença viva, vale o vínculo persistido: a trava
            # uuid/chave sobrevive ao reinício e ao fim da presença.
            vinculo = self.vinculos.get(id_aparelho)
            if vinculo is not None:
                if vinculo.get("uuid") != uuid_maquina:
                    return {"tipo": "registrado",
                            "resultado": "uuid_nao_confere"}
                if vinculo.get("chave_publica") != chave_publica:
                    return {"tipo": "registrado",
                            "resultado": "chave_nao_confere"}
            aparelho = Aparelho(id_aparelho, chave_publica, uuid_maquina,
                                endereco)
            self.aparelhos[id_aparelho] = aparelho
        aparelho.endereco = endereco
        aparelho.ultimo_visto = time.monotonic()
        aparelho.escritor = escritor
        self.vinculos[id_aparelho] = {"uuid": uuid_maquina,
                                      "chave_publica": chave_publica}
        self._detalhe_vinculos[id_aparelho] = \
            self._registro_persistivel(aparelho)
        self._persistencia_suja = True
        # Registro novo (ou renovado) salva na hora: é o momento em que
        # o vínculo nasce/muda, e esperar a varredura perderia a trava
        # se o servidor caísse logo depois.
        self.salvar_persistencia()
        resposta = {"tipo": "registrado", "resultado": "ok",
                    "keep_alive": max(1, int(self.ttl_presenca // 3))}
        vinculo = self._emitir_vinculo(aparelho)
        if vinculo is not None:
            resposta["vinculo_assinado"] = vinculo
        return resposta

    def tocar_presenca(self, aparelho):
        aparelho.ultimo_visto = time.monotonic()
        return {"tipo": "presenca_ok",
                "expira_em_segundos": int(self.ttl_presenca)}

    def anuncio_software_update(self):
        """Mensagem SoftwareUpdate definida, ou None sem anúncio."""
        if self.software_update is None:
            return None
        return self.software_update.mensagem()

    def encaminhar_ice(self, remetente, mensagem):
        """Confere e prepara a entrega de um IceCandidate ao destino.

        Devolve a mensagem pronta pra entregar só ao aparelho `para`
        (sem o campo `para`), ou um dict de recusa com o motivo. Alvo
        offline não recebe nada.
        """
        if self.roteador_ice is None:
            return {"tipo": "ice_resposta",
                    "resultado": "ice_indisponivel"}
        para = mensagem.get("para") if isinstance(mensagem, dict) else None
        alvo_online = isinstance(para, str) and \
            self.aparelho_online(para) is not None
        ok, motivo, entrega = self.roteador_ice.encaminhar(
            mensagem, remetente, alvo_online)
        if not ok:
            return {"tipo": "ice_resposta", "resultado": motivo}
        return entrega

    def verificar_saude(self, mensagem):
        """Saúde da conexão de sinalização (ESPEC-02 §3.5).

        Não exige registro e não renova presença: é prova de que a
        conexão com o servidor está viva, com o token devolvido.
        """
        if self.saude is None:
            return {"tipo": "saude_resposta",
                    "resultado": "saude_indisponivel"}
        return self.saude.responder(mensagem)

    def definir_executor_http(self, executor):
        """Define (ou troca) quem faz a chamada HTTP do proxy."""
        if self.proxy_http is not None \
                and hasattr(self.proxy_http, "definir_executor"):
            self.proxy_http.definir_executor(executor)

    def atender_proxy_http(self, mensagem):
        """Proxy HTTP pela sinalização (ESPEC-02 §5.1).

        Só aparelho registrado chega aqui (o dispatch exige registro).
        A validação é a mesma do lado cliente: método da lista,
        caminho relativo e nenhum cabeçalho de segredo; a resposta
        volta sem o campo "tipo" do fio, no vocabulário interno.
        """
        if self.proxy_http is None:
            return {"tipo": "proxy_http_resposta",
                    "resultado": "proxy_indisponivel"}
        pedido = dict(mensagem) if isinstance(mensagem, dict) else {}
        pedido["tipo"] = "HttpProxyRequest"
        resposta = self.proxy_http.executar(pedido)
        saida = {"tipo": "proxy_http_resposta"}
        for campo in ("pedido", "resultado", "status", "cabecalhos",
                      "corpo"):
            if campo in resposta:
                saida[campo] = resposta[campo]
        return saida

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
        # Mesma rede local (mesmo IP público observado nos dois
        # lados): nada de furo — pede o endereço local do alvo e o
        # controlador espera a resposta pelo endereco_local.
        if self.rede_local is not None and self.rede_local.mesma_rede(
                solicitante.endereco, alvo.endereco):
            pedido = self.rede_local.registrar_pedido(solicitante.id,
                                                      alvo_id)
            aviso_local = {
                "tipo": "pedir_endereco_local",
                "de": solicitante.id,
                "pedido": pedido,
                "tipo_conexao": mensagem.get("tipo_conexao", "sessao"),
            }
            if await self.enviar(alvo.escritor, aviso_local):
                return {"tipo": "furo_a_caminho", "alvo": alvo_id,
                        "mesma_rede": True}
            # Canal caiu no meio: esquece o pedido e cai pro furo.
            self.rede_local.esquecer(alvo_id)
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

    def testar_nat(self, aparelho, mensagem, endereco):
        """Teste de NAT assistido: público é o observado na conexão.

        Delega ao TesteNatServidor com o endereço que ESTA conexão
        apresentou ao servidor (o peername), nunca um endereço que a
        mensagem declare. Sem o módulo, responde indisponível. Com
        ConfigUpdate definida, a resposta ok carrega o campo
        config_update (ver o parâmetro config_update= da montagem).
        """
        if self.teste_nat is None:
            return {"tipo": "nat_resposta", "resultado": "indisponivel"}
        resposta = self.teste_nat.registrar_pedido(aparelho.id, mensagem,
                                                   endereco)
        # ConfigUpdate (§3.4): só em resposta ok e só com lista
        # definida pelo operador; recusada/indisponível não carrega.
        if resposta.get("resultado") == "ok" \
                and self.config_update is not None:
            vigente = self.config_update.atual()
            if vigente is not None:
                resposta["config_update"] = vigente
        return resposta

    async def endereco_local(self, alvo, mensagem):
        """O alvo responde com o endereço local dele.

        Valida pelo AtalhoMesmaRede (pedido vivo do par, endereço
        mesmo local) e entrega ao controlador o furo_resposta do
        atalho, com a chave pública do alvo, como no furo normal.
        """
        if self.rede_local is None:
            return {"tipo": "endereco_local_resposta",
                    "resultado": "indisponivel"}
        resultado = self.rede_local.responder(alvo.id, mensagem)
        if resultado.get("resultado") != "ok":
            return {"tipo": "endereco_local_resposta",
                    "resultado": "recusado",
                    "motivo": resultado.get("motivo")}
        controlador = self.aparelho_online(resultado["controlador"])
        if controlador is None or controlador.escritor is None:
            return {"tipo": "endereco_local_resposta",
                    "resultado": "controlador_offline"}
        resposta = {
            "tipo": "furo_resposta",
            "resultado": "ok",
            "alvo": alvo.id,
            "mesma_rede": True,
            "endereco_local": resultado["endereco_local"],
            "chave_publica": alvo.chave_publica,
            "agora": time.time(),
        }
        if not await self.enviar(controlador.escritor, resposta):
            return {"tipo": "endereco_local_resposta",
                    "resultado": "controlador_offline"}
        return {"tipo": "endereco_local_resposta", "resultado": "ok"}

    def definir_distribuidor_rele(self, distribuidor):
        """Instala (ou tira, com None) o distribuidor das provas."""
        self.distribuidor_rele = distribuidor

    def relay_criar(self, aparelho, mensagem=None):
        # Relé nomeado (§4.4): só entra se o mediador ofereceu esse
        # relé há pouco; a recusa sai sem criar código nenhum.
        rele = None
        if mensagem is not None:
            nomeado = mensagem.get("rele")
            if nomeado is None:
                nomeado = mensagem.get("relay")
            if nomeado is not None:
                if self.ofertas_rele is None:
                    return {"tipo": "relay_resposta",
                            "resultado": "oferta_rele_indisponivel"}
                ok, motivo, rele = self.ofertas_rele.validar(nomeado)
                if not ok:
                    return {"tipo": "relay_resposta", "resultado": motivo}
        codigo = "".join(secrets.choice(ALFABETO_CODIGO)
                         for _ in range(TAMANHO_CODIGO_RELAY))
        while codigo in self.codigos_relay:
            codigo = "".join(secrets.choice(ALFABETO_CODIGO)
                             for _ in range(TAMANHO_CODIGO_RELAY))
        sessao = uuid.uuid4().hex
        self.codigos_relay[codigo] = CodigoRelay(aparelho.id, sessao,
                                                 self.ttl_relay, rele)
        resposta = {"tipo": "relay_codigo", "codigo": codigo,
                    "sessao": sessao,
                    "expira_em_segundos": int(self.ttl_relay)}
        if rele is not None:
            resposta["rele"] = rele
        return resposta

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
        provas = None
        if self.distribuidor_rele is not None:
            # Distribuição das provas (§4.4): registra pela guarda
            # ANTES de avisar qualquer lado; falha aqui falha o
            # pareamento fechado, sem pareado e sem prova pra ninguém.
            try:
                bruto = self.distribuidor_rele(
                    registro.sessao, registro.criador_id, aparelho.id)
                if isinstance(bruto, dict) and "lado_a" in bruto:
                    provas = {str(registro.criador_id): bruto.get("lado_a"),
                              str(aparelho.id): bruto.get("lado_b")}
                elif isinstance(bruto, dict):
                    provas = {str(k): v for k, v in bruto.items()}
                else:
                    provas = None
                if provas is None or not all(
                        isinstance(provas.get(str(a)), str)
                        and provas.get(str(a))
                        for a in (registro.criador_id, aparelho.id)) \
                        or provas.get(str(registro.criador_id)) \
                        == provas.get(str(aparelho.id)):
                    raise ValueError("prova_invalida_do_distribuidor")
            except Exception as exc:
                self.ultimo_erro_distribuicao_rele = str(
                    getattr(exc, "motivo", None) or exc
                    or "distribuicao_falhou")
                recusa = {"tipo": "relay_resposta",
                          "resultado": "rele_prova_indisponivel"}
                await self.enviar(criador.escritor, recusa)
                return recusa
            self.ultimo_erro_distribuicao_rele = None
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
        if registro.rele is not None:
            pareado_criador["rele"] = registro.rele
            pareado_segundo["rele"] = registro.rele
        if provas is not None:
            # Cada lado recebe SÓ a própria prova: a do criador vai
            # na mensagem dele e a do segundo na dele, nunca as duas
            # juntas na mesma mensagem.
            pareado_criador["prova_rele"] = provas[str(registro.criador_id)]
            pareado_segundo["prova_rele"] = provas[str(aparelho.id)]
        await self.enviar(criador.escritor, pareado_criador)
        return pareado_segundo

    # ---------- atendimento de conexão ----------

    async def atender(self, leitor, escritor):
        endereco = escritor.get_extra_info("peername")
        aparelho = None
        canal = self.criar_canal()
        if canal is not None:
            # Troca de chaves antes de qualquer mensagem do encontro:
            # o servidor oferece os parâmetros assinados e a primeira
            # linha do aparelho tem que ser a kx_troca. Qualquer outra
            # coisa encerra a conexão — com chave configurada, nada
            # cai pro claro em silêncio.
            try:
                parametros = canal.parametros()
            except ValueError:
                parametros = None
            if parametros is None or not await self.enviar(escritor,
                                                           parametros):
                canal.encerrar()
                try:
                    escritor.close()
                except Exception:
                    pass
                return
            troca = None
            try:
                linha_troca = await leitor.readline()
                if linha_troca:
                    troca = json.loads(linha_troca.decode("utf-8"))
            except (ValueError, UnicodeDecodeError, ConnectionError,
                    asyncio.CancelledError):
                troca = None
            troca_ok = False
            if isinstance(troca, dict) and troca.get("tipo") == "kx_troca":
                try:
                    canal.receber_troca(troca)
                    troca_ok = True
                except ValueError:
                    troca_ok = False
            if not troca_ok:
                await self.enviar(escritor,
                                  {"tipo": "erro",
                                   "motivo": "canal_obrigatorio"})
                canal.encerrar()
                try:
                    escritor.close()
                except Exception:
                    pass
                return
            escritor = _EscritorCanal(escritor, canal)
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
                if canal is not None:
                    # Depois da troca, só envelope lacrado: linha em
                    # claro ou pacote que o canal recusa encerra a
                    # conexão, sem tocar nas outras.
                    try:
                        mensagem = abrir_mensagem(canal, mensagem)
                    except ValueError:
                        await self.enviar(
                            escritor,
                            {"tipo": "erro",
                             "motivo": "pacote_lacrado_invalido"})
                        break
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
                    if resposta.get("resultado") == "ok":
                        # SoftwareUpdate (§5.1): registro feito, o
                        # anúncio de nova versão (se definido) vai
                        # logo atrás, na mesma conexão.
                        anuncio = self.anuncio_software_update()
                        if anuncio is not None:
                            await self.enviar(escritor, anuncio)
                    continue
                if tipo == "verificacao_saude":
                    # Saúde da conexão vale antes do registro e não
                    # renova presença (ESPEC-02 §3.5).
                    await self.enviar(escritor,
                                      self.verificar_saude(mensagem))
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
                elif tipo == "endereco_local":
                    await self.enviar(
                        escritor,
                        await self.endereco_local(aparelho, mensagem))
                elif tipo == "proxy_http":
                    await self.enviar(
                        escritor,
                        self.atender_proxy_http(mensagem))
                elif tipo == "testar_nat":
                    await self.enviar(
                        escritor,
                        self.testar_nat(aparelho, mensagem, endereco))
                elif tipo == "relay_criar":
                    await self.enviar(escritor, self.relay_criar(aparelho, mensagem))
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
            if canal is not None:
                canal.encerrar()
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
    parser.add_argument("--persistencia", default=None,
                        help="arquivo JSON dos vínculos ID/uuid/chave; "
                             "sem ele, o servidor roda só em memória")
    args = parser.parse_args()

    servidor = ServidorEncontro(ttl_presenca=args.ttl_presenca,
                                ttl_relay=args.ttl_relay,
                                caminho_persistencia=args.persistencia)
    escuta = await asyncio.start_server(servidor.atender, args.host,
                                        args.porta, limit=65536)
    tarefa_varredura = asyncio.create_task(servidor.varredura())
    enderecos = ", ".join(str(s.getsockname()) for s in escuta.sockets)
    print(f"Servidor de encontro ouvindo em {enderecos} "
          f"(presença expira em {args.ttl_presenca}s, "
          f"código de relay vale {args.ttl_relay}s)")
    if args.persistencia:
        print(f"Vínculos persistidos em {args.persistencia} "
              f"({len(servidor.vinculos)} carregados, "
              f"{len(servidor.avisos_persistencia)} avisos)")
    try:
        await escuta.serve_forever()
    finally:
        tarefa_varredura.cancel()
        servidor.salvar_persistencia()


if __name__ == "__main__":
    asyncio.run(main())
