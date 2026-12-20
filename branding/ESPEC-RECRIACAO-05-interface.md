# Especificação de recriação 05: Interface

Documento da onda de recriação do Virtux Desk (método REA: entender, especificar, recriar com código novo). Esta frente cobre a camada visual inteira: telas, fluxos, estados e o sistema visual vd. O texto descreve comportamento e aparência. Nenhum trecho de código do projeto original foi copiado pra cá.

Fontes do inventário: páginas reais em `flutter/lib/desktop/pages`, `flutter/lib/mobile/pages`, widgets comuns em `flutter/lib/common/widgets`, modelos em `flutter/lib/models`, e os registros `branding/BRANDING.md`, `branding/ETAPA-00-MAPA.md` e `branding/PENDENCIAS.md`. Estado descrito: master de 19/12/2026, depois das Etapas 00 a 20 do redesign e das rodadas de correção e do ciclo horário.

## 1. Mapa geral da interface

O app tem quatro superfícies:

1. Janela principal (desktop): home, listas de dispositivos e configurações.
2. Janelas de sessão (desktop): controle remoto, transferência de arquivos, câmera, terminal e tunelamento TCP. Cada tipo abre em janela própria com barra de abas, e várias sessões do mesmo tipo dividem a mesma janela em abas.
3. Janela do Connection Manager, o CM (desktop): é a janela de quem recebe a conexão. Mostra quem está pedindo acesso, as permissões e as ações de aceitar, elevar e encerrar.
4. App mobile (Android e iOS): navegação por abas inferiores, com conexão, compartilhamento de tela, sessão remota, arquivos e configurações.

Peças compartilhadas entre superfícies: o diálogo de senha, o chat da sessão, os menus de peer, os diálogos de confirmação e o sistema de temas.

## 2. Sistema visual vd (resumo)

### Cores

| Token | Valor | Uso |
| --- | --- | --- |
| vdPetrol | #012933 | petróleo da marca: sidebar, cartão Nova conexão, superfícies de identidade |
| vdPetrolDeep | #01222A | petróleo profundo: gradientes e texto sobre o verde |
| vdPetrolLight | #0A3D4D | petróleo claro: item selecionado, bordas no escuro |
| vdLime | #ABDF2E | verde Virtux: ação primária, switches, rádios, foco, estado ativo |
| vdContentBg | #F5F4F0 | fundo claro das telas |
| vdSurface | #FFFFFF | superfície dos cards no claro |
| vdTextDark | #10242B | texto principal no claro |
| vdTextSecondary | #64748B | texto secundário |
| vdBorder | #D6DBDD | borda dos cards no claro |
| vdDarkSurface | #082F38 | superfície escura: moldura da sessão, CM, diálogos no escuro |
| vdTextOnDark | #F8FAFC | texto sobre superfície escura |
| vdError | #DC4545 | erro e ação destrutiva |
| vdWarn | #D99B24 | avisos, banner de instalação, conexão insegura |
| vdBannerBg | #F3EDE2 | fundo do banner de instalação |
| accent | #016A7E | petróleo vivo herdado: foco e links fora das telas redesenhadas |
| idColor | #5E940F | verde escuro de apoio: selo de segurança no claro |

### Tipografia e forma

- Fonte única: Manrope, arquivo variável (pesos 200 a 800) embutido no app, funciona offline.
- Números de ID usam algarismos tabulares pra não pular de largura.
- Raios: 16 nos cards, 10 em campos e botões, 18 nos diálogos.
- Diálogos: no claro, fundo vdSurface e borda vdBorder. No escuro, fundo vdDarkSurface e borda vdPetrolLight.
- Tooltips dos componentes novos esperam 350 ms.
- Durações alvo das microinterações: hover 120 ms, abertura de menu 140 ms, fechar menu 100 ms, pressionar 0,98 de escala, switch 150 ms, troca de aba 180 ms, modal 160 ms. Parte dessas durações não é configurável nos widgets padrão; a recriação deve tratá-las como requisito dos componentes próprios, não do framework.
- Tema claro e tema escuro completos, com seguir o sistema como opção.

### Componentes compartilhados da recriação

Botão primário (lima com texto petróleo) e secundário (contorno), botão de ícone, campo de texto, campo de senha com olho, seletor (combo), switch, checkbox, rádio vd, slider, tooltip, menu suspenso, menu contextual com submenus, diálogo modal, abas de página, abas de janela, sidebar, breadcrumb, cartão de dispositivo, linha de tabela de dispositivo, indicador de status de conexão, barra de sessão, controle de permissão, alerta e banner, barra de título de janela.

