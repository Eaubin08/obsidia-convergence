from __future__ import annotations
from typing import Any, Callable

def predicate_anchor_candidates(group: dict[str, Any], primary: Callable[[dict[str, Any], dict[str, Any]], Any], tokens: dict[str, dict[str, Any]]) -> set[tuple[int, int]]:
    chain=group.get("verbal_chain") or {}
    anchors=set()
    canonical=primary(group,tokens)
    if canonical and len(canonical)==2: anchors.add(tuple(canonical))
    lexical=chain.get("lexical_part") or {}
    lexical_span=lexical.get("span")
    lexical_token=next((t for t in tokens.values() if lexical_span and t.get("span")==list(lexical_span)),{})
    analyses=lexical_token.get("nature_analyses") or lexical.get("analyses") or []
    has_adjective=any(str(a.get("pos","")).casefold() in ("adj","adjective") for a in analyses)
    has_participle=any(str(a.get("pos","")).casefold()=="verb" and str(a.get("mood","")).casefold()=="participle" for a in analyses)
    explicit_lexical_ambiguity=has_adjective and has_participle
    ambiguous=(chain.get("voice")=="AMBIGUOUS" or chain.get("aspect")=="AMBIGUOUS" or len(chain.get("voice_candidates") or [])>1 or explicit_lexical_ambiguity)
    if ambiguous:
        for key in ("finite_auxiliary","lexical_part"):
            span=(chain.get(key) or {}).get("span")
            if isinstance(span,(list,tuple)) and len(span)==2: anchors.add(tuple(span))
    return anchors

def passive_patient_candidate(chain: dict[str, Any], expected_span: tuple[int,int], expected_np_refs: set[str], expected_clause_ref: str | None) -> tuple[bool,str]:
    candidate=chain.get("patient_candidate") or {}
    span=candidate.get("span")
    voices=set(chain.get("voice_candidates") or [])
    if not span or tuple(span)!=tuple(expected_span): return False,"PATIENT_CANDIDATE_SPAN_MISMATCH"
    if candidate.get("group_ref") not in expected_np_refs:return False,"PATIENT_CANDIDATE_GROUP_MISMATCH"
    if candidate.get("selected") is not False or candidate.get("verified_fact") is not False:return False,"PATIENT_CANDIDATE_NOT_UNSELECTED"
    if not candidate.get("source_rule"):return False,"PATIENT_CANDIDATE_PROVENANCE_MISSING"
    if "PASSIVE" not in voices:return False,"PASSIVE_VOICE_CANDIDATE_MISSING"
    if expected_clause_ref and chain.get("source_clause_ref")!=expected_clause_ref:return False,"PATIENT_CLAUSE_REFERENCE_MISMATCH"
    return True,"UNSELECTED_SOURCE_BOUND_PATIENT_CANDIDATE"
