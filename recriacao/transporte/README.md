# Transporte recriado — enquadramento e cliente de encontro

Pasta da recriação própria (método REA) do transporte do Virtux Desk,
escrita do zero em Python puro (só biblioteca padrão) a partir do
comportamento descrito em `branding/ESPEC-RECRIACAO-02-protocolo.md`.
Os nomes de mensagens e os fluxos são os fatos de interface da
especificação; a implementação é nova.

## O que tem aqui

- **`vd_enquadramento_transporte.py`** — o codec de enquadramento de pacotes:
  cabeçalho de comprimento variável de 1 a 4 bytes (os dois bits baixos
  do primeiro byte dizem o tamanho do cabeçalho; o comprimento do pacote
  é o valor do cabeçalho deslocado de 2 bits; teto de 2^30 − 1 bytes).
  `codificar(pacote)` enquadra escolhendo o menor cabeçalho, e a classe
  `Decodificador` lê o fluxo de forma incremental: aceita pedaços
  arbitrários, inclusive cabeçalho ou pacote partidos no meio, e devolve
  os pacotes que forem completando. O formato de fio é o mesmo do
  enquadramento da fundação (`recriacao/fundacao/vd_enquadramento.py`,
  API `enquadrar`/`LeitorQuadros`): os dois codificam e decodificam um
  ao outro. Até 20/12/2026 este módulo também se chamava
  `vd_enquadramento.py`; o nome compartilhado fazia a ordem das pastas
  no caminho de importação decidir qual API carregava, e o canal cifrado
  e as sessões TCP quebravam quando achavam este módulo primeiro. O nome
  `vd_enquadramento` ficou só com a fundação e este virou
  `vd_enquadramento_transporte`.

- **`vd_cripto_sessao.py`** — o aperto de mao seguro que roda sobre
  o transporte escolhido antes da sessao: vinculo ID+chave assinado
  conferido por verificador injetavel (falha fechada), pares efemeros
  X25519 (RFC 7748, vetor oficial conferido), chave de sessao por
  HKDF-SHA256 (RFC 5869) sobre o segredo e a transcricao do aperto,
  nonces sem repeticao, prazo, lacre autenticado por HMAC e impressao
  digital curta pra conferencia; a chave nunca aparece em visao/log.

- **`vd_codificacao.py`** — a codificacao binaria das mensagens de
  sinalizacao: registros etiqueta/valor com varint, zigzag pros
  inteiros com sinal, campos delimitados por comprimento (texto
  UTF-8, bytes, mensagem aninhada, lista empacotada), padroes
  omitidos, campo desconhecido pulado na leitura e pacote invalido
  recusado; esquemas das familias de presenca, identidade, travessia
  de NAT e relay, e o envelope de escolha unica que carrega uma
  mensagem por pacote.

- **`vd_encontro.py`** — a máquina de estados do cliente de encontro
  (o lado do aparelho na conversa com o servidor de rendezvous):
  registro de chave (`RegisterPk`, com tratamento de UUID que não
  confere, ID duplicado e `keep_alive`), registro de presença
  (`RegisterPeer`, incluindo o pedido de chave `request_pk`), teste de
  NAT (`TestNat` com classificação cone/assimétrico versus simétrico
  comparando as portas públicas observadas), pedido de furo
  (`PunchHoleRequest`/`PunchHoleResponse`), atalho de mesma rede local
  (endereço interno), corrida de transportes diretos com resultado
  informado por fora, e o caminho de reserva pelo relay
  (`RequestRelay`/`RelayResponse` com UUID de sessão). Estados e
  transições são nomeados (`Estado`, `Transicao`) e cada mudança fica
  registrada em `cliente.historico`. Queda da sinalização no meio de
  uma tentativa (furo, corrida direta, pedido de relay ou teste de
  NAT) não perde a tentativa: o registro é refeito e ela é retomada
  sozinha ao fim dele, como manda a ESPEC-02 §4.5; sessão já aberta
  não é derrubada nem retomada (ciclo de 20/12/2026 22:22, 17
  verificações locais passaram).

