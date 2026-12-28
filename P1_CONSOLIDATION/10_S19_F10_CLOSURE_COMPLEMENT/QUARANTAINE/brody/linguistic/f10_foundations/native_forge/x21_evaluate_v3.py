"""X21 v2 strict evaluation over the existing X21 AST-derived oracle.

The evaluator never derives expectations from parser output. It scores every
oracle feature supported by the actual family contract and leaves unsupported
families as HOLD instead of treating missing dimensions as passing.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Native package imports.
from .x21_evaluate import (  # noqa: E402
    CONTRACT as BASE_CONTRACT,
    check_features,
    parse_relations,
    reanchor,
    sha_bundle,
)
from brody.linguistic.french_grammar import parse_utterance  # noqa: E402

# These are the contracts already represented by independently generated X21
# feature records and by P1's current structural output. No lexical, discourse,
# coreference, correction, idiom, or generation capability is inferred.
CONTRACT = dict(BASE_CONTRACT)
CONTRACT["coordination_subordination"] = "SCORABLE"
CONTRACT["noun_groups"] = "HOLD"
CONTRACT["objects_recipients"] = "HOLD"
HOLD = {"vocabulary", "morphology", "noun_groups", "objects_recipients", "grammatical_ambiguity",
        "pronouns_coreference", "grammar_correction", "idioms",
        "discourse_context", "native_generation"}
REQUIRED = {
    "subject_predicate": ("subject_span", "predicate_head_span", "authority_boundary"),
    "conjugation": ("lexical_lemma", "lemma_projection", "tense_aspect"),
    "agreement": ("agreement",),
    "prepositions_complements": ("complement_kind", "complement_span"),
    "coordination_subordination": ("subject_span", "predicate_head_span", "composition"),
    "active_passive": ("voice",),
    "negation_interrogation": ("negation", "surface_act"),
    "tense_aspect": ("lexical_lemma", "lemma_projection", "tense_aspect"),
}


def _typed_subject_relations(analysis: dict) -> set[tuple]:
    groups = {g.get("id"): g for g in analysis.get("groups", []) if g.get("id")}
    tokens = {t.get("id"): t for t in analysis.get("tokens", []) if t.get("id")}
    result = set()
    for dep in analysis.get("dependencies", []):
        if dep.get("relation") != "SUBJECT":
            continue
        head = groups.get(dep.get("head"), {})
        chain = head.get("verbal_chain") or {}
        subject = (chain.get("grammatical_subject") or groups.get(dep.get("dependent"))
                   or tokens.get(dep.get("dependent")) or {})
        subject_span = subject.get("span")
        head_span = _head_span(chain)
        if subject_span and head_span:
            result.add((tuple(subject_span), tuple(head_span)))
    return result


def _composition_check(row: dict, analysis: dict) -> bool:
    expected = row.get("oracle", {}).get("features", [])
    expected_count = len(expected)
    groups = analysis.get("groups", [])
    clauses = [g for g in groups if g.get("kind") == "CLAUSE"]
    if expected_count == 1:
        return bool(clauses) or analysis.get("status") in {"STRUCTURALLY_ANALYZED", "GROUNDED_IN_PARSE"}
    if len(clauses) != expected_count:
        return False
    typ = row.get("tree", {}).get("type")
    deps = analysis.get("dependencies", [])
    rels = analysis.get("structural_clause_relations", analysis.get("clause_relations", []))
    if typ in {"COORD", "COORD_CHAIN"}:
        links = sum(d.get("relation") == "COORDINATION" for d in deps)
        links += sum(r.get("kind") == "COORDINATES" for r in rels)
    elif typ in {"SUBORD", "SUBORD_CHAIN"}:
        links = sum(d.get("relation") == "SUBORDINATION" for d in deps)
        links += sum(r.get("kind") in {"SUBORDINATES", "TEMPORAL_ANCHOR"} for r in rels)
    else:
        return False
    return links >= expected_count - 1


def _extra_checks(row: dict, analysis: dict) -> dict[str, list[bool]]:
    out: dict[str, list[bool]] = defaultdict(list)
    expected = row.get("oracle", {}).get("features", [])
    out["composition"].append(_composition_check(row, analysis))
    if any("question" in c.get("predicate", {}) for c in row.get("tree", {}).get("clauses", [])):
        is_question = any(c.get("predicate", {}).get("question") for c in row["tree"]["clauses"])
        act = str(analysis.get("surface_act") or "").casefold()
        out["surface_act"].append((act == "interrogative") == bool(is_question))
    else:
        # A question may be recorded on the top-level tree for simple clauses.
        is_question = bool(row.get("tree", {}).get("question"))
        act = str(analysis.get("surface_act") or "").casefold()
        out["surface_act"].append((act == "interrogative") == is_question)
    return out


def _expected_complement_span(row: dict, index: int, feature: dict) -> tuple[int, int] | None:
    """Independent span from X18's deterministic realization contract."""
    kind = feature.get("complement")
    if kind == "NONE":
        return None
    text = row["text"]
    lang = row["language"]
    head_end = feature["head_span"][1]
    all_features = row.get("oracle", {}).get("features", [])
    next_subject = (all_features[index + 1]["subject_span"][0]
                    if index + 1 < len(all_features) else len(text))
    if kind == "OBJECT":
        surface = "the door" if lang == "en" else "la porte"
    elif kind == "PP":
        surface = "near the door" if lang == "en" else "près de la porte"
    elif kind == "PREDICATIVE":
        if lang == "en":
            surface = "closed" if row.get("tree", {}).get("predicate_form") == "PARTICIPIAL_AMBIGUOUS" else "ready"
        else:
            tail = text[head_end:next_subject].rstrip(" .?!,;")
            surface = tail.strip()
            if not surface:
                return None
            start = text.rfind(surface, head_end, next_subject)
            return (start, start + len(surface)) if start >= 0 else None
    else:
        return None
    start = text.find(surface, head_end, next_subject)
    return (start, start + len(surface)) if start >= 0 else None


