KX108 P0 - Exact canonical PRE action binding (candidate, not committed)

Only run in isolated worktree:
C:\Users\User\.codex\visualizations\2026\11\kx108_zero_vote_guard_fix
Branch: fix/kx108-zero-vote-guard-v1

PowerShell commands after extracting this ZIP:

$wt = 'C:\Users\User\.codex\visualizations\2026\11\kx108_zero_vote_guard_fix'
Set-Location $wt
python -X utf8 "$env:TEMP\KX108_P0_ACTION_BINDING_V1\kx108_p0_patch.py"
if ($LASTEXITCODE -ne 0) { throw 'PATCH_ABORTED' }
python -X utf8 "$env:TEMP\KX108_P0_ACTION_BINDING_V1\kx108_p0_tests.py"
if ($LASTEXITCODE -ne 0) { throw 'TEST_FILE_CREATION_ABORTED' }
$env:PYTHONDONTWRITEBYTECODE = '1'
python -m pytest tests/cli/test_k1_pre_action_binding_red_v1.py tests/cli/test_k1_pre_action_binding_positive_v1.py sigma/tests/test_kx108_pre_phase_gate_v1.py sigma/tests/test_kx108_pre_provenance_red_v1.py sigma/tests/test_kx108_zero_vote_guard_v1.py -q -p no:cacheprovider
Write-Host "TARGET_EXIT_CODE=$LASTEXITCODE"
git diff --check
git status --short

The patch checks existing code anchors and parses ALL changes before any write. It backs up 3 original files under TEMP. It never commits, resets or pushes. The new tests use pytest tmp_path, with ledger consumption explicitly directed to private test paths. This bundle is not an assertion of successful tests on your local Windows worktree. Send back pytest output.

Coverage: strict FILESYSTEM_FILE + UPDATE_TARGET_FROM_SOURCE + exactly one WRITE, proposal->child deterministic identity, scope/base/worktree/content SHA and precondition, canonical PRE evidence and approval recheck, before issuance and before nonce reservation.

Other mappings (DELETE, multi-patch, CONTENT-only children) are refused.

Known residual: independent full byte-fidelity of legacy rollback and source/target races between the final verification and disk mutation are not established by these tests; don't claim global P0 closure before full integration regression and dedicated TOCTOU/rollback testing.
