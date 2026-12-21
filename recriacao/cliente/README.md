# Cliente de sessão — recriação

A nossa versão do lado controlador da sessão (quem pede e conduz o
atendimento), escrita do zero em Python puro (biblioteca padrão) a
partir de `branding/ESPEC-RECRIACAO-01-arquitetura.md` (§3.1 e §5),
`ESPEC-RECRIACAO-02-protocolo.md` (§5.2) e
`ESPEC-RECRIACAO-03-sessao-midia.md` (§3, §7 e §8).

É a contraparte do servidor de sessão recriado
(`recriacao/servidor/vd_servidor_sessao.py`): fala o mesmo protocolo
interno da recriação, com mensagens em dict. Não é compatível com o
protocolo original de propósito.

Arquivos: `vd_cliente_sessao.py` (o núcleo, sem dependências),
`vd_cliente_sessao_tcp.py` (o transporte TCP real do núcleo),
`vd_cliente_reconexao.py` (destino do encontro/relay e reconexão),
`vd_cliente_decodificador.py` (vídeo), `vd_cliente_cursor.py`
(cursor), `vd_cliente_audio.py` (áudio) e
`vd_cliente_renderizacao.py` (renderização) e
`vd_cliente_superficie.py` (superfície de textura).

## O que faz

- Máquina de estados: ocioso -> aguardando_desafio ->
  aguardando_login -> (aguardando_aprovacao) -> ativa -> encerrada,
  com prazo de espera configurável (`expirada()`).
- Autenticação sem trafegar a senha: guarda só o hash e monta a prova
  `sha256(sal + desafio + hash_da_senha)` quando o par emite o
  desafio. Senha e prova nunca entram no histórico nem na visão local.
- Aprovação do outro lado: `login_pendente` só muda o estado pra
  aguardando_aprovacao; nada é reenviado por conta própria.
- `login_ok` conferido: o codec devolvido precisa estar entre os que
  este cliente decodifica; guarda permissões efetivas, plataforma e
  monitores, e o monitor atual começa no primeiro anunciado.
- Permissões respeitadas aqui também: sem a permissão efetiva,
  entrada, clipboard e arquivo nem saem do cliente.
- Serviços assinados localmente (vídeo, áudio, entrada, clipboard,
  exibição, arquivo, terminal, cursor); quadro de vídeo só é
  entregue quando o vídeo está assinado e o quadro é do monitor
  atual — o resto é contado como ignorado.
- `test_delay` com carimbo: na resposta, calcula o tempo de ida e
  volta pelo relógio injetável e guarda em `ultimo_atraso`.
- Troca de monitor só pra índice anunciado pelo par.
- Destino do encontro/relay e reconexão com retomada
  (`vd_cliente_reconexao.py`, ciclo de 20/12/2026 05:42):
  `resolver_destino()` traduz o resultado do encontro (furo ok,
  mesma rede ou relay pareado, que exige o endereço do rele) num
  destino simples, recusando resultado não ok, tipo desconhecido,
  endereço/porta inválidos e campo com cara de segredo;
  `GerenciadorReconexao` lembra os serviços assinados (na ordem) e
  o monitor, e numa queda cria um transporte novo pela fábrica,
  espera ativar e reaplica tudo, com espera crescente (1 s dobrando
  até 30 s) e teto de tentativas (padrão 5; 0 desliga). Encerrar é
  intencional e não reconecta. O destino não carrega segredo.
- Transporte TCP real (`vd_cliente_sessao_tcp.py`, ciclo de
  20/12/2026 05:22): conecta com prazo, envia o `iniciar()` e conduz
  o login sozinho pelo fio de leitura (desafio -> login ->
  ativa); mensagens enquadradas por `vd_enquadramento` com corpo
  JSON, na ordem, com trava de envio; os pedidos da sessão ativa são
  delegados ao núcleo e o que ele libera sai na hora; mensagem
  inválida ou pacote acima do teto (4 MiB) encerra a sessão com
  motivo de transporte (falha fechada), espera vencida encerra com
  `prazo_esgotado` e queda do par com `conexao_caiu`; `encerrar()`
  manda o encerramento do núcleo antes de fechar.

## Uso

```python
cliente = ClienteSessao(ConfigCliente(senha="...", nome="prestador"))
saida = cliente.iniciar()          # mensagens pro transporte enviar
for msg in mensagens_do_par:
    saida += cliente.tratar(msg)   # desafio -> login, login_ok -> ativa
```

Com transporte real:

```python
tcp = ClienteSessaoTcp(cliente, endereco="192.0.2.10", porta=21118)
tcp.conectar()                     # login acontece pelo fio de leitura
tcp.assinar("video")               # depois que o estado vira "ativa"
tcp.encerrar()
```

- 2FA no login (ciclo de 20/12/2026 06:02): quando o servidor
  anuncia `login_2fa`, o cliente entra em `aguardando_2fa` e responde
  com o código de `ConfigCliente(codigo_2fa=...)` (texto ou callable
  que devolve um código novo a cada tentativa). Código errado com
  tentativas restantes pede um código novo; sem código configurado,
  a sessão fecha com `codigo_2fa_nao_informado` (falha fechada). O
  código nunca entra no histórico nem na visão local. Do lado do
  servidor, `ConfigSessao(exigir_2fa=True, verificar_2fa=...)` aceita
  o `verificar()` de `recriacao/extras/vd_dois_fatores.py` (dict com
  `ok`) ou um callable que devolve bool; 3 erros encerram e, com
  aprovação local ligada, o 2FA vem antes dela.

## O que falta

- Ligar bibliotecas reais de codec (libvpx/FFmpeg no vídeo,
  libopus no áudio) atrás das fábricas injetáveis.
- ~~Gravação da sessão no controlador~~: feita (ciclo de
  20/12/2026 23:52, `vd_cliente_gravacao.py` ligado abaixo): a
  muxagem final pra WebM (FFmpeg) fica pra máquina do prestador.
- ~~Renderização na interface~~: feita (ciclo de 20/12/2026
  08:02): `vd_cliente_renderizacao.py` decide onde e em que
  tamanho o quadro bruto aparece — modos ajustar (proporção com
  faixas), original (1:1 com recorte), esticar (preenche tudo) e
  inteiro (maior fator inteiro), no espírito do View Mode do
  AnyDesk; quadro validado (BGRA, pixels exatos, segredo
  recusado), superfície injetável com padrão dry-run que só
  registra metadados, cursor traduzido pro referencial da tela
  e `ponto_para_remoto()` pro clique voltar certo (ponto na
  faixa devolve None). A superfície real (Flutter/textura)
  entra atrás da injeção na máquina do prestador. Ordem de
  apresentação (ciclo de 21/12/2026 03:22): o renderizador agora
  guarda a sequência por monitor — quadro com `seq` menor ou igual
  à última apresentada daquele monitor é descartado como
  `fora_de_ordem` sem tocar na superfície (quadro velho do monitor
  anterior não desenha por cima depois da troca, ESPEC-03 §8);
  troca de monitor recomeça a sequência daquele monitor, quadro
  sem `seq` segue aceito e `seq` não inteira é recusada. Flag de
  quadro-chave (ciclo de 21/12/2026 03:32): o campo `chave` bool
  da saída do decodificador é a flag de keyframe, não segredo —
  o renderizador aceita só esse nome exato com valor bool e o
  registra em `ultimo_apresentado`; `chave` com outro tipo e
  nomes compostos com cara de segredo seguem recusados. Sem
  isso, a ligação decodificador → renderizador recusava 100%
  dos quadros decodificados como `quadro_com_segredo`.
- ~~Áudio~~: feito (ciclo de 20/12/2026 07:42): `vd_cliente_audio.py`
  com fila de jitter que reordena pacotes fora de ordem, descarta
  duplicado/atrasado, oculta o buraco quando a fila passa da
  profundidade alvo (padrão 3) usando `ocultar()` do backend ou
  silêncio de 20 ms, volume 0..100 aplicado no PCM, mudo/desligado
  descartando sem decodificar, troca de codec/taxa/canais fechando o
  backend antigo e backend injetável por codec (OPUS sem fábrica
  falha fechado; backend cru puro `CRU` pra prova local). Quem toca
  de verdade é o callback `ao_entregar`; ligar libopus entra atrás
  da fábrica na máquina do prestador.
