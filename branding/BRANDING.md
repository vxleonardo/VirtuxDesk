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

**BLOQUEIO (17/12/2026):** o workflow já editado está pronto nesta pasta como `flutter-build.yml.virtuxdesk`, mas o push direto pra `.github/workflows/flutter-build.yml` foi negado pelo GitHub (403 "Resource not accessible by integration": o app do conector não tem a permissão *workflows*). Pra concluir: substituir o conteúdo de `.github/workflows/flutter-build.yml` pelo desse arquivo, via upload na web do GitHub ou por clone local com git. Enquanto isso não for feito, o build sai com o servidor público padrão do RustDesk.

## O que falta

- [ ] Subir os binários desta pasta (`*.png`, `virtux-desk.ico`) e trocar `flutter/windows/runner/resources/app_icon.ico` — bloqueado no conector atual (só texto), fazer pela web do GitHub ou clone local.
- [ ] Mover `branding/flutter-build.yml.virtuxdesk` pra `.github/workflows/flutter-build.yml` (bloqueio de permissão do conector, ver acima).
- [ ] Disparar o build: GitHub → Actions → **Flutter Tag Build** → *Run workflow* (ou publicar uma tag de versão `vX.Y.Z`). Não há disparo automático configurado neste passo.
- [ ] Testar o `.exe` gerado contra o servidor `172.16.40.55` na rede local.
- [ ] Fora da rede local, o cliente só alcança o servidor se houver IP público/DDNS ou VPN; hoje o endereço embutido é o IP interno.
- [ ] Título da janela do app vem do núcleo Rust (`get_rustdesk_app_name`), não do `Runner.rc`; mudar isso é uma etapa separada, se desejado.
