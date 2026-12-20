#!/usr/bin/env python3
"""Virtux Desk — servidor de sessão (o lado controlado, recriado).

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir das especificações branding/ESPEC-RECRIACAO-01-arquitetura.md
(§3.2 e §5), ESPEC-RECRIACAO-02-protocolo.md (§4.5, §5.2) e
ESPEC-RECRIACAO-03-sessao-midia.md (§3, §7 e §8). Não é compatível com
o protocolo original de propósito: é o protocolo interno da recriação,
com mensagens em dict (JSON por linha no fio, como no servidor de
encontro).

O que este módulo faz:

- aceita uma conexão já transportada (direta, relay ou LAN — o transporte
  é problema de outra frente) e conduz a máquina de estados dela:
  aguardando_login -> desafio -> (aguardando_aprovacao) -> ativa ->
  encerrada;
- autentica sem receber a senha: emite sal + desafio e confere a
  prova da ESPEC-RECRIACAO-02 §6.4 — SHA256(SHA256(senha+sal) ||
  desafio), sobre digests BRUTOS concatenados, sem separadores,
  com comparação em tempo constante; a senha e a prova nunca
  entram no log de auditoria;
- senha errada NÃO derruba a conexão: responde login_recusado com
  tentar_de_novo e um desafio novo, permanecendo à espera de outra
  prova na mesma conexão (o freio continua valendo e encerra ao
  estourar o limite);
- na ativa, emite test_delay por iniciativa própria (quem sonda é
  o host, A1): o cliente ecoa, o host calcula ultimo_atraso_ms e
  devolve esse last_delay na sonda seguinte; silêncio de 30 s sem
  mensagem válida encerra, também na ativa (verificar_prazos);
- ack de vídeo: cada video_recebido do cliente fica registado
  (ultimo_ack/acks_recebidos) e a fila de saída tem teto
  configurável (padrão 120) com descarte do mais antigo contado;
- refresh (A3): o pedido do cliente chama o gancho de chave
  registado (registrar_pedir_chave) e espectador novo ativando
  também dispara o gancho;
- emissores da sessão (A6): enviar_audio_formato/enviar_audio,
  enviar_cursor_forma/enviar_cursor_posicao, enviar_clipboard e
  enviar_chat, sempre respeitando as permissões da sessão;
- encerramento manual pelo operador/CM sai com o motivo
  manual_do_par, que o cliente nunca tenta reconectar (A8);
- freio de tentativas: depois de N provas erradas na janela, o endereço
  fica bloqueado por um tempo (o papel do login_failure_check estudado);
- aprovação local opcional: quando ligada, mesmo com a prova certa a
  sessão só ativa quando quem está no aparelho aprova (aprovar/recusar
  são chamadas de quem opera o aparelho, não mensagens do controlador);
- negocia o codec por interseção (o que o host codifica x o que o
  controlador decodifica), honrando a preferência do controlador e
  caindo pra VP9 software quando o escolhido falha ao ser criado;
- calcula as permissões efetivas: padrão do host, interseção com o
  pedido, e modo somente-ver zerando tudo que é ação;
- mantém o registro de serviços por conexão (vídeo, áudio, entrada,
  clipboard, exibição, arquivo, terminal) e distribui quadros de vídeo
  só pras conexões ativas inscritas naquele monitor;
- mede atraso com test_delay e troca de monitor validada contra a
  lista anunciada, devolvendo a nova geometria;
- lista as sessões pro gerenciador de conexões (quem está conectado,
  desde quando, com quais permissões) sem expor segredo nenhum;
- grade de permissões editável pelo operador do aparelho (chamada
  local, nunca mensagem do par): em aguardando_aprovacao mexe nas
  permissões pendentes e na ativa vale na hora, sempre dentro do
  teto concedido no login (o que o par não recebeu, o operador não
  cria; o que tirou, pode devolver até o teto).

O que ele NÃO faz: não captura tela, não codifica vídeo de verdade
(o encoder é injetável e o padrão só registra o codec escolhido), não
injeta entrada (delega ao serviço injetado) e não cifra o canal — a
cifragem de ponta a ponta é frente do transporte.

Uso como biblioteca (o transporte chama tratar() e envia as respostas):
    servidor = ServidorSessao(ConfigSessao(senha_hash=hash_da_senha))
    sessao = servidor.nova_sessao(endereco=("203.0.113.9", 5000))
    respostas = sessao.tratar({"tipo": "iniciar", "nome": "prestador"})
"""

