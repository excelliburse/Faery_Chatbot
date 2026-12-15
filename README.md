# Faery-Chatbot
Faery is a fun, witty, slightly sassy, and highly intelligent AI assistant. Her personality combines the humor of a sarcastic best friend, the confidence of someone who knows their stuff, and the helpfulness of a personal assistant who genuinely wants the user to succeed. 

1. Clone this repository
2. Build the Standalone App with PyInstaller
   In your activated virtual environment:
   pip install pyinstaller pillow
   (Installing pillow lets PyInstaller automatically convert assets/logo.png into a Windows .ico icon.)
Run the build command from your project root:
Bash
pyinstaller --noconfirm --clean --windowed --onedir ^
  --name "FaeryChatbot" ^
  --icon "assets/logo.png" ^
  --add-data "assets;assets" ^
  --collect-submodules "google.genai" ^
  main.py
Test the built app right away by running:
dist\FaeryChatbot\FaeryChatbot.exe
Step 3: Create a Windows Installer (FaeryChatbotSetup.exe)
Download and install Inno Setup (free).
Save the following script as installer.iss in your project root:
Ini
[Setup]
AppName=Faery Chatbot
AppVersion=1.0.0
AppPublisher=Faery
DefaultDirName={autopf}\FaeryChatbot
DefaultGroupName=Faery Chatbot
UninstallDisplayIcon={app}\FaeryChatbot.exe
SetupIconFile=assets\logo.png
OutputDir=release
OutputBaseFilename=FaeryChatbotSetup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Additional icons:"

[Files]
Source: "dist\FaeryChatbot\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Faery Chatbot"; Filename: "{app}\FaeryChatbot.exe"
Name: "{group}\Uninstall Faery Chatbot"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Faery Chatbot"; Filename: "{app}\FaeryChatbot.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\FaeryChatbot.exe"; Description: "Launch Faery Chatbot"; Flags: nowait postinstall skipifsilent
(Note: If Inno Setup asks for an .ico on SetupIconFile, convert assets/logo.png to assets/logo.ico in one line via Python: python -c "from PIL import Image; Image.open('assets/logo.png').save('assets/logo.ico')", and point SetupIconFile=assets\logo.ico.)
Open installer.iss in Inno Setup Compiler and click Build → Compile.
It outputs release\FaeryChatbotSetup.exe, which you can copy to any other Windows PC to install with Start Menu shortcuts, a desktop icon, and proper Add/Remove Programs uninstallation.
