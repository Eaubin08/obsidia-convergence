# P1 LLVM / MLIR / WASM convergence ? 14 December 2026

This archive continues the audited base `P1_TRANSLATOR_INDUSTRIAL_COMPOSITION_20261214.zip` (SHA256 `39bb958042127d09fb26b94dab85eb900fc53ba279306482c72022c6405bf77f`). It preserves its contents and updates the canonical runtime source and tests with the deltas below.

## Qualification

- Native integration suite: 85 passed, 0 failed, 0 errors, 0 skipped.
- WSL2 fixed transformation profiles: 31 tested, 31 qualified.
- Expanded catalogue profiles: 111 tested, 106 qualified. This is partial: five LLVM pass fixtures remain unqualified; see the JSON report for each exact reason.
- LLVM: 318 pass names discovered; 64 bounded fixture profiles tested; 59 qualify for their recorded fixtures.
- MLIR: 44 dialects discovered; 11 representative operation/dialect profiles qualified. This is not qualification of all operations in each dialect.
- Pandoc: 12 reader/writer profiles qualified with reader-specific AST markers and receipt checks.
- WABT/Binaryen: 24 module transformation profiles qualified.
- LLVM wasm32 object backend composes to WABT object inspection. `wasm-ld`/`lld` are absent, so no final linked WebAssembly module is claimed.

The operation projection maps only explicit LLVM textual syntax to VALUE, FLOW, READ, WRITE, CALL, RETURN and COND in the historical 12-token IR alphabet. This remains a candidate binding; it does not claim semantic understanding, runtime execution, causality or a historical canonical graph relation.

WSL2 Ubuntu is qualified as a guest environment only, not as native Linux. No source program, executable or WebAssembly module was run or instantiated. KX108 mother is unchanged. KX108_ONLY; FREEZE=HOLD; RELEASE=HOLD; no commit or push.

## Files

`P1_TRANSLATOR_LLVM_MLIR_WASM_CONVERGENCE_20261214_QUALIFICATION.json` contains exact run results and environment profile. `...CATALOGUES.json` contains fresh native catalogue output. `...TARGETED_FINAL.xml` is the JUnit receipt. The cumulative diff appends the changes since the audited base. `MANIFEST.sha256` hashes every other archive member.

The archive source and test payloads were independently extracted and replayed: 85 passed, 0 failed, 0 errors, 0 skipped. The replay receipt identifies the pre-receipt archive SHA256 and verifies that the final packaged source and test hashes match the extracted payload. The archive was then updated only with the replay receipt, checkpoint entry, and refreshed manifest.