- **`vd_encontro_nat.py`** — o teste de NAT do encontro (ciclo de
  20/12/2026 08:22): classificacao do mapeamento no espirito da
  RFC 5780 — sondar dois servidores de IPs distintos a partir do
  mesmo soquete local e comparar o endereco publico devolvido.
  Mesmo ip:porta pra todo destino e cone ("assimetrico" no
  vocabulario do `vd_encontro`); porta que muda por destino e
  "simetrico", com detalhe por endereco ou endereco_e_porta; de
  menos, invalido ou contraditorio e "desconhecido" (falha
  fechada). `prever_direto()` estima o furo entre dois tipos e
  `TesteNat` conduz a sondagem injetavel com cache curto (padrao
  300 s) e falhas contadas sem derrubar. 24 verificacoes locais
  passaram. Sondagem UDP real atras da injecao FEITA (ciclo de
  20/12/2026 14:22, `vd_encontro_nat_udp.py`).

- **`vd_encontro_nat_udp.py`** — a sondagem UDP real do teste de
  NAT (ciclo de 20/12/2026 14:22, RFC 5389/5780): pedido de
  ligacao STUN de 20 bytes com transacao aleatoria, um unico
  soquete UDP compartilhado pros dois servidores (sem isso a
  comparacao cone/simetrico nao vale), leitura do XOR-MAPPED-
  ADDRESS com queda pro MAPPED-ADDRESS, fabrica de soquete
  injetavel e falha devolvendo None pro TesteNat contar. 15
  verificacoes locais passaram, incluindo a classificacao de
  ponta a ponta com o TesteNat real sobre soquete falso; a prova
  com UDP de verdade fica pra maquina do prestador (neste
  ambiente o UDP sai com EPERM, como no transporte UDP).

## Como se liga no conjunto

- **Fundação** (`recriacao/fundacao/`): o cliente recebe ID, UUID do
  aparelho e chave pública da identidade que a fundação cria e guarda;
  quando a fundação ganhar a assinatura do vínculo ID+chave, ela entra
  no campo `id_pk` que o cliente já guarda ao receber as respostas.
- **Servidor de encontro** (`recriacao/servidor/`): é o outro lado
  desta conversa. As mensagens que o cliente manda são as que o
  servidor espera, e vice-versa; o transporte real entre os dois é um
  soquete TCP enquadrado por `vd_enquadramento_transporte` (sinalização) mais o
  canal UDP de presença.
- **Transporte real**: fica atrás da interface `TransporteEncontro`
  (um método, `enviar`). Quem lê da rede entrega as respostas com
  `cliente.receber(mensagem)`. A tentativa direta (TCP, UDP, IPv6,
  WebRTC) também roda por fora: o cliente entra em `TENTANDO_DIRETO` e
  recebe o desfecho por `informar_resultado_direto(sucesso)`.
- **Sessão**: quando o estado chega em `CONECTADO_DIRETO` ou
  `CONECTADO_RELAY`, o fluxo enquadrado passa a carregar as mensagens
  da sessão (o outro envelope da especificação), com o aperto de mão
  seguro por cima do transporte escolhido.

## Testes

A lógica foi validada localmente antes de subir, com transporte falso:

- enquadramento: ida e volta em 10 tamanhos (0 até 5 MB), tamanhos de
  cabeçalho nas fronteiras (63/64/16383/16384), pacote partido byte a
  byte, vários pacotes num pedaço só, cabeçalho no limite máximo e
  recusa ao codificar acima do limite;
- nome do enquadramento (20/12/2026): 21 verificações em cada ordem de
  importação (transporte antes da fundação e o inverso) — canal cifrado
  e transporte TCP importando juntos nas duas ordens, interoperação
  byte a byte entre `codificar`/`Decodificador` e
  `enquadrar`/`LeitorQuadros` em 7 tamanhos e teto recusado dos dois
  lados;
- encontro: registro completo até ONLINE, NAT cone e NAT simétrico,
  caminho direto com sucesso, direto que falha e cai para o relay,
  relay forçado, atalho de mesma rede, alvo offline, conflito de UUID
  com renovação e `request_pk` repetindo o registro de chave.

45 verificações, todas passando. A codificacao binaria somou 36 verificações locais (ida e volta de todos os tipos e de todas as mensagens do envelope, padroes omitidos, campo desconhecido pulado, pacotes truncados/invalidos recusados). A cripto de sessao somou 15 verificações locais (vetores RFC 7748/5869, aperto completo entre os dois lados, lacre ida e volta, adulteracao recusada, vinculo ruim e ID trocado falhando fechado, chave fora da visao e descarte ao encerrar).

