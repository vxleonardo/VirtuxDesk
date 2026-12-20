# ESPEC-RECRIACAO-02 — Protocolo e Servidores

Documento da onda de recriação do Virtux Desk (método REA: entender → recriar).
Escrito a partir da leitura do código real do repositório `vxleonardo/rustdesk`
na branch `master`, em 19/12/2026: o mediador de rendezvous
(`src/rendezvous_mediator.rs`), o cliente de conexão (`src/client.rs`), a
biblioteca comum (`libs/hbb_common`, submódulo fixado no commit `4aa4ed2`,
arquivos `src/config.rs`, `src/tcp.rs`, `src/bytes_codec.rs`) e as definições
de interface (`protos/rendezvous.proto` no submódulo e
`libs/base/protos/message.proto` no fork). Descreve tipos, fluxos e regras em
linguagem própria, sem reproduzir o código original.

Observação de escopo: os binários de servidor (hbbs e hbbr) não vivem neste
repositório; são um projeto irmão. Os papéis deles abaixo foram deduzidos do
protocolo que o cliente fala com eles, que é a parte que uma recriação
precisa reproduzir fielmente.

## 1. O conjunto

O sistema tem três papéis de rede:

- **Cliente controlador**: quem pede a sessão (no Virtux Desk, o prestador).
- **Cliente controlado**: quem recebe a sessão (o PC do cliente atendido).
  Controlador e controlado são o mesmo programa; o que muda é o papel na
  conversa. Todo cliente mantém uma ligação permanente de sinalização com o
  servidor de rendezvous.
- **hbbs (servidor de rendezvous e de IDs)**: é o "catálogo e porteiro".
  Guarda qual ID está online, em qual endereço público (IP e porta vistos do
  lado de fora), qual o tipo de NAT de cada um e qual a chave pública de
  identidade de cada ID. Recebe pedidos de conexão e apresenta um cliente ao
  outro. Não passa imagem, som nem comandos da sessão.
- **hbbr (servidor de relay)**: é o "túnel reserva". Quando a ligação direta
  entre os dois clientes não é possível, os dois se conectam ao hbbr com um
  mesmo identificador de sessão (UUID) e ele costura os dois fluxos de bytes,
  repassando um para o outro até o fim da sessão. Ele enxerga só tráfego
  cifrado de ponta a ponta.

Existe ainda um quarto papel opcional no próprio cliente controlado: a
**escuta direta** (direct server), uma porta TCP aberta na rede local para
conexões sem passar pelo rendezvous, usada em intranet.

## 2. Portas e canais

Valores padrão definidos na biblioteca comum (`config.rs`):

| Porta | Transporte | Uso |
|---|---|---|
| 21115 (RENDEZVOUS_PORT − 1) | TCP | Teste de NAT no hbbs (`TestNatRequest`/`TestNatResponse`, ver §3.4). É canal próprio do protocolo, não STUN |
| 21116 (RENDEZVOUS_PORT) | UDP | Registro de presença no hbbs (heartbeat de "estou online", `RegisterPeer`) |
| 21116 | TCP | Sinalização com o hbbs: registro de chave, pedido de conexão, status online, furo TCP |
| 21117 (RELAY_PORT) | TCP | Relay no hbbr |
| 21118 (RENDEZVOUS_PORT + 2) | TCP/WebSocket | Rendezvous via WebSocket (alternativa quando UDP/TCP puro é bloqueado; um frame binário WS = uma mensagem protobuf, sem o cabeçalho de enquadramento) |
| 21118 (RENDEZVOUS_PORT + 2) | TCP | Escuta direta do cliente controlado (mesmo número, outro processo: é o cliente, não o hbbs; configurável na opção `direct-access-port`) |
| 21119 (RELAY_PORT + 2) | TCP/WebSocket | Relay via WebSocket no hbbr |
| 21119 (RENDEZVOUS_PORT + 3) | UDP | Descoberta em rede local (`PeerDiscovery`, ver §3.5). **Não confundir** com o 21119 TCP/WebSocket do relay: mesmo número, transporte e dono diferentes |

Notas sobre os papéis do 21118: ele acumula dois usos que nunca colidem
porque vivem em processos diferentes. No **servidor** (hbbs) é a escuta
WebSocket do rendezvous. No **cliente controlado** é a escuta direta
(direct server) para conexões por IP na LAN. Quem implementa deve tratar
os dois como ouvintes separados, configuráveis por opções distintas.

O endereço do rendezvous é resolvido nesta ordem: servidor embutido na
compilação, opção `custom-rendezvous-server`, configuração salva e, por fim, a
lista padrão do projeto. O servidor de relay, quando não configurado
explicitamente (opção `relay-server`), é **derivado do host do rendezvous**:
mesmo host, porta de relay (21117, ou 21119 no caminho WebSocket). Se o
endereço do rendezvous vier sem porta, usa-se a porta padrão do rendezvous
antes de derivar. No Virtux Desk, a compilação injeta o servidor próprio da
Virtux e a chave pública correspondente, então o conjunto nasce apontado
para a infraestrutura da casa.

### Enquadramento (framing)

Toda mensagem TCP (e cada datagrama de sinalização) é um pacote protobuf
precedido de um cabeçalho de tamanho variável de 1 a 4 bytes: os dois bits
baixos do primeiro byte dizem quantos bytes o cabeçalho tem, e o comprimento
do pacote é o valor do cabeçalho deslocado de 2 bits. O limite máximo de
pacote é 2^30 − 1 bytes. É um formato simples, mas é a primeira coisa que
qualquer implementação compatível precisa acertar byte a byte.

Os dois esquemas protobuf são:

- `rendezvous.proto` (pacote `hbb`): sinalização entre clientes e hbbs/hbbr.
  A mensagem de envelope é `RendezvousMessage`, um `oneof` com o tipo da
  mensagem em cada campo numerado.
- `message.proto`: a sessão já estabelecida entre controlador e controlado,
  com envelope `Message`, também um `oneof`.

## 3. Identidade e registro

### 3.1 Nascimento da identidade

Na primeira execução, o cliente gera localmente:

- um **ID numérico** (o número que o usuário digita para conectar);
- um **par de chaves de assinatura Ed25519**, que é a identidade
  criptográfica permanente daquele aparelho;
- um **UUID de aparelho**, usado pelo servidor para reconhecer a máquina por
  trás do ID.

ID, chave privada e UUID ficam guardados no arquivo de configuração local.
A chave privada nunca sai da máquina.

### 3.2 Registro da chave pública (RegisterPk)

Pelo canal TCP de sinalização, o cliente envia `RegisterPk` com ID, UUID do
aparelho e chave pública. O hbbs responde `RegisterPkResponse` com um
resultado dentre: OK, UUID não confere (UUID_MISMATCH), ID já existe
(ID_EXISTS), tentativas demais (TOO_FREQUENT), formato de ID inválido,
não suportado, erro de servidor ou recurso não implantado. Junto pode vir o
`keep_alive`, o intervalo em segundos que o servidor manda usar no
re-registro. Se o servidor responder que o UUID não confere, o cliente trata
o conflito (gera nova identidade de registro) e tenta de novo.