- ~~Cursor remoto~~: feito (ciclo de 20/12/2026 07:22): `vd_cliente_cursor.py`
  valida forma (pixels BGRA ou nome do sistema, hotspot dentro) e guarda
  em cache LRU por id (padrao 32), posicao com sequencia propria
  (atrasada ignorada), visibilidade separada e, na troca de monitor, a
  posicao reenviada presa no referencial do novo; `como_callback()`
  entrega o evento pra interface desenhar sem esperar o video.
- ~~Decodificador de vídeo de verdade atrás da entrega de quadros~~:
  feito (ciclo de 20/12/2026 07:02): `vd_cliente_decodificador.py`
  valida o pacote, exige quadro-chave, detecta buraco/fora de ordem,
  troca de codec fechando o backend antigo, backend injetável por
  codec (comprimido sem fábrica falha fechado) e backend cru puro
  `CRU` pra prova local; ligar com `como_callback()` no
  `ao_receber_quadro` do cliente. Falha do backend invalida a
  referência (volta a exigir quadro-chave) e, no teto de falhas
  seguidas (padrão 3), o backend é descartado e refeito pela fábrica
  no próximo quadro-chave, sem fechar o decodificador.
- ~~Cifragem de ponta a ponta~~: feita (ciclo de 20/12/2026 06:42):
  `ClienteSessaoTcp` aceita `aperto=` + `id_esperado=` e faz o aperto
  do `vd_canal_cifrado` antes do `iniciar()`; o servidor aceita
  `fabrica_aperto=`. Sem os parâmetros, o transporte segue em claro
  como antes.

## Teste

Validado localmente antes de subir, falando de verdade com o
servidor de sessão recriado: fluxo completo até ativa, prova que
interopera byte a byte com a do servidor, senha errada encerrando,
aprovação local, somente-ver bloqueando entrada e clipboard no
próprio cliente, codec negociado, quadro só do monitor atual,
troca de monitor válida e inválida, atraso medido com relógio
falso, prazo de espera e encerramento local. 24 verificações
passaram.

Transporte TCP validado localmente antes de subir, contra o
`vd_servidor_sessao_tcp` real em localhost: login completo até
ativa, quadro publicado pelo servidor chegando ao cliente,
`test_delay` medido, troca de monitor inválida barrada no núcleo,
somente-ver barrando a entrada, encerramento limpando a sessão no
servidor, queda do par virando `conexao_caiu`, desafio partido em
dois pedaços, JSON inválido e pacote acima do teto encerrando
fechado e prazo esgotado sem resposta. 22 verificações passaram.

2FA validado localmente antes de subir, contra o servidor de
sessão recriado e o `vd_dois_fatores` real: sem 2FA o login é o de
antes, com 2FA o código certo ativa os dois lados, código errado
pede outro e o segundo ativa, 3 erros encerram, cliente sem código
fecha fechado, servidor sem verificador não ativa ninguém, 2FA
antes da aprovação local e verificador que explode nunca ativa.
11 verificações passaram.

Destino/reconexão validados localmente antes de subir: resolução
de furo, mesma rede, relay (com e sem endereço do rele), recusa de
segredo/tipo desconhecido/endereço vazio, retomada de serviços e
monitor em transporte falso, teto de tentativas, encerrar sem
reconectar e, de verdade contra o `vd_servidor_sessao_tcp` em
localhost, login, queda detectada, reconexão e vídeo retomado.
20 verificações passaram.

Canal cifrado validado localmente antes de subir, contra o
`vd_servidor_sessao_tcp` com `fabrica_aperto=` em localhost: login
completo até ativa pelo canal, impressão digital igual dos dois
lados, quadro e `test_delay` lacrados, vínculo falso recusado no
aperto, id diferente do pedido recusado, servidor sem vínculo
falhando fechado com `aperto_falhou` registrado, modo em claro
intacto sem os parâmetros e validações dos construtores.
16 verificações passaram.

Decodificador validado localmente antes de subir: quadro cru de
ponta a ponta, delta sem chave, buraco de sequência voltando a
exigir chave, fora de ordem e carimbo retrocedendo, pacote vazio/
divergente/acima do teto, dimensão e chroma inválidos, codec
desconhecido, VP9 sem backend falhando fechado, fábrica injetável
com troca de codec, backend que explode e callback do cliente.
23 verificações passaram.

Cursor validado localmente antes de subir: forma com pixels e por
nome, hotspot/dados invalidos, cache LRU expulsando a mais antiga,
usar forma ausente, posicao com sequencia repetida/negativa,
visibilidade, troca de monitor prendendo na borda, segredo recusado
e callback. 21 verificacoes passaram.

Áudio validado localmente antes de subir: entrega em ordem,
reordenação, duplicado/atrasado, buraco ocultado pela fila de
jitter, OPUS sem fábrica falhando fechado e via fábrica injetável,
volume 0 silenciando, mudo/desligado, taxa/canais/codec/hex
inválidos, segredo recusado, troca de formato e drenagem final
com buraco. 22 verificações passaram.

Renderização validada localmente antes de subir: letterbox do
ajustar, original com recorte e menor que a tela, esticar,
inteiro 2x e fallback, dimensões/modo inválidos, dry-run,
ponto de volta no centro, na faixa e fora, cursor
traduzido/invisível, pixels divergentes, formato inválido,
segredo recusado, superfície injetável, superfície que
explode encerrando fechado e troca de modo/resize
recalculando. 28 verificações passaram.

Codec real do cliente validado localmente antes de subir: conversao I420->BGRA pura (preto/branco conferidos), dimensao impar e pixels divergentes recusados, comandos FFmpeg de video (libvpx) e audio (libopus/pcm_s16le), interop com o DecodificadorCliente e o TocadorAudioCliente reais via executor injetavel, padrao sem executor falhando fechado com zero entregues, codec desconhecido recusado e fechar idempotente nas duas fabricas. 16 verificacoes passaram. Prova com FFmpeg de verdade fica pra maquina do prestador.

Superfície de textura validada localmente antes de subir: dry-run com ids locais, registrador injetável com registrar/entregar/marcar na ordem do TextureRegistry do Flutter, troca de dimensão desregistrando a antiga, fechar desregistrando e idempotente, segredo/pixels divergentes/destino inválido recusados, id inválido e registrador que explode fechando fechado, e interop com o RenderizadorCliente real (receber apresenta na superfície e fechar do renderizador fecha a superfície). 23 verificações passaram. Prova com o registro de texturas de verdade fica pra máquina do prestador.

## Clipboard da sessão ligado nos dois núcleos

Arquivo: `vd_cliente_sessao.py` (biblioteca padrão), escrito do
zero a partir da ESPEC-03 §5 e da auditoria desta rodada: este
cliente não tratava clipboard vindo do host (caía em
`tipo_desconhecido`) e o `enviar_clipboard()` mandava o conteúdo
cru, sem dono nem sequência — o `SincronizadorClipboard` da
captura não era usado por nenhum dos núcleos de sessão. A ligação
completa (fábrica injetável nos dois lados, régua de permissão +
serviço assinado, anti-eco e limpeza da lista de arquivos no fim
da sessão) está descrita na seção de mesmo nome do README do
servidor (`recriacao/servidor/README.md`). Validado localmente
com 32 verificações junto do servidor de sessão real. Falta só a
prova com o clipboard de verdade do sistema na máquina do
prestador.

## Transferência de arquivos ligada nos dois núcleos

