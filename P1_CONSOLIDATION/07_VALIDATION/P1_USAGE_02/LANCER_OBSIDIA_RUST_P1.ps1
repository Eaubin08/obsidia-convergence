<#
.SYNOPSIS
Lanceur de la veritable application Rust Obsidia (UI-R08) raccordee au backend P1-USAGE-02 (/api/p1/usage/*).
- N'arrete aucune instance existante (preserve PID 16024 et ses donnees).
- Utilise un dossier de donnees isole (%LOCALAPPDATA%\ObsidiaUsage02Rust) et un port local libre.
- Ouvre la fenetre Rust native obsidia.exe.
#>
param(
    [string]$ConsoleRoot = "C:\Users\User\OBSIDIA_CONSOLIDATION_P1_TMP\assembly\g1_g2_runtime_v1\apps\p1_governance_console",
    [string]$RustBinDir = "C:\Users\User\obsidia-ui-r08-build08\assembly\g1_g2_runtime_v1\apps\p1_governance_console\desktop_rust\target\release",
    [string]$DataDir = (Join-Path $env:LOCALAPPDATA "ObsidiaUsage02Rust"),
    [int]$Port = 0
)

$ErrorActionPreference = "Stop"
$root = (Resolve-Path $ConsoleRoot).Path
$dist = Join-Path $root "frontend_product\dist"
$obsidiaExe = Join-Path $RustBinDir "obsidia.exe"
$hostExe = Join-Path $RustBinDir "obsidia-host.exe"
$pyExe = (Get-Command python -ErrorAction Stop).Source

if (-not (Test-Path (Join-Path $dist "index.html"))) { throw "frontend_product\dist\index.html absent : $dist" }
if (-not (Test-Path $obsidiaExe) -or -not (Test-Path $hostExe)) { throw "Binaires Rust introuvables dans $RustBinDir" }

if ($Port -eq 0) {
    $l = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, 0)
    $l.Start(); $Port = $l.LocalEndpoint.Port; $l.Stop()
}

New-Item -ItemType Directory -Force -Path $DataDir | Out-Null
$env:OBSIDIA_HOST_ROOT = $root
$env:OBSIDIA_HOST_DIST = $dist
$env:OBSIDIA_HOST_PYTHON = $pyExe
$env:OBSIDIA_HOST_DATA = $DataDir
$env:OBSIDIA_HOST_IDENTITE = "OBSIDIA_USAGE_02_RUST"
$env:OBSIDIA_HOST_PORT = "$Port"

$proc = Start-Process -FilePath $obsidiaExe -WorkingDirectory $RustBinDir -PassThru

$ok = $false
for ($i = 0; $i -lt 40; $i++) {
    Start-Sleep -Milliseconds 400
    try {
        $r = Invoke-WebRequest -Uri "http://127.0.0.1:$Port/api/host/health" -UseBasicParsing -TimeoutSec 2
        if ($r.StatusCode -eq 200) { $ok = $true; break }
    } catch {}
}

if (-not $ok) {
    throw "obsidia-host n'a pas repondu sur 127.0.0.1:$Port. Voir $DataDir\host.log"
}

[ordered]@{
    schema = "P1_OBSIDIA_RUST_LANCEUR_V1"
    desktop_pid = $proc.Id
    port = $Port
    url_base = "http://127.0.0.1:$Port/product/"
    data_dir = $DataDir
    host_log = (Join-Path $DataDir "host.log")
    p1_service_log = (Join-Path $DataDir "p1_service.log")
} | ConvertTo-Json -Depth 3