Com a chave registrada, o hbbs passa a poder **assinar o vínculo ID + chave
pública** daquele cliente. Esse vínculo assinado (`IdPk`) é a peça central da
segurança do sistema, detalhada na seção 6.

### 3.3 Registro de presença (RegisterPeer)

A presença é mantida por um laço permanente no cliente (o mediador de
rendezvous), em dois canais:

- **UDP**: o cliente envia `RegisterPeer` para a porta UDP do hbbs em
  intervalos regulares. A constante de intervalo é `REG_INTERVAL = 15 s`.
  `RegisterPeer` é **leve de propósito**: só `id` (string) e `serial`
  (inteiro, o serial de **configuração** descrito abaixo). Não carrega UUID
  nem chave; isso é trabalho do `RegisterPk` (§3.2), que é mensagem separada.
  É assim que o hbbs aprende o endereço público (IP e porta) de onde o
  cliente fala, peça essencial para a travessia de NAT. Se o hbbs responder
  `RegisterPeerResponse` pedindo a chave (`request_pk = true`), o cliente
  executa o registro de chave da seção 3.2. Esse `request_pk` é o gatilho
  normal do `RegisterPk`: primeiro acesso, troca de IP observada pelo
  servidor ou chave ainda desconhecida dele.
- **Serial de configuração**: o `serial` do `RegisterPeer` é o serial da
  configuração de servidores que o cliente conhece, não um contador de
  registros nem um número do aparelho. O hbbs compara com o serial dele:
  se o do servidor for maior, ele pode **empurrar um `ConfigUpdate`**
  (lista atualizada de servidores de rendezvous + serial novo) junto da
  resposta. Isso vale também para o `RegisterPeerResponse` em UDP, não só
  para o teste de NAT. Ao receber um `ConfigUpdate` com serial maior, o
  cliente adota a lista e passa a ecoar o serial novo nos registros
  seguintes.
- **TCP**: uma conexão longa com o hbbs recebe as notificações destinadas
  àquele ID (pedidos de conexão, pedidos de relay, pedidos de endereço
  local) e é vigiada por temporizadores: se ficar tempo demais sem mensagem
  (uma vez e meia o keep-alive aprendido do `RegisterPkResponse`, ver §3.2),
  o mediador derruba e reconecta, e **o registro é refeito após a
  reconexão** (presença UDP e, se o servidor pedir, o `RegisterPk`).

O mediador roda em dose dupla: uma instância cuida do IPv4 e outra do IPv6,
cada uma com seu laço de registro.

### 3.4 Teste de NAT (TestNat)

Para decidir a estratégia de conexão, cada cliente descobre seu tipo de NAT
**pelo próprio protocolo, falando com o hbbs na porta 21115/TCP**
(RENDEZVOUS_PORT − 1). Não há STUN nem servidor externo envolvido.

O cliente abre conexões TCP com o hbbs (porta principal e porta de teste) e
envia `TestNatRequest`. O `TestNatResponse` devolve a **porta pública
observada daquela conexão** (o mapeamento que o NAT criou para ela, visto do
lado do servidor). Comparando a porta observada entre conexões/destinos
diferentes, o cliente classifica o NAT em **assimétrico** (cone: o mesmo
endereço público serve para qualquer destino, cenário favorável à conexão
direta) ou **simétrico** (cada destino ganha um mapeamento novo, cenário
hostil). A resposta do teste também pode carregar uma `ConfigUpdate`, com a
lista atualizada de servidores de rendezvous e um número de série, maneira
de o servidor reconfigurar a frota sem recompilar o cliente. (O mesmo
`ConfigUpdate` pode vir no `RegisterPeerResponse`, ver §3.3; quem implementa
deve aceitar os dois caminhos.)

### 3.5 Consultas auxiliares e descoberta em rede local

- `OnlineRequest`/`OnlineResponse`: o cliente pergunta ao hbbs quais IDs de
  uma lista estão online; a resposta é um mapa de bits com o estado de cada
  um. É o que alimenta os indicadores de presença da lista de dispositivos.
- `HealthCheck`: mensagem de vivacidade com token, usada nas verificações de
  saúde da conexão de sinalização.

#### Descoberta LAN (`PeerDiscovery`)

Canal separado do rendezvous, sem servidor no meio:

- **Transporte**: UDP na porta **21119** (RENDEZVOUS_PORT + 3), em difusão
  (broadcast). Não confundir com o relay WebSocket, que também usa o número
  21119 mas em TCP e no hbbr (ver §2).
- **Formato de fio**: a mensagem protobuf `PeerDiscovery` vai **crua no
  datagrama, sem o cabeçalho de enquadramento** de 1 a 4 bytes usado no TCP.
  Um datagrama = uma mensagem.
- **Comandos**: o campo `cmd` distingue `ping` (pergunta) de `pong`
  (resposta). Quem procura pares envia `ping` em broadcast; quem está com a
  descoberta habilitada responde `pong` dirigido a quem perguntou.
- **Campos**: `mac` (endereço MAC da interface, string), `id` (ID do
  aparelho, string), `hostname` (nome da máquina, string), `username`
  (usuário da sessão, string), `platform` (plataforma/sistema, string) e
  `cmd` (string). O `pong` preenche os campos de identidade de quem
  responde; o `ping` pode ir com eles vazios, salvo o `cmd`.
- **Alcance**: o broadcast é enviado **por interface/sub-rede** (para o
  endereço de difusão de cada interface ativa), não uma vez só para
  255.255.255.255. As respostas são coletadas por um tempo curto e viram a
  lista de pares da LAN, guardada localmente.
- **Wake-on-LAN**: a partir dos pares guardados (ID ↔ MAC conhecidos pela
  descoberta), o cliente pode montar e enviar o pacote mágico de
  Wake-on-LAN para o MAC do par, para acordar uma máquina conhecida da LAN
  antes de tentar conectar. O WoL usa o MAC aprendido aqui; não passa pelo
  hbbs.

## 4. Abertura de conexão, passo a passo

### 4.1 O pedido

1. O controlador descobre o próprio tipo de NAT e abre uma conexão TCP nova
   com o hbbs.
2. Envia `PunchHoleRequest` com: ID desejado, seu tipo de NAT, tipo de
   conexão (sessão normal, transferência de arquivo, encaminhamento de
   porta, RDP, câmera ou terminal), chave de licença quando houver, token,
   versão do programa, porta UDP local, porta via UPnP quando houver,
   endereço IPv6, indicador de "forçar relay" e, no caminho WebRTC, a oferta
   SDP.
3. Antes ou junto, esse canal com o hbbs pode ser cifrado com a troca de
   chaves da seção 6.3 quando há chave de servidor configurada.

### 4.2 O hbbs apresenta os dois lados