- **`vd_descoberta_lan.py`** — a descoberta de aparelhos na
  rede local (ciclo de 20/12/2026 14:42): quem procura manda uma
  sondagem por difusao e quem aceita ser descoberto responde com
  o anuncio publico (identificador, nome, plataforma, porta e
  versao). Descoberta desligada nao responde nem sonda; o proprio
  aparelho nunca entra na propria lista; resposta repetida
  atualiza a mesma entrada e entrada nao renovada vence pelo
  prazo (padrao 120 s); transporte injetavel com falha fechada
  sem ele e qualquer campo com cara de segredo recusado. 32
  verificacoes locais passaram com transporte falso em memoria;
  a prova por difusao UDP de verdade fica pra maquina do
  prestador. E este nucleo que faltava pras funcoes de
  descoberta da ponte.

- **`vd_transporte_udp.py`** — o transporte UDP real: um datagrama
  carrega uma mensagem inteira (sem enquadramento de fluxo), leitura
  em fio separado entregando a mensagem com a origem, envio pro
  destino padrao (servidor de encontro) ou explicito (o par, no furo
  de NAT, com `enviar_furo`), datagrama invalido descartado e contado
  sem derrubar a leitura, teto do datagrama recusado no envio e
  presenca periodica opcional que mantem o furo/NAT vivo.

- **`vd_raiz_cliente.py`** — a chave publica da raiz embutida no
  cliente: confere o vinculo ID + uuid + chave que o servidor de
  encontro assina (ESPEC-02 §6) antes de confiar nele. So a chave
  publica mora no cliente (a privada da raiz nunca sai do servidor);
  a constante embutida nasce vazia nesta recriacao e e preenchida na
  montagem do programa — vazia, toda conferencia falha fechada.
  Mensagem canonica identica a da emissao, verificador Ed25519
  injetavel amarrado a chave embutida, adulterado/vencido/ID
  divergente recusados, impressao curta da raiz pra conferir por voz
  e `conferir_bytes()` no contrato do verificador do aperto de mao
  de `vd_cripto_sessao.py`. 21 verificacoes locais passaram,
  incluindo interop byte a byte com a emissao do servidor.

- **`vd_webrtc_backend.py`** — o backend WebRTC real atras da
  sinalizacao de `vd_webrtc.py`: par de biblioteca (aiortc e a
  escolha natural em Python puro) atras de fabrica injetavel com o
  contrato sincrono criar_oferta/criar_resposta/adicionar_candidato,
  SDP e candidato validados pelo proprio vd_webrtc antes e depois,
  segredo recusado antes do par, estatisticas e fechar idempotente.
  A fabrica padrao falha fechado: sem aiortc instalado, ou com ele
  presente mas sem a ponte asyncio dedicada, nada conecta por
  acidente. 14 verificacoes locais passaram, incluindo oferta e
  resposta completas pela TentativaWebRTC real; prova com aiortc
  de verdade fica pra maquina do prestador.

- **`vd_webrtc_aiortc.py`** — a ponte asyncio do aiortc atras da
  fabrica do backend: um fio dedicado roda o laco de eventos da
  conexao e cada chamada sincrona do contrato (criar_oferta/
  criar_resposta/adicionar_candidato/fechar) entrega a corrotina
  pro laco com prazo (padrao 30 s, estourou cancela e falha
  fechado). A fabrica padrao importa o aiortc e monta o
  RTCPeerConnection no laco; sem a biblioteca, falha fechado com
  motivo claro. Candidato de texto convertido pelo parser publico
  do aiortc (conversor injetavel), segredo recusado antes da
  chamada assincrona e fechar idempotente que para o laco e junta
  o fio. 16 verificacoes locais passaram, incluindo oferta e
  resposta completas com um par assincrono de mentira rodando
  corrotinas de verdade atras do BackendWebRTCReal e da
  TentativaWebRTC reais; prova com aiortc de verdade fica pra
  maquina do prestador.

- **`vd_webrtc.py`** — a sinalizacao WebRTC: mais um corredor na
  corrida de transportes, so com politica e troca de mensagens pelo
  canal de sinalizacao que ja existe (backend WebRTC injetavel; o
  padrao so registra, dry-run). Oferta/resposta SDP validados (v=0 e
  fingerprint DTLS obrigatorios), candidatos ICE validados,
  deduplicados e ordenados host > srflx > prflx > relay, fim de
  candidatos explicito, prazo de negociacao com queda pro relay e
  no maximo um reinicio ICE por tentativa.

