<#
.SYNOPSIS
Lanceur local unique de l'instance P1-USAGE-02 (READ_AND_PROPOSE).
- Verifie les preconditons et les instances actives sans rien arreter.
- Choisit un port local disponible sur 127.0.0.1 et isole les donnees/journaux.
- Ne modifie pas le runtime de reference deploye.
#>
param(
    [string]$RuntimeDir = "$PSScriptRoot\..\..\..\assembly\g1_g2_runtime_v1",
    [string]$DataDir = (Join-Path $env:LOCALAPPDATA "ObsidiaUsage02"),
    [int]$Port = 0,
    [switch]$VerifierEtArreter
)

$ErrorActionPreference = "Stop"
$rt = (Resolve-Path $RuntimeDir).Path
$serverPy = Join-Path $rt "apps\p1_governance_console\backend\server.py"
if (-not (Test-Path $serverPy)) { throw "server.py introuvable : $serverPy" }

& python -c "import fastapi, uvicorn" 2>$null
if ($LASTEXITCODE -ne 0) { throw "Dependances fastapi/uvicorn manquantes" }

if ($Port -eq 0) {
    $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, 0)
    $listener.Start()
    $Port = $listener.LocalEndpoint.Port
    $listener.Stop()
} else {
    $busy = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    if ($busy) { throw "Port $Port deja occupe par un autre processus (rien n'a ete arrete)." }
}

New-Item -ItemType Directory -Force -Path $DataDir | Out-Null
$cfgPath = Join-Path $DataDir "p1_usage02_config.json"
$dbPath = Join-Path $DataDir "usage02_console.db"
$logOut = Join-Path $DataDir "usage02_server.out.log"
$logErr = Join-Path $DataDir "usage02_server.err.log"

@{ port = $Port; paths = @{ database_path = $dbPath } } | ConvertTo-Json -Depth 3 | Set-Content $cfgPath -Encoding UTF8

$env:OBSIDIA_P1_CONFIG = $cfgPath
$proc = Start-Process -FilePath "python" -ArgumentList @("-B", "-m", "apps.p1_governance_console.backend.server", "--host", "127.0.0.1", "--port", "$Port") `
    -WorkingDirectory $rt -RedirectStandardOutput $logOut -RedirectStandardError $logErr -PassThru -WindowStyle Hidden

$ok = $false
for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep -Milliseconds 300
    if ($proc.HasExited) { break }
    try {
        $r = Invoke-WebRequest -Uri "http://127.0.0.1:$Port/usage" -UseBasicParsing -TimeoutSec 2
        if ($r.StatusCode -eq 200) { $ok = $true; break }
    } catch {}
}

if (-not $ok) {
    if (-not $proc.HasExited) { Stop-Process -Id $proc.Id -Force }
    throw "L'instance P1-USAGE-02 n'a pas repondu. Voir $logErr"
}

$info = [ordered]@{
    schema = "P1_USAGE_02_INSTANCE_V1"
    pid = $proc.Id
    url_cockpit = "http://127.0.0.1:$Port/usage"
    url_api_summary = "http://127.0.0.1:$Port/api/p1/usage/summary"
    data_dir = $DataDir
    log_out = $logOut
    log_err = $logErr
}
$info | ConvertTo-Json -Depth 3

if ($VerifierEtArreter) {
    Stop-Process -Id $proc.Id -Force
}