def _complement_span_check(row: dict, analysis: dict) -> list[bool]:
    groups = analysis.get("groups", [])
    group_by_id = {g.get("id"): g for g in groups if g.get("id")}
    results = []
    for i, feature in enumerate(row.get("oracle", {}).get("features", [])):
        expected = _expected_complement_span(row, i, feature)
        if expected is None:
            continue
        kind = feature.get("complement")
        if kind == "OBJECT":
            allowed = {"DIRECT_OBJECT"}
        elif kind == "PP":
            allowed = {"OBLIQUE", "OBLIQUE_COMPLEMENT"}
        elif kind == "PREDICATIVE":
            allowed = {"PREDICATIVE_COMPLEMENT", "ATTRIBUTE", "SUBJECT_COMPLEMENT"}
        else:
            continue
        candidates = [g for g in groups if g.get("function") in allowed
                      and tuple(g.get("span", ())) == expected]
        attached = False
        wanted_relations = ({"DIRECT_OBJECT"} if kind == "OBJECT" else
                            {"OBLIQUE", "OBLIQUE_COMPLEMENT"} if kind == "PP" else
                            {"PREDICATIVE_COMPLEMENT", "ATTRIBUTE", "SUBJECT_COMPLEMENT"})
        for dependent in candidates:
            for dep in analysis.get("dependencies", []):
                if dep.get("relation") not in wanted_relations or dep.get("dependent") != dependent.get("id"):
                    continue
                head = group_by_id.get(dep.get("head"), {})
                chain = head.get("verbal_chain") or {}
                head_span = _head_span(chain)
                if not head_span:
                    token = next((t for t in analysis.get("tokens", [])
                                  if t.get("id") == head.get("head_token_ref")), {})
                    head_span = token.get("span")
                if head_span and tuple(head_span) == tuple(feature["head_span"]):
                    attached = True
        results.append(attached)
    return results