Observação herdada: hoje existem dois sistemas de menu tematizados (um customizado pros menus contextuais e diálogos, outro do Material pros menus de sessão). A recriação deve nascer com um sistema de menu só.

## 3. Inventário de telas: desktop

### 3.1 Home (Início)

Arquivo de origem: `desktop/pages/desktop_home_page.dart`, com o cartão de conexão em `desktop/pages/connection_page.dart`.

Estrutura: sidebar petróleo fixa à esquerda e área de conteúdo clara à direita.

Sidebar:
- Logo do Virtux Desk no topo.
- Itens: Início, Dispositivos, Favoritos, Configurações. Item ativo com fundo petróleo claro e marcador lima.
- Rodapé com o status do serviço.

Cabeçalho do conteúdo: breadcrumb, título da seção e linha de status do serviço (não pronto, conectando, pronto). O status vem do serviço local e atualiza sozinho.

Cartão "Nova conexão" (petróleo):
- Campo de ID remoto com autocompletar a partir do histórico de peers.
- Botão Conectar.
- Botão de seta que abre o menu de tipos de conexão: controle remoto, transferir arquivos, visualizar câmera, terminal, tunelamento TCP, e o submenu "Solicitar aprovação" quando a opção de compilação permite.
- Ícone de ajuda com tooltip.

Cartão "Seu dispositivo":
- ID do próprio aparelho, com botão de copiar (confirma com toast "Copiado").
- Senha temporária com olho pra mostrar e ocultar, botão de atualizar (gera outra) e lápis que leva direto pra aba Segurança das configurações.
- Aviso quando o serviço está parado, com ação de iniciar.

Seção de recentes: lista ou tabela de dispositivos recentes, alternável, com busca. Cada item mostra nome, ID, sistema e status online. Clique conecta. Botão direito ou menu de três pontos abre o menu contextual do dispositivo (item 3.4).

Seções Dispositivos e Favoritos: embutem a página de abas de peers, com as abas Recentes, Favoritos, Descobertos, Catálogo de endereços e Grupos. Trocar de seção na sidebar seleciona a aba correspondente.

Rodapé da home: cartões de atalho (por exemplo, assistente de IA e ajuda) e, só no Windows sem instalação, o banner bege de instalação com botão Instalar.

Cartões de ajuda contextuais aparecem quando falta algo no sistema: serviço não instalado, permissões do macOS, aviso de Wayland, erro de sistema. Cada um com texto próprio e ação.

Modo somente entrada (incoming-only): a home usa um layout alternativo simples, sem sidebar, centrado no cartão do próprio dispositivo e no status.

Estados: serviço parado (cartões de ajuda e aviso no cartão do dispositivo), conectando, pronto. Sem recentes: a seção mostra o estado vazio.

### 3.2 Conectar por ID (fluxo, sem tela própria)

O ponto de entrada é o cartão Nova conexão da home e os menus de peer. Ao conectar:

1. O app valida o ID e abre a janela de sessão.
2. Se o outro lado pede senha, abre o modal de senha (item 3.3).
3. Se pede login do sistema operacional, abre a variante de usuário e senha do SO.
4. Se tem 2FA, abre a variante de código de 6 dígitos.
5. Durante a autenticação, mostra o indicador "Entrando..." e depois a área remota.

Erros: senha incorreta abre diálogo próprio com Tentar novamente. Falha de rede mostra mensagem de erro com nova tentativa.

### 3.3 Modal de senha e variantes

Origem: `common/widgets/dialog.dart`. Um construtor único monta todas as variantes.

Cabeçalho: cadeado, título à esquerda ("Senha necessária") e, quando o app já conhece o outro lado, a linha do dispositivo com nome e ID.

Variantes reais:
- Só senha: campo de senha com máscara e olho, dica de verificação, caixa "Lembrar senha" (o estado inicial vem da sessão).
- Login do SO: campos de usuário e senha do sistema remoto (usada pelo terminal administrativo e pelo pedido de elevação).
- Usuário e senha combinados: os dois blocos no mesmo diálogo.
- 2FA: campo de código de 6 dígitos, opção "Confiar neste dispositivo" quando o recurso está ativo, botão Conectar desabilitado até o código ficar válido.
- Senha incorreta: diálogo de aviso com Cancelar e Tentar novamente.

Botões: Cancelar em contorno e Conectar em lima com seta. Enter envia, Esc cancela. Erros de validação aparecem em vdError, nos campos e abaixo deles.

### 3.4 Menu contextual do dispositivo

Origem: `common/widgets/peer_card.dart`. Vale pros cards e pras linhas de tabela, em recentes, favoritos, descobertos, catálogo e grupos.

