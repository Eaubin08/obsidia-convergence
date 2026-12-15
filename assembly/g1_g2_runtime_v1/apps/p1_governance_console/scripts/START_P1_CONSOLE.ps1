<#
.SYNOPSIS
    Démarre la console P1 Universal Governance Console V1 en local.
.DESCRIPTION
    Lance le serveur FastAPI/Uvicorn en arrière-plan, enregistre son PID dans data/console.pid,
    et vérifie que /api/health répond avec KX108_ONLY. Portable PC1 / PC2.
#>
param(
    [string]$BindHost = "127.0.0.1",
    [int]$Port = 8410,
    [string]$PythonExe = "python"
)

$ErrorActionPreference = "Stop"
$ConsoleRoot = Split-Path -Parent $PSScriptRoot
$DataDir = Join-Path $ConsoleRoot "data"
if (-not (Test-Path $DataDir)) { New-Item -ItemType Directory -Path $DataDir -Force | Out-Null }

$PidFile = Join-Path $DataDir "console.pid"
$LogOut = Join-Path $DataDir "console.stdout.log"
$LogErr = Join-Path $DataDir "console.stderr.log"

if (Test-Path $PidFile) {
    $ExistingPid = Get-Content $PidFile -ErrorAction SilentlyContinue
    if ($ExistingPid -and (Get-Process -Id $ExistingPid -ErrorAction SilentlyContinue)) {
        Write-Host "Console P1 deja active (PID $ExistingPid) sur http://${BindHost}:${Port}" -ForegroundColor Yellow
        exit 0
    }
}

$ServerScript = Join-Path $ConsoleRoot "backend\server.py"
$Proc = Start-Process -FilePath $PythonExe `
    -ArgumentList @("-B", "`"$ServerScript`"", "--host", $BindHost, "--port", $Port) `
    -WorkingDirectory $ConsoleRoot `
    -RedirectStandardOutput $LogOut `
    -RedirectStandardError $LogErr `
    -PassThru `
    -WindowStyle Hidden

Set-Content -Path $PidFile -Value $Proc.Id -Encoding ASCII

$HealthUrl = "http://${BindHost}:${Port}/api/health"
$Ready = $false
for ($i = 0; $i -lt 20; $i++) {
    Start-Sleep -Milliseconds 300
    try {
        $Resp = Invoke-RestMethod -Uri $HealthUrl -Method Get -TimeoutSec 2
        if ($Resp.status -eq "OK") {
            $Ready = $true
            break
        }
    } catch { }
}

if ($Ready) {
    Write-Host "OBSIDIA P1 Console demarree (PID $($Proc.Id)) : http://${BindHost}:${Port}" -ForegroundColor Green
    Write-Host "Autorite : $($Resp.decision_authority) | Release : $($Resp.release)" -ForegroundColor Cyan
} else {
    Write-Warning "Le processus a demarre (PID $($Proc.Id)) mais /api/health n'a pas repondu a temps. Voir $LogErr"
    exit 1
}