Rodada de engenharia reversa (ESPEC-03 §6): o GerenciadorArquivos
do transporte existia pronto, mas nenhum núcleo de sessão levava as
mensagens dele — aqui, `arquivo_inicio` vindo do host caía em
`tipo_desconhecido` e o servidor só respondia `arquivo_ok` pro tipo
simples. A ligação completa (fábrica injetável
`ConfigCliente(fabrica_arquivos=...)`, permissão + serviço assinado,
saída por `iniciar_envio_arquivo()` / `proximo_bloco_arquivo()` /
`cancelar_arquivo()`) está descrita na seção de mesmo nome do
README do servidor (`recriacao/servidor/README.md`). Validado
localmente com 26 verificações junto do servidor de sessão real.
Falta só a prova com disco e rede de verdade na máquina do
prestador.

## Áudio da sessão ligado nos dois núcleos

Rodada de engenharia reversa (ESPEC-03 §3 e §8): o
`TocadorAudioCliente` existia pronto (fila de jitter, ocultação de
buraco, volume e mudo), e a própria docstring dele dizia ficar
atrás da entrega de áudio deste cliente — mas o tipo `audio` nem
era despachado aqui: caía em `tipo_desconhecido`, e o servidor de
sessão nem distribuía pacotes de áudio. O som do host não chegava.

Agora o cliente trata o áudio por fábrica injetável, na mesma
régua do clipboard e dos arquivos:

- `ConfigCliente(..., fabrica_audio=...)` cria o tocador uma vez
  por sessão; o tipo `audio` só vale com a permissão efetiva de
  áudio E o serviço de áudio assinado, e sempre passa pelo
  tocador (que valida, ordena pela fila de jitter, oculta buraco
  e aplica volume/mudo antes de entregar o PCM);
- controles locais `definir_volume_audio()` e
  `definir_mudo_audio()` delegam pro tocador;
- o fim da sessão drena a fila do tocador e fecha o backend;
- sem a fábrica, o pacote marca `audio_indisponivel` e nada toca.

## Cursor da sessão ligado nos dois núcleos

Rodada de engenharia reversa (ESPEC-03 §3, §4 e §8): o
`CursorRemoto` existia pronto (forma em cache por identificador,
posição com sequência própria, reenvio da posição na troca de
monitor), e a `CapturaCursorHost` produzia as mensagens no host —
mas nenhum núcleo de sessão as transportava: os quatro tipos
caíam em `tipo_desconhecido` aqui.

Agora o cliente trata o cursor por fábrica injetável:

- `ConfigCliente(..., fabrica_cursor=...)` cria o `CursorRemoto`
  uma vez por sessão; os tipos `cursor_forma`, `cursor_usar`,
  `cursor_posicao` e `cursor_visivel` só valem com o serviço de
  cursor assinado, e sempre passam pelo cursor remoto (que valida
  a forma, barra posição atrasada e recusa campo com cara de
  segredo);
- na `exibicao_alterada`, a posição é reenviada já no referencial
  do novo monitor (`ao_trocar_monitor`, ESPEC-03 §8);
- `visao_cursor()` devolve o estado atual pra interface desenhar;
- sem a fábrica, a mensagem marca `cursor_indisponivel`.

Validado localmente com 22 verificações usando os núcleos reais e
o produtor/consumidor reais: login completo dos dois lados, sem
assinatura nada sai nem entra, forma do sistema e posição de ponta
a ponta, sem mudança nada sai, mover só manda posição com a
sequência avançando, troca de monitor limitando a posição ao novo
referencial, forma por pixels e volta com `cursor_usar` sem
repetir pixels, só visibilidade, segredo e posição atrasada
recusados, sem fábrica dos dois lados e regressão de test_delay.
Falta só a prova com a captura/reprodução do cursor de verdade na
máquina do prestador.

## Entrada da sessão: cliente só envia com o serviço assinado

Rodada de engenharia reversa (ESPEC-03 §4): `enviar_entrada`
conferia só a permissão efetiva de teclado e mandava o evento
mesmo sem o serviço de entrada assinado — com o host ligado ao
`ServicoEntrada` de verdade, esse evento seria recusado na porta
(`sem_assinatura_entrada`).

Agora `enviar_entrada` exige também `"entrada"` nos serviços
assinados desta sessão; sem a assinatura, devolve [] e registra
`sem_assinatura_entrada`, sem emitir nada.

Validado localmente com 32 verificações usando os núcleos reais
(servidor e cliente de sessão), o adaptador `EntradaSessao` e o
`ServicoEntrada` com o injetor simulado: login completo, sem
assinatura nada sai nem entra, tecla/mouse/rolagem/texto de ponta
a ponta, sincronia de modificador, formas erradas e segredo
recusados sem injetar nada, tirar o teclado solta as teclas,
cancelar a assinatura e encerrar soltam tudo, sem fábrica o
servidor segue pelo callback antigo e regressão de test_delay.
Falta só a prova com injeção de verdade na máquina do prestador.

## Terminal da sessão ligado nos dois núcleos

Rodada de engenharia reversa (ESPEC-01 §3.2 e ESPEC-02,
TerminalAction/TerminalResponse): o cliente nem despachava
mensagem de terminal — `terminal_aberto`, `terminal_saida` e
`terminal_fechado` caíam em `tipo_desconhecido`, e não existia
visão local dos terminais pra interface desenhar.

Agora o cliente trata o terminal por fábrica injetável:

- novo `vd_cliente_terminal.py`: `TerminalRemoto` guarda, por
  terminal, o tamanho confirmado pelo host, o estado e o texto que
  já saiu do processo (com teto de 200 mil caracteres por
  terminal, cortando o começo como um terminal que rola);
- `ConfigCliente(..., fabrica_terminal=...)` cria a visão uma vez
  por sessão; as mensagens do host só valem com a permissão
  efetiva de terminal E o serviço de terminal assinado, e campo
  com cara de segredo é recusado;
- os pedidos locais saem por `abrir_terminal()`,
  `enviar_dados_terminal()`, `redimensionar_terminal()` e
  `fechar_terminal()`, pela mesma régua (ativa + permissão +
  assinatura), e `visao_terminal()` devolve o estado pra
  interface;
- o fim da sessão marca todos os terminais como fechados;
- sem a fábrica, a mensagem marca `terminal_indisponivel`.

Validado localmente com 27 verificações usando os núcleos reais
e o terminal simulado do servidor: login completo, sem
assinatura nada abre, prompt e eco de ponta a ponta,
redimensionar valendo no host, segredo e formas recusados sem
tocar no processo, teto de 4 terminais, processo que encerra
sozinho avisando no passo, sem fábrica dos dois lados, tirar a
permissão e cancelar a assinatura fechando tudo, encerrar a
sessão fechando antes do fim e regressão de test_delay. Falta só
a prova com o pseudo-terminal de verdade na máquina do
prestador.

## Chat da sessão ligado nos dois núcleos

Rodada de engenharia reversa (ESPEC-01 e ESPEC-05 §3.15): o chat
é parte da API de sessão, por sessão, com contador de mensagens
não lidas na aba e no botão — mas o cliente nem despachava o tipo
`chat` vindo do host (caía em `tipo_desconhecido`), e o servidor
também não tratava: a conversa da interface não tinha núcleo.

Agora o cliente guarda a conversa por fábrica injetável:

- novo `vd_cliente_chat.py`: `ChatRemoto`, contraparte da
  conversa do servidor com o mesmo contrato do fio
  ({"tipo": "chat", "texto": "..."}), a mesma validação de texto
  e a mesma régua de não lidas — aqui, não lida é a mensagem que
  chega do aparelho até o prestador abrir a conversa;
- `ConfigCliente(fabrica_chat=...)` cria a conversa uma vez por
  sessão; o tipo `chat` só vale com o serviço de chat assinado e
  passa pela conversa;
- o pedido local sai por `enviar_chat()`, pela mesma régua;
- sem a fábrica, as mensagens marcam `chat_indisponivel`.

Validado localmente com 23 verificações junto do servidor de
sessão real (login completo, chat de ponta a ponta nos dois
sentidos, sem assinatura, texto vazio/grande e campo de segredo
recusados, teto de histórico, caminho antigo por callback no
servidor, regressão de test_delay). Falta só a prova com a
interface de verdade ligada na máquina do prestador.

## Gravação da sessão ligada no cliente

