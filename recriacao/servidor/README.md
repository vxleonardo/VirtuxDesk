# Servidor de encontro — recriação

A nossa versão do servidor de rendezvous (o papel que o hbbs faz no
desenho original), escrita do zero em Python puro (biblioteca padrão,
`asyncio`) a partir dos fluxos descritos em
`branding/ESPEC-RECRIACAO-02-protocolo.md`.

É o "catálogo e porteiro" do Virtux Desk recriado: guarda quem está
online e onde, apresenta um aparelho ao outro, coordena a tentativa de
conexão direta e pareia os dois lados quando a sessão precisa de relay.
Ele não vê imagem, som nem comandos da sessão.

Arquivo: `vd_servidor_encontro.py` (um arquivo só, sem dependências).

## Como subir

```bash
python3 vd_servidor_encontro.py                 # 0.0.0.0:21116
python3 vd_servidor_encontro.py --porta 21116 --ttl-presenca 45 --ttl-relay 120
python3 vd_servidor_encontro.py --persistencia dados/encontro-vinculos.json
```

- `--ttl-presenca`: segundos sem batimento até a presença do aparelho
  expirar (padrão 45). O servidor sugere ao aparelho um `keep_alive` de
  um terço desse valor na resposta do registro.
- `--ttl-relay`: segundos de validade do código de pareamento de relay
  (padrão 120).
- `--persistencia`: arquivo JSON dos vínculos (ver a seção de
  persistência abaixo). Sem ele, o servidor roda só em memória.

## Protocolo (o nosso, interno da recriação)

Transporte: TCP, uma mensagem JSON por linha (terminada em `\n`), UTF-8.
Não é compatível com o protocolo original de propósito: é o protocolo
da recriação, desenhado a partir dos mesmos fluxos.

Toda conexão começa sem registro: qualquer mensagem antes de `registrar`
recebe `{"tipo": "erro", "motivo": "nao_registrado"}`. Depois do
registro, qualquer mensagem do aparelho renova a presença dele (o canal
vivo é o batimento, como no desenho estudado).

### Mensagens do aparelho para o servidor

| tipo | campos | o que faz |
|---|---|---|
| `registrar` | `id`, `chave_publica`, `uuid` | Registra o aparelho. O endereço público é o observado na conexão, nunca o declarado. |
| `presenca` | — | Batimento: renova a presença. |
| `consultar` | `ids` (lista) | Pergunta quem da lista está online. |
| `pedir_furo` | `alvo`, `nat`, `tipo_conexao` | Pede conexão com um aparelho. O servidor avisa o alvo na hora. |
| `furo_enviado` | `para`, `nat` | O alvo confirma que disparou o furo. O servidor libera os dois lados ao mesmo tempo. |
| `testar_nat` | `sonda`, `destino` | Pede o teste de NAT assistido: o servidor devolve o endereço público observado nesta conexão e, com observações de destinos distintos, a classificação cone/simétrico. |
| `relay_criar` | — | Pede um código de pareamento de relay. |
| `relay_entrar` | `codigo` | O segundo lado apresenta o código e pareia. |
| `sair` | — | Encerra a conexão. A presença continua até o prazo vencer. |

### Mensagens do servidor

| tipo | quando |
|---|---|
| `registrado` | Resposta do registro: `resultado` é `ok`, `id_invalido`, `uuid_nao_confere`, `chave_nao_confere` ou `dados_faltando`; em `ok` vem o `keep_alive` sugerido. |
| `presenca_ok` | Resposta do batimento, com `expira_em_segundos`. |
| `presenca_resposta` | Resposta da consulta: `online` é um mapa id → verdadeiro/falso. |
| `furo` | Aviso ao alvo: quem chamou (`de`), endereço público dele, NAT e tipo de conexão. |
| `furo_a_caminho` | Ao solicitante: o alvo foi avisado. |
| `furo_resposta` | Ao solicitante: `resultado` `ok` com endereço público e `chave_publica` do alvo, ou o motivo (`alvo_offline`, `alvo_sem_canal`). |
| `furo_confirmado` | Ao alvo, no mesmo instante da `furo_resposta`: endereço do solicitante e o mesmo carimbo `agora`, pra os dois tentarem juntos. |
| `nat_resposta` | Resposta do `testar_nat`: `resultado` `ok` com `sonda`, `publico` observado, `observacoes` e `classificacao` (ou None com `motivo` `observacoes_insuficientes`); `recusado` com o motivo, ou `indisponivel` sem o módulo de NAT. |
| `relay_codigo` | Ao criador: `codigo` (6 caracteres, sem ambíguos), `sessao` e o prazo. |
| `relay_pareado` | Aos dois lados ao parear: mesma `sessao`, o `par` e a `chave_publica_par`. |
| `relay_resposta` | Recusa do pareamento: `codigo_invalido`, `codigo_expirado`, `codigo_do_proprio_aparelho` ou `par_offline`. |
| `erro` | `json_invalido`, `nao_registrado`, `tipo_desconhecido` ou `controlador_offline`. |

### Regras que o servidor garante

- **Um ID, uma máquina**: re-registro do mesmo ID com outro UUID ou
  outra chave é recusado enquanto a presença estiver válida.
- **Presença com prazo**: sem batimento, o aparelho some da consulta
  quando o prazo vence (uma varredura a cada segundo limpa os vencidos).
- **Código de relay de uso único e com prazo**: pareou, o código deixa
  de existir; venceu o prazo, é recusado e apagado. O alfabeto não tem
  caracteres ambíguos (0/O, 1/I), pra poder ser ditado por telefone.

## Modelo de confiança

Hoje o servidor **confia na declaração** do aparelho no registro: quem
chega primeiro com um ID novo fica com ele, e a trava de UUID/chave só
protege IDs já registrados e presentes. A `chave_publica` entregue no
furo é a que o próprio aparelho declarou.

**Próximo passo (desenhado na ESPEC-02, seção 6):** o servidor ganha um
par de chaves raiz próprio e passa a **assinar o vínculo ID + chave
pública** de cada aparelho registrado. Quem recebe a chave de um par
confere a assinatura da raiz embutida no programa, e o aparelho prova
ser dono da chave privada no aperto de mão da sessão. Só com isso o
vínculo vira prova, e não declaração. A troca de chaves da sessão
(cifragem de ponta a ponta) é frente do transporte, não deste servidor.

## O que falta

- ~~**UDP**~~: feito em `vd_servidor_encontro_udp.py` (abaixo): o
  mesmo núcleo atendido por datagrama, que é quem revela o endereço
  público atrás do NAT e de onde o furo sai.
- ~~**Persistência**~~: feita em `vd_servidor_persistencia.py` e ligada
  no servidor principal (abaixo): carrega na subida, salva a cada
  registro e na varredura quando algo mudou.
- ~~**Assinatura do vínculo ID + chave**~~: feita em `vd_servidor_assinatura.py` e ligada no registro do servidor principal (abaixo).
- ~~**Teste de NAT** assistido pelo servidor (medir o mapeamento em
  duas conexões e classificar cone/simétrico)~~: feito (ciclo de
  20/12/2026 19:52, `vd_servidor_nat.py` + tipo `testar_nat` no
  `vd_servidor_encontro.py`): o público devolvido é o endereço
  observado pelo servidor na conexão do pedido, nunca o declarado;
  observações por aparelho e sonda com prazo de 120 s; com duas
  observações de destinos de IPs distintos sai a classificação no
  vocabulário do teste do cliente (cone/simétrico, com detalhe);
  sem isso, `classificacao` é None e nada é inventado. 20
  verificações locais passaram, incluindo interoperação por TCP real
  com o ServidorEncontro. Falta só a prova com NAT de verdade na
  máquina do prestador.
- ~~**Canal cifrado** entre aparelho e servidor~~: feito (ciclo de
  20/12/2026 20:12, `recriacao/transporte/vd_encontro_canal.py`):
  troca de chaves do canal de sinalizacao com o encontro — o
  servidor oferece os parametros (`kx_parametros`: versao, efemera
  X25519 e nonce, tudo assinado pela chave de identidade dele) e o
  aparelho so segue se a assinatura conferir contra a chave do
  servidor que ele ja conhece; a chave do canal sai de HKDF-SHA256
  sobre o segredo efemero e a transcricao, e cada mensagem viaja
  lacrada com contador proprio por direcao (adulterado, repetido ou
  fora de ordem recusado). Sem chave de servidor configurada, nao
  ha troca e o encontro segue em claro, como a ESPEC-02 preve.
  Assinador e verificador sao injetaveis (a ligacao com a chave de
  identidade real entra na montagem do programa). 29 verificacoes
  locais passaram, incluindo lacre nos dois sentidos e impressao
  digital igual dos dois lados. A troca foi ligada nas voltas
  TCP/UDP no ciclo de 20/12/2026 20:22: o ServidorEncontro aceita
  canal_assinar=/fabrica_canal=; na volta TCP cada conexao abre com
  kx_parametros, a primeira linha tem que ser a kx_troca e dai em
  diante tudo viaja no envelope lacrado de
  `recriacao/transporte/vd_encontro_canal_volta.py`, inclusive os
  avisos pelo escritor do aparelho (adaptador que lacra); na volta
  UDP a troca e por origem (kx_pedir -> kx_parametros -> kx_troca
  -> kx_pronto) e respostas e avisos saem lacrados. Claro fora da
  troca recebe canal_obrigatorio e pacote lacrado invalido encerra
  (TCP) ou e recusado (UDP); sem chave configurada, as duas voltas
  seguem em claro como antes. 24 verificacoes locais passaram
  (TCP real em localhost, UDP com transporte falso, regressao do
  modo em claro nas duas voltas). Falta so a prova com a chave de
  identidade real na montagem do programa e com aparelhos de
  verdade na maquina do prestador.
- ~~**Atalho de mesma rede** (endereço local quando os dois estão na
  mesma LAN)~~: feito (ciclo de 20/12/2026 20:02,
  `vd_servidor_rede_local.py` + ramos no `vd_servidor_encontro.py`):
  mesmo IP público observado nas conexões dos dois lados dispara
  `pedir_endereco_local` ao alvo em vez do furo; a resposta
  `endereco_local` só vale com pedido vivo do par e endereço mesmo
  local (RFC 1918, loopback ou link-local, em lista explícita —
  endereço público declarado como local é recusado) e o controlador
  recebe o `furo_resposta` do atalho com `mesma_rede`,
  `endereco_local` e a chave pública do alvo. 19 verificações locais
  passaram, incluindo interoperação por TCP real com o
  ServidorEncontro. Sem resposta no prazo, o caminho normal de
  furo/relay segue valendo pra quem chama.

- ~~**Relé nomeado só se oferecido pelo mediador**~~: feito (ciclo
  de 20/12/2026 20:32, `vd_servidor_rele_oferta.py` + campo `rele`
  no `relay_criar` do `vd_servidor_encontro.py`): a ESPEC-02 §4.4
  pede que o mediador só aceite relay que ele mesmo tenha oferecido
  recentemente; antes, o pedido nem nomeava relé e nada era
  conferido. Agora a montagem oferece os relés dela
  (`rele_sugerido=` ou `ofertas_rele=`), o pedido que nomeia um relé
  fora das ofertas vivas (janela padrão de 300 s) é recusado com
  `rele_nao_oferecido`/`oferta_expirada`/`endereco_invalido` sem
  criar código, e o relé validado (forma normalizada "host:porta")
  volta no `relay_codigo` e nos dois `relay_pareado`. Pedido sem
  nomear relé segue como antes. 26 verificações locais passaram,
  incluindo interoperação por TCP real em localhost. A seção
  própria está no fim deste README.

## Encontro por UDP

Arquivo: `vd_servidor_encontro_udp.py` — a volta UDP em torno do
mesmo `ServidorEncontro`, sem regra reimplementada. Um datagrama
carrega uma mensagem JSON inteira do mesmo protocolo; a origem do
datagrama é o endereço público observado do aparelho (é isso que o
furo usa atrás de NAT). Avisos do núcleo (furo, confirmação,
pareamento de relay) voltam como datagrama pra última origem
conhecida do aparelho, por um escritor adaptador. Proteções:
datagrama acima do teto (16384 bytes), JSON inválido ou que não é
objeto é contado e descartado sem derrubar os outros; tentativa de
registro recusada vinda de outra origem não sequestra o endereço de
avisos do dono do ID (escritor novo por tentativa, o núcleo só
atribui no sucesso); aparelho que muda de origem passa a receber
nela a partir do datagrama seguinte. TCP e UDP atendem o mesmo
núcleo, na mesma porta, como no desenho estudado.

```bash
python3 vd_servidor_encontro_udp.py                 # 0.0.0.0:21116/udp
python3 vd_servidor_encontro_udp.py --persistencia dados/encontro-vinculos.json
```

Validado com 21 verificações locais sobre transporte falso em
memória (registro, presença, consulta, furo dos dois lados, relay de
uso único, erros e troca de origem). Neste ambiente o soquete UDP
real não responde (a caixa bloqueia UDP, igual ao registrado no
transporte UDP do cliente), então a prova com datagrama de verdade
fica pra máquina do prestador.

## Teste

O módulo foi validado nesta máquina antes de subir, com dois aparelhos
falsos falando o protocolo de verdade: registro dos dois, recusa de
UUID de outra máquina, consulta de presença, batimento, furo coordenado
com liberação simultânea dos dois lados, furo pra alvo offline, relay
com código errado, pareamento com a mesma sessão dos dois lados e
reuso de código recusado. Numa segunda instância com presença de 2
segundos, o aparelho some da consulta quando o prazo vence.


## Servidor de sessão (o lado controlado)

