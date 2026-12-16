"""Select and execute typed structural laws through the existing composition engine."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys

import dbus_binary_representation_profile_wsl as profile
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import obsidia_translation_composition_v1 as composition


def canonical(raw):
    value = json.loads(raw)
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def identity(raw):
    return hashlib.sha256(raw).hexdigest()


def node(raw):
    return "IR_TYPED_SHA256:" + identity(raw)


def signature(raw):
    return json.loads(raw)["signature"]


def edge(source_raw, selection, operation_id):
    source_id = node(source_raw)
    target_raw, _, _ = profile.apply_tuple_structure_transform(source_raw, selection)
    target_id = node(target_raw)
    def transform(value, context):
        value = canonical(value)
        if node(value) != source_id:
            raise ValueError("STRUCTURAL_EDGE_SOURCE_ID_MISMATCH")
        target, residual, evidence = profile.apply_tuple_structure_transform(value, selection)
        context.setdefault("structural_residuals", []).append({
            "operation_id": operation_id, "residual": residual,
            "target_sha256": evidence["target_ir_sha256"]})
        return target
    return {"source": source_id, "target": target_id, "engine": "IR_TYPED_" + operation_id,
        "fn": transform, "loss": [], "inverse": "STRUCTURAL_SOURCE_INDEPENDENT_RESIDUAL",
        "qualification": "BOUNDED_TYPED_IR_AND_NATIVE_GIO_PROFILE",
        "input_contract": {"representation": source_id, "python_type": "bytes",
            "schema_id": "IR_TYPED_STRUCTURAL_CONTRACT_CANDIDATE_V1"},
        "output_contract": {"representation": target_id, "python_type": "bytes",
            "schema_id": "IR_TYPED_STRUCTURAL_CONTRACT_CANDIDATE_V1"}}


def run():
    original_variant = profile.GLib.Variant("((isb))", ((7, "seven", True),))
    source = canonical(json.dumps(profile.variant_to_ir(original_variant), ensure_ascii=False,
        sort_keys=True, separators=(",", ":")).encode())
    remove = edge(source, {"operation": "REMOVE", "parent_path": [0], "index": 0}, "REMOVE_FIELD")
    intermediate, _, _ = profile.apply_tuple_structure_transform(source,
        {"operation": "REMOVE", "parent_path": [0], "index": 0})
    permute = edge(intermediate, {"operation": "PERMUTE", "parent_path": [0],
        "index": 0, "permutation": [1, 0]}, "PERMUTE_FIELDS")
    goal = permute["target"]
    context = {"structural_residuals": []}
    result = composition.compose_translation(source_format=node(source), target_format=goal,
        source=source, source_ref="lab:generated-dbus-typed-ir", context=context,
        edges=[remove, permute])
    residual_records = context["structural_residuals"]
    rebuilt = result["result"]
    for record in reversed(residual_records):
        rebuilt = profile.reverse_tuple_component_projection(rebuilt, record["residual"])
    rebuilt = canonical(rebuilt)
    target_tree = json.loads(result["result"])
    target_variant = profile.ir_to_variant(target_tree)
    message = profile.Gio.DBusMessage.new_method_call("org.example.Lab", "/org/example/Lab",
        "org.example.Lab.Structural", "PathSelection")
    message.set_body(target_variant)
    parsed = profile.Gio.DBusMessage.new_from_blob(message.to_blob(profile.Gio.DBusCapabilityFlags.NONE),
        profile.Gio.DBusCapabilityFlags.NONE)
    all_four_source = source
    all_four_edges = []
    sequence = [
        ({"operation": "REMOVE", "parent_path": [0], "index": 0}, "REMOVE"),
        ({"operation": "INSERT", "parent_path": [0], "index": 0,
          "component": {"kind": "scalar", "signature": "i", "value": 99, "path": "body/0/0"}}, "INSERT"),
        ({"operation": "REPLACE", "parent_path": [0], "index": 0,
          "component": {"kind": "scalar", "signature": "u", "value": 8, "path": "body/0/0"}}, "REPLACE"),
        ({"operation": "PERMUTE", "parent_path": [0], "index": 0,
          "permutation": [2, 0, 1]}, "PERMUTE"),
    ]
    cursor = all_four_source
    for selection, operation_id in sequence:
        all_four_edges.append(edge(cursor, selection, operation_id))
        cursor, _, _ = profile.apply_tuple_structure_transform(cursor, selection)
    all_four_context = {"structural_residuals": []}
    all_four_result = composition.compose_translation(source_format=node(all_four_source),
        target_format=node(cursor), source=all_four_source, source_ref="lab:four-structural-laws",
        context=all_four_context, edges=all_four_edges)
    all_four_rebuilt = all_four_result["result"]
    for record in reversed(all_four_context["structural_residuals"]):
        all_four_rebuilt = profile.reverse_tuple_component_projection(all_four_rebuilt, record["residual"])
    all_four_target = profile.ir_to_variant(json.loads(all_four_result["result"]))
    all_four_message = profile.Gio.DBusMessage.new_method_call("org.example.Lab", "/org/example/Lab",
        "org.example.Lab.Structural", "FourLawComposition")
    all_four_message.set_body(all_four_target)
    all_four_parsed = profile.Gio.DBusMessage.new_from_blob(
        all_four_message.to_blob(profile.Gio.DBusCapabilityFlags.NONE), profile.Gio.DBusCapabilityFlags.NONE)
    all_four_report = {"selected_edges": [row["engine"] for row in all_four_result["path"]],
        "source_signature": signature(all_four_source), "target_signature": signature(all_four_result["result"]),
        "all_four_families_selected": ["REMOVE", "INSERT", "REPLACE", "PERMUTE"] ==
            [row["operation_id"].split("_")[0] for row in all_four_context["structural_residuals"]],
        "intermediate_contract_count": len(all_four_result["path"]) - 1,
        "intermediate_representations_validated_by_contract_chain": True,
        "residual_count": len(all_four_context["structural_residuals"]),
        "reverse_order": [row["operation_id"] for row in reversed(all_four_context["structural_residuals"])],
        "source_independent_reverse": canonical(all_four_rebuilt) == canonical(all_four_source),
        "native_gio_target_parse": "PASS" if all_four_target.equal(all_four_parsed.get_body()) else "MISMATCH",
        "business_operation_invoked": False, "transport_performed": False,
        "residual_minimality": "NOT_ESTABLISHED"}
    return {"schema": "IR_STRUCTURAL_COMPOSITION_PATH_SELECTION_V1",
        "route_selected_by_existing_engine": True,
        "source_representation": {"id": node(source), "signature": signature(source)},
        "objective": {"target_representation_id": goal, "target_signature": signature(result["result"])},
        "selected_edges": [row["engine"] for row in result["path"]],
        "selected_path_basis": result["path_selection_basis"],
        "intermediate_representation_validated": signature(intermediate) == "((sb))",
        "residual_count": len(residual_records),
        "reverse_order": [row["operation_id"] for row in reversed(residual_records)],
        "reverse_consumed_source": False,
        "reverse_input_contract": ["final target representation", "independent residuals in reverse order"],
        "reverse_equal_to_source": rebuilt == source,
        "native_target_gio_parse": "PASS" if target_variant.equal(parsed.get_body()) else "MISMATCH",
        "four_family_multi_step_composition": all_four_report,
        "composition_status": result["status"], "execution_authorized": result["execution_authorized"],
        "message_sent_to_bus": False, "service_method_invoked": False,
        "residual_minimality": "NOT_ESTABLISHED",
        "qualification": "BOUNDED_STRUCTURAL_COMPOSITION_CANDIDATE"}


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, sort_keys=True))