Rodada de engenharia reversa (ESPEC-RECRIACAO-03 §1 passo 5 e
§7): o pacote de vídeo que chega ao controlador pode ser gravado
quando a gravação está ligada, e o host permite ou não pela
permissão `gravacao` — mas a permissão existia na grade dos dois
núcleos sem nenhum consumidor: nenhum quadro era gravado.

Agora o cliente grava por fábrica injetável:

- novo `vd_cliente_gravacao.py`: `GravadorSessao` com backend
  injetável (`iniciar`/`gravar`/`fechar`); sem backend, dry-run
  honesto que só conta pacotes e bytes e não escreve arquivo;
  `BackendGravacaoArquivo` grava o fluxo em contêiner bruto
  (cabeçalho JSON + bytes) pra conferência local — a muxagem
  final pra WebM é do FFmpeg e fica pra máquina do prestador;
  validação fechada (dados em bytes com teto de 16 MB, codec e
  monitor da negociação, seq repetida/atrasada recusada, buraco
  contado, campo com cara de segredo recusado) e resumo seguro
  sem nenhum dado de pacote;
- `ConfigCliente(fabrica_gravacao=...)` cria o gravador uma vez
  por sessão; `iniciar_gravacao()` só vale com a sessão ativa, a
  permissão `gravacao` nas permissões efetivas e o serviço de
  vídeo assinado; todo quadro aceito pelo cliente passa pelo
  gravador enquanto ele grava; `parar_gravacao()` devolve o
  resumo e o fim da sessão encerra o gravador;
- sem a fábrica, o pedido marca `gravacao_indisponivel`.

Validado localmente com 30 verificações junto do servidor de
sessão real (login completo, gravação de ponta a ponta dos
quadros distribuídos pelo servidor, sem assinatura/permissão/
fábrica, seq e segredo recusados, arquivo bruto com os pacotes,
encerrar fechando o gravador e regressão de test_delay). Falta
só a prova com a muxagem WebM de verdade (FFmpeg) na máquina do
prestador.

## Ver todos os monitores de uma vez (ESPEC-03 §7/§8)

Feito (ciclo de 21/12/2026 00:02): `trocar_monitor("todos")` no
`vd_cliente_sessao.py` pede o modo ver todos; ao receber a
`exibicao_alterada` com `indice == "todos"`, o cliente liga
`ver_todos` e `_receber_quadro()` aceita quadros de qualquer monitor
anunciado (fora da lista, conta como ignorado). Trocar pra um índice
único desliga o modo. `visao_local()` expõe `ver_todos`. Validado
com 25 verificações locais junto do servidor real. Pendente de
máquina real: a interface desenhar os monitores lado a lado.

## Túnel de portas da sessão ligado nos dois núcleos

Feito (ciclo de 21/12/2026 00:12): o serviço `tunel` entrou em
`SERVICOS` e a `ConfigCliente` aceita `fabrica_tunel=`, que cria o
`TunelRemoto` de `vd_cliente_tunel.py` (estado por canal, destino
confirmado, bytes que voltaram guardados com teto de 256 mil por
canal e descarte contado). As mensagens `tunel_aberto`,
`tunel_dados` e `tunel_fechado` do host passam por ele, sempre com
a permissão efetiva e o serviço assinado; os pedidos locais saem
por `abrir_tunel()` / `enviar_dados_tunel()` /
`receber_dados_tunel()` / `fechar_tunel()`, pela mesma régua, e
`visao_tunel()` expõe o estado. Sem a fábrica, as mensagens marcam
`tunel_indisponivel`. Validado com 27 verificações locais junto do
servidor real (eco de ponta a ponta entre os núcleos). Pendente de
máquina real: a escuta local do controlador ligada de verdade.

## Modo de teclado na entrada (ESPEC-03 §4)

- `enviar_entrada` aceita `modo_teclado` (mapa/traduzido/legado) e
  o põe na mensagem de entrada; o host aplica a decisão do módulo
  de modos da captura ao injetar. Modo fora da lista falha aqui
  (`modo_teclado_desconhecido`) e nada sai; sem o argumento, a
  mensagem é a de sempre. Provado na integração com o servidor
  real: 27 verificações locais passaram junto com a frente de
  captura.

## Bloqueio da entrada local ligado nos dois núcleos

Feito (ciclo de 21/12/2026 00:22): a `ConfigCliente` aceita
`fabrica_bloqueio=`, que cria o `BloqueioRemoto` de
`vd_cliente_bloqueio.py` (estado que só muda com a confirmação do
host: pedido pendente não finge que já valeu, e sem confirmação o
estado é desconhecido, não falso — o rótulo do menu mostra o
estado real, ESPEC-05 §3.7 item 13). O pedido local sai por
`definir_bloqueio_entrada(bloquear)`, só com a sessão ativa e a
permissão efetiva `bloquear_entrada`; a resposta `bloqueio_entrada`
do host passa pelo módulo, `visao_bloqueio()` expõe o estado e
`visao_local()` expõe `entrada_bloqueada`; fechar a sessão volta o
estado pra desconhecido. Sem a fábrica, `visao_bloqueio()` é None.
Validado com 30 verificações locais junto do servidor real
(bloqueio e desbloqueio de ponta a ponta, desbloqueio local do
operador, permissão tirada e fim de sessão desbloqueando).
Pendente de máquina real: ver o bloqueio real na tela do host.

## Troca de lado ligada nos dois núcleos

Feito (ciclo de 21/12/2026 06:32): a `ConfigCliente` aceita
`fabrica_troca_lado=`, que cria a `TrocaLadoRemota` de
`vd_cliente_troca_lado.py` (estado que só muda com a confirmação
do host: pedido pendente não finge aceitação). O pedido local sai
por `pedir_troca_lado(versao)`, só com a sessão ativa e a
permissão efetiva `teclado` — a confirmação já aconteceu na
interface, e o pedido sai com `confirmar: True` e a versão de
protocolo deste lado (ESPEC-05 §3.7 item 14). A resposta
`troca_lado` do host passa pelo módulo, `visao_troca_lado()`
expõe o estado e fechar a sessão volta o estado pra
desconhecido; confirmar a troca encerra a sessão atual, porque
os papéis reabrem invertidos. Sem a fábrica,
`visao_troca_lado()` é None. Validado com 29 verificações
locais junto do servidor real (aceitação de ponta a ponta com
sessão única, recusas por confirmação, versão, segunda sessão
do par e falta de permissão). Pendente de máquina real: reabrir
os papéis invertidos no programa de verdade.

## Modo privacidade ligado nos dois núcleos

Feito (ciclo de 21/12/2026 00:32): a `ConfigCliente` aceita
`fabrica_privacidade=`, que cria a `PrivacidadeRemota` de
`vd_cliente_privacidade.py` (estado e suporte que só mudam com a
confirmação do host: pedido pendente não finge que já valeu, e sem
confirmação o estado é desconhecido, não falso — a interface só
oferece o modo quando o host confirma o suporte, ESPEC-05
§3.5/§3.7). O pedido local sai por `definir_privacidade(ativar)`,
só com a sessão ativa e a permissão efetiva `privacidade`; a
resposta `privacidade_estado` do host passa pelo módulo,
`visao_privacidade()` expõe o estado e `visao_local()` expõe
`privacidade_ativa`; fechar a sessão volta o estado pra
desconhecido. Sem a fábrica, `visao_privacidade()` é None.
Validado com 42 verificações locais junto do servidor real
(ligar e desligar de ponta a ponta, operador desligando local,
permissão tirada e fim de sessão desligando, plataforma sem
suporte recusando). Pendente de máquina real: ver a tela local
coberta de verdade no host.

## Câmera como fonte de vídeo ligada nos dois núcleos

