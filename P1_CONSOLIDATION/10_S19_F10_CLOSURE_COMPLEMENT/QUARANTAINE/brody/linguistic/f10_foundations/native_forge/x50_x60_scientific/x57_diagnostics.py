from __future__ import annotations
import unicodedata

def folded(value: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", value.casefold())
                   if unicodedata.category(c) != "Mn")

def candidate_lemmas(chain: dict) -> set[str]:
    result: set[str] = set()
    for slot in ("lexical_part", "finite_verb", "finite_auxiliary", "middle_auxiliary"):
        item = chain.get(slot) or {}
        if item.get("lemma"):
            result.add(str(item["lemma"]))
        result.update(str(v) for v in item.get("lemma_candidates", ()) if v)
        result.update(str(a.get("lemma")) for a in item.get("morphological_analyses", ())
                       if a.get("lemma"))
        result.update(str(a.get("lemma")) for a in item.get("analyses", ()) if a.get("lemma"))
    return result

def expected_features(row: dict) -> list[dict]:
    return row.get("oracle", {}).get("features", [])

def matching_chain(analysis: dict, feature: dict) -> dict:
    head = tuple(feature.get("head_span", ()))
    for group in analysis.get("groups", ()):
        if group.get("kind") not in {"VP", "VERBAL_CHAIN"}:
            continue
        chain = group.get("verbal_chain") or {}
        spans = [tuple((chain.get(k) or {}).get("span", ()))
                 for k in ("lexical_part", "finite_verb", "finite_auxiliary")]
        if head in spans:
            return chain
    return {}

def passive_candidate_checks(analysis: dict, chain: dict, feature: dict) -> dict:
    expected_voice = str(feature.get("voice", "")).upper()
    voice_candidates = {str(x).upper() for x in chain.get("voice_candidates", ())}
    patient = chain.get("patient_candidate") or {}
    patient_span_ok = (tuple(patient.get("span", ())) == tuple(feature.get("patient_span", ()))
                       if feature.get("patient_span") is not None else None)
    alternatives = [a for a in analysis.get("alternatives", ())
                    if a.get("kind") == "PASSIVE_EVENT_OR_RESULT_STATE"
                    and a.get("predicate_ref") == chain.get("predicate_ref")]
    group_by_id = {g.get("id"): g for g in analysis.get("groups", ()) if g.get("id")}
    agent_candidates = []
    for alternative in alternatives:
        for interpretation in alternative.get("interpretations", ()):
            for candidate in interpretation.get("agent_candidates", ()):
                pp = group_by_id.get(candidate.get("pp_group_ref"), {})
                complement = group_by_id.get(candidate.get("complement_group_ref"), {})
                agent_candidates.append({"span": complement.get("span"), "pp_span": pp.get("span"),
                                         "roles": ["AGENT"],
                                         "selected": candidate.get("role_selected")})
            for candidate in interpretation.get("unresolved_par_complements", ()):
                pp = group_by_id.get(candidate.get("pp_group_ref"), {})
                complement = group_by_id.get(candidate.get("complement_group_ref"), {})
                agent_candidates.append({"span": complement.get("span"), "pp_span": pp.get("span"),
                                         "roles": candidate.get("role_candidates", []),
                                         "selected": candidate.get("selected_role")})
    expected_agent = feature.get("agent_span")
    agent_span_ok = None
    if expected_agent is not None:
        agent_span_ok = any(tuple(c.get("span") or ()) == tuple(expected_agent)
                            and "AGENT" in {str(x).upper() for x in c.get("roles", ())}
                            for c in agent_candidates)
    return {
        "passive_voice_candidate": expected_voice == "PASSIVE" and "PASSIVE" in voice_candidates,
        "patient_span_candidate": patient_span_ok,
        "agent_pp_role_candidate": agent_span_ok,
        "ambiguity_preserved": bool(voice_candidates - {expected_voice}) or any(
            c.get("selected") in (False, None) for c in agent_candidates),
        "agent_candidates": agent_candidates,
    }
