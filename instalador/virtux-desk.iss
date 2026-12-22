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
; Etapas do assistente (desenho do produto):
; 1. Boas-vindas e resumo do produto (pagina inicial + texto de
;    boas-vindas.txt, exibido antes da escolha do local);
; 2. Local de instalacao e opcoes (pasta + tarefas explicadas);
; 3. Revisao (pagina "Pronto para instalar" do Inno) e
;    instalacao com a descricao da atividade atual;
; 4. Conclusao com acoes claras (abrir o Virtux Desk ou fechar).
; Nome, versao e publicador aparecem sempre no cabecalho do
; assistente e na pagina de conclusao.
;
; Limites do Inno Setup (registrados no DESIGN-APLICADO.md):
; o assistente nao aceita tema de cores proprio (o chrome claro
; e do Inno); a marca entra pelo icone do Setup, pelas imagens
; do assistente preparadas da arte oficial sem distorcer
; (wizard-grande.bmp e wizard-pequena.bmp, nesta pasta) e pelos
; textos. O foco de teclado e a ordem de tabulacao sao os
; nativos do Inno.
; Este instalador NAO e assinado digitalmente: nenhuma tela
; afirma assinatura ou certificacao.

#define AppNome "Virtux Desk"
#define AppVersao "1.5.5"
#define AppEditor "Virtux Tech"
; O executavel do fork mantem o nome rustdesk.exe de proposito
; (ver branding/BRANDING.md): servico, scripts e a DLL do nucleo
; dependem desse nome. Nome de exibicao e outra coisa.
#define AppExe "rustdesk.exe"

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
WizardStyle=modern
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
; (branding/01-icone-app.png, a arte do icone do app) nos
; tamanhos que o Inno espera, com a arte centralizada SEM
; esticar e o fundo completado no petroleo da marca (#012933):
; a grande (164x314) nas paginas de boas-vindas e de conclusao
; e a pequena (55x55) no canto das paginas internas. A geracao
; esta registrada no LEIA-ME.md desta pasta.
WizardImageFile={#SourcePath}wizard-grande.bmp
WizardSmallImageFile={#SourcePath}wizard-pequena.bmp
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppNome}
InfoBeforeFile={#SourcePath}boas-vindas.txt

[Languages]
Name: "ptbr"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
; Cada opcao explica o que faz ANTES de ser ativada, no proprio
; texto da tarefa.
Name: "desktopicon"; Description: "Criar atalho na area de trabalho - abre o Virtux Desk com um clique, sem procurar no menu Iniciar"; GroupDescription: "Atalhos:"; Flags: checkedonce
Name: "servicowindows"; Description: "Instalar o servico do Windows - o Virtux Desk fica disponivel pra conexao assim que o computador liga, antes mesmo do login; sem o servico, ele so recebe conexoes com o aplicativo aberto"; GroupDescription: "Disponibilidade:"; Flags: checkedonce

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
Name: "{autodesktop}\{#AppNome}"; Filename: "{app}\{#AppExe}"; IconFilename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "Abrir o {#AppNome} agora"; Flags: nowait postinstall skipifsilent

[Code]
var
  ResultadoFirewall: Integer;
  ResultadoServico: Integer;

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
  {sys} dele e o SysWOW64 e o reg.exe de la e 32 bits - a
  escrita em HKLM\Software cairia redirecionada pro
  Wow6432Node, onde o nucleo (64 bits) nao le a chave
  principal. {sysnative} alcanca o System32 real a partir
  de um processo 32 bits. Sem o arquivo (Windows 32 bits,
  fora do alvo deste instalador), cai pro {sys}. }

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

{ Desinstalacao autossuficiente (correcao de 22/12/2026):
  o desenho anterior chamava o executavel do app
  (rustdesk.exe --uninstall-service) com espera SEM limite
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
  { O cmd roda pelo {sysnative} (64 bits) pra alcancar a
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

procedure CurStepChanged(CurStep: TSetupStep);
begin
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
    if IsTaskSelected('servicowindows') then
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
