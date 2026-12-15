<#
.SYNOPSIS
    One-command local startup script for CardioTrace ECG Simulation Studio (Windows PowerShell).
.DESCRIPTION
    Starts the FastAPI backend (http://127.0.0.1:8000) serving both the API and the built
    Lumin React frontend, or optionally runs Vite dev server alongside FastAPI when -Dev is set.
#>
param(
    [switch]$Dev,
    [int]$BackendPort = 8000,
    [int]$FrontendPort = 5173
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

$PythonExe = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $PythonExe)) {
    Write-Host "Creating Python virtual environment (.venv)..." -ForegroundColor Cyan
    if (Get-Command py -ErrorAction SilentlyContinue) {
        py -3.12 -m venv .venv
    } else {
        python -m venv .venv
    }
    & $PythonExe -m pip install --upgrade pip
    & $PythonExe -m pip install -r requirements.txt
}

$FrontendDir = Join-Path $Root "frontend"
$DistIndex = Join-Path $FrontendDir "dist\index.html"

if (-not (Test-Path (Join-Path $FrontendDir "node_modules"))) {
    Write-Host "Installing frontend dependencies..." -ForegroundColor Cyan
    Push-Location $FrontendDir
    npm install --no-audit --no-fund
    Pop-Location
}

if ($Dev) {
    Write-Host "Starting CardioTrace in development mode..." -ForegroundColor Green
    Write-Host "  Backend API : http://127.0.0.1:$BackendPort"
    Write-Host "  Frontend UI : http://127.0.0.1:$FrontendPort"
    $backendProc = Start-Process -FilePath $PythonExe -ArgumentList @(
        "-m", "uvicorn", "backend.app:app",
        "--host", "127.0.0.1", "--port", "$BackendPort", "--reload"
    ) -WorkingDirectory $Root -PassThru
    try {
        Push-Location $FrontendDir
        npm run dev -- --host 127.0.0.1 --port $FrontendPort
    } finally {
        Pop-Location
        if ($backendProc -and -not $backendProc.HasExited) {
            Stop-Process -Id $backendProc.Id -Force
        }
    }
} else {
    if (-not (Test-Path $DistIndex)) {
        Write-Host "Building frontend production bundle..." -ForegroundColor Cyan
        Push-Location $FrontendDir
        npm run build
        Pop-Location
    }
    Write-Host "Starting CardioTrace ECG Simulation Studio..." -ForegroundColor Green
    Write-Host "  Open in browser: http://127.0.0.1:$BackendPort" -ForegroundColor Yellow
    Write-Host "  Press Ctrl+C to stop."
    & $PythonExe -m uvicorn backend.app:app --host 127.0.0.1 --port $BackendPort
}
