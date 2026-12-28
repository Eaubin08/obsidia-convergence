from __future__ import annotations

import hashlib
import json
from pathlib import Path
import platform
import sys

OUT = Path(__file__).resolve().parent
PREVIOUS = OUT.parent / "P1_TRANSLATOR_CODEX1_ACTIVE_GRAMMAR_ACQUISITION_20261215"


def load(name: str, root: Path = OUT):
    return json.loads((root / name).read_text(encoding="utf-8"))


def put(name: str, payload: dict) -> None:
    (OUT / name).write_text(json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
                            encoding="utf-8")


def main() -> None:
    balanced = load("DBUS_BALANCED_DERIVATION_PROFILE.json")
    reverse = load("DBUS_INTRINSIC_REVERSE_512.json")
    mutations = load("DBUS_MUTATION_REFINEMENT.json")
    domains = load("IR_NATIVE_TYPE_VALUE_DOMAIN_RESULTS.json")
    composition = load("CROSS_CODEX_SOURCE_INDEPENDENT_REVERSE.json")
    old_mutations = load("IR_AUTOMATIC_COUNTEREXAMPLE_GENERATION.json", PREVIOUS)
    old_native = load("IR_NATIVE_GRAMMAR_ACTIVE_ACQUISITION.json", PREVIOUS)
    old_counts = old_mutations.get("counts", {})

    put("IR_NATIVE_GRAMMAR_KNOWLEDGE_CAPITALIZATION.json", {
        "schema": "IR_NATIVE_GRAMMAR_KNOWLEDGE_CAPITALIZATION_V1",
        "knowledge_items": [
            {"id": "DBUS_VARIANT_RECURSIVE_TERMS", "origin": "GLib.VariantType and GLib.Variant constructors",
             "status": "PROFILE_TESTED", "generated_derivation_terms": balanced["generated_derivation_terms"],
             "distinct_signatures": balanced["unique_signatures"], "native_type_acceptances": balanced["native_type_acceptances"],
             "native_value_constructions": balanced["native_value_constructions"],
             "scope": "bounded grammar generator, depth <= 3; no bus transport"},
            {"id": "DBUS_TUPLE_FINAL_COMPONENT_REMOVAL", "origin": "1,522 mutation candidates and Gio native validation",
             "status": "OBSERVED_VALIDITY_RULE_CANDIDATE", "generated_mutations": mutations["mutations_total"],
             "distinct_mutated_signatures": mutations["mutated_signatures_distinct"],
             "native_valid_tuple_removals": mutations["valid_tuple_component_removals"],
             "intrinsic_reverse_passed": mutations["residual_reverse_passed"],
             "qualification_limit": "resulting tuple validity does not establish equivalence to the source tuple"},
            {"id": "ORDERED_SIGNATURE_CARDINALITY_RESIDUAL", "origin": composition["codex2_archive"],
             "status": composition["composition_status"], "residual_record_count": composition["residual"]["record_count"],
             "source_independent_inverse": True, "compression_claimed": False}
        ],
        "historical_schema_authorities": old_native.get("authorities", []),
        "industrial_corpus_reuse": {"previously_indexed_raw_records": 154969,
            "previously_indexed_identity_shape_observations": 115927, "previously_indexed_shapes": 15282,
            "re_inventory_performed": False, "reused_scope": "historical verified catalogues; no full re-extraction"},
        "epistemic_rule": "native acceptance is limited to the exact API/profile and does not imply universal validity"
    })

    put("IR_MUTATION_HYPOTHESIS_REFINEMENT.json", {
        "schema": "IR_MUTATION_HYPOTHESIS_REFINEMENT_V1",
        "candidate_family": "REMOVE_FINAL_TUPLE_COMPONENT",
        "mutation_records": mutations["mutations_total"],
        "distinct_candidate_signatures": mutations["mutated_signatures_distinct"],
        "native_valid_cases": mutations["valid_tuple_component_removals"],
        "structural_projection_profiles": mutations["structural_projection_profiles"],
        "reverse_profiles": mutations["residual_reverse_passed"],
        "rule_status": "CANDIDATE_BOUNDED_TO_GENERATED_SIGNATURE_CORPUS",
        "distinctions": {"grammar_validity": "tested by Gio/GLib", "source_type_preservation": "not preserved when arity changes",
            "value_preservation": "not asserted", "equivalence": "not established", "reversibility": "requires recorded residual"},
        "historical_mutation_counts": old_counts,
        "open_questions": ["minimum legal tuple arity in every protocol context", "native identity of a mutated signature", "semantic substitutability"]
    })

    put("IR_RECURSIVE_PRODUCTION_COVERAGE_V2.json", {
        "schema": "IR_RECURSIVE_PRODUCTION_COVERAGE_V2", "profile": "balanced derivation engine",
        "generated_terms": balanced["generated_derivation_terms"], "unique_signatures": balanced["unique_signatures"],
        "max_depth_observed": max(map(int, balanced["depth_counts"])), "depth_counts": balanced["depth_counts"],
        "production_counts": balanced["production_counts"],
        "variant_bearing_terms": balanced["contains_variant_terms"],
        "heterogeneous_variant_array_derivations": balanced["heterogeneous_variant_array_derivations"],
        "native_acceptance": {"type_grammar": balanced["native_type_acceptances"],
            "variant_values": balanced["native_value_constructions"], "local_blob_parse": balanced["local_blob_parse_roundtrips"]},
        "budget_policy": "fixed deterministic 512-term round-robin production budget; depth<=3",
        "not_claimed": ["complete enumeration of GLib grammar", "D-Bus transport qualification", "arbitrary-depth closure"]
    })

    put("IR_DBUS_INTRINSIC_REVERSE_EXPANSION.json", {
        "schema": "IR_DBUS_INTRINSIC_REVERSE_EXPANSION_V1", **reverse,
        "separation": {"historical_intrinsic_profiles": 52, "new_generated_signature_profiles": reverse["unique_generated_signatures"],
            "native_roundtrips_are_separate_evidence": True, "counts_added_together": False},
        "source_blob_used_by_inverse": False, "transport_performed": False
    })

    put("IR_BINARY_RECONSTRUCTION_QUALIFICATION_MATRIX.json", {
        "schema": "IR_BINARY_RECONSTRUCTION_QUALIFICATION_MATRIX_V1",
        "generated_unique_signatures": reverse["unique_generated_signatures"],
        "byteorder_trials": reverse["profile_trials"],
        "intrinsic_ir_reconstruction_passed": reverse["intrinsic_reconstruction_passed"],
        "refused": reverse["intrinsic_reconstruction_refused"],
        "exact_full_message_bytes_fixed_lab_headers": reverse["full_message_byte_equal_profiles"],
        "handle_profiles_not_transport_qualified": reverse["profiles_with_handles"],
        "matrix": {"type": "tested through typed IR terms", "value": "tested for generated witnesses",
            "order": "typed composite order covered by roundtrip comparison", "cardinality": "typed collections in bounded generated corpus",
            "typed_tree": "profile tested", "body_bytes": "native reconstruction match in covered profiles",
            "full_message_bytes": "fixed synthetic header constructor only", "metadata": "not all arbitrary headers represented",
            "transport": "not tested", "handles": "58 endian trials are unqualified for FD transport"},
        "residual_required_for_unrepresented_message_header": False,
        "losses": ["arbitrary message headers and transport metadata are not encoded in the IR body projection"]
    })

    put("IR_EXPLICIT_RESIDUAL_CONTRACTS.json", {
        "schema": "IR_EXPLICIT_RESIDUAL_CONTRACTS_V1", "contract_id": composition["residual"]["contract_id"],
        "serialized_artifact": composition["residual"]["artifact"], "bytes": composition["residual"]["bytes"],
        "record_count": composition["residual"]["record_count"], "sha256": composition["residual"]["sha256"],
        "payload": "complete ordered parameter records with ordinal; no source reference",
        "target": "unsigned 16-bit little-endian parameter cardinality", "inverse_arguments": ["target", "residual"],
        "compression_claimed": False, "digest": "unkeyed integrity only; not authenticity",
        "countertests": composition["reverse"]["countertests"], "all_countertests_passed": all(x["passed"] for x in composition["reverse"]["countertests"]),
        "scope": "one 257-parameter JSON Schema profile; general law remains OPEN"
    })

    put("IR_SOURCE_INDEPENDENT_REVERSE_RESULTS.json", {
        "schema": "IR_SOURCE_INDEPENDENT_REVERSE_RESULTS_V1", "profile_count": 1,
        "forward": "method-signature parameter list -> count codec bytes and separately serialized residual",
        "reverse": "target bytes + residual bytes -> reconstructed parameter list",
        "source_or_blob_available_to_inverse": False,
        "result": composition["reverse"], "structure_equal": composition["reverse"]["structure_equal"],
        "native_validators": {"JSON Schema": composition["reverse"]["json_schema_validation"],
            "XML Schema projection": composition["reverse"]["xml_schema_validation"]},
        "claim": "bounded structural reconstruction with explicit full-record residual; not an intrinsic inverse of cardinality codec"
    })

    put("IR_CROSS_CODEX_FORMATION_TRANSFORMATION_V2.json", {
        "schema": "IR_CROSS_CODEX_FORMATION_TRANSFORMATION_V2", "codex2_archive": composition["codex2_archive"],
        "worktree_modified": False, "formation_engine": composition["formation"]["family"],
        "transformation_engine": "archived Codex2 unsigned 16-bit codec and predicate evaluator",
        "formed_parameter_count": composition["formation"]["parameter_count"],
        "predicate_composition": composition["selected_transformation"],
        "source_independent_reverse": composition["reverse"],
        "composition_status": composition["composition_status"],
        "next_open_seam": "replace synthetic schema profile with independently sourced industrial signature contract and compose a second family law"
    })

    put("IR_STRUCTURAL_TRANSFORMATION_LAW_REGISTRY.json", {
        "schema": "IR_STRUCTURAL_TRANSFORMATION_LAW_REGISTRY_V1", "laws": [
            {"id": "DBUS_TUPLE_REMOVE_LAST_COMPONENT", "status": "BOUNDED_NATIVE_VALIDITY_CANDIDATE",
             "evidence": {"mutations": mutations["mutations_total"], "distinct": mutations["mutated_signatures_distinct"],
                 "valid": mutations["valid_tuple_component_removals"]},
             "precondition": "generated non-empty tuple signature where last member removal leaves a native-acceptable tuple",
             "postcondition": "Gio/GLib accepts the resulting tested signature", "equivalence": "UNKNOWN",
             "inverse": "requires removed member residual; none asserted for all cases"},
            {"id": "ORDERED_PARAMETER_CARDINALITY_CODEC", "status": "PROFILE_QUALIFIED",
             "precondition": "count fits unsigned 16-bit little-endian codec", "postcondition": "decoded count equals residual record count",
             "inverse": "residual-assisted bounded reconstruction", "evidence": "one 257-record profile plus 10 negative controls"}
        ], "not_universal": True
    })

    put("IR_GENERATED_FORMAL_OBLIGATIONS.json", {
        "schema": "IR_GENERATED_FORMAL_OBLIGATIONS_V1", "lean": {"version": "4.36.0",
            "file": "IR_RECURSIVE_RESIDUAL_AND_GRAMMAR_V1.lean", "compile_exit_code": 0,
            "warning_as_error": True, "axioms_observed": ["propext"],
            "theorems": ["recursive_array_preserves_well_formed", "recursive_tuple_preserves_well_formed",
                "dictionary_requires_basic_key", "residual_reverse_reconstructs_records",
                "residual_reverse_rejects_cardinality_mismatch"]},
        "obligations": [
            {"id": "REC-TYPE-01", "status": "MODEL_PROVED", "claim": "array constructor preserves recursively formed element type"},
            {"id": "REC-TYPE-02", "status": "MODEL_PROVED", "claim": "dictionary key must satisfy basic-key predicate"},
            {"id": "RESIDUAL-01", "status": "MODEL_PROVED", "claim": "cardinality-matched residual reconstructs its records"},
            {"id": "RESIDUAL-02", "status": "MODEL_PROVED", "claim": "mismatched target cardinality is refused"},
            {"id": "RUNTIME-BINDING-01", "status": "OPEN", "claim": "Lean model corresponds to Python/Gio runtime artifacts"}
        ], "runtime_conformance_proved": False
    })

    put("IR_NATIVE_GRAMMAR_ACTIVE_ACQUISITION.json", {
        "schema": "IR_NATIVE_GRAMMAR_ACTIVE_ACQUISITION_CAMPAIGN_V2",
        "historical_acquisition": old_native,
        "balanced_profile": {key: balanced.get(key) for key in ("generated_derivation_terms", "unique_signatures",
            "depth_counts", "production_counts", "native_type_acceptances", "native_value_constructions",
            "local_blob_parse_roundtrips", "heterogeneous_variant_array_derivations")},
        "limitations": ["historical JSON and XML schemas are synthetic, explicitly supplied profiles",
            "native GLib signatures are not sent over a bus", "finite domains are probes, not exhaustive"],
        "native_type_domain_probe": {"codes": domains["type_codes"], "candidates": domains["candidate_values"],
            "accepted": sum(row["status"] == "NATIVE_VALUE_ACCEPTED" for row in domains["records"]),
            "refused": sum(row["status"] == "NATIVE_VALUE_REFUSED" for row in domains["records"]),
            "file_descriptors_opened": domains["file_descriptors_opened"], "transport": domains["transport_performed"]}
    })

    put("IR_MUTATION_HYPOTHESIS_REFINEMENT.json", load("IR_MUTATION_HYPOTHESIS_REFINEMENT.json"))
    put("IR_RECURSIVE_PRODUCTION_COVERAGE_V2.json", load("IR_RECURSIVE_PRODUCTION_COVERAGE_V2.json"))
    put("IR_NATIVE_TYPE_DOMAIN_QUALIFICATION.json", load("IR_NATIVE_TYPE_VALUE_DOMAIN_RESULTS.json"))
    put("IR_CROSS_CODEX_EXECUTABLE_COMPOSITION.json", composition)

    (OUT / "IR_FORMAL_RUNTIME_BINDING_REPORT.md").write_text(
        "# Formal/runtime binding report\n\n"
        "Lean 4.36.0 compiled `IR_RECURSIVE_RESIDUAL_AND_GRAMMAR_V1.lean` with warnings as errors. "
        "The five reported theorems establish properties of the standalone inductive model only. "
        "`#print axioms` reports `propext` for each theorem. No theorem is claimed to prove Python, GLib, Gio, "
        "the residual serializer, or the end-to-end runtime correct. Runtime binding remains OPEN.\n\n"
        "The residual inverse consumes serialized target bytes and residual bytes only. Its residual stores all "
        "ordered parameter records, so it is reconstruction with complementary information, not compression "
        "and not an intrinsic inverse of the cardinality codec. Ten negative controls reject malformed or "
        "incompatible inputs. The 512-signature D-Bus corpus exercises two byte orders locally; no bus transport "
        "or file descriptor transfer was performed.\n", encoding="utf-8")

    versions = {"python": sys.version, "platform": platform.platform(), "glib": "system GLib/Gio via /usr/bin/python3 under Ubuntu WSL",
        "lean": "Lean 4.36.0", "codex2_archive_sha256": composition["codex2_archive"]["sha256"]}
    (OUT / "VERSIONS_AND_DEPENDENCIES.json").write_text(json.dumps(versions, indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
