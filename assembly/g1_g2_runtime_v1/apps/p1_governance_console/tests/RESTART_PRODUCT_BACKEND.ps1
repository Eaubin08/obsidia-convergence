param([string]$PythonExe = "python")
$ErrorActionPreference = "Stop"
$ConsoleRoot = Split-Path -Parent $PSScriptRoot
$Data = Join-Path $ConsoleRoot "data"
$Config = Join-Path $Data "product_e2e_config.json"
$Database = (Get-Content -LiteralPath (Join-Path $Data "product_e2e_database_path.txt") -Raw).Trim()
$Loaded = Get-Content -LiteralPath $Config -Raw | ConvertFrom-Json
if ([System.IO.Path]::GetFullPath($Loaded.paths.database_path) -ne [System.IO.Path]::GetFullPath($Database)) {
    throw "Resume isolation mismatch: config does not resolve to the recorded E2E database."
}
$PortOwner = Get-NetTCPConnection -LocalPort 8414 -State Listen -ErrorAction SilentlyContinue
if ($PortOwner) { throw "Port 8414 is occupied; restart refused without changing its owner." }
$Server = Join-Path $ConsoleRoot "backend\server.py"
$Out = Join-Path $Data "product_e2e_resume.stdout.log"
$Err = Join-Path $Data "product_e2e_resume.stderr.log"
$PreviousConfig = $env:OBSIDIA_P1_CONFIG
try {
    $env:OBSIDIA_P1_CONFIG = $Config
    $Process = Start-Process -FilePath $PythonExe -ArgumentList @("-B", "`"$Server`"", "--host", "127.0.0.1", "--port", "8414") -WorkingDirectory $ConsoleRoot -RedirectStandardOutput $Out -RedirectStandardError $Err -PassThru -WindowStyle Hidden
    Set-Content -LiteralPath (Join-Path $Data "product_e2e.pid") -Value $Process.Id -Encoding ASCII
} finally { $env:OBSIDIA_P1_CONFIG = $PreviousConfig }
$Ready = $false
for ($i = 0; $i -lt 50; $i++) {
    Start-Sleep -Milliseconds 300
    try { if ((Invoke-RestMethod "http://127.0.0.1:8414/api/health" -TimeoutSec 2).status -eq "OK") { $Ready = $true; break } } catch {}
}
if (-not $Ready) { throw "Restarted product did not become ready; inspect $Err" }
Write-Host "Restarted against isolated database: $Database" -ForegroundColor Green
