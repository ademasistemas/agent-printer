param(
    [Parameter(Mandatory=$true)][string]$InstallDir,
    [Parameter(Mandatory=$true)][string]$ConfigDir
)

$ErrorActionPreference = "Stop"

$exePath = Join-Path $InstallDir "agent_printer.exe"
if (-not (Test-Path $exePath)) {
    throw "No se encontró ejecutable: $exePath"
}

$taskName = "AgentPrinter"
$action = New-ScheduledTaskAction -Execute $exePath -Argument "--config `"$ConfigDir\config.yaml`" --mode worker"
$trigger = New-ScheduledTaskTrigger -AtLogOn
$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Highest
$settings = New-ScheduledTaskSettingsSet -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries

if (Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue) {
    Unregister-ScheduledTask -TaskName $taskName -Confirm:$false
}

Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Principal $principal -Settings $settings
Start-ScheduledTask -TaskName $taskName

Write-Host "Tarea programada '$taskName' instalada correctamente."
