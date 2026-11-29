$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$dns = Join-Path $root 'dns-gateway'
Set-Location $dns
if (-not $env:GUARDDNS_API_KEY) { throw 'Define GUARDDNS_API_KEY con la misma clave usada por ml-service.' }
if (-not $env:GUARDNS_DNS_HOST) { $env:GUARDNS_DNS_HOST = '127.0.0.1' }
if (-not $env:GUARDNS_DNS_PORT) { $env:GUARDNS_DNS_PORT = '5353' }
if (-not $env:GUARDDNS_UPSTREAM) { $env:GUARDDNS_UPSTREAM = '1.1.1.1:53,8.8.8.8:53' }
if (-not $env:GUARDDNS_AI_URL) { $env:GUARDDNS_AI_URL = 'http://127.0.0.1:8000' }
if (-not $env:GUARDDNS_AI_TIMEOUT) { $env:GUARDDNS_AI_TIMEOUT = '3.0' }
if (-not $env:GUARDDNS_POLICY) { $env:GUARDDNS_POLICY = 'balanced' }
if (-not $env:GUARDDNS_LOG_URL) { $env:GUARDDNS_LOG_URL = 'http://127.0.0.1/guarddns-xampp/api/log_dns.php' }
if (-not $env:GUARDDNS_LOG_API_KEY) { Write-Warning 'GUARDDNS_LOG_API_KEY no configurada: la bitácora autenticada puede fallar.' }
.\.venv\Scripts\python.exe dns_gateway.py
