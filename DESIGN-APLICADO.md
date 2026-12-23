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
| Petróleo `vdPetrol` | `#012933` | base da marca, sidebar (sólida), fundo da splash |
| Petróleo profundo `vdPetrolDeep` | `#01222A` | base do gradiente da splash, texto sobre o lima |
| Petróleo claro `vdPetrolLight` | `#0A3D4D` | contorno base da marca, temas de abas legados |
| Verde `vdLime` | `#ABDF2E` | ação primária, foco no escuro, traço da splash, check de sucesso |
| Fundo claro `vdContentBg` | `#F6F8FA` | fundo das telas claras (paleta do dono, redesign da Home) |
| Superfície `vdSurface` | `#FFFFFF` | cards no claro |
| Texto principal `vdTextDark` | `#15252B` | texto no claro |
| Texto secundário `vdTextSecondary` | `#52636D` | texto de apoio no claro (5,9–6,2:1) |
| Borda `vdBorder` | `#E2E8EC` | bordas no claro |
| Fundo escuro `vdDarkBg` | `#0D1417` | fundo das páginas no escuro |
| Superfície escura `vdDarkSurface` | `#141E22` | superfícies escuras (campos, menus, diálogos) |
| Superfície elevada `vdSurfaceElevated` | `#1B282D` | cards no escuro |
| Borda escura `vdBorderDark` | `#29373C` | bordas e divisores no escuro |
| Texto sobre escuro `vdTextOnDark` | `#F5F7FA` | texto no escuro e na splash |
| Texto secundário escuro `vdTextSecondaryOnDark` | `#A4B4BC` | texto de apoio e hints no escuro (7,1–7,9:1) |
| Erro `vdError` | `#C23333` | erro/destrutivo no claro (ícones, pontos e texto) |
| Erro no escuro `vdErrorOnDark` | `#F28B82` | texto de erro no escuro |
| Aviso `vdWarn` | `#B57E14` | avisos (ícone + texto) |
| Estados `vdHoverOnDark`/`vdDownOnDark`/`vdSelectionOnDark` | branco 8% / branco 12% / lima 16% | hover, pressionado e seleção sobre o escuro |
| Estados `vdHoverOnLight`/`vdDownOnLight`/`vdSelectionOnLight` | `#15252B` 6% / 10% / `#012933` 10% | hover, pressionado e seleção sobre o claro |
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

## Redesign da Home (22/12/2026, rodada própria)

Escopo: só a Home (sidebar, cabeçalho, card Seu Dispositivo,
campo de conexão e recentes), na spec fechada pelo dono:
acabamento B (Premium) com organização A (Minimalista),
paleta da tabela do dono, decisões fechadas dele mandando
sobre a proposta e o pacote do ChatGPT. Splash,
Dispositivos, Configurações, Sessão, Login, núcleo Rust e
instalador intocados. Nenhuma função removida.

### O que mudou, por commit

| Commit | Tema |
| --- | --- |
| `b0ab96e8` | Paleta do dono nos tokens `vd*` e nos temas; tokens de estado (hover/pressionado/seleção); hint escuro sólido; anel de foco claro em petróleo |
| `2f5a026f` | Sidebar 208px sólida, seleção com um sinal só, conta/login no rodapé |
| `40cbdf10` | Cabeçalho enxuto (sem breadcrumb, título 22) e status só na sidebar |
| `141baa77` | Card Seu Dispositivo: superfície elevada, rótulos 12px, ações da senha rotuladas |
| `9db86f97` | Recentes sem a segunda busca; cabeçalho de colunas e alternância grade/lista nos tokens |
| `ed38bb65` | Linha de recentes (PeerTableRow) elegante nos tokens novos |
| `23599e9a` | Chave de tradução do placeholder do campo unificado (en + pt_BR) |
| `06f2738e` | Campo unificado de conexão na superfície do tema |
| `8d05ad7f` | Painel somente entrada com o acento lima e a paleta nova via tokens |

Detalhes por peça:

