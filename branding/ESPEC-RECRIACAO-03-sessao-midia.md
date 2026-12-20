# ESPEC DE RECRIAÇÃO 03 — Sessão remota e mídia

Frente: captura de tela, codecs de vídeo, injeção de entrada, clipboard e
transferência de arquivos. Documento de estudo (método REA: entender para
recriar com código novo), escrito a partir de amostragem do fork
`vxleonardo/rustdesk`. Nenhum trecho de código do projeto original é
reproduzido aqui; tudo está descrito com palavras próprias.

## 1. Pipeline de vídeo, de ponta a ponta

O lado controlado (host) roda um serviço de vídeo por monitor (e um por
câmera, quando a fonte é câmera). Cada serviço segue o mesmo ciclo:

1. **Captura** — um capturador por plataforma entrega quadros brutos em
   formato de pixel BGRA/RGBA, com stride alinhado (64 bytes no caminho
   software). Se a captura devolve "tente de novo" (WouldBlock), o laço
   espera sem gastar CPU; falhas repetidas disparam troca de capturador
   ou de encoder.
2. **Conversão de cor** — o quadro bruto é convertido para YUV (I420 por
   padrão; I444 quando o codec e a negociação permitem), porque todos os
   encoders de vídeo trabalham em YUV.
3. **Codificação** — o encoder ativo comprime o quadro e devolve um pacote
   já no formato da mensagem de vídeo do protocolo (quadro codificado com
   flag de keyframe, índice do monitor e timestamp em milissegundos).
4. **Distribuição** — o quadro codificado é entregue a todas as conexões
   inscritas naquele serviço de vídeo. Um controlador de quadros coordena
   quais conexões já buscaram o último quadro, para o laço não correr na
   frente de quem está lendo devagar.
5. **Gravação opcional** — o mesmo pacote pode ser gravado em arquivo
   (formato WebM) quando a gravação de sessão está ligada.
6. **Decodificação e exibição** — no lado controlador, o decoder
   correspondente ao codec negociado reconstrói o quadro e a interface o
   desenha; o cursor do mouse viaja em mensagens separadas (forma do
   cursor e posição), não embutido no vídeo.

O ritmo do laço é dado pelo relógio de qualidade (seção 6): cada quadro
tem um "tempo por quadro" alvo derivado do FPS vigente.

## 2. Captura por plataforma

A biblioteca de captura (`libs/scrap`) escolhe o backend em tempo de
compilação, um por sistema:

- **Windows** — DXGI Desktop Duplication como caminho principal, com
  HDR tratado à parte; se o DXGI falhar (por exemplo, perda de acesso ao
  trocar de sessão/UAC), há recuperação automática com tentativas
  limitadas e, no fim, queda para captura GDI. Existe ainda um caminho de
  ampliação (magnification) usado em cenários específicos. Uma opção do
  usuário pode desligar a captura DirectX e forçar GDI.
- **macOS** — captura via Quartz/CoreGraphics.
- **Linux X11** — captura X11 clássica.
- **Linux Wayland** — captura via portal/GStreamer; há também um backend
  DRM carregado em tempo de execução (biblioteca externa aberta com
  dlopen, nunca ligada na compilação), com queda graciosa para PipeWire
  quando a biblioteca ou o EGL não estão presentes. No Wayland, hoje só
  um monitor é capturado por vez.
- **Android** — captura via MediaProjection/MediaCodec.
- **Câmera** — além de monitores, o mesmo serviço de vídeo aceita câmera
  como fonte (biblioteca nokhwa), o que permite "sessão de câmera".

Para a recriação: a abstração essencial é "capturador" com três
operações (criar para um monitor, obter o próximo quadro, informar
largura/altura) e um erro especial de "sem quadro novo ainda".

## 3. Codecs e negociação

Codecs suportados:

- **Software (sempre disponíveis):** VP8 e VP9 (libvpx) e AV1 (libaom).
- **Hardware (quando a máquina tem):** H.264 e H.265 via biblioteca de
  codec de hardware (NVENC, QuickSync, AMF, MediaCodec no Android etc.),
  incluindo um caminho de "VRAM" em que a textura da GPU vai direto ao
  encoder sem passar pela RAM.

Negociação no início da sessão:

- Cada lado anuncia o que sabe **decodificar** (codecs e habilidades,
  como suporte a I444) e o host anuncia o que sabe **codificar**.
- Cada participante pode declarar um codec preferido (VP8, VP9, AV1,
  H264, H265 ou automático). Com vários espectadores, vale a preferência
  mais frequente que o host consiga codificar e todos consigam
  decodificar.
- Sem preferência válida, o padrão de fábrica do encoder é VP9; se a
  criação do encoder escolhido falhar, o sistema cai para VP9 software
  antes de desistir.
- Se um encoder de hardware falhar repetidamente na codificação, ele é
  desativado e o serviço reinicia em software (mecanismo de "troca" que
  reconstrói capturador e encoder sem derrubar a sessão).
- O chroma negociado é I420 por padrão; I444 só quando codec e pares
  suportam.

## 4. Entrada remota (mouse e teclado)

Os eventos chegam do controlador como mensagens de mouse (posição
absoluta ou movimento relativo, botões, rolagem) e de teclado (tecla
física por código, tecla por caractere, modificadores e travas como
NumLock/CapsLock). O serviço de entrada do host traduz e injeta:

- **Camada de injeção (`libs/enigo`)** — abstração única com dois traços:
  um de mouse (mover absoluto/relativo, apertar, soltar, clicar, rolar
  nos dois eixos) e um de teclado (apertar, soltar, clicar, sequências de
  texto, consultar estado de tecla). Atrás dela, um backend por sistema:
  - Windows: API SendInput.
  - macOS: eventos CGEvent.
  - Linux X11: extensão XTest.
- **Linux Wayland** — como o Wayland não permite injeção global, o host
  cria dispositivos virtuais de teclado e mouse via `/dev/uinput`
  (kernel), com resolução configurada a partir do tamanho do monitor;
  existe um caminho alternativo via input de sessão remota (RDP input)
  para ambientes que o oferecem.
- **Android** — injeção via serviço de acessibilidade.

Cuidados que a recriação precisa manter:

- **Sincronia de modificadores:** antes de injetar uma tecla, o serviço
  confere o estado real de Ctrl/Alt/Shift/Meta e das travas, e corrige
  divergências (inclusive com pequenas esperas para a trava "pegar").
- **Teclas presas:** um vigia periódico solta teclas que ficaram marcadas
  como apertadas por tempo demais (por exemplo, se a conexão cai no meio
  de um atalho), e tudo é solto ao encerrar a sessão.
- **Modos de mapeamento de teclado:** modo mapa (código físico da tecla),
  modo traduzido (caractere final) e modo legado, selecionáveis pelo
  usuário.
- **Mouse relativo:** modo em que só o deslocamento importa (usado em
  jogos), ativado por conexão.
- **Cursor:** serviços separados transmitem a forma do cursor (com cache
  por identificador e limite de formas guardadas) e a posição, para o
  controlador desenhar o cursor local sem esperar o vídeo.

## 5. Clipboard

O clipboard é sincronizado nos dois sentidos, com um serviço dedicado no
host e leitura/escrita na biblioteca de clipboard do sistema (arboard):

- **Formatos:** texto (UTF-8), imagem (RGBA e PNG; quando o par manda os
  dois, fica só o primeiro para não colar duplicado) e arquivos.
- **Texto e imagem** viajam dentro das mensagens normais do protocolo
  (mensagem de clipboard simples ou múltipla, quando há vários formatos
  de uma vez). Um marcador de "dono" acompanha o conteúdo para o sistema
  reconhecer o que ele mesmo escreveu e não entrar em laço de
  eco (copiar → receber → copiar de volta).
- **Arquivos copiados** usam um canal próprio de clipboard de arquivos
  (estilo cliprdr do RDP): o que circula é a lista de caminhos; o
  conteúdo em si só é transferido quando o outro lado cola, reusando o
  mecanismo de transferência de arquivos da seção 6. Ao fim da sessão,
  ou quando o par pede, o clipboard de arquivos é esvaziado.
- **Processo auxiliar (Connection Manager):** no Windows, parte do
  clipboard passa por um processo auxiliar ligado por IPC, porque a
  sessão do serviço nem sempre tem acesso ao clipboard do usuário
  interativo; o serviço de clipboard conversa com esse auxiliar e trata
  eventos de mudança, seleção inicial e parada.
- **Wayland:** há regra específica para não sincronizar em cima de
  digitação recente, evitando briga com o clipboard do próprio Wayland.

Pré-requisitos de produto: sincronizar clipboard pode ser desligado por
política/permissão, e o modo "somente ver" bloqueia o recebimento.

## 6. Transferência de arquivos

Modelo de trabalhos (jobs), simétrico nos dois lados:

- Quem envia cria um **trabalho de leitura** (ler do disco e mandar) e
  quem recebe cria um **trabalho de escrita** (receber e gravar). Cada
  trabalho tem id, caminho, tamanho total e progresso.
- O arquivo é dividido em **blocos**; cada bloco confirmado pode ser
  aceito, pulado (quando o destino já tem o mesmo trecho) ou retomado de
  um deslocamento (offset), o que dá suporte a continuar transferência
  interrompida e a não reenviar o que já chegou igual.
- Antes/ao confirmar o envio, há verificação de **resumo (digest)** do
  arquivo para decidir se ele já existe igual no destino.
- O usuário pode cancelar trabalhos individuais, e a interface mostra
  velocidade e progresso por trabalho.
- Existe também o modo **sessão dedicada de transferência de arquivos**
  (o controlador abre a sessão já em modo arquivo, com navegador de
  pastas dos dois lados), além de enviar/receber arquivos dentro de uma
  sessão remota normal.
- Permissões: o host pode desabilitar transferência de arquivos; nesse
  caso os pedidos são recusados na conexão.

## 7. Qualidade, FPS adaptativo e controle do usuário

Um componente central de QoS de vídeo guarda, por monitor e por usuário
conectado, atraso de rede medido, FPS pedido e qualidade escolhida. É
ele que decide os parâmetros reais do encoder:

- **FPS:** alvo padrão de 30 quadros/s, com mínimo de 1 e máximo de 120.
  A sessão começa em 15 e acelera se a rede responder bem.
- **Qualidade de imagem:** três níveis nomeados (melhor, equilibrada,
  rápida), que viram um multiplicador sobre a taxa de bits base
  (respectivamente 1,5×, 0,67× e 0,5×). A taxa alvo também escala com a
  resolução; telas muito grandes têm piso de taxa menor para não
  estrangular a rede.
- **Adaptação automática:** sondas periódicas medem o atraso de ida e
  volta de cada espectador.
  - Atraso bom (abaixo de ~150 ms): FPS e qualidade sobem aos poucos.
  - Congestionamento confirmado: primeiro reduz a taxa de bits (se o
    encoder aceita ajuste em tempo real); persistindo, reduz o FPS, com
    histerese para não oscilar (amostras ruins consecutivas, guarda de
    restauração, e retorno gradual ao nível anterior quando a rede
    melhora).
  - Sonda sem resposta por mais de ~2 s: o FPS é cortado pela metade a
    cada novo intervalo de espera.
  - O ajuste de qualidade roda em ciclos de ~3 s; com vários
    espectadores, manda o pior caso (menor FPS e menor qualidade entre
    os pedidos valem para o encoder único).
  - O FPS personalizado de um usuário e a qualidade que ele fixa têm
    precedência sobre a adaptação automática daquele usuário.
- **O que o usuário controla na interface:**
  - qualidade de imagem (automática/melhor/equilibrada/rápida ou
    personalizada),
  - FPS personalizado (dentro de 1–120),
  - codec preferido,
  - chroma I444 quando disponível,
  - gravar a sessão (lado controlador) e gravação automática de sessões
    recebidas (lado host),
  - trocar de monitor (seção 8) e ver todos os monitores de uma vez,
  - no host: permitir ou não transferência de arquivos, clipboard e
    gravação.

## 8. Troca de exibição e monitores

- O host anuncia a lista de monitores (posição, tamanho, escala). O
  controlador pode pedir a troca para outro monitor; o pedido viaja na
  mesma fila das mensagens para não dessincronizar do vídeo.