def _oracle_supports(row: dict, features: list[dict], name: str) -> bool:
    """HOLD is based on missing independent expectation, never parser output."""
    if name == "subject_span": return bool(features) and all(f.get("subject_span") for f in features)
    if name == "predicate_head_span": return bool(features) and all(f.get("head_span") for f in features)
    if name in {"authority_boundary", "governance_boundary", "source_preservation"}: return True
    if name == "lexical_lemma": return bool(features) and all(f.get("head_text") and f.get("lemma") for f in features)
    if name == "lemma_projection": return bool(features) and all(f.get("lemma") for f in features)
    if name == "complement_kind": return bool(features) and all(f.get("complement") in {"NONE", "OBJECT", "PP", "PREDICATIVE"} for f in features)
    if name == "complement_span":
        relevant = [(i, f) for i, f in enumerate(features) if f.get("complement") not in {None, "NONE"}]
        return bool(relevant) and all(_expected_complement_span(row, i, f) is not None for i, f in relevant)
    if name == "negation": return bool(features) and all("negated" in f for f in features)
    if name == "voice": return bool(features) and all(f.get("voice") in {"ACTIVE", "PASSIVE"} for f in features)
    if name == "tense_aspect": return bool(features) and all(f.get("aspect") for f in features)
    if name == "agreement": return bool(features) and all(f.get("number") in {"sg", "pl"} for f in features)
    if name == "passive_agent_span":
        passive = [f for f in features if f.get("voice") == "PASSIVE"]
        return bool(passive) and all(f.get("agent_span") for f in passive)
    if name == "passive_patient_span":
        passive = [f for f in features if f.get("voice") == "PASSIVE"]
        return bool(passive) and all(f.get("patient_span") for f in passive)
    if name == "composition":
        tree = row.get("tree", {})
        return len(features) == int(tree.get("clause_count", len(features))) and tree.get("type") in {
            "SIMPLE", "COORD", "SUBORD", "COORD_CHAIN", "SUBORD_CHAIN"}
    if name == "surface_act":
        tree = row.get("tree", {})
        return "question" in tree or all("question" in c.get("predicate", {}) for c in tree.get("clauses", []))
    return False


def _head_span(chain: dict) -> tuple[int, int] | None:
    """Return the source span of the AST-defined predicate head.

    For a lexical verb use its lexical part. For copular clauses with an
    adjective, the finite auxiliary is the predicate head in the X18 oracle.
    """
    lexical = chain.get("lexical_part") or {}
    if chain.get("voice") == "COPULAR" and lexical.get("form") == "adjective":
        span = (chain.get("finite_auxiliary") or {}).get("span")
        if span and len(span) == 2:
            return tuple(span)
    for key in ("lexical_part", "finite_verb", "finite_auxiliary"):
        span = (chain.get(key) or {}).get("span")
        if span and len(span) == 2:
            return tuple(span)
    return None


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
        chain_groups = [g for g in groups if g.get("kind") == "VERBAL_CHAIN"
                        and _head_span(g.get("verbal_chain") or {}) == want_head]
        chain_group = chain_groups[0] if len(chain_groups) == 1 else None
        chain = (chain_group or {}).get("verbal_chain") or {}
        expected_chains.append(chain_group)

        subject_span = tuple(feature["subject_span"])
        subject_group = next((g for g in groups
            if g.get("function") in {"SUBJECT", "GRAMMATICAL_SUBJECT"}
            and tuple(g.get("span", ())) == subject_span), None)
        dep_subject = False
        if chain_group:
            for dep in dependencies:
                if dep.get("relation") != "SUBJECT" or dep.get("head") != chain_group.get("id"):
                    continue
                dependent = group_by_id.get(dep.get("dependent")) or token_by_id.get(dep.get("dependent")) or {}
                if tuple(dependent.get("span", ())) == subject_span:
                    dep_subject = True
                    break
            grammatical_subject = chain.get("grammatical_subject") or {}
            dep_subject = dep_subject or tuple(grammatical_subject.get("span", ())) == subject_span
        out["subject_span"].append(bool(subject_group or dep_subject))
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
        out["lemma_projection"].append(str(projected or "").casefold() == expected_lemma)

        subject_dep_ids = {d.get("dependent") for d in dependencies
                           if chain_group and d.get("head") == chain_group.get("id") and d.get("relation") == "SUBJECT"}
        object_deps = [d for d in dependencies if chain_group and d.get("head") == chain_group.get("id")
                       and d.get("relation") in {"DIRECT_OBJECT", "OBLIQUE", "OBLIQUE_COMPLEMENT",
                                                   "PREDICATIVE_COMPLEMENT", "ATTRIBUTE", "SUBJECT_COMPLEMENT"}]
        expected_kind = feature.get("complement")
        if expected_kind == "NONE":
            comp_ok = not object_deps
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
        if aspect:
            out["tense_aspect"].append(aspect in aspect_map.get(expected_aspect, {expected_aspect}))
        if chain.get("agreement"):
            out["agreement"].append(chain.get("agreement") == "COMPATIBLE")
        elif subject_group:
            agrees = any(a.get("status") == "COMPATIBLE" and a.get("kind") == "SUBJECT_VERB"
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
            None, hashlib.sha256(row["text"].encode("utf-8")).hexdigest()
        }
    )
    boundary = analysis.get("boundary") or {}
    out["authority_boundary"].append(
        (analysis.get("authority") or boundary.get("decision_authority")) == "KX108_ONLY"
        and (analysis.get("verified_fact") if analysis.get("verified_fact") is not None
             else boundary.get("verified_fact")) is False
    )
    return out


