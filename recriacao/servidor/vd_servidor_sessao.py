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
- autentica sem receber a senha: emite sal + desafio e confere a prova
  sha256(sal + desafio + hash_da_senha); a senha e a prova nunca entram
  no log de auditoria;
- freio de tentativas: depois de N provas erradas na janela, o endereço
  fica bloqueado por um tempo (o papel do login_failure_check estudado);
- aprovação local opcional: quando ligada, mesmo com a prova certa a
  sessão só ativa quando quem está no aparelho aprova (aprovar/recusar
  são chamadas de quem opera o aparelho, não mensagens do controlador);
- negocia o codec por interseção (o que o host codifica x o que o
  controlador decodifica), honrando a preferência do controlador e
  caindo pra VP9 software quando o escolhido falha ao ser criado;
- com vários espectadores, a negociação passa pela eleição
  compartilhada (ESPEC-03 §3, vd_servidor_codec_eleicao.py): o codec
  de um login novo tem que ser decodificável por todos os ativos e
  vale a preferência mais frequente; o voto entra na ativação e sai
  no encerramento. Sem o módulo da eleição, vale a negociação
  individual de antes;
- sessão dedicada de transferência de arquivos (ESPEC-03 §6): o
  login pode pedir "modo": "arquivo" e a sessão já nasce só de
  arquivos — sem negociar codec (não há vídeo), com a permissão
  efetiva reduzida a arquivo e a assinatura de qualquer outro
  serviço recusada (servico_fora_do_modo_arquivo); modo com outro
  valor é recusado no login (modo_invalido) e pedir o modo sem a
  permissão de arquivo é recusado (sem_permissao_arquivo). Sem o
  campo, vale o modo remoto de sempre;
- calcula as permissões efetivas: padrão do host, interseção com o
  pedido, e modo somente-ver zerando tudo que é ação;
- mantém o registro de serviços por conexão (vídeo, áudio, entrada,
  clipboard, exibição, arquivo, terminal) e distribui quadros de vídeo
  só pras conexões ativas inscritas naquele monitor;
- distribui pacotes de áudio do host (ESPEC-03 §3 e §8): o áudio
  viaja em serviço próprio, separado do vídeo, em pacotes curtos
  com sequência própria; publicar_audio() entrega o pacote só pras
  conexões ativas com a permissão de áudio E o serviço de áudio
  assinado, sem misturar com o quadro de vídeo;
- mede atraso com test_delay e troca de monitor validada contra a
  lista anunciada, devolvendo a nova geometria;
- lista as sessões pro gerenciador de conexões (quem está conectado,
  desde quando, com quais permissões) sem expor segredo nenhum;
- grade de permissões editável pelo operador do aparelho (chamada
  local, nunca mensagem do par): em aguardando_aprovacao mexe nas
  permissões pendentes e na ativa vale na hora, sempre dentro do
  teto concedido no login (o que o par não recebeu, o operador não
  cria; o que tirou, pode devolver até o teto).
- clipboard da sessão ligado de verdade (ESPEC-03 §5): com a
  fábrica de clipboard injetada no servidor, as mensagens
  clipboard/clipboard_multi/clipboard_arquivos/
  clipboard_arquivos_limpar do par só valem com a permissão de
  clipboard E o serviço de clipboard assinado, e passam pelo
  SincronizadorClipboard da captura (validação, marcador de dono
  anti-eco e lista de arquivos) antes de tocar no clipboard local;
  o sentido host -> controlador sai por observar_clipboard() /
  anunciar_arquivos_clipboard() (chamadas locais do operador), e o
  fim da sessão esvazia a lista de arquivos do par. Sem a fábrica,
  vale o comportamento antigo: só o tipo clipboard simples, pelo
  callback ao_receber_clipboard.
- transferência de arquivos ligada de verdade (ESPEC-03 §6): com a
  fábrica de arquivos injetada no servidor, as mensagens
  arquivo_inicio/arquivo_bloco/arquivo_confirmacao/
  arquivo_cancelar do par só valem com a permissão de arquivo E o
  serviço de arquivo assinado, e passam pelo GerenciadorArquivos
  do transporte (trabalhos com blocos, confirmação por
  deslocamento, retomada e cancelamento por trabalho); o sentido
  host -> controlador sai por iniciar_envio_arquivo() /
  proximo_bloco_arquivo() / cancelar_arquivo() (chamadas locais do
  operador). Sem a fábrica, os quatro tipos recebem
  arquivos_indisponivel e o tipo simples arquivo segue como antes
  (só a permissão e o arquivo_ok).
- modo de teclado aplicado na entrada (ESPEC-03 §4): a mensagem
  entrada pode trazer modo_teclado (mapa/traduzido/legado); o
  adaptador EntradaSessao guarda o modo da conexão e passa cada
  tecla pela decisão de vd_injecao_teclado antes de injetar —
  antes, o módulo de modos existia sem consumidor na sessão e a
  escolha do controlador nunca valia no host. Modo desconhecido
  recusa o evento (entrada_recusada) sem trocar o modo vigente.
- entrada da sessão ligada de verdade (ESPEC-03 §4): com a fábrica
  de entrada injetada no servidor, as mensagens entrada do par só
  valem com a permissão de teclado E o serviço de entrada assinado,
  e passam pelo adaptador EntradaSessao da captura (forma do fio,
  segredo recusado) até o ServicoEntrada, que sincroniza
  modificadores/travas e injeta — agora também toque e caneta
  (ESPEC-02 §5.2: TouchEvent/PointerDeviceEvent), que antes nem
  tinham tipo no adaptador e eram recusados; tirar o teclado da grade solta as
  teclas na hora, cancelar a assinatura de entrada ou encerrar a
  sessão solta tudo que estava apertado. Sem a fábrica, vale o
  comportamento antigo: só a permissão e o callback
  ao_receber_entrada.
- terminal da sessão ligado de verdade (ESPEC-01 §3.2 e
  ESPEC-02, TerminalAction/TerminalResponse): com a fábrica de
  terminal injetada no servidor, as mensagens terminal_abrir/
  terminal_dados/terminal_redimensionar/terminal_fechar do par só
  valem com a permissão de terminal E o serviço de terminal
  assinado, e passam pelo GerenciadorTerminais do servidor
  (vd_servidor_terminal.py: forma do fio, teto de terminais por
  sessão, campo com cara de segredo recusado antes de tocar no
  processo); a saída do processo sai por passo_terminal() (chamada
  local do laço do host); tirar a permissão, cancelar a assinatura
  ou encerrar a sessão fecha todos os terminais na hora. Sem a
  fábrica, os quatro tipos recebem terminal_indisponivel — não
  havia comportamento antigo de terminal pra preservar.
- chat da sessão ligado de verdade (ESPEC-01 e ESPEC-05 §3.15):
  com a fábrica de chat injetada no servidor, o tipo chat só vale
  com o serviço de chat assinado (o chat não tem permissão própria
  na grade, quem o liga é a assinatura) e passa pela ConversaChat
  do servidor (vd_servidor_chat.py: texto validado, campo com cara
  de segredo recusado, não lidas do operador); o operador responde
  por enviar_chat(). Sem a fábrica, vale o callback
  ao_receber_chat, ou chat_indisponivel sem ele.
- bloqueio da entrada local ligado de verdade (ESPEC-02 §5.2 e
  ESPEC-05 §3.7 item 13): com a fábrica de bloqueio injetada no
  servidor, o tipo bloquear_entrada só vale com a permissão
  bloquear_entrada e passa pelo BloqueioEntradaHost do servidor
  (vd_servidor_bloqueio.py: booleano validado, campo com cara de
  segredo recusado, resposta sempre com o estado real); tirar a
  permissão ou encerrar a sessão desbloqueia na hora, e o operador
  desbloqueia localmente por desbloquear_bloqueio_local(). Sem a
  fábrica, o tipo recebe bloqueio_indisponivel.
- troca de lado ligada de verdade (ESPEC-02 §5.2 e ESPEC-05
  §3.7 item 14): com a fábrica de troca injetada no servidor, o
  tipo trocar_lado só vale com a permissão teclado e passa pela
  TrocaLadoHost do servidor (vd_servidor_troca_lado.py:
  confirmação literal True, versão do par >= mínima, uma única
  sessão ativa daquele par contada pelo núcleo, campo com cara de
  segredo recusado); aceita, a sessão encerra com o motivo
  troca_lado pros papéis reabrirem invertidos. Sem a fábrica, o
  tipo recebe troca_lado_indisponivel.
- atenção segura ligada de verdade (ESPEC-02 §5.2, ESPEC-03 §4 e
  ESPEC-05 §3.9 item 10): com a fábrica de atenção injetada no
  servidor, o tipo ctrl_alt_del só vale com a permissão teclado
  (fora do modo só visualização) e passa pela AtencaoSeguraHost
  do servidor (vd_servidor_atencao.py: suporte só com par Linux
  ou SAS habilitado, backend injetável que entrega a sequência
  pelo sistema — nunca por eventos de tecla —, campo com cara de
  segredo ou desconhecido recusado, resposta só depois que o
  backend aceita). Sem a fábrica, o tipo recebe
  atencao_indisponivel.
- modo privacidade ligado de verdade (ESPEC-01, ESPEC-02 §5.2 e
  ESPEC-05 §3.5/§3.7): com a fábrica de privacidade injetada no
  servidor, o tipo privacidade só vale com a permissão privacidade
  e passa pela PrivacidadeHost do servidor
  (vd_servidor_privacidade.py: booleano validado, campo com cara de
  segredo recusado, plataforma sem implementação suportada recusa
  ligar, resposta sempre com o estado real); tirar a permissão ou
  encerrar a sessão desliga o modo na hora, e o operador desliga
  localmente por desativar_privacidade_local(). Sem a fábrica, o
  tipo recebe privacidade_indisponivel.
- reinício remoto ligado de verdade (ESPEC-02 §5.2 e ESPEC-05
  §3.5/§3.7 item 11): com a fábrica de reinício injetada no
  servidor, o tipo reiniciar só vale com a permissão reiniciar e
  passa pelo ReinicioHost do servidor (vd_servidor_reinicio.py:
  confirmação literal em booleano True, campo com cara de segredo
  recusado, plataforma sem implementação suportada recusa,
  resposta só depois que o backend aceita; aceito uma vez, o
  reinício não se desfaz ao tirar a permissão nem ao encerrar).
  Sem a fábrica, o tipo recebe reinicio_indisponivel.
- elevação de privilégio ligada de verdade (ESPEC-02 §5.2 e
  ESPEC-05 §3.7 item 1/§3.11/§6.5): com a fábrica de elevação
  injetada no servidor, o tipo elevar só vale com a permissão
  teclado e passa pela ElevacaoHost do servidor
  (vd_servidor_elevacao.py: pedido sem credencial nenhuma — quem
  confirma é a pessoa no aparelho, na caixa do sistema —, campo
  com cara de segredo recusado, plataforma sem suporte ou programa
  em modo portátil sem instalação recusa, resposta só depois que
  o backend eleva; elevado uma vez, tirar a permissão ou encerrar
  a sessão não desfaz). Sem a fábrica, o tipo recebe
  elevacao_indisponivel.
- opções de exibição ligadas de verdade (ESPEC-02 §5.2 e ESPEC-03
  §7): com a fábrica de opções injetada no servidor, o tipo opcoes
  passa pela OpcoesSessaoHost do servidor (vd_servidor_opcoes.py:
  qualidade automática/melhor/equilibrada/rápida/personalizada, FPS
  personalizado de 1 a 120, codec preferido e croma I444 só com
  codec que sustenta, campo com cara de segredo recusado, resposta
  só depois que o backend aceita e a escolha entra no QoS como
  espectador pelo pior caso); opções não têm permissão própria na
  grade — são preferência de quem assiste. Sem a fábrica, o tipo
  recebe opcoes_indisponivel.
- resolução do monitor ligada de verdade (ESPEC-02 §5.2 e
  ESPEC-03 §7/§8): com a fábrica de resolução injetada no
  servidor, o tipo resolucao só vale com o serviço de exibição
  assinado e passa pela ResolucaoHost do servidor
  (vd_servidor_resolucao.py: monitor anunciado, faixas e modos
  do backend validados, campo com cara de segredo recusado,
  resposta só depois que o backend aplica, geometria anunciada
  atualizada e restauração da resolução original no fim da
  sessão). Sem a fábrica, o tipo recebe resolucao_indisponivel.
- recaptura de monitores ligada de verdade (ESPEC-02 §5.2
  CaptureDisplays e ESPEC-03 §8): com a fábrica de monitores
  injetada no servidor, o tipo capturar_monitores só vale com o
  serviço de exibição assinado e passa pela MonitoresHost do
  servidor (vd_servidor_monitores.py: backend injetável que
  recaptura a lista atual, lista validada com índice único e
  geometria nas faixas, campo com cara de segredo recusado,
  resposta monitores_estado só depois que o backend devolve a
  lista; a lista anunciada da sessão acompanha a recaptura).
  Sem a fábrica, o tipo recebe monitores_indisponivel.
- caixa de mensagem ligada de verdade (ESPEC-02 §5.2 MessageBox e
  BackNotification): com a fábrica de caixa injetada no servidor,
  o pedido local mostrar_caixa_mensagem() sai pela
  CaixaMensagemHost do servidor (vd_servidor_caixa.py: uma caixa
  por vez, título/texto/botões/ícone validados, resposta só casa
  com a caixa pendente e o botão oferecido) e a volta
  caixa_mensagem_resposta do controlador passa por ela, com a
  confirmação só depois do casamento. Sem a fábrica, o tipo
  recebe caixa_indisponivel.
- chamada de voz ligada de verdade: com a fábrica de voz injetada
  no servidor, o tipo chamada_voz_pedir só vale com a sessão
  ativa, a permissão audio E o serviço de áudio assinado, e passa
  pela ChamadaVozHost do servidor (vd_servidor_voz.py: uma
  chamada por vez, estados aguardando/ativa/recusada/encerrada,
  campo desconhecido ou com cara de segredo recusado sem mudar o
  estado); a decisão da pessoa no aparelho sai pelos pedidos
  locais aceitar_chamada_voz_local() / recusar_chamada_voz_local()
  / encerrar_chamada_voz_local(), o tipo chamada_voz_encerrar do
  controlador passa pelo mesmo módulo e encerrar a sessão encerra
  a chamada. Sem a fábrica, os tipos recebem voz_indisponivel.
  Não é o áudio de reprodução do host: é a conversa entre as duas
  pessoas, e sem aceite não há canal de voz.
