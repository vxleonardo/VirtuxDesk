# ESPEC-RECRIACAO-04 — Assistente de IA (estudo do Freefall)

Frente 04 da recriação do Virtux Desk, pelo método REA: entender como o projeto
de referência funciona e desenhar a nossa versão com código novo.

Projeto estudado: Freefall (github.com/walidboulanouar/freefall), licença MIT.
Alternativa aberta ao "Skydive" da OpenAI: agente de voz e tela que enxerga a
tela, planeja e clica/digita na máquina, com qualquer modelo. Versão de
referência do estudo: 0.3.0 (dez/2026), macOS como plataforma principal e
Windows/Linux em preview.

Este documento é um mapa de comportamento e arquitetura, escrito com palavras
nossas. Nenhum código do Freefall foi copiado para cá nem deve ser copiado
para a nossa implementação.

---

## 1. Visão geral do fluxo

O pedido (voz ou texto) entra, um modelo planejador olha a tela e escreve
comandos simples, um por linha; cada linha passa por um portão de segurança e
é executada na máquina; quadros novos da tela voltam ao planejador, e o ciclo
repete até a tarefa terminar ou o usuário interromper.

Peças centrais:

- **Cérebro (brain)**: processo em Python que concentra planejador, modelo de
  decisão, portão de segurança e lista de tarefas. Pode rodar embutido no app
  ou como servidor local (`serve`), atendendo clientes por WebSocket em
  loopback (porta 8765, caminho /v1/session).
- **Cliente nativo**: quem captura a tela, lê a árvore de acessibilidade e
  injeta mouse/teclado. No macOS é um app Swift/SwiftUI de barra de menus;
  Windows e Linux têm clientes em Rust sobre um núcleo compartilhado.
- **Protocolo**: contrato único cliente↔cérebro em JSON Schema versionado
  (v1), com envelopes tipados e quadros de mídia em binário. Campos
  desconhecidos são rejeitados, o que força os dois lados a evoluir juntos.

## 2. Captura de tela

- Captura contínua, não foto por turno: o cliente envia quadros apenas quando
  a tela muda (comparação por miniatura em cinza), com batimento mínimo de
  2 s, carimbo de tempo e redução para no máximo 1280 px na maior borda
  (JPEG qualidade ~70).
- No macOS usa ScreenCaptureKit; no Windows, Windows.Graphics.Capture com
  leitura D3D11 e JPEG via WIC; no Linux, portais PipeWire/X11 e AT-SPI.
- Dois escopos: **tela inteira** (padrão) ou **modo privado**, preso a um
  único app (pid + instante de criação do processo). No privado, o restante
  sai preto, janelas de outros apps nunca entram, e se o processo alvo some
  ou o pid é reutilizado a captura para de vez (falha fechada).