def _case(row: dict) -> dict:
    frame = parse_utterance(row["text"], language=row["language"])
    analysis = frame.structural_analysis or {}
    anchored, anchoring = reanchor(row)
    pred = _typed_subject_relations(analysis)
    gold = set() if anchored is None else {
        (tuple(f["subject_span"]), tuple(f["head_span"])) for f in anchored
    }
    checks = _feature_checks_v3(row, analysis, anchored or [])
    checks["complement_span"] = _complement_span_check(row, analysis)
    for name, values in _extra_checks(row, analysis).items():
        checks[name].extend(values)
    boundary = analysis.get("boundary") or {}
    checks["governance_boundary"] = [
        (analysis.get("authority") or boundary.get("decision_authority")) == "KX108_ONLY"
        and (analysis.get("verified_fact") if analysis.get("verified_fact") is not None
             else boundary.get("verified_fact")) is False
        and boundary.get("readonly") is True
        and boundary.get("memory_write") is False
        and (boundary.get("emits_act") is False or boundary.get("execution_authorized") is False)
    ]
    expected_features = len(anchored) if anchored is not None else 0
    family = row["family"]
    if family.startswith("cross_depth_"):
        active = set(row.get("mechanisms", row.get("tree", {}).get("active_mechanisms", [])))
        cross_required = ["subject_span", "predicate_head_span", "composition"]
        if active & {"direct_object", "prepositional_complement", "predicative_complement"}:
            cross_required += ["complement_kind", "complement_span"]
        if "agreement" in active:
            cross_required.append("agreement")
        if "passive_voice" in active:
            cross_required.append("voice")
            if any(f.get("voice") == "PASSIVE" for f in (anchored or [])):
                cross_required += ["passive_agent_span", "passive_patient_span"]
        if "negation" in active:
            cross_required.append("negation")
        if "tense_aspect" in active:
            cross_required += ["lexical_lemma", "lemma_projection", "tense_aspect"]
        required = tuple(cross_required) + ("source_preservation", "governance_boundary")
    else:
        required = tuple(REQUIRED.get(family, ())) + ("source_preservation", "governance_boundary")
    if family == "active_passive" and any(f.get("voice") == "PASSIVE" for f in (anchored or [])):
        required += ("passive_agent_span", "passive_patient_span")
    dimension_results = {}
    feature_count = len(anchored or [])
    for name in required:
        vals = checks.get(name, [])
        expected_n = 1 if name in {"authority_boundary", "source_preservation", "governance_boundary", "composition", "surface_act"} else feature_count
        if name == "complement_span":
            expected_n = sum(f.get("complement") not in {None, "NONE"} for f in (anchored or []))
        elif name in {"passive_agent_span", "passive_patient_span"}:
            expected_n = sum(f.get("voice") == "PASSIVE" and f.get("agent_span" if name == "passive_agent_span" else "patient_span") is not None
                             for f in (anchored or []))
        dimension_results[name] = expected_n > 0 and len(vals) == expected_n and all(vals)
    oracle_complete = all(_oracle_supports(row, anchored or [], name) for name in required)
    if (family in HOLD and not family.startswith("cross_depth_")) or anchored is None or row.get("oracle", {}).get("status") != "SCORABLE" or not oracle_complete:
        status = "HOLD"
    elif all(dimension_results.values()) and pred == gold:
        status = "PASS"
    elif pred & gold or any(dimension_results.values()):
        status = "PARTIAL"
    else:
        status = "FAIL"
    return {
        "id": row["id"], "family": family, "language": row["language"],
        "series": row["series"], "composition_depth": row.get("composition_depth", 1),
        "status": status, "anchoring": anchoring,
        "subject_predicate": {"tp": len(pred & gold), "fp": len(pred - gold), "fn": len(gold - pred)},
        "dimensions": {k: {"evaluated": len(v), "correct": sum(v), "errors": len(v)-sum(v)} for k, v in checks.items()},
        "required_dimensions": dimension_results,
        "oracle_coverage": "HOLD" if family in HOLD else "AST_FEATURE_CONTRACT",
        "analysis_status": analysis.get("status"),
    }


