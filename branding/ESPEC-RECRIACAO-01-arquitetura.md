# ESPEC-RECRIACAO-01 — Mapa de Arquitetura

Documento da onda de recriação do Virtux Desk (método REA: entender → recriar).
Escrito a partir da leitura da estrutura real do repositório `vxleonardo/rustdesk`
na branch `master`, em 19/12/2026. Descreve o que cada parte faz e como as partes
se ligam, em linguagem própria. Serve de base para reescrever o sistema com código
novo, módulo a módulo, sem copiar o código original.

## 1. Visão geral

O produto é um sistema de acesso remoto formado por um núcleo em Rust
(que vira a biblioteca `librustdesk`, compilada como cdylib/staticlib/rlib)
e uma interface em Flutter/Dart que conversa com esse núcleo por FFI
(flutter_rust_bridge 1.80). O mesmo binário assume vários papéis conforme os
argumentos de linha de comando: interface principal, serviço do sistema,
servidor (lado controlado), gerenciador de conexões (CM), bandeja (tray),
instalador e comandos utilitários de terminal.

Pacote principal: `rustdesk` 1.5.5, binários declarados no `Cargo.toml`:
o executável principal, `naming` (src/naming.rs) e `service` (src/service.rs).

## 2. Pontos de entrada

- `src/main.rs` — entrada do executável. No Windows, primeiro atende o controle
  de serviço do sistema operacional e ajusta o DPI; depois delega tudo para
  `core_main`. Em Android/iOS/Flutter, apenas inicializa o estado global e roda
  testes de servidor/NAT.
- `src/core_main.rs` — o grande despachante de argumentos (cerca de 930 linhas).
  Interpreta os comandos e decide o papel do processo. Comandos observados:
  `--server` (lado controlado), `--service` (serviço do SO), `--cm` (janela do
  gerenciador de conexões), `--tray`, `--install-service` / `--uninstall-service`,
  `--install` / `--remove`, `--connect`, `--file-transfer`, `--port-forward`,
  `--rdp`, `--terminal`, `--view-camera`, `--whiteboard`, `--password`,
  `--get-id` / `--set-id`, `--option`, `--config`, `--import-config`,
  `--elevate`, `--run-as-system`, `--update`, `--version`, entre outros.
  Quando o papel é interface gráfica, retorna a ação de abrir a UI.
- `flutter/lib/main.dart` — entrada do app Flutter (cerca de 600 linhas).
  Lê os argumentos de boot (`kBootArgs`): sem argumentos abre a tela principal
  (desktop), `--cm` abre o gerenciador de conexões, e os demais tipos abrem
  janelas secundárias via multi-window (sessão remota, transferência de
  arquivos, etc.).

## 3. Mapa de módulos do núcleo Rust (crate principal, `src/`)

### 3.1 Coordenação e estado global
- `src/common.rs` (cerca de 3.700 linhas) — utilidades compartilhadas por todo
  o núcleo: inicialização/limpeza global, testes de servidor de encontro e de
  tipo de NAT, helpers de rede e de plataforma. É o módulo mais acoplado.
- `src/lang.rs` e `src/lang/` — tradução das strings do núcleo.
- `src/custom_server.rs` — leitura do servidor customizado embutido
  (endereço e chave do servidor próprio gravados na build).

### 3.2 Lado servidor (máquina controlada)
- `src/server.rs` (cerca de 1.100 linhas) — orquestra as conexões que chegam:
  cria conexões TCP diretas ou via relay, registra serviços por conexão
  (monitor, câmera), mantém o registro de assinantes de cada serviço.