- captura de tela ligada de verdade (ESPEC-01 §6): com a fábrica
  de captura de tela injetada no servidor, o tipo
  captura_tela_pedir só vale com a sessão ativa e o serviço de
  vídeo assinado, e passa pela CapturaTelaHost do servidor
  (vd_servidor_captura_tela.py: backend injetável que declara
  suporte, monitor inteiro >= 0, foto validada em dimensões,
  formato png/jpeg e base64 de até 20 MiB, campo desconhecido
  ou com cara de segredo recusado); a resposta captura_tela sai
  só depois que o backend devolve a foto. Sem a fábrica, o tipo
  recebe captura_tela_indisponivel. Não mexe no fluxo contínuo
  de vídeo: é uma foto parada do monitor pedido.
- pastas do host ligadas de verdade (ESPEC-02 §5.2): com a fábrica de pastas injetada, os tipos pasta_listar/pasta_remover/pasta_renomear só valem com a permissão arquivo E o serviço de arquivo assinado e passam pela PastasHost (vd_servidor_pastas.py: caminho relativo sem '..', remover só com confirmar literal True, resposta só após o backend aceitar). Sem a fábrica, pastas_indisponivel.
- impressora remota ligada de verdade (ESPEC-02 §5.2): com a
  fábrica de impressora injetada no servidor, o tipo imprimir só
  vale com a permissão impressora e passa pela ImpressoraHost do
  servidor (vd_servidor_impressora.py: documento só nome, formato
  e cópias validados, impressora pedida precisa estar entre as
  disponíveis do backend, campo com cara de segredo ou
  desconhecido recusado, resposta só depois que o backend aceita;
  aceito uma vez, o trabalho não se desfaz ao tirar a permissão
  nem ao encerrar). Sem a fábrica, o tipo recebe
  impressora_indisponivel.
- display virtual ligado de verdade (ESPEC-03 §2/§7): com a
  fábrica de display injetada no servidor, o tipo display_virtual
  só vale com o serviço de exibição assinado e passa pela
  DisplayHost do servidor (vd_servidor_display.py: finalidades
  headless/extra/privacidade, índice 0 só sem monitor físico, modo
  de tela e teto validados, campo com cara de segredo ou
  desconhecido recusado, resposta só depois que o backend aceita;
  no fim da sessão, o modo quando_precisar desliga o que a sessão
  criou). Display não tem permissão própria na grade — quem o liga
  é o serviço de exibição. Sem a fábrica, o tipo recebe
  display_indisponivel.
- pedido de quadro-chave ligado de verdade (ESPEC-03 §1, §3 e
  §8): o codificador já sabia forçar um quadro-chave
  (pedir_chave()) e o decodificador do controlador já marcava
  precisa_chave ao perder um delta, mas nenhum tipo da sessão
  ligava os dois — o vídeo de quem perdeu um pacote só voltava
  no próximo quadro-chave do intervalo. Com o retorno
  ao_pedir_quadro_chave injetado no servidor, o tipo
  pedir_quadro_chave só vale com o serviço de vídeo assinado,
  valida o monitor (o atual, um anunciado ou "todos" no modo
  ver todos) e campo com cara de segredo, conta o pedido e só
  confirma (quadro_chave_pedido) depois que o retorno aceita;
  assinar o vídeo, trocar de monitor e trocar a fonte também
  solicitam um quadro-chave pelo mesmo retorno, porque
  espectador novo e troca de exibição pedem um quadro completo
  (ESPEC-03 §8). Sem o retorno, o tipo recebe
  quadro_chave_indisponivel e nenhuma solicitação sai.
- gravação automática do host ligada de verdade (ESPEC-03 §1
  passo 5 e §7, ESPEC-02 §5.2): com a fábrica de gravação injetada
  no servidor, a GravacaoHost do servidor (vd_servidor_gravacao.py:
  backend injetável, padrão dry-run honesto que conta pacotes e
  bytes sem escrever arquivo) começa sozinha na ativação quando a
  fábrica a cria com automatica ligada E a permissão gravacao foi
  concedida, grava cada quadro que receber_quadro() aceita
  distribuir (a mesma régua de fonte/monitor), avisa o controlador
  pelo tipo gravacao_host_estado ao começar e ao parar, para na
  hora se a permissão for tirada e fecha com os totais no fim da
  sessão; o operador para e retoma localmente por
  parar_gravacao_local() / retomar_gravacao_local(). Sem a
  fábrica, nenhuma gravação de host acontece.
- cursor da sessão ligado de verdade (ESPEC-03 §3, §4 e §8): com a
  fábrica de cursor injetada no servidor, a CapturaCursorHost da
  captura produz forma/posição/visibilidade em mensagens separadas
  do vídeo e passo_cursor() (chamada local do laço do host) só as
  emite pra sessão ativa com o serviço de cursor assinado — o
  cursor não tem permissão própria na grade, quem o liga é a
  assinatura do serviço. Sem a fábrica, passo_cursor() devolve []
  e nenhuma mensagem de cursor sai.
- áudio do host ligado de verdade (ESPEC-03 §3 e §8): com a
  fábrica de áudio injetada no servidor, a CapturaAudioHost do
  servidor (vd_servidor_audio.py: fonte injetável, codec pela
  fábrica, sequência própria, formato validado) produz o pacote e
  passo_audio() (chamada local do laço do host) só o entrega pra
  sessão ativa com permissão de áudio E o serviço de áudio
  assinado, pelo mesmo receber_audio() de publicar_audio().
  Encerrar a sessão fecha a captura. Sem a fábrica, passo_audio()
  devolve [] e publicar_audio() segue como antes.

O que ele NÃO faz: não captura tela, não codifica vídeo de verdade
(o encoder é injetável e o padrão só registra o codec escolhido), não
injeta entrada por conta própria (quem injeta é o serviço de entrada
atrás da fábrica) e não cifra o canal — a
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
            "arquivo", "terminal", "cursor", "chat", "tunel")

# Tipos de mensagem do serviço de clipboard (ESPEC-03 §5).
TIPOS_CLIPBOARD = ("clipboard", "clipboard_multi", "clipboard_arquivos",
                   "clipboard_arquivos_limpar")

# Tipos de mensagem da transferência de arquivos (ESPEC-03 §6).
TIPOS_ARQUIVO = ("arquivo_inicio", "arquivo_bloco",
                 "arquivo_confirmacao", "arquivo_cancelar")

# Tipos de mensagem do serviço de terminal (ESPEC-01 §3.2, ESPEC-02).
TIPOS_TERMINAL = ("terminal_abrir", "terminal_dados",
                  "terminal_redimensionar", "terminal_fechar")

# Tipos de mensagem do serviço de túnel (ESPEC-01 §3.2/§3.4, ESPEC-02).
TIPOS_TUNEL = ("tunel_abrir", "tunel_dados", "tunel_fechar")

# Tipos de mensagem do serviço de cursor (ESPEC-03 §3, §4 e §8).
TIPOS_CURSOR = ("cursor_forma", "cursor_usar", "cursor_posicao",
                "cursor_visivel")

# Troca da fonte de vídeo (ESPEC-03 §1/§2): o mesmo serviço de
# vídeo aceita monitor ou câmera como fonte ("sessão de câmera").
# O pedido é trocar_fonte_video e a confirmação, fonte_video_alterada.
FONTES_VIDEO = ("monitor", "camera")


def hash_senha(senha):
    """Hash guardado da senha (nunca a senha em si)."""
    return hashlib.sha256(senha.encode("utf-8")).hexdigest()


def gerar_prova(senha_hash, sal, desafio):
    """Prova que o controlador envia: sha256(sal:desafio:hash_da_senha)."""
    base = f"{sal}:{desafio}:{senha_hash}".encode("utf-8")
    return hashlib.sha256(base).hexdigest()


class ConfigSessao:
    def __init__(self, senha_hash=None, exigir_senha=True,
                 exigir_aprovacao=False, exigir_2fa=False,
                 verificar_2fa=None, max_tentativas_2fa=3,
                 somente_ver=False,
                 permissoes_padrao=None, monitores=None, cameras=None,
                 codecs_codificar=None, plataforma="windows",
                 max_sessoes=8, timeout_login=30.0,
                 max_tentativas=5, janela_tentativas=60.0,
                 bloqueio_segundos=60.0, relogio=None, criar_encoder=None):
        self.senha_hash = senha_hash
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
        # Câmeras anunciadas do aparelho (ESPEC-03 §2): cada uma
        # {indice, nome, largura, altura}; sem câmera, lista vazia.
        self.cameras = list(cameras if cameras is not None else [])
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


