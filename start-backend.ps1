$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot
Write-Host "Starting CausalTwin FastAPI Backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
& "$PSScriptRoot\backend\.venv\Scripts\python.exe" -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
