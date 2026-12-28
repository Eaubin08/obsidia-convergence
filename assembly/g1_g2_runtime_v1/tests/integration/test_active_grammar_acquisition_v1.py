from __future__ import annotations

import json
import inspect
import hashlib
import copy
from pathlib import Path
import sys

import pytest
from jsonschema import Draft202012Validator

RUNTIME = Path(__file__).resolve().parents[2]
if str(RUNTIME) not in sys.path:
    sys.path.insert(0, str(RUNTIME))
APP_TOOLS = RUNTIME / "tools" / "application_model"
if str(APP_TOOLS) not in sys.path:
    sys.path.insert(0, str(APP_TOOLS))

from active_schema_grammar_acquisition_v1 import run_profile as run_schema_profile
from active_cross_engine_grammar_composition_v1 import run_profile as run_cross_engine_profile
from active_residual_reverse_contract_v1 import CardinalityResidualReverse
from active_schema_grammar_acquisition_v1 import JSON_SCHEMAS


def _toy_cardinality_contract():
    def encode(value, *, width, byteorder):
        return value.to_bytes(width // 8, byteorder)

    def decode(value, *, width, byteorder):
        if type(value) is not bytes or len(value) != width // 8:
            raise ValueError("bad width")
        return int.from_bytes(value, byteorder)
    return CardinalityResidualReverse(encode_unsigned=encode, decode_unsigned=decode,
                                      schema=JSON_SCHEMAS["method_signature"])


def _reseal_residual_envelope(raw):
    envelope = json.loads(raw.decode("utf-8"))
    canonical = json.dumps(envelope["payload"], ensure_ascii=False, sort_keys=True,
                           separators=(",", ":")).encode("utf-8")
    envelope["payload_sha256"] = hashlib.sha256(canonical).hexdigest()
    return json.dumps(envelope, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")


def test_json_schema_accepts_cardinality_beyond_observed_examples_and_rejects_mutations():
    report = run_schema_profile()
    assert report["json_schema"]["cases"] == 12
    assert len(report["json_schema"]["profiles"]) == 2
    for profile in report["json_schema"]["profiles"]:
        cases = {item["kind"]: item for item in profile["cases"]}
        assert cases["generated_cardinality_257"]["validation"] == "ACCEPTED"
        assert cases["generated_empty_collection_boundary"]["validation"] == "REFUSED"
        assert cases["mutation_remove_required_member"]["validation"] == "REFUSED"
        assert cases["mutation_wrong_native_json_type"]["validation"] == "REFUSED"
        assert cases["mutation_wrong_root_type"]["validation"] == "REFUSED"


def test_xml_schema_uses_unbounded_cardinality_and_checks_native_constraints():
    report = run_schema_profile()["xml_schema"]
    cases = {item["name"]: item for item in report["cases"]}
    assert report["max_occurs"] == "unbounded"
    assert cases["257_parameters"]["validation"] == "ACCEPTED"
    assert cases["mutation_duplicate_position"]["validation"] == "REFUSED"
    assert cases["mutation_unknown_native_type"]["validation"] == "REFUSED"
    assert cases["mutation_missing_position"]["validation"] == "REFUSED"


def test_cross_codex_codec_composition_requires_explicit_structural_residual():
    report = run_cross_engine_profile()
    assert report["codex2_archive"]["read_only"] is True
    assert report["formation"]["native_validation"] == "PASS"
    assert report["formation"]["parameter_count"] == 257
    assert report["selected_transformation"]["decoded_arity_equality"] == "TRUE"
    assert report["reverse"]["structure_equal"] is True
    assert report["reverse"]["residual_required"] is True
    assert report["composition_status"] == "BOUNDED_SOURCE_INDEPENDENT_REVERSE_PROFILE_EXECUTED_GENERAL_LAW_OPEN"
    assert all(item["status"] == "CODEC_REFUSED"
               for item in report["selected_transformation"]["out_of_domain_controls"])


def test_recursive_dbus_acquisition_artifact_preserves_derivations_and_limits():
    repo_or_extract_root = RUNTIME.parents[1]
    report_path = (repo_or_extract_root / "P1_CONSOLIDATION" / "07_VALIDATION" /
                   "P1_TRANSLATOR_CODEX1_ACTIVE_GRAMMAR_ACQUISITION_20261215" /
                   "DBUS_ACTIVE_GRAMMAR_PROFILE.json")
    if not report_path.exists():
        report_path = repo_or_extract_root / "campaign" / "DBUS_ACTIVE_GRAMMAR_PROFILE.json"
    if not report_path.exists():
        pytest.skip("active native WSL profile not staged in this checkout")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["generated_type_terms"] == 512
    assert report["native_type_acceptances"] == 512
    assert report["native_value_constructions"] == 512
    assert report["local_message_blob_parse_roundtrips"] == 512
    assert report["message_sent_to_bus"] is False
    assert report["file_descriptors_opened"] is False
    assert report["automatic_counterexample_counts"]["generated"] > 1000
    assert report["automatic_counterexample_counts"]["native_type_refused"] > 0
    assert "no message was transported" in report["scope"]
    assert all("derivation_tree" in profile for profile in report["profiles"])


def test_existing_dbus_reverse_organs_reconstruct_all_512_active_profiles_without_source():
    report_path = (RUNTIME.parents[1] / "P1_CONSOLIDATION" / "07_VALIDATION" /
                   "P1_TRANSLATOR_CODEX1_STRUCTURAL_LAW_CAPITALIZATION_20261215" /
                   "DBUS_INTRINSIC_REVERSE_512.json")
    if not report_path.exists():
        pytest.skip("active intrinsic reverse profile not staged")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["unique_generated_signatures"] == 512
    assert report["profile_trials"] == 1024
    assert report["intrinsic_reconstruction_passed"] == 1024
    assert report["intrinsic_reconstruction_refused"] == 0
    assert report["source_blob_retained"] is False
    assert report["source_value_passed_to_reverse"] is False
    assert report["profiles_with_handles"] == 58
    assert report["full_message_byte_equal_profiles"] == 1024


def test_balanced_derivation_profile_retains_variants_and_reuses_native_validators():
    report_path = (RUNTIME.parents[1] / "P1_CONSOLIDATION" / "07_VALIDATION" /
                   "P1_TRANSLATOR_CODEX1_STRUCTURAL_LAW_CAPITALIZATION_20261215" /
                   "DBUS_BALANCED_DERIVATION_PROFILE.json")
    if not report_path.exists():
        pytest.skip("balanced native derivation profile not staged")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["generated_derivation_terms"] == 512
    assert report["unique_signatures"] == 313
    assert report["contains_variant_terms"] > 0
    assert report["native_type_acceptances"] == 512
    assert report["native_value_constructions"] == 512
    assert report["local_blob_parse_roundtrips"] == 512
    assert report["derivation_trees_retained"] is True


def test_valid_tuple_tail_mutations_are_qualified_as_projection_with_typed_residual():
    report_path = (RUNTIME.parents[1] / "P1_CONSOLIDATION" / "07_VALIDATION" /
                   "P1_TRANSLATOR_CODEX1_STRUCTURAL_LAW_CAPITALIZATION_20261215" /
                   "DBUS_MUTATION_REFINEMENT.json")
    if not report_path.exists():
        pytest.skip("native mutation refinement profile not staged")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["mutations_total"] == 1522
    assert report["mutated_signatures_distinct"] == 996
    assert report["valid_tuple_component_removals"] == 97
    assert report["residual_reverse_passed"] == 97
    assert report["knowledge_candidate"]["equivalence_claimed"] is False


def test_source_independent_reverse_contract_exposes_only_target_and_residual():
    assert list(inspect.signature(CardinalityResidualReverse.reverse).parameters) == [
        "self", "target", "residual"]
    assert inspect.signature(CardinalityResidualReverse.reverse).parameters.keys() == {
        "self", "target", "residual"}


def test_cross_codex_residual_reverse_countertests_all_refuse_with_specific_reasons():
    report = run_cross_engine_profile()
    assert report["composition_status"] == "BOUNDED_SOURCE_INDEPENDENT_REVERSE_PROFILE_EXECUTED_GENERAL_LAW_OPEN"
    assert report["reverse"]["inverse_arguments"] == ["target", "residual"]
    assert report["residual"]["contains_complete_ordered_records"] is True
    assert report["residual"]["compression_claimed"] is False
    assert len(report["reverse"]["countertests"]) == 12
    assert all(case["passed"] for case in report["reverse"]["countertests"])


def test_native_atomic_domain_profile_is_finite_and_marks_transport_limits():
    report_path = (RUNTIME.parents[1] / "P1_CONSOLIDATION" / "07_VALIDATION" /
                   "P1_TRANSLATOR_CODEX1_STRUCTURAL_LAW_CAPITALIZATION_20261215" /
                   "IR_NATIVE_TYPE_VALUE_DOMAIN_RESULTS.json")
    if not report_path.exists():
        pytest.skip("native atomic domain profile not staged")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert len(report["type_codes"]) == 13
    assert report["candidate_values"] == 59
    assert len(report["records"]) == 59
    assert report["transport_performed"] is False
    assert report["file_descriptors_opened"] is False
    handles = [row for row in report["records"] if row["type_code"] == "h"]
    assert len(handles) == 3
    assert all(row["handle_semantics"] == "INDEX_ONLY_NO_FD_TABLE_OR_TRANSPORT" for row in handles)
    assert report["domain_claim"] == "finite probes only; no exhaustive value-domain claim"


@pytest.mark.parametrize(("mutation", "expected"), [
    ("bool_ordinal", "RESIDUAL_ORDINAL_TYPE_INVALID"),
    ("float_cardinality", "RESIDUAL_CARDINALITY_TYPE_INVALID"),
])
def test_residual_rejects_bool_and_float_that_compare_equal_to_integers(mutation, expected):
    contract = _toy_cardinality_contract()
    target, residual, _ = contract.forward({"parameters": [{"name": "x", "type": "i"}]})
    envelope = json.loads(residual.decode("utf-8"))
    if mutation == "bool_ordinal":
        envelope["payload"]["ordered_records"][0]["ordinal"] = False
    else:
        envelope["payload"]["declared_cardinality"] = 1.0
    candidate = _reseal_residual_envelope(json.dumps(envelope).encode("utf-8"))
    with pytest.raises(ValueError) as error:
        contract.reverse(target, candidate)
    assert getattr(error.value, "code") == expected


def test_type_grammar_synthetic_string_does_not_claim_industrial_type_identity():
    schema = JSON_SCHEMAS["method_signature"]
    assert schema["properties"]["parameters"]["items"]["properties"]["type"]["type"] == "string"
    assert not list(Draft202012Validator(schema).iter_errors({"parameters": [{"name": "x", "type": "FAKE"}]}))


def test_balanced_derivation_trees_feed_existing_intrinsic_reverse_organs():
    report_path = (RUNTIME.parents[1] / "P1_CONSOLIDATION" / "07_VALIDATION" /
                   "P1_TRANSLATOR_CODEX1_STRUCTURAL_LAW_CAPITALIZATION_20261215" /
                   "DBUS_BALANCED_GENERATOR_REVERSE.json")
    if not report_path.exists():
        pytest.skip("balanced generator reverse profile not staged")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["generated_derivation_trees"] == 512
    assert report["unique_signatures"] == 313
    assert report["value_profile_count"] >= 1000
    assert report["native_byteorder_trials"] == report["passed"]
    assert report["refused_or_mismatched"] == 0
    assert report["source_blob_retained"] is False


def test_full_message_metadata_reverse_uses_gio_for_four_message_kinds():
    report_path = (RUNTIME.parents[1] / "P1_CONSOLIDATION" / "07_VALIDATION" /
                   "P1_TRANSLATOR_CODEX1_STRUCTURAL_LAW_CAPITALIZATION_20261215" /
                   "DBUS_FULL_MESSAGE_REVERSE.json")
    if not report_path.exists():
        pytest.skip("full-message reverse profile not staged")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert set(report["message_kinds"]) == {"METHOD_CALL", "METHOD_RETURN", "SIGNAL", "ERROR"}
    assert report["profiles"] == report["passed"] == 8
    assert report["transport_performed"] is False
    assert all(row["metadata_preserved"] and row["body_type_and_values_preserved"] and
               row["full_message_bytes_identical"] for row in report["rows"])


def test_structural_edits_compose_and_reverse_from_target_and_residual_only():
    report_path = (RUNTIME.parents[1] / "P1_CONSOLIDATION" / "07_VALIDATION" /
                   "P1_TRANSLATOR_CODEX1_STRUCTURAL_LAW_CAPITALIZATION_20261215" /
                   "STRUCTURAL_TRANSFORM_COMPOSITION.json")
    if not report_path.exists():
        pytest.skip("structural transformation profile not staged")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["operation_profiles_passed"] == report["operations_tested"] == 6
    assert report["composed_path"]["status"] == "PASS"
    assert report["composed_path"]["residual_count"] == 2
    assert report["composed_path"]["source_independent_inverse"] is True
    assert report["negative_controls_passed"] == len(report["negative_controls"]) == 3
    assert report["empty_tuple_boundary"]["d_bus_tuple_validity"] == "REFUSED"


def test_authentic_dbus_schema_is_read_only_introspection_and_native_parse():
    report_path = (RUNTIME.parents[1] / "P1_CONSOLIDATION" / "07_VALIDATION" /
                   "P1_TRANSLATOR_CODEX1_STRUCTURAL_LAW_CAPITALIZATION_20261215" /
                   "DBUS_AUTHENTIC_INTROSPECTION.json")
    if not report_path.exists():
        pytest.skip("authentic session-bus introspection not staged")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["native_parse"] == "PASS"
    assert report["source"]["method"] == "Introspect"
    assert report["source"]["calls"] == 1
    assert report["calls_outside_fixed_readonly_introspection"] == 0
    assert report["interface_count"] == 6
    assert report["method_count"] == 30


def test_native_type_identity_is_separate_from_nonempty_string_schema():
    report_path = (RUNTIME.parents[1] / "P1_CONSOLIDATION" / "07_VALIDATION" /
                   "P1_TRANSLATOR_CODEX1_STRUCTURAL_LAW_CAPITALIZATION_20261215" /
                   "NATIVE_TYPE_DESCRIPTOR_QUALIFICATION.json")
    if not report_path.exists():
        pytest.skip("native type descriptor profile not staged")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    fake = next(row for row in report["records"] if row["descriptor"] == "FAKE")
    assert fake["synthetic_nonempty_string_schema"] == "ACCEPTED"
    assert fake["glib_type_grammar"] == "REFUSED"
    assert fake["native_semantics_qualified"] is False


def test_cross_codex_pipeline_composes_native_formation_transform_reverse_and_gio():
    report_path = (RUNTIME.parents[1] / "P1_CONSOLIDATION" / "07_VALIDATION" /
                   "P1_TRANSLATOR_CODEX1_STRUCTURAL_LAW_CAPITALIZATION_20261215" /
                   "IR_CROSS_CODEX_EXECUTABLE_COMPOSITION_V3.json")
    if not report_path.exists():
        pytest.skip("cross-Codex end-to-end profile not staged")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["codex2_archive"]["sha256"] == "fd766ab20f9917ba7137875f46e1ca2a293b0c5d21ab352cc9f22deda3e5eedb"
    assert report["formation"]["codex2_cardinality_predicate"] == "TRUE"
    assert report["transformation"]["postcondition"] == "TRUE"
    assert report["reverse"]["source_independent"] is True
    assert report["reverse"]["native_gio_reparse_equal"] is True
    assert report["authentic_formation_source"]["operation_invoked"] is False

