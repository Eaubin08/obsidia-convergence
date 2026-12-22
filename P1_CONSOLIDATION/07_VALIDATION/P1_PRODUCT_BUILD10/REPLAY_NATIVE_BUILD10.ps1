$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..\..')).Path
$runtime = Join-Path $root 'assembly\g1_g2_runtime_v1'
$archive = Join-Path $PSScriptRoot 'BUILD07_BUILD10_EVIDENCE_ARCHIVE.zip'
$expected = 'e47a05d0c41802bbfcf3a395fc831a6f0a57484f8568182d8994d00e14c00e1a'
$actual = (Get-FileHash -Algorithm SHA256 -LiteralPath $archive).Hash.ToLowerInvariant()
if ($actual -ne $expected) { throw "Evidence archive hash mismatch: $actual" }

$env:PYTHONDONTWRITEBYTECODE = '1'
Push-Location $runtime
try {
  python -m pytest -q -rs -p no:cacheprovider `
    'tests/integration/test_p1_product_constitutional_convergence_v1.py' `
    (Join-Path $PSScriptRoot 'tests\test_build10_artifact_contracts.py')
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} finally {
  Pop-Location
}
Write-Output "BUILD10 native checks passed; archive SHA-256 $actual"
Write-Output 'This script verifies tests and retained evidence only; it does not regenerate reports.'
