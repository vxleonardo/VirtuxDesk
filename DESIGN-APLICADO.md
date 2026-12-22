# Design e setup da REA aplicados no fork — mapa

Branch: `design/virtux-rea` (a partir da `master`).
Decisão do dono (22/12/2026): o produto é o **fork** (motor
RustDesk) com **todo o design e o setup da recriação (REA)**
aplicados nele. Este documento liga cada elemento do design/
setup → arquivo no fork → como conferir, e registra os
desvios com o motivo.

O motor (núcleo Rust, protocolo, rede/sessão) **não muda**
nesta aplicação: só superfícies de marca, tema, assets,
strings visíveis, a splash e o instalador.

## Estado encontrado (auditoria antes desta branch)

Muito do design já tinha sido aplicado em rodadas anteriores
(Etapas 01–20, registradas em `branding/BRANDING.md`) e foi
**mantido**: tokens vd em `MyTheme`, temas claro/escuro
majoritariamente nos tokens, fonte Manrope empacotada
(`flutter/assets/fonts/Manrope.ttf` + família no
`flutter/pubspec.yaml`), `flutter/assets/icon.png` e
`logo.png` oficiais, `flutter/windows/runner/resources/app_icon.ico`,
`res/icon.ico` e `res/tray-icon.ico` oficiais (mesmo arquivo
de `branding/virtux-desk.ico`), home redesenhada com
`VdSidebar` de 232 px e seções vd, gradiente do cartão de
conexão (`server_page.dart`), tela Sobre com links da Virtux,
strings de `src/lang/en.rs`/`pt_BR.rs` com o nome do produto
e a trava da atualização oficial. Esta branch preencheu as
lacunas restantes, listadas abaixo.

## Tokens compartilhados (splash, instalador e app)

Fonte única de verdade no app: `MyTheme` em
`flutter/lib/common.dart` (tokens `vd*`), espelhando
`vd_tokens.dart` da REA.

### Cores

| Token | Valor | Uso |
| --- | --- | --- |
| Petróleo `vdPetrol` | `#012933` | base da marca, sidebar, cartão Nova conexão, fundo da splash |
| Petróleo profundo `vdPetrolDeep` | `#01222A` | gradientes, fundo escuro, base do gradiente da splash |
| Petróleo claro `vdPetrolLight` | `#0A3D4D` | item selecionado, bordas no escuro, contorno base da marca |
| Verde `vdLime` | `#ABDF2E` | ação primária, foco, traço da splash, check de sucesso |
| Fundo claro `vdContentBg` | `#F5F4F0` | fundo das telas claras |
| Superfície `vdSurface` | `#FFFFFF` | cards no claro |
| Texto principal `vdTextDark` | `#10242B` | texto no claro |
| Texto secundário `vdTextSecondary` | `#5A6C83` | texto de apoio (contraste ≥ 4,5:1) |
| Borda `vdBorder` | `#D6DBDD` | bordas no claro |
| Superfície escura `vdDarkSurface` | `#082F38` | cards no escuro |
| Texto sobre escuro `vdTextOnDark` | `#F8FAFC` | texto no escuro e na splash |
| Erro `vdError` | `#DC4545` | erro/destrutivo (ícones e pontos) |
| Aviso `vdWarn` | `#D99B24` | avisos |
| Destaque/link `MyTheme.accent` | `#016A7E` | links e foco fora das telas vd |

### Tipografia

Manrope em tudo (empacotada no app). Títulos 22/18 px peso
800, subtítulos 16/14 px peso 700, corpo 15/14 px peso 500,
rótulos 14/12/11 px pesos 700/600. Algarismos tabulares nos
IDs (fonte com `tabularFigures` nas telas vd).

### Raios e espaçamentos

Cards 16 px, campos e botões 10 px, diálogos 18 px.
Escala de respiro 4/8/12/16/24/32 px. Altura única de
controles na mesma linha: 48 px.

### Tempos de animação (spec do dono, 22/12/2026)

| Momento | Tempo | Curva/nota |
| --- | --- | --- |
| Entrada da splash (conteúdo) | 180 ms | opacidade + escala 97→100%, ease-out |
| Entrada do ícone da splash | 240 ms | cubic-bezier(0.16, 1, 0.3, 1), sobe 8 px |
| Traço lima no contorno do monitor | 700 ms | linear, sentido horário, revela o "V" |
| Pontos luminosos entre os nós | 420 ms | 32 px, no máximo 1 repetição |
| Crossfade do status da splash | 120 ms | textos reais, sem porcentagem |
| Check do "Pronto" | 180 ms | sem pausa artificial depois |
| Saída da splash | 140 ms | opacidade + escala 99%, ease-in |
| Hover (contorno eleva o brilho) | 120 ms | sem deslocar o layout |
| Pressionado | 70 ms / volta 100 ms | escala 98% |

Erro é sempre ícone + texto; sucesso é check + texto; nada
de retorno só por som. Movimento reduzido do sistema: só
opacidade rápida, mesmos estados e textos.

## O que esta branch aplicou