- Ao trocar, o serviço de vídeo do novo monitor assume e o encoder é
  reaproveitado/reconstruído conforme a resolução; espectadores novos
  entrando no meio da sessão também provocam reconstrução limpa do
  encoder ("troca" interna) para todos receberem um keyframe.
- Mudanças de resolução ou de conjunto de monitores no host geram uma
  mensagem de "exibição alterada" com a nova geometria.
- O cursor tem tratamento próprio na troca: a posição é reenviada já no
  referencial do novo monitor.

## 9. Resumo para a recriação

Peças a construir, nesta ordem de dependência:

1. Abstração de captura multiplataforma com erro "sem quadro novo".
2. Conversão BGRA→YUV (I420/I444) e interface única de encoder/decoder
   com implementações VP8/VP9/AV1 software e H264/H265 hardware.
3. Negociação de codec por interseção de capacidades + preferência.
4. Serviço de vídeo por monitor com distribuição para N conexões e
   reconstrução segura de encoder sem cair a sessão.
5. QoS adaptativo (sonda de atraso → taxa de bits → FPS, com histerese).
6. Injeção de entrada por plataforma (SendInput, CGEvent, XTest,
   uinput no Wayland) com sincronia de modificadores e vigia de teclas
   presas.
7. Clipboard texto/imagem com marcador anti-eco e clipboard de arquivos
   sob demanda.
8. Transferências em trabalhos com blocos, confirmação por deslocamento
   e digest para pular conteúdo idêntico.


---

# ADENDO DO INTENSIVO (20/12/2026)

Adendo normativo à ESPEC-03. Onde este adendo e o corpo anterior
divergirem, vale este adendo. Ele fecha lacunas apontadas por auditorias
comparando a spec, o comportamento público do RustDesk e a recriação.

Método e fontes: comportamento descrito, nunca código copiado. Fontes
públicas consultadas em 20/12/2026:

- Documentação oficial em rustdesk.com, *Advanced Settings* (chaves
  `enable-keyboard`, `enable-clipboard`, `enable-audio`,
  `enable-block-input`, `enable-privacy-mode`, `keyboard-mode`) e
  *Control Role* (permissões do lado controlado prevalecem e podem ser
  sobrescritas por papel de controle).
- DeepWiki do repositório público rustdesk: *Video Capture and Encoding
  Pipeline* (`VideoQoS`, `VideoFrameController`, `Encoder::set_quality`,
  `Encoder::update` cruzando `SupportedDecoding`, DXGI/GDI, troca de
  exibição), *Remote Desktop Protocol Messages* (`AudioFormat`,
  `AudioFrame`, `CursorData`, `CursorPosition`, `Clipboard`,
  `ChatMessage`, `PermissionInfo`), *Keyboard Capture & Translation*
  (modos map/translate/legacy) e *Media and Codec Systems*
  (`CodecAbility`, hardware/software, I444).
- Documentação pública da Microsoft para DXGI Desktop Duplication
  (`AcquireNextFrame`, `DXGI_ERROR_WAIT_TIMEOUT`,
  `DXGI_ERROR_ACCESS_LOST`, `DuplicateOutput` e desktop seguro) e para
  entrada no Windows (`MapVirtualKeyExW`, `VkKeyScan`/`VkKeyScanEx`,
  `SendInput`).
- Commits/PRs/issues públicos do rustdesk citados nas auditorias sobre
  QoS, `TestDelay`, timeout de inatividade de 30 s e recuperação de par
  morto.

Marcações usadas abaixo: **[original]** = comportamento com fonte
pública; **[decisão da recriação]** = escolha nossa onde a fonte pública
não fixa o detalhe; **[implantação]** = requisito do ambiente instalado,
não de um módulo isolado.

## A1. TestDelay e silêncio — quem sonda, quem ecoa, quem encerra

**[original]**

1. Quem inicia a sonda é o **host** (lado controlado), de forma
   **periódica** durante a conexão, não o cliente. A mensagem é
   `TestDelay`, com carimbo/identificador da sonda.
2. O **cliente ecoa** a sonda de volta ao host sem alterar o seu
   conteúdo de medição. O cliente não inventa RTT a partir do eco: quem
   mede é o host, comparando envio e retorno da mesma sonda.
3. O host calcula o RTT dessa sonda e guarda o resultado como o
   `last_delay` **daquela conexão/espectador**. No **próximo** probe o
   host devolve esse `last_delay` ao cliente, para a interface e para o
   QoS mostrarem/agirem sobre o atraso já medido, não sobre uma promessa.
4. O `last_delay` alimenta o QoS da seção A4 **por conexão**: atrasos de
   espectadores diferentes não se misturam numa média única.
5. **Silêncio de 30 s (SEC30) encerra, nos dois sentidos.** Se um lado
   fica **30 s sem receber mensagem alguma** do par, ele encerra a
   conexão por timeout de inatividade. Isso vale:
   - antes do login/autorização (conexão muda também morre por
     silêncio), e
   - **na sessão ativa** (vídeo, áudio, entrada, clipboard em curso não
     suspendem a regra: se nada chega por 30 s, a sessão cai).
   Qualquer mensagem válida do par reinicia a janela de 30 s; a sonda
   periódica existe também para que uma sessão saudável nunca pareça
   morta só por estar ociosa.
6. Transporte sem reset (UDP/KCP/WebRTC) não muda a regra: na ausência
   de sinal de transporte mais rápido e confiável, o teto continua sendo
   o timeout de 30 s. Um detector de transporte pode antecipar a
   detecção, mas nunca pode **prorrogar** o silêncio além de 30 s.

Critério de aceite (software): com relógio virtual/fake transport,
(i) só o host emite a primeira sonda, (ii) o RTT calculado corresponde
ao eco da mesma sonda, (iii) o `last_delay` aparece no probe seguinte,
(iv) 29,9 s de silêncio não encerra e 30 s encerra, também com uma
sessão de vídeo já estabelecida.

## A2. Ack de vídeo — avanço por consumo, filas finitas nos dois lados

**[original]**, salvo o tamanho exato da fila do cliente, que é
**[decisão da recriação]** fixada abaixo para ser testável.