- Junto do quadro vai o contexto de acessibilidade do app alvo: elementos
  numerados (#N) com papel e posição. Campos de senha nunca são lidos nem
  listados, nem o que está dentro deles.
- O app alvo pode ser excluído da captura por identificador, e o cliente
  desenha uma borda visível ao redor do que está sendo capturado (no Windows,
  borda amarela).

## 3. Planejamento

Dois modelos com papéis distintos:

- **Planejador**: modelo de visão que recebe o quadro mais recente, o pedido e
  o texto de acessibilidade, e responde em **streaming, um comando por
  linha**. Cada linha é despachada assim que fica completa, sem esperar o
  restante da resposta. Limites configuráveis de turnos, tempo total
  (padrão 120 s) e tokens por turno.
- **Modelo de decisão (decider)**: modelo rápido e barato que responde
  perguntas fechadas durante o fluxo: "essa fala é pro assistente?", "o passo
  terminou?", "essa ação é arriscada?", "o plano envelheceu?". Aceita
  backends tipados (API de decisões, saída estruturada de qualquer provedor,
  serviço dedicado) ou heurística local offline quando não há chave.
- **Comandos instantâneos**: pedidos simples e conhecidos ("rolar pra baixo",
  "próxima aba", "dar zoom", "digitar X", "clicar", "abrir o app Y", "de
  novo") são reconhecidos localmente e viram comandos sem chamar modelo
  nenhum, em ~1 ms, passando pelo mesmo portão de segurança.
- **Notas por app**: instruções curtas do usuário valem só dentro de um app
  específico e são enviadas ao modelo apenas quando aquele app é o alvo.

## 4. Execução de cliques e digitação

Gramática de comandos enxuta, em texto, um por linha: mover, clicar
(simples/duplo/botões), arrastar, rolar, digitar texto, pressionar teclas e
combinações, segurar/soltar tecla ou botão, esperar, inspecionar uma região,
falar uma resposta curta, encerrar com resumo, e agir sobre elemento de
acessibilidade pelo número (#N) em vez de coordenada. Coordenadas são pixels
da captura; o executor converte para pontos da tela e, em elemento, confere
se ele ainda é o mesmo instantes antes de agir (se mudou, recusa).

Três modos de atuação (mais o guia):

- **dry-run** (padrão): planeja tudo e não injeta nada; mostra onde agiria.
- **background**: age dentro do app alvo sem mover o ponteiro do usuário,
  usando padrões de acessibilidade (invocar, alternar, selecionar, definir
  valor, focar) e mensagens postadas às janelas do alvo.
- **drive**: mouse e teclado reais (SendInput no Windows, eventos do sistema
  no macOS), com digitação cadenciada (um caractere por chamada, ~15 ms) e
  aborta a linha se o usuário tocar em algo, se outra janela cobrir o alvo
  ou se um modificador estiver preso.
- **guide**: nunca age; só aponta, desenha e explica na sobreposição.

Portão de segurança e interrupção:

- Toda linha passa por avaliação de risco; ações irreversíveis (enviar
  mensagem/e-mail, apagar, pagar/comprar, digitar credencial, fechar
  app/janela/aba) pedem confirmação antes.
- **Esc duas vezes em 1 s para tudo**, soltando teclas e botões presos.
- **Input do usuário vence**: mexer o mouse ou digitar pausa/interrompe o
  agente (nos modos drive e dry-run); há tolerância configurável para
  ponteiros assistivos.
- Valores de campos seguros são mascarados na captura e nunca saem da
  máquina.

## 5. Fornecedores e modelos

Uma única string **vendor:modelo** escolhe o planejador. Adaptadores são
clientes HTTP finos, sem SDKs de fornecedor:

- `openai:<modelo>` (Responses, streaming) e `openai-realtime:<modelo>`
  (Realtime por WebSocket, pro modo Live)
- `anthropic:<modelo>` (Messages, streaming)
- `gemini:<modelo>` (streaming), `gemini-live:<modelo>` (Live) e
  `gemini-computer-use:<modelo>` (ações convertidas em comandos)
- `openrouter:<id do modelo>` (qualquer modelo do catálogo deles)
- `deepseek:<modelo>` (Chat Completions; modelos sem visão não servem de
  planejador)
- `ollama:`, `lmstudio:`, `vllm:` e `openai-compatible:` para servidores
  locais/auto-hospedados
- `chatgpt:` ou `chatgpt:<modelo>`: usa o plano ChatGPT via CLI do Codex já
  logada, sem chave de API, em modo travado (sem shell, sem web, só devolve
  linhas de comando)
- `fake:demo`: modelo roteirizado offline, sem chave e sem rede (demo/teste)

O decider usa a mesma notação (ex.: um modelo pequeno e rápido) ou os
backends `structured:`, `jev` (TypeSafe), `nemotron` (local, só texto) e
`local` (heurística). Na primeira abertura, o app sugere o modelo com melhor
resultado no benchmark público do projeto entre os que passaram nas checagens
de segurança; a escolha do usuário sempre vence.

Chaves: lidas de variáveis de ambiente no momento da chamada
(`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`,
`OPENROUTER_API_KEY`, `DEEPSEEK_API_KEY` etc.) e **nunca gravadas em disco**
pelo cérebro; no app macOS, a chave colada no onboarding vai para o Keychain
do sistema.

## 6. Modo de voz

- **Push-to-talk**: segurar um atalho (padrão Ctrl+Espaço) grava; transcrições
  parciais são avaliadas enquanto a pessoa fala (é pro assistente? já é um
  pedido completo?) e o agente começa assim que o pedido fecha. Também aceita
  texto digitado e arquivo WAV.
- **Fala-para-texto (STT)** configurável no mesmo formato vendor:modelo:
  padrão hospedado (transcrição da OpenAI), alternativas de outros
  fornecedores, ou **modelos locais** baixados uma vez e rodados on-device
  (Parakeet, Canary, Whisper em ONNX; pacote menor ~250 MB, recomendado
  ~670 MB, 99 idiomas no Whisper). Com STT local, o áudio não sai da máquina
  e o modo Live fica desligado. Há ainda a opção de um servidor Whisper local
  em loopback, com recusa de redirecionamento e proxy.
- **Idioma**: `--stt-language` (inclui pt-BR) orienta o STT e o planejador; a
  gramática de comandos permanece em inglês por baixo.
- **Respostas faladas**: desligadas por padrão; ligadas, usam voz do sistema
  (sem chave, sem rede) ou voz hospedada opcional. O atalho de falar ou Esc
  cala na hora.
- **Modo Live (preview)**: sessão contínua com um modelo realtime multimodal
  (`gemini-live:` padrão, `openai-realtime:` alternativo) que ouve, vê a tela
  (~1 quadro/s enquanto falam) e age por ferramentas (`act`, `find`, `check`,
  `say`, `task`) durante a conversa, com interrupção por voz ("para") e o
  mesmo portão de segurança. Não combina com STT local, porque transmite
  microfone e tela ao provedor.

## 7. Instalação e execução ao lado de outro app

- Distribuição: DMG no macOS, **MSI no Windows** (ainda não assinado) e
  AppImage no Linux; instalador de uma linha que confere SHA-256; build da
  fonte com um comando (`make app`: cérebro Python em venv + app).
- O app sobe o próprio cérebro como processo filho e fala com ele pelo
  protocolo local; o cérebro também roda sozinho (`serve`) para clientes
  externos, e a CLI (`run`, `client`, `doctor`, `replay`, `bench`,
  `speech-model`) opera sem o app.
- **Prontidão**: ao abrir e a cada pedido, o app grava um `readiness.json`
  com a lista de problemas (permissões faltando, chave presente ou não,
  atalho) — nunca chave nem texto do usuário. Um comando `doctor` diagnostica
  em linguagem simples o que falta e onde corrigir.
- **Consentimento antes do primeiro quadro** (no app e, no Windows/Linux, no
  terminal): uma tela nomeia cada serviço hospedado que receberá tela/voz e
  nada é enviado antes do aceite; a resposta fica salva por cliente e um
  serviço novo pede aceite de novo. O estado da conexão é visível o tempo
  todo ("Tela → <provedor>", "Compartilhado quando você pede").
- Permissões do sistema são do app, não do terminal: gravação de tela,
  acessibilidade e microfone (no Windows, hooks de baixo nível para o Esc
  duplo; janela elevada em foco pode bloquear o hook, e o cliente avisa).

## 8. Pontos de integração para um app hospedeiro

Um app que queira embutir ou acompanhar o assistente tem quatro superfícies:

1. **Protocolo WebSocket (principal)**: sessão em loopback com envelopes
   tipados — criar sessão (plataforma, modo, escopo/app alvo, capacidades),
   enviar pedido de texto/voz, receber eventos de tarefa (criada, passos,
   aguardando confirmação, concluída, parada), responder confirmações,
   trocar de modo com o agente ocioso e parar tudo. Cliente sem interface
   nega toda confirmação por padrão.
2. **Servidor MCP (stdio ou HTTP local com token)**: ferramentas prontas
   para outro agente operar o assistente — observar (último quadro, modo,
   tarefas), iniciar tarefa (texto, modo, provedor/decider opcionais),
   consultar status/lista, enviar comandos validados pelo portão, perguntar
   ao decider, apontar um passo de mouse e parar.
3. **CLI e códigos de saída**: cliente headless aceita `--text`, `--mode`,
   `--private <app>`, `--seconds`; resultados e respostas saem em stdout e o
   código de saída distingue sucesso/parada do usuário (0), falha/parada do
   cérebro (1) e argumento inválido (2). Serve para um hospedeiro tratar o
   assistente como processo filho supervisionado.
4. **Arquivos de estado e log**: `readiness.json` (prontidão sem segredos),
   consentimento salvo por cliente, e logs de tempo em JSONL por execução
   (seis marcos: observação, transporte, inferência, despacho, resposta do
   app, retorno) em pasta local, reexibíveis por `replay`. Sem telemetria
   para fora.

---

## 9. A diferença do nosso caso

No Freefall, o assistente é do **dono da máquina**: ele pede, ele consente,
ele vê. No Virtux Desk é o contrário: quem pede é o **prestador**, e a
máquina é do **cliente**. Isso muda o desenho em pontos inegociáveis:

- A captura fica restrita à **janela da sessão remota** (o cliente final não
  pode virar alvo fora da sessão), e o cliente vê que o assistente está
  ativo, o que ele planeja e o que ele fez.
- O prestador supervisiona em tempo real: mexer o mouse ou digitar retoma o
  controle na hora, e existe parada imediata.
- Confirmações de ações irreversíveis são do prestador, com o passo visível
  na tela dele antes de executar.
- Tudo fica registrado em log local (pedido, plano, ações, resultado), para
  auditoria do atendimento.
- Credenciais do modelo são da Virtux/prestador, cadastradas na máquina do
  prestador, fora do repositório e fora da máquina do cliente.

## 10. A nossa versão — desenho

Estado atual no fork: integração por lançador externo na pasta `assistant/`
(config `freefall-virtux.json` desligada por padrão, modelo vazio, modo
dry-run, escopo "janela da sessão", log `assistant.log`), com botão na barra
da sessão que abre o painel do assistente. A nossa versão própria nasce
desse desenho e evolui para implementação nossa, seguindo o mapa acima.

O que o assistente do Virtux Desk precisa ter:

1. **Painel do prestador** dentro da janela da sessão (não app separado):
   campo do pedido (texto e botão de voz), estado real do assistente
   (desligado, pronto, planejando, aguardando confirmação, executando,
   pausado), botão parar, e a lista de passos do plano conforme acontecem.
2. **Cadastro local de modelo e chave**: tela de administração no app do
   prestador para escolher o modelo no formato vendor:modelo e colar a chave
   do fornecedor, guardada no cofre do sistema operacional da máquina do
   prestador (nunca em arquivo do repo, nunca em texto puro versionado). Sem
   modelo cadastrado, o assistente fica desligado.
3. **Ligar/desligar por sessão**: interruptor claro; desligado, nenhum quadro
   sai e nenhum processo do assistente roda.
4. **Dry-run como modo de nascença**: o assistente mostra o plano e onde
   agiria; executar de verdade é escolha explícita do prestador, por tarefa.
5. **Voz do prestador**: push-to-talk no painel, STT configurável (hospedado
   ou local), idioma pt-BR; a voz nunca é a do cliente.
6. **Segurança herdada do desenho**: portão com confirmação para ações
   irreversíveis, parada imediata, retomada de controle pelo mouse/teclado
   do prestador, campos de senha fora da captura e do log.
7. **Log de atendimento**: arquivo local por sessão com pedido, plano, ações
   e resultado, relido pelo painel (o desenho atual já relê o log a cada
   2 s) e anexável ao registro do atendimento.

## 11. Ordem de construção

1. **Painel e estados** sobre o lançador atual: estados reais, log ao vivo,
   parar de verdade. (Base já existe; consolidar.)
2. **Tela de administração**: cadastro vendor:modelo + chave no cofre do SO,
   teste de conexão com o fornecedor (ping curto) e leitura de prontidão.
3. **Executor próprio mínimo**: gramática de comandos nossa (clicar, digitar,
   pressionar, rolar, esperar, encerrar) sobre a sessão remota, em dry-run
   primeiro, com portão de confirmação e parada imediata.
4. **Planejador próprio**: envio do quadro da sessão + pedido ao modelo
   cadastrado, streaming linha a linha, comandos instantâneos locais para o
   trivial.
5. **Voz**: push-to-talk com STT hospedado; STT local como etapa seguinte.
6. **Modo ao vivo** (background dentro da sessão) e, por último, avaliar o
   modo Live realtime.
7. **Recriação completa**: substituir o lançador externo pela nossa
   implementação interna quando os passos 3–5 estiverem validados em
   atendimento real, mantendo o comportamento externo idêntico.

---

_Registro do estudo: repositório público do Freefall lido em 19/12/2026
(README, árvore de arquivos, protocolo v1, clientes e configurações).
Atribuição: o Freefall é MIT, de walidboulanouar; esta especificação é texto
nosso, sem código dele._
