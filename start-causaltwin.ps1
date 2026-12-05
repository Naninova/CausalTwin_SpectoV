param(
    [switch]$Stop
)

$ErrorActionPreference = "Stop"
$Root = $PSScriptRoot
$StateFile = Join-Path $Root ".causaltwin-pids.json"
$LogDir = Join-Path $env:TEMP "causaltwin-logs"
$PythonExe = Join-Path $Root "backend\.venv\Scripts\python.exe"

function Test-PortListening {
    param([int]$Port)
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $iar = $client.BeginConnect("127.0.0.1", $Port, $null, $null)
        $wait = $iar.AsyncWaitHandle.WaitOne(250, $false)
        if ($wait -and $client.Connected) {
            $client.EndConnect($iar) | Out-Null
            return $true
        }
        return $false
    } catch {
        return $false
    } finally {
        $client.Close()
    }
}

function Stop-ProcessTree {
    param([int]$ParentPid)
    try {
        $proc = Get-Process -Id $ParentPid -ErrorAction SilentlyContinue
        if ($null -eq $proc) { return }
        & taskkill /PID $ParentPid /T /F | Out-Null
    } catch {
        # Process already exited
    }
}

function Wait-Http200 {
    param(
        [string]$Url,
        [string]$Label,
        [int]$TimeoutSeconds = 60
    )
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        try {
            $resp = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 3
            if ($resp.StatusCode -eq 200) {
                Write-Host "[READY] $Label -> $Url (HTTP 200)" -ForegroundColor Green
                return $true
            }
        } catch {
            Start-Sleep -Milliseconds 700
        }
    }
    Write-Host "[TIMEOUT] $Label did not respond HTTP 200 within ${TimeoutSeconds}s ($Url)" -ForegroundColor Red
    return $false
}

if ($Stop) {
    if (-not (Test-Path $StateFile)) {
        Write-Host "No launcher state file found at $StateFile. Nothing to stop." -ForegroundColor Yellow
        exit 0
    }
    $entries = Get-Content -Path $StateFile -Raw | ConvertFrom-Json
    foreach ($entry in $entries) {
        Write-Host "Stopping $($entry.name) (PID $($entry.pid))..." -ForegroundColor Cyan
        Stop-ProcessTree -ParentPid ([int]$entry.pid)
    }
    Remove-Item -Path $StateFile -Force -ErrorAction SilentlyContinue
    Write-Host "All launcher-owned CausalTwin processes stopped." -ForegroundColor Green
    exit 0
}

if (-not (Test-Path $PythonExe)) {
    throw "Python virtual environment not found at $PythonExe"
}

New-Item -ItemType Directory -Path $LogDir -Force | Out-Null

$existingOwned = @()
if (Test-Path $StateFile) {
    try {
        $parsed = Get-Content -Path $StateFile -Raw | ConvertFrom-Json
        if ($parsed -is [System.Array]) {
            $existingOwned = $parsed
        } elseif ($null -ne $parsed) {
            $existingOwned = @($parsed)
        }
    } catch {
        $existingOwned = @()
    }
}

$tracked = New-Object System.Collections.ArrayList
foreach ($item in $existingOwned) {
    if ($null -eq $item -or $null -eq $item.pid) { continue }
    $p = Get-Process -Id ([int]$item.pid) -ErrorAction SilentlyContinue
    if ($null -ne $p) {
        [void]$tracked.Add($item)
    }
}

$services = @(
    @{
        name = "Original Backend (8000)"
        port = 8000
        file = $PythonExe
        args = @("-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", "8000")
        cwd  = $Root
        url  = "http://127.0.0.1:8000/api/health"
        log  = "backend-8000"
    },
    @{
        name = "Extension Backend (8001)"
        port = 8001
        file = $PythonExe
        args = @("-m", "uvicorn", "extensions.temporal_failure_intelligence.api.app:app", "--host", "127.0.0.1", "--port", "8001")
        cwd  = $Root
        url  = "http://127.0.0.1:8001/api/temporal-intelligence/health"
        log  = "extension-8001"
    },
    @{
        name = "Unified Frontend (3000)"
        port = 3000
        file = "cmd.exe"
        args = @("/c", "npm", "run", "dev")
        cwd  = (Join-Path $Root "frontend")
        url  = "http://localhost:3000"
        log  = "frontend-3000"
    }
)

Write-Host "Starting CausalTwin 2.0 Unified Platform (3 services)..." -ForegroundColor Cyan
$env:CT_DISABLE_SAMPLE_SEED = "true"
foreach ($svc in $services) {
    if (Test-PortListening -Port $svc.port) {
        Write-Host "[SKIP] $($svc.name) already listening on port $($svc.port)." -ForegroundColor Yellow
        continue
    }
    $outLog = Join-Path $LogDir "$($svc.log).out.log"
    $errLog = Join-Path $LogDir "$($svc.log).err.log"
    $proc = Start-Process -FilePath $svc.file -ArgumentList $svc.args -WorkingDirectory $svc.cwd `
        -RedirectStandardOutput $outLog -RedirectStandardError $errLog -WindowStyle Hidden -PassThru
    Write-Host "[STARTED] $($svc.name) (PID $($proc.Id))" -ForegroundColor Cyan
    [void]$tracked.Add([PSCustomObject]@{
        name = $svc.name
        port = $svc.port
        pid  = $proc.Id
    })
}

$tracked | ConvertTo-Json -Depth 3 | Set-Content -Path $StateFile -Encoding UTF8

$allReady = $true
foreach ($svc in $services) {
    $ok = Wait-Http200 -Url $svc.url -Label $svc.name -TimeoutSeconds 60
    if (-not $ok) { $allReady = $false }
}

if ($allReady) {
    Write-Host ""
    Write-Host "CausalTwin 2.0 Unified Platform is ready:" -ForegroundColor Green
    Write-Host "  Unified Dashboard:    http://localhost:3000"
    Write-Host "  Original API Health:  http://127.0.0.1:8000/api/health"
    Write-Host "  Extension API Health: http://127.0.0.1:8001/api/temporal-intelligence/health"
    Write-Host "To stop launcher-owned services: .\start-causaltwin.ps1 -Stop"
    exit 0
} else {
    Write-Host "One or more services failed readiness checks. Inspect logs in $LogDir" -ForegroundColor Red
    exit 1
}