1. Depois de receber **cada** `VideoFrame`, o cliente devolve um ack na
   via de controle/misc da sessão: `Misc.video_received`. Sem esse ack,
   o host não considera aquele quadro consumido por aquela conexão.
2. No host, o `VideoFrameController` **só avança** (libera a captura/
   codificação do próximo quadro daquele serviço) quando **as conexões
   inscritas já buscaram o último quadro**. Uma conexão lenta segura o
   avanço; o laço não corre na frente produzindo quadros que ninguém
   leu. "Buscaram" é por conexão: não basta uma ter lido para liberar
   como se todas tivessem lido.
3. **Fila de vídeo do cliente é finita: 120 quadros.** Ao encher, a
   política é descartar para não acumular atraso (quadro velho perde
   para quadro novo; ver também o pedido de keyframe da seção A3 quando
   o descarte quebra a cadeia de deltas). Nunca bloquear a recepção
   indefinidamente nem crescer a fila sem teto.
4. **Fila de saída do host também é limitada, com descarte.** Ao atingir
   o teto, descarta-se em vez de fazer *append* infinito: memória do
   host não pode crescer com um espectador que não drena. O descarte é
   contabilizado/registrável para o QoS enxergar congestionamento, e
   prefere preservar keyframe/quadro mais recente a preservar uma fila
   longa de deltas atrasados.
5. Consequência proibida: nenhuma das duas filas pode ser implementada
   como lista sem limite, canal ilimitado ou retry de envio do mesmo
   quadro velho em laço.

Critério de aceite (software): produtor mais rápido que o consumidor
mantém as duas filas ≤ teto, a memória não cresce sem bound em teste de
carga, e o host não codifica o quadro N+1 de um serviço enquanto uma
conexão inscrita ainda não buscou o quadro N (exceto após ela sair da
sessão, caso em que deixa de contar para o avanço).

## A3. Keyframe sob demanda — refresh pedido pelo cliente, SWITCH para quem chega

**[original]**

1. Existe um pedido explícito de refresh de vídeo na via de controle:
   `Misc.refresh_video` (controle de refresh da sessão). Ele significa
   "o próximo quadro de vídeo tem de ser um **keyframe**", não "repete o
   último quadro".
2. **O cliente pede** refresh quando detecta que não consegue decodificar
   a cadeia atual, em especial:
   - chega um quadro **delta sem a chave**/base da qual ele depende; ou
   - há **buraco de sequência** (perda/descarte entre quadros, inclusive
     pelos descartes da seção A2).
   Nesses casos o cliente não fica tentando decodificar deltas órfãos:
   pede o refresh e descarta deltas até a chave chegar.
3. **O host, ao receber o pedido, força um keyframe** no encoder vigente
   daquele monitor/serviço, sem trocar de codec e sem derrubar a sessão.
   Pedidos repetidos enquanto um keyframe já está pendente coalescem:
   um keyframe pendente atende a todos.
4. **Espectador novo provoca reconstrução do encoder (SWITCH) com
   keyframe para todos.** Quem entra no meio da sessão não tem a base
   dos deltas em curso; a entrada dispara o caminho de SWITCH do serviço
   (reconstruir capturador/encoder conforme A5) e o primeiro quadro útil
   depois da troca é keyframe, válido também para quem já estava na
   sessão. Não existe modo "o novo espera até o próximo keyframe
   periódico" como comportamento-alvo.
5. Troca de monitor/exibição segue a mesma regra: primeiro quadro do
   novo monitor é keyframe.

Critério de aceite (software): injetar delta órfão e buraco de sequência
gera exatamente um pedido de refresh pendente por vez; o host responde
com keyframe; a entrada de um segundo espectador gera SWITCH + keyframe
sem encerrar a sessão do primeiro.

## A4. QoS completo — por usuário e por monitor, bitrate antes de FPS

**[original]** nos parâmetros e na ordem de degradação; tempos finos de
amostragem/histerese além dos citados são **[decisão da recriação]**
testável, desde que preservem a ordem e a histerese exigidas.

Estado: o controlador de QoS guarda estado **por usuário (conexão) e
por monitor**. Não há um único "FPS da sessão" calculado sem considerar
quem está vendo qual monitor.

Parâmetros:

1. **Início em 15 fps. Alvo nominal de 30 fps. Faixa válida de 1 a
   120 fps.** FPS personalizado fixado pelo usuário, dentro de 1–120,
   tem precedência sobre a adaptação automática **daquele** usuário.
2. **Qualidade nomeada vira multiplicador sobre a taxa de bits base:**
   melhor = **1,5×**, equilibrada = **0,67×**, rápida = **0,5×**. A base
   **escala com a resolução** do monitor (e com o codec, conforme a
   negociação da seção A5); qualidade personalizada do usuário tem
   precedência sobre a adaptação automática daquele usuário.
3. **Atraso bom sobe.** Com atraso medido (A1) consistentemente bom,
   **abaixo de ~150 ms**, o QoS sobe gradualmente FPS e/ou qualidade em
   direção ao alvo, sem saltos que desestabilizem a sessão.
4. **Congestionamento desce nesta ordem estrita:**
   1. **primeiro o BITRATE**, via ajuste ao vivo do encoder
      (`Encoder::set_quality`, nova razão de qualidade); se o encoder
      vigente **não ajusta ao vivo**, usa-se o caminho **SWITCH**
      (A5) para reconstruí-lo já com a nova razão, sem derrubar a
      sessão;
   2. **depois o FPS**, só se o congestionamento persiste depois da
      redução de bitrate.
   Inverter a ordem (cortar FPS com bitrate ainda alto) é divergência.
5. **Histerese obrigatória:** amostras ruins isoladas não derrubam os
   parâmetros; exige-se evidência repetida/sustentada para descer, há
   guarda/cooldown antes de nova redução e o retorno ao subir é gradual.
   Sonda sem resposta por tempo prolongado (da ordem de ~2 s no corpo
   desta spec) pode cortar o FPS de forma mais agressiva, mas ainda
   registrando o motivo como timeout de sonda, não como atraso medido.
