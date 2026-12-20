#!/usr/bin/env python3
"""Virtux Desk — cliente de sessão (o lado controlador, recriado).

Código novo e original, em Python puro (biblioteca padrão), escrito a
partir das especificações branding/ESPEC-RECRIACAO-01-arquitetura.md
(§3.1 e §5), ESPEC-RECRIACAO-02-protocolo.md (§5.2) e
ESPEC-RECRIACAO-03-sessao-midia.md (§3, §7 e §8). É a contraparte do
servidor de sessão recriado (recriacao/servidor/vd_servidor_sessao.py):
fala o mesmo protocolo interno da recriação, com mensagens em dict.
Não é compatível com o protocolo original de propósito.

O que este módulo faz:

- conduz a máquina de estados do controlador:
  ocioso -> aguardando_desafio -> aguardando_login
  -> (aguardando_aprovacao) -> ativa -> encerrada;
- responde ao desafio sem trafegar a senha: monta a prova da
  ESPEC-RECRIACAO-02 §6.4 — SHA256(SHA256(senha+sal) || desafio),
  sempre sobre digests BRUTOS concatenados, sem separadores (a
  prova viaja em hex só como codificação de transporte do JSON);
  senha e prova nunca entram no histórico público da sessão;
- senha errada NÃO derruba a sessão: o erro de login fica exposto em
  ultimo_erro e a máquina volta a aguardar um desafio novo na mesma
  conexão, pronta pra outra prova;
- na sessão ativa roteia áudio (formato antes do quadro, via
  TocadorAudioCliente), cursor (forma/posição pro CursorRemoto, com
  posição latest-wins), clipboard recebido e chat pros callbacks
  registráveis; quadro recebido gera o ack video_recebido, um por
  quadro; permissoes_atualizadas muda a grade local na hora;
- refresh de vídeo sob demanda: quando o decodificador ligado marca
  que precisa de chave (delta órfão ou buraco), pede `refresh` ao
  host, com coalescência (um pedido pendente atende a todos);
- silêncio: verificar_prazos() encerra a sessão ativa depois de
  30 s sem mensagem válida do par (chamado pelos laços TCP);
- espera a aprovação local do outro lado quando o servidor anuncia
  login_pendente, sem tentar de novo por conta própria;
- ao receber login_ok, confere se o codec devolvido está entre os que
  este cliente decodifica de verdade e guarda permissões efetivas,
  plataforma e monitores do par (o monitor atual começa no primeiro
  monitor anunciado);
- respeita as permissões efetivas no próprio lado: sem a permissão
  correspondente, entrada, clipboard e arquivo nem saem daqui;
- assina e cancela serviços (vídeo, áudio, entrada, clipboard,
  exibição, arquivo, terminal, cursor) e só aceita quadro de vídeo
  quando o serviço de vídeo está assinado e o quadro é do monitor
  atual — quadro de outro monitor é contado como ignorado, não
  entregue pra tela;
- mede o atraso com test_delay: guarda o carimbo enviado e, na
  resposta, devolve o tempo de ida e volta pelo relógio injetável;
- troca de monitor só pra índice anunciado pelo par; pedido fora da
  lista nem é enviado;
- encerra dos dois lados: pedido local emite o encerramento, e
  encerrada/erro do par fecham a máquina de estados sem reabrir.

O que ele NÃO faz: não abre transporte (direto, relay ou LAN é outra
frente), não decodifica vídeo de verdade (o decodificador é injetável
e o padrão só conta os quadros) e não cifra o canal — a cifragem de
ponta a ponta é frente do transporte.

Uso como biblioteca (o transporte envia o que sai e entrega o que
chega em tratar()):
    cliente = ClienteSessao(ConfigCliente(senha="..."))
    saida = cliente.iniciar()
    for msg in respostas_do_par:
        saida += cliente.tratar(msg)
"""

import hashlib
import importlib.util
import pathlib
import time

