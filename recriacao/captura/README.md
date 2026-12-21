# Captura de tela — módulo recriado do Virtux Desk

Código 100% novo, em Python com biblioteca padrão apenas, escrito a
partir da especificação de comportamento
(`branding/ESPEC-RECRIACAO-03-sessao-midia.md`), sem copiar código do
projeto original. É a frente "captura de tela e injeção de entrada" da fila de
recriação: captura entregue na onda 2 e injeção de entrada nesta
rodada, fechando a frente.

## Desenho do pipeline

```
  FonteQuadro                 DetectorMudancas            (futuro)
 ┌─────────────┐   Quadro    ┌──────────────────┐  blocos  ┌──────────┐
 │ GDI Windows │ ──────────▶ │ grade 64x64      │ ───────▶ │ conversão│
 │ DXGI (falta)│  BGRA bruto │ hash por bloco   │ alterados│ YUV      │
 │ simulada    │             │ vs. quadro       │          │          │
 └─────────────┘             │ anterior         │          │ codecs   │
                             └──────────────────┘          │ VP8/AV1… │
                                                           └──────────┘
```

1. **Captura** — uma `FonteQuadro` entrega quadros brutos em BGRA.
   Um serviço por monitor, como manda a especificação.
2. **Detecção de mudanças** — o quadro é dividido numa grade de blocos
   de 64×64; cada bloco ganha um hash (BLAKE2b curto) e só os blocos
   cujo hash mudou seguem adiante. Tela parada = zero blocos = nada
   para codificar nem enviar. O primeiro quadro, e qualquer troca de
   resolução, contam como quadro inteiro.
3. **Codificação (futura)** — os blocos alterados serão convertidos
   para YUV e codificados; quem não mudou é repetido pelo decodificador
   a partir do quadro de referência. Esta etapa ainda não existe aqui.

## Arquivos

| Arquivo | O que é |
| --- | --- |
| `vd_captura.py` | Núcleo: `Quadro`, interface `FonteQuadro`, `FonteSimulada` (quadros sintéticos determinísticos) e `DetectorMudancas` (grade + hash por bloco + estatísticas). |
| `vd_captura_windows.py` | Backend Windows via GDI (`BitBlt` + `GetDIBits`) só com `ctypes`: captura a tela virtual inteira em BGRA top-down, recria o bitmap se a resolução mudar e libera os recursos GDI na ordem certa. Guarda de plataforma: fora do Windows, instanciar levanta `ErroPlataforma` com mensagem clara. |
| `vd_captura_ritmo.py` | Laco de captura com 'tente de novo' e ritmo adaptativo: sinal de quadro nao pronto (None ou excecao `quadro_nao_pronto`) com espera crescente ate o teto, FPS que desce com a tela parada e volta ao alvo com mudanca relevante, dormir e relogio injetaveis. |
| `vd_conversao_cor.py` | Conversão de cor da etapa 2 do pipeline (ESPEC-03 §1/§9): BGRA <-> I420 e BGRA <-> I444 em BT.601 limitado, despacho pelo chroma negociado na sessão, tamanhos e formato de pixel pro FFmpeg (`yuv420p`/`yuv444p`) e a lista de codecs com I444 (VP9, AV1, H265). |
| `vd_captura_cursor.py` | Captura do cursor do host como canal separado do video: forma (pixels BGRA ou nome do sistema) com id estavel por conteudo, enviada uma vez e reusada por `cursor_usar`, cache de formas enviadas com limite LRU igual ao do cliente (padrao 32, 1..256), posicao com sequencia propria e visibilidade, reenvio da posicao na troca de monitor pedido por `reenviar_posicao()` (ESPEC-03 §8), no formato exato do `CursorRemoto` do cliente; fonte injetavel falhando fechado. |
| `vd_entrada_sessao.py` | Adaptador da entrada da sessão (ESPEC-03 §4): `EntradaSessao` recebe a mensagem `entrada` da sessão, valida a forma do fio (mouse_mover/mouse_botao/mouse_rolar/tecla/texto/toque/caneta, inteiros de verdade, texto com teto de 4096, campo com cara de segredo recusado em qualquer nível) e converte pros eventos do `ServicoEntrada`; repassa a grade (`ajustar_permissoes`), o vigia e o soltar tudo do fim da sessão; `visao()` só com contadores e apertados. |
| `vd_injecao.py` | Injeção de entrada, núcleo independente de plataforma: interface `Injetor`, `InjetorSimulado` e `ServicoEntrada` com permissão (somente ver/teclado), sincronia de modificadores e travas (trava clicada espera pegar, confere de novo e tenta mais uma vez; divergência que fica vai pra `travas_divergentes`), vigia de teclas presas, soltar tudo no fim da sessão ou na queda, mouse relativo por conexão e conversão de coordenadas remoto→host com trava na borda. |
| `vd_injecao_teclado.py` | Modos de teclado mapa/traduzido/legado com preferência guardada fora do repo (padrão + por aparelho), decisão por evento com queda pro mapa e `VigiaPeriodico` chamando o vigia do serviço. |
| `vd_injecao_posix.py` | Backends macOS (CGEvent), Linux X11 (XTest), Wayland (uinput) e Android (acessibilidade) atras da mesma interface, camada baixa injetavel falhando fechado sem ela; Android recusa tecla fisica. |
| `vd_injecao_windows.py` | Backend Windows via SendInput (`ctypes`): mouse absoluto normalizado 0–65535, relativo, botões, rolagem nos dois eixos, teclas por código virtual, texto como eventos Unicode e estado real de tecla/trava por `GetAsyncKeyState`/`GetKeyState`. Mesma guarda de plataforma da captura. |