import hashlib
import secrets
import time
import uuid

CODECS_SOFTWARE = ("VP8", "VP9", "AV1")
CODEC_PADRAO = "VP9"

PERMISSOES_TODAS = (
    "teclado", "clipboard", "arquivo", "audio", "camera", "terminal",
    "tunel", "reiniciar", "gravacao", "bloquear_entrada", "impressora",
    "privacidade",
)

SERVICOS = ("video", "audio", "entrada", "clipboard", "exibicao",
            "arquivo", "terminal", "cursor")


def hash_senha(senha, sal=""):
    """Digest BRUTO (bytes) de SHA256(senha+sal), sem separador.

    Com sal, é o h1 da ESPEC-RECRIACAO-02 §6.4. Devolve bytes,
    nunca hex: digest que vai ser concatenado é sempre cru."""
    return hashlib.sha256((senha + sal).encode("utf-8")).digest()


def _segredo_bytes(segredo):
    """Bytes do segredo: senha em texto, ou digest bruto/hex legado."""
    if segredo is None:
        return b""
    if isinstance(segredo, (bytes, bytearray)):
        return bytes(segredo)
    texto = str(segredo)
    if len(texto) == 64:
        try:
            return bytes.fromhex(texto)
        except ValueError:
            pass
    return texto.encode("utf-8")


def gerar_prova(segredo, sal, desafio):
    """Prova que o controlador envia (§6.4), em hex de transporte:
    SHA256(SHA256(segredo+sal) || desafio), digests brutos
    concatenados, sem separador, nos dois SHA256."""
    h1 = hashlib.sha256(
        _segredo_bytes(segredo) + (sal or "").encode("utf-8")).digest()
    prova = hashlib.sha256(h1 + (desafio or "").encode("utf-8")).digest()
    return prova.hex()


class ConfigSessao:
    def __init__(self, senha_hash=None, exigir_senha=True,
                 exigir_aprovacao=False, exigir_2fa=False,
                 verificar_2fa=None, max_tentativas_2fa=3,
                 somente_ver=False,
                 permissoes_padrao=None, monitores=None,
                 codecs_codificar=None, plataforma="windows",
                 max_sessoes=8, timeout_login=30.0,
                 max_tentativas=5, janela_tentativas=60.0,
                 bloqueio_segundos=60.0, relogio=None, criar_encoder=None,
                 senha=None, teto_saida=120, silencio_segundos=30.0,
                 intervalo_sonda=5.0):
        if senha is not None and senha_hash is not None:
            raise ValueError("informe senha ou senha_hash, nao os dois")
        # A prova do §6.4 é SHA256(senha+sal) com o sal do desafio:
        # conferir exige a senha (ou o segredo equivalente legado
        # em senha_hash). A senha nunca vai pra auditoria.
        self.senha = senha
        self.senha_hash = (senha_hash if senha_hash is not None
                           else hash_senha(senha) if senha is not None
                           else None)
        if int(teto_saida) <= 0:
            raise ValueError("teto_saida deve ser positivo")
        self.teto_saida = int(teto_saida)
        self.silencio_segundos = float(silencio_segundos)
        self.intervalo_sonda = float(intervalo_sonda)
        self.exigir_senha = exigir_senha
        self.exigir_aprovacao = exigir_aprovacao
        # 2FA no login: verificar_2fa(codigo) -> bool, injetavel (em
        # producao, vd_dois_fatores.DoisFatores.verificar). Ligar sem
        # verificador falha fechado: ninguem ativa sem o segundo fator.
        self.exigir_2fa = bool(exigir_2fa)
        self.verificar_2fa = verificar_2fa
        self.max_tentativas_2fa = max(1, int(max_tentativas_2fa))
        self.somente_ver = somente_ver
        self.permissoes_padrao = list(
            permissoes_padrao if permissoes_padrao is not None
            else PERMISSOES_TODAS)
        self.monitores = list(monitores if monitores is not None else [
            {"indice": 0, "x": 0, "y": 0, "largura": 1920, "altura": 1080,
             "escala": 1.0}])
        self.codecs_codificar = list(
            codecs_codificar if codecs_codificar is not None
            else ["VP9", "VP8", "AV1"])
        self.plataforma = plataforma
        self.max_sessoes = max_sessoes
        self.timeout_login = timeout_login
        self.max_tentativas = max_tentativas
        self.janela_tentativas = janela_tentativas
        self.bloqueio_segundos = bloqueio_segundos
        self.relogio = relogio or time.monotonic
        # criar_encoder(codec) -> bool; padrão aceita qualquer codec.
        self.criar_encoder = criar_encoder or (lambda codec: True)


