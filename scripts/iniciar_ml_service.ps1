$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$ml = Join-Path $root 'ml-service'
Set-Location $ml
if (-not $env:GUARDDNS_API_KEY) { throw 'Define GUARDDNS_API_KEY antes de iniciar.' }
if (-not $env:GUARDDNS_REPUTATION_TIMEOUT) { $env:GUARDDNS_REPUTATION_TIMEOUT = '1.8' }
if (-not $env:GUARDDNS_REPUTATION_TTL) { $env:GUARDDNS_REPUTATION_TTL = '21600' }
if (-not $env:GUARDDNS_REPUTATION_MIN_SCORE) { $env:GUARDDNS_REPUTATION_MIN_SCORE = '0.40' }
if (-not $env:GUARDDNS_MODEL_BLOCK_MIN) { $env:GUARDDNS_MODEL_BLOCK_MIN = '0.97' }
.\.venv\Scripts\python.exe -m uvicorn api_server:app --host 127.0.0.1 --port 8000
