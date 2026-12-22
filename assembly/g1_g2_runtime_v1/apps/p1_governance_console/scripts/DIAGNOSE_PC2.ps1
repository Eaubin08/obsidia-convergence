<#
.SYNOPSIS
    Diagnostic local non destructif et borné pour PC1 / PC2 (V6).
.DESCRIPTION
    Produit un reçu JSON importable dans le Command Center sans téléchargement,
    sans inférence, sans arrêt de processus et sans lecture de credentials.
#>
param(
    [string]$OutputPath = ""
)

$ErrorActionPreference = "Stop"
$ConsoleRoot = Split-Path -Parent $PSScriptRoot
if (-not $OutputPath) {
    $OutputPath = Join-Path $ConsoleRoot "data\pc2_diagnostic_receipt.json"
}

$OutDir = Split-Path -Parent $OutputPath
if (-not (Test-Path $OutDir)) { New-Item -ItemType Directory -Path $OutDir -Force | Out-Null }

$AppsDir = Split-Path -Parent $ConsoleRoot
$PyCode = @"
import json, sys
sys.path.insert(0, r'$AppsDir')
from p1_governance_console.adapters.pc2_diagnostic import run_bounded_local_diagnostic
print(json.dumps(run_bounded_local_diagnostic(), indent=2, ensure_ascii=False))
"@

$JsonOut = python -B -c $PyCode
$JsonOut | Set-Content -Path $OutputPath -Encoding UTF8
Write-Host "Diagnostic non destructif exporte vers : $OutputPath" -ForegroundColor Green
