param(
    [Parameter(ValueFromRemainingArguments = $true)][string[]]$Args
)

$ErrorActionPreference = "Stop"
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$buildScript = Join-Path $scriptDir "build_release.ps1"

if (-not (Test-Path $buildScript)) {
    throw "No se encontró build_release.ps1 en $scriptDir"
}

& $buildScript -Bump 3 @Args
