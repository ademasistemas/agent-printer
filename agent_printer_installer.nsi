!include "MUI2.nsh"
!include "nsDialogs.nsh"
!include "LogicLib.nsh"

!define APP_NAME "Agent Printer"
!ifndef APP_VERSION
!define APP_VERSION "1.1.0"
!endif
!ifndef APP_BUILD
!define APP_BUILD "1.1.0.0"
!endif
!define APP_PUBLISHER "ADE"
!define DIST_DIR "dist\\agent_printer"
!define APP_ICON "favicon.ico"

VIProductVersion "${APP_BUILD}"
VIAddVersionKey "ProductName" "${APP_NAME}"
VIAddVersionKey "CompanyName" "${APP_PUBLISHER}"
VIAddVersionKey "FileDescription" "Instalador de ${APP_NAME}"
VIAddVersionKey "FileVersion" "${APP_VERSION}"
VIAddVersionKey "ProductVersion" "${APP_VERSION}"
VIAddVersionKey "LegalCopyright" "ADEMA SISTEMAS"

Name "${APP_NAME} ${APP_VERSION}"
OutFile "AgentPrinter_Setup_v${APP_VERSION}.exe"
InstallDir "$PROGRAMFILES64\\AgentPrinter"
InstallDirRegKey HKLM "Software\\AgentPrinter" "InstallDir"
RequestExecutionLevel admin
Icon "${APP_ICON}"
UninstallIcon "${APP_ICON}"
!define MUI_ICON "${APP_ICON}"
!define MUI_UNICON "${APP_ICON}"
BrandingText "ADEMA SISTEMAS"

Var Dialog
Var InputCloudUrl
Var InputApiKey
Var InputStoreId
Var InputPosId
Var InputAgentName
Var CtrlCloudUrl
Var CtrlApiKey
Var CtrlStoreId
Var CtrlPosId
Var CtrlAgentName

!define MUI_FINISHPAGE_RUN "$INSTDIR\\agent_printer.exe"
!define MUI_FINISHPAGE_RUN_FUNCTION LaunchAgentAsUser
!define MUI_FINISHPAGE_RUN_TEXT "Abrir Agent Printer ahora"
!define MUI_FINISHPAGE_SHOWREADME ""
!define MUI_FINISHPAGE_SHOWREADME_TEXT "Iniciar Agent Printer automáticamente al encender la PC"
!define MUI_FINISHPAGE_SHOWREADME_FUNCTION EnableAutoStart

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
Page custom ConfigPageCreate ConfigPageLeave
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES

!insertmacro MUI_LANGUAGE "Spanish"

Section "Install"
  SetShellVarContext all
  SetOutPath "$INSTDIR"
  File /r "${DIST_DIR}\\*.*"

  CreateDirectory "$SMPROGRAMS\\Agent Printer"
  CreateShortcut "$SMPROGRAMS\\Agent Printer\\Agent Printer UI.lnk" "$INSTDIR\\agent_printer.exe" '--mode ui'
  CreateShortcut "$SMPROGRAMS\\Agent Printer\\Desinstalar Agent Printer.lnk" "$INSTDIR\\uninstall.exe"

  ; Config y accesos del usuario actual: la app lee config.yaml desde %APPDATA% (roaming) del usuario
  SetShellVarContext current
  CreateShortcut "$DESKTOP\\Agent Printer.lnk" "$INSTDIR\\agent_printer.exe" '--mode ui'

  CreateDirectory "$APPDATA\\AgentPrinter"
  CreateDirectory "$APPDATA\\AgentPrinter\\logs"

  IfFileExists "$APPDATA\\AgentPrinter\\config.yaml" +14 0
  FileOpen $0 "$APPDATA\\AgentPrinter\\config.yaml" w
  FileWrite $0 "cloud_base_url: $\"$InputCloudUrl$\"$\r$\n"
  FileWrite $0 "api_key: $\"$InputApiKey$\"$\r$\n"
  FileWrite $0 "store_id: $\"$InputStoreId$\"$\r$\n"
  FileWrite $0 "pos_id: $\"$InputPosId$\"$\r$\n"
  FileWrite $0 "agent_name: $\"$InputAgentName$\"$\r$\n"
  FileWrite $0 "poll_interval_ms: 2000$\r$\n"
  FileWrite $0 "heartbeat_interval_sec: 15$\r$\n"
  FileWrite $0 "request_timeout_sec: 15$\r$\n"
  FileWrite $0 "max_payload_bytes: 262144$\r$\n"
  FileWrite $0 "verify_ssl: true$\r$\n"
  FileWrite $0 "log_level: $\"INFO$\"$\r$\n"
  FileClose $0
  SetShellVarContext all

  ; Elimina la tarea programada de versiones anteriores (reemplazada por inicio automático por usuario)
  ExecWait 'powershell -ExecutionPolicy Bypass -File "$INSTDIR\\_internal\\scripts\\uninstall_agent_task.ps1"'

  WriteRegStr HKLM "Software\\AgentPrinter" "InstallDir" "$INSTDIR"
  WriteRegStr HKLM "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\AgentPrinter" "DisplayName" "${APP_NAME}"
  WriteRegStr HKLM "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\AgentPrinter" "UninstallString" '"$INSTDIR\\uninstall.exe"'
  WriteRegStr HKLM "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\AgentPrinter" "DisplayIcon" '"$INSTDIR\\agent_printer.exe"'
  WriteRegStr HKLM "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\AgentPrinter" "DisplayVersion" "${APP_VERSION}"
  WriteRegStr HKLM "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\AgentPrinter" "Publisher" "${APP_PUBLISHER}"
  WriteUninstaller "$INSTDIR\\uninstall.exe"