- **`vd_canal_cifrado.py`** — o canal cifrado de ponta a ponta da
  sessao: conduz o aperto de mao de `vd_cripto_sessao.py` sobre um
  transporte de quadros (quem conecta confere o vinculo assinado
  contra o aparelho pedido; quem atende sem vinculo falha fechado) e,
  dai em diante, toda mensagem viaja lacrada — o rele so ve pacotes
  opacos. Nonces com espaco proprio por direcao, pacote adulterado
  recusado, pacote repetido ou fora de ordem recusado, recusa do
  aperto avisada pelo fio pra ninguem ficar esperando e fechar()
  apagando a chave. `canal_de_soquete()` monta o canal sobre um
  soquete com o enquadramento da fundacao. 23 verificacoes locais
  passaram com soquetes reais (socketpair): aperto dos dois lados
  com a mesma impressao digital, rajadas nos dois sentidos,
  adulterado/repetido/ID divergente/sem vinculo/sem verificador
  recusados e fechamento sem chave.

- **`vd_transporte_tcp.py`** — o transporte TCP real: soquete com prazo,
  leitura em fio separado entregando pacotes completos ao destino,
  `enviar()` seguro entre fios, vigia de keep-alive que chama
  `sinalizacao_caiu()` e reconexão automática com espera crescente;
  codificação mensagem<->bytes injetável (vd_codificacao em produção).

## Transporte UDP de difusao da descoberta

Arquivo: `vd_descoberta_lan_udp.py` (original, ESPEC-02). Volta
UDP em torno do nucleo `vd_descoberta_lan`: soquete com difusao
ligada (fabrica injetavel, padrao real com SO_BROADCAST), fio de
leitura entregando cada datagrama ao nucleo com a origem,
destino None no enviar e difusao na porta combinada (padrao
21119) e destino explicito pra resposta da sondagem, teto de
4096 bytes recusado no envio e descartado na leitura, erro de
leitura contado sem derrubar a fio e fechar idempotente.
Validado localmente com 16 verificacoes sobre soquetes falsos,
incluindo sondagem e anuncio de ponta a ponta entre dois
nucleos reais; prova por difusao de verdade fica pra rede do
prestador (UDP bloqueado neste ambiente).

## Catalogo de pares recentes e favoritos

Arquivo: `vd_pares.py` (original, sem dependencias).

- CatalogoPares: recentes ordenados pelo ultimo uso com teto
  (padrao 50, favoritos fora da poda), apelido/grupo/plataforma
  validados, busca por identificador/apelido/grupo, esquecer e
  limpar recentes mantendo favoritos.
- Arquivo JSON com versao no diretorio de dados do usuario, fora
  do repo: gravacao atomica, permissao 0600, campo com cara de
  segredo recusa a gravacao e arquivo com segredo e ignorado.
- Ligado na ponte pelo BackendPares (ver README da ponte).
  21 verificacoes locais passaram (nucleo + ponte reais).

## Proxy de saida

Arquivo: `vd_proxy.py` (original, sem dependencias).

- ConfigProxy: tipos fechados socks5/http (documentacao publica
  de rede dos programas de acesso remoto: Settings > Network >
  Proxy), porta padrao por tipo (1080/8080) e explicita validada
  (1 a 65535), endereco so hospedeiro com porta embutida separada,
  destino() pro transporte ou None quando desligado e
  url_mascarada() sem a senha.
- A senha vive so na memoria do processo: o arquivo JSON com
  versao, no diretorio de dados do usuario fora do repo, guarda
  so os campos publicos (gravacao atomica, 0600); arquivo com
  campo de segredo e ignorado na carga.
- Testar e por sonda injetavel; sem sonda ou com a sonda
  falhando, o teste falha fechado. Ligado na ponte pelo
  BackendProxy (ver README da ponte). 33 verificacoes locais
  passaram (nucleo + ponte reais).

## Canal cifrado do encontro

