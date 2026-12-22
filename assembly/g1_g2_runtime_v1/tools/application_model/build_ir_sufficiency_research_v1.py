"""Build reproducible, evidence-linked IR expressivity research artifacts.

This is a finite-corpus research report builder.  It does not change IR's
historical alphabet or promote candidate grammar/relationship rules.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[4]
VALIDATION = ROOT / "P1_CONSOLIDATION" / "07_VALIDATION"
OUT = VALIDATION / "P1_IR_SUFFICIENCY_20261215"
RUNTIME = ROOT / "assembly" / "g1_g2_runtime_v1"
HISTORICAL_ALPHABET = ["VALUE", "STATE", "READ", "WRITE", "FLOW", "COND", "LOOP",
                       "CALL", "RETURN", "EVENT", "TIME", "ERROR"]
ALPHABET_SOURCE_SHA256 = "5df672eeb8c354747dcece451c118e9654622a334d7cf9487929df24d657bded"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(name: str) -> tuple[dict[str, Any], dict[str, Any]]:
    path = VALIDATION / name
    return json.loads(path.read_text(encoding="utf-8")), {
        "path": path.relative_to(ROOT).as_posix(), "sha256": sha(path)}


def write(name: str, obj: Any) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                            encoding="utf-8")


def profile_counts() -> tuple[dict[str, Any], dict[str, Any]]:
    com, com_ref = load("P1_APPLICATION_MODEL_FAMILY_PROFILE_20261215.json")
    winmd, winmd_ref = load("P1_WINMD_FAMILY_PROFILE_20261215.json")
    gi, gi_ref = load("P1_GOBJECT_FAMILY_PROFILE_20261215.json")
    etw, etw_ref = load("P1_ETW_PROVIDER_FAMILY_PROFILE_20261215.json")
    com_types = com_methods = com_fields = 0
    com_type_kinds: Counter[str] = Counter()
    com_signature_shapes: Counter[str] = Counter()
    com_property_shapes: Counter[str] = Counter()
    for rec in com.get("records", []):
        lib = rec.get("result", rec)
        for typ in lib.get("types_returned", []):
            com_types += 1
            com_type_kinds[str(typ.get("type_kind", "UNKNOWN"))] += 1
            com_methods += len(typ.get("methods", []))
            com_fields += len(typ.get("properties_or_fields", []))
            for method in typ.get("methods", []):
                parameters = method.get("parameters", [])
                shape = {"invocation_kind": method.get("invocation_kind"),
                         "return_vartype": method.get("return_vartype"),
                         "parameters": [[p.get("vartype"), p.get("parameter_flags")]
                                        for p in parameters]}
                com_signature_shapes[json.dumps(shape, sort_keys=True, separators=(",", ":"))] += 1
            for prop in typ.get("properties_or_fields", []):
                shape = {"vartype": prop.get("vartype"), "flags": prop.get("flags")}
                com_property_shapes[json.dumps(shape, sort_keys=True, separators=(",", ":"))] += 1
    win_types = win_methods = 0
    win_signature_shapes: Counter[str] = Counter()
    win_type_shapes: Counter[str] = Counter()
    for rec in winmd.get("records", []):
        payload = rec.get("result", rec)
        types = payload.get("types", [])
        win_types += len(types)
        win_methods += sum(len(t.get("methods", [])) for t in types)
        for typ in types:
            win_type_shapes[str(typ.get("namespace", "")) + "." + str(typ.get("name", ""))] += 1
            for method in typ.get("methods", []):
                shape = {"return": method.get("returnType"), "parameters": method.get("parameters", []),
                         "generic_parameter_count": method.get("genericParameterCount", 0),
                         "special_name": "SpecialName" in str(method.get("attributes", ""))}
                win_signature_shapes[json.dumps(shape, sort_keys=True, separators=(",", ":"))] += 1
    gi_types = gi_methods = 0
    gi_signature_shapes: Counter[str] = Counter()
    gi_info_kinds: Counter[str] = Counter()
    for rec in gi.get("records", []):
        model = rec.get("result", rec)
        types = model.get("types", [])
        gi_types += len(types)
        gi_methods += sum(len(t.get("methods", [])) for t in types)
        for typ in types:
            gi_info_kinds[str(typ.get("info_type", "UNKNOWN"))] += 1
            for method in typ.get("methods", []):
                shape = {"return_type_tag": method.get("return_type_tag"),
                         "arguments": [[a.get("type_tag"), a.get("direction"), a.get("may_be_null")]
                                       for a in method.get("arguments", [])],
                         "can_throw_gerror": method.get("can_throw_gerror")}
                gi_signature_shapes[json.dumps(shape, sort_keys=True, separators=(",", ":"))] += 1
    etw_events = sum(int(p.get("result", {}).get("event_descriptors_returned", 0))
                     for p in etw.get("profiles", []))
    etw_shapes: Counter[str] = Counter()
    for profile in etw.get("profiles", []):
        for event in profile.get("result", {}).get("events", []):
            shape = {key: event.get(key) for key in ("version", "opcode", "channel", "level", "task", "keywords")}
            etw_shapes[json.dumps(shape, sort_keys=True, separators=(",", ":"))] += 1
    metrics = {
        "COM": {"registered_libraries": int(com.get("registered_libids_seen", 0)),
                "files_accessible": int(com.get("existing_paths_discovered", 0)),
                "libraries_inspected": int(com.get("metadata_read", 0)),
                "native_refusals": int(com.get("unreadable", 0)), "types": com_types,
                "methods": com_methods, "properties_and_fields": com_fields,
                "activation_performed": False, "members_invoked": False},
        "WinMD": {"files_inspected": int(winmd.get("files_considered", 0)), "types": win_types,
                  "methods": win_methods, "classes_activated": False, "methods_invoked": False},
        "GObject_GI": {"namespaces_profiled": int(gi.get("namespaces_considered", 0)),
                        "types": gi_types, "methods": gi_methods,
                        "constructors_called": False, "members_invoked": False},
        "ETW": {"providers_detected": int(etw.get("catalog", {}).get("provider_count_reported", 0)),
                "manifests_inspected": len(etw.get("profiles", [])), "event_descriptors": etw_events,
                "trace_sessions_started": False, "event_data_captured": False},
        "automatic_signature_groups": {
            "COM_method_shapes": {"unique_groups": len(com_signature_shapes), "descriptor_count": sum(com_signature_shapes.values()),
                                  "top_12": [{"count": count, "shape_sha256": hashlib.sha256(shape.encode()).hexdigest()}
                                             for shape, count in com_signature_shapes.most_common(12)]},
            "COM_property_shapes": {"unique_groups": len(com_property_shapes), "descriptor_count": sum(com_property_shapes.values()),
                                    "top_12": [{"count": count, "shape_sha256": hashlib.sha256(shape.encode()).hexdigest()}
                                               for shape, count in com_property_shapes.most_common(12)]},
            "COM_type_kind_counts": dict(com_type_kinds),
            "WinRT_method_shapes": {"unique_groups": len(win_signature_shapes), "descriptor_count": sum(win_signature_shapes.values())},
            "GObject_method_shapes": {"unique_groups": len(gi_signature_shapes), "descriptor_count": sum(gi_signature_shapes.values())},
            "GObject_info_kind_counts": dict(gi_info_kinds),
            "ETW_descriptor_shapes": {"unique_groups": len(etw_shapes), "descriptor_count": sum(etw_shapes.values())}
        },
    }
    refs = {"COM": com_ref, "WinMD": winmd_ref, "GObject_GI": gi_ref, "ETW": etw_ref}
    return metrics, refs


def main() -> None:
    metrics, refs = profile_counts()
    total = sum(metrics[family][key] for family, key in (
        ("COM", "types"), ("COM", "methods"), ("COM", "properties_and_fields"),
        ("WinMD", "types"), ("WinMD", "methods"), ("GObject_GI", "types"),
        ("GObject_GI", "methods"), ("ETW", "event_descriptors")))
    evidence = {
        "as_of": "2026-12-15", "status": "FINITE_CORPUS_RESEARCH_NOT_UNIVERSAL_PROOF",
        "alphabet": HISTORICAL_ALPHABET, "alphabet_source_sha256": ALPHABET_SOURCE_SHA256,
        "raw_descriptor_total": total, "unique_capability_count": None,
        "counts_are_capabilities": False, "metrics": metrics, "profile_evidence": refs,
        "dbus_lab_trace": {"path": "P1_CONSOLIDATION/07_VALIDATION/P1_DBUS_SYNTHETIC_LAB_TRACE_20261215.json",
                           "sha256": sha(VALIDATION / "P1_DBUS_SYNTHETIC_LAB_TRACE_20261215.json"),
                           "invocation_count": 1, "native_message_serials_captured": False,
                           "relationship_claim": "fixture association and collection order only; causality not asserted"},
        "candidate_contract": {"path": "assembly/g1_g2_runtime_v1/contracts/P1_APPLICATION_OPERATIONAL_IR_PROJECTION_CANDIDATE_V1.json",
                               "sha256": sha(RUNTIME / "contracts" / "P1_APPLICATION_OPERATIONAL_IR_PROJECTION_CANDIDATE_V1.json"),
                               "status": "P1 candidate; not historical graph canon"}}
    write("IR_CORPUS_INDEX.json", evidence)

    family_rows = [
        ("D-Bus introspection", "interfaces/methods/signals/properties/annotations", ["STATE", "CALL", "RETURN", "EVENT", "VALUE", "READ", "WRITE"], "typed candidate relations; native signatures remain payload/complement", "contract structure can be reconstructed for supported XML subset", "CONTRACT_PROFILE_TESTED"),
        ("D-Bus synthetic runtime", "one allowlisted call/return/signal/property state", ["CALL", "RETURN", "EVENT", "STATE", "TIME"], "association and capture-order labels; no serial/reply-serial or per-event timestamp", "reconstruct graph records; no inversion of service implementation", "ONE_LAB_PATH_TESTED"),
        ("COM TypeLib", "GUIDs, type kinds, methods, parameters, properties, interfaces", ["STATE", "CALL", "RETURN", "VALUE", "READ", "WRITE", "EVENT"], "identity/signature detail mainly node_kind, payload, source_ref and typed relation candidates", "structured description possible; binary typelib/object not reconstructed", "METADATA_PROFILE_READ"),
        ("WinRT WinMD", "types, methods, signatures, properties, events, contracts", ["STATE", "CALL", "RETURN", "VALUE", "EVENT"], "generics, async and attributes require native type/constraint grammar", "structured metadata only, not WinMD binary", "METADATA_PROFILE_READ"),
        ("GObject/GI", "types, methods, properties, signals, interfaces", ["STATE", "CALL", "RETURN", "VALUE", "READ", "WRITE", "EVENT"], "object identity, ownership, nullable/transfer and lifecycle detail in complements", "descriptive reconstruction only; no object creation", "METADATA_PROFILE_READ"),
        ("Windows ETW metadata", "provider/event descriptor/task/opcode/keyword/version", ["STATE", "EVENT", "VALUE"], "field templates are not complete for all providers; event instances not captured", "metadata descriptions only; no live event reverse", "METADATA_PROFILE_READ"),
        ("AT-SPI", "accessible object role/name/states/relations/actions", ["STATE", "VALUE", "FLOW", "CALL", "TIME"], "no app object/active registry in observed WSLg environment", "no application tree available to reconstruct", "ENVIRONMENT_BLOCKED_NOT_STRUCTURAL_REFUSAL"),
        ("UIA / DOM", "object IDs, properties, patterns, DOM events and states", ["STATE", "VALUE", "CALL", "EVENT", "WRITE", "TIME"], "UIA/DOM crosswalk identity is profile-specific; historical double-count cause unknown", "DOM-to-HTML acquired in prior scope; action replay is separate", "HISTORICAL_TESTS_PRESERVED"),
        ("OpenAPI / HTTP", "schemas, parameter constraints, request/response/errors", ["VALUE", "CALL", "RETURN", "ERROR", "STATE"], "unions/cardinality/optional dependencies require typed schema rules", "contract projection is distinct from observed request execution", "PRIOR_PROFILES_PRESERVED"),
        ("Document/tabular", "document structure, formulas, references and cells", ["VALUE", "STATE", "READ", "WRITE", "FLOW", "TRANSFORM"], "recalculation, layout and external references are distinct; current family evidence incomplete", "format-specific serialization and fidelity contract needed", "RESEARCH_REQUIRED"),
    ]
    expressivity = {"schema": "P1_IR_EXPRESSIVITY_MATRIX_CANDIDATE_V1", "status": evidence["status"],
                    "alphabet": HISTORICAL_ALPHABET, "corpus_index": "IR_CORPUS_INDEX.json",
                    "families": [{"family": a, "native_structures": b, "candidate_primitives": c,
                                  "current_grammar_or_complement": d, "reverse_scope": e, "evidence_status": f,
                                  "conclusion": "no universal sufficiency conclusion from this finite profile"}
                                 for a, b, c, d, e, f in family_rows]}
    write("IR_EXPRESSIVITY_MATRIX.json", expressivity)

    gaps = [
        {"gap_id": "G-ID-01", "distinction": "two distinct objects with equal visible properties", "classification": ["SCHEMA", "REFERENCE", "FIDELITY_CONTRACT"], "candidate_remedy": "stable scoped entity identity plus explicit equivalence policy", "alphabet_irreducible": False, "evidence": "node_id currently incorporates model hash/path; payload may include native GUID/runtimeId; no cross-capture identity contract"},
        {"gap_id": "G-TYPE-01", "distinction": "same scalar value, different native types", "classification": ["TYPE_SYSTEM", "SCHEMA"], "candidate_remedy": "typed VALUE payload or external type term with units/cardinality", "alphabet_irreducible": False, "evidence": "COM property projection carries native_type in complement; token VALUE alone does not"},
        {"gap_id": "G-REL-01", "distinction": "containment vs dependency vs reference vs implementation", "classification": ["RELATION_MODEL", "GRAMMAR"], "candidate_remedy": "typed, scoped relation labels with domain/range and evidence", "alphabet_irreducible": False, "evidence": "current application graph uses relationship strings; historical FLOW relation semantics do not define these distinctions"},
        {"gap_id": "G-TIME-01", "distinction": "capture order vs event time vs clock domain vs duration", "classification": ["SCHEMA", "FIDELITY_CONTRACT"], "candidate_remedy": "per-event timestamp, monotonic/wall clock domain and uncertainty interval", "alphabet_irreducible": False, "evidence": "D-Bus profile currently has only one shared capture window; event serials absent"},
        {"gap_id": "G-CAUSAL-01", "distinction": "correlation/order vs demonstrated causality", "classification": ["RELATION_MODEL", "EPISTEMIC_CONTRACT"], "candidate_remedy": "relation evidence and causality status remain distinct fields", "alphabet_irreducible": False, "evidence": "current relations explicitly set NOT_ASSERTED"},
        {"gap_id": "G-REV-01", "distinction": "source restoration vs inverse transformation", "classification": ["FIDELITY_CONTRACT", "COMPOSITION"], "candidate_remedy": "declare exact/structural/complementary/partial/restore-source classes", "alphabet_irreducible": False, "evidence": "native source preservation is not an inverse"},
        {"gap_id": "G-DECL-OBS-01", "distinction": "declared operation vs available action vs invoked operation", "classification": ["EPISTEMIC_SCHEMA", "COMPOSITION"], "candidate_remedy": "retain epistemic_status and phase on node/edge", "alphabet_irreducible": False, "evidence": "candidate projection already separates DECLARED_NOT_EXECUTED and LAB_INVOCATION_OBSERVED"},
        {"gap_id": "G-LIFECYCLE-01", "distinction": "creation/destruction vs not observed", "classification": ["LIFECYCLE_SCHEMA", "EPISTEMIC_CONTRACT"], "candidate_remedy": "identity continuity plus explicit lifecycle transition and capture completeness", "alphabet_irreducible": False, "evidence": "no AT-SPI application lifecycle profile qualified"},
        {"gap_id": "G-SYNC-01", "distinction": "sync call vs async completion/cancellation", "classification": ["TYPE_SYSTEM", "RELATION_MODEL", "SCHEMA"], "candidate_remedy": "operation result contract, completion event, cancellation and ordering constraints", "alphabet_irreducible": False, "evidence": "WinRT async descriptors are not yet profiled semantically"},
        {"gap_id": "G-LOSS-01", "distinction": "unmapped native field vs intrinsic information loss", "classification": ["ADAPTER", "FIDELITY_CONTRACT"], "candidate_remedy": "field-level mapped/unmapped/lost/unknown accounting", "alphabet_irreducible": False, "evidence": "candidate currently preserves source model as separate complement"},
    ]
    write("IR_STRUCTURAL_GAPS.json", {"schema": "P1_IR_STRUCTURAL_GAPS_CANDIDATE_V1", "gaps": gaps,
          "conclusion": "observed gaps are presently schema/grammar/relation/adapter/fidelity questions; none establishes irreducibility of a new primitive"})

    concepts = [
        ("ENTITY", "scoped identity/reference construct", "candidate schema or primitive", "not irreducible; identity may be an attribute/reference term, but token-only projection loses it"),
        ("TYPE", "type term with constructor, parameters, nullability, units and constraints", "type system", "candidate: COM/WinMD/GI descriptors distinguish native types beyond VALUE token"),
        ("RELATION", "n-ary or binary typed relation with domain/range, scope and evidence", "relation grammar", "candidate: FLOW is not established as synonym for containment, implementation or dependency"),
        ("STRUCTURE", "ordered/unordered composition and field ownership", "grammar", "candidate: hierarchical source schemas and payloads currently carry structure"),
        ("OPERATION", "signature + preconditions + effects + result/error contract", "composition of CALL/READ/WRITE/RETURN/ERROR plus type/relations", "not a new primitive established"),
        ("CONSTRAINT", "typed predicate with scope and enforcement stage", "type/schema metadata; COND reserved for branch condition unless canon says otherwise", "not yet canonically specified"),
        ("REFERENCE", "scoped name or identity link, optionally resolvable", "relation plus identity/type attributes", "candidate only; object vs copy distinction is critical"),
        ("LIFECYCLE", "create/update/destroy events over stable identity", "STATE + EVENT + typed transition relations", "candidate composition; completeness of observations needed"),
        ("SYNC", "happens-before, completion, cancellation, lock/ownership constraints", "relation and operation-result grammar", "candidate; capture order alone insufficient"),
        ("TRANSFORM", "source/target representations, operation, loss and inverse class", "CALL/READ/WRITE/RETURN plus transformation metadata", "candidate composition; requires explicit reverse fidelity contract"),
    ]
    write("IR_MINIMAL_PRIMITIVES_CANDIDATES.json", {"schema": "P1_IR_MINIMAL_PRIMITIVES_RESEARCH_V1",
          "historical_alphabet_unchanged": True, "candidate_concepts": [
              {"concept": a, "minimum_candidate_structure": b, "likely_level": c, "finding": d,
               "irreducibility_status": "NOT_ESTABLISHED"} for a, b, c, d in concepts],
          "minimality_claim": "none; composition grammar and fidelity semantics are not yet fixed"})

    composition = [
        {"rule": "DECLARED_MEMBER", "candidate": "TYPE/STATE --DECLARES_METHOD--> CALL", "evidence": "COM/WinRT/GI descriptors", "status": "PROJECTOR_RULE_NOT_CANON"},
        {"rule": "SIGNATURE", "candidate": "CALL --HAS_PARAMETER_SIGNATURE--> VALUE; CALL --HAS_RETURN_SIGNATURE--> RETURN", "evidence": "metadata profile signatures", "status": "PROJECTOR_RULE_NOT_CANON"},
        {"rule": "PROPERTY_ACCESS", "candidate": "VALUE --GETTER_DECLARED--> READ; VALUE --SETTER_DECLARED--> WRITE", "evidence": "COM/GI properties", "status": "PROJECTOR_RULE_NOT_CANON"},
        {"rule": "OBSERVED_DBUS_FIXTURE", "candidate": "CALL ~harness-associated~ RETURN/EVENT/STATE; TIME capture-window contains records", "evidence": "single allowlisted lab operation, no message serial", "status": "TESTED_ASSOCIATION_CAUSALITY_NOT_ASSERTED"},
        {"rule": "STRUCTURE", "candidate": "typed containment/ownership relation distinct from FLOW token", "evidence": "AT-SPI child tree and nested D-Bus nodes", "status": "CANDIDATE"},
        {"rule": "TEMPORAL", "candidate": "capture sequence edge is not happens-before/cause", "evidence": "operation graph invariant", "status": "TESTED_NOT_CAUSAL"},
    ]
    write("IR_COMPOSITION_RULES_CANDIDATES.json", {"schema": "P1_IR_COMPOSITION_RULES_CANDIDATE_V1",
          "historical_alphabet": HISTORICAL_ALPHABET, "rules": composition})

    counterexamples = [
        ("CE-01", "two entities equal properties", "entity A != entity B, payload properties equal", "node identity/source scope", "token-only distinction lost"),
        ("CE-02", "same entity before/after update", "same stable object reference; values differ across capture windows", "entity reference + state/time", "STATE alone has no identity continuity"),
        ("CE-03", "homonymous methods across interfaces", "I1.Ping != I2.Ping", "qualified interface identity + signature", "CALL name alone collides"),
        ("CE-04", "read-only vs writable property", "same property type, access differs", "access contract / READ and WRITE declarations", "VALUE alone insufficient"),
        ("CE-05", "declared vs invoked method", "same signature, no call vs observed call", "epistemic status and phase", "primitive CALL alone does not state execution"),
        ("CE-06", "declared vs observed event", "event descriptor vs event instance", "declaration/observation status + event payload/time", "EVENT token alone insufficient"),
        ("CE-07", "equal numeric value, unequal type", "42:I4 vs 42:BSTR", "type term", "VALUE token alone collapses"),
        ("CE-08", "creation vs update", "new entity vs existing identity mutation", "lifecycle event + identity", "WRITE does not encode lifecycle alone"),
        ("CE-09", "destruction vs not observed", "destroy event vs trace gap", "capture completeness + lifecycle status", "absence cannot imply destruction"),
        ("CE-10", "containment vs data dependency", "parent-child vs value-use edge", "typed relation labels", "FLOW semantics unspecified"),
        ("CE-11", "reference vs copy", "alias to same object vs equal copied structure", "identity/reference relation", "equal payload is insufficient"),
        ("CE-12", "capture order vs causality", "records ordered but no demonstrated causal link", "relation epistemic kind", "sequence does not imply cause"),
        ("CE-13", "synchronous vs asynchronous result", "immediate return vs future/event completion", "operation signature/completion relation", "CALL/RETURN sequence lacks async contract"),
        ("CE-14", "type constraint vs execution condition", "integer range declaration vs runtime branch", "constraint kind and enforcement phase", "COND cannot be overloaded without contract"),
        ("CE-15", "structure reconstruction vs source restore", "generated equivalent XML vs copied original bytes", "reverse class and fidelity level", "same success flag would conflate"),
        ("CE-16", "units and dimensions", "3 seconds vs 3 bytes", "unit/dimension type", "VALUE scalar alone collapses"),
        ("CE-17", "optional vs required parameter", "same base type with different optionality", "signature cardinality/default metadata", "CALL signature incomplete without type grammar"),
        ("CE-18", "error code vs ordinary string return", "same text in error channel vs value channel", "result variant/status and ERROR relation", "text payload alone ambiguous"),
    ]
    write("IR_REVERSE_COUNTEREXAMPLES.json", {"schema": "P1_IR_REVERSE_COUNTEREXAMPLES_V1",
          "cases": [{"id": a, "distinction": b, "source_pair": c, "preserving_structure": d,
                     "token_only_result": e, "classification": ["FIDELITY_CONTRACT", "SCHEMA_OR_GRAMMAR"],
                     "irreducibility_proved": False} for a, b, c, d, e in counterexamples],
          "reverse_fidelity_levels": ["LEXICAL", "SYNTACTIC", "STRUCTURAL", "RELATIONAL", "OPERATIONAL", "SEMANTIC", "BEHAVIORAL"],
          "restoration_of_preserved_source_is_intrinsic_inverse": False})

    write("IR_NATIVE_TYPE_RESEARCH.json", {"schema": "P1_IR_NATIVE_TYPE_RESEARCH_V1",
          "corpus": evidence["profile_evidence"], "families": [
              {"family": "COM", "observed": ["GUID", "type kind", "parameter descriptors", "return descriptors", "implemented interface references", "property vartype/flags"], "gaps": ["alias resolution closure", "pointer/reference depth fidelity", "calling convention coverage", "optional/default parameter semantics", "unit/dimension semantics"], "status": "metadata corpus; profile caps and six native refusals retained"},
              {"family": "WinRT", "observed": ["type and method metadata", "20 WinMD files"], "gaps": ["generic instantiation", "async completion contract", "attributes/constraints coverage", "collection cardinality", "identity and references"], "status": "metadata read, not class activation"},
              {"family": "GObject_GI", "observed": ["21 namespace profiles", "types/methods, properties/signals in subset"], "gaps": ["transfer ownership", "nullable annotations", "lifecycle/refcount", "callback async scope", "interface inheritance completeness"], "status": "metadata read, no constructor invocation"},
              {"family": "D-Bus", "observed": ["signature strings", "in/out direction", "property access", "annotations"], "gaps": ["cross-message native identity", "serial/reply serial in current trace", "per-event clocks", "semantic constraints from annotation vocabularies"], "status": "contract subset and one lab pathway tested"}],
          "candidate_type_term_components": ["constructor", "arguments", "nullability", "cardinality", "unit", "ownership", "reference_kind", "constraints", "scope"],
          "primitive_TYPE_irreducibility": "NOT_ESTABLISHED"})

    write("IR_RELATION_MODEL_RESEARCH.json", {"schema": "P1_IR_RELATION_MODEL_RESEARCH_V1",
          "candidate_relations": [
              {"kind": k, "candidate_target": target, "can_be_collapsed_to_FLOW_now": False,
               "evidence_requirement": req, "status": status} for k, target, req, status in [
                  ("CONTAINMENT", "typed relation", "native parent/child contract", "AT-SPI not populated in WSLg; schema candidate"),
                  ("IMPLEMENTATION", "typed relation", "native interface inheritance descriptor", "COM descriptor read"),
                  ("REFERENCE", "typed relation", "native scoped identity/reference", "partial metadata only"),
                  ("DATA_DEPENDENCY", "typed relation or def-use edge", "native def-use graph", "outside present application profiles"),
                  ("CONTROL_DEPENDENCY", "typed relation", "native CFG/branch relation", "outside present app profiles"),
                  ("EQUIVALENCE", "typed relation with fidelity scope", "explicit comparer/roundtrip", "contract not standardized"),
                  ("ORDER", "typed noncausal relation", "clock/order source", "capture-window only for synthetic D-Bus"),
                  ("CORRELATION", "typed relation", "shared native message/operation identity", "D-Bus serial unavailable in current capture"),
                  ("CAUSALITY", "typed relation plus proof/evidence", "instrumented producer or native correlation", "not inferred by this candidate"),
                  ("SYNCHRONIZATION", "typed relation and operation contract", "native async/lock/completion contract", "not covered by current profiles")]],
          "conclusion": "FLOW should not be treated as a universal relation label absent an authentic historical definition and relation typing rules"})

    obligations = [
        ("F-01", "Define IR term/graph grammar independently of the twelve-token alphabet", "formal model", "OPEN"),
        ("F-02", "Define typed relation domains/ranges, identity scope and duplicate-name policy", "formal model", "OPEN"),
        ("F-03", "Define fidelity functions and field-level loss accounting", "formal model", "OPEN"),
        ("F-04", "Prove projection preserves identity/type/relationship distinctions for a declared profile", "binding", "OPEN"),
        ("F-05", "Prove decode/project roundtrip class separately for exact, structural and partial reverse", "reverse binding", "OPEN"),
        ("F-06", "Model epistemic distinctions declaration/availability/invocation/observation", "epistemic model", "candidate implementation tested; proof open"),
        ("F-07", "Demonstrate node ID deterministic uniqueness without claiming external identity", "implementation", "tested for current projector"),
        ("F-08", "State whether arbitrary payload serialization counts as IR expressivity or only complement preservation", "foundational definition", "OPEN"),
        ("F-09", "Test relation correspondence without converting order/correlation to causality", "runtime qualification", "D-Bus harness-association tests targeted"),
        ("F-10", "Define asynchronous operation and lifecycle representation", "formal model", "OPEN"),
        ("F-11", "Cross-check independent Codex 2 concept and counterexample corpus", "comparative analysis", "PENDING; no worktree accessed"),
        ("F-12", "Establish finite corpus sampling method and confidence/coverage limits", "research methodology", "OPEN"),
    ]
    write("IR_SUFFICIENCY_FORMAL_OBLIGATIONS.json", {"schema": "P1_IR_SUFFICIENCY_FORMAL_OBLIGATIONS_V1",
          "historical_theorems_rebuilt": False,
          "obligations": [{"id": a, "statement": b, "layer": c, "status": d} for a,b,c,d in obligations],
          "no_universal_sufficiency_or_irreducibility_claim": True,
          "kernel_language_or_kx108_in_scope": False})

    report = f'''# Recherche de suffisance IR — corpus applicatif et Reverse (2026-12-15)\n\n## Résultat actuel\n\nLa campagne préserve strictement l'alphabet historique de 12 tokens. Elle ne démontre ni sa suffisance universelle ni l'irréductibilité d'une primitive supplémentaire. Le graphe d'application reste un contrat candidat P1, non une grammaire historique canonique.\n\nLes profils totalisent **{total:,} descripteurs bruts** de catégories différentes. Ce total n'est ni un nombre de capacités uniques, ni un nombre de profils Reverse qualifiés. Les sources et empreintes des corpus sont dans `IR_CORPUS_INDEX.json`.\n\n## Trois niveaux séparés\n\n1. **Alphabet** : 12 primitives historiques; aucune extension.\n2. **Grammaire candidate** : node kind, source reference, epistemic status, payload JSON, relation typée, endpoints, causality status et source-model digest. Le vérificateur renforcé valide désormais ces champs, les identités déterministes et, lorsque le modèle est fourni, la reprojection exacte.\n3. **Compléments natifs** : types, GUID, signatures, annotations, ETW descriptors et autres champs industriels restent explicitement dans le payload/source model. Leur présence ne prouve pas qu'ils sont des sémantiques intrinsèques de l'alphabet.\n\n## Corpus et portée\n\n- COM: {metrics['COM']['libraries_inspected']}/{metrics['COM']['files_accessible']} accessibles inspectés; {metrics['COM']['types']:,} types, {metrics['COM']['methods']:,} méthodes, {metrics['COM']['properties_and_fields']:,} variables/propriétés; {metrics['COM']['native_refusals']} refus natifs conservés. Aucun serveur activé.\n- WinMD: {metrics['WinMD']['files_inspected']}/{metrics['WinMD']['files_inspected']} fichiers, {metrics['WinMD']['types']:,} types, {metrics['WinMD']['methods']:,} méthodes; aucune activation.\n- GObject/GI: {metrics['GObject_GI']['namespaces_profiled']} namespaces, {metrics['GObject_GI']['types']} types et {metrics['GObject_GI']['methods']} méthodes; aucune invocation.\n- ETW: {metrics['ETW']['providers_detected']:,} fournisseurs, {metrics['ETW']['manifests_inspected']} manifestes, {metrics['ETW']['event_descriptors']:,} descripteurs; aucune session live.\n- D-Bus: un appel de laboratoire allowlisté; liens d'association harness/ordre explicitement non causaux, sans serial/reply-serial ni horodatage individuel.\n- AT-SPI: les bindings sont disponibles; aucun registre/app accessible dans l'environnement WSLg observé, donc pas de profil d'application.\n\nLes descripteurs sont exploités par familles, pas vérifiés individuellement comme capacités. Les caps d'inspection historiques et refus restent tracés.\n\n## Constat sur suffisance et minimalité\n\nLes contre-exemples montrent que les tokens seuls ne distinguent pas certains cas (valeur égale de type différent, deux entités homonymes, référence contre copie, déclaration contre invocation). Le graphe les préserve actuellement au moyen de l'identité, du typage, du payload, des relations et des statuts épistémiques. Cela établit un besoin de fidélité du **modèle composé**, pas l'irréductibilité d'un nouveau token: encodage, grammaire et sémantique doivent être définis avant toute conclusion.\n\n`FLOW` n'est pas assimilé à toute relation. Containment, implementation, dependency, reference, order, correlation et causality demandent des domaines et preuves différents.\n\n## D-Bus observé\n\nLe synthétique démontre CALL, RETURN, EVENT et STATE dans le même scénario. Le graphe relie les traces par `LAB_HARNESS_ASSOCIATED_*` et capture order, tous avec `causality=NOT_ASSERTED`. Ces liens ne sont pas des corrélations natives de message; aucun serial D-Bus n'est revendiqué.\n\n## Reverse\n\nUn hash détecte une modification interne; il n'établit ni authenticité, ni fidélité. Une reprojection exacte contre le modèle fourni établit la fidélité de la projection testée à cet input, pas la provenance du modèle. La restauration de source, projection structurelle, fidélité relationnelle et inversion causale restent des catégories distinctes. Les obligations formelles les détaillent.\n\n## Qualification de cette passe\n\nLes contre-tests du vérificateur et du graphe D-Bus sont ajoutés aux suites d'application. Les campagnes antérieures 130/130, 8/8 et 61/61 restent des résultats historiques séparés; seul le JUnit nouvellement produit sera compté comme actuel. Aucun test ne prouve une suffisance universelle.\n\n## Conclusion et limites\n\nLes données disponibles mettent d'abord en évidence des lacunes de schéma, de grammaire, de système de types, de modèle relationnel, d'adaptateur et de contrat de fidélité. Aucune primitive candidate (ENTITY, TYPE, RELATION, STRUCTURE, OPERATION, CONSTRAINT, REFERENCE, LIFECYCLE, SYNC, TRANSFORM) n'est déclarée irréductible. Le statut demeure **RESEARCH OPEN** jusqu'à définition formelle de la grammaire et confrontation avec le corpus indépendant Codex 2.\n\nKX108 et Kernel Language ne sont pas traités dans cette recherche. `KX108_ONLY`, `FREEZE=HOLD`, `RELEASE=HOLD`.\n'''
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "IR_SUFFICIENCY_RESEARCH_REPORT.md").write_text(report, encoding="utf-8")
    print(json.dumps({"output": OUT.as_posix(), "raw_descriptor_total": total,
                      "metrics": metrics, "files": sorted(p.name for p in OUT.iterdir())}, indent=2))


if __name__ == "__main__":
    main()
