# ETAPA 00 — Auditoria e mapeamento das 16 interfaces

Data: 18/12/2026. Escopo: localizar, no fork `vxleonardo/rustdesk` (master), os arquivos, widgets, componentes, eventos, estados e integrações responsáveis por cada uma das 16 interfaces do PROMPT MASTER de redesign, mapear onde entram os design tokens e os componentes compartilhados, e registrar riscos e limitações reais. Nenhuma tela foi alterada nesta etapa.

## Estado herdado (rodadas 2 e 3, já na master)

Commits relevantes já aplicados antes desta auditoria:

| Commit | Conteúdo |
|---|---|
| `b422cad` (rod. 2) | Cores da marca no MyTheme (accent #016A7E, idColor #5E940F, button), gradiente do cartão do CM, faixa da tela Sobre |
| `8ea8ca5` (rod. 2) | "RustDesk" → "Virtux Desk" nas strings visíveis de `src/lang/en.rs` e `src/lang/pt_BR.rs` |
| `cbf3342` (rod. 2) | Trava da atualização oficial (`src/common.rs::do_check_software_update` não consulta mais o canal upstream) |
| `e51b08a`/`4d49f10`/`839e497` (rod. 2, via web) | APP_NAME "Virtux Desk" embutido no build, `flutter/assets/logo.png` + `icon.png`, ícones `res/` |
| `909132e` (rod. 3) | Tokens `vd*` no MyTheme + constantes de URL da marca (`kVirtuxWebsiteUrl`, `kVirtuxPrivacyUrl` = https://virtux.com.br) em `flutter/lib/common.dart` |
| `88ef250` (rod. 3) | Chaves de idioma novas (en + pt_BR) pras telas redesenhadas |
| `c401f3c` (rod. 3) | `RemoteIdConnectCard` extraído de `connection_page.dart` e restilizado (cartão petróleo "Nova conexão") |
| `0daa47e` (rod. 3) | Widget `PeerTableRow` (linha-tabela de peer recente) em `peer_card.dart` |
| `df5d25c` (rod. 3) | `RecentPeersView` aceita `peerCardBuilder` customizado |
| `3dedc1b` (rod. 3) | Home desktop reconstruída: sidebar petróleo, seções Início/Dispositivos/Favoritos, cartão "Seu dispositivo", recentes em tabela, banner de instalação bege |
| `5e135c1` (rod. 3) | Configurações: chrome novo (breadcrumb + título + abas horizontais com sublinhado lima), `_Card` largo branco |
| `5aa32c1` (rod. 3) | Aba Geral: Serviço com status + botão no título, Tema com cartões visuais, Idioma no título do card, Codec de hardware com switch |

**Não iniciado** (aguardando o fluxo do Prompt Master): Segurança (etapa 05), Rede (06), Exibição (07), Conta (08), Impressora (09), Sobre (10), menu contextual (11), modal de senha (12), janela de sessão (13), barra flutuante (14), menus de sessão (15/16), painel CM (17/18), tema escuro completo (19).

---

## 1. Início — `referencia-design-home.png` (etapa 03 do plano)

- **Arquivos:** `flutter/lib/desktop/pages/desktop_home_page.dart` (página), `flutter/lib/desktop/pages/connection_page.dart` (cartão de conexão + status), `flutter/lib/common/widgets/peer_tab_page.dart`, `peers_view.dart`, `peer_card.dart`.
- **Widgets principais:**
  - `DesktopHomePage` / `_DesktopHomePageState` — na rodada 3 ganhou o shell novo: `_buildVdShell`, `_buildVdSidebar` (logo via `loadIcon()` de `common.dart` + itens Início/Dispositivos/Favoritos/Configurações), `_buildVdHeader` (breadcrumb + título + linha de status), `_buildVdCardsRow`, `_buildVdDeviceCard`, `_buildVdRecentSection`, `_buildVdBottomCards`, `_buildVdInstallBanner`. O layout antigo (`buildLeftPane`) permanece **apenas** pro modo incoming-only.
  - `RemoteIdConnectCard` (`connection_page.dart`) — campo de ID remoto com `RawAutocomplete<Peer>` + `AllPeersLoader` (histórico), botão Conectar (`onConnect()` → `connect()`), segmento chevron que abre `_showConnectOptionsMenu` (transferir arquivo, câmera, terminal, tunelamento TCP + submenu "Solicitar aprovação" via `_requestApprovalMenu`). Registra `TextEditingController`/`IDTextEditingController` no Get (initState/dispose).
  - Cartão "Seu dispositivo": usa `gFFI.serverModel` (`ServerModel.serverId`, `serverPasswd`), copiar via `Clipboard` + `showToast('Copied')`, olho liga/desliga `obscureText` (RxBool local), atualizar = `bind.mainUpdateTemporaryPassword()`, lápis = `DesktopSettingPage.switch2page(SettingsTabKey.safety)`.
  - Recentes: `RecentPeersView` (modelo `gFFI.recentPeersModel`) com dois builders — grade = `RecentPeerCard`; lista = `PeerTableRow` (rodada 3, mesmo arquivo `peer_card.dart`), que reusa `connectInPeerTab()` e o menu real do `RecentPeerCard._buildPopupMenuEntry()` (mesma library). Busca ligada aos globais `peerSearchText`/`peerSearchTextController` (`peers_view.dart`); alternância lista/grade grava `peerCardUiType` via `bind.setLocalFlutterOption(k: kOptionPeerCardUiType)`.
  - Seções Dispositivos/Favoritos: embutem o `PeerTabPage` existente (abas recentes/favoritos/descobertos/catálogo/grupo do `PeerTabModel`), com `gFFI.peerTabModel.setCurrentTab()` ao trocar de seção.
- **Estados:** `stateGlobal.svcStatus` (`SvcStatus {notReady, connecting, ready}`, `flutter/lib/models/state_model.dart`), `svcStopped` (RxBool com tag `stop-service`, registrado no initState da home), status atualizado por timer de 1s da própria home (`bind.mainGetConnectStatus()`) — o `OnlineStatusWidget` de `connection_page.dart` continua sendo o atualizador no modo incoming-only.
- **Integrações:** `bind.*` (FFI Rust), `DesktopTabPage.onAddSetting` / `DesktopSettingPage.switch2page` pra abrir Configurações, `buildHelpCards()` (cartões de ajuda legados: daemon, macOS permissões, Wayland, erro de sistema) e `bind.mainGotoInstall()` pro banner de instalação (só Windows não instalado).
- **Status:** implementado na rodada 3 e alinhado à referência. Divergências de token a corrigir na etapa 01/03: fundo usado `#F7F5F1` (master pede `#F5F4F0`), texto `#14313A` (master pede `#10242B`), aviso do banner `#D97706` (master pede `#D99B24`).

## 2. Configurações → Geral — `referencia-design-configuracoes.png` (etapa 04)

- **Arquivo:** `flutter/lib/desktop/pages/desktop_setting_page.dart` — página `DesktopSettingPage` (chrome na rodada 3: `_vdHeader`, `_vdTabRow`, `PageController` + `selectedTab` Rx registrados no Get com as tags `settingPageController`/`settingPageTabKey`; navegação por `DesktopSettingPage.switch2page`).
- **Widgets:** `_General` / `_GeneralState`: `service()` (Obx sobre `serviceStop`, tag `stop-service`; botão `_Button` Start/Stop → `start_service()`; status "Em execução" via chave `Running`), `theme()` (cartões visuais `_VdThemeOption`/`_VdThemePreview` construídos com código, troca real via `MyTheme.changeDarkMode`), `languageCard()` + `language()` (`ComboBox` com `bind.mainGetLangs()`, grava `kCommConfKeyLang`), `hwcodec()` (switch `_OptionSwitch` em `kOptionEnableHwcodec` + `bind.mainCheckHwcodec()`), `audio()` (AudioInput), `record()`, `WaylandCard`, `other()` (~25 opções), `keyboardShortcuts()`.
- **Status:** implementado na rodada 3. Todas as opções antigas preservadas; só reorganizadas.

## 3. Configurações → Segurança — `referencia-design-config-seguranca.png` (etapa 05)

- **Arquivo:** `desktop_setting_page.dart`, classe `_Safety` / `_SafetyState` (com trava `locked = bind.mainIsInstalled()` + `_lock()` "Unlock Security Settings").
- **Widgets/elementos:**
  - `permissions()` — card "Permissions": seletor de perfil = `ComboBox` de `kOptionAccessMode` (valores `''` = Custom/Personalizada, `full` = Full Access, `view` = Screen Share; `fakeValue` true/false força e desabilita os switches nos modos full/view). As 13 permissões são `_OptionCheckBox` **nesta ordem exata** (= ordem das duas colunas da referência): `kOptionEnableKeyboard`, `kOptionEnableRemotePrinter` (só Windows), `kOptionEnableClipboard`, `kOptionEnableFileTransfer`, `kOptionEnableAudio`, `kOptionEnableCamera`, `kOptionEnableTerminal`, `kOptionEnableTunnel`, `kOptionEnableRemoteRestart`, `kOptionEnableRecordSession`, `kOptionEnableBlockInput` (só Windows), `kOptionEnablePrivacyMode` (se `mainSupportedPrivacyModeImpls() != '[]'`), `kOptionAllowRemoteConfigModification`.
  - `password()` — card "Password": `ComboBox` de approve mode (`kOptionApproveMode`: password/click/both), rádios de método de verificação via `ServerModel` (temporária/permanente/ambas), comprimento da senha temporária, OTP numérico, botão "Set permanent password" → `setPasswordDialog` (em `desktop_home_page.dart`).
  - `tfa()` — card "2FA" (2FA, bot Telegram, dispositivos confiáveis), `changeId()` — card "ID", `more()` — card "Security" (RDP sharing, Deny LAN discovery, IP direto + porta, whitelist de IP, whitelist de ID, auto-disconnect, keep-awake, unlock PIN).
- **Componente pronto pra etapa:** `_OptionSwitch` (criado na rodada 3, mesmas semânticas do `_OptionCheckBox`: optGetter/optSetter, reverse, isOptionFixed, fakeValue) — a etapa 05 troca checkbox por switch e divide em duas colunas sem tocar nas opções.
- **Status:** NÃO redesenhado (só herdou o `_Card` novo). Etapa 05.

## 4. Configurações → Rede — `referencia-design-config-rede.png` (etapa 06)

- **Arquivo:** `desktop_setting_page.dart`, classe `_Network` / `_NetworkState` (trava própria `locked`).
- **Widgets:** `network()` já monta um `_Card('Network')` com `ListTile`s no formato da referência: `ID/Relay Server` (ícone dns, toque → `showServerSettings(gFFI.dialogManager, setState)`), `Socks5/Http(s) Proxy` (→ `changeSocks5Proxy()`, diálogo no fim do mesmo arquivo), switches com tooltip de ajuda: `Use WebSocket` (`kOptionAllowWebSocket`), `Allow insecure TLS fallback` (`kOptionAllowInsecureTLSFallback`), `Disable UDP` (`kOptionDisableUdp`, valor 'Y'/'N') — os dois últimos só aparecem quando **não** está em servidor público (`bind.mainIsUsingPublicServer()`). Visibilidade controlada por buildin options (`kOptionHideServerSetting`, `kOptionHideProxySetting`, `kOptionHideWebSocketSetting`).
- **Status:** funcionalmente já é a referência; falta só a linguagem visual (chevrons nas linhas de navegação, ícones mais próximos, switch padrão). Etapa 06. **Não tocar** em servidores/portas/protocolos (regra do documento).

## 5. Configurações → Exibição — `referencia-design-config-exibicao.png` (etapa 07)

- **Arquivo:** `desktop_setting_page.dart`, classe `_Display` / `_DisplayState`.
- **Widgets (todos com opção real via `bind.mainGetUserDefaultOption`/`mainSetUserDefaultOption`):**
  - `viewStyle()` — `kOptionViewStyle`: `kRemoteViewStyleOriginal` / `kRemoteViewStyleAdaptive`.
  - `scrollStyle()` — `kOptionScrollStyle`: auto/bar/edge + `EdgeThicknessControl` (espessura da borda, `kOptionEdgeScrollEdgeThickness`) quando edge.
  - `imageQuality()` — `kOptionImageQuality`: best/balanced/low/custom + `customImageQualitySetting()` quando custom.
  - `codec()` — `kOptionCodecPreference`: auto/vp8/vp9/av1 + h264/h265 condicionais a `bind.mainSupportedHwdecodings()`.
  - `trackpadSpeed()` — **existe**: `TrackpadSpeedWidget` (`flutter/lib/common/widgets/setting_widgets.dart`) com slider + campo % sincronizados, chave `kKeyTrackpadSpeed`, limites `kMinTrackpadSpeed`/`kMaxTrackpadSpeed` (consts) e debounce de 1s.
  - Extras fora da referência (manter): `keyboardMode()`, `privacyModeImpl()`, `other()` (opções padrão diversas).
- **Status:** NÃO redesenhado (herdou o `_Card`). A etapa 07 monta a grade 2×2 com `_VdRadio` (criado na rodada 3) e duas colunas no codec. Etapa 07.

## 6. Configurações → Conta — `referencia-design-config-conta.png` (etapa 08)

- **Arquivo:** `desktop_setting_page.dart`, classe `_Account` / `_AccountState`.
- **Widgets:** `accountAction()` — botão Login/Logout conforme `gFFI.userModel.userName`; login = `loginDialog()` e logout = `logOutConfirmDialog()` (`flutter/lib/common/widgets/login.dart`); `useInfo()` — avatar (`buildAvatarWidget` + `bind.mainResolveAvatarUrl`), nome de exibição e @usuário quando logado.
- **LIMITAÇÃO REAL (não inventar função):** o login de conta depende da API de contas do servidor (recurso do RustDesk Server Pro). Com o servidor open source próprio (hbbs/hbbr) **não há backend de contas**: o fluxo de login existe no cliente, mas não autentica contra o servidor atual. A aba deve manter visual e comportamento atuais, exibindo "Não conectado" (`Not logged in`, chave criada na rodada 3) e o botão Entrar (`Sign in`) ligado ao `loginDialog()` existente. Etapa 08 é só visual.

## 7. Configurações → Impressora — `referencia-design-config-impressora.png` (etapa 09)

- **Arquivo:** `desktop_setting_page.dart`, classe `_Printer` / `__PrinterState` (só Windows; aba só existe `if (isWindows ...)` em `DesktopSettingPage.tabKeys`).
- **Widgets:**
  - `outgoing()` — card "Outgoing Print Jobs" (pt: "Trabalhos de impressão enviados"): estados reais — SO sem suporte (`printer-os-requirement-tip`), cliente não instalado (`printer-requires-installed-{}-client-tip`, texto ajustado na rodada 3 pra "Instale o {} neste dispositivo para usar a impressão remota."), impressora não instalada (botão instalar via evento `install-printer-res` do `platformFFI`), pronta (`printer-{}-ready-tip`). Condições: `bind.mainGetCommonSync('is-support-printer-driver')`, `bind.mainIsInstalled()`, `is-printer-installed`.
  - `incoming()` — card "Incoming Print Jobs": rádios `kKeyPrinterIncomingJobAction` (dismiss / default / selected — `PrinterOptions` em `flutter/lib/models/printer_model.dart`), `ComboBox` de impressoras (`kKeyPrinterSelected`, habilitado só no modo selected), checkbox `auto-print-tip` (`kKeyPrinterAllowAutoPrint`, desabilitado no modo dismiss).
- **Status:** NÃO redesenhado (herdou o `_Card`); rádios viram `_VdRadio` na etapa 09.

## 8. Configurações → Sobre — `referencia-design-config-sobre.png` (etapa 10)

- **Arquivo:** `desktop_setting_page.dart`, classe `_About` / `_AboutState`.
- **Dados reais já expostos:** `bind.mainGetVersion()`, `bind.mainGetBuildDate()` (**existe** — a linha "Data da build" da referência é viável), `bind.mainGetFingerprint()`, `bind.mainGetMyId()`, `bind.mainGetLicense()`.
- **Estado atual:** `_Card` com linhas de texto selecionável (versão, build, fingerprint e ID **em texto aberto**), links `Privacy Statement` → `https://rustdesk.com/privacy.html` e `Website` → `https://rustdesk.com` (pendência registrada na rodada 2), faixa petróleo com copyright Purslane + licença + slogan.
- **Etapa 10:** logo grande (`loadLogo()`/`assets/logo.png`), valores mascarados com botão de copiar pro fingerprint, links apontando pras constantes únicas `kVirtuxWebsiteUrl`/`kVirtuxPrivacyUrl` (https://virtux.com.br, criadas na rodada 3 em `common.dart`), rodapé "Baseado no RustDesk" (chave `Based on RustDesk` criada) + copyright. Atualizar a pendência no `BRANDING.md` ao concluir.

## 9. Janela de sessão remota — `ref-09-sessao-remota.png` (etapas 13/14)

- **Arquivos:** `flutter/lib/desktop/pages/remote_page.dart` (`RemotePage`, `_RemotePageState`, `ImagePaint`, `CursorPaint`, `_ViewStyleUpdater`), hospedada na janela remota criada pelo `rustDeskWinManager` (desktop_multi_window) com `DesktopTab`/`DesktopTabController` de `flutter/lib/desktop/widgets/tabbar_widget.dart` (tipo `DesktopTabType.remote`) como barra de título/abas; a barra flutuante é o `RemoteToolbar` (item 10 abaixo).
- **Elementos da referência → código:** abas de sessões = `DesktopTab` (mesma barra da janela principal); nome do dispositivo = título da aba (label do peer); controles nativos = botões da `DesktopTab`/window_manager; área do desktop remoto = `ImagePaint` (canvas da sessão, NÃO redesenhar — o editor da referência é conteúdo remoto).
- **Indicador "Conexão segura":** o estado de criptografia/direção da conexão vive no `PeerInfo` da sessão (`ffiModel.pi`) e nas opções da sessão; **verificar na etapa 13** qual campo expõe "seguro" (criptografado/relay) antes de desenhar o selo — não inventar status.
- **Status:** NÃO iniciado. Etapas 13 (janela) e 14 (barra).

## 10. Barra flutuante da sessão — `ref-09` (etapa 14)

- **Arquivo:** `flutter/lib/desktop/widgets/remote_toolbar.dart` (3.827 linhas).
- **Widgets:** `RemoteToolbar` / `_RemoteToolbarState`, `ToolbarState` (pin, collapse, hide, docking por borda `_ToolbarEdge`, persistido em `kOptionRemoteMenubarState`), `_ToolbarTheme` (cores próprias: `blueColor = MyTheme.button`, `hoverBlueColor = MyTheme.accent`, `redColor = Colors.redAccent` — **ponto de entrada dos tokens escuros**), `_DraggableShowHide` (recolher/expandir/arrastar), botões: `_PinMenu`, `_MainMonitorSwitchButton` + `_MonitorMenu` (monitores), `_ControlMenu` (raio = ações, item 11), `_DisplayMenu` (item 12), `_KeyboardMenu`, `_ChatMenu`, `_VoiceCallMenu`, `_RecordMenu` (REC), `_CloseMenu` (desconectar, vermelho), `_IconMenuButton`/`_IconSubmenuButton`/`MenuButton`/`CkbMenuButton`/`RdoMenuButton` (primitivas de menu da barra).
- **Status:** NÃO iniciado. A referência pede a mesma barra, compacta, com estado ativo em verde — trabalho de tema (`_ToolbarTheme`) + primitivas, sem mudar comportamento (docking, pin, recolher já existem).

## 11. Menu de ações da sessão — `ref-11-sessao-menu-acoes.png` (etapa 15)

- **Arquivos:** menu montado por `_ControlMenu` (`remote_toolbar.dart`) a partir de `toolbarControls(context, id, ffi)` — **`flutter/lib/common/widgets/toolbar.dart`, linha 447** (`List<TTextMenu> toolbarControls`), que é também quem registra os callbacks de atalho da sessão (ver `remote_page.dart`, initState).
- **Itens da referência × realidade (conferir um a um na etapa 15):** Pedir elevação (existe: request elevation no portable), Senha do sistema (existe: login de SO via `enterUserLoginDialog`), Colar área de transferência, Transferir arquivos, Visualizar câmera, Terminal (beta), Tunelamento TCP, Reiniciar dispositivo remoto, Bloquear computador, Bloquear entrada do usuário, Atualizar (refresh da tela), Capturar tela (existe: screenshot com timer, ver `toolbar.dart` ~linha 770). **"Anotações"** — não há equivalente direto confirmado no `toolbarControls` (existe nota ao fim da sessão, `kOptionAllowAskForNoteAtEndOfConnection`, que é outra coisa): **marcar como limitação** se a conferência confirmar ausência. "Trocar de lado" (switch sides) — verificar na conferência; não inventar.
- **Disponibilidade:** os itens já são condicionados por permissões da sessão (`ffiModel`), SO remoto e estado — preservar.

## 12. Menu de exibição da sessão — `ref-12-sessao-menu-exibicao.png` (etapa 16)

- **Arquivo:** `remote_toolbar.dart`: `_DisplayMenu` / `_DisplayMenuState`, `_ResolutionsMenu`, `_CustomScaleMenuControls` (escala personalizada com slider), `ScreenAdjustor`, `EdgeThicknessControl` (também usado nas Configurações).
- **Itens × realidade:** Ajustar janela, Escala original/adaptada/personalizada (view style da sessão), Rolagem automática/barra/nas bordas (scroll style), Qualidade de imagem (submenu), Codec (submenu: auto/VP8/VP9/AV1/H264/H265 — ativo vem da sessão real), Resolução (submenu `_ResolutionsMenu`), Mostrar cursor remoto, Seguir cursor remoto, Seguir janela remota ativa, Exibir monitor de qualidade, Desativar som, Permitir copiar e colar arquivos, Desabilitar área de transferência, Bloquear após o fim da sessão, Usar todas as telas (multi-monitor), Modo privado (privacy mode, condicional ao suporte remoto). Todos têm correspondente nas opções de sessão do FFI (`ffiModel`/`bind.session*`) — a etapa 16 é reorganização visual com `RdoMenuButton`/`CkbMenuButton`, preservando submenus.

## 13. Solicitação de acesso recebido — `ref-13-painel-solicitacao.jpg` (etapa 17)

- **Arquivo:** `flutter/lib/desktop/pages/server_page.dart` — janela do Connection Manager (CM): `DesktopServerPage`, `ConnectionManager`, `buildConnectionCard(Client)`.
- **Widgets:** `_CmHeader` (identidade: avatar/inicial, nome e ID do cliente, status), `_PrivilegeBoard` (grade de permissões com `buildPermissionIcon` + `bind.cmSwitchPermission(...)` — teclado/mouse, clipboard, áudio, arquivos, reiniciar, câmera, bloqueio de entrada, privacidade e demais itens existentes), `_CmControlPanel` (ações: **'Accept and Elevate'** quando `bind.cmCanElevate()` e a opção de esconder não está ativa, 'Accept', 'Cancel/Disconnect' — textos e condições nas linhas ~880–1130 do arquivo).
- **Estados:** `Client` (modelo do servidor, `flutter/lib/models/server_model.dart`): aguardando aceite × conectado × desconectado; o painel é **o mesmo componente** que muda de estado (itens 13/14/15 são estados desta janela, não janelas novas).
- **Status:** NÃO iniciado (a rodada 2 só trocou o gradiente do cartão pra petróleo). Etapa 17.

## 14. Sessão recebida ativa — `ref-14-painel-conectado.png` (etapas 17/18)

- **Mesmo arquivo/componente do item 13.** No estado conectado: `_CmHeader` mostra status + **duração** (o `Client` carrega o tempo de conexão; o contador é renderizado no header/painel — confirmar o campo exato na etapa 18), botão de chat (abre a janela de chat da sessão CM), `_PrivilegeBoard` continua editável durante a sessão (`canModifyPermission`), `_CmControlPanel` mostra 'Elevate' (`handleElevate` → `bind.cmElevatePortable`) e 'Disconnect'.

## 15. Chamada recebida durante a sessão — `ref-15-painel-chamada.jpg` (etapa 18)

- **Mesmo arquivo/componente dos itens 13/14.** Estado de chamada de voz no `Client`: `client.incomingVoiceCall` (chamada entrando: botões aceitar/recusar via `handleVoiceCall(true/false)` → `bind.cmHandleIncomingVoiceCall`) e `client.inVoiceCall` (em chamada: `closeVoiceCall()`), renderizados dentro do `_CmControlPanel` (linhas ~892–1000). Aceitar chamada ≠ aceitar acesso: fluxos separados já no código — preservar.

## 16. Menu contextual de dispositivos — `ref-16-menu-contexto.png` (etapa 11)

- **Arquivo:** `flutter/lib/common/widgets/peer_card.dart` — `BasePeerCard._buildPopupMenuEntry()` → `_buildMenuItems()` por subclasse (`RecentPeerCard`, `FavoritePeerCard`, `DiscoveredPeerCard`, `AddressBookPeerCard`, `MyGroupPeerCard`), exibido via `mod_menu.showMenu` (`flutter/lib/desktop/widgets/material_mod_popup_menu.dart`) com `MenuConfig`/`CustomPopupMenuTheme` (`flutter/lib/desktop/widgets/popup_menu.dart`). A rodada 3 ligou esse mesmo menu ao `PeerTableRow` da home.
- **Itens da referência × `RecentPeerCard._buildMenuItems`:** Conectar, Transferir arquivos, Visualizar câmera, Terminal (beta), Tunelamento TCP, RDP, Solicitar aprovação (submenu), Sempre conectar via relay (checkbox `forceAlwaysRelay`), Criar atalho na área de trabalho, Renomear, Adicionar aos favoritos, Apagar — todos existem no menu atual (alguns condicionados por SO/permissões). **"Terminal como administrador (beta)"** — verificar na etapa 11 se há entrada própria ou se é variação do item Terminal; não inventar.
- **Status:** menu funcional completo; a etapa 11 é visual (ícones por item, item destrutivo em vermelho, ancoragem) — os `MenuEntryButton` atuais são texto puro em vários itens, então ícones exigem estender as entradas com cuidado.

---

## Design tokens — onde entram e o que muda (etapa 01)

**Fonte única atual:** `MyTheme` em `flutter/lib/common.dart` (cores + `light()`/`dark()` ThemeData + `switchTheme()`/`radioTheme()`), com ilhas locais: `_ToolbarTheme` (`remote_toolbar.dart`), cores do CM (`server_page.dart`), `CustomPopupMenuTheme` (`popup_menu.dart`).

| Token do documento | Valor | Situação atual | Ação na etapa 01 |
|---|---|---|---|
| Verde Virtux | `#ABDF2E` | `MyTheme.vdLime` ✓ (rodada 3) | manter |
| Petróleo Virtux | `#012933` | `MyTheme.vdPetrol` ✓ + `vdPetrolDeep #01222A`, `vdPetrolLight #0A3D4D` | manter |
| Fundo claro | `#F5F4F0` | aplicado `#F7F5F1` (`vdContentBg`) | **ajustar valor** |
| Superfície clara | `#FFFFFF` | branco literal nos cards | tokenizar |
| Texto principal | `#10242B` | aplicado `#14313A` (`vdTextDark`) | **ajustar valor** |
| Texto secundário | `#64748B` | sem token (usos com opacidade do texto principal) | **criar token** |
| Borda clara | `#D6DBDD` | literal `#E3E0DA` nos cards da rodada 3 | **tokenizar e ajustar** |
| Superfície escura | `#082F38` | CM/sessão usam petróleo e cores próprias (`_ToolbarTheme`, `server_page.dart`) | **criar token** e aplicar nas superfícies escuras (CM, barra da sessão) |
| Texto no tema escuro | `#F8FAFC` | tema dark do Flutter | tokenizar |
| Erro/destrutivo | `#DC4545` | `Colors.redAccent`/error do tema + `#E04F5F` literal na rodada 3 | **tokenizar e ajustar** |
| Avisos | `#D99B24` | `#D97706` literal no banner da rodada 3; `kColorWarn` (consts) é laranja `#F5853B` de status | **criar token** pro aviso; não confundir com `kColorWarn` |
| Fonte | Manrope | **não embutida**: pubspec declara fontes de ícones (GestureIcons, Tabbar) e `WorkSans` pros campos de ID; `google_fonts` é dependência mas baixa em runtime | etapa 01 decide: embutir TTFs da Manrope em `flutter/assets` + pubspec (recomendado, offline) × google_fonts |

Tokens da rodada 2 que continuam: `accent #016A7E` (petróleo vivo, foco/links), `accent50/80`, `idColor #5E940F`, `button #016A7E`. O documento não os menciona; manter até a etapa 01 decidir a consolidação (eles aparecem em dezenas de widgets fora do redesign).

## Componentes compartilhados — equivalentes no RustDesk

| Componente do documento | Equivalente atual | Arquivo |
|---|---|---|
| Button | `ElevatedButton`/`OutlinedButton` temáticos, `FixedWidthButton`, `dialogButton` | `common.dart`, `desktop/widgets/button.dart`, `common/widgets/dialog.dart` |
| IconButton | `IconButton` temático; `_IconMenuButton` na barra de sessão | `remote_toolbar.dart` |
| Input | `TextField`/`TextFormField` temáticos; `DialogTextField` | `common/widgets/dialog.dart` |
| PasswordInput | `PasswordWidget` (campo com olho) + campos do `setPasswordDialog` | `common/widgets/dialog.dart`, `desktop_home_page.dart` |
| Select | `ComboBox` | `common.dart` |
| Switch | `Switch` (tema `MyTheme.switchTheme`); `_OptionSwitch` (rodada 3, configurações) | `common.dart`, `desktop_setting_page.dart` |
| Checkbox | `Checkbox` temático; `_OptionCheckBox`, `_Checkbox` | `desktop_setting_page.dart` |
| RadioButton | `Radio`; `_Radio` e `_VdRadio` (rodada 3) | `desktop_setting_page.dart` |
| Slider | `Slider`; `TrackpadSpeedWidget`; `_RectValueThumbShape` | `common/widgets/setting_widgets.dart`, `remote_toolbar.dart` |
| Tooltip | `Tooltip` do Flutter (prazos atuais variam: 300 ms/1000 ms por tela) | vários |
| DropdownMenu / ContextMenu / Submenu | `mod_menu.showMenu`, `MenuEntryButton`/`MenuEntrySubMenu`/`MenuEntryDivider`, `CustomPopupMenuTheme` | `desktop/widgets/material_mod_popup_menu.dart`, `desktop/widgets/popup_menu.dart` |
| Dialog | `CustomAlertDialog` + `OverlayDialogManager` | `common/widgets/dialog.dart` |
| Tabs | abas horizontais das Configurações (rodada 3); barra de abas de peers (`PeerTabModel`); `DesktopTab` (janelas) | `desktop_setting_page.dart`, `common/widgets/peer_tab_page.dart`, `desktop/widgets/tabbar_widget.dart` |
| Sidebar | sidebar da home (rodada 3, ainda local da página) | `desktop_home_page.dart` |
| Breadcrumb | headers da home e das Configurações (rodada 3, **duplicado** — unificar na etapa 01/02) | `desktop_home_page.dart`, `desktop_setting_page.dart` |
| DeviceCard | família `PeerCard` (`RecentPeerCard` etc.) | `common/widgets/peer_card.dart` |
| DeviceTable | `PeerTableRow` + lista do `_PeersView` (rodada 3) | `peer_card.dart`, `common/widgets/peers_view.dart` |
| ConnectionStatus | `OnlineStatusWidget` + `stateGlobal.svcStatus` | `connection_page.dart`, `models/state_model.dart` |
| SessionToolbar | `RemoteToolbar` + primitivas `MenuButton`/`CkbMenuButton`/`RdoMenuButton` | `remote_toolbar.dart` |
| PermissionControl | `_OptionCheckBox`/`_OptionSwitch` (configurações); toggles do `_PrivilegeBoard` (CM) | `desktop_setting_page.dart`, `server_page.dart` |
| Alert | `buildInstallCard`/`buildHelpCards` (home); `msgBox`/`msgBoxCommon` | `desktop_home_page.dart`, `common/widgets/dialog.dart` |
| WindowTitleBar | `DesktopTab` + window_manager (janela principal e remota; CM tem `_CmHeader` próprio) | `desktop/widgets/tabbar_widget.dart`, `server_page.dart` |

## Riscos e limitações (sem invenção de função)

1. **Conta/login (interface 6):** sem backend de contas no servidor open source, o login não completa. Etapa 08 é visual; o status real é "Não conectado".
2. **Selo "Conexão segura" (interface 9):** depende do que o `PeerInfo` expõe sobre criptografia; confirmar o campo na etapa 13 antes de exibir qualquer selo.
3. **"Anotações" no menu de ações (interface 11):** sem equivalente confirmado no `toolbarControls`; se a conferência da etapa 15 confirmar a ausência, o item fica fora (limitação registrada, não se cria a função).
4. **"Trocar de lado" (interface 11) e "Terminal como administrador" (interface 16):** existência a confirmar nas conferências das etapas 15/11 contra o código real.
5. **Manrope:** fonte não embutida; sem ela, o app usa a fonte padrão da plataforma + WorkSans. Decisão e custo (tamanho do binário) na etapa 01.
6. **Microinterações do documento** (hover 120 ms, menus 140 ms, tooltip 350 ms, escala 0,98): os menus são do `mod_menu` (customizado) e os demais widgets são Flutter padrão; dá pra padronizar tema/durações nos componentes compartilhados, mas nem toda duração é configurável sem trocar widgets — tratar na etapa 01 e auditar na 20, sem prometer 1:1 em tudo.
7. **Tema escuro (etapa 19):** as telas da rodada 3 usam os tokens claros só no tema claro (no escuro caem pras cores do tema); CM e barra de sessão já são escuros por natureza. O redesenho escuro completo é etapa própria, não subproduto.
8. **Redimensionamento (800×600 a 2560×1440, escalas 100–200%):** a home nova usa larguras fixas (sidebar 232, busca 240) e as Configurações usam cards largos; os testes de redimensionamento do aceite podem exigir ajustes de quebra (sidebar recolhível, grade 1 coluna) nas etapas 02/03 — risco conhecido, mapear nos testes de cada etapa.
9. **Multi-janela:** home, configurações (aba da janela principal), sessão (janela própria) e CM (janela própria) têm ciclos de vida e `Get` separados; mudanças em componentes compartilhados precisam ser testadas nas três janelas.
10. **Sem toolchain local nesta máquina de auditoria:** toda etapa precisa de build real (Actions) + captura da interface pra aceite, conforme os critérios do documento — "compilou" não fecha etapa.

## Próximo passo

Aguardar o ok do dono sobre este mapa. A próxima etapa é a **01 — Design tokens, fontes, ícones e componentes compartilhados** (ajustes de valores da tabela acima + decisão da Manrope + unificação do breadcrumb), sem tocar nas telas antes dela.
