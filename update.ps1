<#
.SYNOPSIS
  Documentary Studio AI v1.0.0 — Safe Update Script (preserves all projects, media, and SQLite DB).
#>
$ErrorActionPreference = "Stop"
$ScriptRoot = if ($PSScriptRoot) { $PSScriptRoot } elseif ($MyInvocation.MyCommand.Path) { Split-Path -Parent $MyInvocation.MyCommand.Path } else { (Get-Location).Path }
Push-Location $ScriptRoot
try {
  Write-Host "Checking Git repository status..." -ForegroundColor Cyan
  git status -s
  Write-Host "Backing up SQLite database before updating..." -ForegroundColor Cyan
  & (Join-Path $ScriptRoot "backup.ps1")
  Write-Host "Re-applying Python dependencies and Alembic migrations..." -ForegroundColor Cyan
  & (Join-Path $ScriptRoot ".venv\Scripts\python.exe") -m pip install -r "backend\requirements.txt"
  & (Join-Path $ScriptRoot ".venv\Scripts\python.exe") -m alembic -c "backend\alembic.ini" upgrade head
  Write-Host "[OK] Update completed without altering user media." -ForegroundColor Green
} finally {
  Pop-Location
}
