# Virtux Desk — Pendências consolidadas do redesign (Etapa 20, 18/12/2026)

Lista única do que ficou aberto nas rodadas de marca e nas Etapas 00–20 do redesign. Cada item diz de onde veio e o que falta. O checklist de conferência visual/funcional do primeiro build está em `branding/ROTEIRO-DIA-DO-BUILD.md`.

## 1. Assets (dependem de upload web — o conector só envia texto)

- [ ] **`flutter/assets/logo_dark.png`** — logo horizontal oficial com a wordmark em branco/`#F8FAFC`, fundo transparente, proporção 2172×724 (mesmo desenho de `branding/02-logo-horizontal.png`). Conferido na Etapa 20: o arquivo **não existe** em `flutter/assets` (só há `logo.png`, `icon.png` e `icon.svg`). Enquanto ele não entra, a Etapa 19 deixou uma placa clara arredondada atrás da logo no tema escuro, que some sozinha quando o asset existir (o `pubspec.yaml` já declara a pasta inteira e o `_resolveLogoAsset` já prefere `logo_dark.png` no escuro). Origem: Etapas 10/19.
- [ ] **`.github/workflows/flutter-build.yml` corrigido (Ponto 1 da rodada de correção)** — o passo "Apply Virtux Desk embedded server" precisa injetar `APP_NAME = "VirtuxDesk"` (sem espaço, identificador) em vez de `"Virtux Desk"`. Sem isso, todo build novo nasce com o identificador com espaço e a instalação falha na validação (`validate_install_app_name`). Arquivo pronto e conferido em `~/workspace/acesso-remoto/build-nome-fix/flutter-build.yml` (com README); subir pela web substituindo o arquivo no repo. O `flutter-tag.yml` só chama este workflow, então é um arquivo só. Origem: rodada de correção pós-build, Ponto 1.
- [ ] **`flutter/assets/icon.svg`** — ainda é o glifo azul do RustDesk. É o fallback do `loadIcon()` (o caminho principal já usa o `icon.png` da marca) e é referenciado em `flutter/lib/models/model.dart`. Trocar exige vetorizar o glifo V de `branding/04-glifo-v.png`. Origem: rodada 2.

## 2. Decisões do dono (comportamento, fora do escopo visual das etapas)

- [ ] **Menu contextual: "Abrir em nova aba/janela"** — a ação existe no código, mas está comentada no upstream (`_openNewConnInOptAction`, `unused_element`). A Etapa 11 não reativou porque é mudança de comportamento, não de desenho.
- [ ] **Painel CM: copiar ID com um toque** — a referência 15 desenha um ícone de copiar ID, mas essa ação não existe na janela CM. Criar é função nova. Origem: Etapa 18.
- [ ] **Aba Conta com login real** — o servidor open source não tem backend de contas (isso é do Server Pro). A aba mostra o estado real ("Não conectado") e abre o diálogo de login existente; login de verdade só com um servidor com contas. Origem: Etapa 08.
- [ ] **Página de privacidade própria** — `kVirtuxPrivacyUrl` (`flutter/lib/common.dart`) hoje vale `https://virtux.com.br`, igual ao Website. Se a Virtux publicar uma página de privacidade, ajustar essa única constante. Origem: Etapa 10.
- [x] **Título da janela do app** — resolvido na rodada de correção (Ponto 1): os títulos de janela do Dart (`getWindowName`) usam a constante de exibição `kAppDisplayName` ("Virtux Desk"). O título inicial que o runner nativo põe antes do Dart assumir segue o identificador, sem efeito prático (é trocado na abertura). Origem: registro "O que falta" deste BRANDING; fechado em 18/12/2026.

## 3. Design system e plataforma (limites herdados, registrados)