4. O hbbs localiza o registro do ID chamado. Se o ID não existe ou está
   offline, responde ao controlador com `PunchHoleResponse` marcando a falha
   (ID inexistente ou offline, ou problema de licença).
5. Estando o alvo online, o hbbs envia ao **controlado**, pela conexão de
   sinalização dele, a mensagem `PunchHole` com: endereço público do
   controlador, tipo de NAT dele, servidor de relay sugerido, porta UDP e
   UPnP, endereço IPv6, permissões de controle concedidas e a oferta WebRTC
   quando for o caso.
6. Se os dois estiverem na **mesma rede local**, em vez de furar o NAT o
   hbbs usa `FetchLocalAddr`: pede ao controlado que informe seu endereço
   local, e o controlador recebe um `LocalAddr` com o endereço interno do
   parceiro, ligando direto pela LAN.

### 4.3 O furo (punch hole)

Lado do **controlado**, ao receber pela sinalização:

- `PunchHole` → dispara rajadas de pacotes para o endereço público do
  controlador (o `socket_addr` **ofuscado**, ver §5.3: é preciso desofuscar
  antes de usar), em TCP e em UDP, com repetições em intervalos crescentes
  (backoff). Essas rajadas abrem o mapeamento no NAT do controlado e
  "avisam" o NAT do controlador. Em seguida responde ao hbbs com
  `PunchHoleSent`, trazendo o endereço do controlador ecoado (ofuscado),
  seu ID, o relay sugerido, seu tipo de NAT e sua versão (e a resposta SDP,
  no caminho WebRTC).
- `FetchLocalAddr` → responde com `LocalAddr` (seu endereço local, o
  endereço público ecoado, o relay e sua versão), para o atalho da mesma
  rede local do passo 6.
- `RequestRelay` → conecta-se ao hbbr nomeado apresentando o UUID da
  sessão (ver §4.4), **somente** se o relay tiver sido oferecido
  recentemente (regra no fim da §4.4).

Lado do **controlador**:

7. O controlador repete o pedido de furo **até 3 tentativas, com timeout
   crescente** a cada tentativa. A resposta de uma tentativa pode ser
   `PunchHoleResponse` **ou já um `RelayResponse`** (quando o hbbs decide
   que o direto não serve, por exemplo NATs incompatíveis); quem espera a
   resposta tem que aceitar os dois tipos, além das mensagens de troca de
   chaves, que são filtradas à parte (ver §6.3).
8. O hbbs repassa ao controlador a `PunchHoleResponse` com o endereço
   público do controlado (ofuscado, §5.3), a **chave pública dele assinada
   pelo servidor** (o `IdPk` da seção 6.1), o tipo de NAT dele, a indicação
   de mesma rede local e o servidor de relay de reserva.
9. Para o furo TCP, o controlador **reusa o endereço local da sua conexão
   de sinalização** (liga o socket novo no mesmo endereço/porta local com
   que falou com o hbbs, simultaneous open). É esse reuso que faz o
   mapeamento de NAT observado pelo hbbs valer para a conexão direta; um
   socket com porta local nova furaria outro mapeamento e o furo falharia.

### 4.4 A decisão: direto ou relay

O controlador corre uma **corrida de transportes** e fica com o primeiro que
completar o aperto de mão seguro da seção 6.2:

- **Conexão direta TCP** para o endereço público do controlado, com tempo
  limite calculado a partir do tempo que o furo levou e do histórico de
  falhas diretas daquele parceiro (falhas passadas encurtam a paciência;
  parceiro com NAT simétrico ou na mesma rede ganha o tempo mínimo).
- **Conexão direta UDP** pelo mapeamento aberto no furo UDP, quando o
  caminho UDP está habilitado.
- **IPv6 direto**, quando ambos têm endereço v6 registrado.
- **WebRTC**, quando habilitado: a oferta SDP viajou no pedido, a resposta
  volta nas mensagens do rendezvous, candidatos ICE trocam pelo próprio
  canal de sinalização (`IceCandidate`), e o canal de dados nasce cifrado
  por DTLS.

Se nada disso fechar a tempo, ou se o usuário tiver marcado **forçar
relay**, entra o caminho do hbbr. Forçar relay é implementado
**disfarçando o próprio NAT como simétrico** no pedido ao hbbs: o servidor,
vendo NAT simétrico, desiste do direto e conduz os dois ao relay. Quem
implementa não precisa de um campo "forçar" separado no fio; precisa do
disfarce e de pular a corrida de transportes diretos.

10. O controlador envia ao hbbs um `RequestRelay` com o ID do alvo, um UUID
    de sessão gerado na hora, seu endereço, o relay escolhido, o tipo de
    conexão, as permissões, o indicador `secure` e a chave de licença
    quando houver.
11. O hbbs manda o mesmo `RequestRelay` ao controlado, que se conecta ao
    hbbr apresentando o UUID. O controlador também se conecta ao hbbr com o
    mesmo UUID, e o hbbr emparelha os dois fluxos.
12. O hbbs responde ao controlador com `RelayResponse`, que traz de novo a
    chave pública assinada do parceiro (ou uma recusa com motivo). A sessão
    segue pelo relay, mas a criptografia continua sendo de ponta a ponta:
    o hbbr só repassa bytes cifrados.

**Cliente de relay (os dois lados, simétrico)**: conectar TCP no hbbr
(21117, ou WS 21119) e enviar como **primeira e única mensagem enquadrada**
um `RendezvousMessage` com `RequestRelay` carregando o UUID da sessão (e o
ID/relay quando aplicável). O hbbr lê só essa primeira mensagem para
emparelhar pelo UUID; **depois do pareamento o canal vira fluxo cru (raw)**:
sem enquadramento de rendezvous, os bytes da sessão (já enquadrados e
cifrados pelo protocolo da §5.2/§6.2) são copiados de um lado para o outro
sem interpretação. Um segundo UUID igual não reemparelha uma sessão já
costurada.

Detalhe de robustez deste fork: o mediador só aceita `RequestRelay` que
nomeie um servidor de relay que ele mesmo tenha oferecido recentemente
(janela de validade registrada em memória). Isso impede que um rendezvous
comprometido desvie a sessão para um relay qualquer.

### 4.5 Durante e depois

Com o transporte escolhido, roda o aperto de mão seguro (seção 6.2) e a
sessão passa a falar o `message.proto`. Se a conexão direta cair no meio do
aperto de mão WebRTC, o cliente tenta o relay uma vez antes de desistir.
Quedas da sinalização não derrubam sessões já abertas; o mediador reconecta
e refaz o registro por conta própria.

## 5. Famílias de mensagens

### 5.1 Sinalização (`rendezvous.proto`, envelope `RendezvousMessage`)

- **Presença**: `RegisterPeer` e `RegisterPeerResponse` (registro periódico
  e pedido de chave), `OnlineRequest` e `OnlineResponse` (quem está online),
  `PeerDiscovery` (descoberta em rede local), `HealthCheck` (vivacidade).
