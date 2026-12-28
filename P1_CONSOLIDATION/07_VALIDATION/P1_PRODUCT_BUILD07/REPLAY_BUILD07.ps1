$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..\..')).Path
$runtime = Join-Path $root 'assembly\g1_g2_runtime_v1'
Push-Location $runtime
try {
  python -m pytest -q tests/integration/test_p1_product_governed_execution_v1.py tests/integration/test_p1_product_authenticated_admin_v1.py tests/integration/test_p1_s22_c655_contextual_mandate_controls.py tests/cli/test_kx108_pre_execution_gate_v0.py tests/cli/test_kx108_post_pre_binding_v0.py tests/integration/test_p1_c357_kx108_post_authenticity_v1.py
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} finally { Pop-Location }

