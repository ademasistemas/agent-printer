param(
    [string]$Version = "",
    [ValidateSet(0, 1, 2, 3)][int]$Bump = 0,
    [Parameter(ValueFromRemainingArguments = $true)][string[]]$RemainingArgs
)

$ErrorActionPreference = "Stop"

function Get-ProjectVersion {
    param([string]$InitFile)
    if (-not (Test-Path $InitFile)) {
        throw "No se encontró archivo de versión: $InitFile"
    }
    $content = Get-Content -Raw -Path $InitFile
    $match = [regex]::Match($content, '__version__\s*=\s*"(?<v>\d+\.\d+\.\d+)"')
    if (-not $match.Success) {
        throw "No se pudo leer __version__ desde $InitFile"
    }
    return $match.Groups['v'].Value
}

function Get-BumpedVersion {
    param(
        [string]$CurrentVersion,
        [int]$Position
    )
    $parts = $CurrentVersion.Split('.') | ForEach-Object { [int]$_ }
    if ($parts.Count -ne 3) {
        throw "Versión inválida: $CurrentVersion (se espera formato x.y.z)"
    }
    switch ($Position) {
        1 {
            $parts[0]++
            $parts[1] = 0
            $parts[2] = 0
        }
        2 {
            $parts[1]++
            $parts[2] = 0
        }
        3 {
            $parts[2]++
        }
        default {
            throw "Posición de bump inválida: $Position"
        }
    }
    return ($parts -join '.')
}

