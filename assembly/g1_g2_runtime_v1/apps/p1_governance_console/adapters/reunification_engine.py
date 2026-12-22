"""Layer 3: Generic Governed Reunification & Conservation Matrix Engine (Sections 3 & 4).

Project-agnostic (reusable beyond Brody). Never launches Brody from PC1.
Never equates AST/structural equality with behavioral equivalence.
Verifies every initial element has an explicit conservation state (no silent loss).
"""
from __future__ import annotations

import hashlib
import json
from typing import Any


CONSERVATION_STATES = (
    "PRESERVED",
    "RETAINED_VARIANT",
    "COMPOSED",
    "EQUIVALENCE_PROVEN",
    "IMPLEMENTATION_PENDING",
    "REPAIR_PENDING",
    "HOLD_UNRESOLVED",
)


def _sha256(obj: Any) -> str:
    raw = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def get_synthetic_isolated_corpus() -> dict[str, Any]:
    """Isolated test corpus with homonyms, historical variants, complementary functions, and conflicts."""
    return {
        "corpus_id": "CORPUS-LAB-ISOLATED-V3",
        "elements": [
            {
                "id": "E1", "name": "normalize_token", "source": "v1/lex.py", "ast_hash": "aaa111",
                "signature": "(text: str) -> str", "objective": "lexing", "depends_on": [],
                "status_hint": "HISTORICAL_VARIANT", "has_behavioral_proof": False,
            },
            {
                "id": "E2", "name": "normalize_token", "source": "v2/lex.py", "ast_hash": "bbb222",
                "signature": "(text: str, lower: bool) -> str", "objective": "lexing", "depends_on": [],
                "status_hint": "HISTORICAL_VARIANT", "has_behavioral_proof": False,
            },
            {
                "id": "E3", "name": "route_intent", "source": "v1/router.py", "ast_hash": "ccc333",
                "signature": "(ctx: dict) -> str", "objective": "routing_A", "depends_on": ["E1"],
                "status_hint": "HOMONYM_CONFLICT", "has_behavioral_proof": False,
            },
            {
                "id": "E4", "name": "route_intent", "source": "v2/cognition.py", "ast_hash": "ccc333",
                "signature": "(ctx: dict) -> str", "objective": "cognition_B", "depends_on": ["E2"],
                "status_hint": "HOMONYM_CONFLICT", "has_behavioral_proof": False,
            },
            {
                "id": "E5", "name": "audit_trail_hook", "source": "v2/audit.py", "ast_hash": "ddd444",
                "signature": "(event: dict) -> None", "objective": "audit", "depends_on": ["E3"],
                "status_hint": "COMPLEMENTARY", "has_behavioral_proof": True,
            },
            {
                "id": "E6", "name": "legacy_parser_fix", "source": "v1/broken.py", "ast_hash": "eee555",
                "signature": "(raw: bytes) -> dict", "objective": "parsing", "depends_on": ["MISSING_DEP"],
                "status_hint": "REPAIR_NEEDED", "has_behavioral_proof": False,
            },
        ],
    }


def run_governed_reunification(
    corpus: dict[str, Any],
    *,
    resume_checkpoint: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Classify elements, detect losses/conflicts, build queues & conservation matrix."""
    elements = corpus.get("elements", [])
    already_processed = set(resume_checkpoint.get("processed_ids", [])) if resume_checkpoint else set()
    by_name: dict[str, list[dict[str, Any]]] = {}
    for el in elements:
        by_name.setdefault(el["name"], []).append(el)

    all_ids = {el["id"] for el in elements}
    matrix: list[dict[str, Any]] = []
    implementation_queue: list[dict[str, Any]] = []
    repair_queue: list[dict[str, Any]] = []
    localized_holds: list[dict[str, Any]] = []
    merge_proposals: list[dict[str, Any]] = []

    for el in elements:
        eid = el["id"]
        if eid in already_processed:
            continue
        peers = by_name.get(el["name"], [])
        missing_deps = [d for d in el.get("depends_on", []) if d not in all_ids]
        objectives = {p.get("objective") for p in peers}
        ast_hashes = {p.get("ast_hash") for p in peers}

        # Deterministic classification (never equates AST equality with behavioral equivalence)
        if missing_deps or el.get("status_hint") == "REPAIR_NEEDED":
            classification = "REPAIR_REQUIRED"
            conservation_state = "REPAIR_PENDING"
            repair_queue.append({"id": eid, "name": el["name"], "missing_deps": missing_deps, "reason": "DEPENDENCY_OR_REPAIR_REQUIRED"})
        elif len(peers) > 1 and len(objectives) > 1:
            classification = "HOMONYM_DISTINCT_OBJECTIVES"
            conservation_state = "HOLD_UNRESOLVED"
            localized_holds.append({
                "id": eid,
                "name": el["name"],
                "reason": "HOMONYM_WITH_DISTINCT_OBJECTIVES_AST_NOT_SUFFICIENT",
                "ast_equal": len(ast_hashes) == 1,
            })
        elif len(peers) > 1:
            classification = "HISTORICAL_VARIANT"
            if el.get("has_behavioral_proof"):
                conservation_state = "EQUIVALENCE_PROVEN"
            else:
                conservation_state = "RETAINED_VARIANT"
                merge_proposals.append({
                    "name": el["name"],
                    "candidate_id": eid,
                    "status": "HOLD_PENDING_BEHAVIORAL_PROOF",
                    "ast_equal": len(ast_hashes) == 1,
                })
        elif el.get("status_hint") == "COMPLEMENTARY":
            classification = "COMPLEMENTARY_FUNCTION"
            conservation_state = "COMPOSED"
            implementation_queue.append({"id": eid, "name": el["name"], "action": "COMPOSE_COMPLEMENTARY"})
        else:
            classification = "UNIQUE_ELEMENT"
            conservation_state = "PRESERVED"

        matrix.append({
            "element_id": eid,
            "name": el["name"],
            "source": el.get("source", ""),
            "ast_hash": el.get("ast_hash", ""),
            "classification": classification,
            "conservation_state": conservation_state,
            "missing_dependencies": missing_deps,
            "behavioral_equivalence_proven": bool(el.get("has_behavioral_proof", False)),
            "trace_sha256": _sha256({"id": eid, "classification": classification, "state": conservation_state}),
        })

    accounted_ids = {m["element_id"] for m in matrix} | already_processed
    silent_losses = sorted(all_ids - accounted_ids)
    state_counts = {s: sum(1 for m in matrix if m["conservation_state"] == s) for s in CONSERVATION_STATES}

    checkpoint_out = {
        "corpus_id": corpus.get("corpus_id", "GENERIC_CORPUS"),
        "processed_ids": sorted(accounted_ids),
        "checkpoint_sha256": _sha256(sorted(accounted_ids)),
    }

    return {
        "schema": "OBSIDIA_GOVERNED_REUNIFICATION_V3",
        "decision_authority": "KX108_ONLY",
        "merge_executed": False,
        "ast_equals_behavior": False,
        "initial_count": len(elements),
        "accounted_count": len(accounted_ids),
        "silent_losses": silent_losses,
        "zero_silent_loss": len(silent_losses) == 0,
        "counter_equality_not_sufficient_notice": "L'égalité des compteurs ne suffit pas : chaque élément possède une disposition explicite dans la matrice.",
        "state_counts": state_counts,
        "conservation_matrix": matrix,
        "implementation_queue": implementation_queue,
        "repair_queue": repair_queue,
        "localized_holds": localized_holds,
        "merge_proposals": merge_proposals,
        "resume_checkpoint": checkpoint_out,
    }
