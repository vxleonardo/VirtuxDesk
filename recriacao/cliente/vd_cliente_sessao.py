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
- responde ao desafio sem trafegar a senha: guarda só o hash dela e
  monta a prova sha256(sal + desafio + hash_da_senha), a mesma fórmula
  que o lado controlado confere; senha e prova nunca entram no
  histórico público da sessão;
- espera a aprovação local do outro lado quando o servidor anuncia
  login_pendente, sem tentar de novo por conta própria;
- ao receber login_ok, confere se o codec devolvido está entre os que
  este cliente decodifica de verdade e guarda permissões efetivas,
  plataforma e monitores do par (o monitor atual começa no primeiro
  monitor anunciado);
- sessão dedicada de transferência de arquivos (ESPEC-03 §6): com
  modo_sessao="arquivo" na configuração, o login pede esse modo e a
  sessão ativa sem codec de vídeo, só com a permissão de arquivo;
  assinar outro serviço falha aqui mesmo
  (servico_fora_do_modo_arquivo) antes de sair pro host;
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
- modo de teclado viaja na entrada (ESPEC-03 §4): enviar_entrada
  aceita modo_teclado (mapa/traduzido/legado) e o põe na mensagem;
  o host aplica a decisão do módulo de modos da captura ao injetar.
  Modo fora da lista falha aqui (modo_teclado_desconhecido) e nada
  sai. Sem o argumento, a mensagem é a de sempre.
- entrada respeita o serviço assinado (ESPEC-03 §4): toque e caneta
  (ESPEC-02 §5.2) viajam no mesmo enviar_entrada, como evento com
  tipo_evento toque/caneta; enviar_entrada
  só sai com a permissão efetiva de teclado E o serviço de entrada
  assinado; sem a assinatura, o pedido nem sai daqui, porque o host
  com o serviço de entrada ligado o recusaria na porta.
- encerra dos dois lados: pedido local emite o encerramento, e
  encerrada/erro do par fecham a máquina de estados sem reabrir.
- clipboard da sessão ligado de verdade (ESPEC-03 §5): com a
  fábrica de clipboard injetada na configuração, as mensagens
  clipboard/clipboard_multi/clipboard_arquivos/
  clipboard_arquivos_limpar vindas do host passam pelo
  SincronizadorClipboard da captura (validação, marcador de dono
  anti-eco e lista de arquivos) e o sentido controlador -> host
  sai por observar_clipboard() / anunciar_arquivos_clipboard(),
  sempre com a permissão efetiva e o serviço de clipboard
  assinado; o fim da sessão esvazia a lista de arquivos do par.
  Sem a fábrica, clipboard do host segue desconhecido, como antes.
- transferência de arquivos ligada de verdade (ESPEC-03 §6): com
  a fábrica de arquivos injetada na configuração, as mensagens
  arquivo_inicio/arquivo_bloco/arquivo_confirmacao/
  arquivo_cancelar vindas do host passam pelo GerenciadorArquivos
  do transporte (trabalhos com blocos, confirmação por
  deslocamento, retomada e cancelamento por trabalho), sempre com
  a permissão efetiva e o serviço de arquivo assinado; o sentido
  controlador -> host sai por iniciar_envio_arquivo() /
  proximo_bloco_arquivo() / cancelar_arquivo(). Sem a fábrica, os
  quatro tipos seguem desconhecidos, como antes.
- cursor da sessão ligado de verdade (ESPEC-03 §3, §4 e §8): com a
  fábrica de cursor injetada na configuração, as mensagens
  cursor_forma/cursor_usar/cursor_posicao/cursor_visivel vindas
  do host passam pelo CursorRemoto do cliente (forma em cache por
  identificador, posição com sequência própria), sempre com o
  serviço de cursor assinado — o cursor não tem permissão própria
  na grade; na exibicao_alterada, a posição é reenviada já no
  referencial do novo monitor pelo ao_trocar_monitor do cursor.
  Sem a fábrica, os quatro tipos seguem desconhecidos, como antes.
- áudio da sessão ligado de verdade (ESPEC-03 §3 e §8): com a
  fábrica de áudio injetada na configuração, os pacotes de áudio
  vindos do host (serviço próprio, separado do vídeo, sequência
  própria) passam pelo TocadorAudioCliente do cliente (fila de
  jitter, ocultação de buraco, volume e mudo), sempre com a
  permissão efetiva e o serviço de áudio assinado; o fim da sessão
  drena a fila e fecha o tocador. Sem a fábrica, o tipo áudio
  segue desconhecido, como antes.
- permissões atualizadas no meio da sessão (ESPEC-02 §5.2 e
  ESPEC-03 §7): com a fábrica de permissões injetada na
  configuração, a grade do login semeia as PermissoesRemotas do
  cliente (vd_cliente_permissoes.py) e o tipo
  permissoes_atualizadas que o host emite ao ajustar a grade na
  ativa é validado por ela (nomes conhecidos, ordem canônica,
  campo desconhecido ou com cara de segredo recusa sem mudar
  nada) e copiado pra grade do núcleo — é essa grade que trava
  teclado, clipboard, arquivo, terminal, túnel e o resto nas
  verificações locais, então revogar e conceder valem na hora.
  Sem a fábrica, o tipo recebe permissoes_indisponivel.

- terminal da sessão ligado de verdade (ESPEC-01 §3.2 e ESPEC-02,
  TerminalAction/TerminalResponse): com a fábrica de terminal
  injetada na configuração, as mensagens terminal_aberto/
  terminal_saida/terminal_fechado vindas do host passam pelo
  TerminalRemoto do cliente (tamanho confirmado, texto com teto e
  estado por terminal), sempre com a permissão efetiva e o serviço
  de terminal assinado; os pedidos locais saem por abrir_terminal()
  / enviar_dados_terminal() / redimensionar_terminal() /
  fechar_terminal(), pela mesma régua. Sem a fábrica, as mensagens
  marcam terminal_indisponivel.

- modo privacidade ligado de verdade (ESPEC-01, ESPEC-02 §5.2 e
  ESPEC-05 §3.5/§3.7): com a fábrica de privacidade injetada na
  configuração, o tipo privacidade_estado vindo do host passa pela
  PrivacidadeRemota do cliente (vd_cliente_privacidade.py: forma
  validada, campo com cara de segredo recusado, estado e suporte só
  mudam com a confirmação do host), sempre com a permissão efetiva;
  o pedido local sai por definir_privacidade(), pela mesma régua.
  Sem a fábrica, as mensagens marcam privacidade_indisponivel.

- reinício remoto ligado de verdade (ESPEC-02 §5.2 e ESPEC-05
  §3.5/§3.7 item 11): com a fábrica de reinício injetada na
  configuração, o tipo reiniciar_estado vindo do host passa pelo
  ReinicioRemoto do cliente (vd_cliente_reinicio.py: forma
  validada, campo com cara de segredo recusado, estado só muda
  com a confirmação do host), sempre com a permissão efetiva
  reiniciar; o pedido local sai por pedir_reiniciar(), que exige
  a confirmação literal em booleano True, pela mesma régua. Sem
  a fábrica, as mensagens marcam reinicio_indisponivel.

- elevação de privilégio ligada de verdade (ESPEC-02 §5.2 e
  ESPEC-05 §3.7 item 1): com a fábrica de elevação injetada na
  configuração, o tipo elevacao_estado vindo do host passa pela
  ElevacaoRemota do cliente (vd_cliente_elevacao.py: forma
  validada, campo com cara de segredo recusado, estado só muda
  com a confirmação do host), sempre com a permissão efetiva
  teclado; o pedido local sai por pedir_elevar(), sem credencial
  nenhuma — quem confirma é a pessoa no aparelho. Sem a fábrica,
  as mensagens marcam elevacao_indisponivel.

- opções de exibição ligadas de verdade (ESPEC-02 §5.2 e ESPEC-03
  §7): com a fábrica de opções injetada na configuração, o tipo
  opcoes_estado vindo do host passa pelas OpcoesRemotas do cliente
  (vd_cliente_opcoes.py: mesma validação do host, campo com cara
  de segredo recusado, estado só muda com a confirmação do host);
  o pedido local sai por definir_opcoes(), pela mesma régua.
  Opções não têm permissão própria: são preferência de quem
  assiste. Sem a fábrica, as mensagens marcam opcoes_indisponivel.

- resolução do monitor ligada de verdade (ESPEC-02 §5.2 e
  ESPEC-03 §7/§8): com a fábrica de resolução injetada na
  configuração, o tipo resolucao_estado vindo do host passa pela
  ResolucaoRemota do cliente (vd_cliente_resolucao.py: mesma
  validação do host, campo com cara de segredo recusado,
  geometria só muda com a confirmação do host); o pedido local
  sai por definir_resolucao(), que exige a sessão ativa, o
  serviço de exibição assinado e um monitor conhecido. Sem a
  fábrica, as mensagens marcam resolucao_indisponivel.

- recaptura de monitores ligada de verdade (ESPEC-02 §5.2
  CaptureDisplays e ESPEC-03 §8): com a fábrica de monitores
  injetada na configuração, o tipo monitores_estado vindo do host
  passa pelos MonitoresRemotos do cliente
  (vd_cliente_monitores.py: mesma validação do host, campo com
  cara de segredo recusado, lista só muda com a confirmação do
  host); o pedido local sai por capturar_monitores(), que exige a
  sessão ativa e o serviço de exibição assinado. Sem a fábrica,
  as mensagens marcam monitores_indisponivel.

- caixa de mensagem ligada de verdade (ESPEC-02 §5.2 MessageBox e
  BackNotification): com a fábrica de caixa injetada na
  configuração, os tipos caixa_mensagem, caixa_mensagem_cancelada
  e caixa_mensagem_confirmada vindos do host passam pela
  CaixaMensagemCliente do cliente (vd_cliente_caixa.py: forma
  fechada validada, uma pendente por vez, campo com cara de
  segredo recusado); a interface desenha a pendente de
  visao_caixa() e a escolha sai por responder_caixa_mensagem(),
  que exige a sessão ativa. Sem a fábrica, as mensagens marcam
  caixa_indisponivel.

- chamada de voz ligada de verdade: com a fábrica de voz injetada
  na configuração, o pedido local sai por pedir_chamada_voz() pela
  ChamadaVozRemota do cliente (vd_cliente_voz.py: uma chamada por
  vez, estados aguardando/ativa/recusada/encerrada, campo
  desconhecido ou com cara de segredo recusado sem mudar o
  estado), o tipo chamada_voz_estado vindo do host passa por ela
  (ativa/recusada só com pedido aguardando) e o encerramento local
  sai por encerrar_chamada_voz(); a interface lê o estado de
  visao_voz() e de visao_local(). Sem a fábrica, os pedidos e as
  mensagens marcam voz_indisponivel. Não é o áudio de reprodução
  do host: é a conversa entre as duas pessoas, e sem aceite não
  há canal de voz.

- captura de tela ligada de verdade (ESPEC-01 §6): com a fábrica
  de captura de tela injetada na configuração, o pedido local
  sai por pedir_captura_tela() pela CapturaTelaRemota do cliente
  (vd_cliente_captura_tela.py: um pedido por vez, foto só aceita
  casando com o monitor pendente, dimensões, formato png/jpeg e
  base64 de até 20 MiB validados), o tipo captura_tela vindo do
  host passa por ela e a interface lê os metadados de
  visao_captura_tela() e os dados de dados_captura_tela(). Sem a
  fábrica, os pedidos e as mensagens marcam
  captura_tela_indisponivel. Não mexe no fluxo contínuo de
  vídeo: é uma foto parada do monitor pedido.

- impressora remota ligada de verdade (ESPEC-02 §5.2): com a
  fábrica de impressora injetada na configuração, o tipo
  impressora_estado vindo do host passa pela ImpressoraRemota do
  cliente (vd_cliente_impressora.py: mesma validação do host,
  campo com cara de segredo ou desconhecido recusado, trabalho
  só entra nos aceitos com a confirmação do host); o pedido
  local sai por imprimir(), que exige a sessão ativa e a
  permissão efetiva impressora. Sem a fábrica, as mensagens
  marcam impressora_indisponivel.

- gravação automática do host ligada de verdade (ESPEC-03 §7 e
  ESPEC-02 §5.2): com a fábrica de gravação do host injetada na
  configuração, o tipo gravacao_host_estado vindo do host passa
  pela GravacaoHostRemota do cliente (vd_cliente_gravacao_host.py:
  forma validada, campo com cara de segredo ou desconhecido
  recusado, estado só muda com o aviso do host), sempre com a
  permissão efetiva gravacao. A gravação é política do aparelho:
  o controlador não pede nem liga — só fica sabendo que o host
  está gravando e com quais totais parou. Sem a fábrica, as
  mensagens marcam gravacao_host_indisponivel.

- display virtual ligado de verdade (ESPEC-03 §2/§7): com a
  fábrica de display injetada na configuração, o tipo
  display_virtual_estado vindo do host passa pelo DisplayRemoto
  do cliente (vd_cliente_display.py: mesma validação do host,
  campo com cara de segredo ou desconhecido recusado, monitor só
  entra nos ligados com a confirmação do host); os pedidos locais
  saem por criar_display_virtual() / trocar_modo_display_virtual()
  / desligar_display_virtual(), que exigem a sessão ativa e o
  serviço de exibição assinado. Display não tem permissão própria
  na grade. Sem a fábrica, as mensagens marcam
  display_indisponivel.

- pedido de quadro-chave ligado de verdade (ESPEC-03 §1, §3 e
  §8): o decodificador marca precisa_chave ao receber delta sem
  chave ou buraco na sequência, mas o cliente não tinha como
  pedir a chave — o vídeo só voltava no próximo quadro-chave do
  intervalo do codificador. O pedido local pedir_quadro_chave()
  só vale com a sessão ativa e o serviço de vídeo assinado,
  valida o monitor contra os anunciados ("todos" só no modo ver
  todos) e a confirmação quadro_chave_pedido do host é contada
  em quadros_chave_confirmados; pedido pendente não finge que a
  chave já chegou.

- chat da sessão ligado de verdade (ESPEC-01 e ESPEC-05 §3.15):
  com a fábrica de chat injetada na configuração, o tipo chat
  vindo do host passa pelo ChatRemoto do cliente
  (vd_cliente_chat.py: texto validado, campo com cara de segredo
  recusado, não lidas do prestador), sempre com o serviço de chat
  assinado; o pedido local sai por enviar_chat(), pela mesma
  régua. Sem a fábrica, as mensagens marcam chat_indisponivel.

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
import time

