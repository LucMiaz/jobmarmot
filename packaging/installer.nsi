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

!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "French"
!insertmacro MUI_LANGUAGE "English"

LangString OpenApp ${LANG_FRENCH} "Ouvrir JobMarmot"
LangString OpenApp ${LANG_ENGLISH} "Open JobMarmot"
LangString AddExtension ${LANG_FRENCH} "Installer l'extension dans Firefox"
LangString AddExtension ${LANG_ENGLISH} "Install the extension in Firefox"
LangString InUse ${LANG_FRENCH} "JobMarmot est en cours d'utilisation. Fermez JobMarmot et le navigateur, puis réessayez."
LangString InUse ${LANG_ENGLISH} "JobMarmot is in use. Close JobMarmot and the browser, then try again."
LangString WrongPc ${LANG_FRENCH} "Cet installateur est destiné à un autre type de processeur (${ARCH}). Téléchargez l'autre version."
LangString WrongPc ${LANG_ENGLISH} "This installer is for another type of processor (${ARCH}). Download the other version."
LangString NotLinked ${LANG_FRENCH} "JobMarmot est installé, mais le navigateur n'a pas pu être relié. Dans JobMarmot, ouvrez « Extension et base de données… », puis cliquez sur « Relier le navigateur »."
LangString NotLinked ${LANG_ENGLISH} "JobMarmot is installed, but the browser could not be linked. In JobMarmot, open 'Extension et base de données…', then click 'Relier le navigateur'."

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

  ; Same as the button "Relier le navigateur" of the application.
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
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  Delete "$SMPROGRAMS\JobMarmot.lnk"
  DeleteRegKey HKCU "${UNINSTALL_KEY}"
SectionEnd
