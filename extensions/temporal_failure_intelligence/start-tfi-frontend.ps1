$ErrorActionPreference = "Stop"
Set-Location -Path (Join-Path $PSScriptRoot "frontend")
Write-Host "Starting CausalTwin 2.0 Temporal Intelligence Frontend on http://127.0.0.1:3001 ..." -ForegroundColor Cyan
npm run dev
