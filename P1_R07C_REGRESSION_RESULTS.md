# P1-R07C ? R?sultats de r?gression

Regression execution from `assembly/g1_g2_runtime_v1` after R07C implementation:

```powershell
python -m py_compile scripts/obsidia_constitutional_jurisdiction_v1.py scripts/obsidia_caisson_vide_v1.py scripts/obsidia_cognitive_runtime_bridge_v1.py scripts/obsidia_governed_build_convergence_v1.py scripts/obsidia_p1_authority_registry_extension_v1.py scripts/obsidia_os_authority_bindings_v1.py obsidia_os4_registry_sigma_bridge_v1.py tests/integration/test_p1_r07c_native_connections_v1.py tests/integration/test_p1_r07b_constitution_connections_v1.py tests/integration/test_p1_genesis_g4q_convergence_v1.py
```

Compilation result: exit code 0.

Integrated pytest command:

```powershell
python -m pytest -q -rs tests/integration/test_p1_r07c_native_connections_v1.py tests/integration/test_p1_r07b_constitution_connections_v1.py tests/integration/test_p1_r07a_constitution_connections_v1.py tests/integration/test_p1_genesis_g4q_convergence_v1.py tests/integration/test_p1_admin_cli_v1.py tests/integration/test_founder_genesis_candidate_v1.py tests/integration/test_p1_c275_authority_boundaries_stdlib_v1.py tests/integration/test_p1_c297_authority_preflight_v1.py tests/integration/test_sigma_guard_independent_attestation_v1.py tests/integration/test_sigma_tooling_build_atomic_candidates_v1.py tests/integration/test_sigma_rule_measurements_candidate_v1.py tests/integration/test_os4_sigma_guard_boundary_v1.py tests/integration/test_p1_r06_transaction_convergence_v1.py tests/integration/test_p1_r06b_candidate_wiring_v1.py
```

Final result: **106 passed, 1 skipped, 8 subtests passed**. The only skip remains `tests/integration/test_sigma_tooling_build_atomic_candidates_v1.py:259`: `Ecom runtime import is absent in this worktree`; it was not bypassed.

The first execution found three integration defects: a prepared context envelope was revalidated as raw input, the organization review inspected `status` rather than the native action record `schema`, and the R07B OS2 inventory assertion expected its former state. These were fixed without relaxing refusal or authorization boundaries. The result above is the rerun after those fixes.

Tests R07C ajout?s ou ?tendus: `tests/integration/test_p1_r07c_native_connections_v1.py`, `tests/integration/test_p1_genesis_g4q_convergence_v1.py`. Modules concern?s: juridiction, caisson, bridge cognitif, gouvern? BUILD, registre C655, bindings OS2 et bridge OS4.

The R07B result (97 passed, 1 skipped, 8 subtests) is historical and is not added to R07C counts.
