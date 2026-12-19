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
| 21116 | UDP | Registro de presença no hbbs (heartbeat de "estou online") |
| 21116 | TCP | Sinalização com o hbbs: registro de chave, pedido de conexão, teste de NAT, status online |
| 21117 | TCP | Relay no hbbr |
| 21118 | TCP/WebSocket | Rendezvous via WebSocket (alternativa quando UDP/TCP puro é bloqueado) |
| 21119 | TCP/WebSocket | Relay via WebSocket |
| 21118 (RENDEZVOUS_PORT + 2) | TCP | Escuta direta do cliente controlado (configurável na opção `direct-access-port`) |

O endereço do rendezvous é resolvido nesta ordem: servidor embutido na
compilação, opção `custom-rendezvous-server`, configuração salva e, por fim, a
lista padrão do projeto. O servidor de relay, quando não configurado, é
derivado do endereço do rendezvous (mesmo host, porta de relay). No Virtux
Desk, a compilação injeta o servidor próprio da Virtux e a chave pública
correspondente, então o conjunto nasce apontado para a infraestrutura da casa.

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

- **UDP**: o cliente envia `RegisterPeer` (ID e número de série) para a porta
  UDP do hbbs em intervalos regulares (a constante de intervalo de registro é
  15 s; o `keep_alive` vindo do servidor pode ajustar o ritmo). É assim que o
  hbbs aprende o endereço público (IP e porta) de onde o cliente fala, peça
  essencial para a travessia de NAT. Se o hbbs responder
  `RegisterPeerResponse` pedindo a chave (`request_pk`), o cliente executa o
  registro de chave da seção 3.2.
- **TCP**: uma conexão longa com o hbbs recebe as notificações destinadas
  àquele ID (pedidos de conexão, pedidos de relay, pedidos de endereço
  local) e é vigiada por temporizadores: se ficar tempo demais sem mensagem
  (uma vez e meia o keep-alive), o mediador derruba e reconecta, e o registro
  é refeito.

O mediador roda em dose dupla: uma instância cuida do IPv4 e outra do IPv6,
cada uma com seu laço de registro.

### 3.4 Teste de NAT (TestNat)

Para decidir a estratégia de conexão, cada cliente descobre seu tipo de NAT:
ele pede ao hbbs (`TestNatRequest`) e recebe (`TestNatResponse`) a porta
pública observada das suas conexões; comparando o mapeamento entre conexões
e destinos, classifica o NAT em **assimétrico** (cone: o mesmo endereço
público serve para qualquer destino, cenário favorável à conexão direta) ou
**simétrico** (cada destino ganha um mapeamento novo, cenário hostil). A
resposta do teste também pode carregar uma `ConfigUpdate`, com a lista
atualizada de servidores de rendezvous e um número de série, maneira de o
servidor reconfigurar a frota sem recompilar o cliente.

### 3.5 Consultas auxiliares

- `OnlineRequest`/`OnlineResponse`: o cliente pergunta ao hbbs quais IDs de
  uma lista estão online; a resposta é um mapa de bits com o estado de cada
  um. É o que alimenta os indicadores de presença da lista de dispositivos.
- `PeerDiscovery`: descoberta de aparelhos na rede local por difusão
  (broadcast), com MAC, ID, usuário, nome da máquina e plataforma, para achar
  parceiros na mesma LAN sem servidor.
- `HealthCheck`: mensagem de vivacidade com token, usada nas verificações de
  saúde da conexão de sinalização.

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

7. Ao receber o `PunchHole`, o controlado dispara rajadas de pacotes para o
   endereço público do controlador, em TCP e em UDP, com repetições em
   intervalos crescentes (backoff). Essas rajadas abrem o mapeamento no NAT
   do controlado e "avisam" o NAT do controlador. Em seguida o controlado
   responde ao hbbs com `PunchHoleSent`, trazendo seu endereço público, seu
   ID, o relay sugerido e sua versão (e a resposta SDP, no caminho WebRTC).
8. O hbbs repassa ao controlador a `PunchHoleResponse` com o endereço
   público do controlado, a **chave pública dele assinada pelo servidor**
   (o `IdPk` da seção 6), o tipo de NAT dele, a indicação de mesma rede
   local e o servidor de relay de reserva.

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
relay**, entra o caminho do hbbr:

9. O controlador envia ao hbbs um `RequestRelay` com o ID do alvo, um UUID
   de sessão gerado na hora, seu endereço, o relay escolhido, o tipo de
   conexão e as permissões.
10. O hbbs manda o mesmo `RequestRelay` ao controlado, que se conecta ao
    hbbr apresentando o UUID. O controlador também se conecta ao hbbr com o
    mesmo UUID, e o hbbr emparelha os dois fluxos.
11. O hbbs responde ao controlador com `RelayResponse`, que traz de novo a
    chave pública assinada do parceiro (ou uma recusa com motivo). A sessão
    segue pelo relay, mas a criptografia continua sendo de ponta a ponta:
    o hbbr só repassa bytes cifrados.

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
  pública do ID, com os resultados da seção 3.2), `IdPk` (vínculo ID + chave
  + impressão digital DTLS + versão de troca de chaves, sempre assinado por
  quem o emite).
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
- **Terminal**: `TerminalAction` e `TerminalResponse` com abrir, redimen
...[truncated 14782 chars]