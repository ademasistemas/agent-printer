$ErrorActionPreference = "SilentlyContinue"

$taskName = "AgentPrinter"
if (Get-ScheduledTask -TaskName $taskName) {
    Unregister-ScheduledTask -TaskName $taskName -Confirm:$false
    Write-Host "Tarea '$taskName' removida."
} else {
    Write-Host "Tarea '$taskName' no existe."
}
