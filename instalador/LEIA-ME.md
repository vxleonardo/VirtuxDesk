# Instalador do Virtux Desk (fork) — Inno Setup

Script: `virtux-desk.iss`. Adaptado do instalador da recriação
(REA) pro motor do fork do RustDesk: Setup único, instalação
por usuário, serviço registrado pelo mecanismo do próprio
motor e regra de firewall pro executável.

O visual segue a spec aprovada no Space **"Direção visual do
VirtuxDesk"** (seção do instalador), aplicada em 22/12/2026 —
ver "Design do instalador (spec aplicada)" abaixo, com cada
desvio restante e o motivo técnico.

## Como montar o pacote e compilar

1. Gere a build Windows do fork pelo fluxo normal do
   repositório (workflow de build do Flutter). A saída é a
   pasta do aplicativo com `rustdesk.exe`, `librustdesk.dll`,
   `data\` e os demais arquivos do runner.
2. Copie TODO o conteúdo dessa pasta pra
   `pacote-final\VirtuxDesk\` na raiz do repositório (é de lá
   que o `[Files]` do script lê, via `{#SourcePath}..\pacote-final\VirtuxDesk`).
3. Compile com o **Inno Setup 6.7.1 ou mais novo** (o script
   usa `WizardStyle=modern dark`, do 6.6, e `WizardBackColor`,
   do 6.7.1):
   `ISCC.exe instalador\virtux-desk.iss`
   A saída é `saida-instalador\VirtuxDesk-Setup.exe`.
   Pra informar o tamanho real do pacote (espaço necessário
   da etapa 2), compile com `/DTamanhoPacoteMB=<MB>`; sem a
   diretiva, vale o padrão de 90 MB do script. O workflow
   mede a pasta e passa o valor sozinho.

## Correção do workflow de CI (22/12/2026) — causa da run 51203824505

A primeira compilação do instalador desenhado pelo workflow
`build-instalador.yml` falhou no passo do ISCC com
"The system cannot find the path specified" (exit code 2, em
~1 segundo). Causa raiz: o workflow é disparado a partir da
**master** (é lá que ele fica registrado pro dispatch), mas o
passo de checkout não tinha `ref` explícito e trazia a própria
master — e a pasta `instalador/` (o `.iss`, os PNGs do
assistente) e a `branding/` (o `virtux-desk.ico`) **só existem
nesta branch**. Sem o script no disco, o ISCC imprimia o banner
e morria antes de compilar qualquer coisa. Não era erro do
script nem dos PNGs novos: era desencontro de ref entre o
workflow e as fontes.

Correção (commits `a983a8c3` na master e `1fbc9d85` nesta
branch, com o workflow idêntico nas duas): o checkout passou a
usar o input `instalador_ref` (padrão `design/virtux-rea`), de
modo que o `.iss` compilado e todos os arquivos que ele
referencia (`wizard-grande-*.png`, `wizard-pequena-*.png`,
`branding\virtux-desk.ico`) vêm sempre da mesma árvore. A
cópia da master também ganhou o passo que mede
`pacote-final\VirtuxDesk` e passa `/DTamanhoPacoteMB` pro
ISCC, igual ao da branch (sem a diretiva o script usa o padrão
de 90 MB, então isso era divergência, não a causa da falha).

Com o checkout corrigido, a compilação expôs dois erros que
já estavam no script desenhado e que nenhuma compilação tinha
alcançado antes:

1. Run 51205404689: "Error on line 780: Unknown preprocessor
   directive". A linha 780 do `[Code]` começava com `#13#10`
   (quebra de linha em Pascal Script), e o pré-processador do
   Inno trata qualquer linha iniciada por `#` como diretiva.
   Correção no commit `df264973`: a quebra de linha foi movida
   pro `+` no início da linha de continuação, com a expressão
   idêntica.
2. Run 51206369882: "Error on line 297: 'BEGIN' expected".
   Comentários `{ }` do Pascal Script não aninham: constantes
   com chaves (`{sys}`, `{sysnative}`, `{app}`) escritas
   DENTRO de comentários fechavam o bloco no meio, e o resto
   do texto do comentário virava "código". Uma varredura
   léxica da seção `[Code]` inteira achou 3 blocos assim
   (linhas 295-302, 384-388 e 461-468). Correção no commit
   `2744c3b9`: dentro dos comentários, as constantes passaram
   a ser escritas com aspas simples ('sys', 'sysnative',
   'app'), sem chaves. Regra pra quem editar o script: nunca
   escrever constante com chaves dentro de comentário `{ }`,
   nem começar linha de código com `#`.

Desfecho: a run 51206654953 compilou e publicou o
`VirtuxDesk-Setup.exe` desenhado (25.603.589 bytes) na release
`setup-design-rea`, a partir do `.msi` de 27.617.255 bytes da
release `design/virtux-rea`.


## O que o Setup faz, etapa por etapa

1. **Boas-vindas** — página inicial do Inno com os textos da
   spec (`[Messages]`): o que é o VirtuxDesk, os 3 pontos do
   que vai ser instalado, o aviso dos dois momentos de UAC e
   versão/publicador no rodapé do texto. O antigo
   `boas-vindas.txt` (página `InfoBeforeFile`) saiu: o resumo
   mora na própria página inicial, como na spec.
2. **Local e opções** — página customizada única
   (`CreateCustomPage` no `[Code]`):
   - pasta de instalação (padrão:
     `%LOCALAPPDATA%\Programs\VirtuxDesk`) com botão
     **Procurar...**;
   - espaço necessário (tamanho real do pacote, via
     `TamanhoPacoteMB`) e espaço livre do disco, calculados
     na hora;
   - as duas opções com o efeito explicado embaixo de cada
     uma: **atalho na área de trabalho** e **serviço do
     Windows**;
   - **revisão das escolhas ao vivo** no fim da página
     ("CONFIRA ANTES DE INSTALAR": pasta, atalho sim/não,
     serviço sim/não), e o botão Avançar vira **Instalar**
     nesta página;
   - validações ao avançar: pasta vazia bloqueia; pasta que
     não existe pede confirmação de criação; espaço livre
     menor que o necessário bloqueia com a causa e a saída
     (liberar espaço ou escolher outra pasta).
   As páginas de pasta, de tarefas e de "Pronto para
   instalar" do Inno ficam fora do fluxo (`ShouldSkipPage`);
   a seção `[Tasks]` saiu e as opções viraram estado do
   `[Code]`: o atalho lê `OpcaoAtalho` pelo `Check` do
   `[Icons]`, o serviço lê `OpcaoServico` no `CurStepChanged`.
   A memória de escolha entre instalações (o `checkedonce`
   das tarefas) ficou em `HKCU\Software\VirtuxDesk\Setup`
   (valores `AtalhoDesktop`/`ServicoWindows`, `1`/`0`); o
   desinstalador não apaga essa chave, então reinstalar
   lembra a última escolha.
3. **Instalação** — página do Inno com o progresso real da
   cópia e a descrição da atividade atual (título da página:
   "Instalando o VirtuxDesk"). Depois dos arquivos, no
   `ssPostInstall`:
   - registra o local de instalação
     (`HKLM\Software\VirtuxDesk\InstallState`, via `reg.exe`
     nativo com uma elevação) — é o registro que o núcleo
     procura pra se considerar instalado;
   - cria a regra de firewall **"Virtux Desk"** (por programa,
     `profile=any`, cobre UDP 21119 e TCP 21118) com elevação
     pontual só pro `netsh` se o Windows recusar a tentativa
     direta;
   - se a opção do serviço estiver marcada, roda
     `rustdesk.exe --install-service` — o registro do serviço
     é do motor (nome, binPath `--service`, regras internas),
     e é o próprio executável quem pede a elevação; o
     resultado é conferido com `sc query`, porque o código de
     saída do motor não distingue sucesso de falha.
   - Falha em qualquer um dos passos **não** desfaz a
     instalação: o Setup avisa na tela a causa e a ação
     possível, e registra no log do instalador.
4. **Conclusão** — página final do Inno com o título
   "Instalação concluída" e o resumo real desta instalação
   (pasta, atalho criado ou não, serviço instalado ou não —
   conferido no SCM, não presumido), montado no
   `CurPageChanged`. A ação de abrir o Virtux Desk agora
   (`[Run]` postinstall) ou só fechar continua.

## Design do instalador (spec aplicada)

Spec: Space "Direção visual do VirtuxDesk", seção do
instalador (4 etapas, tema escuro petróleo `#012933` com
verde `#ABDF2E`, janela 760×560, revisão antes de instalar,
erro tratado, sem afirmar assinatura digital).

Aplicado:

- **Tema escuro forçado** — `WizardStyle=modern dark`
  (Inno 6.6+): o estilo VCL escuro embutido vale pro
  assistente **e pro desinstalador**, em qualquer Windows,
  sem depender do tema do sistema. Antes o script pedia
  `WizardStyle=modern` (chrome claro).
- **Fundo petróleo da marca** — `WizardBackColor=#012933`
  (Inno 6.7.1+) nas páginas do assistente, e
  `WizardImageBackColor=#012933` atrás das imagens.
- **Janela 760×560** — `WizardSizePercent=150,150` aproxima
  o tamanho (vale também pro desinstalador) e o
  `InitializeWizard` acerta 760×560 exatos no assistente
  (mínimo da spec: 680×500).
- **4 etapas nos moldes da spec** — boas-vindas, local e
  opções (página customizada), instalação, conclusão, com
  os textos da spec adaptados à convenção do arquivo (sem
  acento): "Bem-vindo ao VirtuxDesk", "Local e opções /
  Etapa 2 de 4 - Pasta, atalho e início", "Instalando o
  VirtuxDesk", "Instalação concluída".
- **Etapa 2 completa numa página só** — pasta + Procurar,
  espaço necessário/livre ao vivo, opções explicadas e
  revisão ao vivo, como o mock: nada de página de tarefas
  separada nem de "Pronto para instalar".
- **Imagens da marca sem distorcer, agora em PNG** —
  `WizardImageFile`/`WizardSmallImageFile` apontam pra 6
  PNGs com transparência gerados da arte oficial
  (`branding\01-icone-app.png`, o glifo verde): a arte foi
  recortada pelo conteúdo, reduzida proporcionalmente
  (nunca esticada) e centralizada nas mesmas proporções das
  imagens anteriores — grande 164×314 (100%), 246×471
  (150%) e 328×628 (200%); pequena 55×55, 83×83 e 110×110.
  O Inno 6.5.2+ aceita PNG e escolhe o tamanho pela escala
  da tela; quem dá o petróleo atrás é o
  `WizardImageBackColor`/`WizardBackColor`, então não sobra
  borda de quadrado. Os BMPs antigos (`wizard-grande.bmp`,
  `wizard-pequena.bmp`) ficaram na pasta como referência da
  composição. A logo horizontal
  (`branding\02-logo-horizontal.png`) segue fora das
  imagens: o texto dela é escuro, feito pra fundo claro.
- **Correção de 23/12/2026 — fundo das imagens composto,
  sem transparência** — no teste em máquina real, os PNGs
  com alfa renderizaram o glifo sobre um quadrado de fundo
  diferente do fundo do assistente (o dono viu e reprovou:
  "logo com fundo estranho"), apesar do
  `WizardImageBackColor`/`WizardBackColor` em #012933. Os
  6 PNGs foram regerados SEM canal alfa, com o petróleo
  #012933 exato já composto na imagem (o mesmo tratamento
  dos BMPs originais): a imagem inteira é o fundo da marca,
  então ela se funde com o `WizardBackColor` e não sobra
  quadrado em nenhuma página. Nomes e tamanhos não
  mudaram; o `.iss` segue apontando pros mesmos arquivos.