- `src/server/` — os serviços que rodam dentro de cada conexão:
  - `video_service.rs` — captura e envio do vídeo (com `video_qos.rs` para
    controle de qualidade/bitrate).
  - `audio_service.rs` — captura e envio do áudio do sistema.
  - `input_service.rs` — recebe e injeta teclado/mouse (inclui `rdp_input.rs`
    e `uinput.rs` no Linux).
  - `clipboard_service.rs` — sincronização de área de transferência.
  - `display_service.rs` — informações e troca de monitores.
  - `terminal_service.rs` (+ `terminal_helper.rs`) — sessões de terminal.
  - `printer_service.rs` — impressão remota.
  - `port_forward_mux.rs` — multiplexação de encaminhamento de portas.
  - `portable_service.rs` — modo portátil (sem instalação) no Windows.
  - `connection.rs` — a máquina de estados de uma conexão atendida.
  - `login_failure_check.rs`, `dbus.rs`, `wayland.rs`, `drm_capturer.rs` —
    apoio de segurança e de captura em Linux.
- `src/privacy_mode.rs` (+ `src/privacy_mode/`) — modo de privacidade
  (tela preta no lado controlado).
- `src/virtual_display_manager.rs` — gestão de monitores virtuais.

### 3.3 Lado cliente (máquina que controla)
- `src/client.rs` (cerca de 6.000 linhas) — o coração do cliente: abre a
  conexão com o par (direta, relay ou WebRTC), autentica, negocia recursos.
- `src/client/io_loop.rs` — laço de eventos de uma sessão: envia entradas,
  recebe vídeo/áudio/arquivos e trata mensagens de controle.
- `src/client/` — apoio: reprodução de áudio (`audio_playback*.rs`),
  captura de tela local (`screenshot.rs`), abstração de transferência de
  arquivos (`file_trait.rs`), métodos de login (`login_method.rs`).

### 3.4 Rede e encontro (rendezvous)
- `src/rendezvous_mediator.rs` (cerca de 2.000 linhas) — mantém o registro do
  aparelho no servidor de encontro (hbbs): laços TCP e UDP, heartbeat,
  solicitação de relay quando a conexão direta falha.
- `src/lan.rs` (+ `src/lan/`) — descoberta de pares na rede local.
- `src/kcp_stream.rs` — transporte sobre KCP quando configurado.
- `src/port_forward.rs` e `src/port_forward_mux.rs` — túneis TCP pelo canal
  da sessão.
- `src/hbbs_http.rs` (+ `src/hbbs_http/`) — chamadas HTTP à API do servidor
  (endereço, grupos, auditoria, etc.).

### 3.5 Comunicação entre processos (IPC)
- `src/ipc.rs` (cerca de 2.700 linhas) — canal local entre a interface/serviço
  de usuário e o serviço privilegiado do sistema: sobe o listener, autentica
  por UID, troca mensagens de configuração, senhas e estado. É a ponte que
  permite à UI pedir ações elevadas ao serviço.
- `src/service.rs` — binário fino do serviço (o trabalho pesado fica no
  despachante e no IPC).

### 3.6 Interface nativa e pontes de UI (pré-Flutter e CM)
- `src/ui_interface.rs`, `src/ui_session_interface.rs` — camada que expõe o
  estado do núcleo para as interfaces gráficas (opções, pares, sessões).
- `src/ui_cm_interface.rs` (cerca de 2.000 linhas) — lógica do gerenciador de
  conexões (CM): lista de clientes conectados, autorização, chat, troca de
  permissões, transferência de arquivos do CM.
- `src/ui.rs` (+ `src/ui/`) — interface antiga baseada em Sciter (desktop sem
  Flutter); mantida no código, não é o caminho principal atual.
- `src/tray.rs` — ícone de bandeja e menu.
- `src/flutter.rs` e `src/bridge_generated.rs` — cola gerada/manual da ponte
  Flutter.

### 3.7 Plataforma
- `src/platform/` — tudo que é específico de sistema operacional: Windows
  (`windows.rs`, `windows.cc`, `win_device.rs`), Linux (`linux.rs`,
  `linux/`), macOS (`macos.rs`, `macos.mm`, `macos/`), Android/iOS
  (`delegate.rs`, logs e rede). Inclui instalação do serviço, elevação de
  privilégio, captura de cursor, instalação de certificados e scripts de
  privilégio.