## O que está provado (teste local com a fonte simulada)

- Primeiro quadro conta como inteiro (todos os blocos).
- Quadro idêntico ao anterior devolve **zero** blocos alterados.
- Mudança localizada devolve **só** os blocos da região: retângulo
  alinhado de 64×64 = 1 bloco; mancha de 10×10 = 1 bloco; retângulo
  cruzando a grade = 4 blocos, nas coordenadas certas.
- Bordas irregulares: quadro de 200×100 com bloco de 64 gera grade de
  4×2 com o bloco da borda cortado para 8 px de largura.
- Troca de dimensões no meio da sessão volta a tratar o quadro como
  inteiro.
- A guarda de plataforma do backend Windows dispara fora do Windows.

## Injeção de entrada — o que está provado (teste local, backend simulado)

- Coordenada absoluta convertida da resolução remota para a do host e
  presa dentro da tela (canto e valores negativos conferidos).
- Mouse relativo por evento e por conexão (modo de jogos da ESPEC-03).
- Clique completo aperta e solta; botão desconhecido é recusado;
  rolagem é limitada a 120 passos por evento e rolagem zero é ignorada.
- Sincronia: modificador faltando é apertado **antes** da tecla,
  modificador sobrando é solto antes, e trava divergente é corrigida
  com um clique completo na trava.
- Somente ver (ou teclado desligado) descarta a entrada, conta os
  descartes e **solta na hora** o que estava apertado — sem esperar o
  vigia. Mouse segue funcionando com só o teclado desligado.
- Vigia: tecla/botão apertado além do prazo (padrão 360 s, configurável)
  é solto sozinho; fim de sessão e queda de conexão soltam tudo.
- Backend Windows: guarda de plataforma fora do Windows e códigos
  virtuais conferidos (Enter, letras). Total: 40 verificações locais.

## Captura DXGI — o que esta provado (teste local, api falsa)

- Arquivo novo `vd_captura_dxgi_windows.py`: timeout (WAIT_TIMEOUT) nao
  e erro — sem quadro anterior levanta `quadro_nao_pronto`, com quadro
  anterior devolve o ultimo bom; pitch da GPU maior que a linha e
  compactado pro BGRA; ACCESS_LOST e familia recriam a duplicacao uma
  unica vez e o segundo falha fechado; erro generico nao recria;
  rotacao diferente de 0 e recusada; quadro invalido recusado; fechar
  idempotente. 17 verificacoes locais passaram. A fabrica da fonte da
  bomba (`vd_servidor_fonte`) agora tenta DXGI antes do GDI (mais 4
  verificacoes: queda pro GDI registrada e DXGI escolhido ao abrir).
  A camada COM de verdade via ctypes nasce falhando fechado neste
  ambiente (`dxgi_indisponivel_neste_ambiente`); a prova com tela e
  GPU de verdade fica pra maquina Windows do prestador.

