<#
.SYNOPSIS
  Documentary Studio AI v1.0.0 — Environment & Hardware Diagnostics Doctor.
#>
$ErrorActionPreference = "Continue"
Write-Host "=== Documentary Studio AI Doctor ===" -ForegroundColor Cyan

$os = Get-CimInstance Win32_OperatingSystem -ErrorAction SilentlyContinue
if ($os) {
  Write-Host "OS: $($os.Caption) (Build $($os.BuildNumber))"
}
$cpu = Get-CimInstance Win32_Processor -ErrorAction SilentlyContinue | Select-Object -First 1
if ($cpu) {
  Write-Host "CPU: $($cpu.Name) ($($cpu.NumberOfCores) cores / $($cpu.NumberOfLogicalProcessors) threads)"
}
$gpus = Get-CimInstance Win32_VideoController -ErrorAction SilentlyContinue
foreach ($g in $gpus) {
  Write-Host "GPU: $($g.Name) (Driver $($g.DriverVersion))"
}

foreach ($tool in @("python", "node", "npm", "rustc", "cargo", "git", "ffmpeg", "ffprobe", "tesseract", "ollama", "nvidia-smi")) {
  $found = Get-Command $tool -ErrorAction SilentlyContinue
  if ($found) {
    Write-Host "  [OK] $tool -> $($found.Source)" -ForegroundColor Green
  } else {
    Write-Host "  [--] $tool not found" -ForegroundColor Yellow
  }
}

$ScriptRoot = if ($PSScriptRoot) { $PSScriptRoot } elseif ($MyInvocation.MyCommand.Path) { Split-Path -Parent $MyInvocation.MyCommand.Path } else { (Get-Location).Path }
$venvPython = Join-Path $ScriptRoot ".venv\Scripts\python.exe"
if (Test-Path $venvPython) {
  Push-Location $ScriptRoot
  & $venvPython -c "import json; from backend.core.config import probe_hardware; print(json.dumps(probe_hardware(), indent=2))"
  Pop-Location
} else {
  Write-Host "Run .\setup.ps1 to initialize the isolated Python environment." -ForegroundColor Yellow
}