Arquivo: `vd_encontro_canal.py` (original, ESPEC-02 secoes 4.1 e
5.1). Troca de chaves que cifra o canal entre o aparelho e o
servidor de encontro quando ha chave de servidor configurada:
`CanalEncontroServidor` oferece `kx_parametros` (versao, efemera
X25519 e nonce, com assinatura injetavel sobre a mensagem
canonica) e `CanalEncontroAparelho` so responde com a `kx_troca`
se a assinatura conferir pelo verificador injetavel amarrado a
chave do servidor conhecida; sem assinador o servidor nao
oferece cifragem e sem verificador o aparelho falha fechado.
Chave derivada por HKDF-SHA256 sobre o segredo efemero e a
transcricao, lacre autenticado com contador proprio por direcao
(o servidor comeca em 2**31+1), pacote adulterado/repetido/fora
de ordem recusado, prazo e nonce repetido recusados, chave nunca
em visao/log (so a impressao curta). 29 verificacoes locais
passaram. A ligacao da troca nas voltas TCP/UDP do encontro foi
feita no ciclo de 20/12/2026 20:22: o envelope comum mora em
`vd_encontro_canal_volta.py` (`lacrar_mensagem`/`abrir_mensagem`:
JSON lacrado em base64 no envelope {"tipo": "lacrado"}, segredo
recusado antes de lacrar) e as duas voltas do servidor de encontro
o usam — detalhes no README do servidor. 24 verificacoes locais
passaram (envelope, TCP real em localhost com aviso ao alvo
lacrado e recusas de claro/adulterado, UDP com transporte falso) e
a regressao do modo em claro passou.

A ligacao do lado do aparelho foi feita no ciclo de 20/12/2026
20:52: `vd_encontro_cliente_canal.py` (original) —
`TransporteEncontroCanal` senta entre o `ClienteEncontro` e o
transporte de dicts: com verificador configurado, segura as
mensagens do cliente numa fila ate a troca fechar (a `kx_troca` e
a primeira coisa que sai), lacra tudo dai em diante e so entrega
ao cliente o que o canal abrir; assinatura ruim, claro fora da
troca ou envelope adulterado falham fechado sem entregar nada.
Bytes do cliente (chave publica, chave do parceiro) viram objeto
marcado em base64 dentro do envelope e voltam a bytes na entrega.
Sem verificador, roda em claro — mas oferta de cifragem do
servidor nesse modo tambem falha fechada. 36 verificacoes locais
passaram, incluindo o fluxo completo do `ClienteEncontro` ate
ONLINE contra o canal do servidor e registro+presenca lacrados
contra o `ServidorEncontro` real por TCP em localhost.

## O que falta

- ~~Descoberta na rede local~~: nucleo feito (ciclo de
  20/12/2026 14:42, `vd_descoberta_lan.py`); transporte UDP de
  difusao de verdade atras da injecao feito no ciclo de
  20/12/2026 15:02 (`vd_descoberta_lan_udp.py`); falta so a
  prova na rede do prestador.

- ~~Teste de NAT do encontro~~: feito (ciclo de 20/12/2026
  08:22, `vd_encontro_nat.py`); sondagem UDP real atras da
  injecao feita no ciclo de 20/12/2026 14:22
  (`vd_encontro_nat_udp.py`); falta so a prova com UDP de
  verdade na maquina do prestador.
- ~~Ligar uma biblioteca WebRTC real atras do backend~~: feito
  (ciclo de 20/12/2026 13:42, `vd_webrtc_backend.py`); ponte
  asyncio do aiortc feita no ciclo de 20/12/2026 14:02
  (`vd_webrtc_aiortc.py`); falta so a prova com aiortc de verdade
  na maquina do prestador.
- ~~Ligar o canal cifrado do encontro no cliente~~: feito
  (ciclo de 20/12/2026 20:52, `vd_encontro_cliente_canal.py`):
  adaptador entre o `ClienteEncontro` e o transporte, com fila
  ate a troca, falha fechada e interop com o servidor real.
- ~~Ligar o canal cifrado nos transportes TCP da sessao~~: feito
  (ciclo de 20/12/2026 06:42): o cliente aceita `aperto=` +
  `id_esperado=` e o servidor `fabrica_aperto=`; o aperto roda antes
  do login e a sessao nasce lacrada, com o modo em claro intacto
  sem os parametros. 16 verificacoes em localhost.

O transporte TCP somou 6 verificações locais com soquetes reais em localhost (eco ida e volta, rajada de 20 pacotes, endereço inválido recusado, fechar e vigia chamando sinalizacao_caiu).