### 1. Tema — commit `7e67725`

Arquivo: `flutter/lib/common.dart`.

- `vdTextSecondary` `#64748B` → `#5A6C83` (valor atual do
  token na REA, piso de contraste). **Conferir:** textos de
  apoio nas telas claras.
- Tema claro: `scaffoldBackgroundColor` branco →
  `vdContentBg`; `cardColor` `grayBg` → `vdSurface`;
  `textTheme` claro com texto principal `vdTextDark` no
  lugar do `black87`. **Conferir:** fundo das telas claras
  no tom gelo do design, cards brancos.
- `ColorThemeExtension.light`: borda `#CCCCCC` →
  `MyTheme.vdBorder`. **Conferir:** bordas dos componentes
  compartilhados no tema claro.
- Link em conteúdo de diálogo: `Colors.blue` →
  `MyTheme.accent`. **Conferir:** qualquer diálogo com link.

### 2. Marca e runner — commit `0118188`

- `flutter/windows/runner/main.cpp`: nome reserva da janela
  `"RustDesk"` → `"Virtux Desk"` (o nome em execução vem do
  núcleo, ver desvio 3) e comentários ajustados.
  **Conferir:** título da janela principal e das janelas
  Instalar/Gerenciador de Conexão.
- `flutter/assets/icon.svg`: glifo azul do RustDesk
  (gradiente `#0071ff/#00bfe1`) substituído por cena vetorial
  simples do glifo V (verde sobre petróleo). O asset
  principal segue o `icon.png` oficial; o SVG é o fallback
  do `loadIcon()`. **Conferir:** ícone interno do app onde o
  PNG não é usado.
- Já estavam aplicados e foram mantidos: `ProductName` e
  `FileDescription` = "Virtux Desk" no `Runner.rc`, ícone
  do executável, ícone da bandeja (`res/tray-icon.ico`) e
  nome de exibição `kAppDisplayName` no Dart.

### 3. Home — commit `89a1ab30`

Arquivo: `flutter/lib/desktop/pages/desktop_home_page.dart`.

- `const borderColor` `#2F65BA` (azul RustDesk, último
  literal de marca fora do sistema vd na home) →
  `MyTheme.vdBorder`.
- A home já seguia o design da REA e **não mudou de
  estrutura**: sidebar vd de 232 px (petróleo no escuro,
  gelo no claro, item ativo com ponto lima), cartão do
  próprio aparelho (ID em destaque, senha com mostrar/
  ocultar, estado real do serviço), cartão de nova conexão
  (campo de ID + conectar na mesma altura de 48 px),
  recentes/dispositivos/favoritos nas seções da sidebar,
  menu e configurações completos do motor — nenhuma função
  removida, é reestilo. **Conferir:** abrir o app e navegar
  pelas seções da lateral.

### 4. Setup — commit `c1bc5d06`

Arquivos: `instalador/virtux-desk.iss`,
`instalador/boas-vindas.txt`, `instalador/LEIA-ME.md`.

Instalador Inno no modelo da REA, em 4 etapas:

1. Boas-vindas + resumo do produto (`boas-vindas.txt` via
   `InfoBeforeFile`: o que é, o que será instalado, avisos
   de UAC);
2. Local de instalação + opções **explicadas antes de
   ativar** (atalho na área de trabalho; serviço do Windows
   com o efeito descrito no texto da tarefa);
3. Revisão na página "Pronto para instalar" do Inno e
   instalação com a descrição da atividade atual; no
   `ssPostInstall`, regra de firewall **"Virtux Desk"** pro
   executável (elevação pontual, aviso com causa e ação se
   falhar) e serviço pelo mecanismo do próprio motor
   (`rustdesk.exe --install-service`, que pede a elevação
   dele mesmo), só se a tarefa estiver marcada;
4. Conclusão com a ação "Abrir o Virtux Desk agora"
   (`[Run]` postinstall) ou fechar.

Nome, versão (1.5.5) e publicador (Virtux Tech) vêm das
constantes do script e aparecem no cabeçalho e na
conclusão. Desinstalação (refeita em 22/12/2026, ver
"Correções pós-instalação real"): o desinstalador fecha o
app, remove serviço/firewall/registro num lote elevado
único via sc/netsh/reg (sem chamar o executável do app) e
apaga todo o conteúdo da pasta via `[UninstallDelete]`. Ícone do Setup:
`branding/virtux-desk.ico` oficial (o mesmo arquivo, byte a
byte, de `res/icon.ico` e do `app_icon.ico` do app); imagens
do assistente preparadas da arte oficial sem distorcer:
`instalador/wizard-grande.bmp` (164×314) e
`instalador/wizard-pequena.bmp` (55×55), fundo no petróleo
da marca. Montagem do pacote e compilação:
`instalador/LEIA-ME.md`. **Conferir:** compilar
o Setup, instalar numa máquina limpa, conectar pelo ID,
desinstalar e conferir serviço/regra/atalhos removidos.

### 5. Splash — commit `07b9e08b`

