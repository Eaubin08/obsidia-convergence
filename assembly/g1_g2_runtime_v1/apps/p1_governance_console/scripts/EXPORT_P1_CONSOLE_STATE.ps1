<#
.SYNOPSIS
    Exporte l'état complet du registre de la console P1 vers un fichier JSON horodaté.
#>
param(
    [string]$OutputPath = "",
    [string]$BindHost = "127.0.0.1",
    [int]$Port = 8410
)

$ErrorActionPreference = "Stop"
$ConsoleRoot = Split-Path -Parent $PSScriptRoot
if (-not $OutputPath) {
    $Stamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $OutputPath = Join-Path $ConsoleRoot "data\p1_console_export_${Stamp}.json"
}

$OutDir = Split-Path -Parent $OutputPath
if (-not (Test-Path $OutDir)) { New-Item -ItemType Directory -Path $OutDir -Force | Out-Null }

$Resp = Invoke-RestMethod -Uri "http://${BindHost}:${Port}/api/export" -Method Get -TimeoutSec 5
$Resp | ConvertTo-Json -Depth 10 | Set-Content -Path $OutputPath -Encoding UTF8
Write-Host "Etat exporte vers : $OutputPath" -ForegroundColor Green
