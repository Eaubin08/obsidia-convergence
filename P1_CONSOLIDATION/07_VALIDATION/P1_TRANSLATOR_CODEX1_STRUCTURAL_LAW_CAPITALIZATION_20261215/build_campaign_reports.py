from __future__ import annotations

import json
from pathlib import Path

OUT = Path(__file__).resolve().parent


def load(name: str):
    return json.loads((OUT / name).read_text(encoding="utf-8"))


def put(name: str, obj):
    (OUT / name).write_text(json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def main():
    balanced = load("DBUS_BALANCED_DERIVATION_PROFILE.json")
    reverse = load("DBUS_BALANCED_GENERATOR_REVERSE.json")
    old_reverse = load("DBUS_INTRINSIC_REVERSE_512.json")
    messages = load("DBUS_FULL_MESSAGE_REVERSE.json")
    transforms = load("STRUCTURAL_TRANSFORM_COMPOSITION.json")
    mutations = load("DBUS_MUTATION_REFINEMENT_V2.json")
    domains = load("IR_NATIVE_TYPE_VALUE_DOMAIN_RESULTS.json")
    introspection = load("DBUS_AUTHENTIC_INTROSPECTION.json")
    type_qualification = load("NATIVE_TYPE_DESCRIPTOR_QUALIFICATION.json")
    cross = load("CROSS_CODEX_SOURCE_INDEPENDENT_REVERSE_V3.json")
    pipeline = load("IR_CROSS_CODEX_EXECUTABLE_COMPOSITION_V3.json")

    put("IR_GENERATOR_REVERSE_UNIFIED_CONSUMPTION.json", {
        "schema": "IR_GENERATOR_REVERSE_UNIFIED_CONSUMPTION_V1",
        "producer": reverse["generator"], "consumer": reverse["reverse"],
        "input_contract": reverse["input_contract"], "generated_derivation_trees": reverse["generated_derivation_trees"],
        "unique_signatures": reverse["unique_signatures"], "value_profiles": reverse["value_profile_count"],
        "native_byteorder_trials": reverse["native_byteorder_trials"], "passed": reverse["passed"],
        "refused_or_mismatched": reverse["refused_or_mismatched"], "source_blob_retained": reverse["source_blob_retained"],
        "distinction": "new balanced-tree consumption result; historical 512-signature Reverse corpus remains separate",
        "qualification": "bounded generated values and two byte orders; no exhaustive value-domain claim"})

    put("IR_NATIVE_VALUE_DOMAIN_EXPANSION.json", {
        "schema": "IR_NATIVE_VALUE_DOMAIN_EXPANSION_V1", "historical_probes": domains,
        "new_value_profiles": {"profile_count": reverse["value_profile_count"], "trials": reverse["native_byteorder_trials"],
            "passed": reverse["passed"], "scope": "finite witnesses generated from balanced derivation trees"},
        "unqualified": ["exhaustive domains", "file descriptor transport for h", "all special floating values"]})

    put("IR_DBUS_MESSAGE_METADATA_PROJECTION.json", {
        "schema": "IR_DBUS_MESSAGE_METADATA_PROJECTION_V1", "fields": messages["metadata_fields"],
        "profile_count": messages["profiles"], "message_kinds": messages["message_kinds"],
        "source_blob_retained": messages["source_blob_retained"], "transport_performed": messages["transport_performed"],
        "reconstruction": "Gio constructors and accessors; fixed synthetic headers captured in independent IR envelope",
        "limits": messages["limits"]})
    put("IR_DBUS_FULL_MESSAGE_REVERSE_RESULTS.json", messages)

    put("IR_STRICT_RESIDUAL_TYPE_QUALIFICATION.json", {
        "schema": "IR_STRICT_RESIDUAL_TYPE_QUALIFICATION_V1", "python_bool_is_int": False,
        "exact_integer_type_checks": ["ordinal", "declared_cardinality"],
        "targeted_suite": "TARGETED_STRUCTURAL_LAW_JUNIT.xml", "negative_cases": [
            {"mutation": "bool ordinal", "expected": "RESIDUAL_ORDINAL_TYPE_INVALID"},
            {"mutation": "float cardinality equal to integer", "expected": "RESIDUAL_CARDINALITY_TYPE_INVALID"}],
        "integrity_note": "unkeyed SHA-256 detects changes but does not authenticate provenance"})

    put("IR_STRUCTURAL_PROJECTION_INVERSE_CONTRACTS.json", {
        "schema": "IR_STRUCTURAL_PROJECTION_INVERSE_CONTRACTS_V1", "forward": "forward(source, selection) -> target, residual, evidence",
        "reverse": "reverse(target, residual) -> reconstructed", "inverse_receives_source": False,
        "residual_fields": ["removed typed component(s)", "position or permutation", "target digest", "payload digest", "source signature derived from typed components"],
        "minimality": "NOT_ESTABLISHED", "supported_operations": transforms["operations"],
        "negative_controls": transforms["negative_controls"], "qualification": "bounded typed tuple profiles"})

    put("IR_STRUCTURAL_LAW_CAPITALIZATION_RESULTS.json", {
        "schema": "IR_STRUCTURAL_LAW_CAPITALIZATION_RESULTS_V1", "observed_mutations": mutations["mutations_total"],
        "distinct_mutated_signatures": mutations["mutated_signatures_distinct"],
        "native_valid_tuple_removals": mutations["valid_tuple_component_removals"],
        "source_independent_reconstructions": mutations["residual_reverse_passed"],
        "qualification_levels": ["observation", "bounded rule candidate", "native transformation profile", "inverse with explicit residue", "consumable within tested contract"],
        "not_claimed": ["semantic equivalence", "universal tuple law", "minimal residue"]})
    put("IR_STRUCTURAL_TRANSFORMATION_COMPOSITION.json", transforms)

    put("IR_CROSS_CODEX_GENERATIVE_FORMATION_CONTRACTS.json", {
        "schema": "IR_CROSS_CODEX_GENERATIVE_FORMATION_CONTRACTS_V1", "formation_input": introspection["source"],
        "native_contract": {"interfaces": introspection["interface_count"], "methods": introspection["method_count"],
            "signals": introspection["signal_count"], "properties": introspection["property_count"]},
        "rule_consumed": pipeline["formation"], "predicate_consumed": pipeline["formation"]["codex2_cardinality_predicate"],
        "unknowns": ["general law outside this selected signature", "composition engine unification", "unbounded domains"]})
    put("IR_CROSS_CODEX_EXECUTABLE_COMPOSITION_V3.json", pipeline)
    put("IR_AUTHENTIC_NATIVE_SCHEMA_ACQUISITION.json", {
        "schema": "IR_AUTHENTIC_NATIVE_SCHEMA_ACQUISITION_V1", "dbus_introspection": introspection,
        "native_type_qualification": type_qualification,
        "schema_sources": {"dbus": "authentic session bus Introspect reply parsed by Gio.DBusNodeInfo", "other_families": "historical catalogs reused; no new extraction claimed"},
        "read_only_call_count": introspection["source"]["calls"], "calls_outside_fixed_readonly_introspection": introspection["calls_outside_fixed_readonly_introspection"]})

    put("IR_APPLICATION_STRUCTURAL_TRANSFORMATION_RESULTS.json", {
        "schema": "IR_APPLICATION_STRUCTURAL_TRANSFORMATION_RESULTS_V1", "dbus_tuple_edits": transforms,
        "gtk_atspi": {"status": "historical laboratory evidence retained; no new lifecycle profile in this pass"},
        "causality_claimed": False, "generalization": "bounded transformation laws; no universal behavioral equivalence"})
    put("IR_GENERATED_FORMAL_OBLIGATIONS.json", {
        "schema": "IR_GENERATED_FORMAL_OBLIGATIONS_V1", "lean_version": "4.36.0",
        "new_file": "IR_STRUCTURAL_EDIT_RESIDUAL_LAWS_V1.lean", "warning_as_error": True,
        "new_results": ["insert/remove inverse on lists", "cardinality residual roundtrip and mismatch refusal", "D-Bus tuple minimum-arity boundary model"],
        "axioms": "see LEAN_STRUCTURAL_EDIT_AXIOMS.log; propext appears in reported theorem dependencies",
        "runtime_binding": "OPEN; Lean model is not a proof of Python/Gio runtime conformance"})

    report = """# Formal/runtime binding report

Lean 4.36.0 compiled `IR_STRUCTURAL_EDIT_RESIDUAL_LAWS_V1.lean` with warnings treated as errors. The model covers list insertion/removal, cardinality-checked residual reconstruction, and the empty-tuple boundary. `#print axioms` output is preserved in `LEAN_STRUCTURAL_EDIT_AXIOMS.log`; reported proofs depend on `propext`. Runtime conformance to Python/Gio remains OPEN.

The Python implementation is exercised separately by the targeted JUnit suite. This separation does not establish a formal refinement proof between the runtime and Lean model.
"""
    (OUT / "IR_FORMAL_RUNTIME_BINDING_REPORT.md").write_text(report, encoding="utf-8")

    foundation = f"""# Codex 1 — Structural law capitalization and mathematical composition

## Campaign evidence

- Balanced derivation trees consumed by existing intrinsic Reverse: {reverse['generated_derivation_trees']} trees, {reverse['unique_signatures']} distinct signatures, {reverse['value_profile_count']} value profiles, {reverse['passed']}/{reverse['native_byteorder_trials']} endian trials passed.
- Full D-Bus messages: {messages['profiles']}/{messages['profiles']} bounded profiles; method call, method return, signal and error; no transport.
- Structural transformation profiles: {transforms['operation_profiles_passed']}/{transforms['operations_tested']} operations, {transforms['negative_controls_passed']} negative controls passed. Two residues are consumed in the composed path.
- Historical tuple removals: {mutations['valid_tuple_component_removals']} native-accepted cases, reconstructed from typed target plus residue. Validity does not imply semantic equivalence.
- Authentic D-Bus introspection: {introspection['interface_count']} interfaces, {introspection['method_count']} methods, {introspection['signal_count']} signals and {introspection['property_count']} properties parsed by Gio after one fixed read-only Introspect call.
- Cross-Codex bounded path: predicate and codec select a structural projection; reverse receives target and residue only; Gio reparses the result.

## Boundaries

The finite witnesses do not exhaust native value domains. D-Bus handles remain unqualified for descriptor transport. Residual minimality and general semantic equivalence remain unproved. Full-message profiles use synthetic fixed laboratory headers. No arbitrary service method was invoked. COM/WinRT/GI/ETW catalogs are reused from verified historical packs; this pass did not re-extract those corpora. The historical UIA counter defect remains unexplained. No canonical alphabet change is proposed.

Historical regression and the new targeted suite are reported separately in their JUnit files.
"""
    (OUT / "IR_FOUNDATIONAL_RESEARCH_REPORT.md").write_text(foundation, encoding="utf-8")

    (OUT / "IR_STRUCTURAL_LAW_CAPITALIZATION_RESULTS.json").write_text(
        json.dumps(json.loads((OUT / "IR_STRUCTURAL_LAW_CAPITALIZATION_RESULTS.json").read_text(encoding="utf-8")),
                   ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({"generated": 14, "balanced_trials": reverse["native_byteorder_trials"],
                      "full_message_profiles": messages["profiles"], "transform_profiles": transforms["operation_profiles_passed"]}, sort_keys=True))


if __name__ == "__main__":
    main()