Feito (ciclo de 21/12/2026 00:42): as câmeras anunciadas pelo
host no login ficam em `cameras` do cliente. O pedido local sai
por `trocar_fonte_video(fonte, indice)`: câmera só com a
permissão efetiva `camera` e índice anunciado (sem isso o pedido
nem sai); a confirmação `fonte_video_alterada` do host muda
`fonte_video`/`camera_atual` — confirmação de índice
desconhecido é ignorada sem mudar nada. Em modo câmera,
`_receber_quadro` só aceita quadro da câmera escolhida e ignora
quadro de monitor (e o inverso em modo monitor). `visao_local()`
expõe `fonte_video` e `camera`. Validado com 31 verificações
locais junto do servidor real. Pendente de máquina real: ver a
câmera de verdade do host na máquina do Leozera.

## Reinício remoto ligado nos dois núcleos

Feito (ciclo de 21/12/2026 01:02): a `ConfigCliente` aceita
`fabrica_reinicio=`, que cria o `ReinicioRemoto` de
`vd_cliente_reinicio.py` (estado que só muda com a confirmação
do host: pedido pendente não finge que já valeu, e sem
confirmação o estado é desconhecido, não "parado"). O pedido
local sai por `pedir_reiniciar(confirmar)`, só com a sessão
ativa, a permissão efetiva `reiniciar` e a confirmação literal
em booleano True (ESPEC-05 §3.7 item 11: reiniciar abre
confirmação com aviso); a resposta `reiniciar_estado` do host
passa pelo módulo, `visao_reinicio()` expõe o estado e
`visao_local()` expõe `reinicio_estado`; fechar a sessão volta
o estado pra desconhecido. Sem a fábrica, `visao_reinicio()` é
None. Validado com 28 verificações locais junto do servidor
real (pedido confirmado de ponta a ponta, sem confirmação e sem
permissão recusados dos dois lados). Pendente de máquina real:
ver o aparelho reiniciar e a sessão cair de verdade.

## Opções de exibição ligadas nos dois núcleos

Feito (ciclo de 21/12/2026 01:12): a `ConfigCliente` aceita
`fabrica_opcoes=`, que cria as `OpcoesRemotas` de
`vd_cliente_opcoes.py` (mesma validação do host; estado que só
muda com a confirmação do host: pedido pendente não finge que
já valeu, e sem confirmação o estado é desconhecido). O pedido
local sai por `definir_opcoes(qualidade, fps, codec, croma)`,
só com a sessão ativa; a resposta `opcoes_estado` do host
passa pelo módulo, `visao_opcoes()` expõe o estado e
`visao_local()` expõe `opcoes`; fechar a sessão volta o
estado pra desconhecido. Sem a fábrica, `visao_opcoes()` é
None e o pedido sai só com a forma montada, pra validação do
host. Validado com 34 verificações locais junto do servidor
real (pedido confirmado de ponta a ponta com parâmetros do
QoS, recusas dos dois lados). Pendente de máquina real: ver a
qualidade/FPS mudarem no vídeo de verdade.

## Resolução do monitor ligada nos dois núcleos

Feito (ciclo de 21/12/2026 01:22): a `ConfigCliente` aceita
`fabrica_resolucao=`, que cria a `ResolucaoRemota` de
`vd_cliente_resolucao.py` (mesma validação do host; a geometria
local só muda com a confirmação do host). O pedido local sai
por `definir_resolucao(monitor, largura, altura)`, só com a
sessão ativa, o serviço de exibição assinado e um monitor
conhecido; a resposta `resolucao_estado` do host passa pelo
módulo, a geometria do monitor conhecido acompanha a
confirmação, `visao_resolucao()` expõe o confirmado e
`visao_local()` expõe `resolucao`; fechar a sessão limpa o
confirmado, porque o host restaura a resolução original no
fim. Sem a fábrica, `visao_resolucao()` é None e o pedido sai
só com a forma montada, pra validação do host. Validado com
31 verificações locais junto do servidor real (login completo,
pedido confirmado de ponta a ponta, restauração pelo operador,
recusas dos dois lados). Pendente de máquina real: ver a
resolução mudar no monitor de verdade.

## Recaptura de monitores ligada nos dois núcleos

Feito (ciclo de 21/12/2026 05:12): a `ConfigCliente` aceita
`fabrica_monitores=`, que cria os `MonitoresRemotos` de
`vd_cliente_monitores.py` (mesma validação do host; a lista
local só muda com a confirmação do host). O pedido local sai
por `capturar_monitores()`, só com a sessão ativa e o serviço
de exibição assinado; a resposta `monitores_estado` do host
passa pelo módulo, a lista conhecida e o monitor atual
acompanham a confirmação, `visao_monitores()` expõe o
confirmado e `visao_local()` expõe `monitores_recaptura`;
fechar a sessão limpa o confirmado, porque a abertura da
próxima sessão anuncia a lista de novo. Sem a fábrica,
`visao_monitores()` é None e o pedido sai só com a forma
montada, pra validação do host. Validado com 25 verificações
locais junto do servidor real (login completo, recaptura
confirmada de ponta a ponta, recusas dos dois lados). Pendente
de máquina real: ver a lista mudar ao ligar/desligar um monitor
de verdade no host.

## Impressora remota ligada nos dois núcleos

Feito (ciclo de 21/12/2026 01:32): a `ConfigCliente` aceita
`fabrica_impressora=`, que cria a `ImpressoraRemota` de
`vd_cliente_impressora.py` (mesma validação do host; o
trabalho só entra nos aceitos com a confirmação do host:
pedido pendente não finge que já imprimiu). O pedido local
sai por `imprimir(documento, formato, copias, impressora)`
(também atende por `pedir_impressao()`), só com a sessão
ativa e a permissão efetiva `impressora`; a resposta
`impressora_estado` do host passa pelo módulo,
`visao_impressora()` expõe o confirmado e `visao_local()`
expõe `impressora`; fechar a sessão não desfaz trabalho
aceito, porque ele já está com o backend do host. Sem a
fábrica, `visao_impressora()` é None e o pedido sai só com a
forma montada, pra validação do host. Validado com 51
verificações locais junto do servidor real (login completo,
pedido confirmado de ponta a ponta, recusas dos dois lados).
Pendente de máquina real: ver o documento sair na impressora
de verdade do aparelho.

## Pastas do host ligadas nos dois núcleos

Feito (ciclo de 21/12/2026 02:12): a `ConfigCliente` aceita
`fabrica_pastas=`, que cria as `PastasRemotas` de
`vd_cliente_pastas.py` (mesma validação do host). Os pedidos
locais saem por `listar_pasta(caminho)`,
`remover_pasta(caminho, confirmar=True)` e
`renomear_pasta(caminho, novo_caminho)`, só com a sessão ativa,
a permissão efetiva `arquivo` e o serviço de arquivo assinado;
a resposta `pasta_estado` do host passa pelo módulo e o estado
local (última listagem e última ação) só muda com a confirmação
do host. `visao_local()` expõe `pastas`. Sem a fábrica, os
pedidos recebem `pastas_indisponivel`. Validado com 22
verificações locais junto do servidor real (login completo,
listar/remover/renomear de ponta a ponta, regressão do
test_delay). Pendente de máquina real: ver a pasta mudar no
disco de verdade do aparelho.

## Display virtual ligado nos dois núcleos

Feito (ciclo de 21/12/2026 01:42): a `ConfigCliente` aceita
`fabrica_display=`, que cria o `DisplayRemoto` de
`vd_cliente_display.py` (mesma validação do host; o monitor
só entra nos ligados com a confirmação do host: pedido
pendente não finge que a tela já existe). Os pedidos locais
saem por `criar_display_virtual(finalidade, largura, altura,
hz)`, `trocar_modo_display_virtual(indice, largura, altura,
hz)` e `desligar_display_virtual(indice)`, só com a sessão
ativa e o serviço de exibição assinado; a resposta
`display_virtual_estado` do host passa pelo módulo,
`visao_display()` expõe o confirmado e `visao_local()`
expõe `display_virtual`; fechar a sessão limpa os ligados
locais, porque no modo padrão do host o que a sessão criou
sai junto com ela. Sem a fábrica, `visao_display()` é None
e o pedido sai só com a forma montada, pra validação do
host. Validado com 40 verificações locais junto do servidor
real (login completo, criar/trocar modo/desligar confirmados
de ponta a ponta, recusas dos dois lados). Pendente de
máquina real: ver a tela virtual de verdade no aparelho.

