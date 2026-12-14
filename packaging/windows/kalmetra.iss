; Builds the Windows installer from dist\Kalmetra: iscc /DAppVersion=1.0.0 packaging\windows\kalmetra.iss
#ifndef AppVersion
  #error Pass the version: /DAppVersion=x.y.z
#endif
#if AppVersion == ""
  #error The version is empty: /DAppVersion=x.y.z
#endif

[Setup]
AppId={{6F1D0C5B-3E7A-4C2B-9B8E-5A4D2C1F7E30}
AppName=Kalmetra
AppVersion={#AppVersion}
AppVerName=Kalmetra {#AppVersion}
AppPublisher=Nori Silva
AppPublisherURL=https://github.com/norisilva/kalmetra
AppSupportURL=https://github.com/norisilva/kalmetra/issues
AppUpdatesURL=https://github.com/norisilva/kalmetra/releases
VersionInfoVersion={#AppVersion}
; Per user, no administrator rights: recordings stay in the user's own app data.
PrivilegesRequired=lowest
DefaultDirName={localappdata}\Programs\Kalmetra
DisableProgramGroupPage=yes
DisableDirPage=auto
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
LicenseFile=..\..\LICENSE
OutputDir=..\..\dist
OutputBaseFilename=Kalmetra-Setup-{#AppVersion}
UninstallDisplayIcon={app}\Kalmetra.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "ptBR"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[InstallDelete]
; A new version replaces the bundled Python and libraries whole, so no file of the old one is left behind.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\..\dist\Kalmetra\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Kalmetra"; Filename: "{app}\Kalmetra.exe"
Name: "{autodesktop}\Kalmetra"; Filename: "{app}\Kalmetra.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Kalmetra.exe"; Description: "{cm:LaunchProgram,Kalmetra}"; Flags: nowait postinstall skipifsilent
