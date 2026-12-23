"""Bounded historical F10 structural adaptation; no Python method invention."""
from copy import deepcopy
from random import Random
import hashlib


def consume_structural_transformations(candidate, context, f10_context):
    from . import construction as native
    from . import generate_x24_suite as x24
    from . import independent_construction as x26

    out = dict(schema="BRODY_F10_STRUCTURAL_TRANSFORMATIONS_V1", status="HOLD",
               adaptation=None, composition=None, reasons=[],
               advisory_only=True, decision_authority="KX108_ONLY", verified_fact=False,
               memory_write=False, canonical_write=False, execution_authorized=False,
               method_learned=False, method_discovered=False, auto_promotion=False,
               python_derivation_executed=False, user_oracle_created=False)
    def checked(envelope, operation):
        if (not isinstance(envelope, dict) or envelope.get("schema") != "F10_NATIVE_CONSTRUCTION_V1"
            or envelope.get("operation") != operation
            or envelope.get("status") != "STRUCTURAL_RESULT_AVAILABLE"
            or envelope.get("decision_authority") != "KX108_ONLY"
            or any(envelope.get(k) is not False for k in ("verified_fact", "memory_write", "execution_authorized"))):
            raise ValueError("NATIVE_ENVELOPE_INVALID")
        payload = envelope["result"]
        if not isinstance(payload, dict) or native._digest(payload) != envelope.get("result_sha256"):
            raise ValueError("NATIVE_RESULT_HASH_INVALID")
        return payload

    if (candidate.get("status") != "STRUCTURAL_GENERALIZATION_CANDIDATE"
        or candidate.get("structural_exclusion_verified") is not True
        or candidate.get("candidate_is_user_oracle") is not False
        or candidate.get("source_sha256") != f10_context.get("source_sha256")
        or candidate.get("graph_sha256") != f10_context.get("graph_sha256")):
        out["reasons"].append("SOURCE_BOUND_X26_CANDIDATE_REQUIRED")
        return out
    language = context.get("language")
    try:
        payload = checked(candidate["candidate"], "NATIVE_X26_INDEPENDENT_CONSTRUCTION")
        if candidate["candidate_sha256"] != candidate["candidate"]["result_sha256"]:
            raise ValueError("X26_PARENT_HASH_INVALID")
        rows = payload["cases"]
        if len(rows) != 1:
            raise ValueError("X26_PARENT_CARDINALITY_INVALID")
        parent = rows[0]
        if parent["family"] != candidate["family"] or parent["language"] != language or parent.get("development_only") is not True:
            raise ValueError("X26_PARENT_CONTRACT_INVALID")
        tree = parent["tree"]
        signature = hashlib.sha256(x24.signature(tree).encode()).hexdigest()
        if signature != parent["tree_signature_sha256"]:
            raise ValueError("X26_PARENT_SIGNATURE_INVALID")
    except (ValueError, KeyError, TypeError, IndexError, AttributeError) as exc:
        out["reasons"].append("X26_PARENT_INVALID:" + str(exc))
        return out

    out["parent_case_sha256"] = native._digest(parent)
    out["parent_signature_sha256"] = signature
    out["source_sha256"] = candidate["source_sha256"]
    out["graph_sha256"] = candidate["graph_sha256"]
    # Reuse the X36 candidate already built in the cognitive context.
    # No additional generated graph, no invented correspondence to user text.
    if f10_context.get("exploration_status") == "EXPLORATORY_GRAPH_AVAILABLE":
        try:
            cross = f10_context["exploration"]
            graph = checked(cross, "NATIVE_X36_DEPENDENCY_GRAPH")
            reference = graph["reference_graph"]
            case = graph["case"]
            if (reference.get("reference_only") is not True
                or native._digest(reference) != graph["reference_graph_sha256"]
                or native._digest(case) != reference["source_case_sha256"]
                or case.get("language") != language
                or case["tree"]["focus_families"] != f10_context["selected_exploration_families"]
                or graph.get("full_interaction_certified") is not False):
                raise ValueError("X36_COMPOSITION_CONTRACT_INVALID")
            out["composition"] = dict(status="STRUCTURAL_COMPOSITION_CANDIDATE", producer="X36",
                                      result_sha256=cross["result_sha256"],
                                      reference_graph_sha256=graph["reference_graph_sha256"],
                                      families=deepcopy(case["tree"]["focus_families"]),
                                      case_sha256=reference["source_case_sha256"],
                                      full_interaction_certified=False)
        except (ValueError, KeyError, TypeError, IndexError, AttributeError) as exc:
            out["reasons"].append("X36_COMPOSITION_HOLD:" + str(exc))

    # X24 force_focus is the historical transformation, not a new grammar engine.
    # Only its explicit focus branches are eligible. Restrict to single clauses
    # so we do not misrepresent feature rebasing for complex ASTs.
    eligible = {"objects_recipients", "prepositions_complements", "tense_aspect",
                "negation_interrogation", "active_passive", "noun_groups", "conjugation", "agreement"}
    evidence = f10_context.get("structural_evidence") or []
    supported = {e.get("family") for e in evidence if isinstance(e, dict) and isinstance(e.get("family"), str)}
    targets = [f for f in f10_context.get("selected_exploration_families", [])
               if isinstance(f, str) and f in eligible and f in supported and f != parent["family"]]
    if not targets:
        out["reasons"].append("NO_OTHER_SOURCE_BOUND_X24_FOCUS")
    elif tree.get("type") != "SIMPLE" or len(tree.get("clauses", [])) != 1 or tree.get("lang") != language:
        out["reasons"].append("X24_SINGLE_CLAUSE_ADAPTATION_REQUIRED")
    else:
        target = targets[0]
        try:
            rng = Random(int(candidate["candidate_sha256"][:16], 16))
            transformed = x24.force_focus(deepcopy(tree), target, rng)
            if transformed.get("type") != tree["type"] or transformed.get("lang") != language or len(transformed.get("clauses", [])) != 1:
                raise ValueError("STRUCTURAL_SCOPE_CHANGED")
            def diff(a, b, path=()):
                if a == b: return []
                if isinstance(a, dict) and isinstance(b, dict):
                    result = []
                    for key in sorted(set(a) | set(b)):
                        if key not in a or key not in b:
                            result.append(dict(path=list(path+(key,)), before=a.get(key), after=b.get(key), before_present=key in a, after_present=key in b))
                        else: result.extend(diff(a[key], b[key], path+(key,)))
                    return result
                if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
                    return [d for i,(v,w) in enumerate(zip(a,b)) for d in diff(v,w,path+(i,))]
                return [dict(path=list(path), before=a, after=b)]
            changes = diff(tree, transformed)
            if not any(d["path"] != ["focus"] for d in changes):
                raise ValueError("FOCUS_LABEL_ONLY_NO_STRUCTURAL_CHANGE")
            sig = hashlib.sha256(x24.signature(transformed).encode()).hexdigest()
            if sig == signature:
                raise ValueError("UNCHANGED_AST_SIGNATURE")
            # Reuse the original realization and anchor rebasing X24 make_single.
            text, oracle = x24.forge.compose(transformed, rng)
            fixed = []
            for feature, clause_span in zip(oracle.get("features", []), oracle.get("clause_spans", []), strict=True):
                local = feature.get("subject_span"); global_span = clause_span.get("subject_span")
                if not local or not global_span: raise ValueError("X24_SUBJECT_ANCHOR_MISSING")
                fixed.append(x24._shift(feature, global_span[0]-local[0]))
            if len(fixed) != 1: raise ValueError("X24_FEATURE_CARDINALITY_INVALID")
            oracle["features"] = fixed
            x24._bind_surface_text(text, oracle)
            text = x24.integrity(text)
            row = dict(id="X24-ADAPT-" + sig[:24], family=target, language=language,
                       tree=transformed, text=text, oracle=oracle, family_status="HOLD" if target in x24.HOLD else "SCORABLE",
                       tree_signature_sha256=sig, development_only=True)
            x24.forge.validate_record(row)
            collisions = [name for name, keys in x26._index().items() if (target, language, sig) in keys]
            out["adaptation"] = dict(status="STRUCTURAL_ADAPTATION_CANDIDATE", producer="X24.force_focus/X18.compose",
                                     target_family=target, parent_case_sha256=out["parent_case_sha256"],
                                     candidate_case_sha256=native._digest(row), case=row, changes=changes,
                                     historical_signature_collisions=collisions,
                                     structurally_independent_of_index=not collisions,
                                     lexical_identity_preserved=False, semantic_equivalence_proven=False,
                                     parser_mastery_certified=False, method_discovered=False)
        except (ValueError, KeyError, TypeError, IndexError, AttributeError, AssertionError) as exc:
            out["reasons"].append("X24_ADAPTATION_HOLD:" + str(exc))
    if native._digest(parent) != out["parent_case_sha256"]:
        raise RuntimeError("X26_PARENT_MUTATED")
    if out["adaptation"] is not None or out["composition"] is not None:
        out["status"] = "STRUCTURAL_TRANSFORMATIONS_AVAILABLE"
    return out