SectionEnd

Section "Uninstall"
  SetShellVarContext current
  Delete "$DESKTOP\Agent Printer.lnk"
  DeleteRegValue HKCU "Software\\Microsoft\\Windows\\CurrentVersion\\Run" "AgentPrinter"
  SetShellVarContext all
  ExecWait 'powershell -ExecutionPolicy Bypass -File "$INSTDIR\\_internal\\scripts\\uninstall_agent_task.ps1"'
  Delete "$SMPROGRAMS\\Agent Printer\\Agent Printer UI.lnk"
  Delete "$SMPROGRAMS\\Agent Printer\\Desinstalar Agent Printer.lnk"
    Delete "$DESKTOP\\Agent Printer.lnk"
  RMDir "$SMPROGRAMS\\Agent Printer"
  RMDir /r "$INSTDIR"
  DeleteRegKey HKLM "Software\\AgentPrinter"
  DeleteRegKey HKLM "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\AgentPrinter"
SectionEnd

Function LaunchAgentAsUser
  ; El instalador corre elevado: un Exec directo dejaría la app como administrador, distinto
  ; a como la lanza el inicio automático. Vía explorer.exe arranca con el token del usuario.
  Exec '"$WINDIR\explorer.exe" "$INSTDIR\agent_printer.exe"'
FunctionEnd

Function EnableAutoStart
  ; Contexto de usuario: al salir de la sección quedó en "all" y $APPDATA apuntaría a C:\ProgramData.
  SetShellVarContext current
  ; Barras simples a propósito: la app compara esta ruta con la suya para detectar entradas obsoletas.
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "AgentPrinter" '"$INSTDIR\agent_printer.exe" --config "$APPDATA\AgentPrinter\config.yaml" --mode ui --minimized'
FunctionEnd

Function ConfigPageCreate
  IfFileExists "$APPDATA\\AgentPrinter\\config.yaml" 0 +2
  Abort

  nsDialogs::Create 1018
  Pop $Dialog
  ${If} $Dialog == error
    Abort
  ${EndIf}

  ${NSD_CreateLabel} 0 0 100% 28u "Configuración inicial de Agent Printer (guardado en AppData del usuario)."
  Pop $0

  ${NSD_CreateLabel} 0 34u 35% 12u "Cloud URL (solo dominio)"
  Pop $0
  ${NSD_CreateText} 36% 32u 64% 12u "https://tu-dominio.com"
  Pop $CtrlCloudUrl

  ${NSD_CreateLabel} 36% 44u 64% 12u "Se completa automáticamente /api/print/v1"
  Pop $0

  ${NSD_CreateLabel} 0 66u 35% 12u "API Key"
  Pop $0
  ${NSD_CreateText} 36% 64u 64% 12u ""
  Pop $CtrlApiKey

  ${NSD_CreateLabel} 0 84u 35% 12u "Store ID"
  Pop $0
  ${NSD_CreateText} 36% 82u 64% 12u "store-001"
  Pop $CtrlStoreId

  ${NSD_CreateLabel} 0 102u 35% 12u "POS ID"
  Pop $0
  ${NSD_CreateText} 36% 100u 64% 12u "caja-01"
  Pop $CtrlPosId

  ${NSD_CreateLabel} 0 120u 35% 12u "Agent Name"
  Pop $0
  ${NSD_CreateText} 36% 118u 64% 12u "$%COMPUTERNAME%"
  Pop $CtrlAgentName

  nsDialogs::Show
FunctionEnd

Function ConfigPageLeave
  ${NSD_GetText} $CtrlCloudUrl $InputCloudUrl
  ${NSD_GetText} $CtrlApiKey $InputApiKey
  ${NSD_GetText} $CtrlStoreId $InputStoreId
  ${NSD_GetText} $CtrlPosId $InputPosId
  ${NSD_GetText} $CtrlAgentName $InputAgentName

  StrCmp $InputCloudUrl "" done

trim_trailing_slash:
  StrCpy $0 $InputCloudUrl 1 -1
  StrCmp $0 "/" 0 check_suffix
  StrLen $1 $InputCloudUrl
  IntOp $1 $1 - 1
  StrCpy $InputCloudUrl $InputCloudUrl $1
  StrCmp $InputCloudUrl "" done trim_trailing_slash

check_suffix:
  StrCpy $2 $InputCloudUrl 13 -13
  StrCmp $2 "/api/print/v1" done

  StrCpy $2 $InputCloudUrl 10 -10
  StrCmp $2 "/api/print" append_v1

  StrCpy $2 $InputCloudUrl 4 -4
  StrCmp $2 "/api" append_print_v1 append_full

append_full:
  StrCpy $InputCloudUrl "$InputCloudUrl/api/print/v1"
  Goto done

append_v1:
  StrCpy $InputCloudUrl "$InputCloudUrl/v1"
  Goto done

append_print_v1:
  StrCpy $InputCloudUrl "$InputCloudUrl/print/v1"

done:
FunctionEnd
