def _carregar_eleicao_codec():
    """Carrega a eleição compartilhada de codec (módulo irmão).

    Tenta a importação normal e, se o arquivo foi carregado solto,
    carrega pelo caminho ao lado deste. Sem o módulo, devolve None e
    a negociação volta a ser a individual de antes."""
    try:
        from vd_servidor_codec_eleicao import EleicaoCodec
        return EleicaoCodec()
    except Exception:
        pass
    try:
        import importlib.util
        import pathlib
        caminho = pathlib.Path(__file__).with_name(
            "vd_servidor_codec_eleicao.py")
        spec = importlib.util.spec_from_file_location(
            "vd_servidor_codec_eleicao", caminho)
        modulo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modulo)
        return modulo.EleicaoCodec()
    except Exception:
        return None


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
        self.modo = "remoto"
        self.codec = None
        self.chroma = "I420"
        self.monitor_atual = 0
        self.ver_todos = False
        self.fonte_video = "monitor"
        self.camera_atual = None
        self.servicos = set()
        self.quadros_recebidos = 0
        self.pedidos_quadro_chave = 0
        self.pacotes_audio_recebidos = 0
        self.mensagens_cursor_enviadas = 0
        self._sal = None
        self._desafio = None
        self._pendente = None  # dados do login aguardando aprovação
        self._pendente_2fa = None  # dados do login aguardando o codigo
        self._tentativas_2fa = 0
        self.saida = []        # mensagens servidor -> controlador
        # SincronizadorClipboard desta conexão (ou None sem a fábrica
        # do servidor): criado uma vez, dono é o lado controlado.
        self.clipboard = None
        if servidor.fabrica_clipboard is not None:
            try:
                self.clipboard = servidor.fabrica_clipboard(self)
            except Exception:
                self.clipboard = None
                servidor.auditar("clipboard_indisponivel", sessao=self.id)
        # GerenciadorArquivos desta conexão (ou None sem a fábrica
        # do servidor): criado uma vez, trabalhos dos dois sentidos.
        self.arquivos = None
        if servidor.fabrica_arquivos is not None:
            try:
                self.arquivos = servidor.fabrica_arquivos(self)
            except Exception:
                self.arquivos = None
                servidor.auditar("arquivos_indisponivel", sessao=self.id)
        # CapturaCursorHost desta conexão (ou None sem a fábrica do
        # servidor): criada uma vez, lê a fonte do host por passo.
        self.cursor = None
        if servidor.fabrica_cursor is not None:
            try:
                self.cursor = servidor.fabrica_cursor(self)
            except Exception:
                self.cursor = None
                servidor.auditar("cursor_indisponivel", sessao=self.id)
        # CapturaAudioHost desta conexão (ou None sem a fábrica do
        # servidor): criada uma vez, produz os pacotes por passo.
        self.audio_host = None
        self.mensagens_audio_enviadas = 0
        if servidor.fabrica_audio is not None:
            try:
                self.audio_host = servidor.fabrica_audio(self)
            except Exception:
                self.audio_host = None
                servidor.auditar("audio_indisponivel", sessao=self.id)
        # EntradaSessao desta conexão (ou None sem a fábrica do
        # servidor): criada uma vez, injeta pelo ServicoEntrada.
        self.entrada = None
        self.eventos_entrada_aplicados = 0
        if servidor.fabrica_entrada is not None:
            try:
                self.entrada = servidor.fabrica_entrada(self)
            except Exception:
                self.entrada = None
                servidor.auditar("entrada_indisponivel", sessao=self.id)
        # GerenciadorTerminais desta conexão (ou None sem a fábrica
        # do servidor): criado uma vez, terminais desta sessão.
        self.terminal = None
        self.mensagens_terminal_enviadas = 0
        if servidor.fabrica_terminal is not None:
            try:
                self.terminal = servidor.fabrica_terminal(self)
            except Exception:
                self.terminal = None
                servidor.auditar("terminal_indisponivel", sessao=self.id)

        # GerenciadorTuneis desta conexão (ou None sem a fábrica
        # do servidor): criado uma vez, canais desta sessão.
        self.tunel = None
        self.mensagens_tunel_enviadas = 0
        if servidor.fabrica_tunel is not None:
            try:
                self.tunel = servidor.fabrica_tunel(self)
            except Exception:
                self.tunel = None
                servidor.auditar("tunel_indisponivel", sessao=self.id)

        # BloqueioEntradaHost desta conexão (ou None sem a fábrica
        # do servidor): criado uma vez, morre com a sessão.
        self.bloqueio = None
        if servidor.fabrica_bloqueio is not None:
            try:
                self.bloqueio = servidor.fabrica_bloqueio(self)
            except Exception:
                self.bloqueio = None
                servidor.auditar("bloqueio_indisponivel", sessao=self.id)

        # AtencaoSeguraHost desta conexão (ou None sem a fábrica
        # do servidor): criada uma vez, morre com a sessão.
        self.atencao = None
        if servidor.fabrica_atencao is not None:
            try:
                self.atencao = servidor.fabrica_atencao(self)
            except Exception:
                self.atencao = None
                servidor.auditar("atencao_indisponivel",
                                 sessao=self.id)

        # BloqueioTelaHost desta conexão (ou None sem a fábrica
        # do servidor): criada uma vez, morre com a sessão.
        self.bloqueio_tela = None
        if servidor.fabrica_bloqueio_tela is not None:
            try:
                self.bloqueio_tela = servidor.fabrica_bloqueio_tela(self)
            except Exception:
                self.bloqueio_tela = None
                servidor.auditar("bloqueio_tela_indisponivel",
                                 sessao=self.id)

        # SeguirHost desta conexão (ou None sem a fábrica do
        # servidor): criada uma vez, morre com a sessão.
        self.seguir = None
        if servidor.fabrica_seguir is not None:
            try:
                self.seguir = servidor.fabrica_seguir(self)
            except Exception:
                self.seguir = None
                servidor.auditar("seguir_indisponivel",
                                 sessao=self.id)

        # SomHost desta conexão (ou None sem a fábrica do
        # servidor): criada uma vez, morre com a sessão.
        self.som = None
        if servidor.fabrica_som is not None:
            try:
                self.som = servidor.fabrica_som(self)
            except Exception:
                self.som = None
                servidor.auditar("som_indisponivel",
                                 sessao=self.id)

        # MostrarCursorHost desta conexão (ou None sem a fábrica
        # do servidor): criada uma vez, morre com a sessão.
        self.mostrar_cursor = None
        if servidor.fabrica_mostrar_cursor is not None:
            try:
                self.mostrar_cursor = servidor.fabrica_mostrar_cursor(self)
            except Exception:
                self.mostrar_cursor = None
                servidor.auditar("mostrar_cursor_indisponivel",
                                 sessao=self.id)

        # AreaTransferenciaHost desta conexão (ou None sem a
        # fábrica do servidor): criada uma vez, morre com a sessão.
        self.area_transferencia = None
        if servidor.fabrica_area_transferencia is not None:
            try:
                self.area_transferencia = \
                    servidor.fabrica_area_transferencia(self)
            except Exception:
                self.area_transferencia = None
                servidor.auditar("area_transferencia_indisponivel",
                                 sessao=self.id)

        # MonitorQualidadeHost desta conexão (ou None sem a
        # fábrica do servidor): criada uma vez, morre com a sessão.
        self.monitor_qualidade = None
        if servidor.fabrica_monitor_qualidade is not None:
            try:
                self.monitor_qualidade = \
                    servidor.fabrica_monitor_qualidade(self)
            except Exception:
                self.monitor_qualidade = None
                servidor.auditar("monitor_qualidade_indisponivel",
                                 sessao=self.id)

        # RolagemHost desta conexão (ou None sem a fábrica
        # do servidor): criada uma vez, morre com a sessão.
        self.rolagem = None
        if servidor.fabrica_rolagem is not None:
            try:
                self.rolagem = servidor.fabrica_rolagem(self)
            except Exception:
                self.rolagem = None
                servidor.auditar("rolagem_indisponivel",
                                 sessao=self.id)

        # NotaSessaoHost desta conexão (ou None sem a fábrica
        # do servidor): criada uma vez, morre com a sessão.
        self.nota = None
        if servidor.fabrica_nota is not None:
            try:
                self.nota = servidor.fabrica_nota(self)
            except Exception:
                self.nota = None
                servidor.auditar("nota_indisponivel",
                                 sessao=self.id)

        # TrocaLadoHost desta conexão (ou None sem a fábrica do
        # servidor): criada uma vez, morre com a sessão.
        self.troca_lado = None
        if servidor.fabrica_troca_lado is not None:
            try:
                self.troca_lado = servidor.fabrica_troca_lado(self)
            except Exception:
                self.troca_lado = None
                servidor.auditar("troca_lado_indisponivel",
                                 sessao=self.id)

        # PrivacidadeHost desta conexão (ou None sem a fábrica
        # do servidor): criada uma vez, morre com a sessão.
        self.privacidade = None
        if servidor.fabrica_privacidade is not None:
            try:
                self.privacidade = servidor.fabrica_privacidade(self)
            except Exception:
                self.privacidade = None
                servidor.auditar("privacidade_indisponivel",
                                 sessao=self.id)

        # ReinicioHost desta conexão (ou None sem a fábrica do
        # servidor): criado uma vez, morre com a sessão.
        self.reinicio = None
        if servidor.fabrica_reinicio is not None:
            try:
                self.reinicio = servidor.fabrica_reinicio(self)
            except Exception:
                self.reinicio = None
                servidor.auditar("reinicio_indisponivel",
                                 sessao=self.id)

        # ElevacaoHost desta conexão (ou None sem a fábrica do
        # servidor): criada uma vez, morre com a sessão.
        self.elevacao = None
        if servidor.fabrica_elevacao is not None:
            try:
                self.elevacao = servidor.fabrica_elevacao(self)
            except Exception:
                self.elevacao = None
                servidor.auditar("elevacao_indisponivel",
                                 sessao=self.id)

        # OpcoesSessaoHost desta conexão (ou None sem a fábrica
        # do servidor): criada uma vez, morre com a sessão.
        self.opcoes = None
        if servidor.fabrica_opcoes is not None:
            try:
                self.opcoes = servidor.fabrica_opcoes(self)
            except Exception:
                self.opcoes = None
                servidor.auditar("opcoes_indisponivel", sessao=self.id)

        # SondaQosHost desta conexão (ou None sem a fábrica do
        # servidor): criada uma vez, morre com a sessão.
        self.qos_sonda = None
        if servidor.fabrica_qos_sonda is not None:
            try:
                self.qos_sonda = servidor.fabrica_qos_sonda(self)
            except Exception:
                self.qos_sonda = None
                servidor.auditar("qos_indisponivel", sessao=self.id)

        # ResolucaoHost desta conexão (ou None sem a fábrica do
        # servidor): criada uma vez, morre com a sessão.
        self.resolucao = None
        if servidor.fabrica_resolucao is not None:
            try:
                self.resolucao = servidor.fabrica_resolucao(self)
            except Exception:
                self.resolucao = None
                servidor.auditar("resolucao_indisponivel",
                                 sessao=self.id)

        # MonitoresHost desta conexão (ou None sem a fábrica do
        # servidor): criada uma vez, morre com a sessão.
        self.monitores_captura = None
        if servidor.fabrica_monitores is not None:
            try:
                self.monitores_captura = servidor.fabrica_monitores(self)
            except Exception:
                self.monitores_captura = None
                servidor.auditar("monitores_indisponivel",
                                 sessao=self.id)

        # CaixaMensagemHost desta conexão (ou None sem a fábrica
        # do servidor): criada uma vez, morre com a sessão.
        self.caixa = None
        if servidor.fabrica_caixa is not None:
            try:
                self.caixa = servidor.fabrica_caixa(self)
            except Exception:
                self.caixa = None
                servidor.auditar("caixa_indisponivel",
                                 sessao=self.id)

        # ChamadaVozHost desta conexão (ou None sem a fábrica do
        # servidor): criada uma vez, morre com a sessão.
        self.voz = None
        if servidor.fabrica_voz is not None:
            try:
                self.voz = servidor.fabrica_voz(self)
            except Exception:
                self.voz = None
                servidor.auditar("voz_indisponivel",
                                 sessao=self.id)

        # CapturaTelaHost desta conexão (ou None sem a fábrica do
        # servidor): criada uma vez, morre com a sessão.
        self.captura_tela = None
        if servidor.fabrica_captura_tela is not None:
            try:
                self.captura_tela = servidor.fabrica_captura_tela(self)
            except Exception:
                self.captura_tela = None
                servidor.auditar("captura_tela_indisponivel",
                                 sessao=self.id)

        # ImpressoraHost desta conexão (ou None sem a fábrica do
        # servidor): criada uma vez, morre com a sessão.
        self.impressora = None
        if servidor.fabrica_impressora is not None:
            try:
                self.impressora = servidor.fabrica_impressora(self)
            except Exception:
                self.impressora = None
                servidor.auditar("impressora_indisponivel",
                                 sessao=self.id)

        # DisplayHost desta conexão (ou None sem a fábrica do
        # servidor): criada uma vez, morre com a sessão.
        self.display = None
        if servidor.fabrica_display is not None:
            try:
                self.display = servidor.fabrica_display(self)
            except Exception:
                self.display = None
                servidor.auditar("display_indisponivel",
                                 sessao=self.id)

        # GravacaoHost desta conexão (ou None sem a fábrica do
        # servidor): criada uma vez, morre com a sessão.
        self.gravacao_host = None
        if servidor.fabrica_gravacao is not None:
            try:
                self.gravacao_host = servidor.fabrica_gravacao(self)
            except Exception:
                self.gravacao_host = None
                servidor.auditar("gravacao_indisponivel",
                                 sessao=self.id)

        self.pastas = None
        if servidor.fabrica_pastas is not None:
            try:
                self.pastas = servidor.fabrica_pastas(self)
            except Exception:
                self.pastas = None
                servidor.auditar("pastas_indisponivel", sessao=self.id)
        # ConversaChat desta conexão (ou None sem a fábrica do
        # servidor): criada uma vez, morre com a sessão.
        self.chat = None
        self.mensagens_chat_recebidas = 0
        if servidor.fabrica_chat is not None:
            try:
                self.chat = servidor.fabrica_chat(self)
            except Exception:
                self.chat = None
                servidor.auditar("chat_indisponivel", sessao=self.id)

    # ---------- saída e auditoria ----------
    def _emitir(self, msg):
        self.saida.append(msg)
        return msg

    def _erro(self, motivo):
        return [self._emitir({"tipo": "erro", "motivo": motivo})]

    def drenar_saida(self):
        out, self.saida = self.saida, []
        return out

    # ---------- máquina de estados ----------
    def tratar(self, msg):
        tipo = (msg or {}).get("tipo")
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
            esperada = gerar_prova(cfg.senha_hash or "", self._sal,
                                   self._desafio)
            prova = str(msg.get("prova") or "")
            if not secrets.compare_digest(prova, esperada):
                self.servidor.freio.registrar_falha(self.endereco)
                self.servidor.auditar("login_recusado", sessao=self.id,
                                      motivo="prova_invalida")
                self._encerrar("prova_invalida")
                return self._erro("prova_invalida")
        modo = msg.get("modo") or "remoto"
        if modo not in ("remoto", "arquivo"):
            self.servidor.auditar("login_recusado", sessao=self.id,
                                  motivo="modo_invalido")
            self._encerrar("modo_invalido")
            return self._erro("modo_invalido")
        permissoes = permissoes_efetivas(cfg, msg.get("permissoes"))
        if modo == "arquivo":
            # ESPEC-03 §6: sessão dedicada de arquivos não tem vídeo,
            # então não negocia codec; nasce só com a permissão de
            # arquivo (pastas usam a mesma permissão).
            if "arquivo" not in permissoes:
                self.servidor.auditar("login_recusado", sessao=self.id,
                                      motivo="sem_permissao_arquivo")
                self._encerrar("sem_permissao_arquivo")
                return self._erro("sem_permissao_arquivo")
            codec, chroma = None, None
            permissoes = ["arquivo"]
        else:
            if self.servidor.eleicao_codec is not None:
                codec, falha = self.servidor.eleicao_codec.negociar(
                    cfg.codecs_codificar, cfg.criar_encoder,
                    msg.get("decodifica"), msg.get("prefere_codec"))
            else:
                codec, falha = negociar_codec(cfg, msg.get("decodifica"),
                                              msg.get("prefere_codec"))
            if codec is None:
                self.servidor.auditar("login_recusado", sessao=self.id,
                                      motivo=falha or "sem_codec_comum")
                self._encerrar("sem_codec")
                return self._erro(falha or "sem_codec_comum")
            chroma = ("I444" if (msg.get("quer_i444") and codec in
                                 ("VP9", "AV1", "H265")) else "I420")
        dados = {
            "nome": msg.get("nome") or self.nome_par,
            "sistema": msg.get("sistema"),
            "modo": modo,
            "decodifica": list(msg.get("decodifica") or []),
            "prefere_codec": msg.get("prefere_codec"),
            "codec": codec,
            "chroma": chroma,
            "permissoes": permissoes,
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
        self.modo = dados.get("modo") or "remoto"
        self.codec = dados["codec"]
        self.chroma = dados["chroma"]
        self.permissoes = dados["permissoes"]
        self.permissoes_teto = list(dados["permissoes"])
        if self.servidor.eleicao_codec is not None and self.modo == "remoto":
            # ESPEC-03 §3: ativou, o voto entra na eleição
            # compartilhada pros próximos logins. Sessão dedicada de
            # arquivos não vota: não consome vídeo.
            self.servidor.eleicao_codec.registrar(
                self.id, dados.get("decodifica"),
                dados.get("prefere_codec"))
        self.estado = "ativa"
        self.servidor.auditar("sessao_ativa", sessao=self.id,
                              codec=self.codec)
        saida = [self._emitir({
            "tipo": "login_ok", "sessao": self.id, "modo": self.modo,
            "codec": self.codec,
            "chroma": self.chroma, "permissoes": list(self.permissoes),
            "par_info": {
                "plataforma": self.config.plataforma,
                "monitores": list(self.config.monitores),
                "cameras": list(self.config.cameras),
                "somente_ver": self.config.somente_ver}})]
        if self.gravacao_host is not None \
                and "gravacao" in self.permissoes:
            # ESPEC-03 §7: gravação automática de sessão recebida
            # começa na ativação; o aviso sai depois do login_ok.
            try:
                for msg in self.gravacao_host.iniciar_automatica(
                        sessao=self.id, codec=self.codec,
                        chroma=self.chroma):
                    saida.append(self._emitir(msg))
            except Exception:
                self.servidor.auditar("gravacao_iniciar_falhou",
                                      sessao=self.id)
        return saida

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
            if self.entrada is not None:
                # Tirar o teclado solta as teclas apertadas na hora.
                try:
                    self.entrada.ajustar_permissoes(
                        "teclado" in grade)
                except Exception:
                    self.servidor.auditar("entrada_ajuste_falhou",
                                          sessao=self.id)
            if self.tunel is not None and "tunel" not in grade:
                # Tirar a permissão fecha os canais na hora.
                try:
                    self.tunel.ajustar_permissao(False)
                except Exception:
                    self.servidor.auditar("tunel_ajuste_falhou",
                                          sessao=self.id)
            if self.bloqueio is not None \
                    and "bloquear_entrada" not in grade:
                # Tirar a permissão desbloqueia a entrada na hora.
                try:
                    for msg in self.bloqueio.ajustar_permissao(False):
                        self._emitir(msg)
                except Exception:
                    self.servidor.auditar("bloqueio_ajuste_falhou",
                                          sessao=self.id)
            if self.privacidade is not None \
                    and "privacidade" not in grade:
                # Tirar a permissão desliga o modo na hora.
                try:
                    for msg in self.privacidade.ajustar_permissao(False):
                        self._emitir(msg)
                except Exception:
                    self.servidor.auditar("privacidade_ajuste_falhou",
                                          sessao=self.id)
            if self.reinicio is not None \
                    and "reiniciar" not in grade:
                # Tirar a permissão não cancela reinício já aceito;
                # o ajuste só registra a fronteira no motor.
                try:
                    for msg in self.reinicio.ajustar_permissao(False):
                        self._emitir(msg)
                except Exception:
                    self.servidor.auditar("reinicio_ajuste_falhou",
                                          sessao=self.id)
            if self.elevacao is not None \
                    and "teclado" not in grade:
                # Tirar o teclado não desfaz elevação já concedida;
                # o ajuste só registra a fronteira no motor.
                try:
                    for msg in self.elevacao.ajustar_permissao(False):
                        self._emitir(msg)
                except Exception:
                    self.servidor.auditar("elevacao_ajuste_falhou",
                                          sessao=self.id)
            if self.impressora is not None \
                    and "impressora" not in grade:
                # Tirar a permissão não cancela trabalho já aceito;
                # o ajuste só registra a fronteira no motor.
                try:
                    for msg in self.impressora.ajustar_permissao(False):
                        self._emitir(msg)
                except Exception:
                    self.servidor.auditar("impressora_ajuste_falhou",
                                          sessao=self.id)
            if self.gravacao_host is not None \
                    and "gravacao" not in grade:
                # Tirar a permissão para a gravação na hora.
                try:
                    for msg in self.gravacao_host.ajustar_permissao(
                            False):
                        self._emitir(msg)
                except Exception:
                    self.servidor.auditar("gravacao_ajuste_falhou",
                                          sessao=self.id)
            if self.terminal is not None and "terminal" not in grade:
                # Tirar a permissão fecha os terminais na hora.
                try:
                    self.terminal.ajustar_permissao(False)
                except Exception:
                    self.servidor.auditar("terminal_ajuste_falhou",
                                          sessao=self.id)
            self.servidor.auditar("permissoes_ajustadas",
                                  sessao=self.id,
                                  permissoes=list(grade))
            return [self._emitir({
                "tipo": "permissoes_atualizadas",
                "permissoes": list(grade)})]
        raise ValueError(
            "permissoes so mudam aguardando aprovacao ou na ativa")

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
        if tipo == "qos_sonda":
            return self._tratar_qos_sonda(msg)
        if tipo == "assinar":
            servico = msg.get("servico")
            if servico not in SERVICOS:
                return self._erro("servico_desconhecido")
            if self.modo == "arquivo" and servico != "arquivo":
                return self._erro("servico_fora_do_modo_arquivo")
            self.servicos.add(servico)
            if servico == "video":
                # ESPEC-03 §8: espectador novo recebe um quadro
                # completo; sem o retorno ligado, nada sai daqui.
                self._solicitar_quadro_chave(self.monitor_atual,
                                             "assinatura_video")
            return [self._emitir({"tipo": "assinatura_ok",
                                  "servico": servico})]
        if tipo == "cancelar_assinatura":
            servico = msg.get("servico")
            self.servicos.discard(servico)
            if servico == "terminal" and self.terminal is not None:
                # Sem o serviço, nenhum comando chega: fecha tudo.
                try:
                    self.terminal.fechar_todos("assinatura_cancelada")
                except Exception:
                    self.servidor.auditar("terminal_fechar_falhou",
                                          sessao=self.id)
            if servico == "tunel" and self.tunel is not None:
                # Sem o serviço, nenhum dado chega: fecha tudo.
                try:
                    self.tunel.fechar_todos("assinatura_cancelada")
                except Exception:
                    self.servidor.auditar("tunel_fechar_falhou",
                                          sessao=self.id)
            if servico == "entrada" and self.entrada is not None:
                # Sem o serviço, nenhum "soltar" chega: solta agora.
                try:
                    self.entrada.soltar_tudo()
                except Exception:
                    self.servidor.auditar("entrada_soltar_falhou",
                                          sessao=self.id)
            return [self._emitir({"tipo": "assinatura_cancelada",
                                  "servico": servico})]
        if tipo == "trocar_monitor":
            return self._trocar_monitor(msg)
        if tipo == "trocar_fonte_video":
            return self._trocar_fonte_video(msg)
        if tipo == "entrada":
            return self._tratar_entrada(msg)
        if tipo in TIPOS_CLIPBOARD:
            return self._tratar_clipboard(msg, tipo)
        if tipo in TIPOS_TERMINAL:
            return self._tratar_terminal(msg, tipo)
        if tipo in TIPOS_TUNEL:
            return self._tratar_tunel(msg, tipo)
        if tipo == "chat":
            return self._tratar_chat(msg)
        if tipo == "bloquear_entrada":
            return self._tratar_bloqueio(msg)
        if tipo == "trocar_lado":
            return self._tratar_troca_lado(msg)
        if tipo == "ctrl_alt_del":
            return self._tratar_atencao(msg)
        if tipo == "bloquear_tela":
            return self._tratar_bloqueio_tela(msg)
        if tipo == "bloqueio_fim_definir":
            return self._tratar_bloqueio_fim(msg)
        if tipo == "seguir_definir":
            return self._tratar_seguir(msg)
        if tipo == "som_definir":
            return self._tratar_som(msg)
        if tipo == "rolagem_definir":
            return self._tratar_rolagem(msg)
        if tipo == "cursor_mostrar_definir":
            return self._tratar_mostrar_cursor(msg)
        if tipo in ("monitor_qualidade_definir",
                    "monitor_qualidade_pedir"):
            return self._tratar_monitor_qualidade(msg)
        if tipo == "clipboard_definir":
            return self._tratar_area_transferencia(msg)
        if tipo in ("nota_pedir", "nota_sessao"):
            return self._tratar_nota(msg)
        if tipo == "privacidade":
            return self._tratar_privacidade(msg)
        if tipo == "reiniciar":
            return self._tratar_reinicio(msg)
        if tipo == "elevar":
            return self._tratar_elevacao(msg)
        if tipo == "opcoes":
            return self._tratar_opcoes(msg)
        if tipo == "resolucao":
            return self._tratar_resolucao(msg)
        if tipo == "capturar_monitores":
            return self._tratar_capturar_monitores(msg)
        if tipo == "caixa_mensagem_resposta":
            return self._tratar_caixa_resposta(msg)
        if tipo == "chamada_voz_pedir":
            return self._tratar_voz_pedir(msg)
        if tipo == "chamada_voz_encerrar":
            return self._tratar_voz_encerrar(msg)
        if tipo == "captura_tela_pedir":
            return self._tratar_captura_tela(msg)
        if tipo == "imprimir":
            return self._tratar_impressora(msg)
        if tipo == "display_virtual":
            return self._tratar_display(msg)
        if tipo == "pedir_quadro_chave":
            return self._tratar_pedir_quadro_chave(msg)
        if tipo in ("pasta_listar", "pasta_remover", "pasta_renomear"):
            return self._tratar_pastas(msg)
        if tipo in TIPOS_ARQUIVO:
            return self._tratar_arquivo(msg, tipo)
        if tipo == "arquivo":
            if "arquivo" not in self.permissoes:
                return self._erro("sem_permissao_arquivo")
            return [self._emitir({"tipo": "arquivo_ok"})]
        return self._erro("tipo_desconhecido")

    # ---------- entrada da sessão (ESPEC-03 §4) ----------

    def _tratar_entrada(self, msg):
        if "teclado" not in self.permissoes:
            return self._erro("sem_permissao_teclado")
        if self.entrada is not None:
            if "entrada" not in self.servicos:
                return self._erro("sem_assinatura_entrada")
            if self.entrada.receber(msg):
                self.eventos_entrada_aplicados += 1
                return [self._emitir({"tipo": "entrada_ok",
                                      "aplicado": True})]
            return self._erro("entrada_recusada")
        if self.servidor.ao_receber_entrada:
            self.servidor.ao_receber_entrada(self, msg)
        return [self._emitir({"tipo": "entrada_ok"})]

    # ---------- terminal da sessão (ESPEC-01 §3.2, ESPEC-02) ----------

    def _tratar_terminal(self, msg, tipo):
        if "terminal" not in self.permissoes:
            return self._erro("sem_permissao_terminal")
        if "terminal" not in self.servicos:
            return self._erro("sem_assinatura_terminal")
        if self.terminal is None:
            return self._erro("terminal_indisponivel")
        try:
            respostas = self.terminal.receber(msg)
        except Exception:
            return self._erro("terminal_recusado")
        if respostas is None:
            return self._erro("terminal_recusado")
        return [self._emitir(m) for m in respostas]

    # ---------- chat da sessão (ESPEC-01, ESPEC-05 §3.15) ----------

    def _tratar_chat(self, msg):
        if "chat" not in self.servicos:
            return self._erro("sem_assinatura_chat")
        if self.chat is not None:
            if self.chat.receber(msg):
                self.mensagens_chat_recebidas += 1
                return [self._emitir({"tipo": "chat_ok",
                                      "aplicado": True})]
            return self._erro("chat_recusado")
        if self.servidor.ao_receber_chat:
            self.servidor.ao_receber_chat(self, msg)
            return [self._emitir({"tipo": "chat_ok"})]
        return self._erro("chat_indisponivel")

    def enviar_chat(self, texto):
        """Chamada local do operador do aparelho: o texto dele
        vira mensagem de chat pro controlador, só com a sessão
        ativa, o serviço de chat assinado e a conversa criada;
        sem isso, []."""
        if self.estado != "ativa" or self.chat is None:
            return []
        if "chat" not in self.servicos:
            return []
        try:
            mensagem = self.chat.enviar_local(texto)
        except Exception:
            return []
        return [self._emitir(mensagem)]

    def passo_terminal(self):
        """Chamada local do laço do host: um passo dos processos
        de terminal vira mensagens pro controlador (saída drenada
        e fechamento de quem encerrou sozinho), só com a sessão
        ativa e o serviço de terminal assinado. Sem gerenciador,
        []."""
        if self.estado != "ativa" or self.terminal is None:
            return []
        if "terminal" not in self.servicos:
            return []
        try:
            mensagens = self.terminal.passo()
        except Exception:
            self.servidor.auditar("terminal_falhou", sessao=self.id)
            return []
        enviadas = [self._emitir(m) for m in mensagens or []]
        self.mensagens_terminal_enviadas += len(enviadas)
        return enviadas

    # ---------- túnel da sessão (ESPEC-01 §3.2/§3.4, ESPEC-02) ----------

    def _tratar_tunel(self, msg, tipo):
        if "tunel" not in self.permissoes:
            return self._erro("sem_permissao_tunel")
        if "tunel" not in self.servicos:
            return self._erro("sem_assinatura_tunel")
        if self.tunel is None:
            return self._erro("tunel_indisponivel")
        try:
            respostas = self.tunel.receber(msg)
        except Exception:
            return self._erro("tunel_recusado")
        if respostas is None:
            return self._erro("tunel_recusado")
        return [self._emitir(m) for m in respostas]

    def passo_tunel(self):
        """Chamada local do laço do host: um passo das conexões de
        túnel vira mensagens pro controlador (dados drenados e
        fechamento de quem encerrou sozinho), só com a sessão
        ativa e o serviço de túnel assinado. Sem gerenciador, []."""
        if self.estado != "ativa" or self.tunel is None:
            return []
        if "tunel" not in self.servicos:
            return []
        try:
            mensagens = self.tunel.passo()
        except Exception:
            self.servidor.auditar("tunel_falhou", sessao=self.id)
            return []
        enviadas = [self._emitir(m) for m in mensagens or []]
        self.mensagens_tunel_enviadas += len(enviadas)
        return enviadas

    # ---------- bloqueio da entrada (ESPEC-02 §5.2, ESPEC-05 §3.7) ----------

    def _tratar_bloqueio(self, msg):
        if "bloquear_entrada" not in self.permissoes:
            return self._erro("sem_permissao_bloquear_entrada")
        if self.bloqueio is None:
            return self._erro("bloqueio_indisponivel")
        try:
            respostas = self.bloqueio.receber(msg)
        except Exception:
            return self._erro("bloqueio_recusado")
        if respostas is None:
            return self._erro("bloqueio_recusado")
        return [self._emitir(m) for m in respostas]

    def desbloquear_bloqueio_local(self):
        """Chamada local do operador do aparelho: desbloqueia a
        entrada na hora, com a sessão ativa e o bloqueio criado;
        sem isso, []. A confirmação vai pro controlador."""
        if self.estado != "ativa" or self.bloqueio is None:
            return []
        try:
            mensagens = self.bloqueio.desbloquear_local()
        except Exception:
            self.servidor.auditar("bloqueio_local_falhou",
                                  sessao=self.id)
            return []
        return [self._emitir(m) for m in mensagens or []]

    # ---------- troca de lado (ESPEC-02 §5.2, ESPEC-05 §3.7 item 14) ----------

    def _tratar_troca_lado(self, msg):
        if "teclado" not in self.permissoes:
            return self._erro("sem_permissao_teclado")
        if self.troca_lado is None:
            return self._erro("troca_lado_indisponivel")
        sessoes_do_par = sum(
            1 for s in self.servidor.sessoes
            if s.endereco == self.endereco and s.estado == "ativa")
        try:
            respostas = self.troca_lado.receber(msg, sessoes_do_par)
        except Exception:
            return self._erro("troca_lado_recusado")
        if respostas is None:
            return self._erro("troca_lado_recusado")
        saida = [self._emitir(m) for m in respostas]
        # Aceita, a sessão atual encerra: os papéis reabrem
        # invertidos numa sessão nova.
        saida.extend(self._encerrar("troca_lado"))
        return saida

    # ---------- atenção segura (ESPEC-02 §5.2, ESPEC-05 §3.9 item 10) ----------

    def _tratar_atencao(self, msg):
        if "teclado" not in self.permissoes:
            return self._erro("sem_permissao_teclado")
        if self.atencao is None:
            return self._erro("atencao_indisponivel")
        try:
            respostas = self.atencao.receber(msg)
        except Exception:
            return self._erro("atencao_recusada")
        if respostas is None:
            return self._erro("atencao_recusada")
        return [self._emitir(m) for m in respostas]

    def _tratar_bloqueio_tela(self, msg):
        if "teclado" not in self.permissoes:
            return self._erro("sem_permissao_teclado")
        if self.bloqueio_tela is None:
            return self._erro("bloqueio_tela_indisponivel")
        try:
            respostas = self.bloqueio_tela.receber(msg)
        except Exception:
            return self._erro("bloqueio_tela_recusado")
        if respostas is None:
            return self._erro("bloqueio_tela_recusado")
        return [self._emitir(m) for m in respostas]

    def _tratar_bloqueio_fim(self, msg):
        # Opção "Bloquear o computador ao fim da sessão" do menu de
        # exibição do controlador (ESPEC-05 §3.10): vale pela mesma
        # permissão do bloquear_tela e só pelo BloqueioTelaHost —
        # sem a fábrica, bloqueio_tela_indisponivel.
        if "teclado" not in self.permissoes:
            return self._erro("sem_permissao_teclado")
        if self.bloqueio_tela is None:
            return self._erro("bloqueio_tela_indisponivel")
        try:
            respostas = self.bloqueio_tela.receber_definicao(msg)
        except Exception:
            return self._erro("bloqueio_fim_recusado")
        if respostas is None:
            return self._erro("bloqueio_fim_recusado")
        return [self._emitir(m) for m in respostas]

    # ---------- seguir cursor/janela (ESPEC-05 §3.10) ----------

    def _tratar_seguir(self, msg):
        # Opções "seguir o cursor remoto" e "seguir a janela
        # remota ativa" do menu de exibição do controlador: só
        # pelo SeguirHost — sem a fábrica, seguir_indisponivel.
        if self.seguir is None:
            return self._erro("seguir_indisponivel")
        try:
            respostas = self.seguir.receber(msg)
        except Exception:
            return self._erro("seguir_recusado")
        if respostas is None:
            return self._erro("seguir_recusado")
        return [self._emitir(m) for m in respostas]

    # ---------- som da sessão (ESPEC-05 §3.10) ----------

    def _tratar_som(self, msg):
        # Item "Desativar som" do menu de exibição do
        # controlador: só com a permissão de áudio E o serviço
        # de áudio assinado, e só pelo SomHost — sem a fábrica,
        # som_indisponivel.
        if "audio" not in self.permissoes:
            return self._erro("sem_permissao_audio")
        if "audio" not in self.servicos:
            return self._erro("sem_assinatura_audio")
        if self.som is None:
            return self._erro("som_indisponivel")
        try:
            respostas = self.som.receber(msg)
        except Exception:
            return self._erro("som_recusado")
        if respostas is None:
            return self._erro("som_recusado")
        return [self._emitir(m) for m in respostas]

    # ---------- estilo de rolagem (ESPEC-05 §3.5/§3.10) ----------

    def _tratar_rolagem(self, msg):
        # Item "Estilo de rolagem" do menu de exibição do
        # controlador: só pelo RolagemHost — sem a fábrica,
        # rolagem_indisponivel.
        if self.rolagem is None:
            return self._erro("rolagem_indisponivel")
        try:
            respostas = self.rolagem.receber(msg)
        except Exception:
            return self._erro("rolagem_recusado")
        if respostas is None:
            return self._erro("rolagem_recusado")
        return [self._emitir(m) for m in respostas]

    # ---------- monitor de qualidade (ESPEC-05 §3.10) ----------

    def _tratar_monitor_qualidade(self, msg):
        # Item "Exibir monitor de qualidade" do menu de exibição
        # do controlador: só com o serviço de vídeo assinado, e
        # só pelo MonitorQualidadeHost — sem a fábrica,
        # monitor_qualidade_indisponivel.
        if "video" not in self.servicos:
            return self._erro("sem_assinatura_video")
        if self.monitor_qualidade is None:
            return self._erro("monitor_qualidade_indisponivel")
        try:
            if msg.get("tipo") == "monitor_qualidade_pedir":
                respostas = self.monitor_qualidade.receber_pedido(msg)
            else:
                respostas = self.monitor_qualidade.receber(msg)
        except Exception:
            return self._erro("monitor_qualidade_recusado")
        if respostas is None:
            return self._erro("monitor_qualidade_recusado")
        return [self._emitir(m) for m in respostas]

    # ---------- mostrar cursor remoto (ESPEC-05 §3.10) ----------

    def _tratar_mostrar_cursor(self, msg):
        # Item "Mostrar cursor remoto" do menu de exibição do
        # controlador: só com o serviço de cursor assinado, e só
        # pelo MostrarCursorHost — sem a fábrica,
        # mostrar_cursor_indisponivel.
        if "cursor" not in self.servicos:
            return self._erro("sem_assinatura_cursor")
        if self.mostrar_cursor is None:
            return self._erro("mostrar_cursor_indisponivel")
        try:
            respostas = self.mostrar_cursor.receber(msg)
        except Exception:
            return self._erro("mostrar_cursor_recusado")
        if respostas is None:
            return self._erro("mostrar_cursor_recusado")
        return [self._emitir(m) for m in respostas]

    # ---------- nota da sessão (ESPEC-05 §3.9 item 9) ----------

    def _tratar_nota(self, msg):
        if self.nota is None:
            return self._erro("nota_indisponivel")
        try:
            respostas = self.nota.receber(msg)
        except Exception:
            return self._erro("nota_recusada")
        if respostas is None:
            return self._erro("nota_recusada")
        return [self._emitir(m) for m in respostas]

    # ---------- modo privacidade (ESPEC-02 §5.2, ESPEC-05 §3.7) ----------

    def _tratar_privacidade(self, msg):
        if "privacidade" not in self.permissoes:
            return self._erro("sem_permissao_privacidade")
        if self.privacidade is None:
            return self._erro("privacidade_indisponivel")
        try:
            respostas = self.privacidade.receber(msg)
        except Exception:
            return self._erro("privacidade_recusada")
        if respostas is None:
            return self._erro("privacidade_recusada")
        return [self._emitir(m) for m in respostas]

    def desativar_privacidade_local(self):
        """Chamada local do operador do aparelho: desliga o modo
        privacidade na hora, com a sessão ativa e o modo criado;
        sem isso, []. A confirmação vai pro controlador."""
        if self.estado != "ativa" or self.privacidade is None:
            return []
        try:
            mensagens = self.privacidade.desativar_local()
        except Exception:
            self.servidor.auditar("privacidade_local_falhou",
                                  sessao=self.id)
            return []
        return [self._emitir(m) for m in mensagens or []]

    # ---------- reinício remoto (ESPEC-02 §5.2, ESPEC-05 §3.7) ----------

    def _tratar_reinicio(self, msg):
        if "reiniciar" not in self.permissoes:
            return self._erro("sem_permissao_reiniciar")
        if self.reinicio is None:
            return self._erro("reinicio_indisponivel")
        try:
            respostas = self.reinicio.receber(msg)
        except Exception:
            return self._erro("reinicio_recusado")
        if respostas is None:
            return self._erro("reinicio_recusado")
        return [self._emitir(m) for m in respostas]

    # ---------- elevação de privilégio (ESPEC-02 §5.2, ESPEC-05 §3.7) ----------

    def _tratar_elevacao(self, msg):
        if "teclado" not in self.permissoes:
            return self._erro("sem_permissao_teclado")
        if self.elevacao is None:
            return self._erro("elevacao_indisponivel")
        try:
            respostas = self.elevacao.receber(msg)
        except Exception:
            return self._erro("elevacao_recusada")
        if respostas is None:
            return self._erro("elevacao_recusada")
        return [self._emitir(m) for m in respostas]

    # ---------- opções de exibição (ESPEC-02 §5.2, ESPEC-03 §7) ----------

    def _tratar_opcoes(self, msg):
        if self.opcoes is None:
            return self._erro("opcoes_indisponivel")
        try:
            respostas = self.opcoes.receber(msg)
        except Exception:
            return self._erro("opcoes_recusado")
        if respostas is None:
            return self._erro("opcoes_recusado")
        return [self._emitir(m) for m in respostas]

    # ---------- sonda de QoS (ESPEC-03 §7, item 5 do §9) ----------

    def _tratar_qos_sonda(self, msg):
        if self.qos_sonda is None:
            return self._erro("qos_indisponivel")
        try:
            respostas = self.qos_sonda.receber(msg)
        except Exception:
            return self._erro("qos_recusado")
        if respostas is None:
            return self._erro("qos_recusado")
        return [self._emitir(m) for m in respostas]

    def passo_qos_sem_resposta(self):
        """Chamada local do laço do host: um test_delay sem
        resposta vira espera registrada na sonda e um ciclo do QoS;
        o estado novo sai como qos_estado. Sem sonda, []."""
        if self.estado != "ativa" or self.qos_sonda is None:
            return []
        try:
            estado = self.qos_sonda.passo_sem_resposta()
        except Exception:
            self.servidor.auditar("qos_falhou", sessao=self.id)
            return []
        if estado is None:
            return []
        return [self._emitir(estado)]

    # ---------- resolução do monitor (ESPEC-02 §5.2, ESPEC-03 §7) ----------

    def _tratar_resolucao(self, msg):
        if "exibicao" not in self.servicos:
            return self._erro("sem_assinatura_exibicao")
        if self.resolucao is None:
            return self._erro("resolucao_indisponivel")
        try:
            respostas = self.resolucao.receber(msg)
        except Exception:
            return self._erro("resolucao_recusada")
        if respostas is None:
            return self._erro("resolucao_recusada")
        # Geometria anunciada acompanha o modo aplicado: captura e
        # cursor passam a trabalhar na resolução nova.
        for m in self.config.monitores:
            if m.get("indice") == msg.get("monitor"):
                m["largura"] = msg.get("largura")
                m["altura"] = msg.get("altura")
        return [self._emitir(m) for m in respostas]

    # ---------- recaptura de monitores (ESPEC-02 §5.2, ESPEC-03 §8) ----------

    def _tratar_capturar_monitores(self, msg):
        if "exibicao" not in self.servicos:
            return self._erro("sem_assinatura_exibicao")
        if self.monitores_captura is None:
            return self._erro("monitores_indisponivel")
        try:
            respostas = self.monitores_captura.receber(msg)
        except Exception:
            return self._erro("monitores_recusados")
        if respostas is None:
            return self._erro("monitores_recusados")
        # A lista anunciada da sessão acompanha a recaptura: troca
        # de monitor, cursor e resolução passam a validar contra o
        # conjunto novo; monitor atual que sumiu volta pro primeiro.
        novos = respostas[0].get("monitores") or []
        self.config.monitores = [dict(m) for m in novos]
        indices = [m.get("indice") for m in novos]
        if self.monitor_atual not in indices and indices:
            self.monitor_atual = indices[0]
            self.ver_todos = False
        return [self._emitir(m) for m in respostas]

    # ---------- caixa de mensagem (ESPEC-02 §5.2) ----------

    def _tratar_caixa_resposta(self, msg):
        if self.caixa is None:
            return self._erro("caixa_indisponivel")
        try:
            respostas = self.caixa.receber(msg)
        except Exception:
            return self._erro("caixa_recusada")
        if respostas is None:
            return self._erro("caixa_recusada")
        return [self._emitir(m) for m in respostas]

    def mostrar_caixa_mensagem(self, titulo, texto, botoes=None,
                               icone=None):
        """Pedido local do host: mostrar uma caixa de mensagem
        ao controlador e esperar a escolha dele (a
        BackNotification). Só com a sessão ativa e a fábrica de
        caixa; com uma caixa pendente ou pedido inválido, []."""
        if self.estado != "ativa" or self.caixa is None:
            return []
        try:
            mensagens = self.caixa.mostrar(titulo, texto,
                                           botoes=botoes,
                                           icone=icone)
        except Exception:
            self.servidor.auditar("caixa_mostrar_falhou",
                                  sessao=self.id)
            return []
        if not mensagens:
            return []
        return [self._emitir(m) for m in mensagens]

    def cancelar_caixa_mensagem_local(self):
        """Pedido local do host: fechar a caixa pendente no
        controlador, sem resposta. Sem sessão ativa ou sem
        fábrica, []."""
        if self.estado != "ativa" or self.caixa is None:
            return []
        try:
            mensagens = self.caixa.cancelar_local()
        except Exception:
            self.servidor.auditar("caixa_cancelar_falhou",
                                  sessao=self.id)
            return []
        return [self._emitir(m) for m in mensagens or []]

    # ---------- chamada de voz ----------

    def _tratar_voz_pedir(self, msg):
        if "audio" not in self.permissoes:
            return self._erro("sem_permissao_audio")
        if "audio" not in self.servicos:
            return self._erro("sem_assinatura_audio")
        if self.voz is None:
            return self._erro("voz_indisponivel")
        try:
            respostas = self.voz.receber(msg)
        except Exception:
            return self._erro("voz_recusada")
        if respostas is None:
            return self._erro("voz_recusada")
        return [self._emitir(m) for m in respostas]

    def _tratar_voz_encerrar(self, msg):
        if self.voz is None:
            return self._erro("voz_indisponivel")
        try:
            respostas = self.voz.receber(msg)
        except Exception:
            return self._erro("voz_recusada")
        if respostas is None:
            return self._erro("voz_recusada")
        return [self._emitir(m) for m in respostas]

    def _tratar_captura_tela(self, msg):
        if "video" not in self.servicos:
            return self._erro("sem_assinatura_video")
        if self.captura_tela is None:
            return self._erro("captura_tela_indisponivel")
        try:
            respostas = self.captura_tela.receber(msg)
        except Exception:
            return self._erro("captura_tela_recusada")
        if respostas is None:
            return self._erro("captura_tela_recusada")
        return [self._emitir(m) for m in respostas]

    def aceitar_chamada_voz_local(self):
        """Pedido local do host: a pessoa no aparelho aceita a
        chamada de voz pedida pelo controlador. Só com a sessão
        ativa e a fábrica de voz; sem pedido aguardando, []."""
        if self.estado != "ativa" or self.voz is None:
            return []
        try:
            mensagens = self.voz.aceitar_local()
        except Exception:
            self.servidor.auditar("voz_aceitar_falhou",
                                  sessao=self.id)
            return []
        if not mensagens:
            return []
        return [self._emitir(m) for m in mensagens]

    def recusar_chamada_voz_local(self):
        """Pedido local do host: a pessoa no aparelho recusa a
        chamada de voz pedida pelo controlador. Só com a sessão
        ativa e a fábrica de voz; sem pedido aguardando, []."""
        if self.estado != "ativa" or self.voz is None:
            return []
        try:
            mensagens = self.voz.recusar_local()
        except Exception:
            self.servidor.auditar("voz_recusar_falhou",
                                  sessao=self.id)
            return []
        if not mensagens:
            return []
        return [self._emitir(m) for m in mensagens]

    def encerrar_chamada_voz_local(self):
        """Pedido local do host: encerra a chamada de voz em
        curso. Sem sessão ativa, sem fábrica ou sem chamada, []."""
        if self.estado != "ativa" or self.voz is None:
            return []
        try:
            mensagens = self.voz.encerrar_local()
        except Exception:
            self.servidor.auditar("voz_encerrar_falhou",
                                  sessao=self.id)
            return []
        return [self._emitir(m) for m in mensagens or []]

    def restaurar_resolucao_local(self):
        """Chamada local do operador: volta os monitores trocados
        pra resolução original; sem sessão ativa ou sem fábrica,
        []. A confirmação vai pro controlador."""
        if self.estado != "ativa" or self.resolucao is None:
            return []
        try:
            mensagens = self.resolucao.restaurar_local()
        except Exception:
            self.servidor.auditar("resolucao_restaurar_falhou",
                                  sessao=self.id)
            return []
        for resposta in mensagens or []:
            for m in self.config.monitores:
                if m.get("indice") == resposta.get("monitor"):
                    m["largura"] = resposta.get("largura")
                    m["altura"] = resposta.get("altura")
        return [self._emitir(m) for m in mensagens or []]

    # ---------- impressora remota (ESPEC-02 §5.2) ----------

    def _tratar_impressora(self, msg):
        if "impressora" not in self.permissoes:
            return self._erro("sem_permissao_impressora")
        if self.impressora is None:
            return self._erro("impressora_indisponivel")
        try:
            respostas = self.impressora.receber(msg)
        except Exception:
            return self._erro("impressora_recusada")
        if respostas is None:
            return self._erro("impressora_recusada")
        return [self._emitir(m) for m in respostas]

    # ---------- pastas do host (ESPEC-02 §5.2) ----------
    def _tratar_pastas(self, msg):
        if "arquivo" not in self.permissoes:
            return self._erro("sem_permissao_arquivo")
        if "arquivo" not in self.servicos:
            return self._erro("sem_assinatura_arquivo")
        if self.pastas is None:
            return self._erro("pastas_indisponivel")
        try:
            respostas = self.pastas.receber(msg)
        except Exception:
            return self._erro("pastas_recusado")
        if respostas is None:
            return self._erro("pastas_recusado")
        return [self._emitir(m) for m in respostas]

    # ---------- display virtual (ESPEC-03 §2/§7) ----------

    def _tratar_display(self, msg):
        if "exibicao" not in self.servicos:
            return self._erro("sem_assinatura_exibicao")
        if self.display is None:
            return self._erro("display_indisponivel")
        try:
            respostas = self.display.receber(msg)
        except Exception:
            return self._erro("display_recusado")
        if respostas is None:
            return self._erro("display_recusado")
        return [self._emitir(m) for m in respostas]

    def desligar_display_local(self):
        """Chamada local do operador: desliga todos os monitores
        virtuais desta sessão; sem sessão ativa ou sem fábrica,
        []. As confirmações vão pro controlador."""
        if self.estado != "ativa" or self.display is None:
            return []
        try:
            mensagens = self.display.desligar_local()
        except Exception:
            self.servidor.auditar("display_desligar_falhou",
                                  sessao=self.id)
            return []
        return [self._emitir(m) for m in mensagens or []]

    # ---------- clipboard da sessão (ESPEC-03 §5) ----------

    def _tratar_area_transferencia(self, msg):
        # Itens "Desabilitar área de transferência" e "Permitir
        # copiar e colar arquivos" do menu de exibição do
        # controlador (ESPEC-05 §3.10): só com a permissão de
        # clipboard E o serviço de clipboard assinado, e só pela
        # AreaTransferenciaHost — sem a fábrica,
        # area_transferencia_indisponivel.
        if "clipboard" not in self.permissoes:
            return self._erro("sem_permissao_clipboard")
        if "clipboard" not in self.servicos:
            return self._erro("sem_assinatura_clipboard")
        if self.area_transferencia is None:
            return self._erro("area_transferencia_indisponivel")
        try:
            respostas = self.area_transferencia.receber(msg)
        except Exception:
            return self._erro("clipboard_definir_recusado")
        if respostas is None:
            return self._erro("clipboard_definir_recusado")
        return [self._emitir(m) for m in respostas]

    def _tratar_clipboard(self, msg, tipo):
        if self.area_transferencia is not None \
                and not self.area_transferencia.ativa:
            return self._erro("clipboard_desativado")
        if self.area_transferencia is not None \
                and not self.area_transferencia.arquivos \
                and tipo in ("clipboard_arquivos",
                             "clipboard_arquivos_limpar"):
            return self._erro("clipboard_arquivos_desativado")
        if "clipboard" not in self.permissoes:
            return self._erro("sem_permissao_clipboard")
        if "clipboard" not in self.servicos:
            return self._erro("sem_assinatura_clipboard")
        if self.clipboard is not None:
            if self.clipboard.receber(msg):
                return [self._emitir({"tipo": "clipboard_ok",
                                      "aplicado": True})]
            return self._erro("clipboard_recusado")
        if tipo != "clipboard":
            return self._erro("clipboard_indisponivel")
        if self.servidor.ao_receber_clipboard:
            self.servidor.ao_receber_clipboard(self, msg)
        return [self._emitir({"tipo": "clipboard_ok"})]

    # ---------- transferência de arquivos (ESPEC-03 §6) ----------

    def _tratar_arquivo(self, msg, tipo):
        if "arquivo" not in self.permissoes:
            return self._erro("sem_permissao_arquivo")
        if "arquivo" not in self.servicos:
            return self._erro("sem_assinatura_arquivo")
        if self.arquivos is None:
            return self._erro("arquivos_indisponivel")
        try:
            if tipo == "arquivo_inicio":
                conf = self.arquivos.receber_inicio(msg)
                return [self._emitir(conf)]
            if tipo == "arquivo_bloco":
                conf = self.arquivos.receber_bloco(msg)
                return [self._emitir(conf)]
            if tipo == "arquivo_confirmacao":
                self.arquivos.receber_confirmacao(msg.get("id"), msg)
                return []
            self.arquivos.receber_cancelamento(msg)
            return []
        except Exception as exc:
            return self._erro(str(exc) or "arquivo_recusado")

    def _arquivos_local_ok(self):
        return (self.estado == "ativa" and self.arquivos is not None
                and "arquivo" in self.permissoes
                and "arquivo" in self.servicos)

    def iniciar_envio_arquivo(self, tid, caminho, tamanho, resumo=None):
        """Chamada local do operador: começa o envio de um arquivo
        do host pro controlador; devolve a mensagem de início."""
        if not self._arquivos_local_ok():
            return []
        try:
            return [self._emitir(self.arquivos.iniciar_envio(
                tid, caminho, tamanho, resumo))]
        except Exception as exc:
            return self._erro(str(exc) or "arquivo_recusado")

    def proximo_bloco_arquivo(self, tid):
        """Chamada local do operador: próximo bloco do envio, ou
        [] quando o trabalho já foi todo enviado."""
        if not self._arquivos_local_ok():
            return []
        try:
            bloco = self.arquivos.proximo_bloco(tid)
        except Exception as exc:
            return self._erro(str(exc) or "arquivo_recusado")
        return [self._emitir(bloco)] if bloco is not None else []

    def cancelar_arquivo(self, tid):
        """Chamada local do operador: cancela um trabalho e avisa
        o par pelo fio."""
        if not self._arquivos_local_ok():
            return []
        try:
            return [self._emitir(self.arquivos.cancelar(tid))]
        except Exception as exc:
            return self._erro(str(exc) or "arquivo_recusado")

    def observar_clipboard(self):
        """Chamada local do operador: mudança do clipboard do host
        vira mensagens pro controlador, pela mesma régua do par
        (permissão + serviço assinado). Sem sincronizador, []."""
        if self.estado != "ativa" or self.clipboard is None:
            return []
        if self.area_transferencia is not None \
                and not self.area_transferencia.ativa:
            return []
        if ("clipboard" not in self.permissoes
                or "clipboard" not in self.servicos):
            return []
        return [self._emitir(m) for m in self.clipboard.observar()]

    def anunciar_arquivos_clipboard(self, caminhos):
        """Chamada local do operador: anuncia os arquivos copiados
        no host (só os caminhos) pro controlador."""
        if self.estado != "ativa" or self.clipboard is None:
            return []
        if self.area_transferencia is not None \
                and (not self.area_transferencia.ativa
                     or not self.area_transferencia.arquivos):
            return []
        if ("clipboard" not in self.permissoes
                or "clipboard" not in self.servicos):
            return []
        return [self._emitir(m)
                for m in self.clipboard.anunciar_arquivos(caminhos)]

    def _trocar_monitor(self, msg):
        indice = msg.get("indice")
        # ESPEC-03 §7/§8: ver todos os monitores de uma vez. O pedido
        # usa o indice especial "todos"; o monitor unico anterior fica
        # guardado em monitor_atual como referencia (cursor/gravacao).
        if indice == "todos":
            if not self.config.monitores:
                return self._erro("monitor_invalido")
            self.ver_todos = True
            self._solicitar_quadro_chave("todos", "troca_monitor")
            return [self._emitir({
                "tipo": "exibicao_alterada",
                "monitor": {"indice": "todos"},
                "monitores": list(self.config.monitores)})]
        for m in self.config.monitores:
            if m.get("indice") == indice:
                self.monitor_atual = indice
                self.ver_todos = False
                self._solicitar_quadro_chave(indice, "troca_monitor")
                self._reenviar_cursor()
                return [self._emitir({
                    "tipo": "exibicao_alterada", "monitor": m})]
        return self._erro("monitor_invalido")

    def _reenviar_cursor(self):
        """Pede ao produtor do cursor o reenvio da posição.

        ESPEC-03 §8: na troca de monitor a posição é reenviada já
        no referencial do novo monitor. Sem este pedido, o produtor
        só emite quando o cursor muda e um cursor parado nunca era
        reenviado pelo host. Sem produtor ou sem o método, nada é
        fingido: o próximo passo do cursor segue a régua normal."""
        metodo = getattr(self.cursor, "reenviar_posicao", None) \
            if self.cursor is not None else None
        if metodo is None:
            return
        try:
            metodo()
        except Exception:
            self.servidor.auditar("cursor_reenvio_falhou",
                                  sessao=self.id)

    def _trocar_fonte_video(self, msg):
        """Troca a fonte do serviço de vídeo (ESPEC-03 §1/§2).

        Monitor é a fonte de sempre; câmera exige a permissão
        `camera` e uma câmera anunciada na configuração. Campo com
        cara de segredo recusa antes de qualquer troca. A resposta
        sai sempre com a fonte real depois do pedido."""
        for campo in msg:
            nome = str(campo).lower()
            if any(t in nome for t in
                   ("senha", "chave", "segredo", "token")):
                return self._erro("segredo_recusado")
        fonte = msg.get("fonte")
        if fonte not in FONTES_VIDEO:
            return self._erro("fonte_video_invalida")
        if fonte == "camera":
            if "camera" not in self.permissoes:
                return self._erro("sem_permissao_camera")
            if "video" not in self.servicos:
                return self._erro("sem_assinatura_video")
            indice = msg.get("indice")
            for c in self.config.cameras:
                if c.get("indice") == indice:
                    self.fonte_video = "camera"
                    self.camera_atual = indice
                    self.ver_todos = False
                    self._solicitar_quadro_chave(indice, "troca_fonte")
                    return [self._emitir({
                        "tipo": "fonte_video_alterada",
                        "fonte": "camera", "indice": indice,
                        "camera": dict(c)})]
            return self._erro("camera_invalida")
        indice = msg.get("indice", self.monitor_atual)
        for m in self.config.monitores:
            if m.get("indice") == indice:
                self.fonte_video = "monitor"
                self.camera_atual = None
                self.monitor_atual = indice
                self.ver_todos = False
                self._solicitar_quadro_chave(indice, "troca_fonte")
                return [self._emitir({
                    "tipo": "fonte_video_alterada",
                    "fonte": "monitor", "indice": indice,
                    "monitor": dict(m)})]
        return self._erro("monitor_invalido")

    # ---------- quadro-chave (ESPEC-03 §1, §3 e §8) ----------

    def _solicitar_quadro_chave(self, monitor, motivo):
        """Avisa a montagem que um quadro-chave foi solicitado.

        Quem força a chave de verdade é o codificador da montagem
        (CodificadorServidor.pedir_chave()); aqui só chamamos o
        retorno injetado e contamos. Sem retorno, devolve False e
        nada é contado nem fingido."""
        retorno = self.servidor.ao_pedir_quadro_chave
        if retorno is None:
            return False
        try:
            retorno(self, monitor, motivo)
        except Exception:
            self.servidor.auditar("quadro_chave_falhou",
                                  sessao=self.id)
            return False
        self.pedidos_quadro_chave += 1
        return True

    def _tratar_pedir_quadro_chave(self, msg):
        for campo in msg:
            nome = str(campo).lower()
            if any(t in nome for t in
                   ("senha", "chave", "segredo", "token")):
                return self._erro("segredo_recusado")
        if "video" not in self.servicos:
            return self._erro("sem_assinatura_video")
        if self.servidor.ao_pedir_quadro_chave is None:
            return self._erro("quadro_chave_indisponivel")
        monitor = msg.get("monitor", self.monitor_atual)
        if monitor == "todos":
            if not self.ver_todos:
                return self._erro("monitor_invalido")
        elif not any(m.get("indice") == monitor
                     for m in self.config.monitores):
            return self._erro("monitor_invalido")
        if not self._solicitar_quadro_chave(monitor, "pedido_do_par"):
            return self._erro("quadro_chave_recusado")
        return [self._emitir({"tipo": "quadro_chave_pedido",
                              "monitor": monitor})]

    def receber_quadro(self, quadro):
        """Entrega um quadro de vídeo se a sessão quer essa fonte."""
        if self.estado != "ativa" or "video" not in self.servicos:
            return False
        if self.fonte_video == "camera":
            # Sessão de câmera: só quadro da câmera escolhida, com a
            # fonte marcada; quadro de monitor não mistura.
            if quadro.get("fonte") != "camera":
                return False
            if quadro.get("camera", quadro.get("monitor")) \
                    != self.camera_atual:
                return False
            self.quadros_recebidos += 1
            self._emitir({"tipo": "quadro", "quadro": quadro})
            self._gravar_quadro_host(quadro)
            return True
        if quadro.get("fonte") == "camera":
            return False
        monitor_quadro = quadro.get("monitor", 0)
        if self.ver_todos:
            # No modo todos, quadro de qualquer monitor anunciado
            # vale; monitor fora da lista segue recusado.
            if not any(m.get("indice") == monitor_quadro
                       for m in self.config.monitores):
                return False
        elif monitor_quadro != self.monitor_atual:
            return False
        self.quadros_recebidos += 1
        self._emitir({"tipo": "quadro", "quadro": quadro})
        self._gravar_quadro_host(quadro)
        return True

    def _gravar_quadro_host(self, quadro):
        """Entrega o quadro aceito pra gravação automática do
        host, se ela estiver gravando; falha dela nunca derruba a
        distribuição do quadro."""
        if self.gravacao_host is None:
            return
        try:
            self.gravacao_host.gravar_quadro(quadro)
        except Exception:
            self.servidor.auditar("gravacao_quadro_falhou",
                                  sessao=self.id)

    def parar_gravacao_local(self):
        """Chamada local do operador: para a gravação automática
        desta sessão; o aviso com os totais vai pro controlador.
        Sem sessão ativa ou sem fábrica, []."""
        if self.estado != "ativa" or self.gravacao_host is None:
            return []
        try:
            mensagens = self.gravacao_host.parar()
        except Exception:
            self.servidor.auditar("gravacao_parar_falhou",
                                  sessao=self.id)
            return []
        return [self._emitir(m) for m in mensagens or []]

    def retomar_gravacao_local(self):
        """Chamada local do operador: retoma a gravação
        automática (só com a permissão gravacao vigente); o aviso
        de início vai pro controlador."""
        if self.estado != "ativa" or self.gravacao_host is None \
                or "gravacao" not in self.permissoes:
            return []
        try:
            mensagens = self.gravacao_host.retomar_local()
        except Exception:
            self.servidor.auditar("gravacao_retomar_falhou",
                                  sessao=self.id)
            return []
        return [self._emitir(m) for m in mensagens or []]

    def receber_audio(self, pacote):
        """Entrega um pacote de áudio do host pra esta sessão.

        Só vale com a sessão ativa, a permissão de áudio concedida e
        o serviço de áudio assinado; a forma completa do pacote
        (codec, taxa, canais, teto) quem confere é o tocador do
        controlador — aqui só a forma mínima do fio: sequência
        inteira não negativa e dados em hexadecimal."""
        if self.estado != "ativa" or "audio" not in self.servicos:
            return False
        if "audio" not in self.permissoes:
            return False
        if not isinstance(pacote, dict):
            return False
        seq = pacote.get("sequencia")
        if not isinstance(seq, int) or isinstance(seq, bool) or seq < 0:
            return False
        if not isinstance(pacote.get("dados_hex"), str) \
                or not pacote.get("dados_hex"):
            return False
        msg = {"tipo": "audio"}
        for campo in ("codec", "taxa", "canais", "sequencia",
                      "dados_hex"):
            if campo in pacote:
                msg[campo] = pacote[campo]
        self.pacotes_audio_recebidos += 1
        self._emitir(msg)
        return True

    def passo_cursor(self):
        """Chamada local do laço do host: um passo da captura do
        cursor vira mensagens pro controlador, só com a sessão
        ativa e o serviço de cursor assinado. A captura valida a
        forma, segura forma repetida (cursor_usar) e só avança a
        sequência quando algo muda; aqui só se confere a régua da
        sessão e se emite o que ela produziu. Sem captura, []."""
        if self.estado != "ativa" or self.cursor is None:
            return []
        if "cursor" not in self.servicos:
            return []
        if self.mostrar_cursor is not None \
                and not self.mostrar_cursor.visivel:
            return []
        try:
            mensagens = self.cursor.passo()
        except Exception:
            self.servidor.auditar("cursor_falhou", sessao=self.id)
            return []
        enviadas = [self._emitir(m) for m in mensagens or []]
        self.mensagens_cursor_enviadas += len(enviadas)
        return enviadas

    def passo_audio(self):
        """Chamada local do laço do host: um passo da captura de
        áudio vira no máximo um pacote pro controlador, só com a
        sessão ativa, a permissão de áudio e o serviço de áudio
        assinado. A captura valida a forma e segura a sequência;
        aqui só se confere a régua da sessão e se entrega pelo
        receber_audio(). Sem captura, []."""
        if self.estado != "ativa" or self.audio_host is None:
            return []
        if "audio" not in self.servicos or "audio" not in self.permissoes:
            return []
        try:
            pacote = self.audio_host.passo()
        except Exception:
            self.servidor.auditar("audio_falhou", sessao=self.id)
            return []
        if pacote is None:
            return []
        antes = len(self.saida)
        if self.receber_audio(pacote):
            self.mensagens_audio_enviadas += 1
            return self.saida[antes:]
        return []

    def _encerrar(self, motivo):
        if self.estado == "encerrada":
            return []
        if self.servidor.eleicao_codec is not None:
            # ESPEC-03 §3: encerrou, o voto sai da eleição.
            self.servidor.eleicao_codec.remover(self.id)
        if self.entrada is not None:
            # ESPEC-03 §4: ao encerrar, tudo que estava apertado é
            # solto — nenhum "soltar" chega depois do fim.
            try:
                self.entrada.encerrar_sessao()
            except Exception:
                self.servidor.auditar("entrada_encerrar_falhou",
                                      sessao=self.id)
        if self.terminal is not None:
            # ESPEC-02: no fim da sessão nenhum processo de
            # terminal fica aberto atrás do controlador.
            try:
                for msg in self.terminal.fechar_todos():
                    self._emitir(msg)
            except Exception:
                self.servidor.auditar("terminal_encerrar_falhou",
                                      sessao=self.id)
        if self.tunel is not None:
            # ESPEC-01 §3.4: no fim da sessão nenhum canal de
            # túnel fica aberto atrás do controlador.
            try:
                for msg in self.tunel.fechar_todos():
                    self._emitir(msg)
            except Exception:
                self.servidor.auditar("tunel_encerrar_falhou",
                                      sessao=self.id)
        if self.bloqueio is not None:
            # ESPEC-02 §5.2: no fim da sessão a entrada local nunca
            # fica bloqueada atrás do controlador.
            try:
                for msg in self.bloqueio.encerrar_sessao():
                    self._emitir(msg)
            except Exception:
                self.servidor.auditar("bloqueio_encerrar_falhou",
                                      sessao=self.id)
        if self.bloqueio_tela is not None:
            # ESPEC-05 §3.10: com a opção ligada, o fim da sessão
            # bloqueia o computador do host.
            try:
                for msg in self.bloqueio_tela.encerrar_sessao():
                    self._emitir(msg)
            except Exception:
                self.servidor.auditar("bloqueio_tela_encerrar_falhou",
                                      sessao=self.id)
        if self.seguir is not None:
            # ESPEC-05 §3.10: opção de exibição morre com a
            # sessão — seguir volta pro desligado.
            try:
                self.seguir.encerrar_sessao()
            except Exception:
                self.servidor.auditar("seguir_encerrar_falhou",
                                      sessao=self.id)
        if self.som is not None:
            # ESPEC-05 §3.10: desativar som morre com a sessão —
            # o som volta pro ligado (padrão).
            try:
                self.som.encerrar_sessao()
            except Exception:
                self.servidor.auditar("som_encerrar_falhou",
                                      sessao=self.id)
        if self.mostrar_cursor is not None:
            try:
                self.mostrar_cursor.encerrar_sessao()
            except Exception:
                self.servidor.auditar("mostrar_cursor_encerrar_falhou",
                                      sessao=self.id)
        if self.rolagem is not None:
            # ESPEC-05 §3.5/§3.10: o estilo de rolagem morre com
            # a sessão — volta pro padrão (automática, 100).
            try:
                self.rolagem.encerrar_sessao()
            except Exception:
                self.servidor.auditar("rolagem_encerrar_falhou",
                                      sessao=self.id)
        if self.monitor_qualidade is not None:
            # ESPEC-05 §3.10: a sobreposição morre com a sessão.
            try:
                self.monitor_qualidade.encerrar_sessao()
            except Exception:
                self.servidor.auditar(
                    "monitor_qualidade_encerrar_falhou",
                    sessao=self.id)
        if self.area_transferencia is not None:
            # ESPEC-05 §3.10: desabilitar a área morre com a
            # sessão — volta pro padrão (ativa, arquivos ligados).
            try:
                self.area_transferencia.encerrar_sessao()
            except Exception:
                self.servidor.auditar(
                    "area_transferencia_encerrar_falhou",
                    sessao=self.id)
        if self.privacidade is not None:
            # ESPEC-01/ESPEC-02 §5.2: no fim da sessão a tela local
            # nunca fica preta atrás do controlador.
            try:
                for msg in self.privacidade.encerrar_sessao():
                    self._emitir(msg)
            except Exception:
                self.servidor.auditar("privacidade_encerrar_falhou",
                                      sessao=self.id)
        if self.reinicio is not None:
            # Reinício já aceito não se desfaz no fim da sessão:
            # a sessão cai porque o aparelho reinicia.
            try:
                for msg in self.reinicio.encerrar_sessao():
                    self._emitir(msg)
            except Exception:
                self.servidor.auditar("reinicio_encerrar_falhou",
                                      sessao=self.id)
        if self.elevacao is not None:
            # Elevação já concedida não se desfaz no fim da sessão:
            # ela é do processo do host, não da sessão.
            try:
                for msg in self.elevacao.encerrar_sessao():
                    self._emitir(msg)
            except Exception:
                self.servidor.auditar("elevacao_encerrar_falhou",
                                      sessao=self.id)
        if self.opcoes is not None:
            # ESPEC-03 §7: opção de exibição morre com a sessão e o
            # espectador sai do QoS na hora.
            try:
                for msg in self.opcoes.encerrar_sessao():
                    self._emitir(msg)
            except Exception:
                self.servidor.auditar("opcoes_encerrar_falhou",
                                      sessao=self.id)
        if self.qos_sonda is not None:
            # ESPEC-03 §7: sonda morre com a sessão e o espectador
            # dela sai do QoS na hora.
            try:
                for msg in self.qos_sonda.encerrar_sessao():
                    self._emitir(msg)
            except Exception:
                self.servidor.auditar("qos_encerrar_falhou",
                                      sessao=self.id)
        if self.resolucao is not None:
            # ESPEC-03 §7/§8: no fim da sessão o monitor volta pra
            # resolução original pelo backend, sem emitir mensagem.
            try:
                for msg in self.resolucao.encerrar_sessao():
                    self._emitir(msg)
            except Exception:
                self.servidor.auditar("resolucao_encerrar_falhou",
                                      sessao=self.id)
        if self.impressora is not None:
            # Trabalho de impressão já aceito não se desfaz no fim
            # da sessão: já está com o backend do aparelho.
            try:
                for msg in self.impressora.encerrar_sessao():
                    self._emitir(msg)
            except Exception:
                self.servidor.auditar("impressora_encerrar_falhou",
                                      sessao=self.id)
        if self.display is not None:
            # ESPEC-03 §2/§7: no fim da sessão, o modo
            # quando_precisar desliga pelo backend o que a sessão
            # criou, sem emitir mensagem.
            try:
                for msg in self.display.encerrar_sessao():
                    self._emitir(msg)
            except Exception:
                self.servidor.auditar("display_encerrar_falhou",
                                      sessao=self.id)
        if self.gravacao_host is not None:
            # ESPEC-03 §7: no fim da sessão a gravação automática
            # para e o controlador recebe os totais finais.
            try:
                for msg in self.gravacao_host.encerrar_sessao():
                    self._emitir(msg)
            except Exception:
                self.servidor.auditar("gravacao_encerrar_falhou",
                                      sessao=self.id)
        if self.audio_host is not None:
            # ESPEC-03 §3: no fim da sessão a captura de áudio do
            # host é fechada — nenhum pacote sai depois do fim.
            try:
                self.audio_host.fechar()
            except Exception:
                self.servidor.auditar("audio_encerrar_falhou",
                                      sessao=self.id)
        if self.voz is not None:
            # No fim da sessão nenhuma chamada de voz fica aberta
            # atrás do controlador.
            try:
                for msg in self.voz.encerrar_sessao():
                    self._emitir(msg)
            except Exception:
                self.servidor.auditar("voz_encerrar_falhou",
                                      sessao=self.id)
        if self.clipboard is not None:
            # ESPEC-03 §5: no fim da sessão a lista de arquivos do
            # clipboard é esvaziada também do lado do par.
            for msg in self.clipboard.encerrar_sessao():
                self._emitir(msg)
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
                "modo": self.modo,
                "permissoes": list(self.permissoes),
                "permissoes_teto": list(
                    self._pendente["permissoes"]
                    if self.estado == "aguardando_aprovacao"
                    and self._pendente else self.permissoes_teto),
                "codec": self.codec,
                "codec_compartilhado": self.servidor.codec_compartilhado(),
                "eleicao_codec": self.servidor.visao_eleicao_codec(),
                "monitor": self.monitor_atual,
                "ver_todos": self.ver_todos,
                "fonte_video": self.fonte_video,
                "camera": self.camera_atual,
                "troca_lado_aceita": (
                    self.troca_lado.aceita if self.troca_lado
                    is not None else None),
                "atencao_enviadas": (
                    self.atencao.enviadas if self.atencao
                    is not None else None),
                "bloqueios_tela": (
                    self.bloqueio_tela.bloqueios if self.bloqueio_tela
                    is not None else None),
                "bloqueio_ao_encerrar": (
                    self.bloqueio_tela.ao_encerrar if self.bloqueio_tela
                    is not None else None),
                "nota": (
                    self.nota.visao() if self.nota
                    is not None else None),
                "seguir": (
                    self.seguir.visao() if self.seguir
                    is not None else None),
                "som": (
                    self.som.visao() if self.som
                    is not None else None),
                "mostrar_cursor": (
                    self.mostrar_cursor.visao() if self.mostrar_cursor
                    is not None else None),
                "monitor_qualidade": (
                    self.monitor_qualidade.visao()
                    if self.monitor_qualidade
                    is not None else None),
                "rolagem": (
                    self.rolagem.visao() if self.rolagem
                    is not None else None),
                "area_transferencia": (
                    self.area_transferencia.visao()
                    if self.area_transferencia
                    is not None else None),
                "entrada_bloqueada": (
                    self.bloqueio.bloqueado if self.bloqueio
                    is not None else None),
                "privacidade_ativa": (
                    self.privacidade.ativa if self.privacidade
                    is not None else None),
                "reinicio_estado": (
                    self.reinicio.estado if self.reinicio
                    is not None else None),
                "elevacao_estado": (
                    self.elevacao.estado if self.elevacao
                    is not None else None),
                "opcoes": (
                    self.opcoes.visao() if self.opcoes
                    is not None else None),
                "qos": (
                    self.qos_sonda.visao() if self.qos_sonda
                    is not None else None),
                "resolucao": (
                    self.resolucao.visao() if self.resolucao
                    is not None else None),
                "monitores_captura": (
                    self.monitores_captura.visao()
                    if self.monitores_captura is not None else None),
                "impressora": (
                    self.impressora.visao() if self.impressora
                    is not None else None),
                "display_virtual": (
                    self.display.visao() if self.display
                    is not None else None),
                "gravacao_host": (
                    self.gravacao_host.visao() if self.gravacao_host
                    is not None else None),
                "pastas": (
                    self.pastas.visao() if self.pastas
                    is not None else None),
                "voz": (
                    self.voz.visao() if self.voz
                    is not None else None),
                "captura_tela": (
                    self.captura_tela.visao() if self.captura_tela
                    is not None else None),
                "pedidos_quadro_chave": self.pedidos_quadro_chave,
                "desde": self.criada_em}