Arquivo: `vd_servidor_sessao.py` (um arquivo só, sem dependências),
escrito do zero a partir da ESPEC-01 §3.2/§5, ESPEC-02 §5.2 e
ESPEC-03 §3/§7/§8. É quem atende uma conexão já transportada:
máquina de estados aguardando_login -> desafio -> ativa (com parada
opcional em aguardando_aprovacao), autenticação por sal + desafio
sem a senha trafegar, freio de tentativas por endereço, negociação
de codec por interseção com queda pra VP9, permissões efetivas com
modo somente-ver, serviços por conexão com distribuição de quadros
só pra quem assinou o monitor atual, test_delay, troca de monitor
validada e a lista de sessões pro gerenciador de conexões. Senha e
prova nunca entram na auditoria. Validado localmente com 27
verificações antes de subir (login, freio, aprovação, somente-ver,
fallback de codec, quadros por monitor e limite de sessões).
Grade de permissões editável pelo operador (chamada local do
núcleo, nunca mensagem do par): `definir_permissoes()` em
aguardando_aprovacao edita as permissões pendentes e na ativa vale
na hora avisando o par com `permissoes_atualizadas`, sempre dentro
do teto concedido no login (`permissoes_teto`, também na visão do
CM) — permissão desconhecida ou fora do teto levanta ValueError e
nada muda; somente-ver nasce com teto vazio. Validado com 24
verificações junto da ponte do CM (seção da ponte).
Falta: captura de verdade atrás da injeção (o encoder já tem
módulo próprio, seção abaixo) e a cifragem de ponta a ponta já
foi ligada nos transportes TCP. O transporte TCP real deste núcleo mora em
`vd_servidor_sessao_tcp.py` (seção seguinte).

## Transporte TCP do servidor de sessão

Arquivo: `vd_servidor_sessao_tcp.py` (escrito do zero a partir da
ESPEC-01 §3.2 e da ESPEC-02 §5.2), a volta de rede do núcleo acima:
escuta num endereço/porta, uma fio por conexão, cada mensagem
enquadrada por `vd_enquadramento` com corpo JSON que o núcleo
entende. A saída da sessão (respostas de `tratar()` e os quadros de
`publicar_quadro()`) sai pela mesma conexão, na ordem de emissão,
por uma fio de envio que drena a fila da sessão. Mensagem que não é
JSON, não é objeto ou estoura o teto do pacote (padrão 4 MiB) recebe
um erro simples e só aquela conexão fecha; servidor cheio recusa a
conexão nova sem tocar nas abertas; quando o par some, a sessão é
encerrada no núcleo com o motivo `conexao_caiu`, sem sessao fantasma
na lista do gerenciador. Validado localmente com 17 verificações
antes de subir, com clientes TCP de verdade em localhost (login
completo por sal+desafio, test_delay, quadro só do monitor atual,
prova errada, JSON inválido, quadro partido, queda abrupta e
servidor cheio).
Cifragem de ponta a ponta neste canal: feita (ciclo de 20/12/2026
06:42): `fabrica_aperto=` devolve um `ApertoDeMao` novo por conexão
e o aceite roda o `vd_canal_cifrado` antes da sessão; sem a fábrica,
o canal segue em claro como antes. Validado junto com o cliente:
16 verificações em localhost (login, quadro e test_delay lacrados,
vínculo falso e id divergente recusados, servidor sem vínculo
falhando fechado). Falta: captura de verdade atrás da injeção do núcleo; o encoder
mora em `vd_servidor_codificador.py` (seção seguinte).

## Codificador de vídeo do servidor de sessão

Arquivo: `vd_servidor_codificador.py` (um arquivo só, sem
dependências), escrito do zero a partir da ESPEC-03 §3/§6. Fica atrás
da captura do lado controlado: recebe o quadro bruto BGRA, valida
dimensões/pixels/carimbo e recusa campo com cara de segredo, decide
o quadro-chave (primeiro, a cada `intervalo_chave` entregues —
padrão 120 —, em `pedir_chave()`, na troca de resolução e na troca
de codec), backend que falha sem parar é reconstruído sem derrubar
a sessão (teto `teto_falhas_backend`, padrão 3: hardware H264/H265 é
desativado e o serviço reinicia em software VP9, contando
`quedas_software`; nos demais codecs o backend é refeito do zero,
contando `reconstrucoes`; a reconstrução força quadro-chave e
sucesso zera as falhas seguidas), pula quadro idêntico ao último
entregue sem gastar
sequência e devolve o pacote no formato do decodificador do cliente
(`codec`, `dados`, `largura`, `altura`, `chroma`, `monitor`, `seq`,
`carimbo`, `chave`). Backend injetável por codec: sem fábrica pra
codec comprimido (VP8/VP9/AV1/H264/H265), falha fechado com
`backend_indisponivel`; o backend cru puro `CRU` usa o mesmo formato
do decodificador, pra prova local. Validado localmente com 19
verificações antes de subir, incluindo interoperação de ponta a
ponta com o decodificador real do cliente. A fábrica real
(libvpx/FFmpeg) mora na seção seguinte; falta plugar a captura real
na entrada deste módulo.

## Backend real do codificador (libvpx/FFmpeg)

Arquivo: `vd_servidor_codec_real.py` (um arquivo só, sem
dependências), escrito do zero a partir da ESPEC-03 §3/§6. É a
`FabricaCodecReal`, no contrato `fabrica(codec)` do
`CodificadorServidor`: conversão BGRA -> I420 (BT.601 limitado,
dimensão ímpar recusada) em Python puro, comando FFmpeg por codec
(libvpx, libvpx-vp9, libsvtav1, libx264, libx265) em modo de tempo
real (deadline realtime, lookahead desligado), quadro-chave forçado
reiniciando o processo do codec (o equivalente prático do
VPX_EFLAG_FORCE_KF pelo FFmpeg) e camada baixa injetável: o executor
padrão procura o `ffmpeg` e nasce falhando fechado sem ele, sem
fingir pacote. Validado localmente com 30 verificações, incluindo
interoperação com o `CodificadorServidor` real; a prova com FFmpeg
de verdade fica pra máquina do prestador.

## Bomba de quadros do servidor de sessão

Arquivo: `vd_servidor_pipeline.py` (um arquivo só, sem dependências),
escrito do zero a partir da ESPEC-03 §3/§6. É a ligação da captura na
entrada do codificador: puxa o quadro bruto da fonte injetável
(`capturar()` da captura, objeto ou função; `Quadro` ou dict), normaliza
o stride pros pixels BGRA contíguos, recusa campo com cara de segredo,
pula o quadro sem mudança pelo detector injetável (o `DetectorMudancas`
da captura; sem detector, quem pula o idêntico é o codificador), manda
o resto pro `CodificadorServidor` e distribui o pacote pela publicação
injetável (`ServidorSessao.publicar_quadro`). Pacote sem sessão pronta
conta `sem_receptor`, sem ser erro; fonte que falha conta e o
`bombear(n)` para no teto de falhas seguidas (padrão 3). Carimbo do
relógio injetável, só pra frente. Validado localmente com 19
verificações antes de subir, incluindo interoperação com a captura
simulada, o detector, o codificador CRU e o servidor de sessão reais.
Falta: ligar uma fonte de captura de verdade (GDI/DXGI) nesta bomba na
máquina do prestador.

## Ritmo de quadros do servidor de sessão

Arquivo: `vd_servidor_ritmo.py` (um arquivo só, sem dependências),
escrito do zero a partir da ESPEC-03 §3/§6. É o laço com ritmo em
volta da bomba de quadros: chama `passo()` da bomba (objeto com
`passo()` ou função), dorme só o resto do intervalo do ritmo atual
pela função de dormir injetável e adapta o ritmo pelo resultado —
passo lento ou com falha baixa um degrau (padrão 5), sequência boa
(padrão 3 passos publicados, `sem_mudanca` ou `sem_receptor`) sobe um
degrau, sempre entre o mínimo (padrão 5) e o alvo (padrão 30, faixa
1 a 60). Relógio injetável só pra frente, rótulo com cara de segredo
recusado, só contadores no resumo — nenhum quadro ou pacote guardado.
Validado localmente com 24 verificações antes de subir, incluindo
interoperação com a `BombaQuadros` real. Falta: libvpx/FFmpeg atrás da fábrica do codificador. A fonte de
captura real na bomba foi ligada (ver a seção da fonte abaixo).

## Servidor de relé de tráfego (o nosso hbbr)

Arquivo: `vd_servidor_rele.py` (um arquivo só, sem dependências),
escrito do zero a partir da ESPEC-02. Quando a conexão direta não sai,
os dois aparelhos se ligam ao relé com a sessão que o servidor de
encontro pareou e ele repassa os pacotes de um lado pro outro.

O relé é cego de propósito: o tráfego já vai cifrado de ponta a ponta,
então os pacotes são bytes opacos — nunca abertos, nunca registrados,
só contados (pacotes e bytes por direção). Sessão nasce `aguardando`,
vira `ativa` quando os dois lados anexam o transporte e encerra pros
dois quando um lado cai, quando o prazo de pareamento vence ou quando
o teto de bytes da sessão (se configurado) estoura. Pacote acima do
teto (padrão 4 MiB) é recusado sem derrubar a sessão. Quem não é
participante da sessão não anexa nem encaminha: falha fechada.

`ServidorReleTcp` sobe o núcleo em TCP: a primeira linha é um JSON
`{"sessao": ..., "aparelho": ...}` e depois os pacotes seguem com
moldura de 4 bytes (tamanho em big-endian). Validado localmente com
21 verificações antes de subir, incluindo dois clientes TCP de
verdade em localhost trocando um pacote intacto pelo relé.
~~Falta: ligar o pareamento do servidor de encontro direto neste
módulo~~: feito (ciclo de 20/12/2026 15:42, seção seguinte).
~~Falta só o transporte UDP do relé~~: feito (ciclo de
20/12/2026 16:02, seção própria abaixo).

## Ligação do pareamento do encontro ao relé

Arquivo: `vd_servidor_rele_encontro.py` (um arquivo só, sem
dependências), escrito do zero a partir desta pendência e da
ESPEC-02. `LigacaoReleEncontro(encontro, rele, endereco_rele=...)`
fecha o passo que era do integrador: `criar_codigo()` delega o
código de uso único ao encontro e soma o endereço público do relé
quando ele foi informado; `entrar()` delega a apresentação do
código e, só no pareamento de verdade, chama
`registrar_sessao(sessao, criador, segundo)` no relé. Código
inválido, vencido, do próprio aparelho ou com o par fora do ar não
registra nada; mensagem com campo de segredo é recusada antes de
consumir o código; se o registro no relé falhar depois do
pareamento, a resposta sai com `rele_registrado=False` e
`erro_rele`, e o motivo fica em `ultimo_erro`. `visao()`,
`total_sessoes()` e `varrer()` delegam ao relé. Validado
localmente com 21 verificações sobre o ServidorEncontro e o
ServidorRele reais (pareamento de ponta a ponta, repasse de pacote
pelo relé depois da ligação e conflito de sessão visível).

## Persistência dos vínculos do encontro

Arquivo: `vd_servidor_persistencia.py` (um arquivo só, sem
dependências), escrito do zero a partir desta pendência e da ESPEC-02
(no desenho estudado, identidade e cadastro vivem num diretório de
dados que sobrevive a reinício e a troca do programa).

Guarda só o vínculo ID -> uuid da máquina, chave pública, último
endereço observado e quando foi visto, em JSON com versão, gravado
de forma atômica (temporário, fsync, troca) com permissão 0600.
Presença não é persistida como estado: registro carregado com o
prazo vencido volta como vínculo conhecido, mas fora de presença —
o aparelho bate de novo pra ficar online. É assim que a trava
uuid/chave sobrevive ao reinício sem ressuscitar presença. Entrada
inválida é pulada com aviso contado; arquivo corrompido ou de outra
versão devolve vazio com aviso e não é apagado; campo com cara de
segredo recusa a gravação inteira. `vinculos()` devolve o mapa pra
reaplicar a trava. Validado localmente com 22 verificações antes de
subir (ida e volta, online x só vínculo, segredo recusado,
corrompido intacto, duplicado pulado).

**Ligação no servidor principal (feita):** `ServidorEncontro` aceita
`persistencia=` (objeto com salvar/carregar) ou
`caminho_persistencia=` (cria o `PersistenciaEncontro` real), e a CLI
expõe `--persistencia`. Na subida, carrega os vínculos: presença
recente volta online pelo tempo que falta do prazo; vínculo vencido
volta só como trava, fora de presença. Sem presença viva, o registro
confere uuid/chave contra o vínculo persistido, então a trava
sobrevive ao reinício e ao fim da presença. Registro novo salva na
hora; a varredura salva de novo se algo mudou (intervalo padrão de
5 s) e no encerramento o `main` salva uma última vez. Erro de
gravação (disco cheio, permissão) fica em
`ultimo_erro_persistencia` e não derruba o registro nem o servidor.
Sem persistência configurada, o comportamento é o de antes, só em
memória. Validado localmente com 25 verificações (sem persistência
intacto, salva no registro com permissão 0600, reinício com trava de
uuid e de chave, vencido offline mas travado, mescla preservando
vínculo não retornado, erro de disco sem derrubar, varredura limpando
presença e mantendo o vínculo, corrompido intacto com aviso).

## Assinatura do vínculo pela raiz

Arquivo: `vd_servidor_assinatura.py` (um arquivo só, sem dependências),
escrito do zero a partir da ESPEC-02 §6. A raiz do servidor assina o
vínculo ID + uuid + chave pública de cada aparelho: a mensagem
canônica é texto determinístico (versão, um campo por linha, com
emitido em e expira em), e assinar/verificar são funções injetáveis —
em produção entram a chave da raiz e a verificação Ed25519 da
fundação; sem injetar, falha fechada. Prazo obrigatório (padrão
7 dias, teto 30), vínculo vencido, no futuro, adulterado em qualquer
campo ou com id diferente do esperado é recusado com motivo simples.
`impressao_curta()` dá 12 caracteres pra conferir por telefone.
Validado localmente com 15 verificações antes de subir.

**Ligação no servidor principal (feita):** `ServidorEncontro` aceita
`assinatura=` (um `AssinaturaVinculo` pronto ou dublê com `emitir()`)
ou `assinar=`/`verificar=` (monta um a partir das funções da raiz).
No `registrar` com resultado ok, a resposta ganha `vinculo_assinado`
com o vínculo emitido; registro recusado não emite nada. Sem
assinador, a resposta é a de antes, sem o campo. Falha ao assinar
não derruba o registro: fica em `ultimo_erro_assinatura` e o campo
não sai. Validado localmente com 16 verificações (sem assinador
intacto, emissão verificável, adulterado recusado, re-registro
renova, recusado sem vínculo, assinador que falha sem derrubar).
**Ligação no cliente (feita):** a chave pública da raiz vai embutida no cliente em `recriacao/transporte/vd_raiz_cliente.py` (`RaizCliente`): confere o vínculo recebido contra a raiz antes de confiar, falha fechada sem raiz embutida ou sem verificador, e expõe `conferir_bytes()` no contrato do aperto de mão do transporte. 21 verificações locais passaram.

