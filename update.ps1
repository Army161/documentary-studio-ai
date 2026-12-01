<#
.SYNOPSIS
  Documentary Studio AI v1.0.0 — Safe Update Script (preserves all projects, media, and SQLite DB).
#>
$ErrorActionPreference = "Stop"
Push-Location $PSScriptRoot
try {
  Write-Host "Checking Git repository status..." -ForegroundColor Cyan
  git status -s
  Write-Host "Backing up SQLite database before updating..." -ForegroundColor Cyan
  & (Join-Path $PSScriptRoot "backup.ps1")
  Write-Host "Re-applying Python dependencies and Alembic migrations..." -ForegroundColor Cyan
  & (Join-Path $PSScriptRoot ".venv\Scripts\pip.exe") install -r "backend\requirements.txt"
  & (Join-Path $PSScriptRoot ".venv\Scripts\alembic.exe") -c "backend\alembic.ini" upgrade head
  Write-Host "[OK] Update completed without altering user media." -ForegroundColor Green
} finally {
  Pop-Location
}