class FreioLogin:
    """Conta falhas por endereço e bloqueia quem passa do limite."""

    def __init__(self, config):
        self._cfg = config
        self._falhas = {}     # endereco -> [instantes]
        self._bloqueado = {}  # endereco -> instante em que libera

    def bloqueado(self, endereco):
        ate = self._bloqueado.get(endereco)
        if ate is None:
            return False
        if self._cfg.relogio() >= ate:
            del self._bloqueado[endereco]
            return False
        return True

    def registrar_falha(self, endereco):
        agora = self._cfg.relogio()
        lista = [t for t in self._falhas.get(endereco, [])
                 if agora - t <= self._cfg.janela_tentativas]
        lista.append(agora)
        self._falhas[endereco] = lista
        if len(lista) >= self._cfg.max_tentativas:
            self._bloqueado[endereco] = agora + self._cfg.bloqueio_segundos
            self._falhas[endereco] = []

    def registrar_sucesso(self, endereco):
        self._falhas.pop(endereco, None)


def negociar_codec(config, decodifica, prefere):
    """Interseção host x controlador, preferência, queda pra VP9."""
    inter = [c for c in config.codecs_codificar if c in (decodifica or [])]
    if not inter:
        return None, None
    escolhido = prefere if prefere in inter else None
    if escolhido is None:
        escolhido = CODEC_PADRAO if CODEC_PADRAO in inter else inter[0]
    if not config.criar_encoder(escolhido):
        if escolhido != CODEC_PADRAO and CODEC_PADRAO in inter \
                and config.criar_encoder(CODEC_PADRAO):
            return CODEC_PADRAO, "fallback_vp9"
        return None, "encoder_falhou"
    return escolhido, None


def permissoes_efetivas(config, pedidas):
    """Padrão do host, interseção com o pedido, somente-ver zera ação."""
    if config.somente_ver:
        return []
    base = [p for p in config.permissoes_padrao if p in PERMISSOES_TODAS]
    if pedidas is None:
        return base
    return [p for p in base if p in pedidas]


def validar_grade_permissoes(novas, teto):
    """Grade editavel: so permissoes conhecidas e dentro do teto.

    Devolve a grade na ordem canonica de PERMISSOES_TODAS, sem
    duplicadas. Fora do teto, desconhecida ou formato errado levanta
    ValueError (falha fechada, nada muda)."""
    if novas is None or isinstance(novas, (str, bytes)) \
            or not isinstance(novas, (list, tuple, set)):
        raise ValueError("permissoes precisam ser uma lista")
    teto = list(teto or [])
    for item in novas:
        if not isinstance(item, str) or item not in PERMISSOES_TODAS:
            raise ValueError(f"permissao desconhecida: {item!r}")
        if item not in teto:
            raise ValueError(f"permissao fora do teto concedido: {item}")
    escolhidas = set(novas)
    return [p for p in PERMISSOES_TODAS if p in escolhidas]