- **Progresso real** — a etapa 3 é a página de instalação do
  Inno: o medidor acompanha a cópia de verdade e o status
  mostra a atividade atual (arquivo sendo copiado, atalhos,
  registro).
- **Erro tratado** — validações da etapa 2 (pasta vazia,
  pasta inexistente, espaço insuficiente) com mensagem,
  causa e saída; falhas pós-instalação (registro, firewall,
  serviço) avisam na tela sem desfazer a instalação, como já
  era o desenho.
- **Nenhuma tela afirma assinatura digital** — mantido.

Desvios restantes (limites do Inno Setup, explícitos):

- **Sem trilho de etapas vivo** (os 4 passos com
  atual/concluída/futura no topo de cada página): o Inno não
  tem área customizável no cabeçalho das páginas internas —
  o cabeçalho é título + descrição + imagem pequena. O
  "Etapa 2 de 4" entra na descrição da página customizada; o
  trilho clicável da spec exigiria um front-end próprio.
- **Botão primário não é o verde `#ABDF2E`**: os botões são
  os do estilo VCL escuro embutido. Um `.vsf` customizado
  com as cores exatas da marca exigiria autoria numa
  ferramenta externa de VCL Styles (o Inno não gera o
  arquivo) e trocaria o motor visual inteiro do assistente;
  ficou fora desta aplicação.
