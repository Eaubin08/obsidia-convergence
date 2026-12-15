<#
.SYNOPSIS
    Arrête proprement la console P1 Universal Governance Console V1.
.DESCRIPTION
    Lit data/console.pid et arrête uniquement le processus de la console P1.
    N'interrompt aucune autre campagne PowerShell (Brody PC2 ou Codex).
#>
$ErrorActionPreference = "Stop"
$ConsoleRoot = Split-Path -Parent $PSScriptRoot
$PidFile = Join-Path $ConsoleRoot "data\console.pid"

if (-not (Test-Path $PidFile)) {
    Write-Host "Aucun fichier PID trouve ($PidFile). Console P1 arretee." -ForegroundColor Yellow
    exit 0
}

$TargetPid = (Get-Content $PidFile -ErrorAction SilentlyContinue | Select-Object -First 1).Trim()
if ($TargetPid -and (Get-Process -Id $TargetPid -ErrorAction SilentlyContinue)) {
    Stop-Process -Id $TargetPid -Force
    Write-Host "Console P1 arretee (PID $TargetPid)." -ForegroundColor Green
} else {
    Write-Host "Processus PID $TargetPid deja termine." -ForegroundColor Yellow
}

Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