6. **Vários espectadores: vale o pior.** O encoder é único por serviço/
   monitor, então os parâmetros efetivos são o **mínimo** entre os
   espectadores daquele monitor: menor FPS pedido/adaptado e menor
   qualidade/bitrate. Um espectador bom não levanta o encoder acima do
   que o pior espectador sustenta; quando o pior sai, os restantes são
   reagregados de imediato, sem esperar o próximo ciclo longo.

Critério de aceite (software): simulação de enlace com atraso < 150 ms
sobe a partir de 15 fps em direção a 30; congestionamento sustentado
reduz bitrate antes de qualquer redução de FPS; jitter isolado não
provoca redução (histerese); com dois espectadores, o efetivo é o pior
dos dois e é recalculado na saída do pior.

## A5. Troca de codec em sessão — SWITCH sem queda, negociação por habilidades

**[original]**

1. **Preferência mudou ≠ renegociar do zero.** Se, no meio da sessão, a
   preferência de codec do cliente (ou o conjunto viável) passa a apontar
   para um codec **diferente do negociado**, o host executa **SWITCH**:
   reconstrói capturador + encoder com o novo codec **sem derrubar a
   sessão**, e o primeiro quadro do novo encoder é **keyframe imediato**
   (A3). Se a nova preferência é igual ao codec negociado, nada acontece:
   nenhum SWITCH gratuito.
2. O SWITCH preserva a sessão, as permissões, o monitor selecionado e
   os demais canais (áudio, cursor, clipboard, chat — A6). Só o pipeline
   de vídeo daquele serviço é reconstruído.
3. **Falhas repetidas de encoder de hardware desativam o hardware
   naquela sessão (fallback software).** Não é uma falha isolada: é a
   repetição que marca o caminho de hardware como indisponível para o
   restante da sessão, reconstrói em software via SWITCH e impede um
   laço de tentar hardware → falhar → tentar hardware. A reabilitação,
   se houver, é decisão para uma sessão futura, não um flip-flop dentro
   desta.
4. **A negociação cruza HABILIDADES por codec, não só nomes.** Cada lado
   anuncia, por codec, a sua capacidade de decodificação
   (`SupportedDecoding` / `CodecAbility`): codec, **nível > 0** como
   condição de suporte real, disponibilidade de **hardware** e suporte a
   **I444**. O host só escolhe um codec que ele sabe **codificar** E que
   **todos** os espectadores daquela sessão sabem **decodificar** com
   nível > 0; I444 só entra se codec e pares o suportam. Anunciar o nome
   do codec com nível 0 equivale a não suportar.
5. Sem interseção válida, vale o fallback software já descrito no corpo
   da spec (VP9 software; se nem ele puder ser criado, a falha é da
   criação do encoder e deve ser reportada como tal, não disfarçada de
   problema de rede).

Critério de aceite (software): trocar a preferência em sessão ativa
para outro codec suportado gera SWITCH + keyframe e mantém a sessão;
repetir a mesma preferência não gera SWITCH; N falhas seguidas do
encoder de hardware geram um único fallback software estável; matriz de
negociação com nível 0, sem hardware e sem I444 escolhe exatamente a
interseção esperada.

## A6. Roteamento da sessão — áudio, cursor, clipboard e chat no mesmo canal de sessão

**[original]** (tipos de mensagem conforme *Remote Desktop Protocol
Messages*).

1. **Tudo abaixo viaja na mesma sessão/conexão estabelecida**, sem canal
   paralelo inventado pela recriação: áudio, cursor, clipboard e chat
   são mensagens do protocolo da sessão, roteadas pelo mesmo despachante
   que trata vídeo e entrada, respeitando as permissões da seção A7.
2. **Áudio: `AudioFormat` precede `AudioFrame`.** Antes do primeiro
   quadro de áudio (e de novo se o formato mudar), o host envia o
   `AudioFormat` com a **taxa de amostragem anunciada** (e canais). O
   cliente configura o decoder/reprodutor a partir desse anúncio; quadro
   de áudio recebido sem formato conhecido não é "adivinhado": é
   descartado/segurado até o formato chegar, nunca tocado com taxa
   presumida.
3. **Cursor: forma e posição são mensagens distintas.**
   - `CursorData`: forma do cursor (id, hotspot, dimensões e pixels).
   - `CursorPosition`: posição (x, y) no referencial do monitor/sessão.
   - `cursor_id`: referência a uma forma já conhecida, quando não é
     preciso reenviar o bitmap.
4. **Posição de cursor é latest-wins, sem sequência obrigatória.** Não
   há número de sequência que o cliente precise esperar: a posição mais
   recente substitui a anterior. Posição **repetida** é inofensiva
   (redesenha no mesmo lugar) e posição **perdida** não trava nada: a
   próxima posição válida volta a mover o cursor. Nunca descartar uma
   posição nova por "chegou fora de ordem" nem bloquear o vídeo/entrada
   esperando uma posição que se perdeu.
5. **Forma tem cache por id.** O cliente guarda as formas por id (cache
   finito, com limite e expulsão); `CursorData` novo grava/atualiza a
   entrada, `cursor_id` reutiliza a entrada. Id desconhecido pede/
   aguarda a forma correspondente sem inventar um cursor: usa-se o
   cursor padrão até a forma chegar.
6. **Clipboard** (`Clipboard` / `MultiClipboards`, e o canal de arquivos
   do corpo da spec) e **ChatMessage** seguem o mesmo roteamento: são
   mensagens da sessão, entregues ao serviço correspondente do par, e
   **não** criam conexão nova nem dependem do laço de vídeo.

Critério de aceite (software): nenhum `AudioFrame` é reproduzido antes
do `AudioFormat`; perder uma `CursorPosition` no meio de uma rajada não
impede as seguintes de moverem o cursor; repetir a última posição é
no-op visual; forma enviada uma vez é reutilizada por id.

## A7. Permissões no meio da sessão — quem perde a permissão para de enviar na origem

**[original]** quanto às chaves e padrões; a propagação em sessão é o
comportamento-alvo aqui especificado.