## Fonte de captura real da bomba de quadros

Arquivo: `vd_servidor_fonte.py` (um arquivo só, sem dependências),
escrito do zero a partir da ESPEC-03 §3/§6. Liga um backend de captura
de verdade na `BombaQuadros`, que só aceitava fonte injetável: fábricas
ordenadas e injetáveis (a primeira que abrir vale, nome no resumo;
todas falhando levanta `ErroFonte` com os motivos por nome), fábrica
padrão pro backend GDI real (`vd_captura_windows.CapturaGDIWindows`,
import tardio; o backend DXGI entra antes dele pela mesma fábrica, como
nas referências atuais em que DXGI é o caminho rápido e GDI a queda),
recorte opcional de monitor/região cortado na borda respeitando o
stride, validação do quadro antes de entregar (inválido conta e
levanta, pra bomba contar `captura_falhou`) e `fechar()` idempotente
com gerenciador de contexto. Validado localmente com 17 verificações
antes de subir, incluindo interoperação com a bomba, o detector de
mudanças e a captura simulada reais; a prova com tela de verdade fica
pra máquina Windows do prestador. Backend DXGI FEITO atras da mesma
fabrica: `recriacao/captura/vd_captura_dxgi_windows.py`, e a fabrica
padrao agora tenta DXGI antes do GDI; politica validada localmente
com api falsa (21 verificacoes), camada COM real pendente de prova
no Windows. Falta: libvpx/FFmpeg atrás da fábrica do codificador.

## Transporte UDP do relé

Arquivo: `vd_servidor_rele_udp.py` (um arquivo só, sem
dependências), escrito do zero a partir desta pendência e da
ESPEC-02. `ServidorReleUdp(rele, transporte=...)` é a volta por
datagrama em torno do mesmo `ServidorRele`, sem regra duplicada: no
desenho original o relé é TCP (21117) e o UDP 21116 é do encontro,
então esta volta é uma extensão da recriação. Um datagrama carrega
uma mensagem JSON: `apresentar` amarra a origem (IP, porta) ao lado
da sessão e anexa o transporte (outra origem tentando o mesmo
aparelho é recusada, não sequestra), `dados` com `dados_b64` só vale
da origem amarrada e o pacote opaco sai como datagrama pro outro
lado pelos contadores do núcleo, e `sair` encerra pros dois.
Datagrama inválido, acima do teto ou com campo de segredo é contado
e descartado sem derrubar os outros. Transporte de datagramas
injetável; o padrão `SoqueteUdpReal` usa soquete UDP de verdade.
Validado localmente com 13 verificações sobre o `ServidorRele`
real (apresentação dos dois lados, pacote intacto de A pra B,
sequestro recusado, sair encerrando); prova com UDP de verdade
fica pra máquina do prestador (UDP bloqueado neste ambiente).

## Qualidade adaptativa (QoS)

Arquivo: `vd_servidor_qos.py` (um arquivo só, sem dependências),
escrito do zero a partir da ESPEC-03 §7. É o controlador que faltava
entre a sonda de atraso e o codificador: o `vd_servidor_ritmo` só
olhava o tempo local de cada passo, e ninguém transformava atraso de
rede em taxa de bits e FPS. `ControladorQos` guarda os espectadores
por monitor com o atraso de cada um, começa em 15 FPS (alvo padrão
30, faixa 1 a 120), aplica os níveis melhor/equilibrada/rápida como
multiplicador 1,5/0,67/0,5 sobre uma taxa base que escala com a
resolução (tela muito grande usa menos bits por pixel) e adapta em
ciclos de cerca de 3 s: atraso abaixo de 150 ms sobe aos poucos,
congestionamento confirmado por amostras ruins seguidas cai primeiro
a taxa e depois o FPS (com guarda de restauração antes de voltar a
subir) e sonda sem resposta por mais de 2 s corta o FPS pela metade
a cada ciclo. Com vários espectadores vale o pior caso, e FPS
personalizado ou qualidade fixa de um espectador têm precedência
sobre a adaptação automática dele. Validado localmente com 25
verificações antes de subir. A ligação de `parametros()` no
ritmo e no codificador mora na seção seguinte (quem sonda já
existe: o test_delay da sessão).

## Ligação do QoS (ritmo e codificador)

Arquivo: `vd_servidor_qos_ligacao.py` (um arquivo só, sem
dependências), escrito do zero a partir da ESPEC-03 §7 e da
pendência acima. `LigacaoQos` fecha o circuito: `registrar_atraso()`
alimenta a sonda com o atraso do test_delay, `aplicar()` avalia o
controlador e empurra o FPS pro `RitmoQuadros` (alvo e atual,
travados na faixa 1 a 60 que o ritmo aceita, com ajuste contado no
resumo) e a taxa de bits pro codificador somente quando ele expõe
`definir_taxa()` ou `definir_parametros()` — desde o ciclo de
20/12/2026 20:42 o `CodificadorServidor` expõe os dois (seção
seguinte), então a taxa é aplicada de verdade; um codificador sem
esse destino segue registrado como pendente no resumo, nunca
aplicado em silêncio. Destino
que levanta exceção conta como falha sem derrubar a ligação, e nome
de espectador com cara de segredo é recusado. Validado localmente
com 10 verificações sobre controlador, ritmo e codificador reais
(FPS inicial 15 aplicado, subida com atraso bom até o alvo, taxa
aplicada em destino real e pendência honesta sem destino).

## Taxa do QoS no codificador

Arquivos: `vd_servidor_codificador.py` e `vd_servidor_codec_real.py`,
escritos do zero a partir da ESPEC-03 §7. O `CodificadorServidor`
ganhou o destino que a ligação do QoS procurava: `definir_taxa(taxa_bps)`
(faixa 256 mil a 50 milhoes de bits/s) e `definir_parametros()` na
forma dict guardam a taxa, contam o ajuste (valor repetido nao conta)
e repassam pro backend aberto por `definir_taxa_bps()`; sem backend
aberto, a taxa vale na abertura do proximo. Na `FabricaCodecReal`, o
backend repassa pra fabrica, que guarda a taxa em kbps arredondando
pra cima (nunca abaixo do alvo do QoS) e o comando do FFmpeg seguinte
ja sai com o `-b:v` novo. Validado localmente com 22 verificacoes,
incluindo a ligacao real aplicando a taxa (nada mais pendente) e o
comando do FFmpeg mudando de 4000k pra 1501k. Falta so a prova com
FFmpeg de verdade na maquina do prestador.

## Atalho de mesma rede (FetchLocalAddr/LocalAddr)

Arquivo: `vd_servidor_rede_local.py` (um arquivo só, sem
dependências), escrito do zero a partir da ESPEC-02 §4.2 passo 6.
`AtalhoMesmaRede` guarda os pedidos de endereço local: detecção pelo
IP público observado pelo servidor nas duas conexões de sinalização
(o mesmo IP nos dois lados = mesmo NAT/casa; sem observação, sem
atalho), pedido com identificador e prazo curto (padrão 15 s) e
resposta validada — pedido vivo do par, identificador conferindo e
endereço em rede local de verdade (lista explícita RFC 1918,
127/8, 169.254/16 e locais v6; a lista é explícita porque o
`is_private` da biblioteca também aceita faixas de documentação,
que não são LAN). Campo com cara de segredo recusa sem consumir o
pedido, e o `resumo()` só tem contadores. No `ServidorEncontro`, o
`pedir_furo` na mesma rede manda `pedir_endereco_local` ao alvo (se
o canal cair nesse envio, esquece o pedido e cai pro furo normal) e
o tipo `endereco_local` fecha o atalho entregando o `furo_resposta`
ao controlador. Validado localmente com 19 verificações, incluindo
o fluxo completo por TCP real em localhost; a prova com dois
aparelhos na mesma LAN de verdade fica pra rede do prestador.

## Trava do relé nomeado (ofertas do mediador)

Arquivo: `vd_servidor_rele_oferta.py` (um arquivo só, sem dependências), escrito do zero a partir da ESPEC-02 §4.4. `OfertasRele` guarda em memória os relés que o próprio mediador ofereceu, cada um com o instante da oferta e janela de validade (padrão 300 s, faixa 10 a 3600): `oferecer()` normaliza o endereço pra "host:porta" (texto, [ipv6]:porta ou dict ip/host + porta; host estranho e porta fora de 1..65535 recusados, campo com cara de segredo recusado), `validar()` só aceita oferta viva (vencida sai da lista e recusa como `oferta_expirada`), `atuais()` devolve as ofertas vivas pra sugerir, `esquecer()` tira um relé e `resumo()` só tem contadores, sem endereço. No `ServidorEncontro`, a montagem injeta `ofertas_rele=` ou oferece direto com `rele_sugerido=`; o `relay_criar` com campo `rele` valida antes de gerar o código e o relé conferido acompanha o pareamento pros dois lados. Validado localmente com 26 verificações, incluindo o fluxo completo por TCP real em localhost (oferecido aceito, não oferecido recusado sem código, pareado com o relé nos dois lados e regressão do pedido sem relé nomeado).

## Prova de posse pra anexar ao relé

Arquivo: `vd_servidor_rele_prova.py` (um arquivo só, biblioteca
padrão), escrito do zero a partir da ESPEC-02 §4.4 e da auditoria do
núcleo do relé: a apresentação ao `ServidorReleTcp` era só
`{"sessao", "aparelho"}` e `ServidorRele.anexar` trocava em silêncio
o transporte de um lado já ligado — quem soubesse o código da sessão
podia anexar como um dos lados e derrubar o legítimo. `GuardaRele`
fecha isso sem mudar o núcleo: `registrar(sessao, lado_a, lado_b)`
registra no núcleo e emite uma prova aleatória por lado (a guarda
guarda só o sha256; a prova em claro sai uma vez, pra distribuição
pela sinalização cifrada), `anexar(sessao, aparelho, prova,
transporte)` só delega ao núcleo com a prova certa daquele lado
(comparação em tempo constante) — prova errada, de outro lado,
vencida (padrão 120 s) ou sessão desconhecida recusam ANTES de tocar
no núcleo, então o transporte legítimo nunca cai numa tentativa.
Reconexão do mesmo lado pede a prova de novo; `reemitir()` troca a
prova de um lado matando a antiga; `visao()` só traz contadores e a
impressão curta do resumo. Validado localmente com 24 verificações,
incluindo sequestro recusado com o legítimo intacto e repasse
seguindo, troca com prova, reemissão e vencimento. A ligação da
guarda nas voltas e no pareamento foi feita depois, no integrador
abaixo.

## Teste de NAT sob a troca Kx (21115)

Arquivo: `vd_servidor_nat_canal.py` (biblioteca padrão), escrito do
zero a partir da ESPEC-02 §3.4, §4.1 passo 3 e §5.1 e da auditoria do
núcleo: o `TesteNatServidor` aceitava o pedido como dict em claro,
sem a fronteira da troca de chaves — numa conexão do handler de
21115, pedido e resposta (endereço público observado + classificação)
viajariam em claro mesmo com o servidor oferecendo cifragem.
`GuardaNatCanal(teste_nat, assinar=...)` fecha isso sem mudar o
núcleo: cada `nova_conexao()` abre com `parametros()` (kx_parametros
assinados de `vd_encontro_canal`), só aceita `kx_troca` em claro e
daí em diante só atende pedido dentro do envelope lacrado de
`vd_encontro_canal_volta`, com a resposta lacrada pelo mesmo canal.
Pedido em claro antes ou depois da troca, envelope
adulterado/repetido/fora de ordem e parâmetros repetidos recusam
com motivo simples e nada chega ao núcleo. Sem `assinar`, não há
cifragem pra oferecer: `oferece_cifragem` é False, `parametros()`
falha fechado e a conexão atende em claro pelo núcleo, sem fingir
proteção. O público continua sendo sempre o `endereco_observado`
passado pelo handler, nunca o declarado. Validado localmente com
21 verificações, incluindo troca completa dos dois lados,
classificação lacrada, replay/adulteração recusados e regressão do
modo claro. Falta o handler principal de 21115 criar uma conexão da
guarda por conexão de rede — registrado como pendência, sem fingir
ligação; prova com NAT e chave real fica pra máquina do prestador.

## Prova de posse ligada nas voltas do relé (integrador)

Arquivo: `vd_servidor_rele_integracao.py` (biblioteca padrão),
escrito do zero a partir da ESPEC-02 §4.4 e da pendência acima: a
guarda existia, mas a volta TCP e a volta UDP seguiam chamando
`anexar` do núcleo sem prova, e o pareamento registrava sem emitir
prova. `PareamentoComProvas` apresenta o código ao encontro e, só
no pareamento de verdade, registra pela guarda; `mensagem_para()`
separa a entrega — cada lado só recebe a própria prova, pela
sinalização cifrada. `ServidorReleTcpGuardado` exige
{"sessao", "aparelho", "prova"} na apresentação TCP e
`ServidorReleUdpGuardado` exige o campo `prova` no `apresentar`
UDP; sem a prova certa daquele lado, nada toca no núcleo e o
transporte legítimo segue intacto. O fim da sessão nas duas voltas
apaga as provas da guarda. Validado localmente com 24
verificações, incluindo pareamento com provas separadas por lado,
sequestro TCP/UDP recusado com o legítimo repassando, repasse nos
dois sentidos e provas apagadas no fim. Falta só a prova com dois
aparelhos de verdade na rede do prestador.

## Distribuição das provas do relé pela sinalização