Arquivos: `flutter/lib/common/widgets/vd_splash.dart`
(novo) e `flutter/lib/main.dart` (home da janela principal
passa pelo `VdSplashGate`).

Splash compacta e centralizada sobre a home real, que monta
por baixo desde o primeiro frame — conforme a spec:
fundo petróleo com gradiente tonal sutil
(`vdPetrol` → `vdPetrolDeep`); marca em cena vetorial
(monitor com cursor e "V" — conceito da marca preservado)
com a linha lima de 2 px percorrendo o contorno do monitor
em 700 ms sentido horário e revelando o "V"; dois pontos
luminosos percorrendo 32 px entre dois nós (420 ms, 1
repetição) como indicador indeterminado — **sem
porcentagem**; status real abaixo do nome ("Iniciando",
"Verificando componentes", "Pronto") com crossfade de
120 ms; check discreto por 180 ms no "Pronto" e saída em
140 ms sem pausa artificial; erro para o movimento e
mostra mensagem legível com ação (tentar de novo /
continuar mesmo assim); movimento reduzido respeitado.

O "Pronto" verifica de verdade: primeiro frame da home
renderizado + a fonte de status do serviço
(`stateGlobal.svcStatus`, a mesma da barra lateral da home)
respondendo, com teto de 3,2 s pra nunca prender o usuário
(o app funciona sem o serviço; o estado real dele é o da
home). Correção de 22/12/2026: o boot real é rápido demais
e a animação nem aparecia; a pedido do dono a splash tem
**tempo mínimo visível de 1,8 s** (o carregamento é
simulado: traço e pontos rodam inteiros, sem porcentagem
inventada), e o teto de 3,2 s virou absoluto — no teto o
gate sai mesmo se o frame ou o serviço não responderem. **Conferir:** abrir o app e observar a abertura;
repetir com a preferência de movimento reduzido do Windows
ligada.

## Desvios (com o motivo)

1. **Nome do executável continua `rustdesk.exe`** e o
   `BINARY_NAME` não muda: o serviço, os scripts de
   empacotamento e a `librustdesk.dll` dependem desse nome
   (decisão registrada em `branding/BRANDING.md`). O nome
   de exibição é "Virtux Desk" em todas as superfícies.
2. **`Runner.rc`: `CompanyName` e `LegalCopyright`
   seguem "Purslane Tech Pte. Ltd."** — detentora do código
   original (AGPL), decisão registrada em
   `branding/BRANDING.md`. `InternalName`/`OriginalFilename`
   descrevem o binário real (`rustdesk.exe`).
   `ProductName`/`FileDescription` já são "Virtux Desk".
3. **Título da janela em execução vem do núcleo**
   (`get_rustdesk_app_name` → `APP_NAME`, hoje o
   identificador `VirtuxDesk`, sem espaço, substituído no
   passo de CI — ver `branding/BRANDING.md`). O runner só
   define o reserva, agora "Virtux Desk". Trocar o
   identificador mexeria em nome de serviço, pasta padrão e
   chaves de registro: fora do escopo de superfície.
4. **Splash é um gate no primeiro frame do app**, não uma
   janela nativa separada anterior ao processo como na REA
   (que tinha processo de overlay + porta de sinal). O
   runner do fork não tem esse processo; criá-lo mexeria no
   caminho de boot nativo. A animação de entrada/saída
   (opacidade + escala) é aplicada ao **conteúdo** da
   splash; a revelação da janela do SO é a do
   `window_manager`, sem fade próprio.
5. **A marca da splash é uma cena vetorial**, não o
   `icon.png` oficial: um raster não permite animar o
   traço do contorno. O conceito é o da marca (monitor,
   cursor, "V"); o PNG oficial segue como ícone do app,
   da bandeja e das telas internas.
6. **Instalador (Inno Setup)**: o assistente não aceita
   tema de cores (o chrome claro é do Inno) — a marca
   entra por ícone, imagens do assistente e textos. As
   imagens do assistente foram preparadas da arte oficial
   a pedido do dono (22/12/2026): `wizard-grande.bmp`
   (164×314) e `wizard-pequena.bmp` (55×55) em
   `instalador/`, com a arte centralizada sem esticar e o
   fundo completado no petróleo da marca — a decisão
   anterior de não usar `WizardImageFile` (a arte é
   quadrada e distorceria no espaço vertical) caiu com o
   preparo das imagens no tamanho certo; foco de teclado é o
   retângulo pontilhado nativo do Inno (não dá pra trocar
   por contorno de 2 px sem abandonar o assistente
   padrão); ordem de tabulação é a nativa; os tempos de
   hover/pressionado do sistema vd não se aplicam ao
   assistente (valem pra splash e pro app).
7. **Remoção do serviço na desinstalação é do
   desinstalador** (corrigido em 22/12/2026): o desenho
   original dependia do executável (`--uninstall-service`
   no `usUninstall`, com espera sem limite) e travava a
   desinstalação real; agora é `sc.exe` num lote elevado
   único, como na REA. Limpeza manual documentada em
   `instalador/LEIA-ME.md`.
