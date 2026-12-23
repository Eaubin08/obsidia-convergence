
from __future__ import annotations
from collections import defaultdict
import hashlib

from ..x36_cross_scorer import _predicate_head

def _feature_checks_v3(row: dict, analysis: dict, features: list[dict]) -> dict[str, list[bool]]:
    """Check source-bound clauses via P1 dependencies, including pronominal subjects.

    P1 may represent a pronoun subject as a token leaf rather than an NP group.
    Dependency + verbal-chain subject span is the contract in that case.
    """
    out: dict[str, list[bool]] = defaultdict(list)
    groups = analysis.get("groups", [])
    tokens = analysis.get("tokens", [])
    dependencies = analysis.get("dependencies", [])
    group_by_id = {g.get("id"): g for g in groups if g.get("id")}
    token_by_id = {t.get("id"): t for t in tokens if t.get("id")}
    expected_chains = []
    for feature in features:
        want_head = tuple(feature["head_span"])
        chain_groups = [g for g in groups if g.get("kind") in {"VERBAL_CHAIN", "VP"}
                        and _predicate_head(g, token_by_id) == want_head]
        chain_group = chain_groups[0] if len(chain_groups) == 1 else None
        chain = (chain_group or {}).get("verbal_chain") or {}
        expected_chains.append(chain_group)

        subject_span = tuple(feature["subject_span"])
        subject_group = next((g for g in groups
            if g.get("function") in {"SUBJECT", "GRAMMATICAL_SUBJECT"}
            and tuple(g.get("span", ())) == subject_span), None)
        dep_subject = any(
            dep.get("relation") == "SUBJECT" and chain_group
            and dep.get("head") == chain_group.get("id")
            and tuple((group_by_id.get(dep.get("dependent"))
                       or token_by_id.get(dep.get("dependent")) or {}).get("span", ())) == subject_span
            for dep in dependencies
        )
        out["subject_span"].append(dep_subject)
        out["predicate_head_span"].append(bool(chain_group))

        head_tokens = [t for t in tokens if tuple(t.get("span", ())) == want_head]
        expected_lemma = str(feature.get("lemma", "")).casefold()
        lexical_match = any(str(a.get("lemma", "")).casefold() == expected_lemma
                            for t in head_tokens for a in t.get("nature_analyses", []))
        out["lexical_lemma"].append(lexical_match)
        projected = (chain.get("lexical_part") or {}).get("lemma")
        if not projected or (chain.get("lexical_part") or {}).get("form") in {"adjective", "copula"}:
            projected = (chain.get("finite_auxiliary") or {}).get("lemma") or projected
        if not projected:
            projected = (chain.get("finite_verb") or {}).get("lemma")
        out["lemma_projection"].append(str(projected or (chain_group or {}).get("head") or "").casefold() == expected_lemma)

        object_deps = [d for d in dependencies if chain_group and d.get("head") == chain_group.get("id")
                       and d.get("relation") in {"DIRECT_OBJECT", "OBLIQUE", "OBLIQUE_COMPLEMENT",
                                                   "PREDICATIVE_COMPLEMENT", "ATTRIBUTE", "SUBJECT_COMPLEMENT"}]
        expected_kind = feature.get("complement")
        if expected_kind == "NONE":
            comp_ok = bool(chain_group) and not object_deps
        elif expected_kind == "OBJECT":
            comp_ok = any(d.get("relation") == "DIRECT_OBJECT" for d in object_deps)
        elif expected_kind == "PP":
            comp_ok = any(d.get("relation") in {"OBLIQUE", "OBLIQUE_COMPLEMENT"} for d in object_deps)
        elif expected_kind == "PREDICATIVE":
            comp_ok = any(d.get("relation") in {"PREDICATIVE_COMPLEMENT", "ATTRIBUTE", "SUBJECT_COMPLEMENT"}
                          for d in object_deps)
        else:
            comp_ok = False
        out["complement_kind"].append(comp_ok)

        neg = chain.get("negative")
        if neg is not None:
            out["negation"].append(bool(neg) == bool(feature.get("negated")))
        voice = chain.get("voice")
        if voice:
            expected_voice = str(feature.get("voice", "")).upper()
            actual_voice = str(voice).upper()
            copular_active = (actual_voice == "COPULAR" and expected_voice == "ACTIVE"
                              and feature.get("complement") == "PREDICATIVE")
            out["voice"].append(actual_voice == expected_voice or copular_active)
        aspect = str(chain.get("aspect") or chain.get("tense_aspect") or "").upper()
        expected_aspect = str(feature.get("aspect", "")).upper()
        aspect_map = {"SIMPLE": {"PRESENT", "SIMPLE", "SIMPLE_PRESENT", "SIMPLE_PAST", "PAST", "COPULAR"},
                      "PAST": {"PAST", "SIMPLE_PAST", "COMPOUND_PAST", "PAST_PERFECT"},
                      "PERFECT": {"PERFECT", "COMPOUND_PAST", "PRESENT_PERFECT", "PAST_PERFECT"},
                      "PROGRESSIVE": {"PROGRESSIVE", "PRESENT_PROGRESSIVE", "PAST_PROGRESSIVE"}}
        if aspect == "SIMPLE" and chain.get("tense") == "PAST":
            aspect = "SIMPLE_PAST"
        if aspect:
            out["tense_aspect"].append(aspect in aspect_map.get(expected_aspect, {expected_aspect}))
        if chain.get("agreement"):
            out["agreement"].append(chain.get("agreement") == "COMPATIBLE")
        elif chain_group and subject_group and dep_subject:
            agrees = any(a.get("status") == "COMPATIBLE" and a.get("kind") == "SUBJECT_VERB"
                         and a.get("head") == subject_group["id"]
                         and a.get("dependent") == chain_group["id"]
                         for a in analysis.get("agreements", []))
            out["agreement"].append(agrees)

        if feature.get("voice") == "PASSIVE" and feature.get("agent_span"):
            agent = chain.get("agent") or {}
            out["passive_agent_span"].append(tuple(agent.get("span", ())) == tuple(feature["agent_span"]))
        if feature.get("voice") == "PASSIVE" and feature.get("patient_span"):
            patient = chain.get("patient") or {}
            if not patient.get("span"):
                patient = chain.get("grammatical_subject") or {}
            out["passive_patient_span"].append(tuple(patient.get("span", ())) == tuple(feature["patient_span"]))
    provenance = analysis.get("provenance") or {}
    out["source_preservation"].append(
        analysis.get("original") == row["text"]
        and provenance.get("source_sha256") in {
            hashlib.sha256(row["text"].encode("utf-8")).hexdigest()
        }
    )
    boundary = analysis.get("boundary") or {}
    out["authority_boundary"].append(
        (analysis.get("authority") or boundary.get("decision_authority")) == "KX108_ONLY"
        and (analysis.get("verified_fact") if analysis.get("verified_fact") is not None
             else boundary.get("verified_fact")) is False
    )
    return out

