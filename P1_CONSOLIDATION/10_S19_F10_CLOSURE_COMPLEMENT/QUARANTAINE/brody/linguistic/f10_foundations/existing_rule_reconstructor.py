"""Isolated F10-X3 reconstruction from already-emitted P1 evidence/rules."""
from __future__ import annotations

from copy import deepcopy
import hashlib
import time

MAX_CANDIDATES = 128
MAX_TOKENS = 512
MAX_DURATION_MS = 250.0
FR_SCHEMA = "BRODY_STRUCTURAL_LANGUAGE_V0"
EN_SCHEMA = "BRODY_STRUCTURAL_LANGUAGE_ANALYSIS_V1"
FR_FUSED_PREPS = {"au", "aux"}  # experimental orthographic contraction rule


def _fail(code):
    raise ValueError(code)


def _rule_ids(sa):
    rules = sa.get("rule_definitions", [])
    if isinstance(rules, dict):
        return set(rules)
    return {item.get("id") for item in rules if isinstance(item, dict)}


def _valid_span(raw, span):
    return (isinstance(span, (list, tuple)) and len(span) == 2
            and all(isinstance(i, int) for i in span)
            and 0 <= span[0] <= span[1] <= len(raw))


def _validate(frame):
    raw = getattr(frame, "raw", None)
    sa = getattr(frame, "structural_analysis", None)
    if not isinstance(raw, str) or not isinstance(sa, dict):
        _fail("X3_NATIVE_P1_FRAME_REQUIRED")
    lang, schema = sa.get("language"), sa.get("schema")
    if lang == "fr" and schema != FR_SCHEMA:
        _fail("X3_FR_SCHEMA_UNSUPPORTED")
    if lang == "en" and schema != EN_SCHEMA:
        _fail("X3_EN_SCHEMA_UNSUPPORTED")
    if lang not in {"fr", "en"}:
        _fail("X3_LANGUAGE_UNSUPPORTED")
    if lang == "fr":
        b = sa.get("boundary", {})
        if (b.get("decision_authority") != "KX108_ONLY"
                or b.get("verified_fact") is not False
                or b.get("memory_write") is not False):
            _fail("X3_GOVERNANCE_BOUNDARY_INVALID")
        digest = sa.get("provenance", {}).get("source_sha256")
    else:
        if sa.get("authority") != "KX108_ONLY" or sa.get("verified_fact") is not False:
            _fail("X3_GOVERNANCE_BOUNDARY_INVALID")
        b = sa.get("boundary", {})
        if b and (b.get("decision_authority") != "KX108_ONLY"
                  or b.get("memory_write") is not False):
            _fail("X3_GOVERNANCE_BOUNDARY_INVALID")
        digest = sa.get("provenance", {}).get("source_sha256")
    actual = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    if sa.get("original") != raw or digest != actual:
        _fail("X3_SOURCE_PROVENANCE_MISMATCH")
    if not isinstance(sa.get("groups"), list) or not isinstance(sa.get("dependencies"), list):
        _fail("X3_P1_GROUPS_AND_DEPENDENCIES_REQUIRED")
    if len(sa.get("tokens", [])) > MAX_TOKENS:
        _fail("X3_TOKEN_BOUND_EXCEEDED")
    return raw, sa, lang, actual


