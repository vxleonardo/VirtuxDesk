# Instalador do Virtux Desk (fork) — Inno Setup

Script: `virtux-desk.iss`. Adaptado do instalador da recriação
(REA) pro motor do fork do RustDesk: Setup único, instalação
por usuário, serviço registrado pelo mecanismo do próprio
motor e regra de firewall pro executável.

## Como montar o pacote e compilar

1. Gere a build Windows do fork pelo fluxo normal do
   repositório (workflow de build do Flutter). A saída é a
   pasta do aplicativo com `rustdesk.exe`, `librustdesk.dll`,
   `data\` e os demais arquivos do runner.
2. Copie TODO o conteúdo dessa pasta pra
   `pacote-final\VirtuxDesk\` na raiz do repositório (é de lá
   que o `[Files]` do script lê, via `{#SourcePath}..\pacote-final\VirtuxDesk`).
3. Compile com o Inno Setup 6:
   `ISCC.exe instalador\virtux-desk.iss`
   A saída é `saida-instalador\VirtuxDesk-Setup.exe`.

## O que o Setup faz, etapa por etapa

1. **Boas-vindas e resumo** — página inicial do Inno +
   `boas-vindas.txt` (resumo do produto, o que será instalado,
   avisos de UAC). Nome, versão e publicador vêm das constantes
   do script e aparecem no cabeçalho e na conclusão.
2. **Local e opções** — pasta de instalação (padrão:
   `%LOCALAPPDATA%\Programs\VirtuxDesk`) e duas tarefas com o
   efeito explicado no próprio texto: atalho na área de
   trabalho e serviço do Windows.
3. **Revisão e instalação** — a página "Pronto para instalar"
   do Inno resume pasta e opções antes de gravar (voltar,
   avançar e cancelar são nativos do assistente); durante a
   cópia, a página de instalação mostra a atividade atual.
   Depois dos arquivos, no `ssPostInstall`:
   - cria a regra de firewall **"Virtux Desk"** (por programa,
     `profile=any`, cobre UDP 21119 e TCP 21118) com elevação
     pontual só pro `netsh` se o Windows recusar a tentativa
     direta;
   - se a tarefa do serviço estiver marcada, roda
     `rustdesk.exe --install-service` — o registro do serviço
     é do motor (nome, binPath `--service`, regras internas),
     e é o próprio executável quem pede a elevação.
   - Falha em qualquer um dos dois passos **não** desfaz a
     instalação: o Setup avisa na tela a causa e a ação
     possível, e registra no log do instalador.
4. **Conclusão** — página final com a ação clara de abrir o
   Virtux Desk agora (`[Run]` postinstall) ou só fechar.

## Fluxo automatizado (GitHub Actions)

O workflow `.github/workflows/build-instalador.yml` (dispatch
manual) faz o mesmo caminho sem montar nada na mão:

1. Recebe o input `release_tag`: a tag da release que tem os
   binários da build do app (o asset `rustdesk-*-x86_64.msi`,
   padrão conferido na release publicada da master,
   `rustdesk-1.5.5-x86_64.msi`).
2. Extrai o `.msi` por instalação administrativa
   (`msiexec /a`): o MSI do fork é gerado a partir da pasta
   solta do app, então a extração devolve essa mesma árvore.
   A pasta do `rustdesk.exe` extraído vira
   `pacote-final\VirtuxDesk\` (com conferência de
   `rustdesk.exe`, `librustdesk.dll` e `data\`).
3. Instala o Inno Setup 6 (Chocolatey) e compila este script
   com o ISCC.
4. Publica o `VirtuxDesk-Setup.exe` como artefato da run e
   como asset da release do input `setup_tag` (padrão:
   `setup-design-rea`).

O fluxo manual acima continua valendo pra compilar localmente.

## Desinstalação

Refeita em 22/12/2026 (a anterior chamava o executável do
app e travava — ver "Correções pós-instalação real" no
`DESIGN-APLICADO.md`):

- `usUninstall` (antes dos arquivos saírem): o desinstalador
  fecha o app (`taskkill` no executável) e roda UMA limpeza
  elevada (um prompt UAC): `sc stop/delete VirtuxDesk`
  (o nome do serviço é o `APP_NAME` do núcleo, hoje
  `VirtuxDesk`), remoção das regras de firewall
  "Virtux Desk" e "VirtuxDesk Service" e do registro
  `HKLM\Software\VirtuxDesk\InstallState`. Nenhum passo
  chama o executável do app. Se a elevação for recusada, a
  desinstalação termina mesmo assim; a limpeza manual é a
  mesma sequência de comandos numa janela elevada.
- `[UninstallDelete]`: apaga todo o conteúdo restante da
  pasta de instalação e a pasta (arquivos criados em
  execução e restos de instalações anteriores não ficam).
- Atalhos e a chave de desinstalação são removidos pelo
  próprio Inno.

## Assinatura digital

Este instalador **não** é assinado, e nenhuma tela afirma o
contrário. Enquanto a Virtux não fornecer o certificado de
assinatura de código, o Windows pode exibir o aviso do
SmartScreen na primeira execução — é o comportamento esperado
e está fora do que o script pode resolver.

## Limites do Inno Setup

Registrados também no `DESIGN-APLICADO.md` (raiz do repo):

- O assistente não aceita tema de cores próprio: o chrome
  claro é do Inno. A marca entra pelo ícone do Setup
  (`branding\virtux-desk.ico`, o `.ico` oficial da marca — o
  mesmo arquivo, byte a byte, de `res\icon.ico` e do
  `app_icon.ico` gravado no executável do app), pelas imagens
  do assistente preparadas da arte oficial (abaixo) e pelos
  textos. O arquivo sai como `VirtuxDesk-Setup.exe`,
  com o VersionInfo completo da Virtux Desk (produto, empresa
  e descrição) nas propriedades do arquivo.
- Imagens do assistente (`WizardImageFile` e
  `WizardSmallImageFile`): preparadas da arte oficial do repo
  a pedido do dono (22/12/2026), sem distorcer a logo. Origem
  das duas: `branding\01-icone-app.png` (a arte do ícone do
  app, glifo verde sobre transparência, registrada no
  `branding\BRANDING.md`). Geração: a arte foi recortada pelo
  conteúdo, reduzida proporcionalmente (nunca esticada) e
  centralizada sobre um fundo sólido no petróleo da marca
  (`#012933`), nos tamanhos que o Inno espera —
  `instalador\wizard-grande.bmp` (164×314, páginas de
  boas-vindas e de conclusão) e `instalador\wizard-pequena.bmp`
  (55×55, canto das páginas internas), os dois em BMP de
  24 bits nesta pasta. A logo horizontal
  (`branding\02-logo-horizontal.png`) não foi usada nas
  imagens: o texto dela é escuro, feito pra fundo claro, e
  some sobre o petróleo.
- Foco de teclado (retângulo pontilhado) e ordem de tabulação
  são os nativos do Inno; não há como trocar o foco por um
  contorno de 2 px sem abandonar o assistente padrão.
- Os tempos de animação do sistema vd (hover, pressionado)
  não se aplicam ao assistente; valem pra splash e pro app.