function Set-ProjectVersion {
    param(
        [string]$InitFile,
        [string]$InstallerFile,
        [string]$NewVersion
    )

    $initContent = Get-Content -Raw -Path $InitFile
    $initUpdated = [regex]::Replace($initContent, '__version__\s*=\s*"\d+\.\d+\.\d+"', "__version__ = `"$NewVersion`"")
    Set-Content -Path $InitFile -Value $initUpdated -Encoding UTF8

    $installerContent = Get-Content -Raw -Path $InstallerFile
    $installerUpdated = [regex]::Replace($installerContent, '!define APP_VERSION "\d+\.\d+\.\d+"', "!define APP_VERSION `"$NewVersion`"")
    $appBuild = "$NewVersion.0"
    $installerUpdated = [regex]::Replace($installerUpdated, '!define APP_BUILD "\d+\.\d+\.\d+\.\d+"', "!define APP_BUILD `"$appBuild`"")
    Set-Content -Path $InstallerFile -Value $installerUpdated -Encoding UTF8
}

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$projectRoot = Resolve-Path (Join-Path $scriptDir "..")
Set-Location $projectRoot

$initFile = Join-Path $projectRoot "src\agent_printer\__init__.py"
$installerScript = Join-Path $projectRoot "agent_printer_installer.nsi"

foreach ($raw in ($RemainingArgs | Where-Object { $_ })) {
    switch ($raw) {
        '--1' { if ($Bump -ne 0 -and $Bump -ne 1) { throw "Conflicto de bump: usa solo una opción." }; $Bump = 1 }
        '--2' { if ($Bump -ne 0 -and $Bump -ne 2) { throw "Conflicto de bump: usa solo una opción." }; $Bump = 2 }
        '--3' { if ($Bump -ne 0 -and $Bump -ne 3) { throw "Conflicto de bump: usa solo una opción." }; $Bump = 3 }
        default { throw "Argumento no reconocido: $raw. Usa -Version x.y.z, -Bump 1|2|3 o --1/--2/--3." }
    }
}

$currentVersion = Get-ProjectVersion -InitFile $initFile

if (-not [string]::IsNullOrWhiteSpace($Version) -and $Bump -ne 0) {
    throw "No uses -Version y -Bump al mismo tiempo. Elige una opción."
}

if ([string]::IsNullOrWhiteSpace($Version)) {
    if ($Bump -eq 0) {
        $Bump = 3
    }
    $Version = Get-BumpedVersion -CurrentVersion $currentVersion -Position $Bump
}

Write-Host "Versión actual: $currentVersion"
Write-Host "Versión objetivo: $Version"

Write-Host "[1/6] Limpiando artefactos anteriores..."
if (Test-Path "build") { Remove-Item -Recurse -Force "build" }
if (Test-Path "dist") { Remove-Item -Recurse -Force "dist" }
Get-ChildItem -Path $projectRoot -Filter "AgentPrinter_Setup_*.exe" -File -ErrorAction SilentlyContinue | Remove-Item -Force
Get-ChildItem -Path $projectRoot -Filter "AgentPrinter_Setup_v*.exe" -File -ErrorAction SilentlyContinue | Remove-Item -Force
Get-ChildItem -Path $projectRoot -Filter "AgentPrinter_Setup_*.exe.sha256" -File -ErrorAction SilentlyContinue | Remove-Item -Force
Get-ChildItem -Path $projectRoot -Filter "AgentPrinter_Setup_v*.exe.sha256" -File -ErrorAction SilentlyContinue | Remove-Item -Force

Write-Host "[2/6] Actualizando versión del proyecto..."
Set-ProjectVersion -InitFile $initFile -InstallerFile $installerScript -NewVersion $Version

Write-Host "[3/6] Compilando ejecutable con PyInstaller..."
$pythonCmd = Join-Path $projectRoot "venv\Scripts\python.exe"
if (-not (Test-Path $pythonCmd)) {
    $pythonCmd = "python"
}

try {
    & $pythonCmd -m PyInstaller --clean --noconfirm agent_printer.spec
}
catch {
    throw "No se pudo ejecutar PyInstaller. Instálalo con: pip install pyinstaller"
}

if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller falló. Instálalo/actualízalo con: pip install pyinstaller"
}

$distExe = Join-Path $projectRoot "dist\agent_printer\agent_printer.exe"
if (-not (Test-Path $distExe)) {
    throw "No se generó el ejecutable esperado: $distExe"
}

Write-Host "[4/6] Generando instalador NSIS versión $Version..."
if (-not (Test-Path "favicon.ico")) { throw "No existe favicon.ico en la raíz del proyecto." }
if (-not (Test-Path "logo.svg")) { throw "No existe logo.svg en la raíz del proyecto." }

$makensisCmd = Get-Command makensis -ErrorAction SilentlyContinue
if (-not $makensisCmd) {
    $fallbackPaths = @(
        "C:\Program Files (x86)\NSIS\makensis.exe",
        "C:\Program Files\NSIS\makensis.exe"
    )
    foreach ($candidate in $fallbackPaths) {
        if (Test-Path $candidate) {
            $makensisCmd = @{ Path = $candidate }
            break
        }
    }
}

if (-not $makensisCmd) {
    throw "No se encontró 'makensis'. Instala NSIS y agrega makensis al PATH o en C:\Program Files (x86)\NSIS\."
}

& $makensisCmd.Path "/DAPP_VERSION=$Version" "/DAPP_BUILD=$Version.0" $installerScript

$installerPath = Join-Path $projectRoot "AgentPrinter_Setup_v$Version.exe"
if (-not (Test-Path $installerPath)) {
    throw "No se generó el instalador esperado: $installerPath"
}

Write-Host "[5/6] Generando hash SHA256..."
$installerHash = (Get-FileHash -Algorithm SHA256 -Path $installerPath).Hash
$shaPath = "$installerPath.sha256"
"$installerHash  $([System.IO.Path]::GetFileName($installerPath))" | Set-Content -Path $shaPath -Encoding ASCII

Write-Host "[6/6] Empaquetando carpeta release..."
$releaseDir = Join-Path $projectRoot (Join-Path "exe" $Version)
New-Item -Path $releaseDir -ItemType Directory -Force | Out-Null
Copy-Item -Path $installerPath -Destination (Join-Path $releaseDir (Split-Path -Leaf $installerPath)) -Force
Copy-Item -Path $shaPath -Destination (Join-Path $releaseDir (Split-Path -Leaf $shaPath)) -Force

Write-Host "[OK] Build listo"
Write-Host "- Binario: $distExe"
Write-Host "- Instalador: $installerPath"
Write-Host "- Hash: $shaPath"
Write-Host "- Release dir: $releaseDir"
