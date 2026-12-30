#define AppName "Native Home Use"
#define AppVersion "1.0.7"
#define AppPublisher "Native Home Use"
#define AppExeName "NativeHomeUse.exe"

[Setup]
AppId={{B57841F1-2E61-4E7E-9B4F-9B6AAAC527C1}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={autopf}\Native Home Use
DefaultGroupName={#AppName}
UninstallDisplayIcon={app}\{#AppExeName}
OutputDir=..\dist\installer
OutputBaseFilename=NativeHomeUse-Setup-{#AppVersion}
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
WizardStyle=modern
Compression=lzma2
SolidCompression=yes
CloseApplications=yes
RestartApplications=no

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: unchecked

[Files]
Source: "..\dist\NativeHomeUse\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\LICENSE"; DestDir: "{app}\licenses"; DestName: "LICENSE-MIT.txt"; Flags: ignoreversion
Source: "..\THIRD_PARTY_NOTICES.md"; DestDir: "{app}\licenses"; Flags: ignoreversion
Source: "..\licenses\LGPL-3.0.txt"; DestDir: "{app}\licenses"; Flags: ignoreversion
Source: "..\app\LICENSE-tinyasr.txt"; DestDir: "{app}\licenses"; DestName: "TinyASR-LICENSE.txt"; Flags: ignoreversion
Source: "..\licenses\LGPL-SOURCE-OFFER.md"; DestDir: "{app}\licenses"; Flags: ignoreversion

[Icons]
Name: "{group}\Native Home Use"; Filename: "{app}\{#AppExeName}"
Name: "{autodesktop}\Native Home Use"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExeName}"; Description: "Launch Native Home Use"; Flags: nowait postinstall skipifsilent