CODECS_DECODIFICAR_PADRAO = ("VP9", "VP8", "AV1", "H264", "H265")

LIMITE_SILENCIO_S = 30.0

_AQUI = pathlib.Path(__file__).resolve().parent


def _carregar(nome, caminho):
    try:
        return __import__(nome)
    except ImportError:
        pass
    if caminho.is_file():
        spec = importlib.util.spec_from_file_location(nome, caminho)
        modulo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modulo)
        return modulo
    return None

SERVICOS = ("video", "audio", "entrada", "clipboard", "exibicao",
            "arquivo", "terminal", "cursor")

# Permissão que cada tipo de pedido exige, nas permissões efetivas.
PERMISSAO_DO_PEDIDO = {"entrada": "teclado", "clipboard": "clipboard",
                       "arquivo": "arquivo"}


def hash_senha(senha, sal=""):
    """Digest BRUTO (bytes) de SHA256(senha+sal), sem separador.

    Com sal, é o h1 da ESPEC-RECRIACAO-02 §6.4; sem sal, é o resumo
    da senha sozinha. Devolve bytes, nunca hex: quem concatena
    digest com desafio trabalha sobre os bytes crus."""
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
    """Prova do login (§6.4): SHA256(SHA256(segredo+sal) || desafio).

    Os dois SHA256 trabalham sobre digests BRUTOS concatenados,
    sem separador nenhum. `segredo` é a senha em texto; por
    compatibilidade, um digest bruto/hex de senha_hash também é
    aceito e entra como os bytes do segredo. O retorno é o hex da
    prova de 32 bytes, só como codificação de transporte."""
    h1 = hashlib.sha256(
        _segredo_bytes(segredo) + (sal or "").encode("utf-8")).digest()
    prova = hashlib.sha256(h1 + (desafio or "").encode("utf-8")).digest()
    return prova.hex()


class ConfigCliente:
    def __init__(self, senha=None, senha_hash=None, nome=None,
                 sistema=None, decodifica=None, prefere_codec="VP9",
                 quer_i444=False, permissoes=None,
                 timeout_resposta=30.0, relogio=None,
                 ao_receber_quadro=None, codigo_2fa=None,
                 decodificador=None, tocador_audio=None, cursor=None,
                 ao_audio=None, ao_cursor=None, ao_clipboard=None,
                 ao_chat=None, silencio_limite=LIMITE_SILENCIO_S):
        if senha is not None and senha_hash is not None:
            raise ValueError("informe senha ou senha_hash, nao os dois")
        # A prova do §6.4 é SHA256(senha+sal): com sal que só chega
        # no desafio, quem só guarda o hash da senha não consegue
        # montar a prova. Por isso a senha fica guardada (nunca no
        # histórico nem na visão); senha_hash sozinho segue aceito
        # como segredo equivalente legado.
        self.senha = senha
        self.senha_hash = (senha_hash if senha_hash is not None
                           else hash_senha(senha) if senha is not None
                           else None)
        self.decodificador = decodificador
        self.tocador_audio = tocador_audio
        self.cursor = cursor
        self.ao_audio = ao_audio
        self.ao_cursor = ao_cursor
        self.ao_clipboard = ao_clipboard
        self.ao_chat = ao_chat
        self.silencio_limite = float(silencio_limite)
        self.nome = nome
        self.sistema = sistema
        self.decodifica = list(decodifica if decodifica is not None
                               else CODECS_DECODIFICAR_PADRAO)
        self.prefere_codec = prefere_codec
        self.quer_i444 = bool(quer_i444)
        self.permissoes = list(permissoes) if permissoes is not None else None
        self.timeout_resposta = timeout_resposta
        self.relogio = relogio or time.monotonic
        # ao_receber_quadro(quadro) -> None; padrão só conta.
        self.ao_receber_quadro = ao_receber_quadro
        # codigo_2fa: texto do codigo ou callable() -> texto. O codigo
        # nunca entra no historico nem na visao local.
        self.codigo_2fa = codigo_2fa


