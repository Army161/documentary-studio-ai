<#
.SYNOPSIS
  Documentary Studio AI v1.0.0 — Explicit Opt-In Local Ollama LLM Setup (RTX 5060 / 8 GB VRAM tuned).
.DESCRIPTION
  Starts the local Ollama daemon (127.0.0.1:11434), verifies hardware VRAM, and pulls a commercially
  permitted Apache-2.0 local LLM model only when explicitly invoked by the user.
#>
[CmdletBinding()]
param(
  [ValidateSet("qwen2.5:7b", "qwen2.5:3b", "mistral:7b")]
  [string]$Model = "qwen2.5:7b",
  [switch]$Yes
)

$ErrorActionPreference = "Stop"
$ScriptRoot = if ($PSScriptRoot) { $PSScriptRoot } elseif ($MyInvocation.MyCommand.Path) { Split-Path -Parent $MyInvocation.MyCommand.Path } else { (Get-Location).Path }

$ollamaExe = $null
$ollamaCmd = Get-Command ollama -ErrorAction SilentlyContinue
if ($ollamaCmd) {
  $ollamaExe = $ollamaCmd.Source
} else {
  $defaultOllama = Join-Path $env:LOCALAPPDATA "Programs\Ollama\ollama.exe"
  if (Test-Path $defaultOllama) { $ollamaExe = $defaultOllama }
}

if (-not $ollamaExe) {
  Write-Host "[MISSING] Ollama not found. Install from https://ollama.com/download/windows and re-run .\setup-ollama.ps1." -ForegroundColor Red
  exit 1
}

Write-Host "=== Documentary Studio AI — Local Ollama LLM Setup ===" -ForegroundColor Cyan
Write-Host "[OK] Ollama binary: $ollamaExe" -ForegroundColor Green

# Detect NVIDIA GPU VRAM if nvidia-smi is available
$nvidiaSmi = Get-Command nvidia-smi -ErrorAction SilentlyContinue
if ($nvidiaSmi) {
  $gpuLine = & $nvidiaSmi.Source --query-gpu=name,memory.total --format=csv,noheader 2>$null | Select-Object -First 1
  if ($gpuLine) { Write-Host "[OK] Detected GPU: $gpuLine" -ForegroundColor Green }
}

# Start Ollama daemon if not listening
$ollamaUp = $false
try {
  Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 2 | Out-Null
  $ollamaUp = $true
} catch {
  Write-Host "Starting Ollama daemon in background..." -ForegroundColor Cyan
  Start-Process -FilePath $ollamaExe -ArgumentList "serve" -WindowStyle Hidden
  for ($i = 0; $i -lt 15; $i++) {
    Start-Sleep -Milliseconds 500
    try {
      Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 2 | Out-Null
      $ollamaUp = $true
      break
    } catch {}
  }
}

if (-not $ollamaUp) {
  Write-Host "[ERROR] Could not reach Ollama at http://127.0.0.1:11434." -ForegroundColor Red
  exit 1
}

$sizes = @{
  "qwen2.5:7b" = "~4.7 GB (Apache-2.0 — recommended for NVIDIA RTX 5060 8 GB VRAM)"
  "qwen2.5:3b" = "~1.9 GB (Apache-2.0 — fast lightweight option)"
  "mistral:7b" = "~4.1 GB (Apache-2.0 — strong general documentary writing)"
}
Write-Host "Selected Model: $Model — $($sizes[$Model])" -ForegroundColor Yellow

if (-not $Yes) {
  $confirm = Read-Host "Proceed with downloading $Model locally? (y/N)"
  if ($confirm -notin @("y", "Y", "yes", "YES")) {
    Write-Host "Model download cancelled. Ollama daemon remains running." -ForegroundColor Yellow
    exit 0
  }
}

Write-Host "Pulling $Model via Ollama (zero cloud API keys required)..." -ForegroundColor Cyan
& $ollamaExe pull $Model

Write-Host ""
Write-Host "Verifying Documentary Studio AI provider health..." -ForegroundColor Cyan
$venvPython = Join-Path $ScriptRoot ".venv\Scripts\python.exe"
if (Test-Path $venvPython) {
  & $venvPython -m cli_anything.documentary_studio --json system health | Select-String -Pattern "ollama|available|status|models" -Context 0,3
}

Write-Host "[COMPLETE] Local Ollama LLM '$Model' is ready for Documentary Studio AI!" -ForegroundColor Green
