; VirtuxDesk Server - instalador (Inno Setup)
; Instala o hbbs (servidor de ID) e o hbbr (servidor de relay) como servicos
; do Windows com a marca Virtux, regras de firewall e atalho de status.
; Os binarios do servidor sao os do projeto rustdesk-server (AGPL-3.0);
; o arquivo LICENCA-AGPL.txt acompanha o pacote.

#define MyAppName "VirtuxDesk Server"
#define MyAppVersion "1.1.16"
#define MyAppPublisher "Virtux Tech"

[Setup]
AppId={{7C4D2E91-5B6A-4F0D-9E2B-3A1C8D5F6E70}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\VirtuxDeskServer
DefaultGroupName=VirtuxDesk Server
DisableProgramGroupPage=yes
OutputBaseFilename=VirtuxDesk-Server-Setup
Compression=lzma2
SolidCompression=yes
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern
UninstallDisplayName={#MyAppName}

[Languages]
Name: "ptbr"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Files]
Source: "pacote\hbbs.exe"; DestDir: "{app}\bin"; Flags: ignoreversion
Source: "pacote\hbbr.exe"; DestDir: "{app}\bin"; Flags: ignoreversion
Source: "pacote\rustdesk-utils.exe"; DestDir: "{app}\bin"; Flags: ignoreversion
Source: "pacote\nssm.exe"; DestDir: "{app}\bin"; Flags: ignoreversion
Source: "Status do Servidor.cmd"; DestDir: "{app}"; Flags: ignoreversion
Source: "status-servidor.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "LEIA-ME.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "LICENCA-AGPL.txt"; DestDir: "{app}"; Flags: ignoreversion

[Dirs]
Name: "{app}\logs"

[Icons]
Name: "{group}\Status do Servidor VirtuxDesk"; Filename: "{app}\Status do Servidor.cmd"
Name: "{group}\Leia-me do Servidor"; Filename: "{app}\LEIA-ME.txt"

[Run]
; Regras de firewall: hbbs 21115/TCP, 21116/TCP+UDP, 21118/TCP; hbbr 21117/TCP, 21119/TCP
Filename: "netsh"; Parameters: "advfirewall firewall add rule name=""VirtuxDesk Server ID (21115-21116)"" dir=in action=allow protocol=TCP localport=21115,21116 program=""{app}\bin\hbbs.exe"""; Flags: runhidden waituntilterminated
Filename: "netsh"; Parameters: "advfirewall firewall add rule name=""VirtuxDesk Server ID UDP (21116)"" dir=in action=allow protocol=UDP localport=21116 program=""{app}\bin\hbbs.exe"""; Flags: runhidden waituntilterminated
Filename: "netsh"; Parameters: "advfirewall firewall add rule name=""VirtuxDesk Server WebSocket (21118)"" dir=in action=allow protocol=TCP localport=21118 program=""{app}\bin\hbbs.exe"""; Flags: runhidden waituntilterminated
Filename: "netsh"; Parameters: "advfirewall firewall add rule name=""VirtuxDesk Server Relay (21117)"" dir=in action=allow protocol=TCP localport=21117 program=""{app}\bin\hbbr.exe"""; Flags: runhidden waituntilterminated
Filename: "netsh"; Parameters: "advfirewall firewall add rule name=""VirtuxDesk Server Relay WebSocket (21119)"" dir=in action=allow protocol=TCP localport=21119 program=""{app}\bin\hbbr.exe"""; Flags: runhidden waituntilterminated
; Servicos via NSSM: hbbs (ID) e hbbr (relay), inicio automatico, logs em {app}\logs
Filename: "{app}\bin\nssm.exe"; Parameters: "install VirtuxDeskHBBS ""{app}\bin\hbbs.exe"""; Flags: runhidden waituntilterminated
Filename: "{app}\bin\nssm.exe"; Parameters: "set VirtuxDeskHBBS AppDirectory ""{app}\bin"""; Flags: runhidden waituntilterminated
Filename: "{app}\bin\nssm.exe"; Parameters: "set VirtuxDeskHBBS DisplayName ""VirtuxDesk ID Server"""; Flags: runhidden waituntilterminated
Filename: "{app}\bin\nssm.exe"; Parameters: "set VirtuxDeskHBBS Description ""Servidor de ID do VirtuxDesk (registro e encontro das conexoes)"""; Flags: runhidden waituntilterminated
Filename: "{app}\bin\nssm.exe"; Parameters: "set VirtuxDeskHBBS Start SERVICE_AUTO_START"; Flags: runhidden waituntilterminated
Filename: "{app}\bin\nssm.exe"; Parameters: "set VirtuxDeskHBBS AppStdout ""{app}\logs\hbbs.out.log"""; Flags: runhidden waituntilterminated
Filename: "{app}\bin\nssm.exe"; Parameters: "set VirtuxDeskHBBS AppStderr ""{app}\logs\hbbs.err.log"""; Flags: runhidden waituntilterminated
Filename: "{app}\bin\nssm.exe"; Parameters: "install VirtuxDeskHBBR ""{app}\bin\hbbr.exe"""; Flags: runhidden waituntilterminated
Filename: "{app}\bin\nssm.exe"; Parameters: "set VirtuxDeskHBBR AppDirectory ""{app}\bin"""; Flags: runhidden waituntilterminated
Filename: "{app}\bin\nssm.exe"; Parameters: "set VirtuxDeskHBBR DisplayName ""VirtuxDesk Relay Server"""; Flags: runhidden waituntilterminated
Filename: "{app}\bin\nssm.exe"; Parameters: "set VirtuxDeskHBBR Description ""Servidor de relay do VirtuxDesk (repassa o trafego quando a conexao direta nao e possivel)"""; Flags: runhidden waituntilterminated
Filename: "{app}\bin\nssm.exe"; Parameters: "set VirtuxDeskHBBR Start SERVICE_AUTO_START"; Flags: runhidden waituntilterminated
Filename: "{app}\bin\nssm.exe"; Parameters: "set VirtuxDeskHBBR AppStdout ""{app}\logs\hbbr.out.log"""; Flags: runhidden waituntilterminated
Filename: "{app}\bin\nssm.exe"; Parameters: "set VirtuxDeskHBBR AppStderr ""{app}\logs\hbbr.err.log"""; Flags: runhidden waituntilterminated
Filename: "{app}\bin\nssm.exe"; Parameters: "start VirtuxDeskHBBS"; Flags: runhidden waituntilterminated
Filename: "{app}\bin\nssm.exe"; Parameters: "start VirtuxDeskHBBR"; Flags: runhidden waituntilterminated

[UninstallRun]
Filename: "{app}\bin\nssm.exe"; Parameters: "stop VirtuxDeskHBBS"; Flags: runhidden waituntilterminated; RunOnceId: "StopHBBS"
Filename: "{app}\bin\nssm.exe"; Parameters: "remove VirtuxDeskHBBS confirm"; Flags: runhidden waituntilterminated; RunOnceId: "RemoveHBBS"
Filename: "{app}\bin\nssm.exe"; Parameters: "stop VirtuxDeskHBBR"; Flags: runhidden waituntilterminated; RunOnceId: "StopHBBR"
Filename: "{app}\bin\nssm.exe"; Parameters: "remove VirtuxDeskHBBR confirm"; Flags: runhidden waituntilterminated; RunOnceId: "RemoveHBBR"
Filename: "netsh"; Parameters: "advfirewall firewall delete rule name=""VirtuxDesk Server ID (21115-21116)"""; Flags: runhidden waituntilterminated; RunOnceId: "FwID"
Filename: "netsh"; Parameters: "advfirewall firewall delete rule name=""VirtuxDesk Server ID UDP (21116)"""; Flags: runhidden waituntilterminated; RunOnceId: "FwIDUDP"
Filename: "netsh"; Parameters: "advfirewall firewall delete rule name=""VirtuxDesk Server WebSocket (21118)"""; Flags: runhidden waituntilterminated; RunOnceId: "FwWS"
Filename: "netsh"; Parameters: "advfirewall firewall delete rule name=""VirtuxDesk Server Relay (21117)"""; Flags: runhidden waituntilterminated; RunOnceId: "FwRelay"
Filename: "netsh"; Parameters: "advfirewall firewall delete rule name=""VirtuxDesk Server Relay WebSocket (21119)"""; Flags: runhidden waituntilterminated; RunOnceId: "FwRelayWS"

[UninstallDelete]
Type: filesandordirs; Name: "{app}\logs"
