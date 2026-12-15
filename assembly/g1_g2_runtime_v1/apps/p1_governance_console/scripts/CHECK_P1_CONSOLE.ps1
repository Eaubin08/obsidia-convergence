<#
.SYNOPSIS
    Vérifie l'état de santé de la console P1 et de ses organes natifs.
#>
param(
    [string]$BindHost = "127.0.0.1",
    [int]$Port = 8410
)

$ErrorActionPreference = "Stop"
$HealthUrl = "http://${BindHost}:${Port}/api/health"
try {
    $Resp = Invoke-RestMethod -Uri $HealthUrl -Method Get -TimeoutSec 3
    $Resp | ConvertTo-Json -Depth 4
    exit 0
} catch {
    Write-Error "Console P1 inaccessible sur $HealthUrl : $_"
    exit 1
}