class ClienteSessao:
    """Uma sessão do controlador: estados, permissões e serviços."""

    def __init__(self, config=None):
        self.config = config or ConfigCliente()
        self.estado = "ocioso"
        self.sessao_id = None
        self.codec = None
        self.chroma = None
        self.permissoes = []
        self.par_info = None
        self.monitores = []
        self.monitor_atual = None
        self.servicos = set()
        self.quadros_recebidos = 0
        self.quadros_ignorados = 0
        self.ultimo_atraso = None
        self.ultimo_erro = None
        self.motivo_fim = None
        self.historico = []  # eventos simples, sem senha nem prova
        self._criada_em = self.config.relogio()
        self._esperando_desde = None
        self._testes_pendentes = {}  # carimbo -> instante enviado
        self._ultima_msg_em = self._criada_em
        self.ultimo_last_delay_ms = None  # last_delay devolvido pelo host
        self.motivo_encerramento = None  # motivo bruto vindo do par
        self.acks_enviados = 0
        self.refresh_pedidos = 0
        self.audio_recebidos = 0
        self.audio_sem_formato = 0
        self.chat_recebidos = 0
        self.clipboard_recebidos = 0
        self._refresh_pendente = False
        self._refresh_saida = []
        self.login_falhou = False      # última prova foi recusada
        self._desafio_pendente = None  # desafio guardado pra retentar
        self._tentar_pendente = False  # intenção de retentar já dada
        self._audio_formato = None
        self._audio = self.config.tocador_audio
        self._cursor = self.config.cursor
        self._cursor_seq_local = 0
        self._cb_audio = self.config.ao_audio
        self._cb_cursor = self.config.ao_cursor
        self._cb_clipboard = self.config.ao_clipboard
        self._cb_chat = self.config.ao_chat
        self.decodificador = None
        if self.config.decodificador is not None:
            self.anexar_decodificador(self.config.decodificador)

    # ---------- mídia ligada (decodificador/áudio/cursor) ----------
    def anexar_decodificador(self, decodificador):
        """Liga o DecodificadorCliente: chave faltando vira refresh."""
        self.decodificador = decodificador
        if decodificador is not None:
            decodificador.ao_precisar_chave = self._ao_precisar_chave
            if self.config.ao_receber_quadro is None:
                self.config.ao_receber_quadro = \
                    decodificador.como_callback()
        return decodificador

    def registrar_ao_audio(self, callback):
        self._cb_audio = callback
        if self._audio is not None:
            self._audio._ao_entregar = callback

    def registrar_ao_cursor(self, callback):
        self._cb_cursor = callback

    def registrar_ao_clipboard(self, callback):
        self._cb_clipboard = callback

    def registrar_ao_chat(self, callback):
        self._cb_chat = callback

    @property
    def cursor_remoto(self):
        if self._cursor is None:
            modulo = _carregar("vd_cliente_cursor",
                               _AQUI / "vd_cliente_cursor.py")
            if modulo is not None:
                self._cursor = modulo.CursorRemoto()
        return self._cursor

    def _tocador_audio(self):
        if self._audio is None:
            modulo = _carregar("vd_cliente_audio",
                               _AQUI / "vd_cliente_audio.py")
            if modulo is None:
                return None
            codec = (self._audio_formato or {}).get("codec") or "OPUS"
            if codec not in modulo.CODECS_AUDIO:
                codec = "OPUS"
            self._audio = modulo.TocadorAudioCliente(
                codec=codec, ao_entregar=self._cb_audio)
        return self._audio

    def _ao_precisar_chave(self):
        """Callback do decodificador: pede refresh, com coalescência."""
        if self.estado != "ativa" or self._refresh_pendente:
            return
        self._refresh_pendente = True
        self.refresh_pedidos += 1
        self._refresh_saida = [{"tipo": "refresh"}]

    # ---------- prazos: test_delay do host e silêncio ----------
    def verificar_prazos(self):
        """Encerra por silêncio (30 s sem mensagem válida, na ativa).

        Devolve True se encerrou agora. Chamado pelos laços TCP."""
        if self.estado != "ativa":
            return False
        if (self.config.relogio() - self._ultima_msg_em
                >= self.config.silencio_limite):
            self._fechar("silencio_timeout")
            return True
        return False

    # ---------- apoio ----------
    def _registrar(self, evento, **campos):
        linha = {"evento": evento, "em": self.config.relogio()}
        linha.update(campos)
        self.historico.append(linha)

    def _falhar(self, motivo):
        self.ultimo_erro = motivo
        self._registrar("erro", motivo=motivo)
        return []

    def expirada(self):
        """Verdade se uma espera (desafio/login) passou do prazo."""
        if self.estado not in ("aguardando_desafio", "aguardando_login",
                              "aguardando_2fa", "aguardando_aprovacao"):
            return False
        if self._esperando_desde is None:
            return False
        return (self.config.relogio() - self._esperando_desde
                > self.config.timeout_resposta)

    # ---------- abertura ----------
    def iniciar(self):
        if self.estado != "ocioso":
            return self._falhar("sessao_ja_iniciada")
        self.estado = "aguardando_desafio"
        self._esperando_desde = self.config.relogio()
        self._registrar("iniciar")
        return [{"tipo": "iniciar", "nome": self.config.nome}]

    def tratar(self, msg):
        tipo = (msg or {}).get("tipo")
        if isinstance(msg, dict) and tipo:
            self._ultima_msg_em = self.config.relogio()
        if self.estado == "encerrada":
            return self._falhar("sessao_encerrada")
        if tipo == "encerrada":
            self.motivo_encerramento = msg.get("motivo")
            return self._fechar(msg.get("motivo") or "par_encerrou")
        if tipo == "erro":
            motivo = msg.get("motivo") or "erro_do_par"
            if self.estado in ("aguardando_desafio", "aguardando_login",
                               "aguardando_2fa", "aguardando_aprovacao"):
                return self._fechar(motivo)
            return self._falhar(motivo)
        if self.estado == "aguardando_desafio":
            if tipo == "desafio":
                return self._responder_desafio(msg)
            return self._falhar("desafio_esperado")
        if self.estado in ("aguardando_login", "aguardando_2fa",
                           "aguardando_aprovacao"):
            if tipo == "login_2fa":
                return self._responder_2fa()
            if tipo == "login_pendente":
                self.estado = "aguardando_aprovacao"
                self._esperando_desde = self.config.relogio()
                self._registrar("aguardando_aprovacao")
                return []
            if tipo == "login_ok":
                return self._ativar(msg)
            if tipo == "login_recusado":
                if msg.get("tentar_de_novo"):
                    # Senha errada não derruba: expõe o erro e volta
                    # a aguardar o desafio novo, na mesma conexão.
                    # Não reenvia a mesma prova sozinho: a próxima
                    # prova só sai por tentar_login_de_novo() — é o
                    # que para o ciclo de reconexão com senha velha
                    # (A8.6) e deixa o usuário trocar a senha.
                    self.ultimo_erro = (msg.get("motivo")
                                        or "login_recusado")
                    self.login_falhou = True
                    self.estado = "aguardando_desafio"
                    self._esperando_desde = self.config.relogio()
                    self._registrar("login_recusado_tentar_de_novo",
                                    motivo=self.ultimo_erro)
                    return []
                return self._fechar(msg.get("motivo")
                                    or "login_recusado")
            return self._falhar("login_esperado")
        if self.estado == "ativa":
            return self._tratar_ativa(msg)
        return self._falhar("sessao_nao_iniciada")

    def tentar_login_de_novo(self, senha=None):
        """Nova prova na MESMA conexão, após uma recusa (item 2/A8).

        Se uma senha nova for passada, ela substitui a guardada.
        Sem desafio pendente, não faz nada."""
        if senha is not None:
            self.config.senha = senha
            self.config.senha_hash = hash_senha(senha)
        if self.estado != "aguardando_desafio":
            return []
        if self._desafio_pendente is None:
            # O desafio novo ainda não chegou: registra a intenção
            # e a prova sai sozinha quando ele chegar.
            if self.login_falhou:
                self._tentar_pendente = True
            return []
        desafio, self._desafio_pendente = self._desafio_pendente, None
        self.login_falhou = False
        return self._responder_desafio(desafio)

    def _responder_desafio(self, msg):
        if self.login_falhou:
            if self._tentar_pendente:
                # Intenção de retentar já registrada: responde já.
                self._tentar_pendente = False
                self.login_falhou = False
            else:
                # Desafio novo depois de recusa: guarda e espera a
                # decisão de tentar de novo, sem reenviar prova
                # velha sozinho.
                self._desafio_pendente = msg
                return []
        cfg = self.config
        segredo = cfg.senha if cfg.senha is not None else cfg.senha_hash
        if msg.get("exige_senha") and segredo is None:
            return self._fechar("senha_nao_informada")
        prova = (gerar_prova(segredo, msg.get("sal") or "",
                             msg.get("desafio") or "")
                 if msg.get("exige_senha") else "")
        self.estado = "aguardando_login"
        self._esperando_desde = cfg.relogio()
        self._registrar("login_enviado")
        return [{"tipo": "login", "nome": cfg.nome,
                 "sistema": cfg.sistema, "prova": prova,
                 "decodifica": list(cfg.decodifica),
                 "prefere_codec": cfg.prefere_codec,
                 "quer_i444": cfg.quer_i444,
                 "permissoes": (list(cfg.permissoes)
                                if cfg.permissoes is not None else None)}]

    def _responder_2fa(self):
        fonte = self.config.codigo_2fa
        codigo = fonte() if callable(fonte) else fonte
        codigo = str(codigo or "").strip()
        if not codigo:
            return self._fechar("codigo_2fa_nao_informado")
        self.estado = "aguardando_2fa"
        self._esperando_desde = self.config.relogio()
        self._registrar("codigo_2fa_enviado")
        return [{"tipo": "codigo_2fa", "codigo": codigo}]

    def _ativar(self, msg):
        codec = msg.get("codec")
        if codec not in self.config.decodifica:
            return self._fechar("codec_nao_decodificavel")
        self.login_falhou = False
        self._desafio_pendente = None
        self.sessao_id = msg.get("sessao")
        self.codec = codec
        self.chroma = msg.get("chroma")
        self.permissoes = list(msg.get("permissoes") or [])
        self.par_info = msg.get("par_info") or {}
        self.monitores = list(self.par_info.get("monitores") or [])
        self.monitor_atual = (self.monitores[0].get("indice", 0)
                              if self.monitores else 0)
        self.estado = "ativa"
        self._esperando_desde = None
        self._registrar("sessao_ativa", codec=codec)
        return []

    def _fechar(self, motivo):
        self.estado = "encerrada"
        self.motivo_fim = motivo
        if self.motivo_encerramento is None:
            self.motivo_encerramento = motivo
        self.servicos.clear()
        self._testes_pendentes.clear()
        self._registrar("sessao_encerrada", motivo=motivo)
        return []

    def encerrar(self):
        """Pedido local de encerramento; devolve a mensagem pro par."""
        if self.estado == "encerrada":
            return []
        self._fechar("pedido_local")
        return [{"tipo": "encerrar"}]

    # ---------- sessão ativa: chegadas ----------
    def _tratar_ativa(self, msg):
        tipo = (msg or {}).get("tipo")
        if tipo == "quadro":
            return self._receber_quadro(msg.get("quadro") or {})
        if tipo == "test_delay":
            # Sonda iniciada pelo HOST (A1): ecoa com o mesmo
            # carimbo, sem inventar RTT; quem mede é o host. O
            # last_delay que ele devolve fica guardado pra visão/QoS.
            if msg.get("last_delay") is not None:
                self.ultimo_last_delay_ms = msg.get("last_delay")
            self._registrar("test_delay_eco",
                            carimbo=msg.get("carimbo"))
            return [{"tipo": "test_delay_eco",
                     "carimbo": msg.get("carimbo")}]
        if tipo == "test_delay_resposta":
            return self._receber_test_delay(msg)
        if tipo == "permissoes_atualizadas":
            # A7: a grade nova vale na hora, na origem (os enviar_*
            # já conferem self.permissoes) e na visão local.
            self.permissoes = list(msg.get("permissoes") or [])
            self._registrar("permissoes_atualizadas",
                            permissoes=list(self.permissoes))
            return []
        if tipo == "audio_formato":
            return self._receber_audio_formato(msg)
        if tipo == "audio":
            return self._receber_audio(msg)
        if tipo in ("cursor_forma", "cursor_posicao", "cursor_id",
                    "cursor_usar", "cursor_visivel"):
            return self._receber_cursor(msg)
        if tipo == "clipboard":
            self.clipboard_recebidos += 1
            self._registrar("clipboard_recebido")
            if self._cb_clipboard:
                self._cb_clipboard(msg.get("conteudo"))
            return []
        if tipo == "chat":
            self.chat_recebidos += 1
            self._registrar("chat_recebido")
            if self._cb_chat:
                self._cb_chat(msg)
            return []
        if tipo == "exibicao_alterada":
            monitor = msg.get("monitor") or {}
            if any(m.get("indice") == monitor.get("indice")
                   for m in self.monitores):
                self.monitor_atual = monitor.get("indice")
                self._registrar("monitor_alterado",
                                monitor=self.monitor_atual)
            return []
        if tipo in ("assinatura_ok", "assinatura_cancelada",
                    "entrada_ok", "clipboard_ok", "arquivo_ok"):
            self._registrar("confirmacao", tipo=tipo)
            return []
        return self._falhar("tipo_desconhecido")

    def _receber_quadro(self, quadro):
        # A2: um ack video_recebido por quadro que chega, consumido
        # ou não — é ele que libera o host a avançar.
        self.acks_enviados += 1
        saida = [{"tipo": "video_recebido",
                  "seq": quadro.get("seq"),
                  "monitor": quadro.get("monitor", 0)}]
        if quadro.get("chave"):
            self._refresh_pendente = False
        if "video" not in self.servicos:
            self.quadros_ignorados += 1
            return saida
        if quadro.get("monitor", 0) != self.monitor_atual:
            self.quadros_ignorados += 1
            return saida
        self.quadros_recebidos += 1
        if self.config.ao_receber_quadro:
            self.config.ao_receber_quadro(quadro)
        if self._refresh_saida:
            saida += self._refresh_saida
            self._refresh_saida = []
        return saida

    # ---------- sessão ativa: áudio/cursor (A6) ----------
    def _receber_audio_formato(self, msg):
        # AudioFormat precede AudioFrame: arma o tocador com a taxa/
        # canais anunciados; quadro sem formato nunca é adivinhado.
        self._audio_formato = {
            "taxa": msg.get("taxa"), "canais": msg.get("canais"),
            "codec": msg.get("codec") or "OPUS"}
        tocador = self._tocador_audio()
        if tocador is not None and self._cb_audio is not None:
            tocador._ao_entregar = self._cb_audio
        self._registrar("audio_formato", **self._audio_formato)
        return []

    def _receber_audio(self, msg):
        if self._audio_formato is None:
            self.audio_sem_formato += 1
            return []
        tocador = self._tocador_audio()
        if tocador is None:
            self.audio_sem_formato += 1
            return []
        pacote = dict(msg)
        pacote.setdefault("taxa", self._audio_formato["taxa"])
        pacote.setdefault("canais", self._audio_formato["canais"])
        pacote.setdefault("codec", self._audio_formato["codec"])
        resultado = tocador.processar(pacote)
        if resultado.get("ok"):
            self.audio_recebidos += 1
        return []

    def _receber_cursor(self, msg):
        cursor = self.cursor_remoto
        if cursor is None:
            return self._falhar("cursor_indisponivel")
        pacote = dict(msg)
        if pacote.get("tipo") == "cursor_id":
            pacote = {"tipo": "cursor_usar", "id": pacote.get("id")}
        if pacote.get("tipo") == "cursor_posicao":
            # Latest-wins (A6.4): o módulo exige sequência crescente;
            # o adaptador gera a sequência local, então posição
            # repetida/perdida nunca trava nem é descartada por ordem.
            self._cursor_seq_local += 1
            pacote["sequencia"] = self._cursor_seq_local
        resultado = cursor.tratar(pacote)
        if resultado.get("ok") and self._cb_cursor:
            self._cb_cursor(resultado)
        return []

    def _receber_test_delay(self, msg):
        carimbo = msg.get("carimbo")
        enviado_em = self._testes_pendentes.pop(carimbo, None)
        if enviado_em is None:
            return self._falhar("test_delay_sem_pedido")
        self.ultimo_atraso = self.config.relogio() - enviado_em
        self._registrar("test_delay", atraso=self.ultimo_atraso)
        return []

    # ---------- sessão ativa: pedidos ----------
    def _exigir_ativa(self):
        return self.estado == "ativa"

    def assinar(self, servico):
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return []
        if servico not in SERVICOS:
            self._falhar("servico_desconhecido")
            return []
        self.servicos.add(servico)
        return [{"tipo": "assinar", "servico": servico}]

    def cancelar_assinatura(self, servico):
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return []
        self.servicos.discard(servico)
        return [{"tipo": "cancelar_assinatura", "servico": servico}]

    def trocar_monitor(self, indice):
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return []
        if not any(m.get("indice") == indice for m in self.monitores):
            self._falhar("monitor_invalido")
            return []
        return [{"tipo": "trocar_monitor", "indice": indice}]

    def test_delay(self):
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return []
        carimbo = self.config.relogio()
        self._testes_pendentes[carimbo] = carimbo
        return [{"tipo": "test_delay", "carimbo": carimbo}]

    def _pedido_com_permissao(self, tipo, campos):
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return []
        permissao = PERMISSAO_DO_PEDIDO[tipo]
        if permissao not in self.permissoes:
            self._falhar(f"sem_permissao_{permissao}")
            return []
        msg = {"tipo": tipo}
        msg.update(campos)
        return [msg]

    def enviar_entrada(self, evento):
        return self._pedido_com_permissao("entrada",
                                          {"evento": evento})

    def enviar_clipboard(self, conteudo):
        return self._pedido_com_permissao("clipboard",
                                          {"conteudo": conteudo})

    def enviar_arquivo(self, acao):
        return self._pedido_com_permissao("arquivo", {"acao": acao})

    def visao_local(self):
        """Resumo seguro da sessão pra interface (sem senha nem prova)."""
        return {"sessao": self.sessao_id, "estado": self.estado,
                "codec": self.codec, "chroma": self.chroma,
                "permissoes": list(self.permissoes),
                "monitor": self.monitor_atual,
                "servicos": sorted(self.servicos),
                "quadros_recebidos": self.quadros_recebidos,
                "quadros_ignorados": self.quadros_ignorados,
                "ultimo_atraso": self.ultimo_atraso,
                "ultimo_last_delay_ms": self.ultimo_last_delay_ms,
                "ultimo_erro": self.ultimo_erro,
                "motivo_encerramento": self.motivo_encerramento,
                "acks_enviados": self.acks_enviados}