8. **"Iniciar com o Windows" no fork é o serviço**
   (tarefa opcional explicada no Setup). Não há a tarefa
   de modo aplicativo por usuário (chave Run) da REA: no
   fork, quem recebe conexões é o serviço; sem ele, só com
   o app aberto — é isso que o texto da tarefa explica.
9. **Nenhuma afirmação de assinatura/certificação**: o
   Setup e os binários não são assinados enquanto a Virtux
   não fornecer o certificado; nenhuma tela diz o
   contrário (o SmartScreen pode avisar na 1ª execução).
10. **Microinterações vd fora da splash**: hover de
    120 ms, pressionado 98% (70/100 ms), erro/sucesso com
    ícone + texto valem nos componentes vd (rodadas
    anteriores) e na splash; widgets herdados do upstream
    que não foram reescritos mantêm o retorno nativo.
    Reescrever todos é o programa das Etapas, não desta
    aplicação.
11. **Mobile e Linux fora desta aplicação**: tokens e
    fonte são compartilhados e já valem lá das rodadas
    anteriores; runner Android/iOS, empacotamento Linux
    (`res/*.desktop`, `res/logo.svg` etc.) e a splash
    mobile não foram tocados — o foco é o desktop Windows
    (runner, setup e janela principal).

## Correções pós-instalação real (22/12/2026)

O dono instalou o `VirtuxDesk-Setup.exe` gerado desta
branch e reportou 4 defeitos. Causa e correção de cada um
(commits nesta branch, sobre o head `b73b997`):

1. **Configurações não abria** (de dentro do app).
   Causas: (a) o item Configurações da sidebar da home
   (`_buildVdShell` em `desktop_home_page.dart`) chamava
   `DesktopSettingPage.switch2page(tabKeys[0])` — indireção
   que depende dos registros GetX internos da página de
   configurações e engole qualquer falha em silêncio
   (try/catch + `debugPrintStack`, invisível em release): a
   aba podia nunca ser criada e o clique não fazia nada,
   sem erro na tela; (b) a aba Geral
   (`_GeneralState` em `desktop_setting_page.dart`, linha
   456) fazia `Get.find<RxBool>(tag: 'stop-service')` no
   inicializador de campo — se o registro feito pela home
   não existisse no momento da abertura, a exceção matava a
   página inteira ao abrir. Correção (commit `42c6d716`):
   a sidebar usa a entrada direta `DesktopTabPage.onAddSetting`
   (a mesma da engrenagem da barra de abas e do menu ⋮) e o
   `_General` usa a busca defensiva com fallback (mesmo
   padrão do `VdSidebar._svcStopped`).
2. **Splash rápida demais** — nem dava pra ver. Correção
   (commit `07fa6af7`): tempo mínimo visível de 1,8 s no
   `VdSplashGate` (`flutter/lib/common/widgets/vd_splash.dart`),
   com a animação completa e sem porcentagem; teto de 3,2 s
   absoluto como garantia de saída.
3. **Instalado pelo Setup, o app pedia pra instalar de
   novo.** Causa raiz no núcleo: `APP_NAME` virou
   `VirtuxDesk` na CI, mas o binário em disco continua
   `rustdesk.exe` (decisão do BRANDING.md) — e
   `get_install_info_with_subkey` (`src/platform/windows.rs`,
   linha 1505) montava o executável esperado como
   `{InstallLocation}\{APP_NAME}.exe` = `VirtuxDesk.exe`,
   que nunca existe: `is_installed()` era falso pra sempre,
   e os comandos de serviço (binPath, `taskkill`) miravam o
   mesmo nome errado. Agravante no Setup: ele é por usuário
   (`{localappdata}` + chave em HKCU) e o núcleo só lê
   `InstallLocation` em HKLM (prova nº 1:
   `HKLM\Software\VirtuxDesk\InstallState\VirtuxDesk`, a
   chave que o MSI do fork grava). Correção (commits
   `e7a6cfc3` e `6df377ef`): o núcleo usa o nome real do
   binário (`rustdesk.exe`, constante `APP_EXE_FILE_NAME`)
   na detecção, no rename da auto-instalação e nos
   `taskkill`; o Setup grava o `InstallLocation` na chave
   InstallState via elevação pontual (um UAC pro `reg.exe`)
   ANTES de instalar o serviço, e o `AppId` do Inno virou o
   GUID que o núcleo procura (constante `IS1` no núcleo).
   O nome do serviço continua `VirtuxDesk` (identificador),
   e o executável continua `rustdesk.exe` (arquivo).