- **Identidade**: `RegisterPk` e `RegisterPkResponse` (registro da chave
  pública do ID, com os resultados da seção 3.2), `IdPk` (vínculo ID +
  chave pública, assinado pelo **hbbs** com a chave dele; ver §6.1. A
  impressão digital DTLS e a versão de troca de chaves, quando existem,
  viajam em campos próprios das mensagens que carregam o vínculo, não
  dentro do `IdPk` base).
- **Travessia de NAT**: `TestNatRequest` e `TestNatResponse` (medição do
  tipo de NAT), `PunchHoleRequest` (pedido do controlador), `PunchHole`
  (aviso ao controlado), `PunchHoleSent` (confirmação do controlado) e
  `PunchHoleResponse` (endereço e chave do parceiro para o controlador, ou a
  falha), `FetchLocalAddr` e `LocalAddr` (atalho para a mesma rede local).
- **Relay**: `RequestRelay` (pedido e ordem de relay, com UUID da sessão) e
  `RelayResponse` (endereço, chave do parceiro ou recusa).
- **Configuração e atualização**: `ConfigUpdate` (lista de servidores de
  rendezvous com número de série) e `SoftwareUpdate` (endereço de nova
  versão).
- **Segurança do canal**: `KeyExchange` (chaves efêmeras da cifragem do
  próprio canal de sinalização, com versão e parâmetros assinados) e
  `KxParams` (chave efêmera do servidor acompanhada da assinatura dela).
- **WebRTC**: `IceCandidate` (candidatos ICE trocados pela sinalização) e os
  campos de oferta e resposta SDP embutidos nas mensagens de furo e relay.
- **Proxy HTTP**: `HttpProxyRequest` e `HttpProxyResponse` (método, caminho,
  cabeçalhos e corpo), para o cliente alcançar serviços HTTP através da
  infraestrutura do servidor.
- **Tipos de apoio**: `ConnType` (sessão, arquivo, encaminhamento de porta,
  RDP, câmera, terminal), `NatType` (desconhecido, assimétrico, simétrico) e
  `ControlPermissions` (mapa de bits das permissões da sessão: teclado,
  área de transferência, arquivo, áudio, câmera, terminal, túnel, reinício,
  gravação, bloquear entrada, impressora remota, modo de privacidade etc.).

### 5.2 Sessão (`message.proto`, envelope `Message`)

Depois do transporte aberto e do aperto de mão, tudo é `Message`. As
famílias, pelo papel:

- **Abertura e identidade**: `SignedId` (o `IdPk` do controlado assinado por
  ele mesmo), `PublicKey` (chave de sessão selada, seção 6.2), `Hash`
  (desafio de senha: sal + desafio para a prova de conhecimento da senha sem
  enviá-la), `LoginRequest` e `LoginResponse` (autenticação, sistema
  operacional, 2FA), `PeerInfo` (plataforma, monitores, recursos do outro
  lado) e `TestDelay` (medição de latência).
- **Vídeo**: `VideoFrame` com quadros codificados (VP8/VP9/AV1/H.264/H.265,
  em RGB ou YUV), mais `SupportedEncoding`, `SupportedDecoding` e
  `CodecAbility` para negociar o codec.
- **Entrada**: `MouseEvent`, `KeyEvent`, eventos de toque e de caneta
  (`TouchEvent`, `PointerDeviceEvent`), com modos de teclado negociáveis.
- **Áudio**: `AudioFrame` e `AudioFormat`.
- **Cursor**: `CursorData` e `CursorPosition`, para desenhar o cursor do
  outro lado sem embuti-lo no vídeo.
- **Área de transferência**: `Clipboard`, `MultiClipboards` e a família
  `Cliprdr` (o protocolo completo de clipboard com arquivos, herdado do
  mundo RDP).
- **Arquivos**: `FileAction` e `FileResponse` com leitura de diretórios,
  envio e recebimento em blocos com resumo (digest), confirmações,
  cancelamento, erros, remoção e renomeação.
- **Exibição e sessão**: `Misc` (o canivete suíço: trocar monitor, resolução,
  qualidade de imagem, permissões, gravação, modo de privacidade, bloqueio
  de entrada e dezenas de comandos menores), `SwitchDisplay`,
  `CaptureDisplays`, `OptionMessage`, `MessageBox`, `BackNotification`.
- **Terminal**: `TerminalAction` e `TerminalResponse` com abrir,
  redimensionar (linhas e colunas), enviar dados (teclas/bytes para o PTY),
  fechar e sinalizar término, mais as respostas com a saída do terminal.
- **Túnel e encaminhamento de porta**: `PortForward` e as mensagens de
  abertura de túnel TCP através da sessão já estabelecida (o tráfego do
  túnel corre dentro do canal cifrado da §6.2).
- **Câmera e quadro separado**: sessões de câmera usam as mesmas famílias
  de vídeo, com `PeerInfo` indicando o tipo de conexão; quadros de uma
  segunda tela/câmera seguem o formato do `VideoFrame`.
- **Controle de sessão**: `TestDelay` (eco de latência durante a sessão),
  `MessageBox` e `BackNotification` (avisos entre os lados), e o
  encerramento, que é simplesmente o fechamento do transporte: não há
  mensagem de "adeus" obrigatória no envelope.

Regras do envelope de sessão que quem implementa não pode esquecer:

- Antes do aperto de mão da §6.2, só circulam `SignedId`, `PublicKey` e,
  quando a cifragem não se estabelece, o aviso de conexão não segura. Todo
  o resto só depois da chave simétrica instalada.
- Depois da chave instalada, **todo** quadro é cifrado (ver §6.2), inclusive
  os de controle. Quadro cifrado com 1 byte ou menos é ignorado sem avançar
  o contador de nonce.
- A ordem de abertura é fixa: `SignedId` (controlado → controlador),
  `PublicKey` (controlador → controlado), `Hash` (controlado →
  controlador, quando há senha), `LoginRequest`, `LoginResponse` com
  `PeerInfo` em caso de sucesso.

### 5.3 Ofuscação de endereço (`AddrMangle`)

Os campos `socket_addr` das mensagens de rendezvous **não** carregam o
endereço em claro nem como string: carregam bytes ofuscados pela função
conhecida como `AddrMangle`. Motivo: impedir que inspeção de pacotes e NATs
"espertos" reconheçam e reescrevam endereços internos citados no payload.

**Codificação IPv4** (endereço de 4 bytes + porta de 2 bytes):

1. Junta IP e porta num inteiro e mistura com um **timestamp em
   microssegundos** (relógio do sistema no momento de codificar), usando
   deslocamentos (shifts) e XOR. O timestamp entra na mistura, então o
   mesmo endereço gera bytes diferentes a cada codificação.
2. Serializa o resultado em **little-endian, removendo os zeros à
   direita** (bytes 0x00 no fim são cortados). O comprimento variável é
   esperado: quem decodifica completa com zeros até o tamanho cheio antes
   de desfazer a mistura.