Itens (os condicionais dependem do sistema do peer, das permissões e das opções de compilação): Conectar, Transferir arquivos, Visualizar câmera, Terminal (beta), Terminal como administrador (beta, só peer Windows), Tunelamento TCP, RDP, Solicitar aprovação (submenu), Sempre conectar via relay (checkbox), Criar atalho na área de trabalho, Renomear, Adicionar ou remover dos favoritos, Editar (no catálogo), Apagar.

Desenho: ícone por item, item destrutivo (Apagar) em vdError, submenus com seta. A ação "Abrir em nova aba ou janela" existe no código upstream comentada e não aparece.

### 3.5 Configurações

Origem: `desktop/pages/desktop_setting_page.dart`. Moldura: sidebar compartilhada, breadcrumb, título e abas horizontais com sublinhado lima. Conteúdo em cards largos brancos. Algumas abas têm trava de cadeado: as alterações pedem desbloqueio ("Desbloquear configurações de segurança" e equivalente na Rede).

#### Aba Geral

- Serviço: status (em execução ou parado) e botão Iniciar ou Parar no título do card.
- Tema: três cartões visuais (claro, escuro, seguir o sistema) com miniatura desenhada.
- Idioma: seletor no título do card, com a lista de idiomas do app.
- Codec de hardware: switch de habilitar e estado da verificação.
- Áudio: seletor de entrada de áudio.
- Gravação: opções de gravar sessões (ver também Segurança e o menu da sessão).
- Wayland: cartão de dica quando o sistema é Linux com Wayland.
- Outros: grupo com cerca de 25 opções (atalhos, comportamento de janela, atualizações, nota ao fim da conexão e afins).
- Atalhos de teclado: link pra página de atalhos (item 3.13).

#### Aba Segurança

Trava de cadeado quando o app está instalado.

- Permissões: seletor de perfil (Personalizado, Acesso total, Compartilhar tela). Nos perfis prontos, os switches ficam forçados e desabilitados. No personalizado, 13 permissões em duas colunas com switches: teclado e mouse, impressora remota (só Windows), área de transferência, transferência de arquivos, áudio, câmera, terminal, tunelamento, reiniciar remotamente, gravar sessão, bloquear entrada (só Windows), modo privacidade (quando há implementação suportada) e permitir alteração remota das configurações.
- Senha: modo de aprovação (senha, clique, ambos), método de verificação (senha temporária, permanente ou as duas), comprimento da senha temporária, senha temporária só numérica, botão "Definir senha permanente" que abre o diálogo próprio.
- 2FA: ativar autenticação de dois fatores, bot do Telegram, dispositivos confiáveis.
- ID: trocar o ID do dispositivo.
- Segurança (grupo final): compartilhamento RDP, negar descoberta na LAN, acesso direto por IP com porta, lista branca de IPs, lista branca de IDs, desconexão automática por inatividade, manter a tela acesa durante sessões, PIN de desbloqueio.

#### Aba Rede

Trava própria. Card único:

- Servidor ID e Relay: linha de navegação que abre o diálogo de servidores (endereços de ID, relay, API e chave pública).
- Proxy Socks5 e HTTP(S): linha que abre o diálogo de proxy.
- Switches com ajuda: Usar WebSocket, Permitir fallback TLS inseguro e Desativar UDP. Os dois últimos só aparecem fora do servidor público.
- Linhas e switches podem sumir conforme opções de compilação (ocultar servidor, proxy ou WebSocket).
- Regra do produto: a recriação não muda servidores, portas nem protocolos nesta aba.

#### Aba Exibição

Opções padrão, que valem pras próximas sessões:

- Estilo de visualização: grade de rádios, original ou adaptativo.
- Estilo de rolagem: automático, barra ou bordas. Com bordas, aparece o controle de espessura da borda.
- Qualidade de imagem: melhor, equilibrada, baixa ou personalizada. Personalizada abre os controles finos de qualidade.
- Codec preferido: automático, VP8, VP9, AV1 e, quando o hardware suporta, H264 e H265.
- Velocidade do trackpad: slider e campo de porcentagem sincronizados, com aplicação após uma pausa curta.
- Extras mantidos fora da grade principal: modo de teclado padrão, implementação do modo privacidade e outras opções padrão.

#### Aba Conta

- Estado real: "Não conectado" quando não há login, com botão Entrar que abre o diálogo de login (item 3.6).
- Logado: avatar, nome de exibição e usuário, com botão Sair e confirmação.
- Limite conhecido: o servidor open source próprio não tem backend de contas (isso é do Server Pro). O fluxo de login existe no cliente, mas não autentica contra o servidor atual. A recriação mantém o estado real, sem prometer login funcional sem backend.

