param([switch]$Validation, [int]$Port = 5050)
$ErrorActionPreference = 'Stop'
$raizRs = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $raizRs
$pythonRs = Join-Path $raizRs 'venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $pythonRs)) { throw 'Ambiente virtual validado não encontrado.' }
$env:FLASK_DEBUG = '0'
$env:PYTHONIOENCODING = 'utf-8'
$env:PYGAME_HIDE_SUPPORT_PROMPT = '1'
$env:HOST = '0.0.0.0'
$env:PORT = [string]$Port
if ($Validation) {
    $estadoRs = Get-Content -LiteralPath (Join-Path $raizRs 'private_runtime\validation_state.json') -Raw | ConvertFrom-Json
    if ($estadoRs.validation_database -notlike 'SistemaRS_Validation_*') { throw 'Banco de validação inválido.' }
    $env:RS_DATABASE = $estadoRs.validation_database
    $env:RS_APP_MODULE = 'private_runtime.staging_app'
    $env:RS_TEMPLATE_DIR = Join-Path $raizRs 'private_runtime\staging_templates'
    $env:HOST = '127.0.0.1'
} else {
    Remove-Item Env:RS_DATABASE -ErrorAction SilentlyContinue
    Remove-Item Env:RS_APP_MODULE -ErrorAction SilentlyContinue
    Remove-Item Env:RS_TEMPLATE_DIR -ErrorAction SilentlyContinue
}
$sufixoRs = if ($Validation) { 'validation' } else { 'production' }
$logsRs = Join-Path $raizRs 'private_runtime\logs'
$saidaRs = Join-Path $logsRs ($sufixoRs + '_stdout.log')
$erroRs = Join-Path $logsRs ($sufixoRs + '_stderr.log')
foreach ($arquivoLogRs in @($saidaRs,$erroRs)) {
    if (Test-Path -LiteralPath $arquivoLogRs) {
        $arquivoLogRsInfo = Get-Item -LiteralPath $arquivoLogRs
        if ($arquivoLogRsInfo.Length -gt 1MB) {
            $arquivoAnteriorRs = $arquivoLogRs + '.' + (Get-Date -Format 'yyyyMMdd_HHmmss')
            Move-Item -LiteralPath $arquivoLogRs -Destination $arquivoAnteriorRs -ErrorAction Stop
        }
    }
}
$tentativasRs = 0
while ($true) {
    foreach ($arquivoLogRs in @($saidaRs,$erroRs)) {
        if ((Test-Path -LiteralPath $arquivoLogRs) -and (Get-Item -LiteralPath $arquivoLogRs).Length -gt 0) {
            Move-Item -LiteralPath $arquivoLogRs -Destination ($arquivoLogRs + '.' + (Get-Date -Format 'yyyyMMdd_HHmmss_fff')) -ErrorAction Stop
        }
    }
    $inicioRs = Get-Date
    $servidorRs = Start-Process -FilePath $pythonRs -ArgumentList @('-u','server.py') -WorkingDirectory $raizRs -WindowStyle Hidden -RedirectStandardOutput $saidaRs -RedirectStandardError $erroRs -PassThru -Wait
    if ($servidorRs.ExitCode -eq 0) { exit 0 }
    if (((Get-Date) - $inicioRs).TotalMinutes -ge 5) { $tentativasRs = 0 }
    if ($tentativasRs -ge 3) {
        Add-Content -LiteralPath (Join-Path $logsRs 'supervisor.log') -Value ((Get-Date -Format o) + ' ' + $sufixoRs + ' exhausted 3 restarts; exit=' + $servidorRs.ExitCode)
        exit 1
    }
    $tentativasRs++
    Add-Content -LiteralPath (Join-Path $logsRs 'supervisor.log') -Value ((Get-Date -Format o) + ' ' + $sufixoRs + ' failure=' + $servidorRs.ExitCode + '; restart=' + $tentativasRs + '/3 in 60 seconds')
    Start-Sleep -Seconds 60
}