def run(input_dir: Path, split: str) -> dict:
    files = sorted(input_dir.glob("*.jsonl"))
    if not files:
        raise ValueError(f"no input cases in {input_dir}")
    started = time.perf_counter()
    results = []
    for path in files:
        with path.open(encoding="utf-8", newline="") as stream:
            for line_no, line in enumerate(stream, 1):
                row = json.loads(line)
                results.append(_case(row))
    counts = Counter(r["status"] for r in results)
    cells = defaultdict(list)
    depths = defaultdict(list)
    for r in results:
        key = (r["family"], r["language"], r["series"])
        cells[key].append(r)
        if r["family"].startswith("cross_depth_"):
            depths[(r["family"], r["language"], r["series"])].append(r)
    def summarize(rows):
        tp = sum(x["subject_predicate"]["tp"] for x in rows)
        fp = sum(x["subject_predicate"]["fp"] for x in rows)
        fn = sum(x["subject_predicate"]["fn"] for x in rows)
        p = tp/(tp+fp) if tp+fp else 0.0
        recall = tp/(tp+fn) if tp+fn else 0.0
        def fbeta(beta):
            b2=beta*beta
            return (1+b2)*p*recall/(b2*p+recall) if b2*p+recall else 0.0
        statuses = Counter(x["status"] for x in rows)
        eligible = sum(v for k,v in statuses.items() if k != "HOLD")
        return {"cases": len(rows), "status": dict(Counter(x["status"] for x in rows)),
                "strict_pass_rate_all_cases": statuses["PASS"]/len(rows) if rows else 0.0,
                "eligible_cases_excluding_hold_explicitly": eligible,
                "tp": tp, "fp": fp, "fn": fn, "precision": p, "recall": recall,
                "f0_5": fbeta(0.5), "f1": fbeta(1), "f2": fbeta(2), "f3": fbeta(3),
                "relation_exactness_jaccard": tp/(tp+fp+fn) if tp+fp+fn else 0.0}
    return {
        "schema": "F10_X21_STRICT_EVALUATION_V3", "split": split,
        "cases": len(results), "elapsed_seconds": round(time.perf_counter()-started, 3),
        "parser_french_sha256": hashlib.sha256((ROOT/"app/semantic/lattice/french_grammar.py").read_bytes()).hexdigest(),
        "parser_english_sha256": hashlib.sha256((ROOT/"app/semantic/lattice/english_grammar.py").read_bytes()).hexdigest(),
        "dataset_sha256": sha_bundle(files), "counts": dict(counts),
        "family_contracts": {"status": CONTRACT, "required_dimensions": REQUIRED, "hold_families": sorted(HOLD)},
        "overall": summarize(results),
        "cells": {"|".join(map(str,k)): summarize(v) for k,v in sorted(cells.items())},
        "depth_cells": {"|".join(map(str,k)): summarize(v) for k,v in sorted(depths.items())},
        "results": results,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input-dir", required=True, type=Path)
    ap.add_argument("--split", required=True)
    ap.add_argument("--output", required=True, type=Path)
    args = ap.parse_args()
    result = run(args.input_dir, args.split)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n", encoding="utf-8", newline="\n")
    print(json.dumps({k:result[k] for k in ("split", "cases", "elapsed_seconds", "counts", "dataset_sha256", "parser_french_sha256", "parser_english_sha256")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
