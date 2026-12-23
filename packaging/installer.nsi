; Windows installer of JobMarmot, for the current user (no administrator needed).
;
;   makensis -INPUTCHARSET UTF8 -DVERSION=1.1 -DARCH=arm64 -DSOURCE=<folder> -DOUTFILE=<setup.exe> packaging/installer.nsi
;
; SOURCE is the folder built by PyInstaller, holding JobMarmot.exe. NSIS runs on
; Linux too, which is where release.yml calls it. The installer itself is an x64
; program; Windows 11 on ARM runs it, and it then installs the native ARM files.

Unicode true
Target amd64-unicode
SetCompressor /SOLID lzma
RequestExecutionLevel user

!include "MUI2.nsh"
!include "x64.nsh"
!include "FileFunc.nsh"

!define UNINSTALL_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\JobMarmot"
!define XPI "_internal\jobmarmot\data\jobmarmot.xpi"

Name "JobMarmot"
OutFile "${OUTFILE}"
InstallDir "$LOCALAPPDATA\Programs\JobMarmot"
; An update goes where the previous version is.
InstallDirRegKey HKCU "${UNINSTALL_KEY}" "InstallLocation"
BrandingText "JobMarmot ${VERSION} (${ARCH})"

; Windows wants four numbers: 1.1 gives 1.1.0.0 and 1.1.2 gives 1.1.2.0.
!searchparse "${VERSION}.0.0" "" V1 "." V2 "." V3 "."
VIProductVersion "${V1}.${V2}.${V3}.0"
VIAddVersionKey "ProductName" "JobMarmot"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "FileDescription" "JobMarmot setup (${ARCH})"
VIAddVersionKey "LegalCopyright" "MIT licence"

!define MUI_ICON "icon.ico"
!define MUI_UNICON "icon.ico"
; Twice the size of the page, for screens with large text.
!define MUI_WELCOMEFINISHPAGE_BITMAP "installer_side.bmp"
!define MUI_WELCOMEFINISHPAGE_BITMAP_STRETCH FitControl
!define MUI_FINISHPAGE_RUN "$INSTDIR\JobMarmot.exe"
!define MUI_FINISHPAGE_RUN_TEXT "$(OpenApp)"
; The extension is only there when Mozilla has signed it. The "read me" box of
; the last page is reused, since that page has no other free box.
!if /FileExists "${SOURCE}/_internal/jobmarmot/data/jobmarmot.xpi"
  !define MUI_FINISHPAGE_SHOWREADME ""
  !define MUI_FINISHPAGE_SHOWREADME_TEXT "$(AddExtension)"
  !define MUI_FINISHPAGE_SHOWREADME_FUNCTION OpenExtension
!endif

; The language is asked once. It is kept with the installation, so that an update does
; not ask again.
!define MUI_LANGDLL_REGISTRY_ROOT "HKCU"
!define MUI_LANGDLL_REGISTRY_KEY "${UNINSTALL_KEY}"
!define MUI_LANGDLL_REGISTRY_VALUENAME "InstallerLanguage"

!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
; The first one is used when Windows has none of them.
!insertmacro MUI_LANGUAGE "French"
!insertmacro MUI_LANGUAGE "German"
!insertmacro MUI_LANGUAGE "Italian"
!insertmacro MUI_LANGUAGE "English"
!insertmacro MUI_RESERVEFILE_LANGDLL

; Code of the language for the application, see jobmarmot/i18n.py.
LangString Code ${LANG_FRENCH} "fr"
LangString Code ${LANG_GERMAN} "de"
LangString Code ${LANG_ITALIAN} "it"
LangString Code ${LANG_ENGLISH} "en"
LangString OpenApp ${LANG_FRENCH} "Ouvrir JobMarmot"
LangString OpenApp ${LANG_GERMAN} "JobMarmot öffnen"
LangString OpenApp ${LANG_ITALIAN} "Apri JobMarmot"
LangString OpenApp ${LANG_ENGLISH} "Open JobMarmot"
LangString AddExtension ${LANG_FRENCH} "Installer l'extension dans Firefox"
LangString AddExtension ${LANG_GERMAN} "Die Erweiterung in Firefox installieren"
LangString AddExtension ${LANG_ITALIAN} "Installa l'estensione in Firefox"
LangString AddExtension ${LANG_ENGLISH} "Install the extension in Firefox"
LangString InUse ${LANG_FRENCH} "JobMarmot est en cours d'utilisation. Fermez JobMarmot et le navigateur, puis réessayez."
LangString InUse ${LANG_GERMAN} "JobMarmot wird gerade verwendet. Schliessen Sie JobMarmot und den Browser und versuchen Sie es erneut."
LangString InUse ${LANG_ITALIAN} "JobMarmot è in uso. Chiudete JobMarmot e il browser, poi riprovate."
LangString InUse ${LANG_ENGLISH} "JobMarmot is in use. Close JobMarmot and the browser, then try again."
LangString WrongPc ${LANG_FRENCH} "Cet installateur est destiné à un autre type de processeur (${ARCH}). Téléchargez l'autre version."
LangString WrongPc ${LANG_GERMAN} "Dieses Installationsprogramm ist für einen anderen Prozessortyp (${ARCH}). Laden Sie die andere Version herunter."
LangString WrongPc ${LANG_ITALIAN} "Questo programma di installazione è per un altro tipo di processore (${ARCH}). Scaricate l'altra versione."
LangString WrongPc ${LANG_ENGLISH} "This installer is for another type of processor (${ARCH}). Download the other version."
LangString NotLinked ${LANG_FRENCH} "JobMarmot est installé, mais le navigateur n'a pas pu être relié. Dans JobMarmot, ouvrez « Réglages », « Navigateur et extension… », puis cliquez sur « Relier le navigateur »."
LangString NotLinked ${LANG_GERMAN} "JobMarmot ist installiert, aber der Browser konnte nicht verbunden werden. Öffnen Sie in JobMarmot «Einstellungen», «Browser und Erweiterung…» und klicken Sie auf «Browser verbinden»."
LangString NotLinked ${LANG_ITALIAN} "JobMarmot è installato, ma non è stato possibile collegare il browser. In JobMarmot aprite «Impostazioni», «Browser ed estensione…», poi fate clic su «Collega il browser»."
LangString NotLinked ${LANG_ENGLISH} "JobMarmot is installed, but the browser could not be linked. In JobMarmot, open 'Settings', 'Browser and extension…', then click 'Link the browser'."