4. **Desinstalação pelo Configurações do Windows abria
   uma janela branca e não concluía.** Causas: o
   desinstalador não fechava o app aberto (a janela perdia
   os arquivos no meio e ficava branca, e a remoção travava
   em arquivo em uso); a remoção do serviço era delegada ao
   executável (`rustdesk.exe --uninstall-service` com
   `ewWaitUntilTerminated`, espera sem limite sobre um
   caminho que pode bloquear por dentro e que mirava o
   caminho/nome errados); não havia `[UninstallDelete]`,
   então arquivos de execução e restos ficavam na pasta; e
   a remoção da regra de firewall no `usPostUninstall`
   podia deixar um UAC pendurado no fim. Correção (commit
   `7a5ad770`): no `usUninstall` o desinstalador fecha o
   app (`taskkill`), roda UMA limpeza elevada (sc
   stop/delete do serviço, netsh pras duas regras, reg
   delete da InstallState) e só então o Inno apaga os
   arquivos; `[UninstallDelete]` esvazia e remove a pasta.
   Se a elevação for recusada, a desinstalação termina
   mesmo assim e o resíduo fica documentado no
   `instalador/LEIA-ME.md`.

## Pendente pra build (fora desta branch)

- Disparar o build pelo workflow do próprio fork e conferir
  numa máquina real: abertura com a splash (agora com o
  mínimo de 1,8 s), título da janela, home, conexão pelo
  ID, e o Setup compilado (instalar → conectar →
  desinstalar limpo).
- Reteste das correções de 22/12/2026 em máquina real:
  abrir Configurações pela sidebar; instalar pelo Setup
  aceitando os UACs e abrir o app (não pode pedir pra
  instalar de novo; o serviço `VirtuxDesk` tem que existir
  apontando pro `rustdesk.exe` da pasta do usuário);
  desinstalar pelo Configurações do Windows com o app
  ABERTO (a janela fecha, a desinstalação termina, a pasta
  some e o serviço some).
- O `flutter test` dos testes da interface (incl. qualquer
  teste que importe `main.dart`) roda no CI do fork; esta
  aplicação não executou build local.

## Logos oficiais aplicadas (22/12/2026)

Ordem do dono: toda superfície de marca do software usa os
assets oficiais registrados em `branding/BRANDING.md`, sem
aproximações. Auditoria feita comparando o SHA-256 de cada
binário no lugar de uso com o arquivo oficial de `branding/`:

| Superfície | Antes | Depois (asset oficial) |
| --- | --- | --- |
| Ícone interno do app — `loadIcon()` em `flutter/lib/common.dart`, usado na sidebar (`vd_sidebar.dart`), em `server_page.dart` e em `tabbar_widget.dart` | `assets/icon.png` oficial, mas com fallback pra cena vetorial `assets/icon.svg` (aproximação criada nesta branch) | Só o oficial: `flutter/assets/icon.png` = `branding/01-icone-app.png` (hash idêntico). O fallback vetorial saiu do caminho da marca: se o PNG falhar, nenhum símbolo substituto é exibido |
| Arquivo `flutter/assets/icon.svg` | Cena vetorial do glifo V criada nesta branch (commit `0118188`) | **Removido do repo**: a única referência no código era o fallback do `loadIcon()`. Os `assets/*.svg` de estado de conexão (`secure.svg`, `insecure.svg`, `secure_relay.svg`, `insecure_relay.svg`, usados por `model.dart`) e os de plataforma não são marca e não mudaram |
| Splash — `flutter/lib/common/widgets/vd_splash.dart` | A cena vetorial desenhada (`_VdMarcaPainter`) era também o quadro de repouso da marca | A animação do traço continua (vetorial por necessidade técnica), mas no trecho final do traço a cena faz crossfade pra logo oficial `flutter/assets/icon.png` (= `branding/01-icone-app.png`), que passa a ser o quadro de repouso da marca. Isto substitui o desvio 5 no ponto do quadro de repouso |
| Logo horizontal — `loadLogo()` (home em `desktop_home_page.dart`, tela Sobre em `desktop_setting_page.dart`) | `assets/logo.png` | Já era o oficial: `flutter/assets/logo.png` = `branding/02-logo-horizontal.png` (hash idêntico). Sem mudança |
| Ícone do executável e da janela — `flutter/windows/runner/Runner.rc` → `resources/app_icon.ico` | `app_icon.ico` | Já era o oficial: hash idêntico a `branding/virtux-desk.ico`. Sem mudança |
| Ícone da bandeja — `src/tray.rs` | Em execução, `data/flutter_assets/assets/icon.png`; embutido, `res/tray-icon.ico` | Já eram os oficiais: o PNG é o `icon.png` oficial acima e `res/tray-icon.ico` tem hash idêntico a `branding/virtux-desk.ico`. Sem mudança |
| `res/icon.ico` e `res/icon.png` (serviço/instalador) | — | Já eram os oficiais (hash idêntico a `branding/virtux-desk.ico` e a `branding/01-icone-app.png`). Sem mudança |

### Pendência que continua

- `flutter/assets/logo_dark.png` **não existe** no repo: é a
  logo horizontal oficial com a wordmark clara, pro tema
  escuro (arquivo exato descrito em `branding/BRANDING.md`,
  na pendência da Etapa 10). Enquanto ele não entrar por
  upload web (o conector não envia binários), o `_Logo` de
  `common.dart` mantém a placa clara sob a logo no tema
  escuro. Nenhuma arte nova foi fabricada pra cobrir essa
  falta.

## Reinvestigação (22/12/2026, 2ª rodada) — o que estava errado DE VERDADE

O dono instalou o Setup da build `f598c9bf` (run 51148690323 +
instalador 51160461990) e reportou que dois defeitos da 1ª rodada
PERSISTIAM em máquina real: Configurações não abria e o aviso de
instalar continuava. A reinvestigação refez o caminho inteiro dos
dois, sem presumir as correções anteriores.

### A. Configurações não abria — a causa era a SPLASH, não a entrada

Todas as entradas de Configurações da janela principal convergem
pra `DesktopTabPage.onAddSetting` → `Get.find<DesktopTabController>()`:
o item da `VdSidebar` (home vd), a engrenagem da barra de abas
(`desktop_tab_page.dart`), o menu ⋮ (`buildPopupMenu` da home), a
engrenagem do modo outgoing-only e o lápis de trocar senha (os dois
últimos via `DesktopSettingPage.switch2page`, que por dentro chama
o mesmo `onAddSetting`). A troca da chamada da sidebar na 1ª rodada
(commit `42c6d716`) era correta, mas inócua: o problema estava a
montante, no registro do qual TODAS dependem.

O `VdSplashGate` (`flutter/lib/common/widgets/vd_splash.dart`),
ao concluir, trocava a raiz da árvore retornada: durante a splash
era `Stack(filho, overlay)`; no fim, `return widget.child` direto.
Com a troca de tipo na raiz, o Flutter desmonta a primeira
`DesktopTabPage` e infla uma nova NO MESMO frame: o construtor do
novo `_DesktopTabPageState` roda `Get.put<DesktopTabController>()`
na fase de build, e o `dispose()` do estado antigo — que roda no
fim do frame, na finalização da árvore — executava
`Get.delete<DesktopTabController>()` DEPOIS, apagando o registro
do controller NOVO. Daí até o fim da sessão,
`Get.find<DesktopTabController>()` lança "not found";
`onAddSetting` captura a exceção e só faz `debugPrintStack`
(invisível em release): o clique não fazia nada, sem erro em tela
nenhuma. Era 100% reproduzível em código: toda abertura do app
passa pela saída da splash.

Correção (commits `4f8d89c0`/`2372c8c8`/`989b38db` no gate e
`36e20b04` na página de abas):
- o gate mantém a MESMA `Stack` a vida inteira; ao concluir,
  retorna `Stack(children: [widget.child])` — o filho fica no
  slot 0 sob o mesmo pai, o elemento nunca é desmontado, o
  registro e o estado da home sobrevivem à saída da splash;
- defesa em profundidade: o `dispose()` de
  `_DesktopTabPageState` só apaga o registro se ele ainda
  apontar pro controller DESTE estado (`identical(...)`), então
  nenhuma remontagem futura volta a apagar o registro vivo.

Prova (raciocínio fechado, sem depender de olho): com a Stack
estável não existe remontagem no caminho de boot; e mesmo se
algum outro pai remontar a página, o guard de identidade torna
estruturalmente impossível um dispose velho apagar o registro
novo — o único `Get.delete<DesktopTabController>()` do app é
esse dispose. As duas camadas juntas fecham o caminho inteiro
do clique à tela.

### B. Aviso de instalar — três camadas, e a 1ª rodada só viu uma

Quem mostra o aviso é `buildHelpCards` na home
(`desktop_home_page.dart`): com `mainIsInstalled()` falso mostra
o cartão `install_tip`; com instalado verdadeiro mas
`mainIsInstalledDaemon()` falso, o cartão `install_daemon_tip`.
`mainIsInstalled()` = `is_installed()` do núcleo = existe
`{InstallLocation}\rustdesk.exe`, com o `InstallLocation` lido
das sondagens de `get_valid_subkey()` — TODAS em HKLM.

1. **A escrita do InstallState caía no Wow6432Node.** O Setup é
   Inno em modo de instalação 32 bits (sem
   `ArchitecturesInstallIn64BitMode`), então o `{sys}` dele é o
   SysWOW64 e o `reg.exe` lançado no `ssPostInstall` é 32 bits:
   a escrita em `HKLM\Software` é redirecionada pelo WOW64 pra
   `HKLM\Software\Wow6432Node\VirtuxDesk\InstallState\...`. A
   correção da 1ª rodada (commit `6df377ef`) gravou a chave
   certa pelo processo errado: `get_valid_subkey()` NÃO tinha
   sondagem de InstallState no Wow6432Node (só tinha pro
   `{GUID}_is1` de desinstalação) e o núcleo, 64 bits, lê a
   vista nativa. Registro invisível → caminho padrão
   `C:\Program Files\VirtuxDesk` → `is_installed()` falso.
2. **A chave que o Inno SEMPRE grava é em HKCU e o núcleo nunca
   lê HKCU.** Instalação por usuário
   (`PrivilegesRequired=lowest`): a chave de desinstalação do
   Inno (`...Uninstall\{54E86BC2-...}_is1`, com
   `InstallLocation`) fica em `HKEY_CURRENT_USER`. As sondagens
   IS1 do núcleo são todas HKLM — mortas pra este instalador.
   Sem a escrita elevada do item 1, não havia NENHUMA ponte
   entre a instalação e a detecção (e se o dono recusasse o
   UAC do reg.exe, nem a ponte errada existia).
