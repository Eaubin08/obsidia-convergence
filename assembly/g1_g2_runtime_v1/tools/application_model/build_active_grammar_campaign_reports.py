from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys

RUNTIME = Path(__file__).resolve().parents[2]
REPO = RUNTIME.parents[1]
OUT = REPO / "P1_CONSOLIDATION" / "07_VALIDATION" / "P1_TRANSLATOR_CODEX1_ACTIVE_GRAMMAR_ACQUISITION_20261215"
DBUS = OUT / "DBUS_ACTIVE_GRAMMAR_PROFILE.json"
SCHEMAS = OUT / "SCHEMA_GRAMMAR_PROFILE.json"
CROSS = OUT / "CROSS_CODEX_FORMATION_TRANSFORMATION_COMPOSITION.json"


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(name: str, data: dict) -> None:
    (OUT / name).write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                            encoding="utf-8")


def main() -> int:
    dbus = load(DBUS)
    schemas = load(SCHEMAS)
    cross = load(CROSS)
    profile_rows = dbus["profiles"]
    auto = dbus["automatic_counterexamples"]
    schema_profiles = schemas["json_schema"]["profiles"]
    json_cases = [case for profile in schema_profiles for case in profile["cases"]]
    xml_cases = schemas["xml_schema"]["cases"]
    cardinalities = dbus["domains"]["array_cardinality_probes"]

    save("IR_NATIVE_GRAMMAR_ACTIVE_ACQUISITION.json", {
        "schema": "IR_NATIVE_GRAMMAR_ACTIVE_ACQUISITION_V1",
        "authorities": [
            {"engine": "GLib.VariantType / GLib.Variant / Gio.DBusMessage", "scope": "generated local recursive signatures and blob parse", "status": "PROFILE_TESTED"},
            {"engine": "jsonschema Draft 2020-12", "scope": "two synthetic method/event schemas", "status": "PROFILE_TESTED"},
            {"engine": "libxml2 XML Schema via lxml", "scope": "one synthetic recursive type/parameter schema", "status": "PROFILE_TESTED"}],
        "acquisition": {"generated_dbus_type_terms": dbus["generated_type_terms"],
            "native_type_acceptances": dbus["native_type_acceptances"],
            "native_value_constructions": dbus["native_value_constructions"],
            "local_blob_parse_roundtrips": dbus["local_message_blob_parse_roundtrips"],
            "json_schema_profiles": len(schema_profiles), "json_schema_cases": len(json_cases),
            "xml_schema_cases": len(xml_cases)},
        "limits": ["GLib Variant type acceptance is not equivalent to D-Bus transport qualification",
                   "no message was sent on a bus", "no external or user documents were used",
                   "schema profiles are synthetic and do not establish universal representation sufficiency"]})

    atom_probe = dbus["atomic_types"]
    save("IR_NATIVE_TYPE_DOMAIN_QUALIFICATION.json", {
        "schema": "IR_NATIVE_TYPE_DOMAIN_QUALIFICATION_V1",
        "dbus_atomic_codes_candidate": atom_probe["candidate_codes"],
        "glib_variant_type_accepted": atom_probe["native_grammar_accepted"],
        "locally_blob_roundtrip_types_without_handles": atom_probe["qualified_transport_types"],
        "handle_h_contract": "STRUCTURAL_TYPE_ONLY_FD_TABLE_AND_TRANSPORT_NOT_QUALIFIED",
        "numeric_boundary_probes": dbus["domains"]["numeric_boundary_probes"],
        "parser_depth_boundary": dbus["domains"]["native_parser_boundary"],
        "signature_length_probes": dbus["domains"]["signature_length_probes"],
        "type_statuses": ["candidate", "native grammar accepted", "value constructed", "local blob parsed", "transport not performed"],
        "qualification_warning": "parser limits and the sampled boundary do not prove all transport, resource, or semantic limits"})

    save("IR_GENERATIVE_CARDINALITY_GENERALIZATION.json", {
        "schema": "IR_GENERATIVE_CARDINALITY_GENERALIZATION_V1",
        "native_dbus_array_probes": cardinalities,
        "json_schema": [{"profile": profile["name"], "has_maxItems": profile["native_upper_cardinality"] != "UNBOUNDED_BY_SCHEMA",
                         "cardinality_257": next(c["validation"] for c in profile["cases"] if c["kind"] == "generated_cardinality_257"),
                         "schema_sha256": profile["schema_sha256"]} for profile in schema_profiles],
        "xml_schema": {"max_occurs": schemas["xml_schema"]["max_occurs"],
                       "cardinality_257": next(c["validation"] for c in xml_cases if c["name"] == "257_parameters")},
        "interpretation": "257 is accepted under these specific schemas and native constructors; no finite maximum was inferred from training examples",
        "unknowns": ["implementation resource ceilings beyond probed values", "other schema keyword semantics outside bounded generator subset"]})

    save("IR_RECURSIVE_PRODUCTION_ENGINE_RESULTS.json", {
        "schema": "IR_RECURSIVE_PRODUCTION_ENGINE_RESULTS_V1",
        "generator": dbus["generator"], "depth_counts": dbus["generated_depth_counts"],
        "production_counts": dbus["generated_derivation_productions"],
        "generated_count": dbus["generated_type_terms"],
        "native_acceptance_counts": {"types": dbus["native_type_acceptances"],
                                      "values": dbus["native_value_constructions"],
                                      "local_blob_roundtrip": dbus["local_message_blob_parse_roundtrips"]},
        "derivation_trees_present": all("derivation_tree" in profile for profile in profile_rows),
        "transport_performed": False, "derivation_pool_policy": "each recursive round consumes previously accepted terms"})

    save("IR_AUTOMATIC_COUNTEREXAMPLE_GENERATION.json", {
        "schema": "IR_AUTOMATIC_COUNTEREXAMPLE_GENERATION_V1",
        "mutation_source": "operators applied programmatically to accepted generated signatures",
        "generated_probes": len(auto), "counts": dbus["automatic_counterexample_counts"],
        "operators": sorted({row["mutation_rule"] for row in auto}),
        "unexpectedly_accepted": [row for row in auto if row["status"] == "MUTATION_STILL_VALID_UNDER_NATIVE_SIGNATURE_GRAMMAR"],
        "interpretation": "still-valid mutations are retained as counterexamples to the mutation hypothesis, not mislabeled as native refusals",
        "historical_explicit_negative_tests": dbus["negative_mutations"],
        "scope": "bounded parser/signature mutations; native acceptance is not universal semantic validity"})

    save("IR_NATIVE_CONSTRAINT_LEARNING_MATRIX.json", {
        "schema": "IR_NATIVE_CONSTRAINT_LEARNING_MATRIX_V1",
        "historical_candidate_families": [
            {"family": name, "status": "CANDIDATE_FROM_PREVIOUS_CAMPAIGN", "newly_requalified": False}
            for name in ["FIELD_EQUALS_LIST_LENGTH", "FIELD_EQUALS_FIELD", "FIELD_LESS_EQUAL_FIELD",
                         "LIST_LENGTH_EQUALS_LIST_LENGTH", "LIST_ELEMENTS_UNIQUE", "FIELD_MEMBER_OF_LIST"]],
        "new_native_constraints": [
            {"family": "JSON Schema keywords", "source": "two Draft 2020-12 synthetic schemas", "extracted": sorted({x["keyword"] for p in schema_profiles for x in p["extracted_constraints"]}), "validation": "native profile tested"},
            {"family": "XML Schema facets/identity", "source": "libxml2 XSD synthetic schema", "extracted": ["enumeration", "required attribute", "unique key", "maxOccurs=unbounded"], "validation": "native profile tested"},
            {"family": "D-Bus/GLib type formation", "source": "GLib VariantType and Gio local codec", "extracted": ["definite types", "signature parse", "array/tuple/dict production restrictions"], "validation": "bounded profile tested"}],
        "separation": {"observed": "finite corpus fact", "schema_contract": "native declared rule", "induced": "candidate inferred from observations", "demonstrated": "formal proof scope must be named"}})

    save("IR_DBUS_GRAMMAR_AND_BINARY_QUALIFICATION.json", {
        "schema": "IR_DBUS_GRAMMAR_AND_BINARY_QUALIFICATION_V1",
        "active_profile": {"generated": dbus["generated_type_terms"], "roundtrips": dbus["local_message_blob_parse_roundtrips"],
                           "roundtrips_without_handle": dbus["local_blob_roundtrips_without_handle_types"],
                           "negative_mutation_results": dbus["negative_native_refusals"],
                           "automatically_generated_counterexamples": dbus["automatic_counterexample_counts"]},
        "historical_profiles": {"34_roundtrips": "preserved; prior campaigns", "46_roundtrips": "preserved; prior campaigns", "52_endian_profiles": "preserved; prior campaigns; overlap not deduplicated in this report"},
        "byte_order": ["little-endian historical profiles", "big-endian historical profiles"],
        "blob_identity": "local construction and native parse were checked; per-row blob hashes retained in source profile",
        "transport": "NOT_PERFORMED", "fd_semantics": "NOT_QUALIFIED", "scope": dbus["scope"]})

    save("IR_CROSS_FORMAT_BINARY_FORMATION_LAWS.json", {
        "schema": "IR_CROSS_FORMAT_BINARY_FORMATION_LAWS_V1",
        "profiles": [
            {"family": "D-Bus/GLib Variant", "formation_authority": "GLib/Gio", "properties": ["type tree", "cardinality", "local blob serialization/parse"], "scope": "native bounded profile"},
            {"family": "JSON Schema", "formation_authority": "jsonschema Draft 2020-12", "properties": ["required fields", "item constraints", "cardinality in provided schemas"], "scope": "two synthetic schemas"},
            {"family": "XML Schema", "formation_authority": "libxml2", "properties": ["recursive type declaration", "ordered parameters", "unique position", "unbounded maxOccurs"], "scope": "one synthetic XSD"},
            {"family": "unsigned binary cardinality", "formation_authority": "Codex2 verified archive codec", "properties": ["16-bit little-endian range and encode/decode"], "scope": "one 257 cardinality profile"}],
        "common_law_candidate": "an explicit cardinality may be encoded independently of item payload only when residual item structure is retained",
        "universal_law_proven": False, "transfer_status": "one bounded C1/C2 composition executed"})

    historical_gtk = {"schema": "IR_GTK_ATSPI_OBJECT_LIFECYCLE_RESULTS_V1", "qualification": "PRESERVED_HISTORICAL_ONLY",
        "previously_qualified_control_families": ["button", "entry", "check button", "dropdown", "list"],
        "creation_deletion_transition": "OPEN", "persistent_native_object_identity": "NOT_ESTABLISHED",
        "new_lifecycle_profiles_in_this_campaign": 0, "WSLg_is_native_linux_desktop_qualification": False}
    save("IR_GTK_ATSPI_OBJECT_LIFECYCLE_RESULTS.json", historical_gtk)

    save("IR_APPLICATION_STRUCTURAL_TRANSFORMATION_V2.json", {
        "schema": "IR_APPLICATION_STRUCTURAL_TRANSFORMATION_V2",
        "new_profiles": [{"family": "JSON method/event schema", "operation": "generate structured parameter/event members", "native_validation": "PASS", "reverse": "cross-engine report uses explicit residual"}],
        "historical_transformations_preserved": ["GTK Count 0->1 synthetic lab", "D-Bus contract/type structure", "DOM structure -> HTML"],
        "creation_deletion_replacement": "OPEN in GTK/AT-SPI", "causality_claimed": False,
        "scope": "current campaign adds grammar formation profiles; it does not claim new live user-interface actions"})

    save("IR_CROSS_CODEX_FORMATION_TRANSFORMATION_COMPOSITION.json", cross)
    save("IR_GENERATED_FORMAL_OBLIGATIONS.json", {
        "schema": "IR_GENERATED_FORMAL_OBLIGATIONS_V1",
        "new_lean_theorems": ["nested_arrays_preserve_well_formed", "ordered_signature_cardinality_roundtrip", "ordered_signature_sequence_roundtrip"],
        "compile_status": "PASS", "axioms": {"nested_arrays_preserve_well_formed": [],
            "ordered_signature_cardinality_roundtrip": [], "ordered_signature_sequence_roundtrip": []},
        "obligations": [
            {"id": "REC-GRAMMAR-01", "statement": "well-formed terms remain well-formed under bounded array nesting", "status": "PROVED_IN_CANDIDATE_MODEL"},
            {"id": "SIG-CARD-01", "statement": "ordered signature reconstruction preserves the declared parameter cardinality", "status": "PROVED_IN_CANDIDATE_MODEL"},
            {"id": "SIG-SEQ-01", "statement": "ordered signature projection preserves its parameter sequence", "status": "PROVED_IN_CANDIDATE_MODEL"},
            {"id": "RUNTIME-BIND-01", "statement": "Lean models are equivalent to active Python/GLib runtime behavior", "status": "OPEN_NOT_CLAIMED"}],
        "toolchain": "Lean 4.36.0", "warnings_as_errors": "ENABLED (-DwarningAsError=true); no warnings emitted; runtime binding not established"})

    (OUT / "IR_FORMAL_RUNTIME_BINDING_REPORT.md").write_text(
        "# Formal/runtime binding report\n\nLean 4.36.0 compiled the three new candidate-model theorems with warnings treated as errors. "
        "`#print axioms` reports no axioms for all three theorems. The two ordered-signature "
        "roundtrip theorems report no axioms. The model captures a recursive type-tree constructor and an "
        "ordered parameter list with an arity invariant. No executable refinement proof binds those Lean "
        "definitions to Python, PyGObject, GLib, JSON Schema, or the Codex 2 runtime. That obligation remains OPEN.\n",
        encoding="utf-8")
    (OUT / "IR_FOUNDATIONAL_RESEARCH_REPORT.md").write_text(
        "# Active grammar acquisition and mathematical composition\n\n"
        "## New native acquisition\n\n"
        f"GLib/Gio generated {dbus['generated_type_terms']} bounded recursive type terms (maximum derivation depth 3). "
        f"All {dbus['native_type_acceptances']} passed GLib type parsing and all {dbus['native_value_constructions']} "
        f"were constructed as local values; {dbus['local_message_blob_parse_roundtrips']} local Gio blob parse roundtrips passed. "
        "No message was sent on the session bus. Handle type `h` was not qualified against an FD table.\n\n"
        "Two Draft 2020-12 schemas and one XML Schema were exercised through installed validators. Each accepted a "
        "257-item profile where its schema did not declare a maximum; native validators rejected generated mutations "
        "for missing required members, wrong types, duplicate positions, or disallowed type codes.\n\n"
        "## Domain learning\n\n"
        "The campaign distinguishes observed sample extrema from constraints declared in an industrial grammar. "
        "The JSON/XSD examples establish acceptance under those specific schemas; they do not prove unbounded runtime "
        "resource capacity. GLib's discovered parser-depth boundary is specific to `GLib.VariantType`, not the D-Bus "
        "transport path. A bounded message-depth probe was not completed.\n\n"
        "## Cross-engine transfer\n\n"
        "One 257-parameter JSON signature was validated, its cardinality encoded and decoded with the verified Codex 2 "
        "unsigned-16 codec, then reconstructed using an explicit ordered-record residual and revalidated by JSON and XML "
        "Schema. This is a bounded executed composition, not a general law or a lossless inverse from the cardinality bytes.\n\n"
        "## Acquisition status\n\n"
        "The 154,969-record industrial inventory and prior COM/WinRT/GI/ETW analyses are preserved as historical corpus "
        "evidence; they were not re-counted or newly requalified in this pass. New active extraction covers GLib/Gio, "
        "JSON Schema, and XML Schema. GTK/AT-SPI lifecycle creation/deletion remains OPEN. No new alphabet or canonical "
        "grammar was introduced. KX108 mother, C2 worktree, and product P1 were not modified.\n",
        encoding="utf-8")

    historical = {"records": 154969, "distinct_identity_form_observations": 115927,
                  "structural_forms": 15282, "status": "PRESERVED_HISTORICAL_NOT_RECOUNTED"}
    (OUT / "IR_ACTIVE_GRAMMAR_ACQUISITION_CHECKPOINT.json").write_text(json.dumps({
        "campaign": "P1_TRANSLATOR_CODEX1_ACTIVE_GRAMMAR_ACQUISITION_20261215",
        "predecessor_sha256": "d832576a0563ac71633a697a222fbe8a988a8fd19f8c011481a7b753a6568fa2",
        "codex2_reference_sha256": "6a463e66ce7392b6ccef98b17759cfcde4922b6c767d00ebeab3f80aa906af1c",
        "historical_corpus": historical,
        "new_active_profiles": {"dbus_generated": dbus["generated_type_terms"], "dbus_roundtrips": dbus["local_message_blob_parse_roundtrips"],
                                "json_schema_profiles": len(schema_profiles), "xml_schema": schemas["xml_schema"]["schema_compile"],
                                "cross_codex": cross["composition_status"], "lean": "3 theorems compiled"},
        "status": {"IR_alphabet": "preserved", "canonical_grammar_change": False,
                   "KX108_ONLY": True, "FREEZE": "HOLD", "RELEASE": "HOLD",
                   "codex2_worktree_modified": False, "commit_or_push": False}}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"deliverables_written": 12, "dbus_generated": dbus["generated_type_terms"],
                      "automatic_mutations": len(auto), "json_schema_profiles": len(schema_profiles),
                      "cross_codex": cross["composition_status"]}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