1. A grade de permissões do host é a definida pelas chaves públicas:
   `enable-keyboard` (teclado/mouse), `enable-clipboard`,
   `enable-audio`, `enable-file-transfer`, `enable-camera`,
   `enable-block-input`, `enable-privacy-mode`, entre as demais da
   página *Advanced Settings*, todas com padrão **Y** salvo indicação
   contrária da própria chave, e sujeitas à hierarquia
   Override > Strategy > User > Default e ao papel de controle quando
   ele sobrescreve o local.
2. **Mudança no meio da sessão:** quando o host (pelo CM/gerenciador de
   conexões ou por mudança da grade vigente) **altera uma permissão de
   uma sessão já aberta**, o cliente daquela sessão **recebe o aviso**
   (informação de permissões atualizada da sessão), **atualiza as suas
   permissões locais** para a nova grade e passa a cumpri-la de imediato,
   sem precisar reconectar.
3. **O bloqueio é na origem:** o lado que perdeu a permissão **deixa de
   enviar** o que foi negado (ex.: sem `enable-clipboard`, não envia
   clipboard; sem `enable-keyboard`, não envia entrada; sem
   `enable-audio` no host, o host não envia áudio). Não é aceitável
   continuar enviando e colecionar recusas/erros do outro lado: erro de
   permissão repetido em sessão é sintoma de divergência desta seção.
4. **Reflexo na visão:** a interface do cliente reflete a nova grade
   (controlos do recurso negado somem, desabilitam ou mostram o estado
   negado) e a do host reflete o que aquela conexão pode/não pode fazer.
   Recurso reabilitado no meio da sessão volta a ficar disponível pelo
   mesmo caminho, também sem reconectar.
5. Permissão negada desde o login nunca "meio funciona": o recurso já
   nasce bloqueado na origem e fora da visão ativa, nos termos dos
   itens 3 e 4.

Critério de aceite (software): com a sessão aberta, desligar clipboard
na grade faz o cliente parar de emitir mensagens de clipboard (zero
mensagens após o aviso, não zero mensagens aceites) e a UI marca o
recurso como negado; religar restaura envio e UI, tudo sem reconexão.

## A8. Reconexão e motivos de fechamento — a regra do `check_if_retry`

**[original]** na regra de retentativa e na automaticidade;
**[decisão da recriação]** nos números, ver item 5.

1. Toda a decisão de "tentar de novo?" passa por uma única função de
   política equivalente ao `check_if_retry` do original: dado o motivo/
   tipo do fechamento, ela responde retentável ou não. Nenhuma tela ou
   integrador decide isso por conta própria com regras divergentes.
2. **Fechamento manual pelo par NUNCA é retentado.** Se o fechamento foi
   uma ação deliberada do outro lado — em especial o **Disconnect
   vindo do CM** (gerenciador de conexões do host encerra aquela
   conexão) ou o motivo equivalente "fechado manualmente" — a resposta
   é sempre **não retentar**: a sessão termina, sem diálogo de retry e
   sem reconexão automática. Retentar um fechamento manual é
   divergência grave: desfaz uma decisão explícita do operador do host.
3. **Outros fechamentos são retentáveis:** queda de rede/transporte,
   timeout de silêncio (A1), erro de conexão e fechamentos não manuais
   em geral entram no caminho de reconexão.
4. **A reconexão é automática na queda.** Detectado um fechamento
   retentável, o próprio cliente inicia a reconexão; ela **não depende
   de polling do integrador**, de uma tela aberta ou de clique em
   "tentar novamente" (o diálogo, quando existir, é informativo/controle
   do usuário, não o motor da reconexão). Reconectar reaproveita a
   identidade do par e as preferências da sessão; permissões e codec são
   renegociados na nova sessão (A5, A7).
5. **Sem fonte pública para os números:** a fonte pública consultada
   **não fixa** número máximo de tentativas nem a curva/valores de
   backoff do original. Portanto, qualquer número que a recriação adotar
   (teto de tentativas, backoff inicial, teto do backoff, jitter) é
   **[decisão da recriação]**, deve ficar configurável/registrado como
   decisão nossa, e **nunca** pode ser apresentado — em spec, teste ou
   relatório — como "o número do RustDesk original".
6. **Senha trocada durante a queda para o ciclo.** Se, entre a queda e
   a reconexão, a senha do host mudou, a reconexão **falha no login e
   para**: credencial recusada em reconexão automática não entra em
   laço de tentativas com a senha velha. O estado final é um erro de
   autenticação visível, aguardando senha nova do usuário; só uma nova
   ação/credencial do usuário reabre o ciclo.

Critério de aceite (software): Disconnect manual do CM gera zero
tentativas de reconexão; queda de transporte gera reconexão automática
sem nenhuma chamada de polling do integrador; senha alterada no host
durante a queda produz exatamente uma falha de login e o fim do ciclo.

## A9. Entrada Windows e sincronia — scancode, AltGr, travas e modos de teclado

**[original]** na arquitetura Windows e nos modos; detalhes de API
conforme a documentação pública da Microsoft citada na abertura.

### A9.1 Injeção no Windows é por scancode

1. A injeção de teclado no host Windows é feita por **scancode**, não
   por caractere solto: o código virtual recebido é convertido para
   scancode com `MapVirtualKeyExW` **no layout do host**, e o evento é
   enviado via `SendInput` com `KEYEVENTF_SCANCODE`.
2. Scancodes das famílias **E0/E1** (teclas estendidas: setas, Ctrl/Alt
   direitos, Enter do numpad etc.) levam também `KEYEVENTF_EXTENDEDKEY`.
   Sem a flag, tecla estendida vira a sua gémea não estendida: isso é
   erro, não variação aceitável.
3. **Modificadores esquerdo e direito são teclas distintas** em todo o
   caminho (captura, protocolo e injeção): Ctrl-esq ≠ Ctrl-dir,
   Alt-esq ≠ Alt-dir, Shift-esq ≠ Shift-dir. Colapsar os lados perde
   atalhos e corrompe o AltGr (item 4).
4. **AltGr é estado próprio**, representado como a combinação
   **Ctrl-esquerdo + Alt-direito**. A sincronia (A9.2) trata AltGr como
   um estado a compor/decompor, não como um "Alt genérico": produzir
   AltGr pressiona/liberta exatamente Ctrl-esq e Alt-dir, e ler o estado
   do host reconhece a combinação como AltGr quando o layout do host a
   usa assim.
