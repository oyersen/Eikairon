[Setup]
AppName=Eikairon
AppVersion=0.1.0
AppPublisher=Eikairon Studio
DefaultDirName={autopf}\Eikairon
DefaultGroupName=Eikairon
OutputBaseFilename=Eikairon-Setup-0.1.0
Compression=lzma
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\Eikairon\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\start_comfyui.bat"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\.env.example"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Eikairon"; Filename: "{app}\Eikairon.exe"
Name: "{autodesktop}\Eikairon"; Filename: "{app}\Eikairon.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Eikairon.exe"; Description: "{cm:LaunchProgram,Eikairon}"; Flags: nowait postinstall skipifsilent
