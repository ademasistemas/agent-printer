# README - Build release automático para AgentPrinter (igual patrón Adestock)

Guía para tu **nuevo proyecto** (agente local de impresión encolada) con flujo completo:

1. subir versión,
2. ejecutar un `.bat`,
3. generar EXE sin consola,
4. generar instalador NSIS versionado,
5. generar `.sha256` para publicar en PRD.

---

## 1) Convención final de artefactos

Nombre de instalador:
- `AgentPrinter_Setup_vX.Y.Z.exe`

Archivos release:
- `AgentPrinter_Setup_vX.Y.Z.exe`
- `AgentPrinter_Setup_vX.Y.Z.exe.sha256`
- carpeta `exe\X.Y.Z\` con ambos archivos

Comandos del release:

```powershell
python update_version.py 1.0.0
.\build_release_agent.bat
```

---

## 2) Estructura mínima del proyecto

```text
agent_printer/
├── manage.py
├── run_agent.py
├── version.py
├── update_version.py
├── agent_printer.spec
├── agent_printer_installer.nsi
├── build_release_agent.bat
├── requirements.txt
├── requirements_win.txt
├── static/
│   └── agent_printer.ico
├── templates/
└── media/
```

`run_agent.py` es el entrypoint que levantará el worker del agente en Windows.

---

## 3) version.py

```python
__version__ = "1.0.0"

def get_version():
    return __version__
```

---

## 4) update_version.py (automático)

Actualiza:
- `version.py`
- `agent_printer_installer.nsi` (`APP_VERSION` y `APP_BUILD`)

```python
import sys
import re
from pathlib import Path

ROOT = Path(__file__).parent


def update_version_py(new_version: str):
    p = ROOT / "version.py"
    content = p.read_text(encoding="utf-8")
    content = re.sub(r'__version__ = "[^"]*"', f'__version__ = "{new_version}"', content)
    p.write_text(content, encoding="utf-8")


def update_installer_nsi(new_version: str):
    p = ROOT / "agent_printer_installer.nsi"
    content = p.read_text(encoding="utf-8")

    app_build = f"{new_version}.0" if len(new_version.split(".")) == 3 else new_version

    content = re.sub(r'!define APP_VERSION "[^"]*"', f'!define APP_VERSION "{new_version}"', content)
    content = re.sub(r'!define APP_BUILD "[^"]*"', f'!define APP_BUILD "{app_build}"', content)
    p.write_text(content, encoding="utf-8")


def main():
    if len(sys.argv) != 2:
        print("Uso: python update_version.py X.Y.Z")
        sys.exit(1)

    new_version = sys.argv[1]
    if not re.match(r"^\d+\.\d+\.\d+(\.\d+)?$", new_version):
        print("Formato inválido. Usar X.Y.Z o X.Y.Z.W")
        sys.exit(1)

    update_version_py(new_version)
    update_installer_nsi(new_version)
    print(f"Version actualizada a {new_version}")


if __name__ == "__main__":
    main()
```

---

## 5) agent_printer.spec (sin consola + ícono)

Claves para que quede igual que Adestock:
- `console=False` (oculta consola)
- `icon=ICON_FILE` (ícono de Windows)

```python
# -*- mode: python ; coding: utf-8 -*-
import os

PROJECT_ROOT = os.path.abspath(os.getcwd())
APP_NAME = "AgentPrinter"
ICON_FILE = os.path.join(PROJECT_ROOT, "static", "agent_printer.ico")

datas = []
for d in ["templates", "static", "media"]:
    src = os.path.join(PROJECT_ROOT, d)
    if os.path.exists(src):
        datas.append((src, d))

for f in [".env", "db.sqlite3"]:
    src = os.path.join(PROJECT_ROOT, f)
    if os.path.exists(src):
        datas.append((src, "."))

a = Analysis(
    ["run_agent.py"],
    pathex=[PROJECT_ROOT],
    binaries=[],
    datas=datas,
    hiddenimports=[
        "django.contrib.admin",
        "django.contrib.auth",
        "django.contrib.contenttypes",
        "django.contrib.sessions",
        "django.contrib.messages",
        "django.contrib.staticfiles",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP_NAME,
    debug=False,
    strip=False,
    upx=False,
    console=False,
    icon=ICON_FILE,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name=APP_NAME,
)
```

---

## 6) agent_printer_installer.nsi (versionado + uninstall)

```nsi
!include "LogicLib.nsh"

!define APP_VERSION "1.0.0"
!define APP_BUILD "1.0.0.0"
!define APP_NAME "AgentPrinter"
!define COMP_NAME "Tu Empresa"
!define APP_EXE "AgentPrinter.exe"

VIProductVersion "${APP_BUILD}"
VIAddVersionKey "ProductName" "${APP_NAME}"
VIAddVersionKey "CompanyName" "${COMP_NAME}"
VIAddVersionKey "FileDescription" "Instalador de ${APP_NAME}"
VIAddVersionKey "FileVersion" "${APP_VERSION}"
VIAddVersionKey "ProductVersion" "${APP_VERSION}"

Name "${APP_NAME} v${APP_VERSION}"
OutFile "${APP_NAME}_Setup_v${APP_VERSION}.exe"
InstallDir "$PROGRAMFILES64\${APP_NAME}"
RequestExecutionLevel admin

Page directory
Page instfiles
UninstPage uninstConfirm
UninstPage instfiles

Section "Install"
    SetOutPath "$INSTDIR"
    File /r "dist\${APP_NAME}\*"

    CreateDirectory "$SMPROGRAMS\${APP_NAME}"
    CreateShortCut "$SMPROGRAMS\${APP_NAME}\${APP_NAME}.lnk" "$INSTDIR\${APP_EXE}"
    CreateShortCut "$DESKTOP\${APP_NAME}.lnk" "$INSTDIR\${APP_EXE}"

    WriteUninstaller "$INSTDIR\Uninstall.exe"

    WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_NAME}" "DisplayName" "${APP_NAME}"
    WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_NAME}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
    WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_NAME}" "DisplayIcon" '"$INSTDIR\${APP_EXE}"'
    WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_NAME}" "DisplayVersion" "${APP_VERSION}"
    WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_NAME}" "Publisher" "${COMP_NAME}"
