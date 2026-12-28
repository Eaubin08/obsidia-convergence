# P1 Translator Foundation — 14 December 2026

This package contains the full P1 IR/Reverse/OS3/Kernel Language source slice,
the modified OS3 historical producer route, targeted tests, formal sources,
results, checkpoint and matrix.

## Reproduction

From `assembly/g1_g2_runtime_v1`:

```powershell
.\scripts\build_p1_ir_kernel_language_binding.ps1
python -m pytest tests/integration/test_ir_operation_graph_v1.py tests/integration/test_kernel_language_binding_candidate_v1.py tests/integration/test_ir_trace_and_os3_binding_v1.py tests/integration/test_ir_structural_reverse_v1.py tests/integration/test_ir_l2_structural_v1.py tests/integration/test_product_structural_router_v1.py tests/integration/test_kx108_readonly_context_bridge_v1.py -q
```

The OS3 producer integration tests use the exact worktree at
`C:\Users\User\Downloads\G575_OBSIDURE_PC2_VERIFY` by default. To point them
at an equivalent extracted source tree, set `P1_HISTORICAL_OS3_ROOT` first.
They invoke the real route handler in an isolated Python process; they do not
make an HTTP request to a running service.

## Qualified result and limits

- 60 targeted tests pass; no failures or skips.
- The operation graph is a candidate P1 schema over the historical twelve IR
  tokens. Capture order is not causality. CALL and WRITE are represented only.
- The OS3 handler validates graph and reconstructed trace digests and returns
  a digest-linked readonly receipt. Provenance is not reauthenticated.
- Lean imports the exact historical `KernelLanguageSignal` and
  `ReadonlyBoundary` types. The model theorem and Python/Lean vector check do
  not establish runtime conformance or action admissibility.
- No HTTP production endpoint, KX108 mother, authority register, or action
  execution was changed or activated. `KX108_ONLY`, `FREEZE=HOLD`, and
  `RELEASE=HOLD` remain in force.
