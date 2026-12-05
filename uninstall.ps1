<#
.SYNOPSIS
  Documentary Studio AI v1.0.0 — Safe Uninstall Script.
  Preserves all user projects, media, transcripts, and exports by default unless -DeleteUserData is explicitly passed and confirmed.
#>
[CmdletBinding()]
param(
  [switch]$DeleteUserData
)
$ErrorActionPreference = "Stop"
$ScriptRoot = if ($PSScriptRoot) { $PSScriptRoot } elseif ($MyInvocation.MyCommand.Path) { Split-Path -Parent $MyInvocation.MyCommand.Path } else { (Get-Location).Path }

$venvPath = Join-Path $ScriptRoot ".venv"
$nodeModules = Join-Path $ScriptRoot "apps\desktop\node_modules"
$distDir = Join-Path $ScriptRoot "apps\desktop\dist"

foreach ($p in @($venvPath, $nodeModules, $distDir)) {
  if (Test-Path $p) {
    Remove-Item -Recurse -Force $p
    Write-Host "[REMOVED] Runtime environment artifact: $p" -ForegroundColor Yellow
  }
}

$dataDir = Join-Path $ScriptRoot "data"
if ($DeleteUserData) {
  $confirm = Read-Host "WARNING: Type DELETE_ALL_USER_MEDIA to permanently remove $dataDir"
  if ($confirm -eq "DELETE_ALL_USER_MEDIA" -and (Test-Path $dataDir)) {
    Remove-Item -Recurse -Force $dataDir
    Write-Host "[REMOVED] User data directory deleted as explicitly authorized." -ForegroundColor Red
  } else {
    Write-Host "[PRESERVED] Confirmation not matched; user projects and media preserved at $dataDir." -ForegroundColor Green
  }
} else {
  Write-Host "[PRESERVED] User projects, original media, and exports were preserved at $dataDir." -ForegroundColor Green
}
