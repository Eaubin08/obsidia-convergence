<#
.SYNOPSIS
    Valide le démarrage de la console P1 dans un environnement propre, indépendant du worktree principal.
#>
param(
    [int]$Port = 8415,
    [switch]$KeepSnapshot
)

$ErrorActionPreference = "Stop"
$ExportScript = Join-Path $PSScriptRoot "EXPORT_DEPENDENCY_SNAPSHOT.ps1"
$SnapshotDir = & powershell -ExecutionPolicy Bypass -File $ExportScript | Select-Object -Last 1

$CleanConsole = Join-Path $SnapshotDir "assembly\g1_g2_runtime_v1\apps\p1_governance_console"
$StartScript = Join-Path $CleanConsole "scripts\START_P1_CONSOLE.ps1"
$CheckScript = Join-Path $CleanConsole "scripts\CHECK_P1_CONSOLE.ps1"
$StopScript = Join-Path $CleanConsole "scripts\STOP_P1_CONSOLE.ps1"

try {
    & powershell -ExecutionPolicy Bypass -File $StartScript -Port $Port
    if ($LASTEXITCODE -ne 0) { throw "Clean boot START failed" }
    & powershell -ExecutionPolicy Bypass -File $CheckScript -Port $Port
    if ($LASTEXITCODE -ne 0) { throw "Clean boot CHECK failed" }
    Write-Host "CLEAN_ENV_BOOT_VERIFIED: $SnapshotDir" -ForegroundColor Green
} finally {
    & powershell -ExecutionPolicy Bypass -File $StopScript | Out-Null
    if (-not $KeepSnapshot -and (Test-Path $SnapshotDir)) {
        Remove-Item -Path $SnapshotDir -Recurse -Force -ErrorAction SilentlyContinue
    }
}