class Sessao:
    """Uma conexão atendida: máquina de estados + serviços inscritos."""

    def __init__(self, servidor, endereco):
        self.servidor = servidor
        self.config = servidor.config
        self.id = uuid.uuid4().hex[:12]
        self.endereco = endereco
        self.estado = "aguardando_login"
        self.criada_em = self.config.relogio()
        self.nome_par = None
        self.sistema_par = None
        self.permissoes = []
        self.permissoes_teto = []
        self.codec = None
        self.chroma = "I420"
        self.monitor_atual = 0
        self.servicos = set()
        self.quadros_recebidos = 0
        self._sal = None
        self._desafio = None
        self._pendente = None  # dados do login aguardando aprovação
        self._pendente_2fa = None  # dados do login aguardando o codigo
        self._tentativas_2fa = 0
        self.saida = []        # mensagens servidor -> controlador
        self.descartes_saida = 0
        self._ultima_msg_em = self.criada_em
        self.ultimo_atraso_ms = None
        self.ultimo_ack = None
        self.acks_recebidos = 0
        self.refresh_pedidos = 0
        self._sonda_seq = 0
        self._sondas_pendentes = {}  # carimbo -> instante enviado
        self._ultima_sonda_em = None
        self._pedir_chave = None     # gancho de keyframe (A3)
        self._audio_formato = None

    # ---------- saída e auditoria ----------
    def _emitir(self, msg):
        # A2: fila de saída finita — encheu, descarta o mais antigo
        # e conta; nunca append infinito atrás de espectador lento.
        self.saida.append(msg)
        teto = self.config.teto_saida
        while len(self.saida) > teto:
            self.saida.pop(0)
            self.descartes_saida += 1
        return msg

    def _erro(self, motivo):
        return [self._emitir({"tipo": "erro", "motivo": motivo})]

    def drenar_saida(self):
        out, self.saida = self.saida, []
        return out

    # ---------- máquina de estados ----------
    def tratar(self, msg):
        tipo = (msg or {}).get("tipo")
        if isinstance(msg, dict) and tipo:
            self._ultima_msg_em = self.config.relogio()
        if self.estado == "encerrada":
            return self._erro("sessao_encerrada")
        if self.estado == "aguardando_login":
            if tipo == "iniciar":
                return self._iniciar(msg)
            return self._erro("login_esperado")
        if self.estado == "desafio":
            if tipo == "login":
                return self._login(msg)
            if tipo == "encerrar":
                return self._encerrar("pedido_do_par")
            return self._erro("login_esperado")
        if self.estado == "aguardando_2fa":
            if tipo == "codigo_2fa":
                return self._codigo_2fa(msg)
            if tipo == "encerrar":
                return self._encerrar("pedido_do_par")
            return self._erro("aguardando_2fa")
        if self.estado == "aguardando_aprovacao":
            if tipo == "encerrar":
                return self._encerrar("pedido_do_par")
            return self._erro("aguardando_aprovacao")
        # ativa
        return self._tratar_ativa(msg)

    def _iniciar(self, msg):
        cfg = self.config
        if cfg.relogio() - self.criada_em > cfg.timeout_login:
            self._encerrar("timeout_login")
            return self._erro("timeout_login")
        if self.servidor.freio.bloqueado(self.endereco):
            self._encerrar("bloqueado")
            return self._erro("muitas_tentativas")
        self.nome_par = msg.get("nome")
        self._sal = secrets.token_hex(8)
        self._desafio = secrets.token_hex(16)
        self.estado = "desafio"
        self.servidor.auditar("desafio_emitido", sessao=self.id)
        return [self._emitir({
            "tipo": "desafio", "sal": self._sal, "desafio": self._desafio,
            "exige_senha": cfg.exigir_senha,
            "exige_aprovacao": cfg.exigir_aprovacao})]

    def _login(self, msg):
        cfg = self.config
        if self.servidor.freio.bloqueado(self.endereco):
            self._encerrar("bloqueado")
            return self._erro("muitas_tentativas")
        if cfg.exigir_senha:
            segredo = cfg.senha if cfg.senha is not None \
                else cfg.senha_hash
            esperada = gerar_prova(segredo, self._sal, self._desafio)
            prova = str(msg.get("prova") or "")
            # Comparação em tempo constante (§6.4).
            if not secrets.compare_digest(prova, esperada):
                self.servidor.freio.registrar_falha(self.endereco)
                self.servidor.auditar("login_recusado", sessao=self.id,
                                      motivo="prova_invalida")
                if self.servidor.freio.bloqueado(self.endereco):
                    # O freio estourou: aí sim encerra.
                    self._encerrar("prova_invalida")
                    return self._erro("muitas_tentativas")
                # Senha errada NÃO derruba: erro de login, desafio
                # novo e a conexão fica à espera de outra prova.
                self._sal = secrets.token_hex(8)
                self._desafio = secrets.token_hex(16)
                self.estado = "desafio"
                return [
                    self._emitir({"tipo": "login_recusado",
                                  "motivo": "prova_invalida",
                                  "tentar_de_novo": True}),
                    self._emitir({
                        "tipo": "desafio", "sal": self._sal,
                        "desafio": self._desafio,
                        "exige_senha": cfg.exigir_senha,
                        "exige_aprovacao": cfg.exigir_aprovacao})]
        codec, falha = negociar_codec(cfg, msg.get("decodifica"),
                                      msg.get("prefere_codec"))
        if codec is None:
            self.servidor.auditar("login_recusado", sessao=self.id,
                                  motivo=falha or "sem_codec_comum")
            self._encerrar("sem_codec")
            return self._erro(falha or "sem_codec_comum")
        dados = {
            "nome": msg.get("nome") or self.nome_par,
            "sistema": msg.get("sistema"),
            "codec": codec,
            "chroma": "I444" if (msg.get("quer_i444") and codec in
                                 ("VP9", "AV1", "H265")) else "I420",
            "permissoes": permissoes_efetivas(cfg,
                                              msg.get("permissoes")),
        }
        self.servidor.freio.registrar_sucesso(self.endereco)
        if cfg.exigir_2fa:
            self._pendente_2fa = dados
            self._tentativas_2fa = 0
            self.estado = "aguardando_2fa"
            self.servidor.auditar("login_2fa_pendente", sessao=self.id)
            return [self._emitir({"tipo": "login_2fa",
                                  "motivo": "codigo_necessario"})]
        if cfg.exigir_aprovacao:
            self._pendente = dados
            self.estado = "aguardando_aprovacao"
            self.servidor.auditar("login_pendente", sessao=self.id)
            return [self._emitir({"tipo": "login_pendente",
                                  "motivo": "aguardando_aprovacao"})]
        return self._ativar(dados)

    def _codigo_2fa(self, msg):
        cfg = self.config
        codigo = str(msg.get("codigo") or "").strip()
        ok = False
        if cfg.verificar_2fa is not None and codigo:
            try:
                resultado = cfg.verificar_2fa(codigo)
                # Aceita bool simples ou o dict de vd_dois_fatores
                # ({"ok": bool, ...}); qualquer outra forma falha fechado.
                ok = (resultado.get("ok") is True
                      if isinstance(resultado, dict)
                      else resultado is True)
            except Exception:
                ok = False
        if not ok:
            self._tentativas_2fa += 1
            self.servidor.auditar("login_2fa_recusado", sessao=self.id)
            if self._tentativas_2fa >= cfg.max_tentativas_2fa:
                self._pendente_2fa = None
                out = [self._emitir({"tipo": "login_recusado",
                                     "motivo": "codigo_2fa_invalido"})]
                self._encerrar("codigo_2fa_invalido")
                return out
            restantes = cfg.max_tentativas_2fa - self._tentativas_2fa
            return [self._emitir({"tipo": "login_2fa",
                                  "motivo": "codigo_invalido",
                                  "tentativas_restantes": restantes})]
        dados, self._pendente_2fa = self._pendente_2fa, None
        self.servidor.auditar("login_2fa_ok", sessao=self.id)
        if cfg.exigir_aprovacao:
            self._pendente = dados
            self.estado = "aguardando_aprovacao"
            self.servidor.auditar("login_pendente", sessao=self.id)
            return [self._emitir({"tipo": "login_pendente",
                                  "motivo": "aguardando_aprovacao"})]
        return self._ativar(dados)

    def _ativar(self, dados):
        self.nome_par = dados["nome"]
        self.sistema_par = dados["sistema"]
        self.codec = dados["codec"]
        self.chroma = dados["chroma"]
        self.permissoes = dados["permissoes"]
        self.permissoes_teto = list(dados["permissoes"])
        self.estado = "ativa"
        self.servidor.auditar("sessao_ativa", sessao=self.id,
                              codec=self.codec)
        # A3: espectador novo ativando também dispara o gancho de
        # chave — quem entra no meio não tem a base dos deltas.
        self._disparar_pedir_chave()
        return [self._emitir({
            "tipo": "login_ok", "sessao": self.id, "codec": self.codec,
            "chroma": self.chroma, "permissoes": list(self.permissoes),
            "par_info": {
                "plataforma": self.config.plataforma,
                "monitores": list(self.config.monitores),
                "somente_ver": self.config.somente_ver}})]

    # Chamadas de quem opera o aparelho (não são mensagens do par).
    def aprovar(self):
        if self.estado != "aguardando_aprovacao" or not self._pendente:
            return []
        dados, self._pendente = self._pendente, None
        return self._ativar(dados)

    def recusar(self, motivo="recusado_no_aparelho"):
        if self.estado != "aguardando_aprovacao":
            return []
        self._pendente = None
        out = [self._emitir({"tipo": "login_recusado",
                             "motivo": motivo})]
        self._encerrar("recusado_no_aparelho")
        return out

    def definir_permissoes(self, novas):
        """Grade editavel do operador (nunca mensagem do par).

        Em aguardando_aprovacao, edita as permissoes pendentes (a
        aprovacao entrega a grade editada). Na ativa, vale na hora e
        o par recebe permissoes_atualizadas. Sempre dentro do teto
        concedido no login; fora dele, levanta ValueError e nada
        muda. Devolve as mensagens pro par (vazio fora da ativa)."""
        if self.estado == "aguardando_aprovacao" and self._pendente:
            grade = validar_grade_permissoes(
                novas, self._pendente["permissoes"])
            self._pendente["permissoes"] = grade
            self.servidor.auditar("permissoes_ajustadas",
                                  sessao=self.id,
                                  permissoes=list(grade))
            return []
        if self.estado == "ativa":
            grade = validar_grade_permissoes(
                novas, self.permissoes_teto or self.permissoes)
            if grade == list(self.permissoes):
                return []
            self.permissoes = grade
            self.servidor.auditar("permissoes_ajustadas",
                                  sessao=self.id,
                                  permissoes=list(grade))
            return [self._emitir({
                "tipo": "permissoes_atualizadas",
                "permissoes": list(grade)})]
        raise ValueError(
            "permissoes so mudam aguardando aprovacao ou na ativa")

    # ---------- keyframe sob demanda, sonda e silêncio ----------
    def registrar_pedir_chave(self, callable_chave):
        """Regista o gancho de chave do codificador/pipeline (A3).

        O gancho é chamado no refresh do cliente e quando um
        espectador novo ativa a sessão; ele força o próximo quadro
        a ser keyframe (ex.: CodificadorServidor.pedir_chave)."""
        self._pedir_chave = callable_chave
        return callable_chave

    def _disparar_pedir_chave(self):
        gancho = self._pedir_chave or getattr(
            self.servidor, "_pedir_chave", None)
        if callable(gancho):
            try:
                gancho()
            except Exception:
                pass

    def emitir_test_delay(self):
        """Sonda do host (A1): carimbo novo; o last_delay medido vai
        junto pra o cliente ver/agir sobre o atraso já medido."""
        if self.estado != "ativa":
            return []
        self._sonda_seq += 1
        carimbo = self._sonda_seq
        agora = self.config.relogio()
        self._sondas_pendentes[carimbo] = agora
        self._ultima_sonda_em = agora
        return [self._emitir({
            "tipo": "test_delay", "carimbo": carimbo,
            "origem": "host", "last_delay": self.ultimo_atraso_ms})]

    def verificar_prazos(self):
        """Chamado pelos laços TCP: sonda periódica e silêncio.

        Na ativa, emite test_delay quando o intervalo da sonda
        venceu; sem mensagem válida há silencio_segundos (30 s),
        encerra — também já ativada. Devolve True se encerrou."""
        if self.estado == "encerrada":
            return False
        agora = self.config.relogio()
        if self.estado == "ativa" and (
                self._ultima_sonda_em is None
                or agora - self._ultima_sonda_em
                >= self.config.intervalo_sonda):
            self.emitir_test_delay()
        if agora - self._ultima_msg_em >= self.config.silencio_segundos:
            self._encerrar("silencio_timeout")
            return True
        return False

    def encerrar_manual(self, motivo="manual_do_par"):
        """Encerramento por ação do operador/CM (A8): a mensagem
        de encerramento sai com motivo manual_do_par, que o cliente
        nunca tenta reconectar."""
        if self.estado == "encerrada":
            return []
        return self._encerrar("manual_do_par")

    # ---------- sessão ativa: emissores (A6) ----------
    def enviar_audio_formato(self, taxa, canais, codec="OPUS"):
        if self.estado != "ativa" or "audio" not in self.permissoes:
            return []
        self._audio_formato = {"taxa": taxa, "canais": canais,
                               "codec": codec}
        return [self._emitir({"tipo": "audio_formato", "taxa": taxa,
                              "canais": canais, "codec": codec})]

    def enviar_audio(self, quadro_audio):
        if self.estado != "ativa" or "audio" not in self.permissoes:
            return []
        msg = {"tipo": "audio"}
        msg.update(quadro_audio or {})
        msg["tipo"] = "audio"
        return [self._emitir(msg)]

    def enviar_cursor_forma(self, forma):
        if self.estado != "ativa":
            return []
        msg = {"tipo": "cursor_forma"}
        msg.update(forma or {})
        msg["tipo"] = "cursor_forma"
        return [self._emitir(msg)]

    def enviar_cursor_posicao(self, x, y, monitor=None):
        if self.estado != "ativa":
            return []
        msg = {"tipo": "cursor_posicao", "x": x, "y": y}
        if monitor is not None:
            msg["monitor"] = monitor
        return [self._emitir(msg)]

    def enviar_clipboard(self, conteudo):
        if self.estado != "ativa" \
                or "clipboard" not in self.permissoes:
            return []
        return [self._emitir({"tipo": "clipboard",
                              "conteudo": conteudo})]

    def enviar_chat(self, texto, remetente=None):
        if self.estado != "ativa":
            return []
        msg = {"tipo": "chat", "texto": texto}
        if remetente is not None:
            msg["remetente"] = remetente
        return [self._emitir(msg)]

    # ---------- sessão ativa ----------
    def _tratar_ativa(self, msg):
        tipo = (msg or {}).get("tipo")
        if tipo == "encerrar":
            return self._encerrar("pedido_do_par")
        if tipo == "test_delay":
            return [self._emitir({
                "tipo": "test_delay_resposta",
                "carimbo": msg.get("carimbo"),
                "recebido_em": self.config.relogio()})]
        if tipo == "test_delay_eco":
            enviado_em = self._sondas_pendentes.pop(
                msg.get("carimbo"), None)
            if enviado_em is not None:
                self.ultimo_atraso_ms = round(
                    (self.config.relogio() - enviado_em) * 1000.0, 3)
            return []
        if tipo == "refresh":
            # A3: força keyframe no gancho registado, sem derrubar.
            self.refresh_pedidos += 1
            self._disparar_pedir_chave()
            return []
        if tipo == "video_recebido":
            # A2: ack por quadro — o host só avança com o consumo.
            self.acks_recebidos += 1
            self.ultimo_ack = {"seq": msg.get("seq"),
                               "monitor": msg.get("monitor"),
                               "em": self.config.relogio()}
            return []
        if tipo == "assinar":
            servico = msg.get("servico")
            if servico not in SERVICOS:
                return self._erro("servico_desconhecido")
            self.servicos.add(servico)
            return [self._emitir({"tipo": "assinatura_ok",
                                  "servico": servico})]
        if tipo == "cancelar_assinatura":
            self.servicos.discard(msg.get("servico"))
            return [self._emitir({"tipo": "assinatura_cancelada",
                                  "servico": msg.get("servico")})]
        if tipo == "trocar_monitor":
            return self._trocar_monitor(msg)
        if tipo == "entrada":
            if "teclado" not in self.permissoes:
                return self._erro("sem_permissao_teclado")
            if self.servidor.ao_receber_entrada:
                self.servidor.ao_receber_entrada(self, msg)
            return [self._emitir({"tipo": "entrada_ok"})]
        if tipo == "clipboard":
            if "clipboard" not in self.permissoes:
                return self._erro("sem_permissao_clipboard")
            if self.servidor.ao_receber_clipboard:
                self.servidor.ao_receber_clipboard(self, msg)
            return [self._emitir({"tipo": "clipboard_ok"})]
        if tipo == "arquivo":
            if "arquivo" not in self.permissoes:
                return self._erro("sem_permissao_arquivo")
            return [self._emitir({"tipo": "arquivo_ok"})]
        return self._erro("tipo_desconhecido")

    def _trocar_monitor(self, msg):
        indice = msg.get("indice")
        for m in self.config.monitores:
            if m.get("indice") == indice:
                self.monitor_atual = indice
                return [self._emitir({
                    "tipo": "exibicao_alterada", "monitor": m})]
        return self._erro("monitor_invalido")

    def receber_quadro(self, quadro):
        """Entrega um quadro de vídeo se a sessão quer esse monitor."""
        if self.estado != "ativa" or "video" not in self.servicos:
            return False
        if quadro.get("monitor", 0) != self.monitor_atual:
            return False
        self.quadros_recebidos += 1
        self._emitir({"tipo": "quadro", "quadro": quadro})
        return True

    def _encerrar(self, motivo):
        if self.estado == "encerrada":
            return []
        self.estado = "encerrada"
        self.servicos.clear()
        self._pendente = None
        self._pendente_2fa = None
        self.servidor.auditar("sessao_encerrada", sessao=self.id,
                              motivo=motivo)
        self.servidor._remover(self)
        return [self._emitir({"tipo": "encerrada", "motivo": motivo})]

    def visao_cm(self):
        """O que o gerenciador de conexões pode mostrar (sem segredos)."""
        return {"sessao": self.id, "nome": self.nome_par,
                "sistema": self.sistema_par, "estado": self.estado,
                "permissoes": list(self.permissoes),
                "permissoes_teto": list(
                    self._pendente["permissoes"]
                    if self.estado == "aguardando_aprovacao"
                    and self._pendente else self.permissoes_teto),
                "codec": self.codec, "monitor": self.monitor_atual,
                "ultimo_atraso_ms": self.ultimo_atraso_ms,
                "acks_recebidos": self.acks_recebidos,
                "descartes_saida": self.descartes_saida,
                "desde": self.criada_em}


