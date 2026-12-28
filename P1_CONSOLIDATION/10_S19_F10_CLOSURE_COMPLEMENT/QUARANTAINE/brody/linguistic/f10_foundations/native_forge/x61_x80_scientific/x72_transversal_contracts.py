"""F10-X72 Phase III — Read-only isolated transversal contracts (LOT G, H, I).

No runtime activation. No write to Native Memory, KX108, SENS, or kernel.
All outputs are strictly read-only, consultative, and non-decisional.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any

from brody.linguistic.french_grammar import parse_utterance
from brody.linguistic.ir_projection import governable_summary
from .x72_native_clause_realization import realize_extended_clause_tree

TRANSVERSAL_BOUNDARY = {
    "readonly": True,
    "runtime_activated": False,
    "decision_authority": "KX108_ONLY",
    "emits_act": False,
    "memory_write": False,
    "kernel_mutation": False,
    "verified_fact": False,
}


def _digest(payload: Any) -> str:
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def build_grammatical_observation_envelope(text: str, *, language: str) -> dict[str, Any]:
    """LOT G: Lossless grammatical observation envelope + separate lossy feature index."""
    frame = parse_utterance(text, language=language)
    sa = frame.structural_analysis or {}
    tokens = sa.get("tokens", [])
    groups = sa.get("groups", [])
    deps = sa.get("dependencies", [])
    alternatives = sa.get("alternatives", [])

    lemma_candidates = []
    for g in groups:
        ch = g.get("verbal_chain") or {}
        for slot_name in ("lexical_part", "finite_verb", "finite_auxiliary"):
            slot = ch.get(slot_name) or {}
            if slot.get("lemma_candidates") or slot.get("lemma"):
                lemma_candidates.append({
                    "group_ref": g.get("id"),
                    "slot": slot_name,
                    "span": slot.get("span"),
                    "lemma": slot.get("lemma"),
                    "lemma_candidates": slot.get("lemma_candidates") or ([slot["lemma"]] if slot.get("lemma") else []),
                    "lemma_selection_status": slot.get("lemma_selection_status"),
                    "lemma_provenance": slot.get("lemma_provenance"),
                })

    feature_index = {
        "language": language,
        "token_count": len(tokens),
        "group_kinds": sorted({g.get("kind") for g in groups if g.get("kind")}),
        "relation_kinds": sorted({d.get("relation") for d in deps if d.get("relation")}),
        "alternative_kinds": sorted({a.get("kind") for a in alternatives if a.get("kind")}),
    }
    envelope = {
        "schema": "F10_X72_GRAMMATICAL_OBSERVATION_ENVELOPE_V0",
        "observation_id": f"obs:{language}:{_digest(text)[:16]}",
        "source_original": text,
        "language": language,
        "tokens": tokens,
        "lemma_candidates": lemma_candidates,
        "morphology": [
            {"token_ref": t.get("id"), "span": t.get("span"), "analyses": t.get("nature_analyses", [])}
            for t in tokens
        ],
        "groups": groups,
        "trees": {"clauses": [g for g in groups if g.get("kind") == "CLAUSE"]},
        "relations": deps,
        "governors": [{"relation": d.get("relation"), "head": d.get("head"), "dependent": d.get("dependent")} for d in deps],
        "scopes": sa.get("clause_relations", []),
        "constraints": list(getattr(frame, "constraints", []) or []),
        "alternatives": alternatives,
        "provenance": sa.get("provenance") or {"source_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()},
        "certainty": {"status": sa.get("status"), "verified_fact": False},
        "unknowns": list(sa.get("uncertainties", []) or []) + list(getattr(frame, "unresolved_references", []) or []),
        "transformation_lossless": True,
        "compact_feature_index": {
            "index": feature_index,
            "sha256": _digest(feature_index),
            "transformation_lossless": False,
            "fingerprint_equality_is_not_meaning_equality": True,
        },
        "governable_ir_summary": {
            "summary": governable_summary(frame),
            "transformation_lossless": False,
            "dropped_from_ir": ["lemma_candidates", "alternatives", "full_dependencies", "token_spans"],
        },
        "boundary": dict(TRANSVERSAL_BOUNDARY),
    }
    return envelope


def run_isolated_roundtrip(text: str, realization_request: dict[str, Any], *, language: str) -> dict[str, Any]:
    """LOT H: Isolated chain Input -> Structure A -> Restitution -> Structure B."""
    env_a = build_grammatical_observation_envelope(text, language=language)
    restituted = realize_extended_clause_tree(realization_request, language=language)
    if restituted.get("limitation_reason") or not restituted.get("text"):
        return {
            "schema": "F10_X72_ISOLATED_ROUNDTRIP_V0",
            "status": "HOLD",
            "reason": restituted.get("limitation_reason") or "RESTITUTION_UNAVAILABLE",
            "structure_a_id": env_a["observation_id"],
            "semantic_equivalence_claimed": False,
            "boundary": dict(TRANSVERSAL_BOUNDARY),
        }
    env_b = build_grammatical_observation_envelope(restituted["text"], language=language)
    rels_a = sorted({r.get("relation") for r in env_a["relations"] if r.get("relation")})
    rels_b = sorted({r.get("relation") for r in env_b["relations"] if r.get("relation")})
    lemmas_a = sorted({c for item in env_a["lemma_candidates"] if item["slot"] == "lexical_part" for c in item["lemma_candidates"]})
    lemmas_b = sorted({c for item in env_b["lemma_candidates"] if item["slot"] == "lexical_part" for c in item["lemma_candidates"]})
    lost = sorted(set(rels_a) - set(rels_b))
    added = sorted(set(rels_b) - set(rels_a))
    return {
        "schema": "F10_X72_ISOLATED_ROUNDTRIP_V0",
        "status": "PASS" if not lost and lemmas_a == lemmas_b else "PARTIAL",
        "input_text": text,
        "restituted_text": restituted["text"],
        "textual_identity": text == restituted["text"],
        "structure_a_id": env_a["observation_id"],
        "structure_b_id": env_b["observation_id"],
        "preserved_relations": sorted(set(rels_a) & set(rels_b)),
        "lost_relations": lost,
        "added_relations": added,
        "lexical_lemma_candidates_a": lemmas_a,
        "lexical_lemma_candidates_b": lemmas_b,
        "semantic_equivalence_claimed": False,
        "boundary": dict(TRANSVERSAL_BOUNDARY),
    }


def build_experience_record_candidate(
    *,
    observation_original: str,
    language: str,
    rule_or_mechanism: str,
    measured_result: str,
    observed_error: str,
    first_demonstrated_cause: str,
    candidate_fix: str,
    retest_result: str,
    component_versions: dict[str, str],
) -> dict[str, Any]:
    """LOT I: Read-only M09-inspired auditable grammatical experience candidate."""
    env = build_grammatical_observation_envelope(observation_original, language=language)
    return {
        "schema": "F10_X72_GRAMMATICAL_EXPERIENCE_CANDIDATE_V0",
        "experience_id": f"exp:{language}:{_digest([observation_original, rule_or_mechanism, observed_error])[:16]}",
        "observation_original": observation_original,
        "analysis_produced_sha256": _digest(env["groups"]),
        "rule_or_mechanism": rule_or_mechanism,
        "measured_result": measured_result,
        "observed_error": observed_error,
        "first_demonstrated_cause": first_demonstrated_cause,
        "candidate_fix": candidate_fix,
        "retest_result": retest_result,
        "component_provenance": dict(component_versions),
        "persistence": "READONLY_CANDIDATE_NOT_WRITTEN_TO_NATIVE_MEMORY",
        "boundary": dict(TRANSVERSAL_BOUNDARY),
    }