#### Aba Impressora (só Windows)

- Trabalhos enviados: card com estados reais encadeados: sistema sem suporte (texto de requisito), cliente não instalado (pede instalar o app), impressora não instalada (botão instalar) e pronta (texto de pronto).
- Trabalhos recebidos: rádios com o que fazer ao receber (descartar, imprimir na padrão, imprimir na selecionada), seletor de impressoras (ativo só no modo selecionada) e caixa de impressão automática (inativa no modo descartar).

#### Aba Sobre

- Logo grande.
- Linhas: versão, data da build, impressão digital (fingerprint) mascarada com botão de copiar, e ID do dispositivo.
- Links Website e Privacidade apontando pras páginas da Virtux.
- Rodapé com o selo da Virtux Tech. (Na recriação o código é novo, sem atribuição a terceiros; a atribuição ao projeto original vale só pro fork, onde a licença exige.)

### 3.6 Login de conta e diálogos ligados

Origem: `common/widgets/login.dart`.

- Diálogo de login: usuário e senha, com mensagens de campo vazio e de erro vindas do servidor. Erro de rede mostra aviso com botão Tentar de novo.
- Provedores OIDC: botões "Continuar com" por provedor configurado, com o estado da autorização e a opção de copiar o link quando o navegador não abre.
- Código de verificação: diálogo com campo de código, erro inline e opção "Confiar neste dispositivo".
- Sair: diálogo de confirmação simples.
- Aviso de servidor de API aparece como faixa quando o servidor configurado responde algo inesperado.

### 3.7 Janela de sessão remota

Origem: `desktop/pages/remote_page.dart` e `desktop/pages/remote_tab_page.dart`, na janela criada pelo gerenciador de janelas.

Moldura:
- Barra de abas no topo: uma aba por sessão, com nome do dispositivo, ícone de segurança da conexão (segura ou não, direta ou relay) com tooltip que traz o texto da conexão e a impressão digital, contador de mensagens não lidas do chat e a dica de mouse relativo.
- Selo legível de conexão: "Conexão Segura" com escudo em lima quando a conexão é criptografada, "Conexão Insegura" com escudo em vdWarn quando não é. O dado vem do evento real de conexão pronta do núcleo. Estado desconhecido: o selo não aparece. Nunca mostrar selo verde sem o dado.
- Fundo ao redor da área remota em vdDarkSurface nos dois temas (não é preto puro).
- Área remota: canvas com a imagem do outro desktop, cursor remoto desenhado por cima, estados de aguardando imagem e de reconexão.
- Tela cheia esconde a barra junto com os demais elementos.

Comportamento de entrada (faz parte da especificação da tela): clique e movimento do mouse, teclado com modos de mapeamento, mouse relativo opcional, gestos de rolagem e zoom da vista, foco de teclado que segue o clique na área remota.

### 3.8 Barra flutuante da sessão

Origem: `desktop/widgets/remote_toolbar.dart`. Barra escura vd que flutua sobre a área remota.

Comportamento: pode ser fixada ou solta, recolhe e expande, encosta nas bordas da janela (docking), some sozinha quando solta e reaparece ao aproximar o mouse. O estado (fixa, recolhida, borda) é salvo por sessão.

Botões, na ordem: fixar (menu), trocar de monitor (com menu de monitores), menu de ações (raio), menu de exibição, menu de teclado, chat (com contador de não lidas), chamada de voz, gravar (REC, com indicador de gravando), botão do assistente de IA, menu de fechar (desconectar em vdError, com opções de encerrar).

Assistente de IA: o botão abre um diálogo com o estado real do assistente (configurado ou não), campo do pedido do prestador, botões Ativar e Parar e a caixa de registro (log) que atualiza sozinha. Sem o Freefall instalado ao lado, o painel mostra "Assistente não configurado". A chave de API fica no Freefall, nunca nesta interface nem no repositório.

### 3.9 Menu de ações da sessão

Origem: lista montada em `common/widgets/toolbar.dart` e renderizada pela barra. Ordem real dos itens, com as condições entre parênteses:

1. Pedir elevação (conexão padrão, permissão de teclado, quando o menu de elevação se aplica)
2. Senha do sistema, com lápis de editar à direita (idem)
3. Colar área de transferência (par não Android)
4. Dica de teclado Wayland (só par Linux com Wayland, item informativo)
5. Transferir arquivos
6. Visualizar câmera
7. Terminal (beta)
8. Tunelamento TCP
9. Anotações: abre o diálogo de nota da sessão, com o texto anterior carregado e envio ao outro lado. Pede login quando a conta está ativa e não há usuário logado.
10. Enviar Ctrl+Alt+Del (par Linux ou SAS habilitado, fora do modo só visualização)
11. Reiniciar dispositivo remoto (abre confirmação com aviso)
12. Bloquear computador
13. Bloquear ou desbloquear a entrada do usuário (o rótulo mostra o estado real; só Windows, com a permissão)
14. Trocar de lado (com confirmação; exige uma sessão só daquele par, versão mínima do par e permissão de teclado)
15. Atualizar (recarrega a tela)
16. Capturar tela (mostra "Capturando..." e desabilita durante o resfriamento de 30 s)

Itens têm ícone, e os que têm atalho de teclado mostram a dica à direita. Grupos separados por divisores. Gravar e modo privacidade não moram neste menu: gravar é o botão REC da barra, privacidade é o menu de exibição.

### 3.10 Menu de exibição da sessão

Origem: a mesma barra, menu de exibição e submenus.

- Ajustar janela.
- Estilo de visualização da sessão: escala original, adaptada ou personalizada (a personalizada abre o controle de escala com slider).
- Estilo de rolagem: automática, barra ou bordas (com espessura da borda).
- Qualidade de imagem (submenu com os níveis e o personalizado).
- Codec (submenu: automático, VP8, VP9, AV1, H264, H265 conforme suporte).
- Resolução (submenu com as resoluções do monitor remoto).
- Mostrar cursor remoto; seguir o cursor remoto; seguir a janela remota ativa.
- Exibir monitor de qualidade (sobreposição com dados da conexão).
- Desativar som.
- Permitir copiar e colar arquivos; desabilitar área de transferência.
- Bloquear o computador ao fim da sessão.
- Usar todas as telas (vários monitores).
- Modo privacidade (quando o outro lado suporta).
- Menu de monitores: trocar de monitor e ver a disposição das telas.

Os indicadores de marcado e de rádio seguem o esquema vd, e a seleção atual vem sempre do estado real da sessão.

### 3.11 CM: painel de acesso recebido

Origem: `desktop/pages/server_page.dart`. É a janela de quem está sendo acessado. Um componente só, com três estados.

Cabeçalho: avatar ou inicial do cliente, nome, ID (com botão de copiar ID ao lado, adicionado no ciclo horário) e status.

Grade de permissões: ícones das permissões da sessão (teclado e mouse, área de transferência, áudio, arquivos, câmera, reiniciar, bloquear entrada, modo privacidade e as demais existentes). Quem recebe pode ligar e desligar permissões durante a sessão, quando a modificação é permitida.

Estado 1, solicitação aguardando: botões Aceitar e Cancelar. Quando a elevação é possível, o botão vira "Aceitar e elevar". Nada conecta antes do aceite.

Estado 2, conectado: duração da sessão no cabeçalho, botão de chat da sessão, botão Elevar (quando aplicável) e Desconectar. A grade continua editável.

Estado 3, chamada de voz: dentro do mesmo painel. Chamada chegando mostra aceitar e recusar a chamada (fluxo separado do aceite de acesso). Em chamada, mostra encerrar a chamada.

Estados vazios e de erro: sem clientes, a janela mostra o próprio ID e o status do serviço. Cliente desconectado sai da lista.

### 3.12 Transferência de arquivos

Origem: `desktop/pages/file_manager_page.dart` e a aba em `desktop/pages/file_manager_tab_page.dart`. Janela própria com abas (uma por sessão de arquivos).

Estrutura: dois painéis lado a lado, local à esquerda e remoto à direita. Cada painel tem:

- Barra de ferramentas: voltar, diretório pai, início, atualizar, nova pasta, enviar ou receber (conforme o lado), enviar arquivos, enviar pasta, busca e menu Mais.
- Trilha de navegação (breadcrumb de pastas) e campo de caminho.
- Lista de arquivos com colunas ordenáveis (nome, tamanho, data), seleção múltipla, arrastar e soltar entre painéis e a partir do sistema.
- No Windows, a vista "Este PC" com as unidades.
- Menu contextual por item: enviar ou receber, renomear, apagar, criar pasta e propriedades conforme o lado.

Fila de transferências: lista de status com progresso por arquivo, velocidade, concluir, cancelar e limpar. Erros de permissão e de caminho aparecem na lista e em avisos.

No mobile, a mesma função vira uma página com um painel por vez e alternância entre local e remoto, com barra de ações inferior.

### 3.13 Câmera, terminal, tunelamento e atalhos

