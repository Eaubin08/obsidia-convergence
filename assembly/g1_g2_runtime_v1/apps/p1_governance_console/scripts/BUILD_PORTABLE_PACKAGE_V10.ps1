<#
.SYNOPSIS
Builds Level-A autonomous documentary deployment package for OBSIDIA P1 Command Center V10.
Excludes secrets, runtime DBs, logs, __pycache__, and external campaign sources.
#>
$ErrorActionPreference = "Stop"
$ConsoleRoot = Split-Path -Parent $PSScriptRoot
$PkgDir = Join-Path $ConsoleRoot "data\packages"
New-Item -ItemType Directory -Force -Path $PkgDir | Out-Null
$OutZip = Join-Path $PkgDir "OBSIDIA_P1_CONSOLE_DOC_V10.zip"
if (Test-Path $OutZip) { Remove-Item $OutZip -Force }

$StageDir = Join-Path $PkgDir "_stage_v10"
if (Test-Path $StageDir) { Remove-Item $StageDir -Recurse -Force }
New-Item -ItemType Directory -Force -Path $StageDir | Out-Null

$SubDirs = @("adapters", "backend", "config", "contracts", "frontend", "registry", "scripts")
foreach ($d in $SubDirs) {
    $src = Join-Path $ConsoleRoot $d
    $dst = Join-Path $StageDir $d
    New-Item -ItemType Directory -Force -Path $dst | Out-Null
    Get-ChildItem $src -File | Where-Object { $_.Name -notmatch "local\.json$|\.pyc$" } | ForEach-Object {
        Copy-Item $_.FullName (Join-Path $dst $_.Name)
    }
}
Copy-Item (Join-Path $ConsoleRoot "__init__.py") (Join-Path $StageDir "__init__.py")
$DocsDst = Join-Path $StageDir "docs"
New-Item -ItemType Directory -Force -Path $DocsDst | Out-Null
Get-ChildItem (Join-Path $ConsoleRoot "docs") -File | ForEach-Object {
    Copy-Item $_.FullName (Join-Path $DocsDst $_.Name)
}

Compress-Archive -Path "$StageDir\*" -DestinationPath $OutZip -Force
Remove-Item $StageDir -Recurse -Force
$Hash = (Get-FileHash $OutZip -Algorithm SHA256).Hash.ToLower()
Write-Host "[P1-PACKAGE] Created $OutZip (SHA256: $Hash)"
