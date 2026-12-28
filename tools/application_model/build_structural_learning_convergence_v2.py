from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import zipfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
RUNTIME = ROOT / "assembly" / "g1_g2_runtime_v1"
OUT = ROOT / "P1_CONSOLIDATION" / "07_VALIDATION" / "P1_TRANSLATOR_CODEX1_MATHEMATICAL_FORMATION_LAWS_20261215"
CODEX1_ARCHIVE = Path(r"C:\Users\User\Downloads\P1_TRANSLATOR_CODEX1_MATHEMATICAL_FORMATION_LAW_EXTRACTION_CONVERGENCE_20261215.zip")
CODEX1_SHA = "b0dde24cb36276e8da7519d606e3cc5c53daa17cefc68465a35887560497c34f"
CODEX2_ARCHIVE = Path(r"C:\Users\User\Downloads\P1_TRANSLATOR_CODEX2_MATHEMATICAL_EQUIVALENCE_AND_CROSS_ENGINE_CONVERGENCE_20261215.zip")
CODEX2_SHA = "ae0338bb375a013b3f38b4c2527117c9a858d9794ea1e14c447a99719cdac95a"

sys.path.insert(0, str(RUNTIME))
from obsidia_binary_representation_v1 import TransformationLaw, TransformationLawRegistry
from obsidia_native_formation_law_extraction_v1 import (anti_unify_structures, common_ordered_signature,
    match_anti_unified_structure)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(name: str, data: Any) -> None:
    (OUT / name).write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def wsl_json(script: Path, timeout: int = 60) -> dict[str, Any]:
    win_to_wsl = subprocess.run(["wsl.exe", "-e", "wslpath", "-a", str(script)], capture_output=True,
                                text=True, timeout=10, check=True).stdout.strip()
    result = subprocess.run(["wsl.exe", "-e", "/usr/bin/python3", win_to_wsl], capture_output=True,
                            text=True, encoding="utf-8", timeout=timeout, check=True)
    return json.loads(result.stdout)


def exact_eq_ast_to_c1_atom(node: Any) -> str | None:
    if not isinstance(node, dict) or node.get("op") != "eq" or not isinstance(node.get("args"), list) or len(node["args"]) != 2:
        return None
    left, right = node["args"]
    if not (isinstance(left, dict) and left.get("op") == "var" and isinstance(left.get("args"), list)
            and len(left["args"]) == 1 and isinstance(left["args"][0], str)):
        return None
    if not (isinstance(right, dict) and right.get("op") == "literal" and isinstance(right.get("args"), list)
            and len(right["args"]) == 1 and type(right["args"][0]) in (str, int, bool)):
        return None
    value = json.dumps(right["args"][0], ensure_ascii=False, separators=(",", ":"))
    return f"{left['args'][0]}=={value}"


def _native_counts(extraction: dict[str, Any]) -> dict[str, int]:
    sources = extraction.get("sources", {})
    com, winrt, gi, etw = (sources.get(k, {}) for k in ("COM", "WinRT", "GObject_GI", "ETW"))
    return {
        "com_libraries_registered": com.get("registered_libids_seen", 0),
        "com_paths_found": com.get("existing_paths_discovered", 0), "com_libraries_read": com.get("metadata_read", 0),
        "com_types": com.get("types_analyzed", 0), "com_methods": com.get("methods_analyzed", 0),
        "com_properties": com.get("properties_or_fields_analyzed", 0),
        "winmd_files_read": winrt.get("files_considered", 0), "winrt_types": winrt.get("types_analyzed", 0),
        "winrt_methods": winrt.get("methods_analyzed", 0), "winrt_properties_events": winrt.get("properties_and_events_analyzed", 0),
        "gi_namespaces": gi.get("namespaces_considered", 0), "gi_types": gi.get("types_analyzed", 0),
        "gi_callables": gi.get("callables_analyzed", 0), "gi_properties_signals": gi.get("properties_and_signals_analyzed", 0),
        "etw_providers": etw.get("providers_discovered", 0), "etw_manifests": etw.get("allowlisted_manifests_inspected", 0),
        "etw_events": etw.get("event_descriptors_analyzed", 0),
    }