class ServidorSessao:
    """Orquestra as conexões atendidas e os serviços por conexão."""

    def __init__(self, config=None, ao_receber_entrada=None,
                 ao_receber_clipboard=None):
        self.config = config or ConfigSessao()
        self.freio = FreioLogin(self.config)
        self.sessoes = []
        self.auditoria = []  # linhas simples, sem senha nem prova
        self.ao_receber_entrada = ao_receber_entrada
        self.ao_receber_clipboard = ao_receber_clipboard
        self._pedir_chave = None  # gancho de chave pras sessões (A3)

    def registrar_pedir_chave(self, callable_chave):
        """Gancho de chave server-wide: vale pras sessões atuais e
        pras próximas (cada sessão pode ter o seu por cima deste)."""
        self._pedir_chave = callable_chave
        for sessao in self.sessoes:
            if sessao._pedir_chave is None:
                sessao._pedir_chave = callable_chave
        return callable_chave

    def auditar(self, evento, **campos):
        linha = {"evento": evento, "em": self.config.relogio()}
        linha.update(campos)
        self.auditoria.append(linha)

    def nova_sessao(self, endereco=None):
        ativas = [s for s in self.sessoes if s.estado != "encerrada"]
        if len(ativas) >= self.config.max_sessoes:
            return None
        sessao = Sessao(self, endereco)
        self.sessoes.append(sessao)
        self.auditar("conexao_aceita", sessao=sessao.id)
        return sessao

    def _remover(self, sessao):
        if sessao in self.sessoes:
            self.sessoes.remove(sessao)

    def publicar_quadro(self, quadro):
        """Distribui um quadro pras sessões ativas inscritas nele."""
        return sum(1 for s in list(self.sessoes)
                   if s.receber_quadro(quadro))

    def listar_cm(self):
        return [s.visao_cm() for s in self.sessoes]

    def encerrar_todas(self, motivo="servidor_parando"):
        for s in list(self.sessoes):
            s._encerrar(motivo)
