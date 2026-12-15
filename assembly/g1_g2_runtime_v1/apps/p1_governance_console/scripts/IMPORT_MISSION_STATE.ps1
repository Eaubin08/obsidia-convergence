<#
.SYNOPSIS
    Importe un état de mission (JSON) ou un manifeste Brody (JSON/JSONL/CSV/SQLite) dans la console P1.
#>
param(
    [Parameter(Mandatory = $true)]
    [string]$InputPath,
    [ValidateSet("mission", "brody")]
    [string]$Mode = "mission",
    [string]$BindHost = "127.0.0.1",
    [int]$Port = 8410
)

$ErrorActionPreference = "Stop"
if (-not (Test-Path $InputPath)) {
    Write-Error "Fichier introuvable : $InputPath"
    exit 1
}

$Resolved = (Resolve-Path $InputPath).Path
if ($Mode -eq "brody") {
    $Body = @{ file_path = $Resolved } | ConvertTo-Json
    $Resp = Invoke-RestMethod -Uri "http://${BindHost}:${Port}/api/brody/import" -Method Post -ContentType "application/json" -Body $Body
    $Resp | ConvertTo-Json -Depth 6
} else {
    $MissionObj = Get-Content -Path $Resolved -Raw -Encoding UTF8 | ConvertFrom-Json
    $Body = @{ mission = $MissionObj; actor_id = "powershell:import" } | ConvertTo-Json -Depth 10
    $Resp = Invoke-RestMethod -Uri "http://${BindHost}:${Port}/api/missions/import" -Method Post -ContentType "application/json" -Body $Body
    $Resp | ConvertTo-Json -Depth 6
}
