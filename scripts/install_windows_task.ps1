param([switch]$Validation, [int]$Port = 5050)
$ErrorActionPreference = 'Stop'
$raizRs = Split-Path -Parent $PSScriptRoot
$nomeTarefaRs = if ($Validation) { 'SistemaRS-Validation' } else { 'SistemaRS' }
$sidServicoRs = '*S-1-5-19'
# File grants avoid rewriting ACLs of virtual environments and 220k archives.
foreach ($codigoRs in @(Get-ChildItem -LiteralPath $raizRs -File -Filter '*.py') + @(Get-Item -LiteralPath (Join-Path $raizRs '.env'))) {
    & icacls $codigoRs.FullName /grant ($sidServicoRs + ':(R)') /Q | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Falha ao conceder leitura dos arquivos do serviço.' }
}
foreach ($relativoRs in @('private_runtime\logs','private_runtime\recovery','private_runtime\validation_recovery','static\uploads','static\temp')) {
    $pastaRs = Join-Path $raizRs $relativoRs
    New-Item -ItemType Directory -Path $pastaRs -Force | Out-Null
    & icacls $pastaRs /grant ($sidServicoRs + ':(OI)(CI)(M)') /Q | Out-Null
    if ($LASTEXITCODE -ne 0) { throw ('Falha na permissão de escrita: ' + $relativoRs) }
}
$scriptRs = Join-Path $raizRs 'scripts\run_windows.ps1'
$argumentosRs = '-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "' + $scriptRs + '" -Port ' + $Port
if ($Validation) { $argumentosRs += ' -Validation' }
$acaoRs = New-ScheduledTaskAction -Execute "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" -Argument $argumentosRs -WorkingDirectory $raizRs
$gatilhoRs = New-ScheduledTaskTrigger -AtStartup
$gatilhoRs.Delay = 'PT30S'
$principalRs = New-ScheduledTaskPrincipal -UserId 'S-1-5-19' -LogonType ServiceAccount -RunLevel Limited
$configuracaoRs = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName $nomeTarefaRs -Action $acaoRs -Trigger $gatilhoRs -Principal $principalRs -Settings $configuracaoRs -Description 'Sistema RS: Socket.IO sem debug/reloader, instância única e reinício supervisionado.' -Force | Out-Null
Export-ScheduledTask -TaskName $nomeTarefaRs | Set-Content -LiteralPath (Join-Path $raizRs ('private_runtime\deployments\' + $nomeTarefaRs + '.xml')) -Encoding UTF8
Write-Output ('Tarefa registrada: ' + $nomeTarefaRs + '. Início automático após 30 segundos do boot; até 3 reinícios com intervalo de 1 minuto.')
