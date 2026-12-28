$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..\..')).Path
$runtime = Join-Path $root 'assembly\g1_g2_runtime_v1'
python (Join-Path $PSScriptRoot 'RUN_BUILD09_DEMOS.py')
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Push-Location $runtime
try {
  $tests = @(
    'tests/integration/test_p1_product_engineering_governance_v1.py',
    'tests/integration/test_p1_product_structural_optimization_v1.py',
    'tests/integration/test_p1_product_governed_execution_v1.py',
    'tests/integration/test_p1_product_authenticated_admin_v1.py',
    'tests/integration/test_p1_s22_c655_contextual_mandate_controls.py',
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
  $output = & python -m pytest -q -rs @tests 2>&1
  $code = $LASTEXITCODE
  $output | Tee-Object -FilePath (Join-Path $PSScriptRoot 'TEST_TRANSCRIPT.txt')
  if ($code -ne 0) { exit $code }
} finally { Pop-Location }
