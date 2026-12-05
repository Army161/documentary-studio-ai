<#
.SYNOPSIS
  Documentary Studio AI v1.0.0 — Nondestructive Database & Project Metadata Backup Script.
#>
[CmdletBinding()]
param(
  [string]$BackupDir = ""
)
$ErrorActionPreference = "Stop"
$ScriptRoot = if ($PSScriptRoot) { $PSScriptRoot } elseif ($MyInvocation.MyCommand.Path) { Split-Path -Parent $MyInvocation.MyCommand.Path } else { (Get-Location).Path }
if ([string]::IsNullOrWhiteSpace($BackupDir)) {
  $BackupDir = Join-Path $ScriptRoot "data\storage\backups"
}
New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$dbPath = Join-Path $ScriptRoot "data\documentary_studio.db"
if (Test-Path $dbPath) {
  $dest = Join-Path $BackupDir "documentary_studio_$stamp.db"
  Copy-Item -Path $dbPath -Destination $dest -Force
  Write-Host "[OK] Database backed up to $dest" -ForegroundColor Green
} else {
  Write-Host "[INFO] No database file found at $dbPath yet." -ForegroundColor Yellow
}