- Visualizar câmera: janela própria com abas (`view_camera_page.dart` e sua página de abas). Mostra o vídeo da câmera do outro lado, com a mesma moldura de sessão, barra própria com menu de tema e as ações de girar e de qualidade herdadas do modelo de câmera.
- Terminal: janela própria com abas (`terminal_page.dart` e `terminal_tab_page.dart`). Área de terminal com fonte mono, suporte a várias abas de terminal por sessão, atalhos de cópia próprios e o login do SO quando o terminal é administrativo.
- Tunelamento TCP: janela própria com abas (`port_forward_page.dart` e `port_forward_tab_page.dart`). Formulário de túnel (porta local, destino e porta remota) e lista de túneis ativos.
- Atalhos de teclado: página de consulta com a lista de atalhos do app e das sessões, ligada a partir da aba Geral.

### 3.14 Instalação (Windows)

Origem: `desktop/pages/install_page.dart`. Janela do instalador no tema vd.

- Título "Instalação" e caminho de instalação, com botão "Alterar caminho".
- Opções com checkbox: criar atalhos no menu Iniciar, criar ícone na área de trabalho e instalar a impressora do Virtux Desk.
- Texto do acordo com link pro contrato de licença do usuário final.
- Botões: Cancelar, "Aceitar e Instalar" (primário em lima) e "Executar sem instalar".
- Estados: instalando (progresso) e concluído. Sem esta instalação, o app roda em modo portátil com funções reduzidas (sem serviço, sem elevação e sem impressora).
- O nome interno de instalação é "VirtuxDesk" (sem espaço) e o nome de exibição é "Virtux Desk". A pasta padrão é a de programas, na pasta VirtuxDesk.

### 3.15 Chat da sessão

Origem: `common/widgets/chat_page.dart`, usada no desktop e no mobile.

- Lista de mensagens da sessão, com as do próprio usuário e as do outro lado diferenciadas.
- Campo "Escreva uma mensagem" com envio por Enter ou botão.
- Abertura: no desktop, pelo botão de chat da barra da sessão e pelo CM; no mobile, pela barra da sessão.
- Contador de mensagens não lidas aparece na aba da sessão e no botão de chat.
- O chat é por sessão: trocar de sessão troca a conversa.

### 3.16 Gravação de sessão

- Botão REC na barra flutuante liga e desliga a gravação, com indicador visível enquanto grava.
- O estado de gravação da sessão é consultado na abertura da janela e mantido pelo modelo de gravação.
- Opções ligadas: gravar a sessão (permissão, na Segurança), gravar automaticamente as sessões de saída e as de entrada (nas configurações, seção de gravação) e o local dos arquivos, tratado pelo núcleo.

## 4. Inventário de telas: mobile

Origem: `mobile/pages`. A interface mobile não usa o sistema vd completo das telas desktop; a recriação deve aplicar os tokens vd também aqui, mantendo os fluxos.

### 4.1 Home mobile e abas

- Página inicial com o título do app e abas inferiores: Conexão (sair pra outro aparelho) e Compartilhar tela (ser acessado). O rótulo muda conforme a aba: "Conexão de saída" e "Conexão de entrada".
- Aviso de nova versão quando há atualização (o canal oficial está travado no fork; manter o comportamento atual).

### 4.2 Conexão mobile

- Campo "ID remoto" com botão de conectar.
- Abaixo, as mesmas abas de peers do desktop: recentes, favoritos, descobertos, catálogo e grupos, com busca e menu de ações por item (conectar, arquivos, câmera, terminal, túnel, renomear, favorito, apagar).
- Botão de escanear QR code abre a página de câmera de leitura (o QR traz o ID, e a leitura volta pra conexão).

### 4.3 Compartilhar tela (ser acessado no mobile)

Origem: `mobile/pages/server_page.dart`.

- Aviso "Serviço não está em execução" com o texto de orientação e o botão Iniciar serviço.
- Diálogo de alerta de golpe: título de aviso, textos de orientação, caixa "Não mostrar de novo", botão "Concordo" com contagem regressiva e "Recusar". Aparece antes de compartilhar.
- Cartão "Seu dispositivo": status (não pronto, conectando, pronto), ID com cópia e senha de uso único com cópia e atualização.
- Menu de ações do cartão: alterar ID, definir senha permanente, comprimento da senha de uso único e senha só numérica.
- Permissões do Android: captura de tela, controle de entrada, transferência de arquivos e as demais, cada uma com o estado e o caminho pra conceder (inclui escolher a pasta de arquivos). Botão Parar serviço.

### 4.4 Sessão remota mobile

Origem: `mobile/pages/remote_page.dart`.