## Conversão de cor — o que está provado (teste local)

- Arquivo novo `vd_conversao_cor.py`: a sessão negocia chroma I444
  (vd_servidor_sessao devolve `I444` com `quer_i444` em VP9, AV1 ou
  H265), mas só havia conversor I420 embutido nos backends de codec —
  sessão em I444 não tinha como codificar nem decodificar naquele
  chroma. Agora os dois chromas têm ida e volta próprias.
- Vetores BT.601 limitado conferidos: preto (16,128,128), branco
  (235,128,128) e vermelho (82,90,240) nos dois sentidos.
- I444 guarda croma por pixel (xadrez vermelho/azul mantém U/V
  distintos por pixel) e aceita dimensão ímpar; I420 segue exigindo
  par e com croma médio do bloco 2x2.
- Ida e volta: I444 com diferença máxima de 1 por canal e I420
  (cor uniforme) também; a parte I420 é byte a byte igual à dos
  conversores já existentes no servidor e no cliente (3 tamanhos).
- Chroma desconhecido, tamanho divergente e dimensão inválida
  falham fechado — nada troca de chroma em silêncio.
- 24 verificações locais passaram. A prova com FFmpeg de verdade
  usando `yuv444p` fica pra máquina do prestador, junto das demais.

## Toque e caneta — o que está provado (teste local)

- Auditoria desta rodada: a ESPEC-02 §5.2 cita TouchEvent e
  PointerDeviceEvent na família de entrada, mas o adaptador só
  conhecia mouse/tecla/texto e o serviço não tinha tipo nenhum pra
  toque ou caneta — evento de toque ou caneta era recusado.
- `vd_injecao.py`: `EventoToque` (identificador, fase
  iniciar/mover/encerrar/cancelar, x/y) e `EventoCaneta` (x/y,
  pressão 0..1000, inclinação -90..90, apertada, borracha) no
  `ServicoEntrada`, com conversão de coordenadas igual à do mouse,
  multitoque por identificador, toques e caneta nos apertados, no
  vigia e no soltar tudo; backend sem suporte falha fechado
  (`toque_indisponivel_neste_backend`/`caneta_indisponivel_neste_backend`).
- `vd_entrada_sessao.py`: tipos de evento `toque` e `caneta` com a
  forma do fio validada (inteiro de verdade, fase da lista, faixas
  de pressão/inclinação, segredo recusado).
- 38 verificações locais passaram, incluindo login completo dos
  dois núcleos reais com toque e caneta ponta a ponta pelo
  `enviar_entrada` do cliente até o injetor simulado do host, e a
  soltura da caneta no fim da sessão. Pendente de máquina real:
  backend de plataforma injetando toque/caneta de verdade
  (SendInput com ponteiro no Windows, CGEvent, XTest/uinput).

## O que falta

- ~~**Backend DXGI Desktop Duplication** no Windows~~: feito
  (ciclo de 20/12/2026 10:22, `vd_captura_dxgi_windows.py`).
- ~~Backends macOS (Quartz) e Linux (X11; Wayland via portal/PipeWire)~~:
  feitos (ciclo de 20/12/2026 18:02, `vd_captura_posix.py`); falta so a
  prova nativa na maquina de cada plataforma.
- ~~Tratamento de "tente de novo" (WouldBlock) no laço de captura, para
  não gastar CPU com a tela parada, e ritmo de captura pelo relógio
  de qualidade (FPS adaptativo da ESPEC-03)~~: feito (ciclo de
  20/12/2026 18:42, `vd_captura_ritmo.py`): LacoCaptura em volta de
  qualquer FonteQuadro, nao pronto por retorno None ou excecao com
  motivo/texto `quadro_nao_pronto` (o WAIT_TIMEOUT do DXGI), espera
  crescente que dobra ate o teto e zera com quadro novo, erro de
  verdade conta e sobe de novo, FPS adaptativo pelo DetectorMudancas
  (identico conta pra sequencia de tela parada e desce por degrau ate
  o minimo; fracao alterada relevante volta direto ao alvo), dormir
  so o resto do intervalo com relogio e dormir injetaveis; 21
  verificacoes locais passaram, incluindo interop com FonteSimulada
  e DetectorMudancas reais.
