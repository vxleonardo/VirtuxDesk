# Virtux Desk — Branding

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
- [ ] **Links da tela Sobre**: a tela Sobre (desktop) ainda aponta pra `https://rustdesk.com` e `https://rustdesk.com/privacy.html` (`flutter/lib/desktop/pages/desktop_setting_page.dart`) e mostra "Copyright © Purslane Tech Pte. Ltd." (licença AGPL — manter o copyright). Trocar os links por páginas da Virtux é uma decisão separada.
