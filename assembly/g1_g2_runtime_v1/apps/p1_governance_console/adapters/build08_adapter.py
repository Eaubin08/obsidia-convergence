"""Layer 3: Real Read-Only Adapter to Codex 3 BUILD08 (V7 Section 5).

Consumes P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD08/ and
obsidia_product_structural_optimization_v1 read-only without modifying Codex 3 files
or fabricating native analysis results.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

from ..config.console_config import ASSEMBLY_ROOT, REPO_ROOT

BUILD08_DIR = REPO_ROOT / "P1_CONSOLIDATION" / "07_VALIDATION" / "P1_PRODUCT_BUILD08"


def _ensure_assembly_path() -> None:
    s = str(ASSEMBLY_ROOT)
    if s not in sys.path:
        sys.path.insert(0, s)


def inspect_build08_status() -> dict[str, Any]:
    if not BUILD08_DIR.exists():
        return {
            "found": False,
            "status": "NOT_DELIVERED",
            "checked_path": str(BUILD08_DIR),
            "slots": [],
        }

    receipt = {}
    rec_p = BUILD08_DIR / "FINAL_RECEIPT_BUILD08.json"
    if rec_p.exists():
        receipt = json.loads(rec_p.read_text(encoding="utf-8-sig"))

    reg = {}
    reg_p = BUILD08_DIR / "P1_NATIVE_CAPABILITY_REGISTRY.json"
    if reg_p.exists():
        reg = json.loads(reg_p.read_text(encoding="utf-8-sig"))

    manifest_verified = False
    manifest_count = 0
    m_p = BUILD08_DIR / "SHA256_MANIFEST.json"
    if m_p.exists():
        try:
            m_data = json.loads(m_p.read_text(encoding="utf-8-sig"))
            entries = m_data.get("files", m_data) if isinstance(m_data, dict) else m_data
            if isinstance(entries, dict):
                manifest_verified = all(
                    (BUILD08_DIR / k).exists() and hashlib.sha256((BUILD08_DIR / k).read_bytes()).hexdigest().lower() == str(v).lower()
                    for k, v in entries.items()
                )
                manifest_count = len(entries)
            elif isinstance(entries, list):
                ok = True
                for item in entries:
                    fn = item.get("file") or item.get("path") or item.get("name")
                    sh = item.get("sha256")
                    if fn and sh:
                        manifest_count += 1
                        fp = BUILD08_DIR / fn
                        if not fp.exists() or hashlib.sha256(fp.read_bytes()).hexdigest().lower() != str(sh).lower():
                            ok = False
                manifest_verified = ok and manifest_count > 0
        except Exception:
            manifest_verified = False

    return {
        "found": True,
        "status": receipt.get("status", "BUILD08_FOUND"),
        "checked_path": str(BUILD08_DIR),
        "manifest_verified": manifest_verified,
        "manifest_entries": manifest_count,
        "final_receipt": receipt,
        "capability_registry": reg,
        "authorizing": False,
    }


def call_build08_analyze_structure(model: dict[str, Any]) -> dict[str, Any]:
    _ensure_assembly_path()
    try:
        import obsidia_product_structural_optimization_v1 as b8
        val = b8.validate_model(model)
        if not val.get("valid", True):
            return {"invocation_type": "APPEL_NATIF_REEL", "qualification": "NATIVE_REFUSAL_OBSERVED", "native_result": val}
        res = b8.analyze_structure(model)
        return {
            "invocation_type": "APPEL_NATIF_REEL",
            "qualification": "NATIVE_CALL_OBSERVED",
            "module": "obsidia_product_structural_optimization_v1.analyze_structure",
            "authorizing": False,
            "native_result": res,
        }
    except Exception as exc:
        return {"invocation_type": "INDISPONIBLE", "qualification": "NOT_DELIVERED", "error": str(exc)}


def call_build08_compare_candidates(candidates_spec: list[dict[str, Any]], criteria: list[dict[str, Any]]) -> dict[str, Any]:
    _ensure_assembly_path()
    try:
        import obsidia_product_structural_optimization_v1 as b8
        built = [b8.make_candidate(**c) if "candidate_sha256" not in c else c for c in candidates_spec]
        res = b8.compare_candidates(built, criteria=criteria)
        return {
            "invocation_type": "APPEL_NATIF_REEL",
            "qualification": "NATIVE_CALL_OBSERVED",
            "module": "obsidia_product_structural_optimization_v1.compare_candidates",
            "authorizing": False,
            "candidates": built,
            "native_result": res,
        }
    except Exception as exc:
        return {"invocation_type": "INDISPONIBLE", "qualification": "NOT_DELIVERED", "error": str(exc)}


def call_build08_to_mission_candidate(candidate_spec: dict[str, Any]) -> dict[str, Any]:
    _ensure_assembly_path()
    try:
        import obsidia_product_structural_optimization_v1 as b8
        if "candidate_sha256" in candidate_spec:
            cand = candidate_spec
        else:
            cand = b8.make_candidate(
                candidate_id=str(candidate_spec.get("candidate_id", "CAND-1")),
                objective=str(candidate_spec.get("objective", "Optimize")),
                baseline=candidate_spec.get("baseline", {"calls": 5}),
                transformation=candidate_spec.get("transformation", {"calls": 4}),
                resources=candidate_spec.get("resources", ["isolated_workspace"]),
                dependencies=candidate_spec.get("dependencies", []),
                constraints=candidate_spec.get("constraints", ["NO_CLIENT_REAL_EFFECT"]),
                preserve=candidate_spec.get("preserve", ["readonly"]),
                expected_effects=candidate_spec.get("expected_effects", {"calls": 4}),
                adverse_effects=candidate_spec.get("adverse_effects", []),
                validation_method=str(candidate_spec.get("validation_method", "LAB_TEST")),
                provenance={"sources": candidate_spec.get("source_refs", ["console"])},
            )
        res = b8.to_mission_candidate(
            cand,
            tasks=["T1_INSPECT"],
            tools=["ast_readonly"],
            skills=["structural_check"],
            resources=["isolated_workspace"],
            environment="PC1_LAB",
            acceptance=["proof_sha256_present"],
            resume_conditions=["checkpoint_verified"],
        )
        return {
            "invocation_type": "APPEL_NATIF_REEL",
            "qualification": "NATIVE_CALL_OBSERVED",
            "module": "obsidia_product_structural_optimization_v1.to_mission_candidate",
            "authorization": "NOT_GRANTED",
            "native_result": res,
        }
    except Exception as exc:
        return {"invocation_type": "INDISPONIBLE", "qualification": "NOT_DELIVERED", "error": str(exc)}
