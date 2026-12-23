"""Isolated F10-X2 source-bound relation candidate adapter.

This is a diagnostic prototype, not a parser replacement. It never mutates P1,
selects a candidate, resolves verb valency, or creates semantic facts.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import time

MAX_CANDIDATES = 128
MAX_TOKENS = 512
MAX_DURATION_MS = 250.0
SUPPORTED = {"DIRECT_OBJECT", "PREPOSITIONAL_COMPLEMENT", "PREDICATIVE_COMPLEMENT"}
FR_SCHEMAS = {"BRODY_STRUCTURAL_LANGUAGE_V0"}
EN_SCHEMAS = {"BRODY_STRUCTURAL_LANGUAGE_ANALYSIS_V1"}


def _fail(code: str):
    raise ValueError(code)


def _validate(frame):
    raw = getattr(frame, "raw", None)
    sa = getattr(frame, "structural_analysis", None)
    if not isinstance(raw, str) or not isinstance(sa, dict):
        _fail("RSC_NATIVE_FRAME_REQUIRED")
    lang = sa.get("language")
    if lang == "fr":
        if sa.get("schema") not in FR_SCHEMAS:
            _fail("RSC_FR_P1_SCHEMA_UNSUPPORTED")
        boundary = sa.get("boundary", {})
        if (boundary.get("decision_authority") != "KX108_ONLY"
                or boundary.get("memory_write") is not False
                or boundary.get("verified_fact") is not False):
            _fail("RSC_GOVERNANCE_BOUNDARY_INVALID")
        digest = sa.get("provenance", {}).get("source_sha256")
    elif lang == "en":
        if sa.get("schema") not in EN_SCHEMAS:
            _fail("RSC_EN_P1_SCHEMA_UNSUPPORTED")
        if sa.get("authority") != "KX108_ONLY" or sa.get("verified_fact") is not False:
            _fail("RSC_GOVERNANCE_BOUNDARY_INVALID")
        digest = sa.get("provenance", {}).get("source_sha256")
    else:
        _fail("RSC_LANGUAGE_UNSUPPORTED")
    actual = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    if sa.get("original") != raw or digest != actual:
        _fail("RSC_SOURCE_PROVENANCE_MISMATCH")
    if not isinstance(sa.get("groups"), list) or not isinstance(sa.get("dependencies"), list):
        _fail("RSC_P1_RELATIONS_REQUIRED")
    if len(sa.get("tokens", [])) > MAX_TOKENS:
        _fail("RSC_TOKEN_BOUND_EXCEEDED")
    return raw, sa, lang, actual


def _pos(token, lang):
    values = set()
    records = []
    for key in ("morphological_alternatives", "nature_analyses"):
        for i, row in enumerate(token.get(key, []) or []):
            if not isinstance(row, dict):
                continue
            pos = str(row.get("pos", "")).upper()
            if pos:
                values.add(pos)
                records.append(f"{token.get('id')}:{key}:{i}")
    for value in token.get("nature_candidates", []) or []:
        values.add(str(value).upper())
    selected = token.get("selected_nature")
    if selected:
        values.add(str(selected).upper())
    return values, records


def _is_noun(pos):
    return bool(pos & {"NOUN", "NOM", "N", "NOMINAL"})


def _is_adjective(pos):
    return bool(pos & {"ADJ", "ADJECTIVE"})


def _span_ok(raw, span):
    return (isinstance(span, (list, tuple)) and len(span) == 2
            and all(isinstance(x, int) for x in span)
            and 0 <= span[0] <= span[1] <= len(raw))


def reconstruct_complement_candidates(frame, *, max_candidates=MAX_CANDIDATES,
                                       max_duration_ms=MAX_DURATION_MS):
    """Build a bounded, factorized envelope from P1 evidence only.

    P1 relations are retained as source candidates. A closed-class preposition
    may disqualify a DO category; adjective-only evidence may disqualify DO and
    add an unselected predicative candidate. No valency or entity is inferred.
    """
    started = time.perf_counter()
    raw, sa, lang, source_sha = _validate(frame)
    if not isinstance(max_candidates, int) or not 1 <= max_candidates <= MAX_CANDIDATES:
        _fail("RSC_CANDIDATE_BOUND_INVALID")
    tokens = {t.get("id"): t for t in sa.get("tokens", []) if isinstance(t, dict)}
    groups = sa["groups"]
    group_by_id = {g.get("id"): g for g in groups if isinstance(g, dict)}
    dep_refs = {}
    for i, d in enumerate(sa["dependencies"]):
        if isinstance(d, dict):
            dep_refs.setdefault(d.get("dependent"), []).append(f"dependency:{i}")
    p4 = None
    if lang == "fr":
        # Existing P4 applies only to the French V0 contract. It constrains
        # nominal morphology; it does not get authority to rewrite relations.
        from app.semantic.lattice.structural_deciphering import decipher_frame
        p4 = decipher_frame(frame)
    p4_constraints = p4.get("constraints", []) if p4 else []
    p4_by_group = {}
    if p4:
        for c in p4.get("candidates", []):
            p4_by_group.setdefault(c.get("group_ref"), []).append(c)

    candidates = []
    unresolved = []
    eliminated = []
    seen = set()
    truncated = False

    def emit(kind, group, token, reading_refs, basis, p1_function=None):
        nonlocal truncated
        span = group.get("span") if group else token.get("span")
        if not _span_ok(raw, span):
            unresolved.append({"kind": "INVALID_SOURCE_SPAN", "group_ref": group.get("id") if group else None,
                               "token_ref": token.get("id") if token else None})
            return
        surface = raw[span[0]:span[1]]
        host = group.get("id") if group else None
        token_ref = token.get("id") if token else None
        key = (kind, tuple(span), host, token_ref)
        if key in seen:
            return
        seen.add(key)
        if len(candidates) >= max_candidates:
            truncated = True
            return
        p4_ids = [c.get("id") for c in p4_by_group.get(host, [])]
        candidate = {
            "id": f"rsc:{len(candidates)+1}", "kind": kind,
            "surface": surface, "span": list(span), "selected": False,
            "status": "SOURCE_BOUND_UNSELECTED", "p1_group_ref": host,
            "p1_function": p1_function, "head_token_ref": token_ref,
            "evidence_refs": list(reading_refs), "basis": basis,
            "p1_dependency_refs": list(dep_refs.get(host, [])),
            "p4_candidate_refs": p4_ids,
            "provenance": {"p1_source_sha256": source_sha,
                           "p1_schema": sa.get("schema"),
                           "corpus_identity": deepcopy(sa.get("provenance", {}).get("corpus_identity")
                                                         or sa.get("provenance", {}).get("corpus"))},
            "verified_fact": False, "decision_authority": "KX108_ONLY",
        }
        candidates.append(candidate)

    for g in groups:
        if time.perf_counter() - started > max_duration_ms / 1000:
            truncated = True
            break
        if not isinstance(g, dict) or g.get("kind") not in {"NP", "PP"}:
            continue
        function = str(g.get("function", "")).upper()
        token = tokens.get(g.get("head_token_ref"))
        raw_surface = g.get("raw", "")
        span = g.get("span", [])
        prep_marker = False
        prep_token = None
        if _span_ok(raw, span):
            first = next((t for t in sa.get("tokens", [])
                          if t.get("span", [None, None])[0] == span[0]), None)
            prep_token = first
            selected = str((first or {}).get("selected_nature", "")).upper()
            first_raw = str((first or {}).get("raw", "")).lower()
            if selected == "PREPOSITION":
                prep_marker = True
            elif lang == "fr" and first_raw in {"a", "au", "aux"}:
                # Written French contractions encode a preposition + article.
                prep_marker = True
        pos, reading_refs = _pos(token, lang) if token else (set(), [])
        if function in {"OBLIQUE", "OBLIQUE_COMPLEMENT", "PREPOSITIONAL_COMPLEMENT"} or g.get("kind") == "PP":
            emit("PREPOSITIONAL_COMPLEMENT", g, token or prep_token, reading_refs,
                 "P1_SOURCE_BOUND_PP_OR_OBLIQUE", function)
            continue
        if function != "DIRECT_OBJECT":
            continue
        if prep_marker:
            emit("PREPOSITIONAL_COMPLEMENT", g, token or prep_token, reading_refs,
                 "P1_SPAN_BEGINS_WITH_PREPOSITION_MARKER", function)
            eliminated.append({"p1_group_ref": g.get("id"), "candidate_kind": "DIRECT_OBJECT",
                               "reason": "PREPOSITION_MARKER_FORMALLY_INCOMPATIBLE_WITH_BARE_DO"})
            continue
        noun = _is_noun(pos)
        adjective = _is_adjective(pos)
        if noun:
            emit("DIRECT_OBJECT", g, token, reading_refs, "P1_DIRECT_OBJECT_PLUS_NOUN_READING", function)
        else:
            eliminated.append({"p1_group_ref": g.get("id"), "candidate_kind": "DIRECT_OBJECT",
                               "reason": "NO_SOURCE_NOUN_READING"})
            unresolved.append({"kind": "DO_CATEGORY_NOT_SUPPORTED", "p1_group_ref": g.get("id"),
                               "head_token_ref": (token or {}).get("id")})
        if adjective:
            emit("PREDICATIVE_COMPLEMENT", g, token, reading_refs,
                 "P1_POSTVERBAL_SLOT_PLUS_SOURCE_ADJECTIVE_READING", function)

    # Preserve explicit P1 unresolved items; they are never converted into facts.
    p1_unresolved = deepcopy(sa.get("unresolved", []))
    for item in p1_unresolved:
        unresolved.append({"kind": "P1_UNRESOLVED_PRESERVED", "source": item})

    elapsed = (time.perf_counter() - started) * 1000
    relation_counts = {k: sum(c["kind"] == k for c in candidates) for k in sorted(SUPPORTED)}
    if truncated:
        status = "HOLD"
    elif not candidates or unresolved:
        status = "UNKNOWN"
    elif any(sum(c["span"] == x["span"] for c in candidates) > 1 for x in candidates):
        status = "AMBIGUOUS"
    else:
        status = "SOURCE_BOUND_CANDIDATES"
    return {
        "schema": "F10_X2_RSC_COMPLEMENT_CANDIDATES_V1", "status": status,
        "language": lang, "original": raw, "source_sha256": source_sha,
        "p1_schema": sa.get("schema"), "candidates": candidates,
        "candidate_count": len(candidates), "candidate_limit": max_candidates,
        "candidate_counts_by_kind": relation_counts,
        "formally_eliminated": eliminated, "unresolved": unresolved,
        "p1_unresolved_preserved": p1_unresolved,
        "p1_dependencies_sha256": hashlib.sha256(repr(sa.get("dependencies", [])).encode()).hexdigest(),
        "p4_status": p4.get("status") if p4 else "NOT_APPLICABLE_EN_SCHEMA",
        "p4_constraint_count": len(p4_constraints),
        "truncated": truncated, "elapsed_ms": round(elapsed, 4),
        "verified_fact": False, "selected_relation": None,
        "decision_authority": "KX108_ONLY", "memory_write": False,
        "action_authorized": False,
    }
