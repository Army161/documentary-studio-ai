<#
.SYNOPSIS
  Documentary Studio AI v1.0.0 — Launch Script (localhost-only 127.0.0.1:8742).
#>
[CmdletBinding()]
param(
  [int]$Port = 8742,
  [switch]$NoBrowser
)

$ErrorActionPreference = "Stop"
$venvPython = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
  Write-Host "Virtual environment not found. Run .\setup.ps1 first." -ForegroundColor Red
  exit 1
}

$env:DSAI_PORT = "$Port"
$url = "http://127.0.0.1:$Port"
Write-Host "Starting Documentary Studio AI backend strictly on $url ..." -ForegroundColor Cyan

if (-not $NoBrowser) {
  Start-Job -ScriptBlock {
    param($targetUrl)
    Start-Sleep -Seconds 2
    Start-Process $targetUrl
  } -ArgumentList $url | Out-Null
}

Push-Location $PSScriptRoot
try {
  & $venvPython -m uvicorn backend.main:app --host 127.0.0.1 --port $Port
} finally {
  Pop-Location
}