### 3.8 Segurança e conta local
- `src/auth_2fa.rs` — segundo fator (TOTP) para conexões.
- `src/trusted_devices/` — dispositivos confiáveis.
- `src/server/login_failure_check.rs` — freio a tentativas de login.

### 3.9 Atualização e manutenção
- `src/updater.rs` (+ `src/updater/`), `src/update_metadata*`, `src/update_hash.rs`,
  `src/manual_update.rs` — verificação e aplicação de atualizações.
- `src/naming.rs` — binário utilitário separado.

## 4. Bibliotecas internas (`libs/`)

- `libs/hbb_common` — submódulo Git (repositório próprio). É a base comum:
  configuração persistente, definição dos protocolos (protobuf: mensagens de
  sessão e protocolo de rendezvous), criptografia (sodiumoxide), cliente de
  socket, transporte TCP/WebRTC, relógio/tempo, logs. Quase tudo no núcleo
  depende dele (em `src/common.rs` aparecem, entre outros, os módulos
  `config`, `protobuf`, `rendezvous_proto`, `socket_client`, `tcp`, `webrtc`,
  `sodiumoxide`).
- `libs/scrap` — captura de tela multiplataforma: backends DXGI (Windows),
  Quartz (macOS), X11 e Wayland (Linux), Android, com codificação de vídeo
  (inclui caminhos de codec por hardware conforme features).
- `libs/enigo` — injeção de teclado e mouse multiplataforma (backends
  Windows, Linux e macOS, mais uma DSL de sequências de teclas).
- `libs/clipboard` — área de transferência avançada, incluindo arquivos
  (protocolo cliprdr, com implementação própria em C para Windows).
- `libs/virtual_display` — driver/monitor virtual (IDD no Windows).
- `libs/remote_printer` — impressora remota (instalação e canal).
- `libs/portable` — apoio ao modo portátil Windows.
- `libs/base` — utilidades de base.
- `libs/libxdo-sys-stub` — stub de ligação para builds Linux.

## 5. Como as partes se ligam (processos)

1. **Processo de serviço (privilegiado)** — instalado no SO (`--service` /
   `--install-service`). Mantém o servidor ativo antes do login do usuário,
   guarda a configuração protegida e atende a UI pelo IPC.
2. **Processo servidor (sessão do usuário)** — iniciado com `--server`.
   Registra o aparelho no servidor de encontro via `rendezvous_mediator`,
   espera conexões e, para cada uma, sobe os serviços de vídeo, áudio,
   entrada, clipboard etc. Fala com o serviço privilegiado por IPC.
3. **Processo principal / cliente (UI Flutter)** — o app Flutter abre a tela
   principal; ao conectar num par, o núcleo cliente (`client.rs` + `io_loop`)
   estabelece o canal (direto, relay ou WebRTC) e a janela de sessão recebe
   vídeo e envia entradas por FFI.
4. **Processo CM (gerenciador de conexões)** — o mesmo app Flutter com
   `--cm`, apoiado em `ui_cm_interface.rs`: é a janela que aparece na máquina
   controlada listando quem está conectado, permitindo autorizar, conversar e
   ajustar permissões.
5. **Bandeja e utilitários** — `--tray` mantém o ícone residente; os demais
   comandos são operações únicas chamadas pelo instalador ou pelo usuário.

Fluxo de uma conexão típica: a máquina controlada se registra no servidor de
encontro (hbbs) e recebe um ID; o controlador pede a conexão ao hbbs, tenta o
caminho direto (hole punching), cai para o relay (hbbr) se precisar; com o
canal aberto, cliente e servidor negociam login e recursos, e a sessão passa a
trocar vídeo codificado, áudio, entradas e mensagens de controle pelo mesmo
canal (ou por WebRTC, quando habilitado).

## 6. Superfície FFI (Flutter ↔ Rust)

A ponte é o arquivo `src/flutter_ffi.rs` (cerca de 3.200 linhas, 317 funções
públicas amostradas), consumido no Dart principalmente por
`flutter/lib/models/native_model.dart` (classe `PlatformFFI`, com a estrutura
de quadro `RgbaFrame`) e pelos demais models. Os grupos, pelos prefixos:

