# P1 native operational projection and industrial reconstruction

Base archive SHA256: `6c75a60c95f2830e61813fc1eaccdf6a524cb8df88fd73bdf0d9c14909697d9a`.

This package carries forward the complete audited archive and includes the changed runtime sources, tests, complete delta, qualification results, JUnit, checkpoint and matrix. LLVM uses LLVM C API module parsing and iterators. MLIR uses native verified generic operation printing. WebAssembly uses WABT validation and disassembly.

Qualification: 89 PASS, 0 failures, 0 errors, 0 skips. LLVM fixture exercised VALUE, STATE, READ, WRITE, FLOW, COND, LOOP, CALL and RETURN as candidate bindings; EVENT, TIME and ERROR remain unrepresented. MLIR/WASM mappings are candidate-only. No source program or WASM module was executed or instantiated. No causal relation is claimed.

Coverage remains bounded: 318 LLVM passes discovered, 64 sampled, 59 qualified; 44 MLIR dialects discovered, 11 representative profiles qualified. `wasm-ld` is missing. APT simulation indicates packages `lld-18` and `lld`; actual installation needs sudo and was not performed. Windows C: free space was approximately 113.8 GB; WSL root reported approximately 1.0 TB available.

Authority status: `KX108_ONLY`, `FREEZE=HOLD`, `RELEASE=HOLD`. KX108 mother unchanged; no commit/push.
