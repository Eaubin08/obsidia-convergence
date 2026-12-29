<#
.SYNOPSIS
Rejeu minimal pertinent de portabilite (LOT D03.B) depuis le runtime natif.
#>
param(
    [string]$RuntimeDir = "$PSScriptRoot\..\..\..\assembly\g1_g2_runtime_v1"
)

$ErrorActionPreference = "Stop"
Push-Location (Resolve-Path $RuntimeDir).Path
try {
    & python -m pytest -q -p no:cacheprovider `
        tests/integration/test_p1_reception_transition01_v1.py `
        tests/integration/test_p1_qualification02_transport_v1.py `
        tests/integration/test_p1_qualification02_restauration_v1.py
    if ($LASTEXITCODE -ne 0) { throw "Echec du rejeu minimal de portabilite" }
}
finally {
    Pop-Location
}