- ~~Conversão BGRA → YUV (I420/I444)~~: feita (ciclo de 20/12/2026 21:52, `vd_conversao_cor.py`, seção acima); os codecs (VP8/VP9, AV1, H264/H265) moram nos backends reais de codec do servidor e do cliente.
- ~~Sincronização da área de transferência (ESPEC-03 §5)~~: feito
  (ciclo de 20/12/2026 19:02, `vd_clipboard.py`): SincronizadorClipboard
  simétrico pros dois lados — texto e imagem (BGRA ou PNG; os dois
  formatos de imagem juntos ficam só com o primeiro), mensagem simples
  ou múltipla, marcador de dono e impressão do conteúdo contra o laço
  de eco, lista de arquivos por caminhos esvaziada no fim da sessão,
  permissões de enviar/receber (somente leitura bloqueia o recebimento),
  backend injetável falhando fechado e resumo só com contadores.
  23 verificações locais passaram, incluindo ida e volta entre dois
  sincronizadores sem eco. A leitura/escrita no clipboard do sistema
  por plataforma fica pra prova na máquina real.
- ~~Cursor como canal separado (forma e posição), fora do vídeo~~: feito (ciclo de 20/12/2026 18:52, `vd_captura_cursor.py`): CapturaCursorHost com fonte injetavel, forma nova uma unica vez, reuso por cursor_usar, posicao com sequencia propria e cursor_visivel; 22 verificacoes locais passaram, incluindo interop com o CursorRemoto real do cliente. A leitura do cursor do sistema por plataforma fica pra prova na maquina real.
- ~~Um capturador por monitor com índice próprio~~: feito (ciclo de
  20/12/2026 18:22, `vd_captura_monitores.py`): GerenciadorCapturaMonitores
  com enumeracao e fabrica de fonte injetaveis, fonte aberta sob demanda
  por indice e reutilizada, selecao do monitor atual (padrao o principal),
  ponto cai no monitor certo, monitor que some ou muda de tamanho tem a
  fonte fechada, sem fabrica falha fechado e segredo recusado;
  21 verificacoes locais passaram, incluindo interop com FonteSimulada
  e DetectorMudancas reais.

## Modos de teclado e vigia — o que está provado (teste local)

- Arquivo novo `vd_injecao_teclado.py`: só nomes em pt-BR
  aceitos, modo desconhecido recusado, padrão mapa, modo por aparelho
  vence o padrão e persiste no diretório de dados do usuário (fora do
  repo); identificador com cara de segredo recusado e arquivo com
  campo de segredo ignorado por inteiro.
- Decisão por modo: mapa exige e usa o código físico; traduzido vira
  texto só pra imprimível sem Ctrl/Alt/Meta e cai pro mapa nos demais
  casos (soltar nunca vira texto); legado manda o caractere pra
  consulta no host e especiais por código.
- `aplicar()` entrega ao `ServicoEntrada` real pelo caminho certo e o
  `VigiaPeriodico` solta tecla presa no laço com dormir injetável.
  Total desta frente: 22 verificações locais passaram.

## Modo de teclado da sessão ligado na entrada (ESPEC-03 §4)

- Auditoria: `vd_injecao_teclado.py` (mapa/traduzido/legado) existia
  isolado, sem consumidor: `EntradaSessao` montava o `EventoTecla`
  direto com código e caractere e a escolha do controlador nunca
  chegava ao host.
- Agora a mensagem `entrada` pode trazer `modo_teclado` no nível da
  mensagem: o adaptador valida com `normalizar_modo`, guarda o modo
  da conexão (persiste pras teclas seguintes) e passa cada evento
  `tecla` por `traduzir()` — traduzido digita o imprimível como
  texto e cai pro mapa em atalho/especial, legado injeta por
  caractere com especiais por código, mapa exige o código físico.
  Modo desconhecido recusa o evento inteiro sem trocar o modo
  vigente; sem `modo_teclado`, o comportamento é o de sempre.
  `visao()` expõe o modo. 27 verificações locais passaram, incluindo
  o login completo cliente/servidor reais com a fábrica de entrada.
  Pendente de máquina real: injeção de verdade no Windows do host.

## Backends POSIX/Android — o que está provado

