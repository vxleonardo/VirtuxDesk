# Transporte recriado — enquadramento e cliente de encontro

Pasta da recriação própria (método REA) do transporte do Virtux Desk,
escrita do zero em Python puro (só biblioteca padrão) a partir do
comportamento descrito em `branding/ESPEC-RECRIACAO-02-protocolo.md`.
Os nomes de mensagens e os fluxos são os fatos de interface da
especificação; a implementação é nova.

## O que tem aqui

- **`vd_enquadramento.py`** — o codec de enquadramento de pacotes:
  cabeçalho de comprimento variável de 1 a 4 bytes (os dois bits baixos
  do primeiro byte dizem o tamanho do cabeçalho; o comprimento do pacote
  é o valor do cabeçalho deslocado de 2 bits; teto de 2^30 − 1 bytes).
  `codificar(pacote)` enquadra escolhendo o menor cabeçalho, e a classe
  `Decodificador` lê o fluxo de forma incremental: aceita pedaços
  arbitrários, inclusive cabeçalho ou pacote partidos no meio, e devolve
  os pacotes que forem completando. Este mesmo enquadramento é a peça
  que faltava na frente de fundação comum da fila de recriação.

- **`vd_nacl.py`** — as primitivas NaCl em Python puro da cripto
  nova (frente de cripto de 20/12/2026): X25519 (RFC 7748), HSalsa20/
  XSalsa20, Poly1305, box e secretbox no formato do libsodium, e o
  `FluxoSecretbox` com a regra de nonce da ESPEC-02 §6.2 (contador
  u64 little-endian pre-incrementado + 16 zeros, contadores por
  direcao, quadro <= 1 byte ignorado sem avancar o contador), mais a
  divisao de chaves da troca v1 (BLAKE2b chaveado, definicao propria
  registrada na spec, sem intercambio confirmado com a referencia).
  31 verificacoes contra o PyNaCl (libsodium), a biblioteca
  `cryptography` e vetores publicados (RFC 7748, HSalsa20 do artigo
  XSalsa20), lacrar e abrir batendo byte a byte nos dois sentidos.

- **`vd_cripto_sessao.py`** — o aperto de mao seguro da sessao no
  desenho da ESPEC-02 §6.2 (a frente de cripto de 20/12/2026 trocou
  o desenho proprio anterior, X25519+HKDF+HMAC, por este): quem
  atende apresenta primeiro o `SignedId` com o vinculo IdPk (§6.1)
  assinado em DUAS camadas (a do servidor de encontro e a do proprio
  aparelho); quem conecta confere as duas (a fabrica
  `verificador_spec()` monta o verificador padrao a partir da chave
  publica do servidor), gera a chave simetrica aleatoria e a devolve
  selada em NaCl box no `PublicKey`; dai em diante e o secretbox de
  `vd_nacl`. Troca v1 opcional (chave por direcao) so com os dois
  lados configurados. Falha fechada em qualquer desvio e impressao
  digital curta pra conferencia; a chave nunca aparece em visao/log.
  Os helpers `gerar_par_efemero`/`segredo_compartilhado`/
  `hkdf_sha256` ficaram como utilidades, fora do aperto novo.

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
  registrada em `cliente.historico`.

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
  soquete TCP enquadrado por `vd_enquadramento` (sinalização) mais o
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
- encontro: registro completo até ONLINE, NAT cone e NAT simétrico,
  caminho direto com sucesso, direto que falha e cai para o relay,
  relay forçado, atalho de mesma rede, alvo offline, conflito de UUID
  com renovação e `request_pk` repetindo o registro de chave.