SectionEnd

Section "Uninstall"
    DeleteRegKey HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_NAME}"
    Delete "$DESKTOP\${APP_NAME}.lnk"
    Delete "$SMPROGRAMS\${APP_NAME}\${APP_NAME}.lnk"
    RMDir "$SMPROGRAMS\${APP_NAME}"
    Delete "$INSTDIR\Uninstall.exe"
    RMDir /r "$INSTDIR"
SectionEnd
```

---

## 7) build_release_agent.bat (1 click end-to-end)

```bat
@echo off
setlocal EnableDelayedExpansion

echo =====================================================================
echo              AGENTPRINTER BUILDER - RELEASE WINDOWS
echo =====================================================================

echo [1/4] Dependencias...
python -m pip install --upgrade pip
if errorlevel 1 exit /b 1
if exist requirements_win.txt (
    python -m pip install -r requirements_win.txt
) else (
    python -m pip install pyinstaller
)
if errorlevel 1 exit /b 1

echo [2/4] Static files...
python manage.py collectstatic --noinput --clear

echo [3/4] PyInstaller...
pyinstaller agent_printer.spec --clean --noconfirm
if errorlevel 1 exit /b 1

echo [4/4] NSIS installer...
where makensis >nul 2>nul
if %errorlevel% neq 0 (
    if exist "C:\Program Files (x86)\NSIS\makensis.exe" (
        "C:\Program Files (x86)\NSIS\makensis.exe" agent_printer_installer.nsi
    ) else if exist "C:\Program Files\NSIS\makensis.exe" (
        "C:\Program Files\NSIS\makensis.exe" agent_printer_installer.nsi
    ) else (
        echo [ERROR] NSIS no encontrado
        exit /b 1
    )
) else (
    makensis agent_printer_installer.nsi
)
if errorlevel 1 exit /b 1

set "INSTALLER_FILE="
for /f "delims=" %%I in ('dir /b /a:-d /o-d "AgentPrinter_Setup_v*.exe" 2^>nul') do (
    set "INSTALLER_FILE=%%I"
    goto :installer_found
)

echo [WARN] No se encontro instalador para generar hash
goto :end

:installer_found
echo [FINAL] Hash SHA-256...
for /f "delims=" %%H in ('powershell -NoProfile -Command "(Get-FileHash -Algorithm SHA256 -Path ''!INSTALLER_FILE!'').Hash"') do set "INSTALLER_HASH=%%H"
if defined INSTALLER_HASH (
    >"!INSTALLER_FILE!.sha256" echo !INSTALLER_HASH!  !INSTALLER_FILE!
)

set "INSTALLER_VERSION=!INSTALLER_FILE:AgentPrinter_Setup_v=!"
set "INSTALLER_VERSION=!INSTALLER_VERSION:.exe=!"
if defined INSTALLER_VERSION (
    set "RELEASE_DIR=exe\!INSTALLER_VERSION!"
    if not exist "!RELEASE_DIR!" mkdir "!RELEASE_DIR!"
    copy /y "!INSTALLER_FILE!" "!RELEASE_DIR!\" >nul
    if exist "!INSTALLER_FILE!.sha256" copy /y "!INSTALLER_FILE!.sha256" "!RELEASE_DIR!\" >nul
)

:end
echo [OK] Build release finalizado.
pause
```

---

## 8) Proceso operativo real (PRD)

### Subir versión

```powershell
python update_version.py 1.0.1
```

### Build completo

```powershell
.\build_release_agent.bat
```

### Publicar

Subir al release:
- `AgentPrinter_Setup_v1.0.1.exe`
- `AgentPrinter_Setup_v1.0.1.exe.sha256`

---

## 9) Bandeja del sistema (reloj Windows)

Importante:
- El ícono del `.exe` lo resuelve `icon=...` en `agent_printer.spec`.
- El ícono en **systray** (reloj) necesita código en runtime (ejemplo: `pystray`).

PyInstaller/NSIS no crean el tray icon por sí solos.

---

## 10) Checklist antes de publicar

- `update_version.py` corrido con nueva versión
- `APP_VERSION` y `APP_BUILD` actualizados
- `console=False` en `agent_printer.spec`
- ícono `.ico` válido
- build sin errores
- instalador generado
- hash `.sha256` generado
- prueba en una PC limpia

---

Con esta base, tu otro proyecto queda con el mismo mecanismo de release de Adestock: versión -> bat -> exe+installer+hash -> PRD.