def reconstruct_existing_rule_relations(frame, *, max_candidates=MAX_CANDIDATES,
                                        max_duration_ms=MAX_DURATION_MS):
    """Return a bounded, non-authoritative relation envelope.

    Missing edges are reconstructed only when a surviving P1 source exists:
    French PredicateUnit arguments/obliques or explicit structural groups and
    implemented P1 rule identifiers. It never writes back to P1.
    """
    started = time.perf_counter()
    deadline = started + (max_duration_ms / 1000.0)
    raw, sa, lang, source_sha = _validate(frame)
    if not isinstance(max_candidates, int) or not 1 <= max_candidates <= MAX_CANDIDATES:
        _fail("X3_CANDIDATE_BOUND_INVALID")

    groups = [g for g in sa["groups"] if isinstance(g, dict)]
    by_id = {g.get("id"): g for g in groups}
    tokens = [t for t in sa.get("tokens", []) if isinstance(t, dict)]
    token_by_id = {t.get("id"): t for t in tokens}
    declared = _rule_ids(sa)
    dependencies = [d for d in sa["dependencies"] if isinstance(d, dict)]
    existing_keys = {(d.get("relation"), d.get("head"), d.get("dependent"))
                     for d in dependencies}
    p4 = None
    if lang == "fr":
        from app.semantic.lattice.structural_deciphering import decipher_frame
        p4 = decipher_frame(frame)
    p4_by_group = {}
    if p4:
        for candidate in p4.get("candidates", []):
            p4_by_group.setdefault(candidate.get("group_ref"), []).append(candidate)

    def p4_lacks_attested_nominal(group_id):
        readings = p4_by_group.get(group_id, [])
        return (bool(readings)
            and all(c.get("status") in {"ELIMINATED", "OPEN_INSUFFICIENT_EVIDENCE"}
                    for c in readings)
            and not any(c.get("morphology") for c in readings))

    def p4_conflict(group_id):
        return any(c.get("status") == "ELIMINATED" and c.get("morphology")
                   for c in p4_by_group.get(group_id, []))

    def determiner_fragment(group):
        if lang != "fr" or not _valid_span(raw, group.get("span")):
            return False
        start, end = group["span"]
        inside = [t for t in tokens if _valid_span(raw, t.get("span"))
                  and start <= t["span"][0] and t["span"][1] <= end]
        if not inside or str(inside[0].get("selected_nature", "")).upper() != "DETERMINER":
            return False
        return not any(str(t.get("selected_nature", "")).upper() in {"NOUN", "NOM"}
            or any(str(a.get("pos", "")).lower() in {"noun", "nom"}
                   for a in t.get("nature_analyses", [])) for t in inside[1:])

    candidates, eliminated, unresolved = [], [], []
    seen = set()
    truncated = False

    def add(kind, span, *, group=None, predicate_ref=None, relation=None,
            rule_id=None, evidence_refs=(), basis="P1_EXISTING_RULE",
            status="SOURCE_BOUND_UNSELECTED", experimental=False):
        nonlocal truncated
        if time.perf_counter() >= deadline:
            truncated = True
            return
        if not _valid_span(raw, span):
            unresolved.append({"kind": "INVALID_SPAN", "span": span, "rule_id": rule_id})
            return
        key = (kind, tuple(span), (group or {}).get("id"), predicate_ref, rule_id)
        if key in seen:
            return
        seen.add(key)
        if len(candidates) >= max_candidates:
            truncated = True
            return
        gref = (group or {}).get("id")
        p4c = p4_by_group.get(gref, [])
        p4_statuses = [c.get("status") for c in p4c]
        surface = raw[span[0]:span[1]]
        candidates.append({
            "id": f"x3:{len(candidates)+1}", "kind": kind,
            "surface": surface, "span": list(span),
            "p1_group_ref": gref, "predicate_ref": predicate_ref,
            "source_relation": relation, "source_rule": rule_id,
            "basis": basis, "status": status, "selected": False,
            "evidence_refs": list(evidence_refs),
            "p4_candidate_refs": [c.get("id") for c in p4c],
            "p4_statuses": p4_statuses,
            "provenance": {"p1_source_sha256": source_sha, "p1_schema": sa.get("schema")},
            "experimental_rule": experimental,
            "verified_fact": False, "decision_authority": "KX108_ONLY",
        })

    def edge_present(relation, head, dependent):
        return (relation, head, dependent) in existing_keys

    # Existing dependency edges are interpreted only through their source group.
    for dep in dependencies:
        if time.perf_counter() >= deadline:
            truncated = True
            break
        rel, head, depid = dep.get("relation"), dep.get("head"), dep.get("dependent")
        group = by_id.get(depid)
        if not group:
            continue
        span = group.get("span")
        source = dep.get("source_rule")
        predicate_ref = dep.get("predicate_ref")
        if rel == "DIRECT_OBJECT":
            if group.get("function") == "SUBJECT_ATTRIBUTE" or group.get("kind") == "ADJP":
                eliminated.append({"relation": rel, "group_ref": depid,
                                   "reason": "P1_EXPLICIT_SUBJECT_ATTRIBUTE_CONFLICT",
                                   "conflicting_rule": group.get("source_rule")})
                add("PREDICATIVE_COMPLEMENT", span, group=group, predicate_ref=predicate_ref,
                    relation="SUBJECT_ATTRIBUTE", rule_id=group.get("source_rule"),
                    evidence_refs=[depid], basis="P1_EXPLICIT_ATTRIBUTE_GROUP")
                continue
            if determiner_fragment(group):
                eliminated.append({"relation": rel, "group_ref": depid,
                    "reason": "DETERMINER_FRAGMENT_WITHOUT_NOMINAL_HEAD",
                    "rule_id": "written_determiner_and_corpus_noun_alternatives"})
                unresolved.append({"kind": "NOMINAL_RELATION_UNKNOWN",
                    "group_ref": depid, "reason": "NO_NOMINAL_HEAD_IN_SOURCE_SPAN",
                    "verified_fact": False})
                continue
            first = next((t for t in tokens if _valid_span(raw, t.get("span"))
                          and t["span"][0] == span[0]), None)
            marker = str((first or {}).get("raw", "")).lower()
            selected = str((first or {}).get("selected_nature", "")).upper()
            if selected == "PREPOSITION":
                add("PREPOSITIONAL_COMPLEMENT", span, group=group,
                    predicate_ref=predicate_ref, relation=rel,
                    rule_id=("english_written_preposition_nominal_phrase" if lang == "en"
                             else "existing_oblique_argument"),
                    evidence_refs=[depid, (first or {}).get("id")],
                    basis="P1_PREPOSITION_MARKER_RECLASSIFICATION")
                eliminated.append({"relation": rel, "group_ref": depid,
                                   "reason": "P1_PREPOSITION_MARKER_CONFLICT"})
                continue
            if lang == "fr" and marker in FR_FUSED_PREPS:
                add("PREPOSITIONAL_COMPLEMENT", span, group=group,
                    predicate_ref=predicate_ref, relation=rel,
                    rule_id="x3_french_fused_preposition_article",
                    evidence_refs=[depid, (first or {}).get("id")],
                    basis="ORTHOGRAPHIC_FUSED_PREPOSITION_RULE", experimental=True)
                eliminated.append({"relation": rel, "group_ref": depid,
                                   "reason": "FUSED_PREPOSITION_NOT_BARE_OBJECT",
                                   "rule_id": "x3_french_fused_preposition_article"})
                continue
            if p4c := p4_by_group.get(depid, []):
                if p4_lacks_attested_nominal(depid):
                    unresolved.append({"kind": "NOMINAL_RELATION_UNKNOWN",
                        "group_ref": depid, "reason": "P4_NO_NOMINAL_SUPPORT_YET",
                        "p4_candidate_refs": [c.get("id") for c in p4c],
                        "verified_fact": False})
                    continue
                if p4_conflict(depid):
                    unresolved.append({"kind": "P4_CONSTRAINT_CONFLICT_REVIEW",
                        "group_ref": depid, "reason": "P4_ELIMINATED_ATTESTED_READING",
                        "verified_fact": False})
                    add("DIRECT_OBJECT", span, group=group, predicate_ref=predicate_ref,
                        relation=rel, rule_id=source, evidence_refs=[depid],
                        basis="P1_OBJECT_P4_CONFLICT_UNRESOLVED",
                        status="P4_CONFLICT_UNSELECTED")
                    continue
            add("DIRECT_OBJECT", span, group=group, predicate_ref=predicate_ref,
                relation=rel, rule_id=source, evidence_refs=[depid],
                basis="P1_DEPENDENCY_AND_SOURCE_GROUP")
        elif rel == "SUBJECT_ATTRIBUTE":
            add("PREDICATIVE_COMPLEMENT", span, group=group,
                predicate_ref=predicate_ref, relation=rel, rule_id=source,
                evidence_refs=[depid], basis="P1_COPULAR_ATTRIBUTE_DEPENDENCY")
        elif rel == "OBLIQUE":
            add("PREPOSITIONAL_COMPLEMENT", span, group=group,
                predicate_ref=predicate_ref, relation=rel, rule_id=source,
                evidence_refs=[depid], basis="P1_OBLIQUE_DEPENDENCY")

    # French native arguments are independent source-bound evidence for the
    # already-implemented existing_predicate_object projection rule.
    if lang == "fr":
        for unit in getattr(frame, "units", ()):
            if time.perf_counter() >= deadline:
                truncated = True
                break
            predicate_group = next((g for g in groups
                                    if g.get("kind") == "VP"
                                    and g.get("predicate_ref") == unit.id), None)
            for arg in getattr(unit, "objects", ()):
                span = list(arg.span) if getattr(arg, "span", None) else None
                if not _valid_span(raw, span):
                    continue
                matching = next((g for g in groups if g.get("span") == span
                                 and g.get("function") == "DIRECT_OBJECT"), None)
                marker = raw[span[0]:span[1]].split(maxsplit=1)[0].lower()
                if marker in FR_FUSED_PREPS:
                    add("PREPOSITIONAL_COMPLEMENT", span, group=matching,
                        predicate_ref=unit.id, relation="OBLIQUE", rule_id="x3_french_fused_preposition_article",
                        evidence_refs=[unit.id, getattr(arg, "head", None)],
                        basis="ORTHOGRAPHIC_FUSED_PREPOSITION_RULE", experimental=True)
                    continue
                if matching and determiner_fragment(matching):
                    eliminated.append({"relation": "DIRECT_OBJECT",
                        "group_ref": matching.get("id"),
                        "reason": "DETERMINER_FRAGMENT_WITHOUT_NOMINAL_HEAD",
                        "source_ref": unit.id})
                    unresolved.append({"kind": "NOMINAL_RELATION_UNKNOWN",
                        "group_ref": matching.get("id"), "source_ref": unit.id,
                        "reason": "NO_NOMINAL_HEAD_IN_SOURCE_SPAN", "verified_fact": False})
                    continue
                if matching and p4_lacks_attested_nominal(matching.get("id")):
                    unresolved.append({"kind": "NOMINAL_RELATION_UNKNOWN",
                        "group_ref": matching.get("id"), "source_ref": unit.id,
                        "reason": "P4_NO_NOMINAL_SUPPORT_YET",
                        "p4_candidate_refs": [c.get("id") for c in
                            p4_by_group.get(matching.get("id"), [])],
                        "verified_fact": False})
                    continue
                if matching and p4_conflict(matching.get("id")):
                    unresolved.append({"kind": "P4_CONSTRAINT_CONFLICT_REVIEW",
                        "group_ref": matching.get("id"), "source_ref": unit.id,
                        "reason": "P4_ELIMINATED_ATTESTED_READING", "verified_fact": False})
                    add("DIRECT_OBJECT", span, group=matching,
                        predicate_ref=unit.id, relation="DIRECT_OBJECT",
                        rule_id="existing_predicate_object", evidence_refs=[unit.id],
                        basis="P1_OBJECT_P4_CONFLICT_UNRESOLVED",
                        status="P4_CONFLICT_UNSELECTED")
                    continue
                if matching and predicate_group and edge_present("DIRECT_OBJECT",
                        predicate_group.get("id"), matching.get("id")):
                    continue
                rule_id = "existing_predicate_object"
                if rule_id not in declared:
                    unresolved.append({"kind": "RULE_NOT_DECLARED", "rule_id": rule_id,
                                       "source_ref": unit.id})
                    continue
                add("DIRECT_OBJECT", span, group=matching,
                    predicate_ref=unit.id, relation="DIRECT_OBJECT", rule_id=rule_id,
                    evidence_refs=[unit.id, getattr(arg, "head", None)],
                    basis="NATIVE_PREDICATE_ARGUMENT_RULE", status="RECONSTRUCTED_UNSELECTED")

        # Existing ObliqueArgumentRef is sufficient for a generic PP edge, but
        # never for an indirect-object/recipient interpretation by itself.
        for oblique in getattr(frame, "oblique_arguments", ()):
            if time.perf_counter() >= deadline:
                truncated = True
                break
            span = list(oblique.span) if getattr(oblique, "span", None) else None
            rule_id = "existing_oblique_argument"
            if _valid_span(raw, span) and rule_id in declared:
                matching = next((g for g in groups if g.get("kind") == "PP"
                                 and g.get("span") == span), None)
                pred = next((g for g in groups if g.get("kind") == "VP"
                             and g.get("predicate_ref") == getattr(oblique, "unit", None)), None)
                if pred and matching and not edge_present("OBLIQUE", pred.get("id"), matching.get("id")):
                    add("PREPOSITIONAL_COMPLEMENT", span, group=matching,
                        predicate_ref=getattr(oblique, "unit", None), relation="OBLIQUE",
                        rule_id=rule_id, evidence_refs=[pred.get("id"), matching.get("id")],
                        basis="NATIVE_OBLIQUE_ARGUMENT_RULE", status="RECONSTRUCTED_UNSELECTED")

    # Restore an omitted English generic PP edge from the source-bound P1 PP
    # group, its overt preposition token, and the existing closed rule catalog.
    if lang == "en" and "english_written_preposition_nominal_phrase" in declared:
        for group in groups:
            if time.perf_counter() >= deadline:
                truncated = True
                break
            if group.get("kind") != "PP" or group.get("function") != "OBLIQUE":
                continue
            span = group.get("span", [])
            marker = next((t for t in tokens if _valid_span(raw, t.get("span"))
                           and t["span"][0] == span[0]), None)
            if not marker or marker.get("selected_nature") != "PREPOSITION":
                continue
            chain = next((g for g in groups if g.get("kind") == "VERBAL_CHAIN"
                          and g.get("span", [1, -1])[0] <= span[0]
                          and span[1] <= g.get("span", [1, -1])[1]), None)
            if chain and not edge_present("OBLIQUE", chain.get("id"), group.get("id")):
                add("PREPOSITIONAL_COMPLEMENT", span, group=group,
                    predicate_ref=chain.get("id"), relation="OBLIQUE",
                    rule_id="english_written_preposition_nominal_phrase",
                    evidence_refs=[marker.get("id"), group.get("id"), chain.get("id")],
                    basis="P1_GROUP_AND_EXISTING_GENERIC_PP_RULE", status="RECONSTRUCTED_UNSELECTED")

    # English active-object group projection can be restored when its edge was
    # dropped but the parser's own source-bound DIRECT_OBJECT NP survives.
    # This uses the implemented english_active_object_np rule; it adds no
    # lexical valency and does not create an INDIRECT_OBJECT/RECIPIENT.
    if lang == "en":
        for group in groups:
            if time.perf_counter() >= deadline:
                truncated = True
                break
            if group.get("kind") != "NP" or group.get("function") != "DIRECT_OBJECT":
                continue
            if group.get("status") not in {None, "SOURCE_BOUND"}:
                continue
            span = group.get("span")
            chain = next((g for g in groups if g.get("kind") == "VERBAL_CHAIN"
                          and _valid_span(raw, g.get("span")) and _valid_span(raw, span)
                          and g["span"][0] <= span[0] and span[1] <= g["span"][1]), None)
            if chain and not edge_present("DIRECT_OBJECT", chain.get("id"), group.get("id")):
                add("DIRECT_OBJECT", span, group=group, predicate_ref=chain.get("id"),
                    relation="DIRECT_OBJECT", rule_id="english_active_object_np",
                    evidence_refs=[chain.get("id"), group.get("id")],
                    basis="P1_SOURCE_BOUND_DIRECT_OBJECT_GROUP",
                    status="RECONSTRUCTED_UNSELECTED")

    # French ADJP and English explicit BE-copular outputs carry an existing
    # P1 construction rule. A dropped edge can be restored without an event.
    for group in groups:
        if (lang == "fr" and group.get("kind") == "ADJP"
                and group.get("function") == "SUBJECT_ATTRIBUTE"
                and group.get("source_rule") == "existing_corpus_copular_construction"):
            parent = by_id.get(group.get("parent"), {})
            if parent.get("kind") == "COPULAR_CONSTRUCTION":
                vp = next((g for g in groups if g.get("kind") == "VP"
                           and g.get("parent") == parent.get("id")), None)
                if vp and not edge_present("SUBJECT_ATTRIBUTE", vp.get("id"), group.get("id")):
                    add("PREDICATIVE_COMPLEMENT", group.get("span"), group=group,
                        predicate_ref=None, relation="SUBJECT_ATTRIBUTE",
                        rule_id="existing_corpus_copular_construction",
                        evidence_refs=[parent.get("id"), vp.get("id"), group.get("id")],
                        basis="EXISTING_P1_COPULAR_GROUP", status="RECONSTRUCTED_UNSELECTED")

    if lang == "en":
        for group in groups:
            if time.perf_counter() >= deadline:
                truncated = True
                break
            chain = group.get("verbal_chain") if group.get("kind") == "VERBAL_CHAIN" else None
            lexical = (chain or {}).get("lexical_part") or {}
            if ((chain or {}).get("voice") != "COPULAR"
                    or lexical.get("form") != "adjective"):
                continue
            lexical_surface = lexical.get("surface")
            matches = [t for t in tokens if t.get("raw") == lexical_surface
                       and _valid_span(raw, t.get("span"))
                       and _valid_span(raw, group.get("span"))
                       and group["span"][0] <= t["span"][0]
                       and t["span"][1] <= group["span"][1]
                       and (str(t.get("selected_nature", "")).lower() in {"adjective", "adj"}
                            or any(str(a.get("pos", "")).lower() in {"adjective", "adj"}
                                   for a in t.get("nature_analyses", [])))]
            if len(matches) == 1:
                token = matches[0]
                already_projected = any(
                    dep.get("relation") == "SUBJECT_ATTRIBUTE"
                    and dep.get("head") == group.get("id")
                    and by_id.get(dep.get("dependent"), {}).get("span") == token.get("span")
                    for dep in dependencies)
                if not already_projected:
                    add("PREDICATIVE_COMPLEMENT", token["span"], group=group,
                        predicate_ref=group.get("id"), relation="COPULAR_ATTRIBUTE",
                        rule_id="english_be_copular_adjective_branch",
                        evidence_refs=[group.get("id"), token.get("id"), "verbal_chain.lexical_part"],
                        basis="EXISTING_P1_BE_COPULAR_BRANCH", status="SOURCE_BOUND_UNSELECTED")

    # Existing P1 alternatives remain explicit; no alternative is selected.
    p1_alternatives = deepcopy(sa.get("alternatives", []))
    p1_unresolved = deepcopy(sa.get("unresolved", []))
    token_ambiguities = []
    for token in tokens:
        nature_candidates = token.get("nature_candidates", []) or []
        morphology = token.get("morphological_alternatives", []) or []
        if len(set(str(x).upper() for x in nature_candidates)) > 1 or len(morphology) > 1:
            token_ambiguities.append({"token_ref": token.get("id"),
                "span": deepcopy(token.get("span")),
                "nature_candidates": deepcopy(nature_candidates),
                "morphological_alternatives": deepcopy(morphology),
                "selected": None, "semantic_resolution": False,
                "verified_fact": False})
    # Competing P1 object spans that overlap at the same source start cannot
    # both be admitted as simultaneous arguments. Preserve the shorter parse
    # as an unselected alternative instead of emitting it as an extra relation.
    overlapping = []
    for candidate in candidates:
        if candidate["kind"] != "DIRECT_OBJECT":
            continue
        group = by_id.get(candidate.get("p1_group_ref"), {})
        if group.get("kind") not in {"PRONOUN", "NP"}:
            continue
        cspan = candidate["span"]
        enclosing = next((other for other in candidates
            if other is not candidate and other["kind"] == "DIRECT_OBJECT"
            and other["span"][0] == cspan[0] and other["span"][1] > cspan[1]
            and by_id.get(other.get("p1_group_ref"), {}).get("kind") == "NP"), None)
        if enclosing:
            overlapping.append((candidate, enclosing))
    for shorter, enclosing in overlapping:
        if shorter in candidates:
            candidates.remove(shorter)
            eliminated.append({"relation": "DIRECT_OBJECT", "group_ref": shorter["p1_group_ref"],
                "reason": "OVERLAPPING_DIRECT_OBJECT_SPAN_ALTERNATIVE",
                "competing_group_ref": enclosing["p1_group_ref"]})
            p1_alternatives.append({"kind": "OVERLAPPING_ARGUMENT_PARSE",
                "selected": None, "candidate": deepcopy(shorter),
                "competing_candidate_ref": enclosing["id"], "verified_fact": False})
    # No X2 heuristic is imported here: X2 is measured as a separate comparator.
    # X3 emits only relations licensed by source-bound P1 evidence/rules.
    x2_unlicensed = []

    elapsed_ms = (time.perf_counter() - started) * 1000
    if truncated or elapsed_ms > max_duration_ms:
        truncated = True
        status = "HOLD"
    elif x2_unlicensed or p1_alternatives or p1_unresolved or token_ambiguities:
        status = "UNKNOWN" if x2_unlicensed or p1_unresolved else "AMBIGUOUS"
    elif candidates:
        status = "SOURCE_BOUND_CANDIDATES"
    else:
        status = "UNKNOWN"
    return {
        "schema": "F10_X3_EXISTING_RULE_RELATIONS_V1", "status": status,
        "language": lang, "original": raw, "source_sha256": source_sha,
        "p1_schema": sa.get("schema"), "candidates": candidates,
        "candidate_count": len(candidates), "candidate_limit": max_candidates,
        "formally_eliminated": eliminated, "unlicensed_hypotheses": x2_unlicensed,
        "ambiguities_preserved": p1_alternatives,
        "token_ambiguities_preserved": token_ambiguities,
        "unresolved_preserved": p1_unresolved,
        "reconstructed_count": sum(c["status"] == "RECONSTRUCTED_UNSELECTED" for c in candidates),
        "experimental_rules": ["x3_french_fused_preposition_article"] if any(
            c["experimental_rule"] for c in candidates) else [],
        "p4_status": p4.get("status") if p4 else "NOT_APPLICABLE_EN_SCHEMA",
        "p4_constraint_count": len(p4.get("constraints", [])) if p4 else 0,
        "p4_diagnostics": [{"id": c.get("id"), "group_ref": c.get("group_ref"),
            "status": c.get("status"), "reading_ref": c.get("reading_ref"),
            "has_morphology": bool(c.get("morphology")),
            "constraint_refs": deepcopy(c.get("constraint_refs", []))}
            for c in (p4.get("candidates", []) if p4 else [])],
        "truncated": truncated, "elapsed_ms": round(elapsed_ms, 4),
        "selected_relation": None, "verified_fact": False,
        "decision_authority": "KX108_ONLY", "memory_write": False,
        "action_authorized": False,
    }