**Codificação IPv6**: sem mistura. São os **16 bytes crus do endereço
seguidos dos 2 bytes da porta** (18 bytes no total). Quem decodifica
distingue os dois casos pelo comprimento do campo.

**Onde se aplica** (e só aí): `PunchHole.socket_addr`,
`PunchHoleResponse.socket_addr` e `PunchHoleSent.socket_addr` (neste
último, é o endereço do controlador ecoado de volta ao hbbs). Também
aparece no `FetchLocalAddr.socket_addr` e nos candidatos ICE. Endereços
**locais** citados em `LocalAddr` (`socket_addr`/`local_addr`) são strings
em claro, não passam pelo `AddrMangle`. Qualquer outro campo de endereço
da tabela da §5.4 segue o tipo declarado lá; na dúvida entre bytes e
string, conferir o `.proto` antes de implementar.

### 5.4 Tabela de campos das mensagens de rendezvous

Tipos conforme o `rendezvous.proto` público (pacote `hbb`). Regra geral:
**IDs e UUIDs são `string`; endereços públicos citados são `bytes`
(ofuscados, §5.3)**. Onde o número exato do campo não foi confirmável em
fonte pública, a linha traz tipo e semântica e a marca
`[número a confirmar no .proto]`. Não implementar número de campo a partir
desta tabela sem conferir o `.proto`.

| Mensagem | Campo | Tipo | Semântica |
|---|---|---|---|
| `RegisterPeer` | `id` | string | ID de quem registra presença |
| `RegisterPeer` | `serial` | int32 | Serial de configuração conhecido (§3.3) |
| `RegisterPeerResponse` | `request_pk` | bool | `true` = servidor pede `RegisterPk` (§3.2) |
| `RegisterPeerResponse` | `configure_update` [número a confirmar no .proto] | `ConfigUpdate` | Presente quando o serial do servidor é maior |
| `RegisterPk` | `id` | string | ID cuja chave está sendo registrada |
| `RegisterPk` | `uuid` | string | UUID do aparelho (prova de continuidade do ID) |
| `RegisterPk` | `pk` | bytes | Chave pública Ed25519 do aparelho (32 bytes) |
| `RegisterPkResponse` | `result` | enum | OK, UUID_MISMATCH, ID_EXISTS, TOO_FREQUENT, INVALID_ID_FORMAT, NOT_SUPPORT, SERVER_ERROR, NOT_DEPLOYED [valores a confirmar no .proto] |
| `RegisterPkResponse` | `keep_alive` | int32 | Intervalo de re-registro em segundos imposto pelo servidor |
| `IdPk` | `id` | string | ID vinculado |
| `IdPk` | `pk` | bytes | Chave pública Ed25519 daquele ID. Só estes dois campos: sem UUID, sem expiração (§6.1) |
| `TestNatRequest` | (sem campos relevantes) [número a confirmar no .proto] | — | Pedido vazio; o que importa é a conexão em si |
| `TestNatResponse` | `port` | int32 | Porta pública observada **daquela conexão** pelo hbbs (§3.4) |
| `TestNatResponse` | `configure_update` [número a confirmar no .proto] | `ConfigUpdate` | Lista de servidores + serial, quando houver |
| `ConfigUpdate` | `serial` | int32 | Serial novo da configuração |
| `ConfigUpdate` | `rendezvous_servers` | repeated string | Lista atualizada de servidores de rendezvous |
| `PunchHoleRequest` | `id` | string | ID chamado |
| `PunchHoleRequest` | `nat_type` | enum `NatType` | NAT do controlador (disfarçado de simétrico = forçar relay, §4.4) |
| `PunchHoleRequest` | `licence_key` | string | Chave de licença, quando o servidor exige |
| `PunchHoleRequest` | `conn_type` | enum `ConnType` | Sessão, arquivo, túnel, RDP, câmera, terminal |
| `PunchHoleRequest` | `token` | string | Token de login, quando exigido |
| `PunchHoleRequest` | `switch_code` [número a confirmar no .proto] | string | Código de troca de papéis (switch sides), quando aplicável |
| `PunchHole` | `socket_addr` | bytes | Endereço público do controlador, ofuscado (§5.3) |
| `PunchHole` | `nat_type` | enum `NatType` | NAT do controlador |
| `PunchHole` | `relay_server` | string | Relay sugerido se o direto falhar |
| `PunchHoleSent` | `socket_addr` | bytes | Endereço do controlador, ofuscado, ecoado (§5.3) |
| `PunchHoleSent` | `id` | string | ID do controlado que furou |
| `PunchHoleSent` | `relay_server` | string | Relay sugerido |
| `PunchHoleSent` | `nat_type` [número a confirmar no .proto] | enum `NatType` | NAT do controlado |
| `PunchHoleSent` | `version` | string | Versão do programa do controlado |
| `PunchHoleResponse` | `socket_addr` | bytes | Endereço público do controlado, ofuscado (§5.3) |
| `PunchHoleResponse` | `pk` | bytes | `IdPk` do controlado **assinado pelo hbbs** (§6.1): 64 bytes de assinatura + protobuf do `IdPk` |
| `PunchHoleResponse` | `nat_type` | enum `NatType` | NAT do controlado |
| `PunchHoleResponse` | `relay_server` | string | Relay de reserva |
| `PunchHoleResponse` | `failure` [número a confirmar no .proto] | enum | Motivo da falha (ID inexistente, offline, licença etc.) |
| `FetchLocalAddr` | `socket_addr` | bytes | Endereço público do controlador, ofuscado |
| `FetchLocalAddr` | `relay_server` | string | Relay de reserva |
| `LocalAddr` | `id` | string | ID do controlado que responde |
| `LocalAddr` | `socket_addr` | bytes | Endereço público ecoado [tipo a confirmar no .proto: bytes nas fontes públicas consultadas] |
| `LocalAddr` | `local_addr` | bytes | Endereço local do controlado, no mesmo formato de endereço de socket [tipo a confirmar no .proto] |
| `LocalAddr` | `relay_server` | string | Relay de reserva |
| `LocalAddr` | `version` | string | Versão do programa do controlado |
| `RequestRelay` | `id` | string | ID chamado |
| `RequestRelay` | `uuid` | string | UUID da sessão, gerado por quem pede; é a chave de pareamento no hbbr |
| `RequestRelay` | `socket_addr` | bytes | Endereço de quem pede, ofuscado |
| `RequestRelay` | `relay_server` | string | Relay escolhido |
| `RequestRelay` | `secure` | bool | Se a sessão deve exigir canal seguro |
| `RequestRelay` | `licence_key` | string | Chave de licença, quando houver |
| `RelayResponse` | `socket_addr` | bytes | Endereço do controlado, ofuscado |
| `RelayResponse` | `uuid` | string | UUID da sessão ecoado |
| `RelayResponse` | `id` | string | ID do controlado |
| `RelayResponse` | `pk` | bytes | `IdPk` assinado pelo hbbs, como no `PunchHoleResponse` |
| `RelayResponse` | `relay_server` | string | Relay confirmado |
| `RelayResponse` | `refuse_reason` | string | Motivo da recusa, quando recusado |
| `RelayResponse` | `version` | string | Versão do programa do controlado |
| `OnlineRequest` | `id` [número a confirmar no .proto] | string | ID de quem pergunta (quando presente) |
| `OnlineRequest` | `peers` | repeated string | IDs consultados |
| `OnlineResponse` | `states` | bytes | Mapa de bits: bit i = estado online do i-ésimo ID consultado |
| `PeerDiscovery` | `cmd` | string | `"ping"` ou `"pong"` (§3.5) |
| `PeerDiscovery` | `mac` | string | MAC da interface de quem responde |
| `PeerDiscovery` | `id` | string | ID do aparelho |
| `PeerDiscovery` | `hostname` | string | Nome da máquina |
| `PeerDiscovery` | `username` | string | Usuário da sessão |
| `PeerDiscovery` | `platform` | string | Plataforma/sistema |
| `KeyExchange` | `keys` | repeated bytes | Entradas da troca (§6.3): efêmera assinada do servidor / efêmera do cliente + simétrica selada |
| `KeyExchange` | `version` [número a confirmar no .proto] | int32 | Versão da troca negociada (0 = legado, 1 = chave por direção) |
| `KxParams` | `pk` | bytes | Efêmera Curve25519 do servidor para esta conexão |
| `KxParams` | `version` [número a confirmar no .proto] | int32 | Versão de troca que o servidor oferece, dentro do blob assinado |