- Canvas com a área remota, gestos de toque (mover, zoom, rolar) e mouse flutuante opcional com botões de clique.
- Barra de ferramentas da sessão: teclado, chat, ações, exibição, gravar, configurações rápidas da sessão e desconectar, no padrão de menus do mobile.
- Ajuda de gestos: tela de orientação com os desenhos dos gestos, acessível a partir da sessão.
- Teclado virtual com teclas extras opcionais (configurável).

### 4.5 Configurações mobile

Origem: `mobile/pages/settings_page.dart`. Lista de seções no padrão de configurações do sistema:

- Conta (entrar, sair, usuário logado).
- Configurações: idioma, tema (claro, escuro, seguir o sistema), manter o serviço em segundo plano, iniciar na abertura do sistema, ignorar otimizações de bateria, janela flutuante e afins.
- Servidor: ID e Relay, proxy Socks5 e HTTP(S), WebSocket, fallback TLS inseguro, desativar UDP e opções de perfuração de conexão (TCP, UDP, IPv6 e WebRTC ponto a ponto).
- Codec de hardware: switch.
- Segurança: 2FA, bot do Telegram, dispositivos confiáveis (com a página de gerenciar e a duração da confiança), listas brancas de IP e de ID, negar descoberta na LAN, nota ao fim da conexão e gravação automática de sessões de entrada e de saída.
- Página de exibição própria: estilo de visualização, rolagem, qualidade, bitrate adaptativo e outras opções padrão.
- Atalhos de teclado: página de consulta.
- Sobre: versão e informações do app.

### 4.6 Arquivos, câmera, terminal e chat no mobile

- Arquivos: `mobile/pages/file_manager_page.dart`, um painel por vez com alternância local e remoto e a mesma fila de transferências.
- Câmera: `mobile/pages/view_camera_page.dart`, vídeo da câmera remota com controles da sessão.
- Terminal: `mobile/pages/terminal_page.dart`, com as teclas extras configuráveis.
- Chat: a mesma página de chat compartilhada com o desktop.

## 5. Modelos que alimentam a interface (contrato de dados)

A recriação da interface depende destes contratos, sem entrar no código deles:

- Modelo do servidor local: ID próprio, senha temporária, estado do serviço, lista de clientes do CM e permissões por cliente.
- Modelo da sessão (FFI): informações do peer (nome, sistema, telas, resoluções), opções da sessão, estado de gravação e eventos de conexão.
- Estado de tipo de conexão: segura ou não, direta ou relay, tipo de fluxo, com estado "desconhecido" válido até o evento chegar.
- Modelo de peers: recentes, favoritos, descobertos, catálogo de endereços e grupos, com busca e aba atual.
- Modelo de chat: mensagens por sessão e contadores de não lidas.
- Modelo de arquivos: listagens local e remota, fila de transferências e progresso.
- Modelo de usuário: login, nome de exibição, avatar e logout.
- Estado global: status do serviço (não pronto, conectando, pronto) e parada do serviço.

## 6. Fluxos principais, passo a passo

### 6.1 Conectar por ID (desktop)

1. Na home, o prestador digita o ID no cartão Nova conexão (o autocompletar sugere peers conhecidos).
2. Clica em Conectar. A janela de sessão abre e mostra aguardando imagem.
3. Se o outro lado pede senha, o modal de senha aparece. Com 2FA, depois da senha vem o código.
4. A conexão pronta dispara o evento com o tipo de conexão. O selo de segurança aparece na barra da janela.
5. A área remota aparece. A barra flutuante fica disponível com ações, exibição, chat, voz, gravação e assistente.
6. Pra encerrar: menu de fechar da barra, Desconectar. Se a opção estiver marcada, o outro computador bloqueia ao fim da sessão.

### 6.2 Receber uma conexão (CM)

1. O cliente abre o app e informa o ID e a senha ao prestador por fora do app.
2. Quando o prestador conecta, a janela do CM mostra a solicitação com nome, ID e grade de permissões.
3. Quem recebe ajusta as permissões se quiser e clica em Aceitar (ou Aceitar e elevar).
4. Durante a sessão, o cabeçalho mostra a duração. As permissões seguem editáveis. O chat fica a um clique.
5. Se o prestador inicia chamada de voz, o painel mostra a chamada chegando. Aceitar a chamada não muda o aceite de acesso.
6. Desconectar encerra e o cliente sai da lista.

### 6.3 Transferir arquivos sem controle remoto

1. No menu contextual do dispositivo (ou na seta do cartão Nova conexão), escolher Transferir arquivos.
2. A janela de arquivos abre com os dois painéis.
3. Arrastar ou usar o botão Enviar move os arquivos. A fila mostra o progresso.
4. Erros aparecem na fila com a causa.

