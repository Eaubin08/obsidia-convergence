<#
.SYNOPSIS
Verification d'une installation P1 existante sans modification (LOT D03.A).
#>
param(
    [Parameter(Mandatory=$true)][string]$DossierInstallation
)

$ErrorActionPreference = "Stop"
$p1 = Join-Path $DossierInstallation "p1.py"
if (-not (Test-Path $p1)) { throw "p1.py absent dans $DossierInstallation" }
& python -X utf8 $p1 fonctions paquet etat $DossierInstallation
if ($LASTEXITCODE -ne 0) { throw "Verification paquet en echec" }
& python -X utf8 $p1 fonctions maintenance etat
if ($LASTEXITCODE -ne 0) { throw "Verification maintenance en echec" }
