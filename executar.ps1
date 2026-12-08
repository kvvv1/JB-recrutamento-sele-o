param([int]$Port = 5050)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$tarefaRs = Get-ScheduledTask -TaskName 'SistemaRS' -ErrorAction SilentlyContinue
if ($tarefaRs) {
    Start-ScheduledTask -TaskName 'SistemaRS'
    Write-Host 'Servidor supervisionado pelo Agendador do Windows (tarefa SistemaRS).'
} else {
    & (Join-Path $PSScriptRoot 'scripts\run_windows.ps1') -Port $Port
}