### 6.4 Câmera, terminal e túnel a partir do menu

1. Menu contextual do dispositivo ou menu da seta de conexão.
2. Cada escolha abre a janela própria do tipo, com abas pras próximas sessões do mesmo tipo.
3. Senha e 2FA seguem o mesmo modal do fluxo principal.

### 6.5 Instalar no Windows

1. O app portátil mostra o banner de instalação na home.
2. O instalador abre com caminho, opções de atalho e impressora e o acordo.
3. Aceitar e Instalar copia os arquivos, registra o serviço e cria os atalhos.
4. Instalado, somem as travas: configurações de segurança pedem desbloqueio, a elevação fica disponível e a impressora pode ser instalada.

### 6.6 Login de conta

1. Aba Conta, botão Entrar. Ou pelo item Anotações da sessão, que pede login quando falta.
2. Usuário e senha, ou provedor OIDC pelo navegador.
3. Se houver, o código de verificação com a opção de confiar no dispositivo.
4. A aba Conta passa a mostrar avatar e nome. Sair pede confirmação.

### 6.7 Sessão no mobile (ser acessado)

1. Aba Compartilhar tela. Se o serviço estiver parado, Iniciar serviço.
2. O diálogo de alerta de golpe aparece na primeira vez (ou sempre, se não for dispensado).
3. O usuário informa ID e senha de uso único.
4. As permissões do Android são concedidas uma a uma conforme o prestador precisa.
5. Parar serviço encerra a disponibilidade.

## 7. Ordem de recriação da interface

A ordem segue dependência: primeiro a base que todas as telas usam, depois as telas na ordem em que o usuário vive o produto.

1. Fundação visual: tokens vd, temas claro e escuro, Manrope embutida e os componentes compartilhados (botões, campos, switch, rádio, seletor, slider, diálogo, menus unificados, tooltip). Sem isso, nenhuma tela fica consistente.
2. Moldura do app: sidebar compartilhada, breadcrumb, barra de abas de janela e a página de abas de peers.
3. Home desktop: cartão Nova conexão, cartão Seu dispositivo, recentes em tabela e grade, seções de dispositivos e favoritos, banner e cartões de ajuda. É a tela de entrada e a mais vista.
4. Diálogos de conexão: modal de senha com as variantes, 2FA, senha incorreta e login de conta com OIDC e código de verificação.
5. Configurações desktop, nesta ordem: Geral, Segurança, Rede, Exibição, Conta, Impressora, Sobre. A Segurança vem cedo porque o cartão Seu dispositivo aponta pra ela.
6. Janela de sessão: moldura com abas, selo de conexão, canvas e estados de espera. Depois a barra flutuante e, sobre ela, o menu de exibição e o menu de ações.
7. CM nos três estados: solicitação, conectado e chamada de voz, com a grade de permissões.
8. Chat da sessão (compartilhado) e gravação pela barra.
9. Janelas secundárias: transferência de arquivos, câmera, terminal e tunelamento.
10. Instalador do Windows.
11. Mobile: home e conexão, compartilhar tela com o alerta de golpe, sessão remota com gestos e mouse flutuante, configurações, arquivos, câmera, terminal e leitura de QR.
12. Tema escuro completo em todas as superfícies e auditoria final tela a tela contra esta especificação, incluindo os estados vazios, de erro e de espera, que são parte de cada tela e não enfeite.

## 8. Limites e cuidados registrados

- Conta sem backend: com o servidor open source, o login não autentica. A interface mostra o estado real e não promete o que não existe.
- Selo de segurança só com dado real do núcleo. Estado desconhecido não mostra selo.
- "Anotações" e "Trocar de lado" existem no menu de ações, com as condições descritas. "Terminal como administrador" existe só no menu contextual do dispositivo.
- A aba Impressora e os itens de impressora só existem no Windows. Itens de menu condicionados por sistema e permissão devem nascer condicionados na recriação, não escondidos depois.
- O asset `flutter/assets/logo_dark.png` (logo horizontal com wordmark clara pro tema escuro) segue pendente de upload; enquanto isso, o tema escuro usa uma placa clara atrás da logo.
- A atribuição "Baseado no RustDesk" vale só pro fork (exigência da licença dele). Na interface recriada, com código novo, o rodapé do Sobre é o selo da Virtux Tech (decisão do Leozera em 20/12/2026).
- Servidor embutido no build atual é o IP da rede local de teste. Fora dela, a interface é a mesma, mas a conexão depende de endereço público, VPN ou da VPS planejada.
