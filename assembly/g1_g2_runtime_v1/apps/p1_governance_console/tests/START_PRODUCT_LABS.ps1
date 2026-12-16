param([string]$PythonExe = "python")
$ErrorActionPreference = "Stop"
$ConsoleRoot = Split-Path -Parent $PSScriptRoot
$Data = Join-Path $ConsoleRoot "data"
New-Item -ItemType Directory -Path $Data -Force | Out-Null
$AppPort = 8414; $HttpPort = 8430
foreach ($Port in @($AppPort,$HttpPort)) { if (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) { throw "Lab port $Port is already in use; no process was changed." } }
$RunSuffix = Get-Date -Format "yyyyMMdd_HHmmss_fff"
$LabDb = Join-Path $Data "p1_product_e2e_$RunSuffix.sqlite"
$Config = Join-Path $Data "product_e2e_config.json"
$ConfigJson = @{ paths = @{ database_path = $LabDb } } | ConvertTo-Json -Depth 4 -Compress
$Utf8NoBom = New-Object System.Text.UTF8Encoding $false
[System.IO.File]::WriteAllText($Config, $ConfigJson, $Utf8NoBom)
$HttpScript = Join-Path $PSScriptRoot "lab_http_api_v16.py"
$HttpOut = Join-Path $Data "product_http_lab.stdout.log"; $HttpErr = Join-Path $Data "product_http_lab.stderr.log"
$OldConfig = $env:OBSIDIA_P1_CONFIG
try {
    $env:OBSIDIA_P1_CONFIG = $Config
    $LoadedDb = (& $PythonExe -c "from config.console_config import load_config; print(load_config()['paths']['database_path'])").Trim()
    $ExpectedDb = [System.IO.Path]::GetFullPath($LabDb)
    if ([System.IO.Path]::GetFullPath($LoadedDb) -ne $ExpectedDb) { throw "Isolation check failed: config loader resolved '$LoadedDb', expected '$ExpectedDb'. No app server was started." }
    $env:OBSIDIA_P1_CONFIG = ""
    $DefaultDb = (& $PythonExe -c "from config.console_config import load_config; print(load_config()['paths']['database_path'])").Trim()
    if ([System.IO.Path]::GetFullPath($DefaultDb) -eq $ExpectedDb) { throw "Lab database must differ from the default registry. No app server was started." }
    $env:OBSIDIA_P1_CONFIG = $Config
    $HttpProc = Start-Process -FilePath $PythonExe -ArgumentList @("`"$HttpScript`"", "--port", "$HttpPort") -WorkingDirectory $ConsoleRoot -RedirectStandardOutput $HttpOut -RedirectStandardError $HttpErr -PassThru -WindowStyle Hidden
    Set-Content (Join-Path $Data "product_http_lab.pid") $HttpProc.Id -Encoding ASCII
    $Server = Join-Path $ConsoleRoot "backend\server.py"
    $AppOut = Join-Path $Data "product_e2e.stdout.log"; $AppErr = Join-Path $Data "product_e2e.stderr.log"
    $AppProc = Start-Process -FilePath $PythonExe -ArgumentList @("-B", "`"$Server`"", "--host", "127.0.0.1", "--port", "$AppPort") -WorkingDirectory $ConsoleRoot -RedirectStandardOutput $AppOut -RedirectStandardError $AppErr -PassThru -WindowStyle Hidden
    Set-Content (Join-Path $Data "product_e2e.pid") $AppProc.Id -Encoding ASCII
} finally { $env:OBSIDIA_P1_CONFIG = $OldConfig }
$Ready = $false
for ($i=0; $i -lt 50; $i++) { Start-Sleep -Milliseconds 300; try { $h=Invoke-RestMethod "http://127.0.0.1:$AppPort/api/health" -TimeoutSec 2; $p=Invoke-WebRequest "http://127.0.0.1:$AppPort/product/" -UseBasicParsing -TimeoutSec 2; $l=Invoke-RestMethod "http://127.0.0.1:$HttpPort/ready" -TimeoutSec 2; if ($h.status -eq "OK" -and $p.StatusCode -eq 200 -and $l.ready -and $l.fixture) { $Ready=$true; break } } catch {} }
if (-not $Ready) { throw "Product labs did not become ready; inspect data/product_e2e.stderr.log and data/product_http_lab.stderr.log" }
Write-Host "Isolated E2E app: http://127.0.0.1:$AppPort/product/" -ForegroundColor Green
Write-Host "Verified lab database: $LabDb (default registry is separate)" -ForegroundColor Cyan
Set-Content -LiteralPath (Join-Path $Data "product_e2e_database_path.txt") -Value $LabDb -Encoding UTF8
Write-Host "HTTP lab: http://127.0.0.1:$HttpPort/health (read-only, API key required)" -ForegroundColor Green