Arquivo: `vd_servidor_rele_sinalizacao.py` (biblioteca padrão),
escrito do zero a partir da ESPEC-02 §4.4 e da pendência das rodadas
das 21:02 e 21:22: a guarda emitia as provas e as voltas guardadas
já as exigiam, mas a sinalização não distribuía prova nenhuma — o
`relay_entrar` do encontro montava os dois `relay_pareado` sem
`prova_rele`, e o `PareamentoComProvas` do integrador não era
chamado por caminho de sinalização nenhum (e, quando chamado,
avisava o criador antes de existir prova). `DistribuidorProvasRele`
é o adaptador da guarda no contrato que o encontro espera, e
`ligar(encontro, guarda)` o instala no núcleo
(`distribuidor_rele=` na montagem ou `definir_distribuidor_rele()`).
Com ele ligado, o `relay_entrar` registra o pareamento pela guarda
ANTES de avisar qualquer lado e cada `relay_pareado` leva só a
prova daquele lado em `prova_rele` — a do criador sai pelo escritor
dele (com o canal cifrado do encontro configurado, dentro do
envelope lacrado) e a do segundo volta na resposta dele; a prova de
um lado nunca aparece na mensagem do outro. Falha do registro falha
o pareamento fechado: os dois lados recebem `relay_resposta` com
`rele_prova_indisponivel`, nenhum pareado sai e o motivo fica em
`ultimo_erro_distribuicao_rele`. Sem distribuidor, o pareamento
segue como antes, sem prova. Com o distribuidor ligado, não use
também o `PareamentoComProvas.entrar` sobre o mesmo encontro (ele
registraria a sessão de novo). Validado localmente com 29
verificações, incluindo cada lado recebendo só a própria prova, a
prova conferindo com o resumo guardado pela guarda, as provas
distribuídas anexando os dois lados na guarda (e a trocada
recusada), a falha fechada pros dois lados e a regressão do
pareamento sem distribuidor. Falta só a prova com dois aparelhos
de verdade na rede do prestador.

## Volta de rede do teste de NAT (21115)

Arquivo: `vd_servidor_nat_rede.py` (biblioteca padrão), escrito do
zero a partir da ESPEC-02 §3.4, §4.1 passo 1 e §5.1 e da pendência
da guarda acima: a `GuardaNatCanal` existia, mas ninguém a ligava
na rede — o servidor principal só ouvia a 21116 e não havia
listener na 21115. `ServidorNatTcp` é essa volta: a cada conexão
TCP aceita, pede uma conexão nova à guarda (`nova_conexao()`, canal
efêmero por conexão, nunca compartilhado), envia o `kx_parametros`
daquela conexão quando há cifragem, entrega cada linha JSON a
`conexao.receber(mensagem, peername)` — o público é sempre o
observado nesta conexão — e devolve a resposta como linha JSON.
Linha inválida devolve erro `json_invalido` sem derrubar, `sair`
encerra, leitura parada além do prazo (padrão 30 s) encerra só
aquela conexão e o fim dela apaga o canal. Sem chave configurada, a
volta roda em claro honesto. Validado localmente com 15
verificações sobre TCP real em localhost, incluindo troca Kx
completa com o canal real dos dois lados, resposta lacrada com o
público observado, claro após a troca recusado e replay de envelope
de outra conexão recusado. Pendente de prova na máquina do
Leozera: dois aparelhos de verdade medindo o NAT pela 21115.

## Clipboard da sessão ligado nos dois núcleos

Arquivos: `vd_servidor_sessao.py` e `vd_cliente_sessao.py`
(biblioteca padrão), escritos do zero a partir da ESPEC-03 §5 e da
auditoria desta rodada: o `SincronizadorClipboard` da captura
existia isolado, mas os núcleos de sessão não passavam por ele — o
servidor aceitava o tipo `clipboard` só com a permissão (sem exigir
o serviço assinado), entregava o conteúdo cru ao callback sem
validação nem anti-eco, e o cliente nem tratava clipboard vindo do
host (caía em `tipo_desconhecido`): o sentido host -> controlador
não existia e a lista de arquivos nunca era esvaziada no fim.

A ligação é por injeção, no padrão das outras frentes:
`ServidorSessao(..., fabrica_clipboard=lambda sessao:
SincronizadorClipboard(backend=..., dono="host"))` e
`ConfigCliente(..., fabrica_clipboard=lambda cliente:
SincronizadorClipboard(backend=..., dono="controlador"))`. Com a
fábrica ligada, os tipos `clipboard`, `clipboard_multi`,
`clipboard_arquivos` e `clipboard_arquivos_limpar` só valem com a
permissão de clipboard E o serviço de clipboard assinado, e passam
pelo sincronizador (validação de conteúdo, marcador de dono
anti-eco, lista de arquivos) antes de tocar no clipboard local; o
sentido de saída de cada lado sai por `observar_clipboard()` /
`anunciar_arquivos_clipboard()` (no servidor, chamadas locais do
operador, como `aprovar()`), e o fim da sessão — dos dois lados —
emite `clipboard_arquivos_limpar` pro par. Sem a fábrica, o
comportamento antigo fica intacto: no servidor, só o tipo
`clipboard` simples pelo callback `ao_receber_clipboard` (os
demais tipos recusam com `clipboard_indisponivel`); no cliente,
clipboard do host recusa com `clipboard_indisponivel`. Validado
localmente com 32 verificações, incluindo os dois sentidos de
ponta a ponta entre os núcleos reais com o sincronizador e os
backends em memória reais, anti-eco nos dois lados, conteúdo com
cara de segredo recusado, limpeza da lista no fim pelos dois
lados e regressão sem fábrica, de quadro e de test_delay. Falta
só a prova com o clipboard de verdade do sistema na máquina do
prestador.

## Transferência de arquivos ligada nos dois núcleos

Rodada de engenharia reversa (ESPEC-03 §6): o motor de trabalhos
(`recriacao/transporte/vd_arquivos.py`, GerenciadorArquivos) existia
pronto, mas a própria docstring dele dizia que quem transporta as
mensagens é a sessão — e nenhum núcleo transportava: aqui o tipo
simples `arquivo` só conferia a permissão e devolvia `arquivo_ok`
descartando o conteúdo, e os quatro tipos da transferência
(`arquivo_inicio`, `arquivo_bloco`, `arquivo_confirmacao`,
`arquivo_cancelar`) caíam em `tipo_desconhecido`; no cliente, um
`arquivo_inicio` vindo do host era registrado como erro de tipo
desconhecido, então o sentido host -> controlador nem existia.

Agora os dois núcleos falam com o gerenciador por fábrica injetável,
na mesma régua do clipboard:

- `ServidorSessao(..., fabrica_arquivos=...)` e
  `ConfigCliente(..., fabrica_arquivos=...)`: a fábrica recebe a
  sessão/cliente e devolve o GerenciadorArquivos daquele lado
  (leitor/escritor/parcial são de quem monta a fábrica);
- os quatro tipos só valem com a permissão `arquivo` E o serviço
  `arquivo` assinado; início e bloco passam pelo gerenciador e a
  confirmação dele volta pelo fio; confirmação e cancelamento do
  par são aplicados sem resposta;
- o sentido de saída de cada lado é chamada local:
  `iniciar_envio_arquivo(tid, caminho, tamanho, resumo=None)`,
  `proximo_bloco_arquivo(tid)` e `cancelar_arquivo(tid)`;
- sem a fábrica, os quatro tipos recebem `arquivos_indisponivel`
  aqui e `arquivos_indisponivel` registrado no cliente; o tipo
  simples `arquivo` segue como antes (permissão + `arquivo_ok`).

Validado localmente com 26 verificações usando os núcleos reais e
o gerenciador real com disco em memória: login completo, upload e
download de ponta a ponta com o resumo conferido no destino,
retomada de parcial alinhado ao bloco, bloco fora de ordem com
confirmação de retomada, cancelamento no meio com bloco seguinte
recusado, sem permissão, sem assinatura, sem fábrica, segredo
recusado e regressão de test_delay. Falta só a prova com disco e
rede de verdade na máquina do prestador.

## Áudio da sessão ligado nos dois núcleos

Rodada de engenharia reversa (ESPEC-03 §3 e §8): o áudio viaja em
serviço próprio, separado do vídeo, em pacotes curtos com sequência
própria — mas nenhum núcleo transportava pacote nenhum: este
servidor só distribuía quadros de vídeo (`publicar_quadro`) e o
cliente nem despachava o tipo `audio` pro `TocadorAudioCliente`,
que existia pronto e isolado no cliente. O som do host não tinha
caminho até o controlador.

Agora o servidor distribui o áudio na mesma régua do vídeo:

- `publicar_audio(pacote)` entrega só pras sessões ativas com a
  permissão de áudio E o serviço de áudio assinado; pacote sem a
  forma mínima do fio (sequência inteira não negativa e
  `dados_hex` presente) não sai pra ninguém;
- a mensagem que sai leva só os campos do fio (`codec`, `taxa`,
  `canais`, `sequencia`, `dados_hex`): campo estranho, inclusive
  com cara de segredo, não viaja;
- cada sessão conta os pacotes em `pacotes_audio_recebidos`; a
  forma completa do pacote (codec, taxa, canais, teto) quem
  confere é o tocador do controlador.

## Captura de áudio do host ligada no servidor de sessão

Rodada de engenharia reversa (ESPEC-03 §3 e §8): a distribuição de
áudio existia (`publicar_audio`), mas nenhum módulo do host produzia
o pacote — não havia captura, codificação, sequência nem validação
do lado controlado; o pacote nascia pronto em quem chamasse
`publicar_audio()`. O produtor que faltava é
`vd_servidor_audio.py`:

- `CapturaAudioHost(fonte=..., codec=..., fabrica_codec=...)`: a
  fonte injetável devolve taxa, canais e PCM int16 por passo; o
  codec sai da fábrica injetável (OPUS sem fábrica falha fechado —
  a libopus de verdade entra atrás dela na máquina do prestador) e
  o CRU embutido (cabeçalho taxa/canais + PCM) é o mesmo formato que
  o backend cru do tocador do cliente decodifica;
- valida nos limites do consumidor (taxas da lista, 1 ou 2 canais,
  PCM alinhado, pacote até 64 KiB, campo com cara de segredo
  recusado), quadro vazio não vira pacote, a sequência só avança
  quando um pacote sai e troca de formato no meio da sessão é
  recusada; fonte ou backend que explode é contado em `resumo()`
  e o passo devolve None sem derrubar o laço;
- `ServidorSessao(..., fabrica_audio=...)` cria a captura uma vez
  por sessão; `Sessao.passo_audio()` (chamada local do laço do
  host) só entrega com a sessão ativa, a permissão de áudio e o
  serviço de áudio assinado, pelo mesmo `receber_audio()` de
  `publicar_audio()`; encerrar a sessão fecha a captura.
  `ServidorSessao.passo_audio()` soma as mensagens de todas as
  sessões; sem a fábrica, devolve 0 e `publicar_audio()` segue
  como antes.

Validado localmente com 27 verificações (unidade do produtor,
interoperação CRU com o tocador real do cliente e áudio de ponta a
ponta entre os núcleos reais da sessão). Falta só a prova com a
captura de som de verdade (fonte de cada plataforma e libopus) na
máquina do prestador.

## Cursor da sessão ligado nos dois núcleos

Rodada de engenharia reversa (ESPEC-03 §3, §4 e §8): o cursor viaja
em mensagens separadas do vídeo (forma e posição), mas nenhum
núcleo transportava: a `CapturaCursorHost` da captura produzia
`cursor_forma`/`cursor_usar`/`cursor_posicao`/`cursor_visivel`
sem consumidor na sessão, e o cliente nem despachava esses tipos
pro `CursorRemoto`, que existia pronto e isolado.

Agora o servidor emite o cursor por fábrica injetável:

- `ServidorSessao(..., fabrica_cursor=...)` cria a captura uma vez
  por sessão; `Sessao.passo_cursor()` (chamada local do laço do
  host) só emite com a sessão ativa e o serviço de cursor
  assinado — o cursor não tem permissão própria na grade, quem o
  liga é a assinatura do serviço; `ServidorSessao.passo_cursor()`
  soma as mensagens de todas as sessões;
- cada sessão conta o que saiu em `mensagens_cursor_enviadas`;
- sem a fábrica, `passo_cursor()` devolve [] e nada sai;
- na troca de monitor aceita, a sessão pede o reenvio da posição
  ao produtor (`CapturaCursorHost.reenviar_posicao()`, ESPEC-03
  §8): o próximo `passo_cursor()` reenvia a posição já no
  referencial do monitor novo, mesmo com o cursor parado; sem
  produtor ou sem o método, nada é fingido. Validado com 23
  verificações locais junto da captura e do cliente reais
  (rodada de 21/12/2026 03:02).

Validado localmente com 22 verificações junto do cliente de sessão
real (ver README do cliente). Falta só a prova com a captura do
cursor de verdade (fonte de cada plataforma) na máquina do
prestador.

## Entrada da sessão ligada no núcleo do servidor

Rodada de engenharia reversa (ESPEC-03 §4): a entrada chegava ao
servidor só como permissão de teclado conferida e a mensagem crua
entregue ao callback `ao_receber_entrada` — o `ServicoEntrada` da
captura, que sincroniza modificadores/travas, vigia tecla presa e
solta tudo no fim, não tinha consumidor na sessão, e nem o serviço
de entrada assinado era exigido.

Agora o servidor injeta por fábrica injetável:

- `ServidorSessao(..., fabrica_entrada=...)` cria o adaptador
  `EntradaSessao` (captura) uma vez por sessão; o tipo `entrada`
  só vale com a permissão de teclado E o serviço de entrada
  assinado, e passa pelo adaptador (forma do fio validada, campo
  com cara de segredo recusado) até o `ServicoEntrada`;
- tirar o teclado da grade na sessão ativa solta as teclas
  apertadas na hora; cancelar a assinatura de entrada ou encerrar
  a sessão solta tudo que estava apertado;
- cada sessão conta os eventos aplicados em
  `eventos_entrada_aplicados`;
- sem a fábrica, vale o comportamento antigo: só a permissão e o
  callback `ao_receber_entrada`.

Validado localmente com 32 verificações junto do cliente de sessão
e do serviço de entrada reais (ver README do cliente). Falta só a
prova com injeção de verdade (SendInput e demais backends) na
máquina do prestador.

## Terminal da sessão ligado nos dois núcleos

Rodada de engenharia reversa (ESPEC-01 §3.2 e ESPEC-02,
TerminalAction/TerminalResponse com abrir, redimensionar, dados e
fechar): o serviço `terminal` estava na grade de serviços das
sessões, mas nenhum núcleo tratava mensagem de terminal — não
existia motor de terminal em lado nenhum da recriação. A
especificação do contrato (identificador, teto de 4 terminais por
sessão, faixas de linhas/colunas, teto de dados, saída drenada por
passo e fechamento ao perder permissão/assinatura/sessão) foi
aprofundada na docstring do módulo novo, a partir das ações da
ESPEC-02.

Agora o servidor roda terminal por fábrica injetável:

- novo `vd_servidor_terminal.py`: `GerenciadorTerminais` sobre um
  backend de processo injetável (criar/escrever/ler_saida/
  redimensionar/fechar) e o `TerminalSimulado` de referência (casco
  em memória que ecoa, entende "eco" e encerra com "sair");