5. Todo o evento injetado pelo serviço é **marcado com um `dwExtraInfo`
   próprio** da aplicação. A marca serve para o próprio sistema
   reconhecer e ignorar os eventos que ele mesmo injetou (anti-eco em
   hooks/vigias) e nunca deve ser reutilizada por outro componente com
   outro significado.

### A9.2 `sync_modifiers` — compõe antes, desfaz só o que ele fez

1. Antes de injetar o evento principal, a sincronia compara os
   modificadores/travas desejados com o estado real do host e
   **pressiona o que falta** (e solta o que sobra) para o evento nascer
   no estado certo.
2. **Depois do evento, ela solta apenas o que ela mesma pressionou**
   para aquela sincronização. Modificador que o usuário local ou uma
   sincronização anterior já mantinha pressionado **não** é solto por
   esta: cada sincronização desfaz exatamente o conjunto que criou.
3. Travas (CapsLock, NumLock e afins) são sincronizadas com **pequenas
   esperas** após alterná-las, para a trava "pegar" no sistema antes do
   evento principal; alternar a trava e injetar no mesmo instante sem
   espera é causa conhecida de estado invertido.

### A9.3 Modos de teclado

Chave pública `keyboard-mode`: valores `map`, `translate`, `legacy`;
padrão `map` (desde a linha 1.5.x, conforme *Advanced Settings*). Há
ainda o **modo auto do protocolo atual**, que escolhe o comportamento
pelo par/versão negociada; quando o auto se aplica, ele decide entre os
modos abaixo em vez de ser um quarto mapeamento.

1. **map — posição física.** A tecla vale pela **posição física** no
   teclado do cliente, traduzida por **tabelas entre plataformas/
   layouts** para a tecla física correspondente no host. O caractere
   resultante é o que o layout do host produz naquela posição. É o
   padrão e o modo certo quando cliente e host devem partilhar atalhos
   e posições (jogos, IDEs).
2. **translate — Unicode.** A tecla vale pelo **caractere** pretendido:
   o cliente envia o texto/Unicode e o host injeta esse caractere.
   - Para eventos que **não são caracteres** (função, navegação,
     modificadores, atalhos de controle), o translate **cai para map**:
     não existe "Unicode de F5".
   - **Dead keys exigem cuidado:** caractere que no caminho escolhido
     depende de dead key não pode gerar a dead key solta nem perder o
     acento; a composição tem de resultar no caractere final único, ou
     o evento cai para o caminho que o produz corretamente.
3. **legacy — o host resolve.** O cliente manda a intenção de forma
   simples e **o host resolve caractere → tecla no layout dele** via
   `VkKeyScan` (forma `Ex` quando o layout precisa de ser explícito):
   o retorno traz a tecla virtual **e** o estado de modificadores
   necessário, que o host aplica (incluindo **AltGr**, item A9.1.4).
   - **Numpad × NumLock:** a resolução distingue dígitos do numpad de
     teclas de navegação do numpad conforme o NumLock do host; caractere
     que só existe via numpad não pode ser resolvido ignorando a trava.
   - Caractere sem tradução no layout do host é falha limpa daquele
     evento (registrada), nunca uma tecla "parecida" chutada.
4. **Emoji e caracteres fora do BMP** (plano básico multilingue) são
   enviados/injetados como **pares de surrogates UTF-16**: nenhuma etapa
   pode truncar o caractere para 16 bits, substituir por `?` ou partir o
   par ao meio. Vale para translate e para qualquer caminho de texto.

Critério de aceite (software, com a parte de SO real na lista final):
tabela de injeção cobre E0/E1 com flag, lados de modificadores e AltGr;
teste de `sync_modifiers` prova que só o conjunto criado é desfeito;
matriz dos três modos com dead key, numpad/NumLock e um caractere fora
do BMP produz os eventos esperados na camada de tradução (antes da
injeção real).

## A10. Captura e recursos de host — DXGI de verdade, cursor separado, privacidade ≠ bloqueio

### A10.1 Captura Windows: DXGI principal, GDI como queda, nunca quadro repetido como novo

**[original]**, com a semântica de erros conforme a documentação
pública da Microsoft do DXGI Desktop Duplication.

1. O caminho principal no Windows é **DXGI Desktop Duplication sobre a
   camada COM real** (`IDXGIOutputDuplication::AcquireNextFrame` e
   pares). "Camada COM real como requisito" significa: sem um objeto de
   duplicação válido da sessão/desktop corrente, não há captura DXGI —
   não se simula o caminho com capturas GDI disfarçadas nem com texturas
   guardadas.
2. **`DXGI_ERROR_WAIT_TIMEOUT` = sem quadro novo (semântica
   WouldBlock).** Timeout na espera **não é erro** e **não é um quadro**:
   o laço aguarda/retenta sem gastar CPU e, sobretudo, **nunca devolve
   o último quadro como se fosse novo**. Repetir o último quadro como
   novo corrompe FPS, QoS e detecção de tela parada, e é divergência
   explícita desta spec.
3. **`DXGI_ERROR_ACCESS_LOST` recria a duplicação uma vez** (descartar o
   objeto, readquirir a saída e tentar de novo). Se a recriação falhar
   ou o ACCESS_LOST persistir, aí sim o caminho degrada (item 5) ou
   falha limpo — não se entra em laço de recriar para sempre, nem se
   retenta `AcquireNextFrame` no objeto morto.
4. **Rotação é aplicada internamente** pela captura: o quadro entregue
   ao encoder já vem na orientação da área de trabalho, qualquer que
   seja a rotação configurada na saída. **HDR tem tratamento próprio**
   (conversão/tonemapping dedicado); quadro HDR não pode ser tratado
   como SDR comum (lavado/estourado é defeito, não variação).
5. **Fallback GDI automático:** se o DXGI falhar de forma não
   recuperável (incluindo o item 3 esgotado), a captura cai para **GDI**
   automaticamente, na mesma sessão, com o serviço de vídeo avisado da
   troca. E existe a **opção do usuário de forçar GDI** (desligar a
   captura DirectX), que tem precedência desde o início da captura.