## 6. Segurança

Três mecanismos separados, que não se substituem: o vínculo de identidade
assinado pelo servidor (§6.1), o canal cifrado da sessão entre os dois
clientes (§6.2) e o canal cifrado da sinalização entre cliente e hbbs
(§6.3). Por cima deles, a prova de senha da sessão (§6.4).

### 6.1 Vínculo de identidade (`IdPk`) assinado pelo hbbs

- **Conteúdo**: a mensagem protobuf `IdPk` tem exatamente dois campos:
  `id` (string) e `pk` (bytes, a chave pública Ed25519 daquele ID). **Não
  tem UUID, não tem validade nem expiração, não tem carimbo de tempo.** A
  confiança vem só da assinatura e da chave do servidor que o cliente já
  conhece.
- **Quem assina**: o **hbbs**, com a chave privada Ed25519 de longo prazo
  do servidor (o par gerado na primeira subida do servidor; a pública é a
  chave que o cliente recebe na configuração/embutida na compilação). Nem
  o dono do ID nem o controlador assinam esse vínculo.
- **Formato de fio**: a assinatura **não** é um campo do protobuf. São
  **64 bytes crus de assinatura Ed25519 prefixados** ao protobuf
  serializado do `IdPk`: `assinatura(64) || protobuf(IdPk)`. É o layout
  "assina a mensagem inteira" das bibliotecas NaCl (assinatura primeiro).
  O blob completo viaja no campo `pk` do `PunchHoleResponse` e do
  `RelayResponse`.
- **Verificação** (controlador, ao receber): separar os primeiros 64 bytes,
  verificar a assinatura Ed25519 sobre o restante com a chave pública do
  servidor; só então desserializar o `IdPk` e conferir se o `id` é o ID
  chamado. Assinatura inválida ou ID divergente = abortar a conexão quando
  há chave de servidor configurada.
- O mesmo blob assinado é reapresentado pelo controlado dentro do
  `SignedId` no aperto de mão da sessão (§6.2), onde passa por uma segunda
  camada de verificação.

### 6.2 Canal cifrado da sessão (controlador ↔ controlado)

Acontece sobre o transporte já aberto (direto ou relay; o relay não
participa da cripto). Ordem e regras:

1. **Apresentação**: o controlado envia `SignedId` contendo o blob `IdPk`
   **assinado duas vezes em camadas**: a camada interna é a assinatura do
   hbbs (§6.1); a camada externa é a assinatura do **próprio controlado**,
   com a chave privada de identidade dele, sobre o blob já assinado pelo
   hbbs. Formato: cada camada é o prefixo cru de 64 bytes da sua
   assinatura concatenado ao conteúdo.
2. **Verificação em duas camadas** (controlador): (a) abrir a camada
   externa com a chave pública que consta do `IdPk` interno, provando que
   quem está do outro lado detém a chave privada daquele ID; (b) abrir a
   camada interna com a chave pública do servidor, provando que o vínculo
   ID↔chave foi emitido pelo hbbs (§6.1). Falha em qualquer camada =
   abortar quando há chave de servidor configurada. No caminho WebRTC, a
   impressão digital DTLS viaja junto do `SignedId` assinado, e a mesma
   verificação amarra a impressão ao DTLS negociado.
3. **Chave de sessão**: o controlador gera uma **chave simétrica aleatória
   de 32 bytes** e um par efêmero Curve25519 próprio. Envia `PublicKey`
   com: `asymmetric_value` = sua efêmera pública Curve25519 e
   `symmetric_value` = a chave simétrica **selada em NaCl box**
   (Curve25519 + XSalsa20-Poly1305) para a efêmera pública do controlado
   (que o controlado anuncia no seu lado do aperto de mão), com **nonce de
   24 bytes todo zero**. O controlado abre a caixa com sua efêmera privada
   e instala a chave simétrica. Caixa que não abre = abortar.
4. **Cifragem do fluxo**: a partir daí, todo quadro é NaCl **secretbox
   (XSalsa20-Poly1305)** com a chave simétrica. O **nonce de 24 bytes** é:
   os 8 primeiros bytes = **contador u64 little-endian pré-incrementado**
   (o primeiro quadro usa contador 1), seguidos de **16 bytes zero**.
   Existem **contadores independentes por direção** (um para cifrar/enviar,
   outro para decifrar/receber); os dois lados mantêm o par e nunca reusam
   o mesmo (chave, nonce) em direções opostas porque os contadores são
   locais de cada sentido.
5. **Quadros vazios**: quadro cifrado recebido com **1 byte ou menos é
   ignorado sem avançar o contador** de decifragem. Tratar diferente
   dessincroniza os nonces e mata a sessão.
6. **Sem chave, sem sessão segura**: se o `SignedId` não vier, vier vazio
   ou a verificação falhar e não houver chave de servidor configurada, o
   protocolo legado permite seguir **sem cifragem**, sinalizando conexão
   não segura na interface. Implementações novas do Virtux Desk devem
   tratar esse caminho como exceção explícita, nunca como padrão.
7. **Troca versão 1 (KX v1)**: quando os dois lados anunciam suporte
   (versão anunciada dentro do `IdPk` assinado do controlado e resposta em
   `PublicKey.kx_version` [número a confirmar no .proto]), a chave
   simétrica única é **dividida em uma chave por direção** usando
   **BLAKE2b chaveado** sobre a chave simétrica e as duas efêmeras da
   troca. Anúncio ausente = versão 0 = comportamento legado byte a byte
   (uma chave só, dois contadores). Nunca aplicar a divisão sem o anúncio
   assinado do outro lado.

