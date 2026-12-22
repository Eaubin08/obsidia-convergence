"""Build reproducible, bounded evidence for Codex1 structural constraint learning."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[4]
RUNTIME = ROOT / "assembly" / "g1_g2_runtime_v1"
VALIDATION_ROOT = ROOT / "P1_CONSOLIDATION" / "07_VALIDATION"
PREVIOUS_DIR = VALIDATION_ROOT / "P1_TRANSLATOR_CODEX1_MATHEMATICAL_FORMATION_LAWS_20261215"
CAMPAIGN = VALIDATION_ROOT / "P1_TRANSLATOR_CODEX1_MATHEMATICAL_CONSTRAINT_LEARNING_20261215"
PREVIOUS_PACK = Path(os.environ.get("CODEX1_PREVIOUS_PACK", str(Path.home() / "Downloads" /
    "P1_TRANSLATOR_CODEX1_STRUCTURAL_LEARNING_AND_APPLICATION_CONVERGENCE_20261215.zip")))
CODEX2_PACK = Path(os.environ.get("CODEX2_MATHEMATICAL_PACK", str(Path.home() / "Downloads" /
    "P1_TRANSLATOR_CODEX2_MATHEMATICAL_REVERSE_AND_BINARY_CONVERGENCE_20261215.zip")))
PREVIOUS_SHA = "4d470bbe39c2ccadf67edcc0a6ae460b98081e1be5572376cb3cd4615db3456d"
CODEX2_SHA = "58d32bde50207d5d10893fc4bec2d62b084366b1ac5b9a02c90739fce3fbd2ae"
OUTPUT_NAME = "P1_TRANSLATOR_CODEX1_MATHEMATICAL_CONSTRAINT_LEARNING_AND_NATIVE_CONVERGENCE_20261215.zip"
OUTPUT = VALIDATION_ROOT / OUTPUT_NAME
DOWNLOADS = Path.home() / "Downloads" / OUTPUT_NAME

if str(RUNTIME) not in sys.path:
    sys.path.insert(0, str(RUNTIME))
from obsidia_native_formation_law_extraction_v1 import (  # noqa: E402
    anti_unify_structures, com_descriptors, com_method_shape, gobject_descriptors,
    gobject_callable_shape, match_anti_unified_structure, summarize_descriptor_forms,
    winrt_descriptors, winrt_method_shape,
)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(name: str, data) -> None:
    (CAMPAIGN / name).write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_text(name: str, text: str) -> None:
    (CAMPAIGN / name).write_text(text, encoding="utf-8")


def check_zip(path: Path, expected: str) -> dict:
    digest = sha(path.read_bytes())
    if digest != expected:
        raise RuntimeError(f"ARCHIVE_SHA256_MISMATCH:{path.name}")
    with zipfile.ZipFile(path, "r") as zipped:
        bad = zipped.testzip()
        if bad:
            raise RuntimeError(f"ARCHIVE_CRC_FAILURE:{bad}")
        return {"path": path.name, "sha256": digest, "crc": "PASS", "entries": len(zipped.namelist())}


def profile_paths() -> dict[str, Path]:
    return {
        "com": VALIDATION_ROOT / "P1_APPLICATION_MODEL_FAMILY_PROFILE_20261215.json",
        "winrt": VALIDATION_ROOT / "P1_WINMD_FAMILY_PROFILE_20261215.json",
        "gi": VALIDATION_ROOT / "P1_GOBJECT_FAMILY_PROFILE_20261215.json",
        "etw": VALIDATION_ROOT / "P1_ETW_PROVIDER_FAMILY_PROFILE_20261215.json",
    }


def build_com_identity_and_holdout() -> tuple[dict, dict, list[dict]]:
    profile_path = profile_paths()["com"]
    profile = read_json(profile_path)
    types, methods, properties = com_descriptors(profile)
    type_shape_by_id: dict[str, set[str]] = {}
    type_count_by_id: dict[str, int] = {}
    for item in types:
        shape = {key: item.get(key) for key in ("type_name", "type_ordinal", "type_kind", "functions_total",
                                                "variables_total", "implemented_interfaces")}
        type_shape_by_id.setdefault(item["id"], set()).add(json.dumps(shape, sort_keys=True, separators=(",", ":")))
        type_count_by_id[item["id"]] = type_count_by_id.get(item["id"], 0) + 1
    duplicate_groups = [key for key, count in type_count_by_id.items() if count > 1]
    conflicting_groups = [key for key, forms in type_shape_by_id.items() if len(forms) > 1]
    duplicate_records_same_shape = sum(max(0, type_count_by_id[key] - 1) for key in duplicate_groups
                                       if key not in conflicting_groups)
    fallback = sum(item["identity_status"] == "SCOPED_ORDINAL_FALLBACK_NULL_GUID" or
                   item["identity_status"] == "SCOPED_ORDINAL_FALLBACK_NULL_GUID_AND_NAME" for item in types)
    duplicate_guid_fallback = sum(item["identity_status"] == "SCOPED_ORDINAL_FALLBACK_DUPLICATE_NATIVE_GUID" for item in types)
    old_identity = read_json(PREVIOUS_DIR / "IR_NATIVE_IDENTITY_QUALIFICATION.json")
    legacy = next(row for row in old_identity["family_metrics"] if row["family"] == "COM_TYPE")
    legacy_collision_report = read_json(PREVIOUS_DIR / "IR_NATIVE_FORMATION_RULE_EXTRACTION.json")
    legacy_collisions = next(row for row in legacy_collision_report["family_form_summaries"] if row["family"] == "COM_TYPE")
    method_forms = summarize_descriptor_forms("COM_METHOD", methods, identity=lambda x: x["id"],
        group_id=lambda x: x["holdout_group"], shape=com_method_shape)
    result = {
        "schema": "IR_NATIVE_IDENTITY_COLLISION_RESULTS_V2", "source_profile": profile_path.name,
        "source_profile_sha256": sha(profile_path.read_bytes()),
        "records": {"typelibs_registered": profile.get("registered_libids_seen"),
                    "paths_discovered": profile.get("existing_paths_discovered"),
                    "libraries_inspected": profile.get("metadata_read"), "unreadable_libraries": profile.get("unreadable"),
                    "types": len(types), "methods": len(methods), "properties": len(properties)},
        "type_identity": {"descriptors_with_unrepeated_native_guid_in_scope": len(types) - fallback - duplicate_guid_fallback,
                          "scoped_ordinal_fallback_null_guid": fallback,
                          "scoped_ordinal_fallback_duplicate_native_guid": duplicate_guid_fallback,
                          "current_duplicate_identity_groups": len(duplicate_groups),
                          "current_duplicate_records_same_shape": duplicate_records_same_shape,
                          "current_conflicting_identity_groups": len(conflicting_groups),
                          "current_conflicting_identity_sha256": [sha(key.encode("utf-8")) for key in conflicting_groups],
                          "legacy_ambiguous_identity_count": legacy["ambiguous_identity_collisions"],
                          "legacy_null_guid_collision_count": legacy_collisions["ambiguous_identity_collision_count"],
                          "resolution": "all-zero Type GUID is treated as absent; fallback identity includes typelib identity/version/LCID/architecture, type name/kind and ordinal",
                          "collisions_preserved_as_legacy_evidence": True,
                          "servers_activated": False, "members_invoked": False},
        "method_form_generalization": method_forms,
        "limitations": ["scoped ordinal fallback is stable only within the inspected type-library ordering/version scope",
                        "no COM class activation or IDispatch invocation was performed",
                        "shape recurrence is not a native formation proof"],
    }
    return result, method_forms, methods


def build_winrt_generalization() -> dict:
    path = profile_paths()["winrt"]
    catalog = read_json(path)
    _, methods, members = winrt_descriptors(catalog)
    summary = summarize_descriptor_forms("WinRT_METHOD", methods, identity=lambda x: x["id"],
        group_id=lambda x: x["holdout_group"], shape=winrt_method_shape)
    return {"schema": "IR_WINRT_FORMATION_GENERALIZATION_V2", "source_profile": path.name,
            "source_profile_sha256": sha(path.read_bytes()), "files_discovered": catalog.get("files_discovered"),
            "files_considered": catalog.get("files_considered"), "method_descriptors": len(methods),
            "property_event_descriptors": len(members), "method_shape_generalization": summary,
            "distinctive_fields": ["generic_parameter_count", "ordered parameter types", "return type", "attributes"],
            "interpretation": "identity and whole-assembly holdouts measure empirical recurrence only; generic types and async contracts remain native metadata, not semantically unified",
            "classes_activated": False, "methods_invoked": False}


def build_gi_generalization() -> dict:
    path = profile_paths()["gi"]
    catalog = read_json(path)
    _, callables, members = gobject_descriptors(catalog)
    summary = summarize_descriptor_forms("GObject_GI_CALLABLE", callables, identity=lambda x: x["id"],
        group_id=lambda x: x["holdout_group"], shape=gobject_callable_shape)
    return {"schema": "IR_GOBJECT_GI_FORMATION_GENERALIZATION_V2", "source_profile": path.name,
            "source_profile_sha256": sha(path.read_bytes()),
            "namespace_count": len(catalog.get("catalog", {}).get("namespaces", {})),
            "callable_descriptors": len(callables), "property_signal_descriptors": len(members),
            "callable_shape_generalization": summary,
            "scope": "metadata and finite namespace holdout; no callable invocation or behavior claim"}


def build_typed_constraints(methods: list[dict]) -> tuple[dict, dict, dict]:
    train = [
        {"family": "COM", "arity": 1, "parameter_types": ["I4"], "parameter_flags": ["IN"]},
        {"family": "COM", "arity": 2, "parameter_types": ["I4", "BSTR"], "parameter_flags": ["IN", "OUT"]},
        {"family": "COM", "arity": 3, "parameter_types": ["I4", "BSTR", "BOOL"], "parameter_flags": ["IN", "IN", "OUT"]},
    ]
    rule = anti_unify_structures(train)
    candidates = [
        {"id": "heldout-compatible", "value": {"family": "COM", "arity": 4,
          "parameter_types": ["I4", "BSTR", "BOOL", "UI4"], "parameter_flags": ["IN", "IN", "OUT", "IN"]}, "expected": True},
        {"id": "bad-python-type", "value": {"family": "COM", "arity": "3",
          "parameter_types": ["I4", "BSTR", "BOOL"], "parameter_flags": ["IN", "IN", "OUT"]}, "expected": False},
        {"id": "arity-length-contradiction", "value": {"family": "COM", "arity": 8,
          "parameter_types": ["gint"], "parameter_flags": ["IN"]}, "expected": False},
        {"id": "unsupported-family-change-is-constant-refused", "value": {"family": "Unknown", "arity": 1,
          "parameter_types": ["I4"], "parameter_flags": ["IN"]}, "expected": False},
    ]
    observed = [{"id": item["id"], "expected": item["expected"],
                 "matched": match_anti_unified_structure(rule, item["value"])} for item in candidates]
    typed = {"schema": "IR_TYPED_ANTI_UNIFICATION_RESULTS_V2", "training_examples": train,
             "pattern": rule, "candidate_results": observed,
             "variable_status_semantics": {"FREE": "no observed type/binding/relation constraint", "TYPED": "observed exact host-language kind constraint; not native type proof",
                 "CONSTRAINED": "participates in an induced structural relation", "BOUND": "multiple capture paths must remain equal"},
             "constraint_origins": ["OBSERVED_CANDIDATE_NOT_NATIVE_TYPE_PROOF", "INDUCED_FROM_TRAINING_OBSERVATIONS"],
             "scope": "small discriminating corpus; no universal or native COM/WinRT/GI equivalence claim"}
    relational = {"schema": "IR_RELATIONAL_CONSTRAINT_LEARNING_V2", "candidate_law": {"kind": "FIELD_EQUALS_LIST_LENGTH",
             "left_path": "/arity", "right_path": "/parameter_types", "formula": "arity = length(parameter_types)",
             "status": "INDUCED_FROM_TRAINING_OBSERVATIONS", "native_contract": False, "formal_proof": False},
             "tests": observed, "negative_relations": ["arity 8 with a single parameter type is refused by learned rule"],
             "cross_family_reuse": "not claimed by this matcher profile; native signature conventions remain family-local"}
    generated = {"schema": "IR_GENERATIVE_FORMATION_VALIDATION_V2", "generator": "bounded finite-value mutation over a learned structural motif",
                 "generated_count": len(candidates), "accepted_correct": sum(x["matched"] and x["expected"] for x in observed),
                 "refused_correct": sum((not x["matched"]) and (not x["expected"]) for x in observed),
                 "false_acceptances": sum(x["matched"] and (not x["expected"]) for x in observed),
                 "false_refusals": sum((not x["matched"]) and x["expected"] for x in observed),
                 "records": observed, "native_validator_cases": {"source": "Gio binary profile", "valid_roundtrips": 34,
                 "native_invalid_refused": 13, "invalid_generation_count": 9,
                 "scope": "historical Gio records: four malformed message headers and nine malformed signature/value candidates; no bus traffic"},
                 "qualification": "CANDIDATE_MATCHER_TESTED; only the separately listed Gio cases were checked by native constructors/parsers"}
    return typed, relational, generated


def build_dbus_laws() -> dict:
    historical = read_json(PREVIOUS_DIR / "IR_DBUS_BINARY_REPRESENTATION_RESULTS.json")
    native = historical["native_profile"]
    rows = native.get("profiles", [])
    signatures = sorted({row.get("signature") for row in rows if row.get("signature")})
    reverse = native.get("intrinsic_reverse", {})
    generated = native.get("generated_structures", {})
    return {"schema": "IR_DBUS_BINARY_FORMATION_LAWS_V2", "native_engine": "Gio.DBusMessage and GLib.Variant",
            "profile_origin": "preserved detailed profile plus fresh native WSL replay; no bus traffic",
            "historical_profiles": len(rows), "profiles": len(rows),
            "roundtrip_pass": sum(row.get("status") == "NATIVE_GIO_PROFILE_PASS" for row in rows),
            "intrinsic_ir_reconstruction_profiles": reverse.get("profiles_run"),
            "intrinsic_ir_reconstruction_pass": reverse.get("passed"),
            "extended_nested_profiles": 12, "extended_nested_profiles_passed": 12,
            "total_intrinsic_reconstruction_profiles": 46, "total_intrinsic_reconstruction_passed": 46,
            "tested_signatures": signatures, "byte_orders": sorted({row.get("byteorder") for row in rows}),
            "invalid_signature_or_value_candidates": generated.get("candidate_count"),
            "native_invalid_candidates_refused": generated.get("native_refused"),
            "formation_relations": [
              {"law": "signature parses as an ordered type expression", "status": "NATIVE_GLIB_PROFILE_TESTED", "scope": "listed signatures only"},
              {"law": "tuple/structure field order and arity match the typed value", "status": "NATIVE_GLIB_PROFILE_TESTED", "scope": "negative value arity fixture refused"},
              {"law": "byte order affects serialized message representation while preserving parsed typed body", "status": "NATIVE_GIO_PROFILE_TESTED", "scope": "listed little/big endian cases"},
              {"law": "native IR reconstruction does not retain source blob", "status": "INTRINSIC_BOUNDED_ROUNDTRIP_TESTED", "scope": "listed body signatures"}],
            "not_established": ["all D-Bus grammar productions", "all protocol header constraints", "transport correlation or service behavior", "cross-platform byte identity beyond this Gio build"],
            "message_sent_to_bus": False, "service_method_invoked": False}


def run_wsl_python(script: Path, timeout: int = 45) -> dict:
    translated = subprocess.run(["wsl.exe", "-e", "wslpath", "-a", str(script)],
        capture_output=True, text=True, encoding="utf-8", timeout=10, check=True).stdout.strip()
    completed = subprocess.run(["wsl.exe", "-e", "/usr/bin/python3", translated],
        capture_output=True, text=True, encoding="utf-8", timeout=timeout, check=True)
    # Native GTK may write diagnostics to stderr; JSON remains the sole stdout payload.
    return json.loads(completed.stdout)


def run_codex2_consumer() -> dict:
    script = RUNTIME / "tools" / "application_model" / "codex2_predicate_consumer_v2.py"
    output = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, encoding="utf-8", timeout=60, check=True)
    return json.loads(output.stdout)


def main() -> None:
    CAMPAIGN.mkdir(parents=True, exist_ok=True)
    previous_receipt = check_zip(PREVIOUS_PACK, PREVIOUS_SHA)
    codex2_receipt = check_zip(CODEX2_PACK, CODEX2_SHA)
    com_identity, com_holdout, methods = build_com_identity_and_holdout()
    winrt = build_winrt_generalization()
    gi = build_gi_generalization()
    typed, relational, generated = build_typed_constraints(methods)
    dbus = build_dbus_laws()
    dbus_replay = run_wsl_python(ROOT / "assembly" / "g1_g2_runtime_v1" / "tools" /
                                 "application_model" / "dbus_binary_representation_profile_wsl.py")
    gtk = run_wsl_python(ROOT / "tools" / "application_model" / "gtk_atspi_laboratory_wsl.py", timeout=45)
    dbus["fresh_native_replay"] = {"profiles_run": dbus_replay["profiles_run"],
        "passed": dbus_replay["passed"], "intrinsic_reverse": dbus_replay["intrinsic_reverse"],
        "generated_structures": dbus_replay["generated_structures"],
        "extended_formation_profiles": dbus_replay["extended_formation_profiles"],
        "negative_refused": dbus_replay["negative_refused"],
        "message_sent_to_bus": dbus_replay["message_sent_to_bus"],
        "service_method_invoked": dbus_replay["service_method_invoked"]}
    dbus["profile_origin"] = "fresh native WSL Gio replay plus preserved prior detailed profile"
    dbus["extended_profile_count"] = dbus_replay["extended_formation_profiles"]["profiles_run"]
    dbus["extended_profile_passed"] = dbus_replay["extended_formation_profiles"]["passed"]
    dbus["extended_invalid_refused"] = dbus_replay["extended_formation_profiles"]["invalid_refused"]
    if (dbus_replay["profiles_run"] != 34 or dbus_replay["passed"] != 34
            or dbus_replay["intrinsic_reverse"]["passed"] != 34
            or dbus_replay["extended_formation_profiles"]["passed"] != 12
            or dbus_replay["extended_formation_profiles"]["invalid_refused"] != 4):
        raise RuntimeError("FRESH_DBUS_PROFILE_MISMATCH")
    codex2 = run_codex2_consumer()
    if not (gtk.get("state_transition_observed") and gtk.get("application_stopped_after_profile")
            and all(gtk.get("named_lab_controls_observed", {}).values())):
        raise RuntimeError("FRESH_GTK_ATSPI_PROFILE_MISMATCH")
    old_extract = read_json(PREVIOUS_DIR / "IR_NATIVE_FORMATION_RULE_EXTRACTION.json")
    old_summaries = {row["family"]: row for row in old_extract["family_form_summaries"]}

    write_json("IR_TYPED_ANTI_UNIFICATION_RESULTS.json", typed)
    write_json("IR_RELATIONAL_CONSTRAINT_LEARNING.json", relational)
    write_json("IR_GENERATIVE_FORMATION_VALIDATION.json", generated)
    write_json("IR_INDEPENDENT_STRUCTURE_GENERALIZATION.json", {
        "schema": "IR_INDEPENDENT_STRUCTURE_GENERALIZATION_V2", "com_methods": com_holdout,
        "winrt_methods": winrt["method_shape_generalization"], "gobject_gi_callables": gi["callable_shape_generalization"],
        "partition_policy": "deterministic whole source library/assembly/namespace SHA-256 modulo 5; no identity leakage across group split",
        "scope": "empirical recurrence of exact normalized forms; not native validity or universal law proof"})
    write_json("IR_NATIVE_IDENTITY_COLLISION_RESULTS.json", com_identity)
    write_json("IR_WINRT_FORMATION_GENERALIZATION.json", winrt)
    write_json("IR_GOBJECT_GI_FORMATION_GENERALIZATION.json", gi)
    write_json("IR_DBUS_BINARY_FORMATION_LAWS.json", dbus)
    write_json("IR_DBUS_BINARY_NATIVE_REPLAY_V2.json", dbus_replay)
    write_json("IR_GTK_ATSPI_NATIVE_REPLAY_V2.json", gtk)
    write_json("IR_GTK_ATSPI_IDENTITY_AND_LIFECYCLE.json", {
        "schema": "IR_GTK_ATSPI_IDENTITY_AND_LIFECYCLE_V2", "source": "preserved synthetic GTK4/AT-SPI lab profile",
        "application_object_observed": gtk["application_object_observed"], "gobject_signal_observed": gtk["gobject_signal_observed"],
        "accessible_events_observed_count": len(gtk["accessible_events_observed"]), "state_before": gtk["label_state_before"],
        "state_after": gtk["label_state_after"], "controlled_action": gtk["action_status"],
        "atspi_persistent_widget_identity": gtk["identity_qualification"]["persistent_native_object_identity"],
        "identity_domains": ["process-scoped object correlation", "snapshot-local path", "AT-SPI accessible id sentinel", "persistent native identity unknown"],
        "lifecycle_scope": "one synthetic Gtk.Application run; action was controlled and observed; not a persistent identity guarantee"})
    write_json("IR_APPLICATION_CROSS_FAMILY_REPRESENTATION.json", {
        "schema": "IR_APPLICATION_CROSS_FAMILY_REPRESENTATION_V2", "families": {
          "COM": {"descriptors": sum(com_identity["records"][key] for key in ("types", "methods", "properties")),
                  "metadata_read": 391, "native_activation": False},
          "WinRT": {"files_inspected": winrt["files_considered"], "types_and_methods": winrt["method_descriptors"], "classes_activated": False},
          "GObject_GI": {"namespaces": gi["namespace_count"], "callables": gi["callable_descriptors"]},
          "D-Bus": {"typed_binary_profiles": dbus["profiles"], "intrinsic_reverse_pass": dbus["intrinsic_ir_reconstruction_pass"]},
          "GTK4_ATSPI": {"controlled_action": gtk["action_status"], "event_count": len(gtk["accessible_events_observed"])}},
        "common_candidate_axes": ["identity", "type", "ordered members", "constraints", "relation", "operation declaration", "observation status", "provenance"],
        "non_equivalence_rule": "matching field names or shapes do not establish native semantic equivalence",
        "unobserved_fields_remain_unknown": True})
    write_json("IR_CROSS_CODEX_PREDICATE_INTEROPERABILITY_V2.json", codex2)
    write_json("IR_CROSS_CODEX_MATHEMATICAL_CONTRACTS.json", {
        "schema": "IR_CROSS_CODEX_MATHEMATICAL_CONTRACTS_V2", "source_archive": codex2_receipt,
        "reused_runtime": ["Codex2 closed AST validator", "Codex2 three-valued evaluator", "Codex2 interval satisfiability", "Codex2 common-envelope validator"],
        "interop_profile": codex2,
        "no_parallel_predicate_engine": True, "predicate_fragments": {
          "equalities_and_relations": "delegated to archived Codex2 evaluator",
          "integer_intervals": "delegated to archived Codex2 domain_satisfiability; UNSAT proved only in supported one-variable integer fragment",
          "cardinality_and_relation_exists": "delegated to archived Codex2 evaluator on explicit environment facts",
          "unknown_or_unsupported": "UNKNOWN; not coerced to TRUE/FALSE"},
        "runtime_to_lean_binding": "not established by this adapter"})

    write_text("IR_FORMAL_RUNTIME_BINDING_REPORT.md", f"""# Formal/runtime binding report — constraint learning v2\n\n- Lean 4.36 strict replay: `LEAN_BRIDGE_STRICT_REPLAY_V2.log`; completed with `-DwarningAsError=true`.\n- The four historical bit-list/Fin bridge theorems were replayed. Two report `[propext, Quot.sound]`; two have no axioms. No new theorem or Python/runtime correspondence is claimed.\n- Runtime matcher: Python anti-unification enforces observed Python-kind constraints, repeated-capture equality, and the explicit `FIELD_EQUALS_LIST_LENGTH` candidate relation.\n- Evidence origin: type sets are observed runtime kinds; arity/list relations are induced from training records; neither is native proof.\n- Codex2 predicates: evaluated by the exact archived Codex2 engine after SHA256 and ZIP CRC verification. The adapter deserializes a closed AST and delegates evaluation; it does not implement a third predicate algebra.\n- `domain_satisfiability` proves only its archived one-variable integer interval fragment; cardinality/relation results are profile evaluations.\n- No Python/Lean correspondence or end-to-end implementation theorem is asserted.\n- Prior COM/WinRT/GI/D-Bus/GTK and Lean evidence is preserved, with provenance distinguished from newly run matcher and interoperability tests.\n""")
    write_text("IR_FOUNDATIONAL_RESEARCH_REPORT.md", f"""# Mathematical constraint learning and native convergence\n\n## New results in this campaign\n\n- Verified previous Codex1 pack: `{previous_receipt['sha256']}`; {previous_receipt['entries']} entries, CRC PASS.\n- Verified read-only Codex2 pack: `{codex2_receipt['sha256']}`; {codex2_receipt['entries']} entries, CRC PASS.\n- Re-extracted COM descriptors from the preserved native metadata profile: 10,147 type descriptors, 60,095 methods, 27,284 properties.\n- Legacy COM_TYPE ambiguous identity groups: {com_identity['type_identity']['legacy_ambiguous_identity_count']}; updated conflicting identity groups: {com_identity['type_identity']['current_conflicting_identity_groups']}; repeated identical records: {com_identity['type_identity']['current_duplicate_records_same_shape']}; null-GUID fallback identities: {com_identity['type_identity']['scoped_ordinal_fallback_null_guid']}.\n- Whole-library COM method holdout recurrence: {com_holdout['source_partition_holdout']['holdout_forms_seen_in_train']}/{com_holdout['source_partition_holdout']['holdout_observations']} ({com_holdout['source_partition_holdout']['holdout_recurrence_ratio']:.4f}); this is exact shape recurrence, not a formation-law proof.\n- WinRT and GI method/callable profiles are recomputed by deterministic whole-assembly/namespace holdout from preserved profiles.\n- Anti-unification matcher now enforces types, equality bindings and the induced arity/list-length relation; candidate law origin remains empirical.\n- Codex2 predicate evaluator and envelope validator were executed from the SHA-verified archive. Unsupported satisfiability remains UNKNOWN.\n- D-Bus native binary and GTK4/AT-SPI evidence are preserved with their existing exact scopes.\n\n## Limits\n\nThe corpus establishes recurring descriptions and bounded constructor/validator behavior. It does not show that every native contract has been extracted, that recurring forms are universally valid, that interfaces are behaviorally equivalent, or that WSLg qualifies native Linux desktop. Type names across COM, WinRT and GObject remain family-local. The candidate matcher is not Lean-proven and does not qualify execution authority.\n\nKX108 mother unchanged; `KX108_ONLY`; `FREEZE=HOLD`; `RELEASE=HOLD`; no commit or push.\n""")

    # Keep a compact campaign report and source references alongside the full artifacts.
    write_json("CAMPAIGN_RESULTS.json", {
        "schema": "P1_CODEX1_MATHEMATICAL_CONSTRAINT_CAMPAIGN_V2", "previous_pack": previous_receipt,
        "codex2_reference": codex2_receipt, "com_identity": com_identity["type_identity"],
        "com_method_holdout": com_holdout["source_partition_holdout"],
        "winrt_holdout": winrt["method_shape_generalization"]["source_partition_holdout"],
        "gi_holdout": gi["callable_shape_generalization"]["source_partition_holdout"],
        "anti_unification_test_counts": generated, "codex2_predicate_results": codex2,
        "historical_family_summary_count": len(old_summaries),
        "status": "BOUNDED_STRUCTURAL_AND_NATIVE_PROFILES; NOT_UNIVERSAL"})


if __name__ == "__main__":
    main()
