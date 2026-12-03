Unicode true
!include "MUI2.nsh"
!include "x64.nsh"
!include "WinVer.nsh"

!define APP "学习助手"
!ifndef BUILD_REVISION
  !define BUILD_REVISION 0
!endif
!define UNINSTALL_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\StudyAssistantDesktop"
!define PROTOCOL_KEY "Software\Classes\study-assistant"
!define WEBVIEW_KEY "Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
Var InstallMutex
Var StagePath

Name "${APP}"
OutFile "${SETUP}"
Icon "${APP_ICON}"
UninstallIcon "${APP_ICON}"
InstallDir "$LOCALAPPDATA\Programs\StudyAssistant"
RequestExecutionLevel user
SetCompressor /SOLID zlib
VIProductVersion "${VERSION}.${BUILD_REVISION}"
VIAddVersionKey /LANG=2052 "ProductName" "${APP}"
VIAddVersionKey /LANG=2052 "ProductVersion" "${VERSION}"
VIAddVersionKey /LANG=2052 "FileDescription" "${APP} Windows 安装程序"
VIAddVersionKey /LANG=2052 "FileVersion" "${VERSION}.${BUILD_REVISION}"
VIAddVersionKey /LANG=2052 "LegalCopyright" "Study Assistant contributors"

!define MUI_ABORTWARNING
!define MUI_FINISHPAGE_RUN "$INSTDIR\program\StudyAssistant.exe"
!define MUI_FINISHPAGE_RUN_TEXT "打开学习助手"
!insertmacro MUI_PAGE_WELCOME
!define MUI_PAGE_CUSTOMFUNCTION_LEAVE CheckInstallDirectory
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "SimpChinese"

!macro GuardRunning
  System::Call 'kernel32::OpenMutexW(i 0x100000, i 0, w "Local\StudyAssistant.Desktop") p.r0'
  StrCmp $0 0 +5
  System::Call 'kernel32::CloseHandle(p r0)'
  SetErrorLevel 3
  MessageBox MB_OK|MB_ICONEXCLAMATION "请先退出学习助手，再继续。" /SD IDOK
  Abort
!macroend

!macro LockInstaller
  System::Call 'kernel32::CreateMutexW(p 0, i 1, w "Local\StudyAssistant.Installing") p.r0 ?e'
  Pop $1
  StrCpy $InstallMutex $0
  ${If} $0 == 0
  ${OrIf} $1 == 183
    SetErrorLevel 3
    MessageBox MB_OK|MB_ICONEXCLAMATION "学习助手正在安装或卸载，请稍后再试。" /SD IDOK
    Abort
  ${EndIf}
!macroend

!macro RenameProgram FROM TO RETRY_LABEL FAIL_LABEL
  StrCpy $2 20
  ${RETRY_LABEL}:
    ClearErrors
    Rename "${FROM}" "${TO}"
    IfErrors 0 ${RETRY_LABEL}_done
    IntOp $2 $2 - 1
    IntCmp $2 0 ${FAIL_LABEL}
    Sleep 250
    Goto ${RETRY_LABEL}
  ${RETRY_LABEL}_done:
!macroend

Function .onInit
  ${IfNot} ${RunningX64}
  ${OrIfNot} ${AtLeastWin10}
    MessageBox MB_OK|MB_ICONSTOP "此版本需要 Windows 10 或 11 x64。" /SD IDOK
    Abort
  ${EndIf}
  !insertmacro LockInstaller
  !insertmacro GuardRunning
FunctionEnd

Function un.onInit
  !insertmacro LockInstaller
  !insertmacro GuardRunning
FunctionEnd

Function CheckInstallDirectory
  Call CheckWritableDirectory
  IfErrors 0 done
  MessageBox MB_OK|MB_ICONEXCLAMATION "无法写入安装目录。请选择当前用户可写的文件夹，例如 D:\Apps\StudyAssistant。" /SD IDOK
  Abort
  done:
FunctionEnd

Function CheckWritableDirectory
  ClearErrors
  CreateDirectory "$INSTDIR"
  IfErrors denied
  GetTempFileName $0 "$INSTDIR"
  IfErrors denied
  Delete "$0"
  Return
  denied:
    SetErrors
FunctionEnd