3. **O "sucesso" da instalação do serviço era falso.** O
   `--install-service` deriva caminho/executável da mesma
   detecção quebrada, e o código de saída não prova nada:
   `install_service()` retorna SEM encerrar o processo quando
   falha, e o `core_main` sai com código 0 nos dois casos. O
   Setup logava "serviço instalado" mesmo sem serviço — e sem
   serviço, mesmo com a detecção certa, o cartão
   `install_daemon_tip` continuaria aparecendo.

Correção (commits `7809f2d5` no núcleo e `58c2e6fd` no Setup):
- núcleo: `get_valid_subkey()` ganha a sondagem do InstallState
  no Wow6432Node (resgata inclusive as instalações já feitas
  pelo Setup anterior, cuja escrita está lá);
- núcleo: `get_install_info()` ganha um último recurso —
  `InstallLocation` da chave de desinstalação do Inno em HKCU
  (a que o Inno sempre grava, sem elevação), aceito só com o
  executável presente no caminho; a subkey retornada continua
  a de HKLM de propósito (os outros leitores dela são HKLM);
- Setup: `RegistrarLocalInstalacao()` usa o reg.exe NATIVO via
  `{sysnative}` (a chave canônica nasce na vista certa daqui
  pra frente); a limpeza da desinstalação roda pelo cmd 64
  bits e apaga o InstallState das DUAS vistas;
- Setup: depois do `--install-service`, quem decide sucesso é
  `sc query VirtuxDesk` (`ServicoForkExiste`); sem serviço, o
  aviso ao usuário é o de falha, não o log de sucesso.

Prova: o caminho da decisão está fechado no código (cartão →
FFI → `is_installed`/`is_installed_daemon` → sondagens), e cada
camada nova é conferível na máquina real com comandos de
leitura, sem depender de olho na tela:
`reg query "HKLM\Software\VirtuxDesk\InstallState\VirtuxDesk" /v InstallLocation`,
`reg query "HKLM\Software\Wow6432Node\VirtuxDesk\InstallState\VirtuxDesk" /v InstallLocation`,
`reg query "HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\{54E86BC2-6C85-41F3-A9EB-1A94AC9B1F93}_is1" /v InstallLocation`
e `sc query VirtuxDesk`. Basta UMA das três primeiras existir
apontando pra pasta do usuário pro app se reconhecer instalado.

### Ressalva da hipótese do download antigo (não descartada)

O Setup corrigido da 1ª rodada tem 25.300.216 bytes; o primeiro
Setup tinha 25.109.499. Se o dono instalou um download antigo da
pasta Downloads, os dois defeitos apareceriam iguais (a splash
antiga tinha o mesmo defeito de remontagem e a detecção antiga,
as mesmas sondagens). A conferência é o tamanho do arquivo
`VirtuxDesk-Setup*.exe` mais recente na pasta Downloads dele —
não foi possível fazê-la nesta rodada (PC inacessível). As
correções desta rodada são necessárias nos dois casos: são
defeitos reais do código novo, provados por leitura.

### Nota de concorrência

Durante esta rodada, a missão de reformulação visual commitou
em paralelo na mesma branch (`16b0050c` splash premium,
`3265753c` contraste). A correção do gate foi reaplicada sobre a
splash reformulada preservando o trabalho dela (incl. o token
`vdErrorOnDark`): o arquivo final `vd_splash.dart` é
reformulação + contraste + gate estável (commit `989b38db`).

## Reformulação visual pós-teste (22/12/2026)

Reprovação do dono no teste real: abertura "parecendo Windows
XP", letras sumindo no tema escuro e janela abrindo no canto.
Três temas, um commit por tema, sem remover nenhuma função.

### Referências estudadas (tema 1)

- **Linear**: contenção; motion de 200–300 ms; curva-assinatura
  `cubic-bezier(0.16, 1, 0.3, 1)` (easeOutExpo); movimento só
  quando comunica algo.
- **Raycast e utilitários desktop premium**: ease-out nas
  entradas, ease-in nas saídas ("instant-but-smooth");
  profundidade por camadas de fundo, não por decoração.
- **AnyDesk / TeamViewer**: abrem direto na janela funcional,
  sem cerimônia — a splash é uma cortina sobre a home já
  montada, não uma tela de loading separada.
- **Guias de splash**: casar com a primeira tela real, um único
  beat de marca, nenhum indicador de progresso falso. O piso de
  1,8 s e o teto de 3,2 s definidos pelo dono permanecem.

### Tema 1 — Splash premium (commit `16b0050c`)

`flutter/lib/common/widgets/vd_splash.dart` reescrito:

- Entrada escalonada na curva expo: fundo em 140 ms, marca sobe
  10 px em 380 ms, título, status.
- Traço do contorno em 900 ms `easeInOutCubic`, linha de 2,5 px
  sobre contorno base mais fraco; brilho radial petróleo atrás
  da marca (profundidade por camada, sem cor nova).