O transporte UDP somou 13 verificacoes locais da logica (eco ida e
volta, rajada de 20 datagramas, furo pra destino explicito, datagrama
invalido descartado sem parar a leitura, teto recusado, presenca
periodica e fechar falhando fechado), rodadas com soquetes falsos em
memoria: neste ambiente o envio UDP real retorna EPERM (politica da
caixa), entao a prova com soquete UDP de verdade fica pra maquina do
prestador; o TCP irmao foi provado com soquetes reais em localhost.

A sinalizacao WebRTC somou 15 verificacoes locais (oferta/resposta
completa entre os dois papeis, SDP sem fingerprint recusado, candidato
invalido recusado, deduplicacao e ordem host/srflx/relay, fim de
candidatos, um reinicio ICE e o segundo falhando com queda pro relay,
prazo estourado e fechar limpando SDP e candidatos).


## Servidor de API local

Arquivo: `vd_servidor_api.py` (original, sem dependencias).

- Nucleo de politica do servidor de API HTTP local: desligado por
  padrao, ligacao padrao so na propria maquina (127.0.0.1), porta
  padrao 21114, endereco fora da maquina so com token definido.
- Token so na memoria do processo: arquivo JSON 0600 fora do repo
  so com campos publicos, arquivo com segredo ignorado, respostas
  so com tem_token. autorizar() em tempo constante.
- Quem serve HTTP e executor injetavel; sem executor, iniciar
  falha fechado (sem_executor). Validado localmente: 21
  verificacoes no total (nucleo + ponte) passaram.
- Executor HTTP real feito (ciclo de 20/12/2026 17:22,
  `vd_servidor_api_http.py`): ThreadingHTTPServer da biblioteca
  padrao atras do contrato do nucleo, rotas de leitura
  /saude (publica), /estado e /visao, token em X-API-Key ou
  Bearer conferido pelo autorizar() delegado e nunca devolvido,
  estado com segredo nao servido, fabrica e cliente de sonda
  injetaveis. 18 verificacoes locais passaram, incluindo HTTP
  de verdade em localhost; falta so a prova na maquina do
  prestador junto do app.


## Transferência de arquivos por trabalhos

Arquivo: `vd_arquivos.py` (original, ESPEC-03 §6).

- Trabalhos simétricos de envio (leitura) e recebimento (escrita),
  com identificador, tamanho, progresso e velocidade; o arquivo anda
  em blocos (padrão 64 KiB) e a confirmação do destino traz o próximo
  deslocamento esperado — aceitar, pular trecho já igual e retomar
  de um deslocamento são a mesma confirmação.
- Resumo sha256 antes do primeiro bloco: arquivo igual no destino
  conclui como pulado sem trafegar; parcial já gravado retoma do
  deslocamento alinhado ao bloco; no fim, o resumo do gravado é
  conferido e divergência falha o trabalho.
- Bloco fora de ordem nunca é gravado: a resposta pede retomada do
  deslocamento esperado. Cancelamento por trabalho vale pros dois
  lados, permissão desligada recusa criar trabalho e leitor/escritor
  ausentes falham fechado.
- Validado localmente: 23 verificações passaram, incluindo ida e
  volta completa entre dois gerenciadores, pular arquivo igual,
  retomada e resumo divergente. Falta só a prova com disco de
  verdade na máquina do prestador.

## Ligação da raiz do cliente à fundação e ao aperto de mão

Arquivo: `vd_raiz_ligacao.py` (original, ESPEC-02 §6). A
`RaizCliente` existia sem consumidor: nascia sempre sem o callable
de verificação e toda conferência morria em
`verificador_nao_configurado`, porque ninguém amarrava a chave
embutida à Ed25519 real da fundação nem montava o aperto de mão do
cliente com ela. Este módulo é a ligação: `decodificar_chave_raiz`
aceita a chave da montagem em base64/base64url ou hex e só vale com
32 bytes (o resto é erro na montagem), `verificar_com_raiz` amarra
a chave a `Identidade.verificar` da fundação, `criar_raiz` monta a
`RaizCliente` já ligada (sem raiz, levanta `raiz_nao_embutida` na
montagem) e `criar_aperto` devolve o `ApertoDeMao` de
`vd_cripto_sessao` já com o verificador — o `aperto=` que o
`ClienteSessaoTcp` espera. Validado localmente com 19 verificações
com Ed25519 real da fundação, incluindo vínculo emitido pelo
emissor do servidor conferido pela raiz ligada, adulterações e
raiz errada recusadas, vínculo vencido recusado e aperto de mão
completo dos dois lados com lacrar/abrir; vínculo de outra raiz
falha o aperto fechado. Pendente de prova na máquina do Leozera:
montagem do programa com a chave pública real do servidor dele.

