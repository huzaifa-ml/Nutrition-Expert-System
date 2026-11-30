#define AppName "Nutrition Expert System"
#define AppExeX64 "NutritionExpertSystem-Windows-x64.exe"
#define AppExeArm64 "NutritionExpertSystem-Windows-ARM64.exe"

[Setup]
AppId={{7A512C4E-8DAF-4CF2-95A2-8E67C0B091D3}
AppName={#AppName}
AppVersion=1.0
AppPublisher=Nutrition Expert System
DefaultDirName={localappdata}\Programs\Nutrition Expert System
DefaultGroupName={#AppName}
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible or arm64
ArchitecturesInstallIn64BitMode=x64compatible or arm64
OutputDir=..\dist
OutputBaseFilename=NutritionExpertSystem-Setup
SetupIconFile=..\assets\images\branding\nutrition-expert-system.ico
UninstallDisplayIcon={app}\NutritionExpertSystem.ico
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
Uninstallable=yes

[Files]
Source: "..\dist\NutritionExpertSystem-Windows-ARM64\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs; Excludes: "*.db"; Check: UseArm64Build
Source: "..\dist\NutritionExpertSystem-Windows-x64\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs; Excludes: "*.db"; Check: UseX64Build
Source: "..\assets\images\branding\nutrition-expert-system.ico"; DestDir: "{app}"; DestName: "NutritionExpertSystem.ico"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\Nutrition Expert System"; Filename: "{app}\{#AppExeArm64}"; WorkingDir: "{app}"; IconFilename: "{app}\NutritionExpertSystem.ico"; Check: UseArm64Build
Name: "{autoprograms}\Nutrition Expert System"; Filename: "{app}\{#AppExeX64}"; WorkingDir: "{app}"; IconFilename: "{app}\NutritionExpertSystem.ico"; Check: UseX64Build
Name: "{autodesktop}\Nutrition Expert System"; Filename: "{app}\{#AppExeArm64}"; WorkingDir: "{app}"; IconFilename: "{app}\NutritionExpertSystem.ico"; Check: UseArm64Build
Name: "{autodesktop}\Nutrition Expert System"; Filename: "{app}\{#AppExeX64}"; WorkingDir: "{app}"; IconFilename: "{app}\NutritionExpertSystem.ico"; Check: UseX64Build

[Run]
Filename: "{app}\{#AppExeArm64}"; Description: "Launch Nutrition Expert System"; Flags: nowait postinstall skipifsilent; Check: UseArm64Build
Filename: "{app}\{#AppExeX64}"; Description: "Launch Nutrition Expert System"; Flags: nowait postinstall skipifsilent; Check: UseX64Build

[Code]
function UseArm64Build: Boolean;
begin
  Result := IsArm64;
end;

function UseX64Build: Boolean;
begin
  Result := IsX64Compatible and not IsArm64;
end;
