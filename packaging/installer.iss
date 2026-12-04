; Instalador do MiniClaude (por usuário, sem admin)
#define AppVersion "0.2.0"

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

[Files]
Source: "dist\MiniClaude\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\MiniClaude"; Filename: "{app}\MiniClaude.exe"

[Run]
Filename: "{app}\MiniClaude.exe"; Parameters: "install"; StatusMsg: "Ligando os avisos do Claude Code..."; Flags: runhidden waituntilterminated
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
