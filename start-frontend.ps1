$ErrorActionPreference = "Stop"
Set-Location -Path "$PSScriptRoot\frontend"
Write-Host "Starting CausalTwin Next.js Frontend on http://localhost:3000 ..." -ForegroundColor Cyan
npm run dev
