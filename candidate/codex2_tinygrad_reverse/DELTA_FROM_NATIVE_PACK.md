# Écarts entre le pack natif et le WIP Codex 1

Comparaison exacte des snapshots IR/Kernel Language relus dans le dépôt canonique avec les membres homonymes du ZIP natif SHA256 `036bd8f7…`. Codex 2 n'a pas appliqué ces changements.

| Snapshot actuel | Membre du pack natif | Résultat | SHA256 actuelle | SHA256 pack |
|---|---|---|---|---|---|
| `references/ir_reverse/obsidia_ir_l2_v1.py` | `assembly/g1_g2_runtime_v1/obsidia_ir_l2_v1.py` | `BYTE_IDENTICAL` | `660d043cff67bdc947d69cfffd25ff849a8717457fa3f7175b39d3a36001387b` | `660d043cff67bdc947d69cfffd25ff849a8717457fa3f7175b39d3a36001387b` |
| `references/ir_reverse/OBSIDIA_IR_OPERATION_GRAPH_CANDIDATE_V1.schema.json` | `assembly/g1_g2_runtime_v1/contracts/OBSIDIA_IR_OPERATION_GRAPH_CANDIDATE_V1.schema.json` | `BYTE_IDENTICAL` | `a6fed3f4e1a3875564f3eda74ad349c0f8a480efb3ab1d6f30d6e558d4d6d710` | `a6fed3f4e1a3875564f3eda74ad349c0f8a480efb3ab1d6f30d6e558d4d6d710` |
| `references/ir_reverse/obsidia_ir_operation_graph_v1.py` | `assembly/g1_g2_runtime_v1/obsidia_ir_operation_graph_v1.py` | `BYTE_IDENTICAL` | `3c8af5d2647a026fe4370e447946b5100fe3f03c90ed8f42f7ff776a91f174ac` | `3c8af5d2647a026fe4370e447946b5100fe3f03c90ed8f42f7ff776a91f174ac` |
| `references/ir_reverse/obsidia_ir_trace_v1.py` | `assembly/g1_g2_runtime_v1/obsidia_ir_trace_v1.py` | `DIVERGED_FROM_NATIVE_PACK` | `41bb2975817c86dc24767e638f99a816f3fda0d903b4e25537bf182d39114ff3` | `e8ae0939625fe708d14cd18f9e7a8e180153f7275610932b842a0afb947810e8` |
| `references/kernel_language/obsidia_kernel_language_binding_candidate_v1.py` | `assembly/g1_g2_runtime_v1/obsidia_kernel_language_binding_candidate_v1.py` | `BYTE_IDENTICAL` | `e6747a0b160b13b3331cfb02f6d0708595f31325d4a7e1a9924b54294a18dedc` | `e6747a0b160b13b3331cfb02f6d0708595f31325d4a7e1a9924b54294a18dedc` |
| `references/kernel_language/ObsidiaKernelLanguageBoundaryV1_1.lean` | `assembly/g1_g2_runtime_v1/contracts/ObsidiaKernelLanguageBoundaryV1_1.lean` | `BYTE_IDENTICAL` | `b16e526add8613253caa177f2ad9d91d52947fbb7997f194b4bb8aeee2ef2835` | `b16e526add8613253caa177f2ad9d91d52947fbb7997f194b4bb8aeee2ef2835` |
| `references/kernel_language/P1_IR_KERNEL_LANGUAGE_HISTORICAL_BINDING_V1.lean` | `assembly/g1_g2_runtime_v1/contracts/P1_IR_KERNEL_LANGUAGE_HISTORICAL_BINDING_V1.lean` | `BYTE_IDENTICAL` | `eeae2e57dc598d5a378956ba846f7330e4d9f81015aaf82e864f65381c3fb2e7` | `eeae2e57dc598d5a378956ba846f7330e4d9f81015aaf82e864f65381c3fb2e7` |
| `references/kernel_language/P1_KERNEL_LANGUAGE_BINDING_CANDIDATE_V1.lean` | `assembly/g1_g2_runtime_v1/contracts/P1_KERNEL_LANGUAGE_BINDING_CANDIDATE_V1.lean` | `NOT_PRESENT_IN_NATIVE_PACK` | `94af58076d49e11660b310f11b263bbb6f1a52d5eb4b8b47c6b75a17c10307b3` | `` |
