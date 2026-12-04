; Inno Setup script for the Windows installer: NumberGoUp-<version>-setup.exe.
;
; tools/build_desktop.py runs it after PyInstaller, passing the version and folders:
;
;     iscc /DAppVersion=0.3.0 /DSourceDir=dist\NumberGoUp /DOutputDir=dist numbergoup.iss
;
; It installs for the current user only (no admin rights) into
; %LOCALAPPDATA%\Programs\Number Go Up. Profiles live in %APPDATA%\NumberGoUp, which
; uninstalling leaves alone.

#ifndef AppVersion
  #error Pass /DAppVersion=x.y.z
#endif
#ifndef SourceDir
  #error Pass /DSourceDir=<the PyInstaller folder>
#endif
#ifndef OutputDir
  #define OutputDir "."
#endif

#define AppName "Number Go Up"
#define AppExe "NumberGoUp.exe"

[Setup]
; The AppId identifies the app across versions, so an update replaces the old one.
; Never change it.
AppId={{7A19E947-5F36-4A86-AD4F-4C203DD6E0CC}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=AlloWorld Inc
AppPublisherURL=https://github.com/MrJimmmySmitts/number-go-up
AppSupportURL=https://github.com/MrJimmmySmitts/number-go-up/issues
AppUpdatesURL=https://github.com/MrJimmmySmitts/number-go-up/releases
AppCopyright=Copyright (c) 2026 AlloWorld Inc
VersionInfoVersion={#AppVersion}
LicenseFile=..\..\LICENSE
PrivilegesRequired=lowest
DefaultDirName={autopf}\{#AppName}
DisableProgramGroupPage=yes
OutputDir={#OutputDir}
OutputBaseFilename=NumberGoUp-{#AppVersion}-setup
SetupIconFile=..\icons\numbergoup.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[InstallDelete]
; An update replaces the whole program folder, so files an old version had don't linger.
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
; Straight in the Start menu, as Windows 11 apps are, not in a folder of its own.
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"; AppUserModelID: "AlloWorld.NumberGoUp"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon; AppUserModelID: "AlloWorld.NumberGoUp"

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent
