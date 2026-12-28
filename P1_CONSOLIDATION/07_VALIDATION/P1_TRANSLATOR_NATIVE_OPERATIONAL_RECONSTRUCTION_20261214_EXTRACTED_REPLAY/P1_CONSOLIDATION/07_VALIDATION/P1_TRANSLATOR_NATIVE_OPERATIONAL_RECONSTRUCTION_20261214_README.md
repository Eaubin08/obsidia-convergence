# P1 native operational projection and industrial reconstruction

Base archive SHA256: `6c75a60c95f2830e61813fc1eaccdf6a524cb8df88fd73bdf0d9c14909697d9a`.

This package carries forward the complete audited archive, replaces only the unified runtime/test/checkpoint/matrix/qualification files, and adds the LLVM C API binding plus candidate MLIR and WABT native operation projections.

Qualification: 89 PASS, 0 failure, 0 error, 0 skip in `P1_TRANSLATOR_NATIVE_OPERATIONAL_PROJECTION_TARGETED_20261214.xml`. LLVM is parsed with LLVM C API. MLIR is verified and emitted by `mlir-opt-18` in generic operation form. WebAssembly modules are validated and disassembled by WABT. No source program or WASM module is executed or instantiated. Candidate mappings are not historical canonical contracts and do not establish causal relations.

The 12-token IR alphabet is unchanged. The LLVM subset leaves EVENT, TIME and ERROR unrepresented; MLIR/WASM mappings are candidate-only and not complete dialect/opcode qualification. LLVM pass profile remains 59/64, MLIR representative profiles 11/44 discovered dialects. `wasm-ld` is missing. APT simulation indicates packages `lld-18` and `lld`; actual installation needs sudo and was not performed. Windows C: free space was 113,840,140,288 bytes at capture; WSL root had about 1,007,146,590,208 bytes available.

Authority status: `KX108_ONLY`, `FREEZE=HOLD`, `RELEASE=HOLD`. KX108 mother unchanged; no commit/push.