- Novo `vd_injecao_posix.py`: guardas de plataforma, coordenadas presas na tela, camada baixa injetavel falhando fechado, tecla/estado, fabrica por plataforma e Android recusando tecla fisica. 35 verificacoes locais passaram, incluindo interop com o ServicoEntrada real. Prova nativa fica pra maquina de cada plataforma.

## Backends de captura POSIX — o que está provado (teste local)

- Novo `vd_captura_posix.py`: macOS Quartz, Linux X11 e Linux Wayland
  (portal ScreenCast + PipeWire) atras da mesma `FonteQuadro`, camada
  baixa injetavel falhando fechado, guardas de plataforma e de sessao
  (X11 em sessao Wayland recusado), pitch compactado, sem quadro novo
  devolve o ultimo quadro bom (sem nenhum, `quadro_nao_pronto`),
  Wayland sem o portal autorizado falha fechado, fechar idempotente e
  fabrica por plataforma. 21 verificacoes locais passaram, incluindo
  interop com o DetectorMudancas real. Prova nativa fica pra maquina
  de cada plataforma.

## Entrada da sessão — o que está provado (teste local)

- Novo `vd_entrada_sessao.py`: 32 verificações locais passaram
  junto dos núcleos de sessão reais e do `ServicoEntrada` com o
  injetor simulado — ponta a ponta dos 5 tipos de evento, formas
  erradas/segredo sem injetar, soltura ao tirar o teclado, ao
  cancelar a assinatura e ao encerrar. Prova com backend real
  fica pra máquina do prestador.

## Cursor — limite de formas guardadas (teste local)

- Auditoria desta rodada: a ESPEC-03 §4 manda cache de formas do
  cursor "com limite de formas guardadas" e o consumidor
  `CursorRemoto` do cliente guarda no maximo 32 (LRU, faixa 1..256),
  mas o produtor `CapturaCursorHost` guardava as formas ja enviadas
  num conjunto sem limite nenhum. Com mais de 32 formas na sessao,
  o cliente esquecia a mais antiga e o host, achando que ela ja
  tinha sido enviada, mandava so `cursor_usar` — o cliente recusava
  com `forma_nao_guardada` e o cursor remoto quebrava.
- Agora o produtor tem o mesmo limite e a mesma politica: parametro
  `limite_formas` (padrao 32, faixa 1..256, bool/texto recusados),
  cache LRU em que usar uma forma a torna recente, esquecimento da
  menos recente contado em `resumo()` (`formas_esquecidas`) e forma
  esquecida que volta a ser a atual sai de novo como `cursor_forma`
  completa, nunca como `cursor_usar`.
- 103 verificacoes locais passaram, incluindo interoperacao com o
  `CursorRemoto` real do cliente: ciclo de 40 formas distintas com
  limite 32 dos dois lados sem nenhuma recusa, reenvio completo da
  forma esquecida, LRU renovando a forma usada, formas do sistema
  sob o mesmo limite e regressao de posicao/visibilidade.
  Pendente de maquina real: a leitura do cursor do sistema por
  plataforma (a fonte injetavel), como ja estava.

## Cursor — reenvio da posição na troca de monitor (teste local)

- Auditoria desta rodada: a ESPEC-03 §8 manda que, na troca de
  monitor, a posição do cursor seja reenviada já no referencial do
  novo monitor. O cliente tinha o tratamento local
  (`CursorRemoto.ao_trocar_monitor`, que trava a posição na
  geometria nova), mas o produtor do host só emitia posição quando
  posição, monitor ou visibilidade mudavam: com o cursor parado
  depois da troca, o host nunca reenviava e o controlador ficava
  com a posição no referencial do monitor anterior até o mouse
  mexer de novo.
- Agora `CapturaCursorHost.reenviar_posicao()` marca o reenvio e o
  próximo passo emite a posição atual como `cursor_posicao` com
  sequência nova, mesmo sem mudança; pedidos repetidos viram um
  reenvio só, o pedido sobrevive a um passo com estado inválido e
  os reenvios são contados em `resumo()` (`reenvios_posicao`).
  A sessão do servidor chama o reenvio a cada troca de monitor
  aceita (ver README do servidor).
- 23 verificações locais passaram, incluindo login completo dos
  dois núcleos reais com troca de monitor de ponta a ponta e
  regressão de test_delay. Pendente de máquina real: a leitura do
  cursor do sistema por plataforma (a fonte injetável), como já
  estava.