Function InstallPrerequisites
  InitPluginsDir
  SetOutPath "$PLUGINSDIR"
  SetRegView 64
  ReadRegDWORD $0 HKLM "Software\Microsoft\VisualStudio\14.0\VC\Runtimes\x64" "Installed"
  ReadRegDWORD $1 HKLM "Software\Microsoft\VisualStudio\14.0\VC\Runtimes\x64" "Minor"
  SetRegView 32
  StrCmp $0 "1" 0 vc_runtime
  IntCmp $1 44 webview vc_runtime webview
  vc_runtime:
    File /oname=vc_redist.x64.exe "${VC_REDIST}"
    DetailPrint "正在安装 Microsoft Visual C++ 运行库…"
    StrCpy $0 -1
    ExecWait '"$PLUGINSDIR\vc_redist.x64.exe" /install /quiet /norestart' $0
    StrCmp $0 0 webview
    StrCmp $0 1638 webview
    StrCmp $0 3010 require_restart dependency_failed
  require_restart:
    SetRebootFlag true
  webview:
    ReadRegStr $0 HKLM "${WEBVIEW_KEY}" "pv"
    StrCmp $0 "" check_user
    StrCmp $0 "0.0.0.0" check_user done
  check_user:
    ReadRegStr $0 HKCU "${WEBVIEW_KEY}" "pv"
    StrCmp $0 "" install_webview
    StrCmp $0 "0.0.0.0" install_webview done
  install_webview:
    File /oname=MicrosoftEdgeWebView2RuntimeSetup.exe "${WEBVIEW_REDIST}"
    DetailPrint "正在安装 Microsoft Edge WebView2 运行时…"
    StrCpy $0 -1
    ExecWait '"$PLUGINSDIR\MicrosoftEdgeWebView2RuntimeSetup.exe" /silent /install' $0
    StrCmp $0 0 done
    StrCmp $0 3010 webview_restart dependency_failed
  webview_restart:
    SetRebootFlag true
    Goto done
  dependency_failed:
    SetErrorLevel 1
    MessageBox MB_OK|MB_ICONSTOP "Windows 运行组件安装未完成。错误代码 $0。" /SD IDOK
    Abort
  done:
FunctionEnd

