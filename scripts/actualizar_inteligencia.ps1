# Ejecutar desde PowerShell dentro de la carpeta raíz de GuardDNS.
# Define las claves solo en la sesión actual; no las escribas en este archivo.
$ErrorActionPreference = 'Stop'
$ml = Join-Path $PSScriptRoot '..\ml-service'
Push-Location $ml
try {
    .\.venv\Scripts\python.exe download_data.py
    if ($LASTEXITCODE -ne 0) { throw 'Falló download_data.py' }
    .\.venv\Scripts\python.exe build_dataset.py
    if ($LASTEXITCODE -ne 0) { throw 'Falló build_dataset.py' }
    $backup = Join-Path $ml ('models\backup_' + (Get-Date -Format 'yyyyMMdd_HHmmss'))
    New-Item -ItemType Directory -Force -Path $backup | Out-Null
    Copy-Item 'models\guarddns_model.joblib' $backup -ErrorAction SilentlyContinue
    Copy-Item 'models\metrics.json' $backup -ErrorAction SilentlyContinue
    .\.venv\Scripts\python.exe train.py
    if ($LASTEXITCODE -ne 0) { throw 'Falló train.py' }
} finally { Pop-Location }
