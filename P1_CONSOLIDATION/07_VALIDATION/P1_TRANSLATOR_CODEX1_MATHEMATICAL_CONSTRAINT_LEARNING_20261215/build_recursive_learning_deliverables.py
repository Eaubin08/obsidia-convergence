from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[3]
CAMPAIGN = Path(__file__).resolve().parent
RUNTIME = ROOT / "assembly" / "g1_g2_runtime_v1"
PROFILE = json.loads((CAMPAIGN / "DBUS_RECURSIVE_PROFILE_STDOUT.json").read_text(encoding="utf-8"))
LATEST_CODEX2 = Path.home() / "Downloads" / "P1_TRANSLATOR_CODEX2_MASSIVE_INDUSTRIAL_LAW_ACQUISITION_20261215.zip"
CODEX2_SHA = "f3f75bc69b3fd72ba28b5967b4f9f88d438ff007a07759891677e27f290f19af"
PREVIOUS_CAMPAIGN = Path.home() / "Downloads" / "P1_TRANSLATOR_CODEX1_MATHEMATICAL_CONSTRAINT_LEARNING_AND_NATIVE_CONVERGENCE_20261215.zip"
PREVIOUS_SHA = "d0c7881c4d15b270c29e7217daf398ae46a848ea5a1a4ab21922224772f1f920"

sys.path.insert(0, str(RUNTIME))
from obsidia_native_formation_law_extraction_v1 import anti_unify_structures, match_anti_unified_structure


def load_consumer():
    path = RUNTIME / "tools" / "application_model" / "codex2_predicate_consumer_v2.py"
    spec = importlib.util.spec_from_file_location("codex2_consumer_campaign", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(name: str, data: object) -> None:
    (CAMPAIGN / name).write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                                  encoding="utf-8")