CODECS_DECODIFICAR_PADRAO = ("VP9", "VP8", "AV1", "H264", "H265")

SERVICOS = ("video", "audio", "entrada", "clipboard", "exibicao",
            "arquivo", "terminal", "cursor", "chat", "tunel")

# Modos de teclado do controlador (ESPEC-03 §4), espelho da lista de
# vd_injecao_teclado da captura: o host valida de novo ao receber.
MODOS_TECLADO = ("mapa", "traduzido", "legado")

# Tipos de mensagem do serviço de clipboard (ESPEC-03 §5).
TIPOS_CLIPBOARD = ("clipboard", "clipboard_multi", "clipboard_arquivos",
                   "clipboard_arquivos_limpar")

# Tipos de mensagem da transferência de arquivos (ESPEC-03 §6).
TIPOS_ARQUIVO = ("arquivo_inicio", "arquivo_bloco",
                 "arquivo_confirmacao", "arquivo_cancelar")

# Tipos de mensagem do serviço de terminal vindos do host
# (ESPEC-01 §3.2, ESPEC-02: TerminalResponse).
TIPOS_TERMINAL = ("terminal_aberto", "terminal_saida",
                  "terminal_fechado")

# Tipos de mensagem do serviço de túnel vindos do host
# (ESPEC-01 §3.2/§3.4, ESPEC-02).
TIPOS_TUNEL = ("tunel_aberto", "tunel_dados", "tunel_fechado")

# Tipos de mensagem do serviço de cursor (ESPEC-03 §3, §4 e §8).
TIPOS_CURSOR = ("cursor_forma", "cursor_usar", "cursor_posicao",
                "cursor_visivel")

# Permissão que cada tipo de pedido exige, nas permissões efetivas.
PERMISSAO_DO_PEDIDO = {"entrada": "teclado", "clipboard": "clipboard",
                       "arquivo": "arquivo"}


def hash_senha(senha):
    """Hash da senha, igual ao que o lado controlado guarda."""
    return hashlib.sha256(senha.encode("utf-8")).hexdigest()


def gerar_prova(senha_hash, sal, desafio):
    """Prova enviada no login: sha256(sal:desafio:hash_da_senha)."""
    base = f"{sal}:{desafio}:{senha_hash}".encode("utf-8")
    return hashlib.sha256(base).hexdigest()


class ConfigCliente:
    def __init__(self, senha=None, senha_hash=None, nome=None,
                 sistema=None, decodifica=None, prefere_codec="VP9",
                 quer_i444=False, permissoes=None,
                 timeout_resposta=30.0, relogio=None,
                 ao_receber_quadro=None, codigo_2fa=None,
                 fabrica_clipboard=None, fabrica_arquivos=None,
                 fabrica_audio=None, fabrica_cursor=None,
                 fabrica_terminal=None, fabrica_chat=None,
                 fabrica_gravacao=None, fabrica_tunel=None,
                 fabrica_bloqueio=None, fabrica_troca_lado=None,
                 fabrica_atencao=None, fabrica_bloqueio_tela=None,
                 fabrica_nota=None, fabrica_seguir=None,
                 fabrica_som=None, fabrica_mostrar_cursor=None,
                 fabrica_area_transferencia=None,
                 fabrica_monitor_qualidade=None,
                 fabrica_rolagem=None,
                 fabrica_permissoes=None,
                 fabrica_privacidade=None,
                 fabrica_reinicio=None, fabrica_elevacao=None,
                 fabrica_opcoes=None,
                 fabrica_resolucao=None, fabrica_impressora=None,
                 fabrica_display=None, fabrica_gravacao_host=None,
                 fabrica_pastas=None, fabrica_monitores=None,
                 fabrica_caixa=None, fabrica_voz=None,
                 fabrica_captura_tela=None, modo_sessao="remoto"):
        if senha is not None and senha_hash is not None:
            raise ValueError("informe senha ou senha_hash, nao os dois")
        self.senha_hash = (senha_hash if senha_hash is not None
                           else hash_senha(senha) if senha is not None
                           else None)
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
        # fabrica_clipboard(cliente) -> SincronizadorClipboard do
        # controlador (recriacao/captura/vd_clipboard.py); None =
        # clipboard do host nao e tratado, como antes.
        self.fabrica_clipboard = fabrica_clipboard
        # fabrica_arquivos(cliente) -> GerenciadorArquivos do
        # controlador (recriacao/transporte/vd_arquivos.py); None =
        # transferência do host nao e tratada, como antes.
        self.fabrica_arquivos = fabrica_arquivos
        # fabrica_audio(cliente) -> TocadorAudioCliente do
        # controlador (recriacao/cliente/vd_cliente_audio.py); None =
        # áudio do host nao e tratado, como antes.
        self.fabrica_audio = fabrica_audio
        # fabrica_cursor(cliente) -> CursorRemoto do controlador
        # (recriacao/cliente/vd_cliente_cursor.py); None = cursor
        # do host nao e tratado, como antes.
        self.fabrica_cursor = fabrica_cursor
        # fabrica_terminal(cliente) -> TerminalRemoto do
        # controlador (recriacao/cliente/vd_cliente_terminal.py);
        # None = terminal do host nao e tratado, como antes.
        self.fabrica_terminal = fabrica_terminal
        # fabrica_chat(cliente) -> ChatRemoto do controlador
        # (recriacao/cliente/vd_cliente_chat.py); None = chat do
        # host nao e tratado, como antes.
        self.fabrica_chat = fabrica_chat
        # fabrica_gravacao(cliente) -> GravadorSessao do controlador
        # (recriacao/cliente/vd_cliente_gravacao.py); None = gravacao
        # da sessao nao tratada, como antes.
        self.fabrica_gravacao = fabrica_gravacao
        # fabrica_bloqueio(cliente) -> BloqueioRemoto do
        # controlador (recriacao/cliente/vd_cliente_bloqueio.py);
        # None = bloqueio do host nao e tratado, como antes.
        self.fabrica_bloqueio = fabrica_bloqueio
        # fabrica_troca_lado(cliente) -> TrocaLadoRemota do
        # controlador (recriacao/cliente/vd_cliente_troca_lado.py);
        # None = troca de lado do host nao e tratada, como antes.
        self.fabrica_troca_lado = fabrica_troca_lado
        # fabrica_bloqueio_tela(cliente) -> BloqueioTelaRemota
        # do controlador
        # (recriacao/cliente/vd_cliente_bloqueio_tela.py); None =
        # o tipo bloquear_tela recebe bloqueio_tela_indisponivel
        # e enviar_bloquear_tela() monta o pedido cru.
        self.fabrica_bloqueio_tela = fabrica_bloqueio_tela
        # fabrica_nota(cliente) -> NotaSessaoRemota do controlador
        # (recriacao/cliente/vd_cliente_nota.py); None = o tipo
        # nota_sessao recebe nota_indisponivel e pedir_nota()/
        # enviar_nota() montam os pedidos crus.
        self.fabrica_nota = fabrica_nota
        # fabrica_seguir(cliente) -> SeguirRemoto do controlador
        # (recriacao/cliente/vd_cliente_seguir.py); None = o
        # tipo seguir_estado recebe seguir_indisponivel e
        # definir_seguir() monta o pedido cru.
        self.fabrica_seguir = fabrica_seguir
        # fabrica_som(cliente) -> SomRemoto do controlador
        # (recriacao/cliente/vd_cliente_som.py); None = o
        # tipo som_estado recebe som_indisponivel e
        # definir_som() monta o pedido cru.
        self.fabrica_som = fabrica_som
        # fabrica_mostrar_cursor(cliente) -> MostrarCursorRemoto
        # (recriacao/cliente/vd_cliente_mostrar_cursor.py); None =
        # o tipo cursor_mostrar_estado recebe
        # mostrar_cursor_indisponivel e definir_mostrar_cursor()
        # monta o pedido cru.
        self.fabrica_mostrar_cursor = fabrica_mostrar_cursor
        # fabrica_area_transferencia(cliente) ->
        # AreaTransferenciaRemota do controlador
        # (recriacao/cliente/vd_cliente_area_transferencia.py);
        # None = o tipo clipboard_estado recebe
        # area_transferencia_indisponivel e
        # definir_area_transferencia() sai cru, como antes.
        self.fabrica_area_transferencia = fabrica_area_transferencia
        # fabrica_monitor_qualidade(cliente) ->
        # MonitorQualidadeRemoto do controlador
        # (recriacao/cliente/vd_cliente_monitor_qualidade.py);
        # None = o tipo monitor_qualidade_estado recebe
        # monitor_qualidade_indisponivel e
        # definir_monitor_qualidade() monta o pedido cru.
        self.fabrica_monitor_qualidade = fabrica_monitor_qualidade
        # fabrica_rolagem(cliente) -> RolagemRemota do
        # controlador (recriacao/cliente/vd_cliente_rolagem.py);
        # None = o tipo rolagem_estado recebe
        # rolagem_indisponivel e definir_rolagem() monta o
        # pedido cru.
        self.fabrica_rolagem = fabrica_rolagem
        # fabrica_permissoes(cliente) -> PermissoesRemotas do
        # controlador (recriacao/cliente/vd_cliente_permissoes.py);
        # None = o tipo permissoes_atualizadas recebe
        # permissoes_indisponivel e a grade local fica a do login.
        self.fabrica_permissoes = fabrica_permissoes
        # fabrica_atencao(cliente) -> AtencaoSeguraRemota do
        # controlador (recriacao/cliente/vd_cliente_atencao.py);
        # None = atenção segura do host nao e tratada, como antes.
        self.fabrica_atencao = fabrica_atencao
        # fabrica_privacidade(cliente) -> PrivacidadeRemota do
        # controlador (recriacao/cliente/vd_cliente_privacidade.py);
        # None = privacidade do host nao e tratada, como antes.
        self.fabrica_privacidade = fabrica_privacidade
        # fabrica_reinicio(cliente) -> ReinicioRemoto do
        # controlador (recriacao/cliente/vd_cliente_reinicio.py);
        # None = reinicio do host nao e tratado, como antes.
        self.fabrica_reinicio = fabrica_reinicio
        # fabrica_elevacao(cliente) -> ElevacaoRemota do
        # controlador (recriacao/cliente/vd_cliente_elevacao.py);
        # None = elevacao do host nao e tratada, como antes.
        self.fabrica_elevacao = fabrica_elevacao
        # fabrica_opcoes(cliente) -> OpcoesRemotas do controlador
        # (recriacao/cliente/vd_cliente_opcoes.py); None = opcoes
        # do host nao sao tratadas, como antes.
        self.fabrica_opcoes = fabrica_opcoes
        # fabrica_resolucao(cliente) -> ResolucaoRemota do
        # controlador (recriacao/cliente/vd_cliente_resolucao.py);
        # None = resolucao do host nao e tratada, como antes.
        self.fabrica_resolucao = fabrica_resolucao
        # fabrica_monitores(cliente) -> MonitoresRemotos do
        # controlador (recriacao/cliente/vd_cliente_monitores.py);
        # None = monitores recapturados do host nao sao tratados,
        # como antes.
        self.fabrica_monitores = fabrica_monitores
        # fabrica_caixa(cliente) -> CaixaMensagemCliente do
        # controlador (recriacao/cliente/vd_cliente_caixa.py);
        # None = caixa de mensagem do host nao e tratada, como
        # antes.
        self.fabrica_caixa = fabrica_caixa
        # fabrica_voz(cliente) -> ChamadaVozRemota do controlador
        # (recriacao/cliente/vd_cliente_voz.py); None = chamada
        # de voz nao e tratada, como antes.
        self.fabrica_voz = fabrica_voz
        # fabrica_captura_tela(cliente) -> CapturaTelaRemota do
        # controlador (recriacao/cliente/vd_cliente_captura_tela.py);
        # None = captura de tela nao e tratada, como antes.
        self.fabrica_captura_tela = fabrica_captura_tela
        # fabrica_display(cliente) -> DisplayRemoto do
        # controlador (recriacao/cliente/vd_cliente_display.py);
        # None = display do host nao e tratado, como antes.
        self.fabrica_display = fabrica_display
        # fabrica_impressora(cliente) -> ImpressoraRemota do
        # controlador (recriacao/cliente/vd_cliente_impressora.py);
        # None = impressora do host nao e tratada, como antes.
        self.fabrica_impressora = fabrica_impressora
        # fabrica_gravacao_host(cliente) -> GravacaoHostRemota do
        # controlador (recriacao/cliente/vd_cliente_gravacao_host.py);
        # None = avisos da gravacao automatica do host nao sao
        # tratados, como antes.
        self.fabrica_gravacao_host = fabrica_gravacao_host
        # fabrica_pastas(cliente) -> PastasRemotas do controlador
        # (recriacao/cliente/vd_cliente_pastas.py); None = pastas
        # do host nao sao tratadas, como antes.
        self.fabrica_pastas = fabrica_pastas
        # modo_sessao: "remoto" (sessão completa, padrão) ou
        # "arquivo" (sessão dedicada de transferência de arquivos,
        # ESPEC-03 §6: nasce só de arquivos, sem codec de vídeo).
        self.modo_sessao = modo_sessao
        # fabrica_tunel(cliente) -> TunelRemoto do controlador
        # (recriacao/cliente/vd_cliente_tunel.py); None = túnel
        # do host nao e tratado, como antes.
        self.fabrica_tunel = fabrica_tunel


