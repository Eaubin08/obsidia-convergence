<#
.SYNOPSIS
Bounded console backup via /api/v10/backup/export (never includes secrets or external campaigns).
#>
param(
    [string]$BaseUrl = "http://127.0.0.1:8410",
    [string]$OutFile = ""
)
$ErrorActionPreference = "Stop"
$ConsoleRoot = Split-Path -Parent $PSScriptRoot
if (-not $OutFile) {
    $BackupDir = Join-Path $ConsoleRoot "data\backups"
    New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null
    $OutFile = Join-Path $BackupDir ("p1_console_backup_" + (Get-Date -Format "yyyyMMdd_HHmmss") + ".json")
}
$resp = Invoke-RestMethod -Uri "$BaseUrl/api/v10/backup/export" -Method Get
$resp | ConvertTo-Json -Depth 12 | Set-Content -Path $OutFile -Encoding UTF8
Write-Host "[P1-BACKUP] Saved bounded backup to $OutFile (SHA256: $($resp.backup_sha256))"
