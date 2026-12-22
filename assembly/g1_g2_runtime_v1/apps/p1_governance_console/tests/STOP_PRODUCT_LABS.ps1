$ErrorActionPreference = "Stop"
$ConsoleRoot = Split-Path -Parent $PSScriptRoot
$Data = Join-Path $ConsoleRoot "data"
foreach ($Item in @(@{File="product_e2e.pid";Token="backend\server.py"},@{File="product_http_lab.pid";Token="lab_http_api_v16.py"})) {
    $File = Join-Path $Data $Item.File
    if (-not (Test-Path $File)) { continue }
    $PidValue = (Get-Content $File -ErrorAction SilentlyContinue | Select-Object -First 1).Trim()
    if (-not $PidValue) { continue }
    $Process = Get-CimInstance Win32_Process -Filter "ProcessId = $PidValue" -ErrorAction SilentlyContinue
    if ($Process -and $Process.CommandLine -and $Process.CommandLine.Contains($Item.Token)) { Stop-Process -Id $PidValue -Force; Write-Host "Stopped isolated lab process $PidValue" }
    Remove-Item -LiteralPath $File -Force -ErrorAction SilentlyContinue
}