- **Opções são checkboxes nativos**, não os cards com borda
  da spec, e **a revisão são 3 linhas de texto**, não o
  painel tracejado: são os controles que a página
  customizada do Inno oferece. Os textos de apoio usam o
  cinza `#A7B8BC` e o título da revisão o verde `#ABDF2E`
  (cores de label via `Font.Color`).
- **Erro não é o painel dentro da página** ("Algo deu
  errado" com Tentar novamente/Escolher outra pasta): erro
  de cópia é tratado pelo Inno com os diálogos nativos
  (Repetir/Abortar); as validações próprias da etapa 2 usam
  `MsgBox`, que segue o tema escuro.
- **Gradiente vira cor sólida**: o fundo `#07303d → #02222c`
  do mock vira o petróleo sólido `#012933`
  (`WizardBackColor` é uma cor só; `WizardBackImageFile`
  aceitaria uma imagem de fundo, mas imagem fixa não escala
  com a janela sem distorcer).
- **Fonte é a do Windows (Segoe UI)**, não Manrope: o Inno
  usa a fonte do sistema no assistente.
- **Barra de título, botões da janela e a confirmação de
  cancelamento** ("Cancelar a instalação?") são nativos do
  Inno/Windows, fora do alcance do script.
- **A barra de progresso não é verde `#ABDF2E`** e não há a
  checklist de 4 atividades da etapa 3 do mock: o medidor é
  o controle nativo do estilo VCL; o status textual da
  atividade atual é o equivalente que o Inno oferece.
- **Pasta padrão** continua a por usuário
  (`%LOCALAPPDATA%\Programs\VirtuxDesk`), não a
  `C:\Program Files` do mock: é decisão funcional do fork
  (instalação por usuário, sem elevação pra instalar), não
  de design.
- **Cores de texto dos controles sob o estilo VCL** (labels
  da página customizada, textos das páginas internas) só se
  confirmam com o instalador compilado rodando: o estilo
  escuro pode prevalecer sobre o `Font.Color` de alguns
  controles.

## Fluxo automatizado (GitHub Actions)

O workflow `.github/workflows/build-instalador.yml` (dispatch
manual) faz o mesmo caminho sem montar nada na mão:

1. Recebe o input `release_tag`: a tag da release que tem os
   binários da build do app (o asset `rustdesk-*-x86_64.msi`,
   padrão conferido na release publicada da master,
   `rustdesk-1.5.5-x86_64.msi`).
2. Extrai o `.msi` por instalação administrativa
   (`msiexec /a`): o MSI do fork é gerado a partir da pasta
   solta do app, então a extração devolve essa mesma árvore.
   A pasta do `rustdesk.exe` extraído vira
   `pacote-final\VirtuxDesk\` (com conferência de
   `rustdesk.exe`, `librustdesk.dll` e `data\`).
3. Instala o Inno Setup 6 (Chocolatey — a versão atual do
   pacote atende ao mínimo 6.7.1 do script) e compila este
   script com o ISCC, medindo antes o tamanho de
   `pacote-final\VirtuxDesk` e passando
   `/DTamanhoPacoteMB=<MB>`.
4. Publica o `VirtuxDesk-Setup.exe` como artefato da run e
   como asset da release do input `setup_tag` (padrão:
   `setup-design-rea`).

O fluxo manual acima continua valendo pra compilar localmente.

## Desinstalação

Refeita em 22/12/2026 (a anterior chamava o executável do
app e travava — ver "Correções pós-instalação real" no
`DESIGN-APLICADO.md`). O tema escuro (`WizardStyle=modern
dark`) vale também pro assistente de desinstalação.

- `usUninstall` (antes dos arquivos saírem): o desinstalador
  fecha o app (`taskkill` no executável) e roda UMA limpeza
  elevada (um prompt UAC): `sc stop/delete VirtuxDesk`
  (o nome do serviço é o `APP_NAME` do núcleo, hoje
  `VirtuxDesk`), remoção das regras de firewall
  "Virtux Desk" e "VirtuxDesk Service" e do registro
  `HKLM\Software\VirtuxDesk\InstallState`. Nenhum passo
  chama o executável do app. Se a elevação for recusada, a
  desinstalação termina mesmo assim; a limpeza manual é a
  mesma sequência de comandos numa janela elevada.
- `[UninstallDelete]`: apaga todo o conteúdo restante da
  pasta de instalação e a pasta (arquivos criados em
  execução e restos de instalações anteriores não ficam).
- Atalhos e a chave de desinstalação são removidos pelo
  próprio Inno.

## Assinatura digital

Este instalador **não** é assinado, e nenhuma tela afirma o
contrário. Enquanto a Virtux não fornecer o certificado de
assinatura de código, o Windows pode exibir o aviso do
SmartScreen na primeira execução — é o comportamento esperado
e está fora do que o script pode resolver.

## Limites do Inno Setup

- O chrome do assistente é o estilo VCL do Inno: desde
  22/12/2026 é o **dark embutido** com o fundo no petróleo da
  marca (ver "Design do instalador" acima) — não é um tema
  livre como o de um app. A marca entra pelo ícone do Setup
  (`branding\virtux-desk.ico`, o `.ico` oficial da marca — o
  mesmo arquivo, byte a byte, de `res\icon.ico` e do
  `app_icon.ico` gravado no executável do app), pelas imagens
  do assistente preparadas da arte oficial e pelos textos.
  O arquivo sai como `VirtuxDesk-Setup.exe`, com o
  VersionInfo completo da Virtux Desk (produto, empresa e
  descrição) nas propriedades do arquivo.
- Foco de teclado (retângulo pontilhado) e ordem de tabulação
  são os nativos do Inno; não há como trocar o foco por um
  contorno de 2 px sem abandonar o assistente padrão.
- Os tempos de animação do sistema vd (hover, pressionado)
  não se aplicam ao assistente; valem pra splash e pro app.
