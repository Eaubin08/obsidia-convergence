from __future__ import annotations

import json
import sys
from pathlib import Path

runtime = Path("/mnt/c/Users/User/obsidia-convergence-p1-build-repair/assembly/g1_g2_runtime_v1")
sys.path.insert(0, str(runtime))
import obsidia_translation_composition_v1 as module

source = (
    "declare i32 @may_throw()\n"
    "declare i32 @__gxx_personality_v0(...)\n"
    "define i32 @invoke_probe() personality ptr @__gxx_personality_v0 {\n"
    "entry:\n"
    "  %v = invoke i32 @may_throw() to label %ok unwind label %lpad\n"
    "ok:\n"
    "  ret i32 %v\n"
    "lpad:\n"
    "  %lp = landingpad { ptr, i32 } cleanup\n"
    "  ret i32 0\n"
    "}\n"
)
result = module.compose_translation(source_format="LLVM_IR_TEXT", target_format="IR_OPERATIONAL_STRUCTURE",
    source=source, source_ref="lab:llvm-invoke-successors", context={"execution_scope": "LABORATORY"})
projection = result["result"]["native_output"]
invoke = next(row for row in projection["native_module"]["instructions"] if "invoke" in row["native_text"])
blocks = {block["native_id"] for block in projection["native_module"]["basic_blocks"]}
assert len(invoke["successor_block_ids"]) == 2
assert set(invoke["successor_block_ids"]).issubset(blocks)
print(json.dumps({"status": "PASS", "successors": invoke["successor_block_ids"],
    "known_blocks": sorted(blocks), "platform": "Ubuntu WSL native LLVM C API", "execution": False}, sort_keys=True))
result_path = Path("/mnt/c/Users/User/obsidia-convergence-p1-build-repair/P1_CONSOLIDATION/07_VALIDATION/P1_TRANSLATOR_CODEX1_STRUCTURAL_LAW_CAPITALIZATION_20261215/WSL_LLVM_INVOKE_REPLAY.json")
result_path.write_text(json.dumps({"status": "PASS", "successors": invoke["successor_block_ids"],
    "known_blocks": sorted(blocks), "platform": "Ubuntu WSL native LLVM C API", "execution": False,
    "library": module._local_llvm_c_api_library()}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