- `ServidorSessao(..., fabrica_terminal=...)` cria o gerenciador
  uma vez por sessão; os tipos `terminal_abrir`, `terminal_dados`,
  `terminal_redimensionar` e `terminal_fechar` só valem com a
  permissão de terminal E o serviço de terminal assinado, e campo
  com cara de segredo é recusado antes de tocar no processo;
- a saída do processo sai por `Sessao.passo_terminal()` (chamada
  local do laço do host), e `ServidorSessao.passo_terminal()` soma
  as mensagens de todas as sessões; processo que encerra sozinho
  vira `terminal_fechado` com motivo `processo_encerrou` no passo;
- tirar a permissão de terminal, cancelar a assinatura do serviço
  ou encerrar a sessão fecha todos os terminais da sessão na hora;
- sem a fábrica, os quatro tipos recebem `terminal_indisponivel`.

Validado localmente com 27 verificações junto do cliente de sessão
real (ver README do cliente). Falta só a prova com o
pseudo-terminal de verdade de cada plataforma na máquina do
prestador.

## Chat da sessão ligado nos dois núcleos

Rodada de engenharia reversa (ESPEC-01 e ESPEC-05 §3.15): o chat
é parte da API de sessão e do gerenciador de conexões, por sessão,
com contador de mensagens não lidas — mas nenhum núcleo tratava
mensagem de chat: o tipo `chat` caía em `tipo_desconhecido` dos
dois lados, e a conversa da interface (passo 8) não tinha núcleo.

Agora o servidor guarda a conversa por fábrica injetável:

- novo `vd_servidor_chat.py`: `ConversaChat` da sessão (texto
  validado — não vazio depois de aparado, teto de 2000 caracteres;
  campo com cara de segredo recusado antes de guardar; direção
  par/eu por mensagem; não lidas deste lado com `marcar_lidas()`;
  histórico com teto de 500 e descarte contado; `visao()` só com
  contadores);
- `ServidorSessao(..., fabrica_chat=...)` cria a conversa uma vez
  por sessão; o tipo `chat` só vale com o serviço de chat assinado
  (o chat não tem permissão própria na grade, quem o liga é a
  assinatura do serviço) e passa pela conversa;
- o operador do aparelho responde por `Sessao.enviar_chat()`,
  pela mesma régua;
- sem a fábrica, vale o callback `ao_receber_chat`; sem ele
  também, `chat_indisponivel`.

Validado localmente com 23 verificações junto do cliente de sessão
real (ver README do cliente). Falta só a prova com a interface de
verdade ligada na máquina do prestador.

## Ver todos os monitores de uma vez (ESPEC-03 §7/§8)

Feito (ciclo de 21/12/2026 00:02): `trocar_monitor` aceita o índice
especial `"todos"` no `vd_servidor_sessao.py`. A sessão entra no modo
`ver_todos`: `receber_quadro()` distribui quadros de qualquer monitor
anunciado (monitor fora da lista segue recusado) e a resposta
`exibicao_alterada` sai com `monitor.indice == "todos"` e a lista de
monitores. Pedir um índice único sai do modo e volta à distribuição
só daquele monitor. `monitor_atual` fica como referência única
(cursor/gravação) e `visao_cm()` expõe `ver_todos`. Validado com 25
verificações locais junto do cliente real (login completo, quadros
dos dois monitores, monitor não anunciado recusado, volta ao modo
único e regressão de test_delay). Pendente de máquina real: a
interface desenhar os monitores lado a lado na máquina do Leozera.

## Túnel de portas da sessão ligado nos dois núcleos

Feito (ciclo de 21/12/2026 00:12): o serviço `tunel` entrou em
`SERVICOS` dos dois núcleos e ganhou motor próprio,
`vd_servidor_tunel.py` — `GerenciadorTuneis` sobre um backend de
conexão injetável (`conectar(destino_host, destino_porta)`), com a
`ConexaoSimulada` (eco em memória) de referência. O
`ServidorSessao` aceita `fabrica_tunel=`; os tipos `tunel_abrir`,
`tunel_dados` e `tunel_fechar` só valem com a permissão `tunel` E o
serviço assinado, e passam pelo gerenciador (canal curto validado,
destino sem espaços com porta de 1 a 65535, teto de 8 canais por
sessão, dados em hexadecimal de até 16384 bytes por mensagem,
campo de segredo recusado antes de tocar na rede). A saída das
conexões é drenada por `Sessao.passo_tunel()` /
`ServidorSessao.passo_tunel()` (`tunel_dados` pelo que chegou e
`tunel_fechado` com motivo `destino_encerrou` pelo que fechou
sozinho). Tirar a permissão, cancelar a assinatura ou encerrar a
sessão fecha todos os canais na hora. Sem a fábrica, os três tipos
recebem `tunel_indisponivel`. Validado com 27 verificações locais
junto do cliente real. Pendente de máquina real: o backend de
soquete TCP de verdade pros destinos na rede do Leozera.

## Bloqueio da entrada local ligado nos dois núcleos

Feito (ciclo de 21/12/2026 00:22): a permissão `bloquear_entrada`,
que existia na grade sem consumidor nenhum, ganhou motor próprio,
`vd_servidor_bloqueio.py` — `BloqueioEntradaHost` sobre um backend
injetável `definir(bloqueado)`, com o `BackendBloqueioSimulado`
(guarda o estado em memória; o bloqueio real, BlockInput no
Windows, é prova de máquina real) de referência. O `ServidorSessao`
aceita `fabrica_bloqueio=`; o tipo `bloquear_entrada` só vale com a
permissão `bloquear_entrada` e passa pelo motor (booleano de
verdade validado, campo com cara de segredo recusado, backend que
não confirma não muda o estado), e a resposta `bloqueio_entrada`
sai sempre com o estado real. Tirar a permissão da grade ou
encerrar a sessão desbloqueia na hora, e o operador desbloqueia
localmente por `Sessao.desbloquear_bloqueio_local()`. Sem a
fábrica, o tipo recebe `bloqueio_indisponivel`. `visao_cm()` expõe
`entrada_bloqueada`. Validado com 30 verificações locais junto do
cliente real. Pendente de máquina real: o backend de plataforma
que trava teclado e mouse de verdade na máquina do Leozera.

## Troca de lado ligada nos dois núcleos

Feito (ciclo de 21/12/2026 06:32): o item 14 do menu de ações
(ESPEC-05 §3.7, "Trocar de lado"), que não tinha tipo nenhum nos
dois núcleos, ganhou motor próprio, `vd_servidor_troca_lado.py` —
`TrocaLadoHost`, que só aceita com TODAS as condições da
especificação juntas: confirmação literal `True`, versão do par
inteira e >= `VERSAO_MINIMA_TROCA` (1) e uma única sessão ativa
daquele par (a contagem vem do núcleo, pelas sessões do mesmo
endereço no servidor); campo com cara de segredo recusa e troca
já aceita não aceita de novo. O `ServidorSessao` aceita
`fabrica_troca_lado=`; o tipo `trocar_lado` só vale com a
permissão `teclado`. Aceita, o núcleo emite a confirmação e
encerra a sessão com o motivo `troca_lado` — os papéis reabrem
invertidos numa sessão nova. Sem a fábrica, o tipo recebe
`troca_lado_indisponivel`. `visao_cm()` expõe
`troca_lado_aceita`. Validado com 29 verificações locais junto
do cliente real. Pendente de máquina real: reabrir os papéis
invertidos no programa de verdade, na máquina do Leozera.

## Modo privacidade ligado nos dois núcleos

Feito (ciclo de 21/12/2026 00:32): a permissão `privacidade`, que
existia na grade sem consumidor nenhum, ganhou motor próprio,
`vd_servidor_privacidade.py` — `PrivacidadeHost` sobre um backend
injetável `definir(ativa)` que também declara `suportado`, com o
`BackendPrivacidadeSimulado` (guarda o estado em memória; cobrir a
tela local de verdade é prova de máquina real) de referência. Com o
modo ligado, quem está na frente do aparelho vê só a tela preta; o
vídeo remoto do prestador continua normal. O `ServidorSessao`
aceita `fabrica_privacidade=`; o tipo `privacidade` só vale com a
permissão `privacidade` e passa pelo motor (booleano de verdade
validado, campo com cara de segredo recusado, plataforma sem
implementação suportada recusa ligar, backend que não confirma não
muda o estado), e a resposta `privacidade_estado` sai sempre com o
estado real e o suporte. Tirar a permissão da grade ou encerrar a
sessão desliga o modo na hora, e o operador desliga localmente por
`Sessao.desativar_privacidade_local()`. Sem a fábrica, o tipo
recebe `privacidade_indisponivel`. `visao_cm()` expõe
`privacidade_ativa`. Validado com 42 verificações locais junto do
cliente real. Pendente de máquina real: o backend de plataforma
que cobre a tela local de verdade na máquina do Leozera.

## Câmera como fonte de vídeo ligada nos dois núcleos

