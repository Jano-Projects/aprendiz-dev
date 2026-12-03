; ==========================================================================
;  Aprendiz — instalador do Windows (Inno Setup 6)
;
;  Gera:  saida\Aprendiz-<versão>-instalador-windows.exe
;  O assistente clássico (Avançar > Avançar > Concluir), em português:
;    - instala só para o usuário, sem pedir administrador (o assistente oferece "para todos");
;    - cria o atalho no Menu Iniciar e, se marcado, na Área de Trabalho;
;    - registra o desinstalador em "Aplicativos instalados".
;  O programa é o executável do PyInstaller (dist\Aprendiz), com o próprio Python dentro.
;  A memória do Aprendiz fica em %APPDATA%\Aprendiz e NÃO é apagada ao desinstalar.
;
;  Montar (o GitHub Actions faz isso sozinho ao criar uma tag v*):
;    1. distribuicao\empacotar.bat           (gera dist\Aprendiz)
;    2. iscc /DVersao=2.9.0 distribuicao\windows\aprendiz.iss
;  Este arquivo é UTF-8 com BOM: é assim que o Inno Setup lê os acentos.
; ==========================================================================

#ifndef Versao
  #define Versao "0.0.0"
#endif
#define Raiz "..\.."

[Setup]
AppId={{9C4D2A71-5E3B-4F86-A1D0-7B2E6C8F3A54}
AppName=Aprendiz
AppVersion={#Versao}
AppVerName=Aprendiz {#Versao}
AppPublisher=Projeto Jano
AppPublisherURL=https://github.com/Jano-Projects/aprendiz-dev
AppSupportURL=https://github.com/Jano-Projects/aprendiz-dev/issues
AppComments=Assistente pessoal local e offline, que aprende com o que você ensina
DefaultDirName={autopf}\Aprendiz
DefaultGroupName=Aprendiz
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
LicenseFile={#Raiz}\LICENSE
OutputDir={#Raiz}\saida
OutputBaseFilename=Aprendiz-{#Versao}-instalador-windows
SetupIconFile={#Raiz}\distribuicao\icone\aprendiz.ico
UninstallDisplayIcon={app}\Aprendiz.exe
UninstallDisplayName=Aprendiz
WizardStyle=modern
Compression=lzma2/ultra64
SolidCompression=yes
CloseApplications=yes

[Languages]
Name: "pt"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "atalho"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "{#Raiz}\dist\Aprendiz\*";  DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#Raiz}\LICENSE";          DestDir: "{app}"; DestName: "LICENCA.txt"

[InstallDelete]
; versão anterior por cima: some com o que não existe mais no executável novo
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{group}\Aprendiz";               Filename: "{app}\Aprendiz.exe"; Comment: "Assistente pessoal local e offline"
Name: "{group}\Desinstalar o Aprendiz"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Aprendiz";         Filename: "{app}\Aprendiz.exe"; Comment: "Assistente pessoal local e offline"; Tasks: atalho

[Run]
Filename: "{app}\Aprendiz.exe"; Description: "{cm:LaunchProgram,Aprendiz}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
; fecha o Aprendiz aberto antes de remover os arquivos
Filename: "{sys}\taskkill.exe"; Parameters: "/F /IM Aprendiz.exe"; Flags: runhidden; RunOnceId: "FecharAprendiz"

[UninstallDelete]
; o manifesto da Ponte Jano aponta para este executável: sem ele, as ferramentas escondem o botão
Type: files; Name: "{localappdata}\Jano\ferramentas\aprendiz.json"