### 6.3 Troca de chaves do canal de sinalização (cliente ↔ hbbs)

Aplica-se às conexões **TCP** com o hbbs (sinalização e relay usam o mesmo
desenho). UDP de presença **não** é cifrado.

1. **Oferta do servidor**: ao abrir a conexão TCP, o servidor gera um par
   **efêmero Curve25519** só para esta conexão e envia `KeyExchange` cuja
   primeira entrada (`keys[0]`) é o blob **`KxParams` assinado**: a
   estrutura `KxParams` (efêmera pública do servidor + versão de troca
   oferecida) serializada e assinada com a **chave Ed25519 de longo prazo
   do servidor**, no formato assinatura-primeiro: **96 bytes no total para
   o caso base** (64 de assinatura + 32 da efêmera) quando a estrutura não
   carrega campos extras; com versão/campos adicionais o blob cresce e
   deve ser analisado como protobuf assinado, não como tamanho fixo.
   Assinaturas e verificações usam o prefixo de domínio do `KxParams`
   quando presente, para um `IdPk` assinado não poder ser confundido com
   parâmetros de troca.
2. **Verificação pelo cliente**: conferir a assinatura com a chave pública
   do servidor configurada/embutida; extrair a efêmera e a versão. Se a
   assinatura falhar, **não** prosseguir com cifragem nesta conexão.
3. **Resposta do cliente**: o cliente gera sua efêmera Curve25519 e uma
   **chave simétrica aleatória**, e responde `KeyExchange` com `keys[0]` =
   sua efêmera pública e `keys[1]` = a chave simétrica **selada em NaCl
   box** para a efêmera do servidor (nonce zero, como na §6.2). A caixa
   selada mede 48 bytes (32 da chave + 16 do autenticador Poly1305).
4. **Fluxo cifrado**: daí em diante, **toda** a sinalização TCP naquela
   conexão é secretbox com a chave trocada, usando a mesma regra de nonce
   da §6.2 (contador u64 LE pré-incrementado + 16 zeros, contadores
   independentes por direção, quadros ≤ 1 byte ignorados sem avançar o
   contador). Na **versão 1**, a chave é dividida por direção com BLAKE2b
   chaveado, como na §6.2 item 7, e a versão válida é a que veio **dentro**
   do `KxParams` assinado, não a de um campo solto.
5. **Filtro ao esperar resposta**: enquanto espera uma resposta específica
   da sinalização (por exemplo o `PunchHoleResponse`), o cliente pode
   receber mensagens de `KeyExchange` intercaladas. Elas devem ser
   **tratadas/consumidas pelo laço de troca de chaves e ignoradas para
   efeito da espera**, nunca devolvidas como se fossem a resposta esperada
   nem motivo de erro.
6. **Degradação em claro prevista**: se o cliente não tiver chave de
   servidor configurada, ou o servidor não iniciar a troca, a sinalização
   segue **em claro** (o servidor atende quem não começa pela troca de
   chaves). Isso é comportamento do protocolo, não erro; a interface deve
   refletir que a conexão não é segura nesse caso. Com chave configurada e
   assinatura inválida, o comportamento esperado é recusar, não degradar
   silenciosamente.

### 6.4 Prova de senha da sessão

Autenticação do controlador perante o controlado, sem enviar a senha:

1. O controlado envia `Hash` com `salt` (sal da senha configurada) e
   `challenge` (desafio aleatório desta tentativa), ambos string.
2. O controlador calcula, sobre **digests brutos** (bytes, nunca hex nem
   base64):
   - `h1 = SHA256(senha || sal)` — concatenação direta das strings, sem
     separador;
   - `prova = SHA256(h1 || desafio)` — o digest bruto de 32 bytes de `h1`
     concatenado direto com os bytes do desafio, sem separador.
3. A prova (32 bytes) vai no campo de senha do `LoginRequest`. O controlado
   recalcula o mesmo valor a partir da senha que ele conhece e compara em
   **tempo constante** (comparação que não para no primeiro byte
   divergente). Prova divergente = `LoginResponse` de erro, sem dizer qual
   parte falhou.
4. Como o desafio muda a cada tentativa, a prova capturada não serve para
   outra sessão nem para repetir o login.

### Registro da frente de cripto (20/12/2026) — decisões antes de codar

A troca das primitivas (§6.2 e §6.3 saindo do desenho próprio
X25519+HKDF+HMAC para box/secretbox) esbarrou em pontos que a spec não
fixava. Decisões registradas aqui ANTES da implementação, pra ninguém
chutar em silêncio:

- **Quadro ≤ 1 byte (§6.2 item 5)**: é o quadro **como recebido do
  transporte** (o pacote cifrado inteiro), não o conteúdo decifrado.
  Um quadro secretbox válido tem no mínimo 16 bytes (a etiqueta
  Poly1305); quadro de 0 ou 1 byte é ruído/keepalive do transporte e é
  ignorado sem avançar o contador. Quadro entre 2 e 15 bytes é inválido
  e falha fechado, como qualquer etiqueta que não confere.
- **Construção exata da divisão v1 (§6.2 item 7 e §6.3 item 4)**: a spec
  dizia "BLAKE2b chaveado sobre a chave simétrica e as duas efêmeras"
  sem fixar a fórmula. A recriação fixa, e marca como **definição
  própria, sem intercâmbio confirmado com a referência** (mesmo
  tratamento do AddrMangle):
  - `chave_ida = BLAKE2b-256(chave = chave_simétrica, dados =
    "vd-kx1-ida" || efemera_controlador || efemera_controlado)`
  - `chave_volta = BLAKE2b-256(chave = chave_simétrica, dados =
    "vd-kx1-volta" || efemera_controlador || efemera_controlado)`
  Na §6.3, "controlador" lê-se "cliente" e "controlado", "servidor".
  As duas efêmeras entram sempre nesta ordem (quem iniciou a troca de
  chaves primeiro na descrição da seção), nos dois lados, pra os dois
  chegarem às mesmas chaves.
- **Anúncio da v1 na sessão (§6.2 item 7)**: o anúncio "dentro do IdPk
  assinado" depende do campo de versão do `.proto`, que segue
  **[número a confirmar no .proto]**. Enquanto isso, a recriação NÃO
  aplica a divisão por anúncio em banda: a v1 da sessão só liga quando
  os dois lados são configurados localmente com `kx_versao=1` pelo
  integrador, e a versão negociada viaja no campo `kx_version` da
  mensagem `PublicKey`. Padrão é 0 (legado, uma chave só). Divergência
  registrada: **sem intercâmbio confirmado com a referência**.