class ClienteSessao:
    """Uma sessão do controlador: estados, permissões e serviços."""

    def __init__(self, config=None):
        self.config = config or ConfigCliente()
        self.estado = "ocioso"
        self.sessao_id = None
        self.modo = "remoto"
        self.codec = None
        self.chroma = None
        self.permissoes = []
        self.par_info = None
        self.monitores = []
        self.monitor_atual = None
        self.ver_todos = False
        self.cameras = []
        self.fonte_video = "monitor"
        self.camera_atual = None
        self.servicos = set()
        self.quadros_recebidos = 0
        self.pedidos_quadro_chave = 0
        self.quadros_chave_confirmados = 0
        self.quadros_ignorados = 0
        self.ultimo_atraso = None
        self.qos_estado = None  # último qos_estado confirmado do host
        self.sondas_qos_enviadas = 0
        self.ultimo_erro = None
        self.motivo_fim = None
        self.historico = []  # eventos simples, sem senha nem prova
        self._criada_em = self.config.relogio()
        self._esperando_desde = None
        self._testes_pendentes = {}  # carimbo -> instante enviado
        # SincronizadorClipboard desta sessão (ou None sem a fábrica
        # da configuração): criado uma vez, dono é o controlador.
        self.clipboard = None
        if self.config.fabrica_clipboard is not None:
            try:
                self.clipboard = self.config.fabrica_clipboard(self)
            except Exception:
                self.clipboard = None
                self._registrar("clipboard_indisponivel")
        # GerenciadorArquivos desta sessão (ou None sem a fábrica
        # da configuração): trabalhos dos dois sentidos.
        self.arquivos = None
        if self.config.fabrica_arquivos is not None:
            try:
                self.arquivos = self.config.fabrica_arquivos(self)
            except Exception:
                self.arquivos = None
                self._registrar("arquivos_indisponivel")
        # TocadorAudioCliente desta sessão (ou None sem a fábrica
        # da configuração): criado uma vez, dono é o controlador.
        self.audio = None
        if self.config.fabrica_audio is not None:
            try:
                self.audio = self.config.fabrica_audio(self)
            except Exception:
                self.audio = None
                self._registrar("audio_indisponivel")
        # CursorRemoto desta sessão (ou None sem a fábrica da
        # configuração): criado uma vez, dono é o controlador.
        self.cursor = None
        if self.config.fabrica_cursor is not None:
            try:
                self.cursor = self.config.fabrica_cursor(self)
            except Exception:
                self.cursor = None
                self._registrar("cursor_indisponivel")
        # TerminalRemoto desta sessão (ou None sem a fábrica da
        # configuração): criado uma vez, dono é o controlador.
        self.terminal = None
        if self.config.fabrica_terminal is not None:
            try:
                self.terminal = self.config.fabrica_terminal(self)
            except Exception:
                self.terminal = None
                self._registrar("terminal_indisponivel")

        # ChatRemoto desta sessão (ou None sem a fábrica da
        # configuração): criado uma vez, morre com a sessão.
        self.chat = None
        if self.config.fabrica_chat is not None:
            try:
                self.chat = self.config.fabrica_chat(self)
            except Exception:
                self.chat = None
                self._registrar("chat_indisponivel")

        # TunelRemoto desta sessão (ou None sem a fábrica da
        # configuração): criado uma vez, morre com a sessão.
        self.tunel = None
        if self.config.fabrica_tunel is not None:
            try:
                self.tunel = self.config.fabrica_tunel(self)
            except Exception:
                self.tunel = None
                self._registrar("tunel_indisponivel")

        # BloqueioRemoto desta sessão (ou None sem a fábrica da
        # configuração): criado uma vez, morre com a sessão.
        self.bloqueio = None
        if self.config.fabrica_bloqueio is not None:
            try:
                self.bloqueio = self.config.fabrica_bloqueio(self)
            except Exception:
                self.bloqueio = None
                self._registrar("bloqueio_indisponivel")

        # AtencaoSeguraRemota desta sessão (ou None sem a fábrica
        # da configuração): criada uma vez, morre com a sessão.
        self.atencao = None
        if self.config.fabrica_atencao is not None:
            try:
                self.atencao = self.config.fabrica_atencao(self)
            except Exception:
                self.atencao = None
                self._registrar("atencao_indisponivel")

        # BloqueioTelaRemota desta sessão (ou None sem a fábrica
        # da configuração): criada uma vez, morre com a sessão.
        self.bloqueio_tela = None
        if self.config.fabrica_bloqueio_tela is not None:
            try:
                self.bloqueio_tela = self.config.fabrica_bloqueio_tela(self)
            except Exception:
                self.bloqueio_tela = None
                self._registrar("bloqueio_tela_indisponivel")

        # SeguirRemoto desta sessão (ou None sem a fábrica da
        # configuração): criada uma vez, morre com a sessão.
        self.seguir = None
        if self.config.fabrica_seguir is not None:
            try:
                self.seguir = self.config.fabrica_seguir(self)
            except Exception:
                self.seguir = None
                self._registrar("seguir_indisponivel")

        # SomRemoto desta sessão (ou None sem a fábrica da
        # configuração): criada uma vez, morre com a sessão.
        self.som = None
        if self.config.fabrica_som is not None:
            try:
                self.som = self.config.fabrica_som(self)
            except Exception:
                self.som = None
                self._registrar("som_indisponivel")

        # MostrarCursorRemoto desta sessão (ou None sem a fábrica):
        self.mostrar_cursor = None
        if self.config.fabrica_mostrar_cursor is not None:
            try:
                self.mostrar_cursor = self.config.fabrica_mostrar_cursor(self)
            except Exception:
                self.mostrar_cursor = None
                self._registrar("mostrar_cursor_indisponivel")

        # AreaTransferenciaRemota desta sessão (ou None sem a
        # fábrica): criada uma vez, morre com a sessão.
        self.area_transferencia = None
        if self.config.fabrica_area_transferencia is not None:
            try:
                self.area_transferencia = \
                    self.config.fabrica_area_transferencia(self)
            except Exception:
                self.area_transferencia = None
                self._registrar("area_transferencia_indisponivel")

        # MonitorQualidadeRemoto desta sessão (ou None sem a
        # fábrica): criada uma vez, morre com a sessão.
        self.monitor_qualidade = None
        if self.config.fabrica_monitor_qualidade is not None:
            try:
                self.monitor_qualidade = \
                    self.config.fabrica_monitor_qualidade(self)
            except Exception:
                self.monitor_qualidade = None
                self._registrar("monitor_qualidade_indisponivel")

        # RolagemRemota desta sessão (ou None sem a fábrica):
        # criada uma vez, morre com a sessão.
        self.rolagem = None
        if self.config.fabrica_rolagem is not None:
            try:
                self.rolagem = self.config.fabrica_rolagem(self)
            except Exception:
                self.rolagem = None
                self._registrar("rolagem_indisponivel")

        # PermissoesRemotas desta sessão (ou None sem a fábrica):
        # criada uma vez, semeada no login, morre com a sessão.
        self.permissoes_remotas = None
        if self.config.fabrica_permissoes is not None:
            try:
                self.permissoes_remotas = \
                    self.config.fabrica_permissoes(self)
            except Exception:
                self.permissoes_remotas = None
                self._registrar("permissoes_indisponivel")

        # NotaSessaoRemota desta sessão (ou None sem a fábrica
        # da configuração): criada uma vez, morre com a sessão.
        self.nota = None
        if self.config.fabrica_nota is not None:
            try:
                self.nota = self.config.fabrica_nota(self)
            except Exception:
                self.nota = None
                self._registrar("nota_indisponivel")

        # TrocaLadoRemota desta sessão (ou None sem a fábrica da
        # configuração): criada uma vez, morre com a sessão.
        self.troca_lado = None
        if self.config.fabrica_troca_lado is not None:
            try:
                self.troca_lado = self.config.fabrica_troca_lado(self)
            except Exception:
                self.troca_lado = None
                self._registrar("troca_lado_indisponivel")

        # PrivacidadeRemota desta sessão (ou None sem a fábrica da
        # configuração): criada uma vez, morre com a sessão.
        self.privacidade = None
        if self.config.fabrica_privacidade is not None:
            try:
                self.privacidade = self.config.fabrica_privacidade(self)
            except Exception:
                self.privacidade = None
                self._registrar("privacidade_indisponivel")

        # ReinicioRemoto desta sessão (ou None sem a fábrica da
        # configuração): criado uma vez, morre com a sessão.
        self.reinicio = None
        if self.config.fabrica_reinicio is not None:
            try:
                self.reinicio = self.config.fabrica_reinicio(self)
            except Exception:
                self.reinicio = None
                self._registrar("reinicio_indisponivel")

        # ElevacaoRemota desta sessão (ou None sem a fábrica da
        # configuração): criada uma vez, morre com a sessão.
        self.elevacao = None
        if self.config.fabrica_elevacao is not None:
            try:
                self.elevacao = self.config.fabrica_elevacao(self)
            except Exception:
                self.elevacao = None
                self._registrar("elevacao_indisponivel")

        # OpcoesRemotas desta sessão (ou None sem a fábrica da
        # configuração): criada uma vez, morre com a sessão.
        self.opcoes = None
        if self.config.fabrica_opcoes is not None:
            try:
                self.opcoes = self.config.fabrica_opcoes(self)
            except Exception:
                self.opcoes = None
                self._registrar("opcoes_indisponivel")

        # ResolucaoRemota desta sessão (ou None sem a fábrica da
        # configuração): criada uma vez, morre com a sessão.
        self.resolucao = None
        if self.config.fabrica_resolucao is not None:
            try:
                self.resolucao = self.config.fabrica_resolucao(self)
            except Exception:
                self.resolucao = None
                self._registrar("resolucao_indisponivel")

        # MonitoresRemotos desta sessão (ou None sem a fábrica da
        # configuração): criada uma vez, morre com a sessão.
        self.monitores_recaptura = None
        if self.config.fabrica_monitores is not None:
            try:
                self.monitores_recaptura = \
                    self.config.fabrica_monitores(self)
            except Exception:
                self.monitores_recaptura = None
                self._registrar("monitores_indisponivel")

        # CaixaMensagemCliente desta sessão (ou None sem a
        # fábrica da configuração): criada uma vez, morre com a
        # sessão.
        self.caixa = None
        if self.config.fabrica_caixa is not None:
            try:
                self.caixa = self.config.fabrica_caixa(self)
            except Exception:
                self.caixa = None
                self._registrar("caixa_indisponivel")

        # ChamadaVozRemota desta sessão (ou None sem a fábrica
        # da configuração): criada uma vez, morre com a sessão.
        self.voz = None
        if self.config.fabrica_voz is not None:
            try:
                self.voz = self.config.fabrica_voz(self)
            except Exception:
                self.voz = None
                self._registrar("voz_indisponivel")

        # CapturaTelaRemota desta sessão (ou None sem a fábrica
        # da configuração): criada uma vez, morre com a sessão.
        self.captura_tela = None
        if self.config.fabrica_captura_tela is not None:
            try:
                self.captura_tela = self.config.fabrica_captura_tela(self)
            except Exception:
                self.captura_tela = None
                self._registrar("captura_tela_indisponivel")

        # ImpressoraRemota desta sessão (ou None sem a fábrica da
        # configuração): criada uma vez, morre com a sessão.
        self.impressora = None
        if self.config.fabrica_impressora is not None:
            try:
                self.impressora = self.config.fabrica_impressora(self)
            except Exception:
                self.impressora = None
                self._registrar("impressora_indisponivel")

        self.pastas = None
        if self.config.fabrica_pastas is not None:
            try:
                self.pastas = self.config.fabrica_pastas(self)
            except Exception:
                self.pastas = None
                self._registrar("pastas_indisponivel")
        # DisplayRemoto desta sessão (ou None sem a fábrica da
        # configuração): criado uma vez, morre com a sessão.
        self.display = None
        if self.config.fabrica_display is not None:
            try:
                self.display = self.config.fabrica_display(self)
            except Exception:
                self.display = None
                self._registrar("display_indisponivel")

        # GravadorSessao desta sessão (ou None sem a fábrica da
        # configuração): criado uma vez, morre com a sessão.
        self.gravacao = None
        if self.config.fabrica_gravacao is not None:
            try:
                self.gravacao = self.config.fabrica_gravacao(self)
            except Exception:
                self.gravacao = None
                self._registrar("gravacao_indisponivel")

        # GravacaoHostRemota desta sessão (ou None sem a fábrica
        # da configuração): criada uma vez, morre com a sessão.
        self.gravacao_host = None
        if self.config.fabrica_gravacao_host is not None:
            try:
                self.gravacao_host = \
                    self.config.fabrica_gravacao_host(self)
            except Exception:
                self.gravacao_host = None
                self._registrar("gravacao_host_indisponivel")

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
        if self.estado == "encerrada":
            return self._falhar("sessao_encerrada")
        if tipo == "encerrada":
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
                return self._fechar(msg.get("motivo")
                                    or "login_recusado")
            return self._falhar("login_esperado")
        if self.estado == "ativa":
            return self._tratar_ativa(msg)
        return self._falhar("sessao_nao_iniciada")

    def _responder_desafio(self, msg):
        cfg = self.config
        if msg.get("exige_senha") and not cfg.senha_hash:
            return self._fechar("senha_nao_informada")
        prova = (gerar_prova(cfg.senha_hash or "", msg.get("sal") or "",
                             msg.get("desafio") or "")
                 if msg.get("exige_senha") else "")
        self.estado = "aguardando_login"
        self._esperando_desde = cfg.relogio()
        self._registrar("login_enviado")
        return [{"tipo": "login", "nome": cfg.nome,
                 "sistema": cfg.sistema, "prova": prova,
                 "modo": cfg.modo_sessao,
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
        self.modo = msg.get("modo") or "remoto"
        if self.modo != "arquivo" and codec not in self.config.decodifica:
            return self._fechar("codec_nao_decodificavel")
        self.sessao_id = msg.get("sessao")
        self.codec = codec
        self.chroma = msg.get("chroma")
        self.permissoes = list(msg.get("permissoes") or [])
        if self.permissoes_remotas is not None:
            try:
                self.permissoes = self.permissoes_remotas \
                    .definir_iniciais(self.permissoes)
            except Exception:
                self._registrar("permissoes_indisponivel")
        self.par_info = msg.get("par_info") or {}
        self.monitores = list(self.par_info.get("monitores") or [])
        self.monitor_atual = (self.monitores[0].get("indice", 0)
                              if self.monitores else 0)
        self.cameras = list(self.par_info.get("cameras") or [])
        self.fonte_video = "monitor"
        self.camera_atual = None
        self.estado = "ativa"
        self._esperando_desde = None
        self._registrar("sessao_ativa", codec=codec)
        return []

    def _fechar(self, motivo):
        self.estado = "encerrada"
        self.motivo_fim = motivo
        if self.clipboard is not None:
            self.clipboard.encerrar_sessao()
        if self.audio is not None:
            try:
                self.audio.drenar_fim()
            except Exception:
                pass
            self.audio.fechar()
        if self.terminal is not None:
            try:
                self.terminal.fechar_todos()
            except Exception:
                pass
        if self.tunel is not None:
            try:
                self.tunel.fechar_todos()
            except Exception:
                pass
        if self.gravacao is not None:
            try:
                self.gravacao.encerrar()
            except Exception:
                pass
        if self.bloqueio is not None:
            try:
                self.bloqueio.encerrar_sessao()
            except Exception:
                pass
        if self.troca_lado is not None:
            try:
                self.troca_lado.encerrar_sessao()
            except Exception:
                pass
        if self.atencao is not None:
            try:
                self.atencao.encerrar_sessao()
            except Exception:
                pass
        if self.bloqueio_tela is not None:
            try:
                self.bloqueio_tela.encerrar_sessao()
            except Exception:
                pass
        if self.seguir is not None:
            try:
                self.seguir.encerrar_sessao()
            except Exception:
                pass
        if self.som is not None:
            try:
                self.som.encerrar_sessao()
            except Exception:
                pass
        if self.mostrar_cursor is not None:
            try:
                self.mostrar_cursor.encerrar_sessao()
            except Exception:
                pass
        if self.monitor_qualidade is not None:
            try:
                self.monitor_qualidade.encerrar_sessao()
            except Exception:
                pass
        if self.rolagem is not None:
            try:
                self.rolagem.encerrar_sessao()
            except Exception:
                pass
        if self.area_transferencia is not None:
            try:
                self.area_transferencia.encerrar_sessao()
            except Exception:
                pass
        if self.permissoes_remotas is not None:
            try:
                self.permissoes_remotas.encerrar_sessao()
            except Exception:
                pass
        if self.nota is not None:
            try:
                self.nota.encerrar_sessao()
            except Exception:
                pass
        if self.privacidade is not None:
            try:
                self.privacidade.encerrar_sessao()
            except Exception:
                pass
        if self.reinicio is not None:
            try:
                self.reinicio.encerrar_sessao()
            except Exception:
                pass
        if self.elevacao is not None:
            try:
                self.elevacao.encerrar_sessao()
            except Exception:
                pass
        if self.opcoes is not None:
            try:
                self.opcoes.encerrar_sessao()
            except Exception:
                pass
        if self.resolucao is not None:
            try:
                self.resolucao.encerrar_sessao()
            except Exception:
                pass
        if self.monitores_recaptura is not None:
            try:
                self.monitores_recaptura.encerrar_sessao()
            except Exception:
                pass
        if self.impressora is not None:
            try:
                self.impressora.encerrar_sessao()
            except Exception:
                pass
        if self.display is not None:
            try:
                self.display.encerrar_sessao()
            except Exception:
                pass
        if self.gravacao_host is not None:
            try:
                self.gravacao_host.encerrar_sessao()
            except Exception:
                pass
        if self.voz is not None:
            try:
                self.voz.encerrar_sessao()
            except Exception:
                pass
        if self.captura_tela is not None:
            try:
                self.captura_tela.encerrar_sessao()
            except Exception:
                pass
        self.servicos.clear()
        self._testes_pendentes.clear()
        self._registrar("sessao_encerrada", motivo=motivo)
        return []

    def encerrar(self):
        """Pedido local de encerramento; devolve as mensagens pro par.

        Com o clipboard ligado, a limpeza da lista de arquivos
        (ESPEC-03 §5) sai antes do encerramento."""
        if self.estado == "encerrada":
            return []
        saida = []
        if self.clipboard is not None:
            saida += self.clipboard.encerrar_sessao()
        self._fechar("pedido_local")
        return saida + [{"tipo": "encerrar"}]

    # ---------- sessão ativa: chegadas ----------
    def _tratar_ativa(self, msg):
        tipo = (msg or {}).get("tipo")
        if tipo == "quadro":
            return self._receber_quadro(msg.get("quadro") or {})
        if tipo == "quadro_chave_pedido":
            self.quadros_chave_confirmados += 1
            self._registrar("quadro_chave_pedido",
                            monitor=msg.get("monitor"))
            return []
        if tipo == "test_delay_resposta":
            return self._receber_test_delay(msg)
        if tipo == "qos_estado":
            return self._receber_qos_estado(msg)
        if tipo == "fonte_video_alterada":
            return self._receber_fonte_video(msg)
        if tipo == "exibicao_alterada":
            monitor = msg.get("monitor") or {}
            if monitor.get("indice") == "todos" and self.monitores:
                # ESPEC-03 §7/§8: modo ver todos; monitor_atual fica
                # como referencia unica anterior.
                self.ver_todos = True
                self._registrar("monitor_alterado", monitor="todos")
                return []
            if any(m.get("indice") == monitor.get("indice")
                   for m in self.monitores):
                self.ver_todos = False
                self.monitor_atual = monitor.get("indice")
                self._registrar("monitor_alterado",
                                monitor=self.monitor_atual)
                # ESPEC-03 §8: na troca, a posição do cursor é
                # reenviada já no referencial do novo monitor.
                if self.cursor is not None:
                    largura = monitor.get("largura")
                    altura = monitor.get("altura")
                    if isinstance(largura, int) and largura >= 1 \
                            and isinstance(altura, int) and altura >= 1:
                        try:
                            self.cursor.ao_trocar_monitor(
                                self.monitor_atual, largura, altura)
                            self._registrar("cursor_monitor_trocado",
                                            monitor=self.monitor_atual)
                        except Exception:
                            self._registrar("cursor_monitor_falhou")
            return []
        if tipo in ("assinatura_ok", "assinatura_cancelada",
                    "entrada_ok", "clipboard_ok", "arquivo_ok",
                    "terminal_ok", "chat_ok", "tunel_ok"):
            self._registrar("confirmacao", tipo=tipo)
            return []
        if tipo in TIPOS_CLIPBOARD:
            return self._receber_clipboard(msg, tipo)
        if tipo in TIPOS_ARQUIVO:
            return self._receber_arquivo(msg, tipo)
        if tipo == "audio":
            return self._receber_audio(msg)
        if tipo in TIPOS_CURSOR:
            return self._receber_cursor(msg, tipo)
        if tipo == "chat":
            return self._receber_chat(msg)
        if tipo in TIPOS_TERMINAL:
            return self._receber_terminal(msg, tipo)
        if tipo in TIPOS_TUNEL:
            return self._receber_tunel(msg, tipo)
        if tipo == "bloqueio_entrada":
            return self._receber_bloqueio(msg)
        if tipo == "troca_lado":
            return self._receber_troca_lado(msg)
        if tipo == "ctrl_alt_del":
            return self._receber_atencao(msg)
        if tipo == "bloquear_tela":
            return self._receber_bloqueio_tela(msg)
        if tipo == "bloqueio_fim_estado":
            return self._receber_bloqueio_fim(msg)
        if tipo == "seguir_estado":
            return self._receber_seguir(msg)
        if tipo == "som_estado":
            return self._receber_som(msg)
        if tipo == "cursor_mostrar_estado":
            return self._receber_mostrar_cursor(msg)
        if tipo == "monitor_qualidade_estado":
            return self._receber_monitor_qualidade(msg)
        if tipo == "rolagem_estado":
            return self._receber_rolagem(msg)
        if tipo == "clipboard_estado":
            return self._receber_area_transferencia(msg)
        if tipo == "permissoes_atualizadas":
            return self._receber_permissoes_atualizadas(msg)
        if tipo == "nota_sessao":
            return self._receber_nota(msg)
        if tipo == "privacidade_estado":
            return self._receber_privacidade(msg)
        if tipo == "reiniciar_estado":
            return self._receber_reinicio(msg)
        if tipo == "elevacao_estado":
            return self._receber_elevacao(msg)
        if tipo == "opcoes_estado":
            return self._receber_opcoes(msg)
        if tipo == "resolucao_estado":
            return self._receber_resolucao(msg)
        if tipo == "monitores_estado":
            return self._receber_monitores(msg)
        if tipo in ("caixa_mensagem", "caixa_mensagem_cancelada",
                    "caixa_mensagem_confirmada"):
            return self._receber_caixa(msg)
        if tipo == "chamada_voz_estado":
            return self._receber_voz(msg)
        if tipo == "captura_tela":
            return self._receber_captura_tela(msg)
        if tipo == "impressora_estado":
            return self._receber_impressora(msg)
        if tipo == "display_virtual_estado":
            return self._receber_display(msg)
        if tipo == "gravacao_host_estado":
            return self._receber_gravacao_host(msg)
        if tipo == "pasta_estado":
            return self._receber_pastas(msg)
        return self._falhar("tipo_desconhecido")

    def _receber_clipboard(self, msg, tipo):
        """Clipboard vindo do host: só com permissão efetiva e
        serviço assinado, e sempre pelo sincronizador (que valida,
        barra o eco pelo dono e escreve no clipboard local)."""
        if self.area_transferencia is not None \
                and self.area_transferencia.ativa is False:
            return self._falhar("clipboard_desativado")
        if self.area_transferencia is not None \
                and self.area_transferencia.arquivos is False \
                and tipo in ("clipboard_arquivos",
                             "clipboard_arquivos_limpar"):
            return self._falhar("clipboard_arquivos_desativado")
        if "clipboard" not in self.permissoes:
            return self._falhar("sem_permissao_clipboard")
        if "clipboard" not in self.servicos:
            return self._falhar("sem_assinatura_clipboard")
        if self.clipboard is None:
            return self._falhar("clipboard_indisponivel")
        if self.clipboard.receber(msg):
            self._registrar("clipboard_recebido", tipo=tipo)
        else:
            self._registrar("clipboard_recusado", tipo=tipo)
        return []

    def _receber_arquivo(self, msg, tipo):
        """Transferência vinda do host: só com permissão efetiva e
        serviço assinado, e sempre pelo gerenciador de trabalhos
        (que valida, grava só o bloco esperado e confirma o próximo
        deslocamento)."""
        if "arquivo" not in self.permissoes:
            return self._falhar("sem_permissao_arquivo")
        if "arquivo" not in self.servicos:
            return self._falhar("sem_assinatura_arquivo")
        if self.arquivos is None:
            return self._falhar("arquivos_indisponivel")
        try:
            if tipo == "arquivo_inicio":
                return [self.arquivos.receber_inicio(msg)]
            if tipo == "arquivo_bloco":
                return [self.arquivos.receber_bloco(msg)]
            if tipo == "arquivo_confirmacao":
                self.arquivos.receber_confirmacao(msg.get("id"), msg)
                self._registrar("arquivo_confirmado", id=msg.get("id"))
                return []
            self.arquivos.receber_cancelamento(msg)
            self._registrar("arquivo_cancelado", id=msg.get("id"))
            return []
        except Exception as exc:
            return self._falhar(str(exc) or "arquivo_recusado")

    def _receber_audio(self, msg):
        """Áudio vindo do host: só com permissão efetiva e serviço
        de áudio assinado, e sempre pelo tocador (que valida o
        pacote, segura fora de ordem na fila de jitter, oculta
        buraco e aplica volume/mudo antes de entregar o PCM)."""
        if "audio" not in self.permissoes:
            return self._falhar("sem_permissao_audio")
        if "audio" not in self.servicos:
            return self._falhar("sem_assinatura_audio")
        if self.audio is None:
            return self._falhar("audio_indisponivel")
        resultado = self.audio.processar(msg)
        if resultado.get("ok"):
            self._registrar("audio_recebido",
                            entregues=resultado.get("entregues", 0))
        else:
            self._registrar("audio_recusado",
                            motivo=resultado.get("motivo"))
        return []

    def _receber_cursor(self, msg, tipo):
        """Cursor vindo do host: só com o serviço de cursor
        assinado, e sempre pelo CursorRemoto (que valida a forma,
        guarda em cache por identificador, barra posição atrasada
        e guarda a visibilidade)."""
        if "cursor" not in self.servicos:
            return self._falhar("sem_assinatura_cursor")
        if self.cursor is None:
            return self._falhar("cursor_indisponivel")
        resultado = self.cursor.tratar(msg)
        if resultado.get("ok"):
            self._registrar("cursor_recebido", tipo=tipo,
                            evento_cursor=resultado.get("evento"))
        else:
            self._registrar("cursor_recusado", tipo=tipo,
                            motivo=resultado.get("motivo"))
        return []

    def _receber_terminal(self, msg, tipo):
        """Terminal vindo do host: só com a permissão efetiva de
        terminal e o serviço de terminal assinado, e sempre pelo
        TerminalRemoto (que valida a forma, guarda o texto com
        teto e marca o fechamento)."""
        if "terminal" not in self.permissoes:
            return self._falhar("sem_permissao_terminal")
        if "terminal" not in self.servicos:
            return self._falhar("sem_assinatura_terminal")
        if self.terminal is None:
            return self._falhar("terminal_indisponivel")
        resultado = self.terminal.tratar(msg)
        if resultado.get("ok"):
            self._registrar("terminal_recebido", tipo=tipo,
                            evento_terminal=resultado.get("evento"))
        else:
            self._registrar("terminal_recusado", tipo=tipo,
                            motivo=resultado.get("motivo"))
        return []

    def visao_terminal(self, tid=None):
        """Estado dos terminais pra interface desenhar, ou None
        sem a fábrica de terminal."""
        if self.terminal is None:
            return None
        return self.terminal.visao(tid)

    def visao_cursor(self):
        """Estado atual do cursor remoto pra interface desenhar,
        ou None sem a fábrica de cursor."""
        if self.cursor is None:
            return None
        return self.cursor.visao()

    def definir_volume_audio(self, volume):
        """Volume local do áudio da sessão (0 a 100), no tocador."""
        if self.audio is None:
            return self._falhar("audio_indisponivel")
        self.audio.definir_volume(volume)
        return []

    def definir_mudo_audio(self, mudo):
        """Mudo local do áudio da sessão, no tocador."""
        if self.audio is None:
            return self._falhar("audio_indisponivel")
        self.audio.definir_mudo(mudo)
        return []

    def _arquivos_local_ok(self):
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return False
        if "arquivo" not in self.permissoes:
            self._falhar("sem_permissao_arquivo")
            return False
        if "arquivo" not in self.servicos:
            self._falhar("sem_assinatura_arquivo")
            return False
        if self.arquivos is None:
            self._falhar("arquivos_indisponivel")
            return False
        return True

    def iniciar_envio_arquivo(self, tid, caminho, tamanho, resumo=None):
        """Começa o envio de um arquivo pro host; devolve a
        mensagem de início pro transporte levar."""
        if not self._arquivos_local_ok():
            return []
        try:
            return [self.arquivos.iniciar_envio(tid, caminho, tamanho,
                                                resumo)]
        except Exception as exc:
            return self._falhar(str(exc) or "arquivo_recusado")

    def proximo_bloco_arquivo(self, tid):
        """Próximo bloco do envio, ou [] quando já foi tudo."""
        if not self._arquivos_local_ok():
            return []
        try:
            bloco = self.arquivos.proximo_bloco(tid)
        except Exception as exc:
            return self._falhar(str(exc) or "arquivo_recusado")
        return [bloco] if bloco is not None else []

    def cancelar_arquivo(self, tid):
        """Cancela um trabalho e devolve o aviso pro host."""
        if not self._arquivos_local_ok():
            return []
        try:
            return [self.arquivos.cancelar(tid)]
        except Exception as exc:
            return self._falhar(str(exc) or "arquivo_recusado")

    def observar_clipboard(self):
        """Mudança do clipboard local vira mensagens pro host, pela
        mesma régua (sessão ativa, permissão e serviço assinado)."""
        if not self._exigir_ativa() or self.clipboard is None:
            return []
        if self.area_transferencia is not None \
                and self.area_transferencia.ativa is False:
            return []
        if ("clipboard" not in self.permissoes
                or "clipboard" not in self.servicos):
            return []
        return self.clipboard.observar()

    def anunciar_arquivos_clipboard(self, caminhos):
        """Anuncia os arquivos copiados aqui (só os caminhos)."""
        if not self._exigir_ativa() or self.clipboard is None:
            return []
        if ("clipboard" not in self.permissoes
                or "clipboard" not in self.servicos):
            return []
        return self.clipboard.anunciar_arquivos(caminhos)

    def _receber_fonte_video(self, msg):
        """Confirmação da troca de fonte de vídeo (ESPEC-03 §1/§2).

        O estado local só muda com fonte e índice que o host
        anunciou no login; confirmação desconhecida é ignorada sem
        mudar nada."""
        fonte = msg.get("fonte")
        indice = msg.get("indice")
        if fonte == "camera":
            if any(c.get("indice") == indice for c in self.cameras):
                self.fonte_video = "camera"
                self.camera_atual = indice
                self.ver_todos = False
                self._registrar("fonte_video_alterada",
                                fonte="camera", camera=indice)
            return []
        if fonte == "monitor":
            if any(m.get("indice") == indice for m in self.monitores):
                self.fonte_video = "monitor"
                self.camera_atual = None
                self.monitor_atual = indice
                self.ver_todos = False
                self._registrar("fonte_video_alterada",
                                fonte="monitor", monitor=indice)
            return []
        return []

    def trocar_fonte_video(self, fonte, indice=None):
        """Pedido local: ver um monitor ou a câmera do aparelho.

        Câmera exige a permissão efetiva `camera` e uma câmera
        anunciada no login; sem isso o pedido nem sai daqui."""
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return []
        if fonte == "camera":
            if "camera" not in self.permissoes:
                self._falhar("sem_permissao_camera")
                return []
            if not any(c.get("indice") == indice for c in self.cameras):
                self._falhar("camera_invalida")
                return []
            return [{"tipo": "trocar_fonte_video", "fonte": "camera",
                     "indice": indice}]
        if fonte == "monitor":
            alvo = self.monitor_atual if indice is None else indice
            if not any(m.get("indice") == alvo for m in self.monitores):
                self._falhar("monitor_invalido")
                return []
            return [{"tipo": "trocar_fonte_video", "fonte": "monitor",
                     "indice": alvo}]
        self._falhar("fonte_video_invalida")
        return []

    # ---------- quadro-chave (ESPEC-03 §1, §3 e §8) ----------

    def pedir_quadro_chave(self, monitor=None):
        """Pedido local: um quadro-chave novo do host.

        É o caminho de quem decodifica: o decodificador marca
        precisa_chave ao receber delta sem chave ou buraco na
        sequência, e a montagem chama este pedido. Só vale com a
        sessão ativa e o serviço de vídeo assinado; o monitor
        padrão é o atual ("todos" vale no modo ver todos) e o
        estado local só anda com a confirmação quadro_chave_pedido
        do host."""
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return []
        if "video" not in self.servicos:
            return self._falhar("sem_assinatura_video")
        alvo = self.monitor_atual if monitor is None else monitor
        if alvo == "todos":
            if not self.ver_todos:
                return self._falhar("monitor_invalido")
        elif self.monitores and not any(
                m.get("indice") == alvo for m in self.monitores):
            return self._falhar("monitor_invalido")
        self.pedidos_quadro_chave += 1
        return [{"tipo": "pedir_quadro_chave", "monitor": alvo}]

    def _receber_quadro(self, quadro):
        if "video" not in self.servicos:
            self.quadros_ignorados += 1
            return []
        if self.fonte_video == "camera":
            if quadro.get("fonte") != "camera" or \
                    quadro.get("camera", quadro.get("monitor")) \
                    != self.camera_atual:
                self.quadros_ignorados += 1
                return []
            self.quadros_recebidos += 1
            if self.config.ao_receber_quadro:
                self.config.ao_receber_quadro(quadro)
            return []
        if quadro.get("fonte") == "camera":
            self.quadros_ignorados += 1
            return []
        monitor_quadro = quadro.get("monitor", 0)
        if self.ver_todos:
            if not any(m.get("indice") == monitor_quadro
                       for m in self.monitores):
                self.quadros_ignorados += 1
                return []
        elif monitor_quadro != self.monitor_atual:
            self.quadros_ignorados += 1
            return []
        self.quadros_recebidos += 1
        if self.config.ao_receber_quadro:
            self.config.ao_receber_quadro(quadro)
        if self.gravacao is not None and self.gravacao.gravando:
            try:
                self.gravacao.gravar_quadro(quadro)
            except Exception:
                self._registrar("gravacao_recusou_quadro")
        return []

    def _receber_test_delay(self, msg):
        carimbo = msg.get("carimbo")
        enviado_em = self._testes_pendentes.pop(carimbo, None)
        if enviado_em is None:
            return self._falhar("test_delay_sem_pedido")
        self.ultimo_atraso = self.config.relogio() - enviado_em
        self._registrar("test_delay", atraso=self.ultimo_atraso)
        # ESPEC-03 §7: a sonda só adapta se o atraso voltar pro
        # host — o relatório qos_sonda é a volta do test_delay.
        self.sondas_qos_enviadas += 1
        return [{"tipo": "qos_sonda",
                 "atraso_ms": round(self.ultimo_atraso * 1000.0, 3)}]

    def _receber_qos_estado(self, msg):
        """Confirmação do QoS vinda do host: só guarda estado com
        parâmetros de forma válida; forma errada é recusada sem
        tocar no estado vigente."""
        parametros = msg.get("parametros")
        if not isinstance(parametros, dict):
            return self._falhar("qos_estado_invalido")
        for campo in ("fps", "taxa_bps"):
            valor = parametros.get(campo)
            if isinstance(valor, bool) or not isinstance(valor, (int, float)):
                return self._falhar("qos_estado_invalido")
        self.qos_estado = {"parametros": dict(parametros),
                           "destinos": dict(msg.get("destinos") or {}),
                           "resumo": dict(msg.get("resumo") or {})}
        self._registrar("qos_estado", fps=parametros.get("fps"),
                        taxa_bps=parametros.get("taxa_bps"))
        return []

    def visao_qos(self):
        """Último estado de QoS confirmado pelo host, ou None."""
        return self.qos_estado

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
        if self.modo == "arquivo" and servico != "arquivo":
            self._falhar("servico_fora_do_modo_arquivo")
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
        if indice == "todos":
            # ESPEC-03 §7/§8: ver todos os monitores de uma vez.
            if not self.monitores:
                self._falhar("monitor_invalido")
                return []
            return [{"tipo": "trocar_monitor", "indice": "todos"}]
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

    def enviar_entrada(self, evento, modo_teclado=None):
        if "entrada" not in self.servicos:
            if not self._exigir_ativa():
                return self._falhar("sessao_nao_ativa")
            return self._falhar("sem_assinatura_entrada")
        campos = {"evento": evento}
        if modo_teclado is not None:
            # ESPEC-03 §4: o modo de teclado (mapa/traduzido/legado)
            # é escolha do controlador e viaja na mensagem de
            # entrada; modo fora da lista nem sai daqui.
            modo = str(modo_teclado or "").strip().lower()
            if modo not in MODOS_TECLADO:
                return self._falhar("modo_teclado_desconhecido")
            campos["modo_teclado"] = modo
        return self._pedido_com_permissao("entrada", campos)

    def enviar_clipboard(self, conteudo):
        return self._pedido_com_permissao("clipboard",
                                          {"conteudo": conteudo})

    def enviar_arquivo(self, acao):
        return self._pedido_com_permissao("arquivo", {"acao": acao})

    def _terminal_local_ok(self):
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return False
        if "terminal" not in self.permissoes:
            self._falhar("sem_permissao_terminal")
            return False
        if "terminal" not in self.servicos:
            self._falhar("sem_assinatura_terminal")
            return False
        return True

    def abrir_terminal(self, tid, linhas=24, colunas=80):
        """Pedido local: abre um terminal no host e marca a
        espera no TerminalRemoto (quando a fábrica existe)."""
        if not self._terminal_local_ok():
            return []
        if self.terminal is not None:
            self.terminal.marcar_abrindo(tid, linhas, colunas)
        return [{"tipo": "terminal_abrir", "terminal": tid,
                 "linhas": linhas, "colunas": colunas}]

    def enviar_dados_terminal(self, tid, dados):
        """Pedido local: texto digitado vai pro processo."""
        if not self._terminal_local_ok():
            return []
        return [{"tipo": "terminal_dados", "terminal": tid,
                 "dados": dados}]

    def redimensionar_terminal(self, tid, linhas, colunas):
        """Pedido local: novo tamanho do terminal."""
        if not self._terminal_local_ok():
            return []
        return [{"tipo": "terminal_redimensionar", "terminal": tid,
                 "linhas": linhas, "colunas": colunas}]

    def fechar_terminal(self, tid):
        """Pedido local: fecha um terminal no host."""
        if not self._terminal_local_ok():
            return []
        return [{"tipo": "terminal_fechar", "terminal": tid}]

    # ---------- túnel da sessão (ESPEC-01 §3.2/§3.4, ESPEC-02) ----------

    def _receber_tunel(self, msg, tipo):
        """Túnel vindo do host: só com a permissão efetiva de
        túnel e o serviço de túnel assinado, e sempre pelo
        TunelRemoto (que valida a forma e guarda os bytes com
        teto por canal)."""
        if "tunel" not in self.permissoes:
            return self._falhar("sem_permissao_tunel")
        if "tunel" not in self.servicos:
            return self._falhar("sem_assinatura_tunel")
        if self.tunel is None:
            return self._falhar("tunel_indisponivel")
        resultado = self.tunel.tratar(msg)
        if resultado.get("ok"):
            self._registrar("tunel_recebido", tipo=tipo,
                            evento_tunel=resultado.get("evento"))
        else:
            self._registrar("tunel_recusado", tipo=tipo,
                            motivo=resultado.get("motivo"))
        return []

    def visao_tunel(self, cid=None):
        """Estado dos canais pra interface desenhar, ou None
        sem a fábrica de túnel."""
        if self.tunel is None:
            return None
        return self.tunel.visao(cid)

    def _tunel_local_ok(self):
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return False
        if "tunel" not in self.permissoes:
            self._falhar("sem_permissao_tunel")
            return False
        if "tunel" not in self.servicos:
            self._falhar("sem_assinatura_tunel")
            return False
        return True

    def abrir_tunel(self, cid, destino_host, destino_porta):
        """Pedido local: abre um canal pro destino na rede do
        host e marca a espera no TunelRemoto (quando a fábrica
        existe)."""
        if not self._tunel_local_ok():
            return []
        if self.tunel is not None:
            self.tunel.marcar_abrindo(cid, destino_host, destino_porta)
        return [{"tipo": "tunel_abrir", "canal": cid,
                 "destino_host": destino_host,
                 "destino_porta": destino_porta}]

    def enviar_dados_tunel(self, cid, dados):
        """Pedido local: bytes vão pra conexão de destino."""
        if not self._tunel_local_ok():
            return []
        if not isinstance(dados, (bytes, bytearray)):
            return self._falhar("tunel_dados_invalidos")
        return [{"tipo": "tunel_dados", "canal": cid,
                 "dados_hex": bytes(dados).hex()}]

    def receber_dados_tunel(self, cid):
        """Chamada local: drena os bytes que voltaram do destino."""
        if self.tunel is None:
            return b""
        return self.tunel.receber_dados(cid)

    def fechar_tunel(self, cid):
        """Pedido local: fecha um canal no host."""
        if not self._tunel_local_ok():
            return []
        return [{"tipo": "tunel_fechar", "canal": cid}]

    # ---------- bloqueio da entrada (ESPEC-02 §5.2, ESPEC-05 §3.7) ----------

    def _receber_bloqueio(self, msg):
        """Confirmação do bloqueio vinda do host: só com a
        permissão efetiva e sempre pelo BloqueioRemoto (que valida
        a forma e só muda o estado com a confirmação)."""
        if "bloquear_entrada" not in self.permissoes:
            return self._falhar("sem_permissao_bloquear_entrada")
        if self.bloqueio is None:
            return self._falhar("bloqueio_indisponivel")
        resultado = self.bloqueio.tratar(msg)
        if resultado.get("ok"):
            self._registrar("bloqueio_confirmado",
                            bloqueado=resultado.get("bloqueado"))
        else:
            self._registrar("bloqueio_recusado",
                            motivo=resultado.get("motivo"))
        return []

    def definir_bloqueio_entrada(self, bloquear):
        """Pedido local: bloquear ou desbloquear a entrada local
        do host. Só com a sessão ativa e a permissão efetiva; o
        estado local só muda quando o host confirmar."""
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return []
        if "bloquear_entrada" not in self.permissoes:
            return self._falhar("sem_permissao_bloquear_entrada")
        if not isinstance(bloquear, bool):
            return self._falhar("bloqueio_invalido")
        if self.bloqueio is not None:
            self.bloqueio.marcar_pedido(bloquear)
        return [{"tipo": "bloquear_entrada", "bloquear": bloquear}]

    def visao_bloqueio(self):
        """Estado confirmado do bloqueio pra interface desenhar,
        ou None sem a fábrica de bloqueio."""
        if self.bloqueio is None:
            return None
        return self.bloqueio.visao()

    # ---------- troca de lado (ESPEC-02 §5.2, ESPEC-05 §3.7 item 14) ----------

    def _receber_troca_lado(self, msg):
        """Confirmação da troca vinda do host: só com a permissão
        efetiva de teclado e sempre pela TrocaLadoRemota (que valida
        a forma e só muda o estado com a confirmação)."""
        if "teclado" not in self.permissoes:
            return self._falhar("sem_permissao_teclado")
        if self.troca_lado is None:
            return self._falhar("troca_lado_indisponivel")
        resultado = self.troca_lado.tratar(msg)
        if resultado.get("ok"):
            self._registrar("troca_confirmada",
                            aceita=resultado.get("aceita"))
        else:
            self._registrar("troca_recusada",
                            motivo=resultado.get("motivo"))
        return []

    def pedir_troca_lado(self, versao=1):
        """Pedido local: trocar de lado com o host. A confirmação
        já aconteceu na interface; só com a sessão ativa e a
        permissão efetiva de teclado. O estado local só muda quando
        o host confirmar — e confirmar encerra esta sessão."""
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return []
        if "teclado" not in self.permissoes:
            return self._falhar("sem_permissao_teclado")
        if self.troca_lado is not None:
            pedido = self.troca_lado.montar_pedido(versao)
            if pedido is None:
                return self._falhar("troca_invalida")
            self.troca_lado.marcar_pedido()
            return [pedido]
        if isinstance(versao, bool) or not isinstance(versao, int) \
                or versao < 1:
            return self._falhar("troca_invalida")
        return [{"tipo": "trocar_lado", "confirmar": True,
                 "versao": versao}]

    def visao_troca_lado(self):
        """Estado confirmado da troca pra interface desenhar,
        ou None sem a fábrica de troca."""
        if self.troca_lado is None:
            return None
        return self.troca_lado.visao()

    # ---------- atenção segura (ESPEC-02 §5.2, ESPEC-05 §3.9 item 10) ----------

    def _receber_atencao(self, msg):
        """Confirmação da atenção segura vinda do host: só com a
        permissão efetiva de teclado e sempre pela
        AtencaoSeguraRemota (que valida a forma e só muda o
        estado com a confirmação)."""
        if "teclado" not in self.permissoes:
            return self._falhar("sem_permissao_teclado")
        if self.atencao is None:
            return self._falhar("atencao_indisponivel")
        resultado = self.atencao.tratar(msg)
        if resultado.get("ok"):
            self._registrar("atencao_confirmada",
                            enviada=resultado.get("enviada"))
        else:
            self._registrar("atencao_recusada",
                            motivo=resultado.get("motivo"))
        return []

    def enviar_ctrl_alt_del(self):
        """Pedido local: enviar Ctrl+Alt+Del pro host. Só com a
        sessão ativa e a permissão efetiva de teclado (fora do
        modo só visualização). O estado local só muda quando o
        host confirmar a entrega."""
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return []
        if "teclado" not in self.permissoes:
            return self._falhar("sem_permissao_teclado")
        if self.atencao is not None:
            pedido = self.atencao.montar_pedido()
            self.atencao.marcar_pedido()
            return [pedido]
        return [{"tipo": "ctrl_alt_del"}]

    def visao_atencao(self):
        """Estado confirmado da atenção segura pra interface,
        ou None sem a fábrica de atenção."""
        if self.atencao is None:
            return None
        return self.atencao.visao()

    def _receber_bloqueio_tela(self, msg):
        """Confirmação do bloqueio de tela vinda do host: só com
        a permissão efetiva de teclado e sempre pela
        BloqueioTelaRemota (que valida a forma e só muda o estado
        com a confirmação — inclusive a do bloqueio ao encerrar
        a sessão)."""
        if "teclado" not in self.permissoes:
            return self._falhar("sem_permissao_teclado")
        if self.bloqueio_tela is None:
            return self._falhar("bloqueio_tela_indisponivel")
        resultado = self.bloqueio_tela.tratar(msg)
        if resultado.get("ok"):
            self._registrar("bloqueio_tela_confirmado",
                            bloqueada=resultado.get("bloqueada"))
        else:
            self._registrar("bloqueio_tela_recusado",
                            motivo=resultado.get("motivo"))
        return []

    def enviar_bloquear_tela(self):
        """Pedido local: bloquear o computador do host (menu de
        ações, ESPEC-05 §3.9 item 12). Só com a sessão ativa e a
        permissão efetiva de teclado (fora do modo só
        visualização). O estado local só muda quando o host
        confirmar o bloqueio."""
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return []
        if "teclado" not in self.permissoes:
            return self._falhar("sem_permissao_teclado")
        if self.bloqueio_tela is not None:
            pedido = self.bloqueio_tela.montar_pedido()
            self.bloqueio_tela.marcar_pedido()
            return [pedido]
        return [{"tipo": "bloquear_tela"}]

    def _receber_bloqueio_fim(self, msg):
        """Confirmação da definição do bloquear-ao-fim vinda do
        host: só com a permissão efetiva de teclado e sempre pela
        BloqueioTelaRemota, que valida a forma e só muda o estado
        com a confirmação."""
        if "teclado" not in self.permissoes:
            return self._falhar("sem_permissao_teclado")
        if self.bloqueio_tela is None:
            return self._falhar("bloqueio_tela_indisponivel")
        resultado = self.bloqueio_tela.tratar_definicao(msg)
        if resultado.get("ok"):
            self._registrar("bloqueio_fim_confirmado",
                            ativo=resultado.get("ativo"))
        else:
            self._registrar("bloqueio_fim_recusado",
                            motivo=resultado.get("motivo"))
        return []

    def definir_bloqueio_fim(self, ativo):
        """Pedido local: definir a opção "Bloquear o computador
        ao fim da sessão" (menu de exibição, ESPEC-05 §3.10). Só
        com a sessão ativa e a permissão efetiva de teclado. O
        estado local só muda quando o host confirmar."""
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return []
        if "teclado" not in self.permissoes:
            return self._falhar("sem_permissao_teclado")
        if not isinstance(ativo, bool):
            return self._falhar("ativo_invalido")
        if self.bloqueio_tela is not None:
            pedido = self.bloqueio_tela.montar_definicao(ativo)
            self.bloqueio_tela.marcar_definicao()
            return [pedido]
        return [{"tipo": "bloqueio_fim_definir", "ativo": ativo}]

    def visao_bloqueio_tela(self):
        """Estado confirmado do bloqueio de tela pra interface,
        ou None sem a fábrica de bloqueio de tela."""
        if self.bloqueio_tela is None:
            return None
        return self.bloqueio_tela.visao()

    # ---------- seguir cursor/janela (ESPEC-05 §3.10) ----------

    def _receber_seguir(self, msg):
        """Confirmação das opções de seguir vinda do host:
        sempre pelo SeguirRemoto, que valida a forma e só muda
        o estado com a confirmação do host."""
        if self.seguir is None:
            return self._falhar("seguir_indisponivel")
        resultado = self.seguir.tratar(msg)
        if resultado.get("ok"):
            self._registrar("seguir_confirmado",
                            cursor=resultado.get("cursor"),
                            janela=resultado.get("janela"))
        else:
            self._registrar("seguir_recusado",
                            motivo=resultado.get("motivo"))
        return []

    def definir_seguir(self, cursor=None, janela=None):
        """Pedido local: definir seguir o cursor remoto e/ou
        seguir a janela remota ativa (menu de exibição). Só com
        a sessão ativa; o estado local só muda quando o host
        confirmar."""
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return []
        if self.seguir is not None:
            pedido = self.seguir.montar_definicao(
                cursor=cursor, janela=janela)
            self.seguir.marcar_definicao()
            return [pedido]
        msg = {"tipo": "seguir_definir"}
        if cursor is not None:
            msg["cursor"] = cursor
        if janela is not None:
            msg["janela"] = janela
        return [msg]

    def visao_seguir(self):
        """Estado confirmado das opções de seguir pra
        interface, ou None sem a fábrica de seguir."""
        if self.seguir is None:
            return None
        return self.seguir.visao()

    # ---------- som da sessão (ESPEC-05 §3.10) ----------

    def _receber_som(self, msg):
        """Confirmação do som vinda do host: sempre pelo
        SomRemoto, que valida a forma e só muda o estado com a
        confirmação do host."""
        if self.som is None:
            return self._falhar("som_indisponivel")
        resultado = self.som.tratar(msg)
        if resultado.get("ok"):
            self._registrar("som_confirmado",
                            ativo=resultado.get("ativo"))
        else:
            self._registrar("som_recusado",
                            motivo=resultado.get("motivo"))
        return []

    def definir_som(self, ativo):
        """Pedido local: ligar ou desativar o som da sessão
        (menu de exibição). Só com a sessão ativa; o estado
        local só muda quando o host confirmar."""
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return []
        if self.som is not None:
            pedido = self.som.montar_definicao(ativo)
            self.som.marcar_definicao()
            return [pedido]
        return [{"tipo": "som_definir", "ativo": ativo}]

    def visao_som(self):
        """Estado confirmado do som pra interface, ou None
        sem a fábrica de som."""
        if self.som is None:
            return None
        return self.som.visao()

    # ---------- mostrar cursor remoto (ESPEC-05 §3.10) ----------

    def _receber_mostrar_cursor(self, msg):
        if self.mostrar_cursor is None:
            return self._falhar("mostrar_cursor_indisponivel")
        resultado = self.mostrar_cursor.tratar(msg)
        if resultado.get("ok"):
            self._registrar("mostrar_cursor_confirmado",
                            visivel=resultado.get("visivel"))
        else:
            self._registrar("mostrar_cursor_recusado",
                            motivo=resultado.get("motivo"))
        return []

    def _receber_permissoes_atualizadas(self, msg):
        # Ajuste de grade do host no meio da sessão: validado
        # pelas PermissoesRemotas e copiado pra grade do núcleo,
        # que é a que as travas locais consultam.
        if self.permissoes_remotas is None:
            return self._falhar("permissoes_indisponivel")
        resultado = self.permissoes_remotas.tratar(msg)
        if resultado.get("ok"):
            self.permissoes = list(resultado.get("permissoes") or [])
            self._registrar("permissoes_atualizadas",
                            ganhas=resultado.get("ganhas"),
                            perdidas=resultado.get("perdidas"))
        else:
            self._registrar("permissoes_recusadas",
                            motivo=resultado.get("motivo"))
        return []

    def visao_permissoes(self):
        if self.permissoes_remotas is None:
            return None
        return self.permissoes_remotas.visao()

    def definir_mostrar_cursor(self, visivel):
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return []
        if self.mostrar_cursor is not None:
            pedido = self.mostrar_cursor.montar_definicao(visivel)
            self.mostrar_cursor.marcar_definicao()
            return [pedido]
        return [{"tipo": "cursor_mostrar_definir", "visivel": visivel}]

    def visao_mostrar_cursor(self):
        if self.mostrar_cursor is None:
            return None
        return self.mostrar_cursor.visao()

    # ---------- monitor de qualidade (ESPEC-05 §3.10) ----------

    def _receber_monitor_qualidade(self, msg):
        if self.monitor_qualidade is None:
            return self._falhar("monitor_qualidade_indisponivel")
        resultado = self.monitor_qualidade.tratar(msg)
        if resultado.get("ok"):
            self._registrar("monitor_qualidade_confirmado",
                            visivel=resultado.get("visivel"))
        else:
            self._registrar("monitor_qualidade_recusado",
                            motivo=resultado.get("motivo"))
        return []

    def definir_monitor_qualidade(self, visivel):
        """Pedido local: exibir ou esconder o monitor de
        qualidade (menu de exibição). Só com a sessão ativa; o
        estado local só muda quando o host confirmar."""
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return []
        if self.monitor_qualidade is not None:
            pedido = self.monitor_qualidade.montar_definicao(visivel)
            self.monitor_qualidade.marcar_definicao()
            return [pedido]
        return [{"tipo": "monitor_qualidade_definir",
                 "visivel": visivel}]

    def pedir_monitor_qualidade(self):
        """Pedido local: dados frescos do monitor visível."""
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return []
        if self.monitor_qualidade is not None:
            pedido = self.monitor_qualidade.montar_pedido()
            self.monitor_qualidade.marcar_pedido()
            return [pedido]
        return [{"tipo": "monitor_qualidade_pedir"}]

    def visao_monitor_qualidade(self):
        if self.monitor_qualidade is None:
            return None
        return self.monitor_qualidade.visao()

    # ---------- estilo de rolagem (ESPEC-05 §3.5/§3.10) ----------

    def _receber_rolagem(self, msg):
        if self.rolagem is None:
            return self._falhar("rolagem_indisponivel")
        resultado = self.rolagem.tratar(msg)
        if resultado.get("ok"):
            self._registrar("rolagem_confirmada",
                            estilo=resultado.get("estilo"))
        else:
            self._registrar("rolagem_recusada",
                            motivo=resultado.get("motivo"))
        return []

    def definir_rolagem(self, estilo, espessura=None):
        """Pedido local: definir o estilo de rolagem (menu de
        exibição). Só com a sessão ativa; o estado local só
        muda quando o host confirmar."""
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return []
        if self.rolagem is not None:
            pedido = self.rolagem.montar_definicao(estilo,
                                                   espessura)
            self.rolagem.marcar_definicao()
            return [pedido]
        pedido = {"tipo": "rolagem_definir", "estilo": estilo}
        if espessura is not None:
            pedido["espessura"] = espessura
        return [pedido]

    def visao_rolagem(self):
        if self.rolagem is None:
            return None
        return self.rolagem.visao()

    # ---------- área de transferência (ESPEC-05 §3.10) ----------

    def _receber_area_transferencia(self, msg):
        if self.area_transferencia is None:
            return self._falhar("area_transferencia_indisponivel")
        resultado = self.area_transferencia.tratar(msg)
        if resultado.get("ok"):
            self._registrar("area_transferencia_confirmada",
                            ativa=resultado.get("ativa"),
                            arquivos=resultado.get("arquivos"))
        else:
            self._registrar("area_transferencia_recusada",
                            motivo=resultado.get("motivo"))
        return []

    def definir_area_transferencia(self, ativa=None, arquivos=None):
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return []
        if self.area_transferencia is not None:
            pedido = self.area_transferencia.montar_definicao(
                ativa=ativa, arquivos=arquivos)
            self.area_transferencia.marcar_definicao()
            return [pedido]
        msg = {"tipo": "clipboard_definir"}
        if ativa is not None:
            msg["ativa"] = ativa
        if arquivos is not None:
            msg["arquivos"] = arquivos
        return [msg]

    def visao_area_transferencia(self):
        if self.area_transferencia is None:
            return None
        return self.area_transferencia.visao()

    # ---------- nota da sessão (ESPEC-05 §3.9 item 9) ----------

    def _receber_nota(self, msg):
        """Nota vinda do host (leitura do texto anterior ou
        confirmação do envio): sempre pela NotaSessaoRemota, que
        valida a forma e só muda o estado com a confirmação."""
        if self.nota is None:
            return self._falhar("nota_indisponivel")
        resultado = self.nota.tratar(msg)
        if resultado.get("ok"):
            self._registrar("nota_confirmada")
        else:
            self._registrar("nota_recusada",
                            motivo=resultado.get("motivo"))
        return []

    def pedir_nota(self):
        """Pedido local: carregar a nota anterior da sessão
        (abrir o diálogo de anotações). Só com a sessão ativa;
        o texto local só muda quando o host responder."""
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return []
        if self.nota is not None:
            pedido = self.nota.montar_pedido_leitura()
            self.nota.marcar_pedido()
            return [pedido]
        return [{"tipo": "nota_pedir"}]

    def enviar_nota(self, texto):
        """Pedido local: enviar a nota da sessão ao host. Só
        com a sessão ativa e o texto dentro da forma (texto de
        verdade, até 4000 caracteres); o estado local só muda
        quando o host confirmar a gravação."""
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return []
        if not isinstance(texto, str) or len(texto) > 4000:
            return self._falhar("nota_texto_invalido")
        if self.nota is not None:
            pedido = self.nota.montar_envio(texto)
            self.nota.marcar_pedido()
            return [pedido]
        return [{"tipo": "nota_sessao", "texto": texto}]

    def visao_nota(self):
        """Resumo da nota pra interface (sem o texto), ou None
        sem a fábrica de nota."""
        if self.nota is None:
            return None
        return self.nota.visao()

    # ---------- modo privacidade (ESPEC-02 §5.2, ESPEC-05 §3.7) ----------

    def _receber_privacidade(self, msg):
        """Confirmação da privacidade vinda do host: só com a
        permissão efetiva e sempre pela PrivacidadeRemota (que
        valida a forma e só muda o estado com a confirmação)."""
        if "privacidade" not in self.permissoes:
            return self._falhar("sem_permissao_privacidade")
        if self.privacidade is None:
            return self._falhar("privacidade_indisponivel")
        resultado = self.privacidade.tratar(msg)
        if resultado.get("ok"):
            self._registrar("privacidade_confirmada",
                            ativa=resultado.get("ativa"),
                            suportada=resultado.get("suportada"))
        else:
            self._registrar("privacidade_recusada",
                            motivo=resultado.get("motivo"))
        return []

    def definir_privacidade(self, ativar):
        """Pedido local: ligar ou desligar o modo privacidade do
        host. Só com a sessão ativa e a permissão efetiva; o estado
        local só muda quando o host confirmar."""
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return []
        if "privacidade" not in self.permissoes:
            return self._falhar("sem_permissao_privacidade")
        if not isinstance(ativar, bool):
            return self._falhar("privacidade_invalida")
        if self.privacidade is not None:
            self.privacidade.marcar_pedido(ativar)
        return [{"tipo": "privacidade", "ativar": ativar}]

    # ---------- reinício remoto (ESPEC-02 §5.2, ESPEC-05 §3.7) ----------

    def _receber_reinicio(self, msg):
        """Confirmação do reinício vinda do host: só com a
        permissão efetiva e sempre pelo ReinicioRemoto (que valida
        a forma e só muda o estado com a confirmação)."""
        if "reiniciar" not in self.permissoes:
            return self._falhar("sem_permissao_reiniciar")
        if self.reinicio is None:
            return self._falhar("reinicio_indisponivel")
        resultado = self.reinicio.tratar(msg)
        if resultado.get("ok"):
            self._registrar("reinicio_confirmado",
                            estado=resultado.get("estado"))
        else:
            self._registrar("reinicio_recusado",
                            motivo=resultado.get("motivo"))
        return []

    def pedir_reiniciar(self, confirmar):
        """Pedido local: reiniciar o aparelho do host. Só com a
        sessão ativa, a permissão efetiva e a confirmação literal
        em booleano True (ESPEC-05 §3.7 item 11: confirmação com
        aviso); o estado local só muda quando o host confirmar."""
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return []
        if "reiniciar" not in self.permissoes:
            return self._falhar("sem_permissao_reiniciar")
        if confirmar is not True:
            return self._falhar("reinicio_nao_confirmado")
        if self.reinicio is not None:
            self.reinicio.marcar_pedido(confirmar)
        return [{"tipo": "reiniciar", "confirmar": True}]

    # ---------- elevação de privilégio (ESPEC-02 §5.2, ESPEC-05 §3.7) ----------

    def _receber_elevacao(self, msg):
        """Confirmação da elevação vinda do host: só com a
        permissão efetiva teclado e sempre pela ElevacaoRemota
        (que valida a forma e só muda o estado com a
        confirmação)."""
        if "teclado" not in self.permissoes:
            return self._falhar("sem_permissao_teclado")
        if self.elevacao is None:
            return self._falhar("elevacao_indisponivel")
        resultado = self.elevacao.tratar(msg)
        if resultado.get("ok"):
            self._registrar("elevacao_confirmada",
                            estado=resultado.get("estado"))
        else:
            self._registrar("elevacao_recusada",
                            motivo=resultado.get("motivo"))
        return []

    def pedir_elevar(self):
        """Pedido local: elevar o processo do host. Só com a
        sessão ativa e a permissão efetiva teclado (ESPEC-05
        §3.7 item 1); sai sem credencial nenhuma — quem confirma
        é a pessoa no aparelho, na caixa do sistema — e o estado
        local só muda quando o host confirmar."""
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return []
        if "teclado" not in self.permissoes:
            return self._falhar("sem_permissao_teclado")
        if self.elevacao is not None:
            self.elevacao.marcar_pedido()
        return [{"tipo": "elevar"}]

    # ---------- opções de exibição (ESPEC-02 §5.2, ESPEC-03 §7) ----------

    def _receber_opcoes(self, msg):
        """Confirmação das opções vinda do host: sempre pelas
        OpcoesRemotas (que validam a forma e só mudam o estado
        com a confirmação do host)."""
        if self.opcoes is None:
            return self._falhar("opcoes_indisponivel")
        resultado = self.opcoes.tratar(msg)
        if resultado.get("ok"):
            self._registrar("opcoes_confirmadas",
                            opcoes=resultado.get("opcoes"))
        else:
            self._registrar("opcoes_recusadas",
                            motivo=resultado.get("motivo"))
        return []

    def definir_opcoes(self, qualidade=None, fps=None, codec=None,
                       croma=None):
        """Pedido local: mudar qualidade, FPS, codec ou croma da
        sessão. Só com a sessão ativa; a validação é a mesma do
        host e o estado local só muda quando o host confirmar."""
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return []
        if self.opcoes is None:
            # Sem o espelho local, o pedido ainda sai validado pelo
            # formato: quem recusa forma errada é o host.
            msg = {"tipo": "opcoes"}
            if qualidade is not None:
                msg["qualidade"] = qualidade
            if fps is not None:
                msg["fps"] = fps
            if codec is not None:
                msg["codec"] = codec
            if croma is not None:
                msg["croma"] = croma
            if len(msg) == 1:
                return self._falhar("opcoes_vazias")
            return [msg]
        msg = self.opcoes.montar_pedido(
            qualidade=qualidade, fps=fps, codec=codec, croma=croma)
        if msg is None:
            return self._falhar("opcoes_recusadas")
        return [msg]

    def visao_opcoes(self):
        """Estado confirmado das opções pra interface desenhar,
        ou None sem a fábrica de opções."""
        if self.opcoes is None:
            return None
        return self.opcoes.visao()

    # ---------- resolução do monitor (ESPEC-02 §5.2, ESPEC-03 §7) ----------

    def _receber_resolucao(self, msg):
        """Confirmação da resolução vinda do host: sempre pela
        ResolucaoRemota (que valida a forma e só muda a geometria
        local com a confirmação do host); a geometria do monitor
        conhecido acompanha a confirmação."""
        if self.resolucao is None:
            return self._falhar("resolucao_indisponivel")
        resultado = self.resolucao.tratar(msg)
        if resultado.get("ok"):
            for m in self.monitores:
                if m.get("indice") == resultado.get("monitor"):
                    m["largura"] = resultado.get("largura")
                    m["altura"] = resultado.get("altura")
            self._registrar("resolucao_confirmada",
                            monitor=resultado.get("monitor"),
                            largura=resultado.get("largura"),
                            altura=resultado.get("altura"))
        else:
            self._registrar("resolucao_recusada",
                            motivo=resultado.get("motivo"))
        return []

    def definir_resolucao(self, monitor, largura, altura):
        """Pedido local: trocar a resolução de um monitor do host.
        Só com a sessão ativa e o serviço de exibição assinado; a
        validação é a mesma do host e a geometria local só muda
        quando o host confirmar."""
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return []
        if "exibicao" not in self.servicos:
            return self._falhar("sem_assinatura_exibicao")
        if not any(m.get("indice") == monitor for m in self.monitores):
            return self._falhar("monitor_invalido")
        if self.resolucao is None:
            # Sem o espelho local, o pedido ainda sai na forma do
            # fio: quem recusa forma errada é o host.
            if not isinstance(largura, int) or isinstance(largura, bool) \
                    or not isinstance(altura, int) \
                    or isinstance(altura, bool):
                return self._falhar("resolucao_recusada")
            return [{"tipo": "resolucao", "monitor": monitor,
                     "largura": largura, "altura": altura}]
        msg = self.resolucao.montar_pedido(monitor, largura, altura)
        if msg is None:
            return self._falhar("resolucao_recusada")
        return [msg]

    def visao_resolucao(self):
        """Geometria confirmada pra interface desenhar, ou None
        sem a fábrica de resolução."""
        if self.resolucao is None:
            return None
        return self.resolucao.visao()

    # ---------- recaptura de monitores (ESPEC-02 §5.2, ESPEC-03 §8) ----------

    def _receber_monitores(self, msg):
        """Lista recapturada vinda do host: sempre pelos
        MonitoresRemotos (que validam a forma e só mudam a lista
        local com a confirmação do host); a lista conhecida e o
        monitor atual acompanham a confirmação."""
        if self.monitores_recaptura is None:
            return self._falhar("monitores_indisponivel")
        resultado = self.monitores_recaptura.tratar(msg)
        if resultado.get("ok"):
            novos = resultado.get("monitores") or []
            self.monitores = [dict(m) for m in novos]
            indices = [m.get("indice") for m in novos]
            if self.monitor_atual not in indices and indices:
                self.monitor_atual = indices[0]
                self.ver_todos = False
            self._registrar("monitores_confirmados",
                            total=len(novos))
        else:
            self._registrar("monitores_recusados",
                            motivo=resultado.get("motivo"))
        return []

    def _receber_caixa(self, msg):
        """Caixa de mensagem vinda do host: sempre pela
        CaixaMensagemCliente (que valida a forma fechada e só
        guarda a pendente na forma certa); a interface desenha a
        pendente de visao_caixa() e a escolha volta por
        responder_caixa_mensagem()."""
        if self.caixa is None:
            return self._falhar("caixa_indisponivel")
        resultado = self.caixa.tratar(msg)
        if resultado.get("ok"):
            self._registrar("caixa_atualizada",
                            tipo=msg.get("tipo"))
        else:
            self._registrar("caixa_recusada",
                            motivo=resultado.get("motivo"))
        return []

    def responder_caixa_mensagem(self, botao):
        """Escolha local de quem viu a caixa: devolve a
        mensagem de resposta (a BackNotification) pro host, ou
        [] sem pendente, sem fábrica ou com botão que a caixa
        não ofereceu."""
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return []
        if self.caixa is None:
            return self._falhar("caixa_indisponivel")
        resposta = self.caixa.responder(botao)
        if resposta is None:
            return self._falhar("caixa_recusada")
        self._registrar("caixa_respondida", botao=botao)
        return [resposta]

    def visao_caixa(self):
        """Caixa pendente pra interface desenhar (com o resumo
        seguro), ou None sem a fábrica de caixa."""
        if self.caixa is None:
            return None
        return {"pendente": self.caixa.pendente,
                "resumo": self.caixa.resumo()}

    def _receber_voz(self, msg):
        """Estado da chamada de voz vindo do host: sempre pela
        ChamadaVozRemota (que valida a forma fechada e só muda o
        estado numa transição que casa)."""
        if self.voz is None:
            return self._falhar("voz_indisponivel")
        resultado = self.voz.receber(msg)
        if resultado.get("ok"):
            self._registrar("voz_atualizada",
                            estado=resultado.get("estado"))
        else:
            self._registrar("voz_recusada",
                            motivo=resultado.get("motivo"))
        return []

    def _receber_captura_tela(self, msg):
        """Foto da captura de tela vindo do host: sempre pela
        CapturaTelaRemota (que valida a forma fechada e só aceita
        casando com o pedido pendente)."""
        if self.captura_tela is None:
            return self._falhar("captura_tela_indisponivel")
        resultado = self.captura_tela.receber(msg)
        if resultado.get("ok"):
            self._registrar("captura_tela_recebida",
                            monitor=resultado.get("monitor"))
        else:
            self._registrar("captura_tela_recusada",
                            motivo=resultado.get("motivo"))
        return []

    def pedir_captura_tela(self, monitor=0):
        """Pedido local de quem controla: devolve a mensagem de
        pedido pro host, ou [] sem sessão ativa, sem fábrica ou
        com outro pedido pendente."""
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return []
        if self.captura_tela is None:
            return self._falhar("captura_tela_indisponivel")
        pedido = self.captura_tela.pedir(monitor)
        if pedido is None:
            return self._falhar("captura_tela_recusada")
        self._registrar("captura_tela_pedida", monitor=monitor)
        return [pedido]

    def visao_captura_tela(self):
        """Metadados da captura de tela pra interface (resumo
        seguro, sem os dados da foto), ou None sem a fábrica."""
        if self.captura_tela is None:
            return None
        return self.captura_tela.resumo()

    def dados_captura_tela(self):
        """Base64 da última foto pra interface salvar, ou None
        sem a fábrica ou sem foto recebida."""
        if self.captura_tela is None:
            return None
        return self.captura_tela.dados_ultima()

    def pedir_chamada_voz(self):
        """Pedido local de quem controla: devolve a mensagem de
        pedido pro host, ou [] sem sessão ativa, sem fábrica ou
        com uma chamada aguardando ou ativa."""
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return []
        if self.voz is None:
            return self._falhar("voz_indisponivel")
        pedido = self.voz.pedir()
        if pedido is None:
            return self._falhar("voz_recusada")
        self._registrar("voz_pedida")
        return [pedido]

    def encerrar_chamada_voz(self):
        """Pedido local de quem controla: devolve a mensagem de
        encerramento pro host, ou [] sem sessão ativa, sem
        fábrica ou sem chamada aguardando ou ativa."""
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return []
        if self.voz is None:
            return self._falhar("voz_indisponivel")
        pedido = self.voz.encerrar()
        if pedido is None:
            return self._falhar("voz_recusada")
        self._registrar("voz_encerrada_local")
        return [pedido]

    def visao_voz(self):
        """Estado da chamada de voz pra interface (com o resumo
        seguro), ou None sem a fábrica de voz."""
        if self.voz is None:
            return None
        return self.voz.resumo()

    def capturar_monitores(self):
        """Pedido local: recapturar a lista de monitores do host.
        Só com a sessão ativa e o serviço de exibição assinado; a
        lista local só muda quando o host confirmar."""
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return []
        if "exibicao" not in self.servicos:
            return self._falhar("sem_assinatura_exibicao")
        if self.monitores_recaptura is None:
            return [{"tipo": "capturar_monitores"}]
        return [self.monitores_recaptura.montar_pedido()]

    def visao_monitores(self):
        """Lista confirmada pra interface desenhar, ou None sem
        a fábrica de monitores."""
        if self.monitores_recaptura is None:
            return None
        return self.monitores_recaptura.visao()

    # ---------- impressora remota (ESPEC-02 §5.2) ----------

    def _receber_impressora(self, msg):
        """Confirmação da impressão vinda do host: só com a
        permissão efetiva e sempre pela ImpressoraRemota (que
        valida a forma e só registra o trabalho com a
        confirmação do host)."""
        if "impressora" not in self.permissoes:
            return self._falhar("sem_permissao_impressora")
        if self.impressora is None:
            return self._falhar("impressora_indisponivel")
        resultado = self.impressora.tratar(msg)
        if resultado.get("ok"):
            self._registrar("impressora_confirmada",
                            trabalho=resultado.get("trabalho"),
                            impressora=resultado.get("impressora"))
        else:
            self._registrar("impressora_recusada",
                            motivo=resultado.get("motivo"))
        return []

    def imprimir(self, documento, formato="pdf", copias=1,
                 impressora=None):
        """Pedido local: imprimir um documento no aparelho do
        host. Só com a sessão ativa e a permissão efetiva
        impressora; a validação é a mesma do host e o trabalho
        local só entra nos aceitos quando o host confirmar."""
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return []
        if "impressora" not in self.permissoes:
            return self._falhar("sem_permissao_impressora")
        if self.impressora is None:
            # Sem o espelho local, o pedido ainda sai na forma do
            # fio: quem recusa forma errada é o host.
            if not isinstance(documento, str) \
                    or not documento.strip() \
                    or not isinstance(copias, int) \
                    or isinstance(copias, bool):
                return self._falhar("impressora_recusada")
            msg = {"tipo": "imprimir", "documento": documento,
                   "formato": formato, "copias": copias}
            if impressora is not None:
                msg["impressora"] = impressora
            return [msg]
        msg = self.impressora.montar_pedido(
            documento, formato=formato, copias=copias,
            impressora=impressora)
        if msg is None:
            return self._falhar("impressora_recusada")
        return [msg]

    def pedir_impressao(self, *args, **kwargs):
        """Outro nome do pedido local de impressão (imprimir)."""
        return self.imprimir(*args, **kwargs)

    def visao_impressora(self):
        """Trabalhos confirmados pra interface desenhar, ou
        None sem a fábrica de impressora."""
        if self.impressora is None:
            return None
        return self.impressora.visao()

    # ---------- pastas do host (ESPEC-02 §5.2) ----------
    def _receber_pastas(self, msg):
        if "arquivo" not in self.permissoes:
            return self._falhar("sem_permissao_arquivo")
        if "arquivo" not in self.servicos:
            return self._falhar("sem_assinatura_arquivo")
        if self.pastas is None:
            return self._falhar("pastas_indisponivel")
        resultado = self.pastas.tratar(msg)
        if resultado.get("ok"):
            self._registrar("pastas_confirmado", acao=resultado.get("acao"))
        else:
            self._registrar("pastas_recusado", motivo=resultado.get("motivo"))
        return []
    def _pedido_pasta(self, montar, *args, **kwargs):
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa"); return []
        if "arquivo" not in self.permissoes:
            return self._falhar("sem_permissao_arquivo")
        if "arquivo" not in self.servicos:
            return self._falhar("sem_assinatura_arquivo")
        if self.pastas is None:
            return self._falhar("pastas_indisponivel")
        msg = montar(*args, **kwargs)
        if msg is None:
            return self._falhar("pastas_recusado")
        return [msg]
    def listar_pasta(self, caminho):
        return self._pedido_pasta(lambda: self.pastas.montar_listar(caminho)) if self.pastas else self._pedido_pasta(lambda: None)
    def remover_pasta(self, caminho, confirmar=False):
        return self._pedido_pasta(lambda: self.pastas.montar_remover(caminho, confirmar=confirmar)) if self.pastas else self._pedido_pasta(lambda: None)
    def renomear_pasta(self, caminho, novo_caminho):
        return self._pedido_pasta(lambda: self.pastas.montar_renomear(caminho, novo_caminho)) if self.pastas else self._pedido_pasta(lambda: None)

    # ---------- gravação automática do host (ESPEC-03 §7) ----------

    def _receber_gravacao_host(self, msg):
        """Aviso da gravação automática vindo do host: só com a
        permissão efetiva gravacao e sempre pela
        GravacaoHostRemota (que valida a forma e só muda o estado
        com o aviso do host)."""
        if "gravacao" not in self.permissoes:
            return self._falhar("sem_permissao_gravacao")
        if self.gravacao_host is None:
            return self._falhar("gravacao_host_indisponivel")
        resultado = self.gravacao_host.tratar(msg)
        if resultado.get("ok"):
            self._registrar("gravacao_host_confirmada",
                            gravando=resultado.get("gravando"),
                            codec=resultado.get("codec"))
        else:
            self._registrar("gravacao_host_recusada",
                            motivo=resultado.get("motivo"))
        return []

    def visao_gravacao_host(self):
        """Estado da gravação do host pra interface desenhar, ou
        None sem a fábrica de gravação do host."""
        if self.gravacao_host is None:
            return None
        return self.gravacao_host.visao()

    # ---------- display virtual (ESPEC-03 §2/§7) ----------

    def _receber_display(self, msg):
        """Confirmação do display virtual vinda do host: só com
        o serviço de exibição assinado e sempre pelo DisplayRemoto
        (que valida a forma e só muda os ligados locais com a
        confirmação do host)."""
        if "exibicao" not in self.servicos:
            return self._falhar("sem_assinatura_exibicao")
        if self.display is None:
            return self._falhar("display_indisponivel")
        resultado = self.display.tratar(msg)
        if resultado.get("ok"):
            self._registrar("display_confirmado",
                            acao=resultado.get("evento"),
                            indice=resultado.get("indice"))
        else:
            self._registrar("display_recusado",
                            motivo=resultado.get("motivo"))
        return []

    def _pedir_display(self, acao, **kw):
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return []
        if "exibicao" not in self.servicos:
            return self._falhar("sem_assinatura_exibicao")
        if self.display is None:
            # Sem o espelho local, o pedido ainda sai na forma do
            # fio: quem recusa forma errada é o host.
            msg = {"tipo": "display_virtual", "acao": acao}
            msg.update({k: v for k, v in kw.items() if v is not None})
            return [msg]
        msg = self.display.montar_pedido(acao, **kw)
        if msg is None:
            return self._falhar("display_recusado")
        return [msg]

    def criar_display_virtual(self, finalidade="extra",
                              largura=None, altura=None, hz=None):
        """Pedido local: ligar um monitor virtual no host."""
        return self._pedir_display(
            "criar", finalidade=finalidade, largura=largura,
            altura=altura, hz=hz)

    def trocar_modo_display_virtual(self, indice, largura, altura,
                                    hz):
        """Pedido local: trocar o modo de um monitor virtual."""
        return self._pedir_display(
            "trocar_modo", indice=indice, largura=largura,
            altura=altura, hz=hz)

    def desligar_display_virtual(self, indice):
        """Pedido local: desligar um monitor virtual do host."""
        return self._pedir_display("desligar", indice=indice)

    def visao_display(self):
        """Monitores confirmados pra interface desenhar, ou
        None sem a fábrica de display."""
        if self.display is None:
            return None
        return self.display.visao()

    def visao_reinicio(self):
        """Estado confirmado do reinício pra interface desenhar,
        ou None sem a fábrica de reinício."""
        if self.reinicio is None:
            return None
        return self.reinicio.visao()

    def visao_elevacao(self):
        """Estado confirmado da elevação pra interface desenhar,
        ou None sem a fábrica de elevação."""
        if self.elevacao is None:
            return None
        return self.elevacao.visao()

    def visao_privacidade(self):
        """Estado confirmado da privacidade pra interface desenhar,
        ou None sem a fábrica de privacidade."""
        if self.privacidade is None:
            return None
        return self.privacidade.visao()

    # ---------- chat da sessão (ESPEC-01, ESPEC-05 §3.15) ----------

    def _receber_chat(self, msg):
        """Chat vindo do host: só com o serviço de chat assinado,
        e sempre pela conversa (que valida o texto, barra campo
        com cara de segredo e conta as não lidas)."""
        if "chat" not in self.servicos:
            return self._falhar("sem_assinatura_chat")
        if self.chat is None:
            return self._falhar("chat_indisponivel")
        if self.chat.tratar(msg):
            self._registrar("chat_recebido")
        else:
            self._registrar("chat_recusado")
        return []

    def enviar_chat(self, texto):
        """Pedido local: o texto do prestador vira a mensagem de
        chat pro host, pela mesma régua (sessão ativa, serviço
        assinado e conversa criada); texto inválido não sai."""
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return []
        if "chat" not in self.servicos:
            return self._falhar("sem_assinatura_chat")
        if self.chat is None:
            return self._falhar("chat_indisponivel")
        try:
            return [self.chat.enviar_local(texto)]
        except Exception as exc:
            return self._falhar(str(exc) or "chat_recusado")

    def iniciar_gravacao(self):
        """Pedido local: ligar a gravação da sessão (ESPEC-03 §1/§7).

        Só com a sessão ativa, a permissão `gravacao` concedida pelo
        host, o serviço de vídeo assinado e o gravador criado pela
        fábrica; fora disso, falha fechado e nada é gravado."""
        if not self._exigir_ativa():
            self._falhar("sessao_nao_ativa")
            return False
        if "gravacao" not in self.permissoes:
            self._falhar("sem_permissao_gravacao")
            return False
        if "video" not in self.servicos:
            self._falhar("sem_assinatura_video")
            return False
        if self.gravacao is None:
            self._falhar("gravacao_indisponivel")
            return False
        try:
            self.gravacao.iniciar(sessao=self.sessao_id, codec=self.codec,
                                  chroma=self.chroma,
                                  monitor=self.monitor_atual)
        except Exception as exc:
            motivo = getattr(exc, "motivo", None) or str(exc) or "gravacao_recusada"
            self._falhar(motivo)
            return False
        self._registrar("gravacao_iniciada")
        return True

    def parar_gravacao(self):
        """Pedido local: parar a gravação e devolver o resumo."""
        if self.gravacao is None:
            self._falhar("gravacao_indisponivel")
            return None
        resumo = self.gravacao.parar()
        self._registrar("gravacao_parada", pacotes=resumo["pacotes"])
        return resumo

    def visao_gravacao(self):
        if self.gravacao is None:
            return None
        return self.gravacao.resumo()

    def visao_local(self):
        """Resumo seguro da sessão pra interface (sem senha nem prova)."""
        return {"sessao": self.sessao_id, "estado": self.estado,
                "modo": self.modo,
                "codec": self.codec, "chroma": self.chroma,
                "permissoes": list(self.permissoes),
                "monitor": self.monitor_atual,
                "ver_todos": self.ver_todos,
                "fonte_video": self.fonte_video,
                "camera": self.camera_atual,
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
                "resolucao": (
                    self.resolucao.visao() if self.resolucao
                    is not None else None),
                "monitores_recaptura": (
                    self.monitores_recaptura.visao()
                    if self.monitores_recaptura is not None else None),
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
                "permissoes_remotas": (
                    self.permissoes_remotas.visao()
                    if self.permissoes_remotas is not None else None),
                "voz": (
                    self.voz.resumo() if self.voz
                    is not None else None),
                "captura_tela": (
                    self.captura_tela.resumo() if self.captura_tela
                    is not None else None),
                "servicos": sorted(self.servicos),
                "pedidos_quadro_chave": self.pedidos_quadro_chave,
                "quadros_chave_confirmados": (
                    self.quadros_chave_confirmados),
                "quadros_recebidos": self.quadros_recebidos,
                "quadros_ignorados": self.quadros_ignorados,
                "ultimo_atraso": self.ultimo_atraso}