Function .onInit
  ; ARM programs do not start on an x64 computer. The reverse works, slowly.
  !if "${ARCH}" == "arm64"
    ; Windows tells an emulated program that the processor is an x64 one in
    ; some of its answers. The registry holds the real type.
    ReadRegStr $0 HKLM "SYSTEM\CurrentControlSet\Control\Session Manager\Environment" "PROCESSOR_ARCHITECTURE"
    ${IfNot} ${IsNativeARM64}
    ${AndIf} $0 != "ARM64"
      MessageBox MB_OK|MB_ICONSTOP "$(WrongPc)" /SD IDOK
      SetErrorLevel 2
      Quit
    ${EndIf}
  !endif
  !insertmacro MUI_LANGDLL_DISPLAY
FunctionEnd

Function un.onInit
  !insertmacro MUI_UNGETLANGUAGE
FunctionEnd

!if /FileExists "${SOURCE}/_internal/jobmarmot/data/jobmarmot.xpi"
Function OpenExtension
  Exec '"$INSTDIR\JobMarmot.exe" extension'
FunctionEnd
!endif

; Remove the programs of a previous version. Windows locks a program that is
; running, and the browser keeps the bridge open while it uses it.
!macro RemovePrograms UN
Function ${UN}RemovePrograms
  retry:
  ClearErrors
  Delete "$INSTDIR\jobmarmot-host.exe"
  Delete "$INSTDIR\JobMarmot.exe"
  ${If} ${Errors}
    MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "$(InUse)" /SD IDCANCEL IDRETRY retry
    SetErrorLevel 3
    Quit
  ${EndIf}
  RMDir /r "$INSTDIR\_internal"
FunctionEnd
!macroend
!insertmacro RemovePrograms ""
!insertmacro RemovePrograms "un."

Section
  ; Only when the folder really holds JobMarmot: another program could have a
  ; folder named _internal in a folder chosen by hand.
  ${If} ${FileExists} "$INSTDIR\JobMarmot.exe"
    Call RemovePrograms
  ${EndIf}
  SetOutPath "$INSTDIR"
  File /r "${SOURCE}/*"
  ; The application starts in this language, until another one is chosen in it.
  FileOpen $0 "$INSTDIR\language.txt" w
  FileWrite $0 "$(Code)"
  FileClose $0
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateShortcut "$SMPROGRAMS\JobMarmot.lnk" "$INSTDIR\JobMarmot.exe"

  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayName" "JobMarmot"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayIcon" "$INSTDIR\JobMarmot.exe"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "Publisher" "Luc T. Miaz"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "URLInfoAbout" "https://github.com/lucmiaz/jobmarmot"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegStr HKCU "${UNINSTALL_KEY}" "QuietUninstallString" '"$INSTDIR\Uninstall.exe" /S'
  WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoRepair" 1
  ${GetSize} "$INSTDIR" "/S=0K" $0 $1 $2
  IntFmt $0 "0x%08X" $0
  WriteRegDWORD HKCU "${UNINSTALL_KEY}" "EstimatedSize" "$0"

  ; Same as the button "Link the browser" of the application.
  ClearErrors
  ExecWait '"$INSTDIR\JobMarmot.exe" register' $0
  ${If} ${Errors}
  ${OrIf} $0 <> 0
    MessageBox MB_OK|MB_ICONINFORMATION "$(NotLinked)" /SD IDOK
  ${EndIf}
SectionEnd

Section "Uninstall"
  ; The posts and the settings, in %APPDATA%\JobMarmot, are kept.
  ExecWait '"$INSTDIR\JobMarmot.exe" unregister'
  Call un.RemovePrograms
  Delete "$INSTDIR\language.txt"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  Delete "$SMPROGRAMS\JobMarmot.lnk"
  DeleteRegKey HKCU "${UNINSTALL_KEY}"
SectionEnd
