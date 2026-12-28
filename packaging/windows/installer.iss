; Inno Setup script: the installer of 5Dx Editor for Windows (64 bit).
;
;   1. build the programs:  pyinstaller --noconfirm --clean packaging\windows\5dx-editor.spec
;   2. build the installer: iscc /DAppVersion=6.0.0 packaging\windows\installer.iss
;      -> dist\5Dx-Editor-6.0.0-windows-x64-setup.exe
;
; It installs for the current user by default (no administrator rights needed) or for everybody.
; Written on Linux; NOT compiled or run by its author (docs/WINDOWS.md).

#define AppName "5Dx Editor"
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#ifndef SourceDir
  #define SourceDir "..\..\dist\5Dx-Editor"
#endif

[Setup]
AppId={{FCE962F2-E8CE-4AC0-986D-B3ADC00BF69C}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=5Dx
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
LicenseFile=..\..\LICENSE
OutputDir=..\..\dist
OutputBaseFilename=5Dx-Editor-{#AppVersion}-windows-x64-setup
SetupIconFile=5dx-editor.ico
UninstallDisplayIcon={app}\{#AppName}.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ChangesEnvironment=yes
ChangesAssociations=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "addtopath"; Description: "Make the '5dx' command known in every command prompt (adds the folder to PATH)"; Flags: unchecked
Name: "associate"; Description: "Open projects (.5dx), motion files (.motion) and recorded sessions (.5dlive) with {#AppName}"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppName}.exe"
Name: "{group}\5dx command line"; Filename: "{cmd}"; Parameters: "/K ""set ""PATH={app};%PATH%"" && 5dx --help"""; WorkingDir: "{userdocs}"; Comment: "A command prompt in which '5dx' works"
Name: "{group}\Documents"; Filename: "{app}\_internal\docs"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppName}.exe"; Tasks: desktopicon

[Registry]
Root: HKA; Subkey: "{code:EnvironmentKey}"; ValueType: expandsz; ValueName: "Path"; ValueData: "{olddata};{app}"; Tasks: addtopath; Check: NotOnPath
Root: HKA; Subkey: "Software\Classes\.5dx"; ValueType: string; ValueName: ""; ValueData: "FiveDxEditor.Project"; Flags: uninsdeletevalue; Tasks: associate
Root: HKA; Subkey: "Software\Classes\.motion"; ValueType: string; ValueName: ""; ValueData: "FiveDxEditor.Project"; Flags: uninsdeletevalue; Tasks: associate
Root: HKA; Subkey: "Software\Classes\.5dlive"; ValueType: string; ValueName: ""; ValueData: "FiveDxEditor.Project"; Flags: uninsdeletevalue; Tasks: associate
Root: HKA; Subkey: "Software\Classes\FiveDxEditor.Project"; ValueType: string; ValueName: ""; ValueData: "{#AppName} file"; Flags: uninsdeletekey; Tasks: associate
Root: HKA; Subkey: "Software\Classes\FiveDxEditor.Project\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\{#AppName}.exe,0"; Tasks: associate
Root: HKA; Subkey: "Software\Classes\FiveDxEditor.Project\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppName}.exe"" ""%1"""; Tasks: associate

[Run]
Filename: "{app}\{#AppName}.exe"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[Code]
function EnvironmentKey(Param: String): String;
begin
  if IsAdminInstallMode then
    Result := 'SYSTEM\CurrentControlSet\Control\Session Manager\Environment'
  else
    Result := 'Environment';
end;

function NotOnPath(): Boolean;
var
  Current: String;
  Root: Integer;
begin
  if IsAdminInstallMode then
    Root := HKEY_LOCAL_MACHINE
  else
    Root := HKEY_CURRENT_USER;
  if not RegQueryStringValue(Root, EnvironmentKey(''), 'Path', Current) then
  begin
    Result := True;
    exit;
  end;
  Result := Pos(';' + Uppercase(ExpandConstant('{app}')) + ';', ';' + Uppercase(Current) + ';') = 0;
end;
