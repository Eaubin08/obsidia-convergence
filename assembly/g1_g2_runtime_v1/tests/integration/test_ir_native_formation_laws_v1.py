from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

RUNTIME = Path(__file__).resolve().parents[2]
if str(RUNTIME) not in sys.path:
    sys.path.insert(0, str(RUNTIME))

from obsidia_native_formation_law_extraction_v1 import (anti_unify_structures, common_ordered_signature,
    com_descriptors, match_anti_unified_structure, summarize_descriptor_forms)


def test_native_descriptor_generalization_is_deterministic_and_scoped_to_recurrence():
    rows = [{"identity": f"m{i}", "arity": 2 if i % 2 == 0 else 1, "result": "i32"} for i in range(50)]
    kwargs = {"family": "synthetic-test", "identity": lambda item: item["identity"],
              "shape": lambda item: {"arity": item["arity"], "result": item["result"]}}
    first = summarize_descriptor_forms(descriptors=rows, **kwargs)
    second = summarize_descriptor_forms(descriptors=rows, **kwargs)
    assert first == second
    assert first["descriptors_analyzed"] == 50
    assert first["distinct_structural_forms"] == 2
    assert first["heldout_split"]["holdout"] > 0
    assert "not a validity or universality proof" in first["heldout_split"]["scope"]


def test_duplicate_native_identity_is_not_counted_as_independent_recurrence():
    rows = [{"identity": "same-native-id", "shape": "A"},
            {"identity": "same-native-id", "shape": "A"},
            {"identity": "other-native-id", "shape": "A"}]
    result = summarize_descriptor_forms("test", rows,
        identity=lambda item: item["identity"], shape=lambda item: {"kind": item["shape"]})
    assert result["records_received"] == 3
    assert result["descriptors_analyzed"] == 3
    assert result["distinct_native_identities"] == 2
    assert result["duplicate_records_same_identity_and_shape"] == 1
    assert result["distinct_identity_shape_observations"] == 2
    assert result["distinct_structural_forms"] == 1


def test_identity_with_conflicting_shapes_is_retained_and_excluded_from_holdout_learning():
    rows = [{"identity": "collision", "shape": "A"}, {"identity": "collision", "shape": "B"},
            {"identity": "clean", "shape": "A"}]
    result = summarize_descriptor_forms("test", rows,
        identity=lambda item: item["identity"], shape=lambda item: {"kind": item["shape"]})
    assert result["distinct_native_identities"] == 2
    assert result["ambiguous_identity_collision_count"] == 1
    assert result["ambiguous_identities_excluded_from_holdout_learning"] == 1
    assert result["distinct_shape_hashes_all_records_including_collisions"] == 2


def test_source_partition_holdout_reports_ambiguous_group_identities():
    rows = [
        {"identity": "stable", "group": "lib-a", "shape": "A"},
        {"identity": "missing", "group": "", "shape": "A"},
        {"identity": "multi", "group": "lib-b", "shape": "A"},
        {"identity": "multi", "group": "lib-c", "shape": "A"},
    ]
    result = summarize_descriptor_forms("test", rows,
        identity=lambda item: item["identity"],
        group_id=lambda item: item["group"],
        shape=lambda item: {"kind": item["shape"]})
    holdout = result["source_partition_holdout"]
    assert holdout["identities_with_ambiguous_group"] == 2
    assert holdout["identities_missing_group"] == 1
    assert holdout["identities_with_multiple_groups"] == 1
    assert holdout["train_native_identities"] + holdout["holdout_native_identities"] == 1


def test_structural_anti_unification_preserves_common_form_and_binds_typed_variations():
    samples = [
        {"family": "COM", "arity": 1, "types": ["I4"], "result": "BOOL"},
        {"family": "COM", "arity": 2, "types": ["I4", "BSTR"], "result": "HRESULT"},
    ]
    learned = anti_unify_structures(samples)
    assert learned["pattern"]["family"] == "COM"
    assert learned["constraints"] == [{"kind": "FIELD_EQUALS_LIST_LENGTH", "left_path": "/arity",
                                        "right_path": "/types", "status": "INDUCED_FROM_TRAINING_OBSERVATIONS",
                                        "training_examples": 2, "native_contract": False, "formal_proof": False}]
    assert len(learned["variables"]) == 3
    assert all(match_anti_unified_structure(learned, sample) for sample in samples)
    assert not match_anti_unified_structure(learned, {"family": "COM", "arity": "fake", "types": False, "result": "HRESULT"})
    assert not match_anti_unified_structure(learned, {"family": "COM", "arity": 99, "types": ["I4"], "result": "HRESULT"})
    assert not match_anti_unified_structure(learned, {"family": "WinRT", "arity": 1, "types": ["I4"], "result": "BOOL"})
    assert "no semantic equivalence" in learned["scope"]


def test_anti_unification_binds_equal_sample_sequences_across_fields():
    samples = [{"input_count": n, "output_count": n} for n in (1, 2, 3)]
    learned = anti_unify_structures(samples)
    assert learned["pattern"]["input_count"] == learned["pattern"]["output_count"]
    assert learned["variables"][0]["binding"] == "BOUND_EQUAL_CAPTURE"
    assert learned["variables"][0]["variable_kind"] == "BOUND"
    assert match_anti_unified_structure(learned, {"input_count": 4, "output_count": 4})
    assert not match_anti_unified_structure(learned, {"input_count": 4, "output_count": 5})


def test_anti_unification_marks_relational_and_typed_variables_explicitly():
    learned = anti_unify_structures([
        {"arity": 1, "parameter_types": ["i32"]},
        {"arity": 2, "parameter_types": ["i32", "i64"]},
    ])
    kinds = {item["paths"][0]: item["variable_kind"] for item in learned["variables"]}
    assert kinds["/arity"] == "CONSTRAINED"
    by_path = {path: item for item in learned["variables"] for path in item["paths"]}
    assert by_path["/parameter_types/*"]["variable_kind"] == "TYPED"
    assert by_path["/parameter_types/*"]["type_constraint"]["allowed"] == ["str"]
    assert all(item["type_constraint"]["status"] == "OBSERVED_CANDIDATE_NOT_NATIVE_TYPE_PROOF"
               for item in learned["variables"])


def test_recursive_sequence_pattern_rejects_wrong_element_types_and_shapes():
    learned = anti_unify_structures([
        {"arity": 1, "parameter_types": ["i32"]},
        {"arity": 2, "parameter_types": ["i32", "i64"]},
    ])
    assert learned["sequence_patterns"][0]["length_constraint"]["observed_lengths"] == [1, 2]
    assert all(match_anti_unified_structure(learned, item) for item in [
        {"arity": 1, "parameter_types": ["f32"]},
        {"arity": 2, "parameter_types": ["ptr", "u8"]},
    ])
    assert not match_anti_unified_structure(learned, {"arity": 1, "parameter_types": [False]})
    assert not match_anti_unified_structure(learned, {"arity": 1, "parameter_types": [{"unknown": 1}]})
    assert not match_anti_unified_structure(learned, {"arity": 3, "parameter_types": ["i32", "i64", "i8"]})


def test_recursive_sequence_pattern_preserves_nested_record_formation():
    learned = anti_unify_structures([
        {"fields": [{"name": "x", "type": "i32"}]},
        {"fields": [{"name": "y", "type": "str"}, {"name": "z", "type": "bool"}]},
    ])
    assert match_anti_unified_structure(learned, {"fields": [{"name": "n", "type": "u8"}]})
    assert not match_anti_unified_structure(learned, {"fields": [{"name": False, "type": "u8"}]})
    assert not match_anti_unified_structure(learned, {"fields": [{"name": "n", "type": "u8", "extra": 1}]})


def test_induced_relations_are_scoped_candidates_and_unknown_relations_fail_closed():
    learned = anti_unify_structures([
        {"left": 1, "right": 1, "items": ["a"], "selected": "a"},
        {"left": 2, "right": 2, "items": ["b", "c"], "selected": "b"},
        {"left": 3, "right": 3, "items": ["d", "e", "f"], "selected": "d"},
    ])
    kinds = {item["kind"] for item in learned["constraints"]}
    assert "FIELD_EQUALS_FIELD" in kinds
    assert "LIST_ELEMENTS_UNIQUE" in kinds
    assert all(item["status"] == "INDUCED_FROM_TRAINING_OBSERVATIONS" and
               item["native_contract"] is False and item["formal_proof"] is False
               for item in learned["constraints"])
    assert match_anti_unified_structure(learned, {"left": 3, "right": 3,
        "items": ["g", "h", "i"], "selected": "g"})
    assert not match_anti_unified_structure(learned, {"left": 3, "right": 4,
        "items": ["g", "h", "i"], "selected": "g"})
    assert not match_anti_unified_structure(learned, {"left": 3, "right": 3,
        "items": ["g", "g", "i"], "selected": "g"})
    assert not match_anti_unified_structure(learned["pattern"], learned["pattern"],
        constraints=[{"kind": "NOT_A_RELATION", "left_path": "/left"}])


def test_codex2_predicate_consumer_reuses_verified_archived_engine():
    script = RUNTIME / "tools" / "application_model" / "codex2_predicate_consumer_v2.py"
    completed = subprocess.run([sys.executable, str(script)], capture_output=True, text=True,
                               encoding="utf-8", timeout=30, check=True)
    result = json.loads(completed.stdout)
    assert result["archive_sha256"] == "f3f75bc69b3fd72ba28b5967b4f9f88d438ff007a07759891677e27f290f19af"
    assert result["length_equals_one"] == {"one_byte": "TRUE", "two_bytes": "FALSE"}
    assert result["integer_interval_ge_2_and_le_1"] == "UNSATISFIABLE"
    assert result["satisfiability_outside_interval_fragment"] == "UNKNOWN"
    assert result["common_envelope_validation"] == "PASS"
    assert result["safety"]["eval_exec_used"] is False


def test_cross_family_signature_preserves_native_types_and_slot_order():
    record = common_ordered_signature("WinRT", "assembly:type:method", [
        {"native_type": {"system": "WINRT_SIGNATURE_TYPE", "native": "UInt32"},
         "direction": "NOT_EXPOSED_BY_THIS_READER"},
        {"native_type": {"system": "WINRT_SIGNATURE_TYPE", "native": "String"},
         "direction": "NOT_EXPOSED_BY_THIS_READER"}],
        {"system": "WINRT_SIGNATURE_TYPE", "native": "Boolean"})
    assert [slot["position"] for slot in record["parameters"]] == [0, 1]
    assert record["parameters"][0]["native_type"] != record["result_type"]
    assert record["type_equivalence_across_families"] == "NOT_ASSERTED"
    assert record["formation_status"] == "WELL_FORMED_NATIVE_TYPES_OPAQUE"


def test_empty_native_type_payload_is_not_opaque_native_type():
    with pytest.raises(ValueError, match="RESULT_NATIVE_TYPE_ABSENT_OR_MALFORMED"):
        common_ordered_signature("COM", "id", [], {"system": "COM", "native": {}})


def test_unknown_native_type_system_stays_unqualified():
    record = common_ordered_signature("WinRT", "id", [], {"system": "SYNTHETIC", "native": "x"})
    assert record["formation_status"] == "TRANSPORTABLE_UNKNOWN_NATIVE_TYPE_SYSTEM"
    assert record["qualification"] == "UNQUALIFIED_UNKNOWN_NATIVE_TYPE_SYSTEM"


def test_com_null_guid_types_get_scoped_ordinal_fallback_identity():
    profile = {"records": [{"libid": "{LIB}", "version": "1.0", "lcid": 1033,
        "architecture": "win64", "path": r"C:\\lab\\fixture.tlb", "result": {
            "library_guid": "{LIB}", "major_version": 1, "minor_version": 0, "lcid": 1033,
            "path": r"C:\\lab\\fixture.tlb", "types_returned": [
                {"guid": "{00000000-0000-0000-0000-000000000000}", "name": "First", "type_kind": 0,
                 "functions_total": 1, "variables_total": 0, "methods": [], "properties_or_fields": []},
                {"guid": "{00000000-0000-0000-0000-000000000000}", "name": "Second", "type_kind": 0,
                 "functions_total": 2, "variables_total": 1, "methods": [], "properties_or_fields": []},
            ]}}]}
    types, _, _ = com_descriptors(profile)
    assert len({item["id"] for item in types}) == 2
    assert [item["identity_status"] for item in types] == [
        "SCOPED_ORDINAL_FALLBACK_NULL_GUID", "SCOPED_ORDINAL_FALLBACK_NULL_GUID"]


def test_com_repeated_native_guid_in_one_typelib_gets_disambiguated_scoped_identity():
    profile = {"records": [{"libid": "{LIB}", "version": "1.0", "lcid": 1033,
        "architecture": "win64", "path": r"C:\\lab\\fixture.tlb", "result": {
            "library_guid": "{LIB}", "major_version": 1, "minor_version": 0, "lcid": 1033,
            "path": r"C:\\lab\\fixture.tlb", "types_returned": [
                {"guid": "{REPEATED}", "name": "First", "type_kind": 0, "functions_total": 1,
                 "variables_total": 0, "methods": [], "properties_or_fields": []},
                {"guid": "{REPEATED}", "name": "Second", "type_kind": 0, "functions_total": 2,
                 "variables_total": 0, "methods": [], "properties_or_fields": []},
            ]}}]}
    types, _, _ = com_descriptors(profile)
    assert len({item["id"] for item in types}) == 2
    assert all(item["identity_status"] == "SCOPED_ORDINAL_FALLBACK_DUPLICATE_NATIVE_GUID" for item in types)


@pytest.mark.parametrize("family,identity,parameters,result_type,error", [
    ("FAKE", "id", [], {"system": "X", "native": 1}, None),
    ("WinRT", "", [], {"system": "X", "native": 1}, "SOURCE_IDENTITY_EMPTY_OR_INVALID"),
    ("WinRT", "id", [], None, "RESULT_TYPE_MISSING_OR_EMPTY"),
    ("WinRT", "id", [{"native_type": {}}], {"system": "X", "native": 1},
     "NATIVE_PARAMETER_TYPE_ABSENT_OR_MALFORMED"),
    ("WinRT", "id", [{"native_type": {"system": "X", "native": 1}, "direction": "FAKE"}],
     {"system": "X", "native": 2}, "PARAMETER_DIRECTION_INVALID"),
    ("WinRT", "id", [{"native_type": {"system": "X", "native": 1}, "optional": "FAKE"}],
     {"system": "X", "native": 2}, "PARAMETER_OPTIONALITY_INVALID"),
])
def test_signature_formation_rejects_malformed_fields_or_marks_unknown_family(family, identity, parameters,
                                                                              result_type, error):
    if error:
        with pytest.raises(ValueError, match=error):
            common_ordered_signature(family, identity, parameters, result_type)
    else:
        record = common_ordered_signature(family, identity, parameters, result_type)
        assert record["formation_status"] == "TRANSPORTABLE_UNKNOWN_FAMILY"
        assert record["qualification"] == "UNQUALIFIED_UNKNOWN_FAMILY"


def test_wsl_gio_dbus_binary_profiles_roundtrip_and_refuse_invalid_headers():
    if shutil.which("wsl.exe") is None:
        pytest.skip("WSL is unavailable in this test environment")
    script = RUNTIME / "tools" / "application_model" / "dbus_binary_representation_profile_wsl.py"
    translated = subprocess.run(["wsl.exe", "-e", "wslpath", "-a", str(script)], capture_output=True,
                                text=True, encoding="utf-8", timeout=10, check=True)
    completed = subprocess.run(["wsl.exe", "-e", "/usr/bin/python3", translated.stdout.strip()],
                               capture_output=True, text=True, encoding="utf-8", timeout=30, check=True)
    result = json.loads(completed.stdout)
    assert result["profiles_run"] == 34
    assert result["passed"] == 34
    assert result["negative_refused"] == 4
    assert result["extended_formation_profiles"]["profiles_run"] == 12
    assert result["extended_formation_profiles"]["passed"] == 12
    assert result["extended_formation_profiles"]["invalid_refused"] == 4
    assert result["extended_formation_profiles"]["message_sent_to_bus"] is False
    assert all(item["status"] == "NATIVE_GIO_REFUSED" for item in result["negative_profiles"])
    assert result["message_sent_to_bus"] is False
    assert result["service_method_invoked"] is False
    generated = result["generated_structures"]
    assert generated["candidate_count"] == 9
    assert generated["native_refused"] == 9
    recursive = result["recursive_generation"]
    assert recursive["generated_valid_candidates"] == 26
    assert recursive["endian_profiles"] == 52
    assert recursive["passed"] == 52
    assert recursive["invalid_candidates_generated"] == 6
    assert recursive["invalid_refused"] == 6
    assert recursive["message_sent_to_bus"] is False
    constraints = result["recursive_structural_constraints"]
    assert constraints["valid_nested_replace_and_reverse"] is True
    assert constraints["heterogeneous_parent_array"] == "REFUSED:IR_ARRAY_HETEROGENEOUS_AFTER_TRANSFORM"
    assert constraints["python_mixed_list"] == "REPRESENTABLE_AS_PYTHON; GLIB_ai_REFUSED"
    assert constraints["invalid_untouched_sibling"] == "REFUSED:STRUCTURAL_RESIDUAL_SCALAR_VALUE_INVALID"


def test_existing_composition_engine_selects_and_executes_structural_law_path():
    if shutil.which("wsl.exe") is None:
        pytest.skip("WSL is unavailable in this test environment")
    script = RUNTIME / "tools" / "application_model" / "build_ir_structural_path_selection_wsl.py"
    translated = subprocess.run(["wsl.exe", "-e", "wslpath", "-a", str(script)], capture_output=True,
        text=True, encoding="utf-8", timeout=10, check=True)
    completed = subprocess.run(["wsl.exe", "-e", "/usr/bin/python3", translated.stdout.strip()],
        capture_output=True, text=True, encoding="utf-8", timeout=30, check=True)
    report = json.loads(completed.stdout)
    assert report["route_selected_by_existing_engine"] is True
    assert report["selected_edges"] == ["IR_TYPED_REMOVE_FIELD", "IR_TYPED_PERMUTE_FIELDS"]
    assert report["intermediate_representation_validated"] is True
    assert report["residual_count"] == 2
    assert report["reverse_equal_to_source"] is True
    assert report["native_target_gio_parse"] == "PASS"
    assert report["execution_authorized"] is False
    all_four = report["four_family_multi_step_composition"]
    assert all_four["selected_edges"] == ["IR_TYPED_REMOVE", "IR_TYPED_INSERT",
        "IR_TYPED_REPLACE", "IR_TYPED_PERMUTE"]
    assert all_four["all_four_families_selected"] is True
    assert all_four["intermediate_contract_count"] == 3
    assert all_four["residual_count"] == 4
    assert all_four["source_independent_reverse"] is True
    assert all_four["native_gio_target_parse"] == "PASS"


def test_dbus_full_message_headers_enforce_constraints_and_keep_fd_transport_unqualified():
    if shutil.which("wsl.exe") is None:
        pytest.skip("WSL is unavailable in this test environment")
    script = RUNTIME / "tools" / "application_model" / "run_dbus_message_profiles_wsl.py"
    translated = subprocess.run(["wsl.exe", "-e", "wslpath", "-a", str(script)], capture_output=True,
        text=True, encoding="utf-8", timeout=10, check=True)
    campaign = RUNTIME.parents[1] / "P1_CONSOLIDATION" / "07_VALIDATION" / \
        "P1_TRANSLATOR_CODEX1_STRUCTURAL_TRANSFORMATION_ALGEBRA_AND_SHARED_COMPOSITION_20261216"
    full_path = campaign / "DBUS_FULL_MESSAGE_REVERSE_20261216.json"
    transforms_path = campaign / "STRUCTURAL_TRANSFORM_COMPOSITION_20261216.json"
    args = ["wsl.exe", "-e", "/usr/bin/python3", translated.stdout.strip()]
    for path in (full_path, transforms_path):
        mapped = subprocess.run(["wsl.exe", "-e", "wslpath", "-a", str(path)], capture_output=True,
            text=True, encoding="utf-8", timeout=10, check=True)
        args.append(mapped.stdout.strip())
    completed = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", timeout=30, check=True)
    summary = json.loads(completed.stdout)
    assert summary["full_message_reverse"] == [8, 8]
    full = json.loads(full_path.read_text(encoding="utf-8"))
    assert full["metadata_constraint_profiles_passed"] == len(full["metadata_constraint_profiles"]) == 6
    assert all(row["passed"] for row in full["metadata_constraint_profiles"])
    assert full["handle_resource_constraint"]["qualification"].startswith("STRUCTURAL_HANDLE_TYPE_ONLY")
    assert full["handle_resource_constraint"]["transport_performed"] is False


def test_wsl_gtk4_atspi_lab_observes_one_controlled_action_and_transition():
    if shutil.which("wsl.exe") is None:
        pytest.skip("WSL is unavailable in this test environment")
    script = RUNTIME.parents[1] / "tools" / "application_model" / "gtk_atspi_laboratory_wsl.py"
    translated = subprocess.run(["wsl.exe", "-e", "wslpath", "-a", str(script)], capture_output=True,
                                text=True, encoding="utf-8", timeout=10, check=True)
    completed = subprocess.run(["wsl.exe", "-e", "/usr/bin/python3", translated.stdout.strip()],
                               capture_output=True, text=True, encoding="utf-8", timeout=30, check=True)
    result = json.loads(completed.stdout)
    assert result["application_object_observed"] is True
    assert result["accessible_object_count_before"] >= 5
    assert result["button_action_contract"] == ["click"]
    assert result["action_status"] == "AT-SPI_ACTION_INVOKED"
    assert result["gobject_signal_observed"] is True
    assert result["state_transition_observed"] is True
    assert result["named_lab_controls_observed"] == {"increment_button": True, "entry_value": True,
        "check_button": True, "dropdown": True, "list_rows": True}
    assert result["native_gobject_state"]["widget_types"] == {"check_button": "GtkCheckButton",
        "drop_down": "GtkDropDown", "entry": "GtkEntry", "list_box": "GtkListBox"}
    assert result["label_state_before"] == "Count: 0"
    assert result["label_state_after"] == "Count: 1"
    assert result["accessible_events_observed"]
    assert result["application_stopped_after_profile"] is True
    assert result["environment"]["atspi_bus_address_observed"] is True
    assert result["registry_owner_observed"] is True
    assert result["identity_qualification"]["persistent_native_object_identity"].startswith("NOT_ESTABLISHED")
    assert set(result["structural_mutation_operations"]) == {
        "UPDATE_PROPERTY", "REMOVE", "REPLACE", "INSERT", "PERMUTE", "MOVE"}
    assert result["native_gobject_state"]["counter"] == 1
    assert result["native_gobject_state"]["entry_text"] == "synthetic input updated"
    assert result["native_gobject_state"]["check_active"] is True
    assert result["native_gobject_state"]["dropdown_selected"] == 1
    assert "GtkEntry.changed" in {row["signal"] for row in result["native_gobject_state"]["signals"]}
    assert "SNAPSHOT_NAME_ROLE_AND_TREE_PATH" in result["snapshot_tree_diff"]["identity_basis"]