## Rajada de furo do lado controlado

Arquivo: `vd_encontro_rajada.py` (original, ESPEC-02 secao 4.3
passo 7). Quem faltava no furo: o servidor avisava o alvo com
`{"tipo": "furo", "de": ..., "endereco": "ip:porta publico do
controlador", "nat": ..., "tipo_conexao": ...}` e esperava o
`furo_enviado`, mas nenhum modulo disparava a rajada nem montava
a confirmacao — o alvo nunca abria o proprio NAT. `RajadaFuro`
valida o aviso de forma fechada (tipo, controlador, endereco
ip:porta, tipo de conexao da lista da spec, campo com cara de
segredo recusa), dispara as rajadas em UDP e TCP pelos remetentes
injetaveis com intervalos crescentes (padrao 0,2 s dobrando, teto
5,0 s, 6 rajadas), conta falha de um canal sem derrubar o outro,
para entre rajadas com `parar()` (sem confirmacao de sucesso) e
so monta `{"tipo": "furo_enviado", "para": ..., "nat": ...,
"rajadas": ...}` depois de rajada com pacote aceito — os campos
que o `furo_enviado` do ServidorEncontro espera. Sem remetente,
falha fechado: rajada nao se finge. 26 verificacoes locais
passaram (plano com teto, recusas, ordem/destino/seq, backoff,
falha de canal, parar, confirmacao). Pendente de maquina real:
disparar a rajada por UDP/TCP de verdade contra o NAT do
prestador.

## ConfigUpdate validada no cliente de encontro (ESPEC-02 secao 3.4)

Feito (ciclo de 21/12/2026 04:22): a resposta do teste de NAT
pode carregar uma ConfigUpdate (lista de servidores de encontro
+ serial), mas o `ClienteEncontro` guardava o campo cru, do
jeito que viesse — resposta velha ou forjada trocava a lista sem
conferencia nenhuma. Novo `recriacao/transporte/vd_encontro_config.py`
(original): `ValidadorConfigUpdate` so aceita dict com
`servidores` e `serial`, serial inteiro MAIOR que o ultimo
aplicado (igual ou menor e `serial_antigo` e nao muda nada),
lista de 1 a 16 endpoints "host:porta" validos e deduplicados,
campo desconhecido ou com cara de segredo recusado. O
`ClienteEncontro` aplica pela validadora quando o modulo
vizinho esta presente (`config_update` so guarda o aceito e
`motivo_config_recusada` registra a recusa); sem o vizinho,
guarda cru como antes. 42 verificacoes locais passaram nos
dois modulos novos (este e o do servidor), com
interoperabilidade entre eles; a ligacao no ClienteEncontro foi
conferida por leitura e analise estatica de sintaxe. Pendente
de maquina real: receber a lista nova pela rede de verdade.

## SoftwareUpdate no cliente de encontro

`vd_encontro_software_update.py` — `ValidadorSoftwareUpdate(versao_atual)`:
confere o anúncio de nova versão da ESPEC-02 §5.1 antes de ele valer.
Tipo exato e só os campos `tipo`, `versao` e `endereco`; campo
desconhecido ou com cara de segredo recusa o anúncio inteiro; a versão
tem que ser maior que a do programa (e maior que um anúncio já aceito);
o endereço tem que ser https, sem credencial embutida. O
`ClienteEncontro` aceita `versao_programa=` e trata `SoftwareUpdate` em
qualquer estado, sem mudar de estado: o anúncio aceito fica em
`software_update` e a recusa em `motivo_software_recusado`. Sem versão
do programa ou sem este módulo, todo anúncio é recusado. Baixar e
instalar seguem fora daqui, no atualizador. `resumo()` mostra só a
versão, sem o endereço.

## IceCandidate no cliente de encontro

