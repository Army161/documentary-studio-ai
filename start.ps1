<#
.SYNOPSIS
  Documentary Studio AI v1.0.0 — Launch Script (localhost-only 127.0.0.1:8742) with automatic local Ollama daemon check.
#>
[CmdletBinding()]
param(
  [int]$Port = 8742,
  [switch]$NoBrowser,
  [switch]$SkipOllama
)

$ErrorActionPreference = "Stop"
$ScriptRoot = if ($PSScriptRoot) { $PSScriptRoot } elseif ($MyInvocation.MyCommand.Path) { Split-Path -Parent $MyInvocation.MyCommand.Path } else { (Get-Location).Path }
$venvPython = Join-Path $ScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
  Write-Host "Virtual environment not found. Run .\setup.ps1 first." -ForegroundColor Red
  exit 1
}

# Automatically bring up local Ollama daemon if installed and not yet listening
if (-not $SkipOllama) {
  $ollamaExe = $null
  $ollamaCmd = Get-Command ollama -ErrorAction SilentlyContinue
  if ($ollamaCmd) {
    $ollamaExe = $ollamaCmd.Source
  } else {
    $defaultOllama = Join-Path $env:LOCALAPPDATA "Programs\Ollama\ollama.exe"
    if (Test-Path $defaultOllama) { $ollamaExe = $defaultOllama }
  }

  if ($ollamaExe) {
    $ollamaUp = $false
    try {
      $resp = Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 2
      $ollamaUp = $true
    } catch {
      $ollamaUp = $false
    }

    if (-not $ollamaUp) {
      Write-Host "Starting local Ollama daemon in background ($ollamaExe serve)..." -ForegroundColor Cyan
      Start-Process -FilePath $ollamaExe -ArgumentList "serve" -WindowStyle Hidden
      for ($i = 0; $i -lt 10; $i++) {
        Start-Sleep -Milliseconds 500
        try {
          $resp = Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 2
          $ollamaUp = $true
          break
        } catch {}
      }
    }

    if ($ollamaUp) {
      $modelCount = if ($resp.models) { $resp.models.Count } else { 0 }
      if ($modelCount -gt 0) {
        Write-Host "[OK] Local Ollama LLM ready ($modelCount model(s) installed)." -ForegroundColor Green
      } else {
        Write-Host "[INFO] Ollama is running with 0 models. Run .\setup-ollama.ps1 to pull an Apache-2.0 RTX 5060 model." -ForegroundColor Yellow
      }
    }
  }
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

Push-Location $ScriptRoot
try {
  & $venvPython -m uvicorn backend.main:app --host 127.0.0.1 --port $Port
} finally {
  Pop-Location
}