- **Versão na sinalização (§6.3)**: a versão válida é a do `KxParams`
  assinado. A recriação implementa 0 e 1; oferta com versão maior que
  a maior suportada é recusada (com chave de servidor configurada, é
  falha fechada; sem chave configurada, a degradação em claro do item
  6 continua valendo, porque a troca nem começa).
- **Transporte do aperto de mão da sessão na recriação**: as famílias
  `SignedId` e `PublicKey` viajam como mensagens do transporte interno
  da recriação (dicts com esses nomes em `"tipo"`), conduzidas pelo
  canal cifrado da sessão antes de qualquer mensagem de sessão. A
  ordem é a da §6.2: o controlado apresenta o `SignedId` primeiro; o
  controlador responde com o `PublicKey`. A efêmera do controlado
  viaja junto da apresentação (campo `efemera` da mensagem
  `SignedId`), como a §6.2 item 3 descreve ("anuncia no seu lado do
  aperto de mão").
- **Formato do secretbox no fio**: etiqueta Poly1305 de 16 bytes
  prefixada ao texto cifrado (o formato `crypto_secretbox` do NaCl:
  MAC(16) || cifrado), sem contador nem nonce no pacote — o nonce sai
  do contador local de cada direção, como manda o item 4 da §6.2.
- **Blob da oferta (§6.3 item 1)**: a oferta do servidor é um
  `KeyExchange` com `keys[0]` = blob assinado (assinatura de 64 bytes
  || conteúdo), NÃO uma mensagem `KxParams` solta do envelope. O item
  1 diz que o caso base mede 96 bytes (64 + 32 da efêmera) e que, com
  versão/campos extras, o blob "deve ser analisado como protobuf".
  Leitura adotada: conteúdo de exatos 32 bytes = efêmera em claro e
  versão 0; qualquer outro tamanho = `KxParams` serializado como
  protobuf. A assinatura cobre exatamente os bytes do conteúdo.
- **Prefixo de domínio (§6.3 item 1)**: a spec fala em prefixo de
  domínio "quando presente". O `KxParams` da recriação não carrega
  campo de prefixo, então os bytes assinados são exatamente os do
  conteúdo (efêmera em claro ou protobuf), sem prefixo. Leitura
  registrada; **sem intercâmbio confirmado com a referência**.
- **Versão que vale (§6.3 item 4)**: é a oferecida dentro do blob
  assinado. O campo `version` solto da resposta do cliente não é
  autoridade: o servidor decide pela oferta que ele mesmo fez (e o
  cliente, pela que ele conferiu assinada).

## Registro do intensivo (20/12/2026)

Completado e corrigido nesta rodada, a partir de fontes públicas
(documentação oficial em rustdesk.com, DeepWiki de rustdesk/rustdesk-server
e de sctg-development/sctgdesk-server, documentação pública de
implementações compatíveis e descrições públicas do protocolo):

- **§2**: incluídas 21115/TCP (teste de NAT) e 21119/UDP (descoberta LAN,
  RENDEZVOUS_PORT + 3), separadas do 21119 TCP/WS do relay; esclarecidos os
  dois papéis do 21118 (WS do hbbs e escuta direta do cliente); derivação
  do relay a partir do host do rendezvous e ordem de resolução do servidor.
- **§3.3**: `RegisterPeer` leve (só ID + serial) separado do `RegisterPk`;
  serial esclarecido como serial de **configuração**, com `ConfigUpdate`
  empurrado junto do `RegisterPeerResponse` (inclusive UDP); `request_pk`
  como gatilho do `RegisterPk`; keep_alive aprendido do `RegisterPkResponse`
  e vigia de 1,5× com re-registro após reconexão.
- **§3.4**: teste de NAT reescrito como protocolo próprio via hbbs na
  21115 (`TestNatResponse` devolve a porta pública observada daquela
  conexão). Removida qualquer leitura de STUN: não há STUN neste desenho.
- **§3.5**: descoberta LAN detalhada (protobuf `PeerDiscovery` cru no
  datagrama, sem enquadramento; `cmd` ping/pong; campos
  mac/id/hostname/username/platform; broadcast por interface/sub-rede;
  Wake-on-LAN a partir dos pares guardados).
- **§4**: sequência do controlador com até 3 tentativas de furo e timeout
  crescente; resposta aceita como `PunchHoleResponse` ou `RelayResponse`;
  reuso do endereço local da sinalização no furo TCP; forçar relay
  disfarçando o NAT como simétrico; cliente de relay (primeira mensagem
  enquadrada com UUID, fluxo cru após o pareamento); lado do controlado
  (`PunchHole` → `PunchHoleSent`; `FetchLocalAddr` → `LocalAddr`;
  `RequestRelay` → conectar no hbbr) e a regra deste fork de só aceitar
  relay oferecido recentemente.
- **§5.1**: corrigida a descrição do `IdPk` (só ID + chave, assinado pelo
  hbbs).
- **§5.2**: completado o ponto onde o arquivo truncava (bullet de
  Terminal cortado no meio da palavra) e fechada a seção com túnel,
  câmera, controle de sessão e as regras do envelope.
- **§5.3 (nova)**: `AddrMangle` — mistura com timestamp em microssegundos
  via shifts/XOR, little-endian sem zeros à direita no IPv4; IPv6 cru de
  16 + 2 bytes; onde se aplica (`PunchHole`, `PunchHoleResponse`,
  `PunchHoleSent`).
- **§5.4 (nova)**: tabela de campos das mensagens de rendezvous com tipos
  do proto público.
- **§6 (nova, inteira)**: 6.1 vínculo `IdPk` assinado pelo hbbs (prefixo
  cru de 64 bytes, sem UUID/expiração); 6.2 canal cifrado da sessão
  (verificação em duas camadas, simétrica selada em box com nonce zero,
  secretbox com nonce = contador u64 LE pré-incrementado + 16 zeros,
  contadores por direção, quadros ≤ 1 byte ignorados, nota da troca v1 com
  BLAKE2b chaveado); 6.3 troca de chaves da sinalização (`KxParams`
  assinado, simétrica selada, secretbox seguinte, degradação em claro,
  filtro de mensagens de key-exchange ao esperar resposta); 6.4 fórmula da
  prova de senha `SHA256(SHA256(senha + sal) || desafio)` com comparação
  em tempo constante.

**Marcado como não confirmável em fonte pública** (no corpo da spec, com a
marca `[número a confirmar no .proto]` ou `[tipo a confirmar no .proto]`):
os números exatos de campo protobuf da maioria das mensagens da §5.4; o
número do campo de versão em `KeyExchange`/`PublicKey` e em `KxParams`; os
valores numéricos do enum de resultado do `RegisterPkResponse` e do enum de
falha do `PunchHoleResponse`; e o tipo exato (bytes) dos campos de endereço
do `LocalAddr`. Tipos e semântica foram escritos a partir das fontes
públicas; número de campo, nunca inventado. Antes de implementar o
`.proto` da recriação, conferir esses itens contra o `rendezvous.proto`
público do `hbb_common`.
...[truncated 14782 chars]