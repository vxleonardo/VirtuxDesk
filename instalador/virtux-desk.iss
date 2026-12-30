; Instalador do Virtux Desk (fork do RustDesk) - Inno Setup
; Uso interno da Virtux Tech.
; Adaptado do instalador da recriacao (REA) pro motor do fork:
; Setup unico, instalacao por usuario, servico registrado pelo
; mecanismo do proprio motor e regra de firewall pro executavel.
; O passo de build compila este script depois de montar o pacote
; em pacote-final\VirtuxDesk (ver LEIA-ME.md nesta pasta). Os
; caminhos usam {#SourcePath} pra funcionar de qualquer pasta
; de trabalho.
; Saida: VirtuxDesk-Setup.exe.
; O ARQUIVO do instalador sai com a identidade da Virtux Desk:
; nome VirtuxDesk-Setup.exe, o icone oficial da marca
; (branding/virtux-desk.ico, ver [Setup]) e o VersionInfo
; completo (produto, empresa e descricao da Virtux Tech).
;
; Etapas do assistente (spec aprovada no Space "Direcao
; visual do VirtuxDesk", secao do instalador):
; 1. Boas-vindas com o resumo do produto (pagina inicial do
;    Inno com os textos da spec, ver [Messages]);
; 2. Local e opcoes numa pagina customizada so: pasta com
;    Procurar, espaco necessario e livre calculados na hora,
;    as duas opcoes explicadas (atalho e servico) e a revisao
;    das escolhas ao vivo, na propria pagina. As paginas de
;    pasta, de tarefas e de "Pronto para instalar" do Inno
;    ficam fora do fluxo (ver ShouldSkipPage);
; 3. Instalacao (pagina do Inno): progresso real da copia e
;    a descricao da atividade atual;
; 4. Conclusao (pagina do Inno) com o resumo real do que foi
;    instalado (pasta, atalho, servico) e a acao de abrir o
;    Virtux Desk ou fechar.
;
; Visual: tema escuro proprio do Inno Setup 6.6+ (o estilo
; dark do WizardStyle) com o fundo das paginas no petroleo
; da marca (WizardBackColor, Inno 6.7.1+) - compilar com
; Inno Setup 6.7.1 ou mais novo (o workflow instala a
; versao atual pelo Chocolatey). A janela mira os 760x560
; da spec (WizardSizePercent + ajuste em InitializeWizard).
; A marca entra pelo icone do Setup, pelas imagens do
; assistente da arte oficial sem distorcer (PNGs
; wizard-grande-*.png e wizard-pequena-*.png, SEM
; transparencia, com o petroleo #012933 ja composto na
; imagem) e pelos textos. O que o
; Inno nao entrega da spec esta listado no LEIA-ME.md desta
; pasta (trilho de etapas, botao primario verde, painel de
; erro dentro da pagina).
; Este instalador NAO e assinado digitalmente: nenhuma tela
; afirma assinatura ou certificacao.

#define AppNome "Virtux Desk"
#define AppVersao "1.5.5"
#define AppEditor "Virtux Tech"
; O executavel do fork mantem o nome virtuxdesk.exe de proposito
; (ver branding/BRANDING.md): servico, scripts e a DLL do nucleo
; dependem desse nome. Nome de exibicao e outra coisa.
#define AppExe "virtuxdesk.exe"

; Tamanho do pacote em MB: aparece na etapa de opcoes como
; "espaco necessario" e serve pra conferencia de espaco
; livre antes de instalar. O workflow do instalador mede a
; pasta pacote-final e passa o valor real na compilacao
; (ISCC /DTamanhoPacoteMB=...); o numero abaixo e o padrao
; pra compilacao manual.
#ifndef TamanhoPacoteMB
#define TamanhoPacoteMB 90
#endif

[Setup]
; O AppId e o GUID que o nucleo do fork procura na chave de
; desinstalacao do Inno (constante IS1 em
; src/platform/windows.rs: "{54E86BC2-...}_is1"). Manter os
; dois iguais faz o par instalador/nucleo se reconhecer.
AppId={{54E86BC2-6C85-41F3-A9EB-1A94AC9B1F93}
AppName={#AppNome}
AppVersion={#AppVersao}
AppPublisher={#AppEditor}
AppPublisherURL=https://virtux.com.br
; Identidade do arquivo (Explorer, Propriedades, Detalhes):
; nome do produto, empresa e descricao da Virtux Desk.
; Nenhum campo afirma assinatura ou certificacao.
VersionInfoVersion={#AppVersao}.0
VersionInfoProductVersion={#AppVersao}
VersionInfoProductName={#AppNome}
VersionInfoCompany={#AppEditor}
VersionInfoDescription=Instalador do {#AppNome} - acesso e suporte remoto da {#AppEditor}
VersionInfoTextVersion={#AppVersao}
DefaultDirName={localappdata}\Programs\VirtuxDesk
DefaultGroupName={#AppNome}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
OutputDir={#SourcePath}..\saida-instalador
OutputBaseFilename=VirtuxDesk-Setup
Compression=lzma2
SolidCompression=yes
; Tema escuro forcado do Inno 6.6+ (estilo "dark" sobre o
; visual modern): assistente E desinstalador escuros em
; qualquer Windows, sem depender do tema do sistema. O
; fundo das paginas sai do cinza do estilo pro petroleo da
; marca com o WizardBackColor (Inno 6.7.1+). Sem estilo
; customizado de terceiros: um .vsf proprio (VCL Styles)
; exigiria ferramenta de autoria externa; o desvio esta
; registrado no LEIA-ME.md.
WizardStyle=modern dark
WizardBackColor=#012933
; A janela mira os 760x560 da spec (minimo 680x500): o
; percentual aproxima o tamanho (vale tambem pro
; desinstalador) e o InitializeWizard acerta o numero
; exato no assistente.
WizardSizePercent=150,150
; O Restart Manager trata apenas os arquivos do pacote, sem
; encerrar processos de outras instalacoes pelo nome.
CloseApplications=yes
RestartApplications=no
; Icone do ARQUIVO do instalador no Explorer: o .ico oficial
; da marca registrado em branding/BRANDING.md (gerado de
; branding/01-icone-app.png). E o mesmo arquivo, byte a byte,
; de res/icon.ico e do app_icon.ico gravado no executavel do
; app pelo build - instalador, app e atalhos com o mesmo icone.
SetupIconFile={#SourcePath}..\branding\virtux-desk.ico
; Imagens do assistente geradas da arte oficial do repo
; (branding/01-icone-app.png, a arte do icone do app), com a
; arte centralizada SEM esticar, nas mesmas proporcoes das
; imagens anteriores, em PNG SEM transparencia: o petroleo
; #012933 vai composto na propria imagem (correcao de
; 23/12/2026: com alfa, o assistente renderizava o glifo
; sobre um quadrado de fundo diferente do WizardBackColor;
; com o fundo ja pintado na imagem, o quadrado some em
; qualquer fundo do assistente). Tres
; tamanhos de cada (100%, 150% e 200%) pro Inno escolher o
; melhor pra escala da tela: a grande (164x314) nas paginas
; de boas-vindas e de conclusao e a pequena (55x55) no canto
; das paginas internas. A geracao esta registrada no
; LEIA-ME.md desta pasta. Os BMPs antigos
; (wizard-grande.bmp/wizard-pequena.bmp) ficaram na pasta
; como referencia da composicao.
WizardImageFile={#SourcePath}wizard-grande-100.png,{#SourcePath}wizard-grande-150.png,{#SourcePath}wizard-grande-200.png
WizardSmallImageFile={#SourcePath}wizard-pequena-100.png,{#SourcePath}wizard-pequena-150.png,{#SourcePath}wizard-pequena-200.png
WizardImageBackColor=#012933
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppNome}

[Languages]
Name: "ptbr"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Messages]
; Textos das telas nos moldes da spec aprovada (Space
; "Direcao visual do VirtuxDesk"). O que nao esta aqui segue
; o BrazilianPortuguese.isl do Inno (botoes e titulos das
; paginas internas). Convencao do arquivo: textos sem
; acento, como no restante deste script.
WelcomeLabel1=Bem-vindo ao VirtuxDesk
WelcomeLabel2=Este assistente instala o VirtuxDesk neste computador. Com ele, a equipe de suporte da Virtux consegue ver sua tela e te ajudar a distancia, sempre com a sua permissao na hora da conexao.%n%n- Instala o aplicativo e o componente de acesso remoto do VirtuxDesk neste computador.%n- Leva poucos minutos e nao apaga nada do seu computador.%n- Feche os outros programas antes de continuar.%n%nA instalacao e feita so pro seu usuario. Em dois momentos o Windows pode pedir sua confirmacao (UAC): pra criar a regra do firewall e pra instalar o servico.%n%nVersao {#AppVersao} - {#AppEditor}
WizardInstalling=Instalando o VirtuxDesk
FinishedHeadingLabel=Instalacao concluida
FinishedLabel=O Virtux Desk esta pronto neste computador. Quando o suporte pedir, abra o programa e informe o ID que aparece na tela inicial.

; As duas opcoes (atalho e servico) vivem na pagina
; customizada da etapa 2 (ver [Code]): por isso a secao
; [Tasks] saiu. A memoria de escolha entre instalacoes, que
; o checkedonce das tarefas fazia, ficou no registro do
; usuario (HKCU\Software\VirtuxDesk\Setup, ver
; LerOpcaoLembrada no [Code]).

[Files]
Source: "{#SourcePath}..\pacote-final\VirtuxDesk\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[UninstallDelete]
; Limpeza total da pasta no fim da desinstalacao: o Inno so
; remove o que ele mesmo instalou; arquivos criados em
; execucao (a copia do broker que o nucleo grava na pasta,
; logs) e restos de instalacoes anteriores na mesma pasta
; ficavam pra tras e a pasta nunca sumia - parte do relato
; de 22/12/2026 de que a desinstalacao "nao conclui".
Type: filesandordirs; Name: "{app}\*"
Type: dirifempty; Name: "{app}"

[Icons]
Name: "{group}\{#AppNome}"; Filename: "{app}\{#AppExe}"; IconFilename: "{app}\{#AppExe}"
Name: "{group}\Desinstalar o {#AppNome}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppNome}"; Filename: "{app}\{#AppExe}"; IconFilename: "{app}\{#AppExe}"; Check: QuerAtalhoDesktop

[Run]
Filename: "{app}\{#AppExe}"; Description: "Abrir o {#AppNome} agora"; Flags: nowait postinstall skipifsilent

[Code]
var
  ResultadoFirewall: Integer;
  ResultadoServico: Integer;
  { Endurecimento (lote 23/12/2026, item 8): o servico existia
    antes da copia dos arquivos? Se existia e foi parado pra
    copia, ele volta a rodar no pos-instalacao mesmo quando a
    opcao de servico esta desmarcada (ver CurStepChanged). }
  ServicoExistiaAntesDaCopia: Boolean;

{ Pagina customizada da etapa 2 (local e opcoes) e o estado
  das duas opcoes. As variaveis Opcao* sao a fonte da verdade
  durante a execucao: nascem da escolha lembrada da ultima
  instalacao (registro, ver LerOpcaoLembrada) e sao
  confirmadas no Avancar da pagina. O atalho da area de
  trabalho le OpcaoAtalho pelo Check do [Icons]; o servico
  le OpcaoServico no CurStepChanged. }
var
  PaginaOpcoes: TWizardPage;
  EditPasta: TNewEdit;
  LblEspaco: TLabel;
  CheckAtalho: TNewCheckBox;
  CheckServico: TNewCheckBox;
  LblRevPasta: TLabel;
  LblRevAtalho: TLabel;
  LblRevServico: TLabel;
  OpcaoAtalho: Boolean;
  OpcaoServico: Boolean;
  CaptionBotaoAvancar: String;

const
  CorVerdeMarca = $002EDFAB;
  CorCinzaTexto = $00BCB8A7;
  ChaveOpcoesSetup = 'Software\VirtuxDesk\Setup';

{ Regra de firewall pro executavel do app: e ele quem escuta a
  descoberta (UDP 21119) e a sessao (TCP 21118) quando esta
  servindo. Sem a regra, numa rede marcada como Publica o
  Windows bloqueia as duas portas e outro computador nao
  encontra este aparelho - foi uma das causas da falha real
  de conexao por ID em 22/12/2026.

  A regra e por programa (profile=any), entao cobre as duas
  portas de uma vez. O motor tambem cria regras proprias
  ("VirtuxDesk Service") no fluxo de instalacao dele; esta
  regra do Setup existe pra garantir a liberacao do executavel
  independentemente daquele fluxo, e as duas convivem sem
  conflito. Na desinstalacao, as duas saem pelo netsh no lote
  elevado unico da limpeza (ver LimpezaElevadaDesinstalacao).

  Criar a regra pede elevacao, e a instalacao e por usuario
  (PrivilegesRequired=lowest) de proposito. A saida e a
  ELEVACAO PONTUAL, igual a da recriacao: tenta criar direto;
  se o Windows recusar, pede UMA elevacao (um prompt UAC) so
  pro netsh. Se nem assim der, a instalacao termina mesmo
  assim, mas AVISA na tela o que nao nasceu e o que isso
  significa - nada de falhar em silencio. }

function ParametrosRegraFirewall(Acao: String): String;
begin
  if Acao = 'add' then
    Result := 'advfirewall firewall add rule name="Virtux Desk" dir=in action=allow program="' +
      ExpandConstant('{app}\{#AppExe}') +
      '" enable=yes profile=any'
  else
    Result := 'advfirewall firewall delete rule name="Virtux Desk"';
end;

function NetshFirewall(Acao: String; Elevado: Boolean): Boolean;
var
  Netsh: String;
begin
  Netsh := ExpandConstant('{sys}\netsh.exe');
  if Elevado then
    Result := ShellExec('runas', Netsh, ParametrosRegraFirewall(Acao),
      '', SW_HIDE, ewWaitUntilTerminated, ResultadoFirewall)
      and (ResultadoFirewall = 0)
  else
    Result := Exec(Netsh, ParametrosRegraFirewall(Acao),
      '', SW_HIDE, ewWaitUntilTerminated, ResultadoFirewall)
      and (ResultadoFirewall = 0);
end;

function CriarRegraFirewall(): Boolean;
begin
  { Direto primeiro (instalador elevado nao precisa de UAC
    de novo); recusou, uma elevacao pontual so pra regra. }
  Result := NetshFirewall('add', False);
  if not Result then
    Result := NetshFirewall('add', True);
end;

{ Servico do Windows na INSTALACAO pelo mecanismo do proprio
  motor: o executavel se registra com --install-service (e
  ele mesmo pede a elevacao pro Windows nesse caminho). Quem
  conhece o binPath e as regras internas e o motor (ver
  src/core_main.rs e src/platform/windows.rs do fork) - por
  isso o registro do InstallLocation (acima) roda ANTES
  deste passo: e dele que o motor deriva o caminho e o
  executavel do servico. Na DESINSTALACAO o desenho e outro
  (ver LimpezaElevadaDesinstalacao): quem remove o servico
  e o desinstalador, via sc.exe, sem chamar o executavel. }

{ Registro do local de instalacao onde o nucleo procura:
  HKLM\Software\VirtuxDesk\InstallState\VirtuxDesk,
  valor InstallLocation - e a PRIMEIRA chave que
  get_valid_subkey() le em src/platform/windows.rs, a mesma
  que o instalador MSI do fork grava (res/msi Regs.wxs).
  Sem ela, o nucleo cai pro caminho padrao
  "C:\Program Files\VirtuxDesk", nao acha o executavel e o
  app se considera NAO instalado: abre pedindo pra instalar
  de novo (relato de 22/12/2026). A instalacao e por usuario
  (PrivilegesRequired=lowest), entao a gravacao em HKLM usa
  a mesma elevacao pontual da regra de firewall: um prompt
  UAC so pro reg.exe. Se falhar, a instalacao termina mesmo
  assim, mas AVISA na tela o efeito (o app pode pedir pra
  instalar de novo ate o registro existir). }

{ reg.exe NATIVO (64 bits): este instalador roda em modo
  32 bits (sem ArchitecturesInstallIn64BitMode), entao o
  'sys' dele e o SysWOW64 e o reg.exe de la e 32 bits - a
  escrita em HKLM\Software cairia redirecionada pro
  Wow6432Node, onde o nucleo (64 bits) nao le a chave
  principal. 'sysnative' alcanca o System32 real a partir
  de um processo 32 bits. Sem o arquivo (Windows 32 bits,
  fora do alvo deste instalador), cai pro 'sys'. }

function RegExeNativo(): String;
begin
  Result := ExpandConstant('{sysnative}\reg.exe');
  if not FileExists(Result) then
    Result := ExpandConstant('{sys}\reg.exe');
end;

function RegistrarLocalInstalacao(): Boolean;
var
  Codigo: Integer;
begin
  Result := ShellExec('runas', RegExeNativo(),
    'add "HKLM\Software\VirtuxDesk\InstallState\VirtuxDesk" /v InstallLocation /t REG_SZ /d "' +
    ExpandConstant('{app}') + '" /f',
    '', SW_HIDE, ewWaitUntilTerminated, Codigo) and (Codigo = 0);
end;

{ O codigo de saida do --install-service NAO prova que o
  servico nasceu: no nucleo, install_service() retorna sem
  encerrar o processo quando a instalacao falha, e o
  core_main sai com codigo 0 nos dois casos (sucesso e
  falha). Quem confirma e o sc query DEPOIS da tentativa. }

function InstalarServicoFork(): Boolean;
var
  Codigo: Integer;
begin
  Result := Exec(ExpandConstant('{app}\{#AppExe}'),
    '--install-service', '', SW_HIDE, ewWaitUntilTerminated,
    Codigo) and (Codigo = 0);
  ResultadoServico := Codigo;
end;

function ServicoForkExiste(): Boolean;
var
  Codigo: Integer;
begin
  Result := Exec(ExpandConstant('{sys}\sc.exe'),
    'query VirtuxDesk', '', SW_HIDE, ewWaitUntilTerminated,
    Codigo) and (Codigo = 0);
end;

{ Servico legado do nome antigo (build anterior ao rebrand):
  quem rodou o build antigo tem o servico "RustDesk"
  registrado no SCM, apontando pro executavel antigo. Sem
  remover, ele fica orfao depois da instalacao do Virtux
  Desk. Espelho de ServicoForkExiste, trocando so o nome
  consultado; a remocao em si acontece em
  PararServicoEAppAntesDeCopiar, na mesma elevacao que ja
  para o servico atual. }

function ServicoLegadoExiste(): Boolean;
var
  Codigo: Integer;
begin
  Result := Exec(ExpandConstant('{sys}\sc.exe'),
    'query RustDesk', '', SW_HIDE, ewWaitUntilTerminated,
    Codigo) and (Codigo = 0);
end;

{ Desinstalacao autossuficiente (correcao de 22/12/2026):
  o desenho anterior chamava o executavel do app
  (virtuxdesk.exe --uninstall-service) com espera SEM limite
  dentro do usUninstall. Esse caminho (a) mira o caminho e o
  nome de instalacao que o nucleo derivava - que nao eram os
  desta instalacao, (b) pode bloquear por dentro (handoff
  elevado e atualizacao de dispositivos confiaveis por rede
  no nucleo) e prendia a desinstalacao inteira, e (c) nao
  fechava o app aberto: com o app rodando, o desinstalador
  apagava os arquivos por baixo da janela aberta, que ficava
  branca na tela, e travava no arquivo em uso. Agora quem
  para e remove o servico e o proprio desinstalador, com
  comandos do Windows que voltam na hora, e o app e fechado
  ANTES de qualquer arquivo sair. }

procedure PararAppInstalado();
var
  Codigo: Integer;
begin
  { Fecha a janela e a bandeja DESTE aparelho (processos do
    usuario). O processo do servico roda como SYSTEM e nao
    cai aqui: quem para ele e o sc stop da limpeza elevada. }
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM {#AppExe}',
    '', SW_HIDE, ewWaitUntilTerminated, Codigo);
end;

procedure LimpezaElevadaDesinstalacao();
var
  Codigo: Integer;
  Cmd: String;
begin
  { UMA elevacao so (um prompt UAC) com comandos que voltam
    na hora: para e remove o servico, apaga a regra de
    firewall "Virtux Desk" e o registro do local de
    instalacao. Nada aqui chama o executavel do app. Se a
    elevacao for recusada ou falhar, a desinstalacao
    CONTINUA e termina mesmo assim - o que ficar pra tras
    esta documentado no LEIA-ME.md desta pasta. }
  { O cmd roda pelo 'sysnative' (64 bits) pra alcancar a
    vista nativa do registro; e os DOIS InstallState saem:
    o nativo (instalacoes novas) e o do Wow6432Node
    (instalacoes feitas pela versao anterior deste Setup,
    cuja escrita era redirecionada - ver RegExeNativo). }
  Cmd := '/c sc stop VirtuxDesk & sc delete VirtuxDesk' +
    ' & netsh advfirewall firewall delete rule name="Virtux Desk"' +
    ' & netsh advfirewall firewall delete rule name="VirtuxDesk Service"' +
    ' & reg delete "HKLM\Software\VirtuxDesk\InstallState" /f' +
    ' & reg delete "HKLM\Software\Wow6432Node\VirtuxDesk\InstallState" /f';
  if not ShellExec('runas', ExpandConstant('{sysnative}\cmd.exe'), Cmd,
    '', SW_HIDE, ewWaitUntilTerminated, Codigo) then
    Log('Virtux Desk: a limpeza elevada da desinstalacao nao executou (elevacao recusada ou falhou). Servico, regra de firewall e registro de instalacao podem precisar de remocao manual - ver instalador\LEIA-ME.md.');
end;

{ Endurecimento (lote 23/12/2026, item 8): ANTES de copiar os
  arquivos (ssInstall), parar o servico e encerrar os processos
  do app. Sem isso, a instalacao por cima da anterior travava
  no "DeleteFile falhou, codigo 5" quando uma DLL (ex.:
  desktop_drop_plugin.dll) estava presa pelo processo antigo
  rodando - aconteceu de verdade em 23/12/2026 e a saida foi
  fechar o processo na mao no Gerenciador de Tarefas.
  Ordem: (1) taskkill nos processos do usuario (o instalador
  roda como o proprio usuario, nao precisa elevar); (2) o
  servico roda como SYSTEM, entao a parada dele pede UMA
  elevacao (sc stop despacha, net stop ESPERA a parada
  concluir) - e so quando o servico existe (sc query nao pede
  elevacao), pra instalacao nova nao ganhar um prompt a toa;
  (3) segunda passada do taskkill, pro processo que o servico
  possa ter reaberto durante a parada; (4) na MESMA elevacao
  do item (2), se existir o servico legado "RustDesk" (build
  anterior ao rebrand), ele e parado, removido do SCM e a
  regra de firewall dele e apagada - sem isso ele fica orfao
  apontando pro executavel antigo. Nada aqui trava a
  instalacao: comando que volta com erro e ignorado. }

procedure PararServicoEAppAntesDeCopiar();
var
  Codigo: Integer;
  Cmd: String;
  LegadoExiste: Boolean;
begin
  PararAppInstalado();
  ServicoExistiaAntesDaCopia := ServicoForkExiste();
  LegadoExiste := ServicoLegadoExiste();
  Cmd := '';
  if ServicoExistiaAntesDaCopia then
    Cmd := 'sc stop VirtuxDesk & net stop VirtuxDesk';
  if LegadoExiste then
  begin
    { Faxina do servico legado "RustDesk": para, remove do
      SCM e apaga a regra de firewall que o build antigo
      criava ("RustDesk Service", nome derivado do APP_NAME
      antigo no script pos-instalacao do nucleo). Tudo na
      MESMA elevacao da parada do servico atual - um prompt
      UAC so. }
    if Cmd <> '' then
      Cmd := Cmd + ' & ';
    Cmd := Cmd + 'sc stop RustDesk & net stop RustDesk' +
      ' & sc delete RustDesk' +
      ' & netsh advfirewall firewall delete rule name="RustDesk Service"';
  end;
  if Cmd <> '' then
  begin
    Cmd := '/c ' + Cmd;
    if not ShellExec('runas', ExpandConstant('{sysnative}\cmd.exe'),
      Cmd, '', SW_HIDE, ewWaitUntilTerminated, Codigo) then
      Log('Virtux Desk: nao foi possivel parar o servico antes de copiar os arquivos (elevacao recusada ou falhou). Se alguma DLL estiver presa, o Inno pode pedir pra fechar o aplicativo.');
  end;
  PararAppInstalado();
end;

{ Religamento do servico que a parada pre-copia derrubou:
  usado quando a opcao de instalar o servico esta desmarcada
  numa instalacao por cima (o fluxo normal, com a opcao
  marcada, ja reinstala e sobe o servico pelo
  --install-service). UMA elevacao, comando que volta na
  hora; se falhar, fica o log. }

procedure ReligarServicoParado();
var
  Codigo: Integer;
begin
  if not ShellExec('runas', ExpandConstant('{sysnative}\cmd.exe'),
    '/c sc start VirtuxDesk', '', SW_HIDE, ewWaitUntilTerminated,
    Codigo) then
    Log('Virtux Desk: o servico existia antes da atualizacao e foi parado pra copia, mas nao religou (elevacao recusada ou falhou). Ele volta sozinho na proxima reinicializacao do Windows (inicio automatico), ou abra o Virtux Desk e instale o servico pela tela inicial.');
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssInstall then
    PararServicoEAppAntesDeCopiar();
  if CurStep = ssPostInstall then
  begin
    if not RegistrarLocalInstalacao() then
    begin
      Log('Virtux Desk: NAO foi possivel registrar o local de instalacao em HKLM\Software\VirtuxDesk\InstallState\VirtuxDesk. Sem esse registro o nucleo nao reconhece a instalacao e o app pode pedir pra instalar de novo ao abrir.');
      if not WizardSilent then
        MsgBox('O Virtux Desk foi instalado, mas nao foi possivel registrar o local de instalacao no Windows.' + #13#10#13#10 +
          'Sem esse registro, o aplicativo pode pedir pra instalar de novo quando abrir, mesmo ja estando instalado.' + #13#10#13#10 +
          'Pra corrigir, reinstale e aceite o pedido de elevacao (UAC) deste passo.',
          mbInformation, MB_OK);
    end
    else
      Log('Virtux Desk: local de instalacao registrado em HKLM\Software\VirtuxDesk\InstallState\VirtuxDesk (InstallLocation).');
    if not CriarRegraFirewall() then
    begin
      Log('Virtux Desk: NAO foi possivel criar a regra de firewall "Virtux Desk". A descoberta de aparelhos (UDP 21119) e a sessao (TCP 21118) podem ficar bloqueadas pelo Firewall do Windows ate a regra existir.');
      if not WizardSilent then
        MsgBox('O Virtux Desk foi instalado, mas nao foi possivel criar a regra do Firewall do Windows pro programa.' + #13#10#13#10 +
          'Sem essa regra, outro computador pode nao encontrar este aparelho na rede local (a conexao por ID depende da porta UDP 21119, e a sessao da TCP 21118).' + #13#10#13#10 +
          'Se o Windows mostrar um aviso de firewall na primeira vez que o aparelho ficar disponivel, aceite o acesso. Pra criar a regra depois, reinstale e aceite o pedido de elevacao (UAC) deste passo.',
          mbInformation, MB_OK);
    end
    else
      Log('Virtux Desk: regra de firewall "Virtux Desk" criada (UDP 21119 + TCP 21118 liberadas pro executavel do app).');
    if OpcaoServico then
    begin
      { Roda a tentativa e CONFERE o resultado no SCM: o
        codigo de saida do --install-service nao distingue
        sucesso de falha (ver ServicoForkExiste). }
      InstalarServicoFork();
      if not ServicoForkExiste() then
      begin
        Log('Virtux Desk: o servico do Windows NAO existe depois do --install-service do motor (confirmado por sc query). O aparelho so recebe conexoes com o aplicativo aberto.');
        if not WizardSilent then
          MsgBox('O Virtux Desk foi instalado, mas nao foi possivel instalar o servico do Windows.' + #13#10#13#10 +
            'Sem o servico, este aparelho nao fica disponivel antes do login: ele so recebe conexoes quando o aplicativo esta aberto.' + #13#10#13#10 +
            'Pra instalar o servico depois, abra o Virtux Desk e use a opcao de instalar o servico na tela inicial, ou reinstale e aceite o pedido de elevacao (UAC) quando ele aparecer.',
            mbInformation, MB_OK);
      end
      else
        Log('Virtux Desk: servico do Windows instalado pelo mecanismo do motor (--install-service) e confirmado por sc query.');
    end
    else if ServicoExistiaAntesDaCopia then
    begin
      { A opcao esta desmarcada, mas o servico EXISTIA e foi
        parado pela etapa pre-copia: religa pra atualizacao
        nao deixar o aparelho sem servico. }
      ReligarServicoParado();
      Log('Virtux Desk: servico do Windows ja existia e foi religado apos a copia (opcao de instalar desmarcada nesta instalacao).');
    end
    else
      Log('Virtux Desk: servico do Windows NAO instalado (opcao desmarcada pelo usuario na etapa de opcoes).');
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then
  begin
    { Ordem importa: fecha o app primeiro (nada de janela
      aberta perdendo os arquivos no meio), depois a limpeza
      elevada (servico, firewall, registro) e so entao o
      Inno remove os arquivos. }
    PararAppInstalado();
    LimpezaElevadaDesinstalacao();
  end;
end;

{ ===== Etapa 2 customizada: local e opcoes (spec) =====
  A pagina substitui tres paginas do Inno (pasta, tarefas e
  "Pronto para instalar") por uma so, como na spec: pasta
  com Procurar, espaco calculado na hora, as duas opcoes
  explicadas e a revisao das escolhas ao vivo. A pasta
  escolhida e gravada no DirEdit da pagina de pasta (que
  fica fora da tela): e dele que sai o 'app' da instalacao,
  o mesmo mecanismo de sempre. }

function QuerAtalhoDesktop: Boolean;
begin
  Result := OpcaoAtalho;
end;

function TamanhoNecessarioMB: Integer;
begin
  Result := StrToInt('{#TamanhoPacoteMB}');
end;

function FormatarTamanho(Bytes: Int64): String;
var
  MB: Int64;
begin
  MB := Bytes div 1048576;
  if MB >= 10240 then
    Result := IntToStr(MB div 1024) + ' GB'
  else
    Result := IntToStr(MB) + ' MB';
end;

procedure AtualizarEspaco;
var
  Livre, Total: Int64;
  Raiz: String;
begin
  Raiz := AddBackslash(ExtractFileDrive(EditPasta.Text));
  if (Raiz <> '') and GetSpaceOnDisk64(Raiz, Livre, Total) then
    LblEspaco.Caption := 'Espaco necessario: cerca de ' +
      IntToStr(TamanhoNecessarioMB) + ' MB - Espaco livre neste disco: ' +
      FormatarTamanho(Livre)
  else
    LblEspaco.Caption := 'Espaco necessario: cerca de ' +
      IntToStr(TamanhoNecessarioMB) + ' MB';
end;

procedure AtualizarRevisao;
begin
  LblRevPasta.Caption := 'Pasta: ' + EditPasta.Text;
  if CheckAtalho.Checked then
    LblRevAtalho.Caption := 'Atalho na area de trabalho: sim'
  else
    LblRevAtalho.Caption := 'Atalho na area de trabalho: nao';
  if CheckServico.Checked then
    LblRevServico.Caption := 'Servico do Windows: sim - o aparelho fica disponivel assim que o computador liga'
  else
    LblRevServico.Caption := 'Servico do Windows: nao - conexoes so com o aplicativo aberto';
end;

procedure EditPastaChange(Sender: TObject);
begin
  AtualizarEspaco;
  AtualizarRevisao;
end;

procedure OpcaoClick(Sender: TObject);
begin
  AtualizarRevisao;
end;

procedure BtnProcurarClick(Sender: TObject);
var
  Pasta: String;
begin
  Pasta := EditPasta.Text;
  if BrowseForFolder('Selecione a pasta de instalacao do Virtux Desk', Pasta, True) then
  begin
    EditPasta.Text := Pasta;
    AtualizarEspaco;
    AtualizarRevisao;
  end;
end;

function LerOpcaoLembrada(const Nome: String; Padrao: Boolean): Boolean;
var
  Valor: String;
begin
  { Memoria das opcoes entre instalacoes (o papel que o
    checkedonce das tarefas fazia): fica no registro do
    proprio usuario, na chave do Setup, e o desinstalador
    nao apaga - reinstalar lembra a ultima escolha. }
  Result := Padrao;
  if RegQueryStringValue(HKCU, ChaveOpcoesSetup, Nome, Valor) then
    Result := Valor = '1';
end;

procedure GravarOpcoesLembradas;
begin
  if OpcaoAtalho then
    RegWriteStringValue(HKCU, ChaveOpcoesSetup, 'AtalhoDesktop', '1')
  else
    RegWriteStringValue(HKCU, ChaveOpcoesSetup, 'AtalhoDesktop', '0');
  if OpcaoServico then
    RegWriteStringValue(HKCU, ChaveOpcoesSetup, 'ServicoWindows', '1')
  else
    RegWriteStringValue(HKCU, ChaveOpcoesSetup, 'ServicoWindows', '0');
end;

procedure InitializeWizard;
var
  Largura: Integer;
  LblPasta: TLabel;
  BtnProcurar: TNewButton;
  LblAtalhoDesc: TLabel;
  LblServicoDesc: TLabel;
  LblRevTitulo: TLabel;
begin
  CaptionBotaoAvancar := WizardForm.NextButton.Caption;
  OpcaoAtalho := LerOpcaoLembrada('AtalhoDesktop', True);
  OpcaoServico := LerOpcaoLembrada('ServicoWindows', True);

  { Janela no tamanho da spec: 760x560 (na escala atual da
    tela). O WizardSizePercent cuida do desinstalador, que
    nao passa por este codigo. }
  WizardForm.Width := ScaleX(760);
  WizardForm.Height := ScaleY(560);

  PaginaOpcoes := CreateCustomPage(wpWelcome, 'Local e opcoes',
    'Etapa 2 de 4 - Pasta, atalho e inicio');
  Largura := PaginaOpcoes.Surface.Width;
  if Largura < ScaleX(400) then
    Largura := ScaleX(660);

  LblPasta := TLabel.Create(PaginaOpcoes);
  LblPasta.Parent := PaginaOpcoes.Surface;
  LblPasta.Caption := 'Pasta de instalacao';
  LblPasta.Font.Style := [fsBold];

  EditPasta := TNewEdit.Create(PaginaOpcoes);
  EditPasta.Parent := PaginaOpcoes.Surface;
  EditPasta.Left := 0;
  EditPasta.Top := ScaleY(20);
  EditPasta.Width := Largura - ScaleX(108);
  EditPasta.Text := WizardForm.DirEdit.Text;
  EditPasta.OnChange := @EditPastaChange;

  BtnProcurar := TNewButton.Create(PaginaOpcoes);
  BtnProcurar.Parent := PaginaOpcoes.Surface;
  BtnProcurar.Left := EditPasta.Width + ScaleX(8);
  BtnProcurar.Top := ScaleY(20);
  BtnProcurar.Width := ScaleX(100);
  BtnProcurar.Height := ScaleY(23);
  BtnProcurar.Caption := 'Procurar...';
  BtnProcurar.OnClick := @BtnProcurarClick;

  LblEspaco := TLabel.Create(PaginaOpcoes);
  LblEspaco.Parent := PaginaOpcoes.Surface;
  LblEspaco.Top := ScaleY(52);
  LblEspaco.Width := Largura;
  LblEspaco.Font.Color := CorCinzaTexto;

  CheckAtalho := TNewCheckBox.Create(PaginaOpcoes);
  CheckAtalho.Parent := PaginaOpcoes.Surface;
  CheckAtalho.Top := ScaleY(86);
  CheckAtalho.Width := Largura;
  CheckAtalho.Caption := 'Atalho na area de trabalho';
  CheckAtalho.Font.Style := [fsBold];
  CheckAtalho.Checked := OpcaoAtalho;
  CheckAtalho.OnClick := @OpcaoClick;

  LblAtalhoDesc := TLabel.Create(PaginaOpcoes);
  LblAtalhoDesc.Parent := PaginaOpcoes.Surface;
  LblAtalhoDesc.Left := ScaleX(21);
  LblAtalhoDesc.Top := ScaleY(106);
  LblAtalhoDesc.Width := Largura - ScaleX(21);
  LblAtalhoDesc.Height := ScaleY(28);
  LblAtalhoDesc.AutoSize := False;
  LblAtalhoDesc.WordWrap := True;
  LblAtalhoDesc.Font.Color := CorCinzaTexto;
  LblAtalhoDesc.Caption := 'Um icone do Virtux Desk na sua tela inicial, para abrir com dois cliques.';

  CheckServico := TNewCheckBox.Create(PaginaOpcoes);
  CheckServico.Parent := PaginaOpcoes.Surface;
  CheckServico.Top := ScaleY(144);
  CheckServico.Width := Largura;
  CheckServico.Caption := 'Instalar o servico do Windows';
  CheckServico.Font.Style := [fsBold];
  CheckServico.Checked := OpcaoServico;
  CheckServico.OnClick := @OpcaoClick;

  LblServicoDesc := TLabel.Create(PaginaOpcoes);
  LblServicoDesc.Parent := PaginaOpcoes.Surface;
  LblServicoDesc.Left := ScaleX(21);
  LblServicoDesc.Top := ScaleY(164);
  LblServicoDesc.Width := Largura - ScaleX(21);
  LblServicoDesc.Height := ScaleY(28);
  LblServicoDesc.AutoSize := False;
  LblServicoDesc.WordWrap := True;
  LblServicoDesc.Font.Color := CorCinzaTexto;
  LblServicoDesc.Caption := 'O aparelho fica disponivel pra conexao assim que o computador liga, antes mesmo do login; sem o servico, ele so recebe conexoes com o aplicativo aberto.';

  LblRevTitulo := TLabel.Create(PaginaOpcoes);
  LblRevTitulo.Parent := PaginaOpcoes.Surface;
  LblRevTitulo.Top := ScaleY(208);
  LblRevTitulo.Caption := 'CONFIRA ANTES DE INSTALAR';
  LblRevTitulo.Font.Style := [fsBold];
  LblRevTitulo.Font.Color := CorVerdeMarca;

  LblRevPasta := TLabel.Create(PaginaOpcoes);
  LblRevPasta.Parent := PaginaOpcoes.Surface;
  LblRevPasta.Top := ScaleY(228);
  LblRevPasta.Width := Largura;

  LblRevAtalho := TLabel.Create(PaginaOpcoes);
  LblRevAtalho.Parent := PaginaOpcoes.Surface;
  LblRevAtalho.Top := ScaleY(246);
  LblRevAtalho.Width := Largura;

  LblRevServico := TLabel.Create(PaginaOpcoes);
  LblRevServico.Parent := PaginaOpcoes.Surface;
  LblRevServico.Top := ScaleY(264);
  LblRevServico.Width := Largura;

  AtualizarEspaco;
  AtualizarRevisao;
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  { Fora do fluxo: a pagina de pasta (a etapa 2 customizada
    cuida da pasta e grava no DirEdit) e a de "Pronto para
    instalar" (a revisao da spec e ao vivo, na etapa 2). A
    pagina de tarefas nem existe: a secao [Tasks] saiu. }
  Result := (PageID = wpSelectDir) or (PageID = wpReady);
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var
  Livre, Total: Int64;
  Raiz: String;
begin
  Result := True;
  if CurPageID <> PaginaOpcoes.ID then
    Exit;
  if EditPasta.Text = '' then
  begin
    MsgBox('Escolha a pasta de instalacao do Virtux Desk.', mbError, MB_OK);
    Result := False;
    Exit;
  end;
  if not DirExists(EditPasta.Text) then
  begin
    if MsgBox('A pasta "' + EditPasta.Text + '" ainda nao existe.' + #13#10#13#10 +
      'Criar a pasta e instalar o Virtux Desk nela?',
      mbConfirmation, MB_YESNO) = IDNO then
    begin
      Result := False;
      Exit;
    end;
  end;
  Raiz := AddBackslash(ExtractFileDrive(EditPasta.Text));
  if (Raiz <> '') and GetSpaceOnDisk64(Raiz, Livre, Total) then
  begin
    if (Livre div 1048576) < TamanhoNecessarioMB then
    begin
      MsgBox('Nao ha espaco livre suficiente neste disco pro Virtux Desk.' + #13#10#13#10 +
        'Espaco necessario: cerca de ' + IntToStr(TamanhoNecessarioMB) + ' MB. ' +
        'Espaco livre: ' + FormatarTamanho(Livre) + '.' + #13#10#13#10 +
        'Libere espaco ou escolha outra pasta.', mbError, MB_OK);
      Result := False;
      Exit;
    end;
  end;
  WizardForm.DirEdit.Text := EditPasta.Text;
  OpcaoAtalho := CheckAtalho.Checked;
  OpcaoServico := CheckServico.Checked;
  GravarOpcoesLembradas;
  WizardForm.NextButton.Caption := CaptionBotaoAvancar;
end;

function BackButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if CurPageID = PaginaOpcoes.ID then
    WizardForm.NextButton.Caption := CaptionBotaoAvancar;
end;

procedure CurPageChanged(CurPageID: Integer);
var
  Resumo: String;
begin
  if CurPageID = PaginaOpcoes.ID then
  begin
    { Na etapa 2 o Avancar vira Instalar, como na spec: a
      revisao esta na propria pagina. }
    WizardForm.NextButton.Caption := 'Instalar';
    AtualizarEspaco;
    AtualizarRevisao;
  end;
  if CurPageID = wpFinished then
  begin
    { Conclusao da spec com os dados reais desta instalacao:
      pasta, atalho e o estado de verdade do servico
      (conferido no SCM, nao presumido). }
    Resumo := 'Instalado em ' + ExpandConstant('{app}') + '.';
    if OpcaoAtalho then
      Resumo := Resumo + #13#10 + 'Atalho criado na area de trabalho.'
    else
      Resumo := Resumo + #13#10 + 'Sem atalho na area de trabalho (da pra abrir pelo menu Iniciar).';
    if OpcaoServico then
    begin
      if ServicoForkExiste() then
        Resumo := Resumo + #13#10 + 'Servico do Windows instalado: o aparelho fica disponivel assim que o computador liga.'
      else
        Resumo := Resumo + #13#10 + 'Servico do Windows nao instalado: o aparelho so recebe conexoes com o aplicativo aberto.';
    end
    else
      Resumo := Resumo + #13#10 + 'Servico do Windows nao instalado (opcao desmarcada): o aparelho so recebe conexoes com o aplicativo aberto.';
    WizardForm.FinishedLabel.Caption :=
      'O Virtux Desk esta pronto neste computador. Quando o suporte pedir, abra o programa e informe o ID que aparece na tela inicial.'
      + #13#10#13#10 + Resumo;
  end;
end;
