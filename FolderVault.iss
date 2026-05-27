; ============================================================================
;  FolderVault installer script (Inno Setup 6)
;
;  Build with Inno Setup Compiler (ISCC.exe) or by opening this file in the
;  Inno Setup IDE and pressing F9. The output installer will land in dist\.
;
;  What this installer does:
;    - Asks for admin elevation (UAC prompt).
;    - Installs FolderVault.exe into  C:\Program Files\FolderVault\
;      (a Windows-protected location; standard users cannot delete files
;      there without admin rights).
;    - Creates a Start Menu shortcut and an optional desktop shortcut.
;    - Registers an entry in "Apps & Features" so uninstall is also
;      admin-only.
; ============================================================================

#define MyAppName        "FolderVault"
#define MyAppVersion     "1.0.0"
#define MyAppPublisher   "FolderVault"
#define MyAppExeName     "FolderVault.exe"

[Setup]
AppId={{B7C9F3F8-2E5C-4F3A-9D1B-1A2B3C4D5E6F}}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=dist
OutputBaseFilename=FolderVault-Setup-{#MyAppVersion}
Compression=lzma2/ultra
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayName={#MyAppName}
UninstallDisplayIcon={app}\{#MyAppExeName}
MinVersion=10.0

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: unchecked

[Files]
Source: "dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}";        Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{commondesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch {#MyAppName}"; Flags: nowait postinstall skipifsilent
