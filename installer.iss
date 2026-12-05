; =====================================================================
; Inno Setup 商用製品版スクリプト (日本語インストーラ)
; Product: データ仕分け (DataSorter)
; Publisher: sam-hat-86
; =====================================================================

#define MyAppName "DataSorter"
#define MyAppDisplayName "データ仕分け (DataSorter)"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "sam-hat-86"
#define MyAppExeName "DataSorter.exe"

[Setup]
AppId={{E6B5A18C-8F4A-4A82-9D91-E5E3D8F2A012}
AppName={#MyAppDisplayName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppDisplayName} v{#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppCopyright=Copyright (C) 2026 {#MyAppPublisher}. All rights reserved.
; 起動中アプリの自動検知・保護（src/constants.py の MUTEX_NAME と連動）
AppMutex=Global\DataSorter_SingleInstance_Mutex_E6B5A18C
CloseApplications=yes
; 管理者権限不要のユーザー領域インストール (AppData\Local\sam-hat-86\DataSorter)
DefaultDirName={localappdata}\{#MyAppPublisher}\{#MyAppName}
DefaultGroupName={#MyAppPublisher}\データ仕分け
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
OutputDir=dist\installer
OutputBaseFilename=DataSorter_Setup
SetupIconFile=assets\icon.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppDisplayName}
VersionInfoVersion={#MyAppVersion}.0
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription={#MyAppDisplayName} インストーラ
VersionInfoProductName={#MyAppName}
VersionInfoProductVersion={#MyAppVersion}.0
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "japanese"; MessagesFile: "compiler:Languages\Japanese.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
; ビルドされた単体 Exe を配置
Source: "dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion
; アイコン・ドキュメントの同梱
Source: "assets\icon.ico"; DestDir: "{app}\assets"; Flags: ignoreversion
Source: "README.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\データ仕分け (DataSorter)"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\assets\icon.ico"
Name: "{group}\{cm:UninstallProgram,{#MyAppDisplayName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\データ仕分け (DataSorter)"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\assets\icon.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\README.md"; Description: "README（使い方・ショートカット一覧）を表示する"; Flags: postinstall shellexec skipifsilent unchecked
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppDisplayName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

[Code]
// アンインストール時にユーザーデータ（%APPDATA%\DataSorter）を削除するか選択できる商用ダイアログ
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  DataDir: String;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    DataDir := ExpandConstant('{userappdata}\DataSorter');
    if DirExists(DataDir) then
    begin
      if MsgBox('ユーザー設定ファイルおよび仕分け履歴ログ（' + DataDir + '）も削除しますか？' + #13#10 + #13#10 +
                '※バージョンアップや再インストールの場合は「いいえ」を選択してください。',
                mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      begin
        DelTree(DataDir, True, True, True);
      end;
    end;
  end;
end;