## Pedido de quadro-chave ligado no núcleo (ESPEC-03 §1, §3 e §8)

Feito (ciclo de 21/12/2026 01:52): o `DecodificadorCliente`
já marcava `precisa_chave` ao receber delta sem chave ou
buraco na sequência ("a interface pede um quadro-chave
novo"), mas o `ClienteSessao` não tinha como pedir — o vídeo
só voltava no próximo quadro-chave do intervalo do
codificador. O pedido local `pedir_quadro_chave(monitor=None)`
só vale com a sessão ativa e o serviço de vídeo assinado,
valida o monitor contra os anunciados ("todos" só no modo
ver todos) e sai como `{"tipo": "pedir_quadro_chave",
"monitor": alvo}`; a confirmação `quadro_chave_pedido` do
host é contada em `quadros_chave_confirmados` (pedido
pendente não finge que a chave já chegou) e os dois
contadores saem na `visao_local()`. A montagem chama o
pedido quando o decodificador marca `precisa_chave`.
Validado com 21 verificações locais junto do servidor, do
codificador e do decodificador reais. Pendente de máquina
real: ver a tela se recuperar na hora com o encoder de
verdade na máquina do prestador.

## Gravação automática do host ligada no núcleo (ESPEC-03 §7, ESPEC-02 §5.2)

Feito (ciclo de 21/12/2026 02:02): o controlador já gravava a
própria sessão (lado controlador da ESPEC-03 §7), mas não
tinha como saber que o host estava gravando a sessão
recebida — nenhum tipo consumia o aviso. Novo
`recriacao/cliente/vd_cliente_gravacao_host.py` (original,
da spec): `GravacaoHostRemota` consome o aviso
`gravacao_host_estado` do host e só então o estado local
muda (gravando, automática, codec; na parada, pacotes e
bytes finais). A gravação é política do aparelho: o
controlador não pede, não liga e não desliga — só fica
sabendo. Com `fabrica_gravacao_host=` na configuração, o
`ClienteSessao` despacha o tipo sempre com a permissão
efetiva `gravacao`, expõe `visao_gravacao_host()` e o bloco
`gravacao_host` na `visao_local()`, e o fechamento da sessão
marca o estado como encerrado (últimos totais ficam, nada
segue gravando). Forma fora da régua (início com totais,
parada sem totais, total negativo, codec fora da negociação,
campo com cara de segredo ou desconhecido) é recusada sem
mudar o estado. Sem a fábrica, as mensagens marcam
`gravacao_host_indisponivel`. Validado com 50 verificações
locais junto do servidor real. Pendente de máquina real: ver
o aviso na interface com a sessão de verdade na máquina do
prestador.

## Elevação de privilégio ligada no núcleo (ESPEC-02 §5.2, ESPEC-05 §3.7 item 1)

Feito (ciclo de 21/12/2026 02:32): o controlador não tinha
como pedir a elevação do processo do host nem como saber que
ela aconteceu — nenhum tipo consumia a confirmação. Novo
`recriacao/cliente/vd_cliente_elevacao.py` (original, da
spec): `ElevacaoRemota` consome a confirmação
`elevacao_estado` do host e só então o estado local muda pra
`elevado` (antes da confirmação é desconhecido, não
"sem_elevacao"). O pedido local `pedir_elevar()` só vale com a
sessão ativa e a permissão efetiva `teclado`, sai como
`{"tipo": "elevar"}` sem credencial nenhuma — quem confirma é
a pessoa no aparelho — e marca o pedido como pendente sem
fingir a confirmação. Com `fabrica_elevacao=` na configuração,
o `ClienteSessao` despacha o tipo, expõe `visao_elevacao()` e
o bloco `elevacao_estado` na `visao_local()`, e o fechamento
da sessão volta o estado pra desconhecido. Forma fora da
régua (estado diferente de `elevado`, `aceito` não booleano
True, campo com cara de segredo) é recusada sem mudar o
estado. Sem a fábrica, as mensagens marcam
`elevacao_indisponivel`. Validado com 39 verificações locais
junto do servidor real. Pendente de máquina real: ver o estado
elevado na interface com a sessão de verdade na máquina do
prestador.


## Verificação de saúde da sinalização (ESPEC-02 §3.5)

Feito (ciclo de 21/12/2026 03:42): quem pergunta a saúde da
conexão de sinalização não tinha par local — nenhum módulo
montava o HealthCheck da ESPEC-02 §3.5 nem conferia a resposta.
Novo `recriacao/cliente/vd_cliente_saude.py` (original, da
spec): `SaudeEncontroCliente` monta
`{"tipo": "verificacao_saude", "token": ...}` com gerador de
token injetável, guarda um único pedido pendente (montar outro
substitui e conta), e só confirma saúde com `saude_resposta`
de resultado ok, token idêntico e dentro do prazo (padrão
10 s, faixa 0,1..120, relógio injetável), registrando a
latência em milissegundos; token trocado, resultado diferente,
campo com cara de segredo ou atraso recusam sem fingir saúde.
O resumo só traz contadores e a última latência, nunca um
token. Validado com 23 verificações locais junto do módulo do
servidor, ponta a ponta entre os dois. Pendente de máquina
real: ver a sondagem na conexão de sinalização de verdade.


## Consulta de presença de aparelhos (ESPEC-02 §3.5)

Feito (ciclo de 21/12/2026 04:12): o servidor de encontro já
respondia a consulta de presença (`consultar` ->
`presenca_resposta` com o mapa id -> online), mas nenhum
módulo do cliente montava o pedido nem conferia a resposta —
os indicadores de presença da lista de aparelhos não tinham
lado de cliente no núcleo. Novo
`recriacao/cliente/vd_cliente_presenca.py` (original, da
spec): `ConsultaPresencaCliente` monta
`{"tipo": "consultar", "ids": [...]}` validando os IDs
(numéricos de 4 a 12 dígitos, duplicados fora, teto de 200),
guarda um único pedido pendente (montar outro substitui e
conta) e só aceita `presenca_resposta` dentro do prazo
(padrão 10 s, faixa 0,1..120, relógio injetável) com
exatamente os IDs pedidos e valores booleanos de verdade;
`esta_online()` devolve None pra ID não consultado, nunca
um False inventado. O resumo só traz contadores, a última
latência e quantos estavam online. Validado com 32
verificações locais no módulo novo; a interoperação com o
servidor foi conferida por leitura dos campos da consulta e
da resposta. Pendente de máquina real: ver os indicadores
de presença na lista de aparelhos de verdade.

## Caixa de mensagem do host (MessageBox / BackNotification)

Feito (ciclo de 21/12/2026 05:22): o lado do controlador da família
da ESPEC-02 §5.2. `vd_cliente_caixa.py` — `CaixaMensagemCliente`:
aceita `caixa_mensagem` na forma fechada do contrato (mesma régua
do host, campo desconhecido ou com cara de segredo recusado), uma
pendente por vez sem trocar a que está na tela, cancelamento do
host só com o id da pendente e confirmação só do id respondido;
`responder(botao)` monta a `caixa_mensagem_resposta` (a
BackNotification) uma vez só, com botão oferecido. Ligada no
`vd_cliente_sessao.py` com `fabrica_caixa=`,
`responder_caixa_mensagem()` e `visao_caixa()`; sem a fábrica,
`caixa_indisponivel`. O resumo só traz contadores e o último
botão, nunca título nem texto. 36 verificações locais passaram
nos dois módulos novos, com o fluxo completo de ponta a ponta;
a ligação nos núcleos foi conferida por leitura e análise
estática de sintaxe, sem executar o código baixado do repo.
Pendente de máquina real: a caixa desenhada na interface de
verdade.

## Chamada de voz (conversa entre controlador e host)

Feito (ciclo de 21/12/2026 05:32): o lado do controlador da
chamada de voz da sessão, que não existia em nenhum dos dois
núcleos — o áudio que existia é o de reprodução (o som do host),
não a conversa. `vd_cliente_voz.py` — `ChamadaVozRemota`:
`pedir()` monta a `chamada_voz_pedir` e deixa a chamada
aguardando, `receber()` trata a `chamada_voz_estado` do host
validando o estado (ativa/recusada só com pedido aguardando,
encerrada casando com a chamada em curso ou com o nosso
encerramento) e `encerrar()` monta a `chamada_voz_encerrar`;
uma chamada por vez, estados aguardando/ativa/recusada/
encerrada, campo desconhecido ou com cara de segredo recusa sem
mudar o estado. Ligada no `vd_cliente_sessao.py` com
`fabrica_voz=`, `pedir_chamada_voz()`,
`encerrar_chamada_voz()` e `visao_voz()`, com a chamada na
`visao_local()`; sem a fábrica, `voz_indisponivel`. O resumo só
traz o estado e contadores. 47 verificações locais passaram nos
dois módulos novos e na integração com login completo entre os
núcleos reais (pedir → aceitar → ativa → encerrar, recusar, sem
permissão, sem assinatura, sem fábrica, campo com segredo e
regressão de test_delay). Pendente de máquina real: microfone e
alto-falante de verdade e a captura/reprodução da voz.

## Captura de tela (foto instantânea do monitor)

Feito (ciclo de 21/12/2026 05:42): o lado do controlador da
captura de tela da sessão (ESPEC-01 §6, grupo session_*), que
não existia em nenhum dos dois núcleos.
`vd_cliente_captura_tela.py` — `CapturaTelaRemota`: `pedir()`
monta a `captura_tela_pedir` (um pedido por vez), `receber()`
trata a `captura_tela` do host só casando com o monitor do
pedido pendente e validando dimensões 1..16384, formato
png/jpeg e base64 de até 20 MiB; campo desconhecido ou com
cara de segredo recusa sem mudar o estado. Ligada no
`vd_cliente_sessao.py` com `fabrica_captura_tela=`,
`pedir_captura_tela()`, `visao_captura_tela()` (metadados) e
`dados_captura_tela()` (base64 pra interface salvar), com a
captura na `visao_local()` e o pendente encerrado junto com a
sessão; sem a fábrica, `captura_tela_indisponivel`. O resumo
só traz metadados e contadores, nunca os dados. 22
verificações locais passaram nos dois módulos novos, com a
interoperação completa entre eles; a ligação nos núcleos foi
conferida por leitura e análise estática de sintaxe, sem
executar o código baixado do repo. Pendente de máquina real:
a foto de uma tela real vinda do backend de captura do host.

## Relatório de atraso pro QoS do host (qos_sonda)

Feito (ciclo de 21/12/2026 06:02): o cliente media o atraso
do test_delay e guardava em `ultimo_atraso`, mas nunca
devolvia o valor pro host — a sonda da ESPEC-03 §7 morria no
controlador e o QoS do host nunca adaptava nada a partir de
uma sessão real. Agora `_receber_test_delay` devolve a
mensagem `qos_sonda` com `atraso_ms` medido; a confirmação
`qos_estado` do host é validada (parâmetros com fps e
taxa_bps numéricos; forma errada é `qos_estado_invalido` sem
tocar no estado vigente) e fica guardada pra interface em
`visao_qos()`. Sem a fábrica de sonda no host, a resposta é
`qos_indisponivel` e o test_delay segue medindo local como
antes. Validado com 28 verificações locais junto do
servidor real (login completo e ponta a ponta). Pendente de
máquina real: o efeito visível da adaptação (FPS/taxa) numa
sessão de verdade na máquina do Leozera.

Feito (ciclo de 21/12/2026 06:22): sessão dedicada de
transferência de arquivos (ESPEC-03 §6), contraparte do
servidor. Com `modo_sessao="arquivo"` na `ConfigCliente`, o
login pede esse modo e a sessão ativa sem codec de vídeo
(`login_ok` com codec vazio é aceito só nesse modo), só com a
permissão de arquivo; `assinar()` de outro serviço falha aqui
mesmo com `servico_fora_do_modo_arquivo`, sem sair pro host, e
a `visao_local()` traz o `modo`. No modo remoto (padrão) nada
mudou: codec segue conferido na ativação. Validado com 17
verificações locais junto do servidor real. Pendente de
máquina real: o navegador de pastas dos dois lados sobre o
disco de verdade na máquina do Leozera.

## Atenção segura (Ctrl+Alt+Del)

Feito (ciclo de 21/12/2026 06:42): o lado do controlador de
enviar Ctrl+Alt+Del (ESPEC-05 §3.9 item 10, ESPEC-02 §5.2),
contraparte do servidor. `vd_cliente_atencao.py` —
`AtencaoSeguraRemota`: `montar_pedido()` monta a
`ctrl_alt_del` sem campo extra, `marcar_pedido()` registra a
saída sem fingir entrega e `tratar()` só confirma com a
resposta `ctrl_alt_del`/`enviada` do host na forma certa;
forma errada ou campo com cara de segredo recusa sem mudar o
estado. Ligada no `vd_cliente_sessao.py` com
`fabrica_atencao=`, `enviar_ctrl_alt_del()`, `visao_atencao()`
e a permissão efetiva de teclado exigida dos dois lados; sem
a fábrica, `atencao_indisponivel`. 35 verificações locais
passaram nos dois módulos novos (puros, ponta a ponta entre
eles); a ligação nos núcleos foi conferida por leitura e
análise estática de sintaxe, sem executar o código baixado do
repo. Pendente de máquina real: ver a tela de atenção segura
aparecer no aparelho controlado de verdade.

## Bloqueio de tela do computador remoto (ESPEC-02 §5.2, ESPEC-05 §3.9 item 12 e §3.10)

Novo `vd_cliente_bloqueio_tela.py` — `BloqueioTelaRemota`:
`montar_pedido()` monta `{"tipo": "bloquear_tela"}`,
`marcar_pedido()` só registra a saída e `tratar()` só muda o
estado com a confirmação `bloqueada: true` do host (inclusive a
do bloqueio ao encerrar a sessão); forma inválida ou campo de
segredo recusa sem mudar o estado. Ligado no
`vd_cliente_sessao.py` com `fabrica_bloqueio_tela=`,
`enviar_bloquear_tela()`, `visao_bloqueio_tela()` e a permissão
efetiva `teclado` dos dois lados; sem a fábrica,
`bloqueio_tela_indisponivel`. 25 verificações locais passaram
nos dois módulos novos. Pendente de máquina real: o bloqueio de
verdade pelo mecanismo do sistema na máquina do Leozera.

Atualização (bloquear ao fim definido pelo controlador):
`BloqueioTelaRemota` ganhou `montar_definicao(ativo)` /
`marcar_definicao()` / `tratar_definicao()`: o estado local da
opção (`bloqueio_fim_ativo` na visão) só muda com a confirmação
`bloqueio_fim_estado` do host. Ligado no
`vd_cliente_sessao.py` com `definir_bloqueio_fim(ativo)`, só com
a sessão ativa e a permissão efetiva `teclado`. 34
verificações locais passaram (módulos puros e login completo
dos dois núcleos).

## Nota da sessão remota (ESPEC-02 §5.2, ESPEC-05 §3.9 item 9)

Novo `vd_cliente_nota.py` — `NotaSessaoRemota`:
`montar_pedido_leitura()` monta `{"tipo": "nota_pedir"}`,
`montar_envio(texto)` valida o texto localmente (texto de
verdade, até 4000 caracteres) e monta o envio, `marcar_pedido()`
só registra a saída e `tratar()` só muda o estado com a
confirmação do host; forma inválida ou campo de segredo recusa
sem mudar o estado, e a visão não traz o texto. Ligado no
`vd_cliente_sessao.py` com `fabrica_nota=`, `pedir_nota()`,
`enviar_nota(texto)` e `visao_nota()`; sem a fábrica,
`nota_indisponivel` nas respostas e os pedidos saem crus. 26
verificações locais passaram nos dois módulos novos; a ligação
nos núcleos foi conferida por leitura e análise estática de
sintaxe, sem executar o código baixado do repo. Pendente de
máquina real: abrir o diálogo de anotações no programa de
verdade e ver o texto anterior carregado.

## Seguir cursor e janela remota (ESPEC-02 §5.2, ESPEC-05 §3.10)

Novo `vd_cliente_seguir.py` — `SeguirRemoto`:
`montar_definicao(cursor=None, janela=None)` monta
`{"tipo": "seguir_definir", ...}` só com os campos pedidos e
só com booleano de verdade (outro valor levanta ValueError),
`marcar_definicao()` só registra a saída e `tratar()` só muda
o estado local com a confirmação `seguir_estado` do host — é
esse estado confirmado que o menu de exibição marca. Forma
inválida, campo extra ou campo de segredo recusa sem mudar o
estado; fechar a sessão limpa o pendente e volta as opções pro
não confirmado, mantendo os totais. Ligado no
`vd_cliente_sessao.py` com `fabrica_seguir=`,
`definir_seguir(cursor=None, janela=None)` (só com a sessão
ativa) e `visao_seguir()`; sem a fábrica, `seguir_indisponivel`
nas respostas e o pedido sai cru. 35 verificações locais
passaram (módulos puros e login completo dos dois núcleos
reais). Pendente de máquina real: marcar as opções no menu de
exibição do programa de verdade e ver a tela acompanhar.

## Desativar som da sessão (ESPEC-02 §5.2, ESPEC-05 §3.10)

Novo `vd_cliente_som.py` — `SomRemoto`:
`montar_definicao(ativo)` monta
`{"tipo": "som_definir", "ativo": ...}` só com booleano de
verdade (outro valor levanta ValueError), `marcar_definicao()`
só registra a saída e `tratar()` só muda o estado local com a
confirmação `som_estado` do host — é esse estado confirmado
que o menu de exibição marca em "Desativar som". Forma
inválida, campo extra ou campo de segredo recusa sem mudar o
estado; fechar a sessão limpa o pendente e volta o som pro
não confirmado, mantendo os totais. Ligado no
`vd_cliente_sessao.py` com `fabrica_som=`, `definir_som(ativo)`
(só com a sessão ativa) e `visao_som()`; sem a fábrica,
`som_indisponivel` nas respostas e o pedido sai cru. 38
verificações locais passaram (módulos puros e login completo
dos dois núcleos reais). Pendente de máquina real: desativar
o som no menu do programa de verdade e o áudio parar de
chegar.

## Mostrar cursor remoto (ESPEC-02 §5.2, ESPEC-05 §3.10)

Novo `vd_cliente_mostrar_cursor.py` — `MostrarCursorRemoto`: `montar_definicao(visivel)` monta `{"tipo": "cursor_mostrar_definir", "visivel": ...}` só com booleano de verdade, `marcar_definicao()` só registra a saída e `tratar()` só muda o estado local com a confirmação `cursor_mostrar_estado` do host — é esse estado confirmado que o menu marca em "Mostrar cursor remoto". Forma inválida, campo extra ou segredo recusa sem mudar o estado; fechar a sessão limpa o pendente. Ligado no `vd_cliente_sessao.py` com `fabrica_mostrar_cursor=`, `definir_mostrar_cursor(visivel)` e `visao_mostrar_cursor()`; sem a fábrica, `mostrar_cursor_indisponivel` nas respostas e o pedido sai cru. 28 verificações locais passaram. Pendente de máquina real: ocultar/mostrar o cursor no programa de verdade.

## Desabilitar área de transferência da sessão (ESPEC-02 §5.2, ESPEC-03 §5, ESPEC-05 §3.10)

Novo `vd_cliente_area_transferencia.py` — `AreaTransferenciaRemota`: `montar_definicao(ativa=None, arquivos=None)` monta `{"tipo": "clipboard_definir", ...}` com pelo menos um campo, só booleano de verdade, `marcar_definicao()` só registra a saída e `tratar()` só muda o estado local com a confirmação `clipboard_estado` do host — é esse estado confirmado que o menu marca em "Desabilitar área de transferência" e "Permitir copiar e colar arquivos". Forma inválida, campo extra ou segredo recusa sem mudar o estado; fechar a sessão limpa o pendente. Com a área confirmada como desativada, o núcleo recusa clipboard vindo do host e `observar_clipboard()` local não emite. Ligado no `vd_cliente_sessao.py` com `fabrica_area_transferencia=`, `definir_area_transferencia(ativa=None, arquivos=None)` (só com a sessão ativa) e `visao_area_transferencia()`; sem a fábrica, `area_transferencia_indisponivel` nas respostas e o pedido sai cru. 33 verificações locais passaram (módulos puros e login completo dos dois núcleos reais). Pendente de máquina real: desabilitar no menu do programa de verdade e a sincronização parar.

Novo `vd_cliente_permissoes.py` — `PermissoesRemotas`: `definir_iniciais(grade)` semeia a grade do login (validada, ordem canônica, sem duplicadas) e `tratar()` consome o `permissoes_atualizadas` que o host emite ao ajustar a grade no meio da sessão, devolvendo a grade nova e o que foi ganho e perdido; nome desconhecido, campo extra ou com cara de segredo recusa sem mudar nada. Ligado no `vd_cliente_sessao.py` com `fabrica_permissoes=`: a grade validada é copiada pra grade do núcleo, que é a consultada pelas travas locais de teclado, clipboard, arquivo, terminal, túnel e demais envios — revogar e conceder valem na hora, sem novo login. `visao_permissoes()` expõe grade, totais e últimas diferenças; sem a fábrica, `permissoes_indisponivel`. Pendente de máquina real: o host tirando uma permissão no programa de verdade e o controlador parando na hora.

## Monitor de qualidade da sessão (ESPEC-02 §5.2, ESPEC-05 §3.10)

Novo `vd_cliente_monitor_qualidade.py` — `MonitorQualidadeRemoto`: `montar_definicao(visivel)` monta `{"tipo": "monitor_qualidade_definir", "visivel": ...}` só com booleano de verdade, `montar_pedido()` monta `{"tipo": "monitor_qualidade_pedir"}` pra pedir dados frescos, `marcar_definicao()`/`marcar_pedido()` só registram a saída e `tratar()` só muda o estado local com a confirmação `monitor_qualidade_estado` do host — é esse estado confirmado, com os dados que o host mandou, que a sobreposição mostra. Dados fora das faixas, campo extra ou com cara de segredo, ou dados com o monitor desligado, recusam sem mudar o estado; fechar a sessão limpa o pendente e os dados. Ligado no `vd_cliente_sessao.py` com `fabrica_monitor_qualidade=`, `definir_monitor_qualidade(visivel)`, `pedir_monitor_qualidade()` e `visao_monitor_qualidade()`; sem a fábrica, `monitor_qualidade_indisponivel` nas respostas e os pedidos saem crus. 29 verificações locais passaram. Pendente de máquina real: a sobreposição no programa de verdade.

## Estilo de rolagem da sessão (ESPEC-02 §5.2, ESPEC-05 §3.5/§3.10)

Novo `vd_cliente_rolagem.py` — `RolagemRemota`: `montar_definicao(estilo, espessura=None)` monta `{"tipo": "rolagem_definir", ...}` validando local com a mesma régua do host (estilo automática/barra/bordas; espessura, quando vem, inteiro de verdade na faixa 1 a 500 — forma inválida levanta ValueError e nenhum pedido sai), `marcar_definicao()` só registra a saída e `tratar()` só muda o estado local com a confirmação `rolagem_estado` do host — é esse estado confirmado que o menu de exibição marca. Confirmação fora da forma, com campo extra ou com cara de segredo recusa sem mudar o estado; fechar a sessão limpa o pendente e volta o estilo pro não confirmado. Ligado no `vd_cliente_sessao.py` com `fabrica_rolagem=`, `definir_rolagem(estilo, espessura=None)` e `visao_rolagem()`; sem a fábrica, `rolagem_indisponivel` nas respostas e os pedidos saem crus. 41 verificações locais passaram. Pendente de máquina real: o estilo escolhido no programa de verdade.
