from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path


HERE = Path(__file__).resolve().parents[1]
SOURCE_A = HERE / "QUARANTAINE"
SOURCE_B = HERE / "SOURCE_B" / "OBSIDIA_X138_P1_NATIVE_MEMORY_RECOVERY"
DEST = HERE / "DEMO_ENV"

B_PATHS = [
    "brody/__init__.py",
    "brody/memory/brody_memory_intake_gate.py",
    "brody/memory/brody_memory_human_validation_gate.py",
    "brody/memory/brody_memory_candidate_builder.py",
    "brody/memory/brody_session_memory_ledger_readonly_v2.py",
    "brody/memory/brody_project_memory_adapter.py",
    "brody/memory/brody_memory_education_packet.py",
    "brody/memory/brody_memory_replay_packet.py",
    "brody/memory/experience_memory_v1.py",
    "tests/test_brody_memzum_activation_c2b_m2a.py",
    "tests/test_brody_memory_retrieval_query_c2b_m4b2b_p2a.py",
    "brody/cognition/trees/tree_registry.py",
    "brody/cognition/trees/tree_signal_packet.py",
    "brody/cognition/trees/tree_activation_vector.py",
    "brody/cognition/trees/shazam_cognitif.py",
    "brody/cognition/trees/memory_world_mapper.py",
    "brody/cognition/trees/dominant_trees.py",
    "brody/linguistic/f10_foundations/__init__.py",
    "brody/linguistic/f10_foundations/native_forge/__init__.py",
    "brody/linguistic/f10_foundations/native_forge/x138_x144_integration/__init__.py",
    "brody/linguistic/f10_foundations/native_forge/x138_x144_integration/live_memory/__init__.py",
    "brody/linguistic/f10_foundations/native_forge/x138_x144_integration/live_memory/persistent_fractal_memory.py",
    "brody/linguistic/f10_foundations/native_forge/x138_x144_integration/live_memory/live_session_memory.py",
    "brody/linguistic/f10_foundations/native_forge/x138_x144_integration/live_memory/memory_native_cognitive_join.py",
    "brody/linguistic/f10_foundations/native_forge/x138_x144_integration/live_memory/memory_tree_consumption.py",
    "brody/linguistic/f10_foundations/native_forge/x138_x144_integration/live_memory/automatic_tree_bindings.py",
    "brody/linguistic/f10_foundations/native_forge/x138_x144_integration/live_memory/individual_memory_point_cloud.py",
    "brody/linguistic/f10_foundations/native_forge/x138_x144_integration/live_memory/stigmergic_terrain.py",
    "brody/linguistic/f10_foundations/native_forge/x138_x144_integration/live_memory/automatic_fractal_activation.py",
    "brody/linguistic/f10_foundations/native_forge/x138_x144_integration/live_memory/LIVE_MEMORY_ORGAN_BINDINGS.json",
    "brody/linguistic/f10_foundations/native_forge/x138_x144_integration/live_memory/NATIVE_MEMORY_JOIN_BINDING.json",
    "brody/linguistic/f10_foundations/native_forge/x138_x144_integration/live_memory/NATIVE_TREE_ASSOCIATION_CONTRACT.json",
    "brody/linguistic/f10_foundations/native_forge/x138_x144_integration/live_memory/MEMORY_TREE_CONSUMPTION_BINDINGS.json",
]

A_PATHS = [
    "brody/orchestration/session_orchestrator.py",
    "brody/memory/fractal.py",
    "brody/memory/ars_ard.py",
    "brody/memory/memzum.py",
    "brody/linguistic/f10_foundations/unicode_integrity.py",
    "brody/ir/obsidia_os0_ir.py",
    "brody/linguistic/f10_foundations/native_forge/construction.py",
    "brody/linguistic/f10_foundations/native_forge/grammar_forge_v1.py",
    "brody/linguistic/f10_foundations/native_forge/forge_x6.py",
    "brody/linguistic/f10_foundations/native_forge/x121_x125_integration/native_bindings.py",
    "brody/linguistic/f10_foundations/native_forge/x126_x130_integration/x129_fractal_tree_runtime.py",
    "brody/linguistic/f10_foundations/native_forge/x126_x130_integration/x129_typed_fractal_runtime.py",
    "brody/linguistic/f10_foundations/native_forge/x138_x144_integration/x144_native_producer_runtime.py",
    "brody/cognition/real_cognitive_join.py",
    "brody/cognition/action_meaning_validator.py",
    "brody/cognition/final_sense_halo.py",
    "brody/cognition/pre_action_calibrator.py",
    "brody/cognition/pre_reasoning_calibrator.py",
    "brody/cognition/pre_response_calibrator.py",
    "brody/linguistic/lexical_calibrator.py",
    "apps/obsidia_api/brody_memzum_activation_adapter.py",
    "apps/obsidia_api/brody_semantic_query_router.py",
]

EXCLUDED = [
    "temp_memory_store.json",
    "G18_PROCEDURAL_MEMORY_ADAPTER.jsonl",
    "*.original",
    "unqualified memory states",
]

OMITTED_PACKAGE_INITIALIZERS = [
    "brody/memory/__init__.py",
    "brody/cognition/__init__.py",
    "brody/cognition/trees/__init__.py",
    "brody/linguistic/__init__.py",
    "brody/orchestration/__init__.py",
]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def main() -> None:
    DEST.mkdir(parents=True, exist_ok=True)
    rows = []
    for source_name, root, paths in (
        ("SOURCE_B", SOURCE_B, B_PATHS),
        ("SOURCE_A", SOURCE_A, A_PATHS),
    ):
        for rel in paths:
            src = root / Path(rel)
            if not src.is_file():
                raise FileNotFoundError(f"selected source missing: {source_name}:{rel}")
            dst = DEST / Path(rel)
            if dst.exists():
                if sha256(dst) != sha256(src):
                    raise FileExistsError(f"selection collision with digest divergence: {rel}")
            else:
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
            digest = sha256(dst)
            if digest != sha256(src):
                raise IOError(f"copy digest mismatch: {source_name}:{rel}")
            rows.append({
                "relative_path": rel.replace("\\", "/"),
                "archive_origin": source_name,
                "archive_relative_path": rel.replace("\\", "/"),
                "sha256": digest,
                "size_bytes": src.stat().st_size,
                "executed": False,
            })
    selection = {
        "schema": "P1_S19_DEMO_SELECTION_MANIFEST_V1",
        "status": "LOCAL_CANDIDATE_NOT_AUTHENTICATED",
        "source_archives": {
            "SOURCE_A": "aec3203b7c60af527b30a83957648e00d43a6e0758f65da4292985bc805b410a",
            "SOURCE_B": "89434417728cf7f823a24f1f7494a2ff15846e0c13decec758f2022f4af8719d",
        },
        "selected_file_count": len(rows),
        "selected_files": rows,
        "excluded_from_execution": EXCLUDED,
        "omitted_package_initializers": OMITTED_PACKAGE_INITIALIZERS,
        "operational_integration_authorized": False,
        "automatic_knowledge_admission": False,
        "decision_authority": "KX108_ONLY",
    }
    (DEST / "SELECTION_MANIFEST.json").write_text(
        json.dumps(selection, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps({"selected_file_count": len(rows), "demo_root": str(DEST)}))


if __name__ == "__main__":
    main()