Feito (ciclo de 21/12/2026 00:42): a ESPEC-03 §1/§2 diz que o
mesmo serviço de vídeo aceita câmera como fonte ("sessão de
câmera"), e a permissão `camera` existia na grade sem consumidor:
nenhum núcleo trocava a fonte, e quadro de câmera não tinha
caminho. A `ConfigSessao` aceita `cameras=` (lista anunciada de
{indice, nome, largura, altura}), devolvida no `par_info` do
login. O tipo `trocar_fonte_video` troca a fonte da sessão:
câmera exige a permissão `camera` e o serviço de vídeo assinado,
e o índice precisa ser de câmera anunciada; campo com cara de
segredo recusa antes de trocar. A resposta
`fonte_video_alterada` sai sempre com a fonte real. Em modo
câmera, `receber_quadro` só aceita quadro com fonte camera do
índice escolhido (quadro de monitor não mistura, e o inverso
também vale). `visao_cm()` expõe `fonte_video` e `camera`.
Validado com 31 verificações locais junto do cliente real.
Pendente de máquina real: captura de câmera de verdade
(biblioteca de câmera por plataforma) na máquina do Leozera.

## Reinício remoto ligado nos dois núcleos

Feito (ciclo de 21/12/2026 01:02): a permissão `reiniciar`, que
existia na grade sem consumidor nenhum, ganhou motor próprio,
`vd_servidor_reinicio.py` — `ReinicioHost` sobre um backend
injetável `reiniciar()` que também declara `suportado`, com o
`BackendReinicioSimulado` (só registra o pedido em memória;
reiniciar o aparelho de verdade é prova de máquina real) de
referência. O `ServidorSessao` aceita `fabrica_reinicio=`; o tipo
`reiniciar` só vale com a permissão `reiniciar` e passa pelo
motor (confirmação literal em booleano True — a confirmação com
aviso da ESPEC-05 §3.7 item 11 —, campo com cara de segredo
recusado, plataforma sem implementação suportada recusa, backend
que não aceita não muda o estado), e a resposta
`reiniciar_estado` só sai depois que o backend aceita. Aceito
uma vez, o reinício não se desfaz: segundo pedido é recusado, e
tirar a permissão ou encerrar a sessão não cancela um reinício
já aceito. Sem a fábrica, o tipo recebe `reinicio_indisponivel`.
`visao_cm()` expõe `reinicio_estado`. Validado com 28
verificações locais junto do cliente real. Pendente de máquina
real: o backend de plataforma que reinicia o aparelho de verdade
na máquina do Leozera.

## Opções de exibição ligadas nos dois núcleos

Feito (ciclo de 21/12/2026 01:12): qualidade, FPS, codec e croma
que o controlador escolhe na sessão (ESPEC-02 §5.2, ESPEC-03 §7)
não tinham tipo nenhum — o pedido caía em tipo_desconhecido e o
ControladorQos nunca recebia a escolha de quem assiste. Motor
próprio, `vd_servidor_opcoes.py` — `OpcoesSessaoHost` sobre um
backend injetável `aplicar(opcoes)` que também declara
`suportado`, com o `BackendOpcoesSimulado` (só registra; aplicar
no encoder de verdade é prova de máquina real) de referência. O
`ServidorSessao` aceita `fabrica_opcoes=`; o tipo `opcoes` passa
pelo motor (qualidade automática/melhor/equilibrada/rápida/
personalizada, FPS inteiro de 1 a 120, codec preferido, croma
I444 só com codec que sustenta, campo desconhecido ou com cara
de segredo recusa o pedido inteiro, backend que não aceita não
muda o estado vigente) e, com o QoS injetado na fábrica, a
escolha entra como espectador: FPS personalizado e qualidade
fixa limitam o codificador único pelo pior caso. A resposta
`opcoes_estado` sai com as opções vigentes e os parâmetros do
QoS. Opções não têm permissão própria na grade — são
preferência de quem assiste; encerrar a sessão tira o
espectador do QoS e volta tudo pro padrão. Sem a fábrica, o
tipo recebe `opcoes_indisponivel`. `visao_cm()` expõe
`opcoes`. Validado com 34 verificações locais junto do cliente
real. Pendente de máquina real: aplicar as opções no encoder
de verdade (FFmpeg/libvpx) na máquina do Leozera.

## Resolução do monitor ligada nos dois núcleos

Feito (ciclo de 21/12/2026 01:22): trocar a resolução de um
monitor do host na sessão (ESPEC-02 §5.2, ESPEC-03 §7/§8) não
tinha tipo nenhum — o pedido caía em tipo_desconhecido nos dois
núcleos. Motor próprio, `vd_servidor_resolucao.py` —
`ResolucaoHost` sobre um backend injetável `aplicar(monitor,
largura, altura)` que também declara `suportado` e os modos
aceitos (`resolucoes`), com o `BackendResolucaoSimulado` (só
registra; trocar o modo de vídeo de verdade é prova de máquina
real) de referência. O `ServidorSessao` aceita
`fabrica_resolucao=`; o tipo `resolucao` só vale com o serviço
de exibição assinado e passa pelo motor (monitor precisa estar
na lista anunciada, largura 320..7680 e altura 200..4320
inteiras, modo fora da lista do backend recusa, campo com cara
de segredo recusa, backend que levanta ou devolve falso não
muda nada). A resposta `resolucao_estado` só sai depois que o
backend aplica, a geometria anunciada do monitor é atualizada
(captura e cursor trabalham no modo novo), o operador restaura
a resolução original por `restaurar_resolucao_local()` e o fim
da sessão tenta restaurar pelo backend. Sem a fábrica, o tipo
recebe `resolucao_indisponivel`. `visao_cm()` expõe
`resolucao`. Validado com 31 verificações locais junto do
cliente real. Pendente de máquina real: backend de plataforma
que troca o modo de vídeo de verdade na máquina do Leozera.

## Recaptura de monitores ligada nos dois núcleos

Feito (ciclo de 21/12/2026 05:12): recapturar o conjunto de
monitores do host no meio da sessão (ESPEC-02 §5.2
`CaptureDisplays`, ESPEC-03 §8) não tinha tipo nenhum — se um
monitor fosse ligado ou desligado no host, o controlador ficava
com a lista da abertura até reconectar. Motor próprio,
`vd_servidor_monitores.py` — `MonitoresHost` sobre um backend
injetável `capturar()` que também declara `suportado`, com o
`BackendMonitoresSimulado` (devolve a lista anunciada; enumerar
os monitores de verdade é prova de máquina real) de referência.
O `ServidorSessao` aceita `fabrica_monitores=`; o tipo
`capturar_monitores` só vale com o serviço de exibição assinado
e passa pelo motor (lista validada: índice único, posição
inteira, largura 320..7680 e altura 200..4320, escala positiva;
campo com cara de segredo recusa; backend que levanta ou
devolve lista inválida não muda nada). A resposta
`monitores_estado` só sai depois que o backend devolve a
lista, e a lista anunciada da sessão acompanha a recaptura
(monitor atual que sumiu volta pro primeiro). Sem a fábrica, o
tipo recebe `monitores_indisponivel`. `visao_cm()` expõe
`monitores_captura`. Validado com 25 verificações locais junto
do cliente real. Pendente de máquina real: backend de
plataforma que enumera os monitores de verdade na máquina do
Leozera.

## Impressora remota ligada nos dois núcleos

Feito (ciclo de 21/12/2026 01:32): a permissão `impressora`,
que existia na grade sem consumidor nenhum (o módulo de extras
`vd_impressora.py` vivia isolado), ganhou motor próprio,
`vd_servidor_impressora.py` — `ImpressoraHost` sobre um backend
injetável que declara `suportado` e as impressoras disponíveis
(`impressoras`), com o `BackendImpressoraSimulado` (só registra
o trabalho em memória; imprimir de verdade é prova de máquina
real) de referência. O `ServidorSessao` aceita
`fabrica_impressora=`; o tipo `imprimir` só vale com a
permissão `impressora` e passa pelo motor (documento é só o
nome do trabalho, formato pdf/texto/imagem/bruto, cópias
inteiras de 1 a 20, impressora pedida precisa estar entre as
disponíveis do backend, campo com cara de segredo ou
desconhecido recusa sem tocar no backend, backend que não
aceita ou não suporta não aceita trabalho nenhum), e a
resposta `impressora_estado` só sai depois que o backend
aceita. Aceito uma vez, o trabalho não se desfaz: tirar a
permissão ou encerrar a sessão não cancela um trabalho já
aceito. Sem a fábrica, o tipo recebe
`impressora_indisponivel`. `visao_cm()` expõe `impressora`
(só suporte, impressoras disponíveis e contadores, sem nome
nem conteúdo de documento). Validado com 51 verificações
locais junto do cliente real. Pendente de máquina real: o
backend que imprime de verdade na máquina do Leozera.

## Pastas do host ligadas nos dois núcleos

Feito (ciclo de 21/12/2026 02:12): a sessão só movia blocos de
arquivo; listar uma pasta do host, remover e renomear um item
(ESPEC-02 §5.2: FileAction/FileResponse com leitura de
diretórios, remoção e renomeação) não tinham tipo nenhum e
cairiam em tipo_desconhecido. Novo `vd_servidor_pastas.py` —
`PastasHost` sobre backend injetável que declara `suportado`,
com o `BackendPastasSimulado` (árvore em memória; disco real é
prova de máquina real). O `ServidorSessao` aceita
`fabrica_pastas=`; os tipos `pasta_listar`, `pasta_remover` e
`pasta_renomear` só valem com a permissão `arquivo` E o serviço
de arquivo assinado: caminho relativo, sem caminho absoluto
nem `..`, remover só com `confirmar` literal True, segredo ou
campo desconhecido recusa, e a resposta `pasta_estado` só sai
depois que o backend aceita. Sem a fábrica, `pastas_indisponivel`.
`visao_cm()` expõe `pastas` (só suporte e contadores, sem nome
de arquivo). Validado com 22 verificações locais junto do
cliente real. Pendente de máquina real: backend sobre o disco
de verdade na máquina do Leozera.

## Display virtual ligado nos dois núcleos

Feito (ciclo de 21/12/2026 01:42): o display virtual, que
vivia isolado no módulo de extras `vd_display_virtual.py`
(política e ciclo de vida em arquivo, sem consumidor na
sessão), ganhou motor próprio de sessão,
`vd_servidor_display.py` — `DisplayHost` sobre um backend
injetável que declara `suportado` e `tem_fisico`, com o
`BackendDisplaySimulado` (só registra em memória; criar tela
de verdade pede o driver de exibição indireto da plataforma
e é prova de máquina real) de referência. O `ServidorSessao`
aceita `fabrica_display=`; o tipo `display_virtual` só vale
com o serviço de exibição assinado e passa pelo motor
(finalidades headless, extra e privacidade; índice 0
reservado pro headless e só sem monitor físico; extras a
partir de 1; modo de tela validado com largura de 640 a
7680, altura de 480 a 4320 e atualização de 24 a 240 Hz;
teto de monitores virtuais, padrão 2; campo com cara de
segredo ou desconhecido recusa sem tocar no backend), e a
resposta `display_virtual_estado` só sai depois que o
backend aceita. Display não tem permissão própria na grade:
quem o liga é o serviço de exibição. No fim da sessão, o
modo `quando_precisar` (padrão) desliga pelo backend o que
a sessão criou; no modo `sempre`, os monitores ficam, e o
operador pode desligar tudo com `desligar_display_local()`.
Sem a fábrica, o tipo recebe `display_indisponivel`.
`visao_cm()` expõe `display_virtual` (só suporte, modo,
teto, presença de monitor físico, monitores com a geometria
e contadores). Validado com 40 verificações locais junto do
cliente real. Pendente de máquina real: o backend com o
driver de verdade na máquina do Leozera.

## Pedido de quadro-chave ligado no núcleo (ESPEC-03 §1, §3 e §8)

Feito (ciclo de 21/12/2026 01:52): o `CodificadorServidor` já
sabia forçar um quadro-chave (`pedir_chave()`, "o cliente
perdeu um delta") e o `DecodificadorCliente` já marcava
`precisa_chave` ao receber delta sem chave ou buraco na
sequência, mas nenhum tipo da sessão ligava os dois — o vídeo
de quem perdeu um pacote só voltava no próximo quadro-chave
do intervalo (padrão 120 quadros). O `ServidorSessao` aceita
`ao_pedir_quadro_chave(sessao, monitor, motivo)`, o retorno
que a montagem liga no `pedir_chave()` do codificador daquela
sessão: o tipo `pedir_quadro_chave` só vale com o serviço de
vídeo assinado, valida o monitor (o atual, um anunciado ou
"todos" no modo ver todos) e campo com cara de segredo, e a
confirmação `quadro_chave_pedido` só sai depois que o retorno
aceita (contada em `pedidos_quadro_chave`, também na
`visao_cm()`). Assinar o vídeo, trocar de monitor e trocar a
fonte também solicitam um quadro-chave pelo mesmo retorno
(motivos `assinatura_video`, `troca_monitor` e `troca_fonte`),
porque espectador novo e troca de exibição pedem um quadro
completo (ESPEC-03 §8). Sem o retorno, o tipo recebe
`quadro_chave_indisponivel` e nenhuma solicitação automática
sai — nada é contado nem fingido. Validado com 21
verificações locais junto do cliente, do codificador e do
decodificador reais. Pendente de máquina real: ver o quadro
forçado chegar com o encoder de verdade (libvpx/FFmpeg) na
máquina do prestador.

## Gravação automática do host ligada no núcleo (ESPEC-03 §1 passo 5 e §7, ESPEC-02 §5.2)

Feito (ciclo de 21/12/2026 02:02): a ESPEC-03 §7 separa
"gravar a sessão (lado controlador)" — que já existia — da
"gravação automática de sessões recebidas (lado host)", com o
host permitindo ou não pela permissão `gravacao`. O núcleo do
host não tinha nada disso: a permissão existia na grade dos
dois lados, mas o `ServidorSessao` não tinha fábrica, não
gravava quadro nenhum e o controlador nunca ficava sabendo
que o host estava gravando. Novo
`recriacao/servidor/vd_servidor_gravacao.py` (original, da
spec): `GravacaoHost` com backend injetável (`iniciar`/
`gravar`/`fechar`), padrão `BackendGravacaoSimulada` em
dry-run honesto (conta pacotes e bytes, `arquivo` None — a
muxagem pra WebM é do FFmpeg/libvpx na máquina do aparelho,
atrás desta fronteira). Com `fabrica_gravacao=` no servidor e
a fábrica criando com `automatica` ligada, a gravação começa
sozinha na ativação da sessão quando a permissão `gravacao`
foi concedida, grava cada quadro que `receber_quadro()` aceita
distribuir (mesma régua de fonte/monitor; quadro inválido,
vazio, acima de 16 MB, com codec divergente, seq repetida/
atrasada ou campo com cara de segredo é recusado e contado;
buraco de seq é contado) e avisa o controlador pelo tipo
`gravacao_host_estado` ao começar e ao parar (parada com
pacotes e bytes finais). Tirar a permissão para na hora;
devolver não religa — o operador retoma por
`retomar_gravacao_local()` e para por `parar_gravacao_local()`;
o fim da sessão fecha o backend e emite os totais.
`visao_cm()` traz `gravacao_host` (estado, codec, contadores
e modo, sem dado de quadro). Sem a fábrica, nenhuma gravação
de host acontece. Validado com 50 verificações locais junto
do cliente real. Pendente de máquina real: backend que grava
e muxa pra WebM de verdade na máquina do Leozera.

## Elevação de privilégio ligada no núcleo (ESPEC-02 §5.2, ESPEC-05 §3.7 item 1)

Feito (ciclo de 21/12/2026 02:32): a ESPEC-05 §3.7 item 1
prevê "Pedir elevação (conexão padrão, permissão de teclado,
quando o menu de elevação se aplica)", o CM tem "Aceitar e
elevar" e o botão Elevar (§3.11) e o modo portátil não tem
elevação (§6.5) — mas nenhum tipo da sessão tratava disso: o
pedido cairia em `tipo_desconhecido` nos dois núcleos. Novo
`recriacao/servidor/vd_servidor_elevacao.py` (original, da
spec): `ElevacaoHost` com backend injetável (`elevar()`, que
também declara `suportado` e `instalado`), padrão
`BackendElevacaoSimulado` em dry-run honesto (só registra, não
eleva nada — a elevação de verdade é do backend de plataforma,
atrás desta fronteira). O pedido `{"tipo": "elevar"}` não carrega
credencial nenhuma: quem confirma é a pessoa no aparelho, na
caixa de elevação do próprio sistema; campo com cara de segredo
recusa o pedido sem tocar no backend. Sem suporte ou sem
instalação (modo portátil), o pedido é recusado; a resposta
`elevacao_estado` só sai depois que o backend aceita, já
elevado um segundo pedido é recusado e tirar a permissão de
teclado ou encerrar a sessão não desfaz a elevação concedida —
ela é do processo do host, não da sessão. O `ServidorSessao`
aceita `fabrica_elevacao=`, despacha o tipo exigindo a permissão
efetiva `teclado` e expõe `elevacao_estado` na `visao_cm()`.
Sem a fábrica, o tipo recebe `elevacao_indisponivel`. Validado
com 39 verificações locais junto do cliente real. Pendente de
máquina real: backend que eleva de verdade (UAC/serviço no
Windows) na máquina do Leozera.


## Verificação de saúde da sinalização (ESPEC-02 §3.5)

Feito (ciclo de 21/12/2026 03:42): a ESPEC-02 §3.5 lista o
HealthCheck, "mensagem de vivacidade com token, usada nas
verificações de saúde da conexão de sinalização" — mas o núcleo
do encontro não conhecia tipo nenhum pra isso: o pedido caía em
`nao_registrado` (antes do registro) ou em `tipo_desconhecido`
(depois dele). Novo `recriacao/servidor/vd_servidor_saude.py`
(original, da spec aprofundada na docstring do módulo):
`VerificacaoSaudeEncontro` responde `saude_resposta` com o
token exato do pedido `{"tipo": "verificacao_saude", "token":
...}` (1 a 128 caracteres, nenhum outro campo; campo
desconhecido, campo com cara de segredo ou token fora da régua
recusam sem responder ok). O `ServidorEncontro` aceita
`saude=` (padrão: a classe vizinha), despacha o tipo ANTES da
trava de registro — saúde é da conexão, não do aparelho — e a
verificação NÃO renova presença, papel do batimento próprio.
Sem o módulo vizinho, o pedido recebe `saude_indisponivel`,
nunca um ok fingido. Validado com 23 verificações locais dos
dois módulos novos (servidor e cliente), ponta a ponta entre
eles; a integração no atendimento TCP foi conferida por
leitura e análise estática de sintaxe, sem executar o núcleo
baixado nesta rodada. Pendente de máquina real: sondar a saúde
pela rede de verdade, com dois aparelhos, na máquina do
Leozera.

## Guarda da janela de pareamento do relé

Auditoria de 21/12/2026 (ESPEC-RECRIACAO-02 §4.4, passos 9 a 11):
o `ServidorRele` guardava `expira_em` na sessão, mas só aplicava o
prazo em `varrer()` — e nada chamava `varrer()` sozinho. O
`anexar()` aceitava um lado a qualquer tempo depois do registro e
a sessão virava ativa com a janela vencida havia muito: um código
de pareamento velho ou vazado ressuscitava sessão que ninguém
pediu agora. Novo `recriacao/servidor/vd_servidor_rele_guarda.py`
(original, da spec aprofundada na docstring do módulo):
`GuardaPareamentoRele` é a régua única da janela — `abrir()` nasce
a janela (padrão 120 s, faixa 1 a 3600), `anexar()` registra o
lado dentro da janela e pareia com os dois, janela vencida é
marcada expirada na hora da consulta, `encerrar()` fecha junto da
sessão e `varrer()` devolve os códigos vencidos. O `ServidorRele`
aceita `guarda_pareamento=` (padrão: a classe vizinha, com o mesmo
relógio e o mesmo prazo do relé): registrar abre a janela, anexar
fora dela encerra a sessão com `prazo_pareamento`, fecha os
transportes e recusa `prazo_pareamento_expirado`; o
`ServidorReleTcp` ganhou varredura periódica de 30 s. Sem o módulo
vizinho, o relé segue com o comportamento anterior (prazo só na
varredura), nunca fingindo a guarda. Validado com 31 verificações
locais do módulo novo (relógio falso: prazos, pareamento, expiração,
reabertura, varredura e resumo); a integração no relé foi conferida
por leitura e análise estática de sintaxe, sem executar o núcleo
baixado nesta rodada. Pendente de máquina real: parear dois
aparelhos de verdade pelo relé na máquina do Leozera.


## ConfigUpdate na resposta do teste de NAT (ESPEC-02 §3.4)

Feito (ciclo de 21/12/2026 04:22): a ESPEC-02 §3.4 diz que a
resposta do teste de NAT "também pode carregar uma ConfigUpdate,
com a lista atualizada de servidores de rendezvous e um número de
série" — mas o servidor nunca tinha o que carregar: a
`nat_resposta` saía sempre sem `config_update`. Novo
`recriacao/servidor/vd_servidor_config_update.py` (original, da
spec aprofundada na docstring do módulo):
`ConfiguracaoEncontro` guarda a lista definida pelo operador
(endpoints "host:porta", 1 a 16, deduplicada, segredo recusado)
com serial que só anda pra frente (informado maior que o vigente
ou vigente + 1; definição inválida recusa sem mudar o vigente).
O `ServidorEncontro` aceita `config_update=` (padrão: a classe
vizinha) e `servidores_encontro=` (define a lista inicial) e, no
`testar_nat` com resultado ok, anexa `config_update` à resposta;
sem definição, a resposta é a de antes, sem o campo. Validado
com 42 verificações locais dos dois módulos novos (servidor e
cliente, com interoperabilidade entre eles); a ligação no
ServidorEncontro foi conferida por leitura e análise estática
de sintaxe, sem executar o núcleo baixado nesta rodada.
Pendente de máquina real: a frota recebendo a lista nova pela
rede de verdade na máquina do Leozera.

## SoftwareUpdate (anúncio de nova versão)

`vd_servidor_software_update.py` — `AnuncioSoftwareUpdate`: a regra do
anúncio de nova versão da ESPEC-02 §5.1 do lado do servidor. O operador
define versão (formato numérico simples) e endereço (https, sem
credencial embutida, sem espaços, até 512 caracteres) com `definir()`;
sem definição, `mensagem()` devolve None e nada é anunciado.
`resumo()` mostra só a versão. O `ServidorEncontro` aceita
`software_update=` (instância pronta) ou `anuncio_software=(versao,
endereco)` e, depois de um registro com resultado ok, envia o anúncio
logo atrás da resposta, na mesma conexão. Sem o módulo vizinho, nenhum
anúncio sai.

## IceCandidate (roteamento de candidatos ICE)

`vd_servidor_ice.py` — `RoteadorIce`: a regra do repasse de
candidatos ICE da ESPEC-02 §4.4/§5.1 do lado do servidor. O servidor
não interpreta o candidato: confere tipo e campos exatos (campo
desconhecido ou com cara de segredo recusa), `de` igual ao remetente
da conexão, destino diferente e presente, linha `candidate:` com
tipo válido, duplicado e teto de 64 por par recusados e o marco de
fim repassado uma vez. O `ServidorEncontro` aceita `roteador_ice=`
e expõe `encaminhar_ice(remetente, mensagem)`: devolve a mensagem
pronta pra entregar só ao aparelho `para` (sem o campo `para`), ou
`ice_resposta` com o motivo (inclusive `alvo_offline`, sem guardar
nada como entregue). Sem o módulo vizinho, responde
`ice_indisponivel`. `resumo()` traz só contadores. 23 verificações
locais passaram nos dois módulos novos (servidor e cliente), com
interoperabilidade pelos núcleos reais. Pendente de máquina real:
troca ICE de verdade na negociação WebRTC.

## Proxy HTTP pela sinalização (HttpProxy)

A regra mora em `transporte/vd_encontro_proxy_http.py`
(`ProxyHttpEncontro`): a família HttpProxyRequest/HttpProxyResponse
da ESPEC-02 §5.1 do lado do servidor. O `ServidorEncontro` carrega o
módulo vizinho da pasta de transporte, aceita `proxy_http=` (instância
pronta) ou `executor_http=` (o chamável que faz a chamada HTTP de
verdade, trocável com `definir_executor_http()`) e atende o tipo
interno `proxy_http` de aparelho registrado com
`atender_proxy_http()`, respondendo `proxy_http_resposta` no
vocabulário interno. A validação é a mesma do lado cliente: método
da lista fechada, caminho relativo, corpo com teto e cabeçalho com
nome de segredo recusando antes de executar; sem o módulo vizinho,
`proxy_indisponivel`; sem executor, `executor_indisponivel`; exceção
do executor vira `executor_falhou` sem vazar o texto, e a resposta
sai sem set-cookie nem cabeçalhos de segredo. 22 verificações locais
passaram no módulo novo; a ligação neste servidor foi conferida por
leitura e análise estática de sintaxe, sem executar o código baixado
do repo. Pendente de máquina real: chamada HTTP de verdade através
da sinalização.

## Caixa de mensagem do host (MessageBox / BackNotification)

Feito (ciclo de 21/12/2026 05:22): a família `MessageBox` /
`BackNotification` da ESPEC-02 §5.2 não existia em nenhum dos dois
núcleos da sessão. `vd_servidor_caixa.py` — `CaixaMensagemHost`:
uma caixa por vez, título de 1 a 120 caracteres, texto de 1 a 2000,
botões de 1 a 3 de ("ok", "cancelar", "sim", "nao") sem repetir e
ícone em ("info", "aviso", "erro", "pergunta"); a resposta do
controlador (`caixa_mensagem_resposta`) só confirma casando id e
botão oferecido, campo desconhecido ou com cara de segredo recusa
sem consumir a pendente, e o cancelamento local emite
`caixa_mensagem_cancelada`. Ligada no `vd_servidor_sessao.py` com
`fabrica_caixa=`, `mostrar_caixa_mensagem()` e
`cancelar_caixa_mensagem_local()`; sem a fábrica,
`caixa_indisponivel`. A visão só traz contadores e o último botão.
36 verificações locais passaram nos dois módulos novos, com o
fluxo completo host → cliente → resposta → confirmação; a ligação
nos núcleos foi conferida por leitura e análise estática de
sintaxe, sem executar o código baixado do repo. Pendente de
máquina real: a caixa desenhada na interface de verdade.

## Chamada de voz (conversa entre controlador e host)

Feito (ciclo de 21/12/2026 05:32): a chamada de voz da sessão não
existia em nenhum dos dois núcleos — busca zerada por voz/voice/
chamada_voz nos núcleos de sessão do servidor e do cliente; o
áudio que existia é o de reprodução (o som do host), não a
conversa. `vd_servidor_voz.py` — `ChamadaVozHost`: o pedido do
controlador (`chamada_voz_pedir`) deixa a chamada aguardando, a
decisão da pessoa no aparelho sai por `aceitar_local()` /
`recusar_local()` gerando `chamada_voz_estado` (ativa/recusada),
e qualquer lado encerra — o controlador por
`chamada_voz_encerrar`, o host por `encerrar_local()` — com o
estado encerrada; uma chamada por vez, estados aguardando/ativa/
recusada/encerrada, campo desconhecido ou com cara de segredo
recusa sem mudar o estado. Ligada no `vd_servidor_sessao.py` com
`fabrica_voz=`, pedido só com a sessão ativa, a permissão audio e
o serviço de áudio assinado, pedidos locais
`aceitar_chamada_voz_local()` / `recusar_chamada_voz_local()` /
`encerrar_chamada_voz_local()` e a chamada encerrada junto com a
sessão; sem a fábrica, `voz_indisponivel`. A visão só traz o
estado e contadores. 47 verificações locais passaram nos dois
módulos novos e na integração com login completo entre os
núcleos reais (pedir → aceitar → ativa → encerrar, recusar, sem
permissão, sem assinatura, sem fábrica, campo com segredo e
regressão de test_delay). Pendente de máquina real: microfone e
alto-falante de verdade e a captura/reprodução da voz.

## Captura de tela (foto instantânea do monitor)

Feito (ciclo de 21/12/2026 05:42): a captura de tela da sessão
(ESPEC-01 §6, grupo session_*) não existia em nenhum dos dois
núcleos — busca zerada por captura_tela/screenshot nos núcleos
de sessão do servidor e do cliente; um pedido cairia em
tipo_desconhecido. `vd_servidor_captura_tela.py` —
`CapturaTelaHost`: o pedido do controlador
(`captura_tela_pedir`, monitor inteiro >= 0) só captura pelo
backend injetável que declara suporte e devolve a foto validada
(dimensões 1..16384, formato png/jpeg, base64 válido de até
20 MiB), respondendo `captura_tela` com os dados; campo
desconhecido ou com cara de segredo recusa sem capturar.
Ligada no `vd_servidor_sessao.py` com `fabrica_captura_tela=`,
pedido só com a sessão ativa e o serviço de vídeo assinado, e
`captura_tela` na visão (só suporte e contadores, nunca os
dados); sem a fábrica, `captura_tela_indisponivel`. 22
verificações locais passaram nos dois módulos novos, com a
interoperação completa entre eles; a ligação nos núcleos foi
conferida por leitura e análise estática de sintaxe, sem
executar o código baixado do repo. Pendente de máquina real:
backend de captura de verdade (DXGI/X11/Wayland) e a foto de
uma tela real.

## Sonda de atraso do test_delay ligada ao QoS

Feito (ciclo de 21/12/2026 06:02): a adaptação automática da
ESPEC-03 §7 (item 5 do §9: sonda de atraso → taxa de bits →
FPS, com histerese) não tinha entrada real na sessão — o
controlador media o atraso do test_delay só pra si e o valor
nunca voltava pro host, então o `ControladorQos` e a
`LigacaoQos` (que diz se alimentar "a partir do test_delay da
sessão") nunca recebiam a sonda de uma sessão de verdade.
Novo `vd_servidor_qos_sonda.py` — `SondaQosHost` sobre a
ligação existente: recebe a `qos_sonda` do controlador com
`atraso_ms` (número de 0 a 120000; campo desconhecido ou com
cara de segredo, formato errado ou fora da faixa recusam a
sonda inteira sem tocar no QoS), registra no espectador
"sessao" (o mesmo das opções de exibição) e roda o ciclo na
hora, respondendo `qos_estado` com parâmetros, destinos e
resumo. O passo local `passo_qos_sem_resposta()` registra a
espera de um test_delay sem resposta e roda o ciclo (é onde
o corte de FPS por sonda muda acontece). Ligada no
`vd_servidor_sessao.py` com `fabrica_qos_sonda=`, `qos` na
`visao_cm()` e espectador removido ao encerrar; sem a
fábrica, `qos_indisponivel` e o test_delay segue como antes.
Validado com 28 verificações locais junto do cliente real
(login completo, ponta a ponta test_delay → qos_sonda →
qos_estado, taxa aplicada no codificador injetado, recusas,
sem fábrica e regressão do test_delay). Pendente de máquina
real: ritmo/codificador de verdade (libvpx/FFmpeg) recebendo
a taxa na máquina do Leozera.

## Eleição compartilhada de codec entre espectadores

Feito (ciclo de 21/12/2026 06:12): a negociação de codec da
ESPEC-03 §3 manda, com vários espectadores, valer "a preferência
mais frequente que o host consiga codificar e todos consigam
decodificar" — mas o servidor de sessão só negociava um login de
cada vez (`negociar_codec()`), sem estado entre sessões: dois
espectadores podiam sair com codecs diferentes pro mesmo serviço
de vídeo, que é um só por monitor (§1). Novo
`vd_servidor_codec_eleicao.py` — `EleicaoCodec`: guarda o voto de
cada sessão ativa (o que decodifica e o que prefere, registrado na
ativação e removido no encerramento), candidatos são host ∩ login
novo ∩ todos os ativos, vence a preferência mais frequente (votos
ativos + o novo), empate pela preferência do novo e depois VP9,
encoder que falha cai pra VP9 candidato, e sem candidato falha
fechado nos motivos de antes. Ligada no `vd_servidor_sessao.py`:
o login negocia pela eleição quando o módulo carrega (sem ele,
vale a negociação individual), `codec_compartilhado()` e
`eleicao_codec` (votos e contadores, sem identificador) saem na
`visao_cm()`. Sessão já ativa não troca de codec no meio — a
reconstrução do encoder é da montagem (§8). Validado com 23
verificações locais junto do cliente real (maioria vencendo a
preferência do novo, interseção de todos, incompatível recusado,
voto removido ao encerrar, regressão do test_delay). Pendente de
máquina real: o encoder único de verdade servindo vários
espectadores na máquina do Leozera.

Feito (ciclo de 21/12/2026 06:22): sessão dedicada de
transferência de arquivos (ESPEC-03 §6). O login não tinha
campo de modo: quem quisesse só mover arquivos era obrigado a
abrir a sessão remota completa, com negociação de codec e a
grade inteira de permissões. Agora o login aceita
`"modo": "arquivo"`: a sessão ativa sem negociar codec (não
há vídeo), com a permissão efetiva reduzida a `arquivo`
(pastas usam a mesma permissão) e a assinatura de qualquer
outro serviço recusada com `servico_fora_do_modo_arquivo`;
modo com outro valor é recusado no login (`modo_invalido`) e
pedir o modo sem a permissão de arquivo é recusado
(`sem_permissao_arquivo`). O `login_ok` e a `visao_cm()` trazem
o `modo`. Sem o campo, vale o modo remoto de sempre. Validado
com 17 verificações locais junto do cliente real (login
completo nos dois modos, recusas e regressões). Pendente de
máquina real: o navegador de pastas dos dois lados sobre o
disco de verdade na máquina do Leozera.

## Atenção segura (Ctrl+Alt+Del)

Feito (ciclo de 21/12/2026 06:42): o lado do host de enviar
Ctrl+Alt+Del (ESPEC-05 §3.9 item 10, ESPEC-02 §5.2,
ESPEC-03 §4). A auditoria achou nenhum tipo de atenção segura
nos dois núcleos: o item do menu de ações cairia em
tipo_desconhecido. Novo `vd_servidor_atencao.py` —
`AtencaoSeguraHost`: suporte só com par Linux ou SAS
habilitado, backend injetável que entrega a sequência pelo
mecanismo do sistema (nunca por eventos de tecla comuns, que
não geram a atenção segura), simulado honesto que só registra,
campo com cara de segredo ou desconhecido recusado e resposta
`ctrl_alt_del` com `enviada` só depois que o backend aceita.
Ligada no `vd_servidor_sessao.py` com `fabrica_atencao=`, a
permissão `teclado` exigida dos dois lados (fora do modo só
visualização) e `atencao_enviadas` na `visao_cm()`; sem a
fábrica, `atencao_indisponivel`. 35 verificações locais
passaram nos dois módulos novos (puros, ponta a ponta entre
eles); a ligação nos núcleos foi conferida por leitura e
análise estática de sintaxe, sem executar o código baixado do
repo. Pendente de máquina real: a entrega de verdade da
sequência (SAS no Windows / caminho do sistema no Linux) na
máquina do Leozera.

## Bloqueio de tela do computador (ESPEC-02 §5.2, ESPEC-05 §3.9 item 12 e §3.10)

Novo `vd_servidor_bloqueio_tela.py` — `BloqueioTelaHost`: pedido
`{"tipo": "bloquear_tela"}` sem campo extra (segredo ou campo
desconhecido recusa), entrega delegada a backend injetável
(simulado honesto declara isso na visão), resposta
`bloqueada: true` só depois que o backend aceita, segundo
bloqueio na mesma sessão recusado sem chamar o backend. Com
`ao_encerrar=True`, o fim da sessão bloqueia uma vez (opção
"Bloquear o computador ao fim da sessão"). Distinto do bloqueio
de entrada local (item 13). Ligado no `vd_servidor_sessao.py`
com `fabrica_bloqueio_tela=`, permissão `teclado`,
`bloqueios_tela` na `visao_cm()` e o bloqueio ao encerrar no
fechamento da sessão; sem a fábrica,
`bloqueio_tela_indisponivel`. 25 verificações locais passaram
nos dois módulos novos. Pendente de máquina real: o bloqueio de
verdade pelo mecanismo do sistema na máquina do Leozera.

Atualização (bloquear ao fim definido pelo controlador): a opção
do §3.10 mora no menu de exibição de quem controla, mas só a
fábrica local definia o `ao_encerrar` do host — nenhum tipo da
sessão levava a escolha pelo fio. `BloqueioTelaHost` ganhou
`receber_definicao()`: `{"tipo": "bloqueio_fim_definir",
"ativo": true|false}` (só booleano de verdade; inteiro, campo
desconhecido ou com cara de segredo recusa sem mudar a opção)
aplica e só então responde `{"tipo": "bloqueio_fim_estado",
"ativo": ...}`. Ligado no `vd_servidor_sessao.py` com a mesma
permissão `teclado` do `bloquear_tela`, erro
`bloqueio_fim_recusado`/`bloqueio_tela_indisponivel` e
`bloqueio_ao_encerrar` na `visao_cm()`. 34 verificações locais
passaram (módulos puros e login completo dos dois núcleos, com
o host bloqueando ao encerrar depois da definição).

## Nota da sessão (ESPEC-02 §5.2, ESPEC-05 §3.9 item 9)

Novo `vd_servidor_nota.py` — `NotaSessaoHost`: guarda o texto
atual da nota desta sessão no host. Leitura
`{"tipo": "nota_pedir"}` (sem campo extra) devolve o texto
anterior pra abrir o diálogo carregado; envio
`{"tipo": "nota_sessao", "texto": "..."}` grava e só confirma
depois de gravar; texto vazio limpa a nota. Campo com cara de
segredo ou desconhecido recusa, texto que não é texto ou que
passa de 4000 caracteres recusa sem mudar a nota vigente, e a
visão traz só contagens e tamanho, nunca o texto. Ligado no
`vd_servidor_sessao.py` com `fabrica_nota=` e `nota` na
`visao_cm()`; sem a fábrica, `nota_indisponivel`. 26
verificações locais passaram nos dois módulos novos; a ligação
nos núcleos foi conferida por leitura e análise estática de
sintaxe, sem executar o código baixado do repo. Pendente de
máquina real: abrir o diálogo de anotações no programa de
verdade e ver o texto anterior carregado.

## Seguir cursor e janela remota (ESPEC-02 §5.2, ESPEC-05 §3.10)

Novo `vd_servidor_seguir.py` — `SeguirHost`: guarda as opções
"seguir o cursor remoto" e "seguir a janela remota ativa" do
menu de exibição desta sessão no host. Antes nenhum tipo da
sessão levava essa escolha pelo fio (a palavra seguir não
aparecia em nenhum dos dois núcleos), então a seleção do menu
não vinha de estado real nenhum. Definição
`{"tipo": "seguir_definir", "cursor": ..., "janela": ...}` com
pelo menos um campo, cada um booleano de verdade: aplica no
backend injetável (simulado honesto guarda em memória e declara
isso na visão) e só então responde
`{"tipo": "seguir_estado", "cursor": ..., "janela": ...}` com o
estado completo vigente. Campo desconhecido, valor não booleano
ou campo com cara de segredo recusa sem mudar o estado; backend
que falha ou nega também. Encerrar a sessão volta as duas
opções pro desligado. Ligado no `vd_servidor_sessao.py` com
`fabrica_seguir=` e `seguir` na `visao_cm()`; sem a fábrica,
`seguir_indisponivel`. 35 verificações locais passaram
(módulos puros e login completo dos dois núcleos reais, com
definição ponta a ponta e regressão do test_delay). Pendente
de máquina real: a viewport do programa de verdade seguindo o
cursor e a janela ativa na máquina do Leozera.

## Desativar som da sessão (ESPEC-02 §5.2, ESPEC-05 §3.10)

Novo `vd_servidor_som.py` — `SomHost`: guarda a definição de
som desta sessão no host (ligado é o padrão; desativado é o
item "Desativar som" do menu de exibição do controlador).
Antes nenhum tipo da sessão levava essa escolha pelo fio
(`som_definir`/`som_estado` não apareciam em nenhum dos dois
núcleos), então o host seguia capturando e mandando o áudio
mesmo com o som "desativado" na tela. Definição
`{"tipo": "som_definir", "ativo": ...}` com ativo booleano de
verdade: aplica no backend injetável (quem para a entrega do
áudio desta conexão; o simulado honesto guarda em memória e
declara isso na visão) e só então responde
`{"tipo": "som_estado", "ativo": ...}` com o estado vigente.
Campo desconhecido, valor não booleano ou campo com cara de
segredo recusa sem mudar o estado; backend que falha ou nega
também. Encerrar a sessão volta o som pro ligado. Ligado no
`vd_servidor_sessao.py` com `fabrica_som=` e `som` na
`visao_cm()`; o tipo exige a permissão de áudio E o serviço
de áudio assinado (`sem_permissao_audio`/`sem_assinatura_audio`);
sem a fábrica, `som_indisponivel`. 38 verificações locais
passaram (módulos puros e login completo dos dois núcleos
reais, com desativar/religar ponta a ponta e regressão do
test_delay). Pendente de máquina real: o backend de áudio de
verdade parando a entrega na máquina do Leozera.

## Mostrar cursor remoto (ESPEC-02 §5.2, ESPEC-05 §3.10)

Novo `vd_servidor_mostrar_cursor.py` — `MostrarCursorHost`: guarda a definição de mostrar/ocultar o cursor desta sessão no host (visível é o padrão; ocultar é o item "Mostrar cursor remoto" desmarcado no menu de exibição do controlador). Antes nenhum tipo da sessão levava essa escolha pelo fio (`cursor_mostrar_definir`/`cursor_mostrar_estado` não apareciam em nenhum dos dois núcleos), então o host seguia mandando forma, posição e visibilidade do cursor mesmo com o cursor "oculto" na tela. Definição `{"tipo": "cursor_mostrar_definir", "visivel": ...}` com visivel booleano de verdade: aplica no backend injetável (o simulado honesto guarda em memória e declara isso na visão) e só então responde `{"tipo": "cursor_mostrar_estado", "visivel": ...}`. Campo desconhecido, valor não booleano ou campo com cara de segredo recusa sem mudar o estado; backend que falha também. Com o cursor oculto, `passo_cursor()` não emite nada. Encerrar volta pro visível. Ligado no `vd_servidor_sessao.py` com `fabrica_mostrar_cursor=` e `mostrar_cursor` na `visao_cm()`; o tipo exige o serviço de cursor assinado; sem a fábrica, `mostrar_cursor_indisponivel`. 28 verificações locais passaram. Pendente de máquina real: o cursor sumindo/aparecendo na tela do programa de verdade.

## Desabilitar área de transferência da sessão (ESPEC-02 §5.2, ESPEC-03 §5, ESPEC-05 §3.10)

Novo `vd_servidor_area_transferencia.py` — `AreaTransferenciaHost`: guarda a definição da área de transferência desta sessão no host (ativa e arquivos permitidos são o padrão; desligar é os itens "Desabilitar área de transferência" e "Permitir copiar e colar arquivos" do menu de exibição do controlador). Antes nenhum tipo da sessão levava essa escolha pelo fio (`clipboard_definir`/`clipboard_estado` não apareciam em nenhum dos dois núcleos): a permissão da grade é do host, mas o controlador não conseguia desligar a sincronização na sessão, e o host seguia aceitando e observando clipboard. Definição `{"tipo": "clipboard_definir", ...}` com pelo menos um de `ativa`/`arquivos`, só booleano de verdade: aplica no backend injetável (o simulado honesto guarda em memória e declara isso na visão) e só então responde `{"tipo": "clipboard_estado", "ativa": ..., "arquivos": ...}` com o estado completo. Campo desconhecido, valor não booleano ou campo com cara de segredo recusa sem mudar o estado; backend que falha também. Com a área desativada, o núcleo recusa os tipos de clipboard do par (`clipboard_desativado`) e `observar_clipboard()` não emite nada; com arquivos desligados, só os tipos de clipboard de arquivos são recusados (`clipboard_arquivos_desativado`) e `anunciar_arquivos_clipboard()` não emite. Encerrar volta pro padrão. Ligado no `vd_servidor_sessao.py` com `fabrica_area_transferencia=` e `area_transferencia` na `visao_cm()`; o tipo exige a permissão de clipboard E o serviço de clipboard assinado; sem a fábrica, `area_transferencia_indisponivel`. 33 verificações locais passaram (módulos puros e login completo dos dois núcleos reais, com desativar/religar ponta a ponta e regressão do test_delay). Pendente de máquina real: desabilitar no menu do programa de verdade e a sincronização parar nos dois sentidos.

## Monitor de qualidade da sessão (ESPEC-02 §5.2, ESPEC-05 §3.10)

Novo `vd_servidor_monitor_qualidade.py` — `MonitorQualidadeHost`: guarda a definição de exibir a sobreposição de qualidade desta sessão no host (escondido é o padrão; exibir é o item "Exibir monitor de qualidade" do menu de exibição do controlador). Antes nenhum tipo da sessão levava essa escolha pelo fio (`monitor_qualidade_definir`/`monitor_qualidade_estado` não apareciam em nenhum dos dois núcleos), então a sobreposição não tinha estado real nem dados do host. Definição `{"tipo": "monitor_qualidade_definir", "visivel": ...}` com visivel booleano de verdade: aplica no backend injetável (o simulado honesto guarda em memória e declara isso na visão), busca a foto da conexão no provedor injetável `provedor_dados()` (atraso_ms, fps, taxa_kbps, codec, largura, altura — tudo validado; dado fora da forma recusa a ligação sem mudar o estado) e só então responde `{"tipo": "monitor_qualidade_estado", "visivel": ..., "dados": {...} ou None}`; sem provedor, dados sai None, declarado. Atualização `{"tipo": "monitor_qualidade_pedir"}` só vale com o monitor visível e devolve dados frescos. Campo desconhecido ou com cara de segredo recusa sem tocar em backend nem provedor; backend que falha também. Encerrar esconde o monitor. Ligado no `vd_servidor_sessao.py` com `fabrica_monitor_qualidade=` e `monitor_qualidade` na `visao_cm()`; os tipos exigem o serviço de vídeo assinado; sem a fábrica, `monitor_qualidade_indisponivel`. 29 verificações locais passaram. Pendente de máquina real: a sobreposição com os dados de verdade no programa real.

## Estilo de rolagem da sessão (ESPEC-02 §5.2, ESPEC-05 §3.5/§3.10)

Novo `vd_servidor_rolagem.py` — `RolagemHost`: guarda o estilo de rolagem desta sessão no host (automática é o padrão, com espessura de borda 100; os estilos são automática, barra ou bordas, da aba Exibição e do menu de exibição do controlador). Antes nenhum tipo da sessão levava essa escolha pelo fio (`rolagem_definir`/`rolagem_estado` não apareciam em nenhum dos dois núcleos, e a palavra rolagem nem existia neles), então o marcado no menu era o que a tela achava, sem estado real da sessão. Definição `{"tipo": "rolagem_definir", "estilo": ..., "espessura": ...}` com estilo na lista e espessura opcional (sem ela, vale a vigente), inteiro de verdade na faixa 1 a 500: aplica no backend injetável (o simulado honesto guarda em memória e declara isso na visão) e só então responde `{"tipo": "rolagem_estado", "estilo": ..., "espessura": ...}`. Campo desconhecido ou com cara de segredo recusa sem tocar no backend; backend que falha também. Encerrar volta pro padrão. Ligado no `vd_servidor_sessao.py` com `fabrica_rolagem=` e `rolagem` na `visao_cm()`; sem a fábrica, `rolagem_indisponivel`. 41 verificações locais passaram (módulos puros e login completo dos dois núcleos reais, com ponta a ponta, recusas, sem fábrica e regressão do test_delay). Pendente de máquina real: trocar o estilo no menu do programa de verdade e a vista rolar do jeito escolhido.
