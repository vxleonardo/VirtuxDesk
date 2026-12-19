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