- **Paleta**: os valores-base são os da tabela do dono
  (escuro #0D1417/#141E22/#1B282D/#29373C/#F5F7FA/#A4B4BC,
  sidebar #012933, ação #ABDF2E; claro
  #F6F8FA/#FFFFFF/#E2E8EC/#15252B/#52636D). Os estados que
  faltavam (hover, pressionado, seleção, desabilitado, foco)
  vieram do documento de direção visual adaptados a esses
  valores. O tema escuro trocou as bordas de `vdPetrolLight`
  pra `vdBorderDark` e as superfícies elevadas (chips,
  snackbar, indicadores) pra `vdSurfaceElevated`; o fundo
  das páginas escuras virou `vdDarkBg`. O hint escuro, que
  era texto com 62% de opacidade, virou o token sólido
  `vdTextSecondaryOnDark`. O anel de foco do tema claro
  trocou o lima (não lê como indicador sobre superfície
  clara) pelo petróleo; no escuro segue lima.
- **Sidebar**: 232 → 208px expandida (64px recolhida,
  como era), fundo em petróleo sólido sem gradiente,
  seleção com um sinal só (fundo branco 10%; a bolinha lima
  saiu dos dois modos), hover no token de estado e curva
  easeOutExpo `Cubic(0.16, 1, 0.3, 1)`. Novo item de
  conta/login no rodapé, acima do status: deslogado mostra
  "Entrar" e abre o `loginDialog()` que já existia; logado
  mostra o nome do usuário e um menu com "Sair"
  (`logOutConfirmDialog()`), espelhando a seção de conta
  das Configurações.
- **Status do serviço**: agora aparece num lugar só, o
  rodapé da sidebar. Saíram a linha de status do cabeçalho
  e a bolinha do card Seu Dispositivo (e os helpers
  `_vdStatusText`/`_vdStatusDotColor`, que só serviam a
  elas). A flag `stop-service` continua registrada pra
  sidebar. Avisos contextuais (instalação recomendada,
  erros do sistema) seguem nos cards inferiores da Home,
  como estavam: são o aviso quando algo impede a conexão.
- **Cabeçalho**: sem breadcrumb (a sidebar já diz a
  seção); título de página 22px w600.
- **Card Seu Dispositivo**: superfície elevada no escuro
  (#1B282D) e branca no claro, borda no token, padding
  uniforme de 20px. Rótulos de campo em 12px w600 na cor
  secundária sólida; ID em 28px tabular; copiar o ID ganhou
  o tooltip que faltava. A senha temporária mantém olho,
  copiar e o atalho de segurança (lápis), e o "gerar outra
  senha" virou botão rotulado (ícone + "Atualizar senha")
  chamando a mesma `mainUpdateTemporaryPassword`.
- **Campo unificado de conexão**: o card saiu do gradiente
  petróleo e virou superfície do tema com borda no token,
  igual ao card Seu Dispositivo. O rótulo separado
  "ID Remoto" saiu: o campo único tem ícone de busca e o
  placeholder "Conectar por ID, nome ou dispositivo
  conhecido", com borda de foco no anel do tema. O
  autocomplete sobre `AllPeersLoader` (casa ID, usuário,
  hostname e alias) já existia e ficou; texto, ícones de
  limpar/colar e placeholder agora seguem o tema (antes
  eram escuros fixos, feitos pro fundo branco antigo). O
  menu da seta (transferir arquivo, câmera, terminal,
  túnel TCP e pedir aprovação) e o `onConnect` ficaram
  intactos; o botão Conectar segue lima com texto petróleo,
  agora com 48px e raio 12.
- **Recentes na Home**: lista elegante sobre os mesmos
  dados e componentes de sempre (`RecentPeersView` +
  `PeerTableRow`, sem estado nem controlador novo). A
  linha ganhou hover nos tokens de estado, raio 12 e
  respiro de 16px alinhado ao cabeçalho de colunas (11px,
  cor secundária); nome do computador é o elemento
  primário, ID tabular e status na cor secundária, seta de
  conectar com tooltip e menu de contexto como estavam.
- **Movimento**: curva easeOutExpo do documento de direção
  na seleção da sidebar; hover da linha de recentes em
  120ms; tudo respeitando o movimento reduzido do sistema
  pelos mecanismos que os componentes já tinham
  (`MediaQuery.disableAnimations`).

### Deduplicações aplicadas (antes × depois)

| # | Duplicação | Antes | Depois |
| --- | --- | --- | --- |
| D1 | Status do serviço na Home | 3 ocorrências (rodapé da sidebar, linha do cabeçalho, bolinha do card) | 1 (rodapé da sidebar) |
| D2 | Busca de dispositivos | 2 campos (Home + Dispositivos), mesmo estado global | 1 campo (Dispositivos); na Home, o campo unificado de conexão cobre a busca por ID/nome/conhecidos |
| D5 | Sinais de seleção na sidebar | 2 (fundo + bolinha lima) | 1 (fundo) |
| D13 (parcial) | Acento antigo `#016A7E` no caminho da Home | botão Conectar, caixa de seleção da linha, barras do painel estreito | tokens vd (lima/petróleo); o acento resta fora da Home (diálogo de senha permanente e outras telas) |

### Contraste final dos pares usados na Home (WCAG)

Calculado sobre os valores finais dos tokens; AA pede
4,5:1 pra texto normal e 3:1 pra texto grande/componente.

| Par | Razão | Uso |
| --- | --- | --- |
| #F5F7FA sobre #0D1417 | 17,3:1 | texto principal, fundo escuro |
| #F5F7FA sobre #141E22 | 15,8:1 | texto principal, superfície escura |
| #F5F7FA sobre #1B282D | 14,1:1 | texto principal, cards escuros |
| #A4B4BC sobre #141E22 | 7,9:1 | secundário/hints, superfície escura |
| #A4B4BC sobre #1B282D | 7,1:1 | secundário, cards escuros |
| #ABDF2E sobre #141E22 | 10,8:1 | ação/destaque no escuro |
| #01222A sobre #ABDF2E | 10,6:1 | texto do botão Conectar |
| branco sobre #012933 | 15,4:1 | texto da sidebar |
| #15252B sobre #FFFFFF | 15,8:1 | texto principal, claro |
| #15252B sobre #F6F8FA | 14,8:1 | texto principal, fundo claro |
| #52636D sobre #FFFFFF | 6,2:1 | secundário, claro |
| #52636D sobre #F6F8FA | 5,9:1 | secundário, fundo claro |
| #012933 sobre #F6F8FA | 14,4:1 | anel de foco e destaque no claro |
| #4FB3C4 sobre #141E22 | 6,9:1 | `vdAccentOnDark` (links no escuro) |
| #F28B82 sobre #141E22 | 7,1:1 | texto de erro no escuro |
| #C23333 sobre #FFFFFF | 5,5:1 | texto de erro no claro |
| desabilitado escuro (58% de #F5F7FA sobre #141E22) | 6,1:1 | controles desabilitados |
| desabilitado claro (65% de #15252B sobre #F6F8FA) | 4,9:1 | controles desabilitados |

Bordas (#29373C e #E2E8EC) são decorativas e ficam abaixo
de 3:1, como em qualquer sistema de design escuro; nenhum
significado depende só delas (foco tem anel próprio, status
tem ponto + texto, erro tem ícone + texto).

### Desvios que restaram (com motivo)

1. **Coluna "última conexão" dos recentes não existe**:
   o modelo `Peer` dos recentes não guarda data/hora da
   última conexão (conferido em `peer_model.dart`); exibir
   exigiria mudar o núcleo/config, fora do escopo. A linha
   mostra computador, ID, status e ações contextuais.
2. **Ícones Lucide não entraram**: o `pubspec.yaml` não
   tem pacote Lucide e esta rodada não adiciona dependência
   nova (mexe em build). Os ícones seguem Material outlined
   (linha, consistentes). Trocar é plugar o pacote e mapear
   os nomes, sem mudar layout.
3. **Altura da linha de recentes (45px) mantida**: quem
   fixa é o `_PeersView`, compartilhado com a lista de
   Dispositivos; mudar aqui mudaria Dispositivos junto, e
   a vez daquela tela vem depois, com avaliação do dono.
4. **Modo somente entrada**: a estrutura compacta própria
   (janela estreita de 280px, sem sidebar) ficou; ele
   herda a paleta nova pelos tokens e as barras de acento
   viraram lima. A reorganização visual dele fica pra
   rodada própria, junto das outras telas.
5. **Alternância grade/lista mantida na Home**: é função
   existente e usa o mesmo estado global de Dispositivos
   (sem duplicar controle); removê-la da Home tiraria uma
   função que o dono usa, o que a spec proíbe.
6. **Chave nova de tradução só em en/pt_BR**: padrão das
   chaves próprias do produto; os demais idiomas caem pro
   inglês até alguém traduzir.
7. **Botão "gerar outra senha" sem a rotação do ícone**:
   o widget de rotação envolvia só o ícone; com o rótulo
   visível, a rotação do conjunto ficaria estranha. A ação
   é exatamente a mesma.
8. **`VdSidebar` é compartilhado**: as mudanças de sidebar
   (largura, seleção, conta no rodapé) valem onde o
   componente aparece, não só na Home.

### Conferência visual pendente (máquina real)

Nada aqui foi conferido em render real; conferir no app
instalado, nos dois temas: sidebar a 208px com seleção e
rodapé de conta/status; card Seu Dispositivo e campo
unificado lado a lado (e empilhados abaixo de 700px);
placeholder e foco do campo unificado; recentes em lista e
em grade; janela estreita (sidebar recolhida a 64px);
modo somente entrada. O dropdown do autocomplete do campo
unificado merece um clique real: ele foi reenvolvido num
`Obx` pra borda de foco reagir ao foco, e o comportamento
da lista de sugestões precisa ser confirmado ao vivo.

## Atualizador herdado DESARMADO + logo do instalador (23/12/2026)

Incidente que motivou a rodada (prova em máquina real, PC do
dono): o Setup com a Home nova foi instalado; o app abriu,
avisou que a versão estava antiga e mandou atualizar; a
atualização rodou de madrugada (arquivos da pasta de
instalação sobrescritos às 01:05–01:08), apagou a pasta
`data` (onde mora a interface Flutter; sem ela o app não
abre), criou um atalho `VirtuxDesk.lnk` na Área de Trabalho
Pública e o programa parou de abrir. Ou seja: a build oficial
do RustDesk se instalou por cima do Virtux Desk.

### Caminhos de atualização que existiam (antes)

A trava de 18/12/2026 (commit `cbf3342e4d`) tinha cortado só
a ponta: `do_check_software_update()` (`src/common.rs:1189`)
retorna cedo e nunca preenche `SOFTWARE_UPDATE_URL`. Todo o
resto da máquina seguia armado, e nenhuma guarda de "cliente
customizado" protege o fork: o `APP_NAME` segue `RustDesk`
(decisão de marca registrada neste mapa), logo
`is_custom_client()` (`src/common.rs:2726`) é **falso** e os
atalhos `if is_custom_client() { return }` não valem pra nós.

1. **Check da UI (Flutter e Sciter)** —
   `check_software_update()` (`src/common.rs:1069`) lia a
   opção `enable-check-update` e disparava a thread de
   `do_check_software_update()`. Chamadores:
   `src/flutter_ffi.rs:1829` (`main_get_software_update_url`,
   chamado pelo Dart 1s após abrir, em
   `flutter/lib/common.dart` `checkUpdate()`) e
   `src/ui.rs:105` (UI Sciter).
2. **Check automático no processo de serviço** —
   `RendezvousMediator::start_all`
   (`src/rendezvous_mediator.rs:325`, Windows, instalado,
   modo servidor) chamava `updater::start_auto_update()`, que
   subia a thread `start_auto_update_check_`
   (`src/updater.rs:152`): primeira checagem 30s após subir
   e depois **diariamente**, via `check_update(false)`.
3. **Execução automática** — `check_update()`
   (`src/updater.rs:187`): com `allow-auto-update` ligado,
   lia `SOFTWARE_UPDATE_URL`, resolvia o artefato assinado
   da página de release do GitHub
   (`verified_update_artifact_from_release_page_url`,
   `src/updater/artifact.rs:110` monta a URL
   `github.com/rustdesk/rustdesk/releases/download/...`),
   baixava, e no Windows executava a substituição:
   `update_new_version()` → MSI via
   `platform::update_me_msi()` ou o exe baixado lançado
   elevado com `--update` (`launch_privileged_process`).
4. **Fluxo manual da UI Flutter** — o card "nova versão" da
   Home (`desktop_home_page.dart:523`, botão Update →
   `handleUpdate`, `update_progress.dart:20`) chamava as
   chaves FFI `verified-download-url-*` (resolver artefato),
   `download-new-version` (baixar) e `update-me` (instalar
   via `platform::update_to_verified`), todas em
   `src/flutter_ffi.rs` (ramos do `main_get_common`/
   `main_set_common`). O gatilho do card é o evento
   `check_software_update_finish` com a URL — que só nasce
   de `SOFTWARE_UPDATE_URL` preenchida.
5. **macOS root** — `start_auto_update_macos()` /
   `check_update_as_root()` (`src/updater.rs:497,515`):
   mesmo ciclo, como root, via LaunchDaemon.
6. **Braço executor solto** — `--update` na CLI
   (`src/core_main.rs:254`) → `platform::update_me()`:
   é o que o exe baixado roda sobre a instalação (no
   incidente, quem executou foi a build oficial baixada,
   com o código dela; o nosso `--update` segue existindo
   pro reparo local, ver "preservado" abaixo).

### O que foi cortado (commit `37beecfc`)

- `src/common.rs` — `check_software_update()` virou no-op:
  nunca mais dispara thread de verificação, qualquer que
  seja a opção. `do_check_software_update()` segue com o
  retorno antecipado de 18/12 (corpo de rede inalcançável);
  `SOFTWARE_UPDATE_URL` nunca é preenchida.
- `src/updater.rs` — `start_auto_update()` virou no-op (a
  thread diária nunca sobe); `manually_check_update()`
  aceita e ignora; `check_update()` retorna `Ok(())` de
  imediato, com o corpo de download/execução inalcançável;
  `check_update_as_root()` (macOS) retorna `Ok(false)` de
  imediato.
- `src/flutter_ffi.rs` — as três chaves de execução da UI
  (`verified-download-url-*`, `download-new-version`,
  `update-me`) respondem o erro `Software updates are
  disabled in Virtux Desk.` e nunca baixam nem instalam
  artefato; o helper local
  `verified_update_artifact_for_release_page_url` foi
  removido. Sem URL de update, o card de "nova versão" da
  Home nunca aparece (`mainGetNewVersion()` lê a mesma
  `SOFTWARE_UPDATE_URL`, sempre vazia).

**Preservado de propósito:** `mainUpdateMe()` /
`platform::update_me()` — a reinstalação local a partir do
próprio exe em execução (card "sua instalação está numa
versão menor"), sem rede e sem URL: só copia a própria
build, nunca uma build baixada. Nenhuma função de sessão,
o servidor embutido, as chaves e a versão do app foram
tocados.

**Prova por grep (árvore final desta rodada):**
`do_check_software_update()` só é chamado dos dois corpos
inalcançáveis de `src/updater.rs` (linhas 218 e 579);
`check_update(` só é chamado dentro da thread que não sobe
mais (e, se subir, retorna no primeiro passo);
`update_new_version(`/`update_me_msi(` só são chamados do
corpo inalcançável de `check_update()`;
`update_to_verified(` não tem mais nenhum chamador;
`SOFTWARE_UPDATE_URL` só é preenchida em
`src/common.rs:1175`, dentro de
`process_software_update_check_response`, cujo único
chamador é a cauda inalcançável de
`do_check_software_update()`.

### Logo do instalador (commit `ae22f2ba`)

No print do dono, o V do canto superior direito do
assistente aparecia sobre um quadrado de fundo diferente do
fundo da janela: os 6 PNGs do wizard tinham canal alfa e a
composição sobre o `WizardBackColor` não casou na prática.
Correção: os 6 PNGs (`wizard-grande-100/150/200.png`,
`wizard-pequena-100/150/200.png`) foram regerados **sem
transparência**, com o petróleo #012933 exato composto na
imagem (mesmo tratamento dos BMPs originais), nos mesmos
nomes e tamanhos que o `.iss` referencia. Detalhe no
`instalador/LEIA-ME.md`.

## Lote da Home + barra de sessão premium (23/12/2026, rodada própria)

Correções pedidas pelo dono sobre prints da Home nova e da
sessão, item a item (commits na branch `design/virtux-rea`).

### Item 1 — respiro do campo do ID (`feac780e`)

No card Seu Dispositivo, o texto do ID ficava colado dentro
do campo. Os dois campos do card (ID e senha temporária)
ganharam o mesmo preenchimento interno
(`EdgeInsets.symmetric(horizontal: 12, vertical: 12)`) e 6 px
de respiro entre o rótulo e o campo. Arquivo:
`flutter/lib/desktop/pages/desktop_home_page.dart`.

### Item 2 — cards da Home com a mesma altura (`d22cba4e`)

A linha dos cards (`_buildVdCardsRow`) usava
`CrossAxisAlignment.start` e o Nova Conexão ficava mais
baixo que o Seu Dispositivo. Com `stretch`, os dois dividem
a altura da linha. No empilhado (< 700 px) nada muda.

### Item 3 — "Entrar" fora da sidebar (`a13417bb`)

O item de conta/login do rodapé da `VdSidebar`
(`_buildAccountFooter` + `_onAccountTap` + import de
`login.dart`) foi removido inteiro. O rodapé mostra só o
status do serviço, como o dono desenhou. Como a sidebar é
compartilhada, a remoção vale também na página de
Configurações. O login pelas Configurações (seção de conta
do upstream) não foi tocado.

### Item 4 — coluna de cartões de ajuda fora da Home (`65cf7c55`)

`_buildVdBottomCards` e `_buildVdInstallBanner` saíram do
shell VD: a Home termina nos cards principais + Recentes,
com 20 px de respiro no fim. Era essa coluna que mostrava o
cartão "Status" ("Sua instalação está com uma versão
desatualizada" + "Iniciar atualização", ramo
`mainIsInstalledLowerVersion` de `buildHelpCards`) e os
demais cartões de ajuda do upstream. `buildHelpCards`
continua existindo e em uso no painel do modo somente
entrada (`buildLeftPane`). Os cortes de update da rodada
anterior (15cb8ea7) não foram tocados.

### Item 5 — microinterações (`a8efb9b8`, `847f2390`, `ebcaf5bc`, sidebar em `a13417bb`)

- Sidebar: a transição de seleção subiu de 150 pra 240 ms
  (mesma curva expo-out de sempre).
- Home: a troca de seção (Início/Dispositivos/Favoritos)
  cruza com fade + deslize mínimo de 0,012 em 240 ms
  (`AnimatedSwitcher`, respeitando `disableAnimations`).
- Cards Seu Dispositivo e Nova Conexão: sombra suave que
  nasce no hover (`AnimatedContainer` 220 ms, expo-out).
- Alternador grade/lista dos Recentes: fundo da seleção
  virou `AnimatedContainer` de 220 ms.
- Barra de sessão: todos os botões novos têm hover animado
  de 200 ms (`_VdBarButton`/`_VdBarSubmenuButton`).
Nenhum comportamento funcional muda; é só apresentação.

### Item 6 — ícones Lucide (`282f069e` + trocas)

O dono achou os ícones Material "grossos e sem definição".
Troca pro Lucide de traço fino nas superfícies do produto:
`vd_sidebar.dart` (navegação), `desktop_home_page.dart`
(cards, alternador, menus da Home), `connection_page.dart`
(card Nova Conexão), `peer_card.dart` (cards e menus de
dispositivo), `remote_toolbar.dart` e o campo `icon:` das
entradas de `toolbar.dart` (menus da sessão).

**Desvio registrado:** a missão pedia a dependência
`lucide_icons`, mas esse pacote é Dart 2 apenas
(`sdk: >=2.12.0 <3.0.0` nas 279 versões, última 0.257.0) e
não resolve no `sdk: ^3.1.0` deste app. Entrou o pacote
mantido do projeto Lucide pra Flutter,
`lucide_icons_flutter: ^4.0.5` (import
`package:lucide_icons_flutter/lucide_icons.dart`, classe
`LucideIcons`), que é o sucessor oficial. Todos os nomes de
ícone usados foram conferidos no pacote baixado.

**Sem equivalente Lucide (mantido o Material, 1 caso):**
`Icons.key_off_outlined` ("Esquecer senha", em
`peer_card.dart`) — o Lucide não tem "chave desligada".

Fora do alcance desta rodada (não são superfícies VD):
os ícones internos da página de Configurações do upstream
(`desktop_setting_page.dart`) além da sidebar
compartilhada, e os ícones dentro dos filhos de algumas
entradas móveis de `toolbar.dart` (gravação mobile).

### Item 7 — barra de sessão premium (`d2b55c97`, `362aa2f0`)

A barra da janela de sessão foi redesenhada seguindo a
referência aprovada (`~/workspace/virtuxdesk-design/
barra-sessao-referencia.png`, guardada fora do repo):

- Barra petróleo #012933 (`_ToolbarTheme.surfaceColor` =
  `vdPetrol`), raio 12, botões de 48 px + margens = ~60 px
  de altura, todos com ícone Lucide + rótulo em UMA linha.
- Ordem: Fixar, Chat, Chamada de voz, Arquivos, Gravar,
  Monitor N (seletor, seta, destaque lima no estado), 
  Terminal, Bloquear entrada, Ações, Exibição, Teclado,
  Assistente; divisória; Encerrar em vermelho suave
  (`vdErrorOnDark` #F28B82, com contorno).
- **Painel Ações** (botão com ícone de RAIO, `LucideIcons.zap`):
  cartão de 864 px com os itens de `toolbarControls` em 3
  colunas, na mesma ordem, com ícone, dica de atalho e
  `trailingIcon` de cada entrada — o renderizador é o mesmo
  código do menu antigo, muda só a composição.
- **Painel Exibição**: cartão com 4 grupos (VISÃO, IMAGEM,
  SESSÃO, TECLADO) com as MESMAS seções de antes
  (`adjustWindow`, `viewStyle` com o slider de escala
  personalizada, `scrollStyle`, `imageQuality`, `codec`,
  `_ResolutionsMenu`, tela virtual, toggles de cursor,
  toggles de exibição, modo privado) e o grupo TECLADO
  reusando `_KeyboardModeSection` — a lógica de modo de
  teclado/tipo local extraída do `_KeyboardMenu` sem mudar
  uma linha de comportamento, compartilhada pelos dois
  lugares.
- Menus da sessão em geral: fundo de cartão novo
  (#141E22 no escuro, branco no claro), borda
  vdBorderDark/vdBorder e raio 12 no
  `_ToolbarTheme.defaultMenuStyle`.
- Chaves i18n novas só em en/pt_BR (padrão da casa):
  Pin, Actions, Assistant, Record, Files, View, Image,
  Session, End session, Block input, Unblock input
  (`396f5cbf`, `b22f1b49`).

**Decisões e desvios do item 7:**

1. **Botão de ciclo de monitor fundido ao botão Monitor.**
   O `_MainMonitorSwitchButton` (clique = próximo monitor)
   saiu da barra; a troca de monitor continua nos mesmos
   callbacks do submenu (`_MonitorMenu.onPressed` →
   `openMonitorInTheSameTab`/`openMonitorInNewTabOrWindow`).
   A classe ficou no arquivo, sem uso, pra referência. E o
   seletor passou a aparecer também com 1 monitor só (a
   referência mostra "Monitor 1"); a trava do modo privado
   foi mantida.
2. **Chat e Chamada de voz viraram botões diretos.** O
   submenu do Chat tinha exatamente dois itens (chat de
   texto e chamada de voz); os dois viraram botões da barra
   com os mesmos callbacks (`_textChatOnPressed` e
   `sessionRequestVoiceCall`). Parada, a chamada de voz
   inicia pelo botão próprio; em espera/conectada, o botão
   mostra os estados que o `_VoiceCallMenu` já tinha
   (cancelar / menu de dispositivos de áudio). Com a opção
   de fábrica `hideToolbarVoiceCall = 'Y'` (ou na web), o
   botão de iniciar some, como antes.
3. **Arquivos, Terminal e Bloquear entrada diretos** reusam
   os callbacks das entradas do painel Ações:
   `vdConnectWithToken` (extraído do fechamento
   `connectWithToken` de `toolbarControls`, sem mudar o
   corpo) e o toggle `block-input` espelhado linha a linha
   da entrada do menu, com as mesmas condições de exibição.
4. **"Redefinir tela" (Reset canvas) não existe no desktop
   hoje** — é entrada só do menu móvel em
   `toolbarControls` (`isMobile`). Não foi criada função
   nova; no painel Exibição do desktop ela simplesmente não
   aparece, como já não aparecia no menu antigo.
5. O botão de ações móveis (`_MobileActionMenu`, só com
   aparelho Android) segue como ícone puro ao lado do Fixar:
   a referência não tem equivalente pra ele.

**Prova de preservação (grep, antes × depois):**

- `remote_toolbar.dart`: nenhum `bind.*` removido nem
  adicionado; nenhuma função de ação
  (`show*`/`handle*`/`open*`/`close*`) removida.
- `toolbar.dart`: nenhum `bind.*` removido nem adicionado;
  os rótulos de `toolbarControls` são idênticos (diff de
  `translate(...)` vazio) — as 15 ações do painel são as
  mesmas, na mesma ordem.
- Os submenus com estado (escala, codec, resolução com
  slider, qualidade) são os mesmos widgets de antes,
  recompos­tos nos grupos.

### Item 8 — instalador para o serviço antes de copiar (`900d0944`)

`instalador/virtux-desk.iss`: no `CurStepChanged(ssInstall)`
(novo ramo, antes da cópia dos arquivos), a instalação
agora (1) fecha os processos do app (`PararAppInstalado`,
o mesmo taskkill da desinstalação), (2) se o serviço existe
(`sc query`, sem elevação), para ele com UMA elevação
(`sc stop` + `net stop`, que espera a parada concluir) e
(3) repete o taskkill. Se nada existir, segue sem erro e
sem prompt. No pós-instalação, se o serviço existia e a
opção de instalar o serviço está desmarcada, ele é
religado (`ReligarServicoParado`) pra atualização não
deixar o aparelho sem serviço; com a opção marcada, o
fluxo de sempre (`--install-service`) já reinstala e sobe.
Isso mata o "DeleteFile falhou, código 5" da instalação de
23/12/2026 sem mudar páginas, pasta nem a conferência
`sc query` do resumo.

### Conferência visual pendente (máquina real)

Nada aqui foi conferido em render real; conferir no app
instalado, nos dois temas: a barra de sessão inteira
(largura dos painéis Ações/Exibição em janelas menores, os
rótulos em uma linha), a Home sem o rodapé de cartões, os
cards na mesma altura, a sidebar sem o Entrar e os ícones
Lucide em todas as telas tocadas.

### Adendo de build do lote (23/12/2026, pós-publicação)

Três correções de build que o lote exigiu, registradas pra
não se repetirem:

1. **pubspec.lock atualizado junto (`007105a9`).** Adicionar
   dependência no `pubspec.yaml` sem atualizar o
   `pubspec.lock` quebra os jobs `generate-bridge`, que rodam
   `flutter pub get --enforce-lockfile` (run 51417490918,
   exit 65: "Unable to satisfy pubspec.yaml using
   pubspec.lock"). A entrada do `lucide_icons_flutter 4.0.5`
   entrou no lock com o sha256 oficial do pub.dev; é
   dependência só do SDK do Flutter, então é uma entrada só.
2. **Diffs de lock dos bridges regenerados (`24b692be`,
   `f17313a0`).** Os bridges aplicam
   `.github/patches/flutter_3.22_bridge_pubspec.lock.diff` e
   `flutter_3.44_pubspec.lock.diff` sobre o lock; a entrada
   nova caía dentro do contexto do hunk que remove o pacote
   `macros` e os dois `git apply` quebravam (run 51426136186:
   "patch failed: flutter/pubspec.lock:895"). Os dois diffs
   foram regenerados pelo mesmo procedimento documentado
   nos próprios arquivos (aplicar o diff antigo no lock
   antigo, inserir a entrada nova no resultado e salvar o
   `git diff` contra o lock novo), e conferidos: aplicados
   sobre o lock novo, produzem byte a byte o lock antigo
   corrigido + a entrada do Lucide.
3. **Prefixo duplicado num ícone (`9b928f15`).** A troca em
   massa de ícones gerou um `LucideLucideIcons.star` em
   `peer_card.dart` (erro G4127D1E8 no `flutter_assemble` do
   run 51432289360 — foi o ÚNICO erro de compilação Dart do
   lote). Corrigido pra `LucideIcons.star`; varredura por
   `LucideLucide` nos demais arquivos tocados: limpa.

**Publicação deste lote:** run do app 51441546617 (job
Windows x86_64 com sucesso, confirmação em duas leituras —
a API chegou a mostrar o job como concluído numa leitura
isolada enquanto ele ainda rodava); `.msi` novo de
29.125.445 bytes (22:09:25Z) na release da branch; run do
instalador 51450105665 com sucesso; `VirtuxDesk-Setup.exe`
de **27.019.669 bytes** (22:12:02Z) na release
`setup-design-rea` — link permanente de sempre.
