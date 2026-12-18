# Virtux Desk — Roteiro do dia do build (Etapa 20, 18/12/2026)

Checklist tela a tela pra conferência do redesign quando o dono liberar a geração do exe. Junta todos os pontos de atenção que as Etapas 01–20 registraram. Sem este roteiro executado e aprovado, o redesign não se declara conferido em tela — até aqui ele foi auditado sobre o código.

## Antes de começar

- [ ] Gerar o exe pelo workflow **Flutter Tag Build** (Actions → Run workflow; deixar `build_apple` desligado).
- [ ] Instalar em duas máquinas Windows: a do dono e uma segunda (pode ser a de um cliente de teste), com o servidor local `172.16.40.55` no ar.
- [ ] Conferir cada tela nos tamanhos do documento: 800×600, 1024×768, 1280×800, 1366×768, 1920×1080, 2560×1440, janela maximizada e tela cheia; escala do Windows em 100%, 125%, 150% e 200%.
- [ ] Repetir a passada inteira nos temas **claro, escuro e sistema**.

## Tela inicial

- [ ] Sidebar recolhe pra faixa de ícones abaixo de 900 px, com tooltips; rodapé mostra o status real do serviço.
- [ ] Cartões empilham abaixo de 700 px; a busca dos recentes ganha linha própria abaixo de 560 px; o status na tabela não vaza (reticências).
- [ ] Tooltip de informação do banner de instalação aparece em ~350 ms com a explicação do UAC.
- [ ] Cartão de erro de sistema tem prioridade sobre o banner de instalação (os dois não aparecem juntos).
- [ ] Enter no campo de ID conecta; o menu de tipos de conexão abre completo.
- [ ] Alternância lista/grade dos recentes funciona e persiste (`kOptionPeerCardUiType`).

## Configurações — Geral

- [ ] Prévias de tema empilham abaixo de 600 px; a escolha persiste ao reabrir.
- [ ] Dropdown de idioma em 300 px, sem cortar o nome do idioma.
- [ ] Serviço Iniciar/Parar muda o estado real e o botão acompanha.
- [ ] Mensagem de erro do inibidor de atalhos aparece em vermelho vd (`vdError`, corrigido na Etapa 20).

## Configurações — Segurança

- [ ] Aba abre travada; o botão de desbloquear libera os controles.
- [ ] Perfil Personalizada deixa os 13 switches livres; Acesso total e Compartilhamento de tela forçam os valores e desabilitam os switches.
- [ ] Abaixo de 700 px o card Permissões vira uma coluna só, na mesma ordem.
- [ ] Mensagem de erro ao trocar o ID aparece em vermelho vd (corrigido na Etapa 20).
- [ ] Diálogo do bot do Telegram (2FA): texto de erro em vermelho vd (corrigido na Etapa 20).

## Configurações — Rede

- [ ] Servidor ID/Relay e Proxy abrem os diálogos que já existiam.
- [ ] Os 3 switches têm o "?" com tooltip; TLS inseguro e Desabilitar UDP só aparecem fora de servidor público.

## Configurações — Exibição

- [ ] Grade 2×2 vira uma coluna abaixo de 900 px; o codec vira uma coluna abaixo de 360 px.
- [ ] "Personalizada" na qualidade abre os sliders (qualidade e FPS); os limites e o salvamento são os de antes.
- [ ] Trackpad: slider e campo % sincronizados; valor fora da faixa mostra o toast de erro.
- [ ] Outras opções padrão: os 20 itens como switches, incluindo "Bloquear após o fim da sessão".

## Configurações — Conta

- [ ] Mostra "Não conectado" com o texto explicativo real; o botão Entrar abre o diálogo de login existente.
- [ ] Abaixo de 560 px o botão desce pra baixo da linha do avatar.

## Configurações — Impressora

- [ ] Card Enviados nos 4 estados reais conforme a máquina: sistema sem suporte, cliente não instalado (aviso com ícone âmbar), driver não instalado (botão Instalar), pronto.
- [ ] Card Recebidos: 3 rádios; o seletor só habilita em "Usar impressora selecionada" e lista as impressoras reais da máquina.

## Configurações — Sobre

- [ ] No tema escuro, a logo aparece sobre a placa clara arredondada (some quando o `logo_dark.png` entrar — ver pendências).
- [ ] Versão e data de build são as do build gerado; impressão digital e ID mascarados.
- [ ] Botão de copiar da impressão digital copia o valor real e mostra o toast "Copiado".
- [ ] Website e Privacidade abrem `https://virtux.com.br`.
- [ ] "Baseado no RustDesk" e o copyright da Purslane estão visíveis (licença AGPL).

## Menu contextual de dispositivos

- [ ] Abre dos recentes, favoritos, descobertos e do livro de endereços, ancorado sem cortar nas bordas da janela.
- [ ] Hover em tinta petróleo; Apagar em vermelho vd, por último.
- [ ] Itens condicionais certos: WOL só nos descobertos; Terminal como administrador só com dispositivo Windows; Esquecer senha só quando há senha lembrada.
- [ ] "Sempre conectar via relay" com a caixa à direita (padrão das primitivas do projeto).

## Modal de senha da conexão

