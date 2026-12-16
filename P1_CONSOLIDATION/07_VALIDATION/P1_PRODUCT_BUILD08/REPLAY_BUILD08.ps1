$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..\..')).Path
$runtime = Join-Path $root 'assembly\g1_g2_runtime_v1'
$demo = Join-Path $PSScriptRoot 'RUN_BUILD08_DEMOS.py'
python $demo
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Push-Location $runtime
try {
  $args = @('-m','pytest','-q','-rs',
    'tests/integration/test_p1_product_structural_optimization_v1.py',
    'tests/integration/test_p1_product_governed_execution_v1.py',
    'tests/integration/test_p1_product_authenticated_admin_v1.py',
    'tests/integration/test_p1_s22_c655_contextual_mandate_controls.py',
    'tests/cli/test_kx108_pre_execution_gate_v0.py',
    'tests/cli/test_kx108_post_pre_binding_v0.py',
    'tests/integration/test_p1_c357_kx108_post_authenticity_v1.py')
  $output = & python @args 2>&1
  $code = $LASTEXITCODE
  $output | Tee-Object -FilePath (Join-Path $PSScriptRoot 'TEST_TRANSCRIPT.txt')
  if ($code -ne 0) { exit $code }
} finally { Pop-Location }