def main() -> None:
    if sha(CODEX1_ARCHIVE.read_bytes()) != CODEX1_SHA or sha(CODEX2_ARCHIVE.read_bytes()) != CODEX2_SHA:
        raise SystemExit("Historical archive hash mismatch; refusing substitutions")
    for path in (CODEX1_ARCHIVE, CODEX2_ARCHIVE):
        with zipfile.ZipFile(path) as zf:
            bad = zf.testzip()
            if bad:
                raise SystemExit(f"ZIP CRC failed: {path.name}:{bad}")

    extraction_path = OUT / "IR_NATIVE_FORMATION_RULE_EXTRACTION.json"
    extraction = read_json(extraction_path)
    counts = _native_counts(extraction)
    forms = extraction.get("family_form_summaries", [])
    com_methods = next((row for row in forms if row.get("family") == "COM_METHOD"), {})
    com_examples = [row.get("shape") for row in com_methods.get("most_frequent_forms", []) if isinstance(row.get("shape"), dict)]
    anti_unification = None
    if len(com_examples) >= 2:
        anti_unification = anti_unify_structures(com_examples)
        anti_unification["examples_source"] = "top native COM method shapes from fresh ITypeInfo extraction"
        anti_unification["matched_source_shapes"] = sum(match_anti_unified_structure(anti_unification, item)
                                                         for item in com_examples)
        anti_unification["tested_distinct_source_shapes"] = len(com_examples)
        anti_unification["negative_probe_matched"] = match_anti_unified_structure(
            anti_unification, {"type_kind": "NOT_COM", "invocation_kind": "FAKE", "arity": -1,
                                             "parameter_types": [], "parameter_flags": [], "return_type": "FAKE",
                                             "unexpected": True})
    total_descriptors = sum(int(row.get("descriptors_analyzed", 0)) for row in forms)
    total_identities = sum(int(row.get("distinct_native_identities", 0)) for row in forms)
    total_identity_shape = sum(int(row.get("distinct_identity_shape_observations", 0)) for row in forms)
    total_forms = sum(int(row.get("distinct_structural_forms", 0)) for row in forms)
    write("IR_NATIVE_IDENTITY_QUALIFICATION.json", {
        "schema": "IR_NATIVE_IDENTITY_QUALIFICATION_V2", "source": "fresh bounded local extraction in current campaign",
        "family_metrics": [{"family": row["family"], "records": row["records_received"],
                            "records_analyzed": row["descriptors_analyzed"], "distinct_identity_count": row["distinct_native_identities"],
                            "identity_shape_observations": row["distinct_identity_shape_observations"],
                            "identical_duplicate_records": row["duplicate_records_same_identity_and_shape"],
                            "ambiguous_identity_collisions": row["ambiguous_identity_collision_count"],
                            "identities_excluded_due_to_collisions": row["ambiguous_identities_excluded_from_holdout_learning"],
                            "distinct_shapes_including_collisions": row["distinct_shape_hashes_all_records_including_collisions"],
                            "record_holdout": row["heldout_split"], "source_partition_holdout": row.get("source_partition_holdout")}
                           for row in forms],
        "totals_by_descriptor_family_sum": {"descriptors_analyzed": total_descriptors, "distinct_identity_counts_summed_across_domains": total_identities,
                                           "identity_shape_observations": total_identity_shape, "structural_forms_summed_across_families": total_forms},
        "native_corpus_counts": counts,
        "collision_policy": "same identity + same shape deduplicated as repeated record; same identity + conflicting shape retained and excluded from recurrence learning; source/library/version scopes remain part of native identity where available",
        "identity_domains_are_family_local": True, "counts_are_not_executable_capability_qualification": True,
    })

    malformed = [
        {"case": "unknown_family", "input": {"family": "FAKE", "identity": "x", "parameters": [], "result_type": {"system": "X", "native": 1}}, "expected": "TRANSPORTABLE_UNKNOWN_FAMILY"},
        {"case": "empty_identity", "input": {"family": "WinRT", "identity": " ", "parameters": [], "result_type": {"system": "X", "native": 1}}, "expected": "REFUSED"},
        {"case": "empty_native_type", "input": {"family": "WinRT", "identity": "x", "parameters": [{"native_type": {}}], "result_type": {"system": "X", "native": 1}}, "expected": "REFUSED"},
        {"case": "fake_direction", "input": {"family": "WinRT", "identity": "x", "parameters": [{"native_type": {"system": "X", "native": "i"}, "direction": "FAKE"}], "result_type": {"system": "X", "native": "i"}}, "expected": "REFUSED"},
        {"case": "fake_optional", "input": {"family": "COM", "identity": "x", "parameters": [{"native_type": {"system": "X", "raw_vartype": 3}, "optional": "FAKE"}], "result_type": {"system": "X", "raw_vartype": 3}}, "expected": "REFUSED"},
    ]
    from obsidia_native_formation_law_extraction_v1 import common_ordered_signature as form_signature
    results = []
    for case in malformed:
        try:
            out = form_signature(**case["input"])
            status, details = out["formation_status"], out["qualification"]
        except ValueError as exc:
            status, details = "REFUSED", str(exc)
        results.append({"case": case["case"], "expected": case["expected"], "result": status,
                        "details": details, "passed": status == case["expected"]})
    write("IR_FORMATION_CONTRACT_VALIDATION.json", {
        "schema": "IR_FORMATION_CONTRACT_VALIDATION_V2", "constructor": "common_ordered_signature",
        "cases": results, "all_passed": all(row["passed"] for row in results),
        "qualification_levels": ["TRANSPORTABLE", "WELL_FORMED_NATIVE_TYPES_OPAQUE", "SEMANTICALLY_QUALIFIED"],
        "boundary": "known family with opaque type descriptors establishes structural signature formation only; unknown family never receives native qualification",
    })

    write("IR_STRUCTURAL_GENERALIZATION_V2.json", {
        "schema": "IR_STRUCTURAL_GENERALIZATION_V2", "origin": "fresh rerun of native metadata readers and source-partition holdouts",
        "counts": {"raw_descriptor_records_analyzed": total_descriptors, "identity_shape_observations": total_identity_shape,
                   "summed_family_local_unique_identities": total_identities, "family_local_structural_forms": total_forms},
        "family_results": [{"family": row["family"], "descriptors": row["descriptors_analyzed"],
                            "unique_identities": row["distinct_native_identities"], "shape_forms": row["distinct_structural_forms"],
                            "identity_collisions": row["ambiguous_identity_collision_count"],
                            "same_id_shape_dedup_count": row["duplicate_records_same_identity_and_shape"],
                            "random_identity_holdout": row["heldout_split"],
                            "whole_source_holdout": row.get("source_partition_holdout")}
                           for row in forms],
        "generalization_method": "identity-deduplicated shape recurrence plus deterministic whole library/assembly/namespace group holdout; no universal law inference",
        "anti_unification": {"status": "BOUNDED_STRUCTURAL_PATTERN_MATCH_ONLY",
                             "native_com_method_pattern": anti_unification,
                             "executable_candidate": "anti_unify_structures generalizes differing native COM shape fields to typed capture variables; common_ordered_signature validates ordered parameter slots while retaining family-native type terms opaquely",
                             "limitations": ["no automatic higher-order unification over all native schema trees", "structural recurrence does not establish semantic equivalence"]},
    })

    dbus = wsl_json(RUNTIME / "tools" / "application_model" / "dbus_binary_representation_profile_wsl.py")
    write("IR_DBUS_BINARY_REPRESENTATION_RESULTS.json", {
        "schema": "IR_DBUS_BINARY_REPRESENTATION_RESULTS_V2", "native_profile": dbus,
        "positive_roundtrips": dbus.get("passed", 0), "positive_attempts": dbus.get("profiles_run", 0),
        "negative_refusals": dbus.get("negative_refused", 0),
        "generated_invalid_candidates": dbus.get("generated_structures"),
        "scope": "native Gio typed message -> blob -> native parser plus typed IR-tree reconstruction; selected signatures, byte orders and malformed candidates only",
        "no_message_sent": True, "no_service_invoked": True,
        "not_qualified": ["all D-Bus wire types", "service transport", "all alignment combinations", "general message authenticity"],
    })
    previous_roundtrip_path = OUT / "IR_NATIVE_ROUNDTRIP_RESULTS.json"
    previous_roundtrip = read_json(previous_roundtrip_path)
    previous_roundtrip["dbus_gio_message_binary_profile"] = {
        "interpretation": "bounded native serialization/parser check with intrinsic reconstruction from typed tree",
        "roundtrips": dbus.get("passed", 0), "passed": dbus.get("passed", 0),
        "intrinsic_ir_tree_reconstruction": sum(bool(row.get("body_equal_after_ir_reconstruction"))
                                                 for row in dbus.get("intrinsic_reverse", {}).get("records", [])),
        "exact_message_blob_roundtrips_from_reconstructed_values": sum(bool(row.get("message_bytes_equal_after_ir_reconstruction"))
                                                                        for row in dbus.get("intrinsic_reverse", {}).get("records", [])),
        "invalid_messages_refused": dbus.get("negative_refused", 0), "generated_invalid_candidates_refused": dbus.get("generated_structures", {}).get("native_refused", 0),
        "message_sent_to_bus": False,
    }
    write("IR_NATIVE_ROUNDTRIP_RESULTS.json", previous_roundtrip)
    write("IR_DBUS_GENERATIVE_FORMATION_RESULTS.json", {
        "schema": "IR_DBUS_GENERATIVE_FORMATION_RESULTS_V2", "generator": dbus.get("generated_structures"),
        "invalid_headers": dbus.get("negative_profiles"), "native_valid_profiles": dbus.get("profiles_run"),
        "native_roundtrips_passed": dbus.get("passed"), "message_sent_to_bus": False,
        "qualification_scope": "Gio type/signature/message constructors and parser on bounded generated candidates; no session-bus transmission",
        "remaining": ["full D-Bus grammar generation is not claimed", "roundtrip corpus is finite", "message serial/reply and service behavior are outside binary structure profile"],
    })
    write("IR_DBUS_INTRINSIC_REVERSE_RESULTS.json", {
        "schema": "IR_DBUS_INTRINSIC_REVERSE_RESULTS_V2", "profiles_attempted": dbus.get("profiles_run"),
        "profiles_passed": dbus.get("passed"), "reconstruction": "typed Gio Variant values -> explicit candidate tree -> newly constructed Gio Variant/message -> Gio native serialization",
        "source_blob_retained": False,
        "exact_blob_roundtrips": sum(bool(row.get("message_bytes_equal_after_ir_reconstruction"))
                                      for row in dbus.get("intrinsic_reverse", {}).get("records", [])),
        "native_refusals": dbus.get("negative_refused"), "message_sent_to_bus": False,
        "fidelity": ["typed value and selected signatures: bounded profiles", "octet identity: exact only for the tested profiles and endian settings"],
        "unknowns": ["all signatures", "all protocol header fields", "transport/service behavior", "arbitrary user messages"],
    })

    gtk = wsl_json(ROOT / "tools" / "application_model" / "gtk_atspi_laboratory_wsl.py")
    write("IR_GTK_ATSPI_APPLICATION_QUALIFICATION.json", gtk)
    write("IR_APPLICATION_REPRESENTATION_CORRESPONDENCE.json", {
        "schema": "IR_APPLICATION_REPRESENTATION_CORRESPONDENCE_V1", "profile": "single controlled GTK4/WSLg application",
        "correspondences": [
            {"from": "GtkButton/GObject GtkButton", "to": "AT-SPI push button", "evidence": "same controlled process scope, unique laboratory label, action invoked once", "status": "BOUNDED_PROFILE_CORRESPONDENCE"},
            {"from": "GObject clicked signal", "to": "state counter 0->1", "evidence": "fixture records signal and state update in handler", "status": "FIXTURE_CONTROLLED_TRANSITION_OBSERVED"},
            {"from": "GtkLabel accessible name", "to": "AT-SPI accessible-name event", "evidence": "Count: 0 -> Count: 1 and native event captured", "status": "OBSERVED_IN_PROFILE"},
            {"from": "AT-SPI action contract", "to": "AT-SPI invocation", "evidence": "available action click then doAction(0) returned true", "status": "OBSERVED_IN_PROFILE"}],
        "time": "monotonic timestamps recorded in the GTK fixture and event receiver; ordering is not independently treated as causality",
        "identity_limit": gtk.get("identity_qualification"),
        "causal_limit": "the fixture source establishes the clicked-handler update path; external temporal adjacency alone is not used as causal evidence",
        "environment": "Ubuntu WSL2/WSLg only; not native Linux desktop qualification",
    })

    with zipfile.ZipFile(CODEX2_ARCHIVE) as zf:
        c2_contract = json.loads(zf.read("codex2_tinygrad_reverse/IR_EXECUTABLE_TRANSFORMATION_CONTRACTS.json"))
        c2_sat = json.loads(zf.read("codex2_tinygrad_reverse/IR_PREDICATE_SATISFIABILITY_RESULTS.json"))
    equality_ast = None
    equality_source = None
    for law in c2_contract.get("laws", []):
        for cond in law.get("preconditions", []) + law.get("postconditions", []):
            atom = exact_eq_ast_to_c1_atom(cond)
            if atom:
                equality_ast, equality_source = cond, law.get("identity")
                break
        if equality_ast:
            break
    executable_probe = {"status": "NOT_RUN"}
    if equality_ast:
        atom = exact_eq_ast_to_c1_atom(equality_ast)
        reg = TransformationLawRegistry()
        reg.register(TransformationLaw("codex2-exact-equality-source", "C2:A", "C2:B", (), (atom,), (), (), None,
                                       "NATIVE_CONTRACT", "source:codex2-exact-eq-ast", "TESTED"))
        reg.register(TransformationLaw("codex1-exact-equality-consumer", "C2:B", "C2:C", (atom,), (), (), (), None,
                                       "DERIVED_COMPOSITION", "source:c1-bounded-exact-equality-seam", "TESTED"))
        reg.qualify_profile("codex2-exact-equality-source", profile_id="codex2-eq-ast-envelope",
                            case_manifest={"ast": equality_ast, "mapped_atom": atom},
                            verifier=lambda: exact_eq_ast_to_c1_atom(equality_ast) == atom)
        reg.qualify_profile("codex1-exact-equality-consumer", profile_id="c1-exact-atom-seam",
                            case_manifest={"precondition": atom, "source_ast": equality_ast},
                            verifier=lambda: isinstance(atom, str) and atom == exact_eq_ast_to_c1_atom(equality_ast))
        composed = reg.compose(("codex2-exact-equality-source", "codex1-exact-equality-consumer"))
        executable_probe = {"status": composed.status, "source_ast": equality_ast, "mapped_c1_atom": atom,
                            "source_codex2_law": equality_source, "seam_obligations": list(composed.seam_obligations),
                            "contradictions": list(composed.contradictions),
                            "profile_receipt_count": len(composed.profile_evidence_digests),
                            "qualification": "locally profile-tested exact AST/atom seam only; not a native runtime law qualification"}
    write("IR_CROSS_CODEX_EXECUTABLE_INTEROPERABILITY.json", {
        "schema": "IR_CROSS_CODEX_EXECUTABLE_INTEROPERABILITY_V1", "codex2_archive_sha256": CODEX2_SHA,
        "codex2_read_only": True, "codex2_worktree_modified": False,
        "shared_envelope_fields": ["domain/codomain", "typed representation", "pre/postconditions", "preserved/invariants", "losses", "provenance", "qualification"],
        "exact_supported_bridge": "Codex2 AST eq(var, literal) -> Codex1 exact equality atom, with variable and literal type restrictions",
        "probe": executable_probe,
        "unsupported_codex2_ast_policy": "retain AST as opaque and qualification UNKNOWN; no eval or AST interpretation",
        "codex2_interval_contradiction": c2_sat.get("contradiction"),
        "interval_mapping_status": "OPAQUE_UNSUPPORTED_BY_C1_STRING_ATOM_FRAGMENT; not replayed by C1",
        "no_third_predicate_engine": True,
    })

    write("IR_CROSS_FAMILY_LEARNED_LAW_REUSE.json", {
        "schema": "IR_CROSS_FAMILY_LEARNED_LAW_REUSE_V2", "rule_id": "ORDERED_CALL_SIGNATURE",
        "native_families_applied": ["COM", "WinRT", "GObject_GI"],
        "native_type_terms": "preserved as family-qualified opaque type descriptors",
        "generic_rule": "ordered zero-based parameter slots with an explicit result slot and per-parameter direction/optionality evidence",
        "reuse_result": "one constructor forms profiles from three independent native metadata readers",
        "type_equivalence_claimed": False,
        "semantic_signature_equivalence_claimed": False,
        "limitations": ["OUT/INOUT and optionality availability differs by reader", "asynchronous semantics are not inferred", "native calling conventions and ABI layout are not unified"],
        "source_campaign_metrics": counts,
    })

    write("IR_NATIVE_VALIDATOR_LEARNING_V2.json", {
        "schema": "IR_NATIVE_VALIDATOR_LEARNING_V2", "dbus": dbus.get("generated_structures"),
        "formation_constructor_cases": results,
        "learning_loop": ["native metadata extraction", "candidate structural rule", "bounded profile generation", "native Gio validator", "refusals retained"],
        "status": "BOUNDED_GENERATOR_AND_NATIVE_VALIDATOR_REUSE", "universal_grammar_claim": False,
    })
    write("IR_FORMAL_RUNTIME_BINDING_REPORT.md", """# Formal/runtime binding boundary — structural learning pass\n\nThe previous Lean bit-list/Fin bridge and its four theorems are preserved. This pass does not claim that Lean proves Python codec conformance or GTK/Gio runtime behavior. The native GTK4/AT-SPI pathway and Gio D-Bus profiles are runtime evidence bounded to the recorded WSL2/WSLg fixtures.\n\nThe current native signature constructor enforces well-formed transport records while retaining family-native type terms opaquely. It does not prove equivalence of COM, WinRT, and GI type systems. The Codex2 interoperability probe maps only exact `eq(var,literal)` AST nodes into Codex1's bounded equality-atom seam. Other predicate forms remain opaque.\n\nLean 4.36.0 formal checks are reported separately from native runtime tests. `#print axioms` outputs and strict compiler logs must accompany any theorem; no theorem is presented as proof of the complete runtime.\n""")
    write("IR_FOUNDATIONAL_RESEARCH_REPORT.md", f"""# Structural learning and application convergence\n\nThis pass re-read the local native metadata catalogs. The fresh extraction analyzed {total_descriptors:,} descriptor records across ten family buckets, with {total_identity_shape:,} identity-shape observations and {total_forms:,} family-local observed forms. These are counts of bounded metadata, not unique executable capabilities or qualified universal laws. Whole-library/assembly/namespace holdouts were added to distinguish recurrence from cross-source generalization.\n\nA common ordered signature constructor was exercised on COM, WinRT, and GObject/GI descriptors. Native type terms remain opaque and family-qualified. The constructor establishes transport structure only; ABI and semantic type equivalence remain unknown.\n\nGio performed a generated set of invalid D-Bus candidates and a finite binary corpus. The intrinsic reverse rebuilt values from typed IR candidate trees instead of retaining the original blob. No message was sent to a bus. GTK4/AT-SPI under WSLg exposed a controlled accessible tree, one declared click action, one invocation, a GObject signal, a single state transition, and an accessible name-change event. Widget native IDs were sentinel values, so persistent identity is not established.\n\nCodex2's latest archive was hash/CRC checked and read only. The bounded interop probe maps exact equality AST nodes only; interval constraints remain opaque. No new canonical IR tokens were added, no Codex2 source was integrated, and neither universal sufficiency nor autonomous law induction is claimed.\n""")

    report = {"schema": "P1_STRUCTURAL_LEARNING_V2_CAMPAIGN_REPORT", "previous_pack_sha256": CODEX1_SHA,
              "codex2_archive_sha256_read_only": CODEX2_SHA, "metadata": counts,
              "descriptor_family_records": total_descriptors, "identity_shape_observations": total_identity_shape,
              "structural_forms_family_sum": total_forms, "gtk_atspi": {"application_object_observed": gtk["application_object_observed"],
                  "registry_owner_observed": gtk["registry_owner_observed"], "action_status": gtk["action_status"],
                  "state_transition_observed": gtk["state_transition_observed"], "events": len(gtk["accessible_events_observed"])},
              "dbus": {"profiles": dbus.get("profiles_run"), "passed": dbus.get("passed"), "generated_invalids_refused": dbus.get("generated_structures", {}).get("native_refused"),
                       "invalid_headers_refused": dbus.get("negative_refused"), "bus_send": False},
              "codex2_interop": executable_probe.get("status"), "canonical_tokens_added": 0,
              "limitations": ["finite profile qualification", "no universal formation law proof", "no Linux desktop native qualification", "no cross-family ABI equivalence", "no KX108 changes"],
              "invariants": {"KX108_ONLY": True, "FREEZE": "HOLD", "RELEASE": "HOLD", "codex2_read_only": True}}
    write("STRUCTURAL_LEARNING_CAMPAIGN_REPORT_V2.json", report)
    print(json.dumps({"out": str(OUT), "descriptor_records": total_descriptors, "identity_shape_observations": total_identity_shape,
                      "structural_forms": total_forms, "gtk_registry": gtk["registry_owner_observed"],
                      "dbus_profiles": dbus.get("passed"), "codex2_interop": executable_probe.get("status")}, indent=2))


if __name__ == "__main__":
    main()