- [ ] Foco automático no campo; olho de mostrar/ocultar legível nos dois temas.
- [ ] Linha do dispositivo mostra nome e ID quando o app já os tem; sem os dados, a linha some (nada inventado).
- [ ] Senha errada: mensagem real em vermelho vd e nova tentativa pelo mesmo fluxo.
- [ ] Variante 2FA: botão Conectar desabilitado até o código ter 6 dígitos; "Confiar neste dispositivo" funciona.
- [ ] Enter confirma, Esc cancela, estado "Logging in..." aparece depois do envio.

## Janela de sessão remota

- [ ] Moldura petróleo escuro ao redor da área remota; estado "aguardando imagem" sobre a moldura.
- [ ] Selo de segurança: conexão segura mostra escudo lima e "Conexão Segura"; conexão insegura mostra o selo âmbar "Conexão Insegura"; estado desconhecido não mostra selo nenhum.
- [ ] Tooltip do selo traz o texto real da conexão (direta/relay, criptografia, tipo de stream).
- [ ] O selo some junto da barra em tela cheia.

## Barra flutuante da sessão

- [ ] Pílula petróleo nas 4 bordas da tela; recolher/expandir e fixar funcionam como antes.
- [ ] Número do monitor no botão principal: texto preto sobre o glifo branco, legível sobre a superfície nova.
- [ ] Contraste dos ícones SVG brancos sobre o `vdDarkSurface`.
- [ ] Botão do assistente: parado harmonizado, rodando em lima; REC e Desconectar em vermelho vd.

## Menu de ações da sessão

- [ ] Ícones alinhados em todos os itens; divisores de grupo sem sobrar no início/fim quando os itens vizinhos estão indisponíveis na sessão.
- [ ] "Bloquear entrada do usuário" troca o ícone conforme o estado real.
- [ ] Anotações abre o diálogo de nota da sessão; Trocar de lado pede a confirmação de sempre; Capturar tela mostra "Capturando tela..." e o resfriamento de 30 s.

## Menu de exibição da sessão

- [ ] Indicador lima marca a escolha real da sessão (codec, escala, rolagem).
- [ ] Item desabilitado e marcado aparece em lima a 50%.
- [ ] Seleção de monitor com 2+ telas: monitor atual em lima com o número em petróleo por cima, legível também com o mouse em cima do item.
- [ ] Sliders de escala personalizada e espessura da borda: conferir o padrão herdado (decisão registrada na Etapa 16 de não pintar a trilha de lima).

## Painel de acesso recebido (janela CM, 300×490)

- [ ] Solicitação: ID do solicitante a 18 px cabe sem quebrar (FittedBox); tipo de conexão aparece quando não é o remoto padrão; no modo de aprovação por senha, os botões de aceitar somem e fica só o Cancelar.
- [ ] Conectado: linha "Conectado · 00:00:06" com o contador andando de verdade.
- [ ] Privilégios: rótulos longos quebram em 2 linhas com reticências; cada tile liga/desliga a permissão de verdade.
- [ ] Chamada recebida durante a sessão: Aceitar (lima) e Dispensar (contorno vermelho) convivem com Elevar/Desconectar sem apertar; chamada em andamento mostra o seletor de dispositivo de áudio real.
- [ ] Desconectado: ponto vermelho, duração congelada, privilégios ocultos, Fechar em lima.
- [ ] Com o chat aberto (janela de 700 px), nada fica cortado.

## Tema escuro — passada completa

- [ ] Preenchimento dos campos (`vdPetrolLight`) sobre os cartões (`vdDarkSurface`): contraste confortável.
- [ ] Aba de sessão selecionada sobre a faixa `vdPetrolDeep`.
- [ ] Menus de sessão sobre a nova superfície; divisores visíveis sem gritar.
- [ ] Polegares das barras de rolagem (app e canvas remoto) visíveis.
- [ ] Selo de aviso do mouse relativo (barra da sessão) em âmbar vd, legível nos dois temas (corrigido na Etapa 20).
- [ ] Ponto de status online dos cartões de dispositivo em lima (corrigido na Etapa 20).

## Assistente de IA (com o Freefall instalado ao lado)

- [ ] Painel abre pela barra da sessão; sem Freefall, mostra "Assistente não configurado".
- [ ] Com modelo configurado no JSON: ativar em modo dry-run mostra o que faria, sem clicar; Parar encerra pelo painel e pelo `stop.flag`.
- [ ] Log do painel acompanha as ações com ~2 s de atraso.

## Testes funcionais finais (lista do documento)

- [ ] Conexão por ID; autenticação por senha; solicitação, aprovação e rejeição de conexão; alteração de permissões durante a sessão; elevação autorizada; seleção de monitores; escala; codec; transferência de arquivos de teste; área de transferência nos dois sentidos; áudio e comunicação; gravação de sessão; desconexão e reconexão; persistência das configurações ao reiniciar; ícone da bandeja; inicialização do app; erros e perda de conectividade no meio da sessão.
- [ ] Sem assinatura de código, anotar em quais máquinas o Windows mostrou aviso ou bloqueio (SmartScreen/Smart App Control) — é o termômetro pra decisão do certificado.