6. **Captura é por monitor, não da tela virtual inteira.** Cada serviço
   captura o seu monitor/saída; "capturar o desktop virtual inteiro e
   recortar depois" não é o comportamento-alvo.

### A10.2 Geometria anunciada e mouse absoluto

1. O anúncio de cada monitor inclui **origem (x, y), tamanho (largura ×
   altura) E escala** (fator de escala/DPI daquele monitor). Anúncio sem
   escala está incompleto: com DPI misto, tamanho em píxeis e tamanho
   lógico divergem e o cursor/entrada erram o alvo.
2. O **mouse absoluto** é posicionado com referência à **área virtual
   inteira** (métricas do desktop virtual, equivalente ao
   `VIRTUALDESK` do Windows): a coordenada da sessão é convertida usando
   a origem/tamanho da área virtual e a geometria/escala do monitor
   alvo, de modo que monitores à esquerda/acima da origem (coordenadas
   negativas) e DPI misto acertem o píxel certo.

### A10.3 Cursor é canal separado, com relógio próprio

1. Forma e posição do cursor (A6) correm em **serviço/canal separado do
   vídeo**, com **polling de no máximo 33 ms**, **independente do FPS**
   vigente: baixar o vídeo para 5 fps não pode arrastar o cursor junto,
   e subir o vídeo não é necessário para o cursor andar suave.
2. O polling observa mudança de posição **e** de forma; forma nova entra
   pelo cache por id (A6.5), posição nova pelo latest-wins (A6.4).

### A10.4 Privacidade e bloqueio de entrada são recursos distintos

**[original]** (chaves públicas distintas em *Advanced Settings*).

1. **Modo privacidade** (tela do host escondida de quem está fisicamente
   diante dela, enquanto o cliente continua a ver) e **bloqueio da
   entrada local** (teclado/mouse físicos do host param de interferir)
   são **recursos distintos**, com **permissões próprias distintas**:
   `enable-privacy-mode` governa a privacidade; `enable-block-input`
   governa o bloqueio. Um não implica o outro, nenhum botão liga os dois
   por arrasto, e cada um respeita a sua chave (ambas padrão Y).
2. No Windows, o bloqueio de entrada usa o mecanismo do sistema
   (**`BlockInput`**), com o seu requisito de privilégio: quem não pode
   chamar `BlockInput` não finge ter bloqueado — reporta a falha.
3. **Só o mesmo `conn_id` desliga a privacidade que ligou.** Outra
   conexão, uma reconexão (que é outra conexão) ou o encerramento de
   uma sessão diferente não desliga o modo privacidade alheio.
4. **Queda da conexão que detém a privacidade restaura a tela:** se a
   conexão dona do modo privacidade cai (por qualquer motivo, incluindo
   o timeout de A1), o host **desliga a privacidade e volta a mostrar a
   tela local**. Tela escondida órfã, sem conexão dona viva, é
   divergência grave. O mesmo princípio de restauração vale para o
   bloqueio de entrada órfão.

### A10.5 Tela segura, UAC e SAS são requisito de implantação

**[implantação]**

1. Capturar/interagir com a **tela segura** (UAC, tela de logon/
   bloqueio) e enviar **SAS (Ctrl+Alt+Del seguro)** exigem o **processo
   de serviço** instalado e em execução com o privilégio do sistema.
   Sem o serviço, essas superfícies não são acessíveis — e isso é uma
   limitação do ambiente instalado, não um bug de um módulo de captura
   ou de entrada.
2. Portanto, na recriação, isto entra como **requisito de implantação**:
   o pacote/instalação tem de prever o serviço; os módulos de captura e
   entrada apenas **detectam** a presença/ausência do serviço e reportam
   "recurso indisponível sem o serviço" de forma limpa. Nenhum módulo
   deve prometer UAC/SAS em modo portátil/sem serviço.

Critério de aceite (software, com a parte de SO real na lista final):
WAIT_TIMEOUT nunca produz quadro nem incrementa contadores de quadro
novo; ACCESS_LOST provoca exatamente uma recriação antes da degradação;
anúncio de monitor sem escala é rejeitado nos testes de contrato; com
vídeo a 5 fps o cursor continua com polling ≤ 33 ms; ligar privacidade
não bloqueia a entrada local e bloquear a entrada não esconde a tela.

---

## Depende de máquina real pra provar

Os itens abaixo **não** se provam com teste de software, mock ou
máquina virtual genérica. Eles ficam registados como pendência de prova
em hardware/ambiente real e **não** podem ser dados como verificados a
partir de testes unitários ou de integração em software:

- **DXGI/GPU de verdade:** `AcquireNextFrame` contra driver/GPU reais
  (incluindo VRAM), comportamento de `ACCESS_LOST` em troca de sessão/
  resolução, rotação física de saída, HDR real (tonemapping em painel
  HDR) e a queda DXGI → GDI em hardware sem duplicação viável.
- **UAC e processo de serviço:** captura e interação na tela segura,
  prompt de UAC, tela de logon/bloqueio e envio de SAS
  (Ctrl+Alt+Del) com o serviço instalado como SYSTEM — e a recusa limpa
  de tudo isso sem o serviço.
- **`BlockInput` no Windows real:** bloqueio efetivo do teclado/mouse
  físicos, requisito de privilégio na prática e restauração ao fim/
  queda da sessão.
- **POSIX nativo:** captura e injeção nos caminhos nativos fora do
  Windows quando a prova exigir o ambiente real (ex.: portal/PipeWire e
  uinput em sessão Wayland real, CGEvent/permissões de acessibilidade
  no macOS real) — mocks de X11/Wayland provam o contrato, não a sessão
  gráfica real.
- **AltGr, dead keys e layouts físicos reais** (A9) em teclados/layouts
  concretos (ABNT, layouts europeus com AltGr) além da matriz de
  tradução testável em software.

Tudo o resto deste adendo é **especificável e testável em software**:
máquinas de estado de sonda/ack/QoS/SWITCH, tetos de fila, latest-wins
do cursor, propagação de permissões, política `check_if_retry`, matriz
de negociação por habilidades, tabelas de tradução de teclado e os
contratos de geometria/escala — com relógio virtual, transporte falso e
capturador/encoder falsos, sem hardware.
