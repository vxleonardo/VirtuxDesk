- 21/12/2026 05:12 (ciclo RE, núcleo — sessão/exibição): recaptura de monitores ligada nos dois núcleos da recriação — novos `recriacao/servidor/vd_servidor_monitores.py` (MonitoresHost sobre backend injetável `capturar()`, simulado honesto que devolve a lista anunciada) e `recriacao/cliente/vd_cliente_monitores.py` (MonitoresRemotos), com `fabrica_monitores=` nos dois núcleos de sessão (ESPEC-02 §5.2 CaptureDisplays, ESPEC-03 §8): a auditoria achou o CaptureDisplays sem tipo nenhum nos dois núcleos — monitor ligado/desligado no host no meio da sessão só aparecia ao reconectar; agora o tipo `capturar_monitores` exige o serviço de exibição assinado, a lista é validada (índice único, geometria nas faixas, escala positiva, segredo recusado), a resposta `monitores_estado` só sai depois que o backend devolve a lista e os dois lados atualizam a lista conhecida (monitor atual que sumiu volta pro primeiro); sem fábrica, `monitores_indisponivel`. 25 verificações locais passaram, incluindo login completo e recaptura de ponta a ponta entre os núcleos reais. Commits b890e8d (servidor monitores), bee672e (cliente monitores), 5e96180 (servidor sessão), 19eaebe (cliente sessão), d3cec23 e 090de8f (READMEs). Pendente de máquina real: backend que enumera os monitores de verdade na máquina do Leozera. Nenhum build disparado; fork e design intocados.
- 20/12/2026 23:32 (ciclo RE, núcleo — sessão/terminal): terminal da sessão ligado de verdade na recriação — novos `vd_servidor_terminal.py` (GerenciadorTerminais sobre backend de processo injetável + TerminalSimulado de referência) e `vd_cliente_terminal.py` (TerminalRemoto com texto com teto por terminal), e fábricas nos dois núcleos de sessão (ESPEC-01 §3.2 e ESPEC-02, TerminalAction/TerminalResponse): a auditoria achou o serviço `terminal` na grade de assinatura das sessões sem nenhum núcleo tratar mensagem de terminal e sem motor em lado nenhum; agora os 4 tipos (abrir, dados, redimensionar, fechar) exigem permissão + serviço assinado, segredo é recusado antes de tocar no processo, a saída sai por passo_terminal(), e tirar a permissão, cancelar a assinatura ou encerrar fecha todos os terminais; sem fábrica, terminal_indisponivel. 27 verificações locais passaram de ponta a ponta entre os núcleos reais. Pendente de máquina real: pseudo-terminal de verdade de cada plataforma na máquina do Leozera. Nenhum build disparado; fork e design intocados.
- 20/12/2026 23:22 (ciclo RE, núcleo — sessão/entrada): entrada da sessão ligada de verdade na recriação — novo `vd_entrada_sessao.py` na captura e fábricas nos dois núcleos (ESPEC-03 §4): a auditoria achou o tipo `entrada` do servidor conferindo só a permissão de teclado e entregando a mensagem crua a um callback, sem exigir o serviço de entrada assinado e sem nunca passar pelo `ServicoEntrada` (sincronia de modificadores/travas, vigia e soltar tudo ficavam sem consumidor na sessão), e o cliente enviando sem conferir a assinatura; agora o servidor cria o adaptador por `fabrica_entrada=`, exige permissão + serviço assinado, valida a forma do fio e injeta pelo serviço, soltando as teclas ao tirar o teclado da grade e tudo ao cancelar a assinatura ou encerrar, e o cliente nem envia sem a assinatura; sem fábrica, o caminho antigo pelo callback segue intacto. 32 verificações locais passaram de ponta a ponta entre os núcleos reais e o serviço real com injetor simulado. Commits nos commits seguintes desta rodada. Pendente de máquina real: injeção de verdade (SendInput e demais backends) na máquina do Leozera. Nenhum build disparado; fork e design intocados.
- 20/12/2026 23:12 (ciclo RE, núcleo — sessão/cursor): cursor da sessão ligado nos dois núcleos na recriação — `vd_servidor_sessao.py` e `vd_cliente_sessao.py` ganharam a fábrica injetável de cursor (ESPEC-03 §3, §4 e §8): a auditoria achou a `CapturaCursorHost` produzindo forma/posição/visibilidade sem consumidor na sessão e o `CursorRemoto` pronto e isolado no cliente, com os 4 tipos caindo em `tipo_desconhecido`; agora o servidor emite por `passo_cursor()` só pra sessão ativa com o serviço de cursor assinado (sem permissão própria na grade), o cliente despacha os 4 tipos pro `CursorRemoto` e, na troca de monitor, reenvia a posição já no referencial do novo monitor; sem fábrica, nada sai nem entra. 22 verificações locais passaram, de ponta a ponta entre os núcleos e o produtor/consumidor reais. Commits 03659b7 (servidor), 7a25006 (cliente), 14999da e b1cf26b (READMEs). Pendente de máquina real: captura/reprodução do cursor de verdade na máquina do Leozera. Nenhum build disparado; fork e design intocados.
- 20/12/2026 22:32 (ciclo RE, núcleo — encontro/sinalização): retomada da tentativa após queda da sinalização na recriação — `recriacao/transporte/vd_encontro.py`: a auditoria contra a ESPEC-02 §4.5 achou que `sinalizacao_caiu()` refazia o registro mas perdia a tentativa em andamento (furo, corrida direta, pedido de relay ou teste de NAT), que ficava pendurada em silêncio ao fim do re-registro; agora a tentativa fica marcada e é retomada sozinha quando a presença volta (furo reenviado pro mesmo alvo, relay com UUID novo, teste de NAT refeito), sessão já aberta segue intacta e falha/encerramento limpam a marca. 17 verificações locais passaram. Commit d391b94 (código) e README do transporte no commit seguinte. Pendente de máquina real: queda de sinalização de verdade com aparelhos na rede do Leozera. Nenhum build disparado; fork e design intocados.
- 20/12/2026 22:22 (ciclo RE, núcleo — sessão/clipboard): clipboard da sessão ligado nos dois núcleos na recriação — `vd_servidor_sessao.py` e `vd_cliente_sessao.py` ganharam a fábrica injetável do `SincronizadorClipboard` (ESPEC-03 §5): a auditoria achou o sincronizador isolado na captura, sem nenhum núcleo de sessão passar por ele (servidor aceitava clipboard só com permissão, sem serviço assinado, conteúdo cru pro callback; cliente nem tratava clipboard do host e o sentido host → controlador não existia); agora os 4 tipos de clipboard exigem permissão + serviço assinado e passam pelo sincronizador (validação, anti-eco por dono, arquivos), cada lado emite por observar/anunciar e o fim da sessão esvazia a lista de arquivos do par; sem fábrica, o comportamento antigo fica intacto. 32 verificações locais passaram, incluindo os dois sentidos de ponta a ponta entre os núcleos reais e a regressão sem fábrica. Commits c86869d (servidor), c0c148a (cliente), f3b4871 e 8871b68 (READMEs). Pendente de máquina real: clipboard de verdade do sistema na máquina do Leozera. Nenhum build disparado; fork e design intocados.
- 20/12/2026 22:02 (ciclo RE, núcleo — relé/sinalização): distribuição das provas do relé pela sinalização na recriação — `recriacao/servidor/vd_servidor_rele_sinalizacao.py` novo e original (ESPEC-02 §4.4) + ligação no `vd_servidor_encontro.py`: a guarda emitia as provas e as voltas guardadas já as exigiam, mas o `relay_entrar` pareava sem distribuir prova nenhuma e o `PareamentoComProvas` não era chamado pela sinalização; agora, com o distribuidor ligado, o pareamento registra pela guarda antes de avisar qualquer lado e cada `relay_pareado` leva só a prova daquele lado em `prova_rele`, com falha fechada (`rele_prova_indisponivel`) pros dois lados se o registro falhar; 29 verificações locais passaram, incluindo as provas distribuídas anexando os dois lados na guarda e a regressão sem distribuidor. Commits 77429e9 (código), f093dec (encontro) e 6eccf85 (README). Pendente de máquina real: dois aparelhos de verdade na rede do Leozera. Nenhum build disparado; fork e design intocados.
- 20/12/2026 21:52 (ciclo RE, núcleo — pipeline de mídia/codecs): conversão de cor da etapa 2 na recriação — `recriacao/captura/vd_conversao_cor.py` novo e original (ESPEC-03 §1/§3/§9): a sessão negocia chroma I444 (VP9/AV1/H265) mas só havia conversor I420 embutido nos backends; agora BGRA<->I420 e BGRA<->I444 em BT.601 limitado, despacho pelo chroma negociado com falha fechada, formato yuv420p/yuv444p; 24 verificações locais passaram e a parte I420 é byte a byte igual à dos conversores existentes. Commits f875049 (código) e cc3350f (README). Nenhum build disparado; fork e design intocados.
- 20/12/2026 14:12 (ciclo horario, rodada c admin/assistente): ritmo preventivo de pedidos do assistente na recriacao - `recriacao/assistente/vd_assistente_ritmo.py` novo e original (ESPEC-04): janela deslizante de 60 s com teto de pedidos por janela configuravel, espera sugerida quando cheia e recusado contado a parte, pra nao tomar 429 do provedor; 23 verificacoes locais passaram. Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual (pausa do design); nenhum build.
- 20/12/2026 09:42 (ciclo horario, rodada d recriacao): ritmo de quadros do servidor de sessao na recriacao — `recriacao/servidor/vd_servidor_ritmo.py` novo e original (ESPEC-03): laco em volta da BombaQuadros que dorme so o resto do intervalo e adapta o FPS entre minimo e alvo pelo resultado de cada passo; 24 verificacoes locais passaram, incluindo interop com a bomba real. Commits 4f02a3d (codigo) e 988468f (README). Nenhum build disparado.

# Virtux Desk — Branding
- 20/12/2026 09:32 (ciclo horario, rodada c admin/assistente): troca segura de modelo do assistente na recriacao — `recriacao/assistente/vd_assistente_troca.py` novo e original (ESPEC-04): propor nao troca, pendente com prazo que vence sozinho, confirmar so com teste ok registrado depois da proposta, cancelar sem trocar e desfazer uma vez pro modelo anterior; estado fora do repo, sem ler a chave; 24 verificacoes locais passaram. Commits 79599de (codigo) e 07f3555 (README). Nenhum build disparado.

- 20/12/2026 09:22 (ciclo horário, rodada d recriação): bomba de quadros do servidor de sessão na recriação — `recriacao/servidor/vd_servidor_pipeline.py` novo e original (ESPEC-03 §3/§6): fonte de captura injetável, stride normalizado, detector de mudanças pulando tela parada, codificador e publicação pras sessões injetáveis; 19 verificações locais passaram com os módulos reais. Commits a0d2553 (código) e 8834ffa (README). Nenhum build disparado.

Produto: **Virtux Desk**, software de acesso remoto da **Virtux Tech**, baseado no fork do RustDesk (`vxleonardo/rustdesk`).

## Paleta oficial

| Uso | Cor | Hex |
| --- | --- | --- |
| Base (fundo escuro) | Petróleo Virtux | `#012933` |
| Acento | Verde Virtux | `#ABDF2E` |
| Apoio | Branco | `#FFFFFF` |

## Assets nesta pasta

- `01-icone-app.png` — ícone do aplicativo (V com seta, verde sobre petróleo)
- `02-logo-horizontal.png` — logotipo horizontal "Virtux Desk"
- `03-tela-inicial.png` — arte da tela inicial
- `04-glifo-v.png` — glifo V isolado
- `05-monograma-v.png` — monograma V
- `virtux-desk.ico` — ícone Windows multi-resolução (16 a 256 px), gerado de `01-icone-app.png`

## O que foi aplicado no código

- **Ícone do app Windows**: `virtux-desk.ico` pronto nesta pasta. A troca em `flutter/windows/runner/resources/app_icon.ico` (caminho que o `Runner.rc` referencia e que o build usa) está **PENDENTE**: o conector do GitHub usado nesta automação só envia arquivos de texto (UTF-8) e rejeitou os binários (`.png`/`.ico`). Para concluir: substituir o arquivo via upload na interface web do GitHub ou por um clone local com git, usando o `virtux-desk.ico` daqui.
- **Nome de exibição**: `flutter/windows/runner/Runner.rc` com `FileDescription` e `ProductName` = "Virtux Desk" (aparece nas propriedades do arquivo, instalador e diálogos do Windows).
- **`BINARY_NAME` mantido como `rustdesk`** de propósito: o nome do executável (`rustdesk.exe`), o serviço do Windows, os scripts de MSI/empacotamento e `librustdesk.dll` dependem desse nome em vários pontos do repositório. Trocar só o nome de exibição é o caminho seguro; renomear o binário é um projeto separado.
- `CompanyName` e `LegalCopyright` no `Runner.rc` foram mantidos do upstream (Purslane Tech), que é o detentor do código original (licença AGPL).

## Servidor próprio embutido (RESOLVIDO)

- Servidor de encontro/relay (hbbs/hbbr): `172.16.40.55` (rede local da Virtux, portas padrão 21115-21119)
- Chave pública do servidor (RS_PUB_KEY): `YmaYwDtCyRKgWzxjztV2UdRvGMuC7AkygvdLgrY46UY=` (chave pública, pode ficar no repositório)

### Como a embutida funciona neste código

Nesta versão, o `libs/hbb_common` é um submódulo e o `src/config.rs` dele **não** lê `option_env`/variáveis de ambiente: `RENDEZVOUS_SERVERS` e `RS_PUB_KEY` são constantes no código (linhas 116-117). Por isso o workflow de build do Windows (`.github/workflows/flutter-build.yml`) ganhou:

1. As variáveis `RENDEZVOUS_SERVER` e `RS_PUB_KEY` declaradas no `env` global do workflow;
2. Um passo **"Apply Virtux Desk embedded server"** no job `build-for-windows-flutter`, logo após o checkout, que substitui as duas constantes no `libs/hbb_common/src/config.rs` **da cópia de trabalho do CI** (o submódulo não é alterado no Git) e falha o build se a substituição não acontecer.

**RESOLVIDO (rodada 1):** o workflow editado foi aplicado em `.github/workflows/flutter-build.yml` via upload web, o build foi gerado com o servidor embutido e testado. O texto abaixo fica como histórico do bloqueio original.

**BLOQUEIO (17/12/2026):** o workflow já editado está pronto nesta pasta como `flutter-build.yml.virtuxdesk`, mas o push direto pra `.github/workflows/flutter-build.yml` foi negado pelo GitHub (403 "Resource not accessible by integration": o app do conector não tem a permissão *workflows*). Pra concluir: substituir o conteúdo de `.github/workflows/flutter-build.yml` pelo desse arquivo, via upload na web do GitHub ou por clone local com git. Enquanto isso não for feito, o build sai com o servidor público padrão do RustDesk.

## O que falta

- [x] Subir os binários desta pasta (`*.png`, `virtux-desk.ico`) e trocar `flutter/windows/runner/resources/app_icon.ico` — concluído na rodada 1 via upload web.
- [x] Mover `branding/flutter-build.yml.virtuxdesk` pra `.github/workflows/flutter-build.yml` — concluído na rodada 1 via upload web.
- [ ] Disparar o build: GitHub → Actions → **Flutter Tag Build** → *Run workflow* (ou publicar uma tag de versão `vX.Y.Z`). Não há disparo automático configurado neste passo.
- [ ] Testar o `.exe` gerado contra o servidor `172.16.40.55` na rede local.
- [ ] Fora da rede local, o cliente só alcança o servidor se houver IP público/DDNS ou VPN; hoje o endereço embutido é o IP interno.
- [ ] Título da janela do app vem do núcleo Rust (`get_rustdesk_app_name`), não do `Runner.rc`; mudar isso é uma etapa separada, se desejado.

## Rodada 2 — personalização visual e travas (18/12/2026)

### Cores da marca no app (Flutter)

- `flutter/lib/common.dart` (classe `MyTheme`): `accent` `0xFF0071FF` → `0xFF016A7E`; `accent50` → `0x77016A7E`; `accent80` → `0xAA016A7E`; `idColor` `0xFF00B6F0` → `0xFF5E940F` (verde Virtux escurecido pra leitura); `button` `0xFF2C8CFF` → `0xFF016A7E`; `ColorScheme` claro e escuro com `primary: accent` (era `Colors.blue`); cor padrão das caixas de mensagem `0xFF2C8CFF` → `0xFF016A7E`.
- `flutter/lib/desktop/pages/server_page.dart`: gradiente do cartão de conexão `0xff00bfe1`/`0xff0071ff` → `0xff5E940F`/`0xff016A7E`.
- `flutter/lib/desktop/pages/desktop_setting_page.dart`: faixa azul da tela Sobre `0xFF2c8cff` → `0xFF016A7E`.
- Cores semânticas (erro, sucesso, aviso) não foram tocadas.

### Textos com o nome do produto

- `src/lang/en.rs`: 21 ocorrências de "RustDesk" → "Virtux Desk" nos valores das strings (19 linhas), incluindo `powered_by_me` ("Powered by Virtux Desk").
- `src/lang/pt_BR.rs`: 28 ocorrências (25 linhas), só nos valores; as chaves (inclusive as que são o texto em inglês) ficaram intactas.
- Mantidos de propósito: "RustDesk Server Pro" (produto comercial distinto do upstream) e "[RustDesk Input]" (nome do serviço de acessibilidade no Android, que o sistema ainda exibe com esse nome).

### Trava da atualização oficial

- Como funcionava: o cliente consulta `https://api.rustdesk.com/version/latest` (URL fixa em `libs/hbb_common/src/lib.rs`, função `version_check_request`) através de `src/common.rs::do_check_software_update`. A resposta aponta pra release oficial no GitHub e o updater (`src/updater.rs`) baixa e instala — o app perderia a marca e o servidor embutido.
- Correção (só no repo principal): `do_check_software_update` em `src/common.rs` agora limpa `SOFTWARE_UPDATE_URL` e retorna `Ok(())` sem consultar o canal oficial. Todos os caminhos (checagem automática, manual e o serviço) passam por essa função. Atualizações do Virtux Desk são distribuídas pela Virtux Tech.
- Alternativa futura (não aplicada, mora no submódulo): trocar a constante `URL` em `libs/hbb_common/src/lib.rs:511` por um endpoint da Virtux que responda no formato `VersionCheckResponse`; aplicar no passo de CI, com a mesma técnica do servidor embutido.

### Pendências da rodada 2

- [ ] **Logo dentro do app** (binários, fazer via upload web; o conector só envia texto):
  - `flutter/assets/logo.png` — logo exibido na tela inicial (desktop) e nas configurações (mobile) pela função `loadLogo()` de `flutter/lib/common.dart`, que procura `logo_light.png` (tema claro), `logo_dark.png` (tema escuro) e `logo.png` (padrão). Hoje nenhum existe, então nenhum logo aparece. Usar `branding/02-logo-horizontal.png` (2172×724, exibição máxima de 300×60). O fundo da arte é petróleo escuro: conferir o contraste no tema claro ou gerar uma variante.
  - `flutter/assets/icon.png` — `loadIcon()` tenta esse PNG antes de cair pro SVG; adicionar a partir de `branding/01-icone-app.png` ou `branding/04-glifo-v.png` (1254×1254) faz o ícone interno do app usar a marca.
  - `flutter/assets/icon.svg` — glifo azul do RustDesk (viewBox 26×26), fallback do `loadIcon()` e usado em `flutter/lib/models/model.dart`. Substituir por um SVG do glifo V da Virtux (vetorizar o `04-glifo-v.png`) ou deixar obsoleto com o `icon.png` acima.
  - `res/tray-icon.ico` — ícone da bandeja do Windows, embutido por `src/tray.rs`. Substituir por versão do `virtux-desk.ico` com tamanhos pequenos (16/20/24 px). Observação: em execução, a bandeja tenta primeiro `data/flutter_assets/assets/icon.png`, então o `icon.png` acima também cobre a bandeja.
  - `res/icon.ico` e `res/icon.png` — ícones usados por instalador/serviço; avaliar a troca pelo `virtux-desk.ico` e pelo `01-icone-app.png`.
- [ ] **Nome do app na janela e na tela Sobre**: vem de `hbb_common::config::APP_NAME` (`libs/hbb_common/src/config.rs`, linha 71, padrão `"RustDesk"`), exposto por `src/common.rs::get_app_name` e, no Windows, por `get_rustdesk_app_name` (`src/flutter.rs`, linha 228). Pra virar "Virtux Desk", acrescentar no passo de CI "Apply Virtux Desk embedded server" a substituição do valor inicial de `APP_NAME` no `config.rs` do submódulo, com a mesma técnica das constantes do servidor. Não editar o submódulo no Git.
- [x] **Links da tela Sobre**: ~~a tela Sobre (desktop) ainda aponta pra `https://rustdesk.com` e `https://rustdesk.com/privacy.html`~~ — **resolvido na Etapa 10 (18/12/2026)**: os dois links passaram pras constantes únicas `kVirtuxWebsiteUrl`/`kVirtuxPrivacyUrl` (`flutter/lib/common.dart`, hoje ambas `https://virtux.com.br`) e a aba foi refeita no formato da referência, mantido o "Copyright © Purslane Tech Pte. Ltd." (licença AGPL). Ver o registro da Etapa 10 no fim deste arquivo.

## Etapa 01 — Design tokens, fonte e componentes compartilhados (18/12/2026)

Registro da Etapa 01 do PROMPT MASTER, executada sobre a master depois da auditoria da Etapa 00 (`branding/ETAPA-00-MAPA.md`). Nenhuma tela nova foi redesenhada nesta etapa.

### Tokens finais (`MyTheme` em `flutter/lib/common.dart`)

| Token | Valor | Aplicação |
| --- | --- | --- |
| `vdPetrol` | `#012933` | petróleo da marca (sidebar, cartão Nova conexão) |
| `vdPetrolDeep` | `#01222A` | petróleo profundo (gradientes) |
| `vdPetrolLight` | `#0A3D4D` | petróleo claro (item selecionado) |
| `vdLime` | `#ABDF2E` | verde Virtux (ações, rádios, switches) |
| `vdContentBg` | `#F5F4F0` | fundo claro das telas novas (era `#F7F5F1` na rodada 3) |
| `vdSurface` | `#FFFFFF` | superfície dos cards novos |
| `vdTextDark` | `#10242B` | texto principal no claro (era `#14313A` na rodada 3) |
| `vdTextSecondary` | `#64748B` | texto secundário (novo; substitui as opacidades improvisadas da rodada 3) |
| `vdBorder` | `#D6DBDD` | borda clara dos cards (substitui o literal `#E3E0DA`) |
| `vdDarkSurface` | `#082F38` | superfície escura (criado; aplicação nas etapas 13/14/17) |
| `vdTextOnDark` | `#F8FAFC` | texto sobre escuro (criado) |
| `vdError` | `#DC4545` | erro/destrutivo nas telas novas (substitui o literal `#E04F5F` da rodada 3) |
| `vdWarn` | `#D99B24` | avisos (ícone do banner de instalação; diferente de `kColorWarn` `#F5853B`, cor de status que fica) |
| `vdBannerBg` | `#F3EDE2` | fundo do banner de instalação |
| `vdFontFamily` | `Manrope` | fonte padrão do app (constante) |

Tokens da rodada 2 (`accent #016A7E`, `accent50/80`, `idColor #5E940F`, `button`) mantidos intocados. As cores globais de erro do app (`Colors.redAccent`, `error` do tema e a cor de erro de `_msgboxColor` em `common.dart`) NÃO foram trocadas: fora do escopo da etapa, risco de regressão visual fora do redesign.

### Fonte Manrope embutida (offline)

- Arquivo variável (pesos 200–800) em `flutter/assets/fonts/Manrope.ttf`; família `Manrope` declarada no `flutter/pubspec.yaml`, no mesmo formato das demais fontes.
- `MyTheme.lightTheme` e `MyTheme.darkTheme` com `fontFamily: 'Manrope'` (`MyTheme.vdFontFamily`). Se o arquivo não estiver presente, o Flutter cai pra fonte da plataforma.
- IDs grandes com números tabulares (`FontFeature('tnum')`): ID do cartão "Seu dispositivo" (home), campo de ID do cartão "Nova conexão" e ID na linha de recentes (`PeerTableRow`). O campo do cartão Nova conexão trocou a fonte `WorkSans` por Manrope (a WorkSans não é mais referenciada em `lib/`).

### Componentes compartilhados

- **Breadcrumb unificado**: novo widget `VdBreadcrumb` (+ `VdCrumb`) em `flutter/lib/common/widgets/vd_breadcrumb.dart`, usado pela home desktop e pela página de configurações. Na rodada 3 o breadcrumb estava duplicado nos dois arquivos; o visual é idêntico.
- Componentes novos da rodada 3 padronizados só nos tokens `vd*`: `_Card`, `_VdPanel`, `_VdRadio`, `_OptionSwitch` (track desligado agora é `vdBorder`), `_VdThemeOption`/`_VdThemePreview`, `RemoteIdConnectCard`, `PeerTableRow` e os cards/campos da home. Raios já consistentes (16 nos cards, 10 nos campos/botões) foram mantidos.
- Tooltips dos componentes novos com `waitDuration` de 350 ms (padrão do documento): ajuda do cartão Nova conexão (era 300 ms) e os tooltips de atualizar/alterar senha do cartão "Seu dispositivo".
- Ícones da marca conferidos, sem mudança: `loadIcon()` aponta pra `assets/icon.png` (fallback `assets/icon.svg`) e `loadLogo()` resolve `assets/logo_light.png`/`logo_dark.png`/`logo.png`.

### Parcial / pendente (registrado no mapa da Etapa 00)

- Durações de microinteração do documento (hover 120 ms, abertura de menu 140 ms, escala 0,98 etc.) não são configuráveis nos widgets padrão do Flutter nem no `mod_menu` sem trocar widgets; ficam pra auditoria da Etapa 20.
- Literais decorativos internos da prévia de tema (`#E8E6E1`, barras da miniatura) mantidos: são o desenho da miniatura, não superfície da interface.
- `vdDarkSurface` e `vdTextOnDark` criados e prontos, ainda não aplicados (sessão remota e CM são das etapas 13/14/17).

### Commits da Etapa 01

- `c42dca2` — tokens do documento + Manrope como fonte do tema (`flutter/lib/common.dart`)
- `699a69a` — declaração da família Manrope (`flutter/pubspec.yaml`)
- `14df9b0` — `VdBreadcrumb` novo + home nos tokens
- `8abce9a` — configurações com `VdBreadcrumb` e tokens
- `20557b5` — cartão Nova conexão (Manrope tabular, `vdSurface`, tooltip 350 ms)
- `df1bf1f` — `PeerTableRow` com números tabulares

## Etapa 02 — Sidebar, barra de título e estrutura principal (18/12/2026)

Registro da Etapa 02 do PROMPT MASTER: a moldura compartilhada (sidebar + estrutura) sai das páginas e vira componente único. O conteúdo das telas não foi redesenhado nesta etapa (etapas 03+).

### Sidebar compartilhada (`VdSidebar`)

- Novo widget `VdSidebar` (+ índices `VdSection`) em `flutter/lib/common/widgets/vd_sidebar.dart`, ao lado do `VdBreadcrumb` da Etapa 01. Na rodada 3 a sidebar existia só como builder privado (`_buildVdSidebar`/`_vdNavItem`) dentro da home; os dois foram removidos.
- Visual idêntico ao da rodada 3, só com tokens `vd*`: gradiente `vdPetrol → vdPetrolDeep`, logo via `loadIcon(34)` + "Virtux Desk", itens Início/Dispositivos/Favoritos/Configurações com ícone, item ativo com fundo `vdPetrolLight` arredondado + bolinha `vdLime`, largura 232.
- Rodapé com divisor e status real: ponto e texto derivados de `stateGlobal.svcStatus` combinados com a flag `stop-service` registrada pela home (mesmas chaves da rodada 3: `Ready for connections`, `connecting_status`, `not_ready_status`, `Service is not running`; ponto `vdLime`/`kColorWarn`/`vdError`). Na home o rodapé continua oculto no modo outgoing-only (`showStatusFooter`).

### Sidebar também nas Configurações

- `DesktopSettingPage` renderiza a mesma `VdSidebar` como primeiro elemento da moldura, com Configurações ativo; breadcrumb, título e abas atuais seguem à direita, sem mudança.
- Navegação funcional nos dois sentidos, sem botão morto:
  - Configurações → Início/Dispositivos/Favoritos: `DesktopHomePage.requestVdSection(index)` + `DesktopTabController.jumpToByKey(kTabLabelHomePage)` (mesmo mecanismo do ícone home do breadcrumb).
  - Pedidos entre páginas: a home registra um `RxInt` no Get com a tag `vd-home-section` (`DesktopHomePage.vdSectionTag`) e escuta mudanças, aplicando a seção com o `_vdSelectSection` existente (que também acerta a aba do `peerTabModel`: LAN em Dispositivos, Favoritos em Favoritos). `_vdSelectSection` passou a manter o `RxInt` em sincronia; registro e assinatura são desfeitos no `dispose`.
  - Home → Configurações: item Configurações da sidebar mantém o comportamento atual (`DesktopSettingPage.switch2page(tabKeys[0])`). Na página de configurações o item Configurações fica ativo e sem ação (é a página atual).

### Estrutura responsiva da moldura

- Breakpoint conservador de 900 px de largura da janela (`MediaQuery` no nível da moldura, nas duas páginas): abaixo dele a sidebar recolhe pra uma faixa de ícones de 64 px, sem textos, com tooltip (350 ms) em cada item e no ponto de status (que mostra o texto do status); acima, volta ao formato completo de 232 px.
- A área principal mantém a rolagem própria de cada tela; nenhum conteúdo interno foi tocado.

### Barra de título — deliberadamente não tocada

- A `DesktopTab` (`flutter/lib/desktop/widgets/tabbar_widget.dart`) continua sendo a barra da janela (abas, controles nativos, arrastar), sem nenhuma alteração de código ou comportamento nesta etapa.
- As cores da barra já são derivadas do tema: o widget lê `MyTheme.tabbar(context)` (extensão `TabbarTheme` registrada nos temas claro/escuro do `MyTheme`). Trocar os valores da `TabbarTheme` agora afetaria também as janelas de sessão remota (escopo das etapas 13/14), então o alinhamento fino da barra fica pra essas etapas.

### Commits da Etapa 02

- `ade3f46` — `VdSidebar` compartilhada (`flutter/lib/common/widgets/vd_sidebar.dart`)
- `993c097` — home usa a `VdSidebar` (breakpoint de 900 px, pedidos de seção entre páginas)
- `80c4d80` — configurações com a `VdSidebar` e navegação de volta pras seções da home

## Etapa 03 — Tela inicial: auditoria fina e correção de lacunas (18/12/2026)

Registro da Etapa 03 do PROMPT MASTER (TELA 01). A home da rodada 3 foi auditada item a item contra a especificação e contra o layout antigo (`buildLeftPane`/`buildIDBoard`/`buildPasswordBoard2`, que seguem vivos só no modo incoming-only). Sem reconstrução: só correções pontuais.

### Auditoria item a item

| Item | Resultado | Evidência / correção |
|---|---|---|
| 1. Seu dispositivo | Conforme, com 1 absorção registrada | ID real (`serverModel.serverId`), copiar por botão e por toque duplo, senha temporária com olho (`_vdPasswordVisible`), regenerar (`mainUpdateTemporaryPassword`, só quando `showOneTime`, igual ao cartão antigo) e lápis pras configurações de segurança (`switch2page(SettingsTabKey.safety)`, oculto com `isDisableSettings`). O botão ⋮ do cartão de ID antigo só abria as Configurações: a função segue acessível pelo item Configurações da sidebar compartilhada (Etapa 02). O texto de dica `desk_tip` do painel antigo não foi carregado pro layout novo porque a referência da Tela 01 o substitui pela linha de status do dispositivo. Aviso de senha pré-definida (`buildPresetPasswordWarning`) segue renderizado no conteúdo novo. |
| 2. Nova conexão | Conforme, com limitação registrada | `RemoteIdConnectCard`: autocomplete/histórico (`RawAutocomplete` + `AllPeersLoader`), Enter no campo dispara `onConnect()` (`onSubmitted`), botão Conectar lima + chevron com o menu real (transferir arquivo, câmera, terminal, tunelamento TCP — com os mesmos gates do app — e submenu Solicitar aprovação). Erros e diálogos continuam dentro do `connect()` existente, intocado. Limitação: o fluxo atual não expõe estado de "conectando" no botão (a conexão abre janela/diálogo próprios), então nenhum estado visual novo foi inventado. |
| 3. Dispositivos recentes | Conforme, com correção | `PeerTableRow` reusa modelo, `connectInPeerTab` e o menu contextual real do `RecentPeerCard` (`_buildPopupMenuEntry`); nome cai alias → hostname → username → ID formatado; ícone do SO (`getPlatformImage`); status real com ponto + Online/Offline; busca ligada aos globais `peerSearchText`; alternância lista/grade persistida (`kOptionPeerCardUiType`); multisseleção preservada. Correção: o texto de status agora usa `Flexible` + ellipsis pra não estourar a coluna em janela estreita (commit `e2e722c`). |
| 4. Aviso de instalação | Corrigido | O banner discreto já existia (só Windows não instalado, botão chama `mainGotoInstall()`), mas a explicação de UAC do cartão original (chave `install_tip`, presente em en + pt_BR) tinha se perdido. Restaurada como tooltip (350 ms) num ícone de informação do banner, sem texto novo (commit `e89c8da`). |
| 5. Cartões de ajuda/estado | Corrigido | Os cartões de `buildHelpCards` (daemon não instalado, erro de sistema, permissões do macOS, Wayland/DRM, versão inferior) continuam renderizando na home nova via `_buildVdBottomCards`. Duas correções: (a) com Windows não instalado, o banner tinha prioridade sobre o cartão de erro de sistema — invertido pro comportamento do layout antigo, em que `systemError` aparece antes do cartão de instalação (commit `53ea4c4`); (b) `buildInstallCard` ainda usava o gradiente rosa do upstream — restilizado pra linguagem Virtux Desk (superfície + borda `vd*`, textos e botão em petróleo/tema), valendo também pro painel incoming-only, sem mudar estrutura, condições nem o botão de fechar (commit `53ea4c4`). O cartão de atualização do upstream segue inerte: a trava de atualização da rodada 2 impede a URL de update, como desenhado. |
| 6. Responsivo do conteúdo | Corrigido | `_buildVdCardsRow` agora usa `LayoutBuilder`: abaixo de 700 px de largura de conteúdo, "Seu dispositivo" e "Nova conexão" empilham em uma coluna. Na seção de recentes, abaixo de 560 px a busca vai pra uma linha própria (com o alternador de visualização) e preenche a largura, sem sumir nem empurrar o título. Colunas da tabela (flex 5/3/3 + ações fixas de 76 px, alinhadas ao cabeçalho) mantêm nome/ID/status/botões visíveis, com ellipsis onde cabe (commit `09b3557`). A moldura (sidebar que recolhe aos 900 px) é da Etapa 02 e não foi tocada. |
| 7. Tema escuro | Conforme | Cartões, busca, alternador, cabeçalhos e a tabela usam os equivalentes do tema no escuro (`cardColor`, texto do tema, `white12`), e o cartão de conexão mantém o gradiente petróleo nos dois temas, como na referência. O banner de instalação mantém fundo bege claro com texto escuro nos dois temas (legível por construção). Com o restyle do item 5, os cartões de ajuda também passaram a derivar cores do tema no escuro. O redesenho escuro completo continua sendo a Etapa 19. |

### Commits da Etapa 03

- `e89c8da` — banner de instalação mantém a explicação de UAC (`install_tip`) em tooltip de informação
- `53ea4c4` — cartões de ajuda/instalação na linguagem vd; erro de sistema volta a ter prioridade sobre o banner
- `09b3557` — responsivo do conteúdo da home (cards empilham < 700 px; busca dos recentes ganha linha própria < 560 px)
- `e2e722c` — status da `PeerTableRow` com ellipsis em vez de overflow

### Riscos pro build

- Sem toolchain local: conferência sintática (delimitadores balanceados nos dois arquivos) e relida do remoto pós-push, idêntica às edições. Os pontos sensíveis são os dois `LayoutBuilder` novos na home (conteúdo e recentes): ambos recebem largura limitada pela moldura; a seção de recentes está dentro de `Expanded`, então a altura também é limitada.
- O restyle de `buildInstallCard` muda o visual dos cartões de ajuda também no modo incoming-only (mesmo widget compartilhado) — mudança visual intencional e registrada, sem mudança de comportamento.
- A conferência visual real (comparar com a referência, redimensionamento, tema escuro) depende do build, conforme os critérios de aceite do documento.

## Etapa 04 — Configurações gerais: auditoria fina e correção de lacunas (18/12/2026)

Registro da Etapa 04 do PROMPT MASTER (TELA 02). A aba Geral refeita na rodada 3 foi auditada item a item contra a especificação e contra a versão pré-rodada 3 do arquivo (commit `b422cad`, último estado antes do restyle `5e135c1`/`5aa32c1`). Sem reconstrução: duas correções pontuais de layout/responsivo.

### Auditoria item a item

| Item | Resultado | Evidência / correção |
|---|---|---|
| 1. Serviço | Conforme | `service()`: `Obx` sobre o `RxBool` `serviceStop` (tag `stop-service`); botão no título do card mostra `Start`/`Stop` conforme o estado e chama `start_service(serviceStop.value)` — que grava `kOptionStopService` invertido em `common.dart`, ou seja, parado→inicia e rodando→para, com o botão desabilitado por 1 s entre cliques (`serviceBtnEnabled`), idêntico ao pré-rodada 3. Status com ponto (`vdLime`/`vdError`) e texto real: chave `Running` = "Em execução" e `Service is not running` = "Serviço não está em execução" em pt_BR; `Stop` = "Parar", `Start` = "Iniciar". O respeito a `kOptionHideStopService` e ao modo outgoing-only é o mesmo de antes. |
| 2. Tema | Conforme | Três opções (`light`/`dark`/`system`) com os mesmos valores, `onChanged` e persistência do pré-rodada 3: `MyTheme.changeDarkMode(MyTheme.themeModeFromString(value))`, que grava `kCommConfKeyTheme` via `mainSetLocalOption` (sistema grava o valor padrão) e chama `mainChangeTheme`; `groupValue` vem de `getThemeModePreference().toShortString()` (`light`/`dark`/`system`, ida e volta conferidas em `common.dart`). As prévias `_VdThemePreview` são 100% código (`Container`/`Row`/`Column`, sem nenhuma imagem): mini-janela com faixa petróleo, linhas e botão lima; a do sistema (`dark: null`) é um `Row` com as duas metades, `mini(false)` + `mini(true)`. Rádio lima (anel + ponto `vdLime`) na selecionada; `isOptionFixed(kCommConfKeyTheme)` desabilita a troca como antes. |
| 3. Idioma | Conforme, com ajuste | `language()` está byte a byte igual ao pré-rodada 3: `ComboBox` alimentado por `bind.mainGetLangs()`, com `Default` (`defaultOptionLang`) inserido no topo, `initialKey` = `mainGetLocalOption(kCommConfKeyLang)` com fallback pro padrão se a chave salva não existir na lista, e `onChanged` gravando `mainSetLocalOption(kCommConfKeyLang)` + `reloadAllWindows()` + `mainChangeLanguage`. A única mudança da rodada 3 foi o contêiner: o dropdown saiu do corpo do card pra `title_suffix` do card Idioma (`languageCard()`). Ajuste desta etapa: largura do dropdown de 280 → 300 px, mais próxima da referência (commit `93a14b5`). |
| 4. Codec de hardware | Conforme | `hwcodec()` idêntico ao pré-rodada 3, exceto checkbox → switch: `_OptionSwitch` tem a mesma semântica do `_OptionCheckBox` (mesmos `optGetter`/`optSetter`/`update`), lê o valor real com `mainGetBoolOptionSync(kOptionEnableHwcodec)` (opção de servidor), grava com `mainSetBoolOption` e chama `bind.mainCheckHwcodec()` no `update` quando liga. Switch lima (`activeTrackColor: vdLime`). A visibilidade continua condicionada a `mainHasHwcodec() || mainHasVram()` via `Offstage`. |
| 5. Nada some | Conforme | Comparação mecânica contra o pré-rodada 3: a lista de filhos do `build()` é a mesma (service, theme, language, hwcodec, audio, record, WaylandCard, other, keyboardShortcuts, com as mesmas condições); o `other()` tem exatamente as mesmas 22 chaves `kOption*` e os mesmos rótulos (unicode, fechar abas, docking, ABR, wallpaper com botão Test, nova aba, port-forward mux, software/texture/D3D rendering, update, auto-update, DirectX, TCP/UDP/IPv6 punch, WebRTC + relay fallback delay, sync clipboard, keep-awake, nota ao fim da conexão, monitor switch main/min toolbar); `audio()`, `record()`, `keyboardShortcuts()` e `WaylandCard` estão idênticos (diff normalizado vazio). Nenhuma opção se perdeu na reorganização em cards. |
| 6. Responsivo | Corrigido | Na aba Geral não há cards lado a lado: Idioma e Codec já são cards de largura total empilhados, como na referência, e a rolagem é só a do `ListView` de conteúdo. A única linha multi-coluna era a do Tema (3 prévias): `_VdThemeOption` embutia um `Expanded` na raiz e as três opções só comprimiam. Agora o widget não se auto-expande mais e o `theme()` usa `LayoutBuilder`: abaixo de 600 px de largura de conteúdo, as três prévias empilham em coluna (largura total, 14 px entre elas); acima, `Row` com `Expanded` como antes (commit `a9a5e6a`). Nenhum controle é cortado: rótulos das opções usam `Flexible`, o status do Serviço é texto simples e o dropdown de idioma tem largura fixa com o título em `Expanded`. |
| 7. Tema escuro | Conforme | Sem redesenho (Etapa 19): o `_Card` no escuro usa `cardColor` do tema, borda `white12` e título da `textTheme`; os rótulos do `_VdThemeOption` e o status do Serviço herdam a cor de texto do tema; o anel não selecionado é `Colors.grey` (visível nos dois temas) e o selecionado é `vdLime`; o switch usa `vdBorder` no trilho inativo, legível no escuro; `ComboBox` de idioma/áudio deriva borda e texto do tema (`ColorThemeExtension`/`textTheme`). As cores fixas das prévias de tema são a representação das janelas clara/escura, intencionais nos dois temas. |

### Commits da Etapa 04

- `a9a5e6a` — prévia de tema empilha em coluna abaixo de 600 px (`_VdThemeOption` sem `Expanded` próprio; `theme()` com `LayoutBuilder`)
- `93a14b5` — dropdown de idioma do card Idioma de 280 → 300 px

### Riscos pro build

- Sem toolchain local: conferência sintática (delimitadores balanceados no arquivo inteiro pós-edição: `{}` 442/442, `()` 2033/2033, `[]` 188/188) e relida do remoto pós-push, idêntica às edições locais.
- O `LayoutBuilder` novo do `theme()` está dentro do `_Card` (largura limitada pela moldura) e dentro de um `ListView` (altura ilimitada, mas o builder só devolve `Row`/`Column` de altura intrínseca) — mesmo padrão dos `LayoutBuilder` da Etapa 03.
- A conferência visual real (comparar com a referência, redimensionamento, tema escuro) depende do build, conforme os critérios de aceite do documento.

## Etapa 05 — Segurança: card Permissões em duas colunas com switches (18/12/2026)

Registro da Etapa 05 do PROMPT MASTER (TELA 03). A aba Segurança foi auditada contra a referência e contra o mapa da Etapa 00 (item 3). A trava `locked` (`mainIsInstalled()` + `_lock` "Unlock Security Settings") e o `preventMouseKeyBuilder` seguem intocados.

### Auditoria item a item

| Item | Resultado | Evidência / correção |
|---|---|---|
| 1. Card Permissões + perfil | Corrigido | O seletor de perfil saiu do corpo do card pro `title_suffix` (ComboBox real de `kOptionAccessMode` em `SizedBox` de 230 px, padrão do card Idioma da Etapa 04): `''` = Custom ("Personalizada"), `full` = Full Access, `view` = Screen Share, gravando via `mainSetOption` + `setState`, desabilitado com `isOptionFixed(kOptionAccessMode)` ou com a aba travada. A semântica do perfil está preservada: em full/view, o `fakeValue` (true/false) força os switches e os desabilita; em custom, `fakeValue` é nulo e valem os valores salvos de cada permissão. |
| 2. Permissões em switches, duas colunas | Corrigido | As 13 permissões trocaram `_OptionCheckBox` por `_OptionSwitch` (mesma semântica: optGetter/optSetter, reverse, isOptionFixed, fakeValue; trilho ativo `vdLime`), com divisores finos entre as linhas (`vdBorder` no claro, `white12` no escuro) e divisor vertical entre as colunas. Ordem exata da referência — coluna 1: Teclado e mouse, Impressora remota, Área de transferência, Transferência de arquivos, Áudio, Câmera, Terminal; coluna 2: Tunelamento TCP, Reinicialização remota, Gravação da sessão, Bloqueio da entrada do usuário, Modo de privacidade, Modificações de configuração remotas. Condições de visibilidade preservadas: impressora remota e bloqueio de entrada só no Windows (`isWindows`); modo de privacidade só com `mainSupportedPrivacyModeImpls() != '[]'`. Nenhum valor foi forçado a partir da imagem: os switches leem as opções reais (`mainGetBoolOptionSync`); a última permissão aparece desligada na referência só como desenho. |
| 3. Rótulos das permissões | Corrigido | Os rótulos antigos eram frases "Habilitar ..." (chaves `Enable ...`); a referência usa substantivos curtos. Foram criadas chaves novas no bloco Virtux de `en.rs`/`pt_BR.rs`, no padrão das etapas anteriores: Keyboard and mouse, Remote printer, Clipboard, File transfer, Audio, Camera, Remote restart, Session recording, Blocking user input, Remote configuration modification. Três rótulos reusam chaves existentes: `Terminal` ("Terminal"), `TCP tunneling` ("Tunelamento TCP") e `Privacy mode`. Divergência registrada: o pt_BR de `Privacy mode` é "Modo privado" (a referência desta tela diz "Modo de privacidade"), mas a chave é compartilhada com o menu de exibição da sessão, cuja própria referência (Tela 12) usa "Modo privado" — a tradução compartilhada foi mantida. |
| 4. Nada some | Conforme | Auditoria dos demais blocos da aba contra a master, sem tocar em nenhum: `password()` (ComboBox do modo de aprovação `kOptionApproveMode`, rádios do método de verificação via `ServerModel`, comprimento da senha temporária 6/8/10, OTP numérico, botão Set permanent password → `setPasswordDialog`), `tfa()` (2FA, bot do Telegram, dispositivos confiáveis + gerenciar + expiração), `changeId()` (botão Change ID, some com `isChangeIdDisabled()`) e `more()` (card Security: share RDP, Deny LAN discovery com reverse, IP direto + porta com Apply, whitelist de IP, whitelist de ID, auto-disconnect + timeout, keep-awake, allow-only-conn-window-open e unlock PIN quando instalado). Todos já estavam em `_Card` desde a rodada 3; nenhuma opção se perdeu. |
| 5. Responsivo | Corrigido | O grid de permissões usa `LayoutBuilder`: abaixo de 700 px de largura de conteúdo, as duas colunas viram uma só, na mesma ordem de leitura (coluna 1 seguida da coluna 2), com os mesmos divisores. Os rótulos ficam no `Expanded` do `_OptionSwitch`, sem corte de controles; a rolagem continua sendo a do `SingleChildScrollView` da aba. |
| 6. Tema escuro | Conforme | Sem redesenho (Etapa 19): card, título e ComboBox derivam do tema no escuro (padrão do `_Card`/`ComboBox`); os divisores novos usam `white12` no escuro e `vdBorder` no claro; o switch usa `vdLime` no trilho ativo e `vdBorder` no inativo, legível nos dois temas; os rótulos herdam o `disabledTextColor` do tema. |

### Commits da Etapa 05

- `104d331` — chaves de idioma novas dos rótulos de permissão (en + pt_BR)
- `a29227f` — card Permissões com perfil no título e switches em duas colunas

### Riscos pro build

- Sem toolchain local: conferência sintática (delimitadores balanceados no arquivo inteiro pós-edição: `{}` 445/445, `()` 2057/2057, `[]` 195/195) e relida do remoto pós-push, idêntica às edições locais (Dart e os dois arquivos de idioma).
- O `LayoutBuilder` novo está dentro do `_Card` (largura limitada pela moldura) e o `IntrinsicHeight` envolve só o `Row` das colunas (altura intrínseca das linhas) — mesmo padrão das Etapas 03/04.
- As chaves novas de idioma vivem no bloco Virtux no topo de `en.rs`/`pt_BR.rs`; os demais idiomas caem pro texto em inglês da chave até serem traduzidos, como nas etapas anteriores.
- A conferência visual real (comparar com a referência, redimensionamento, tema escuro) depende do build, conforme os critérios de aceite do documento.

## Etapa 06 — Rede: card único no formato da referência (18/12/2026)

Registro da Etapa 06 do PROMPT MASTER (TELA 04). A aba Rede foi auditada contra a referência e contra o mapa da Etapa 00 (item 4): funcionalmente ela já era a referência (`_Network`/`_NetworkState` em `desktop_setting_page.dart`, com a trava própria `locked` de `mainIsInstalled()` + `_lock` "Unlock Network Settings" e o `preventMouseKeyBuilder`, intocados). Esta etapa foi só linguagem visual: **nenhum servidor, porta, protocolo, certificado, valor de opção ou padrão de segurança mudou** — só a apresentação das linhas dentro do card.

### Auditoria item a item

| Item | Resultado | Evidência / correção |
|---|---|---|
| 1. Card único "Rede" | Corrigido | O `_Card(title: 'Network')` foi mantido; dentro dele, as linhas viraram linhas próprias (ícone 22 px em `_accentColor` + rótulo em `_kContentFontSize`) com divisor fino entre elas (`Divider` 1 px, `vdBorder` no claro e `white12` no escuro, recuado 38 px pra alinhar com o início do rótulo), no lugar dos `ListTile`s de Material com divisor de indent 16. |
| 2. Servidor ID/Relay | Conforme (visual corrigido) | Linha de navegação com ícone `dns_outlined` (o mesmo de antes) e chevron à direita (`chevron_right` em `vdTextSecondary`/`white38`); o toque segue abrindo `showServerSettings(gFFI.dialogManager, setState)`, sem nenhuma alteração no diálogo nem nos valores. |
| 3. Proxy Socks5/Http(s) | Conforme (visual corrigido) | Linha de navegação com chevron; o toque segue abrindo `changeSocks5Proxy()`. Ícone trocado de `network_ping_outlined` pra `account_tree_outlined`, que é o glifo de hierarquia da referência. Só o glifo mudou. |
| 4. Switches no padrão vd + ajuda | Corrigido | Os três switches crus de Material viraram o padrão vd (trilho ativo `vdLime`, inativo `vdBorder`, thumb branca — os mesmos parâmetros do `_OptionSwitch` da Etapa 05). O ícone de ajuda ao lado do rótulo (`help_outline` 18 px) mostra o tooltip que já existia, com as mesmas mensagens compostas de antes; a espera do tooltip foi alinhada pros 350 ms do design system (Etapa 01; antes eram 1000 ms). Semântica preservada item a item: "Usar WebSocket" (`kOptionAllowWebSocket`) e "Permitir fallback TLS inseguro" (`kOptionAllowInsecureTLSFallback`) via `mainGetBoolOptionSync`/`mainSetBoolOption`; "Desabilitar UDP" (`kOptionDisableUdp`) lendo `mainGetOptionSync == 'Y'` e gravando `'Y'`/`'N'` via `mainSetOption`, exatamente como antes. Ícones aproximados dos da referência: WebSocket `web_asset_outlined` → `wifi`; TLS `no_encryption_outlined` → `lock_outlined`; UDP `lan_outlined` → `layers_outlined`. |
| 5. Nada muda de comportamento | Conforme | Gates de visibilidade idênticos: `kOptionHideServerSetting`, `kOptionHideProxySetting`, `kOptionHideWebSocketSetting` (com `isWeb`), o `Offstage` quando os três estão ocultos, o bloco TLS/UDP dentro do `futureBuilder` de `mainIsUsingPublicServer()` (some em servidor público) e o "Desabilitar UDP" fora do modo `outgoingOnly`. Trava `locked` e `isOptionFixed` desabilitam os switches e as linhas de navegação como antes; os rótulos usam `disabledTextColor(context, !locked)`. |
| 6. Nada some | Conforme | A aba Rede só tinha esses cinco itens (servidor, proxy, WebSocket, TLS, UDP) e os cinco continuam, na mesma ordem da referência. Nenhum outro bloco existia na aba. |
| 7. Responsivo e tema escuro | Conforme | Rótulos em `Expanded`/`Flexible`, sem corte em janela estreita (quebram de linha em vez de sumir); chevron e switch com largura fixa. Divisores e cores derivam do tema/tokens (`vdBorder`/`white12`, `vdTextSecondary`/`white38`); sem redesenho do tema escuro (Etapa 19). |

### Commits da Etapa 06

- `a13bc70` — aba Rede no formato da referência (linhas com ícone, chevrons, switches vd)

### Riscos pro build

- Sem toolchain local: conferência sintática (delimitadores balanceados no arquivo inteiro pós-edição: `{}` 450/450, `()` 2072/2072, `[]` 199/199) e relida do remoto pós-push, byte a byte idêntica à edição local.
- As linhas novas são `Row`/`InkWell` comuns dentro do `_Card` existente, sem `LayoutBuilder` nem altura intrínseca — risco estrutural menor que o das Etapas 03–05.
- Ícones usados são todos do conjunto Material padrão (`dns_outlined`, `account_tree_outlined`, `wifi`, `lock_outlined`, `layers_outlined`, `chevron_right`, `help_outline`).
- Nenhuma chave de idioma nova: os rótulos reusam as chaves existentes (`Network`, `ID/Relay Server`, `Socks5/Http(s) Proxy`, `Use WebSocket`, `Allow insecure TLS fallback`, `Disable UDP` e as dicas `websocket_tip`, `allow-insecure-tls-fallback-tip`, `disable-udp-tip`).
- A conferência visual real (comparar com a referência, redimensionamento, tema escuro) depende do build, conforme os critérios de aceite do documento.

## Assistente de IA (Freefall) — integração inicial (18/12/2026)

Registro da primeira etapa da integração do assistente de IA do prestador (o "skydive"), com base no projeto **Freefall** (github.com/walidboulanouar/freefall, licença MIT), conforme a decisão registrada em `~/workspace/acesso-remoto/ASSISTENTE-IA-PLANO.md`. O assistente é **do prestador**: vive na janela de quem controla, nunca no lado de quem é controlado.

### Desenho da integração

O Freefall roda como **processo companheiro** (sidecar) ao lado do app. Nenhum código do Freefall foi copiado pro nosso repositório: o Virtux Desk só localiza, configura, lança e para o companheiro, por arquivos simples na pasta `assistant/`. O núcleo Rust e o motor de sessão não foram tocados.

### O que entrou

- **`assistant/`** (pasta nova na raiz): `README.md` (como funciona, pré-requisitos, localização e lançamento do companheiro, segurança, licença e atribuição do Freefall), `freefall-virtux.json` (configuração padrão: `enabled=false`, `model` vazio, `mode=dry-run`, `capture_scope=session-window`, `log_file=assistant.log`; **nenhuma chave de API** neste arquivo nem em nenhum outro do repo) e `launch_assistant.py` (lançador em Python puro, só stdlib: valida a configuração, localiza o Freefall por `VIRTUX_FREEFALL_CMD` ou pelo PATH, lê o pedido de `request.txt`, roda `freefall run --provider <modelo> --text <pedido>` com `--live` só no modo `drive`, espelha a saída no log, e encerra junto quando o app pai morre ou quando aparece `assistant/stop.flag`; erros saem com códigos claros 2 a 6, sem traceback).
- **Chaves de idioma** novas no bloco Virtux de `src/lang/en.rs` e `src/lang/pt_BR.rs`: AI Assistant, What should the assistant do?, Start assistant, Stop assistant, Assistant is running, Assistant is off, Assistant not configured, Recent assistant actions, No assistant actions yet, Type a request first, Assistant mode.
- **Botão e painel na barra da sessão** (`flutter/lib/desktop/widgets/remote_toolbar.dart`): botão de faísca (`Icons.auto_awesome`) ao lado do botão de gravar, só fora da web e só na janela de quem controla; fica lima (`vdLime`) enquanto o assistente roda. O botão abre um diálogo no padrão da sessão (`ffi.dialogManager` + `CustomAlertDialog`) com: estado real (ponto lima/vermelho/cinza + texto), modo da configuração, campo de texto pro pedido, botões Ativar/Parar e a caixa de log em `vdDarkSurface`/`vdTextOnDark` com as últimas linhas do log da sessão, relidas a cada 2 segundos. O painel conversa com o lançador **só pelos arquivos combinados** (config, `request.txt`, `stop.flag`, log): estado é o processo real e o conteúdo é a cauda do log. Nenhum protocolo novo foi inventado e nenhuma resposta em tempo real é prometida.

### Como o painel localiza a pasta do assistente

1. Variável de ambiente `VIRTUX_ASSISTANT_DIR`;
2. pasta `assistant` ao lado do executável;
3. pasta `assistant` na pasta de trabalho atual.

O painel lança `python launch_assistant.py` (tentando `python`, `python3`, `py`) com `VIRTUX_PARENT_PID` apontando pro app. Parar grava `stop.flag` e, se o lançador não sair em 3 segundos, o painel o encerra.

### Commits desta etapa

- `45da789` — pasta `assistant/` (README, configuração padrão, lançador)
- `dae6290` — chaves de idioma do assistente (en + pt_BR)
- `c6a4773` — botão e painel do assistente na barra da sessão

### Depende de

- **Instalar o Freefall ao lado**, no computador do prestador, com o comando `freefall` no PATH ou `VIRTUX_FREEFALL_CMD` definido; sem isso o painel mostra "Assistente não configurado" e o lançador sai com código 4.
- Python 3 no PATH do prestador, pro lançador.
- Modelo escolhido no `freefall-virtux.json` da instalação e chave de API configurada **no próprio Freefall** (decisão do dono: o modelo ele escolhe depois; o Freefall aceita OpenAI, Anthropic, Gemini, OpenRouter e modelos locais).

### Limitações honestas desta etapa

- O `capture_scope=session-window` é uma regra declarada e validada (outro valor é erro de configuração). O recorte técnico de captura só pra janela da sessão ainda não existe: quem mantém o foco na janela é o prestador, supervisionando. A pausa ao mexer o mouse/teclado e o gate de ações sensíveis são comportamentos do próprio Freefall.
- O painel mostra a cauda do log com 2 segundos de atraso típico; não é um chat em tempo real.
- O lançador foi testado nesta máquina com um Freefall falso (caminhos de erro 2, 3, 4, 5, execução com log e parada por stop.flag). O Freefall real ainda não foi exercitado ponta a ponta.

### Próximas etapas

- Desenho fino do painel nas Etapas 13/14 do redesign (hoje é um diálogo simples).
- Tela de configurações do assistente dentro do app (hoje a configuração é o JSON da pasta `assistant/`).
- Recorte de captura restrito à janela da sessão; pedido por voz.

### Riscos pro build

- Sem toolchain local: conferência sintática do Dart (delimitadores balanceados no arquivo inteiro pós-edição: `{}` 521/521, `()` 1780/1780, `[]` 95/95) e relida do remoto pós-push. As APIs usadas seguem padrões já presentes no próprio arquivo e em arquivos irmãos (`ffi.dialogManager.show` + `CustomAlertDialog` + `dialogButton`, `dart:io` importado como nos demais arquivos desktop, primitivas `_IconMenuButton`).
- O botão novo entra na barra ao lado do de gravar, com `if (!isWeb)`, sem mudar docking, pin nem recolhimento da barra.
- A conferência visual e funcional real (abrir a sessão, abrir o painel, ativar com o Freefall instalado) depende do build, conforme os critérios de aceite do documento.

## Etapa 07 — Exibição: grade 2×2 da referência, rádios vd e switches nas opções (18/12/2026)

Registro da Etapa 07 do PROMPT MASTER (TELA 05). A aba Exibição (`_Display`/`_DisplayState` em `desktop_setting_page.dart`) foi auditada contra a referência, contra o mapa da Etapa 00 (item 5) e contra o inventário real de opções da aba. A referência manda no layout: grade 2×2 (Estilo de visualização | Estilo de rolagem / Qualidade de imagem | Codec em duas colunas) + card largo da velocidade do trackpad. Abaixo da grade, os blocos que a referência não mostra continuam, na mesma linguagem: Modo do teclado, Modo de privacidade (implementação) e Outras opções padrão.

**Achado de auditoria (divergência do briefing original da etapa):** três itens citados no briefing não existem na aba Exibição deste fork — "Resolução automática" (`kOptionEnableAutoResolution` não existe no código), "Taxa de bits adaptável" e "Usar DirectX" existem, mas moram no `other()` da aba **Geral** (`kOptionEnableAbr` e `kOptionDirectxCapture`, preservados na Etapa 04), e "Silenciar ao bloquear" não existe (o parente real é o `Mute`/`kOptionDisableAudio` de Outras opções). Nada foi inventado nem movido de aba: a etapa organizou o que a aba tem, como manda o documento ("não inventar funcionalidades"). O "FPS personalizado" do briefing é o slider de FPS de `custom-fps` dentro da qualidade Personalizada, preservado intocado.

### Auditoria item a item

| Item | Resultado | Evidência / correção |
|---|---|---|
| 1. Grade 2×2 responsiva | Corrigido | Novo `_cardRow` em `_DisplayState`: `LayoutBuilder` com os pares (Visualização, Rolagem) e (Qualidade, Codec) lado a lado em `Expanded` a partir de 900 px de conteúdo; abaixo disso, os cards empilham em uma coluna com a margem padrão. O `_Card` ganhou o parâmetro opcional `margin` (padrão = margens atuais; nenhuma outra aba mudou) pra grade usar 24 px nas bordas e 24 px de vão central (12 + 12). |
| 2. Estilo de visualização | Corrigido (visual) | Os 2 rádios de `kOptionViewStyle` (`kRemoteViewStyleOriginal`/`kRemoteViewStyleAdaptive`, rótulos `Scale original`/`Scale adaptive`) viraram `_VdRadio` (ponto lima). Mesma gravação via `mainSetUserDefaultOption` + `setState`, mesmo `isOptionFixed` desabilitando. |
| 3. Estilo de rolagem | Corrigido (visual) | Os 3 rádios de `kOptionScrollStyle` (auto/bar/edge) viraram `_VdRadio`; o `EdgeThicknessControl` de `kOptionEdgeScrollEdgeThickness` continua no `Offstage` quando "nas bordas" está ativo, com o mesmo parse (padrão 100.0) e a mesma gravação arredondada. Bloco `if (!isWeb)` preservado. |
| 4. Qualidade de imagem | Corrigido (visual) | Os 4 rádios de `kOptionImageQuality` (best/balanced/low/custom) viraram `_VdRadio`; o `Offstage` com `customImageQualitySetting()` (slider de qualidade `custom_image_quality` + slider de FPS `custom-fps` + caixa "Mais", em `setting_widgets.dart`) está intocado — limites, divisões, debounce de 1 s e chaves iguais. |
| 5. Codec em duas colunas | Corrigido | Os rádios de `kOptionCodecPreference` viraram `_VdRadio` e o card monta duas colunas por `LayoutBuilder` (abaixo de 360 px de card, uma coluna só): com os 6 codecs, esquerda = Auto/VP8/VP9 e direita = AV1/H264/H265, como na referência. H264/H265 continuam condicionais ao JSON de `mainSupportedHwdecodings()` (mesmo try/catch e mesmo `debugPrint`); valores `'auto'/'vp8'/'vp9'/'av1'/'h264'/'h265'` e ordem inalterados. |
| 6. Velocidade do trackpad | Conforme (intocado) | O card continua com o `TrackpadSpeedWidget` real (slider + campo % sincronizados, `kKeyTrackpadSpeed`, limites `kMinTrackpadSpeed`/`kMaxTrackpadSpeed`, debounce de 1 s na gravação) — arquivo `setting_widgets.dart` não foi tocado. Só a posição mudou: segue logo abaixo da grade, em card largo, como na referência. |
| 7. Modo do teclado | Conforme (intocado) | O card com o `ComboBox` de `kOptionKeyboardMode` (Map/Translate/Legacy, gate `shouldShowKeyboardModeSetting()`) não mudou em nada. |
| 8. Modo de privacidade (implementação) | Corrigido (visual) | Os rádios dinâmicos das implementações (`privacy-mode-impl-key`, via `mainSetOption`/`mainGetOptionSync`, padrão de `mainDefaultPrivacyModeImpl()`) viraram `_VdRadio`. O card continua sumindo (`Offstage`) com menos de 2 implementações e no erro de parse do JSON — comportamento idêntico. |
| 9. Outras opções padrão viram switches | Corrigido | O `otherRow` trocou o `Checkbox` cru pelo `_OptionSwitch` (trilho lima), roteando a leitura/escrita pelos **mesmos** helpers de antes via `optGetter`/`optSetter`: `getOtherDefaultSettingOption`/`setOtherDefaultSettingOption` (opções padrão do usuário, não as bool de servidor), com o caso especial `'N'` de `kOptionEnableFileCopyPaste`, o `defaultOptionNo` nas demais e o `setState` após gravar. A trava usa `enabled: !isOtherDefaultSettingReadOnly(key)`, que cobre `isOptionFixed` + a regra extra do terminal (`kOptionAllowTerminalClipboardWrite` com `isDisableSettings()`); o `_OptionSwitch` ainda aplica o próprio `isOptionFixed` por dentro. |
| 10. Nada some (auditoria mecânica) | Conforme | Comparação automática do inventário da seção `_Display` antes × depois: **nenhuma chave de opção entrou ou saiu** (conjunto idêntico de `kOption*`/`kKey*`/valores de codec); contagens conferidas — `_Radio` 16 → 0 e `_VdRadio` 0 → 16 (2 visualização + 3 rolagem + 4 qualidade + 6 codec + 1 privacidade), `Checkbox` 1 → 0 e `_OptionSwitch` 0 → 1 no `otherRow`, e `TrackpadSpeedWidget`, `EdgeThicknessControl`, `customImageQualitySetting()` e `ComboBox` 1 → 1. A lista `otherDefaultSettings()` (20 itens com seus gates de plataforma: cursor remoto, seguir cursor, seguir janela, zoom do cursor, monitor de qualidade, Mute, copiar/colar arquivos, desabilitar área de transferência, **Bloquear após o fim da sessão** `kOptionLockAfterSessionEnd`, modo de privacidade, cor 4:4:4, roda do mouse invertida, trocar botões do mouse, janelas individuais, usar todos os monitores, terminal persistente, clipboard do terminal etc.) não foi tocada — mora em `setting_widgets.dart`, fora desta etapa. Nenhum valor padrão mudou: nenhuma gravação trocou de chave nem de formato. |
| 11. Tema escuro | Conforme | Sem redesenho (Etapa 19): `_VdRadio` e `_OptionSwitch` já derivam anel/texto do tema e usam `vdLime` no ativo; o `_Card` usa `cardColor`/`white12` no escuro. Nada específico da aba foi pintado à mão. |

### Commits da Etapa 07

- `6ba3708` — grade 2×2 (linha 1: visualização e rolagem com `_VdRadio`; `_Card` com margem opcional)
- `03ae75f` — grade 2×2 (linha 2: qualidade com `_VdRadio`; codec em duas colunas)
- `373195d` — modo de privacidade com `_VdRadio` e Outras opções como switches vd

### Riscos pro build

- Sem toolchain local: conferência sintática (delimitadores balanceados no arquivo inteiro pós-edição: `{}` 459/459, `()` 2100/2100, `[]` 202/202) e relida do remoto pós-push, byte a byte idêntica à edição local.
- Os dois `LayoutBuilder` novos (grade e colunas do codec) seguem o padrão dos das Etapas 03–05; o da grade fica no `ListView` da aba (largura limitada, altura livre) e o do codec dentro do `_Card`, sem altura intrínseca envolvida.
- O `_OptionSwitch` no `otherRow` depende dos parâmetros `optGetter`/`optSetter`/`enabled` já existentes desde a Etapa 05 — nenhum componente compartilhado mudou de contrato; o `margin` novo do `_Card` é opcional e o padrão reproduz exatamente as margens anteriores pras demais abas.
- Nenhuma chave de idioma nova: todos os rótulos reusam as chaves existentes (`Default View Style`, `Scale original`, `Good image quality`, `Default Codec`, `Privacy mode` e os rótulos de `otherDefaultSettings()`).
- A conferência visual real (comparar com a referência, redimensionamento, tema escuro) depende do build, conforme os critérios de aceite do documento.

## Etapa 08 — Conta: card no formato da referência com estado real (18/12/2026)

Registro da Etapa 08 do PROMPT MASTER (TELA 06). A aba Conta (`_Account`/`_AccountState` em `desktop_setting_page.dart`) foi redesenhada no formato da referência: card único "Conta" com uma linha — avatar à esquerda, textos no meio e o botão de ação à direita.

**REGRA DURA (limitação real, registrada no mapa da Etapa 00, item 6):** o servidor open source (hbbs/hbbr) **não tem backend de contas** — login de conta é recurso do RustDesk Server Pro. O status exibido é o **real**, lido de `gFFI.userModel.userName` (vazio = deslogado, que é o caso de hoje). Nenhum usuário falso, nenhum status "conectado" inventado, nenhuma chamada de rede nova. **Login de verdade continua dependendo de um servidor com contas**; esta etapa é só visual, como manda o documento.

### Auditoria item a item

| Item | Resultado | Evidência / correção |
|---|---|---|
| 1. Card no formato da referência | Corrigido | `accountAction()` + `useInfo()` viraram `accountInfo()`: um `Obx` só sobre o `userModel` montando avatar + textos + botão numa `Row` dentro do mesmo `_Card(title: 'Account')`. O contêiner interno com fundo `surfaceContainerHighest` do `useInfo()` saiu — o conteúdo senta direto no card, como na referência. |
| 2. Deslogado (o caso real hoje) | Corrigido | Círculo de avatar com ícone de pessoa (`_personAvatar`: anel `vdBorder`/`white24`, glifo `Icons.person` em `vdTextSecondary`/`white54`), título "Não conectado" (chave `Not logged in`, da rodada 3) e texto explicativo honesto novo (item 5). |
| 3. Botão Entrar | Corrigido | Botão lima no padrão do Conectar da home (`vdLime`, texto `vdPetrolDeep`, seta `arrow_forward`, raio 10) com o rótulo da chave `Sign in` ("Entrar"), abrindo o **`loginDialog()` existente** — fluxo de autenticação intocado, sem login paralelo. |
| 4. Logado (servidor com contas, se um dia houver) | Conforme (repaginado) | Mesmo comportamento real de antes, no mesmo card: avatar real via `buildAvatarWidget` + `bind.mainResolveAvatarUrl` (agora com o círculo de pessoa como `fallback` quando não há imagem, e tamanho 48 alinhado ao estado deslogado), nome de exibição (`displayNameOrUserName`, 16 px semibold) e `@usuário` em `SelectionArea`, como hoje. O botão vira secundário (contorno `vdBorder`/`white24`) com o **mesmo rótulo de antes** — `Sair (conta)` via `accountLabelWithHandle` — abrindo o `logOutConfirmDialog()` existente. |
| 5. Texto honesto do estado deslogado | Corrigido | Chave nova `account_tip` no bloco Virtux de `en.rs`/`pt_BR.rs`: "A conta conecta este app ao servidor da Virtux. Este servidor não oferece contas, então o Virtux Desk funciona normalmente sem entrar." Sem promessa de função inexistente. Demais idiomas caem pro texto em inglês pelo fallback do `translate_locale` (conferido em `src/lang.rs`), padrão das etapas anteriores. |
| 6. Condições e reatividade preservadas | Conforme | A aba continua registrada só com `!bind.isDisableAccount()` em `DesktopSettingPage.tabKeys` (não tocado). As leituras reativas (`userName`, `avatar`, `displayNameOrUserName`) seguem dentro do `Obx`, como antes. Nenhuma opção, chave de gravação ou chamada `bind.*` mudou. |
| 7. Responsivo | Corrigido | `LayoutBuilder`: abaixo de 560 px de conteúdo, o botão desce pra baixo da linha avatar+textos em vez de espremer os textos; título com ellipsis e texto explicativo quebrando em várias linhas. |
| 8. Tema escuro | Conforme | Sem redesenho (Etapa 19): título deriva do tema/`vdTextDark`, texto secundário `vdTextSecondary`/`white60`, anel do avatar `white24` no escuro. |

### Commits da Etapa 08

- `77e8232` — chave `account_tip` (en + pt_BR)
- `45a740f` — card da Conta no formato da referência com estado real

### Riscos pro build

- Sem toolchain local: conferência sintática (delimitadores balanceados no arquivo inteiro pós-edição: `{}` 465/465, `()` 2146/2146, `[]` 206/206) e relida do remoto pós-push, byte a byte idêntica à edição local nos arquivos tocados.
- O estado **logado não é alcançável com o servidor open source atual** (sem backend de contas): o caminho foi preservado por construção (mesmas leituras do `userModel`, mesmos diálogos), mas só poderá ser conferido em tela se um dia houver servidor com contas. O estado deslogado é o que o build vai mostrar.
- O `LayoutBuilder` novo fica dentro do `_Card` (largura limitada), no padrão das Etapas 03–05, sem altura intrínseca envolvida.
- A conferência visual real (comparar com a referência, redimensionamento, tema escuro) depende do build, conforme os critérios de aceite do documento.

## Etapa 09 — Impressora: rádios vd nos trabalhos recebidos e aviso de instalação com ícone (18/12/2026)

Registro da Etapa 09 do PROMPT MASTER (TELA 07). A aba Impressora (`_Printer`/`__PrinterState` em `desktop_setting_page.dart`, só Windows) foi reorganizada na linguagem da referência, que tem dois cards: "Trabalhos de impressão enviados" (`outgoing()`) e "Trabalhos de impressão recebidos" (`incoming()`).

**Divergência do briefing da etapa (auditoria contra o código real):** o briefing citava chaves de outra revisão do upstream — `kPrinterSelectedPrinterName`, `kPrinterSelectedOutputFormat` (auto/pdf/png/ps) e `kPrinterPrintAction` (default/silent/ask) — que **não existem neste fork** (grep no arquivo, em `consts.dart` e em `flutter/lib/models/printer_model.dart`). As chaves reais da aba, conferidas no código e no mapa da Etapa 00 (item 7), são: `kKeyPrinterIncomingJobAction` (`printer-incomming-job-action`; valores `dismiss` / `''` = impressora padrão / `selected`), `kKeyPrinterSelected` (`printer-selected-name`) e `kKeyPrinterAllowAutoPrint` (`allow-printer-auto-print`). **Não existe opção de formato de saída nesta aba/revisão** — nada foi inventado pra preencher o briefing; a implementação seguiu a referência (TELA 07) sobre a estrutura real, que bate com ela card a card.

**Decisão sobre a ação de impressão (item 2 do briefing):** os três estados reais da ação dos trabalhos recebidos (Dispensar / Usar impressora padrão / Usar impressora selecionada) ficaram como **rádios `_VdRadio`** — nenhum estado foi fundido em switch. O comportamento "perguntar × automático" desta revisão é o booleano independente `allow-printer-auto-print`: desligado, o trabalho recebido aguarda o diálogo de impressão do usuário (pergunta); ligado, imprime direto na impressora escolhida. A referência desenha esse controle como caixa de marcação e o `_OptionCheckBox` atual já grava essa mesma opção local com a mesma condição de habilitação (desabilitado no modo Dispensar) — foi mantido como checkbox, sem remapeamento ambíguo e sem risco de apagar estado do usuário.

### Auditoria item a item

| Item | Resultado | Evidência / correção |
|---|---|---|
| 1. Card Enviados — estados reais preservados | Conforme | `outgoing()` intocado na lógica: SO sem suporte (`printer-os-requirement-tip`), cliente não instalado, driver não instalado (botão "Install Printer" + handler `install-printer-res` do `platformFFI`) e pronta (`printer-…-ready-tip`), com as mesmas condições (`is-support-printer-driver`, `mainIsInstalled()`, `is-printer-installed`). |
| 2. Card Enviados — aviso de instalação igual à referência | Corrigido (só visual) | O aviso de cliente não instalado ganhou o ícone de informação âmbar (`Icons.info_outline` em `MyTheme.vdWarn`) à esquerda do texto, como na referência. Os demais avisos não mudaram. |
| 3. Card Recebidos — três estados em rádios vd | Corrigido | Os três `_Radio` viraram `_VdRadio` (mesmo contrato: value/groupValue/label/onChanged), na ordem da referência: Dispensar (`dismiss`), Usar impressora padrão (`''`), Usar impressora selecionada (`selected`). Gravação idêntica: `mainSetLocalOption(kKeyPrinterIncomingJobAction)` + `setState`. |
| 4. Seletor de impressora com a lista real | Conforme (recuo corrigido) | O mesmo `ComboBox` com a lista real de `PrinterOptions.load()` (`printerNames`/`printerName`), exibido só quando a lista não está vazia, habilitado só no modo selecionada, gravando `kKeyPrinterSelected`. Nenhum nome de impressora inventado. Recuo esquerdo de 10 → `_kRadioLeftMargin + 30`, alinhando o seletor aos rótulos dos rádios como na referência. |
| 5. Imprimir automaticamente | Conforme (decisão registrada acima) | `_OptionCheckBox` mantido: rótulo `auto-print-tip`, `isServer: false` (opção local `allow-printer-auto-print`), `enabled` = ação diferente de Dispensar. |
| 6. Nada some | Conforme | Auditoria mecânica do bloco `_Printer` antes × depois: mesmas chaves (`kKeyPrinterIncomingJobAction`, `kKeyPrinterSelected`, `kKeyPrinterAllowAutoPrint`), mesmas chamadas `bind.*` e mesmas condições de visibilidade. Registro da aba intocado (`isWindows` + `kOptionHideRemotePrinterSetting`). `kKeyPrinterSave` é do diálogo de impressão da sessão, fora desta aba — intocado. |
| 7. Responsivo / tema escuro | Conforme | `_VdRadio` tem o rótulo em `Expanded` (quebra sem cortar) e cores derivadas do tema/tokens vd; o ícone usa o token `vdWarn`. Sem redesenho escuro (Etapa 19). |

### Commits da Etapa 09

- `c46b947` — trabalhos recebidos com `_VdRadio` e seletor alinhado aos rótulos
- `5396c21` — aviso de instalação dos trabalhos enviados com ícone `vdWarn`

### Riscos pro build

- Sem toolchain local: conferência sintática (delimitadores balanceados no arquivo inteiro pós-edição: `{}` 465/465, `()` 2149/2149, `[]` 207/207) e relida do remoto pós-push, byte a byte idêntica à edição local.
- A aba só existe no Windows e os estados do card Enviados dependem da máquina (instalado × driver instalado): o estado da referência (cliente não instalado) é um dos quatro reais e foi o que ganhou o ícone; os outros três estados só aparecem nas condições correspondentes.
- A conferência visual real (comparar com a referência, redimensionamento, tema escuro) depende do build, conforme os critérios de aceite do documento.

## Etapa 10 — Sobre: card da referência, links da Virtux e atribuição preservada (18/12/2026)

Registro da Etapa 10 do PROMPT MASTER (TELA 08). A aba Sobre (`_About`/`_AboutState` em `desktop_setting_page.dart`) saiu do `_Card` com linhas de texto soltas e da faixa petróleo antiga pro formato da referência: painel `_VdPanel` (o componente criado pras páginas sem a linha de título do `_Card` — o comentário dele já citava o About) com logo oficial no topo, título de seção, linhas rotuladas com divisores, links com ícone de abrir e rodapé de atribuição em texto simples.

**Auditoria contra o código real (conferido nesta etapa, sem confiar em memória):**

- Os dados são os mesmos de antes, das mesmas chamadas: `bind.mainGetVersion()`, `bind.mainGetBuildDate()`, `bind.mainGetFingerprint()`, `bind.mainGetMyId()` e `bind.mainGetLicense()` — o `futureBuilder` não mudou.
- **Links antes:** `Privacy Statement` → `https://rustdesk.com/privacy.html` e `Website` → `https://rustdesk.com`, fixos no código da aba. **Links depois:** `launchUrlString(kVirtuxPrivacyUrl)` e `launchUrlString(kVirtuxWebsiteUrl)` — as constantes únicas da rodada 3 em `flutter/lib/common.dart` (linhas 249–250), hoje **ambas** valendo `https://virtux.com.br` (a constante de privacidade não tem caminho próprio; se a Virtux publicar uma página de privacidade, é uma linha em `common.dart`). O comportamento de abrir o link não mudou (nesta página sempre foi `launchUrlString`, da `url_launcher`). A pendência antiga "Links da tela Sobre" deste arquivo foi marcada como resolvida.
- O nome exibido vem da própria arte oficial: `loadLogo()` resolve `assets/logo_light.png` → `assets/logo.png` no claro e `assets/logo_dark.png` → `assets/logo.png` no escuro; só o `logo.png` existe no repo (a logo horizontal oficial, símbolo V + "Virtux Desk"). O nome que o app reporta (`bind.mainGetAppNameSync()`, exposto pelo getter `appName` de `common.dart`) é "Virtux Desk" pelo passo de marca do build — bate com a wordmark da arte.
- Chaves de idioma conferidas e reutilizadas, nenhuma criada: `About RustDesk` → "About Virtux Desk"/"Sobre o Virtux Desk" (título da seção, como na referência), `Version`, `Build Date`, `Fingerprint`, `ID`, `Privacy Statement`, `Website`, `Based on RustDesk` → "Baseado no RustDesk", `Copy Fingerprint` (tooltip do botão de copiar, já existia) e `Copied` (toast).

### Auditoria item a item

| Item | Resultado | Evidência / correção |
|---|---|---|
| 1. Card no formato da referência com logo, nome, versão e data reais | Corrigido | `_VdPanel` com `loadLogo()` no topo (máx. 300×60, asset oficial), título `translate('About RustDesk')` em 17 px negrito e linhas `Version`/`Build Date` com os valores reais das mesmas chamadas `bind.*`, ainda selecionáveis (`SelectionArea`, como antes). |
| 2. Impressão digital e ID do dispositivo | Corrigido (novo, da referência e do mapa) | Os dois valores, que antes ficavam em texto aberto, agora são exibidos **mascarados** no ritmo da referência: fingerprint agrupado de 4 em 4 (`•••• •••• …`) e ID de 3 em 3, gerados do comprimento real de cada valor (função `_masked`), sem expor o conteúdo. O fingerprint ganhou o botão de copiar da referência: copia o valor **real** pra área de transferência (`Clipboard.setData`) com toast `Copied`. A linha do fingerprint segue condicionada a `!isWeb`, como antes. |
| 3. Linhas de atribuição preservadas e legíveis (AGPL) | Conforme | A faixa petróleo (`Color(0xFF016A7E)`) saiu e o conteúdo dela virou linhas simples no rodapé do card, como a referência mostra: `Based on RustDesk` ("Baseado no RustDesk"), `Copyright © {ano} Purslane Tech Pte. Ltd.` + o texto da licença (`mainGetLicense()`), e o `Slogan_tip` que também morava na faixa. Nada foi apagado nem escondido. |
| 4. Botões Website e Privacidade pras constantes da Virtux | Corrigido | Ver auditoria acima: antes `rustdesk.com`/`rustdesk.com/privacy.html` fixos; depois `kVirtuxWebsiteUrl`/`kVirtuxPrivacyUrl` (= `https://virtux.com.br`). As linhas viraram linhas de navegação com `Icons.open_in_new` à direita, sem o sublinhado antigo — comportamento de abertura idêntico. Não restou nenhuma ocorrência de `rustdesk.com` em `desktop_setting_page.dart`. |
| 5. Nada some | Conforme | Os cinco dados buscados continuam buscados e exibidos (versão, data, fingerprint, ID, licença); os dois links continuam abrindo os mesmos tipos de página (privacidade e website); o slogan e o copyright seguem visíveis. Nenhuma outra aba foi tocada. |
| 6. Responsivo / tema escuro | Conforme com ressalva | Linhas em `Row` com `Expanded` flex 2/3 (rótulo/valor) — sem corte em janela estreita; cores derivadas do tema e dos tokens vd (`vdTextDark`, `vdTextSecondary`, `vdBorder`; no escuro, brancos equivalentes). **Ressalva:** no tema escuro a logo cai pro mesmo `logo.png` (não existe `assets/logo_dark.png` no repo), cuja wordmark é petróleo escuro sobre o card escuro — contraste baixo até existir a variante clara da logo; registrar pra Etapa 19 (tema escuro) ou pra uma rodada de assets. Sem redesenho escuro nesta etapa. |

### Commits da Etapa 10

- `caa23f9` — aba Sobre no formato da referência (painel com logo oficial, valores mascarados com copiar no fingerprint, links pras constantes da Virtux, rodapé de atribuição)

### Riscos pro build

- Sem toolchain local: conferência sintática (delimitadores balanceados no arquivo inteiro pós-edição: `{}` 467/467, `()` 2188/2188, `[]` 209/209) e relida do remoto pós-push, byte a byte idêntica à edição local.
- As APIs usadas seguem padrões já presentes no arquivo/projeto: `_VdPanel` e `loadLogo()` (rodada 3/`common.dart`), `Clipboard.setData` (`flutter/services.dart` já importado nesta página), `showToast` (já usado nesta página), `Tooltip` + `InkWell` pro botão de copiar.
- O mascaramento é só de exibição: o fingerprint real continua acessível pelo botão de copiar e o ID real continua visível no cartão "Seu dispositivo" da tela inicial — nenhuma função depende do texto aberto que a aba mostrava.
- A conferência visual real (comparar com a referência, redimensionamento, tema escuro) depende do build, conforme os critérios de aceite do documento.

## Etapa 11 — Menu contextual de dispositivos: linguagem vd, ícones por item e Apagar em vdError (18/12/2026)

Registro da Etapa 11 do PROMPT MASTER (TELA 16). O menu é montado em `flutter/lib/common/widgets/peer_card.dart` (`BasePeerCard._buildPopupMenuEntry()` → `_buildMenuItems()` por subclasse: `RecentPeerCard`, `FavoritePeerCard`, `DiscoveredPeerCard`, `AddressBookPeerCard`, `MyGroupPeerCard`), exibido via `mod_menu.showMenu` com as primitivas de `flutter/lib/desktop/widgets/popup_menu.dart` e renderizado por `flutter/lib/desktop/widgets/material_mod_popup_menu.dart`; a superfície vem do `popupMenuTheme` do `MyTheme` (`flutter/lib/common.dart`). O mesmo menu serve ao botão de três pontos dos cartões, ao clique direito onde já abria e à linha-tabela da home (`PeerTableRow`, rodada 3). Etapa visual + organização: nenhuma ação, condição de exibição ou ponto de abertura mudou.

**Auditoria contra o código real (conferido nesta etapa, sem confiar em memória):**

- **Itens reais por contexto:** conexão — Conectar, Transferir arquivos, Visualizar câmera (se não oculto), Terminal (beta) (se não oculto), **Terminal como administrador (beta) — entrada própria confirmada** (`_terminalRunAsAdminAction`, só com peer Windows; responde à dúvida aberta do mapa da Etapa 00), Tunelamento TCP (desktop, peer não-Android, se não oculto), RDP (Windows local + peer Windows, com o botão de editar à direita que abre `_rdpDialog`); divisor; Solicitar aprovação (submenu com as mesmas ações de conexão, via `loginMethod: 'request-approval'`); Sempre conectar via relay (checkbox `forceAlwaysRelay`, fora da web). Por lista: recentes/favoritos somam Criar atalho (Windows), Renomear, Esquecer senha (se há senha lembrada), Adicionar/Remover dos favoritos, Adicionar ao livro de endereços (se logado), divisor e Apagar; descobertos somam WOL no lugar de Renomear/Esquecer senha; livro de endereços soma Senha compartilhada (definir/alterar), Editar tag (se há tags), Editar nota, Adicionar a outro livro (se há outro gravável), Existir em e Apagar (só se o livro permite escrita); Meu grupo soma só Criar atalho e Adicionar ao livro de endereços.
- **Divergência 1 — "Abrir em nova aba/janela":** o código da variante existe (`_openNewConnInAction`/`_openInTabsAction`/`_openInWindowsAction`), mas está **comentado fora do menu** no upstream (`_openNewConnInOptAction` marcado `// ignore: unused_element` e a chamada comentada em `_buildConnectionMenuItems`). **Não foi reativado**: reativar mudaria o comportamento do produto, fora do escopo visual da etapa. A referência o sugere ("conectar em nova janela/aba quando a opção existir") — a opção não existe no menu hoje; fica a divergência registrada pra decisão futura.
- **Divergência 2 — ordem:** a ordem atual já é a da referência (conexão → divisor → aprovação/relay → divisor → atalho/renomear/favoritos → divisor → Apagar). Itens reais que a referência não desenha (Esquecer senha, WOL, Editar tag, Editar nota, Senha compartilhada, Existir em, Adicionar ao livro de endereços) foram mantidos nas posições e condições atuais. Nada foi reordenado, removido ou inventado.
- **Divergência 3 — checkbox do relay:** a referência desenha a caixa de "Sempre conectar via relay" à esquerda; nas primitivas de menu do projeto o controle fica à direita (mesmo padrão dos menus de sessão). Foi mantido o padrão do projeto pra não divergir dos demais menus; o item ganhou ícone inicial como os outros.

**Mapeamento ícone ↔ item (todos `Icons.*` do Material, 20 px, coluna com vão de 12 px):** Conectar → `arrow_forward` (verde da referência: `idColor` no claro, `vdLime` no escuro); Transferir arquivos → `folder_outlined`; Visualizar câmera → `camera_alt_outlined`; Terminal (beta) → `terminal`; Terminal como administrador (beta) → `admin_panel_settings_outlined`; Tunelamento TCP → `hub_outlined`; RDP → `desktop_windows_outlined` (+ editar à direita, mantido); Solicitar aprovação → `verified_user_outlined`; Sempre conectar via relay → `repeat`; Criar atalho na área de trabalho → `launch`; Renomear → `edit_outlined`; Esquecer senha → `key_off_outlined`; WOL → `power_settings_new`; Adicionar aos favoritos → `star_outline`; Remover dos favoritos → `star`; Adicionar ao livro de endereços → `contacts_outlined`; Editar tag → `label_outlined`; Editar nota → `note_alt_outlined`; Senha compartilhada → `key_outlined`; Existir em → `list_alt_outlined`; Apagar → `delete_outline` em `vdError`.

### Auditoria item a item

| Item | Resultado | Evidência / correção |
|---|---|---|
| 1. Superfície e raio (claro) | Corrigido | `popupMenuTheme` claro em `common.dart`: cor `vdSurface` (era branco literal), borda `vdBorder` (era `#ECECEC`) e raio 8 → 12, como na referência. |
| 2. Superfície escura vd | Corrigido | `popupMenuTheme` escuro ganhou `color: vdDarkSurface` (antes sem cor própria, caía no `cardColor` `#24252B`), borda `vdPetrolLight` (era `white24`) e raio 12. Ícones sem cor explícita seguem o `IconTheme` do tema (claros no escuro); texto segue o `enabledStyle` das primitivas. Sem redesenho completo (Etapa 19). |
| 3. Hover petróleo suave | Corrigido (componente compartilhado) | O overlay do `PopupMenuItemState` (`material_mod_popup_menu.dart`) trocou o wash neutro `onSurface` (8% hover / 10% pressionado e foco) pela tinta `vdPetrolLight` (14% hover, 18% foco, 22% pressionado), nos dois temas. É o componente ContextMenu único do design system: todos os menus `mod_menu` (inclusive os de sessão) passam a usar a mesma tinta; as Etapas 13–16 refinam os menus de sessão sobre esta base. |
| 4. Ícones consistentes em todos os itens | Corrigido | Helper `_menuIconText` em `BasePeerCard` (ícone 20 px + vão 12 + rótulo + trailing opcional) aplicado a todas as entradas `MenuEntryButton` das cinco subclasses, via `_connectCommonAction` (que também alimenta o submenu de aprovação) e via cada ação própria. `MenuEntrySubMenu` e `MenuEntrySwitch` ganharam o parâmetro opcional `icon` nas primitivas (aditivo: default `null` mantém o layout antigo pros demais chamadores). |
| 5. Agrupamento na ordem da referência | Conforme | Ordem e divisores já eram os da referência (ver Divergência 2); o diff não toca nenhum corpo de `_buildMenuItems` nem nenhuma condição de exibição. |
| 6. Destrutivo por último, em vermelho | Corrigido | Apagar segue após o divisor final em recentes/favoritos/descobertos/livro de endereços e trocou `Colors.red` + `delete_forever` à direita por texto e `delete_outline` à esquerda, ambos em `MyTheme.vdError`. |
| 7. RDP com editar | Conforme (só visual) | O botão de editar à direita (abre `_rdpDialog`, com o `Navigator.pop` de antes) foi mantido como `trailing` do helper; o `Container` próprio de altura saiu porque a altura do item já é a do `MenuConfig` (`CustomPopupMenuTheme.height`). |
| 8. Favoritos | Corrigido (só posição) | A estrela saiu da direita pra coluna de ícones à esquerda (`star_outline`/`star`), como na referência; o `proc` é o mesmo. |
| 9. Mesmos pontos de abertura e mesmas ações | Conforme | `_showPeerMenu` e o menu do `PeerTableRow` usam o mesmo `_buildPopupMenuEntry`; o diff mecânico dos três arquivos de código só toca `childBuilder`s, parâmetros de ícone e tema — nenhum `proc`, getter/setter, `dismissOnClicked` ou `bind.*` foi alterado. |

### Commits da Etapa 11

- `0cc6058` — tema do menu popup: superfície vd nos dois temas, raio 12 e hover em tinta petróleo
- `36a46cb` — parâmetro opcional `icon` em `MenuEntrySwitch`/`MenuEntrySubMenu`
- `db3cb3c` — menu de dispositivos com ícones iniciais por item e Apagar em `vdError`

### Riscos pro build

- Sem toolchain local: delimitadores balanceados pós-edição em `popup_menu.dart`, `material_mod_popup_menu.dart` e `peer_card.dart`; em `common.dart` o método ingênuo de contagem já acusava o mesmo desbalanço aparente no arquivo original (interpolações de string), e o diff dele é só de valores de cor/raio. Relida do remoto pós-push byte a byte idêntica às edições locais nos 4 arquivos.
- Os `Icons.*` usados existem no Material há várias versões (incl. `terminal`, `hub_outlined`, `admin_panel_settings_outlined`, `key_off_outlined`, `note_alt_outlined`); o helper usa só `Row`/`Icon`/`Text`/`Expanded` padrão.
- O hover compartilhado muda a tinta de hover de todos os menus `mod_menu` (sessão incluída) — coerente com o componente único do documento, mas a conferência visual dos menus de sessão fica pras Etapas 13–16.
- A conferência visual real contra a referência (print do menu aberto nos dois temas, redimensionamento, ancoragem perto das bordas) depende do build, conforme os critérios de aceite do documento.

## Etapa 12 — Modal de senha da conexão: cabeçalho com cadeado e dispositivo, Conectar lima e erro em vdError (18/12/2026)

Registro da Etapa 12 do PROMPT MASTER (TELA 10). O diálogo de senha da conexão mora em `flutter/lib/common/widgets/dialog.dart`: `_connectDialog()` é o construtor único (título, campos e ações), exibido via `CustomAlertDialog` + `dialogManager`, e a variante OTP/2FA é `enter2FaDialog()` no mesmo arquivo. Etapa visual: nenhum comportamento de autenticação, validação, foco, Enter/Esc ou armazenamento mudou.

**Auditoria contra o código real (conferido nesta etapa, sem confiar em memória):**

- **Variantes reais** — despachadas por `handleMsgBox` em `flutter/lib/models/model.dart` pelo tipo do evento: `input-password` → `enterPasswordDialog()` → `_connectDialog` só com senha (campo `PasswordWidget` com máscara e olho + caixa "Lembrar senha" ligada a `bind.sessionGetRemember`); `terminal-admin-login` (e `-request-approval`) → `enterUserLoginDialog()` → `_connectDialog` só com usuário/senha do SO; `terminal-admin-login-password` → `enterUserLoginAndPasswordDialog()` → `_connectDialog` com os dois blocos; `input-2fa` → `enter2FaDialog()` (campo `Dialog2FaField` de 6 dígitos + "Confiar neste dispositivo" quando `bind.sessionGetEnableTrustedDevices`); `re-input-password` → `wrongPasswordDialog()` (msgbox com título/texto reais do evento + Tentar novamente, que reabre o diálogo de senha). Após o envio, o estado "autenticando" é o `showLoading('Logging in...')` existente — preservado.
- **Divergência — "usar senha de uso único":** não existe nenhum elemento com esse nome ou função no diálogo real (conferido em `dialog.dart`, `model.dart` e nas chaves de idioma en/pt_BR): não há alternância entre senha temporária e permanente do lado de quem conecta. Nada foi inventado; as variantes acima são todas as que o código tem.
- **Identificação do dispositivo:** o diálogo só recebia `sessionId`. O ID do peer existe no FFI da sessão (`gFFI.id`, o mesmo FFI cujo `login()` o diálogo já chama) e o nome do dispositivo em `gFFI.ffiModel.pi.hostname`, que só é preenchido depois que as informações do peer chegam. O cabeçalho novo mostra "nome · ID" somente com o que existir — sem nenhum dos dois, a linha some. Nenhuma chamada nova de rede/bind foi criada.
- **Superfície do modal:** os diálogos ainda não tinham superfície vd (a Etapa 11 tratou só dos menus popup). Seguindo o mesmo padrão da Etapa 11 no `MyTheme` (`flutter/lib/common.dart`): claro com `dialogBackgroundColor: vdSurface` e borda `vdBorder`; escuro com `dialogBackgroundColor: vdDarkSurface` (era `#18191E`) e borda `vdPetrolLight` (era `#24252B`). O raio 18 e as margens existentes não mudaram. Como é tema, todos os diálogos ganham a mesma superfície — é o componente Dialog único do documento; a Etapa 19 faz o passe completo do tema escuro.

### Auditoria item a item

| Item | Resultado | Evidência / correção |
|---|---|---|
| 1. Cabeçalho do modal de senha | Corrigido | O título centrado com `Icons.password_rounded` em `MyTheme.accent` virou o helper compartilhado `_vdConnectDialogTitle()`: cadeado `lock_outline` (petróleo no claro, lima no escuro), título real `Password Required` ("Senha necessária") em negrito 19 px alinhado à esquerda e a linha do dispositivo (nome · ID reais, 13 px em `vdTextSecondary`/`white60`) quando o app os tem. |
| 2. Campo de senha | Conforme (só cor do olho) | `PasswordWidget` já tinha máscara, olho mostrar/ocultar e foco automático com timer — intocados. A cor do olho era `MyTheme.lightTheme.primaryColor` fixo (tema claro mesmo no escuro); virou petróleo no claro e `vdTextOnDark` no escuro. O rótulo flutuante real do campo ("Password"/"Senha") e a dica real `verify_rustdesk_password_tip` foram mantidos; a dica (`descWidget`) desceu de 16 pra 14 px na cor secundária. |
| 3. Lembrar senha | Conforme | A caixa `CheckboxListTile` "Lembrar senha" continua no mesmo lugar, com o valor inicial real de `bind.sessionGetRemember` e a mesma gravação via `gFFI.login(...)`. Nada mudou no lembrar/esquecer. |
| 4. Erro em vdError | Corrigido | O espaço de erro do `DialogTextField` (componente dos campos do diálogo) e o erro de usuário vazio do `_connectDialog` usavam `colorScheme.error` do Material; agora usam `MyTheme.vdError`. As mensagens continuam as reais (validação dos campos e textos do evento). O `wrongPasswordDialog` (senha incorreta) não foi reestruturado: é o msgbox compartilhado e herda a superfície vd do tema; os botões dele (Cancelar contorno / Tentar novamente) seguem o padrão. |
| 5. Botões Cancelar / Conectar | Corrigido | Cancelar perdeu o ícone de fechar e segue contorno; o primário trocou o rótulo "OK" + ícone de certo por "Conectar" (`Connect`, chave existente) + seta, em lima `vdLime` com texto `vdPetrolDeep`, via o parâmetro `buttonStyle` do próprio `dialogButton`. O envio é o mesmo `submit()` (Enter continua via `onSubmit` do `CustomAlertDialog`, Esc via `onCancel`). |
| 6. Variante OTP/2FA no mesmo desenho | Corrigido | `enter2FaDialog()` ganhou o mesmo cabeçalho (`enter-2fa-title` real, "Autenticação em duas etapas") e o mesmo botão Conectar lima — com as cores de desabilitado equivalentes às do tema (o botão continua desabilitado até o código ficar válido, `submitReady`). Campo de código, validação de 6 dígitos, "Confiar neste dispositivo" e o envio via `gFFI.send2FA` intocados; nenhum texto do fluxo de senha vazou pra cá. |
| 7. Variantes de login do SO | Conforme (herdam o desenho) | `enterUserLoginDialog` e `enterUserLoginAndPasswordDialog` usam o mesmo `_connectDialog`: herdaram cabeçalho, dica e botões sem nenhuma mudança nos campos de usuário/senha do SO, no erro de usuário vazio nem no `waitForAccept`. |
| 8. Tema escuro legível | Corrigido | Superfície vd nos dois temas (ver auditoria), olho e cadeado legíveis no escuro, texto do dispositivo em `white60`. Sem redesenho completo (Etapa 19). |

### Commits da Etapa 12

- `c0f06de` — tema de diálogos: superfícies vd nos dois temas (claro `vdSurface`/`vdBorder`, escuro `vdDarkSurface`/`vdPetrolLight`)
- `691b7b8` — diálogos de senha e 2FA da conexão na linguagem vd (cabeçalho com cadeado e dispositivo, Conectar lima, erro em `vdError`)

### Riscos pro build

- Sem toolchain local: delimitadores balanceados pós-edição nos dois arquivos (`common.dart` {} 763/763, () 2004/2004, [] 166/166; `dialog.dart` {} 403/403, () 1595/1595, [] 182/182) e relida do remoto pós-push byte a byte idêntica às edições locais nos 2 arquivos de código.
- O helper `_vdConnectDialogTitle` usa só APIs já presentes no arquivo (`translate`, `.paddingOnly`, tokens `MyTheme.vd*` da Etapa 01); `gFFI.ffiModel.pi.hostname` e `gFFI.id` são os mesmos acessos que o código existente já faz (`gFFI.login`, `ffi.ffiModel.pi` em `model.dart`). Se as informações do peer ainda não tiverem chegado quando o diálogo abre, a linha do dispositivo mostra só o ID (ou nada, fora de sessão) — nunca um nome inventado.
- O botão Conectar lima usa o parâmetro `buttonStyle` já existente do `dialogButton` (merge sobre `elevation: 0`); no 2FA as cores de desabilitado foram fixadas nos mesmos valores que o tema já usava (claro `black12`/`black38`, escuro `white10`/`white70`) pra não mudar o visual do estado desabilitado.
- A troca da superfície de diálogo no tema afeta todos os diálogos do app (não só este modal) — é o componente compartilhado do documento, no mesmo espírito da Etapa 11 pros menus; a conferência visual ampla fica pra Etapa 19/20.
- A conferência visual real contra a referência (print do modal aberto nos dois temas, foco, Enter/Esc, redimensionamento) depende do build, conforme os critérios de aceite do documento.

## Etapa 13 — Janela de sessão remota: moldura escura vd e selo "Conexão Segura" ligado ao estado real (18/12/2026)

Registro da Etapa 13 do PROMPT MASTER (TELA 09, só a moldura da janela; a barra flutuante é a Etapa 14 e **não** foi tocada — `remote_toolbar.dart` intacto, inclusive o botão do assistente Freefall). Etapa de cor/fundo/tema + um selo novo: nenhum comportamento de canvas, entrada, redimensionamento, tela cheia, troca de monitor ou qualidade mudou.

**Auditoria contra o código real (conferido nesta etapa, sem confiar em memória):**

- **Estrutura da janela de sessão:** a janela remota é `DesktopRemoteScreen` (`flutter/lib/desktop/screen/desktop_remote_screen.dart`) → `ConnectionTabPage` (`flutter/lib/desktop/pages/remote_tab_page.dart`), que monta o `DesktopTab` (tipo `DesktopTabType.remoteScreen`) com as `RemotePage` (`flutter/lib/desktop/pages/remote_page.dart`) como páginas. O fundo ao redor da área remota era **preto puro** (`kColorCanvas = Colors.black`, `flutter/lib/consts.dart`) em dois pontos: o `Container` que envolve o `PageView` das sessões em `tabbar_widget.dart` (`_buildPageView`, **já escopado** por `tabType == DesktopTabType.remoteScreen`) e o `Container` do canvas em `remote_page.dart` (`bodyWidget`). A constante `kColorCanvas` em si **não** mudou (mobile e outras superfícies seguem com ela).
- **Veredito do selo "Conexão segura" — HÁ dado real, selo implementado:** o `PeerInfo` (`ffiModel.pi`) não carrega flag de segurança; quem sabe é o núcleo Rust, que emite o evento `connection_ready` com `secure`/`direct`/`stream_type` ao estabelecer a conexão. `FfiModel.setConnectionType` (em `model.dart`, chamado desse evento e do cache de sessão) grava no `ConnectionTypeState` (`flutter/lib/common/shared_state.dart`, GetX por ID de peer): `ConnectionType.secure` é um `Rx<String>` com `'secure'`/`'insecure'` (placeholder inválido até o evento chegar), acompanhado de `direct` e `stream_type`, com `isValid()` pra distinguir "desconhecido" de um estado real. O app já expunha isso de forma discreta: o ícone SVG na aba (`assets/{secure,insecure}{,_relay}.svg`, os 4 arquivos existem) com tooltip `getConnectionText(...)` + fingerprint, no `tabBuilder` da `remote_tab_page.dart` — **mantido como estava**. O selo novo é a versão legível desse mesmo dado, não um status inventado.
- **Barra de abas compartilhada (risco da Etapa 02):** nenhum token do `MyTheme.tabbar` mudou; a barra da sessão segue derivando do tema do app (clara no tema claro, como na referência). A identidade em texto da barra (`Text("RustDesk")` em `tabbar_widget.dart`) fica oculta por padrão (`showTitle = false` em todas as janelas) — fora do escopo desta etapa, só registrado.

### Auditoria item a item

| Item | Resultado | Evidência / correção |
|---|---|---|
| 1. Fundo ao redor da área remota em vd | Corrigido | `tabbar_widget.dart`: o `Container` do `PageView` no ramo `remoteScreen` trocou `kColorCanvas` (preto) por `MyTheme.vdDarkSurface` (#082F38). Escopo é o próprio ramo: janela principal, transferência, câmera e terminal usam outros tipos de aba e não foram afetados. |
| 2. Fundo do canvas da sessão em vd | Corrigido | `remote_page.dart` (`bodyWidget`): o `Container` atrás do canvas trocou `kColorCanvas` por `MyTheme.vdDarkSurface`. Só a cor: `RawKeyFocusScope`, `getBodyForDesktop`, overlays e a barra (via `Overlay`) intocados. O estado "aguardando imagem" agora também assenta sobre a moldura escura em vez de preto. |
| 3. Selo "Conexão segura" | Corrigido (ligado a dado real) | Widget novo `_ConnectionSecuritySeal` no `tail` da barra da `ConnectionTabPage` (janela remota apenas, antes da dica de mouse relativo), via `Obx` sobre a aba selecionada + `ConnectionTypeState` dela. Estado desconhecido (`!isValid()`) → não renderiza nada. Seguro → escudo `Icons.gpp_good` (`idColor` no claro, `vdLime` no escuro, padrão da Etapa 11) + `translate('Secure Connection')` (chave existente; pt_BR "Conexão Segura"). **Não** seguro → escudo `Icons.gpp_bad` em `vdWarn` + `translate('Insecure Connection')` ("Conexão Insegura") — nunca um selo verde falso. Tooltip = `getConnectionText(secure, direct, stream_type)` real (direta/relay, criptografada ou não, tipo de stream). Texto na `selectedTextColor` do `TabbarTheme`: legível nos dois temas. Em tela cheia o selo some junto com a barra, como os demais elementos dela. |
| 4. Indicadores reais da janela | Conforme | Ícone de segurança + tooltip com fingerprint na aba, contador de mensagens não lidas do chat e a dica de mouse relativo seguem como estavam. REC e monitor de qualidade moram na barra flutuante (Etapa 14) — intocados. |
| 5. Comportamento | Conforme | Nenhuma linha de canvas, entrada de mouse/teclado, redimensionamento, tela cheia, troca de monitor ou qualidade foi alterada; o diff dos 3 arquivos é cor de fundo (2 pontos) + o widget do selo (aditivo) + o item no `tail`. |
| 6. Tema claro legível | Conforme | A moldura escura é a da referência (área ao redor do desktop remoto); a barra de abas e seus textos seguem o tema do app, e o texto do selo usa a cor de texto selecionado do tema de abas (preto no claro, branco no escuro). |

### Commits da Etapa 13

- `bb6ac5c` — moldura da sessão em `vdDarkSurface` (envoltório do `PageView` remoteScreen + container do canvas)
- `8b004a2` — selo de conexão segura na barra da janela de sessão, ligado ao `ConnectionTypeState` real

### Riscos pro build

- Sem toolchain local: delimitadores balanceados pós-edição nos 3 arquivos (`tabbar_widget.dart` {} 222/222, () 682/682, [] 28/28; `remote_page.dart` {} 222/222, () 611/611, [] 24/24; `remote_tab_page.dart` {} 97/97, () 333/333, [] 44/44) e relida do remoto pós-push byte a byte idêntica às edições locais nos 3 arquivos.
- O selo usa só APIs já usadas no próprio arquivo: `ConnectionTypeState.find` com `try/catch` (mesmo padrão defensivo de `FfiModel.setConnectionType`), `ConnectionType.isValid()`, `getConnectionText`, `translate`, `MyTheme.tabbar(context)`, `.marginOnly` (GetX). `Icons.gpp_good`/`gpp_bad` existem no Material desde o Flutter 2.2. Nenhuma chave de idioma nova (as duas já existiam em en + pt_BR).
- O `Obx` do selo lê os `Rx` de `ConnectionType` durante o build, então ele aparece/atualiza quando o evento `connection_ready` chega ou quando a aba selecionada troca; se o estado for deletado no fechamento da aba, o `catch` devolve vazio em vez de quebrar a barra.
- A conferência visual real contra a referência (print da janela de sessão nos dois temas, selo com conexão segura e insegura, letterbox em escalas diferentes) depende do build, conforme os critérios de aceite do documento.

## Etapa 14 — Barra flutuante da sessão: superfície vd escura e tiles no esquema vd (18/12/2026)

Registro da Etapa 14 do PROMPT MASTER (TELA 09, a barra flutuante; o conteúdo dos menus de ações e exibição que ela abre é das Etapas 15/16 e **não** foi tocado — só a abertura continua igual). Etapa só de tema/cor/raio no arquivo mais sensível do app (`flutter/lib/desktop/widgets/remote_toolbar.dart`): nenhuma linha estrutural ou de comportamento mudou — arrastar, fixar/desafixar, recolher/expandir, docking por borda, auto-hide, chat, voz, gravação, troca de monitor, tela cheia, desconectar e o botão do assistente Freefall seguem com a mesma lógica, nos mesmos lugares.

**Auditoria contra o código real (conferido nesta etapa, sem confiar em memória):**

- **Ponto de entrada confirmado (mapa, item 10):** `_ToolbarTheme` concentra as cores da barra. Cada botão de topo é um `_IconMenuButton`/`_IconSubmenuButton` que pinta um tile arredondado (raio `iconRadius` 8) atrás do glifo — o glifo SVG é forçado branco (`ColorFilter.mode(Colors.white, BlendMode.srcIn)`) nas duas primitivas. Quem chamava passava `blueColor` (= `MyTheme.button` #016A7E) / `hoverBlueColor` (= `MyTheme.accent`) como cor do tile.
- **Superfície da barra:** o `Material` da barra resolvia a cor do `menuBarTheme` do app (branco no tema claro, #121212 no escuro) — e cada botão de topo é embrulhado num `MenuBar` próprio, que pinta o fundo do `menuBarTheme` do `Theme` local montado em `themeData()`. Trocar só o `Material` deixaria um quadrado claro atrás de cada botão no tema claro; por isso o `themeData()` da barra também passou a fixar o mesmo fundo. A alça recolhida (`_DraggableShowHide`) pintava o mesmo fundo de `menuBarTheme` num `Container` próprio — acompanhou a troca.
- **Usos do `blueColor` fora da barra (NÃO alterados, de propósito):** a seleção de monitor **dentro** do menu de monitores (`buildOneMonitorButton`, tile e número do monitor corrente em `buildMonitorList`, retângulo ativo de `globalMonitorsWidget` e texto inativo) usa `blueColor`/`inactiveColor` sobre a superfície do menu, não sobre a barra. Zerar/tingir essas cores quebraria a legibilidade lá dentro (número do monitor some sobre o glifo). Elas seguem com os valores atuais; o conteúdo dos menus é das Etapas 15/16. Idem `borderColor`/`dividerColor` (bordas e divisores dos menus abertos a partir da barra).
- **Estados ativos reais da barra:** fixado (`_PinMenu`), overlay de ações mobile aberto (`_MobileActionMenu`), gravando (`_RecordMenu`, vermelho), chamada de voz aguardando (vermelho), assistente rodando (já era `vdLime` desde a integração do Freefall). O esquema novo mapeia: ativo → tile lima; gravando/aguardando/desconectar → `vdError`; demais → glifo puro sobre a superfície, hover com tile petróleo claro.
- **Raio da alça recolhida:** `_collapseHandleBorderRadius` é geometria por borda (5 px no lado livre, reto no lado ancorado) e foi **mantido** — não é o raio da pílula da barra expandida.

### Auditoria item a item

| Item | Resultado | Evidência / correção |
|---|---|---|
| 1. Superfície da barra em vdDarkSurface | Corrigido | Nova constante `_ToolbarTheme.surfaceColor = MyTheme.vdDarkSurface` (#082F38). O `Material` da barra (`_buildToolbar`) e o `menuBarTheme` do `themeData()` local usam ela — a barra fica petróleo escura nos dois temas do app, como na referência (a moldura da janela é clara no claro, a pílula é escura). |
| 2. Raio e sombra do desenho | Corrigido | `toolbarBorderRadius` 4 → 22 (pílula: a barra tem 44 px de altura = `buttonSize` 32 + 2× `buttonVMargin` 6); `_ToolbarTheme.elevation` 3 → 6 (vale pra barra e pra alça, que compartilham a constante). `shadowColor` inalterado (tema). |
| 3. Ícones em vdTextOnDark | Conforme por construção | Os glifos SVG já eram forçados brancos pelas primitivas; sobre a superfície escura eles leem como `vdTextOnDark` (#F8FAFC). Na alça recolhida, o que era cor de tema virou explícito: ícone de arrastar e `foregroundColor` dos botões da alça (tela cheia, minimizar, recolher) em `MyTheme.vdTextOnDark`, e o hover dos botões da alça usa `tileHoverColor`. |
| 4. Estado ativo/selecionado em vdLime | Corrigido | Novas constantes `tileColor` (transparente), `tileHoverColor` (`vdPetrolLight`) e `tileActiveColor` (`vdLime`) no `_ToolbarTheme`. Botões de topo comuns (monitor principal, menu de monitores, ações, exibição, teclado, chat, voz conectada) trocaram o tile azul por glifo puro + hover petróleo claro. Fixado e ações mobile abertas → tile lima (normal e hover). Assistente: ramo "parado" harmonizado pro mesmo esquema; ramo "rodando" continua `vdLime`, intocado na lógica. Botão de troca de monitor da alça recolhida (`_MinimizedMonitorSwitchButton`): tinta e hover saíram do azul pros mesmos `vdLime`/15%. |
| 5. Destrutivo/indicadores em vdError | Corrigido | `_ToolbarTheme.redColor`/`hoverRedColor`: `Colors.redAccent`/`Colors.red` → `MyTheme.vdError` (#DC4545) nos dois (sem segundo tom de vermelho no design system; o feedback de hover desses botões vem do próprio tile, que já nasce vermelho). Vale pra desconectar, gravar (gravando), chamada aguardando e o fechar da alça no web desktop — todos legíveis sobre a superfície escura. REC segue distinguível pelo tile vermelho + glifo, como antes. |
| 6. Todos os botões e comportamentos preservados | Conforme | Diff total dos 2 commits = constantes de cor/raio/elevação + argumentos `color`/`hoverColor` de botões de topo + fundo da alça. Nenhum `onPressed`, condição de visibilidade, menu, gesto ou estado foi alterado. O botão do assistente (Freefall) continua na barra, na mesma posição (depois de gravar, antes de desconectar), abrindo o mesmo painel. |
| 7. Barra recolhida/expandida, docking, some/aparece | Conforme | `_DraggableShowHide` e `_buildDraggableCollapse` só mudaram de cor de fundo/ícone; `ToolbarState` (pin, collapse, hide, edge, fração persistida) intocado. A prévia fantasma do arrastar segue com `colorScheme.primary` (não é a barra). |

### Commits da Etapa 14

- `6e6a9df` — superfície vd escura da barra (constantes no `_ToolbarTheme`, pílula raio 22, elevação 6, alça recolhida na mesma superfície e ícones claros)
- `85e18c2` — botões de topo no esquema de tiles vd (glifo puro, hover petróleo claro, ativo lima, vermelhos em `vdError`)

### Riscos pro build

- Sem toolchain local: delimitadores balanceados pós-edição no arquivo ({} 553/553, () 1815/1815, [] 100/100) e relida do remoto pós-push byte a byte idêntica às edições locais nos dois commits.
- As constantes novas usam só tokens `static const` já existentes no `MyTheme` (`vdDarkSurface`, `vdPetrolLight`, `vdLime`, `vdError`, `vdTextOnDark`, todos da Etapa 01) e APIs já usadas no próprio arquivo (`MaterialStatePropertyAll`). Nenhuma chave de idioma nova.
- Ponto de atenção visual no build: o número do monitor no botão principal de troca é texto **preto** sobre o glifo branco do monitor (desenho atual, pensado pro tile) — sobre a superfície escura ele cai dentro da área branca do glifo e segue legível; conferir no print. O tile transparente expõe o glifo do botão de voz/chat etc. direto na superfície — conferir contraste de cada SVG (todos são forçados brancos).
- A conferência visual real contra a referência (print da barra expandida e recolhida, nos dois temas do app, hover/ativo de cada botão, docking nas 4 bordas) depende do build, conforme os critérios de aceite do documento.

## Etapa 15 — Menu de ações da sessão: ícones por item e agrupamento da referência (18/12/2026)

Registro da Etapa 15 do PROMPT MASTER (TELA 11, o menu do raio na barra flutuante). Etapa só de conteúdo visual do menu: **nenhuma ação, condição de exibição, confirmação ou permissão mudou** — cada item executa exatamente o que executava, pelas mesmas vias (inclusive os atalhos de teclado, que nascem dos mesmos `actionId`s). Arquivos: `flutter/lib/common/widgets/toolbar.dart` (itens) e `flutter/lib/desktop/widgets/remote_toolbar.dart` (renderização no `_ControlMenu`).

**Auditoria contra o código real (conferido nesta etapa, sem confiar em memória):**

- **Onde o menu nasce:** `_ControlMenu` (`remote_toolbar.dart`) monta o menu a partir de `toolbarControls(context, id, ffi)` — `flutter/lib/common/widgets/toolbar.dart`, linha 447 — que é também quem registra os callbacks de atalho da sessão. Os itens já nasciam **na mesma ordem da referência**; o que faltava era a coluna de ícones e os separadores de grupo (só havia UM divisor, depois de Anotações).
- **Como os itens renderizavam:** `TTextMenu.child` era só um `Text` (sem campo de ícone); o `_ControlMenu` mapeia cada item pra `MenuButton` (com a dica de atalho à direita quando há `actionId`) e divisores pra `Divider()`. A superfície/hover do menu aberto seguem o que as Etapas 11/14 deixaram (tema de menus do app + `_ToolbarTheme.defaultMenuStyle`: borda e raio) — esta etapa não mexeu em superfície.
- **Resposta da dúvida (a) — "Anotações" EXISTE neste menu.** É o item `translate('Note')` (pt_BR "Anotações", `src/lang/pt_BR.rs`), exibido quando a conta não está desabilitada (`!bind.isDisableAccount()`); ele pede login se o usuário não estiver logado e abre `showAuditDialog(ffi)` (`dialog.dart`), o diálogo de anotação da sessão (texto pré-carregado de `sessionGetLastAuditNote`, envio por `sessionSendNote`). Não é a opção "pedir nota ao fim da conexão" (`kOptionAllowAskForNoteAtEndOfConnection`), que é outra coisa e mora nas configurações. A limitação que o mapa da Etapa 00 suspeitava **não se confirmou**: o item existe e ganhou o ícone da referência normalmente.
- **Resposta da dúvida (b) — "Trocar de lado" EXISTE neste menu.** Item `translate('Switch Sides')` (pt_BR "Trocar de lado"), com as condições reais: desktop, teclado habilitado, par não-Android, versão do par ≥ 1.2.0, opção de compilação `kOptionHideToolbarSwitchSides != 'Y'` e exatamente 1 sessão aberta pra aquele par; abre o diálogo de confirmação existente (`showConfirmSwitchSidesDialog`). Nada foi inventado — o item já estava lá, só ganhou ícone.
- **Resposta da dúvida (c) — "Terminal como administrador" NÃO aparece neste menu.** Aqui só existe o `Terminal (beta)` (condições: desktop, `kOptionHideToolbarTerminal != 'Y'`, `!isTerminalMenuHidden()`). A variante de administrador mora **só no menu contextual do dispositivo** (`peer_card.dart`, `_terminalRunAsAdminAction` → "Terminal (Run as administrator) (beta)", par Windows), como a Etapa 11 confirmou. O diálogo `terminal-admin-login` da Etapa 12 é a tela de login do SO da sessão de terminal, não um item deste menu. Registrar e não duplicar.
- **Itens reais que a referência NÃO desenha (mantidos, nas mesmas condições):** "Enviar Ctrl+Alt+Del" (`Insert Ctrl + Alt + Del`; par Linux ou SAS habilitado, fora do modo somente-visualização) e a dica de redefinição do teclado Wayland (só com par Linux/Wayland e permissão lembrada/suprimida). Itens da mesma função que só o mobile renderiza (Redefinir tela, gravar sessão, Copiar impressão digital) **não são exibidos neste menu desktop** e ficaram intocados.
- **Estados reais visíveis neste menu:** "Bloquear/Desbloquear entrada do usuário" já mostrava o estado verdadeiro via `Obx` sobre `BlockInputState` — mantido, e o ícone novo segue o mesmo estado (lido na montagem do menu). "Capturar tela" já mostrava "Capturando tela..." e desabilitava durante o resfriamento de 30 s — mantido. **Gravação e modo privacidade NÃO são itens deste menu no desktop:** gravar mora no botão REC da barra (Etapa 14) e o modo privacidade no menu de exibição (`toolbarPrivacyMode`/`_DisplayMenu`, Etapa 16) — registrado pra não fingir cobertura onde ela não existe.
- **Destrutivo:** "Reiniciar dispositivo remoto" já tinha o seu destaque real — o diálogo de confirmação com aviso (`showRestartRemoteDevice`, `dialog.dart`) — que foi **preservado sem alteração**; seguindo a referência (onde o item é texto comum, sem vermelho), ele **não** ganhou tinta `vdError`. "Encerrar sessão" não é item deste menu: é o botão de desconectar da barra, já em `vdError` desde a Etapa 14.

### Auditoria item a item (ordem real do menu × referência)

| Item (pt_BR) | Ícone novo | Condição real de exibição (inalterada) |
|---|---|---|
| Pedir Elevação | `Icons.shield_outlined` | Conexão padrão, permissão de teclado, `elevationModel.showRequestMenu` |
| Senha do Sistema (+ lápis de editar à direita, já existia) | `Icons.key_outlined` | Conexão padrão, permissão de teclado, opção de compilação de ocultar ≠ 'Y' |
| — divisor de grupo (novo) | — | Desktop/web desktop |
| Colar área de transferência | `Icons.content_paste_outlined` | Conexão padrão, par não-Android, permissão de teclado, ocultar ≠ 'Y' |
| Dica de teclado Wayland (extra, fora da referência) | `Icons.keyboard_outlined` | Par Linux/Wayland com permissão lembrada ou aviso suprimido |
| Transferir arquivos | `Icons.folder_outlined` (mesmo da Etapa 11) | Conexão padrão, desktop |
| Visualizar câmera | `Icons.camera_alt_outlined` (mesmo da Etapa 11) | + ocultar ≠ 'Y', `!isViewCameraMenuHidden()` |
| — divisor de grupo (novo) | — | Dentro do bloco desktop |
| Terminal (beta) | `Icons.terminal` (mesmo da Etapa 11) | + ocultar ≠ 'Y', `!isTerminalMenuHidden()` |
| Tunelamento TCP | `Icons.hub_outlined` (mesmo da Etapa 11) | + ocultar ≠ 'Y', `!isTcpTunnelingMenuHidden()` |
| Anotações | `Icons.note_alt_outlined` (mesmo da Etapa 11) | Conexão padrão, conta não desabilitada |
| — divisor (já existia) | — | Desktop/web desktop |
| Enviar Ctrl+Alt+Del (extra, fora da referência) | `Icons.keyboard_outlined` | Não-somente-visualização, teclado, par Linux ou SAS |
| Reiniciar dispositivo remoto | `Icons.restart_alt` | Permissão de reiniciar, par Linux/Windows/macOS; confirmação existente preservada |
| Bloquear computador | `Icons.lock_outline` | Não-somente-visualização, teclado |
| Bloquear/Desbloquear entrada do usuário | `Icons.person_off_outlined` / `Icons.person_outlined` (conforme o estado) | Teclado, permissão `block_input`, par Windows |
| — divisor de grupo (novo) | — | Desktop/web desktop |
| Trocar de lado | `Icons.swap_horiz` | Desktop, teclado, par não-Android, versão do par ≥ 1.2.0, ocultar ≠ 'Y', 1 sessão do par; confirmação existente |
| Atualizar | `Icons.refresh` | Versão do par conhecida |
| Capturar tela | `Icons.photo_camera_outlined` | Desktop (ou conexão de câmera), ocultar ≠ 'Y', par suporta captura; desabilitado no resfriamento |

### O que mudou (só visual)

- **`TTextMenu` ganhou o campo opcional `icon`** (`toolbar.dart`): aditivo, padrão `null`. Os demais renderizadores (mobile, que usa `getChild()`) ignoram o campo — menus fora do desktop ficam byte a byte iguais.
- **Ícones declarados item a item** em `toolbarControls`, reusando os mesmos glifos da Etapa 11 pras mesmas ações (pasta, câmera, terminal, hub, nota) — uma ação, um ícone, nos dois menus.
- **Três divisores de grupo novos** nos pontos da referência (após Senha do Sistema; entre Visualizar câmera e Terminal; após Bloquear entrada do usuário), só em desktop/web desktop, no mesmo construtor e guarda do divisor que já existia. Como os itens vizinhos são condicionais, um passe de limpeza no fim da função remove divisores que ficarem no início, no fim ou duplicados em sequência — sem tocar em itens, ordem ou ações.
- **`_ControlMenu` renderiza a coluna de ícone** (`remote_toolbar.dart`): quando o item declara ícone, o conteúdo vira `Row` com `Icon` 20 px + vão de 12 px + rótulo flexível — o mesmo padrão do `_menuIconText` da Etapa 11 — compondo com a dica de atalho e o `trailingIcon` que já existiam (a Senha do Sistema fica: chave à esquerda, rótulo, lápis à direita, como na referência). Item sem ícone renderiza exatamente como antes.

### Commits da Etapa 15

- `b554507` — itens do menu de ações com ícones e divisores de grupo (`toolbar.dart`: campo `icon` no `TTextMenu`, ícones por item, divisores + limpeza)
- `56c2973` — `_ControlMenu` renderiza a coluna de ícone declarada pelo item (`remote_toolbar.dart`)

### Riscos pro build

- Sem toolchain local: delimitadores balanceados pós-edição nos 2 arquivos (`toolbar.dart` {} 219/219, () 854/854, [] 72/72; `remote_toolbar.dart` {} 554/554, () 1821/1821, [] 101/101) e relida do remoto pós-push byte a byte idêntica às edições locais nos 2 commits de código.
- Os `Icons.*` novos são do Material padrão; vários já eram usados no próprio projeto (`key_outlined`, `camera_alt_outlined`, `terminal`, `hub_outlined`, `note_alt_outlined`, `lock_outline`, `refresh`). Os demais (`shield_outlined`, `content_paste_outlined`, `keyboard_outlined`, `restart_alt`, `person_outlined`, `person_off_outlined`, `swap_horiz`, `photo_camera_outlined`, `folder_outlined`) existem no Material há várias versões do Flutter.
- O ícone de Bloquear entrada é lido do `BlockInputState` na montagem do menu (o menu reconstrói a cada abertura); o rótulo continua reativo via `Obx` como antes — se o estado mudar com o menu aberto, o rótulo atualiza e o ícone acompanha na próxima abertura.
- O passe de limpeza de divisores roda também nas chamadas de registro de atalhos (`registerToolbarShortcuts`), onde a lista é descartada: ele só filtra divisores, sem efeitos colaterais sobre itens ou registros.
- A conferência visual real contra a referência (print do menu aberto nos dois temas, grupos com itens condicionais ausentes, dica de atalho ao lado do ícone) depende do build, conforme os critérios de aceite do documento.

## Etapa 16 — Menu de exibição da sessão e submenus: indicadores vd, ícones e seleção de monitor legível (18/12/2026)

Registro da Etapa 16 do PROMPT MASTER (TELA 12, o menu de exibição na barra flutuante e seus submenus). Etapa só de visual: **nenhum comportamento mudou** — cada escolha grava e aplica pelas mesmas vias de antes (`sessionSetViewStyle`, `sessionSetScrollStyle`, `sessionSetImageQuality`, `sessionPeerOption` + `sessionChangePreferCodec`, `sessionChangeResolution`, `sessionToggleOption`, `sessionSetDisplaysAsIndividualWindows`, `sessionSetUseAllMyDisplaysForTheRemoteSession`), nas mesmas condições de exibição. Arquivo único de código: `flutter/lib/desktop/widgets/remote_toolbar.dart`. `toolbar.dart` **não** foi tocado: os itens (`TRadioMenu`/`TToggleMenu`) são consumidos exatamente como já vinham.

**Auditoria contra o código real (conferido nesta etapa, sem confiar em memória):**

- **Onde o menu nasce:** `_DisplayMenu`/`_DisplayMenuState` monta, via `_IconSubmenuButton` (tooltip "Display Settings", `assets/display.svg`), a lista: `ScreenAdjustor.adjustWindow`, `viewStyle` (rádios de escala + controles de escala personalizada), `scrollStyle`, submenu Qualidade de imagem, submenu Codec, `_ResolutionsMenu` (submenu, só conexão padrão), submenu Tela virtual (condicional), `cursorToggles` (só conexão padrão), `Divider`, `toggles`, e o bloco do modo privado ao final (item único ou submenu). Os itens vêm das funções de `toolbar.dart` (`toolbarViewStyle`, `toolbarImageQuality`, `toolbarCodec`, `toolbarCursor`, `toolbarDisplayToggle`, `toolbarPrivacyMode`) — as mesmas que registram os atalhos da sessão.
- **Como renderiza:** primitivas Material do MenuAnchor (`SubmenuButton`/`MenuItemButton`/`CheckboxMenuButton`/`RadioMenuButton`) embrulhadas nas primitivas locais `MenuButton`/`CkbMenuButton`/`RdoMenuButton`/`_SubmenuButton`. Superfície, borda e raio seguem o que as Etapas 11/14 deixaram (tema de menus do app + `_ToolbarTheme.defaultMenuStyle`) — esta etapa não mexeu em superfície.
- **Divergência do briefing (1):** no mapa da Etapa 00 este menu é o **item 12** (o item 10 é a barra flutuante, Etapa 14). O briefing citava o item 10; o conteúdo auditado e alterado é o do item 12.
- **Divergência do briefing (2): tela cheia NÃO é item deste menu.** Não existe item de fullscreen no `_DisplayMenu`; alternar tela cheia mora na alça da barra recolhida (`_DraggableShowHide`, botão "Fullscreen"/"Exit Fullscreen") e nos atalhos — território da Etapa 14, intocado. O `_DisplayMenu` só recebe `setFullscreen` como callback pro `ScreenAdjustor` sair da tela cheia ao ajustar a janela.
- **Divergência do briefing (3): seleção de monitor NÃO mora dentro do menu de exibição** — é botão/menu próprio da barra (`_MainMonitorSwitchButton` + `_MonitorMenu`). Foi tratada nesta etapa porque o item 2 da tarefa a nomeia expressamente; dentro do menu de exibição, monitores só aparecem como os toggles "Mostrar telas como janelas individuais" e "Usar todas as telas na sessão remota".
- **Inventário real × referência:** todos os itens da Tela 12 existem de verdade — Ajustar janela; Escala original/adaptada/personalizada; Rolagem automática/barra/nas bordas; Qualidade de imagem (submenu, com Personalizada abrindo o diálogo existente `customImageQualityDialog`); Codec (submenu: Automático — rotulado com o codec real da sessão quando ele é o ativo —, VP8, VP9, AV1, H264, H265, cada um condicionado aos codecs alternativos da sessão); Resolução (submenu: original, ajustar à local, personalizada em tela virtual, e a lista real de resoluções); Mostrar cursor remoto; Seguir cursor remoto; Seguir janela remota ativa; Exibir monitor de qualidade; Desativar som ("Mute"); Permitir copiar e colar arquivos; Desabilitar área de transferência; Bloquear após o fim da sessão; Usar todas as telas; Modo privado. **Itens reais que a referência não desenha (mantidos, nas mesmas condições):** "Ampliar cursor" (zoom cursor), "Mostrar telas como janelas individuais", "Cor verdadeira (4:4:4)" (condicional a codec AV1/VP9), submenu "Tela virtual" (condicional), controle de espessura da borda (junto de Rolagem nas bordas) e os controles da escala personalizada (slider com botões −/+).
- **Grupos e divisores:** a estrutura já nascia agrupada como a referência (Ajustar janela + divisor; escala; rolagem + divisor; submenus; divisor; toggles de cursor; divisor; toggles; privacidade separada quando vira submenu) — nenhum divisor foi adicionado ou removido nesta etapa.
- **Modo privado — estado real visível:** o valor do item continua sendo o estado verdadeiro (`privacyModeState.isNotEmpty` = ligado; inativo e sem permissão = o item nem aparece; com mais de uma implementação, vira submenu com um toggle por implementação). Com o indicador vd, ligado lê lima; nenhum estado foi inventado ou fixado.
- **Sliders e sub-fluxos intocados (item 4 da tarefa):** o slider da escala personalizada (`_CustomScaleMenuControls`) e o da espessura da borda (`EdgeThicknessControl`) seguem com `colorScheme.primary` (accent). Pintar só a trilha de lima sem corrigir o contraste do polegar retangular (que desenha o valor em texto branco) recriaria o problema de legibilidade registrado na Etapa 14 — fica como está, registrado. O diálogo de qualidade personalizada não foi tocado.

### Auditoria item a item (menu de exibição × referência)

| Item | Resultado | Evidência / condição real (inalterada) |
|---|---|---|
| Ajustar janela | ✅ Ícone novo `Icons.crop_free` | `ScreenAdjustor.adjustWindow`; só aparece quando a janela pode ser ajustada; divisor próprio já existia |
| Escala original / adaptada / personalizada | ✅ Indicador vd (rádio lima) | `toolbarViewStyle` → `RdoMenuButton`; valores `sessionGetViewStyle` reais; personalizada mantém o menu aberto e revela os controles (comportamento preservado) |
| Controles da escala personalizada (slider + −/+) | ✅ Conforme (intocado de propósito) | `_CustomScaleMenuControls`; ver nota de sliders acima |
| Rolagem automática | ✅ Ícone novo `Icons.play_arrow_outlined` + rádio vd | Só visível com escala original/personalizada e imagem transbordando; grava `sessionSetScrollStyle` |
| Barra de rolagem | ✅ Ícone novo `Icons.view_sidebar_outlined` + rádio vd | Idem |
| Rolagem nas bordas | ✅ Ícone novo `Icons.select_all` + rádio vd | Idem + `EdgeThicknessControl` intocado (não-web) |
| Qualidade de imagem (submenu) | ✅ Ícone novo `Icons.image_outlined`; rádios vd dentro | `toolbarImageQuality`: Melhor/Balanceada/Otimizar resposta/Personalizada (abre o diálogo existente) |
| Codec (submenu) | ✅ Ícone novo `Icons.movie_outlined`; rádios vd dentro | `toolbarCodec`: ativo vem da sessão real (`kOptionCodecPreference`); "Automático" rotulado com o codec em uso quando ativo; itens condicionados aos codecs da sessão |
| Resolução (submenu) | ✅ Ícone novo `Icons.monitor_outlined`; rádios vd dentro | `_ResolutionsMenu`: original / ajustar à local / personalizada (tela virtual) / lista real; some quando não há o que escolher (≤1 resolução, todos os monitores, sem teclado) |
| Tela virtual (submenu, condicional) | ✅ Ícone novo `Icons.devices_outlined` | `showVirtualDisplayMenu(ffi)` + conexão padrão; filhos intocados |
| Mostrar cursor remoto | ✅ Indicador vd (checkbox lima, check petróleo) | `toolbarCursor`; condições de plataforma/cursor embutido/Wayland preservadas |
| Seguir cursor remoto | ✅ Indicador vd | Idem; condições (versão do par ≥ 1.2.4, 2+ telas, fora de "todos os monitores") preservadas |
| Seguir janela remota ativa | ✅ Indicador vd | Idem ("Follow remote window focus") |
| Ampliar cursor (extra, fora da referência) | ✅ Indicador vd | Idem; só fora da escala original |
| Exibir monitor de qualidade | ✅ Indicador vd | `toolbarDisplayToggle`; sempre presente |
| Desativar som | ✅ Indicador vd | Conexão padrão + permissão de áudio |
| Permitir copiar e colar arquivos | ✅ Indicador vd | Condições de versão/plataforma e permissão de arquivo preservadas; desabilitado em somente-visualização |
| Desabilitar área de transferência | ✅ Indicador vd | Teclado + permissão de clipboard; em somente-visualização nasce marcado e desabilitado (estado real) |
| Bloquear após o fim da sessão | ✅ Indicador vd | Teclado, par não-Android |
| Mostrar telas como janelas individuais | ✅ Indicador vd | Multi-display + condições de privacidade/toolbar de monitores |
| Usar todas as telas na sessão remota | ✅ Indicador vd | Multi-display + 2+ telas locais |
| Cor verdadeira (4:4:4) (extra, fora da referência) | ✅ Indicador vd | Só com codec AV1/VP9 e par ≥ 1.2.4 |
| Modo privado (item único ou submenu) | ✅ Indicador vd; estado real | Ver auditoria acima; condições de suporte/permissão do par preservadas |

### Seleção de monitor (menu próprio da barra, item 2 da tarefa)

| Peça | Resultado | Legibilidade |
|---|---|---|
| Tile do monitor atual (`buildMonitorList`) | ✅ `blueColor`/`hoverBlueColor` → `_ToolbarTheme.tileActiveColor` (vdLime), hover também lima | O sinal de "atual" não some sob o mouse; mesmo lima dos estados ativos da Etapa 14 |
| Número do monitor atual (`buildOneMonitorButton`) | ✅ `blueColor` → `MyTheme.vdPetrolDeep` | O número assenta sobre o glifo de tela **sempre branco**: lima sobre branco sumiria (armadilha registrada na Etapa 14); petróleo escuro sobre branco é o maior contraste disponível |
| Mapa "todos os monitores" dentro do menu | ✅ Preenchimento do atual `blueColor` → `vdLime`, número `Colors.white` → `vdPetrolDeep` | Mesmo pareamento lima + texto petróleo dos botões primários (Etapas 08/12); retângulos inativos seguem brancos com número cinza |
| Tiles/números inativos | ✅ Conforme (mantidos) | Cinzas `inactiveColor`/`hoverInactiveColor` assentam sobre a superfície clara do menu e sobre a barra escura |
| Mapa do botão da barra (`buildMonitorMenu`, preenchimento `black38`) e botão cíclico (`_MainMonitorSwitchButton`, número preto) | ✅ Conforme (mantidos) | São o glifo do botão da barra, não a seleção dentro do menu — território da Etapa 14 |
| `blueColor`/`hoverBlueColor` | ℹ️ Viraram constantes de paleta sem uso neste arquivo | Comentário do `_ToolbarTheme` atualizado; constantes mantidas (não apagar paleta em etapa visual) |

### O que mudou (só visual)

- **Indicadores vd nas primitivas compartilhadas:** novo `_vdSessionMenuTheme` (`remote_toolbar.dart`), aplicado via `Theme` dentro de `CkbMenuButton` e `RdoMenuButton`: selecionado = preenchimento `vdLime`; check do checkbox em `vdPetrolDeep`; desabilitado + selecionado = lima a 50% (continua lendo desabilitado); não-selecionado = padrão do tema ambiente. O `copyWith` parte do tema corrente, preservando splash/forma das Etapas 01/07. **Efeito colateral coerente, registrado:** as mesmas primitivas servem ao submenu de resoluções (parte deste menu), ao checkbox "Mostrar telas como janelas individuais" do menu de monitores e ao menu de teclado — menus da mesma barra, mesma linguagem de indicador. Nenhuma fiação mudou (`_menuDismissCallback`, `onChanged`, `closeOnActivate` idênticos).
- **Ícones nos itens que a referência desenha com ícone**, via `_vdMenuIconRow` (glifo 20 px + vão 12 px + rótulo flexível, o padrão da Etapa 15): Ajustar janela, os três itens de rolagem e as entradas de submenu Qualidade de imagem, Codec, Resolução e Tela virtual. Sem ícone, como na referência: rádios de escala, toggles de cursor/exibição e modo privado.
- **Seleção de monitor no esquema vd** (tabela acima): tile e mapa em lima, números em petróleo escuro onde o fundo é claro.

### Commits da Etapa 16

- `2064497` — indicadores de rádio/checkbox dos menus de sessão em vdLime nas primitivas compartilhadas (`CkbMenuButton`/`RdoMenuButton` + `_vdSessionMenuTheme`)
- `968495e` — ícones nos itens do menu de exibição (Ajustar janela, rolagem, submenus de qualidade/codec/resolução/tela virtual) via `_vdMenuIconRow`
- `00ec447` — seleção de monitor no esquema vd com números legíveis (tile lima, número petróleo, mapa lima/petróleo) + comentário do `_ToolbarTheme`

### Riscos pro build

- Sem toolchain local: delimitadores balanceados pós-edição no arquivo final ({} 558/558, () 1872/1872, [] 102/102) e relida do remoto pós-push byte a byte idêntica ao estágio final local nos 3 commits de código.
- O `Theme` dentro das primitivas alcança o indicador porque `CheckboxMenuButton`/`RadioMenuButton` leem `CheckboxThemeData`/`RadioThemeData` do tema ambiente na posição do botão — o embrulho é ancestral direto do botão. O tema global do app não muda: páginas de configurações e demais telas seguem com os indicadores do tema (fora do escopo desta etapa).
- `MaterialStateProperty.resolveWith` com resolvedor retornando `null` fora do selecionado = sem opinião, cai no padrão do framework — mesmo idioma do restante do arquivo (`MaterialStatePropertyAll`, `MaterialState.values`).
- Ícones novos: todos do Material padrão — `crop_free` e `select_all` são antigos; as variantes outlined (`play_arrow_outlined`, `view_sidebar_outlined`, `image_outlined`, `movie_outlined`, `devices_outlined`, `monitor_outlined`) seguem a linha dos outlined já usados nas Etapas 11/15.
- A conferência visual real contra a referência (menu aberto nos dois temas, submenu de codec com o ativo real, mapa de monitores com 2+ telas, item desabilitado+marcado pra confirmar o lima a 50%) depende do build, conforme os critérios de aceite do documento.

## Etapa 17 — Painel de acesso recebido: base visual vd da janela CM (18/12/2026)

Registro da Etapa 17 do PROMPT MASTER (TELAS 13/14, a janela de conexões recebidas — Connection Manager). Etapa só da **base visual** do painel: os estados em si (solicitação × conectado × chamada, duração e suas transições) são a Etapa 18. **Nenhum comportamento mudou** — aceitar, recusar/cancelar, elevar, desconectar, fechar, trocar de lado, atender/dispensar/encerrar chamada e alternar privilégio executam pelas mesmas vias, nas mesmas condições. Arquivo único de código: `flutter/lib/desktop/pages/server_page.dart`.

**Auditoria contra o código real (sem confiar em memória):** a janela é `DesktopServerPage`/`ConnectionManager` e cada conexão é o mesmo `buildConnectionCard(Client)` que muda de estado — `_CmHeader` (identidade/status), `_PrivilegeBoard` (privilégios) e `_CmControlPanel` (ações) — confirmando o item 13 do mapa da Etapa 00. Múltiplas conexões seguem nas abas do `DesktopTab`/`tabController` (nenhuma lógica tocada; só a borda da aba selecionada virou `vdLime`).

### Auditoria item a item

| Item | Resultado | Evidência / correção |
|---|---|---|
| Superfície da janela | Corrigido | `Scaffold` da página CM, o contêiner da linha chat+card e a barra de título do estado vazio usam `MyTheme.vdDarkSurface` (#082F38) nos dois temas do app — mesmo critério das Etapas 13/14 (moldura/barra de sessão escuras nos dois temas). O passe completo do tema escuro segue na Etapa 19. |
| Cabeçalho / identidade | Corrigido | `_CmHeader` saiu do gradiente verde→azul-petróleo antigo (`0xff5E940F`/`0xff016A7E`) pro gradiente `vdPetrolLight`→`vdDarkSurface` com borda `vdPetrolLight` e raio 12. Nome e ID continuam os reais (`client.name`, `client.peerId`), avatar real via `buildAvatarWidget`; o fallback de inicial virou círculo em `vdPetrolLight` (era quadrado arredondado com cor derivada do nome `str2color` e inicial em 55 px; agora círculo de 56 px e inicial de 30 px). Textos em `vdTextOnDark`, secundários a 72%. |
| Status no cabeçalho | Corrigido | Ponto de status antes do texto real: `vdLime` pra solicitação e pra conectado, `vdError` pra desconectado. O texto continua o real (`Request access to your device` / `Connected` / `Disconnected`) e o contador continua o `_time` existente (incrementa 1×/s enquanto `authorized && !disconnected`; a fonte/duração é assunto da Etapa 18 — aqui nada mudou). Botão de chat/arquivos do cabeçalho intocado. |
| Quadro de privilégios — itens reais | Conforme (inventário auditado) | Tipo remoto: teclado/mouse (`keyboard`), área de transferência (`clipboard`), áudio (`audio`), arquivos (`file`), reiniciar (`restart`), gravação da sessão (`recording`), bloqueio de entrada (`block_input`, **só Windows**, como antes) e modo privacidade (`privacy_mode`, **só quando `mainSupportedPrivacyModeImpls() != '[]'`**, como antes). Tipo câmera: só áudio + gravação, como antes. **Divergência registrada:** a referência desenha um tile "Câmera", mas **não existe** uma permissão genérica de câmera alternável neste quadro pro tipo remoto — o ícone de videocâmera real é o da **gravação da sessão**. Nenhum switch de câmera foi inventado; o tile segue sendo o da gravação, com o rótulo real. |
| Quadro de privilégios — visual/controle | Corrigido | O container virou superfície `vdDarkSurface` com borda `vdPetrolLight` (era fundo do tema com sombra). Cada item ganhou rótulo visível de chave existente (`Keyboard`, `Clipboard`, `Audio`, `File transfer`, `Remote restart`, `Session recording`, `Block user input`, `Privacy mode`) e uma pílula de switch (lima com botão branco à direita = ligado; `white24` com botão à esquerda = desligado; lima a 65% quando ligado sem poder modificar). O toque continua no tile inteiro, via `checkClickTime` → `onTap(!enabled)` → `bind.cmSwitchPermission(...)` + `setState` no campo do `Client` — as **10 chamadas** de `cmSwitchPermission` (2 do tipo câmera + 8 do tipo remoto) estão preservadas, e a condição `canModifyPermission` (opção builtin `kOptionEnablePermChangeInAcceptWindow != 'N'`) segue governando toque e opacidade. O tooltip completo ("Enable …: ON/OFF") foi mantido. Altura do quadro 160 → 188 e `childAspectRatio` 0,84 pra caber ícone + rótulo (2 linhas, ellipsis) + pílula na janela CM de 300×490 sem espremer o painel de ações. |
| Ações da solicitação | Corrigido (só cores) | **Aceitar e elevar**: preenchimento `Colors.green[700]` → `vdLime`, texto/ícone em `vdPetrolDeep` (par primário das Etapas 08/12). **Aceitar**: preenchimento petróleo antigo → transparente com contorno `vdTextOnDark` a 65% e texto `vdTextOnDark`, como na referência. **Cancelar**: contorno cinza/texto do tema → contorno e texto `vdError`. Condições intocadas (`cmCanElevate()`, `showElevation`, tipo remoto, opção de esconder o botão de elevar, `approveMode != 'password'`) e handlers intocados (`handleAccept` → `sendLoginResponse`, `handleElevate` → `cmElevatePortable`, `windowManager.minimize()` nos mesmos pontos). |
| Ações do conectado | Corrigido (só cores) | **Elevar**: preenchimento petróleo → transparente com contorno/ícone/texto `vdLime`, como na referência. **Desconectar**: `Colors.redAccent` → `vdError`. **Fechar** (desconectado): petróleo → `vdLime` com texto `vdPetrolDeep`. **Trocar de lado**: roxo fora da paleta → `vdPetrolLight`. Botões de chamada de voz já existentes harmonizados (atender em `vdLime`/`vdPetrolDeep`, dispensar/encerrar em `vdError`, dispositivo de áudio em `vdPetrolLight`) — os **estados** de chamada são a Etapa 18; aqui só a cor dos botões que já existiam. |
| Botões — forma | Corrigido | `buildButton` (só desta janela): altura 28 → 32 e texto 13 px semibold; raio 10, margens, `checkClickTime`, tooltips e todos os `onClick`/`onTapDown` preservados. |

### Commits da Etapa 17

- `efabe78` — superfície escura vd da janela CM + cabeçalho de identidade (gradiente/borda vd, avatar circular, ponto de status)
- `2fe9beb` — quadro de privilégios como tiles vd com rótulo e pílula de switch (itens e chamadas reais preservados)
- `c461f89` — botões de ação do painel no padrão vd (primário lima, destrutivo `vdError`, contornos da referência)

### Riscos pro build

- Sem toolchain local: delimitadores balanceados no arquivo final ({} 148/148, () 692/692, [] 40/40 — a contagem de [] caiu em relação ao original porque saíram a lista do `boxShadow` e o `Colors.green[700]`, não por desbalanço) e relida do remoto pós-push byte a byte idêntica ao estágio local nos 3 commits de código. Conferência mecânica de invariantes: contagens idênticas às do original pra `bind.cmSwitchPermission` (10), `bind.cmCloseConnection`, `sendLoginResponse`, `bind.cmElevatePortable`, `bind.cmRemoveDisconnectedConnection`, `bind.cmSwitchBack`, `bind.cmHandleIncomingVoiceCall`, `bind.cmCloseVoiceCall`, `AudioInput.setDevice` e `windowManager.minimize` — o diff é só de cor, forma, rótulo e a pílula decorativa do switch.
- APIs/tokens só os já existentes (`MyTheme.vd*` da Etapa 01, `buildAvatarWidget`, `checkClickTime`); nenhuma chave de idioma nova (rótulos reusam chaves existentes; idiomas sem tradução caem pra chave em inglês, como no restante do app).
- Pontos de atenção visual no build (dono segue segurando a geração do exe): conferir na janela real de 300×490 os rótulos longos localizados (2 linhas com ellipsis), a convivência das linhas de chamada de voz com Elevar/Desconectar, e a legibilidade do chat lateral quando a janela abre em 700 px — a conferência visual real contra as referências (solicitação × conectado, dois temas do app) depende do build, conforme os critérios de aceite do documento.

## Etapa 18 — Estados de conexão e chamada do painel de acesso recebido (18/12/2026)

Registro da Etapa 18 do PROMPT MASTER (TELAS 13/14/15, a mesma janela CM da Etapa 17 — `flutter/lib/desktop/pages/server_page.dart`). Etapa dos **estados** sobre a base visual da Etapa 17: solicitação, conectado, chamada de voz (recebida e em andamento) e desconectado. **Nenhum comportamento mudou** — as condições que mostram cada estado, os handlers, o timer de duração, sons e notificações estão intocados; o diff total é apresentação (1 linha de ID, 1 separador, 1 ícone, 1 estilo de botão). Conferência mecânica: contagens idênticas às do original pra `cmSwitchPermission` (10), `cmCloseConnection`, `sendLoginResponse`, `cmElevatePortable`, `cmRemoveDisconnectedConnection`, `cmSwitchBack`, `cmHandleIncomingVoiceCall`, `cmCloseVoiceCall`, `AudioInput.setDevice`, `windowManager.minimize`, `cmCanElevate` e `Timer.periodic`; delimitadores balanceados no arquivo final ({} 149/149, () 693/693, [] 40/40 — os deltas são o `${}` da duração, o `Icon` do Cancelar e o `Border.all` do Dispensar).

**Auditoria contra o código real (sem confiar em memória):** os estados reais são os campos do `Client` (`models/server_model.dart`): `authorized`, `disconnected`, `incomingVoiceCall`, `inVoiceCall`, `fromSwitch`, e o tipo (`type_()`: remote/file/camera/terminal/portForward). `_CmControlPanel.build` despacha pros três construtores que já existiam — `buildUnAuthorized` (solicitação), `buildAuthorized` (conectado, com as linhas de chamada dentro) e `buildDisconnected` (encerrado) — e o `_PrivilegeBoard` some sozinho quando `disconnected` (condição em `buildConnectionCard`, intocada).

### Auditoria por estado

| Estado | Resultado | Evidência / correção |
|---|---|---|
| Solicitação — identidade em destaque | Corrigido | A linha do ID no `_CmHeader` saiu de `"(peerId)"` em 14 px pra `"ID {peerId}"` em 18 px semibold (`vdTextOnDark`), como nas três referências (13: "ID de acesso" + ID grande; 14: "ID 428 615 902"; 15: "ID remoto" + ID grande). O valor continua o `client.peerId` real, sem formatação inventada; nome, avatar e ponto de status intocados. Vale pros três estados, porque o cabeçalho é o mesmo componente. |
| Solicitação — tipo de conexão | Conforme | O cabeçalho já mostra o tipo real quando ele não é o remoto padrão: `Terminal`, `Transfer file`, `View camera` e `Port Forward: {porta}` (linhas condicionais existentes, intocadas). Nada foi adicionado pro tipo remoto, que a referência também não rotula. |
| Solicitação — botões | Corrigido (1 ícone) | **Aceitar e elevar** (lima preenchido, escudo, `vdPetrolDeep`) e **Aceitar** (contorno claro) já estavam como na referência desde a Etapa 17. **Cancelar** ganhou o ícone `Icons.close` em `vdError` que a referência desenha (✕ Cancelar); era só texto. Condições intocadas: `showAccept = approveMode != 'password'` (no modo senha os botões de aceitar somem e fica só o Cancelar, como hoje), `showElevation` com `cmCanElevate()` + opção de esconder o botão de elevar; handlers `handleAccept`/`handleElevate`/`handleDisconnect` e os `windowManager.minimize()` nos mesmos pontos. |
| Solicitação — texto de estado | Conforme (divergência da referência registrada) | A referência desenha um título "Solicita acesso ao seu dispositivo" acima do cartão e o status "Online" dentro dele. O app não tem esse título separado nem um estado "online" pra quem pede: o texto real, dentro do cabeçalho, é `Request access to your device...` com o ponto lima — mantido como está, sem duplicar título e sem inventar status. |
| Conectado — status e duração | Corrigido (1 separador) | O contador real já existia (`_CmHeaderState._time`, `Timer.periodic` de 1 s enquanto `authorized && !disconnected`, exibido via `formatDurationToTime`). A linha de status ganhou o separador da referência: `Conectado · 00:00:06` (o `·` entrou como prefixo do texto reativo da duração). Fonte, incremento e condições do timer intocados. |
| Conectado — ações | Conforme | **Desconectar** em `vdError` preenchido com ícone e texto brancos e **Elevar** em contorno lima (ícone/texto lima) já estavam como na referência (TELA 14) desde a Etapa 17; o botão de chat do cabeçalho e o **Trocar de lado** (`fromSwitch`, `vdPetrolLight`) seguem nas condições reais. Nada mudou neste estado além do separador da duração. |
| Chamada recebida — botões | Corrigido | A linha real (`client.incomingVoiceCall`, dentro do estado conectado) tinha **Aceitar** em lima preenchido (conforme a referência) e **Dispensar** em `vdError` **preenchido** — a referência (TELA 15) desenha o Dispensar em contorno: fundo transparente, borda `vdError`, ícone `phone_disabled_rounded` e texto em `vdError`. Handler `handleVoiceCall(false)` → `cmHandleIncomingVoiceCall` intocado. |
| Chamada em andamento — controles | Conforme | A linha real (`client.inVoiceCall`) já traz o seletor de dispositivo de áudio (`Audio input`, `vdPetrolLight`, que abre no `onTapDown` o menu real de dispositivos via `AudioInput.getDevicesInfo`/`setDevice`, com o aviso real quando não há dispositivo) e **Stop voice call** em `vdError` preenchido → `cmCloseVoiceCall`. A referência 15 mostra a chamada *chegando*, não a em andamento; os controles em andamento seguem o padrão do estado conectado. Nenhum texto de estado de chamada foi inventado: a janela não expõe um rótulo "em chamada" além dessas duas linhas condicionais, que aparecem só no estado real. |
| Desconectado/encerrado | Conforme (sem mudança de código) | **Não existe motivo de desconexão no app pra mostrar:** auditado o `Client` em `server_model.dart` — os campos são `authorized`, `disconnected`, `fromSwitch`, `inVoiceCall`, `incomingVoiceCall` e os de tipo/permissão; nenhum campo de motivo/razão chega a esta janela. O estado mostra o que é real: ponto `vdError` + `Disconnected` no cabeçalho, a duração congelada (o timer para de incrementar quando `disconnected`), o quadro de privilégios oculto e o botão **Fechar** em lima (`cmRemoveDisconnectedConnection` + fechar a janela se for a última conexão). Nenhum motivo foi inventado e nenhuma linha mudou. |
| Ícone de copiar ID (referência 15) | Não implementado (registrado) | A TELA 15 desenha um ícone de copiar ao lado do ID. Não há ação de copiar ID nesta janela hoje e a etapa é visual: criar a ação seria função nova. Fica registrado como possível adição futura, fora do redesign visual. |
| Transições, sons e notificações | Conforme | Nenhuma condição de estado, timer, som ou notificação foi tocada: o diff não contém nenhuma chamada `bind.*`, condição ou handler — só os 4 pontos de apresentação acima. |

### Commits da Etapa 18

- `5f2e7db` — solicitação: ID do solicitante em destaque no cabeçalho (`ID {peerId}`, 18 px semibold) e ícone de fechar no Cancelar
- `68779f5` — conectado: separador `·` entre o status e a duração no cabeçalho
- `4e4162f` — chamada: Dispensar em contorno `vdError` (fundo transparente, ícone e texto vermelhos), como na referência

### Riscos pro build

- Sem toolchain local: conferência sintática (delimitadores balanceados, acima) + relida do remoto pós-push byte a byte idêntica ao estágio local final. APIs/tokens só os já existentes no arquivo (`MyTheme.vd*`, `Icons.close`, `Border.all`); nenhuma chave de idioma nova (os textos são os reais já traduzidos).
- Pontos de atenção visual no build (dono segue segurando a geração do exe): a linha do ID a 18 px semibold dentro do `FittedBox` do cabeçalho (escala pra caber sem quebrar o cartão de 300 px), a linha de status com o separador nos estados conectado e desconectado, e a convivência da linha de chamada recebida (Aceitar lima × Dispensar contorno) com Elevar/Desconectar na janela de 300×490 — a conferência visual real contra as referências 13/14/15 depende do build, conforme os critérios de aceite do documento.

## Etapa 19 — Tema escuro completo (18/12/2026)

Registro da Etapa 19 do PROMPT MASTER (passe completo do tema escuro sobre tudo que o redesign tocou). **Só cores/tema: nenhum layout, comportamento, handler, condição ou valor de opção mudou, em nenhum dos dois temas — e o tema CLARO não mudou em nada** (os diffs dos 4 arquivos foram conferidos linha a linha: `lightTheme`, `TabbarTheme.light` e `ColorThemeExtension.light` intactos; toda mudança mora em objeto `dark*` ou em ramo `Brightness.dark`/`ThemeMode.dark`).

**Auditoria (contra o código real, sem confiar em memória):** as telas do redesign derivam as superfícies escuras de quatro valores do tema central em `flutter/lib/common.dart` — `cardColor` (cards da home, das 7 abas e do CM), `scaffoldBackgroundColor` (fundo das páginas de configurações e da home no escuro, via `_vdSettingsBg` e equivalentes) e `colorScheme.background` (fundo dos cartões de dispositivo em `peer_card.dart` e da página da sessão em `remote_page.dart`). Os quatro ainda estavam nos cinzas antigos do upstream (`#18191E`, `#24252B`), e o mesmo valia pra `ColorThemeExtension.dark`, pro `TabbarTheme.dark`, pro preenchimento dos campos, pro fundo dos menus `MenuAnchor` (que cai no `colorScheme.surface` padrão do Flutter, outro cinza) e pros menus suspensos (`canvasColor`). A sidebar (`vd_sidebar.dart`) já é petróleo nos dois temas e o painel CM já é `vdDarkSurface` nos dois temas (Etapas 17/18) — auditados, sem mudança.

### Inventário por área

| Área | Resultado | O que foi ajustado (só no escuro) |
|---|---|---|
| Tema central (`common.dart`) | Corrigido | `darkTheme`: fundo de página `vdPetrolDeep` (era `#18191E`), `cardColor` e `colorScheme.background`/`surface` em `vdDarkSurface` (era `#24252B`/padrão), `canvasColor` em `vdDarkSurface` (menus suspensos dos ComboBox), preenchimento dos campos em `vdPetrolLight` (era `#24252B`), `hoverColor` em `vdPetrolLight` (era cinza `45,46,53`), fundo do `menuBarTheme` em `vdDarkSurface` (era `#121212`), botão outline com fundo `vdDarkSurface` e borda `vdPetrolLight` (era `#24252B`/`white12`) |
| Extensão de cores (`ColorThemeExtension.dark`) | Corrigido | `border`/`border3`/`highlight` → `vdPetrolLight` (eram `#555555`/`white24`/`#3F3F3F`); `border2` → `vdTextSecondary` (era `#E5E5E5`, a borda clara demais dos ComboBox no escuro); `drag_indicator` → `vdTextSecondary`; `shadow` → preto (era cinza); `errorBannerBg` → `vdError` a 22% (era o magenta `#470F2D` do upstream); `me` → `vdLime` (era `greenAccent`); `toastBg`/`toastText` → `vdTextOnDark` a 92% / `vdPetrolDeep`; `divider` → `vdTextOnDark` a 24% |
| Barras de rolagem | Corrigido | `scrollbarThemeDark`: polegar na rampa do `vdTextOnDark` (30% / 50% no hover / 75% arrastando; era a rampa cinza `grey[500/300/100]`). As barras cruas da página da sessão (`remote_page.dart`, sobre o canvas remoto) ganharam polegar `vdTextSecondary` no escuro; o valor do claro (`Colors.grey`) ficou |
| Barra de abas (`TabbarTheme.dark`) | Corrigido | Ícone da aba ativa → `vdLime` (era `accent`); ícone inativo → `vdPetrolLight` (era o azul `30,65,98`); textos → `vdTextOnDark` e `vdTextOnDark` a 60% (eram brancos/cinza `192`); divisor e hovers → `vdPetrolLight` (eram cinza `64` e pretos); fundo da aba selecionada → `vdDarkSurface` (era `black26`) |
| Home e Configurações (7 abas) | Conforme via tema | Nenhuma linha nessas páginas precisou mudar: cards, fundos e painéis já liam `cardColor`/`scaffoldBackgroundColor`/`colorScheme.background` atrás de ramos `isDark` (Etapas 02–10) e herdam os tokens novos. Sidebar auditada: gradiente petróleo + texto branco nos dois temas, sem cinza |
| Diálogos | Corrigido (1 ponto) | Superfície e borda já eram vd desde a Etapa 12. A caixa de nota do UAC (`dialog.dart`) tinha ramo escuro em cinza neutro (`ARGB 135,87,87,90` + borda `Colors.grey`): virou fundo `vdPetrolLight` a 55% e borda `vdPetrolLight` no escuro; os valores do claro são os mesmos de antes |
| Menus (contexto, ações, exibição) | Conforme via tema | Superfície/borda do menu de contexto já eram vd (Etapa 11); os menus de sessão (`MenuAnchor`, Etapas 15/16) pintavam sobre o `colorScheme.surface` padrão (cinza) e herdam o `vdDarkSurface` novo; divisores do menu da barra herdam o `divider` novo da extensão |
| Janela e barra de sessão | Conforme via tema | Moldura e barra já são `vdDarkSurface` por desenho (Etapas 13/14); a barra de abas da janela herda o `TabbarTheme.dark` novo e as sombras dos menus herdam o `shadow` preto da extensão |
| Painel CM | Conforme (auditado) | Superfícies já em `vdDarkSurface` nos dois temas (Etapas 17/18); o único uso de tema restante (`cardColor` no painel de chat) herda o token novo, na mesma família |
| Logo no Sobre (pendência da Etapa 10) | Alternativa aplicada + pendência de asset registrada | Ver seção própria abaixo |

**Auditado e mantido de propósito (registrado pra não parecer esquecimento):** o switch padrão vd usa a pista inativa `vdBorder` nos dois temas (padrão visual das Etapas 05/06, legível no escuro); o `disabledStyle()` dos menus (`popup_menu.dart`) segue em `Colors.grey` — a função não recebe contexto pra ramificar por brilho e o cinza é legível nos dois temas; o ícone `Colors.amber` de um diálogo e o banner de instalação claro nos dois temas (Etapa 03) ficam como estão, porque mexer neles mudaria o tema claro; ícones cinza pequenos de importar/exportar (`setting_widgets.dart`) são legíveis sobre a superfície escura.

### Pendência do logo (Etapa 10) — auditoria de assets e alternativa

- **Auditoria dos assets de marca já no repo** (`branding/` e `flutter/assets`): os arquivos oficiais são `01-icone-app.png`, `02-logo-horizontal.png` (= o `flutter/assets/logo.png` em uso), `03-tela-inicial.png`, `04-glifo-v.png`, `05-monograma-v.png` e `virtux-desk.ico`. **Não existe variante clara/branca avulsa da logo horizontal**: o `02` tem a wordmark em petróleo escuro sobre transparência (é esse o problema no card escuro); o `03` é a composição da tela de abertura (glifo lima + "Virtux Desk" em branco sobre fundo petróleo, imagem cheia com fundo — não é um asset de logo recortável sem fabricar arquivo); `04`/`05` são só o glifo/ícone, sem wordmark. A logo branca que existe no site da Virtux é a marca corporativa "Virtux" (outro nome), não a do produto Virtux Desk.
- **Arquivo exato que falta:** `flutter/assets/logo_dark.png` — a logo horizontal oficial (mesmo desenho do `branding/02-logo-horizontal.png`) com a wordmark em branco/`#F8FAFC`, fundo transparente, proporção 2172×724. **Caminho de subida:** upload web no GitHub (o conector só aceita texto UTF-8, não empurra PNG). Nenhuma outra mudança é necessária quando ele entrar: o `pubspec.yaml` já declara a pasta `assets/` inteira e o `_resolveLogoAsset` de `common.dart` já prefere `logo_dark.png` no tema escuro.
- **Alternativa honesta aplicada em código (sem fabricar logo):** enquanto o asset não existe, o `_Logo` (em `common.dart`) mostra a logo sobre uma **placa clara arredondada** (`vdSurface`, raio 10, respiro de 8 px) **só no tema escuro e só quando o asset resolvido é o `logo.png` padrão** — a wordmark petróleo volta a ler sobre o fundo claro, como as referências tratam marcas. Quando o `logo_dark.png` entrar, ele é o asset resolvido e a placa some sozinha. Nenhum filtro/recolor foi aplicado à arte e o tema claro não mudou.

### Commits da Etapa 19

- `82b6ed2` — tema central escuro nos tokens vd (`darkTheme`, `ColorThemeExtension.dark`, `scrollbarThemeDark`) + placa clara da logo no escuro (`_Logo`)
- `c20ed44` — `TabbarTheme.dark` nos tokens vd (barra de abas das janelas principal e de sessão)
- `ad5ac00` — caixa de nota do UAC: ramo escuro em tons petróleo vd
- `c87f116` — barras de rolagem do canvas remoto: polegar em `vdTextSecondary` no escuro

### Riscos pro build

- Sem toolchain local: conferência sintática (delimitadores balanceados nos 4 arquivos finais: `common.dart` {} 763/763, () 2008/2008, [] 163/163; `tabbar_widget.dart` {} 222/222, () 682/682, [] 28/28; `dialog.dart` {} 403/403, () 1597/1597, [] 182/182; `remote_page.dart` {} 222/222, () 615/615, [] 24/24) + relida do remoto pós-push byte a byte idêntica ao estágio local nos 4 arquivos. Só APIs/tokens já existentes no projeto (`MyTheme.vd*` da Etapa 01); nenhuma chave de idioma nova.
- Pontos de atenção visual no build (dono segue segurando a geração do exe): o contraste do preenchimento dos campos (`vdPetrolLight` sobre cartões `vdDarkSurface`), a placa clara da logo no Sobre escuro, a aba selecionada da sessão (`vdDarkSurface` sobre a faixa `vdPetrolDeep`), os menus de sessão sobre o novo `colorScheme.surface` e o polegar das barras de rolagem — a conferência visual real do tema escuro inteiro (home, 7 abas, diálogos, menus, sessão, CM) depende do build, conforme os critérios de aceite do documento. A Etapa 20 fecha com a auditoria visual/funcional sobre o app rodando.

## Etapa 20 — Auditoria final e correção de regressões (18/12/2026)

Auditoria sobre o código (o dono segue segurando a geração do exe; a conferência em tela virou o roteiro do dia do build). Base de comparação: `dff642d`, o último commit do upstream antes de qualquer commit da marca — recuperado do histórico do fork. Head auditado: `eeb0058` (fim da Etapa 19).

### Inventário funcional — nada se perdeu

Comparação mecânica base × head nos 7 arquivos das superfícies redesenhadas (`desktop_setting_page.dart`, `setting_widgets.dart`, `peer_card.dart`, `toolbar.dart`, `remote_toolbar.dart`, `server_page.dart`, `desktop_home_page.dart`):

- **Chaves de opção** (`kOption*`/`kKey*`/`kCommConfKey*` referenciadas): **126 distintas na base × 127 no head — 0 perdidas.** A única adição é o uso de `kOptionPeerCardUiType` na home (alternância lista/grade dos recentes, Etapa 03).
- **Chamadas FFI `bind.*` distintas por arquivo: 0 perdidas em todos os 7 arquivos.** Adições só na home: `mainGetConnectStatus`/`getLocalFlutterOption`/`setLocalFlutterOption` (status real do serviço no rodapé da sidebar e a alternância lista/grade, Etapas 02/03).
- **Classes das 7 abas** (`_General`, `_Safety`, `_Network`, `_Display`, `_Account`, `_Printer`, `_About`): conjunto idêntico base × head.
- **Chaves `translate()`**: nenhuma perdida de verdade. As 6 da aba Sobre (`Version`, `Build Date`, `Fingerprint`, `ID`, `Privacy Statement`, `Website`) sumiram da chamada direta porque passaram a ser traduzidas dentro dos helpers `infoRow`/`linkRow` (`translate(label)` interno, Etapa 10) — conferido no código.
- **Idiomas**: `en.rs` 295 → 336 chaves; `pt_BR.rs` 833 → 873; **0 chaves removidas dos dois arquivos. 40 chaves criadas no redesign** (rótulos das Etapas 03–17 + assistente) — **as 40 existem em en e em pt_BR, com tradução real em português** (só `Online`/`Offline` têm valor igual à chave, que é o português correto). `About RustDesk` foi adicionada ao en porque já existia no pt_BR — a paridade melhorou.

### Consistência visual estática — achados e correções

Varredura de cores cruas (`Color(0x…)` e `Colors.*`) em 15 arquivos das áreas redesenhadas, fora das definições de tokens:

- **Corrigido nesta etapa** (4 commits, trocas de um token, delimitadores balanceados e relida byte a byte idêntica):
  - `9e91dd0` — mensagens de erro da troca de ID (Segurança) e do inibidor de atalhos (Geral) em `desktop_setting_page.dart`: `Colors.red` → `MyTheme.vdError`.
  - `b863ec9` — texto de erro do diálogo do bot do Telegram (`dialog.dart`, aberto pelo card 2FA): `Colors.red` → `MyTheme.vdError`.
  - `3cec8d2` — selo de aviso do modo mouse relativo na barra da sessão (`remote_tab_page.dart`): `Colors.orange`/`orange[700]` → `MyTheme.vdWarn` (fundo 20%, borda 50%, ícone e texto).
  - `711ce40` — ponto de status online dos cartões de dispositivo (`peer_card.dart`, `getOnline`): `Colors.green` → `MyTheme.vdLime`, a cor de status do resto do design system.
- **Classificado como legítimo (não é regressão)**: a paleta de cores de tags do livro de endereços e os chips de regras de senha (cores semânticas do upstream, fora das 16 telas); os literais `#E8E6E1` da miniatura de prévia de tema (desenho da miniatura, Etapa 01); o scrim preto 50% sobre vídeo; os brancos sobre as superfícies escuras vd (sidebar, barra, CM — `vdTextOnDark` é `#F8FAFC`); o hover vermelho do botão de fechar aba e o `redAccent` do diálogo genérico de aviso (convenção de janela herdada); `setting_widgets.dart` intocado pelo redesign.
- **Registrado como pendência** (não corrigido de propósito — ver `branding/PENDENCIAS.md`): toasts de erro `BotToast` em `Colors.red`; botões destrutivos `Colors.red` de diálogos fora das 16 telas; link `Colors.blue` do cartão de dica Wayland (troca exige conferir contraste nos dois temas); constante morta `borderColor` azul em `desktop_home_page.dart`; fallback `Colors.blueAccent` no pintor do slider herdado.
- **Componentes**: nenhum componente duplicado foi criado pelo redesign — sidebar, breadcrumb, `_Card`, `_OptionSwitch`, `_VdRadio` e os tiles são instâncias únicas reusadas. Os dois sistemas de menu (`mod_menu` × `MenuAnchor`) são herança do upstream, os dois tematizados; unificar é troca estrutural e ficou nas pendências.

### Documentos desta etapa

- `ee34013` — `branding/PENDENCIAS.md` (pendências consolidadas de todas as rodadas e etapas, por tema: assets, decisões do dono, design system, produto/infra, assistente) e `branding/ROTEIRO-DIA-DO-BUILD.md` (checklist tela a tela do primeiro build, com todos os pontos de atenção registrados nas Etapas 01–20).

### Fechamento do redesign — resumo das 20 etapas

- **00** Mapa técnico das 16 interfaces (arquivos, widgets, estados) — `branding/ETAPA-00-MAPA.md`.
- **01** Tokens vd no `MyTheme`, fonte Manrope embutida, componentes compartilhados, breadcrumb único.
- **02** Sidebar compartilhada `VdSidebar` (home e configurações), recolhimento aos 900 px, status real no rodapé.
- **03** Home auditada: tooltip UAC de volta, cartão de erro com prioridade, responsivo do conteúdo e dos recentes.
- **04** Geral auditada: nenhum dos 9 blocos e nenhuma das 22 opções de "Outras opções" se perdeu; prévias de tema empilham.
- **05** Segurança: Permissões em duas colunas com switches e seletor de perfil; senha, 2FA, ID e segurança preservados.
- **06** Rede: card único com chevrons e switches vd; nenhum servidor, porta ou padrão tocado.
- **07** Exibição: grade 2×2 da referência, rádios vd, codec em duas colunas, trackpad real preservado.
- **08** Conta: card da referência com o estado real "Não conectado" (servidor aberto não tem contas).
- **09** Impressora: trabalhos recebidos em rádios vd, lista real de impressoras, os 3 estados da ação preservados.
- **10** Sobre: card da referência, links pras constantes da Virtux, fingerprint/ID mascarados, atribuição AGPL mantida.
- **11** Menu contextual: superfície vd nos dois temas, ícone por item, Apagar em `vdError`; "Terminal como administrador" confirmado.
- **12** Modal de senha: cabeçalho com cadeado e dispositivo, Conectar lima, erro em `vdError`; variante 2FA no mesmo desenho.
- **13** Sessão: moldura em `vdDarkSurface` e selo "Conexão Segura" ligado ao estado real (`ConnectionTypeState`) — inseguro mostra aviso, desconhecido não mostra nada.
- **14** Barra flutuante: pílula petróleo, tiles vd, assistente Freefall integrado sem quebrar docking/pin.
- **15** Menu de ações: ícone por item e divisores de grupo; Anotações e Trocar de lado confirmados no menu real.
- **16** Menu de exibição: indicadores lima nas primitivas compartilhadas; seleção de monitor vd com números legíveis.
- **17** Painel CM: superfície escura vd, identidade real de quem conecta, privilégios como tiles com switch.
- **18** Estados do CM: solicitação, conectado com duração real, chamada de voz e desconectado — nenhum texto ou motivo inventado.
- **19** Tema escuro completo: os quatro valores centrais herdados (fundo, cartões, superfícies, campos) migrados pros tokens vd; tema claro intocado.
- **20** Esta auditoria: inventário funcional sem perdas, paridade de idiomas completa, 4 correções de consistência, pendências consolidadas e roteiro do dia do build.

**Estado final do redesign:** implementado e auditado sobre o código; **não conferido em tela** — a conferência visual e funcional roda no primeiro build, pelo `branding/ROTEIRO-DIA-DO-BUILD.md`, quando o dono liberar a geração do exe. As pendências vivas estão em `branding/PENDENCIAS.md`.

---

## Rodada de correção pós-build + Premium (18/12/2026)

Contexto: o build do run 5 foi testado em tela pelo dono (vídeo). Ele aprovou a correção dos 3 pontos que ficaram fora das 16 referências, mandou o print do erro da instalação, pediu a janela abrindo larga (Ponto 4) e uma rodada de polimento premium sutil. Build novo NÃO foi disparado nesta rodada.

### PONTO 1 — Nome de exibição × identificador de instalação (corrige a falha de instalação)

**Diagnóstico (do print do dono):** ao clicar em "Aceitar e Instalar", o Windows mostrou "Installation failed: Application name must start with a letter, number, underscore, or hyphen and contain only letters, numbers, hyphens, and underscores.!" A causa não era a pasta: o passo "Apply Virtux Desk embedded server" do workflow injeta `APP_NAME = "Virtux Desk"` (com espaço) no `config.rs` do submódulo durante o build, e esse valor é o IDENTIFICADOR do produto. Na instalação, `run_cmds` (`src/platform/windows/installer_handoff.rs`) chama `validate_install_app_name(get_app_name())` (`src/platform/mod.rs`, que rejeita qualquer coisa fora de letras/números/hífen/underscore — o próprio teste da função lista "Rust Desk" como inválido) antes de rodar os scripts privilegiados, e a instalação aborta. O mesmo valor alimenta, via `crate::get_app_name()`: nome do serviço Windows, pasta de instalação padrão (`get_default_install_path` → `C:\Program Files\<APP_NAME>`), subchaves de registro, nome do exe instalado (`<APP_NAME>.exe`), pasta de configuração do usuário, nome da impressora instalada e os scripts de atalho (interpolados em comandos `.bat`, daí a validação).

**Separação aplicada:**
- **Identificador = "VirtuxDesk"** (sem espaço): é o novo valor injetado pelo workflow. Pasta padrão resultante: `C:\Program Files\VirtuxDesk`. Serviço, exe instalado, registro e pasta de configuração seguem o identificador, como já seguiam o `APP_NAME` — nenhuma constante de exibição foi forçada nesses lugares.
- **Exibição = "Virtux Desk"** (com espaço): arte da marca (logo/wordmark, já era assim) e a nova constante Dart `kAppDisplayName` (`flutter/lib/common.dart`), usada nos títulos de janela (`getWindowName`), no texto da sidebar (que já era literal e passou a usar a constante) e na dica de nova versão da home.
- **Frases com `{$appName}` da impressora** (dicas da aba Impressora e a opção "Install {} Printer" da janela de instalação) seguem o identificador de propósito: elas nomeiam a impressora instalada, cujo nome real é o do identificador ("VirtuxDesk Printer") dos dois lados (Dart e Rust leem o mesmo valor).
- O atalho de desktop/menu Iniciar é criado pelos scripts de instalação a partir do identificador (arquivo `VirtuxDesk.lnk`); é nome interpolado em script privilegiado, então fica no identificador por segurança, não por descuido.

**Commits e entrega:**
- `39c2d48` — lado Dart da separação (`kAppDisplayName` + usos de exibição). O identificador em si NÃO muda no código do repo: ele nasce do valor injetado no build.
- **Workflow pendente de upload web:** o conector não tem permissão de Workflows. O `flutter-build.yml` corrigido (só muda o `$newName` de `"Virtux Desk"` pra `"VirtuxDesk"`, com comentário explicando a separação) está preparado em `~/workspace/acesso-remoto/build-nome-fix/flutter-build.yml` com README de subida. O `flutter-tag.yml` só chama o `flutter-build.yml`, então um arquivo só resolve. **Enquanto o upload não acontecer, o próximo build continua nascendo com o identificador com espaço e a instalação continua falhando.**

**Consequências registradas:**
- Instalações de teste já feitas: o instalador lê primeiro o `InstallLocation` gravado no registro; quem já instalou continua apontando pra pasta antiga até desinstalar. Instalação nova vai pra `C:\Program Files\VirtuxDesk`. Aceitável na fase de teste, registrado a pedido.
- A pasta de configuração muda junto (`%AppData%\VirtuxDesk` no lugar de `%AppData%\Virtux Desk` do run 5): quem testou o run 5 começa com configuração limpa no próximo build.
- O exe PORTÁTIL entregue continua `rustdesk` por dentro (o nome do binário não mudou — decisão anterior mantida); o que muda é o nome do exe INSTALADO, que sempre foi derivado do `APP_NAME`.

### PONTO 2 — Janela de instalação no tema vd (`c69ea9c`)

- Botão primário "Aceitar e Instalar": lima `vdLime` com texto `vdPetrolDeep`, elevação 0 (era o azul/teal padrão do `elevatedButtonTheme` herdado).
- Secundários ("Alterar caminho", "Cancelar", "Executar sem instalar"): estilo outline vd construído no `build` — superfície `vdSurface`/`vdDarkSurface`, texto vd, borda `vdBorder`/`vdPetrolLight`, raio 8. O antigo `buttonStyle` compartilhado e sem cores foi removido.
- Caixa do aviso de licença: cores fixas cinza (`Color.fromARGB(135, 87, 87, 90)`/`Colors.grey[100]`/`Colors.grey`) trocadas por tokens vd (claro: `vdSurface` + `vdBorder`; escuro: `vdPetrolLight` a 35% + borda `vdPetrolLight`, no mesmo espírito da caixa de nota do UAC da Etapa 19).
- Checkboxes das opções com `CheckboxTheme` local em lima (preenchimento `vdLime`, check branco), combinando com os switches vd.
- **Preservado:** todas as opções (atalhos no menu Iniciar, ícone na área de trabalho, impressora), o aviso de licença e o link, o campo de caminho, o fluxo de confirmação de diretório e o `install()` — nenhuma linha de comportamento mudou, só estilo.

### PONTO 3 — Popup de login no tema vd (`0f77028`)

- Os botões de provedor (`ButtonOP` em `flutter/lib/common/widgets/login.dart`) usavam `str2color(op, 0x7f)` — uma cor gerada por hash do nome (daí o roxo do GitHub e as cores sortidas). Agora: superfície vd (`vdSurface` no claro, `vdDarkSurface` no escuro), borda vd (`vdBorder`/`vdPetrolLight`), texto vd, raio 8, elevação 0. O parâmetro `primaryColor` continua existindo na API do widget, mas não pinta mais o botão.
- No tema escuro, o glifo do provedor vai sobre uma pastilha clara arredondada (`vdSurface`, raio 6): os SVGs de GitHub e Apple são glifos escuros monocromáticos e sumiriam sobre a superfície escura. Ícone e nome de cada provedor preservados.
- **Preservado:** conjunto e ordem dos provedores, o fluxo de autenticação OIDC inteiro (o restante do diálogo não foi tocado).

### PONTO 4 — Janela principal abre larga por padrão (`6fbf878`)

- **Onde morava o padrão:** no runner nativo do Windows, `flutter/windows/runner/main.cpp` criava TODAS as janelas (principal, CM e instalação) com `Win32Window::Size(800, 600)`. Do lado Dart, a janela principal não recebe tamanho no `WindowOptions` e o `restoreWindowPosition` só impõe tamanho quando existe geometria salva — sem geometria, só centraliza. Resultado: primeira abertura em 800×600 (a janela estreita do print, com a sidebar recolhida pelo breakpoint de 900 px).
- **Novo padrão:** janela principal nasce com **1280×800**; CM e instalação continuam com 800×600 de criação (os lados Dart deles gerenciam os próprios tamanhos). O `Win32Desktop::FitToWorkArea` já existente corta o tamanho pra área útil em telas menores (clamp herdado, conferido no código).
- **Preservado:** geometria salva continua mandando (quem redimensionou não perde a preferência — o restore do Dart roda depois da criação e sobrescreve), posição, breakpoint de 900 px e todo o comportamento responsivo. Runners de macOS/Linux não foram tocados (o produto é o exe Windows).

### Rodada PREMIUM — polimento sutil e microinterações

Só polimento: zero mudança de layout, estrutura ou comportamento. Tudo dentro dos tokens vd, nos dois temas, animações só de cor/opacidade/escala, 120–200 ms, e os componentes novos de animação leem `MediaQuery.disableAnimations` (reduzir movimento do sistema zera a duração), exceto onde indicado.

| Commit | Área | O que foi polido |
|---|---|---|
| `5ecf78d` | Campos de texto (tema global) | Borda vd explícita e **anel de foco lima** (`vdLime`, 1,5 px) no `inputDecorationTheme` dos dois temas |
| `0ede2eb` | Cards das configurações | Sombra muito suave no tema claro (`#10242B` a 4%, blur 14, y 3) em `_Card` e `_VdPanel`; escuro segue só com borda |
| `0ede2eb` | Rádios vd e cartão de tema | `_VdRadio`: anel e ponto interno animados; `_VdThemeOption`: borda de seleção animada |
| `889d7d9` | Sidebar | Item ativo com cross-fade do fundo e tinta de hover branca a 5% nos itens (expandida e recolhida) |
| `5189f4a` | Cards/linhas de dispositivo | Borda de hover dos cards (grade e lista) com fade via `AnimatedContainer`; linha da lista de dispositivos (`PeerTableRow`) virou stateful só pra ganhar tinta de hover (4% no claro, 5% no escuro) e cursor de clique |
| `382bf76` | Botão Conectar (home) | Feedback de estado no lima: hover a 90% e pressionado a 80% de opacidade, via cores de estado do `ButtonStyle` (o próprio botão anima a troca) |

**Microinterações adicionadas (componente — gatilho — duração):**
- Item da sidebar — ativar/hover — 150 ms (0 com reduzir movimento).
- Rádio vd (`_VdRadio`) — selecionar — 150 ms, escala do ponto 0→1 + cor do anel (0 com reduzir movimento).
- Cartão de tema (`_VdThemeOption`) — selecionar — 150 ms (sem leitura de reduzir movimento: a função não tem `BuildContext` no escopo; duração fixa curta).
- Card/linha de dispositivo — hover — 150 ms (grade/lista antiga) e 120 ms (linha vd da home), 0 com reduzir movimento.
- Botão Conectar — hover/pressão — animação interna do botão Material sobre as cores de estado.
- Campo de texto — foco — anel lima (troca de borda do tema, sem animação própria além da do framework).

**Já existia e foi mantido (conferido na auditoria, sem duplicar):** o `Switch` do Material (usado no `_OptionSwitch`) já anima o polegar; copiar o ID já tinha feedback (toast "Copied"); os diálogos já entram com a animação padrão do framework (fade/escala curta do `showDialog`/Get).

**Ficou fora de propósito (registrado nas pendências):** fade na troca de aba/página — a troca de conteúdo da home/configurações é dirigida por estado nos builders do shell e um `AnimatedSwitcher` ali exigiria chaves e mexeria na estrutura (a rodada premium não toca estrutura); barra de título do Windows (fora de escopo por definição da rodada).

### Riscos pro próximo build (conferência)

- Sem toolchain local nesta rodada, como nas etapas: conferência sintática por delimitadores balanceados em todos os arquivos editados e relida dos commits na master. A prova é no build, pelo roteiro.
- Conferir em tela: (1) instalação em máquina limpa criando `C:\Program Files\VirtuxDesk` e o serviço `VirtuxDesk`, sem o erro do print — **só depois do upload do workflow corrigido**; (2) janela abrindo em 1280×800 numa instalação sem geometria salva (apagar a configuração de teste ou usar usuário novo); (3) anel de foco lima nos campos dos dois temas; (4) sombra dos cards no tema claro; (5) botões de provedor do login nos dois temas, com o glifo do GitHub legível no escuro; (6) janela de instalação com o primário lima nos dois temas.


## Ciclo horário — 19/12/2026 09:31 (rodada visual)

- Pesquisa: changelog do AnyDesk (download.anydesk.com/changelog.txt) — a linha 9.8.x trouxe "indicação de foco harmonizada" e a janela de aceite redesenhada. Ideia aplicada: foco visível e consistente em todos os controles, não só nos campos de texto.
- Mudança: `flutter/lib/common.dart` ganhou `focusColor` nos dois temas vd — lima `vdLime` a 16% no claro e 20% no escuro, combinando com o anel de foco lima que os campos já tinham. Sem mudança de layout, estrutura, opção, chave ou FFI.
- Conferir no build de segunda: navegar com Tab pela home e pelas configurações nos dois temas e ver a tinta lima de foco igual em botões, itens e campos.


## Ciclo horário — 19/12/2026 10:31 (rodada funcional)

- Pesquisa: RustDesk upstream 1.4.4/1.5.x e TeamViewer (toque no ID pra copiar) reforçam atalhos de um toque pro ID; a pendência da Etapa 18 já pedia isso no painel CM.
- Mudança: `flutter/lib/desktop/pages/server_page.dart` — cabeçalho do CM (`_CmHeader`) ganhou botão de copiar ao lado de "ID {peerId}", reaproveitando `onCopyId` existente (clipboard + toast "Copied"). Nenhuma opção, chave ou FFI removida; sem backend novo.
- Conferir no build de segunda: abrir uma conexão recebida, tocar no ícone de copiar no cartão do cliente e colar o ID pra confirmar.


## Ciclo horário — 19/12/2026 11:31 (rodada admin/assistente)

- Pesquisa: ESPEC-RECRIACAO-04 §7 (prontidão/readiness do Freefall) e separação de credenciais da API de gestão do AnyDesk (support.anydesk.com/docs/rest-api). Ideia aplicada: painel mostra prontidão em linguagem simples e a credencial nunca aparece em texto.
- Mudança: `recriacao/assistente/vd_assistente_painel.py` (novo, código original) — ponte do painel do assistente: visão segura pra tela, lista de prontidão (ligado, modelo, chave guardada, modo, voz pt-BR), edição validada que salva na configuração local e voz em pt-BR. A chave de API continua só no arquivo separado fora do repo e só sai mascarada. README do módulo atualizado. Testado localmente antes de subir (edição, máscara, prontidão, ligar/desligar e voz).
- Commits: painel `f4d1ce8`, README `5735031`. Nenhuma função, opção, chave ou FFI do produto foi alterada; nenhum build disparado.
- Conferir no build de segunda: ligar a tela do app nesta ponte e conferir a prontidão com e sem modelo/chave.


## Ciclo horário — 19/12/2026 12:31 (rodada recriação)

- Pesquisa: ESPEC-RECRIACAO-04 §2, §4 e §9 (captura restrita, portão de segurança e o caso do prestador) e a lição de suporte seguro com RustDesk de que o escopo da sessão tem que valer na fronteira real, não só na tela de aprovação (academy.starcaller.uk/how-to/remote-support). Ideia aplicada: o companheiro falha fechado fora da janela da sessão.
- Mudança: `recriacao/assistente/vd_assistente_companheiro.py` (novo, código original) — processo companheiro do assistente: só aceita quadro da janela da sessão aberta (outra janela ou pid reutilizado param tudo), descarta quadro com campo de senha, valida a gramática de comandos, segura ação irreversível até a confirmação do prestador e para na hora com parar, retomada de controle ou Esc duas vezes. Executor padrão segue dry-run, nada é injetado. README do módulo atualizado. Testado localmente antes de subir (plano simples, pid reutilizado, senha, confirmação, recusa, comando inválido e parada total).
- Commits: companheiro `f9ef9a9`, README `60c79d2`. Nenhuma função, opção, chave ou FFI do produto foi alterada; nenhum build disparado.
- Conferir no build de segunda: nada muda na tela nesta rodada; a peça é da recriação e só entra no produto com decisão do Leozera.


## Ciclo horário — 19/12/2026 12:58 (rodada visual)

- Pesquisa: comparativos recentes de AnyDesk, TeamViewer e RustDesk (windowsforum.com, teste How-To Geek no Windows 11 e Ubuntu) apontam o TeamViewer como o mais polido pela interface limpa e consistente. Ideia aplicada: consistência de tinta entre os temas, sem cinza genérico fora da marca.
- Mudança: `flutter/lib/common.dart` — `hoverColor` do tema claro saiu do cinza genérico `Color.fromARGB(255, 224, 224, 224)` pra `vdPetrol` a 6%, derivado do token petróleo vd, combinando com o hover do tema escuro (`vdPetrolLight`). Sem mudança de layout, estrutura, opção, chave ou FFI.
- Commit: `a79ef7f`. Nenhum build disparado (só segunda 21/12).
- Conferir no build de segunda: passar o mouse por itens de menu, linhas e botões no tema claro e ver a tinta petróleo bem sutil, igual em tudo.


## Ciclo horário — 19/12/2026 13:02 (rodada funcional)

- Pesquisa: RustDesk upstream 1.5.x (starstruk.ai, notas da linha 1.5) segue investindo em conveniências de um toque no cliente (atalhos, botão de console no catálogo de endereços); AnyDesk/TeamViewer reduzem ida e volta com área de transferência no centro do fluxo (gitnux.org, comparativo 2026). Ideia aplicada: quem recebe um ID por mensagem cola com um toque, sem caçar o Ctrl+V.
- Mudança: `flutter/lib/desktop/pages/connection_page.dart` — o campo de ID remoto do cartão Nova conexão ganhou botão Colar (`Icons.content_paste`, tooltip "Paste"/"Colar", chave que já existia nas traduções). Ele lê a área de transferência, reaproveita o formatador de ID existente (que remove os espaços de agrupamento) e mostra o aviso já existente quando a área está vazia. Nenhuma opção, chave ou FFI removida; sem backend novo.
- Commit: `6415579`. Nenhum build disparado (só segunda 21/12).
- Conferir no build de segunda: copiar um ID, tocar em Colar no cartão Nova conexão e ver o ID formatado no campo, pronto pra conectar.

## Ciclo horario - 19/12/2026 13:12 - rodada (c) admin/assistente

- Pesquisa: RustDesk Server OSS x Pro (noded.cloud; techpresso.co, dez/2026): o servidor open source nao tem contas, console web, lista central nem auditoria; isso so existe no Server Pro pago ou em backend proprio.
- Mudanca: novo `branding/INVESTIGACAO-CONTAS.md` com as 4 opcoes (sem contas, Server Pro, fork de servidor com console, backend proprio tipo Supabase), pros e contras e recomendacao de manter sem contas ate a VPS. Nenhum backend implementado, nenhuma funcao, opcao, chave ou FFI alterada.
- Build: nenhum disparado (so segunda 21/12).


## Ciclo horário — 19/12/2026 13:22 (rodada recriação)

- Pesquisa: ESPEC-RECRIACAO-04 §8 e §10 (superfícies do hospedeiro e painel dentro da sessão) e painéis de RustDesk que empurram presença ao vivo (RDPanel, github.com/bropines/rdpanel, presença via SSE e log de auditoria). Ideia aplicada: a tela acompanha o log por cursor, só com linhas novas, sem reler o arquivo inteiro.
- Mudança: `recriacao/assistente/vd_assistente_ponte.py` (novo, código original) — ponte com o painel do app: estado em linguagem simples (desligado, incompleto, pronto, executando), log ao vivo por cursor com aviso de recomeço, pedido por texto e por voz já transcrito em pt-BR pelo mesmo caminho do controlador, e parar delegado. Nenhum retorno traz a chave: estado vem da visão segura e o log passa por redação defensiva da chave. README atualizado. Testado localmente antes de subir: 15 verificações passaram (estados, cursor, voz ligada/desligada/idioma, redação da chave e parada).
- Commits: ponte `82649ef`, README `efaff96`. Nenhuma função, opção, chave ou FFI do produto foi alterada; nenhum build disparado.
- Conferir no build de segunda: nada muda na tela nesta rodada; a peça é da recriação e só entra no produto com decisão do Leozera.

## Ciclo horário — 19/12/2026 13:32 (rodada visual)

- Pesquisa: comparativos recentes de AnyDesk, TeamViewer e RustDesk (windowsforum.com e tiptipa.com, dez/2026, teste no Windows 11 e Ubuntu): o TeamViewer foi apontado como o mais polido pela interface limpa e consistente, e o AnyDesk como o mais carregado. Ideia aplicada: manter a linguagem vd consistente em todo estado interativo, inclusive na seleção de texto, que ainda usava o azul padrão.
- Mudança: `flutter/lib/common.dart` — os dois temas ganharam `textSelectionTheme` nos tokens vd: tinta lima na seleção (28% no claro, 32% no escuro), cursor e alça em petróleo no claro e em lima no escuro. Sem layout, estrutura, opção, chave ou FFI alterados.
- Commit: `199f671`. Nenhum build disparado (só segunda 21/12).
- Conferir no build de segunda: selecionar um ID ou um texto num campo e ver a seleção em verde lima da marca, sem o azul padrão.

## Ciclo horário — 19/12/2026 13:42 (rodada funcional)

- Pesquisa: comparativos 2026 de RustDesk, AnyDesk e TeamViewer (rakibulinux.com, dez/2026): o fluxo rápido de suporte é ditado pelo ID — ler, colar e corrigir sem ida e volta. O cartão Nova conexão já tinha Colar; faltava limpar um ID errado com um toque.
- Mudança: `flutter/lib/desktop/pages/connection_page.dart` — campo de ID remoto ganhou botão Limpar (ícone X, tooltip "Limpar" já traduzido) ao lado do Colar, visível só quando há texto, usando `ValueListenableBuilder` no controlador do campo e o novo `_clearRemoteId` que limpa os dois controladores existentes. Sem opção, chave ou FFI alterada; sem backend.
- Commit: `0e865db`. Nenhum build disparado (só segunda 21/12).
- Conferir no build de segunda: digitar ou colar um ID, tocar no X e ver o campo vazio, pronto pra outro ID.

## Ciclo horário — 19/12/2026 13:52 (rodada admin/assistente)

- Pesquisa: comparativos de suporte remoto com IA em 2026 (hertiv.com; teamviewer.com): a ajuda de IA fica dentro do fluxo da sessão e cada passo segue com o prestador no controle. Ideia aplicada: voz é só mais uma entrada do prestador, com conferência antes de executar.
- Mudança: `recriacao/assistente/vd_assistente_voz.py` (novo, código original) — modo de voz apertar pra falar do prestador: escuta só com voz ligada e sessão ativa, transcrição pt-BR vira pedido candidato sem executar, confirmar entrega à ponte pelo mesmo caminho do texto, cancelar/parar descartam, escuta (30 s) e candidato (60 s) expiram sozinhos e transcrição contendo a chave guardada é recusada. README atualizado. Testado localmente antes de subir: 14 verificações passaram. Nenhuma função, opção, chave ou FFI do produto foi alterada; chave segue fora do repo.
- Commits: voz `ccc6f8b`, README `144188b`. Nenhum build disparado (só segunda 21/12).
- Conferir no build de segunda: nada muda na tela nesta rodada; a peça é da recriação e só entra no produto com decisão do Leozera.

## Ciclo horário 19/12/2026 14:02 — rodada (d) recriação: framing da fundação

- Pesquisa: reimplementação do protocolo em Go (dev.to, "I reimplemented the RustDesk wire protocol") e docs de compatibilidade do NeoDesk: framing é cabeçalho variável de 1–4 bytes, 2 bits baixos = tamanho do cabeçalho, fronteiras 0x3f/0x40 em diante.
- Mudança: frente de fundação fechada com `recriacao/fundacao/vd_enquadramento.py` novo e original (enquadrar + LeitorQuadros incremental, teto 2^30-1 recusado na hora). 41 verificações locais, incluindo interoperação byte a byte com o enquadramento do transporte. README da fundação atualizado. Nenhuma função/opção/chave/FFI do produto alterada.
- Build: nenhum disparado (só segunda 21/12).

## Ciclo horário — 19/12/2026 14:12 (rodada visual)

- Pesquisa: comparativos dez/2026 RustDesk/AnyDesk/TeamViewer (tiptipa.com; windowsforum.com): TeamViewer segue apontado como o mais polido pela interface limpa e consistente, e o RustDesk como funcional, mas menos polido. Ideia aplicada: harmonizar mais um elemento genérico do tema com a linguagem vd.
- Mudança: `flutter/lib/common.dart` — `dividerColor` nos dois temas com tokens vd (`vdBorder` no claro, `vdPetrolLight` no escuro), no lugar do cinza padrão, combinando com bordas de diálogos e campos. Sem layout, opção, chave ou FFI alterados.
- Commits: código `e356b0e`. Nenhum build disparado (só segunda 21/12).
- Conferir no build de segunda: divisores de listas, menus e diálogos na cor vd nos dois temas, sem mudança de posição ou tamanho.

## Ciclo horário — 19/12/2026 14:22 (rodada funcional)

- Pesquisa: guias de suporte remoto 2026 (androidexperto.com; thetest.com): o fluxo de suporte começa com a pessoa lendo e copiando o próprio ID pra passar pro técnico; AnyDesk e TeamViewer mostram esse ID em destaque na tela principal.
- Mudança: `flutter/lib/desktop/pages/desktop_home_page.dart` — o ID próprio na tela inicial ganhou botão visível de copiar (ícone, tooltip "Copy to clipboard") ao lado do número, usando o `onCopyId` existente (clipboard + toast, com aviso de ID inválido se vazio). O duplo clique que já copiava segue funcionando. Sem opção, chave ou FFI alterados, sem backend.
- Commits: código `d2cede2`. Nenhum build disparado (só segunda 21/12).
- Conferir no build de segunda: tocar no ícone ao lado do ID próprio copia o número e mostra o aviso, e o duplo clique no número continua copiando.

## Ciclo horário — 19/12/2026 14:32 (rodada admin/assistente)

- Pesquisa: TeamViewer AI / Tia (teamviewer.com e community.teamviewer.com, 2026): os recursos de IA são conferidos nas Admin Settings antes da sessão, com o prestador no controle; e guias de verificação de integração (promptql.io): conferir conexão e credencial com a menor chamada possível antes de depender dela. Ideia aplicada: o painel ganha um "testar" que separa falta de modelo, falta de chave e recusa do provedor, em vez de falhar só na hora do pedido.
- Mudança: `recriacao/assistente/vd_assistente_teste.py` (novo, código original) — teste de conexão do assistente: checagem local de modelo (fornecedor:modelo) e chave guardada (só mascarada no resultado), e sondagem injetável do provedor que classifica 2xx, 401/403, 404, 429, 5xx, timeout e falta de rede em linguagem simples; exceções da sondagem nunca são reembaladas, pra chave não vazar em texto de erro. README atualizado. Testado localmente antes de subir: 16 verificações passaram. Nenhuma função, opção, chave ou FFI do produto foi alterada; nenhum backend; servidor e chave embutidos intocados.
- Commits: teste `252948e`, README `495b9b9`. Nenhum build disparado (só segunda 21/12).
- Conferir no build de segunda: nada muda na tela nesta rodada; a peça é da recriação e só entra no produto com decisão do Leozera.

## Ciclo horário — 19/12/2026 14:42 (rodada recriação)

- Pesquisa: correções recentes do RustDesk upstream (dez/2026, espelho em git.ironwoodcomputing.com): tecla segurada por um controlador ficava presa no host quando a conexão caía ou a permissão de teclado era desligada, só soltando no vigia de 360 s. Ideia aplicada: soltar na hora nesses dois eventos, sem esperar o vigia.
- Mudança: frente "captura de tela e injeção de entrada" fechada com `recriacao/captura/vd_injecao.py` (novo, código original da ESPEC-03 §4) — serviço de entrada com permissão (somente ver/teclado), sincronia de modificadores e travas antes de injetar, vigia de teclas presas, soltar tudo no fim da sessão, na queda e ao desligar a permissão, mouse relativo por conexão e conversão de coordenadas remoto→host — e `vd_injecao_windows.py`, backend Windows via SendInput com estado real de tecla/trava. README atualizado. Testado localmente antes de subir: 40 verificações passaram. Nenhuma função, opção, chave ou FFI do produto foi alterada.
- Commits: injeção `850c6c1`, backend Windows `bfa8577`, README `f0a8367`. Nenhum build disparado (só segunda 21/12).
- Conferir no build de segunda: nada muda na tela nesta rodada; a peça é da recriação e só entra no produto com decisão do Leozera.

## Ciclo horário — 19/12/2026 14:52 (rodada visual)

- Pesquisa: comparativos dez/2026 RustDesk/AnyDesk/TeamViewer (tiptipa.com; windowsforum.com): TeamViewer segue o mais polido pela interface limpa e consistente; AnyDesk, o mais carregado. Ideia aplicada: harmonizar mais um elemento genérico do tema com a linguagem vd.
- Mudança: `flutter/lib/common.dart` — barra de rolagem do tema claro agora usa tokens vd (`vdPetrol` ao arrastar, texto vd com opacidade no hover e no repouso), no lugar da rampa cinza, combinando com a barra do tema escuro. Sem layout, opção, chave ou FFI alterados.
- Commits: código `762259d`. Nenhum build disparado (só segunda 21/12).
- Conferir no build de segunda: barra de rolagem clara em tons vd ao passar o mouse e ao arrastar, sem mudança de tamanho ou posição.

## Ciclo horário — 19/12/2026 15:02 (rodada funcional)

- Pesquisa: comparativos dez/2026 de RustDesk/AnyDesk/TeamViewer (tiptipa.com; git-homed.org): o fluxo de suporte é centrado em passar ID e senha pro técnico sem ida e volta. Ideia aplicada: a senha temporária merece o mesmo botão visível de copiar que o ID já tem.
- Mudança: `flutter/lib/desktop/pages/desktop_home_page.dart` — cartão do aparelho ganhou botão visível de copiar a senha temporária (ícone de copiar, tooltip "Copy to clipboard"), ao lado do botão de mostrar/ocultar, visível só quando a senha de uso único está ativa (`showOneTime`), usando a área de transferência e o aviso "Copied" que já existiam. O duplo clique que já copiava segue funcionando. Nenhuma opção, chave ou FFI alterada, sem backend.
- Commits: código `c290b20`. Nenhum build disparado (só segunda 21/12).
- Conferir no build de segunda: ao lado da senha temporária, o ícone de copiar aparece e um toque copia a senha com o aviso "Copied".

## Ciclo horário — 19/12/2026 15:12 (rodada admin/assistente)

- Pesquisa: TeamViewer Support Collector (teamviewer.com, base de suporte): o suporte coleta um pacote de diagnóstico do aparelho pra entender a falha sem pedir credencial. Ideia aplicada: o painel do assistente ganha um pacote de diagnóstico seguro, local.
- Mudança: novo `recriacao/assistente/vd_assistente_diagnostico.py` (original, da ESPEC-04) — junta visão segura, prontidão, avisos e últimas linhas do log num pacote local sem rede; a chave só entra mascarada e qualquer linha de log com a chave sai redigida; `salvar()` grava `assistente-diagnostico.json` no diretório de dados do usuário, fora do repo. Testado localmente: 12 verificações passaram. Nenhuma função, opção, chave ou FFI do produto alterada; nenhum backend; servidor e chave embutidos intocados.
- Commits: diagnóstico `9890cb1`, README `8c53581`. Nenhum build disparado (só segunda 21/12).
- Conferir depois: a tela do painel chamar o `salvar()` do diagnóstico e anexar o arquivo gerado ao chamado de suporte.

## Ciclo horário 19/12/2026 15:22 — rodada (d) recriação: servidor de sessão

- Pesquisa: DeepWiki, ciclo de vida de conexão do RustDesk (sessões e permissões no host) e ESPEC-01 §3.2/§5, ESPEC-02 §5.2, ESPEC-03 §3/§7/§8.
- Mudança: novo `recriacao/servidor/vd_servidor_sessao.py`, código original da recriação: máquina de estados da conexão atendida, autenticação por sal e desafio sem trafegar a senha, freio de tentativas, aprovação local opcional, negociação de codec com queda pra VP9, permissões efetivas e somente-ver, serviços por conexão e distribuição de quadros por monitor, lista pro gerenciador de conexões sem segredos. 27 verificações locais passaram. README do servidor atualizado. Nenhuma função, opção, chave ou FFI do produto alterada; nenhum build disparado.

## Ciclo horário — 19/12/2026 15:32 (rodada visual)

- Pesquisa: comparativos dez/2026 RustDesk/AnyDesk/TeamViewer (tiptipa.com; windowsforum.com): TeamViewer segue o mais polido pela interface limpa e consistente; AnyDesk, o mais carregado. Ideia aplicada: harmonizar mais um elemento genérico do tema com a linguagem vd.
- Mudança: `flutter/lib/common.dart` — `hintColor` nos dois temas com tokens vd (`vdTextSecondary` no claro, no lugar do cinza 0xFFAAAAAA; `vdTextOnDark` a 45% no escuro, que nem definia a cor), combinando com os textos secundários. Sem layout, opção, chave ou FFI alterados.
- Commits: código `fb9c3b1`. Nenhum build disparado (só segunda 21/12).
- Conferir no build de segunda: textos de dica dos campos em tom vd nos dois temas, sem mudança de posição ou tamanho.

## Ciclo horário — 19/12/2026 15:42 (rodada funcional)

- Pesquisa: comparativos dez/2026 RustDesk/AnyDesk/TeamViewer (tiptipa.com; git-homed.org): fluxo de suporte centrado em passar ID e senha sem ida e volta, com área de transferência no centro do fluxo.
- Mudança: `flutter/lib/desktop/pages/desktop_home_page.dart` — painel antigo da senha temporária ganhou o mesmo botão visível de copiar que o cartão novo já tinha (ícone copy_outlined, tooltip "Copy to clipboard"), só com `showOneTime` ativo, usando Clipboard + toast "Copied" existentes; o duplo clique que já copiava segue. Zero perdas: nenhuma opção, chave ou FFI alterada, sem backend.
- Commits: código `e79c71e`. Nenhum build disparado (só segunda 21/12).
- Conferir no build de segunda: no painel antigo, ao lado da senha temporária, o ícone de copiar copia a senha com o aviso "Copied".

## Ciclo horário — 19/12/2026 15:52 (rodada admin/assistente)

- Pesquisa: TeamViewer Portable / exportar ajustes (teamviewer.com) e AnyDesk, backup de ID e configurações (support.anydesk.com): levar as configurações de uma máquina pra outra é função básica, feita por arquivo exportado ou pela pasta de configuração. Ideia aplicada: o painel do assistente ganha exportar/importar das preferências, sem levar a chave junto.
- Mudança: novo `recriacao/assistente/vd_assistente_perfil.py` (original, da ESPEC-04) — exportar só leva as preferências e a marca de que havia chave na origem (a chave crua nunca entra e vazamento aborta a exportação); importar valida tudo pela configuração, recusa arquivo com qualquer campo de segredo em qualquer nível ou campo desconhecido, e nunca apaga nem troca a chave guardada na máquina de destino. Testado localmente: 14 verificações passaram. README atualizado. Nenhuma função, opção, chave ou FFI do produto alterada; nenhum backend.
- Commits: perfil `af4c9a6`, README `0de1a43`. Nenhum build disparado (só segunda 21/12).
- Conferir depois: a tela do painel chamar o `salvar()` e o `importar_arquivo()` nos botões de exportar e importar.

## Ciclo horário 19/12/2026 16:02 — rodada (d) recriação: cliente de sessão

- Pesquisa: reimplementação do protocolo RustDesk em Go (dev.to, rdcli: login por desafio e prova de senha) e ESPEC-01 §3.1/§5, ESPEC-02 §5.2, ESPEC-03 §3/§7/§8.
- Mudança: novo `recriacao/cliente/vd_cliente_sessao.py`, código original da recriação: contraparte do servidor de sessão — máquina de estados do controlador, prova por sal e desafio sem trafegar a senha, espera de aprovação, codec conferido contra o que decodifica, permissões efetivas respeitadas no próprio cliente, serviços assinados, quadro só do monitor atual, test_delay com atraso medido e troca de monitor validada. 24 verificações locais passaram falando com o servidor recriado. README do cliente criado. Nenhuma função, opção, chave ou FFI do produto alterada; nenhum build disparado.

## Ciclo horário — 19/12/2026 16:12 (rodada visual)

- Pesquisa: comparativos dez/2026 RustDesk/AnyDesk/TeamViewer (tiptipa.com; windowsforum.com): TeamViewer segue o mais polido pela interface limpa e consistente; AnyDesk, o mais carregado. Ideia aplicada: harmonizar mais um elemento genérico do tema com a linguagem vd.
- Mudança: `flutter/lib/common.dart` — `disabledColor` nos dois temas com tokens vd (`vdTextSecondary` a 38% no claro; `vdTextOnDark` a 38% no escuro, que nem definia a cor), no lugar do cinza padrão de controles desativados. Sem layout, opção, chave ou FFI alterados.
- Commits: código `9ccfc78`. Nenhum build disparado (só segunda 21/12).
- Conferir no build de segunda: botões e controles desativados em tom vd suave nos dois temas, sem mudança de posição ou tamanho.

## Ciclo horário 19/12/2026 16:22 — rodada (b) funcional: limpar a busca de aparelhos

- Pesquisa: comparativos dez/2026 RustDesk/AnyDesk/TeamViewer (rakibulinux.com; mahapps.com): fluxo de suporte centrado no aparelho, achar e conectar sem ida e volta.
- Mudança: `flutter/lib/desktop/pages/desktop_home_page.dart` — campo de busca de aparelhos (`_buildVdPeerSearchField`) ganhou botão Limpar (X, tooltip "Clear" já traduzido "Limpar"), visível só com texto, via ValueListenableBuilder no controlador existente; limpar esvazia o controlador e o filtro `peerSearchText`. Zero perdas: nenhuma opção/chave/FFI alterada, sem backend.
- Commits: código `6344d39`. Nenhum build disparado (só segunda 21/12).
- Conferir no build de segunda: digitar na busca, tocar no X e ver a lista voltar completa na hora.

## Ciclo horário — 19/12/2026 16:32 (rodada admin/assistente)

- Pesquisa: comparativos 2026 de suporte remoto (axiobench.com; micronuage.ca): TeamViewer e AnyDesk se destacam pelo registro de auditoria das sessões, que permite revisar o que aconteceu depois do atendimento. Ideia aplicada: o assistente ganha histórico local próprio de ações.
- Mudança: novo `recriacao/assistente/vd_assistente_historico.py` (original, da ESPEC-04) — registra pedido, confirmação, parada, teste, voz e erro em linhas JSON no diretório de dados do usuário, fora do repo, com a chave trocada pela máscara antes de gravar; listar com filtro por tipo, resumo com totais e limpar. Testado localmente: 18 verificações passaram. README atualizado. Nenhuma função, opção, chave ou FFI do produto alterada; nenhum backend.
- Commits: histórico `4daac95`, README `105e4d7`. Nenhum build disparado (só segunda 21/12).
- Conferir depois: a tela do painel chamar o `registrar()` nos pontos de pedido, confirmação e parada e mostrar o `listar()`.

## Ciclo horário — 19/12/2026 16:42 (rodada recriação)

- Pesquisa: arquitetura do RustDesk (stackitfast.com; instagit.com): núcleo Rust + interface Flutter ligados por flutter_rust_bridge, com a fronteira em src/flutter_ffi.rs e os models no Dart. Ideia aplicada: a fronteira recriada se organiza por inventário de grupos, não por chamadas soltas.
- Mudança: novo `recriacao/ponte/vd_ponte_ffi.py` (original, da ESPEC-01 §6) — ponte FFI recriada: inventário main/session/cm/util como lista de verificação, backend injetável, sessões por identificador opaco que falha fechado ao fechar, chamadas síncronas/assíncronas marcadas com resultado por tarefa, eventos do núcleo por fila com cursor e auditoria com valores sensíveis mascarados. Testado localmente: 18 verificações passaram. README do módulo criado. Nenhuma função, opção, chave ou FFI do produto alterada.
- Commits: ver LOG do ciclo. Nenhum build disparado (só segunda 21/12).
- Conferir depois: ligar o backend real (cliente/servidor recriados) atrás do inventário, grupo por grupo.

## Ciclo horário — 19/12/2026 16:52 (rodada visual)

- Pesquisa: comparativos dez/2026 RustDesk/AnyDesk/TeamViewer (tiptipa.com; windowsforum.com): TeamViewer segue o mais polido pela interface limpa e consistente; AnyDesk, o mais carregado. Ideia aplicada: harmonizar mais um elemento genérico do tema com a linguagem vd.
- Mudança: `flutter/lib/common.dart` — `tooltipTheme()` ganhou fundo em petróleo profundo vd, cantos de 8 e texto claro vd de 12, no lugar do cinza padrão dos tooltips. Sem layout, opção, chave ou FFI alterados.
- Commits: código `228d724`. Nenhum build disparado (só segunda 21/12).
- Conferir no build de segunda: passar o mouse nos botões com dica e ver o tooltip petróleo com texto claro nos dois temas.

## Ciclo horário — 19/12/2026 17:02 (rodada funcional)

- Pesquisa: comparativos dez/2026 de acesso remoto (softpicker.com; rakibulinux.com): o fluxo de suporte vive de ler e passar ID e senha sem exposição desnecessária. Ideia aplicada: a senha temporária não precisa ficar visível o tempo todo em todos os painéis.
- Mudança: `flutter/lib/desktop/pages/desktop_home_page.dart` — o painel antigo da senha temporária (`buildPasswordBoard2`), que mostrava a senha sempre aberta, ganhou o mesmo mostrar/ocultar que o cartão novo já tinha: campo nasce oculto (`obscureText`) e um botão de olho ao lado de copiar alterna a exibição, só com `showOneTime` ativo. Copiar e duplo clique seguem iguais. Zero perdas: nenhuma opção, chave ou FFI alterada, sem backend.
- Commits: código `be49194`. Nenhum build disparado (só segunda 21/12).
- Conferir no build de segunda: no painel antigo, a senha temporária nasce escondida, o olho mostra e esconde, e copiar segue funcionando.

## 19/12/2026 17:12 — ciclo horário, rodada (c) admin/assistente: catálogo de fornecedores

- Pesquisa: painéis de assistente de IA de suporte (MikroWizard, docs de dez/2026; HostKit): escolher fornecedor primeiro e modelo a partir dele, em vez de digitar o formato livre, com chave que nunca volta pra tela. Ideia aplicada: catálogo local de fornecedores, sem fixar nome de modelo no código.
- Mudança: novo `recriacao/assistente/vd_assistente_modelos.py` (original, da ESPEC-04) — lista de fornecedores conhecidos pro painel (OpenAI, Anthropic, Google, OpenRouter, Ollama local e serviço personalizado), análise de fornecedor:modelo com avisos simples (personalizado é aviso, nunca bloqueio), montagem normalizada do texto e conferência cruzada com a chave guardada. Testado localmente: 15 verificações passaram. Nenhuma função, opção, chave ou FFI do produto alterada; nenhum backend; servidor e chave embutidos intocados.
- Commits: catálogo `290f762`, README `4e9727c`. Nenhum build disparado (só segunda 21/12).
- Conferir depois: a tela do painel montar a escolha de fornecedor a partir do catálogo e mostrar os avisos.

## Ciclo horário 19/12/2026 17:22 — rodada (d) recriação, interface passo 2

- Novo `recriacao/interface/lib/vd_moldura.dart` (original, da ESPEC-05 §7 passo 2): moldura do app com sidebar compartilhada, cabeçalho com breadcrumb/título/status, barra de abas de janela com regra de fechar aba, página de abas de peers (5 abas) e modo somente entrada. Exportado em `vd_interface.dart`. 8 verificações locais da lógica pura passaram; delimitadores balanceados. Nenhuma função/opção/chave/FFI do produto alterada; nenhum build disparado.

## Ciclo horário — 19/12/2026 17:32 (rodada visual)

- Pesquisa: comparativos dez/2026 RustDesk/AnyDesk/TeamViewer (tiptipa.com; windowsforum.com): TeamViewer o mais polido pela interface limpa e consistente; AnyDesk o mais carregado.
- Mudança: `flutter/lib/common.dart` — `shadowColor` nos dois temas com tons vd (`vdPetrol` a 18% no claro, `vdPetrolDeep` a 55% no escuro), no lugar do preto padrão das sombras. Sem layout, opção, chave ou FFI alterados.
- Commits: código `d4b2578`. Nenhum build disparado (só segunda 21/12).
- Conferir no build de segunda: diálogos e superfícies elevadas com sombra em tom petróleo, suave nos dois temas.

## Ciclo horário — 19/12/2026 17:42 (rodada funcional)

- Pesquisa: comparativos dez/2026 de acesso remoto (rakibulinux.com; exedepot.com): AnyDesk elogiado pelo fluxo rápido de suporte, ler o número e aceitar; conferir a senha antes de confirmar é parte desse fluxo sem ida e volta.
- Mudança: `flutter/lib/desktop/pages/desktop_home_page.dart` — diálogo Definir senha (senha permanente) ganhou mostrar/ocultar: os campos Senha e Confirmação nasciam sempre ocultos e sem o olho que o resto do app já tem; agora um botão de olho no campo Senha alterna os dois campos juntos (`vdSetPassVisible`). Regras de senha, confirmação e gravação seguem iguais. Zero perdas: nenhuma opção/chave/FFI alterada, sem backend.
- Commits: código `11a0af1`. Nenhum build disparado (só segunda 21/12).
- Conferir no build de segunda: abrir Definir senha, tocar no olho e conferir que os dois campos mostram e ocultam juntos.

## Ciclo horário — 19/12/2026 17:52 (rodada admin/assistente)

- Pesquisa: datasheet de segurança do TeamViewer AI (media.teamviewer.com): a IA fica sob controle de quem administra, com políticas que definem fronteiras de uso e ações auditáveis. Ideia aplicada: o assistente ganha tetos de uso definidos localmente pelo prestador.
- Mudança: novo `recriacao/assistente/vd_assistente_limites.py` (original, da ESPEC-04) — limites de uso do painel: teto de pedidos por dia e por sessão no diretório de dados do usuário, fora do repo (0 = sem limite), contagem que vira sozinha quando o dia muda, recusa sem contar quando passa do teto e motivo em linguagem simples; o módulo nem lê a chave de API. Testado localmente: 15 verificações passaram. README atualizado. Nenhuma função, opção, chave ou FFI do produto alterada; nenhum backend.
- Commits: limites `0966ca5`, README `6d6902e`. Nenhum build disparado (só segunda 21/12).
- Conferir depois: a tela do painel editar os tetos, chamar o `registrar_pedido()` antes de cada pedido e mostrar o motivo da recusa.


## Ciclo horário 19/12/2026 18:02 — rodada (d) recriação, interface passo 3 (home)
- Pesquisa: comparativos dez/2026 de acesso remoto (rakibulinux.com; exedepot.com): a home é centrada no ID — ler o próprio ID/senha e digitar o ID remoto sem ida e volta.
- Mudança: novo `recriacao/interface/lib/vd_home.dart` (original, da ESPEC-05 §3.1): Nova conexão em petróleo, Seu dispositivo, recentes com busca e lista/tabela, ajuda contextual, banner de instalação e modo somente entrada. Regras puras testadas localmente: 15 verificações passaram, delimitadores balanceados. Nenhuma função/opção/chave/FFI do produto alterada.
- Commits: home 7cf74bd, export 8c52e81, README (ver log do ciclo).
- Build: nenhum disparado (só segunda 21/12).

## Ciclo horário 19/12/2026 18:12 — rodada (a) visual
- Pesquisa: comparativos dez/2026 RustDesk/AnyDesk/TeamViewer (tiptipa.com; windowsforum.com; rain-city.tech): TeamViewer o mais polido pela interface limpa e consistente; RustDesk funcional, mas menos polido.
- Mudança: `flutter/lib/common.dart` — `progressIndicatorTheme` nos dois temas com tokens vd (girador em petróleo e trilho em vdBorder no claro; girador em lima e trilho em petróleo claro no escuro), no lugar do tom antigo herdado. Sem layout, opção, chave ou FFI alterados.
- Commits: código 9d5c015. Nenhum build disparado (só segunda 21/12).
- Conferir no build de segunda: telas de carregamento com o girador em petróleo no claro e em lima no escuro.
## Ciclo horário 19/12/2026 18:22 — rodada (b) funcional
- Pesquisa: comparativos dez/2026 RustDesk/AnyDesk/TeamViewer (tiptipa.com; windowsforum.com): fluxo centrado em copiar e colar texto/ID entre aparelhos, sem ida e volta.
- Mudança: `flutter/lib/common/widgets/peer_tab_page.dart` — barra Buscar ID das abas de aparelhos ganhou botão Colar (content_paste, tooltip "Paste" já traduzido "Colar"): lê a área de transferência, remove os espaços de agrupamento do ID, preenche a busca e atualiza o filtro existente; área vazia usa o aviso existente. O botão Fechar que limpa e fecha segue igual. Zero perdas: nenhuma opção/chave/FFI alterada, sem backend.
- Commits: código 1ccf43b. Nenhum build disparado (só segunda 21/12).
- Conferir no build de segunda: abrir a busca numa aba, colar um ID copiado e ver o aparelho filtrado na hora.

## Ciclo horário 19/12/2026 18:32 — rodada (c) admin/assistente
- Pesquisa: TeamViewer Session Insights (teamviewer.com): resumo curto de cada sessão de suporte pra revisão depois, com os passos do agente de IA registrados e exportáveis.
- Mudança: novo `recriacao/assistente/vd_assistente_resumo.py` (original, da ESPEC-04) — resumo de sessão do assistente a partir do histórico local: período, totais por tipo e últimas ações em texto simples em português pra colar no chamado; chave só mascarada e detalhe com a chave redigido; salvar grava `assistente-resumo.txt` no diretório de dados do usuário, fora do repo. Testado localmente: 14 verificações passaram. README atualizado. Nenhuma função/opção/chave/FFI do produto alterada; nenhum backend.
- Commits: resumo cc6d79e, README 51abf42. Nenhum build disparado (só segunda 21/12).
- Conferir depois: a tela chamar o texto()/salvar() no fim do atendimento e mostrar o resumo ao prestador.

## Ciclo horário 19/12/2026 18:42 — rodada (d) recriação, interface passo 4 (diálogos)
- Pesquisa: comparativos 2026 de acesso remoto (opensourcepicks.com; deskin.io): conexão por ID e senha com 2FA TOTP, dispositivos confiáveis e Conectar só quando a credencial está pronta.
- Mudança: novo `recriacao/interface/lib/vd_dialogos.dart` (original, da ESPEC-05 §3.2/§3.3/§3.6): modal de senha com variantes, 2FA, senha incorreta, login de conta com OIDC e código de verificação, e sair. Regras puras testadas localmente: 15 verificações passaram, delimitadores balanceados. Nenhuma função/opção/chave/FFI do produto alterada.
- Commits: diálogos 7027329, export c158f33, README 62cddbf. Nenhum build disparado (só segunda 21/12).
- Conferir depois: ligar os diálogos às telas reais, decisão do Leozera como toda troca de módulo recriado.

## Ciclo horário 19/12/2026 18:52 — rodada (a) visual
- Pesquisa: comparativos dez/2026 RustDesk/AnyDesk/TeamViewer (tiptipa.com; windowsforum.com; xda-developers.com): TeamViewer o mais polido pela interface limpa e consistente; AnyDesk o mais carregado.
- Mudança: `flutter/lib/common.dart` — `snackBarTheme` nos dois temas com tokens vd (fundo petróleo profundo e texto claro com ação lima no claro; fundo petróleo claro no escuro), cantos de 12, no lugar do cinza escuro padrão dos avisos rápidos. Sem layout, opção, chave ou FFI alterados.
- Commits: código a572dea. Nenhum build disparado (só segunda 21/12).
- Conferir no build de segunda: avisos rápidos (copiado, erros curtos) em petróleo com texto claro e ação lima nos dois temas.

## Ciclo horário 19/12/2026 19:02 — rodada (b) funcional
- Pesquisa: guias de acesso remoto 2026 (tecxskill.com): fluxo de suporte é ID + senha recebidos por mensagem; colar a senha evita digitar caractere por caractere e errar.
- Mudança: `flutter/lib/common/widgets/dialog.dart` — `PasswordWidget` (campo de senha compartilhado dos diálogos de conexão) ganhou botão Colar (content_paste, tooltip "Paste") ao lado do olho de mostrar/ocultar: lê a área de transferência, usa o aviso existente de área vazia, posiciona o cursor no fim e devolve o foco ao campo. Olho, regras e gravação intactos. Zero perdas: nenhuma opção/chave/FFI alterada, sem backend.
- Commits: código efd17f2. Nenhum build disparado (só segunda 21/12).
- Conferir no build de segunda: colar a senha no diálogo de senha da conexão e conectar normalmente.

## Ciclo 19/12/2026 19:12 — rodada (c) admin/assistente: prontidão sem segredos

Novo `recriacao/assistente/vd_assistente_prontidao.py` (original, da ESPEC-04 §7/§8): avalia ligado, modelo no formato fornecedor:modelo, chave presente (só sim/não), modo, voz e escopo; problemas e avisos em linguagem simples; `salvar()` grava `assistente-prontidao.json` no diretório de dados do usuário, fora do repo, e recusa se a chave aparecer; `carregar()` recusa arquivo com campo de segredo. Fonte: comparativos 2026 de assistência remota (expertinsights.com; teamviewer.com) e ESPEC-04. Testado localmente: 12 verificações passaram. Nenhuma função/opção/chave/FFI do produto alterada; nenhum backend; nenhum build disparado.

## Ciclo horário — 19/12/2026 19:22 — rodada (d) recriação, interface passo 5

- Pesquisa: documentação de configurações avançadas do RustDesk (rustdesk.com/docs, access-mode custom/full/view e chaves de permissão) e categorias de configurações do AnyDesk (support.anydesk.com): configurações agrupadas por categoria, perfis de permissão forçando os switches.
- Mudança: novo `recriacao/interface/lib/vd_configuracoes.dart` (original, da ESPEC-05 §3.5) — página de configurações com as 7 abas na ordem Geral, Segurança, Rede, Exibição, Conta, Impressora e Sobre (sublinhado lima, Impressora só no Windows), card largo com trava de cadeado em Segurança e Rede, grade das 13 permissões com perfis Personalizado/Acesso total/Compartilhar tela (switches forçados fora do personalizado), cartões de tema, slider de trackpad com porcentagem, conteúdo de Conta com o estado real (servidor open source sem contas) e Sobre com impressão digital mascarada e a atribuição Baseado no RustDesk. Regras puras testadas localmente: 21 verificações passaram, delimitadores balanceados. Export atualizado. Nenhuma função/opção/chave/FFI do produto alterada; nenhum servidor, porta ou protocolo mudado.
- Commits: configurações 29bb43bc963540fef66c75ba61859d8828c635c9, export e67e3c90fe04853fac94d503804f89ba21b952ae.
- Build: nenhum disparado (só segunda 21/12).

## Ciclo horário — 19/12/2026 19:32 — rodada (a) visual

- Pesquisa: comparativos dez/2026 RustDesk/AnyDesk/TeamViewer (tiptipa.com; windowsforum.com): TeamViewer o mais polido pela interface limpa e consistente; AnyDesk o mais carregado.
- Mudança: `flutter/lib/common.dart` — `unselectedWidgetColor` nos dois temas com tokens vd (`vdTextSecondary` a 55% no claro; `vdTextOnDark` a 55% no escuro), no lugar do cinza padrão de caixas e botões de opção não marcados. Sem layout, opção, chave ou FFI alterados. Delimitadores balanceados conferidos.
- Commit: 88714e29d1e25af484e5ee0ca894b5fc8031ead5.
- Build: nenhum disparado (só segunda 21/12).

## Ciclo horário — 19/12/2026 19:42 — rodada (b) funcional

- Pesquisa: guias e comparativos 2026 de acesso remoto (tecxskill.com; exedepot.com; rakibulinux.com): fluxo de suporte centrado no ID — quem recebe o ID por mensagem cola direto onde vai usar, sem digitar.
- Mudança: `flutter/lib/desktop/pages/desktop_home_page.dart` — campo de busca de aparelhos da home (`_buildVdPeerSearchField`) ganhou botão Colar (content_paste, tooltip "Paste") visível com o campo vazio, no lugar do espaço vazio que ficava ali: lê a área de transferência, remove os espaços de agrupamento do ID, preenche a busca e atualiza o filtro existente (`peerSearchText`); área vazia usa o aviso existente de área de transferência vazia. Com texto, o botão Limpar que já existia segue igual. Zero perdas: nenhuma opção/chave/FFI alterada, sem backend.
- Commit: b0576678cbbf706c65237a72602c19085eb26b14.
- Build: nenhum disparado (só segunda 21/12).

## Ciclo horário — 19/12/2026 19:52 — rodada (c) admin/assistente

- Pesquisa: TeamViewer Intelligence/CoPilot (teamviewer.com): assistente dentro da sessão parte de tarefas comuns já prontas, como abrir o gerenciador de tarefas e puxar logs do sistema, em vez de digitar o pedido do zero.
- Mudança: novo `recriacao/assistente/vd_assistente_atalhos.py` (original, da ESPEC-04) — atalhos de pedido do painel: 8 tarefas de fábrica de consulta e diagnóstico (reiniciar serviço marcado com requer confirmação), atalhos próprios do prestador no diretório de dados do usuário fora do repo, `montar()` que só devolve o texto pro caminho normal da ponte sem executar nada, recusando variável faltando, valor desconhecido, valor com chaves ou com a chave de API. Testado localmente: 16 verificações passaram. README atualizado. Nenhuma função/opção/chave/FFI do produto alterada; nenhum backend; servidor e chave embutidos intocados.
- Build: nenhum disparado (só segunda 21/12).

## Ciclo horário — 19/12/2026 20:02 — rodada (d) recriação

- Pesquisa: AnyDesk session settings (somehelpwith.com, espelho da KB): barra da sessão reúne monitores, chat, ações, gravação e permissões, com troca pro monitor da janela em foco.
- Mudança: novo `recriacao/interface/lib/vd_sessao.dart` (original, da ESPEC-05 §3.7 a §3.10) — janela de sessão com selo que só aparece com dado real, barra flutuante com 10 botões e estado por sessão, menu de ações com 16 itens condicionados e menu de exibição. Testado localmente: delimitadores balanceados e lógica pura conferida. Nenhuma função/opção/chave/FFI do produto alterada.
- Build: nenhum disparado (só segunda 21/12).

## Ciclo horário — 19/12/2026 20:12 — rodada (a) visual

- Pesquisa: comparativos dez/2026 RustDesk/AnyDesk/TeamViewer (tiptipa.com; windowsforum.com): TeamViewer o mais polido pela interface limpa e consistente; AnyDesk o mais carregado.
- Mudança: `flutter/lib/common.dart` — `indicatorColor` nos dois temas com tokens vd (`vdPetrol` no claro, `vdLime` no escuro), no lugar do tom padrão do indicador de abas. Sem layout, opção, chave ou FFI alterados.
- Build: nenhum disparado (só segunda 21/12).

## Ciclo horário — 19/12/2026 20:22 — rodada (b) funcional

- Pesquisa: TeamViewer, senha pessoal de acesso remoto (teamviewer.com, base de suporte): corrigir ou apagar a senha digitada faz parte do fluxo de conexão por ID e senha.
- Mudança: `flutter/lib/common/widgets/dialog.dart` — `PasswordWidget` (campo de senha compartilhado dos diálogos de conexão) ganhou botão Limpar (X, tooltip "Clear"), visível só com texto, via ValueListenableBuilder no controlador existente; limpar esvazia o campo e devolve o foco. Colar e mostrar/ocultar seguem iguais. Zero perdas: nenhuma opção/chave/FFI alterada, sem backend.
- Build: nenhum disparado (só segunda 21/12).

## Ciclo horário — 19/12/2026 20:32 — rodada (c) admin/assistente

- Pesquisa: comparativos 2026 de suporte remoto (itserva.com; hertiv.com): TeamViewer se destaca pela fila de serviço (service queue) pra pedidos que chegam com o canal ocupado, sem perder nenhum.
- Mudança: novo `recriacao/assistente/vd_assistente_fila.py` (original, da ESPEC-04) — fila local de pedidos pendentes do assistente no diretório de dados do usuário, fora do repo: enfileirar por texto, voz ou atalho só guarda e nunca executa, ordem de chegada, prazo que vence sozinho (padrão 15 min, faixa 1 a 120), `proximo()` só espia, `atender_proximo()` retira pra ponte executar pelo caminho normal, cancelar e limpar; pedido com a chave de API é recusado e o texto lido sai com a chave mascarada. Testado localmente: 22 verificações passaram. README atualizado. Nenhuma função/opção/chave/FFI do produto alterada; nenhum backend; servidor e chave embutidos intocados.
- Build: nenhum disparado (só segunda 21/12).

## Ciclo horário — 19/12/2026 20:42 — rodada (d) recriação

- Pesquisa: TeamViewer, controle de acesso de conexões de entrada (teamviewer.com, base de suporte): quem recebe define o tipo de acesso (completo, confirmar tudo, só ver) antes e durante a sessão. Ideia aplicada: aceite e grade de permissões moram no painel de quem recebe, e a chamada de voz não muda o aceite de acesso.
- Mudança: primeiro item não marcado da fila — interface passo 7 (CM). Novo `recriacao/interface/lib/vd_cm.dart` (original, da ESPEC-05 §3.11/§6.2): VdPainelClienteCm com cabeçalho (avatar/inicial, nome, ID com copiar e status/duração), grade de permissões reaproveitando as 13 definições das configurações e editável só quando o núcleo permite, solicitação com Aceitar/Aceitar e elevar e Cancelar (nada conecta antes do aceite), conectado com Chat, Elevar e Desconectar, e chamada de voz no mesmo painel com aceitar/recusar/encerrar separados do aceite de acesso; VdJanelaCm com estado vazio mostrando o próprio ID e o estado do serviço. Regras puras testadas localmente: 12 verificações passaram, delimitadores balanceados. Nenhuma função/opção/chave/FFI do produto alterada.
- Build: nenhum disparado (só segunda 21/12).

## Ciclo 19/12/2026 20:52 — rodada (a) visual
- Pesquisa: comparativos dez/2026 RustDesk/AnyDesk/TeamViewer (tiptipa.com; windowsforum.com): TeamViewer o mais polido pela interface limpa e consistente; AnyDesk o mais carregado.
- Mudança: `flutter/lib/common.dart` — `chipTheme` novo nos dois temas com tokens vd (claro: superfície vd, borda vdBorder, selecionado em petróleo com marca lima; escuro: petróleo claro, selecionado lima), cantos de 8, no lugar do cinza padrão dos chips. Sem layout, opção, chave ou FFI alterados. Delimitadores balanceados conferidos e leitura de volta na master confirmou os 2 blocos.
- Commit: d58b58186d78826d38b0a5f36558844040e6b45e
- Build: nenhum disparado (só segunda 21/12).

## Ciclo 19/12/2026 21:02 — rodada (b) funcional
- Pesquisa: comparativos dez/2026 RustDesk/AnyDesk/TeamViewer (tiptipa.com; windowsforum.com): fluxo de suporte centrado em copiar e colar texto/ID entre aparelhos, com área de transferência no centro do uso.
- Mudança: `flutter/lib/common/widgets/dialog.dart` — campo de código de verificação compartilhado (`DialogVerificationCodeField`, usado por 2FA e código de e-mail) ganhou botão Colar (content_paste, tooltip "Paste"): lê a área de transferência, remove espaços, na variante numérica mantém só dígitos, usa o aviso existente de área vazia e devolve o foco; a validação de tamanho existente segue decidindo se o código está pronto. Zero perdas: nenhuma opção/chave/FFI alterada, sem backend.
- Commit: f8e75278de4efa9f0d0ce7b9c0d664f38f645812
- Build: nenhum disparado (só segunda 21/12).

## Ciclo 19/12/2026 21:12 — rodada (c) admin/assistente
- Pesquisa: limpador de cache do TeamViewer (usekudu.com): apaga logs e cache locais da sessão sem tocar em configurações, conta nem permissões. Ideia aplicada: limpeza local seletiva por categoria, preservando a configuração.
- Mudança: novo `recriacao/assistente/vd_assistente_limpeza.py` (original, da ESPEC-04) — limpeza de dados locais do assistente no diretório de dados do usuário, fora do repo: `inventario()` só mede por categoria (histórico, fila, logs, pacotes salvos, uso) sem ler conteúdo, `apagar()` exige a confirmação exata APAGAR, a chave de API só sai sozinha separada das outras categorias e a configuração comum nunca é apagada. Testado localmente: 21 verificações passaram. README atualizado. Nenhuma função/opção/chave/FFI do produto alterada; nenhum backend; servidor e chave embutidos intocados.
- Build: nenhum disparado (só segunda 21/12).

## Ciclo 19/12/2026 21:22 — rodada (d) recriação
- Pesquisa: TeamViewer (teamviewer.com, company settings e session recording): chat dentro da sessão com registro, e gravação automática de sessões com local definido; ESPEC-05 §3.15/§3.16. Ideia aplicada: chat por sessão com não lidas, e gravação só com permissão e estado real.
- Mudança: primeiro item não marcado da fila — interface passo 8 (chat e gravação). Novo `recriacao/interface/lib/vd_chat.dart` (original, da ESPEC-05 §3.15/§3.16): VdPainelChat/VdBolhaChat por sessão (lados e cores diferentes, campo "Escreva uma mensagem", envio por Enter ou botão só com texto), VdBotaoChat com contador de não lidas que zera ao abrir a conversa, VdBotaoGravar REC com indicador visível e desligado sem permissão, e VdOpcoesGravacao (automáticas de saída/entrada, local pelo núcleo). Testado localmente: 21 verificações da lógica pura passaram, delimitadores balanceados. Nenhuma função/opção/chave/FFI do produto alterada.
- Commit: d7029a63faed9834f5f29db282f1d8dcbd6433e5
- Build: nenhum disparado (só segunda 21/12).

## Ciclo 19/12/2026 21:32 — rodada (a) visual
- Pesquisa: comparativos dez/2026 RustDesk/AnyDesk/TeamViewer (tiptipa.com): TeamViewer o mais polido pela interface limpa e consistente; AnyDesk o mais carregado.
- Mudança: `flutter/lib/common.dart` — `bottomSheetTheme` novo nos dois temas com tokens vd (`vdSurface` no claro, `vdDarkSurface` no escuro, cantos superiores de 18), no lugar da folha padrão. Sem layout, opção, chave ou FFI alterados.
- Commit: 9cbe0d0893eb60362c3e30b459c423c644944925
- Build: nenhum disparado (só segunda 21/12).

## Ciclo 19/12/2026 21:42 — rodada (b) funcional
- Pesquisa: guias e comparativos 2026 de acesso remoto (tecxskill.com; git-homed.org): fluxo de suporte é ID, usuário e senha recebidos por mensagem; colar evita digitar caractere por caractere e errar.
- Mudança: `flutter/lib/common/widgets/dialog.dart` — `DialogTextField` ganhou a opção `showPasteButton` (botão Colar, content_paste, tooltip "Paste", combinando com um suffixIcon existente quando houver) e os dois campos de usuário dos diálogos de conexão (login do sistema e elevação/UAC) nasceram com ela ligada: lê a área de transferência, usa o aviso existente de área vazia, cursor no fim e foco de volta ao campo. Senha e código de verificação seguem com o Colar próprio que já tinham. Zero perdas: nenhuma opção/chave/FFI alterada, sem backend.
- Commit: a873086defb14697125f812dfdd7602972203b45
- Build: nenhum disparado (só segunda 21/12).

## Ciclo 19/12/2026 21:52 — rodada (c) admin/assistente
- Pesquisa: comparativos 2026 de acesso remoto (teamviewer.com; statpit.com): gravação de sessão com trilha de auditoria exportável pra revisão e pro chamado.
- Mudança: novo `recriacao/assistente/vd_assistente_exportacao.py` (original, da ESPEC-04) — exportação de auditoria do assistente: recorte do histórico local por período e por tipo em CSV ou JSON pronto pra anexar ao chamado, chave recusada se aparecer no texto final; `salvar()` grava `assistente-auditoria.csv`/`assistente-auditoria.json` no diretório de dados do usuário, fora do repo. Testado localmente: 16 verificações passaram. README atualizado. Nenhuma função/opção/chave/FFI do produto alterada; nenhum backend.
- Commit: 9e0ce442150569414981ffa7a3b8d35bca0e255a
- Build: nenhum disparado (só segunda 21/12).

## Ciclo 19/12/2026 22:02 — rodada (d) recriação
- Pesquisa: ESPEC-05 §3.12/§3.13 e TeamViewer (teamviewer.com): transferência em dois painéis com fila visível, e câmera/terminal/túnel como janelas próprias com abas. Ideia aplicada: fila que mostra erro no item, sem esconder, e túnel validado antes de nascer.
- Mudança: primeiro item não marcado da fila — interface passo 9 (janelas secundárias). Novo `recriacao/interface/lib/vd_secundarias.dart` (original, da especificação): VdPainelArquivos/VdJanelaArquivos (dois painéis, ordenação com pastas primeiro, seleção múltipla, fila com progresso, velocidade, cancelar e limpar só concluídas), VdJanelaCamera (girar e qualidade), VdJanelaTerminal (várias abas por sessão, admin marcado), VdJanelaTunel (vdValidarTunel com portas de 1 a 65535 e destino obrigatório, lista de ativos) e VdPaginaAtalhos. Testado localmente: 16 verificações da lógica pura passaram, delimitadores balanceados. Nenhuma função/opção/chave/FFI do produto alterada.
- Commit: 5872185e2e58f5d388a05b1d952f121430b36d1c
- Build: nenhum disparado (só segunda 21/12).
## 19/12/2026 22:12 — ciclo horário (a) visual: sliders nos tokens vd
- Pesquisa: comparativos dez/2026 RustDesk/AnyDesk/TeamViewer (tiptipa.com): TeamViewer o mais polido pela interface limpa e consistente; AnyDesk o mais carregado.
- Mudança: `flutter/lib/common.dart` — `sliderTheme` novo nos dois temas com tokens vd (claro: trilho ativo e polegar em petróleo sobre trilho vdBorder, overlay lima a 16% e indicador petróleo profundo; escuro: lima sobre petróleo claro, overlay lima a 20%), no lugar do tom padrão. Sem layout, opção, chave ou FFI alterados.
- Commit: a1cc8b9352e482d7969a3eb71973bbe3f66190d5
- Build: nenhum disparado (só segunda 21/12).

## Ciclo 19/12/2026 22:22 — rodada (b) funcional
- Pesquisa: guias 2026 de acesso remoto (tecxskill.com; git-homed.org): fluxo de suporte é ID, senha e código recebidos por mensagem; corrigir o código colado errado sem redigitar faz parte do fluxo.
- Mudança: `flutter/lib/common/widgets/dialog.dart` — campo de código de verificação compartilhado (`DialogVerificationCodeField`, usado por 2FA e código de e-mail) ganhou botão Limpar (X, tooltip "Clear"), visível só com texto, ao lado do Colar que já tinha: limpa o controlador existente e devolve o foco. Zero perdas: nenhuma opção/chave/FFI alterada, sem backend.
- Commit: 1230d2bfeb9e293c956bb35d4b6341716cd55f66
- Build: nenhum disparado (só segunda 21/12).

## Ciclo 19/12/2026 22:32 — rodada (c) admin/assistente
- Pesquisa: TeamViewer, atualizações de produto (community.teamviewer.com): a Tia ganhou modos de troubleshooting definidos no admin — Advise (só conversa, padrão), Diagnose (leitura sem mexer) e Resolve (age na máquina), com as atividades registradas.
- Mudança: novo `recriacao/assistente/vd_assistente_modos.py` (original, da ESPEC-04) — modos de trabalho do assistente: orientar (só conversa, padrão seguro), diagnosticar (lê a tela sem mexer) e resolver (age pelo caminho normal, com confirmação nas ações sem volta); `pode()` responde por ação com motivo simples, a escolha fica no diretório de dados do usuário fora do repo e o módulo nunca lê a chave. Testado localmente: 17 verificações passaram. README atualizado. Nenhuma função/opção/chave/FFI do produto alterada; nenhum backend.
- Commit: 02562fe419380835c04831b3216443787c095c5d
- Build: nenhum disparado (só segunda 21/12).

## Ciclo horário 19/12/2026 22:42 — recriação interface passo 10 (instalador)

- Novo `recriacao/interface/lib/vd_instalador.dart` (original, da ESPEC-05 §3.14): janela do instalador no tema vd com caminho e Alterar caminho, três opções marcáveis, acordo com link pra licença, Cancelar, Aceitar e Instalar em lima e Executar sem instalar; estados instalando/concluído e modo portátil com funções reduzidas. 13 verificações locais da lógica pura passaram. Nenhuma função/opção/chave/FFI do produto alterada; nenhum build disparado.
- Commits: instalador 7b3cef6, export 179f289, README (este registro vem em seguida).

## Ciclo horário 19/12/2026 22:52 — rodada (a) visual

- Pesquisa: comparativos dez/2026 RustDesk/AnyDesk/TeamViewer (tiptipa.com; windowsforum.com): TeamViewer o mais polido pela interface limpa e consistente; AnyDesk o mais carregado.
- Mudança: `flutter/lib/common.dart` — `cardTheme` novo nos dois temas com tokens vd (`vdSurface` com sombra `vdPetrol` a 18% no claro; `vdDarkSurface` com sombra `vdPetrolDeep` a 55% no escuro), no lugar do tom padrão dos cartões. Sem layout, opção, chave ou FFI alterados.
- Commit: 8ec7ec21cbb4ff137fb7e3034e5cc5c4b6ed4259
- Build: nenhum disparado (só segunda 21/12).

- 19/12/2026 22:57 (correcao do Leozera, fora do ciclo): campo de selecao (ComboBox) agora segue o mesmo fluxo dos inputs, mesmo preenchimento, borda e raio nos temas claro e escuro, menu aberto arredondado igual ao campo, e dropdownMenuTheme novo nos dois temas. Ciclo redirecionado: sem mais botoes de copiar/colar/limpar; foco em consistencia e problemas reais. Commit 083c2dc.

## Ciclo 19/12/2026 23:02 — rodada (b) consistência

- Pesquisa: comparativos dez/2026 RustDesk/AnyDesk/TeamViewer (tiptipa.com; windowsforum.com): TeamViewer o mais polido pela interface limpa e consistente; AnyDesk o mais carregado.
- Mudança: `flutter/lib/common.dart` — auditoria de consistência dos campos: no tema claro o `inputDecorationTheme` valia só pra `isDesktop`, enquanto no escuro valia pra desktop e web desktop; a web clara ficava sem o fluxo vd dos campos (preenchimento, borda vd e anel lima) e caia no padrão genérico. Condição igualada nos dois temas. Sem layout, opção, chave ou FFI alterados; nenhum botão novo.
- Commit: 1e060551eb7dac4c8a9e743546715b4c98a447e5
- Build: nenhum disparado (só segunda 21/12).

## Ciclo horário 19/12/2026 23:12 — rodada (c) admin/assistente

- Pesquisa: TeamViewer/AnyDesk e guias de IA em suporte remoto 2026: conteúdo da sessão só sai pro provedor com controle de privacidade e consentimento de quem atende.
- Mudança: novo `recriacao/assistente/vd_assistente_privacidade.py` (original, da ESPEC-04) — portão de envio do assistente: acha CPF, cartão, chave de API e senha no texto, bloqueia (padrão) ou mascara pela política do painel, e exige o consentimento desta sessão, que acaba junto com ela; política no diretório de dados do usuário, fora do repo. 17 verificações locais passaram. Nenhuma função/opção/chave/FFI do produto alterada; nenhum backend.
- Commit: e487b185a3d7ba0baf34ab8a11754cc82b1eeab9
- Build: nenhum disparado (só segunda 21/12).

## Ciclo 19/12/2026 23:22 — recriação interface passo 11 (mobile)

- Novo `recriacao/interface/lib/vd_mobile.dart` (original, da ESPEC-05 §4): home mobile com abas inferiores e rótulo por aba, conexão com leitura de QR, alerta de golpe com contagem regressiva, compartilhar tela com permissões do Android, barra da sessão mobile, mouse flutuante, ajuda de gestos, configurações em 8 seções e arquivos com um painel por vez. Tokens vd também no mobile, como manda a especificação.
- Nenhuma função, opção, chave ou FFI do produto alterada; nenhum build disparado (só segunda 21/12).

## Ciclo horário 19/12/2026 23:32 — rodada (c) admin/assistente

- Pesquisa: TeamViewer, comentários/notas de sessão (manual e base de suporte): o prestador escreve durante a sessão e revisa e salva no fim, e as notas entram no relatório da conexão.
- Mudança: novo `recriacao/assistente/vd_assistente_notas.py` (original, da ESPEC-04) — notas de sessão do assistente no diretório de dados do usuário, fora do repo: adicionar com teto de 500 caracteres e recusa de texto com cara de segredo, listar por sessão, texto simples da sessão pro chamado, limpar só aquela sessão e resumo com totais. Testado localmente: 15 verificações passaram. README atualizado. Nenhuma função/opção/chave/FFI do produto alterada; nenhum backend.
- Nota: rodadas (a) visual e (b) consistência suspensas por ordem do Leozera às 23:32 (design vai mudar por inteiro com referências novas); o ciclo segue só com (c) e (d).
- Build: nenhum disparado (só segunda 21/12).

## Ciclo 19/12/2026 23:42 — recriação interface passo 12 (auditoria final)

- Novo `recriacao/interface/lib/vd_auditoria.dart` (original, da ESPEC-05 §7 passo 12): página de auditoria final tela a tela com as 11 superfícies obrigatórias, os quatro estados de cada tela (normal, vazio, erro e espera), tema escuro conferido por superfície, pendências em linguagem simples e o componente `VdEstadoDeTela` com as caras de vazio, erro (com Tentar novamente) e espera. Frente de interface da recriação fechada: 12 de 12 passos.
- Nenhuma função, opção, chave ou FFI do produto alterada; nenhum build disparado (só segunda 21/12).

## Ciclo 19/12/2026 23:52 — rodada (c) admin/assistente: pendências pós-sessão

- Novo `recriacao/assistente/vd_assistente_pendencias.py` (original, da ESPEC-04): lista local de próximos passos por sessão no diretório de dados do usuário, fora do repo: adicionar com prioridade baixa/normal/alta e recusa de texto com cara de segredo, listar por prioridade, concluir e reabrir, texto simples das abertas pro chamado e resumo com totais. Testado localmente: 15 verificações passaram. README atualizado. Nenhuma função/opção/chave/FFI do produto alterada; nenhum backend.
- Build: nenhum disparado (só segunda 21/12).

## Ciclo 20/12/2026 00:02 — rodada (d) recriação: extras, atualizador (updater)

- Novo `recriacao/extras/vd_atualizador.py` (original, a partir do comportamento de atualização do TeamViewer: verificação semanal por padrão, controle por política e confirmação com versão atual e proposta): política local e estado no diretório de dados do usuário, fora do repo; fonte do manifesto injetável; manifesto só vale com versão maior, endereço https, sha256 válido e tamanho positivo; estados em linguagem simples (em dia, disponível, obrigatória, adiada, esperando a sessão acabar, desligado, erro); instalar nunca com sessão ativa, nem atualização obrigatória; conferência de sha256 e plano de instalação em 5 passos. O módulo só verifica e decide: não baixa, não instala e não executa nada. Testado localmente: 22 verificações passaram. README dos extras criado. Nenhuma função/opção/chave/FFI do produto alterada; nenhuma alteração visual no fork (pausa do design).
- Build: nenhum disparado (só segunda 21/12).

## Ciclo 20/12/2026 00:12 — rodada (c) admin/assistente: alertas do painel

- Pesquisa: TeamViewer Monitoring (teamviewer.com, base de suporte): alertas num lugar só, com estado detectado/reconhecido/resolvido, histórico e totais de abertos e de novos nas últimas 24 horas.
- Novo `recriacao/assistente/vd_assistente_alertas.py` (original, da ESPEC-04): central local de alertas do assistente no diretório de dados do usuário, fora do repo: fontes injetáveis e ajudantes prontos pros retratos de prontidão (problema vira crítico), limites (teto atingido crítico, restando 20% ou menos aviso), fila (pedido perto de vencer) e pendências (abertas de prioridade alta); identificador estável por tipo e texto, sem duplicar entre coletas; estado novo/reconhecido/resolvido com histórico gravado, resolvido que volta em coleta nova reabre sozinho, e resumo com abertos, novos nas últimas 24 horas e críticos abertos; texto com cara de segredo é recusado e o módulo nunca lê a chave. Testado localmente: 23 verificações passaram. README atualizado. Nenhuma função/opção/chave/FFI do produto alterada; nenhum backend; nenhuma alteração visual no fork (pausa do design).
- Build: nenhum disparado (só segunda 21/12).

## Ciclo 20/12/2026 00:22 — rodada (d) recriação: extras, 2FA TOTP

- Pesquisa: RustDesk com TOTP nas sessões de entrada e TeamViewer com TOTP na conta (opensourcepicks.com; tenvoai.com, guia de 2FA TOTP): código de 6 dígitos que muda a cada 30 s (RFC 6238), ativação por segredo/QR no aplicativo autenticador e códigos de recuperação.
- Novo `recriacao/extras/vd_dois_fatores.py` (original): ativação com segredo mostrado uma vez e URI otpauth, verificação na janela de um passo pra cada lado, 8 códigos de recuperação de uso único guardados só como sha256, freio de 5 erros com espera de 60 s e desligar só com código válido; segredo em arquivo separado restrito no diretório de dados do usuário, fora do repo, e nunca sai nas visões. Vetores oficiais do RFC 6238 conferidos. Testado localmente: 21 verificações passaram. Faltam nos extras: impressora virtual e display virtual. Nenhuma função/opção/chave/FFI do produto alterada; nenhuma alteração visual no fork (pausa do design).
- Build: nenhum disparado (só segunda 21/12).

## Ciclo 20/12/2026 00:32 — rodada (c) admin/assistente: modelo de reserva

- Pesquisa: comparativos de suporte remoto com IA 2026 (wplegible.com; hertiv.com): provedor de IA pode pedir pra esperar, falhar ou ficar sem rede no meio do atendimento, e o suporte não pode parar por isso; reserva preparada antes é o caminho.
- Novo `recriacao/assistente/vd_assistente_reserva.py` (original, da ESPEC-04): fila local de até 3 modelos de reserva na ordem do prestador, no diretório de dados do usuário, fora do repo; troca só sugerida em falha passageira (429, 5xx, demora, sem rede), nunca em chave recusada (401/403) ou modelo não achado (404); modelo que falhou fica em espera (padrão 5 min) e é pulado; quem confirma é o prestador, o módulo nunca chama o provedor nem lê a chave. Testado localmente: 23 verificações passaram. README atualizado. Nenhuma função/opção/chave/FFI do produto alterada; nenhum backend; nenhuma alteração visual no fork (pausa do design).
- Build: nenhum disparado (só segunda 21/12).

## Ciclo 20/12/2026 00:42 — rodada (d) recriacao: impressora virtual

- Pesquisa: AnyDesk Remote Print (support.anydesk.com) e TeamViewer Printing (teamviewer.com): impressora virtual no remoto, dialogo de entrada no local pra escolher a impressora real ou recusar, e tres modos pros trabalhos que chegam (recusar, padrao, indicada), com execucao automatica opcional.
- Novo `recriacao/extras/vd_impressora.py` (original): politica e fila locais, sem rede e sem driver — modos recusar/perguntar/padrao/indicada, permissao da sessao mandando primeiro, trabalho validado (paginas, copias, teto de tamanho), fila com estados e transicoes fechadas; estado no diretorio de dados do usuario, fora do repo. Testado localmente: 24 verificacoes passaram. README dos extras atualizado; falta so o display virtual nos extras. Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design).
- Build: nenhum disparado (so segunda 21/12).

## Ciclo 20/12/2026 00:52 — rodada (c) admin/assistente: parada por inatividade

- Pesquisa: AnyDesk auto-disconnect (support.anydesk.com) e TeamViewer timeout de sessao inativa (teamviewer.com, base de suporte): sessao sem atividade encerra sozinha pelo tempo configurado, pra nao ficar aberta e esquecida.
- Novo `recriacao/assistente/vd_assistente_inatividade.py` (original, da ESPEC-04): politica local no diretorio de dados do usuario, fora do repo (ligada ou desligada, 5 a 480 minutos, padrao 30, aviso 1 a 10 minutos antes, padrao 2); pedido, voz, confirmacao, acao e tela contam como atividade e zeram o relogio; `estado()` so consulta e `consumir_parada()` fecha a sessao uma unica vez pro painel mandar parar; sem sessao aberta nada para e o modulo nunca le a chave. Testado localmente: 20 verificacoes passaram. README atualizado. Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhum backend; nenhuma alteracao visual no fork (pausa do design).
- Build: nenhum disparado (so segunda 21/12).

## Ciclo 20/12/2026 01:02 — rodada (d) recriacao: display virtual (extras fechados)

- Pesquisa: RustDesk e seu driver de exibicao indireto no Windows (instagit.com; deepwiki.com, RustDeskIddDriver): monitor virtual pro aparelho sem monitor fisico (headless), indice 0 reservado a 1920x1080 e 60 Hz, ligar/desligar monitores e trocar o modo (resolucao) com o driver ja instalado, que pede administrador.
- Novo `recriacao/extras/vd_display_virtual.py` (original): so politica e ciclo de vida, sem instalar driver — modos desligado/quando_precisar/sempre, indice 0 so pro headless sem monitor fisico, extras a partir de 1, modo de tela validado (640 a 7680 por 480 a 4320, 24 a 240 Hz), teto de 1 a 4, criar so com driver pronto pelo backend injetavel (o padrao so registra), trocar modo so de monitor ligado e encerrar a sessao desliga o que ela criou no quando_precisar; estado no diretorio de dados do usuario, fora do repo. Testado localmente: 24 verificacoes passaram. README dos extras atualizado; frente de extras FECHADA (atualizador, 2FA, impressora virtual e display virtual). Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design).
- Build: nenhum disparado (so segunda 21/12).

## Ciclo 20/12/2026 01:12 — rodada (c) admin/assistente: passagem de atendimento

- Pesquisa: guias de suporte remoto 2026 pra equipes em turnos (nooktool.com; statpit.com; axiobench.com): quem relata nem sempre é quem resolve, então notas de handover claras e trilha de auditoria importam, e a transferência de sessão passa o caso sem reiniciar o controle.
- Novo `recriacao/assistente/vd_assistente_passagem.py` (original, da ESPEC-04): passagem local entre prestadores no diretório de dados do usuário, fora do repo — contexto da sessão com teto de 1000 caracteres endereçado ao próximo prestador, estados pendente/aceita/recusada/concluida com transições fechadas (concluir só depois de aceitar), recusa só com motivo, texto simples pro chamado e resumo por estado; texto com cara de segredo recusado e o módulo nunca lê a chave nem executa pedido. Testado localmente: 20 verificações passaram. README atualizado. Nenhuma função/opção/chave/FFI do produto alterada; nenhum backend; nenhuma alteração visual no fork (pausa do design).
- Build: nenhum disparado (so segunda 21/12).

## Ciclo 20/12/2026 01:22 — rodada (d) recriação: cripto de sessão do transporte

- Pesquisa: aperto de mao seguro do RustDesk (codevetter.com, unpack do codebase 1.5.0; dev.to, reimplementacao do protocolo em Go): vinculo IdPk assinado conferido contra a chave raiz, troca efemera (box X25519) e chave de sessao instalada antes do login.
- Novo `recriacao/transporte/vd_cripto_sessao.py` (original, da ESPEC-02): verificador do vinculo injetavel com falha fechada, X25519 puro (vetor RFC 7748), HKDF-SHA256 (vetor RFC 5869) sobre segredo + transcricao, nonces sem repeticao, prazo, lacre autenticado HMAC e impressao digital curta; chave nunca em visao/log. Testado localmente: 15 verificacoes passaram. README do transporte atualizado; item de cripto riscado da lista do que falta no transporte. Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design).
- Build: nenhum disparado (so segunda 21/12).

## Ciclo 20/12/2026 01:32 — rodada (c) admin/assistente: avaliação das respostas

- Novo `recriacao/assistente/vd_assistente_avaliacao.py` (original, da ESPEC-04): o prestador marca cada resposta do assistente com bom ou ruim num toque; voto ruim pede um motivo da lista (resposta errada, não entendeu, ação errada, demora, incompleta, outro), uma avaliação por referência com troca de voto descartando o motivo antigo, resumo por modelo com fração de boas e contagem de motivos pra decidir manter ou trocar o modelo; arquivo no diretório de dados do usuário, fora do repo, comentário com cara de segredo recusado e o módulo nunca lê a chave. Testado localmente: 19 verificações passaram.
- Commits: código 8d800d1, README 191a514. Nenhuma função/opção/chave/FFI do produto alterada; nenhuma alteração visual no fork (pausa do design); nenhum build disparado.

## Ciclo 20/12/2026 01:42 — rodada (d) recriação: codificação binária das mensagens

- Novo `recriacao/transporte/vd_codificacao.py` (original, da ESPEC-02): registros etiqueta/valor com varint, zigzag, delimitados por comprimento, padrões omitidos, desconhecido pulado e inválido recusado; esquemas de presença, identidade, NAT e relay + envelope de escolha única. 36 verificações locais passaram.
- Commits: código ffa05c3, README 96c7676. Sem build (só segunda 21/12), sem alteração visual (pausa do design).

## Ciclo 20/12/2026 01:52 — rodada (c) admin/assistente: uso e custo estimado

- Novo `recriacao/assistente/vd_assistente_custo.py` (original, da ESPEC-04): preços por modelo cadastrados pelo prestador (centavos por 1.000 tokens de entrada/saída, nenhum preço fixo no código), uso registrado por pedido, custo estimado do mês por modelo, teto mensal com nível ok/atenção (80%)/atingido e `pode_pedir()` só de consulta; estado no diretório de dados do usuário, fora do repo, e o módulo nunca lê a chave nem chama o provedor. Testado localmente: 27 verificações passaram.
- Commits: código a9b56c3, README f40276e. Nenhuma função/opção/chave/FFI do produto alterada; nenhuma alteração visual no fork (pausa do design); nenhum build disparado.

- 20/12/2026 02:02 ciclo (d) recriação: novo `recriacao/transporte/vd_transporte_tcp.py` (transporte TCP real com enquadramento, vigia de keep-alive e reconexão; commit 50746da). Sem alteração visual no fork (pausa do design), nenhum build disparado.

- 20/12/2026 02:12 ciclo (c): novo `recriacao/assistente/vd_assistente_retencao.py` (original, ESPEC-04): retencao local dos dados do assistente, prazo padrao 30 dias (7 a 365, 0 = pra sempre), varredura apaga so arquivos assistente-* vencidos e protege config, chave e a propria politica; 16 verificacoes locais. Commits: codigo 187c9d141a92647752ba1e5655c9c46e8f22aba6, README 2f3b92d209b17d266ec24a7128b1d2917192122f.

## Ciclo 20/12/2026 02:22 — rodada (d) recriacao: transporte UDP real

- Pesquisa: ESPEC-RECRIACAO-02 (canal UDP de presenca/furo ao lado do TCP de sinalizacao) e pendencia "Transporte real/UDP" do README do transporte.
- Novo `recriacao/transporte/vd_transporte_udp.py` (original): um datagrama carrega uma mensagem inteira, leitura em fio separado entregando com a origem, envio pro destino padrao ou explicito com `enviar_furo` pro par, datagrama invalido descartado e contado, teto do datagrama recusado no envio e presenca periodica opcional. Testado localmente: 13 verificacoes da logica passaram com soquetes falsos em memoria (neste ambiente o envio UDP real retorna EPERM; a prova com soquete UDP de verdade fica pra maquina do prestador). README do transporte atualizado (resta so WebRTC). Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design).
- Commits: codigo d24650a60a0e28bafc32b9489650d312e9b1d369, README 1abb9cacddd337717718dba330ea7d9a446ff927.
- Build: nenhum disparado (so segunda 21/12).

## Ciclo 20/12/2026 02:32 — rodada (c) admin/assistente: janela de horario permitido

- Pesquisa: TeamViewer Tensor, acesso condicional com opcao de horario (teamviewer.com, base de suporte): restringir ou liberar o acesso so em janelas de tempo definidas, ate 10 faixas por regra.
- Novo `recriacao/assistente/vd_assistente_horario.py` (original, da ESPEC-04): politica local de quando o assistente pode ser usado, ate 10 janelas por dia da semana e faixa de hora (HH:MM, inicio diferente do fim, janela que cruza a meia-noite vale), ligar so com pelo menos uma janela, `pode_usar()` so de consulta com motivo simples e `proximo_inicio()`; politica no diretorio de dados do usuario, fora do repo, e o modulo nunca le a chave. Testado localmente: 22 verificacoes passaram.
- Commits: codigo 0472693, README 0aeec76. Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design); nenhum build disparado.

## Ciclo 20/12/2026 02:42 - rodada (d) recriacao: sinalizacao WebRTC
- Pesquisa: como o WebRTC conecta (korpsystems.dev; getstream.io, guia do ICE): a sinalizacao nao faz parte do WebRTC e carrega oferta/resposta SDP e candidatos ICE em trickle; ICE prefere host > srflx > relay (TURN) e so cai pro relay quando nada direto passa.
- Novo `recriacao/transporte/vd_webrtc.py` (original, da ESPEC-02): so sinalizacao e politica, com backend WebRTC injetavel e padrao que so registra (dry-run, nada conecta sozinho); SDP validado (v=0 e fingerprint DTLS), candidatos validados/deduplicados/ordenados, fim de candidatos, prazo de negociacao com queda pro relay e um reinicio ICE por tentativa. Testado localmente: 15 verificacoes passaram. Com isso o transporte fecha as frentes previstas; falta so ligar uma biblioteca WebRTC real atras do backend.
- Commits: codigo 500dd57, README c603219. Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design); nenhum build disparado.

## Ciclo 20/12/2026 02:52 — rodada (c) admin/assistente: base de conhecimento local

- Pesquisa: TeamViewer AI (teamviewer.com, seguranca e dados da IA): os dados da sessao sao anonimizados no proprio aparelho antes de sair e os resumos viram referencia pros proximos atendimentos, sob controle de quem administra.
- Novo `recriacao/assistente/vd_assistente_conhecimento.py` (original, da ESPEC-04): trechos de solucao guardados pelo prestador no diretorio de dados do usuario, fora do repo, com titulo, etiquetas e texto validados, recusa de texto com cara de segredo, busca que ignora maiusculas e acentos, mais usados primeiro, `montar_contexto()` com teto de 6000 caracteres e aviso dos trechos que ficaram de fora, `registrar_uso()`, remover e resumo; o modulo nunca le a chave nem chama o provedor. Testado localmente: 23 verificacoes passaram.
- Commits: codigo neste ciclo, README do assistente atualizado (item 28). Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design); nenhum build disparado.

## Ciclo 20/12/2026 03:02 — rodada (d) recriacao: servidor de rele de trafego

- Pesquisa: ESPEC-RECRIACAO-02 (o papel do hbbr: repassar o trafego quando a conexao direta nao sai) e a pendencia "Relay de trafego" do README do servidor de encontro.
- Novo `recriacao/servidor/vd_servidor_rele.py` (original): rele cego que so repassa pacotes opacos entre os dois lados da sessao pareada pelo encontro, sem abrir nem registrar conteudo, so contadores por direcao; sessao aguardando/ativa/encerrada, prazo de pareamento, teto por pacote (4 MiB) e teto de bytes opcional, nao participante recusado, queda de um lado encerra pros dois; `ServidorReleTcp` com apresentacao JSON e moldura de 4 bytes. Testado localmente: 21 verificacoes passaram, incluindo clientes TCP reais em localhost.
- Commits: codigo 46f4f68, README e01e66a. Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design); nenhum build disparado.

## Ciclo 20/12/2026 03:12 — rodada (c) admin/assistente: consentimento da sessao

- Pesquisa: suporte remoto baseado em consentimento (sellnexx.com, "Consent-Based Remote Support"): motivo obrigatorio registrado antes de conectar, nada aparece antes do aceite de quem esta no teclado, recusa sem desvio e indicador durante a sessao.
- Novo `recriacao/assistente/vd_assistente_consentimento.py` (original, da ESPEC-04): portao local do cliente no diretorio de dados do usuario, fora do repo: motivo (3 a 500 caracteres) ou chamado registrado antes do pedido, aceite/recusa explicitos, pedido expira em 1 a 60 min, aceite com teto de 12 h, revogacao imediata, `pode_agir()` so de consulta, texto com cara de segredo recusado e o modulo nunca le a chave. Testado localmente: 30 verificacoes passaram.
- Commits: codigo neste ciclo, README do assistente atualizado (item 29). Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design); nenhum build disparado.

## Ciclo 20/12/2026 03:22 — rodada (d) recriacao: persistencia do encontro

- Pesquisa: guias de auto-hospedagem do servidor RustDesk (zacharydarland.com; docs.vultr.com): a pasta de dados persistida e o que faz a identidade do servidor e o cadastro dos aparelhos sobreviverem a reinicio e a troca do programa; sem ela, cada reinicio recomeca do zero.
- Novo `recriacao/servidor/vd_servidor_persistencia.py` (original, da ESPEC-02): vinculo ID -> uuid/chave publica/ultimo endereco/quando foi visto em JSON com versao, gravacao atomica com permissao 0600, presenca vencida volta so como vinculo (sem ressuscitar online), entrada invalida pulada com aviso, corrompido intacto, campo de segredo recusa a gravacao e `vinculos()` pra reaplicar a trava. Testado localmente: 22 verificacoes passaram.
- Commits: codigo neste ciclo, README do servidor atualizado (persistencia riscada do que falta; falta ligar salvar/carregar no servidor principal). Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design); nenhum build disparado.

## Ciclo 20/12/2026 03:32 — rodada (c) admin/assistente: copia de seguranca local

- Pesquisa: TeamViewer Tensor, auditabilidade e event log (teamviewer.com): registrar quem fez o que e por quanto tempo so vale se o registro sobrevive e pode ser conferido depois; ideia aplicada: pacote local dos dados do assistente com manifesto e soma de conferencia por arquivo.
- Novo `recriacao/assistente/vd_assistente_backup.py` (original, da ESPEC-04): junta os arquivos `assistente-*` da maquina do prestador num pacote unico em `assistente-backups/`, teto de 10 pacotes, arquivo com cara de segredo no nome ou no conteudo pulado com aviso e a chave nunca entra; restaurar exige confirmacao, confere a soma antes de gravar e nunca toca na configuracao comum. Testado localmente: 19 verificacoes passaram.
- Commits: codigo neste ciclo, README do assistente atualizado (item 30). Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design); nenhum build disparado.

## Ciclo 20/12/2026 03:42 — rodada (d) recriacao: persistencia ligada no servidor de encontro

- Pesquisa: guias de auto-hospedagem do hbbs (melonslab.com; wuldi.com): o banco de aparelhos registrados e as chaves vivem no diretorio de dados e sobrevivem a reinicio e atualizacao; sem esse diretorio, cada subida recomeca do zero.
- `recriacao/servidor/vd_servidor_encontro.py` ligado em `vd_servidor_persistencia.py` (original): ServidorEncontro aceita persistencia= ou caminho_persistencia= e a CLI expoe --persistencia; carrega na subida (presenca recente volta pelo tempo que falta, vinculo vencido volta so como trava fora de presenca), registro sem presenca viva confere uuid/chave contra o vinculo persistido, registro novo salva na hora, varredura salva se mudou e o encerramento salva uma ultima vez; erro de gravacao fica registrado e nao derruba o registro. Sem persistencia, comportamento antigo intacto. Testado localmente: 25 verificacoes passaram.
- Commits: codigo 2cdb12e, README f79ccf9. Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design); nenhum build disparado.

## Ciclo 20/12/2026 03:52 — rodada (c) admin/assistente: pre-voo da sessao

- Pesquisa: checklists pre-sessao de suporte remoto (assistance-informatique-a-distance.fr, guia pratico TeamViewer; lunixar.com, o que conferir antes de conectar): consentimento confirmado, janela de tempo combinada, modo de menor privilegio e contato local definidos antes de abrir a sessao. Ideia aplicada: uma conferencia unica antes do primeiro pedido, juntando o que os modulos locais ja sabem.
- Novo `recriacao/assistente/vd_assistente_prevoo.py` (original, da ESPEC-04): junta ligado, modelo, chave presente, consentimento, horario, limites, custo e sessao num retrato unico em linguagem simples, separando bloqueio de aviso; fontes injetaveis, fonte que falha ou responde invalido vira bloqueio (falha fechada), detalhe com cara de segredo e escondido, `pode_iniciar()` so de consulta e o ultimo retrato guardado em `assistente-prevoo.json` no diretorio de dados do usuario, fora do repo; o modulo nunca le a chave nem chama o provedor. Testado localmente: 15 verificacoes passaram.
- Commits: codigo neste ciclo, README do assistente atualizado (item 31). Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design); nenhum build disparado.

- 20/12/2026 04:02 ciclo (d): assinatura do vinculo ID+chave pela raiz em `recriacao/servidor/vd_servidor_assinatura.py` (original, ESPEC-02 §6: mensagem canonica deterministica, assinar/verificar injetaveis com falha fechada, prazo padrao 7d teto 30d, adulteracao/expirado/id divergente recusados, impressao curta); 15 verificacoes locais. Commits: codigo 74aee5a, README 4aedfb4.

## Ciclo 20/12/2026 04:12 — rodada (c) admin/assistente: fechamento da sessao

- Pesquisa: checklist pos-sessao de suporte remoto (jeilyantigua.github.io, Remote Desktop Support Checklist; TeamViewer Tensor, auditability/event log em teamviewer.com): registrar notas e resolucao, confirmar a desconexao e revogar acesso temporario antes de dar o atendimento por encerrado.
- Novo `recriacao/assistente/vd_assistente_fechamento.py` (original, da ESPEC-04): lista curta do fim da sessao (resumo, notas, pendencias, passagem como aviso, consentimento encerrado e desconexao), obrigatorios pendentes bloqueiam, `pode_fechar()` so de consulta, `fechar()` so com tudo obrigatorio feito, estado em `assistente-fechamento.json` no diretorio de dados do usuario, fora do repo, texto com cara de segredo recusado e o modulo nunca le a chave. Testado localmente: 21 verificacoes passaram.
- Commits: codigo 0682d48, README b7f8757. Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design); nenhum build disparado.

## 20/12/2026 04:22 — ciclo (d) recriacao: assinatura ligada no registrar do encontro
- Pesquisa: ESPEC-RECRIACAO-02 secao 6 (modelo de confianca do encontro): vinculo ID+chave assinado pela raiz vira prova, nao declaracao.
- `vd_servidor_encontro.py`: ServidorEncontro aceita assinatura= ou assinar=/verificar=; registrar ok devolve vinculo_assinado, recusado nao emite, falha ao assinar fica em ultimo_erro_assinatura sem derrubar o registro e sem assinador a resposta e a de antes. Testado localmente: 16 verificacoes passaram.
- Commits: codigo 6f2c74d, README 68d65da. Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design); nenhum build disparado.

## Ciclo 20/12/2026 04:32 — rodada (c) admin/assistente: retorno agendado

- Pesquisa: Deskpro Follow Ups (deskpro.com) e TeamViewer servicecamp (teamviewer.com): acompanhamento do chamado com lembrete definido pelo atendente, pra o caso voltar na hora combinada em vez de depender da memoria.
- Novo `recriacao/assistente/vd_assistente_retorno.py` (original, da ESPEC-04): retorno agendado local no diretorio de dados do usuario, fora do repo: prazo de 1 a 720 horas, vencido aparece sozinho, adiar ate 10 vezes, concluir e cancelar, listas por pendentes/vencidos/proximos/feitos, estado em `assistente-retorno.json`, texto com cara de segredo recusado e o modulo nunca le a chave nem manda mensagem. Testado localmente: 24 verificacoes passaram.
- Commits: codigo 293e926, README d51989d. Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design); nenhum build disparado.

## Ciclo 20/12/2026 04:42 — rodada (d) recriacao: chave publica da raiz embutida no cliente
- Pesquisa: ESPEC-RECRIACAO-02 §6 (modelo de confianca do encontro): o cliente so confia no vinculo ID+chave se a assinatura conferir contra a chave raiz que ele ja carrega.
- Novo `recriacao/transporte/vd_raiz_cliente.py` (original): so a chave publica da raiz mora no cliente (a privada nunca sai do servidor); constante embutida nasce vazia e e preenchida na montagem do programa — vazia, toda conferencia falha fechada; mensagem canonica identica a da emissao, verificador injetavel, adulterado/vencido/ID divergente recusados, impressao curta da raiz e conferir_bytes() no contrato do aperto de mao. Testado localmente: 21 verificacoes passaram, incluindo interop com a emissao do servidor.
- Commits: codigo 3ad6461, README transporte 0fe5112, README servidor 98bac50. Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design); nenhum build disparado.

## Ciclo 20/12/2026 04:52 — rodada (c) admin/assistente: lista de bloqueios

- Pesquisa: guia de guardrails de agentes de IA (steerplane.com, "How to Stop an AI Agent from Deleting Data"): nao confiar no prompt; conferir cada acao em codigo, fora do modelo, antes de executar, com lista de negacao pros padroes destrutivos.
- Novo `recriacao/assistente/vd_assistente_bloqueios.py` (original, da ESPEC-04): 6 regras de fabrica que nao desligam nem se removem (formatar/apagar dados, desligar antivirus/firewall/Defender, trocar a senha de outra pessoa, dinheiro, instalar programa desconhecido), conferencia normalizada sem acento/caixa antes de qualquer pedido, prestador soma ate 50 bloqueios proprios em `assistente-bloqueios.json` fora do repo e so remove os proprios, termo com cara de segredo recusado e o modulo nunca le a chave. Testado localmente: 22 verificacoes passaram.
- Commits: codigo b3ff871, README 9f96d87. Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design); nenhum build disparado.

## Ciclo 20/12/2026 05:02 — rodada (d) recriação: transporte TCP do servidor de sessão

- Pesquisa: DeepWiki, ciclo de vida de conexão do RustDesk (deepwiki.com/ovftank/rustdesk): no host, cada conexão aceita vira uma tarefa própria em volta do fluxo enquadrado, separada do núcleo da sessão.
- Novo `recriacao/servidor/vd_servidor_sessao_tcp.py` (original, da ESPEC-01 §3.2/ESPEC-02 §5.2): escuta TCP com uma fio por conexão, mensagens enquadradas por `vd_enquadramento` com corpo JSON pro núcleo `vd_servidor_sessao`, fio de envio que drena a fila da sessão (respostas e quadros de `publicar_quadro()` na ordem), JSON inválido/não objeto/pacote acima do teto fecha só aquela conexão, servidor cheio recusa sem tocar nas abertas e queda do par encerra a sessão no núcleo com `conexao_caiu`. Testado localmente: 17 verificações passaram com clientes TCP reais em localhost.
- Commits: codigo ac44cf9, README 0b8c545. Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design); nenhum build disparado.

## Ciclo 20/12/2026 05:12 - rodada (c) admin/assistente: revisao do plano

- Pesquisa: guias de human-in-the-loop pra agentes de IA (steinnlabs.com, Human-in-the-Loop Design Blueprint; bex.co, approval gates): aprovacao util e da acao exata, passo a passo, fora do modelo; editar depois da aprovacao exige aprovar de novo e aprovacao vence.
- Novo `recriacao/assistente/vd_assistente_revisao.py` (original, da ESPEC-04): plano passo a passo (ate 20 passos, risco leitura/acao/irreversivel) que o prestador aprova, edita ou rejeita um a um; editado volta pra pendente, rejeitado trava, lote so pros passos de leitura, plano vencido (padrao 30 min) nao libera e liberar() so com tudo aprovado; estado em `assistente-revisao.json` fora do repo, segredo recusado e o modulo nunca le a chave. Testado localmente: 19 verificacoes passaram.
- Commits: codigo 973675f, README 9687109. Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design); nenhum build disparado.

## Ciclo 20/12/2026 05:22 — rodada (d) recriação: transporte TCP do cliente de sessão

- Pesquisa: DeepWiki, ciclo de vida de conexão do RustDesk (deepwiki.com/rustdesk/rustdesk, Connection Management): no controlador, quem conduz a sessão é o io_loop em volta do fluxo enquadrado, separado do núcleo da sessão.
- Novo `recriacao/cliente/vd_cliente_sessao_tcp.py` (original, da ESPEC-01 §3.1/ESPEC-02 §5.2): conecta com prazo, envia o iniciar() e conduz o login sozinho pelo fio de leitura, mensagens enquadradas por `vd_enquadramento` com corpo JSON e trava de envio, pedidos da sessão ativa delegados ao núcleo, mensagem inválida ou pacote acima do teto encerra fechado, espera vencida vira `prazo_esgotado` e queda do par vira `conexao_caiu`. Testado localmente: 22 verificações passaram com o servidor de sessão TCP real em localhost.
- Commits: codigo 258063c, README (nesta rodada). Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design); nenhum build disparado.

## Ciclo 20/12/2026 05:32 — rodada (c) admin/assistente: sinais de saude do aparelho

- Pesquisa: TeamViewer Monitoring (teamviewer.com, Monitoring & Asset Management): checagens de CPU, memoria disponivel e espaco em disco com limiar por checagem; alerta quando a media passa do limiar.
- Novo `recriacao/assistente/vd_assistente_sinais.py` (original, da ESPEC-04): limiares locais do prestador, historico curto de amostras do aparelho atendido (CPU, memoria, disco livre, bateria, latencia; maximo 120 por sessao) em `assistente-sinais.json` fora do repo, alerta pela media da janela (padrao 5) e nao por pico isolado, encerrar a sessao limpa o historico dela, segredo recusado e o modulo nunca le a chave. Testado localmente: 19 verificacoes passaram.
- Commits: codigo 4db1d83, README 7fd97a3. Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design); nenhum build disparado.

## Ciclo 20/12/2026 05:42 — rodada (d) recriacao: destino do encontro/relay e reconexao do cliente

- Pesquisa: DeepWiki, Connection Management do RustDesk (deepwiki.com/rustdesk/rustdesk): o controlador recebe o endereco ja resolvido pelo encontro/relay e o io_loop conduz a sessao; queda pede uma sessao nova, nao o reaproveitamento da encerrada. Ideia aplicada: resolucao do destino separada do transporte, e reconexao com transporte novo retomando o que estava assinado.
- Novo `recriacao/cliente/vd_cliente_reconexao.py` (original, da ESPEC-01 SS3.1/ESPEC-02 SS5.2): `resolver_destino()` traduz furo ok/mesma rede/relay pareado (relay exige o endereco do rele) em destino simples, recusando resultado nao ok, tipo desconhecido, endereco/porta invalidos e campo com cara de segredo; `GerenciadorReconexao` lembra servicos assinados na ordem e o monitor, recria o transporte pela fabrica numa queda, espera ativar e reaplica tudo, com espera crescente (1 s ate 30 s) e teto de tentativas (padrao 5); encerrar nao reconecta. Testado localmente: 20 verificacoes passaram, incluindo reconexao real contra o servidor de sessao TCP em localhost.
- Commits: codigo 860afcf, README fbebc01. Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design); nenhum build disparado.

## Ciclo 20/12/2026 05:52 — rodada (c) admin/assistente: conversa da sessao com teto e fatos fixados

- Pesquisa: TeamViewer Intelligence/CoPilot (teamviewer.com): assistente contextual dentro da sessao, que diagnostica a partir do que ja foi dito e tentado nela. Ideia aplicada: a conversa da sessao precisa de teto e de fatos fixados, senao cresce sem fim e empurra pra fora o fato importante do comeco.
- Novo `recriacao/assistente/vd_assistente_conversa.py` (original, da ESPEC-04): trocas prestador/assistente por sessao no diretorio de dados do usuario, fora do repo, teto de trocas (10 a 200, padrao 60) e de caracteres (1000 a 100000, padrao 20000); ao passar do teto saem as nao fixadas mais antigas, conversa cheia so de fixadas recusa a troca nova sem expulsar nenhuma, `contexto()` monta fixadas primeiro marcadas e depois as recentes dentro do teto, encerrar a sessao apaga a conversa dela, texto com cara de segredo recusado e o modulo nunca le a chave. Testado localmente: 17 verificacoes passaram.
- Commits: codigo 4f585af, README 05da347. Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design); nenhum build disparado.

## Ciclo 20/12/2026 06:02 — rodada (d) recriação: 2FA no login da sessão

- Pesquisa: guias de 2FA TOTP em acesso remoto (tenvoai.com; opensourcepicks.com, RustDesk com TOTP nas sessões de entrada): segundo fator por sessão, junto da senha, não só no login da conta.
- Mudança: pendência "2FA no login" do cliente de sessão, dos dois lados (original): servidor `vd_servidor_sessao.py` com estado aguardando_2fa depois da prova e antes da aprovação local, verificador injetável aceitando o dict de `vd_dois_fatores.verificar` ou bool, 3 erros encerram, sem verificador ninguém ativa; cliente `vd_cliente_sessao.py` com estado aguardando_2fa respondendo de `codigo_2fa` (texto ou callable, código novo a cada tentativa), sem código fecha fechado e o código nunca entra em histórico/auditoria. README do cliente atualizado (2FA riscado do que falta; resta cifragem). Testado localmente: 11 verificações passaram, incluindo o TOTP real do módulo de extras.
- Commits: servidor 45902d5, cliente 5d4b798, README 99767c3. Nenhuma função/opção/chave/FFI do produto alterada; nenhuma alteração visual no fork (pausa do design); nenhum build disparado.

## Ciclo 20/12/2026 06:12 — rodada (c) admin/assistente: roteiros reutilizaveis locais

- Pesquisa: TeamViewer Tia Scripting (teamviewer.com; cloudnews.tech): atendimentos resolvidos viram scripts/automacoes reutilizaveis, revisados antes de rodar de novo. Ideia aplicada: a receita reutilizavel fica local, revisavel e sem execucao automatica.
- Novo `recriacao/assistente/vd_assistente_roteiros.py` (original, da ESPEC-04): roteiros no diretorio de dados do usuario, fora do repo, com titulo, problema e ate 20 passos ordenados, passo com marca de confirmacao, busca que ignora maiusculas e acentos, `montar()` que so devolve o texto numerado pro caminho normal da ponte, `registrar_uso()` a parte, remover e resumo; texto com cara de segredo recusado e o modulo nunca le a chave nem executa passo. Testado localmente: 17 verificacoes passaram.
- Commits: codigo 77f3880, README 892a9bb. Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhum backend; nenhuma alteracao visual no fork (pausa do design); nenhum build disparado.

## Ciclo 20/12/2026 06:22 — rodada (d) recriação: canal cifrado de ponta a ponta da sessão

- Pesquisa: DeepWiki, Encryption & Key Exchange do RustDesk (deepwiki.com/nujabes226/rustdesk): identidade conferida e troca X25519 antes da sessão, e depois tudo lacrado com chave simétrica da sessão — o relay só vê texto cifrado. Ideia aplicada: o aperto que já existia em vd_cripto_sessao ganha o canal que o conduz e lacra a sessão inteira.
- Novo `recriacao/transporte/vd_canal_cifrado.py` (original, da ESPEC-02): conduz o aperto de mão pelos dois papéis sobre um transporte de quadros (quem conecta confere o vínculo assinado contra o aparelho pedido; quem atende sem vínculo falha fechado), nonces do lacre com espaço próprio por direção, pacote adulterado recusado, pacote repetido ou fora de ordem recusado, recusa do aperto avisada pelo fio pra ninguém ficar esperando, fechar() apagando a chave e `canal_de_soquete()` sobre soquete com o enquadramento da fundação. READMEs do transporte e do cliente atualizados (resta ligar o canal nos transportes TCP da sessão). Testado localmente: 23 verificações passaram com soquetes reais (socketpair).
- Commits: código af8d456, README transporte 3c7988e, README cliente febe3eb. Nenhuma função/opção/chave/FFI do produto alterada; nenhuma alteração visual no fork (pausa do design); nenhum build disparado.

## Ciclo 20/12/2026 06:32 — rodada (c) admin/assistente: preferencias de resposta do assistente

- Pesquisa: TeamViewer Tia / TeamViewer AI nas Admin Settings (teamviewer.com): o administrador define como o assistente de IA trabalha na sessao. Ideia aplicada: o prestador define localmente quanto detalhe a resposta traz, o idioma e o teto de tamanho, em vez de aceitar um formato unico.
- Novo `recriacao/assistente/vd_assistente_respostas.py` (original, da ESPEC-04): preferencias no diretorio de dados do usuario, fora do repo — detalhe curto/normal/detalhado, idioma pt-BR/en/es, listar passos, explicar antes de agir, mostrar incerteza, teto de 200 a 8000 caracteres (padrao 2000) e instrucao extra de ate 300 caracteres; campo desconhecido, valor fora da faixa ou texto com cara de segredo recusado sem gravar; `instrucao()` so monta o texto curto pra ponte anexar ao pedido, `cabe_no_teto()` so consulta e o modulo nunca chama o provedor nem le a chave. Testado localmente: 17 verificacoes passaram.
- Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhum backend; nenhuma alteracao visual no fork (pausa do design); nenhum build disparado.

## Ciclo 20/12/2026 06:42 — rodada (d) recriação: canal cifrado ligado nos transportes TCP da sessão

- Pesquisa: RustDesk e cifragem de ponta a ponta (blog.mrdtech.me; wz-it.com): a troca de chaves entre os dois aparelhos vem antes da autenticação, e o relay só carrega pacotes cifrados que não abre. Ideia aplicada: o aperto do canal vem antes do iniciar() da sessão, nunca depois do login.
- Mudança (original, da ESPEC-02): `vd_cliente_sessao_tcp.py` aceita `aperto=` + `id_esperado=` e roda o `vd_canal_cifrado` antes de iniciar a sessão, com prazo da sessão vigiado pelo transporte de quadros e fechamento apagando a chave; `vd_servidor_sessao_tcp.py` aceita `fabrica_aperto=` (um aperto novo por conexão) e só cria a sessão depois do aceite do canal. Sem os parâmetros, os dois seguem em claro como antes. Aperto que falha encerra com `aperto_falhou` e pacote lacrado inválido com `canal_invalido`. Testado localmente: 16 verificações passaram em localhost (login, quadro e test_delay lacrados, impressão igual dos dois lados, vínculo falso e id divergente recusados, servidor sem vínculo fechado, modo em claro intacto).
- Commits: cliente fb35c22, servidor 04894f0, README cliente f5f8214, README servidor 3d533d0, README transporte f01f55b. Nenhuma função/opção/chave/FFI do produto alterada; nenhuma alteração visual no fork (pausa do design); nenhum build disparado.

## Ciclo 20/12/2026 06:52 — rodada (c) admin/assistente: supervisao e retomada de controle

- Pesquisa: DeviceView, sessao assistida por IA (deviceview.ai): a pessoa aprova, assiste e pode tomar o controle a qualquer momento, e o assistente para na hora; issue do DeskDive (github.com/lymvista/DeskDive): entrada injetada por outra ferramenta nao pode ser confundida com a do proprio agente, so a marca propria distingue. Ideia aplicada: retomada humana imediata, com eco reconhecido so pela marca do proprio assistente.
- Novo `recriacao/assistente/vd_assistente_supervisao.py` (original, da ESPEC-04): trava no diretorio de dados do usuario, fora do repo, ligada por padrao — mouse, teclado ou toque do prestador ou do cliente retomam e chamam `ao_parar` uma unica vez, `consumir_parada()` devolve True uma unica vez, evento com marca propria ou dentro da carencia de 300 ms conta como eco, origem desconhecida nao para, e depois da retomada `pode_continuar()` so volta com `liberar_apos_nova_observacao()`; o modulo nunca le a chave. Testado localmente: 15 verificacoes passaram.
- Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhum backend; nenhuma alteracao visual no fork (pausa do design); nenhum build disparado.

## Ciclo 20/12/2026 07:02 — rodada (d) recriação: decodificador do cliente

- Novo `recriacao/cliente/vd_cliente_decodificador.py` (original, ESPEC-03 §3/§6): atrás da entrega de quadros do cliente de sessão, valida pacote/dimensões/chroma, exige quadro-chave, buraco ou fora de ordem volta a exigir chave, troca de codec fecha o backend antigo, backend injetável por codec (comprimido sem fábrica falha fechado com `backend_indisponivel`) e backend cru puro CRU pra prova local; `como_callback()` liga no `ao_receber_quadro`. 23 verificações locais passaram. Nenhuma função/opção/chave/FFI do produto alterada; nenhuma alteração visual (pausa do design); nenhum build disparado.
- Commits: código 6822e9dbc938b4cf3bc48985849eaec24bbef9fc, README cliente ab760afc55032ab98efefe5ab80802bba5f60a6d.

## Ciclo 20/12/2026 07:12 — rodada (c) admin/assistente: politica de auditoria

- Novo `recriacao/assistente/vd_assistente_auditoria.py` (original, ESPEC-04): politica local do registro de eventos no diretorio de dados do usuario, fora do repo — ligado/desligado, 8 categorias ligaveis uma a uma com desconhecida recusada (falha fechada) e retencao de 1 a 365 dias (padrao 90) com `filtrar()`/`limpar_vencidos()` tirando linha vencida ou desligada; o modulo nunca le a chave nem grava evento. 15 verificacoes locais passaram. Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhum backend; nenhuma alteracao visual no fork (pausa do design); nenhum build disparado.
- Commits: codigo 66b395aa6197da9ac708ccb7dbcd473935955fab, README 7a4597aa22d40864b27186b83a657aeb02278908.

## Ciclo 20/12/2026 07:22 — rodada (d) recriacao: cursor remoto do cliente

- Novo `recriacao/cliente/vd_cliente_cursor.py` (original, ESPEC-03 secoes 3/4/8): cursor fora do video — forma validada (BGRA ou nome do sistema, hotspot dentro) em cache LRU por id (padrao 32), posicao com sequencia propria, visibilidade separada e troca de monitor reenviando a posicao no referencial do novo. 21 verificacoes locais passaram. Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual (pausa do design); nenhum build disparado.
- Commits: codigo 6765e8d251d50632b9d79a98b2386bd8dc74fe70, README cliente 90f68ae39edbae8000aaffb83d83f524899d02dd.

## Ciclo 20/12/2026 07:32 — rodada (c) admin/assistente: contexto minimo do assistente

- Pesquisa: FAQ de seguranca e privacidade da IA do TeamViewer (teamviewer.com): o Tia so usa contexto limitado do aparelho e capturas quando o usuario dispara, e nao coleta o que foi digitado, conteudo do usuario nem documentos pessoais. Ideia aplicada: contexto minimo, por categoria liberada e coleta sob pedido, com categorias que nunca entram.
- Novo `recriacao/assistente/vd_assistente_contexto.py` (original, da ESPEC-04): politica no diretorio de dados do usuario, fora do repo — nenhuma categoria liberada por padrao (sistema, processos, servicos, registros, tela), coleta so de categoria liberada e so quando registrada na hora, proibidas fixas (teclas digitadas, documentos, area de transferencia), validade de 1 a 30 minutos por coleta (padrao 5), encerrar a sessao apaga as coletas dela e o modulo nunca le a chave. Testado localmente: 16 verificacoes passaram.
- Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhum backend; nenhuma alteracao visual no fork (pausa do design); nenhum build disparado.

## Ciclo 20/12/2026 07:42 — rodada (d) recriação: áudio do cliente

- Novo `recriacao/cliente/vd_cliente_audio.py` (original, ESPEC-03): fila de jitter que reordena, descarta duplicado/atrasado, oculta buraco (backend ou silêncio de 20 ms), volume/mudo e backend injetável (OPUS sem fábrica falha fechado, CRU puro pra prova). 22 verificações locais passaram. Sem alteração visual no fork (pausa do design); nenhum build disparado.
## Ciclo 20/12/2026 07:52 - assistente: politica de captura

Novo `recriacao/assistente/vd_assistente_captura.py` (original, ESPEC-04): escala, intervalo minimo, teto por pedido e borrar areas sensiveis, somente a janela da sessao; politica fora do repo, sem ler a chave e sem capturar de verdade. 15 verificacoes locais passaram. Nenhuma funcao/opcao/chave/FFI alterada; nenhum build disparado; nenhuma alteracao visual (pausa do design).


## Ciclo 20/12/2026 08:02 — rodada (d) recriação: renderização do cliente

- Novo `recriacao/cliente/vd_cliente_renderizacao.py` (original, ESPEC-03 §3/§6): ultimo passo da cadeia do cliente — modos ajustar/original/esticar/inteiro (View Mode do AnyDesk, support.anydesk.com/display), destino calculado puro com faixas, quadro BGRA validado com segredo recusado, superficie injetavel com dry-run de metadados, cursor traduzido pra tela e `ponto_para_remoto()` (faixa devolve None). 28 verificacoes locais passaram. Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design); nenhum build disparado.
- Commits: codigo 32c0fce75bb5c6db212c08197256be44e2e5fe14, README cliente 4306c0799efe0771ba183629d209ee64d830d10e.

## 20/12/2026 08:12 - ciclo (c): orcamento de creditos do assistente
- Novo `recriacao/assistente/vd_assistente_orcamento.py` (original, ESPEC-04): teto mensal de creditos local do prestador inspirado nos creditos mensais de IA do TeamViewer (um credito por sessao), custo por sessao, sessao contada uma unica vez, virada automatica de mes, alerta aos 80%; uso fora do repo, sem chamar provedor e sem ler a chave. 15 verificacoes locais passaram.

## Ciclo 20/12/2026 08:22 — rodada (d) recriacao: teste de NAT do encontro

- Novo `recriacao/transporte/vd_encontro_nat.py` (original, ESPEC-02 + RFC 5780): classifica o mapeamento comparando o endereco publico visto por dois servidores de IPs distintos a partir do mesmo soquete — cone/assimetrico, simetrico (por endereco ou endereco_e_porta) ou desconhecido com falha fechada; previsao de furo entre dois tipos; `TesteNat` com sondagem injetavel, cache de 300 s e falhas contadas. 24 verificacoes locais passaram. Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design); nenhum build disparado.
- Commits: codigo ca658f205b94c95fb5d1947762e0cd335699220f, README transporte 70adf0443745547e3556b56fdf3edf9ab1e90e89.

## 20/12/2026 08:32 - ciclo (c): pausas do prestador no assistente
- Novo `recriacao/assistente/vd_assistente_pausas.py` (original, ESPEC-04): pausa temporaria de pedidos novos do assistente (5 a 480 min, padrao 30, motivo opcional, prorrogar/encerrar, vence sozinha), inspirada em negar sessoes de entrada e no modo foco/nao perturbar; parar nunca e bloqueado; estado fora do repo, sem ler a chave. 18 verificacoes locais passaram. Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design); nenhum build disparado.
## 20/12/2026 08:42 - ciclo (d): servidor de encontro por UDP
- Novo `recriacao/servidor/vd_servidor_encontro_udp.py` (original, ESPEC-02): a volta UDP em torno do mesmo `ServidorEncontro`, sem regra duplicada — um datagrama carrega uma mensagem JSON inteira, a origem do datagrama e o endereco publico observado do aparelho (o que o furo usa atras de NAT, como no hbbs em UDP 21116) e os avisos do nucleo voltam por escritor adaptador pra ultima origem conhecida. Protecoes: teto de 16384 bytes, invalido contado e descartado, e tentativa de registro recusada de outra origem nao sequestra o endereco de avisos do dono do ID. 21 verificacoes locais passaram sobre transporte falso em memoria; neste ambiente o soquete UDP real nao responde (a caixa bloqueia UDP), entao a prova com datagrama de verdade fica pra maquina do prestador. Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design); nenhum build disparado.
- Commits: codigo 563848886247c96c51109850a8a9db29aeae9917, nucleo a05bda1b8a1c3eb5566d381a0fea1ba379b46331, README servidor 272aff4706dfabe12dd26120ce954c461e2e1a9b.

## 20/12/2026 08:52 - ciclo (c): duracao maxima da sessao do assistente
- Novo `recriacao/assistente/vd_assistente_duracao.py` (original, ESPEC-04): teto local de tempo corrido da sessao do assistente (15 a 2880 min, padrao 480, ligado por padrao), aviso de 1 a 60 min antes e encerramento consumido uma unica vez, inspirado no teto de duracao e no timeout configuravel do TeamViewer (teamviewer.com); diferente da inatividade, mede o relogio desde o inicio; estado fora do repo, sem ler a chave. 24 verificacoes locais passaram. Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design); nenhum build disparado.
- Commits: codigo 73cc9bb2478c02862720793369ec6ab34a6dc7be, README a4c977c61a807af03291130f46ed9331f5141483.

## Ciclo 20/12/2026 09:02 — rodada (d) recriação: codificador do servidor

- Pesquisa: Chromium Remoting/VPX e WebCodecs na prática (linkzy.dev): quadro-chave é decisão do emissor, delta sem chave anterior trava o receptor, e a troca de codec fecha e reabre o backend.
- Mudança: novo `recriacao/servidor/vd_servidor_codificador.py` (original, ESPEC-03 §3/§6), atrás da captura do servidor de sessão: valida o bruto BGRA, decide chave (primeiro, intervalo, pedido, resolução e codec), pula quadro idêntico sem gastar sequência, backend injetável com falha fechada pra comprimido sem fábrica e backend cru CRU no formato do decodificador do cliente. 19 verificações locais passaram, incluindo interop com o decodificador real.
- Commits: código 8e243f6011a887928f7a9f79481f696bfc95ee66, README 2dd60885d3d9b0e1c95104bde314cd62528458dd.
- Build: nenhum disparado (só segunda 21/12). Nenhuma alteração visual (pausa do design).

## Ciclo 20/12/2026 09:12 — rodada (c) admin/assistente: avisos ao prestador

- Novo `recriacao/assistente/vd_assistente_avisos.py` (original, ESPEC-04): politica local de avisos do assistente ao prestador, inspirada nos avisos de mudanca de estado de sessao do TeamViewer/AnyDesk (teamviewer.com; support.anydesk.com) — 6 eventos ligaveis um a um, som opcional e agrupamento de repetidos (0 a 300 s, padrao 30); `deve_avisar()` so consulta, `registrar_aviso()` conta por janela; politica fora do repo, sem ler a chave e sem mostrar aviso de verdade. 20 verificacoes locais passaram. Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhum backend; nenhuma alteracao visual no fork (pausa do design); nenhum build disparado.

## Ciclo 20/12/2026 09:52 - rodada (c) admin/assistente: novas tentativas ao provedor
- Novo `recriacao/assistente/vd_assistente_tentativas.py` (original, ESPEC-04): politica local de repetir pedido ao provedor inspirada nos guias atuais de APIs de IA (qoraapi.com; aliahmed.si, 2026) - so falha passageira repete (429/5xx/529/timeout/sem rede), 401/403/404 nunca, espera crescente com jitter completo, teto, orcamento total e Retry-After respeitado; politica fora do repo, sem ler a chave e sem chamar o provedor. 22 verificacoes locais passaram. Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhum backend; nenhuma alteracao visual no fork (pausa do design); nenhum build disparado.
- Commits: codigo 190e243519f581cf02ca7dee230df548e10ec9f8.

## Ciclo 20/12/2026 10:02 — rodada (d) recriação: fonte de captura real na bomba

- Pesquisa: captura atual no Windows (trame.froment.software/docs/capture; OBS DeepWiki): DXGI Desktop Duplication é o caminho rápido e o GDI BitBlt é a queda universal quando a duplicação não está disponível.
- Mudança: novo `recriacao/servidor/vd_servidor_fonte.py` (original, ESPEC-03 §3/§6): fábricas ordenadas injetáveis ligando o backend GDI real na BombaQuadros, recorte de monitor/região, validação de quadro e fechar idempotente; falha fechada se nenhum backend abrir. 17 verificações locais passaram, incluindo interop com bomba/detector/captura simulada reais; prova com tela de verdade fica pra máquina Windows do prestador. Falta: DXGI atrás da mesma fábrica e libvpx/FFmpeg no codificador.
- Commits: código 00ebd50c923d05e8ed5519dc3878025069894bce, README c3c7a0fa08873b182c31fbf09abb875be39bb404.
- Build: nenhum disparado (só segunda 21/12). Nenhuma alteração visual (pausa do design).

## Ciclo horario 20/12/2026 10:12 - rodada (c) admin/assistente

Novo `recriacao/assistente/vd_assistente_concorrencia.py` (original, da ESPEC-04): trava local de sessoes simultaneas do assistente (1 a 4, padrao 1) com dono, batimento de 30 a 600 s e expiracao que libera a vaga, no diretorio de dados do usuario, fora do repo, sem ler a chave. Pesquisa: AnyDesk/TeamViewer tratam sessao simultanea como recurso contado, com uma conexao ativa nos planos de entrada (rustdesk.com/blog; spotsaas, 2026). 21 verificacoes locais passaram. Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design); nenhum build disparado.

## Ciclo 20/12/2026 10:22 — rodada (d) recriação: backend DXGI da fonte

- Pesquisa: Microsoft Learn, DXGI_ERROR (learn.microsoft.com): WAIT_TIMEOUT 0x887A0027 é a tela parada, ACCESS_LOST 0x887A0026 invalida a duplicação e ela precisa ser recriada, não repetida.
- Mudança: novo `recriacao/captura/vd_captura_dxgi_windows.py` (original, ESPEC-03 §3/§6): política do Desktop Duplication com camada baixa injetável — timeout devolve o último quadro bom (sem quadro, `quadro_nao_pronto`), pitch da GPU compactado pro BGRA, acesso perdido recria uma vez e o segundo falha fechado, rotação recusada, quadro inválido recusado, fechar idempotente; a camada COM via ctypes nasce falhando fechado neste ambiente, prova com GPU de verdade fica pra máquina Windows do prestador. `vd_servidor_fonte.py` agora tenta DXGI antes do GDI. 21 verificações locais passaram. Nenhuma função/opção/chave/FFI do produto alterada; nenhuma alteração visual no fork (pausa do design).
- Commits: código 4c75c56, fonte 5133ac0, README captura ca4849a, README servidor d9270b4.
- Build: nenhum disparado (só segunda 21/12).

## Ciclo 20/12/2026 10:32 — rodada (c) admin/assistente: lista de aparelhos

- Pesquisa: TeamViewer, Block and allowlist (teamviewer.com): aparelho bloqueado nao conecta e, no modo so permitidos, so quem esta na lista entra. Ideia aplicada por aparelho atendido, nao por conexao.
- Mudanca: novo `recriacao/assistente/vd_assistente_aparelhos.py` (original, da ESPEC-04): lista local no diretorio de dados do usuario, fora do repo — modo aberto (padrao) ou restrito (so permitidos), bloqueio vence permissao, teto de 200 por lista, motivo/rotulo com cara de segredo recusados, `pode_agir()` so consulta e arquivo com campo de segredo ignorado; o modulo nunca le a chave nem chama o provedor. 21 verificacoes locais passaram. README do assistente atualizado (item 51). Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhum backend; nenhuma alteracao visual no fork (pausa do design).
- Commits: codigo dd613ed, README 154ea98.
- Build: nenhum disparado (so segunda 21/12).

## Ciclo 20/12/2026 10:42 — rodada (d) recriação: backend libvpx/FFmpeg do codificador

- Pesquisa: documentação do libvpx/FFmpeg (ffmpeg.org, lista ffmpeg-devel; webm/libvpx vpx_encoder.h): VP9 em tempo real usa deadline realtime, lag desligado e o quadro-chave forçado é o flag VPX_EFLAG_FORCE_KF.
- Mudança: novo `recriacao/servidor/vd_servidor_codec_real.py` (original, ESPEC-03 §3/§6): FabricaCodecReal atrás do CodificadorServidor — conversão BGRA->I420 pura, comando FFmpeg por codec em tempo real, chave forçada reiniciando o processo, executor injetável com padrão falhando fechado sem ffmpeg. 30 verificações locais passaram, incluindo interop com o codificador real. Nenhuma função/opção/chave/FFI do produto alterada; nenhuma alteração visual no fork (pausa do design).
- Build: nenhum disparado (só segunda 21/12).

## Ciclo 20/12/2026 10:52 — rodada (c) admin/assistente: foco da sessao

- Pesquisa: TeamViewer Tia Troubleshooting (teamviewer.com, set/2026): o assistente trabalha a partir do problema declarado da sessao, investiga aquela causa e valida aquele resultado, com o especialista aprovando.
- Mudanca: novo `recriacao/assistente/vd_assistente_foco.py` (original, da ESPEC-04): objetivo declarado por sessao no diretorio de dados do usuario, fora do repo — 1 a 12 termos, pedido so entra dentro do foco, ampliar e explicito, sem foco nada entra, segredo recusado e o modulo nunca le a chave nem chama o provedor. 19 verificacoes locais passaram. README do assistente atualizado (item 52). Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhum backend; nenhuma alteracao visual no fork (pausa do design).
- Commits: codigo de6fdb8, README d2ef6c5.
- Build: nenhum disparado (so segunda 21/12).

## Ciclo 20/12/2026 11:02 — rodada (d) recriacao: codecs reais do cliente

- Pesquisa: documentacao do FFmpeg (ffmpeg.org/ffmpeg-all.html): decodificadores libvpx/libopus, saida rawvideo e pcm_s16le.
- Mudanca: novo `recriacao/cliente/vd_cliente_codec_real.py` (original, ESPEC-03 §3/§6): FabricaVideoReal atras do DecodificadorCliente (conversao I420->BGRA pura, comando FFmpeg por codec) e FabricaAudioReal atras do TocadorAudioCliente (libopus, ocultar em silencio), executor injetavel com padrao falhando fechado sem ffmpeg. 16 verificacoes locais passaram, incluindo interop com decodificador e tocador reais; prova com FFmpeg de verdade fica pra maquina do prestador. Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design).
- Commits: codigo c218d5ae0cd4dbdf0e3da294bde29507bfd16e9f, README d0f7654714a0951f96ac831cb85d07dd9522d4bb.
- Build: nenhum disparado (so segunda 21/12).

## Ciclo 20/12/2026 11:12 — rodada (c) admin/assistente: integridade dos arquivos do assistente

- Pesquisa: TeamViewer, politicas de seguranca (teamviewer.com): mudancas de configuracao protegidas por direitos de administrador; TeamViewer Tensor, log de eventos com retencao fixa de um ano (micronuage.ca, nov/2026). Ideia aplicada: o estado local do assistente ganha conferencia propria, ajustavel e local.
- Mudanca: novo `recriacao/assistente/vd_assistente_integridade.py` (original, da ESPEC-04): manifesto sha256 dos arquivos de estado do assistente no diretorio de dados do usuario, fora do repo — `conferir()` so aponta mudado, sumido ou novo, sem corrigir nada sozinho, e nome com cara de segredo nunca entra no manifesto; o modulo nunca le a chave nem chama o provedor. 12 verificacoes locais passaram. README do assistente atualizado (item 53; o item chegou a sair como faxina por engano e foi corrigido na mesma rodada, porque limpeza e retencao ja existiam). Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhum backend; nenhuma alteracao visual no fork (pausa do design).
- Commits: codigo 4dd48aa, README d837585.
- Build: nenhum disparado (so segunda 21/12).

## Ciclo 20/12/2026 11:22 — rodada (d) recriacao: superficie de textura do cliente
- Novo `recriacao/cliente/vd_cliente_superficie.py` (original, ESPEC-03 §3/§6 + docs Flutter TextureRegistry): SuperficieTextura no contrato `apresentar(quadro, destino, cursor)` do renderizador, registro preguicoso BGRA8888, troca de dimensao desregistra e registra de novo, entregar + marcar disponivel por quadro, registrador injetavel com dry-run padrao (so metadados), falha do registrador fecha fechado, fechar desregistra e e idempotente. 23 verificacoes locais passaram, incluindo interop com o RenderizadorCliente real; prova com registro de texturas de verdade fica pra maquina do prestador. Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design); nenhum build disparado.

## Ciclo 20/12/2026 11:32 - rodada (c) admin/assistente: idioma das respostas
- Novo `recriacao/assistente/vd_assistente_idioma.py` (original, ESPEC-04 + TeamViewer Session Insights, teamviewer.com: idioma padrao dos resumos de IA trocavel nas Admin settings): pt-BR de padrao, en e es aceitos com aliases, outro idioma recusado com a lista, seguir o sistema explicito resolvido na consulta e caindo pro padrao, troca so conta ao mudar, segredo recusado e arquivo com campo de segredo ignorado. 18 verificacoes locais passaram. README do assistente atualizado (item 54). Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhum backend; nenhuma alteracao visual no fork (pausa do design).
- Commits: codigo 12c5bd43d80b40267052d4aef733b82e00196d0b, README 0e865b23a3e45ab0a9602c47d2767632691366ee.
- Build: nenhum disparado (so segunda 21/12).

## Rodada manual 20/12/2026 11:38 - recriacao: grupo session da ponte FFI ligado
- Novo `recriacao/ponte/vd_ponte_sessao.py` (original, ESPEC-01 secao 6): BackendSessao liga o ClienteSessao recriado atras do inventario da ponte, 11 funcoes session_* (iniciar, receber, estado sincrona, encerrar, assinar/cancelar servico, trocar monitor, test_delay, enviar entrada/clipboard/arquivo); cada sessao guarda o cliente real e a funcao entregar pro transporte; senha e prova nunca passam pela ponte; toda funcao devolve a visao local segura. 19 verificacoes locais passaram, incluindo login completo atraves da ponte contra o ServidorSessao real e senha errada recusada. README da ponte atualizado. Grupos main, cm e util seguem pendentes. Nenhuma alteracao visual no fork (pausa do design).
- Commits: codigo+README 6f021bbe466691c01634c9527b5f1830318fe863.
- Build: nenhum disparado (so segunda 21/12).

## Ciclo 20/12/2026 11:42 — rodada (d) recriacao: grupo main da ponte FFI ligado
- Novo `recriacao/ponte/vd_ponte_principal.py` (original, ESPEC-01 secao 6 + DeepWiki/codevetter do RustDesk upstream: grupo main e a janela principal e o estado global): BackendPrincipal liga ConfigAparelho e Identidade reais atras do inventario, 10 funcoes main_* (versao, estado, meu ID, UUID, identidade publica, opcoes/opcao sincronas; definir opcao, definir opcoes em lote atomico e trocar ID assincronas); so a parte publica da identidade sai, opcao com cara de segredo ou desconhecida recusada e escrita que falha restaura o anterior. 23 verificacoes locais passaram com os nucleos reais da fundacao. README da ponte atualizado; faltam os grupos cm e util. Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design).
- Commits: codigo 955ba49, README 4bcbac4.
- Build: nenhum disparado (so segunda 21/12).

## Ciclo 20/12/2026 11:52 — rodada (c) admin/assistente: portao de confianca do assistente
- Novo `recriacao/assistente/vd_assistente_confianca.py` (original, da ESPEC-04): limiares locais de confianca no diretorio de dados do usuario, fora do repo — agir a partir de 90%, rascunho pra confirmar a partir de 70%, abaixo disso escalar pra humano; categoria de risco aperta o limiar de agir (acao +5, irreversivel +10); decisao so consulta, registro conta por decisao, segredo recusado e o modulo nunca le a chave. 26 verificacoes locais passaram. README do assistente atualizado (item 55). Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhum backend; nenhuma alteracao visual no fork (pausa do design).
- Commits: codigo b12f201, README 314b0c9.
- Build: nenhum disparado (so segunda 21/12).

## Ciclo 20/12/2026 12:02 — rodada (d) recriacao: grupo cm da ponte FFI ligado
- Novo `recriacao/ponte/vd_ponte_cm.py` (original, ESPEC-01 secao 6 + ESPEC-05 painel do CM): BackendCM liga o ServidorSessao real atras do inventario, 8 funcoes cm_* (listar, estado, detalhe e auditoria sincronas; aprovar, recusar, encerrar e encerrar todas assincronas); conexao enderecada pelo identificador da propria visao do CM com falha fechada pra desconhecida, aprovar so em aguardando_aprovacao sem inventar fora do estado, respostas pro par pela funcao entregar injetavel, motivo com cara de segredo recusado e auditoria limitada sem senha nem prova. 23 verificacoes locais passaram com o nucleo real. README da ponte atualizado; falta so o grupo util (a grade de permissoes editavel do CM depende de ajuste ao vivo no nucleo). Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design).
- Build: nenhum disparado (so segunda 21/12).

## Ciclo 20/12/2026 12:12 — rodada (c) admin/assistente: teto de tokens do assistente
- Novo `recriacao/assistente/vd_assistente_tokens.py` (original, ESPEC-04 + Workato/Google Agent Gateway, orcamentos de tokens de IA com teto por pedido e alerta antes do teto, dez/2026): teto estimado por pedido (padrao 8000) e por sessao (padrao 50000) no diretorio de dados do usuario, fora do repo, estimativa declarada de 4 caracteres por token, alerta na fracao configurada, decisao so consulta e registro so conta se couber, segredo recusado e o modulo nunca le a chave. 21 verificacoes locais passaram. README do assistente atualizado (item 56). Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhum backend; nenhuma alteracao visual no fork (pausa do design).
- Commits: codigo aad167e, README 48babb8.
- Build: nenhum disparado (so segunda 21/12).

## Ciclo 20/12/2026 12:22 — ponte FFI: grupo util ligado (recriacao)

- Novo `recriacao/ponte/vd_ponte_util.py`: BackendUtil com 10 funcoes util_* atras do inventario (versao, plataforma, verificacoes por sondas injetaveis com padrao fechado, traducao por catalogo injetavel, ambiente de lista fechada; acoes de instalar/servico por executor injetavel com dry-run padrao). 17 verificacoes locais passaram com a PonteFFI real. Frente da ponte FFI fechada nos 4 grupos; resta so a grade de permissoes editavel do CM, que depende de ajuste ao vivo no nucleo. Nenhum build disparado.

## Ciclo 20/12/2026 12:32 — assistente: trava anti-repeticao (admin/assistente)

- Novo `recriacao/assistente/vd_assistente_repeticao.py` (original, da ESPEC-04): impressao do pedido normalizado (sem caixa, acento nem pontuacao), teto de repeticoes iguais por sessao (padrao 3, faixa 2 a 10) que trava o pedido naquela sessao, ciclo de dois pedidos alternados seis vezes tambem trava, liberar so do prestador zerando aquele pedido, encerrar a sessao apaga o historico dela; estado em `assistente-repeticao.json` no diretorio de dados do usuario, fora do repo, segredo recusado e o modulo nunca le a chave nem chama o provedor. Fonte: guardrails anti-loop de agentes de IA (learnaiengineering.dev; bnxt.ai, 2026): deduplicacao em codigo, fora do modelo. 22 verificacoes locais passaram. README do assistente atualizado (item 57). Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhum backend; nenhuma alteracao visual no fork (pausa do design).
- Commits: codigo 6a06030, README 6ac298a.
- Build: nenhum disparado (so segunda 21/12).

## Ciclo 20/12/2026 12:42 — rodada (d) recriacao: grade de permissoes editavel do CM

- Nucleo `recriacao/servidor/vd_servidor_sessao.py`: `definir_permissoes()` do operador (chamada local, nunca mensagem do par) + `validar_grade_permissoes()` + `permissoes_teto` na sessao e na visao do CM: em aguardando_aprovacao edita as permissoes pendentes, na ativa vale na hora avisando o par com `permissoes_atualizadas`, sempre dentro do teto concedido no login (desconhecida ou fora do teto = ValueError e nada muda; somente-ver nasce com teto vazio). Ponte `recriacao/ponte/vd_ponte_cm.py`: nova `cm_definir_permissoes` assincrona (grupo cm com 9 funcoes), aviso ao par pela `entregar`. Fonte: AnyDesk Session Permission Profiles e Permission Management (anydesk.com): permissoes ajustaveis antes e durante a sessao, sem passar do que o aparelho concedeu. 24 verificacoes locais passaram com nucleo e ponte reais (efeito imediato no servico de entrada incluido). Com isso a ponte FFI fecha a ultima pendencia prevista. Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design).
- Commits: nucleo 8ca5f25, ponte 5dc799e, README servidor 8f62c55, README ponte acf5f1b.
- Build: nenhum disparado (so segunda 21/12).

## Ciclo 20/12/2026 12:52 \u2014 rodada (c) admin/assistente: disjuntor do provedor do assistente
- Novo `recriacao/assistente/vd_assistente_disjuntor.py` (original, da ESPEC-04): disjuntor local no diretorio de dados do usuario, fora do repo \u2014 fechado passa, 3 falhas seguidas (faixa 2 a 10) abrem e recusam na hora, espera de 300 s (faixa 30 a 1800), meio-aberto com uma sondagem por vez, sondagem boa fecha, ruim reabre, rearmar manual so do prestador, segredo recusado e o modulo nunca le a chave nem chama o provedor. Fonte: padrao circuit breaker pra APIs de IA (aicassindra.com, ADK circuit breaker; aierrorhub.com, Circuit Breakers for AI APIs, 2026). 25 verificacoes locais passaram. README do assistente atualizado (item 58). Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhum backend; nenhuma alteracao visual no fork (pausa do design).
- Commits: codigo b0ad7e6, README 8daf810.
- Build: nenhum disparado (so segunda 21/12).

## Ciclo 20/12/2026 13:02 — rodada (d) recriacao: modos de teclado da injecao

- Novo `recriacao/captura/vd_injecao_teclado.py` (original, ESPEC-03 secao 4 + docs publicas dos modos de teclado do RustDesk upstream 1.5.4): preferencias mapa/traduzido/legado guardadas no diretorio de dados do usuario, fora do repo — padrao mapa, modo por aparelho vence o padrao, segredo recusado e arquivo com segredo ignorado; decisao por evento (traduzido vira texto so pra imprimivel sem Ctrl/Alt/Meta, com queda pro mapa; legado por caractere, especiais por codigo; soltar nunca vira texto), `aplicar()` no ServicoEntrada real e `VigiaPeriodico` chamando o vigia. 22 verificacoes locais passaram. Pendencia da captura que resta: backends de injecao macOS/Linux/Android. Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design).
- Commits: codigo 4295f9d, README d1e4f26.
- Build: nenhum disparado (so segunda 21/12).

## Ciclo 20/12/2026 13:12 — rodada (c) admin/assistente: disjuntor ligado na ponte do assistente

- `recriacao/assistente/vd_assistente_ponte.py` ligado no disjuntor (original, da ESPEC-04): a ponte consulta o disjuntor antes de cada pedido — aberto recusa na hora sem tocar no controlador, meio-aberto marca a sondagem unica —, o estado da ponte traz a situacao do disjuntor e o resultado de uma chamada real ao provedor volta por `registrar_resultado_provedor()` (o controlador dry-run nao conta como sucesso nem falha do provedor). Fonte: TeamViewer Tensor, Conditional Access (teamviewer.com: negar por padrao, so passa o que a regra libera) e o padrao circuit breaker ja registrado no item 58. 13 verificacoes locais passaram, incluindo recusa sem log novo no controlador e sondagem boa fechando/ruim reabrindo. README do assistente atualizado (item 58). Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhum backend; nenhuma alteracao visual no fork (pausa do design).
- Commits: codigo a0e33c2, README c97a06d.
- Build: nenhum disparado (so segunda 21/12).


## Ciclo 20/12/2026 13:22 — rodada (d) recriacao: backends de injecao macOS/Linux/Android

- Novo `recriacao/captura/vd_injecao_posix.py` (original, ESPEC-03 secao 4): InjetorMacOS (CGEvent), InjetorX11 (XTest), InjetorWayland (uinput) e InjetorAndroid (acessibilidade) atras da interface Injetor, camada baixa injetavel com padrao falhando fechado, guardas de plataforma, coordenadas presas, Android recusando tecla fisica em vez de fingir. Fonte: docs publicas CGEvent/XTest/uinput e acessibilidade Android. 35 verificacoes locais passaram, incluindo interop com o ServicoEntrada real; prova nativa fica pra maquina de cada plataforma. Frente de injecao fechada nas plataformas previstas. Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design).
- Commits: codigo cbef931, README 37553cf.
- Build: nenhum disparado (so segunda 21/12).

## Ciclo 20/12/2026 13:32 — rodada (c) admin/assistente: latencia do provedor

- Novo `recriacao/assistente/vd_assistente_latencia.py` (original, da ESPEC-04): guarda local de latencia no diretorio de dados do usuario, fora do repo — amostras de duracao por modelo (teto 200), media/p50/p95/maximo, teto do p95 (padrao 8000 ms) com minimo de amostras pra julgar, situacao sem amostras/insuficiente/dentro/lento e aviso contado so na virada pra lento; so avisa, nunca bloqueia pedido, segredo recusado e arquivo com campo de segredo ignorado; nunca le a chave nem chama o provedor. Fonte: guias de SLO de agentes de IA 2026 (dev.to; mmntm.net): p95, nao a media, como meta de tempo de resposta. 21 verificacoes locais passaram. README do assistente atualizado (item 59). Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhum backend; nenhuma alteracao visual no fork (pausa do design).
- Commits: codigo 3ed73e5e2b537dd578c1ae6962cd083746de09c4, README b0e0f9f44f4ac8482c1db31a04193b0d9f1c08e3.
- Build: nenhum disparado (so segunda 21/12).

## Rodada manual 20/12/2026 13:31 - revisao de qualidade com 6 agentes + detector de semelhanca
- Pedido do Leozera: pesquisar as melhores skills de melhoria de codigo, passar a recriacao num detector contra o original e revisar a qualidade inteira com 6 agentes em paralelo.
- Skills: lista de 15 regras salva em hidden_files/ciclo/QUALIDADE-REGRAS.md (skills locais de verificacao + quality-common/engineering-code-quality/code-quality externas; catalogo local nao tem skill dedicada de clean code pra Python/Dart).
- Detector (125 arquivos da recriacao x 221 do upstream publico): blocos de 5 linhas 0,0% em todas as areas; linhas iguais 1,0% no total (propriedades de uma linha do Flutter na interface); sequencias de 8 tokens 0,04%. Nenhuma copia literal. Relatorio em files/detector-semelhanca-recriacao.md.
- Qualidade: transporte/servidor 3 imports mortos removidos (9978213, 4b7decc); assistente 2 imports mortos (176e892, af405b4); captura com docstrings e organizacao (588bf4f); ponte 1 variavel morta (561770a) com o teste de integracao passando nas 19 verificacoes; fundacao, cliente e extras limpos. Interface Dart: 2 observacoes pendentes da decisao do Leozera (enums com nome repetido entre arquivos e nomes em ingles na fundacao), sem renomear API publica por conta propria.
- Nenhum build disparado; nenhuma alteracao visual no fork (pausa do design).

## Rodada manual 20/12/2026 13:40 - interface recriada renomeada (decisao do Leozera)
- Enums duplicados resolvidos: VdTipoConexao da home virou VdModoConexao; os da sessao ganharam sufixo Sessao (Visualizacao, Rolagem, QualidadeImagem). Nomes em ingles viraram pt-BR: VdCores, VdRaios, VdEspacamentos, VdDuracoes, VdTipografia, VdTema, VdBotaoPrimario/Secundario, VdSecaoRecentes, VdAbaJanela/VdBarraAbasJanela, VdCabecalhoConteudo, VdAbaPar/VdAbasPar, VdStatusServico (naoPronto/conectando/pronto), incluindo os membros dos tokens.
- 14 arquivos Dart + README atualizados; verificacao: zero nome antigo, zero duplicado de topo, delimitadores balanceados. Nenhum build; nenhuma mudanca de comportamento.

## Ciclo 20/12/2026 13:42 — rodada (d) recriacao: backend WebRTC real

- Novo `recriacao/transporte/vd_webrtc_backend.py` (original, ESPEC-02 + docs do aiortc): BackendWebRTCReal atras da TentativaWebRTC, fabrica de par injetavel, SDP/candidato validados, segredo recusado, fechar idempotente; fabrica padrao falha fechado (sem aiortc ou sem a ponte asyncio dedicada). 14 verificacoes locais passaram, incluindo interop com a sinalizacao real; prova com aiortc fica pra maquina do prestador.
- Commits: codigo f7e7eb7b9bb8bea3f576d814d153af62c89c2038, README 0aecd3f3daa792d86276bd2995a572675719a4d8. Nenhum build; nenhuma alteracao visual (pausa do design).

## Inspecao forense de rastro 20/12/2026 (6 agentes, ordem do Leozera)
- Comparacao da recriacao inteira contra o upstream publico e o Freefall: fundacao, captura, transporte, servidor, cliente e assistente/extras SEM nenhum rastro textual (zero string, comentario, identificador ou constante copiada; constantes proprias divergem do original).
- Ponte limpa (inventario em pt-BR). Interface: 2 rastros reais achados e corrigidos: incomingOnly virou somenteEntrada (8fbd084, 6c09a93) e o rotulo 'Connection Manager' virou 'Gerenciador de conexoes' (6d6eec8).
- Pendentes da decisao do Leozera: portas padrao 21116/21117/21118 (funcionais, interoperabilidade com o servidor atual); a string 'Baseado no RustDesk' no Sobre da interface recriada (a ESPEC-05 manda manter); mencoes documentais (nomes de mensagens do protocolo no README da fundacao, citacoes de estudo no assistente) e os aliases map/translate/legacy.
- Regua da inspecao registrada em hidden_files/ciclo/QUALIDADE-REGRAS.md (secao Inspecao de rastro).

## Limpeza pos-inspecao 20/12/2026 (decisao do Leozera)
- Na recriacao: saiu o 'Baseado no RustDesk' do Sobre (virou selo Virtux Tech), sairam as mencoes documentais (protocolos no README da fundacao, Freefall e concorrentes nos docs do assistente/extras) e os aliases em ingles dos modos de teclado (map/translate/legacy recusados; so pt-BR). ESPEC-05 corrigida. O fork nao foi tocado: la a atribuicao e exigencia da licenca.

## Ciclo 20/12/2026 13:52 — rodada (c) admin/assistente: erros do provedor por categoria

- Novo `recriacao/assistente/vd_assistente_erros.py` (original, da ESPEC-04): registro local de erros do provedor no diretorio de dados do usuario, fora do repo — 8 categorias conhecidas nas mesmas regras do teste de conexao (status HTTP traduzido por `classificar_status()`), contagem por categoria e por modelo, teto de 200 guardados, ultima ocorrencia e o tipo mais frequente em linguagem simples; segredo recusado e arquivo com campo de segredo ignorado; so conta e ranqueia, nunca bloqueia, nunca le a chave nem chama o provedor. Fonte: guias de analise de erros de agentes de IA 2026 (botgauge.com; joinai.com): agrupar, contar e ranquear falhas por tipo. 22 verificacoes locais passaram. README do assistente atualizado (item 60). Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhum backend; nenhuma alteracao visual no fork (pausa do design).
- Build: nenhum disparado (so segunda 21/12).

## Ciclo 20/12/2026 14:02 — rodada (d) recriacao: ponte asyncio do aiortc

- Novo `recriacao/transporte/vd_webrtc_aiortc.py` (original, ESPEC-02 + docs do aiortc): a ponte que faltava atras da fabrica do backend WebRTC — fio dedicado com o laco asyncio da conexao, chamadas sincronas do contrato entregando corrotinas com prazo (padrao 30 s, estourou cancela e falha fechado), fabrica padrao montando o RTCPeerConnection no laco e falhando fechado sem a biblioteca, conversor de candidato pelo parser publico do aiortc (injetavel), segredo recusado e fechar idempotente. 16 verificacoes locais passaram, incluindo interop com o BackendWebRTCReal e a TentativaWebRTC reais sobre um par assincrono de mentira com corrotinas de verdade; prova com aiortc de verdade fica pra maquina do prestador. README do transporte atualizado (pendencia riscada). Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual no fork (pausa do design).
- Commits: codigo 0538994d56e1699e630b946afaea857dea709e5c, README 7104eecab380c396a8a5be7cc7a959c4e3d4b342. Nenhum build disparado (so segunda 21/12).

## Ciclo 20/12/2026 14:22 — rodada (d) recriacao: sondagem UDP real do NAT

- Novo `recriacao/transporte/vd_encontro_nat_udp.py` (original, ESPEC-02 + RFC 5389/5780): a peca que faltava atras da injecao do TesteNat — pedido de ligacao STUN de 20 bytes com transacao aleatoria, um unico soquete UDP compartilhado pros dois servidores, leitura do XOR-MAPPED-ADDRESS com queda pro MAPPED-ADDRESS, fabrica de soquete injetavel e falha devolvendo None. 15 verificacoes locais passaram, incluindo classificacao de ponta a ponta com o TesteNat real; prova com UDP de verdade fica pra maquina do prestador. README do transporte atualizado. Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual (pausa do design).
- Commits: codigo 709aaa2886b30b4cd1c4650885f7c1910921b7d6, README 0e460eb80224c992c967d878fe69274444039d74. Nenhum build disparado (so segunda 21/12).

## Ciclo 20/12/2026 14:32 — rodada (c) admin/assistente: escalacao pra humano

- Novo `recriacao/assistente/vd_assistente_escalacao.py` (original, ESPEC-04): passagem pra uma pessoa por sinais observaveis decididos antes (guias pairhelp.com e echatai.com, 2026) — imediatos escalam no primeiro registro, contaveis ao teto de repeticoes da sessao (padrao 3), contexto curto congelado ao escalar, resolver limpa a contagem; estado no diretorio de dados do usuario, fora do repo, nunca le a chave. 23 verificacoes locais passaram. README do assistente atualizado (item 62). Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhum backend; nenhuma alteracao visual (pausa do design).
- Commits: codigo 629e6053203ec047a890f69581212dc8938b62e6, README 7ef5a49dd9d9684a692fdcd024fcfa7630c24976. Nenhum build disparado (so segunda 21/12).

## Ciclo 20/12/2026 14:42 — rodada (d) recriacao: descoberta na rede local

- Novo `recriacao/transporte/vd_descoberta_lan.py` (original, ESPEC-02 + descoberta LAN publica do RustDesk via DeepWiki: aparelho escuta sondagem por difusao UDP e, com a descoberta ligada, responde com ID, nome e plataforma): sondagem por difusao, anuncio publico validado (identificador, nome, plataforma, porta, versao), desligada nao responde nem sonda, proprio aparelho fora da propria lista, repetido atualiza sem duplicar, entrada vence pelo prazo (padrao 120 s), transporte injetavel falhando fechado e segredo recusado. 32 verificacoes locais passaram com transporte falso; prova por difusao de verdade fica pra maquina do prestador. E o nucleo que faltava pras funcoes de descoberta da ponte. README do transporte atualizado. Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual (pausa do design).
- Commits: codigo 7ad61dd9fe342efa920498404e49f5dfe0334599, README 9ce6e835079701b71ea0149815675f793741cd68. Nenhum build disparado (so segunda 21/12).

## 20/12/2026 14:52 - ciclo (c) admin/assistente: rotacao da chave de API
- Pesquisa: guias de rotacao de chaves de API (keysquid.com e cloud.net.sa, dez/2026): trocar a chave de IA a cada 90 dias e na hora se houver suspeita de vazamento. Ideia aplicada: o painel avisa pela IDADE da chave, sem nunca ver a chave.
- Mudanca: novo `recriacao/assistente/vd_assistente_rotacao.py` (original, da ESPEC-04) - guarda local SO da data em que a chave atual foi guardada, no diretorio de dados do usuario, fora do repo: prazo configuravel (padrao 90 dias, faixa 0 a 365, 0 = sem aviso), situacao sem_registro/em_dia/perto_de_vencer (80% do prazo)/vencida/sem_aviso, registrar_troca() conta as trocas, registrar_primeira() e esquecer(); segredo recusado, arquivo com segredo ignorado, nunca le a chave nem chama o provedor. 14 verificacoes locais passaram. README do assistente atualizado (item 63). Nenhuma funcao/opcao/chave/FFI alterada; nenhum backend; nenhuma alteracao visual (pausa do design).
- Commits: codigo 0fc558f4c474c783d529c33fe795e338c925252e, README 67c818cff9240784010ac11ab0c2509f7e0e792f. Nenhum build disparado (so segunda 21/12).

## Ciclo 20/12/2026 15:02 — rodada (d) recriacao: transporte UDP de difusao da descoberta LAN
- Novo `recriacao/transporte/vd_descoberta_lan_udp.py` (original, ESPEC-02): volta UDP em torno do nucleo de descoberta, soquete com difusao (fabrica injetavel), fio de leitura com origem, teto 4096, fechar idempotente. 16 verificacoes locais passaram com soquetes falsos, incluindo interop com dois nucleos reais; prova por difusao de verdade fica pra rede do prestador.
- Commits: codigo cb7c032, README 923842e. Sem build; sem alteracao visual (pausa do design).

## Ciclo 20/12/2026 15:12 — rodada (c) admin/assistente: parametros de geracao do modelo
- Pesquisa: guias de parametros de geracao de modelos de IA (notas de provedores sobre temperatura/top_p/max tokens, dez/2026): temperatura baixa deixa a resposta previsivel pra diagnostico, top_p limita os candidatos, teto de saida limita tamanho e custo, e a recomendacao e ajustar temperatura OU top_p por vez.
- Mudanca: novo `recriacao/assistente/vd_assistente_geracao.py` (original, da ESPEC-04) — parametros de geracao no diretorio de dados do usuario, fora do repo: perfis preciso/equilibrado/criativo, ajuste fino validado (temperatura 0 a 2, top_p 0 a 1, saida 128 a 32768, semente opcional), manual vira personalizado, avisos sem bloquear, segredo recusado, nunca le a chave nem chama o provedor. 21 verificacoes locais passaram. README do assistente atualizado (item 64). Nenhuma funcao/opcao/chave/FFI alterada; nenhum backend; nenhuma alteracao visual (pausa do design).
- Commits: codigo 8756379241f2abdc22ddb110597e3b68368f9c19, README a6ba81a6e03e5497b19292bb4fe3fbf4801a2df1. Nenhum build disparado (so segunda 21/12).

## Ciclo 20/12/2026 15:22 — rodada (d) recriação: descoberta LAN ligada na ponte
- Novo `recriacao/ponte/vd_ponte_descoberta.py` (original, ESPEC-01 §6 + ESPEC-02): BackendDescoberta liga o núcleo DescobertaLan real atrás do inventário da ponte — 6 funções main_* (estado e pares descobertos síncronas; sondar, definir ligada, esquecer par e limpar assíncronas), sem núcleo falha fechado, identificador validado, só dado público da rede local. Fonte: DeepWiki do RustDesk (módulo lan: descoberta por difusão UDP respondendo ID, nome e plataforma quando ligada). 23 verificações locais passaram, incluindo sondagem por difusão e anúncio de ponta a ponta com o núcleo real. README da ponte atualizado (descoberta riscada das pendências; nota velha da grade do CM corrigida). Nenhuma função/opção/chave/FFI do produto alterada; nenhuma alteração visual (pausa do design).
- Commits: ver LOG do ciclo. Nenhum build disparado (só segunda 21/12).

## Ciclo 20/12/2026 15:32 — rodada (c) admin/assistente: instrucoes fixas do prestador
- Pesquisa: paines de instrucoes personalizadas de assistentes de IA (Custom Instructions do ChatGPT, instrucoes de conta do Claude, painel avancado da Strategy, guias dez/2026): texto permanente em blocos papel/contexto/formato/limites, curto e sem contradicao, vale pra toda conversa.
- Novo `recriacao/assistente/vd_assistente_instrucoes.py` (original, da ESPEC-04) — quatro blocos nomeados com teto de 800 por bloco e 2000 no total no diretorio de dados do usuario, fora do repo, montagem em ordem fixa com rotulo, aviso de contradicao por palavras opostas e de falta do papel, segredo recusado, nunca le a chave nem chama o provedor. 12 verificacoes locais passaram. README do assistente atualizado (item 65). Nenhuma funcao/opcao/chave/FFI alterada; nenhum backend; nenhuma alteracao visual (pausa do design).
- Commits: codigo e67b0d3311392aa448419563050babe9e6b8f483, README 06a2943f0ff6fe50236e495ce191ef975bc28cea. Nenhum build disparado (so segunda 21/12).

## Ciclo 20/12/2026 15:42 — rodada (d) recriação: pareamento do encontro ligado no relé
- Novo `recriacao/servidor/vd_servidor_rele_encontro.py` (original, ESPEC-02): LigacaoReleEncontro delega criar/apresentar o código de uso único ao ServidorEncontro e, só no pareamento de verdade, registra a sessão no ServidorRele com os dois lados na ordem; endereço público do relé junto das respostas quando informado, segredo recusado antes de consumir o código, falha do registro visível na resposta e em ultimo_erro. Fonte: guias de arquitetura hbbs/hbbr (ssdnodes.com; DeepWiki do rustdesk-server: o pareamento é coordenado pelo servidor de encontro e o relé só carrega a sessão pareada). 21 verificações locais passaram com encontro e relé reais, incluindo repasse de pacote depois da ligação. README do servidor atualizado (pendência do relé riscada; falta só o transporte UDP do relé). Nenhuma função/opção/chave/FFI do produto alterada; nenhuma alteração visual (pausa do design).
- Commits: código 16243f618911358e1cc26cc3a0bc11b52db7b2cb, README f0412f89b060e7c1a3b054c9645916d4a1a25273. Nenhum build disparado (só segunda 21/12).

## Ciclo 20/12/2026 15:52 — rodada (c) admin/assistente: desfazer acoes do assistente
- Pesquisa: guias de rollback de agentes de IA (Basis, "undo button" com compensador, nov/2026; Cynked, "AI Agent Rollback & Recovery Playbook", 2026): classificar cada acao como reversivel/condicional/irreversivel antes de agir, registrar o passo de compensacao antes da acao e desfazer em ordem inversa, falhando fechado sem classificacao.
- Novo `recriacao/assistente/vd_assistente_desfazer.py` (original, da ESPEC-04) — pilha de desfazer por sessao no diretorio de dados do usuario, fora do repo: classificacao obrigatoria, passo de desfazer exigido pra reversivel/condicional e recusado pra irreversivel, teto de 50 por sessao, desfazer devolve o passo sem executar (o painel executa pelo caminho normal com confirmacao), desfazer tudo em ordem inversa parando no irreversivel, segredo recusado, nunca le a chave nem chama o provedor. 20 verificacoes locais passaram. README do assistente atualizado (item 66). Nenhuma funcao/opcao/chave/FFI alterada; nenhum backend; nenhuma alteracao visual (pausa do design).
- Commits: codigo 06a87a328c2c7724c6118394478fd4c61fac88fb, README 23ec5cbf67175bddbd864395c39e31b54869573c. Nenhum build disparado (so segunda 21/12).

## Ciclo 20/12/2026 16:02 (d) recriacao: transporte UDP do rele
- Pesquisa: guias de portas do ecossistema (gig.ovh; beardnetworks.cc): o rele (hbbr) e TCP 21117 e o UDP 21116 e do encontro (hbbs) — a volta UDP do rele entra como extensao da recriacao, nao como copia do desenho.
- Novo `recriacao/servidor/vd_servidor_rele_udp.py` (original, da ESPEC-02) — ServidorReleUdp em torno do mesmo ServidorRele: apresentar amarra a origem ao lado da sessao (outra origem nao sequestra), dados so da origem amarrada com pacote opaco em base64 repassado pelos contadores do nucleo, sair encerra pros dois, invalido/acima do teto/segredo contados e descartados, transporte injetavel com SoqueteUdpReal padrao. 13 verificacoes locais passaram com o nucleo real. README do servidor atualizado (pendencia do rele fechada). Nenhuma funcao/opcao/chave/FFI alterada; nenhuma alteracao visual (pausa do design).
- Commits: codigo ca64dadc7bb2e525cfd81e160ab3fef4e08d32fb, README 3cef2a5e37fc2a014e152e755fd1b504dab69d5a. Nenhum build disparado (so segunda 21/12).

## Ciclo 20/12/2026 16:12 — rodada (c) admin/assistente: verificacao de ambiente local
- Pesquisa: guias de pre-voo de suporte remoto (TeamViewer, base de suporte: conferir o aparelho antes de conectar; guias de readiness de agentes de IA, 2026): a maioria das falhas de sessao e ambiente local (rede, espaco, permissao de captura, ferramenta auxiliar).
- Novo `recriacao/assistente/vd_assistente_ambiente.py` (original, da ESPEC-04) — seis itens conhecidos conferidos por sondas injetaveis na maquina do prestador, obrigatorios padrao rede/espaco_disco/captura_tela, sonda ausente ou que explode falha fechado, obrigatorio bloqueia e opcional so avisa, retrato so com nome/situacao em `assistente-ambiente.json` fora do repo, segredo recusado, nunca le a chave nem chama o provedor. 13 verificacoes locais passaram. README do assistente atualizado (item 67). Nenhuma funcao/opcao/chave/FFI alterada; nenhum backend; nenhuma alteracao visual (pausa do design).
- Commits: codigo 9003e612491fe149724e9722214391e9b82b54f5, README befab4e094f922674a929a6e418967d6ea46ab42. Nenhum build disparado (so segunda 21/12).


## Ciclo 20/12/2026 16:22 — rodada (d) recriacao: catalogo de pares recentes/favoritos + ponte
- Pesquisa: AnyDesk Address Book e TeamViewer Computers & Contacts (support.anydesk.com; teamviewer.com): catalogo de enderecos com favoritos, apelido e grupo pra achar o aparelho sem digitar o ID.
- Novos `recriacao/transporte/vd_pares.py` (CatalogoPares original, ESPEC-02: recentes pelo ultimo uso com teto e favoritos fora da poda, busca, arquivo JSON 0600 fora do repo, segredo recusado/ignorado) e `recriacao/ponte/vd_ponte_pares.py` (BackendPares original, ESPEC-01 §6: 7 funcoes main_* atras da PonteFFI, sem catalogo falha fechado). 21 verificacoes locais passaram com nucleo e ponte reais. READMEs do transporte e da ponte atualizados (pares riscados das pendencias da ponte; restam proxy e servidor de API). Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual (pausa do design).
- Commits: ver LOG do ciclo. Nenhum build disparado (so segunda 21/12).

## Ciclo 20/12/2026 16:32 - rodada (c) admin/assistente: marcadores de momento da sessao
- Pesquisa: TeamViewer Assist AR, base de suporte "Commenting markers & annotations" (teamviewer.com): o especialista marca pontos da sessao e comenta cada marcador pra revisar depois.
- Novo `recriacao/assistente/vd_assistente_marcadores.py` (original, da ESPEC-04) - instante em segundos (0 a 86400), tipo conhecido (erro, decisao, confirmacao, duvida, destaque, outro) e nota curta ate 280, teto de 100 por sessao, lista ordenada com filtro por tipo, remover e limpar a sessao, em `assistente-marcadores.json` fora do repo, segredo recusado, nunca le a chave nem chama o provedor. 23 verificacoes locais passaram. README do assistente atualizado (item 68). Nenhuma funcao/opcao/chave/FFI alterada; nenhum backend; nenhuma alteracao visual (pausa do design).
- Commits: codigo fa1813b3af3d0dfd9bbc616654e3a6a049837e91, README d609f9d4e981e32d92e7107acebc056e7e89e0f9. Nenhum build disparado (so segunda 21/12).

## Ciclo 20/12/2026 16:42 — rodada (d) recriacao: proxy de saida + ponte
- Pesquisa: documentacao publica de rede do RustDesk (rustdesk.com/docs, Settings > Network > Proxy: SOCKS5/Http(s) com usuario e senha opcionais, chaves proxy-username/proxy-password).
- Novos `recriacao/transporte/vd_proxy.py` (ConfigProxy original, ESPEC-02: tipos socks5/http, porta padrao por tipo 1080/8080 e explicita validada, endereco so hospedeiro, destino() ou None desligado, url mascarada, senha SO na memoria do processo e arquivo JSON 0600 fora do repo so com campos publicos, teste por sonda injetavel falhando fechado sem sonda) e `recriacao/ponte/vd_ponte_proxy.py` (BackendProxy original, ESPEC-01 §6: 7 funcoes main_* atras da PonteFFI, senha so pela funcao propria e nunca nas respostas, senha junto de definir recusada). 33 verificacoes locais passaram com nucleo e ponte reais. READMEs do transporte e da ponte atualizados (da ponte resta so o servidor de API). Nenhuma funcao/opcao/chave/FFI do produto alterada; nenhuma alteracao visual (pausa do design).
- Commits: codigo 400ca2ac0001025ef61f0573e19952d1c333feb8, ponte 780629f724c88b6619e6861036bdcb1d9cad996d, README transporte 159802476927ed196d49a80144c099b2699b411a, README ponte 5f3fec8fa4a6e013f12489d2a94773e2abfcfda7. Nenhum build disparado (so segunda 21/12).

## Ciclo 20/12/2026 16:52 — rodada (c) admin/assistente: mascaramento de dados
- Pesquisa: guias de privacidade de IA em suporte (LGPD e redacao antes do envio ao provedor, dez/2026): dado pessoal que nao precisa sair da maquina nao sai; segredo nao se mascara, se recusa.
- Novo `recriacao/assistente/vd_assistente_mascaramento.py` (original, da ESPEC-04) - categorias ligaveis email/cpf/cnpj/telefone/cartao, e-mail so com primeira letra e dominio, numeros so com os dois ultimos digitos, contagem por tipo sem guardar o texto original, segredo recusado, `pode_enviar()` so consulta, em `assistente-mascaramento.json` fora do repo, segredo recusado, nunca le a chave nem chama o provedor. 18 verificacoes locais passaram. README do assistente atualizado (item 69). Nenhuma funcao/opcao/chave/FFI alterada; nenhum backend; nenhuma alteracao visual (pausa do design).
- Commits: codigo 5a449f956828649a99649f03fa4ffe78556ee299, README 4e2279cd4747d19d3847d384212d85d24e1950bc. Nenhum build disparado (so segunda 21/12).

## Ciclo 20/12/2026 17:02 — rodada (d) recriacao: servidor de API ligado na ponte
- Pesquisa: documentacao publica do ecossistema (porta de API 21114 e API local de estado do aparelho).
- Novos `recriacao/transporte/vd_servidor_api.py` (nucleo original: desligado por padrao, ligacao local, externo so com token, token so na memoria, executor injetavel falhando fechado) e `recriacao/ponte/vd_ponte_api.py` (BackendApi com 9 funcoes main_* atras da PonteFFI). READMEs do transporte e da ponte atualizados; com isso as funcoes main da ponte estao fechadas. 21 verificacoes locais passaram. Nenhuma funcao/opcao/chave/FFI alterada; nenhuma alteracao visual (pausa do design).
- Commits: ver LOG do ciclo. Nenhum build disparado (so segunda 21/12).

## Ciclo 20/12/2026 17:12 — rodada (c) admin/assistente: migracao de estado local
- Pesquisa: guias de gestao de custo de IA 2026 (sipi.bot; kynecto.com) levaram primeiro ao tema custo, mas a master ja tinha `vd_assistente_custo.py` de rodada paralela (conferido por leitura, nao duplicado); a frente aberta era versionamento de formato dos arquivos de estado locais.
- Novo `recriacao/assistente/vd_assistente_migracao.py` (original, da ESPEC-04) — versao de formato (`_versao`) dos arquivos `assistente-*.json` fora do repo: versao esperada por arquivo, `pendentes()` so lista, `aplicar()` sobe passo a passo so com passo registrado (sem passo falha fechado sem tocar no arquivo), arquivo mais novo nunca rebaixado, gravacao atomica 0600 e historico; arquivo com segredo nem e lido e passo que devolve segredo e recusado. 21 verificacoes locais passaram. README do assistente atualizado (item 70). Nenhuma funcao/opcao/chave/FFI alterada; nenhum backend; nenhuma alteracao visual (pausa do design).
- Commits: codigo 8517abf00132e7bd8475a1bd010a25f43650f17e, README cb2cc3248cb43b6c5f141a9de52d80f956b29ee3. Nenhum build disparado (so segunda 21/12).

## Ciclo 20/12/2026 17:22 — rodada (d) recriacao: executor HTTP real do servidor de API
- Pesquisa: docs do ecossistema de API do servidor (docs.neode.sk, Server API na porta 21114 com chave em X-API-Key; rotas de leitura de estado dos aparelhos).
- Novo `recriacao/transporte/vd_servidor_api_http.py` (original, ESPEC-01 §6 + ESPEC-02): ExecutorHttpApi atras do contrato do nucleo ServidorApi (iniciar/parar/testar), ThreadingHTTPServer padrao em fio separada, rotas GET /saude publica e /estado//visao com token em X-API-Key ou Bearer delegado ao autorizar() do nucleo e nunca devolvido, estado com segredo nao servido (campos publicos tem_token/tem_senha/tem_chave liberados), 405/404/401/503 fechados, fabrica de servidor e cliente de sonda injetaveis. README do transporte atualizado. 18 verificacoes locais passaram, incluindo HTTP real em localhost. Nenhuma funcao/opcao/chave/FFI alterada; nenhuma alteracao visual (pausa do design).
- Commits: ver LOG do ciclo. Nenhum build disparado (so segunda 21/12).

## Ciclo 20/12/2026 17:32 - rodada (c) admin/assistente: posse do controle da sessao
- Pesquisa: guias de takeover de agentes em sessao remota (rdp-cli, "Watch, Pause and Take Over an AI Agent's Remote Desktop"; AgentConnect, "Watch and take over"): so um detem o controle por vez, a entrada da pessoa toma o controle na hora e, ao devolver, o agente precisa observar a tela de novo antes de agir. Nota: a inatividade, primeira ideia da rodada, ja existia na master (`vd_assistente_inatividade.py`, item 22) - rascunho descartado, nada duplicado.
- Novo `recriacao/assistente/vd_assistente_controle.py` (original, da ESPEC-04) - posse unica (ninguem/assistente/prestador), aluguel curto renovavel do assistente (60 a 3600 s, padrao 600) que vence sozinho, entrada do prestador toma na hora com janela de bloqueio (5 a 300 s, padrao 30), devolucao exige observacao nova, `pode_agir()` so consulta, em `assistente-controle.json` fora do repo, segredo recusado, nunca le a chave nem injeta entrada. 28 verificacoes locais passaram. README do assistente atualizado (item 71). Nenhuma funcao/opcao/chave/FFI alterada; nenhum backend; nenhuma alteracao visual (pausa do design).
- Commits: ver LOG do ciclo. Nenhum build disparado (so segunda 21/12).

## Ciclo 20/12/2026 17:42 - rodada (d) recriacao: eventos em tempo real da ponte
- Pesquisa: guias de sistemas em tempo real (learnmasterypath.com, Real-Time Systems: WebSockets & Pub/Sub; pastlocalhost.com, Polling vs SSE vs WebSockets): empurrao por assinatura pub/sub com retomada por cursor/Last-Event-ID, em vez de a tela perguntar sem parar. Ideia aplicada: fechar a pendencia do README da ponte ("transporte de eventos em tempo real pra tela; hoje e fila local com cursor").
- Novo `recriacao/ponte/vd_ponte_eventos.py` (original, ESPEC-01 secao 6) - TransporteEventos sobre a PonteFFI real: publicar delega a ponte (redacao de segredo incluida) e entrega na hora aos assinantes com filtro por tipo/sessao, replay desde o cursor antes do ao vivo, aguardar() de espera longa no formato de ler_eventos(), erro de assinante isolado com auto-cancelamento no teto (padrao 3), segredo recusado, sem ponte/fechado falha fechado. 28 verificacoes locais passaram. README da ponte atualizado (pendencia riscada). Nenhuma funcao/opcao/chave/FFI alterada; nenhuma alteracao visual (pausa do design).
- Commits: ver LOG do ciclo. Nenhum build disparado (so segunda 21/12).

## Ciclo 20/12/2026 17:52 - rodada (c) admin/assistente: pausa por tela sensivel
- Pesquisa: AnyDesk Screen Privacy / Privacy Mode (support.anydesk.com/screen-privacy): o modo de privacidade esconde o conteudo da sessao e bloqueia entrada e som enquanto ha informacao sensivel na tela. Ideia aplicada ao assistente: janela sensivel em foco pausa o assistente, em vez de ele seguir capturando e agindo.
- Novo `recriacao/assistente/vd_assistente_tela_sensivel.py` (original, da ESPEC-04) - termos de fabrica (banco, login, pagamento, pix e outros) mais ate 50 proprios, comparacao sem caixa nem acento em titulo/processo, deteccao pausa e conta uma vez, estado guarda so o termo que casou (titulo nunca gravado), retomada explicita do prestador so fora da tela sensivel, `pode_agir()` so consulta e parar sempre liberado, em `assistente-tela-sensivel.json` fora do repo, segredo recusado, nunca le a chave. 24 verificacoes locais passaram. README do assistente atualizado (item 72). Nenhuma funcao/opcao/chave/FFI alterada; nenhum backend; nenhuma alteracao visual (pausa do design).
- Commits: ver LOG do ciclo. Nenhum build disparado (so segunda 21/12).

## Ciclo 20/12/2026 18:02 - rodada (d) recriacao: backends de captura POSIX (macOS/Linux)
- Pesquisa: captura do ecossistema de acesso remoto (instagit.com, scrap do RustDesk: X11 SHM, CoreGraphics no macOS, portal PipeWire no Wayland).
- Mudanca: novo `recriacao/captura/vd_captura_posix.py` (original, ESPEC-03 secao 3): Quartz, X11 e Wayland/portal atras da FonteQuadro, camada baixa injetavel falhando fechado, Wayland sem portal autorizado nao captura, sem quadro novo devolve o ultimo bom. 21 verificacoes locais passaram, incluindo interop com o DetectorMudancas real.
- Commits: ver LOG do ciclo. Nenhum build disparado (so segunda 21/12).

## Ciclo 20/12/2026 18:12 - rodada (c) admin/assistente: reautenticacao do prestador
- Pesquisa: comparativos de consentimento e confirmacao em suporte remoto (micronuage.ca, nov/2026, docs oficiais AnyDesk/TeamViewer/Quick Assist) e a pratica de pedir a identidade de novo antes de acao sensivel, mesmo com a sessao aberta. Nota: a primeira ideia da rodada, consentimento do cliente por sessao, ja existia na master (`vd_assistente_consentimento.py`, de rodada paralela, conferido por leitura) - rascunho local descartado, nada duplicado nem sobrescrito.
- Novo `recriacao/assistente/vd_assistente_reautenticacao.py` (original, da ESPEC-04) - PIN local do prestador exigido antes de acao sensivel do assistente: PIN nunca gravado (so resumo sha256 com sal, tempo constante), janela curta de confirmacao (padrao 300 s), 5 erros travam por 300 s, trocar/remover exige o PIN atual, `pode_agir_sensivel()` so consulta, em `assistente-reautenticacao.json` fora do repo (0600), arquivo com segredo ignorado, nunca le a chave. 19 verificacoes locais passaram. README do assistente atualizado (item 73). Nenhuma funcao/opcao/chave/FFI alterada; nenhum backend; nenhuma alteracao visual (pausa do design).
- Commits: ver LOG do ciclo. Nenhum build disparado (so segunda 21/12).

## Ciclo 20/12/2026 18:22 — rodada (d) recriacao: capturador por monitor

- Novo `recriacao/captura/vd_captura_monitores.py` (original, ESPEC-03): um capturador por monitor com indice proprio, fonte sob demanda reutilizada, selecao com padrao no principal, topologia que fecha fonte de monitor sumido ou redimensionado, falha fechado sem fabrica e segredo recusado. 21 verificacoes locais passaram. Nenhuma funcao/opcao/chave/FFI alterada; nenhuma alteracao visual (pausa do design); nenhum build disparado.
- Commits: codigo d8cbed10d0e486b4f9ed25b858e9a265e4573288, README 38d9a4901597cf8ecd7f8dc8ef3b23d6b6b2602f.

## Ciclo 20/12/2026 18:32 - rodada (c) admin/assistente: plano aprovado antes de executar
- Pesquisa: guias de agentes com humano no circuito (aigentmode.com, "Human in the loop: add approval steps to AI agents", dez/2026): alem de aprovar cada acao, existe aprovar o PLANO inteiro - o agente escreve os passos, a pessoa revisa, edita ou recusa, e so entao ele roda; editar o plano depois de aprovado exige aprovacao nova.
- Novo `recriacao/assistente/vd_assistente_plano.py` (original, da ESPEC-04) - plano de 1 a 20 passos (passo sensivel marcavel), rascunho -> aguardando -> aprovado, aprovacao amarrada ao texto exato por impressao sha256 (editar/remover desfaz a aprovacao e zera o progresso), conclusao so na ordem, falha no passo atual com motivo, recusa com motivo, totais; em `assistente-plano.json` fora do repo (0600), segredo recusado, nunca le a chave nem executa passo nenhum. 26 verificacoes locais passaram. README do assistente atualizado (item 74). Nenhuma funcao/opcao/chave/FFI alterada; nenhum backend; nenhuma alteracao visual (pausa do design).
- Commits: ver LOG do ciclo. Nenhum build disparado (so segunda 21/12).

## Ciclo 20/12/2026 18:42 - rodada (d) recriacao: laco de captura com tente de novo e FPS adaptativo
- Pesquisa: guias de captura DXGI (blog.kinodesk.net, DXGI Capture on Windows): DXGI_ERROR_WAIT_TIMEOUT nao e erro, e o sinal normal de tela sem mudanca; tratar como falha faz o laco girar sem parar na tela parada. Ideia aplicada: fechar a pendencia do README da captura ("tente de novo WouldBlock no laco + ritmo pelo relogio de qualidade").
- Novo `recriacao/captura/vd_captura_ritmo.py` (original, ESPEC-03) - LacoCaptura em volta de qualquer FonteQuadro: nao pronto por retorno None ou excecao quadro_nao_pronto, espera crescente que dobra ate o teto e zera com quadro novo, erro de verdade conta e sobe de novo, FPS adaptativo pelo DetectorMudancas (tela parada desce por degrau ate o minimo, mudanca relevante volta ao alvo), dormir so o resto do intervalo com relogio e dormir injetaveis, resumo so com contadores. 21 verificacoes locais passaram, incluindo interop com FonteSimulada e DetectorMudancas reais. Nenhuma funcao/opcao/chave/FFI alterada; nenhuma alteracao visual (pausa do design).
- Commits: codigo 0bfbbea7f3ada14cf01555e4a341250904225b1a, README 95d1ca230440e546247b5c4257c785e2b6cf954c. Nenhum build disparado (so segunda 21/12).

## Ciclo 20/12/2026 18:52 - rodada de engenharia reversa do nucleo: captura do cursor do host
- Pesquisa: ESPEC-RECRIACAO-03 seções 3/4/8 (cursor em mensagens separadas do video, forma com cache e posicao com sequencia propria) e o consumidor real ja recriado no cliente (`vd_cliente_cursor.CursorRemoto`).
- Auditoria: o cliente consumia `cursor_forma`/`cursor_usar`/`cursor_posicao`/`cursor_visivel`, mas nenhum modulo do host produzia essas mensagens — a captura so entregava quadros de video. Lacuna de nucleo provada.
- Novo `recriacao/captura/vd_captura_cursor.py` (original, ESPEC-03) — CapturaCursorHost com fonte injetavel falhando fechado: forma nova uma unica vez com id estavel por conteudo, volta de forma ja enviada como cursor_usar, posicao com sequencia propria so na mudanca, visibilidade sozinha como cursor_visivel, validacao nos limites do consumidor e segredo recusado. 22 verificacoes locais passaram, incluindo interop com o CursorRemoto real. Leitura do cursor do sistema por plataforma pendente de prova na maquina real. Nenhuma alteracao visual; nenhum build disparado.
- Commits: codigo 321155b927479c545bf0816459067bf11e716d39, README 322e41af7005f446daf594e4a745a9d54c0ccdf8.

## Ciclo 20/12/2026 19:02 - rodada de engenharia reversa do nucleo: area de transferencia
- Pesquisa: ESPEC-RECRIACAO-03 secao 5 (clipboard sincronizado nos dois sentidos, formatos texto/imagem/arquivos, marcador de dono contra eco, arquivos como lista de caminhos esvaziada no fim da sessao, permissao e somente ver bloqueando o recebimento).
- Auditoria: nenhum modulo da recriacao tratava a area de transferencia, embora a permissao area_transferencia ja exista na grade da sessao. Lacuna de nucleo provada.
- Novo `recriacao/captura/vd_clipboard.py` (original, ESPEC-03) — SincronizadorClipboard simetrico: texto e imagem BGRA/PNG (dois formatos de imagem juntos ficam so com o primeiro), mensagem simples ou multipla, anti-eco por marcador de dono e impressao do conteudo, arquivos so como lista de caminhos com limpeza no fim da sessao, permissoes de enviar/receber, backend injetavel falhando fechado e resumo so com contadores. 23 verificacoes locais passaram, incluindo ida e volta entre dois sincronizadores sem eco. Backend do clipboard do sistema por plataforma pendente de prova na maquina real. Nenhuma alteracao visual; nenhum build disparado.
- Commits: codigo df88deb02fce4805c68e35123f88a7357476baa7, README 43f1ac53113447303659122fdd55040c0e808a0b.

## 20/12/2026 19:12 — engenharia reversa do núcleo: transferência de arquivos (ESPEC-03 §6)
- Novo `recriacao/transporte/vd_arquivos.py` (original): trabalhos simétricos de envio/recebimento em blocos de 64 KiB, confirmação pelo próximo deslocamento (aceitar, pular trecho igual, retomar), resumo sha256 pra pular arquivo igual no destino e conferir o gravado no fim, cancelamento por trabalho e permissão fechada. 23 verificações locais passaram. Commits cc8fdd0 (código) e 5f6e8e9 (README do transporte). Sem build, sem fork, sem design.

## 20/12/2026 19:22 — engenharia reversa do núcleo: fim da colisão de nome do enquadramento (ESPEC-02)
- Auditoria: existiam DOIS módulos chamados `vd_enquadramento` com APIs diferentes (fundação: `enquadrar`/`LeitorQuadros`; transporte: `codificar`/`Decodificador`). O canal cifrado e as sessões TCP carregam pelo nome com `__import__` primeiro: se a pasta transporte viesse antes no caminho, achavam o módulo errado e quebravam na importação; o transporte TCP quebrava no sentido inverso. Lacuna registrada em rodada anterior e fechada agora.
- Transporte renomeado pra `recriacao/transporte/vd_enquadramento_transporte.py` (mesma API e mesmo formato de fio, byte a byte), `vd_transporte_tcp` importa pelo nome novo e o `vd_enquadramento.py` do transporte foi removido: o nome ficou só com a fundação. 42 verificações locais passaram (21 em cada ordem de importação), incluindo interoperação nos dois sentidos em 7 tamanhos e o canal cifrado importando nas duas ordens. Sem build, sem fork, sem design.
- Commits: código 1a0825940b9f08fae07661da3878f9bf21ff045b, TCP 62603bdad70cf46447a62a0839f6f81ac20fa3a4, remoção 0408be7d8238b186170488e84846500241ff95cb, README 576f18de57901cbee6ed2e7724f6e57612d3f846.

## 20/12/2026 19:32 — engenharia reversa do núcleo: QoS adaptativo (ESPEC-03 §7)
- Auditoria: o ritmo de quadros só adaptava o FPS pelo tempo local de cada passo; não existia o controlador de qualidade da §7 (atraso por espectador virando taxa de bits e FPS do codificador).
- Novo `recriacao/servidor/vd_servidor_qos.py` (original): começa em 15 FPS (alvo 30, faixa 1 a 120), níveis melhor/equilibrada/rápida com multiplicador 1,5/0,67/0,5 sobre taxa base por resolução, ciclos de 3 s, atraso bom abaixo de 150 ms subindo aos poucos, congestionamento com histerese caindo primeiro a taxa e depois o FPS com guarda de restauração, sonda sem resposta por mais de 2 s cortando o FPS pela metade por ciclo, pior caso entre espectadores e precedência de FPS/qualidade fixos do espectador. 25 verificações locais passaram. Commits 44b0fff (código) e 4676dd1 (README do servidor). Sem build, sem fork, sem design.

## 20/12/2026 19:42 — engenharia reversa do núcleo: ligação do QoS (ESPEC-03 §7)
- Auditoria: o `ControladorQos` calculava `parametros()`, mas nada aplicava — o ritmo seguia com FPS fixo e o codificador nunca via a taxa (pendência registrada no README do servidor).
- Novo `recriacao/servidor/vd_servidor_qos_ligacao.py` (original): `LigacaoQos` alimenta a sonda com o test_delay, aplica o FPS no RitmoQuadros (faixa 1 a 60, ajuste contado) e a taxa só em codificador com destino real (`definir_taxa`/`definir_parametros`); sem destino, a taxa fica pendente no resumo, sem fingir aplicação. 10 verificações locais passaram com os módulos reais. Sem build, sem fork, sem design.

## 20/12/2026 19:52 — engenharia reversa do núcleo: teste de NAT assistido pelo servidor (ESPEC-02 §3.4)
- Auditoria: o cliente já tinha o teste de NAT (`vd_encontro_nat`), mas o ServidorEncontro não respondia a nenhum pedido de teste — o README do servidor listava o teste assistido como pendente e a ESPEC-02 §3.4 diz que quem devolve o endereço público observado é o servidor. Lacuna de núcleo provada.
- Novo `recriacao/servidor/vd_servidor_nat.py` (original) + tipo `testar_nat` no `vd_servidor_encontro.py`: `nat_resposta` com o público observado na conexão do pedido (nunca o declarado), observações por aparelho/sonda com prazo de 120 s e classificação cone/simétrico reaproveitando `classificar` do cliente quando duas observações de destinos de IPs distintos existem; sem isso, sem tipo inventado. 20 verificações locais passaram, incluindo interoperação por TCP real com o ServidorEncontro. Prova com NAT de verdade fica pra máquina do prestador. Sem build, sem fork, sem design.
- Commits: código 64df49b11d2d73686bbd96e8cbbdc7cd5793c79b, encontro 5bb19429b51f46594da1efe0355d1ef486f20a6e, README bd32f6d24525137555a87962c3607b2291c4a81d.

## 20/12/2026 20:02 — engenharia reversa do núcleo: atalho de mesma rede no servidor de encontro (ESPEC-02 §4.2)
- Auditoria: o cliente já consumia o atalho (`vd_encontro` trata `mesma_rede`/`endereco_local` na resposta do furo e `vd_cliente_reconexao` resolve destino `mesma_rede`), mas o ServidorEncontro nunca detectava mesma rede nem pedia o endereço local — o README do servidor listava o atalho como pendente e a ESPEC-02 §4.2 passo 6 manda o hbbs usar FetchLocalAddr/LocalAddr em vez do furo. Lacuna de núcleo provada.
- Novo `recriacao/servidor/vd_servidor_rede_local.py` (original) + ramos no `vd_servidor_encontro.py`: mesmo IP público observado nos dois lados dispara `pedir_endereco_local` ao alvo; a resposta `endereco_local` só vale com pedido vivo do par (prazo 15 s), identificador conferindo e endereço em rede local de verdade (lista explícita RFC 1918/loopback/link-local — público declarado como local recusado, inclusive as faixas de documentação que o `is_private` aceita); o controlador recebe o `furo_resposta` do atalho com a chave pública do alvo. 19 verificações locais passaram, incluindo interoperação por TCP real com o ServidorEncontro. Prova com dois aparelhos na mesma LAN fica pra rede do prestador. Sem build, sem fork, sem design.
- Commits: código a27439bb6d92de67ce109c2143969a1917f25706, encontro 9216791bfde633eeca2fb2ed885f5c43e6556bdf, README dfbf407b36322d9759da98d07793d4bfe19cec6c.
- 20/12/2026 20:12, ciclo de engenharia reversa do nucleo (protocolo/encontro): canal cifrado entre o aparelho e o servidor de encontro, pendencia aberta no README do servidor. Estudo na ESPEC-RECRIACAO-02 (secao 4.1 passo 3 e secao 5.1, seguranca do canal: KeyExchange/KxParams). Novo `recriacao/transporte/vd_encontro_canal.py` (original): o servidor oferece `kx_parametros` (versao, efemera X25519 e nonce, tudo assinado pela chave de identidade dele, assinador injetavel) e o aparelho so segue se a assinatura conferir pelo verificador injetavel amarrado a chave do servidor conhecida; sem assinador o servidor nao oferece cifragem e sem verificador o aparelho falha fechado. Chave por HKDF-SHA256 sobre o segredo efemero e a transcricao, lacre autenticado com contador proprio por direcao (servidor comeca em 2**31+1), pacote adulterado/repetido/fora de ordem recusado, prazo e nonce repetido recusados, chave nunca em visao/log. 29 verificacoes locais passaram (troca completa, impressao igual dos dois lados, lacre nos dois sentidos, adulterado/repetido/assinatura ruim/versao/prazo/segredo recusados). Falta ligar a troca na volta TCP/UDP do encontro. Sem build, sem fork, sem design.
- Commits: codigo 6e75726d32daca1ebfe5ccf5e000f1834270643c, README transporte c66e4ac5589fda9385605c16c966d305df60bffd, README servidor 33507cc73169aa145a166f5e2e36bc977ac6de8a.
- 20/12/2026 20:22, ciclo de engenharia reversa do nucleo (protocolo/encontro): ligacao da troca de chaves do canal cifrado nas voltas TCP/UDP do encontro, pendencia aberta na rodada anterior. Estudo na ESPEC-RECRIACAO-02 (secao 4.1 passo 3 e secao 5.1). Novo `recriacao/transporte/vd_encontro_canal_volta.py` (original): envelope comum {"tipo": "lacrado", "dados": base64} com segredo recusado antes de lacrar. No TCP, o ServidorEncontro aceita canal_assinar=/fabrica_canal=, abre cada conexao com kx_parametros, exige kx_troca como primeira linha e dai em diante so aceita envelope lacrado, com os avisos ao alvo saindo lacrados pelo escritor adaptador da conexao; no UDP a troca e por origem (kx_pedir, kx_parametros, kx_troca, kx_pronto) e respostas e avisos saem lacrados. Claro fora da troca recebe canal_obrigatorio, pacote adulterado encerra (TCP) ou e recusado (UDP); sem chave configurada, as duas voltas seguem em claro como antes. 24 verificacoes locais passaram (TCP real em localhost, UDP com transporte falso) mais a regressao do modo em claro nas duas voltas. Falta so a prova com a chave de identidade real na montagem e com aparelhos de verdade. Sem build, sem fork, sem design.
- Commits: volta 71dd4fdf4e096a5b5812ab7190083a1b2bb482e0, encontro TCP d40f522c6a91c8866a5f0eba8373d6d4a875de51, encontro UDP 4256cc737828f752012044729ca72f55c85f67e6, README transporte 061beed49d1a030cdfd654e061b96b9bb8eb4643, README servidor dedb3f084fa2823a0c18dd0afc9553fe4c2021d5.
- 20/12/2026 20:32, ciclo de engenharia reversa do nucleo (protocolo/encontro: trava do rele nomeado). Estudo na ESPEC-RECRIACAO-02 (secao 4.4, detalhe de robustez): o mediador so aceita RequestRelay que nomeie um servidor de relay que ele mesmo tenha oferecido recentemente, com janela de validade em memoria. Auditoria: o relay_criar do ServidorEncontro nao nomeava nem conferia rele nenhum. Novo `recriacao/servidor/vd_servidor_rele_oferta.py` (original): OfertasRele com ofertas normalizadas host:porta, janela padrao de 300 s, validar com motivos rele_nao_oferecido/oferta_expirada/endereco_invalido/segredo_recusado, atuais/esquecer/varrer e resumo so com contadores. Ligacao no ServidorEncontro: rele_sugerido=/ofertas_rele= na montagem, relay_criar valida o campo rele antes de gerar o codigo (recusa nao cria codigo) e o rele validado volta no relay_codigo e nos dois relay_pareado; pedido sem nomear rele segue como antes. 26 verificacoes locais passaram, incluindo interoperacao por TCP real em localhost. Sem build, sem fork, sem design.
- Commits: codigo 79d4024b1ed32b049ec143cc9149732c881b38b4, encontro 56fc35d0ff27c641ff2841c40ccdd82ec2364e3a, README servidor 57736c86166fc636d3e656a2b48bf51831b2e994.

## 20/12/2026 20:42 — RE núcleo (sessão/mídia): taxa do QoS no codificador
- Estudo: ESPEC-RECRIACAO-03 §7 — QoS transforma atraso medido em FPS e taxa de bits do codificador.
- Auditoria: a LigacaoQos procurava definir_taxa/definir_parametros no codificador e nao achava nenhum dos dois; a taxa ficava pendente de destino e nunca chegava ao FFmpeg. Lacuna real provada.
- Implementacao (recriacao/servidor): CodificadorServidor ganhou definir_taxa/definir_parametros (bps validado, ajuste contado, repasse definir_taxa_bps pro backend aberto) e a FabricaCodecReal aplica a taxa em kbps com teto no proximo comando (-b:v). Docstring da ligacao e README do servidor atualizados.
- Validacao: 22 verificacoes locais passaram (validacoes, repasse, comando 4000k -> 1501k, ligacao real aplicando a taxa). Pendente: prova com FFmpeg de verdade na maquina do Leozera.
- Commits: codificador 147dd2b, codec real 38bda6a, ligacao 9bcc873, README e6afbf4. Sem build; fork e design intocados.

## 20/12/2026 20:52 — RE núcleo (protocolo/encontro): cliente de encontro ligado ao canal cifrado
- Estudo: ESPEC-RECRIACAO-02 §4.1 passo 3 e §5.1 — com chave de servidor configurada, o canal com o hbbs é cifrado com a troca de chaves; o servidor abre a conexão com kx_parametros e só aceita envelopes lacrados depois da kx_troca.
- Auditoria: o servidor já oferecia e exigia o canal (rodadas 20:12/20:22), mas o ClienteEncontro (vd_encontro) não fazia a troca nem lacrava nada: ligado a um servidor com chave, mandaria o registro em claro e a conexão cairia com canal_obrigatorio. Lacuna real provada por leitura.
- Implementacao (recriacao/transporte): novo vd_encontro_cliente_canal.py (original, da spec): TransporteEncontroCanal entre o ClienteEncontro e o transporte — fila até a troca fechar (kx_troca sai primeiro), lacre de tudo dai em diante, bytes do cliente em objeto base64 marcado dentro do envelope, assinatura ruim/claro fora da troca/adulterado falhando fechado sem entregar nada, e oferta de cifragem sem verificador local também recusada.
- Validacao: 36 verificacoes locais passaram (31 com o canal real dos dois lados e o ClienteEncontro ate ONLINE; 5 contra o ServidorEncontro real por TCP em localhost, registro e presenca lacrados). Pendente de prova na maquina do Leozera: troca com a chave de identidade real na montagem do programa e aparelhos de verdade.
- Commits: codigo 2781c68, README transporte 350a7c8. Sem build; fork e design intocados.

## 20/12/2026 21:02 — RE núcleo (relé 21117): prova de posse pra anexar
- Fonte: ESPEC-RECRIACAO-02 §4.4 (decisão direto x relé pelo pareamento do encontro, código de uso único) e o comportamento do hbbr estudado: quem chega ao relé vem do pareamento, não do nada.
- Auditoria: a apresentação ao ServidorReleTcp era só {"sessao","aparelho"} em claro e ServidorRele.anexar TROCA em silêncio o transporte de um lado já ligado — quem soubesse/chutasse o código da sessão anexava como um dos lados e derrubava o legítimo (sequestro/queda de sessão; o conteúdo segue cifrado ponta a ponta, o relé é cego). Lacuna real de núcleo provada por leitura. É a aplicação da prova no relé (21117) pendente da frente de cripto, na forma da master.
- Implementacao (recriacao/servidor): novo vd_servidor_rele_prova.py (original, da spec): GuardaRele sobre o núcleo sem mudá-lo — registrar() registra a sessão e emite uma prova aleatória por lado (guarda só o sha256; a prova em claro sai uma vez pra distribuição pela sinalização cifrada), anexar() só delega ao núcleo com a prova certa daquele lado (tempo constante); prova errada/de outro lado/vencida (120 s)/sessão desconhecida recusa ANTES de tocar no núcleo, sem substituir nem fechar o transporte legítimo; reconexão pede a prova de novo, reemitir() mata a antiga, visao() só com contadores e impressão curta.
- Validacao: 24 verificacoes locais passaram, incluindo sequestro recusado com o legítimo intacto e o repasse seguindo, troca de transporte com prova, reemissão, vencimento e núcleo intocado nas recusas. Pendente: o integrador fazer a volta TCP/UDP do relé chamar a guarda e a camada de pareamento distribuir as provas; prova em máquina real do Leozera com aparelhos de verdade.
- Commits: codigo a8015b0, README servidor afacc3d. Sem build; fork e design intocados.

## 20/12/2026 21:12 — RE núcleo (protocolo/NAT 21115): teste de NAT sob a troca Kx
- Estudo: ESPEC-RECRIACAO-02 §3.4 (quem mede o NAT é o servidor), §4.1 passo 3 e §5.1 (canal com o hbbs cifrado com KeyExchange/KxParams quando há chave de servidor configurada).
- Auditoria: o TesteNatServidor (vd_servidor_nat) aceitava o pedido como dict em claro, sem a fronteira Kx que o encontro já ganhou nas rodadas das 20:12–20:52 — era a pendência "aplicar a troca Kx no teste de NAT (21115)" da frente de cripto. Lacuna real provada por leitura.
- Implementação (recriacao/servidor): novo vd_servidor_nat_canal.py (original, da spec): GuardaNatCanal sobre o núcleo sem mudá-lo — conexão abre com kx_parametros assinados, só kx_troca em claro, pedido e resposta só no envelope lacrado; claro fora da troca, replay e adulteração recusados sem tocar no núcleo; sem assinador, modo claro honesto com parametros() falhando fechado; público sempre o observado pelo handler.
- Validação: 21 verificações locais passaram (troca completa, classificação assimétrica lacrada, replay/adulterado/assinatura ruim recusados, regressão do modo claro e segredo recusado). Pendente: o handler principal de 21115 criar a conexão da guarda por conexão de rede, e prova com NAT/chave real na máquina do Leozera.
- Commits: código 6dd4343ab8b4fda3d803534f544b5147edcc5f44, README servidor 83b9f217dc23a99da913ce9affb9a671d6797d92. Sem build; fork e design intocados.

## 20/12/2026 21:22 — RE núcleo (relé): prova de posse ligada nas voltas e no pareamento
- Estudo: ESPEC-RECRIACAO-02 §4.4 — os dois lados chegam ao hbbr pelo pareamento do encontro, com o código de uso único como prova de passagem.
- Auditoria: a GuardaRele existia mas nada a usava: ServidorReleTcp e ServidorReleUdp chamavam anexar do núcleo só com {sessao, aparelho} e o pareamento registrava sem emitir provas. Lacuna real de núcleo provada nas três pontas.
- Implementação: novo `recriacao/servidor/vd_servidor_rele_integracao.py` (original, da spec): PareamentoComProvas registra pela guarda e separa a prova de cada lado (mensagem_para só leva a do destinatário), ServidorReleTcpGuardado e ServidorReleUdpGuardado só anexam com a prova certa daquele lado (recusa antes de tocar no núcleo, legítimo intacto) e o fim da sessão apaga as provas.
- Validação: 24 verificações locais passaram (pareamento, sequestro TCP/UDP recusado, repasse nos dois sentidos, provas apagadas no fim). Pendente de prova na máquina do Leozera: dois aparelhos de verdade pela rede.
- Commits: código 53b4b1c02d5bc90f33f9bc25c04a306ddb5f2018, README servidor 6dc0469c213d0266dc7cd0eecb4f375cf92df2fe. Sem build; fork e design intocados.

## 20/12/2026 21:32 — RE núcleo (protocolo/NAT 21115): volta de rede do teste de NAT
- Estudo: ESPEC-RECRIACAO-02 §3.4, §4.1 passo 1 (o NAT se descobre numa conexão TCP nova, separada da sinalização) e §5.1 (troca Kx com chave configurada).
- Auditoria: a GuardaNatCanal (21:12) existia mas nada a usava na rede: o servidor principal só ouvia a 21116 e não havia listener na 21115 criando a conexão da guarda por conexão de rede. Lacuna real provada por leitura — era a pendência registrada na rodada das 21:12.
- Implementação (recriacao/servidor): novo vd_servidor_nat_rede.py (original, da spec): ServidorNatTcp pede uma conexão nova da guarda por conexão TCP aceita (canal efêmero por conexão), envia o kx_parametros daquela conexão, entrega cada linha JSON com o peername como endereço observado, json_invalido sem derrubar, sair/prazo encerrando só aquela conexão e encerrar() apagando o canal; sem chave, claro honesto.
- Validação: 15 verificações locais passaram sobre TCP real em localhost com o canal real dos dois lados (troca completa, resposta lacrada, claro após troca e replay de outra conexão recusados, resumo sem endereço). Pendente de prova na máquina do Leozera: aparelhos de verdade medindo o NAT pela 21115. Segue pendente só a limpeza do vd_raiz_cliente sem consumidor.
- Commits: código c5a0c5e9f5bcb1be535dcb6aba3707414620f554, README servidor e BRANDING nos commits seguintes. Sem build; fork e design intocados.

## 20/12/2026 21:42 — RE núcleo (cripto/raiz): vd_raiz_cliente ganha consumidor
- Estudo: ESPEC-RECRIACAO-02 §6 (vínculo ID + chave assinado pela raiz; cliente confere contra a raiz embutida) + vd_servidor_assinatura (emissor), vd_raiz_cliente (conferente) e vd_cripto_sessao (aperto de mão com verificador injetável).
- Auditoria: a RaizCliente não tinha consumidor — nascia sempre sem o callable de verificação e toda conferência morria em verificador_nao_configurado; ninguém amarrava a chave embutida à Ed25519 real da fundação (Identidade.verificar) nem montava o ApertoDeMao do cliente com ela. Era a pendência "limpeza do vd_raiz_cliente sem consumidor": em vez de apagar um conferente correto da spec, a limpeza é ligá-lo. (A volta guardada do relé, cogitada no início da rodada, já tinha sido fechada às 21:22 em vd_servidor_rele_integracao — nada duplicado.)
- Implementação (recriacao/transporte): novo vd_raiz_ligacao.py (original, da spec): decodificar_chave_raiz (base64/base64url/hex, só 32 bytes, erro na montagem), verificar_com_raiz amarrado a Identidade.verificar da fundação, criar_raiz (sem raiz levanta raiz_nao_embutida na montagem), criar_verificador e criar_aperto (o aperto= que o ClienteSessaoTcp espera). Nenhuma regra nova de cripto; chave privada da raiz nunca passa pelo módulo.
- Validação: 19 verificações locais passaram com Ed25519 real da fundação (emissão real pelo AssinaturaVinculo conferida pela raiz ligada, chave/id/assinatura adulterados e raiz errada recusados, vencido recusado, aperto completo dos dois lados com mesma impressão e lacrar/abrir, vínculo de outra raiz falha o aperto fechado). Pendente de prova na máquina do Leozera: montagem com a chave pública real do servidor dele.
- Commits: código, README transporte e este registro, nos commits seguintes. Sem build; fork e design intocados.

## 20/12/2026 22:42 — RE núcleo (entrada/travas): espera da trava na sincronia
- Estudo: ESPEC-RECRIACAO-03 §4 — sincronia de modificadores confere o estado real e corrige divergências "inclusive com pequenas esperas para a trava pegar".
- Auditoria: `recriacao/captura/vd_injecao.py` clicava a trava divergente e seguia na hora, sem espera nem conferência: em host lento a tecla seguinte saía com a trava antiga.
- Implementação: `_alternar_trava` novo — clique completo, espera curta injetável (padrão 0,05 s), confere o estado, uma segunda tentativa se ainda divergir e registro em `travas_divergentes` sem laço; `InjetorSimulado` passou a alternar trava ao apertar, como o host real. README da captura atualizado.
- Validação: 14 verificações locais passaram. Pendente de máquina real: trava em host Windows de verdade com SendInput.
- Commits: código 2237f05926f06f182ae51e8bee3739dd9f21f3db, README eced5859aea5a4797a73990742733fb77ef1f534. Sem build; fork e design intocados.

## 20/12/2026 22:52 — RE núcleo (sessão/arquivos): transferência ligada nos dois núcleos
- Estudo: ESPEC-RECRIACAO-03 §6 — transferência simétrica por trabalhos, blocos com confirmação por deslocamento, resumo pra pular o que já existe, retomada e cancelamento por trabalho; e o motor pronto `recriacao/transporte/vd_arquivos.py`, cuja docstring diz que quem transporta as mensagens é a sessão.
- Auditoria: nenhum núcleo transportava. No servidor, o tipo `arquivo` só conferia a permissão e devolvia `arquivo_ok` descartando o conteúdo, e os 4 tipos da transferência caíam em `tipo_desconhecido`; no cliente, `arquivo_inicio` do host era erro de tipo desconhecido — o sentido host -> controlador não existia. Lacuna real de núcleo, no mesmo formato da do clipboard fechada às 22:22.
- Implementação: fábrica injetável nos dois lados (`ServidorSessao(fabrica_arquivos=...)` e `ConfigCliente(fabrica_arquivos=...)`); os 4 tipos exigem permissão + serviço `arquivo` assinado e passam pelo GerenciadorArquivos; saída local por `iniciar_envio_arquivo()`/`proximo_bloco_arquivo()`/`cancelar_arquivo()`; sem fábrica, `arquivos_indisponivel` e o tipo simples segue como antes. READMEs de servidor e cliente com a seção da ligação.
- Validação: 26 verificações locais passaram (upload e download de ponta a ponta com resumo conferido, retomada de parcial, bloco fora de ordem com retomada, cancelamento, sem permissão/assinatura/fábrica, segredo recusado, regressão). Pendente de máquina real: disco e rede de verdade na máquina do Leozera.
- Commits: código, READMEs e este registro, nos commits seguintes. Sem build; fork e design intocados.

## 20/12/2026 23:02 — RE núcleo (sessão/mídia): áudio ligado nos dois núcleos
- Estudo: ESPEC-RECRIACAO-03 §3/§8 — o áudio viaja em serviço próprio, separado do vídeo, em pacotes curtos com sequência própria; o `TocadorAudioCliente` (fila de jitter, ocultação, volume/mudo) declara ficar atrás da entrega de áudio do cliente de sessão.
- Auditoria: nenhum núcleo transportava áudio: o servidor só distribuía quadros de vídeo (`publicar_quadro`/`receber_quadro`) e o cliente nem despachava o tipo `audio` (caía em `tipo_desconhecido`); o tocador existia isolado, sem consumidor na sessão. Lacuna real de núcleo provada por leitura dos três arquivos na master (head 89c5481).
- Implementação: servidor com `publicar_audio()`/`receber_audio()` (só sessão ativa com permissão E serviço de áudio assinado, forma mínima do fio, só campos do fio na mensagem, contador por sessão); cliente com `ConfigCliente(fabrica_audio=...)`, despacho do tipo `audio` pro tocador com permissão + assinatura, controles `definir_volume_audio()`/`definir_mudo_audio()` e fim da sessão drenando e fechando o tocador; sem fábrica, `audio_indisponivel`. Seções novas nos READMEs de servidor e cliente.
- Validação: 21 verificações locais passaram (login completo, sem assinatura/permissão/fábrica, PCM de ponta a ponta com o tocador real em CRU, fora de ordem segurado e entregue em ordem, pacote inválido recusado no servidor, campo de segredo fora da mensagem, volume 0 = silêncio, mudo descarta, fim da sessão drena e fecha, regressão de test_delay). Pendente de máquina real: captura e reprodução de som de verdade (e libopus) na máquina do Leozera.
- Commits: código, READMEs e este registro, nos commits seguintes. Sem build; fork e design intocados.

## 20/12/2026 23:42 — RE núcleo (sessão/chat): chat da sessão ligado nos dois núcleos
- Estudo: ESPEC-RECRIACAO-01 (chat na API de sessão e no CM) e ESPEC-RECRIACAO-05 §3.15 (chat por sessão, lados diferenciados, contador de não lidas na aba e no botão).
- Auditoria: nenhum núcleo tratava chat — o tipo `chat` caía em `tipo_desconhecido` no servidor e no cliente, e a conversa da interface (passo 8) não tinha núcleo atrás. Lacuna real de núcleo provada por leitura dos dois núcleos na master.
- Implementação (só recriacao/, código novo): `vd_servidor_chat.py` (ConversaChat: texto validado com teto de 2000, campo com cara de segredo recusado, direção par/eu, não lidas com marcar_lidas, histórico com teto de 500 e visao só com contadores) e `vd_cliente_chat.py` (ChatRemoto, mesmo contrato do fio); servidor com `fabrica_chat=`/`ao_receber_chat` e `Sessao.enviar_chat()`, cliente com `ConfigCliente(fabrica_chat=...)` e `enviar_chat()`; serviço `chat` novo nos dois SERVICOS (sem permissão própria na grade, quem liga é a assinatura).
- Validação: 23 verificações locais passaram (login completo dos dois núcleos reais, chat de ponta a ponta nos dois sentidos, sem assinatura, texto vazio/grande e segredo recusados, teto de histórico, callback antigo no servidor, sem fábrica dos dois lados, regressão de test_delay). Pendente de máquina real: interface de verdade ligada na máquina do Leozera.
- Commits: chat servidor 13c50a2, chat cliente d0b78e7, servidor sessão fa2eb62, cliente sessão c918e5e, READMEs f12cf87/b24317a e este registro. Sem build; fork e design intocados.

## 20/12/2026 23:52 — RE núcleo (sessão/mídia): gravação da sessão ligada no cliente
- Estudo: ESPEC-RECRIACAO-03 §1 passo 5 (o mesmo pacote de vídeo pode ser gravado em arquivo quando a gravação está ligada; no desenho, WebM) e §7 (gravar a sessão é controle do controlador; o host permite ou não).
- Auditoria: a permissão `gravacao` existia em PERMISSOES_TODAS dos dois núcleos, mas nenhum serviço, tipo ou módulo a consumia — nenhum quadro era gravado em lugar nenhum. Lacuna real de núcleo provada por leitura.
- Implementação (só recriacao/, código novo): `recriacao/cliente/vd_cliente_gravacao.py` (GravadorSessao com backend injetável; dry-run honesto sem backend; BackendGravacaoArquivo em contêiner bruto, sem chamar de WebM — a muxagem WebM via FFmpeg fica pra máquina do Leozera) e ligação em `vd_cliente_sessao.py` (ConfigCliente fabrica_gravacao=, iniciar/parar_gravacao com permissão `gravacao` + serviço de vídeo assinado, quadro aceito passa pelo gravador, fim da sessão encerra o gravador; sem fábrica, gravacao_indisponivel). README do cliente atualizado.
- Validação: 30 verificações locais passaram (módulo puro + interoperação com o servidor de sessão real: login completo, quadros distribuídos gravados de ponta a ponta, sem assinatura/permissão/fábrica, seq repetida, segredo, arquivo bruto). Pendente de máquina real: muxagem WebM com FFmpeg de verdade.
- Commits: código, README e este registro, nos commits seguintes. Sem build; fork e design intocados.

## 21/12/2026 00:02 — RE núcleo (sessão/mídia): ver todos os monitores de uma vez
- Estudo: ESPEC-RECRIACAO-03 §7 (o usuário controla "trocar de monitor e ver todos os monitores de uma vez") e §8 (troca de exibição e monitores).
- Auditoria: os dois núcleos só sabiam um monitor por vez — `monitor_atual` único no servidor e no cliente, quadro de outro monitor recusado/ignorado dos dois lados, e nenhum pedido de "todos" existia no fio. Lacuna real de núcleo provada por leitura dos dois núcleos na master (head 20a2a77).
- Implementação (só recriacao/, código novo a partir da spec): `trocar_monitor` aceita o índice especial `"todos"` nos dois núcleos; servidor entra em `ver_todos` e distribui quadros de qualquer monitor anunciado (fora da lista segue recusado), responde `exibicao_alterada` com `monitor.indice == "todos"` e a lista; cliente liga `ver_todos` com essa resposta e aceita os quadros anunciados; índice único sai do modo; `monitor_atual` fica como referência (cursor/gravação) e `visao_cm()`/`visao_local()` expõem `ver_todos`. READMEs de servidor e cliente atualizados.
- Validação: 25 verificações locais passaram (login completo dos dois núcleos reais, modo único sem regressão, quadros dos dois monitores no modo todos, monitor não anunciado recusado, volta ao modo único, visões, regressão de test_delay). Pendente de máquina real: a interface desenhar os monitores lado a lado na máquina do Leozera.
- Commits: servidor d56f147, cliente b4d2996, READMEs 03e3b5f/9516b75 e este registro. Sem build; fork e design intocados.

## 21/12/2026 00:12 — RE núcleo (sessão/túnel): túnel de portas ligado nos dois núcleos
- Estudo: ESPEC-RECRIACAO-01 §3.2/§3.4 (encaminhamento de portas entre os serviços da sessão; túneis TCP pelo canal da sessão, com multiplexação) e ESPEC-RECRIACAO-02 (túnel na lista de serviços por conexão).
- Auditoria: a permissão `tunel` existia em PERMISSOES_TODAS dos dois núcleos, mas não havia serviço `tunel` em SERVICOS, nenhum tipo de mensagem nem módulo de túnel em lado nenhum da recriação — canal de túnel nenhum podia abrir. Lacuna real de núcleo provada por leitura.
- Implementação (só recriacao/, código novo a partir da spec): novos `recriacao/servidor/vd_servidor_tunel.py` (GerenciadorTuneis com backend de conexão injetável e ConexaoSimulada de referência: canal curto validado, destino/porta validados, teto de 8 canais, dados hex de até 16384 bytes, segredo recusado, saída drenada por passo, destino encerrado avisado) e `recriacao/cliente/vd_cliente_tunel.py` (TunelRemoto: estado por canal, bytes com teto de 256 mil e descarte contado); os dois núcleos ganharam o serviço em SERVICOS, `fabrica_tunel=`, despacho dos tipos, `passo_tunel()` no servidor e pedidos locais no cliente; tirar permissão, cancelar assinatura ou encerrar fecha todos os canais. READMEs de servidor e cliente atualizados.
- Validação: 27 verificações locais passaram (login completo dos dois núcleos reais, eco de ponta a ponta, recusas de porta/hex/segredo/teto, teto de canais, fechamentos por destino/assinatura/permissão/fim de sessão, sem fábrica dos dois lados, regressão de test_delay). Pendente de máquina real: backend de soquete TCP de verdade e a escuta local do controlador na máquina do Leozera.
- Commits: ver o registro no LOG do ciclo. Sem build; fork e design intocados.

## 21/12/2026 00:22 — RE núcleo (sessão/entrada): bloqueio da entrada local ligado nos dois núcleos
- Estudo: ESPEC-RECRIACAO-02 §5.2 (o Misc é o canivete da sessão e inclui o bloqueio de entrada; ControlPermissions traz a permissão) e ESPEC-RECRIACAO-05 §3.7 item 13 (menu "Bloquear ou desbloquear a entrada do usuário", rótulo com o estado real, só Windows, com a permissão).
- Auditoria: a permissão `bloquear_entrada` existia em PERMISSOES_TODAS dos dois núcleos, mas nenhum tipo, serviço ou módulo a consumia — o pedido cairia em tipo_desconhecido no ServidorSessao e no ClienteSessao. Lacuna real de núcleo provada por leitura dos dois núcleos na master (head 83a7bfd).
- Implementação (só recriacao/, código novo a partir da spec): novos `recriacao/servidor/vd_servidor_bloqueio.py` (BloqueioEntradaHost com backend injetável e BackendBloqueioSimulado honesto, booleano validado, segredo recusado, resposta sempre com o estado real, tirar permissão/encerrar desbloqueia, operador desbloqueia local) e `recriacao/cliente/vd_cliente_bloqueio.py` (BloqueioRemoto: estado só muda com a confirmação do host, desconhecido sem confirmação); os dois núcleos ganharam `fabrica_bloqueio=`, despacho dos tipos, pedido local `definir_bloqueio_entrada()` no cliente, `desbloquear_bloqueio_local()` no servidor e `entrada_bloqueada` nas visões. READMEs de servidor e cliente atualizados.
- Validação: 30 verificações locais passaram (módulos puros, login completo dos dois núcleos reais, bloqueio/desbloqueio de ponta a ponta, desbloqueio local avisado, permissão tirada e fim de sessão desbloqueando, sem permissão/fábrica dos dois lados, forma inválida e segredo recusados, regressão de test_delay). Pendente de máquina real: backend de plataforma (BlockInput no Windows) travando teclado e mouse de verdade.
- Commits: ver o registro no LOG do ciclo. Sem build; fork e design intocados.

## 21/12/2026 00:32 — RE núcleo (sessão/exibição): modo privacidade ligado nos dois núcleos
- Estudo: ESPEC-RECRIACAO-01 (modo de privacidade: tela preta no lado controlado), ESPEC-RECRIACAO-02 §5.2 (o Misc inclui o modo de privacidade; ControlPermissions traz a permissão) e ESPEC-RECRIACAO-05 §3.5/§3.7 (permissão de modo privacidade quando há implementação suportada; a privacidade mora no menu de exibição).
- Auditoria: a permissão `privacidade` existia em PERMISSOES_TODAS dos dois núcleos, mas nenhum tipo, serviço ou módulo a consumia — o pedido cairia em tipo_desconhecido no ServidorSessao e no ClienteSessao. Lacuna real de núcleo provada por leitura dos dois núcleos na master (head a486ecc).
- Implementação (só recriacao/, código novo a partir da spec): novos `recriacao/servidor/vd_servidor_privacidade.py` (PrivacidadeHost com backend injetável que declara suporte, BackendPrivacidadeSimulado honesto, booleano validado, segredo recusado, plataforma sem suporte recusa ligar, resposta sempre com o estado real, tirar permissão/encerrar desliga, operador desliga local) e `recriacao/cliente/vd_cliente_privacidade.py` (PrivacidadeRemota: estado e suporte só mudam com a confirmação do host, desconhecidos sem confirmação); os dois núcleos ganharam `fabrica_privacidade=`, despacho dos tipos, pedido local `definir_privacidade()` no cliente, `desativar_privacidade_local()` no servidor e `privacidade_ativa` nas visões. READMEs de servidor e cliente atualizados.
- Validação: 42 verificações locais passaram (módulos puros, login completo dos dois núcleos reais, ligar/desligar de ponta a ponta, operador desligando local avisado, permissão tirada e fim de sessão desligando, plataforma sem suporte e backend que não confirma recusados, sem permissão/fábrica dos dois lados, forma inválida e segredo recusados, regressão de test_delay). Pendente de máquina real: backend de plataforma que cobre a tela local de verdade.
- Commits: ver o registro no LOG do ciclo. Sem build; fork e design intocados.

## 21/12/2026 00:42 — RE núcleo (sessão/mídia): câmera como fonte de vídeo ligada nos dois núcleos
- Estudo: ESPEC-RECRIACAO-03 §1/§2 — o mesmo serviço de vídeo aceita câmera como fonte (um serviço por câmera, "sessão de câmera"), além dos monitores.
- Auditoria: a permissão `camera` existia em PERMISSOES_TODAS dos dois núcleos, mas nenhum tipo, serviço ou módulo a consumia — não havia troca de fonte de vídeo nem caminho pra quadro de câmera na sessão. Lacuna real de núcleo provada por leitura na master (head 812605d).
- Implementação (só recriacao/, código novo a partir da spec): servidor com `cameras=` na ConfigSessao (anunciadas no par_info do login), tipo `trocar_fonte_video` exigindo permissão camera + serviço de vídeo assinado pra câmera, segredo recusado, resposta `fonte_video_alterada` com a fonte real, `receber_quadro` filtrando pela fonte escolhida e `fonte_video`/`camera` na visao_cm; cliente com `cameras` do login, pedido local `trocar_fonte_video()`, confirmação validada contra o anunciado e filtro de quadros por fonte, com `fonte_video`/`camera` na visao_local. READMEs de servidor e cliente atualizados.
- Validação: 31 verificações locais passaram (login completo dos dois núcleos reais, troca monitor→câmera→monitor de ponta a ponta, quadros filtrados por fonte e índice, sem permissão/assinatura, segredo e fonte inválida recusados, regressão de test_delay). Pendente de máquina real: captura de câmera de verdade na máquina do Leozera.
- Commits: servidor 47dba60, cliente 7793474, README servidor 53216c5, README cliente 407b214. Sem build; fork e design intocados.

## 21/12/2026 00:52 — RE núcleo (sessão/mídia): captura de áudio do host ligada no servidor de sessão
- Estudo: ESPEC-RECRIACAO-03 §3 e §8 — o áudio viaja em serviço próprio, separado do vídeo, em pacotes curtos com sequência própria.
- Auditoria: o cliente já tinha o tocador ligado na sessão (`fabrica_audio=` + `TocadorAudioCliente` com jitter), mas o servidor só repassava um dict cru por `publicar_audio()`: nenhum módulo do host produzia o pacote (sem captura, codificação, sequência nem validação do lado controlado). Lacuna real de núcleo provada por leitura dos dois núcleos na master (head b4c0890).
- Implementação (só recriacao/, código novo a partir da spec): novo `recriacao/servidor/vd_servidor_audio.py` (CapturaAudioHost: fonte injetável, codec pela fábrica com OPUS falhando fechado sem fábrica, CRU embutido no mesmo formato do backend cru do cliente, validação nos limites do consumidor, sequência própria, troca de formato recusada, segredo recusado, resumo sem som) e ligação no `vd_servidor_sessao.py` com `fabrica_audio=`, `Sessao.passo_audio()` exigindo sessão ativa + permissão de áudio + serviço assinado, fechamento da captura ao encerrar e `ServidorSessao.passo_audio()`. README do servidor atualizado.
- Validação: 27 verificações locais passaram (unidade do produtor, PCM ida e volta pelo CRU entre produtor e tocador real do cliente, áudio de ponta a ponta entre os núcleos reais, sem permissão/assinatura/fábrica, recusas e regressão do caminho antigo). Pendente de máquina real: captura de som de verdade e libopus na máquina do Leozera.
- Commits: ver o registro no LOG do ciclo. Sem build; fork e design intocados.

## 21/12/2026 01:02 — RE núcleo (sessão/ações): reinício remoto ligado nos dois núcleos
- Estudo: ESPEC-RECRIACAO-02 §5.2 (o Misc é o canivete da sessão; ControlPermissions traz a permissão reiniciar) e ESPEC-RECRIACAO-05 §3.5 (permissão "reiniciar remotamente" na grade) e §3.7 item 11 (Reiniciar dispositivo remoto, abre confirmação com aviso).
- Auditoria: a permissão `reiniciar` existia em PERMISSOES_TODAS dos dois núcleos, mas nenhum tipo, serviço ou módulo a consumia — o pedido cairia em tipo_desconhecido no ServidorSessao e no ClienteSessao. Lacuna real de núcleo provada por leitura dos dois núcleos na master (head 37e7763).
- Implementação (só recriacao/, código novo a partir da spec): novos `recriacao/servidor/vd_servidor_reinicio.py` (ReinicioHost com backend injetável que declara suporte, BackendReinicioSimulado honesto, confirmação literal em booleano True, segredo recusado, resposta só depois que o backend aceita, aceito uma vez não se desfaz ao tirar a permissão nem ao encerrar) e `recriacao/cliente/vd_cliente_reinicio.py` (ReinicioRemoto: estado só muda com a confirmação do host, desconhecido sem confirmação); os dois núcleos ganharam `fabrica_reinicio=`, despacho dos tipos, pedido local `pedir_reiniciar()` no cliente e `reinicio_estado` nas visões. READMEs de servidor e cliente atualizados.
- Validação: 28 verificações locais passaram (módulos puros, login completo dos dois núcleos reais, pedido confirmado de ponta a ponta, sem confirmação/permissão/fábrica recusados dos dois lados, segundo pedido e backend sem suporte/que levanta recusados, regressão de test_delay). Pendente de máquina real: backend de plataforma que reinicia o aparelho de verdade.
- Commits: servidor reinício 57eaf2e, cliente reinício 043c634, servidor sessão ae60344, cliente sessão 3b127ec, README servidor 1f0cefb, README cliente 7aa1ef5. Sem build; fork e design intocados.

## 21/12/2026 01:12 — RE núcleo (sessão/mídia): opções de exibição ligadas nos dois núcleos
- Estudo: ESPEC-RECRIACAO-02 §5.2 (o Misc é o canivete da sessão e traz qualidade de imagem; OptionMessage é a mensagem de opções) e ESPEC-RECRIACAO-03 §7 (o usuário controla qualidade automática/melhor/equilibrada/rápida/personalizada, FPS personalizado de 1 a 120, codec preferido e croma I444 quando disponível; FPS personalizado e qualidade fixa têm precedência sobre a adaptação).
- Auditoria: nenhum tipo da sessão recebia qualidade/FPS/codec/croma — o pedido cairia em tipo_desconhecido nos dois núcleos e o ControladorQos, que já existia, nunca recebia a escolha de quem assiste. Lacuna real de núcleo provada por leitura dos dois núcleos na master (head 93d2901).
- Implementação (só recriacao/, código novo a partir da spec): novos `recriacao/servidor/vd_servidor_opcoes.py` (OpcoesSessaoHost com backend injetável que declara suporte, BackendOpcoesSimulado honesto, validação completa, I444 recusado com VP8/H264, segredo e campo desconhecido recusados, escolha entrando no QoS como espectador pelo pior caso, encerrar tira o espectador e reseta) e `recriacao/cliente/vd_cliente_opcoes.py` (OpcoesRemotas com a mesma validação; estado só muda com a confirmação do host); os dois núcleos ganharam `fabrica_opcoes=`, despacho dos tipos opcoes/opcoes_estado, pedido local `definir_opcoes()` no cliente e `opcoes` nas visões. READMEs de servidor e cliente atualizados.
- Validação: 34 verificações locais passaram (módulos puros, login completo dos dois núcleos reais, pedido confirmado de ponta a ponta com parâmetros do QoS, recusas de forma/segredo/sem suporte/sem fábrica dos dois lados, encerrar tirando o espectador do QoS). Pendente de máquina real: aplicar as opções no encoder de verdade (FFmpeg/libvpx).
- Commits: servidor opções 5913270, cliente opções c760045, servidor sessão d47cac0, cliente sessão 0e85dc7, README servidor d7ee5be, README cliente 8a7dbd9. Sem build; fork e design intocados.

## 21/12/2026 01:22 — RE núcleo (sessão/mídia): resolução do monitor ligada nos dois núcleos
- Estudo: ESPEC-RECRIACAO-02 §5.2 (o Misc é o canivete da sessão e traz, entre os comandos de exibição, a resolução; SwitchDisplay carrega a geometria do monitor) e ESPEC-RECRIACAO-03 §7/§8 (a exibição que o controlador vê é a geometria anunciada do monitor).
- Auditoria: nenhum tipo da sessão tratava resolução — o pedido cairia em tipo_desconhecido no ServidorSessao e a confirmação não tinha consumidor no ClienteSessao (grep "resolu" zerado nos dois núcleos). Lacuna real de núcleo provada por leitura dos dois núcleos na master (head 40c8878).
- Implementação (só recriacao/, código novo a partir da spec): novos `recriacao/servidor/vd_servidor_resolucao.py` (ResolucaoHost com backend injetável que declara suporte e modos aceitos, BackendResolucaoSimulado honesto, monitor anunciado e faixas 320..7680 x 200..4320 validados, segredo recusado, resposta só depois que o backend aplica, restauração da resolução original no fim da sessão) e `recriacao/cliente/vd_cliente_resolucao.py` (ResolucaoRemota com a mesma validação; geometria só muda com a confirmação do host); os dois núcleos ganharam `fabrica_resolucao=`, despacho dos tipos resolucao/resolucao_estado com o serviço de exibição assinado dos dois lados, pedido local `definir_resolucao()` no cliente, `restaurar_resolucao_local()` no host, geometria anunciada atualizada dos dois lados e `resolucao` nas visões. READMEs de servidor e cliente atualizados.
- Validação: 31 verificações locais passaram (módulos puros, login completo dos dois núcleos reais, pedido confirmado de ponta a ponta, geometria atualizada dos dois lados, restauração pelo operador, recusas de monitor/dimensão/modo/segredo/backend/sem assinatura/sem fábrica, regressão de test_delay). Pendente de máquina real: backend de plataforma que troca o modo de vídeo de verdade.
- Commits: servidor resolução b6477b4, cliente resolução 4e7b17a, servidor sessão 1584da3, cliente sessão 264ff6f, README servidor fce7e4f, README cliente a0226f6. Sem build; fork e design intocados.

## 21/12/2026 01:32 — RE núcleo (sessão/impressora remota): impressora remota ligada nos dois núcleos
- Estudo: ESPEC-RECRIACAO-02 §5.2 (ControlPermissions traz "impressora remota" entre as permissões da sessão; o Misc é o canivete da sessão) e o comportamento isolado já especificado em recriacao/extras/vd_impressora.py (trabalho com nome, cópias dentro de faixa e impressora escolhida entre as do aparelho).
- Auditoria: a permissão `impressora` existia em PERMISSOES_TODAS dos dois núcleos e o módulo de extras vivia isolado, mas nenhum tipo de mensagem da sessão consumia a permissão — um pedido de impressão remota cairia em tipo_desconhecido no ServidorSessao e a confirmação não tinha consumidor no ClienteSessao. Lacuna real de núcleo provada por leitura dos dois núcleos na master (head f16d813).
- Implementação (só recriacao/, código novo a partir da spec): novos `recriacao/servidor/vd_servidor_impressora.py` (ImpressoraHost com backend injetável que declara suporte e impressoras disponíveis, BackendImpressoraSimulado honesto, documento só nome de 1 a 120, formato pdf/texto/imagem/bruto, cópias inteiras de 1 a 20, impressora pedida precisa estar entre as disponíveis, segredo e campo desconhecido recusados, resposta só depois que o backend aceita, trabalho aceito não se desfaz ao tirar a permissão nem ao encerrar, visão só com suporte/impressoras/contadores) e `recriacao/cliente/vd_cliente_impressora.py` (ImpressoraRemota com a mesma validação; estado local só muda com a confirmação do host); os dois núcleos ganharam `fabrica_impressora=`, despacho dos tipos imprimir/impressora_estado exigindo a permissão `impressora`, pedido local `imprimir()`/`pedir_impressao()` no cliente, ajuste de permissão no padrão das outras features e `impressora` nas visões dos dois lados. READMEs de servidor e cliente atualizados.
- Validação: 51 verificações locais passaram (módulos puros, login completo dos dois núcleos reais, pedido confirmado de ponta a ponta, recusas sem permissão/sem fábrica/sem suporte/campo inválido/segredo dos dois lados, trabalho aceito preservado ao tirar a permissão, regressão de test_delay). Pendente de máquina real: backend que imprime de verdade na máquina do Leozera.
- Commits: servidor impressora 04c56ec, cliente impressora 4895542, servidor sessão 4ab92f6, cliente sessão 4d16450, README servidor 36ab839, README cliente 70df7ca. Sem build; fork e design intocados.

## 21/12/2026 01:42 — RE núcleo (sessão/mídia): display virtual ligado nos dois núcleos
- Estudo: ESPEC-RECRIACAO-03 §2/§7 (a sessão precisa de uma tela pra capturar; aparelho sem monitor físico abre numa tela preta sem um monitor de software) e o comportamento isolado já especificado em recriacao/extras/vd_display_virtual.py (modos desligado/quando_precisar/sempre, índice 0 reservado pro headless só sem monitor físico, extras a partir de 1, modo de tela validado, teto de monitores, fim da sessão desliga o que ela criou no quando_precisar).
- Auditoria: o display virtual vivia isolado nos extras, com estado em arquivo, e nenhum tipo de mensagem da sessão o consumia — o pedido cairia em tipo_desconhecido no ServidorSessao e a confirmação não tinha consumidor no ClienteSessao. Lacuna real de núcleo provada por leitura dos dois núcleos na master (head 7f7a1f0).
- Implementação (só recriacao/, código novo a partir da spec): novos `recriacao/servidor/vd_servidor_display.py` (DisplayHost com backend injetável que declara suporte e presença de monitor físico, BackendDisplaySimulado honesto, finalidades headless/extra/privacidade, índice 0 só sem físico, modo de tela 640..7680 x 480..4320 a 24..240 Hz, teto padrão 2, segredo e campo desconhecido recusados, resposta só depois que o backend aceita, fim da sessão desliga o criado no quando_precisar e desligar_local do operador) e `recriacao/cliente/vd_cliente_display.py` (DisplayRemoto com a mesma validação; monitor só entra nos ligados com a confirmação do host); os dois núcleos ganharam `fabrica_display=`, despacho dos tipos display_virtual/display_virtual_estado exigindo o serviço de exibição assinado dos dois lados, pedidos locais `criar_display_virtual()`/`trocar_modo_display_virtual()`/`desligar_display_virtual()` no cliente, `desligar_display_local()` no host e `display_virtual` nas visões. READMEs de servidor e cliente atualizados.
- Validação: 40 verificações locais passaram (módulos puros, login completo dos dois núcleos reais, criar/trocar modo/desligar confirmados de ponta a ponta, headless com e sem físico, teto, modos quando_precisar/sempre, recusas de forma/segredo/backend/sem assinatura/sem fábrica, encerramento desligando o virtual do host, regressão de test_delay). Pendente de máquina real: backend com o driver de exibição indireto de verdade na máquina do Leozera.
- Commits: servidor display 6b765d6, cliente display eabe72c, servidor sessão f36d2eb, cliente sessão 434d1a6, README servidor 5a72e97, README cliente a02499f. Sem build; fork e design intocados.

## 21/12/2026 01:52 — RE núcleo (sessão/mídia): pedido de quadro-chave ligado nos dois núcleos
- Estudo: ESPEC-RECRIACAO-03 §1, §3 e §8 (o quadro codificado carrega a flag de keyframe; espectador novo e troca de monitor provocam um quadro completo) e o comportamento isolado de `vd_servidor_codificador.py` (`pedir_chave()`: "o cliente perdeu um delta") e de `vd_cliente_decodificador.py` (`precisa_chave` ao receber delta sem chave ou buraco na sequência).
- Auditoria: nenhum tipo da sessão ligava os dois — o codificador sabia forçar a chave e o decodificador sabia pedir, mas o pedido cairia em tipo_desconhecido no ServidorSessao e a confirmação não tinha consumidor no ClienteSessao; o vídeo de quem perdeu um pacote só voltava no próximo quadro-chave do intervalo (padrão 120 quadros). Lacuna real de núcleo provada por leitura dos dois núcleos e dos dois codecs na master (head ad98baa).
- Implementação (só recriacao/, código novo a partir da spec): o ServidorSessao ganhou `ao_pedir_quadro_chave=` (retorno que a montagem liga no pedir_chave() do codificador), o tipo pedir_quadro_chave exigindo o serviço de vídeo assinado, com monitor validado e segredo recusado, confirmação quadro_chave_pedido só depois que o retorno aceita, contador na visao_cm e solicitações automáticas ao assinar o vídeo, trocar de monitor e trocar a fonte; sem o retorno, quadro_chave_indisponivel e nada é contado. O ClienteSessao ganhou o pedido local `pedir_quadro_chave()`, a confirmação contada em quadros_chave_confirmados e os contadores na visao_local. READMEs de servidor e cliente atualizados.
- Validação: 21 verificações locais passaram (login completo dos dois núcleos reais, pedido confirmado de ponta a ponta com o CodificadorServidor real forçando a chave, decodificador real marcando precisa_chave, solicitações por assinatura e por troca de monitor, recusas de monitor/segredo/sem assinatura/sem retorno dos dois lados, regressão de test_delay). Pendente de máquina real: ver o quadro forçado com o encoder de verdade (libvpx/FFmpeg) na máquina do Leozera.
- Commits: servidor sessão c9da448, cliente sessão 514d677, README_servidor sessão c9da448, README_cliente sessão 514d677. Sem build; fork e design intocados.

## 21/12/2026 02:02 — RE núcleo (sessão/mídia): gravação automática do host ligada nos dois núcleos
- Estudo: ESPEC-RECRIACAO-03 §1 passo 5 e §7 (gravar a sessão no lado controlador, que já existia, e "gravação automática de sessões recebidas (lado host)", com o host permitindo ou não) e ESPEC-RECRIACAO-02 §5.2 (gravação entre as permissões de ControlPermissions e os comandos Misc).
- Auditoria: a permissão `gravacao` existia em PERMISSOES_TODAS dos dois núcleos e o controlador gravava a própria sessão, mas o núcleo do host não tinha fábrica, não gravava quadro nenhum e o controlador nunca ficava sabendo que o host estava gravando. Lacuna real de núcleo provada por leitura dos dois núcleos na master (head a10949f).
- Implementação (só recriacao/, código novo a partir da spec): novos `recriacao/servidor/vd_servidor_gravacao.py` (GravacaoHost com backend injetável, BackendGravacaoSimulada em dry-run honesto sem arquivo, começo automático na ativação com a permissão concedida, grava os quadros que receber_quadro aceita distribuir com validação de forma/codec/seq/teto/segredo, aviso gravacao_host_estado ao começar e ao parar com totais, tirar a permissão para na hora, operador para/retoma local, fim da sessão fecha com totais) e `recriacao/cliente/vd_cliente_gravacao_host.py` (GravacaoHostRemota: estado e totais só com o aviso do host, forma estrita); os dois núcleos com `fabrica_gravacao=`/`fabrica_gravacao_host=`, despacho do aviso, `parar_gravacao_local()`/`retomar_gravacao_local()` no host e `gravacao_host` nas visões. READMEs atualizados.
- Validação: 50 verificações locais passaram (módulos puros + login completo dos dois núcleos reais, começo automático avisado, quadros distribuídos gravados, quadro não anunciado fora, parada local e por permissão dos dois lados, sem permissão/sem fábrica/não automática, regressão de test_delay). Pendente de máquina real: backend que grava e muxa pra WebM de verdade na máquina do Leozera.
- Commits: servidor gravação 2378d29, cliente gravação host 897ba5c, servidor sessão 8b82dbb, cliente sessão 45fd71d, README servidor 7db3b4c, README cliente e82f3e1. Sem build; fork e design intocados.

## 21/12/2026 02:12 — RE núcleo (sessão/arquivos): pastas do host ligadas nos dois núcleos
- Estudo: ESPEC-RECRIACAO-02 §5.2 (FileAction/FileResponse com leitura de diretórios, envio em blocos, confirmações, cancelamento, remoção e renomeação).
- Auditoria: a sessão só movia blocos (arquivo_inicio/bloco/confirmacao/cancelar pelo GerenciadorArquivos); listar pasta, remover e renomear não tinham tipo nenhum e cairiam em tipo_desconhecido nos dois núcleos. Lacuna real de núcleo provada por leitura na master (head 508f672).
- Implementação (só recriacao/, código novo a partir da spec): novos `recriacao/servidor/vd_servidor_pastas.py` (PastasHost, backend injetável com suporte declarado, BackendPastasSimulado com árvore em memória, caminho relativo sem absoluto nem "..", remover só com confirmar literal True, segredo/campo desconhecido recusados, resposta pasta_estado só após o backend aceitar, visão do host só com suporte e contadores) e `recriacao/cliente/vd_cliente_pastas.py` (PastasRemotas, mesma validação, estado só com a confirmação do host); núcleos com `fabrica_pastas=`, tipos pasta_listar/pasta_remover/pasta_renomear/pasta_estado exigindo permissão arquivo + serviço de arquivo assinado, pedidos locais listar_pasta/remover_pasta/renomear_pasta no cliente e `pastas` nas visões. READMEs atualizados.
- Validação: 22 verificações locais passaram (módulos puros + login completo dos dois núcleos reais, listar/remover/renomear de ponta a ponta, recusas de caminho/segredo/sem confirmação, regressão de test_delay). Pendente de máquina real: backend sobre o disco de verdade na máquina do Leozera.
- Commits: servidor pastas 5fe6441, cliente pastas 8ff692a, servidor sessão 0baa729, cliente sessão 1e8bad2, README servidor 288cceb, README cliente 31899ef. Sem build; fork e design intocados.

## 21/12/2026 02:22 — RE núcleo (sessão/entrada): toque e caneta ligados na entrada da sessão
- Estudo: ESPEC-RECRIACAO-02 §5.2 (família de entrada da sessão com TouchEvent e PointerDeviceEvent, além de mouse e teclado) e ESPEC-RECRIACAO-03 §4 (eventos chegam do controlador como mensagens e o serviço de entrada do host traduz e injeta, com vigia de presos e soltura no fim).
- Auditoria: o adaptador EntradaSessao só conhecia mouse_mover/mouse_botao/mouse_rolar/tecla/texto e o ServicoEntrada não tinha tipo nenhum pra toque ou caneta — evento de toque ou caneta caía em tipo desconhecido e era recusado nos dois sentidos úteis (o cliente manda pelo enviar_entrada genérico, mas o host não aplicava). Lacuna real de núcleo provada por leitura dos arquivos na master (head be46da6).
- Implementação (só recriacao/, código novo a partir da spec): `vd_injecao.py` ganhou EventoToque (identificador multitoque, fase iniciar/mover/encerrar/cancelar, x/y) e EventoCaneta (x/y, pressão 0..1000, inclinação -90..90, apertada, borracha) no ServicoEntrada, com conversão de coordenadas igual à do mouse, toques e caneta nos apertados, no vigia e no soltar tudo, e backend sem suporte falhando fechado; `vd_entrada_sessao.py` ganhou os tipos de evento toque e caneta com a forma do fio validada (inteiro de verdade, fase da lista, faixas, segredo recusado); docstrings dos dois núcleos de sessão registram o caminho. README da captura atualizado.
- Validação: 38 verificações locais passaram (serviço puro com conversão, multitoque, vigia encerrando toque preso, soltar tudo, descarte sem permissão, backend sem suporte falhando fechado; adaptador aceitando e recusando formas; login completo dos dois núcleos reais com toque e caneta ponta a ponta pelo enviar_entrada do cliente até o injetor simulado do host, e soltura da caneta no fim da sessão). Pendente de máquina real: backend de plataforma injetando toque/caneta de verdade (SendInput com ponteiro no Windows, CGEvent, XTest/uinput).
- Commits: injeção f2db95b, adaptador ed473fd, servidor sessão 4d211b3, cliente sessão 6f4588d, README captura 55a2c22. Sem build; fork e design intocados.

## 21/12/2026 02:32 — RE núcleo (sessão/elevação): elevação de privilégio ligada nos dois núcleos
- Estudo: ESPEC-RECRIACAO-02 §5.2 (Misc, o canivete da sessão) e ESPEC-RECRIACAO-05 §3.7 item 1 ("Pedir elevação (conexão padrão, permissão de teclado, quando o menu de elevação se aplica)"), §3.11 (CM com "Aceitar e elevar" e botão Elevar) e §6.5 (modo portátil sem instalação não tem elevação).
- Auditoria: nenhum tipo da sessão tratava elevação — grep de elevar/elevacao zerado nos dois núcleos na master (head b5c28de); o pedido cairia em tipo_desconhecido no servidor e a confirmação não tinha consumidor no cliente. Lacuna real de núcleo provada.
- Implementação (só recriacao/, código novo a partir da spec): novos `recriacao/servidor/vd_servidor_elevacao.py` (ElevacaoHost, backend injetável com suportado/instalado declarados, simulado dry-run honesto, pedido sem credencial nenhuma — quem confirma é a pessoa no aparelho na caixa do sistema —, segredo recusado, sem suporte ou modo portátil recusa, resposta elevacao_estado só após o backend aceitar, já elevado recusa de novo, tirar o teclado ou encerrar não desfaz) e `recriacao/cliente/vd_cliente_elevacao.py` (ElevacaoRemota, estado só com a confirmação do host, desconhecido sem confirmação); núcleos com `fabrica_elevacao=`, tipo elevar/elevacao_estado exigindo a permissão efetiva teclado, `pedir_elevar()` no cliente e `elevacao_estado` nas visões. READMEs atualizados.
- Validação: 39 verificações locais passaram (módulos puros + login completo dos dois núcleos reais, ponta a ponta, recusas sem permissão/sem fábrica/sem suporte/portátil/segredo, regressão de test_delay). Pendente de máquina real: backend que eleva de verdade (UAC/serviço no Windows).
- Commits: ver log local do ciclo. Sem build; fork e design intocados.

## 21/12/2026 02:42 — RE núcleo (mídia/codecs): codificador reconstrói backend que falha e cai pro software
- Estudo: ESPEC-RECRIACAO-03 §1 passo 1 (falhas repetidas disparam troca de capturador ou de encoder), §3 (encoder de hardware que falha repetidamente é desativado e o serviço reinicia em software; criação do encoder escolhido falhando cai pra VP9 software antes de desistir) e §9 item 4 (reconstrução segura de encoder sem cair a sessão).
- Auditoria: no `CodificadorServidor` (head 947fbcb), backend que falhava ao abrir, ao codificar ou devolvendo saída inválida era contado (`backend_falhou`/`backend_indisponivel`) mas ficava aberto pra sempre — todo quadro seguinte tentava o mesmo backend morto, sem teto de falhas seguidas, sem reconstrução e sem queda pro software. Lacuna real de núcleo provada por leitura do módulo.
- Implementação (só recriacao/, código novo a partir da spec): `vd_servidor_codificador.py` ganhou `teto_falhas_backend` (padrão 3, faixa 1 a 100) e `_registrar_falha_backend()`: no teto, codec de hardware (H264/H265) é fechado e desativado e o serviço reinicia em VP9 software (`quedas_software`); nos demais codecs o backend é fechado pra ser refeito do zero (`reconstrucoes`); a reconstrução força quadro-chave, zera as falhas seguidas e sucesso também zera; `resumo()` expõe falhas seguidas, teto, reconstruções e quedas. README do servidor atualizado.
- Validação: 32 verificações locais passaram (hardware falhando cai pro VP9 no teto e o quadro seguinte sai como chave sem derrubar a sessão, VP9 instável reconstrói o backend, indisponível repetido reconstrói, falha passageira não reconstrói, saída inválida de hardware cai pro software, regressão CRU de ponta a ponta com o decodificador real do cliente). Pendente de máquina real: encoder de hardware/libvpx/FFmpeg de verdade na máquina do Leozera.
- Commits: ver log local do ciclo. Sem build; fork e design intocados.


## 21/12/2026 02:52 — RE núcleo (captura/cursor): limite de formas guardadas no produtor do cursor
- ESPEC-03 §4 pede cache de formas do cursor com limite; o cliente (CursorRemoto) guarda 32 em LRU, mas o CapturaCursorHost guardava as enviadas sem limite: com mais de 32 formas, o host mandava cursor_usar de forma que o cliente já tinha esquecido e ele recusava (forma_nao_guardada). Produtor com limite_formas igual ao do cliente (padrão 32, 1..256), LRU com renovação ao usar, esquecimento contado no resumo e forma esquecida reenviada completa. 103 verificações locais com o CursorRemoto real. Pendente de máquina real: fonte do cursor do sistema por plataforma. Sem build; fork e design intocados.

## 21/12/2026 03:02 — RE núcleo (captura/sessão): reenvio da posição do cursor na troca de monitor
- ESPEC-03 §8 pede que, na troca de monitor, a posição do cursor seja reenviada já no referencial do novo monitor. O cliente tinha o tratamento local (ao_trocar_monitor), mas o CapturaCursorHost só emitia posição quando algo mudava: cursor parado depois da troca nunca era reenviado pelo host. Produtor ganhou reenviar_posicao() (próximo passo emite cursor_posicao com sequência nova, contagem no resumo) e a Sessao do servidor pede o reenvio a cada troca de monitor aceita. 23 verificações locais com os dois núcleos reais. Pendente de máquina real: fonte do cursor do sistema por plataforma. Sem build; fork e design intocados.

## 21/12/2026 03:12 — RE núcleo (mídia/codecs): decodificador reconstrói backend que falha
- ESPEC-03 §3/§9: interface única de encoder/decoder e reconstrução segura sem cair a sessão. No DecodificadorCliente, a falha do backend nem exigia quadro-chave novo nem descartava o backend morto (e a docstring dizia que fechava o decodificador, o que o código não fazia): todo quadro seguinte tentava o mesmo backend quebrado com a referência inválida. Agora a falha invalida a referência (`precisa_chave`), falhas seguidas até o teto (padrão 3, 1..100) fecham e descartam o backend (`reconstrucoes` no resumo), refeito pela fábrica no próximo quadro-chave; sucesso zera as falhas. 30 verificações locais. Pendente de máquina real: backend libvpx/FFmpeg de verdade. Sem build; fork e design intocados.

## 21/12/2026 03:22 — RE núcleo (mídia/exibição): renderizador descarta quadro fora de ordem por monitor
- ESPEC-03 §1 (passo 6, exibição) e §8 (troca de monitor): o quadro bruto que o DecodificadorCliente entrega traz `seq` e `monitor`, mas o RenderizadorCliente ignorava os dois — um quadro atrasado do monitor anterior, chegando depois da troca, era apresentado por cima do novo e devolvia destino e cursor pro referencial errado. Agora o renderizador guarda a última `seq` apresentada por monitor: `seq` menor ou igual é descartada sem tocar na superfície (`fora_de_ordem` no resumo), troca de monitor recomeça a sequência daquele monitor, quadro sem `seq` segue aceito, `seq` não inteira é recusada e `seq`/`monitor`/`carimbo` ficam em `ultimo_apresentado`. 24 verificações locais passaram, incluindo ponta a ponta com o decodificador CRU real. Pendente de máquina real: superfície Flutter/textura de verdade. Sem build; fork e design intocados.

## 21/12/2026 03:32 — RE núcleo (mídia/exibição): flag de quadro-chave liga decodificador ao renderizador
- Estudo: ESPEC-RECRIACAO-03 §3/§6 — a saída do DecodificadorCliente entrega em todo quadro bruto o campo `chave` (bool, flag de quadro-chave/keyframe).
- Auditoria: o RenderizadorCliente recusava qualquer campo com o trecho `chave` como segredo, então a ligação direta decodificador → renderizador (ao_entregar=receber) recusava 100% dos quadros decodificados com `quadro_com_segredo` (provado localmente: 0 apresentados). A rodada anterior registrou a pista e deixou a ligação fora de escopo.
- Implementação (só recriacao/, código novo a partir da spec): `vd_cliente_renderizacao.py` ganhou `_segredo_no_quadro()`: só o nome exato `chave` com valor bool é aceito (flag de keyframe) e fica em `ultimo_apresentado`; `chave` com outro tipo e nomes compostos (`chave_api`, `minha_chave`, `senha`, `token`) seguem recusados, e o cursor segue sem exceção. README do cliente atualizado.
- Validação: 21 verificações locais passaram, incluindo ponta a ponta com o decodificador CRU real apresentando quadro-chave e delta, e regressões de fora_de_ordem, seq, formato e segredos. Pendente de máquina real: superfície Flutter/textura de verdade. Sem build; fork e design intocados.


## 21/12/2026 03:42 — RE núcleo (encontro/sinalização): verificação de saúde (HealthCheck) nos dois lados
- Estudo: ESPEC-RECRIACAO-02 §3.5 — HealthCheck, mensagem de vivacidade com token, usada nas verificações de saúde da conexão de sinalização.
- Auditoria: o núcleo do encontro não conhecia o tipo — pedido caía em `nao_registrado` antes do registro ou em `tipo_desconhecido` depois dele (head 010c515). Lacuna real de núcleo provada por leitura.
- Implementação (só recriacao/, código novo): `vd_servidor_saude.py` (VerificacaoSaudeEncontro: eco exato do token, 1..128, campo desconhecido/segredo recusados) ligado no ServidorEncontro (parâmetro `saude=`, despacho antes da trava de registro, sem renovar presença; sem o módulo, `saude_indisponivel`) e `vd_cliente_saude.py` (SaudeEncontroCliente: pedido pendente único, prazo e relógio injetáveis, latência, token trocado/atraso recusados). READMEs do servidor e do cliente atualizados.
- Validação: 23 verificações locais passaram nos dois módulos novos, ponta a ponta entre eles; integração no atendimento conferida por leitura e análise estática de sintaxe (nesta rodada o código baixado do repo não foi executado, por regra de segurança da execução). Pendente de máquina real: sondar a saúde pela rede de verdade com dois aparelhos.
- Build: nenhum disparado. Fork e design intocados. Branch do intensivo não tocada.


## 21/12/2026 03:52 — RE núcleo (relé): guarda da janela de pareamento ligada no relé
- Estudo: ESPEC-RECRIACAO-02 §4.4 (passos 9 a 11) — pedido de relé com código de sessão gerado na hora, os dois lados se ligam ao relé com o mesmo código e o relé emparelha; oferta de relé tem janela de validade.
- Auditoria: o `ServidorRele` guardava `expira_em`, mas só `varrer()` aplicava o prazo — e nada chamava `varrer()` sozinho. `anexar()` aceitava lado a qualquer tempo e ativava sessão com a janela vencida. Lacuna real de núcleo provada por leitura (head 9d986ac).
- Implementação (só recriacao/, código novo): `vd_servidor_rele_guarda.py` (GuardaPareamentoRele: abrir/anexar/verificar/encerrar/varrer, padrão 120 s faixa 1..3600, relógio injetável, vencida marcada expirada na consulta) ligado no `ServidorRele` (`guarda_pareamento=`, registrar abre a janela, anexar vencido encerra com `prazo_pareamento` e recusa `prazo_pareamento_expirado`, `_encerrar` fecha a janela) e varredura periódica de 30 s no `ServidorReleTcp`. Sem o vizinho, comportamento anterior sem fingir guarda. README do servidor atualizado.
- Validação: 31 verificações locais passaram no módulo novo; integração conferida por leitura e análise estática de sintaxe (código baixado do repo não executado nesta rodada, por regra de segurança da execução). Pendente de máquina real: parear dois aparelhos de verdade pelo relé.
- Build: nenhum disparado. Fork e design intocados. Branch do intensivo não tocada.

## 21/12/2026 04:02 — RE nucleo (encontro/furo): rajada de furo do lado controlado
- Estudo: ESPEC-RECRIACAO-02 secao 4.3 passo 7 — o controlado dispara rajadas TCP/UDP pro endereco publico do controlador, em intervalos crescentes, e responde PunchHoleSent ao servidor de encontro.
- Auditoria: o ServidorEncontro entregava o aviso `furo` ao alvo e esperava `furo_enviado`, mas nenhum modulo do lado controlado disparava a rajada nem montava a confirmacao (head 8f334d5). Lacuna real de nucleo provada por leitura dos dois lados.
- Implementacao (so recriacao/, codigo novo): `recriacao/transporte/vd_encontro_rajada.py` — RajadaFuro com validacao fechada do aviso, plano de intervalos crescente com teto, remetentes UDP/TCP injetaveis, falha de canal contada sem derrubar, parar entre rajadas sem confirmacao e `montar_confirmacao()` no formato que o servidor espera. README do transporte atualizado.
- Validacao: 26 verificacoes locais passaram no modulo novo (autoria desta rodada). Interoperacao com o servidor conferida por leitura dos campos do aviso/confirmacao. Pendente de maquina real: rajada UDP/TCP de verdade contra NAT real.
- Build: nenhum disparado. Fork e design intocados. Branch do intensivo nao tocada.

## 21/12/2026 04:12 — RE nucleo (encontro/presenca): consulta de presenca ganha lado do cliente
- Estudo: ESPEC-RECRIACAO-02 secao 3.5 — OnlineRequest/OnlineResponse: o cliente pergunta ao servidor de encontro quais IDs de uma lista estao online; e o que alimenta os indicadores de presenca da lista de aparelhos.
- Auditoria: o ServidorEncontro ja respondia `consultar` com `presenca_resposta` (mapa id -> online), mas nenhum modulo do cliente montava o pedido nem conferia a resposta (busca zerada em cliente e transporte, head eeed0db). Lacuna real de nucleo provada por leitura dos dois lados.
- Implementacao (so recriacao/, codigo novo): `recriacao/cliente/vd_cliente_presenca.py` — ConsultaPresencaCliente com montar_consulta validado (IDs numericos de 4 a 12 digitos, dedup, teto 200, pendente unico com substituicao contada), receber_resposta fechado (tipo exato, prazo padrao 10 s faixa 0,1..120 com relogio injetavel, conjunto de IDs exato, valores bool, campo com cara de segredo recusado, atraso limpa o pendente), esta_online com None pra nao consultado e resumo sem IDs. README do cliente atualizado.
- Validacao: 32 verificacoes locais passaram no modulo novo (autoria desta rodada). Interoperacao com o servidor conferida por leitura dos campos. Pendente de maquina real: indicadores de presenca na lista de aparelhos de verdade.
- Build: nenhum disparado. Fork e design intocados. Branch do intensivo nao tocada.

## 21/12/2026 04:22 — RE núcleo (encontro/NAT): ConfigUpdate ligada nos dois lados
- Estudo: ESPEC-RECRIACAO-02 §3.4 e §5.1 — a resposta do teste de NAT pode carregar uma ConfigUpdate com a lista atualizada de servidores de encontro e um número de série, pra reconfigurar a frota sem recompilar o cliente.
- Auditoria: o ServidorEncontro nunca anexava config_update (o TesteNatServidor devolve a nat_resposta sem o campo) e o ClienteEncontro guardava o campo cru, sem validar serial nem lista — resposta velha ou forjada trocava os servidores sem conferência (head c013abe). Lacuna real de núcleo provada por leitura dos dois lados.
- Implementação (só recriacao/, código novo): `recriacao/servidor/vd_servidor_config_update.py` (ConfiguracaoEncontro: lista do operador, endpoints host:porta, 1 a 16, dedup, serial só pra frente) ligado no ServidorEncontro (`config_update=`/`servidores_encontro=`; nat_resposta ok carrega o campo, sem definição segue sem) e `recriacao/transporte/vd_encontro_config.py` (ValidadorConfigUpdate: serial inteiro maior que o aplicado, lista válida, campo desconhecido/segredo recusado) ligado no ClienteEncontro (só guarda o aceito; recusa fica em motivo_config_recusada). READMEs do servidor e do transporte atualizados.
- Validação: 42 verificações locais passaram nos dois módulos novos, com interoperabilidade servidor→cliente e replay recusado; ligações conferidas por leitura na master e análise estática de sintaxe (código baixado do repo não executado nesta rodada). Pendente de máquina real: a frota recebendo a lista nova pela rede de verdade.
- Commits: servidor config 8cd0c39, cliente validador 51717fd, servidor encontro 5d4533d, cliente encontro 98fcc6b, README servidor 05aa615, README transporte 4f345ad.
- Build: nenhum disparado. Fork e design intocados. Branch do intensivo não tocada.

## 21/12/2026 04:32 — RE núcleo (encontro/sinalização): SoftwareUpdate ligada nos dois lados
- Estudo: ESPEC-RECRIACAO-02 §5.1 — entre as famílias de sinalização, `SoftwareUpdate` (endereço de nova versão) é como o servidor de encontro avisa a frota de versão nova.
- Auditoria: nenhum lado conhecia o tipo — busca zerada por software_update/SoftwareUpdate no ServidorEncontro, no ClienteEncontro e no atualizador local (head 9d39b46); o anúncio do servidor nunca chegava a ninguém. Lacuna real de núcleo provada por leitura.
- Implementação (só recriacao/, código novo): `recriacao/servidor/vd_servidor_software_update.py` (AnuncioSoftwareUpdate: definição do operador com versão numérica e endereço https sem credencial, sem definição nada é anunciado, resumo só com a versão) ligado no ServidorEncontro (`software_update=`/`anuncio_software=`; após registro ok, o anúncio vai logo atrás da resposta) e `recriacao/transporte/vd_encontro_software_update.py` (ValidadorSoftwareUpdate: tipo e campos exatos, campo desconhecido/segredo recusado, versão maior que a do programa e que a já aceita, endereço https) ligado no ClienteEncontro (`versao_programa=`; anúncio tratado em qualquer estado, sem mudar de estado, aceito em `software_update` e recusa em `motivo_software_recusado`). READMEs do servidor e do transporte atualizados.
- Validação: 25 verificações locais passaram nos dois módulos novos (autoria desta rodada), com interoperabilidade servidor→cliente e replay recusado; ligações conferidas por leitura na master e análise estática de sintaxe (ast), sem executar o código baixado do repo. Pendente de máquina real: a frota recebendo o anúncio pela rede de verdade.
- Commits: servidor anúncio 88857ba, cliente validador 77b7a95, servidor encontro 9cf7fd8, cliente encontro 856211a, README servidor 3a18717, README transporte 5493fc5.
- Build: nenhum disparado. Fork e design intocados. Branch do intensivo não tocada.

## 21/12/2026 04:42 — RE núcleo (encontro/WebRTC): IceCandidate ligada nos dois lados
- Estudo: ESPEC-RECRIACAO-02 §4.4 e §5.1 — no caminho WebRTC, a oferta/resposta SDP viaja nas mensagens de furo/relay e os candidatos ICE trocam pelo próprio canal de sinalização (`IceCandidate`); o canal de dados nasce cifrado por DTLS.
- Auditoria: a sinalização WebRTC (`vd_webrtc.py`) validava candidatos isolada, mas nenhum lado do encontro transportava o tipo: o ClienteEncontro levantava erro pra `IceCandidate` em qualquer estado e o ServidorEncontro não tinha roteamento nenhum (busca zerada nos dois núcleos, head 9ec2d95). Lacuna real de núcleo provada por leitura.
- Implementação (só recriacao/, código novo): `recriacao/transporte/vd_encontro_ice.py` (ColetorIceCandidate: campos exatos, campo desconhecido/segredo recusado, linha candidate: com tipo válido, dedup, teto 64 por remetente, marco de fim, ordem host>srflx>prflx>relay, resumo sem linha/endereço) ligado no ClienteEncontro (trata em qualquer estado sem mudar de estado, aceitos em `candidatos_ice`, recusa em `motivo_ice_recusado`, `enviar_candidato_ice()` pro alvo em curso) e `recriacao/servidor/vd_servidor_ice.py` (RoteadorIce: de igual ao remetente, destino presente e online, dedup/teto por par, fim repassado uma vez) ligado no ServidorEncontro (`roteador_ice=`, `encaminhar_ice()` devolve a entrega só pro destino ou ice_resposta com o motivo). READMEs do transporte e do servidor atualizados.
- Validação: 23 verificações locais passaram nos dois módulos novos, com interoperabilidade servidor→cliente pelos núcleos reais (registro real no ServidorEncontro, entrega, alvo offline recusado, cliente guardando sem mudar de estado e enviando candidato/fim). Pendente de máquina real: troca ICE de verdade na negociação WebRTC na máquina do Leozera.
- Build: nenhum disparado. Fork e design intocados. Branch do intensivo não tocada.

## 21/12/2026 04:52 — RE núcleo (encontro/mesma rede): resposta de endereço local ligada no lado controlado
- Estudo: ESPEC-RECRIACAO-02 §4.2 passo 6 e §5.1 — FetchLocalAddr/LocalAddr: na mesma rede local, o servidor pede o endereço local do controlado em vez de coordenar o furo, e o controlador liga direto pela LAN.
- Auditoria: o ServidorEncontro já pedia (`pedir_endereco_local`) e já validava a resposta pelo AtalhoMesmaRede, e o ClienteEncontro já consumia o `endereco_local` da resposta do furo como controlador — mas, como controlado, nenhum módulo respondia ao aviso: `receber()` levantava mensagem inesperada em qualquer estado (head 1030309). Lacuna real de núcleo provada por leitura dos dois lados.
- Implementação: novo `recriacao/transporte/vd_encontro_endereco_local.py` (RespostaEnderecoLocal, original: aviso validado de forma fechada — tipo exato, controlador diferente do próprio aparelho, pedido até 64, tipo de conexão da lista da spec, campo desconhecido/segredo recusado — e resposta nos campos exatos que o servidor espera, com endereço de fonte injetável conferido como local de verdade, público recusado sem responder, resposta consumindo o pedido, resumo só com contadores); ClienteEncontro trata `pedir_endereco_local` em qualquer estado sem mudar de estado (`fonte_endereco_local=`, `motivo_endereco_local`, `endereco_local_resumo()`), sem o vizinho ou sem fonte nada é respondido. README do transporte atualizado.
- Validação: 24 verificações locais passaram no módulo novo (autoria desta rodada). A ligação no ClienteEncontro foi conferida por leitura na master e análise estática de sintaxe (ast.parse), sem executar o código baixado do repo. Pendente de máquina real: o atalho fechando pela LAN de verdade com dois aparelhos.
- Commits: módulo novo d826099, cliente encontro d120c6e, README transporte 5a35043, BRANDING (este registro). Verificado por leitura na master.
- Build: nenhum disparado. Fork e design intocados. Branch do intensivo não tocada.

## 21/12/2026 05:02 — RE núcleo (encontro/sinalização): proxy HTTP ligado nos dois lados
- Estudo: ESPEC-RECRIACAO-02 §5.1 — família Proxy HTTP da sinalização: `HttpProxyRequest` e `HttpProxyResponse` (método, caminho, cabeçalhos e corpo), para o cliente alcançar serviços HTTP através da infraestrutura do servidor.
- Auditoria: nenhum lado falava a família — busca zerada por HttpProxy/http_proxy/proxy_http no ClienteEncontro e no ServidorEncontro (head 43fa109); o `vd_proxy.py` existente é o proxy de saída SOCKS5/HTTP das conexões, outra peça. Lacuna real de núcleo provada por leitura dos dois núcleos.
- Implementação (só recriacao/, código novo): `recriacao/transporte/vd_encontro_proxy_http.py` (ProxyHttpCliente: pedido validado de forma fechada — método da lista, caminho relativo, corpo com teto, cabeçalho de segredo recusando o pedido — e resposta casada com o pendente pelo identificador, órfã/repetida recusada; ProxyHttpEncontro: mesma validação antes de executar, executor injetável, sem executor `executor_indisponivel`, exceção virando `executor_falhou` sem vazar, resposta sem set-cookie nem cabeçalhos de segredo) ligado no ClienteEncontro (`pedir_http_proxy()`, `HttpProxyResponse` em qualquer estado sem mudar de estado, `resposta_http_proxy`/`motivo_http_proxy`/`proxy_http_resumo()`) e no ServidorEncontro (tipo interno `proxy_http` de aparelho registrado, `proxy_http=`/`executor_http=`/`definir_executor_http()`, resposta `proxy_http_resposta`). READMEs do transporte e do servidor atualizados.
- Validação: 22 verificações locais passaram no módulo novo (autoria desta rodada). As ligações nos dois núcleos foram conferidas por leitura na master e análise estática de sintaxe (ast.parse), sem executar o código baixado do repo. Pendente de máquina real: chamada HTTP de verdade através da sinalização na máquina do Leozera.
- Commits: módulo novo 60102e1, cliente encontro b9ff525, servidor encontro f80aabe, README transporte 92f82e6, README servidor 74353ef, BRANDING (este registro).
- Build: nenhum disparado. Fork e design intocados. Branch do intensivo não tocada.

## 21/12/2026 05:22 — RE núcleo (sessão/exibição): caixa de mensagem (MessageBox/BackNotification) ligada nos dois lados
- Estudo: ESPEC-RECRIACAO-02 §5.2 — na família de exibição e sessão, `MessageBox` mostra uma caixa de mensagem ao outro lado e `BackNotification` devolve a escolha de quem viu a caixa.
- Auditoria: nenhum dos dois núcleos da sessão conhecia a família — busca zerada por caixa_mensagem/message_box nos núcleos de sessão do servidor e do cliente (head 5dae3e1). Lacuna real de núcleo provada por leitura dos dois lados.
- Implementação (só recriacao/, código novo): `recriacao/servidor/vd_servidor_caixa.py` (CaixaMensagemHost: uma caixa por vez, título 1..120, texto 1..2000, botões 1..3 de ok/cancelar/sim/nao sem repetir, ícone info/aviso/erro/pergunta, resposta só confirma casando id e botão oferecido, cancelamento local) e `recriacao/cliente/vd_cliente_caixa.py` (CaixaMensagemCliente: forma fechada, uma pendente por vez, responder uma vez só com botão oferecido, cancelamento/confirmação casados por id); núcleos ligados com `fabrica_caixa=`, `mostrar_caixa_mensagem()`/`cancelar_caixa_mensagem_local()` no servidor e `responder_caixa_mensagem()`/`visao_caixa()` no cliente; sem a fábrica, `caixa_indisponivel`. READMEs do servidor e do cliente atualizados.
- Validação: 36 verificações locais passaram nos dois módulos novos, com o fluxo completo host → cliente → resposta → confirmação. Ligações conferidas por leitura e análise estática de sintaxe (ast.parse), sem executar o código baixado do repo. Pendente de máquina real: a caixa desenhada na interface de verdade.
- Build: nenhum disparado. Fork e design intocados. Branch do intensivo não tocada.

## 21/12/2026 05:32 — RE núcleo (sessão/áudio): chamada de voz ligada nos dois lados
- Estudo: comportamento público da chamada de voz do software original — durante uma sessão o controlador pode iniciar uma chamada de voz, o host recebe o pedido e aceita ou recusa, qualquer lado pode encerrar, e sem aceite não há canal de voz.
- Auditoria: nenhum dos dois núcleos da sessão tratava chamada de voz — busca zerada por chamada_voz/voz/voice em vd_servidor_sessao.py e vd_cliente_sessao.py (o pedido cairia em tipo_desconhecido); o áudio existente é o de reprodução (som do host), não a conversa. Lacuna real de núcleo provada por leitura dos dois lados.
- Implementação (só recriacao/, código novo): `recriacao/servidor/vd_servidor_voz.py` (ChamadaVozHost: pedido deixa aguardando, aceitar_local/recusar_local gera chamada_voz_estado ativa/recusada, encerramento por qualquer lado, uma chamada por vez, estados aguardando/ativa/recusada/encerrada, campo desconhecido ou com cara de segredo recusa sem mudar o estado, visão só com estado e contadores) e `recriacao/cliente/vd_cliente_voz.py` (ChamadaVozRemota: pedir() monta o pedido, receber() valida a chamada_voz_estado, encerrar() monta o encerramento); núcleos ligados com `fabrica_voz=`, pedido no servidor só com a sessão ativa, a permissão audio e o serviço de áudio assinado, pedidos locais dos dois lados, `voz` nas visões dos dois lados e a chamada encerrada junto com a sessão; sem a fábrica, `voz_indisponivel`. READMEs do servidor e do cliente atualizados.
- Validação: 47 verificações locais passaram nos dois módulos novos e na integração com login completo entre os núcleos reais da sessão (pedir → aceitar → ativa → encerrar pelos dois lados, recusar, sem permissão, sem assinatura, sem fábrica, campo com segredo e regressão de test_delay). Pendente de máquina real: microfone e alto-falante de verdade e a captura/reprodução da voz.
- Commits: servidor voz 810abfa, cliente voz bf4e1c7, servidor sessão a565a76, cliente sessão 4713a7b, README servidor cd335b5, README cliente 853f26a, BRANDING (este registro).
- Build: nenhum disparado. Fork e design intocados. Branch do intensivo não tocada.

## 21/12/2026 05:42 — RE núcleo (sessão/mídia): captura de tela ligada nos dois núcleos
- Estudo: ESPEC-RECRIACAO-01 §6 (captura de tela entre as funções de sessão do grupo session_*) e comportamento público do software original (foto instantânea do monitor visto, sem mexer no fluxo contínuo de vídeo).
- Auditoria: busca zerada por captura_tela/screenshot nos dois núcleos de sessão (head 8d5eb7d); um pedido cairia em tipo_desconhecido. Lacuna real de núcleo provada por leitura.
- Implementação: novos `recriacao/servidor/vd_servidor_captura_tela.py` (CapturaTelaHost, backend injetável com suporte declarado, monitor validado, foto validada em dimensões/formato png-jpeg/base64 até 20 MiB, segredo recusado, visão só com suporte e contadores) e `recriacao/cliente/vd_cliente_captura_tela.py` (CapturaTelaRemota: um pedido por vez, foto só aceita casando com o monitor pendente, resumo só com metadados, dados só por dados_ultima()); núcleos com fabrica_captura_tela=, tipo captura_tela_pedir no servidor exigindo sessão ativa + serviço de vídeo assinado, pedir_captura_tela()/visao_captura_tela()/dados_captura_tela() no cliente, captura nas visões e pendente encerrado com a sessão; sem fábrica, captura_tela_indisponivel. READMEs atualizados.
- Validação: 22 verificações locais passaram nos dois módulos novos (interoperação completa entre eles, monitor divergente, sem suporte/backend, foto inválida, segredo e campo desconhecido); a ligação nos núcleos foi conferida por leitura na master e análise estática de sintaxe, sem executar o código baixado do repo. Pendente de máquina real: backend de captura de verdade (DXGI/X11/Wayland) e foto de tela real.
- Commits: servidor captura aedd165, cliente captura 5818cbe, servidor sessão 6e48f68, cliente sessão d64e4ae, README servidor de62a78, README cliente 0a51f68, BRANDING (este registro).
- Build: nenhum disparado. Fork e design intocados. Branch do intensivo não tocada.

## 21/12/2026 05:52 — RE núcleo (entrada/teclado): modo de teclado ligado na sessão (ESPEC-03 §4)
- Estudo: ESPEC-RECRIACAO-03 §4 (modos de mapeamento de teclado mapa/traduzido/legado, selecionáveis pelo usuário) e o módulo de modos da captura (`vd_injecao_teclado.py`: preferência, `traduzir()` e `aplicar()`).
- Auditoria: o módulo de modos existia isolado, sem consumidor — `EntradaSessao` montava o `EventoTecla` direto com código e caractere, nenhum campo de modo viajava na mensagem `entrada` e o `enviar_entrada` do cliente nem conhecia o modo. A escolha do controlador nunca valia no host. Lacuna real de núcleo provada por leitura (head b62b9af).
- Implementação (só recriacao/, código novo): `vd_entrada_sessao.py` aceita `modo_teclado` no nível da mensagem de entrada, valida com `normalizar_modo`, guarda o modo da conexão (persiste pras teclas seguintes) e passa cada tecla por `traduzir()` antes de injetar (traduzido digita o imprimível como texto e cai pro mapa em atalho/especial, legado por caractere com especiais por código, mapa exige o código físico); modo desconhecido recusa o evento sem trocar o modo vigente e `visao()` expõe o modo. Cliente: `enviar_entrada(evento, modo_teclado=...)` valida contra a lista local e põe o modo na mensagem (fora da lista, `modo_teclado_desconhecido` e nada sai). Servidor: só registro no docstring — o `_tratar_entrada` já repassa a mensagem inteira ao adaptador. READMEs de captura e cliente atualizados.
- Validação: 27 verificações locais passaram (regressão sem modo, traduzido virando texto e caindo pro mapa com Ctrl/especial, soltar sem digitar, legado por caractere, mapa sem código recusado, modo desconhecido/segredo no fio recusado preservando o vigente, mouse intacto, e login completo cliente/servidor reais com a fábrica de entrada digitando pelo modo). Pendente de máquina real: injeção de verdade no Windows do host.
- Commits: entrada sessão af56e0b, cliente sessão 41a4f02, servidor sessão 906ae0e, README captura 482152c, README cliente 63390e0, BRANDING (este registro).
- Build: nenhum disparado. Fork e design intocados. Branch do intensivo não tocada.

## 21/12/2026 06:02 — RE núcleo (sessão/mídia): sonda de atraso do test_delay ligada ao QoS (ESPEC-03 §7)
- Estudo: ESPEC-RECRIACAO-03 §7 e item 5 do §9 (sonda de atraso → taxa de bits → FPS, com histerese) e o texto da própria LigacaoQos, que diz se alimentar "a partir do test_delay da sessão".
- Auditoria: o circuito estava aberto nos dois núcleos (head a798050): o cliente media o atraso do test_delay e guardava em ultimo_atraso só pra si, sem nunca devolver o valor; o servidor só ecoava o carimbo no test_delay_resposta e o ServidorSessao não tinha fábrica de QoS — ControladorQos/LigacaoQos só recebiam espectador pelas opções de exibição, nunca a sonda de rede. Lacuna real de núcleo provada por leitura dos dois núcleos.
- Implementação (só recriacao/, código novo): novo `recriacao/servidor/vd_servidor_qos_sonda.py` (SondaQosHost sobre a LigacaoQos: qos_sonda com atraso_ms de 0 a 120000, campo desconhecido/com cara de segredo/formato errado recusam sem tocar no QoS, espectador "sessao" — o mesmo das opções —, ciclo na hora e resposta qos_estado com parâmetros/destinos/resumo; passo_sem_resposta() pro laço do host; encerrar tira o espectador). Servidor: fabrica_qos_sonda=, tipo qos_sonda na sessão ativa, passo_qos_sem_resposta() nos dois níveis e qos na visao_cm; sem fábrica, qos_indisponivel. Cliente: _receber_test_delay devolve qos_sonda com o atraso medido em ms, qos_estado validado (fps/taxa_bps numéricos) guardado e visao_qos(). READMEs do servidor e do cliente atualizados.
- Validação: 28 verificações locais passaram (unidade da sonda com ritmo/codificador injetados, login completo dos dois núcleos reais, ponta a ponta test_delay → qos_sonda → qos_estado com taxa aplicada no codificador, recusas sem tocar no QoS, passo sem resposta, espectador removido ao encerrar, regressão sem fábrica com qos_indisponivel e test_delay intacto). Pendente de máquina real: ritmo/codificador de verdade (libvpx/FFmpeg) recebendo a taxa e o efeito visível da adaptação na máquina do Leozera.
- Commits: sonda cc1528d, servidor sessão 1f71e01, cliente sessão 55932cb, README servidor f23dae2, README cliente 3696934, BRANDING (este registro).
- Build: nenhum disparado. Fork e design intocados. Branch do intensivo não tocada.

## 21/12/2026 06:12 — RE núcleo (mídia/codecs): eleição compartilhada de codec entre espectadores (ESPEC-03 §3)
- Estudo: ESPEC-RECRIACAO-03 §3 (negociação de codec: "com vários espectadores, vale a preferência mais frequente que o host consiga codificar e todos consigam decodificar"; sem preferência válida, padrão VP9 com queda pra VP9 software) e §1 (serviço de vídeo único por monitor, distribuído pras conexões inscritas).
- Auditoria: `negociar_codec()` no servidor de sessão olhava um login de cada vez, sem nenhum estado entre sessões (head 1445f7f) — dois espectadores podiam negociar codecs diferentes pro mesmo encoder único e a preferência da maioria nunca valia. Lacuna real de núcleo provada por leitura.
- Implementação (só recriacao/, código novo): novo `recriacao/servidor/vd_servidor_codec_eleicao.py` (EleicaoCodec: voto por sessão ativa registrado na ativação e removido no encerramento, candidatos = host ∩ login novo ∩ todos os ativos, maioria com desempate pela preferência do novo e depois VP9, encoder falhando cai pra VP9 candidato, falha fechada sem_codec_comum/encoder_falhou, visão só com contadores); `vd_servidor_sessao.py` negocia o login pela eleição quando o módulo carrega (sem ele, a individual de antes), guarda decodifica/prefere nos dados do login e expõe `codec_compartilhado()`/`eleicao_codec` na visao_cm. Sessão ativa não troca de codec no meio (reconstrução do encoder é da montagem, §8). README do servidor atualizado.
- Validação: 23 verificações locais passaram (unidade da eleição + login completo com o cliente real: maioria AV1 vencendo VP8 do terceiro login, único comum VP8 pro quarto, votos removidos ao encerrar, regressão de test_delay). Pendente de máquina real: encoder único de verdade servindo vários espectadores.
- Build: nenhum disparado. Fork e design intocados. Branch do intensivo não tocada.

## 21/12/2026 06:22 — RE núcleo (sessão/arquivos): sessão dedicada de transferência de arquivos (ESPEC-03 §6)
- Estudo: ESPEC-RECRIACAO-03 §6 ("Existe também o modo sessão dedicada de transferência de arquivos — o controlador abre a sessão já em modo arquivo, com navegador de pastas dos dois lados") e ESPEC-RECRIACAO-02 §5.2 (família FileAction/FileResponse e pastas na sessão).
- Auditoria: o login dos dois núcleos não tinha campo de modo (head 12f5fbb) — só existia a sessão remota completa, com negociação de codec obrigatória e a grade inteira de permissões; abrir só pra mover arquivos exigia até codec comum entre host e controlador. Lacuna real de núcleo provada por leitura.
- Implementação (só recriacao/, código novo): `vd_servidor_sessao.py` aceita `"modo": "arquivo"` no login — ativa sem negociar codec, permissão efetiva reduzida a arquivo, assinatura de outro serviço recusada (servico_fora_do_modo_arquivo), modo inválido e modo sem permissão de arquivo recusados no login, `modo` no login_ok e na visao_cm, sem voto na eleição de codec; `vd_cliente_sessao.py` com `modo_sessao="arquivo"` na ConfigCliente pedindo o modo, ativando sem codec, recusando assinar outro serviço no próprio lado e expondo `modo` na visao_local. READMEs dos dois lados atualizados.
- Validação: 17 verificações locais passaram (login completo dos dois núcleos reais nos dois modos, sessão de arquivo ativa sem codec comum, recusas de modo/permissão/assinatura, regressões do modo remoto e do test_delay). Pendente de máquina real: navegador de pastas dos dois lados sobre o disco de verdade.
- Build: nenhum disparado. Fork e design intocados. Branch do intensivo não tocada.

## 21/12/2026 06:32 — RE núcleo (sessão): troca de lado ligada nos dois núcleos (ESPEC-05 §3.7 item 14)
- Estudo: ESPEC-RECRIACAO-05 §3.7 item 14 ("Trocar de lado (com confirmação; exige uma sessão só daquele par, versão mínima do par e permissão de teclado)") e ESPEC-RECRIACAO-02 §5.2 (troca de lado entre os comandos Misc da sessão).
- Auditoria: nenhum tipo de troca de lado existia nos dois núcleos de sessão (head cde5b2f) — o pedido cairia em tipo desconhecido dos dois lados; seguir o cursor/janela (item do menu de exibição) também não existe, mas a troca de lado é o comando de sessão que faltava no núcleo. Lacuna real provada por leitura dos dois núcleos e das specs.
- Implementação (só recriacao/, código novo): novos `recriacao/servidor/vd_servidor_troca_lado.py` (TrocaLadoHost: confirmação literal True, versão do par inteira >= VERSAO_MINIMA_TROCA 1, exatamente 1 sessão ativa do par contada pelo núcleo, segredo recusado, segunda troca recusada) e `recriacao/cliente/vd_cliente_troca_lado.py` (TrocaLadoRemota: pedido montado confirmado, estado só com a confirmação do host); os dois núcleos com `fabrica_troca_lado=`, despacho do tipo `trocar_lado`/`troca_lado`, permissão `teclado` exigida dos dois lados, pedido local `pedir_troca_lado(versao)` no cliente, `troca_lado_aceita` na visao_cm do servidor; aceita, o host confirma e encerra a sessão com o motivo troca_lado pros papéis reabrirem invertidos. READMEs atualizados.
- Validação: 29 verificações locais passaram (módulos puros, login completo dos dois núcleos reais, aceitação de ponta a ponta encerrando a sessão dos dois lados, recusas por confirmação/versão/segunda sessão do par/segredo/sem permissão, regressão de sessão ativa). Pendente de máquina real: reabrir os papéis invertidos no programa de verdade, na máquina do Leozera.
- Build: nenhum disparado. Fork e design intocados. Branch do intensivo não tocada.

## 21/12/2026 06:42 — RE núcleo (sessão/entrada): atenção segura Ctrl+Alt+Del ligada nos dois núcleos
- Estudo: ESPEC-RECRIACAO-05 §3.9 item 10 ("Enviar Ctrl+Alt+Del (par Linux ou SAS habilitado, fora do modo só visualização)"), ESPEC-RECRIACAO-02 §5.2 (comandos Misc da sessão) e ESPEC-RECRIACAO-03 §4 (entrada remota: a atenção segura não é tecla comum, quem entrega é o mecanismo do sistema).
- Auditoria: nenhum tipo de atenção segura existia nos dois núcleos de sessão (head 37ccc21) — o pedido cairia em tipo_desconhecido dos dois lados. Lacuna real de núcleo provada por leitura dos dois núcleos e das specs.
- Implementação (só recriacao/, código novo): `vd_servidor_atencao.py` (AtencaoSeguraHost: suporte só com par Linux ou SAS habilitado, backend injetável que entrega pelo sistema — nunca por eventos de tecla —, simulado honesto que só registra, segredo/campo desconhecido recusados, resposta só após o backend aceitar) e `vd_cliente_atencao.py` (AtencaoSeguraRemota: estado só com a confirmação do host); os dois núcleos com `fabrica_atencao=`, despacho do tipo ctrl_alt_del, permissão `teclado` dos dois lados, `enviar_ctrl_alt_del()` no cliente e `atencao_enviadas` na visao_cm. READMEs atualizados.
- Validação: 35 verificações locais passaram nos dois módulos novos (puros, ponta a ponta entre eles, recusas sem suporte/sem permissão de forma/backend falhando); a ligação nos núcleos foi conferida por leitura na master e análise estática de sintaxe, sem executar o código baixado do repo. Pendente de máquina real: entrega de verdade da sequência (SAS no Windows / caminho do sistema no Linux) na máquina do Leozera.
- Commits: servidor atenção c8ab1bf, cliente atenção 32b97c4, servidor sessão c6668ec, cliente sessão 342caa5, README servidor 81dd860, README cliente 9d443f5, BRANDING (este registro). Verificado por leitura na master (fabrica_atencao presente nos dois núcleos, AtencaoSeguraHost presente).
- Build: nenhum disparado. Fork e design intocados. Branch do intensivo não tocada.

## 21/12/2026 06:52 — RE núcleo (sessão): bloquear computador ligado nos dois núcleos

- Estudo: ESPEC-RECRIACAO-05 §3.9 item 12 ("Bloquear computador"), §3.10 (opção "Bloquear o computador ao fim da sessão") e ESPEC-RECRIACAO-02 §5.2 (Misc da sessão).
- Auditoria: nenhum tipo de bloqueio de tela do computador existia nos dois núcleos de sessão (head 0c9c9c5) — só o bloqueio de entrada local (item 13); o pedido cairia em tipo_desconhecido. Lacuna real de núcleo provada por leitura.
- Implementação (só recriacao/, código novo): `vd_servidor_bloqueio_tela.py` (BloqueioTelaHost, backend injetável, simulado honesto, segundo bloqueio recusado, ao_encerrar bloqueia uma vez no fim da sessão) e `vd_cliente_bloqueio_tela.py` (BloqueioTelaRemota, estado só com a confirmação do host); núcleos com `fabrica_bloqueio_tela=`, tipo bloquear_tela, permissão teclado dos dois lados, `enviar_bloquear_tela()`/`visao_bloqueio_tela()` no cliente, `bloqueios_tela` na visao_cm e o bloqueio ao encerrar no fechamento da sessão do servidor. READMEs atualizados.
- Validação: 25 verificações locais passaram nos dois módulos novos puros (ponta a ponta entre eles e recusas); ligação nos núcleos conferida por leitura na master e análise estática de sintaxe, sem executar o código baixado do repo. Pendente de máquina real: bloqueio de verdade pelo mecanismo do sistema na máquina do Leozera.
- Build: nenhum disparado. Fork e design intocados. Branch do intensivo não tocada.

## 21/12/2026 07:02 — RE núcleo (sessão): nota da sessão (anotações) ligada nos dois núcleos

- Estudo: ESPEC-RECRIACAO-05 §3.9 item 9 ("Anotações: abre o diálogo de nota da sessão, com o texto anterior carregado e envio ao outro lado") e ESPEC-RECRIACAO-02 §5.2 (Misc da sessão).
- Auditoria: nenhum tipo de nota da sessão existia nos dois núcleos de sessão (head 54c8dd5) — nem leitura do texto anterior nem envio; o pedido cairia em tipo_desconhecido. Lacuna real de núcleo provada por leitura dos dois núcleos e das specs.
- Implementação (só recriacao/, código novo): `vd_servidor_nota.py` (NotaSessaoHost: leitura nota_pedir devolve o texto anterior, envio nota_sessao grava e só confirma depois de gravar, texto vazio limpa, teto de 4000 caracteres, segredo/campo desconhecido recusados, visão sem o texto) e `vd_cliente_nota.py` (NotaSessaoRemota: pedido de leitura, envio validado local, estado só com a confirmação do host); núcleos com `fabrica_nota=`, tipos nota_pedir/nota_sessao, `pedir_nota()`/`enviar_nota(texto)`/`visao_nota()` no cliente e `nota` na visao_cm do servidor. READMEs atualizados.
- Validação: 26 verificações locais passaram nos dois módulos novos puros (ponta a ponta entre eles, texto anterior carregado, recusas de forma/segredo/teto, visões sem o texto); ligação nos núcleos conferida por leitura na master e análise estática de sintaxe, sem executar o código baixado do repo. Pendente de máquina real: abrir o diálogo de anotações no programa de verdade e ver o texto anterior carregado, na máquina do Leozera.
- Commits: servidor nota 22caf70, cliente nota 0be6d58, servidor sessão 3b6239b, cliente sessão 982ab82, README servidor 819f5c4, README cliente f68b95b, BRANDING (este registro). Verificado por leitura na master (fabrica_nota presente nos dois núcleos, NotaSessaoHost presente).
- Build: nenhum disparado. Fork e design intocados. Branch do intensivo não tocada.

## 21/12/2026 07:12 — RE núcleo (sessão/exibição): bloquear ao fim da sessão definido pelo controlador

- Estudo: ESPEC-RECRIACAO-05 §3.10 (opção "Bloquear o computador ao fim da sessão" no menu de exibição de quem controla) e ESPEC-RECRIACAO-02 §5.2 (Misc da sessão).
- Auditoria: o host já bloqueava ao encerrar com `ao_encerrar`, mas só a fábrica local definia a opção — nenhum tipo da sessão levava a escolha do menu do controlador pelo fio, e o cliente não tinha como definir nem confirmar. Lacuna real de núcleo provada por leitura dos dois núcleos e dos módulos de bloqueio de tela (head 7c9ac0f).
- Implementação (só recriacao/, código novo): `vd_servidor_bloqueio_tela.py` ganhou `receber_definicao()` (tipo `bloqueio_fim_definir` com `ativo` só booleano de verdade; inteiro, campo desconhecido ou com cara de segredo recusa sem mudar a opção; resposta `bloqueio_fim_estado` só depois de aplicar) e `vd_cliente_bloqueio_tela.py` ganhou `montar_definicao()`/`marcar_definicao()`/`tratar_definicao()` (estado local só com a confirmação do host); núcleos com o despacho dos dois tipos, permissão `teclado` dos dois lados, `definir_bloqueio_fim(ativo)` no cliente e `bloqueio_ao_encerrar` na visao_cm do servidor. READMEs atualizados.
- Validação: 34 verificações locais passaram (módulos puros, ponta a ponta entre eles, login completo dos dois núcleos reais com a definição confirmada dos dois lados e o host bloqueando ao encerrar a sessão, recusas de forma/segredo, regressão de test_delay). Pendente de máquina real: o bloqueio de verdade pelo mecanismo do sistema, na máquina do Leozera.
- Commits: servidor bloqueio f29c916, cliente bloqueio 478770b, servidor sessão 2232a19, cliente sessão 13c4d3e, README servidor 767650f, README cliente ed1a880, BRANDING (este registro). Verificado por leitura na master (bloqueio_fim_definir e receber_definicao presentes).
- Build: nenhum disparado. Fork e design intocados. Branch do intensivo não tocada.

## 21/12/2026 07:22 — RE núcleo (sessão/exibição): seguir cursor e janela remota ligados nos dois núcleos
- Estudo: ESPEC-RECRIACAO-02 §5.2 (Misc, comandos menores de exibição da sessão) e ESPEC-RECRIACAO-05 §3.10 (menu de exibição: "seguir o cursor remoto" e "seguir a janela remota ativa", com a seleção atual vindo sempre do estado real da sessão).
- Auditoria: nenhum tipo da sessão levava essas duas opções pelo fio — a palavra seguir não aparecia em nenhum dos dois núcleos (conferido por busca nos dois arquivos na master, head 90b99bb), então a seleção do menu não vinha de estado real nenhum. Lacuna real de núcleo provada por leitura.
- Implementação (só recriacao/, código novo): `vd_servidor_seguir.py` (SeguirHost: definição seguir_definir com pelo menos um de cursor/janela, só booleano de verdade, backend injetável com simulado honesto, resposta seguir_estado com o estado completo só depois de aplicar, campo desconhecido/segredo e backend que falha recusam sem mudar o estado, encerrar volta pro desligado) e `vd_cliente_seguir.py` (SeguirRemoto: montar/marcar/tratar, estado local só com a confirmação do host); núcleos com `fabrica_seguir=`, despacho dos dois tipos, `definir_seguir()`/`visao_seguir()` no cliente e `seguir` na visao_cm do servidor. READMEs atualizados.
- Validação: 35 verificações locais passaram (26 nos módulos puros + 9 de integração com login completo dos dois núcleos reais, definição ponta a ponta confirmada dos dois lados, host resetando ao encerrar, regressão de test_delay). Pendente de máquina real: a viewport do programa de verdade seguindo o cursor e a janela ativa, na máquina do Leozera.
- Commits: servidor seguir a6ec372, cliente seguir e6182ad, servidor sessão f0b796e, cliente sessão 1886316, README servidor 8d3169d, README cliente 7691ea1, BRANDING (este registro). Verificado por leitura na master (fabrica_seguir e os dois tipos presentes nos dois núcleos, SeguirHost presente).
- Build: nenhum disparado. Fork e design intocados. Branch do intensivo não tocada.

## 21/12/2026 07:32 — RE núcleo (sessão/exibição): desativar som ligado nos dois núcleos
- Estudo: ESPEC-RECRIACAO-02 §5.2 (Misc, comandos menores de exibição da sessão) e ESPEC-RECRIACAO-05 §3.10 (menu de exibição: item "Desativar som", com a seleção atual vindo sempre do estado real da sessão).
- Auditoria: nenhum tipo da sessão levava essa escolha pelo fio — som_definir/som_estado não apareciam em nenhum dos dois núcleos (conferido por busca nos dois arquivos na master, head a6bc48b), então o host seguia capturando e mandando o áudio mesmo com o som "desativado" na tela, e a marca do menu não vinha de estado real nenhum. Lacuna real de núcleo provada por leitura.
- Implementação (só recriacao/, código novo): `vd_servidor_som.py` (SomHost: definição som_definir com ativo só booleano de verdade, backend injetável com simulado honesto, resposta som_estado só depois de aplicar, campo desconhecido/segredo e backend que falha recusam sem mudar o estado, encerrar volta pro ligado) e `vd_cliente_som.py` (SomRemoto: montar/marcar/tratar, estado local só com a confirmação do host); núcleos com `fabrica_som=`, despacho dos dois tipos, o servidor exigindo a permissão de áudio E o serviço de áudio assinado, `definir_som()`/`visao_som()` no cliente e `som` na visao_cm do servidor. READMEs atualizados.
- Validação: 38 verificações locais passaram (26 nos módulos puros + 12 de integração com login completo dos dois núcleos reais, sem assinatura recusado, desativar/religar ponta a ponta, host resetando ao encerrar, regressão de test_delay). Pendente de máquina real: o backend de áudio de verdade parando a entrega do áudio, na máquina do Leozera.
- Commits: servidor som f69c33e, cliente som 8b13831, servidor sessão 6696e8c, cliente sessão 4991ab2, README servidor 4f16cf5, README cliente 95da43d, BRANDING (este registro). Verificado por leitura na master (fabrica_som e os dois tipos presentes nos dois núcleos, SomHost presente).
- Build: nenhum disparado. Fork e design intocados. Branch do intensivo não tocada.

## 21/12/2026 07:42 — RE núcleo (sessão/exibição): mostrar cursor remoto ligado nos dois núcleos
- Estudo: ESPEC-RECRIACAO-02 §5.2 (Misc, comandos menores de exibição da sessão) e ESPEC-RECRIACAO-05 §3.10 (menu de exibição: item "Mostrar cursor remoto", com a seleção atual vindo sempre do estado real da sessão).
- Auditoria: nenhum tipo da sessão levava essa escolha pelo fio — cursor_mostrar_definir/cursor_mostrar_estado não apareciam em nenhum dos dois núcleos (conferido por busca nos dois arquivos na master, head 125e834), então o host seguia mandando forma, posição e visibilidade do cursor mesmo com o cursor "oculto" na tela, e a marca do menu não vinha de estado real nenhum. Lacuna real de núcleo provada por leitura.
- Implementação (só recriacao/, código novo): `vd_servidor_mostrar_cursor.py` (MostrarCursorHost: definição cursor_mostrar_definir com visivel só booleano de verdade, backend injetável com simulado honesto, resposta cursor_mostrar_estado só depois de aplicar, campo desconhecido/segredo e backend que falha recusam sem mudar o estado, encerrar volta pro visível, e com o cursor oculto o passo_cursor() do núcleo não emite nada) e `vd_cliente_mostrar_cursor.py` (MostrarCursorRemoto: montar/marcar/tratar, estado local só com a confirmação do host); núcleos com `fabrica_mostrar_cursor=`, despacho dos dois tipos, o servidor exigindo o serviço de cursor assinado, `definir_mostrar_cursor()`/`visao_mostrar_cursor()` no cliente e `mostrar_cursor` na visao_cm do servidor. READMEs atualizados.
- Validação: 28 verificações locais passaram (19 nos módulos puros + 9 de integração com login completo dos dois núcleos reais, sem assinatura recusado, ocultar/mostrar ponta a ponta, host resetando ao encerrar, regressão de test_delay). Pendente de máquina real: o cursor sumindo e aparecendo na tela do programa de verdade, na máquina do Leozera.
- Commits: servidor mostrar cursor 66276db, cliente mostrar cursor dd49317, servidor sessão 1297770, cliente sessão 0696b58, README servidor e1386d0, README cliente 222bf0c, BRANDING (este registro). Verificado por leitura na master.
- Build: nenhum disparado. Fork e design intocados. Branch do intensivo não tocada.

## 21/12/2026 07:52 — RE núcleo (sessão/clipboard): desabilitar área de transferência ligado nos dois núcleos
- Estudo: ESPEC-RECRIACAO-02 §5.2 (Misc, canivete da sessão), ESPEC-RECRIACAO-03 §5 (sincronizar clipboard pode ser desligado; clipboard de arquivos tem canal próprio) e ESPEC-RECRIACAO-05 §3.10 (menu de exibição: "Desabilitar área de transferência" e "Permitir copiar e colar arquivos", seleção sempre do estado real da sessão).
- Auditoria: nenhum tipo da sessão levava essa escolha pelo fio — clipboard_definir/clipboard_estado não apareciam em nenhum dos dois núcleos (head ff40ab2); a permissão da grade é do host, mas o controlador não conseguia desligar a sincronização na sessão e o host seguia aceitando e observando clipboard. Lacuna real de núcleo provada por leitura.
- Implementação (só recriacao/, código novo): `vd_servidor_area_transferencia.py` (AreaTransferenciaHost: definição clipboard_definir com pelo menos um de ativa/arquivos, só booleano de verdade, backend injetável com simulado honesto, resposta clipboard_estado completa só depois de aplicar, campo desconhecido/segredo e backend que falha recusam sem mudar o estado, encerrar volta pro padrão; com a área desativada o núcleo recusa os tipos de clipboard e observar_clipboard() não emite, com arquivos desligados só os tipos de arquivos são recusados) e `vd_cliente_area_transferencia.py` (AreaTransferenciaRemota: montar/marcar/tratar, estado local só com a confirmação do host, núcleo recusando clipboard recebido e sem observar com a área desativada); núcleos com `fabrica_area_transferencia=`, despacho dos dois tipos, servidor exigindo permissão de clipboard E serviço de clipboard assinado, `definir_area_transferencia()`/`visao_area_transferencia()` no cliente e `area_transferencia` na visao_cm do servidor. READMEs atualizados.
- Validação: 33 verificações locais passaram (22 nos módulos puros + 11 de integração com login completo dos dois núcleos reais, desativar/religar ponta a ponta, arquivos desligados sem bloquear texto, sem assinatura recusado, regressão de test_delay). Pendente de máquina real: desabilitar no menu do programa de verdade e a sincronização parar nos dois sentidos, na máquina do Leozera.
- Commits: servidor área 396d924, cliente área 00aae0b, servidor sessão 5d3e953, cliente sessão d277dfb, README servidor a62e7c1, README cliente 41c3b68, BRANDING (este registro). Verificado por leitura na master.
- Build: nenhum disparado. Fork e design intocados. Branch do intensivo não tocada.

## 21/12/2026 08:02 — RE núcleo (sessão/permissões): permissões atualizadas no meio da sessão ligadas no cliente
- Estudo: ESPEC-RECRIACAO-02 §5.2 (grade de permissões da sessão, ControlPermissions) e ESPEC-RECRIACAO-03 §7 (no host, clipboard, arquivos e gravação são controlados pela grade da sessão).
- Auditoria: o servidor já ajustava a grade na ativa e emitia permissoes_atualizadas (definir_permissoes), mas o cliente não tratava esse tipo — caía em tipo_desconhecido e a grade local ficava a do login pra sempre (head 90946cc): permissão revogada seguia liberada nas travas locais do controlador e permissão concedida no meio da sessão nunca destravava nada. Lacuna real de núcleo provada por leitura e por varredura de tipos dos dois núcleos.
- Implementação (só recriacao/, código novo): novo `recriacao/cliente/vd_cliente_permissoes.py` (PermissoesRemotas: grade do login semeada validada e na ordem canônica, tratar() consome permissoes_atualizadas devolvendo grade nova e ganhas/perdidas, nome desconhecido, campo extra ou com cara de segredo recusa sem mudar nada, encerrar limpa a grade mantendo os totais); cliente de sessão com `fabrica_permissoes=`, despacho do tipo, grade validada copiada pra grade do núcleo (a que as travas locais de teclado, clipboard, arquivo, terminal e túnel consultam) e `visao_permissoes()`; sem a fábrica, permissoes_indisponivel. README do cliente atualizado.
- Validação: 36 verificações locais passaram (19 no módulo puro + 17 de integração com login completo dos dois núcleos reais: revogar teclado/clipboard vale na hora na trava local, devolver o teclado destrava, atualização malformada recusada sem mudar, regressão de test_delay). Pendente de máquina real: o host tirando uma permissão no programa de verdade e o controlador parando na hora, na máquina do Leozera.
- Commits: cliente permissões b9fdc13, cliente sessão ac570db, README cliente 3e91067, BRANDING (este registro). Verificado por leitura na master.
- Build: nenhum disparado. Fork e design intocados. Branch do intensivo não tocada.

## 21/12/2026 08:12 — RE núcleo (sessão/exibição): monitor de qualidade ligado nos dois núcleos
- Estudo: ESPEC-RECRIACAO-02 §5.2 (Misc, comandos menores de exibição) e ESPEC-RECRIACAO-05 §3.10 (menu de exibição: "Exibir monitor de qualidade", sobreposição com dados da conexão, seleção sempre do estado real da sessão).
- Auditoria: monitor_qualidade_definir/monitor_qualidade_estado zerados nos dois núcleos (head 6f9bd42); a sobreposição não tinha estado real nem dados do host. Lacuna real provada.
- Implementação (só recriacao/, código novo): `vd_servidor_monitor_qualidade.py` (MonitorQualidadeHost, backend injetável, simulado honesto, visivel só booleano, provedor de dados validado — atraso/fps/taxa/codec/tamanho —, resposta só após aplicar e com dados válidos, atualização monitor_qualidade_pedir só com o monitor visível, encerrar esconde) e `vd_cliente_monitor_qualidade.py` (MonitorQualidadeRemoto, estado e dados só com confirmação); núcleos com `fabrica_monitor_qualidade=`, servidor exigindo o serviço de vídeo assinado, `definir_monitor_qualidade()`/`pedir_monitor_qualidade()`/`visao_monitor_qualidade()` no cliente e `monitor_qualidade` na visao_cm. READMEs atualizados.
- Validação: 29 verificações locais passaram (módulos puros + login completo dos dois núcleos reais, ligar/atualizar/desligar ponta a ponta, recusas, regressão test_delay). Pendente de máquina real: sobreposição com dados de verdade no programa real.
- Commits: 2f4f0f6 721eb6c afc437e 170791d f7e752b e5acfa0, BRANDING (este registro). Verificado por leitura na master.
- Build: nenhum disparado. Fork e design intocados. Branch do intensivo não tocada.

## 21/12/2026 08:22 — RE núcleo (sessão/exibição): estilo de rolagem ligado nos dois núcleos
- Estudo: ESPEC-RECRIACAO-02 §5.2 (Misc, comandos menores de exibição) e ESPEC-RECRIACAO-05 §3.5/§3.10 (estilo de rolagem automática, barra ou bordas, com a espessura da borda, e a seleção sempre do estado real da sessão).
- Auditoria: rolagem_definir/rolagem_estado zerados nos dois núcleos (head 63bd688); a palavra rolagem nem existia neles — o marcado no menu era o que a tela achava, sem estado real. Lacuna real provada.
- Implementação (só recriacao/, código novo): `vd_servidor_rolagem.py` (RolagemHost, backend injetável, simulado honesto, estilo automática/barra/bordas, espessura opcional inteiro 1 a 500 com padrão 100, segredo/campo desconhecido recusados, resposta só após aplicar, encerrar volta pro padrão) e `vd_cliente_rolagem.py` (RolagemRemota, estado só com confirmação); núcleos com `fabrica_rolagem=`, despacho dos dois tipos, `definir_rolagem()`/`visao_rolagem()` no cliente e `rolagem` na visao_cm. READMEs atualizados.
- Validação: 41 verificações locais passaram (módulos puros + login completo dos dois núcleos reais, ponta a ponta, recusas, sem fábrica, regressão test_delay), reconfirmadas contra os arquivos baixados da master. Pendente de máquina real: estilo escolhido no programa de verdade.
- Commits: servidor rolagem 8e407c9, cliente rolagem ca24886, servidor sessão a6072f7, cliente sessão 0cc7131, README servidor 959ddc1, README cliente 1105c7d, BRANDING (este registro). Verificado por leitura na master.
- Build: nenhum disparado. Fork e design intocados. Branch do intensivo não tocada.