- [ ] **Durações de microinteração do documento** (hover 120 ms, menu 140/100 ms, pressionar 0,98, switch 150 ms, aba 180 ms, modal 160 ms, tooltip 350 ms — este último aplicado onde o componente permite): os widgets padrão do Flutter e o `mod_menu` não expõem essas durações sem troca de widgets. Origem: Etapa 01.
- [ ] **Dois sistemas de menu herdados do upstream**: `mod_menu` (menu contextual e diálogos) e `MenuAnchor` do Material (menus de sessão). Os dois foram tematizados nas Etapas 11/15/16; unificar num sistema só é troca estrutural. Origem: Etapas 11/16.
- [ ] **Vermelhos e azuis herdados fora das 16 telas** (auditoria da Etapa 20; as superfícies redesenhadas foram limpas — ver o registro da Etapa 20 no BRANDING):
  - Toasts de erro `BotToast` em `Colors.red` (`dialog.dart` e `peer_card.dart`) — padrão único do upstream pra toasts; trocar tudo pra `vdError` é decisão de varredura própria.
  - Botões destrutivos de diálogos fora do escopo: "Remove" (senha do dispositivo, `dialog.dart`) e o botão vermelho do diálogo de senha permanente (`desktop_home_page.dart`), ambos com fundo `Colors.red`.
  - Ícone `Colors.redAccent` do diálogo genérico de aviso e hover `Colors.red` do botão de fechar aba (`tabbar_widget.dart`) — convenção de janela herdada.
  - Link `Colors.blue` do cartão de dica de teclado Wayland (`toolbar.dart`, dentro do menu de ações) — qualquer troca precisa conferir contraste nos dois temas antes (as cores vd escuras somem no menu escuro).
  - Constante morta `borderColor = Color(0xFF2F65BA)` no topo de `desktop_home_page.dart` — sem nenhum uso no arquivo depois do redesign; remover validando no build (pode ser referenciada por outro arquivo via import).
  - Fallback `Colors.blueAccent` no pintor do slider customizado (`remote_toolbar.dart`) — código de slider herdado do Material; a cor real vem do tema do slider, o fallback é teórico.
- [ ] **Fade na troca de aba/página (rodada premium)** — a troca de conteúdo da home e das configurações é dirigida por estado nos builders do shell; um `AnimatedSwitcher` seguro ali pede filhos chaveados e mexe na estrutura, o que a rodada premium não fazia. As demais microinterações da rodada entraram (ver registro no BRANDING). Reavaliar se um dia o shell for refatorado. Origem: rodada premium, 18/12/2026.
- [ ] **Sliders da qualidade personalizada e da escala** sem a trilha em lima — decisão registrada na Etapa 16: pintar a trilha sem corrigir o contraste do polegar (texto branco) recriaria o problema de legibilidade resolvido na Etapa 14. Reavaliar no dia do build.

## 4. Produto e infraestrutura (registrado, fora do redesign)

- [ ] **Servidor fora da rede local** — o endereço embutido no build é o IP interno `172.16.40.55`. Fora da rede local, o cliente só alcança o servidor com IP público/DDNS, VPN ou a VPS que o dono decidiu comprar depois do teste local.
- [ ] **Assinatura de código do Windows** — o build sai sem assinatura (`SIGN_BASE_URL` padrão `-2`, sem servidor de assinatura). Sem certificado de assinatura de código da Virtux Tech, o Windows mostra avisos e o Smart App Control pode bloquear (erro 0xc0e90002 já visto em teste). O certificado é da empresa, não do software; se a Virtux já tiver um (nuvem ou token), é só plugar no build.
- [ ] **Alvos Apple do workflow desligados por padrão** — `build-apple=false` no Flutter Tag Build (correção do run que ficava vermelho pelos jobs macOS/iOS cancelados na fila). Reativar é marcar o input no disparo manual.
- [ ] **Próximo build depois da rodada de correção + premium** — o run 5 (redesign) foi gerado e testado em tela pelo dono em 18/12/2026; a rodada de correção (Pontos 1–4) e a premium estão commitadas na master. Falta: (a) o upload web do workflow do Ponto 1 (item na seção 1) ANTES de disparar, senão a instalação continua falhando; (b) o dono liberar a geração; (c) conferir os pontos novos da rodada no roteiro (instalação limpa em `C:\Program Files\VirtuxDesk`, janela abrindo em 1280×800 sem geometria salva, foco lima, login e instalação nos dois temas).

## 5. Assistente de IA (Freefall) — fase separada do redesign

- [ ] **Instalar o Freefall ao lado** no PC do prestador (`freefall` no PATH ou `VIRTUX_FREEFALL_CMD`) + Python 3; sem isso o painel mostra "Assistente não configurado".
- [ ] **Modelo e chave** — o dono escolhe o modelo depois; a chave fica configurada no próprio Freefall, nunca no repo.
- [ ] **Recorte técnico de captura** — o `capture_scope=session-window` é regra declarada e validada; restringir a captura de verdade à janela da sessão ainda não existe (quem mantém o foco é o prestador supervisionando).
- [ ] **Desenho fino do painel do assistente** — hoje é um diálogo simples na barra da sessão; o refinamento visual junto das Etapas 13/14 não foi feito.
- [ ] **Tela de configurações do assistente no app** — hoje a configuração é o `assistant/freefall-virtux.json` da instalação.
- [ ] **Teste ponta a ponta com o Freefall real** — o lançador foi testado com um Freefall falso; o real ainda não foi exercitado.
