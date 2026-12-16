<#
.SYNOPSIS
    Exporte un snapshot local isolé de la console P1 et de sa fermeture de dépendances (sans secrets).
.DESCRIPTION
    Copie en lecture seule p1_governance_console ainsi que les modules natifs requis
    (y compris les dépendances non committées nécessaires) vers un répertoire isolé,
    sans modifier le worktree principal ni les campagnes Codex.
#>
param(
    [string]$TargetDir = ""
)

$ErrorActionPreference = "Stop"
$ConsoleRoot = Split-Path -Parent $PSScriptRoot
$AssemblyRoot = Split-Path -Parent (Split-Path -Parent $ConsoleRoot)
$RepoRoot = Split-Path -Parent (Split-Path -Parent $AssemblyRoot)

if (-not $TargetDir) {
    $TargetDir = Join-Path ([System.IO.Path]::GetTempPath()) ("obsidia_p1_clean_snapshot_" + (Get-Date -Format "yyyyMMdd_HHmmss"))
}

New-Item -ItemType Directory -Path $TargetDir -Force | Out-Null

# 1. Copy console app (excluding data/ and __pycache__)
$DestConsole = Join-Path $TargetDir "assembly\g1_g2_runtime_v1\apps\p1_governance_console"
New-Item -ItemType Directory -Path $DestConsole -Force | Out-Null
Get-ChildItem -Path $ConsoleRoot -Exclude "data","__pycache__",".pytest_cache" | Copy-Item -Destination $DestConsole -Recurse -Force

# 2. Copy native dependency closure read-only
$DepPaths = @(
    "assembly\g1_g2_runtime_v1\obsidia_governance_runtime_v1.py",
    "assembly\g1_g2_runtime_v1\obsidia_governance_cli_v1.py",
    "assembly\g1_g2_runtime_v1\obsidia_domain_translator_v0.py",
    "assembly\g1_g2_runtime_v1\obsidia_product_translator_v1.py",
    "assembly\g1_g2_runtime_v1\obsidia_ir_l2_v1.py",
    "assembly\g1_g2_runtime_v1\obsidia_translation_composition_v1.py",
    "assembly\g1_g2_runtime_v1\obsidure_governed_boundary_v1.py",
    "assembly\g1_g2_runtime_v1\obsidure_r10_repair_intake_v1.py",
    "assembly\g1_g2_runtime_v1\obsidure_r9_prepare_provenance_v1.py",
    "assembly\g1_g2_runtime_v1\obsidure_c278_sandbox_observation_v1.py",
    "assembly\g1_g2_runtime_v1\obsidure_r12_r8_outcome_v1.py",
    "assembly\g1_g2_runtime_v1\sigma_registry_descriptor_v1.py",
    "assembly\g1_g2_runtime_v1\sigma",
    "assembly\g1_g2_runtime_v1\proofs",
    "assembly\g1_g2_runtime_v1\periphery",
    "assembly\g1_g2_runtime_v1\contracts",
    "assembly\g1_g2_runtime_v1\scripts",
    "assembly\g1_g2_runtime_v1\apps\obsidia_api"
)

foreach ($rel in $DepPaths) {
    $src = Join-Path $RepoRoot $rel
    if (Test-Path $src) {
        $dst = Join-Path $TargetDir $rel
        $dstParent = Split-Path -Parent $dst
        if (-not (Test-Path $dstParent)) { New-Item -ItemType Directory -Path $dstParent -Force | Out-Null }
        Copy-Item -Path $src -Destination $dst -Recurse -Force
    }
}

Write-Host $TargetDir
