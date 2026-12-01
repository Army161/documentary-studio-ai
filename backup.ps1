<#
.SYNOPSIS
  Documentary Studio AI v1.0.0 — Nondestructive Database & Project Metadata Backup Script.
#>
[CmdletBinding()]
param(
  [string]$BackupDir = (Join-Path $PSScriptRoot "data\storage\backups")
)
$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null
$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$dbPath = Join-Path $PSScriptRoot "data\documentary_studio.db"
if (Test-Path $dbPath) {
  $dest = Join-Path $BackupDir "documentary_studio_$stamp.db"
  Copy-Item -Path $dbPath -Destination $dest -Force
  Write-Host "[OK] Database backed up to $dest" -ForegroundColor Green
} else {
  Write-Host "[INFO] No database file found at $dbPath yet." -ForegroundColor Yellow
}