Section "学习助手"
  SetShellVarContext current
  Call CheckWritableDirectory
  IfErrors unwritable
  Call InstallPrerequisites
  !insertmacro GuardRunning

  IfFileExists "$INSTDIR\program\.study-assistant-program" stage
  IfFileExists "$INSTDIR\program\*.*" copy_failed
  IfFileExists "$INSTDIR\program-old\.study-assistant-program" restore_previous
  IfFileExists "$INSTDIR\Uninstall.exe" copy_failed stage
  restore_previous:
    !insertmacro RenameProgram "$INSTDIR\program-old" "$INSTDIR\program" recover_swap copy_failed
  stage:
    ClearErrors
    GetTempFileName $StagePath "$INSTDIR"
    IfErrors unwritable
    ClearErrors
    Delete "$StagePath"
    IfErrors unwritable
    CreateDirectory "$StagePath"
    IfErrors unwritable
    SetOutPath "$StagePath"
    IfErrors copy_failed
    ClearErrors
    File /r "${PAYLOAD}\*"
    IfErrors copy_failed
    SetOutPath "$INSTDIR"
    !insertmacro GuardRunning
    ClearErrors
    IfFileExists "$INSTDIR\program\*.*" 0 commit
    RMDir /r "$INSTDIR\program-old"
    !insertmacro RenameProgram "$INSTDIR\program" "$INSTDIR\program-old" save_previous copy_failed
  commit:
    !insertmacro RenameProgram "$StagePath" "$INSTDIR\program" install_new rollback
    RMDir /r "$INSTDIR\program-old"
    WriteUninstaller "$INSTDIR\Uninstall.exe"
  SetOutPath "$INSTDIR\program"
    CreateShortcut "$SMPROGRAMS\${APP}.lnk" "$INSTDIR\program\StudyAssistant.exe"
    CreateShortcut "$DESKTOP\${APP}.lnk" "$INSTDIR\program\StudyAssistant.exe"
  ReadRegStr $0 HKCU "${PROTOCOL_KEY}\shell\open\command" ""
  ReadRegStr $1 HKCU "${PROTOCOL_KEY}" "DesktopCommand"
  StrCmp $0 $1 register_desktop_link
  WriteRegStr HKCU "${PROTOCOL_KEY}" "PreviousCommand" "$0"
  register_desktop_link:
    StrCpy $0 '"$INSTDIR\program\StudyAssistant.exe" --uri "%1"'
    WriteRegStr HKCU "${PROTOCOL_KEY}" "" "URL:Study Assistant Protocol"
    WriteRegStr HKCU "${PROTOCOL_KEY}" "URL Protocol" ""
    WriteRegStr HKCU "${PROTOCOL_KEY}" "DesktopCommand" "$0"
    WriteRegStr HKCU "${PROTOCOL_KEY}\shell\open\command" "" "$0"
    WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayName" "${APP}"
    WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayVersion" "${VERSION}.${BUILD_REVISION}"
    WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayIcon" "$INSTDIR\program\StudyAssistant.exe"
    WriteRegStr HKCU "${UNINSTALL_KEY}" "InstallLocation" "$INSTDIR"
    WriteRegStr HKCU "${UNINSTALL_KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
    WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoModify" 1
    WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoRepair" 1
    Goto installed
  rollback:
    IfFileExists "$INSTDIR\program-old\StudyAssistant.exe" 0 copy_failed
    !insertmacro RenameProgram "$INSTDIR\program-old" "$INSTDIR\program" rollback_previous copy_failed
  copy_failed:
    SetOutPath "$TEMP"
    StrCmp $StagePath "" +2
    RMDir /r "$StagePath"
    SetErrorLevel 2
    MessageBox MB_OK|MB_ICONSTOP "程序文件写入失败。请检查可用空间和目录权限后再试。" /SD IDOK
    Abort
  unwritable:
    SetErrorLevel 2
    MessageBox MB_OK|MB_ICONSTOP "无法写入安装目录。请返回并选择当前用户可写的新文件夹，也可使用免安装 ZIP。" /SD IDOK
    Abort
  installed:
    System::Call 'kernel32::CloseHandle(p $InstallMutex)'
SectionEnd

Section "Uninstall"
  SetShellVarContext current
  SetOutPath "$TEMP"
  Delete "$SMPROGRAMS\${APP}.lnk"
  Delete "$DESKTOP\${APP}.lnk"
  DeleteRegKey HKCU "${UNINSTALL_KEY}"
  StrCpy $1 '"$INSTDIR\program\StudyAssistant.exe" --uri "%1"'
  ReadRegStr $0 HKCU "${PROTOCOL_KEY}" "DesktopCommand"
  StrCmp $0 $1 0 links_done
  ReadRegStr $0 HKCU "${PROTOCOL_KEY}\shell\open\command" ""
  StrCmp $0 $1 0 clear_desktop_link
  ReadRegStr $0 HKCU "${PROTOCOL_KEY}" "PreviousCommand"
  StrCmp $0 "" remove_desktop_link
  WriteRegStr HKCU "${PROTOCOL_KEY}\shell\open\command" "" "$0"
  Goto clear_desktop_link
  remove_desktop_link:
    DeleteRegValue HKCU "${PROTOCOL_KEY}\shell\open\command" ""
    DeleteRegKey /ifempty HKCU "${PROTOCOL_KEY}\shell\open\command"
    DeleteRegKey /ifempty HKCU "${PROTOCOL_KEY}\shell\open"
    DeleteRegKey /ifempty HKCU "${PROTOCOL_KEY}\shell"
    DeleteRegValue HKCU "${PROTOCOL_KEY}" ""
    DeleteRegValue HKCU "${PROTOCOL_KEY}" "URL Protocol"
  clear_desktop_link:
    DeleteRegValue HKCU "${PROTOCOL_KEY}" "DesktopCommand"
    DeleteRegValue HKCU "${PROTOCOL_KEY}" "PreviousCommand"
    DeleteRegKey /ifempty HKCU "${PROTOCOL_KEY}"
  links_done:
  RMDir /r "$INSTDIR\program-next"
  RMDir /r "$INSTDIR\program-old"
  RMDir /r "$INSTDIR\program"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  System::Call 'kernel32::CloseHandle(p $InstallMutex)'
SectionEnd
