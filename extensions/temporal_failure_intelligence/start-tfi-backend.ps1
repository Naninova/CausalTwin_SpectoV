$ErrorActionPreference = "Stop"
$root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
Set-Location -Path $root
Write-Host "Starting CausalTwin 2.0 Temporal Intelligence Backend on http://127.0.0.1:8001 ..." -ForegroundColor Cyan
& "$root\backend\.venv\Scripts\python.exe" -m uvicorn extensions.temporal_failure_intelligence.api.app:app --host 127.0.0.1 --port 8001 --reload
