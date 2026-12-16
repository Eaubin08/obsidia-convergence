<#
.SYNOPSIS
Bounded console restore via /api/v10/backup/restore (refuses unauthorized overwrite unless -AllowOverwrite is set).
#>
param(
    [Parameter(Mandatory=$true)][string]$BackupFile,
    [string]$BaseUrl = "http://127.0.0.1:8410",
    [switch]$AllowOverwrite
)
$ErrorActionPreference = "Stop"
if (-not (Test-Path $BackupFile)) { throw "Backup file not found: $BackupFile" }
$backupObj = Get-Content $BackupFile -Raw -Encoding UTF8 | ConvertFrom-Json
$body = @{ backup = $backupObj; allow_overwrite = [bool]$AllowOverwrite } | ConvertTo-Json -Depth 12
$resp = Invoke-RestMethod -Uri "$BaseUrl/api/v10/backup/restore" -Method Post -ContentType "application/json" -Body $body
Write-Host "[P1-RESTORE] Result: $($resp.status)"