class ServidorSessao:
    """Orquestra as conexões atendidas e os serviços por conexão."""

    def __init__(self, config=None, ao_receber_entrada=None,
                 ao_receber_clipboard=None, fabrica_clipboard=None,
                 fabrica_arquivos=None, fabrica_cursor=None,
                 fabrica_entrada=None, fabrica_terminal=None,
                 ao_receber_chat=None, fabrica_chat=None,
                 fabrica_tunel=None, fabrica_bloqueio=None,
                 fabrica_troca_lado=None, fabrica_atencao=None,
                 fabrica_bloqueio_tela=None, fabrica_nota=None,
                 fabrica_seguir=None, fabrica_som=None,
                 fabrica_mostrar_cursor=None,
                 fabrica_area_transferencia=None,
                 fabrica_monitor_qualidade=None,
                 fabrica_rolagem=None,
                 fabrica_privacidade=None, fabrica_reinicio=None,
                 fabrica_elevacao=None,
                 fabrica_opcoes=None, fabrica_resolucao=None,
                 fabrica_impressora=None, fabrica_audio=None,
                 fabrica_pastas=None,
                 fabrica_display=None, ao_pedir_quadro_chave=None,
                 fabrica_gravacao=None, fabrica_monitores=None,
                 fabrica_caixa=None, fabrica_voz=None,
                 fabrica_captura_tela=None, fabrica_qos_sonda=None):
        self.config = config or ConfigSessao()
        self.freio = FreioLogin(self.config)
        self.sessoes = []
        # Eleição compartilhada de codec entre espectadores
        # (ESPEC-03 §3); None se o módulo irmão não carregar, e aí a
        # negociação de cada login volta a ser a individual.
        self.eleicao_codec = _carregar_eleicao_codec()
        self.auditoria = []  # linhas simples, sem senha nem prova
        self.ao_receber_entrada = ao_receber_entrada
        self.ao_receber_clipboard = ao_receber_clipboard
        # fabrica_clipboard(sessao) -> SincronizadorClipboard do host
        # (recriacao/captura/vd_clipboard.py); None = comportamento
        # antigo, só pelo callback acima.
        self.fabrica_clipboard = fabrica_clipboard
        # fabrica_arquivos(sessao) -> GerenciadorArquivos do host
        # (recriacao/transporte/vd_arquivos.py); None = os tipos da
        # transferência recebem arquivos_indisponivel.
        self.fabrica_arquivos = fabrica_arquivos
        # fabrica_cursor(sessao) -> CapturaCursorHost do host
        # (recriacao/captura/vd_captura_cursor.py); None = nenhuma
        # mensagem de cursor sai das sessões.
        self.fabrica_cursor = fabrica_cursor
        # fabrica_entrada(sessao) -> EntradaSessao do host
        # (recriacao/captura/vd_entrada_sessao.py); None = entrada
        # só pelo callback ao_receber_entrada, como antes.
        self.fabrica_entrada = fabrica_entrada
        # fabrica_terminal(sessao) -> GerenciadorTerminais do host
        # (recriacao/servidor/vd_servidor_terminal.py); None = os
        # tipos de terminal recebem terminal_indisponivel.
        self.fabrica_terminal = fabrica_terminal
        # ao_receber_chat(sessao, msg): caminho antigo do chat, só
        # quando não há fábrica de conversa.
        self.ao_receber_chat = ao_receber_chat
        # fabrica_chat(sessao) -> ConversaChat do host
        # (recriacao/servidor/vd_servidor_chat.py); None = chat só
        # pelo callback acima, ou chat_indisponivel sem ele.
        self.fabrica_chat = fabrica_chat
        # fabrica_bloqueio(sessao) -> BloqueioEntradaHost do host
        # (recriacao/servidor/vd_servidor_bloqueio.py); None = o
        # tipo bloquear_entrada recebe bloqueio_indisponivel.
        self.fabrica_bloqueio = fabrica_bloqueio
        # fabrica_troca_lado(sessao) -> TrocaLadoHost do host
        # (recriacao/servidor/vd_servidor_troca_lado.py); None = o
        # tipo trocar_lado recebe troca_lado_indisponivel.
        self.fabrica_troca_lado = fabrica_troca_lado
        # fabrica_atencao(sessao) -> AtencaoSeguraHost do host
        # (recriacao/servidor/vd_servidor_atencao.py); None = o
        # tipo ctrl_alt_del recebe atencao_indisponivel.
        self.fabrica_atencao = fabrica_atencao
        # fabrica_bloqueio_tela(sessao) -> BloqueioTelaHost do
        # host (recriacao/servidor/vd_servidor_bloqueio_tela.py);
        # None = o tipo bloquear_tela recebe
        # bloqueio_tela_indisponivel.
        self.fabrica_bloqueio_tela = fabrica_bloqueio_tela
        # fabrica_nota(sessao) -> NotaSessaoHost do host
        # (recriacao/servidor/vd_servidor_nota.py); None = os
        # tipos nota_pedir/nota_sessao recebem nota_indisponivel.
        self.fabrica_nota = fabrica_nota
        # fabrica_seguir(sessao) -> SeguirHost do host
        # (recriacao/servidor/vd_servidor_seguir.py); None = o
        # tipo seguir_definir recebe seguir_indisponivel.
        self.fabrica_seguir = fabrica_seguir
        # fabrica_som(sessao) -> SomHost do host
        # (recriacao/servidor/vd_servidor_som.py); None = o
        # tipo som_definir recebe som_indisponivel.
        self.fabrica_som = fabrica_som
        # fabrica_mostrar_cursor(sessao) -> MostrarCursorHost do
        # host (recriacao/servidor/vd_servidor_mostrar_cursor.py);
        # None = o tipo cursor_mostrar_definir recebe
        # mostrar_cursor_indisponivel.
        self.fabrica_mostrar_cursor = fabrica_mostrar_cursor
        # fabrica_area_transferencia(sessao) ->
        # AreaTransferenciaHost do host
        # (recriacao/servidor/vd_servidor_area_transferencia.py);
        # None = o tipo clipboard_definir recebe
        # area_transferencia_indisponivel.
        self.fabrica_area_transferencia = fabrica_area_transferencia
        # fabrica_monitor_qualidade(sessao) -> MonitorQualidadeHost
        # do host (recriacao/servidor/
        # vd_servidor_monitor_qualidade.py); None = os tipos
        # monitor_qualidade_* recebem
        # monitor_qualidade_indisponivel.
        self.fabrica_monitor_qualidade = fabrica_monitor_qualidade
        # fabrica_rolagem(sessao) -> RolagemHost do host
        # (recriacao/servidor/vd_servidor_rolagem.py); None = o
        # tipo rolagem_definir recebe rolagem_indisponivel.
        self.fabrica_rolagem = fabrica_rolagem
        # fabrica_privacidade(sessao) -> PrivacidadeHost do host
        # (recriacao/servidor/vd_servidor_privacidade.py); None = o
        # tipo privacidade recebe privacidade_indisponivel.
        self.fabrica_privacidade = fabrica_privacidade
        # fabrica_reinicio(sessao) -> ReinicioHost do host
        # (recriacao/servidor/vd_servidor_reinicio.py); None = o
        # tipo reiniciar recebe reinicio_indisponivel.
        self.fabrica_reinicio = fabrica_reinicio
        # fabrica_elevacao(sessao) -> ElevacaoHost do host
        # (recriacao/servidor/vd_servidor_elevacao.py); None = o
        # tipo elevar recebe elevacao_indisponivel.
        self.fabrica_elevacao = fabrica_elevacao
        # fabrica_opcoes(sessao) -> OpcoesSessaoHost do host
        # (recriacao/servidor/vd_servidor_opcoes.py); None = o
        # tipo opcoes recebe opcoes_indisponivel.
        self.fabrica_opcoes = fabrica_opcoes
        # fabrica_resolucao(sessao) -> ResolucaoHost do host
        # (recriacao/servidor/vd_servidor_resolucao.py); None = o
        # tipo resolucao recebe resolucao_indisponivel.
        self.fabrica_resolucao = fabrica_resolucao
        # fabrica_monitores(sessao) -> MonitoresHost do host
        # (recriacao/servidor/vd_servidor_monitores.py); None = o
        # tipo capturar_monitores recebe monitores_indisponivel.
        self.fabrica_monitores = fabrica_monitores
        # fabrica_caixa(sessao) -> CaixaMensagemHost do host
        # (recriacao/servidor/vd_servidor_caixa.py); None = o
        # tipo caixa_mensagem_resposta recebe
        # caixa_indisponivel e nenhuma caixa sai das sessões.
        self.fabrica_caixa = fabrica_caixa
        # fabrica_voz(sessao) -> ChamadaVozHost do host
        # (recriacao/servidor/vd_servidor_voz.py); None = os
        # tipos de chamada de voz recebem voz_indisponivel.
        self.fabrica_voz = fabrica_voz
        # fabrica_captura_tela(sessao) -> CapturaTelaHost do host
        # (recriacao/servidor/vd_servidor_captura_tela.py); None =
        # o tipo captura_tela_pedir recebe
        # captura_tela_indisponivel.
        self.fabrica_captura_tela = fabrica_captura_tela
        # fabrica_display(sessao) -> DisplayHost do host
        # (recriacao/servidor/vd_servidor_display.py); None = o
        # tipo display_virtual recebe display_indisponivel.
        self.fabrica_display = fabrica_display
        # fabrica_impressora(sessao) -> ImpressoraHost do host
        # (recriacao/servidor/vd_servidor_impressora.py); None = o
        # tipo imprimir recebe impressora_indisponivel.
        self.fabrica_impressora = fabrica_impressora
        # fabrica_tunel(sessao) -> GerenciadorTuneis do host
        # (recriacao/servidor/vd_servidor_tunel.py); None = os
        # tipos de túnel recebem tunel_indisponivel.
        self.fabrica_tunel = fabrica_tunel
        # ao_pedir_quadro_chave(sessao, monitor, motivo): retorno
        # da montagem pro CodificadorServidor.pedir_chave(); None =
        # o tipo pedir_quadro_chave recebe
        # quadro_chave_indisponivel e nenhuma solicitação automática
        # (assinatura de vídeo, troca de monitor/fonte) sai.
        self.ao_pedir_quadro_chave = ao_pedir_quadro_chave
        # fabrica_gravacao(sessao) -> GravacaoHost do host
        # (recriacao/servidor/vd_servidor_gravacao.py); None =
        # nenhuma gravação automática de host nas sessões.
        self.fabrica_gravacao = fabrica_gravacao
        # fabrica_pastas(sessao) -> PastasHost do host
        # (recriacao/servidor/vd_servidor_pastas.py); None = os
        # tipos pasta_* recebem pastas_indisponivel.
        self.fabrica_pastas = fabrica_pastas
        # fabrica_audio(sessao) -> CapturaAudioHost do host
        # (recriacao/servidor/vd_servidor_audio.py); None = nenhuma
        # captura de áudio sai das sessões (publicar_audio segue).
        self.fabrica_audio = fabrica_audio
        # fabrica_qos_sonda(sessao) -> SondaQosHost do host
        # (recriacao/servidor/vd_servidor_qos_sonda.py); None = o
        # tipo qos_sonda recebe qos_indisponivel e o test_delay
        # segue só medindo no controlador, sem adaptar nada.
        self.fabrica_qos_sonda = fabrica_qos_sonda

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

    def passo_terminal(self):
        """Um passo de terminal em cada sessão ativa inscrita;
        devolve quantas mensagens de terminal saíram no total."""
        return sum(len(s.passo_terminal()) for s in list(self.sessoes))

    def passo_tunel(self):
        """Um passo de túnel em cada sessão ativa inscrita;
        devolve quantas mensagens de túnel saíram no total."""
        return sum(len(s.passo_tunel()) for s in list(self.sessoes))

    def publicar_quadro(self, quadro):
        """Distribui um quadro pras sessões ativas inscritas nele."""
        return sum(1 for s in list(self.sessoes)
                   if s.receber_quadro(quadro))

    def passo_cursor(self):
        """Um passo de cursor em cada sessão ativa inscrita;
        devolve quantas mensagens de cursor saíram no total."""
        return sum(len(s.passo_cursor()) for s in list(self.sessoes))

    def passo_audio(self):
        """Um passo de áudio em cada sessão ativa inscrita;
        devolve quantas mensagens de áudio saíram no total."""
        return sum(len(s.passo_audio()) for s in list(self.sessoes))

    def passo_qos_sem_resposta(self):
        """Um passo de sonda sem resposta em cada sessão ativa;
        devolve quantas mensagens qos_estado saíram no total."""
        return sum(len(s.passo_qos_sem_resposta())
                   for s in list(self.sessoes))

    def publicar_audio(self, pacote):
        """Distribui um pacote de áudio do host pras sessões
        ativas inscritas no serviço de áudio."""
        return sum(1 for s in list(self.sessoes)
                   if s.receber_audio(pacote))

    def codec_compartilhado(self):
        """Codec que vale pros espectadores ativos (ESPEC-03 §3),
        ou None sem eleição ou sem espectador ativo."""
        if self.eleicao_codec is None:
            return None
        return self.eleicao_codec.codec_compartilhado(
            self.config.codecs_codificar)

    def visao_eleicao_codec(self):
        """Resumo da eleição de codec (votos e contadores), ou
        None sem o módulo da eleição."""
        if self.eleicao_codec is None:
            return None
        return self.eleicao_codec.visao()

    def listar_cm(self):
        return [s.visao_cm() for s in self.sessoes]

    def encerrar_todas(self, motivo="servidor_parando"):
        for s in list(self.sessoes):
            s._encerrar(motivo)

