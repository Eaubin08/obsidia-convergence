<#
.SYNOPSIS
Installation physique du runtime P1 depuis un paquet zip verifie (LOT D03.A).
N'ecrase aucune installation active et ne modifie rien globalement.
#>
param(
    [Parameter(Mandatory=$true)][string]$PaquetZip,
    [Parameter(Mandatory=$true)][string]$DossierCible,
    [string]$RuntimeSource = "$PSScriptRoot\..\..\..\assembly\g1_g2_runtime_v1",
    [string]$RecuSortie = ""
)

$ErrorActionPreference = "Stop"
$rt = (Resolve-Path $RuntimeSource).Path
$pyCode = @"
import json, pathlib, sys
sys.path.insert(0, sys.argv[1])
import obsidia_p1_package_v1 as PK
res = PK.installer(sys.argv[2], sys.argv[3])
print(json.dumps(res, ensure_ascii=False, indent=1))
"@
$out = $pyCode | & python -X utf8 - $rt $PaquetZip $DossierCible
if ($LASTEXITCODE -ne 0) { throw "Echec installation runtime P1" }
if ($RecuSortie) { $out | Set-Content -Path $RecuSortie -Encoding UTF8 }
$out