`vd_encontro_ice.py` — `ColetorIceCandidate`: confere os candidatos
ICE da ESPEC-02 §4.4/§5.1 que chegam pela sinalização. Tipo exato e
só os campos `tipo`, `de`, `candidato`, `sdp_mid`, `sdp_mline_index`
e `fim`; campo desconhecido ou com cara de segredo recusa; a linha
tem que ser `candidate:` com tipo host/srflx/prflx/relay; duplicado
recusado, teto de 64 por remetente e candidato depois do marco de
fim (`fim=True`) recusado. `candidatos()` devolve os aceitos na
preferência host > srflx > prflx > relay. O `ClienteEncontro` trata
`IceCandidate` em qualquer estado, sem mudar de estado: os aceitos
ficam em `candidatos_ice` e a recusa em `motivo_ice_recusado`;
`enviar_candidato_ice()` manda candidato ou fim pro alvo em curso,
conferindo a linha antes de sair. Sem o módulo vizinho, todo
candidato é recusado. `resumo()` traz só contadores, sem linha nem
endereço. 23 verificações locais passaram nos dois módulos novos
(este e o do servidor), com interoperabilidade servidor→cliente
pelos núcleos reais. Pendente de máquina real: troca ICE de verdade
na negociação WebRTC na máquina do Leozera.

## Endereço local do lado controlado (FetchLocalAddr)

`vd_encontro_endereco_local.py` — `RespostaEnderecoLocal`: o lado
controlado do atalho de mesma rede da ESPEC-02 §4.2 passo 6. O
servidor já pedia o endereço local (`pedir_endereco_local`) e já
validava a resposta, mas nenhum módulo do cliente respondia: o aviso
caía em mensagem inesperada no `ClienteEncontro`. O módulo valida o
aviso de forma fechada (tipo exato, controlador diferente do próprio
aparelho, pedido em texto até 64, tipo de conexão da lista da spec,
campo desconhecido ou com cara de segredo recusado) e monta a
resposta nos campos exatos que o servidor espera (`endereco_local`
com `para`, `pedido` e `endereco_local`), com o endereço vindo de
fonte injetável e conferido aqui também: só IP privado, loopback ou
link-local de verdade, porta de 1 a 65535 — endereço público
declarado como local é recusado e nada é respondido. Resposta certa
consome o pedido; `resumo()` traz só contadores, sem endereço. O
`ClienteEncontro` trata `pedir_endereco_local` em qualquer estado,
sem mudar de estado (`fonte_endereco_local=`, recusa em
`motivo_endereco_local`, contadores em `endereco_local_resumo()`);
sem o módulo vizinho ou sem a fonte, nada é respondido. 24
verificações locais passaram no módulo novo; a ligação no
ClienteEncontro foi conferida por leitura e análise estática de
sintaxe, sem executar o código baixado do repo. Pendente de máquina
real: o atalho fechando pela LAN de verdade com dois aparelhos.

## Proxy HTTP pela sinalização (HttpProxy)

`vd_encontro_proxy_http.py` — a família HttpProxyRequest/
HttpProxyResponse da ESPEC-02 §5.1, que nenhum núcleo falava: o
`ClienteEncontro` levantava mensagem inesperada pra resposta e o
`ServidorEncontro` respondia tipo_desconhecido pro pedido. Lado
cliente, `ProxyHttpCliente` monta o pedido validado (método da lista
fechada, caminho relativo sem endereço absoluto, cabeçalhos
conferidos, corpo com teto; cabeçalho com nome de segredo recusa o
pedido inteiro) e casa a resposta com o pedido pendente pelo
identificador — resposta órfã ou repetida é recusada e o pendente é
consumido. Lado servidor, `ProxyHttpEncontro` valida com a mesma
regra e só então chama o executor injetável (quem faz o HTTP de
verdade é de quem monta); sem executor, `executor_indisponivel`, e
exceção do executor vira `executor_falhou` sem vazar o texto. A
resposta sai normalizada, com set-cookie e cabeçalhos de segredo
fora e corpo com teto. O `ClienteEncontro` ganhou
`pedir_http_proxy()` (levanta em pedido inválido, nada é enviado),
o tratamento de `HttpProxyResponse` em qualquer estado sem mudar de
estado, `resposta_http_proxy`, `motivo_http_proxy` e
`proxy_http_resumo()`; sem o módulo vizinho, pedir levanta erro e a
resposta é recusada. `resumo()` dos dois lados traz só contadores.
22 verificações locais passaram no módulo novo; as ligações nos dois
núcleos foram conferidas por leitura e análise estática de sintaxe,
sem executar o código baixado do repo. Pendente de máquina real:
chamada HTTP de verdade através da sinalização na máquina do
Leozera.
