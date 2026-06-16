; ─────────────────────────────────────────────────────────────────────────────
;  QS-Suite Inno Setup Script v2.0
;  Erstellt einen vollständigen Windows-Installer
; ─────────────────────────────────────────────────────────────────────────────

#define AppName      "QS-Suite"
#define AppVersion   "1.0"
#define AppPublisher "WE-MA Werkzeug- u. Maschinenbau GmbH"
#define AppURL       "https://www.we-ma.de"
#define AppExe       "QS-Suite.exe"
#define SourceDir    "C:\QS-Suite\dist\QS-Suite"
#define OutputDir    "C:\QS-Suite\Installer"
#define DataDir      "{commonappdata}\QS-Suite"

[Setup]
AppId={{A1B2C3D4-E5F6-7890-ABCD-EF1234567890}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
AppPublisherURL={#AppURL}
AppSupportURL={#AppURL}
AppUpdatesURL={#AppURL}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
AllowNoIcons=yes
OutputDir={#OutputDir}
OutputBaseFilename=QS-Suite_Setup_v{#AppVersion}
SetupIconFile=
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}

[Languages]
Name: "german"; MessagesFile: "compiler:Languages\German.isl"

[Tasks]
Name: "desktopicon";    Description: "Desktop-Verknüpfung erstellen"; GroupDescription: "Zusätzliche Symbole:"
Name: "startmenuicon";  Description: "Startmenü-Eintrag erstellen";   GroupDescription: "Zusätzliche Symbole:"; Flags: checked

[Files]
; Gesamtes dist-Verzeichnis
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

; EMPB-Vorlage in Programm-Verzeichnis
Source: "C:\QS-Suite\EMPB_Vorlage.docx"; DestDir: "{app}"; Flags: ignoreversion

[Dirs]
; Datenbank-Verzeichnis mit Schreibrechten für alle Nutzer
Name: "{#DataDir}\datenbank"; Permissions: users-full

[Icons]
Name: "{group}\{#AppName}";          Filename: "{app}\{#AppExe}"; Tasks: startmenuicon
Name: "{group}\{#AppName} deinstallieren"; Filename: "{uninstallexe}";      Tasks: startmenuicon
Name: "{commondesktop}\{#AppName}";  Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "QS-Suite jetzt starten"; Flags: nowait postinstall skipifsilent

[Registry]
; DB-Pfad in Registry speichern damit die App ihn findet
Root: HKLM; Subkey: "Software\QS-Suite"; ValueType: string; ValueName: "DataPath"; ValueData: "{#DataDir}"; Flags: uninsdeletekey

[UninstallDelete]
Type: filesandordirs; Name: "{app}"

[Code]
procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then begin
    // Datenbank-Ordner sicherstellen
    ForceDirectories(ExpandConstant('{commonappdata}\QS-Suite\datenbank'));
  end;
end;
