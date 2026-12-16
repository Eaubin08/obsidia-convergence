$ErrorActionPreference = 'Stop'
$evidence = $PSScriptRoot
$repo = (Resolve-Path (Join-Path $evidence '..\..\..')).Path
$runtime = Join-Path $repo 'assembly\g1_g2_runtime_v1'
$archiveHash = 'e47a05d0c41802bbfcf3a395fc831a6f0a57484f8568182d8994d00e14c00e1a'
$archive = Join-Path $repo 'P1_CONSOLIDATION\07_VALIDATION\P1_PRODUCT_BUILD10\BUILD07_BUILD10_EVIDENCE_ARCHIVE.zip'
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $archive).Hash.ToLowerInvariant() -ne $archiveHash) { throw 'Historical BUILD07-10 archive hash mismatch.' }
$env:PYTHONDONTWRITEBYTECODE = '1'

# A local clean clone uses committed files only; active worktrees are untouched.
$tempRoot = Join-Path ([IO.Path]::GetTempPath()) ('p1-build11-clean-' + [guid]::NewGuid().ToString('N'))
git clone --local --no-hardlinks --no-checkout --branch p1-native-build11 $repo $tempRoot
if ($LASTEXITCODE -ne 0) { throw 'Could not create clean local clone.' }
git -C $tempRoot checkout --detach HEAD
if ($LASTEXITCODE -ne 0) { throw 'Could not check out committed native source.' }
$cleanEvidence = Join-Path $tempRoot 'P1_CONSOLIDATION\07_VALIDATION\P1_PRODUCT_BUILD11'
$cleanRuntime = Join-Path $tempRoot 'assembly\g1_g2_runtime_v1'
$log = Join-Path $evidence 'NATIVE_CLEAN_REPLAY_TRANSCRIPT.txt'
$summary = [System.Collections.Generic.List[string]]::new()

# Regenerate BUILD10 into the extracted copy, leaving historical in-place receipts untouched.
Push-Location $cleanEvidence
try {
  python build_build10.py 2>&1 | Tee-Object -FilePath $log
  $genCode = $LASTEXITCODE
  $summary.Add("BUILD10 generator exit=$genCode")
  if ($genCode -ne 0) { throw 'BUILD10 artifact generation failed in clean snapshot.' }
} finally { Pop-Location }

Push-Location $cleanRuntime
try {
  $build10Out = & python -m pytest -q -rs -p no:cacheprovider `
    'tests/integration/test_p1_product_constitutional_convergence_v1.py' `
    (Join-Path $tempRoot 'P1_CONSOLIDATION\07_VALIDATION\P1_PRODUCT_BUILD10\tests\test_build10_artifact_contracts.py') 2>&1
  $build10Out | Set-Content -Encoding utf8 (Join-Path $tempRoot 'P1_CONSOLIDATION\07_VALIDATION\P1_PRODUCT_BUILD10\BUILD10_NEW_TEST_TRANSCRIPT.txt')
  $build10Code = $LASTEXITCODE
  $summary.Add("BUILD10 native checks exit=$build10Code")

  $native = & python -m pytest -q -p no:cacheprovider `
    'tests/integration/test_p1_product_constitutional_convergence_v1.py' `
    (Join-Path $tempRoot 'P1_CONSOLIDATION\07_VALIDATION\P1_PRODUCT_BUILD10\tests\test_build10_artifact_contracts.py') `
    (Join-Path $cleanEvidence 'test_native_snapshot_resolution.py') `
    'tests/integration/test_p1_product_adversarial_controls_v1.py' 2>&1
  $native | Tee-Object -FilePath $log -Append
  $nativeCode = $LASTEXITCODE
  $summary.Add("BUILD10/11 native checks exit=$nativeCode")

  $reg = @(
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
  $regOut = & python -m pytest -q -rs -p no:cacheprovider @reg 2>&1
  $regOut | Set-Content -Encoding utf8 (Join-Path $tempRoot 'P1_CONSOLIDATION\07_VALIDATION\P1_PRODUCT_BUILD10\BUILD07_09_REGRESSION_TRANSCRIPT.txt')
  $regOut | Tee-Object -FilePath $log -Append
  $regCode = $LASTEXITCODE
  $summary.Add("BUILD07-09 regression exit=$regCode")
} finally { Pop-Location }
$cleanBuild10 = Join-Path $tempRoot 'P1_CONSOLIDATION\07_VALIDATION\P1_PRODUCT_BUILD10'
Push-Location $cleanBuild10
try {
  python finalize_build10.py 2>&1 | Tee-Object -FilePath $log -Append
  $finCode = $LASTEXITCODE
  $summary.Add("BUILD10 finalizer exit=$finCode")
} finally { Pop-Location }
$summary | Add-Content -Encoding utf8 $log
Write-Output "Clean snapshot: $tempRoot"
Write-Output ($summary -join '; ')
if ($nativeCode -ne 0 -or $build10Code -ne 0 -or $genCode -ne 0 -or $finCode -ne 0 -or $regCode -ne 0) { exit 1 }
