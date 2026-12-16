$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..\..\..')).Path
$runtime = Join-Path $repo 'assembly\g1_g2_runtime_v1'
$generator = Join-Path $PSScriptRoot 'build_build10.py'
$finalizer = Join-Path $PSScriptRoot 'finalize_build10.py'
$env:PYTHONDONTWRITEBYTECODE = '1'

python $generator
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Push-Location $runtime
try {
  $newTests = @(
    'tests/integration/test_p1_product_constitutional_convergence_v1.py',
    (Join-Path $PSScriptRoot 'tests\test_build10_artifact_contracts.py')
  )
  $newOutput = & python -m pytest -q -rs -p no:cacheprovider @newTests 2>&1
  $newCode = $LASTEXITCODE
  $newOutput | Set-Content -Encoding utf8 (Join-Path $PSScriptRoot 'BUILD10_NEW_TEST_TRANSCRIPT.txt')
  if ($newCode -ne 0) { $newOutput; exit $newCode }

  $regressionTests = @(
    'tests/integration/test_p1_product_engineering_governance_v1.py',
    'tests/integration/test_p1_product_structural_optimization_v1.py',
    'tests/integration/test_p1_product_governed_execution_v1.py',
    'tests/integration/test_p1_product_authenticated_admin_v1.py',
    'tests/integration/test_p1_s22_c655_contextual_mandate_controls.py',
    'tests/integration/test_p1_constitutional_volume.py',
    'tests/integration/test_p1_r07a_constitution_connections_v1.py',
    'tests/integration/test_p1_r07b_constitution_connections_v1.py',
    'tests/integration/test_p1_s11_native_mandate_lifecycle.py',
    'tests/integration/test_p1_s12_authority_jurisdiction_convergence.py',
    'tests/integration/test_sigma_rule_measurements_candidate_v1.py',
    'tests/cli/test_kx108_pre_execution_gate_v0.py',
    'tests/cli/test_kx108_post_pre_binding_v0.py',
    'tests/integration/test_p1_c357_kx108_post_authenticity_v1.py',
    'tests/integration/test_obsidure_governed_boundary_stdlib_v1.py',
    'tests/integration/test_obsidure_r9_prepare_provenance_stdlib_v1.py',
    'tests/integration/test_inspect_obsidure_effects_stdlib_v1.py',
    'tests/integration/test_obsidure_r10_repair_intake_stdlib_v1.py',
    'tests/integration/test_obsidure_c278_provenance_separation_stdlib_v1.py',
    'tests/integration/test_obsidure_p1_c263_c267_stdlib_v1.py'
  )
  $regOutput = & python -m pytest -q -rs -p no:cacheprovider @regressionTests 2>&1
  $regCode = $LASTEXITCODE
  $regOutput | Set-Content -Encoding utf8 (Join-Path $PSScriptRoot 'BUILD07_09_REGRESSION_TRANSCRIPT.txt')
  if ($regCode -ne 0) { $regOutput; exit $regCode }
} finally {
  Pop-Location
}

python $finalizer
exit $LASTEXITCODE
