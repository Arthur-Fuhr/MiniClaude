; Instalador do MiniClaude (por usuário, sem admin)
#ifndef AppVersion  ; o build.ps1 passa a do arquivo VERSION
#define AppVersion "0.0.0"
#endif

[Setup]
AppId={{6E1C2B47-5A4D-4D7B-9E51-3F0B8A2C9D11}
AppName=MiniClaude
AppVersion={#AppVersion}
AppPublisher=MiniClaude
DefaultDirName={localappdata}\Programs\MiniClaude
DefaultGroupName=MiniClaude
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=Output
OutputBaseFilename=MiniClaude-Setup
SetupIconFile=miniclaude.ico
UninstallDisplayIcon={app}\MiniClaude.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=force

[Languages]
Name: "pt"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
; Apps opcionais (plugins): já vêm no MiniClaude; marcados aqui são instalados agora.
; Depois dá pra instalar/remover pela bandeja: Apps…
Name: "cs2"; Description: "App CS2 (Counter-Strike 2): cronômetro da bomba, vida e dinheiro. Coloca o arquivo da integração oficial da Valve dentro do jogo."; GroupDescription: "Apps opcionais:"; Flags: unchecked
Name: "music"; Description: "App Música: mostra a música do Spotify e pausa / pula / volta pelo botão."; GroupDescription: "Apps opcionais:"

[Files]
Source: "dist\MiniClaude\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\MiniClaude"; Filename: "{app}\MiniClaude.exe"

[Run]
Filename: "{app}\MiniClaude.exe"; Parameters: "install"; StatusMsg: "Ligando os avisos do Claude Code..."; Flags: runhidden waituntilterminated
Filename: "{app}\MiniClaude.exe"; Parameters: "plugin install cs2"; StatusMsg: "Instalando o app CS2 no jogo..."; Tasks: cs2; Flags: runhidden waituntilterminated
Filename: "{app}\MiniClaude.exe"; Parameters: "plugin install music"; StatusMsg: "Ligando o app Música..."; Tasks: music; Flags: runhidden waituntilterminated
Filename: "{app}\MiniClaude.exe"; Description: "Abrir o MiniClaude agora"; Flags: nowait postinstall

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/IM MiniClaude.exe /F"; Flags: runhidden; RunOnceId: "KillApp"
Filename: "{app}\MiniClaude.exe"; Parameters: "uninstall"; Flags: runhidden waituntilterminated; RunOnceId: "Uninstall"

[Code]
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
begin
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/IM MiniClaude.exe /F', '', SW_HIDE, ewWaitUntilTerminated, Code);
  Result := '';
end;
