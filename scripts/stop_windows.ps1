param([switch]$Validation, [int]$Port = 5050)
$ErrorActionPreference = 'Stop'
$raizRs = Split-Path -Parent $PSScriptRoot
$nomeTarefaRs = if ($Validation) { 'SistemaRS-Validation' } else { 'SistemaRS' }
$ouvinteRs = Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue
$processosRs = @()
if ($ouvinteRs) {
    $servidorRs = Get-CimInstance Win32_Process -Filter ('ProcessId=' + $ouvinteRs.OwningProcess)
    if ($servidorRs.CommandLine -notmatch 'server\.py' -or -not $servidorRs.ExecutablePath.StartsWith($raizRs, [StringComparison]::OrdinalIgnoreCase)) {
        throw 'A porta pertence a outro processo; nenhuma tarefa foi encerrada.'
    }
    $processosRs += $servidorRs.ProcessId
    $paiRs = Get-CimInstance Win32_Process -Filter ('ProcessId=' + $servidorRs.ParentProcessId)
    if ($paiRs -and $paiRs.ExecutablePath -eq (Join-Path $raizRs 'venv\Scripts\python.exe')) { $processosRs += $paiRs.ProcessId }
}
Stop-ScheduledTask -TaskName $nomeTarefaRs -ErrorAction SilentlyContinue
foreach ($processoRs in $processosRs) { Stop-Process -Id $processoRs -Force -ErrorAction SilentlyContinue }
