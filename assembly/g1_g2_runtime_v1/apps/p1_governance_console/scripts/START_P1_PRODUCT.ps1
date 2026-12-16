param(
    [string]$BindHost = "127.0.0.1",
    [int]$Port = 8413,
    [string]$PythonExe = "python",
    [switch]$Restart
)
$ErrorActionPreference = "Stop"
$ConsoleRoot = Split-Path -Parent $PSScriptRoot
$Frontend = Join-Path $ConsoleRoot "frontend_product"
$DataDir = Join-Path $ConsoleRoot "data"
New-Item -ItemType Directory -Path $DataDir -Force | Out-Null
$PidFile = Join-Path $DataDir "product_console.pid"
$LogOut = Join-Path $DataDir "product_console.stdout.log"
$LogErr = Join-Path $DataDir "product_console.stderr.log"

Push-Location $Frontend
try {
    if (-not (Test-Path (Join-Path $Frontend "node_modules"))) { npm ci; if ($LASTEXITCODE -ne 0) { throw "npm ci a échoué" } }
    npm run build
    if ($LASTEXITCODE -ne 0) { throw "La construction du frontend a échoué" }
} finally { Pop-Location }

$ExistingPid = $null
if (Test-Path $PidFile) { $ExistingPid = (Get-Content $PidFile -ErrorAction SilentlyContinue | Select-Object -First 1).Trim() }
if ($ExistingPid -and (Get-Process -Id $ExistingPid -ErrorAction SilentlyContinue)) {
    if (-not $Restart) {
        try {
            $Page = Invoke-WebRequest -Uri "http://${BindHost}:${Port}/product/" -UseBasicParsing -TimeoutSec 3
            if ($Page.StatusCode -eq 200) { Write-Host "Frontend produit actif : http://${BindHost}:${Port}/product/" -ForegroundColor Green; exit 0 }
        } catch { }
    }
    $Proc = Get-CimInstance Win32_Process -Filter "ProcessId = $ExistingPid" -ErrorAction SilentlyContinue
    if ($Proc -and $Proc.CommandLine -and $Proc.CommandLine.Contains("backend\server.py")) { Stop-Process -Id $ExistingPid -Force; Start-Sleep -Milliseconds 500 }
}

$PortListener = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
if ($PortListener) { throw "Le port $Port est déjà utilisé par PID $($PortListener.OwningProcess). Aucun processus n'a été arrêté." }
$ServerScript = Join-Path $ConsoleRoot "backend\server.py"
$Process = Start-Process -FilePath $PythonExe -ArgumentList @("-B", "`"$ServerScript`"", "--host", $BindHost, "--port", $Port) -WorkingDirectory $ConsoleRoot -RedirectStandardOutput $LogOut -RedirectStandardError $LogErr -PassThru -WindowStyle Hidden
Set-Content -Path $PidFile -Value $Process.Id -Encoding ASCII
$Ready = $false
for ($Attempt = 0; $Attempt -lt 40; $Attempt++) {
    Start-Sleep -Milliseconds 300
    try { $Health = Invoke-RestMethod -Uri "http://${BindHost}:${Port}/api/health" -TimeoutSec 2; $Page = Invoke-WebRequest -Uri "http://${BindHost}:${Port}/product/" -UseBasicParsing -TimeoutSec 2; if ($Health.status -eq "OK" -and $Page.StatusCode -eq 200) { $Ready = $true; break } } catch { }
}
if (-not $Ready) { throw "Le serveur ne répond pas. Journaux : $LogErr" }
Write-Host "OBSIDIA P1 Product : http://${BindHost}:${Port}/product/" -ForegroundColor Green
Write-Host "API locale : http://${BindHost}:${Port}/api/health | PID $($Process.Id) | RELEASE HOLD" -ForegroundColor Cyan