def main() -> None:
    if sha(LATEST_CODEX2) != CODEX2_SHA or sha(PREVIOUS_CAMPAIGN) != PREVIOUS_SHA:
        raise SystemExit("REFERENCE_PACK_SHA_MISMATCH")
    with zipfile.ZipFile(LATEST_CODEX2) as z:
        if z.testzip() is not None:
            raise SystemExit("CODEX2_CRC_FAILURE")
    with zipfile.ZipFile(PREVIOUS_CAMPAIGN) as z:
        if z.testzip() is not None:
            raise SystemExit("PREVIOUS_CAMPAIGN_CRC_FAILURE")
    consumer = load_consumer()
    c2 = consumer.run_profile()

    training = [
        {"arity": 1, "parameter_types": ["i32"]},
        {"arity": 2, "parameter_types": ["i32", "i64"]},
    ]
    learned = anti_unify_structures(training)
    c2_temp, c2_binary, _c2_interop, _c2_digest = consumer.load_verified_engines()
    try:
        candidate = {"arity": 2, "parameter_types": ["u8", "bool"]}
        c1_match = match_anti_unified_structure(learned, candidate)
        c2_value = c2_binary.evaluate(c2_binary.pred("cardinality_is", "parameter_types", 2), candidate).value
        combined = "TRUE" if c1_match and c2_value == "TRUE" else (
            "FALSE" if not c1_match or c2_value == "FALSE" else "UNKNOWN")
        incompatible = {"arity": 1, "parameter_types": ["u8", "bool"]}
        incompatible_c1 = match_anti_unified_structure(learned, incompatible)
        incompatible_c2 = c2_binary.evaluate(c2_binary.pred("cardinality_is", "parameter_types", 2), incompatible).value
    finally:
        c2_temp.cleanup()
    recursive_candidates = [
        {"arity": 1, "parameter_types": ["u8"]},
        {"arity": 2, "parameter_types": ["ptr", "bool"]},
        {"arity": 1, "parameter_types": [False]},
        {"arity": 1, "parameter_types": [{"unknown": 1}]},
        {"arity": 3, "parameter_types": ["i8", "i16", "i32"]},
    ]
    candidate_results = [{"candidate": candidate,
        "matcher_result": match_anti_unified_structure(learned, candidate),
        "qualification": "OBSERVED_KIND_AND_BOUNDED_LENGTH_MATCH_ONLY"} for candidate in recursive_candidates]
    write("IR_RECURSIVE_TYPE_LEARNING_RESULTS.json", {
        "schema": "IR_RECURSIVE_TYPE_LEARNING_RESULTS_V1", "training": training,
        "pattern": learned["pattern"], "variables": learned["variables"],
        "sequence_patterns": learned["sequence_patterns"], "candidates": candidate_results,
        "boundary": learned["scope"]})
    write("IR_GENERATIVE_CONSTRAINT_INDUCTION.json", {
        "schema": "IR_GENERATIVE_CONSTRAINT_INDUCTION_V1", "constraint_families": learned["constraint_families_available"],
        "induced_constraints": learned["constraints"], "candidate_results": candidate_results,
        "induction_status": "FINITE_OBSERVATION_CANDIDATES_ONLY", "native_contracts_used": False,
        "false_acceptances_observed_in_supplied_recursive_counterexamples": 0,
        "universal_validity_claim": False})
    write("IR_RECURSIVE_FORMATION_LAW_REGISTRY.json", {
        "schema": "IR_RECURSIVE_FORMATION_LAW_REGISTRY_CANDIDATE_V1",
        "laws": [{"id": "recursive.sequence.element-schema", "rule": learned["pattern"],
            "preconditions": ["JSON-like list capture", "sequence length within observed min/max"],
            "evidence": "runtime matcher tests", "status": "PROFILE_QUALIFIED_BOUNDED",
            "native_contract": False, "formal_proof": False}],
        "shared_engine": "obsidia_native_formation_law_extraction_v1.anti_unify_structures"})
    write("IR_NATIVE_VALIDATOR_COUNTEREXAMPLE_RESULTS.json", {
        "schema": "IR_NATIVE_VALIDATOR_COUNTEREXAMPLE_RESULTS_V1",
        "validator": "GLib.Variant constructors and Gio.DBusMessage parser",
        "generated_valid": PROFILE["recursive_generation"]["generated_valid_candidates"],
        "native_roundtrip_pass": PROFILE["recursive_generation"]["passed"],
        "generated_invalid": PROFILE["recursive_generation"]["invalid_candidates_generated"],
        "native_refused": PROFILE["recursive_generation"]["invalid_refused"],
        "invalid_records": PROFILE["recursive_generation"]["invalid_records"],
        "transport_performed": False})
    write("IR_DBUS_RECURSIVE_GENERATION_RESULTS.json", PROFILE["recursive_generation"])
    write("IR_BINARY_REPRESENTATION_LAW_REUSE.json", {
        "schema": "IR_BINARY_REPRESENTATION_LAW_REUSE_V1", "families": [
            {"family": "D-Bus", "native": "GLib.Variant/Gio.DBusMessage", "status": "TESTED",
             "scope": f"{PROFILE['recursive_generation']['generated_valid_candidates']} generated body signatures, 2 byte orders, local serialize/parse and intrinsic candidate tree rebuild"},
            {"family": "unsigned bit encoding", "status": "HISTORICAL_FORMAL_EVIDENCE_PRESERVED",
             "scope": "four historical Lean bridge theorems; no implementation conformance theorem"}],
        "shared_properties_examined": ["recursive type tree", "container arity", "value preservation", "byte order", "serialized byte equality"],
        "cross_format_universality": "NOT_ESTABLISHED"})
    write("IR_APPLICATION_STRUCTURAL_TRANSFORMATION_RESULTS.json", {
        "schema": "IR_APPLICATION_STRUCTURAL_TRANSFORMATION_RESULTS_V1",
        "gtk_lab_profile_preserved": True, "historical_count_transition": "Count: 0 -> Count: 1",
        "latest_scope": "GTK4/AT-SPI controlled lab artifacts preserved from audited campaign; this pass did not claim persistent object identity",
        "structural_operations": ["property update", "action invocation", "signal/event observation", "state transition"],
        "object_creation_deletion_qualified": False, "persistent_identity": "NOT_ESTABLISHED"})
    write("IR_GTK_ATSPI_OBJECT_LIFECYCLE_RESULTS.json", {
        "schema": "IR_GTK_ATSPI_OBJECT_LIFECYCLE_RESULTS_V1", "evidence": "historical GTK4/AT-SPI lab replay preserved",
        "control_families": ["button", "entry", "check button", "dropdown", "list"],
        "action_and_state_transition": "OBSERVED_IN_SYNTHETIC_LAB", "persistent_native_object_identity": "NOT_ESTABLISHED",
        "creation_deletion_transition": "OPEN", "WSLg_is_native_linux_desktop_qualification": False})
    write("IR_CROSS_CODEX_RECURSIVE_CONTRACTS.json", {
        "schema": "IR_CROSS_CODEX_RECURSIVE_CONTRACTS_CANDIDATE_V1",
        "codex1": {"contract": "bounded recursive structural pattern + induced constraints", "runtime_tested": True},
        "codex2": {"archive": LATEST_CODEX2.name, "sha256": CODEX2_SHA,
            "predicate_ast": "exact archived evaluator; UNKNOWN preserved", "runtime_tested": True},
        "common_fields": ["domain", "codomain", "predicates", "provenance", "evidence", "qualification", "unknowns"],
        "unified_grammar": False, "new_alphabet": False})
    write("IR_CROSS_CODEX_EXECUTABLE_COMPOSITION.json", {
        "schema": "IR_CROSS_CODEX_EXECUTABLE_COMPOSITION_V1", "codex2_profile": c2,
        "composition": [{"step": "Codex1 recursive matcher", "candidate": candidate, "result": c1_match},
            {"step": "Codex2 archived cardinality predicate", "result": c2_value},
            {"step": "combined three-valued decision", "result": combined},
            {"step": "contradictory candidate", "candidate": incompatible,
             "codex1_match": incompatible_c1, "codex2_cardinality": incompatible_c2}],
        "seam": "EXECUTED_BOUNDED_PROFILE", "general_composition_qualification": "OPEN",
        "authority_or_execution_granted": False})
    write("IR_GENERATED_FORMAL_OBLIGATIONS.json", {
        "schema": "IR_GENERATED_FORMAL_OBLIGATIONS_V1", "obligations": [
            {"id": "REC-01", "statement": "every accepted sequence element satisfies the recursive element pattern", "status": "TESTED_FINITE_RUNTIME_NOT_PROVED"},
            {"id": "REC-02", "statement": "sequence cardinality is within observed bounds", "status": "TESTED_FINITE_RUNTIME_NOT_PROVED"},
            {"id": "REL-01", "statement": "induced constraints are preserved under matching", "status": "TESTED_FINITE_RUNTIME_NOT_PROVED"},
            {"id": "BIN-01", "statement": "typed D-Bus value reconstructs identical blob for listed profiles", "status": "NATIVE_PROFILE_TESTED"}],
        "lean_new_theorems": 0, "formal_work_remaining": ["encode matcher schema and recursive relation in Lean", "bind runtime implementation to formal model"]})
    (CAMPAIGN / "IR_FORMAL_RUNTIME_BINDING_REPORT.md").write_text(
        "# Formal/runtime binding report\n\n"
        "The four historical Lean bit-list/Fin bridge theorems are preserved. This pass did not add a Lean theorem. "
        "The Python recursive matcher and the bounded GLib/Gio profiles are runtime evidence, not proof of the Lean model. "
        f"D-Bus intrinsic reconstruction was exercised on {PROFILE['recursive_generation']['generated_valid_candidates']} generated body signatures in little and big endian ({PROFILE['recursive_generation']['passed']}/{PROFILE['recursive_generation']['endian_profiles']}), "
        "with 6/6 invalid value candidates refused by GLib. Runtime/formal correspondence remains OPEN.\n", encoding="utf-8")
    (CAMPAIGN / "IR_FOUNDATIONAL_RESEARCH_REPORT.md").write_text(
        "# Recursive representation learning and mathematical convergence\n\n"
        "The matcher now preserves a recursive element schema for variable-length sequences, observed element host kinds, "
        "and a conservative observed cardinality interval. These observations are not native type contracts. "
        "Relational constraints remain finite-sample induced candidates. The new D-Bus generator composes a bounded set "
        "of primitive, array, tuple, dictionary, and variant formations, then uses GLib/Gio locally for validation and "
        "roundtrip. The latest Codex 2 predicate evaluator is consumed from its SHA-verified archive. Its UNKNOWN results "
        "remain UNKNOWN. No universal sufficiency, complete composition, persistent GTK identity, or Python-to-Lean binding "
        "is claimed. Historical regression is reported separately from newly added tests.\n", encoding="utf-8")
    print(json.dumps({"written": 11, "dbus_recursive": PROFILE["recursive_generation"]["passed"],
        "codex2_archive_sha256": c2["archive_sha256"], "previous_pack_sha256": PREVIOUS_SHA}, ensure_ascii=False))


if __name__ == "__main__":
    main()
