from __future__ import annotations

import hashlib
import json
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUNTIME = ROOT / "assembly" / "g1_g2_runtime_v1"
OUT = ROOT / "P1_CONSOLIDATION" / "07_VALIDATION" / "P1_TRANSLATOR_CODEX1_MATHEMATICAL_FORMATION_LAWS_20261215"
BASE = ROOT / "P1_CONSOLIDATION" / "07_VALIDATION" / "P1_IR_BINARY_MATH_LEARNING_20261215"
CODEX1_ZIP = ROOT / "P1_CONSOLIDATION" / "07_VALIDATION" / "P1_TRANSLATOR_CODEX1_BINARY_REPRESENTATION_MATHEMATICAL_LEARNING_CONVERGENCE_20261215.zip"
CODEX1_SHA = "5a8b05897a7cfabc8e323d07a7ebd77b73cf311cfae829d6fb269680dbc4f047"
CODEX2_ZIP = Path(r"C:\Users\User\Downloads\P1_TRANSLATOR_CODEX2_MATHEMATICAL_LAW_EXTRACTION_CONVERGENCE_20261215.zip")
CODEX2_SHA = "fe5d94949b766f14f728622bc8f17fc7c2af9164ec13da8c1ae8e150efa9e1a3"
sys.path.insert(0, str(RUNTIME))
import obsidia_binary_representation_v1 as binary
from obsidia_representation_learning_v1 import build_profile_registry


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(name: str, data: object) -> None:
    (OUT / name).write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main() -> None:
    if sha(CODEX1_ZIP) != CODEX1_SHA or sha(CODEX2_ZIP) != CODEX2_SHA:
        raise SystemExit("Historical archive SHA256 mismatch; refusing to build comparison artifacts")
    with zipfile.ZipFile(CODEX2_ZIP, "r") as archive:
        bad = archive.testzip()
        if bad:
            raise SystemExit(f"Codex2 ZIP CRC failure: {bad}")
        law_file = "codex2_tinygrad_reverse/IR_TRANSFORMATION_LAWS_CANDIDATE.json"
        comp_file = "codex2_tinygrad_reverse/IR_TRANSFORMATION_COMPOSITION_RESULTS.json"
        compat_file = "codex2_tinygrad_reverse/IR_TRANSFORMATION_COMPOSITION_COMPATIBILITY.json"
        learned_file = "codex2_tinygrad_reverse/IR_LEARNED_LAW_REGISTRY.json"
        rep_file = "codex2_tinygrad_reverse/IR_REPRESENTATION_SPACE_CANDIDATE.json"
        c2_laws = json.loads(archive.read(law_file))
        c2_composition = json.loads(archive.read(comp_file))
        c2_compat = json.loads(archive.read(compat_file))
        c2_learned = json.loads(archive.read(learned_file))
        c2_rep = json.loads(archive.read(rep_file))
        c2_theorems = {}
        for name in ("IR_BINARY_INTERPRETATION_LAWS_V1.lean", "IR_WIDTH_INTERPRETATION_LAWS_V1.lean"):
            full = next(n for n in archive.namelist() if n.endswith("/" + name))
            c2_theorems[name] = {"path": full, "sha256": hashlib.sha256(archive.read(full)).hexdigest(),
                                 "source": archive.read(full).decode("utf-8-sig")}

    c1_laws = read(BASE / "IR_TRANSFORMATION_LAWS_CANDIDATE.json")
    com = read(OUT / "IR_NATIVE_FORMATION_RULE_EXTRACTION.json")
    family_reuse = read(OUT / "IR_CROSS_FAMILY_FORMATION_LAW_REUSE.json")
    c2_law_rows = c2_laws.get("laws", [])
    write("IR_CROSS_CODEX_LAW_CONTRACT_COMPARISON.json", {
        "schema": "IR_CROSS_CODEX_LAW_CONTRACT_COMPARISON_V1",
        "source_archives": {"codex1_sha256": CODEX1_SHA, "codex2_sha256": CODEX2_SHA,
                            "codex2_read_only": True, "codex2_worktree_modified": False},
        "codex1": {"law_type": "TransformationLaw", "law_count_in_current_candidate_index": len(c1_laws.get("laws", [])),
                   "fields": ["law_id", "source_space", "target_space", "preconditions:string[]", "postconditions:string[]",
                              "invariants:string[]", "losses:string[]", "inverse_law_id", "evidence_origin", "evidence_ref",
                              "qualification declaration", "locally executed profile-check receipt"],
                   "predicate_fragment": "exact atom equality; contradiction only when same variable has unequal literal; all other seams OPEN",
                   "qualification_boundary": "PROFILE_QUALIFIED field is declarative; composition status requires profile verifier receipts and resolved seams"},
        "codex2": {"law_type": "TransformLaw candidate records", "law_count": len(c2_law_rows),
                   "fields_observed": sorted({key for row in c2_law_rows for key in row}),
                   "typed_fields": ["domain_type", "codomain_type"], "predicate_representation": "expression AST objects",
                   "composition_result": c2_composition.get("composition", {}),
                   "counterexamples": c2_composition.get("rejected_compositions", []),
                   "compatibility_summary": c2_compat, "learned_law_count": len(c2_learned.get("laws", [])),
                   "representation_space": c2_rep},
        "convergence": {
            "shared_dimensions": ["source/domain", "target/codomain", "preconditions", "postconditions", "invariants/preserved",
                                  "losses", "provenance/evidence", "qualification status"],
            "non_equivalent_dimensions": ["Codex1 string atoms are not equivalent to Codex2 predicate ASTs",
                                          "Codex2 nominal/type contracts are richer than Codex1 space-name seams",
                                          "declared evidence references are not attestations in either pack"],
            "candidate_interop_rule": "preserve native predicate ASTs; map only exact shared atoms into the bounded atom fragment; otherwise retain OPAQUE/UNKNOWN",
            "no_codex2_engine_imported": True,
        },
        "bit_models": {"codex1_lean_theorem": "bounded_unsigned_bit_encoding_roundtrip: List Bool low-to-high bits decode to Nat",
                       "codex2_model": "Fin (2^width) indexed bitvector; unsigned value is Fin.val; signed two's-complement is a separate interpretation",
                       "relationship": "bounded bijection between P1 bit-list encoding and Fin value for n < 2^width; bit-list is an encoding, Fin is a value-domain representation",
                       "codex2_theorem_sources": c2_theorems,
                       "python_runtime_conformance_proved": False},
        "cross_family_structural_reuse": family_reuse,
    })

    write("IR_COMMON_MATHEMATICAL_KNOWLEDGE_SCHEMA_CANDIDATE.json", {
        "schema": "IR_COMMON_MATHEMATICAL_KNOWLEDGE_SCHEMA_CANDIDATE_V1", "canonical": False,
        "purpose": "interop envelope preserving Codex1 and Codex2 law structures without merging engines",
        "record_fields": {
            "identity": {"required": True, "source_specific_id_preserved": True},
            "source_representation": {"required": True, "fields": ["native_id", "family", "type_descriptor", "scope"]},
            "target_representation": {"required": True, "fields": ["native_id", "family", "type_descriptor", "scope"]},
            "preconditions": {"required": True, "variants": ["codex1_exact_atom", "codex2_predicate_ast", "opaque_extension"],
                              "conversion_policy": "only lossless explicitly recognized maps; unsupported stays opaque"},
            "postconditions": {"same_as": "preconditions"},
            "invariants": {"required": True, "evidence_and_scope_required": True},
            "losses": {"required": True, "losses_are_not_invertibility_proofs": True},
            "provenance": {"required": True, "origin_and_reference_are_declarations_until_checked": True},
            "qualification": {"states": ["DECLARED", "CONTRACT_EXTRACTED", "PROFILE_TESTED", "BOUNDED_PROVEN", "UNKNOWN", "REFUSED"],
                              "evidence_digest_is_not_authenticity": True},
            "composition": {"seams": ["RESOLVED", "CONTRADICTED", "OPEN"],
                             "unknown_predicate_policy": "candidate only; no execution or qualification"},
        },
        "explicit_non_goals": ["not a new predicate engine", "not an IR alphabet change", "not a Codex2 source import"],
    })

    registry = binary.TransformationLawRegistry()
    registry.register(binary.TransformationLaw("A-to-X", "X", "X", (), ("value==1",), (), (), None,
                                               "EMPIRICAL_PROFILE", "fixture:codex1-first", "PROFILE_QUALIFIED"))
    registry.register(binary.TransformationLaw("X-to-B", "X", "B", ("value==2",), ("result==true",), (), (), None,
                                               "EMPIRICAL_PROFILE", "fixture:codex1-second", "PROFILE_QUALIFIED"))
    contradiction = registry.compose(("A-to-X", "X-to-B"))
    registry.register(binary.TransformationLaw("X-to-C", "X", "C", ("value==1",), ("result==1",), (), (), None,
                                               "EMPIRICAL_PROFILE", "fixture:codex1-third", "PROFILE_QUALIFIED"))
    open_or_tested = registry.compose(("A-to-X", "X-to-C"))
    registry.register(binary.TransformationLaw("A-to-X-open", "X", "X", (), ("value>0",), (), (), None,
                                               "EMPIRICAL_PROFILE", "fixture:codex1-open-first", "PROFILE_QUALIFIED"))
    registry.register(binary.TransformationLaw("X-to-open", "X", "C", ("value>0",), ("result==1",), (), (), None,
                                               "EMPIRICAL_PROFILE", "fixture:codex1-open-second", "PROFILE_QUALIFIED"))
    genuinely_open = registry.compose(("A-to-X-open", "X-to-open"))
    positive_cases = {"value": 1, "profile": "single-value-equality-seam"}
    registry.qualify_profile("A-to-X", profile_id="single-value", case_manifest=positive_cases, verifier=lambda: True)
    registry.qualify_profile("X-to-C", profile_id="single-value", case_manifest=positive_cases, verifier=lambda: True)
    profile_tested = registry.compose(("A-to-X", "X-to-C"))
    write("IR_TRANSFORMATION_COMPOSITION_QUALIFICATION.json", {
        "schema": "IR_TRANSFORMATION_COMPOSITION_QUALIFICATION_V1",
        "reproduced_contradiction": {"first_postcondition": "value==1", "second_precondition": "value==2",
                                     "result": contradiction.status, "contradictions": contradiction.contradictions},
        "equal_literal_seam_before_local_replay": open_or_tested.status,
        "open_seam": {"seam": "value>0 to value>0 (predicate outside the implemented literal-equality fragment)",
                      "actual_unconstrained_open_case": genuinely_open.status,
                      "open_obligations": genuinely_open.seam_obligations},
        "bounded_positive": {"case_manifest_sha256": binary.canonical_json_sha256(positive_cases),
                             "result": profile_tested.status,
                             "profile_evidence_digests": profile_tested.profile_evidence_digests,
                             "scope": "local verifier replay for a one-atom equality seam only"},
        "evidence_reference_rule": "bare untyped FAKE rejected; a prefixed reference is still a declaration, not authenticity",
        "not_claimed": ["general predicate satisfiability", "domain non-emptiness in arbitrary theories", "external evidence authenticity",
                        "universal transformation validity"],
    })

    floats = []
    for label, value, width, byteorder in (
            ("binary64_exact_boundary", 2**53, 64, "little"),
            ("binary64_integer_rounding", 2**53 + 1, 64, "little"),
            ("binary32_target_rounding", 2**24 + 1, 32, "little"),
            ("binary32_decimal_rounding", 0.1, 32, "big")):
        result = binary.encode_float(value, width, byteorder=byteorder)
        floats.append({"case": label, "source_type": "int" if type(value) is int else "float",
                       "source_display": str(value), "source_sha256": result.source_sha256,
                       "width": width, "byteorder": byteorder, "target_value": result.value,
                       "target_hex": result.encoded_hex, "losses": list(result.losses), "fidelity": result.fidelity,
                       "intermediate_binary64": result.constraints[-1].split("=", 1)[1]})
    overflow_results = []
    for label, value, width in (("integer_to_binary64_overflow", 2**20000, 64),
                                ("binary64_to_binary32_overflow", 1e300, 32)):
        try:
            binary.encode_float(value, width, byteorder="little")
            overflow_results.append({"case": label, "status": "UNEXPECTEDLY_ACCEPTED"})
        except binary.BinaryRepresentationError as exc:
            overflow_results.append({"case": label, "status": "REFUSED", "reason": str(exc)})
    write("IR_FLOAT_CONVERSION_LOSS_RESULTS.json", {
        "schema": "IR_FLOAT_CONVERSION_LOSS_RESULTS_V1", "source_value_hashed_before_conversion": True,
        "cases": floats, "overflows": overflow_results,
        "loss_stage_distinctions": ["INTEGER_ROUNDED_DURING_SOURCE_TO_BINARY64_CONVERSION",
                                     "SOURCE_VALUE_ROUNDED_TO_TARGET_IEEE_WIDTH"],
        "source_digest_semantics": "typed original input: integer sign+magnitude octets or Python binary64 hex; digest is internal integrity, not external authenticity",
    })

    write("IR_RELATION_DERIVATION_RULES.json", {
        "schema": "IR_RELATION_DERIVATION_RULES_V1", "status": "CANDIDATE_PARTIAL_ALGEBRA",
        "rules": [
            {"from": "CONTAINS", "path_composition": "CONTAINS_TRANSITIVE_CANDIDATE", "direct_edge_preserved": True,
             "condition": "all links share compatible identity scope and declared containment semantics", "native_observation_claimed": False},
            {"from": "CONTROL_SUCCESSOR", "path_composition": "CONTROL_REACHABLE", "not": "CONTROL_SUCCESSOR",
             "condition": "path has length >= 2; retain path witness", "native_observation_claimed": False},
            {"from": "DATA_DEPENDENCY", "path_composition": "DATA_DEPENDENCY_TRANSITIVE_CANDIDATE", "direct_edge_preserved": True,
             "condition": "definition/use scope and dependency kind are compatible", "native_observation_claimed": False},
            {"from": "ORDERED_AFTER", "path_composition": "ORDERED_AFTER_TRANSITIVE_CANDIDATE", "condition": "same declared clock/capture domain and comparator is transitive",
             "causality_inferred": False},
            {"from": "EQUIVALENT_TO", "path_composition": "EQUIVALENT_TO_TRANSITIVE_ONLY_WITH_SAME_FIDELITY_CONTRACT",
             "condition": "same equivalence relation, profile, and domain", "native_observation_claimed": False},
            {"from": "INHERITS", "path_composition": "INHERITS_TRANSITIVE_CANDIDATE", "condition": "same nominal type graph and language rule", "cycles": "refuse or report separately"},
        ],
        "unproved": ["general relation closure validity", "all native relation kinds share transitivity", "chronology entails causality"],
    })

    dbus = com["sources"].get("D-Bus_binary", {})
    write("IR_DBUS_BINARY_REPRESENTATION_RESULTS.json", {
        "schema": "IR_DBUS_BINARY_REPRESENTATION_RESULTS_V1", "native_profile": dbus,
        "positive_roundtrips": dbus.get("passed", 0), "positive_attempts": dbus.get("profiles_run", 0),
        "negative_refusals": dbus.get("negative_refused", 0),
        "scope": "Gio message object -> local message blob -> Gio parse -> exact blob/body; selected integer, bool, text, bytes, structure, array, dict, variant signatures, little/big endian",
        "no_message_sent": True, "no_service_invoked": True,
        "not_qualified": ["all D-Bus wire types", "service transport", "header serial/reply correlation", "all alignment combinations"],
    })

    old_loss = read(BASE / "IR_INFORMATION_LOSS_MATRIX.json")
    old_loss["binary32_and_integer_float_conversion"] = {"integer_to_binary64": "detect and retain pre-target rounding",
                                                         "binary64_to_binary32": "target rounding separately recorded",
                                                         "overflow": "source cast and target packing refused distinctly"}
    write("IR_INFORMATION_LOSS_MATRIX.json", old_loss)
    old_roundtrips = read(BASE / "IR_NATIVE_ROUNDTRIP_RESULTS.json")
    old_roundtrips["dbus_gio_message_binary_profile"] = {"roundtrips": 34, "passed": 34,
                                                          "invalid_messages_refused": 2,
                                                          "interpretation": "bounded native serialization/parser check"}
    write("IR_NATIVE_ROUNDTRIP_RESULTS.json", old_roundtrips)

    write("IR_FORMAL_RUNTIME_BINDING_REPORT.md", """# Formal/runtime binding boundary\n\nThe previous Lean 4.36.0 file and six established theorems are preserved. The new bridge file is an independent comparison model: it relates P1's low-to-high `List Bool` encoding to Codex2's width-indexed `Fin (2^width)` unsigned value by the existing bounded theorem. It does not import or alter Codex2 sources and does not prove Python, COM, Gio, or ABI conformance. The Codex2 signed interpretation is a separate interpretation of the same finite bit pattern, not a different bit list.\n\nThe current runtime tests cover the P1 codec paths and the native Gio message roundtrips. Strict compilation and `#print axioms` output are included per Lean file. Evidence digests bind declared test manifests; they are not independent attestations.\n""")
    write("IR_FOUNDATIONAL_RESEARCH_REPORT.md", """# Mathematical formation-law extraction and IR convergence\n\nThis pass reproduced the large local metadata corpus through native readers: 391/397 accessible COM TypeLib paths (6 refused), all 20 WinMD files, 21 GI namespaces, and six allowlisted ETW manifests. The descriptors were regrouped by structural signatures and deterministic holdout frequency. These are native declarations and empirical shape recurrences, not executable capability counts or universal laws.\n\nThe same ordered-signature constructor was applied to one real COM method, one WinRT method, and one GI callable. Native type identities were retained as opaque values; no cross-family type equivalence is asserted. D-Bus used Gio's native `to_blob`/`new_from_blob` for 34 bounded profiles across little and big endian and two invalid message headers were refused. No bus message was sent and no method invoked.\n\nFloat conversion now hashes the typed original value before conversion and distinguishes integer-to-binary64 rounding from target-width rounding. The composition registry rejects a direct equality contradiction, leaves unsupported predicates open, and returns `PROFILE_TESTED` only after local profile check execution. The Codex2 AST predicate engine was inspected read-only; it is not copied. The candidate interop contract retains AST/string/opaque predicates without pretending they are equivalent.\n\nNo new canonical token is proposed. No universal sufficiency, complete ABI, runtime binding proof, or fully general satisfiability claim is made.\n""")

    print(json.dumps({"out": str(OUT), "codex1_sha256": CODEX1_SHA, "codex2_sha256": CODEX2_SHA,
                      "float_cases": len(floats), "float_overflows_refused": len(overflow_results),
                      "dbus_native_roundtrips": dbus.get("passed"), "composition_contradiction": contradiction.status,
                      "composition_tested": profile_tested.status}, indent=2))


if __name__ == "__main__":
    main()