45 verificações, todas passando. A codificacao binaria somou 36 verificações locais (ida e volta de todos os tipos e de todas as mensagens do envelope, padroes omitidos, campo desconhecido pulado, pacotes truncados/invalidos recusados). A cripto de sessao somou 15 verificações locais (vetores RFC 7748/5869, aperto completo entre os dois lados, lacre ida e volta, adulteracao recusada, vinculo ruim e ID trocado falhando fechado, chave fora da visao e descarte ao encerrar). A frente de cripto de 20/12/2026 (troca das primitivas da §6.2 e da §6.3 pelo desenho da spec) somou 83 verificacoes novas: 31 das primitivas de `vd_nacl.py` contra PyNaCl/cryptography/vetores publicados, 26 da sessao §6.2 (com prova de fio independente via PyNaCl), 24 da sinalizacao §6.3, o filtro do item 5 no cliente de encontro e o login da sessao TCP sobre o canal novo — scripts em hidden_files/cripto do objetivo (validar_nacl.py e validar_sessao_sinalizacao.py).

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
  incluindo interop byte a byte com a emissao do servidor. Nota da
  frente de cripto de 20/12/2026: o verificador que o aperto de mao
  da §6.2 usa hoje e o `verificador_spec()` de `vd_cripto_sessao.py`
  (vinculo §6.1 em blob binario, sem uuid/expiracao); este modulo
  segue como o conferente do vinculo JSON antigo, sem consumidor no
  aperto novo — limpeza dele e rodada propria.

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
  transporte de quadros, na ordem da §6.2 (quem ATENDE apresenta o
  SignedId primeiro; quem conecta confere e responde o PublicKey) e,
  dai em diante, toda mensagem viaja em secretbox — o rele so ve
  pacotes opacos. Pacote adulterado, repetido ou fora de ordem nao
  abre (o contador do recebimento nao bate) e derruba o canal;
  quadro <= 1 byte e ignorado sem avancar o contador; recusa do
  aperto avisada pelo fio pra ninguem ficar esperando e fechar()
  apagando a chave. `canal_de_soquete()` monta o canal sobre um
  soquete com o enquadramento da fundacao. Na frente de cripto de
  20/12/2026 somou, com o `vd_cripto_sessao.py`, 26 verificacoes
  (aperto completo, prova de fio independente com o PyNaCl abrindo a
  caixa e decifrando os quadros, rejeicoes de assinatura/raiz/ID/
  caixa/quadro/repeticao, troca v1 e fallback v0) e o login da
  sessao TCP com prova §6.4 sobre o canal novo.

- **`vd_cripto_sinalizacao.py`** — a troca de chaves do canal de
  sinalizacao da ESPEC-02 §6.3, em dicts do envelope: a oferta do
  servidor (KeyExchange com o blob KxParams assinado pela raiz —
  96 bytes no caso base, protobuf com versao quando ha versao), a
  conferencia da assinatura pelo cliente antes de qualquer campo, a
  resposta (efemera do cliente + simetrica selada em box) e o fluxo
  secretbox resultante, com a versao valendo a de dentro do blob
  assinado e a divisao por direcao na v1. Sem socket: quem cola na
  rede e o servidor de encontro e o `vd_cliente_sinalizacao.py`.

- **`vd_cliente_sinalizacao.py`** — o cliente TCP da sinalizacao no
  nivel do envelope, par do ServidorEncontro: com a chave publica do
  servidor configurada, exige a troca da §6.3 (oferta conferida,
  resposta enviada, tudo lacrado dai em diante; oferta invalida e
  recusa, nao degradacao); sem a chave, fala em claro (degradacao do
  item 6) consumindo a oferta que um servidor com troca manda. O
  `receber()` nunca devolve KeyExchange/KxParams intercalado
  (item 5). Carrega o enquadramento do transporte por nome proprio,
  sem disputar o nome comum com o da fundacao. Na frente de cripto,
  a §6.3 somou 24 verificacoes (troca em dicts, divisao v1
  recomputada por fora, ponta a ponta no ServidorEncontro real com
  cliente cifrado, degradacao em claro, raiz errada recusada,
  KeyExchange invalido derrubando a conexao e texto em claro depois
  da troca sem resposta), mais o filtro do item 5 na maquina de
  estados de `vd_encontro.py`.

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