- Crossfade pra logo oficial com contra-escala (desenho
  1→0,97; PNG 1,04→1, 100 px): o frame de repouso é o arquivo
  oficial, nunca o desenho.
- Indicador novo: linha fina com segmento lima varrendo
  (sweep), no lugar dos dois pontos saltitantes. Sem
  porcentagem: nada aqui tem progresso mensurável.
- Slot de status com altura fixa de 96 px: o estado de erro
  (mensagem + ações) não desloca o layout.
- Saída: cortina que sobe, 300 ms ease-in, deriva de 14 px +
  fade, revelando a home já renderizada embaixo.
- Integração com a 2ª rodada de correções: o gate NÃO troca a
  raiz da árvore ao concluir (Stack mantida, filho no slot 0) —
  o fix estrutural da reinvestigação (`2372c8c8`, `989b38db`,
  `1c4ee0ed`) está preservado nesta reformulação. Era ele a
  causa real de "Configurações não abre": a remontagem do
  `DesktopTabPage` apagava o registro vivo do controller.

### Tema 2 — Contraste WCAG (commit `3265753c`)

Auditoria calculada (WCAG 2.x) de todos os textos dos temas
escuro e claro nas telas principais (home, configurações,
dispositivos, sessão). Alvo AA: 4,5:1 texto normal, 3:1 texto
grande/ícone. Identidade das cores preservada; mudaram valores
e opacidades pontuais.

| Elemento | Antes | Depois |
|---|---|---|
| Hint/placeholder no escuro (vdTextOnDark 45%) | 3,92–4,19:1 | 62% → 5,74–6,34:1 |
| Texto desabilitado no escuro (38%) | 3,21–3,38:1 | 58% → 5,21–5,73:1 |
| vdTextSecondary #5A6C83 sobre fundos escuros | 2,65–3,09:1 | textTheme escuro declara cor explícita (vdTextOnDark); secundário no escuro não usa mais esse token |
| Accent #016A7E sobre escuro | 2,28–2,66:1 | novo `vdAccentOnDark` #4FB3C4 → 5,82:1 |
| labelLarge escuro (accent 80%) | 1,72–1,89:1 | vdAccentOnDark sólido; no claro, accent sólido |
| textTheme escuro sem cores declaradas | cor indefinida nas cadeias `?.color` | cores explícitas em todo o textTheme escuro |
| vdError #DC4545 | 3,38–3,94:1 (escuro), 3,83–4,22:1 (claro) | #C23333 → 5,08:1 no claro; novo `vdErrorOnDark` #F28B82 → 5,96–6,96:1 no escuro; helper `MyTheme.vdErrorTextOf(context)` |
| vdWarn #D99B24 no claro | 2,20–2,42:1 | #B57E14 → 3,25:1 (claro), 4,36:1 (escuro) — uso como ícone/gráfico |
| Desabilitado no claro (vdTextSecondary 38%) | 1,67:1 | vdTextDark 65% → 4,98:1 |
| Não selecionado no claro (55%) | 2,16:1 | 85% → 3,67:1 (texto grande de aba) |

Telas corrigidas no uso: settings (muted do cartão Network
white38→white60; erros via `vdErrorTextOf`), home (opacidades
0.5→0.65 em engrenagem, rótulos "ID" e "One-time Password",
more_vert), peer_card (greyStyle 0.6→0.7, nota white38→white70),
server_page e remote_toolbar (erro theme-aware).

Trade-off registrado: o vdError como ponto gráfico de estado
no escuro fica ~2,6:1, sempre acompanhado de rótulo de texto
legível ao lado — nunca é a única sinalização.

### Tema 3 — Janela centralizada (commit `747ef790`)

- Causa: `flutter/windows/runner/main.cpp` criava a janela na
  work area + (10, 10) e exibia na hora; a restauração em Dart
  aceitava interseção de só 10×10 px como "visível", então uma
  posição salva no canto (ou num monitor desconectado) vencia
  pra sempre.
- `main.cpp`: a janela principal é CRIADA centralizada na work
  area do monitor principal (CM e install seguem como estavam).
  O primeiro frame, a splash, já nasce no centro.
- `common.dart` (`_adjustRestoreMainWindowOffset`): a posição
  salva só vale com interseção ≥100×100 E o canto superior
  esquerdo (barra de título) dentro de uma tela conectada;
  senão retorna null e o Dart centraliza. Sem posição salva, o
  Dart já centralizava — agora o nativo concorda.

### Conferência visual pendente (máquina real)

Nada disto foi compilado nesta VM (sem toolchain). Depende do
próximo Setup instalado no PC do dono:

- Splash: fluidez das curvas, sweep e cortina de saída em
  monitor comum; tempo percebido dentro do piso/teto.
- Contraste: legibilidade real dos textos secundários no tema
  escuro e dos novos vdError/vdWarn nos dois temas.
- Janela: primeira abertura sem posição salva (instalaçao
  limpa) e restauração com o segundo monitor desconectado.
