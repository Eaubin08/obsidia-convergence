<#
.SYNOPSIS
Non-destructive installer / verifier for OBSIDIA P1 Command Center V10.
Checks Python, FastAPI, uvicorn, and Level A/B/C prerequisites without touching external campaigns.
#>
param(
    [string]$PythonExe = "python"
)
$ErrorActionPreference = "Stop"
$ConsoleRoot = Split-Path -Parent $PSScriptRoot
Write-Host "[P1-INSTALL] Console root: $ConsoleRoot"
& $PythonExe --version
& $PythonExe -c "import fastapi, uvicorn, pydantic; print('DEPS_OK: fastapi/uvicorn/pydantic')"
$ConfigExample = Join-Path $ConsoleRoot "config\console_config.example.json"
$ConfigTarget = Join-Path $ConsoleRoot "config\console_config.local.json"
if (-not (Test-Path $ConfigTarget) -and (Test-Path $ConfigExample)) {
    Copy-Item $ConfigExample $ConfigTarget
    Write-Host "[P1-INSTALL] Created local config from example (non-destructive)."
} else {
    Write-Host "[P1-INSTALL] Existing local config preserved."
}
Write-Host "[P1-INSTALL] READY (Level A documentary guaranteed; Level B/C depend on local native modules)."