- **`main_*` (152 funções)** — API da janela principal e do estado global:
  opções do app (get/set de opções simples e em lote, síncrono e assíncrono),
  identidade (meu ID, UUID, troca de ID), status de conexão e do servidor,
  pares recentes/favoritos/LAN e suas opções por par, senhas de par
  (guardar/esquecer/verificar), descoberta na LAN, proxy SOCKS, servidor de
  API, licença, versão, requisições HTTP, variáveis de ambiente da ponte.
- **`session_*` (112 funções)** — API de uma sessão remota aberta: envio de
  entradas (mouse, teclado, toque), controle de vídeo (qualidade, codec,
  monitores), áudio, clipboard, transferência de arquivos, chat, terminal,
  encaminhamento de portas, gravação, captura de tela e encerramento.
- **`cm_*` (18 funções)** — API do gerenciador de conexões: clientes
  conectados, autorização, chat do CM e permissões.
- **Utilitárias (cerca de 35 funções)** — verificações (`is_*`), instalação,
  início/parada de serviço, tradução e versão.

No lado Dart, `flutter/lib/` se organiza em: `main.dart` (entrada e
multi-janela), `common.dart` + `common/` (widgets e helpers compartilhados,
inclui o tema e os componentes da marca), `desktop/` (páginas e widgets da
interface de computador), `mobile/` (interface de celular), `models/`
(estado e ponte FFI: `model.dart`, `native_model.dart`, `peer_model.dart`,
`server_model.dart`, `user_model.dart`, `file_model.dart`, `chat_model.dart`,
`ab_model.dart` de agenda de endereços, `group_model.dart`,
`terminal_model.dart` e afins), `web/` (versão web) e `utils/`.

## 7. Pasta do assistente (`assistant/`)

Recurso próprio do Virtux Desk, fora do núcleo herdado: `README.md`,
`freefall-virtux.json` (configuração) e `launch_assistant.py` (lançador).
Vive ao lado do app e não faz parte da biblioteca Rust.

## 8. Ordem sugerida de recriação (por dependência)

1. **Fundação comum** (equivalente ao `hbb_common`): configuração, tipos de
   mensagens e protocolos, criptografia, transporte de socket. Tudo depende
   disso, então vem primeiro.
2. **Captura e injeção** (equivalentes a `scrap` e `enigo`): sem vídeo e sem
   entrada não há sessão; são blocos bem delimitados por plataforma.
3. **Transporte e encontro**: cliente de rendezvous, hole punching, relay e
   WebRTC; depois o IPC local entre UI e serviço.
4. **Servidor de sessão**: orquestração de conexões e os serviços por conexão
   (vídeo, áudio, entrada, clipboard, arquivos, terminal), um serviço por vez.
5. **Cliente de sessão**: conexão, autenticação e o laço de eventos.
6. **Despachante e papéis de processo**: o roteador de argumentos que liga
   serviço, servidor, CM, bandeja e instalador.
7. **Superfície FFI**: redesenhar a ponte por grupos (principal, sessão, CM),
   mantendo um inventário função a função como lista de verificação.
8. **Interface Flutter**: telas e models por último, consumindo a FFI nova;
   a camada visual da marca (tema e componentes) pode ser refeita em paralelo,
   pois depende só do desenho, não do núcleo.
9. **Extras**: clipboard de arquivos, impressora remota, monitor virtual,
   modo de privacidade, atualizador — nessa ordem de valor para o uso da
   Virtux.

## 9. Observações de risco para a recriação

- `src/common.rs`, `src/client.rs`, `src/ipc.rs` e `src/ui_cm_interface.rs`
  são arquivos grandes e centrais; a recriação deve quebrá-los por
  responsabilidade desde o início.
- A interface Sciter (`src/ui.rs`) é legado: não entra no plano de recriação.
- O submódulo `hbb_common` concentra protocolo e configuração; qualquer
  divergência aqui quebra compatibilidade com servidores hbbs/hbbr existentes.
