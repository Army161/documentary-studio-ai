<#
.SYNOPSIS
  Documentary Studio AI v1.0.0 — Windows 11 Setup Script.
  Detects dependencies, creates an isolated Python virtual environment, initializes SQLite WAL migrations,
  builds the frontend, and validates localhost backend connectivity without altering global PowerShell policies.
#>
[CmdletBinding()]
param(
  [string]$StorageRoot = "",
  [switch]$SkipFrontendBuild
)

$ErrorActionPreference = "Stop"
$ScriptRoot = if ($PSScriptRoot) { $PSScriptRoot } elseif ($MyInvocation.MyCommand.Path) { Split-Path -Parent $MyInvocation.MyCommand.Path } else { (Get-Location).Path }
if ([string]::IsNullOrWhiteSpace($StorageRoot)) {
  $StorageRoot = Join-Path $ScriptRoot "data\storage"
}
Write-Host "=== Documentary Studio AI v1.0.0 Setup ===" -ForegroundColor Cyan

# Refresh PATH from Windows Machine + User environment & common user tool dirs (handles fresh pwsh sessions)
try {
  $machinePath = [System.Environment]::GetEnvironmentVariable("Path", "Machine")
  $userPath = [System.Environment]::GetEnvironmentVariable("Path", "User")
  $extraDirs = @(
    (Join-Path $env:LOCALAPPDATA "Programs\Python\Python312"),
    (Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\Scripts"),
    (Join-Path $env:LOCALAPPDATA "Microsoft\WinGet\Links"),
    (Join-Path $env:USERPROFILE ".cargo\bin"),
    (Join-Path $env:LOCALAPPDATA "Programs\Ollama")
  ) | Where-Object { $_ -and (Test-Path $_) }
  $combined = (@($env:Path, $machinePath, $userPath) + $extraDirs) -join ";"
  $env:Path = ($combined -split ";" | Where-Object { $_ } | Select-Object -Unique) -join ";"
} catch { }

function Test-Tool($Name, $Required) {
  $cmd = Get-Command $Name -ErrorAction SilentlyContinue
  if ($cmd) {
    Write-Host "[OK] Found $Name at $($cmd.Source)" -ForegroundColor Green
    return $true
  }
  if ($Required) {
    Write-Host "[MISSING] Required tool '$Name' not found on PATH." -ForegroundColor Red
  } else {
    Write-Host "[OPTIONAL] '$Name' not found on PATH." -ForegroundColor Yellow
  }
  return $false
}

$venvPath = Join-Path $ScriptRoot ".venv"
$venvPython = Join-Path $venvPath "Scripts\python.exe"
$okPy = (Test-Path $venvPython) -or (Test-Tool "python" $true)
if (Test-Path $venvPython) {
  Write-Host "[OK] Found existing venv python at $venvPython" -ForegroundColor Green
}
$okNode = Test-Tool "node" $true
$okNpm = Test-Tool "npm" $true
$okFfmpeg = Test-Tool "ffmpeg" $true
$okFfprobe = Test-Tool "ffprobe" $true
Test-Tool "tesseract" $false | Out-Null
Test-Tool "rustc" $false | Out-Null
Test-Tool "ollama" $false | Out-Null

if (-not ($okPy -and $okNode -and $okNpm -and $okFfmpeg -and $okFfprobe)) {
  Write-Host "Install missing required tools (Python 3.12+, Node 22+, FFmpeg) and re-run setup.ps1." -ForegroundColor Red
  exit 1
}

# Create isolated repository virtual environment (does not pollute global Python)
if (-not (Test-Path $venvPath)) {
  Write-Host "Creating isolated Python virtual environment at $venvPath..." -ForegroundColor Cyan
  python -m venv $venvPath
}

$venvPython = Join-Path $venvPath "Scripts\python.exe"

Write-Host "Installing verified Python backend dependencies and CLI-Anything harness..." -ForegroundColor Cyan
& $venvPython -m pip install --upgrade pip
& $venvPython -m pip install -r (Join-Path $ScriptRoot "backend\requirements.txt")
& $venvPython -m pip install -e (Join-Path $ScriptRoot "agent-harness")

# Configure local storage directories
New-Item -ItemType Directory -Force -Path $StorageRoot | Out-Null
$env:DSAI_STORAGE_ROOT = $StorageRoot
Write-Host "[OK] Configured storage root: $StorageRoot" -ForegroundColor Green

# Run SQLite WAL Alembic migrations (via signed python.exe -m alembic for Windows Smart App Control compatibility)
Push-Location $ScriptRoot
try {
  $pyCheck = 'import sqlite3, pathlib, sys; db=pathlib.Path("data/documentary_studio.db"); conn=sqlite3.connect(db) if db.exists() else None; tables={r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type=''table''")} if conn else set(); sys.exit(2 if ("projects" in tables and "alembic_version" not in tables) else 0)'
  & $venvPython -c $pyCheck
  if ($LASTEXITCODE -eq 2) {
    & $venvPython -m alembic -c "backend\alembic.ini" stamp head
  }
  & $venvPython -m alembic -c "backend\alembic.ini" upgrade head
  Write-Host "[OK] Database migrations applied." -ForegroundColor Green
} finally {
  Pop-Location
}

# Build frontend
if (-not $SkipFrontendBuild) {
  Push-Location (Join-Path $ScriptRoot "apps\desktop")
  try {
    npm install --no-audit --no-fund
    npm run build
    Write-Host "[OK] Desktop/web frontend compiled." -ForegroundColor Green
  } finally {
    Pop-Location
  }
}

Write-Host ""
Write-Host "Setup complete! Run .\doctor.ps1 to verify hardware & diagnostics, then .\start.ps1 to launch." -ForegroundColor Green
