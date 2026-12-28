
from __future__ import annotations

import hashlib
import json

from typing import Any

from brody.linguistic.french_grammar import parse_utterance

from brody.linguistic.lexical_corpus import lookup_surface_form

BOUNDARY = {
    "decision_authority": "KX108_ONLY",
    "memory_write_to_native": False,
    "auto_promotion_allowed": False,
    "emits_act": False,
    "verified_fact": False,
}

def _sha(payload: Any) -> str:
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()

def create_grammatical_experience(
    *,
    source_text: str,
    language: str,
    observed_error: str,
    rule_id: str,
    target_surface: str,
    attested_lemma: str,
    attested_pos: str,
    corpus_source_id: str,
    independent_test_passed: bool = True,
) -> dict[str, Any]:
    """Create a M09/experience_memory_v1-compatible auditable grammatical experience record."""
    sa = parse_utterance(source_text, language=language).structural_analysis
    core = {
        "source_text": source_text,
        "source_sha256": hashlib.sha256(source_text.encode("utf-8")).hexdigest(),
        "language": language,
        "observed_error": observed_error,
        "rule_id": rule_id,
        "target_surface": target_surface,
        "attested_lemma": attested_lemma,
        "attested_pos": attested_pos,
        "corpus_source_id": corpus_source_id,
        "independent_test_passed": bool(independent_test_passed),
        "analysis_groups_sha256": _sha(sa.get("groups", [])),
    }
    return {
        "schema": "F10_X75_GRAMMATICAL_EXPERIENCE_V1",
        "experience_id": f"x75-exp:{language}:{_sha(core)[:16]}",
        "core": core,
        "integrity_sha256": _sha(core),
        "trust_status": "ADMISSIBLE_CANDIDATE" if independent_test_passed else "UNVERIFIED",
        "reuse_authorized": bool(independent_test_passed),
        "boundary": dict(BOUNDARY),
    }

def validate_experience(record: dict[str, Any]) -> tuple[bool, str]:
    """Strict provenance, integrity, and corpus attestation guard."""
    core = record.get("core")
    if not isinstance(core, dict):
        return False, "MISSING_CORE"
    if record.get("integrity_sha256") != _sha(core):
        return False, "INTEGRITY_SHA256_MISMATCH"
    if not record.get("reuse_authorized") or not core.get("independent_test_passed"):
        return False, "NOT_AUTHORIZED_OR_UNTESTED"
    if not core.get("corpus_source_id"):
        return False, "MISSING_CORPUS_PROVENANCE"
    # Verify independent attestation in pinned lexicon.db
    rows = lookup_surface_form(core["target_surface"], lang=core["language"])
    attested = any(
        r.lemma == core["attested_lemma"]
        and r.pos.lower() == core["attested_pos"].lower()
        and r.source_id == core["corpus_source_id"]
        for r in rows
    )
    if not attested:
        return False, "UNATTESTED_IN_PINNED_CORPUS"
    return True, "ADMISSIBLE"

def analyze_with_experience_guard(
    text: str, *, language: str, reloaded_experiences: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    """Run native Brody analysis and consult reloaded experiences under strict fail-closed guards."""
    frame = parse_utterance(text, language=language)
    sa = frame.structural_analysis
    tokens = {t.get("normalized") for t in sa.get("tokens", []) if t.get("normalized")}
    admitted_hints = []
    rejected_experiences = []
    contradictions = []

    valid_by_surface: dict[str, list[dict[str, Any]]] = {}
    for rec in (reloaded_experiences or []):
        ok, reason = validate_experience(rec)
        if not ok:
            rejected_experiences.append({"experience_id": rec.get("experience_id"), "reason": reason})
            continue
        surf = rec["core"]["target_surface"].casefold()
        if surf in tokens:
            valid_by_surface.setdefault(surf, []).append(rec)

    for surf, recs in valid_by_surface.items():
        lemmas = {r["core"]["attested_lemma"] for r in recs}
        rules = {r["core"]["rule_id"] for r in recs}
        if len(lemmas) > 1 or len(rules) > 1:
            contradictions.append({
                "surface": surf,
                "reason": "CONTRADICTORY_EXPERIENCES_KEPT_OPEN",
                "competing_experience_ids": [r["experience_id"] for r in recs],
                "selected": None,
            })
            continue
        rec = recs[0]
        admitted_hints.append({
            "experience_id": rec["experience_id"],
            "surface": surf,
            "rule_id": rec["core"]["rule_id"],
            "attested_lemma": rec["core"]["attested_lemma"],
            "corpus_source_id": rec["core"]["corpus_source_id"],
            "alternatives_preserved": True,
            "overwrote_native_analysis": False,
        })

    return {
        "schema": "F10_X75_EXPERIENCE_CONSULTED_ANALYSIS_V1",
        "text": text,
        "language": language,
        "native_status": sa.get("status"),
        "native_alternatives_count": len(sa.get("alternatives", [])),
        "admitted_experience_hints": admitted_hints,
        "rejected_experiences": rejected_experiences,
        "contradictions": contradictions,
        "boundary": dict(BOUNDARY),
    }
