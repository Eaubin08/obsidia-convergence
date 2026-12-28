"""Bounded native Gio D-Bus message marshal/parse profile for WSL.

This builds local message objects and serializes/parses bytes only; it sends no
messages to a bus and invokes no service methods.
"""
from __future__ import annotations

import hashlib
import json
import copy
import math
from typing import Any

import gi
gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib

import active_dbus_grammar_acquisition_wsl as active_grammar


def samples():
    dictionary = {
        "answer": GLib.Variant("i", 42),
        "label": GLib.Variant("s", "lab"),
    }
    return [
        ("byte", "(y)", (0xA5,)), ("signed16", "(n)", (-1234,)), ("unsigned16", "(q)", (50000,)),
        ("signed32", "(i)", (-123456,)), ("unsigned32", "(u)", (4000000000,)),
        ("signed64", "(x)", (-(1 << 60),)), ("unsigned64", "(t)", ((1 << 63) + 9,)),
        ("boolean", "(b)", (True,)), ("double", "(d)", (1.25,)),
        ("string", "(s)", ("λ-ob",)), ("object_path", "(o)", ("/org/example/Lab",)),
        ("signature", "(g)", ("a{sv}",)), ("byte_array", "(ay)", (bytes([0, 1, 127, 255]),)),
        ("structure", "((is))", ((7, "seven"),)), ("variant_dictionary", "(a{sv})", (dictionary,)),
        ("variant", "(v)", (GLib.Variant("s", "wrapped"),)),
        ("array_of_structures", "(a(is))", ([(1, "one"), (2, "two")],)),
    ]


def variant_to_ir(value, path="body"):
    signature = value.get_type_string()
    code = signature[0]
    if code == "v":
        child = value.get_child_value(0)
        return {"kind": "variant", "signature": "v", "children": [variant_to_ir(child, path + "/value")],
                "path": path}
    if code in "bynqiuxthdsog":
        getters = {"y": "get_byte", "b": "get_boolean", "n": "get_int16", "q": "get_uint16",
                   "i": "get_int32", "u": "get_uint32", "x": "get_int64", "t": "get_uint64",
                   "h": "get_handle", "d": "get_double", "s": "get_string", "o": "get_string", "g": "get_string"}
        native = getattr(value, getters[code])()
        if code == "d":
            native = float(native).hex()
        if code == "y":
            native = int(native)
        return {"kind": "scalar", "signature": signature, "value": native, "path": path}
    children = [variant_to_ir(value.get_child_value(i), f"{path}/{i}") for i in range(value.n_children())]
    kind = "structure" if code == "(" else "dictionary_entry" if code == "{" else "array"
    return {"kind": kind, "signature": signature, "children": children, "path": path}


def ir_native_value(node):
    signature = node["signature"]
    code = signature[0]
    if node["kind"] == "scalar":
        value = node["value"]
        return float.fromhex(value) if code == "d" else value
    children = node.get("children", [])
    if code == "v":
        return ir_to_variant(children[0])
    if code == "a" and signature.startswith("a{"):
        result = {}
        for entry in children:
            key_node, value_node = entry["children"]
            key = ir_native_value(key_node)
            item = ir_native_value(value_node) if value_node["signature"] == "v" else ir_to_native_value(value_node)
            result[key] = item
        return result
    if signature == "ay":
        return bytes(int(ir_native_value(child)) for child in children)
    if code in "({":
        return tuple(ir_to_native_value(child) for child in children)
    if code == "a":
        return [ir_to_native_value(child) for child in children]
    raise ValueError(f"IR_NATIVE_TYPE_UNSUPPORTED:{signature}")


def ir_to_native_value(node):
    return ir_native_value(node)


def ir_to_variant(node):
    return GLib.Variant(node["signature"], ir_native_value(node))


STRUCTURAL_PROJECTION_CONTRACT = "IR_DBUS_TYPED_TUPLE_COMPONENT_PROJECTION_V1"


def project_tuple_component(source_ir_json: bytes, selection: dict[str, Any]) -> tuple[bytes, bytes, dict[str, Any]]:
    """Remove one selected tuple child; output target and independent typed residual."""
    if type(selection) is not dict or set(selection) != {"parent_path", "index"}:
        raise ValueError("PROJECTION_SELECTION_INVALID")
    return apply_tuple_structure_transform(source_ir_json, {"operation": "REMOVE",
        "parent_path": selection["parent_path"], "index": selection["index"]})


def apply_tuple_structure_transform(source_ir_json: bytes, selection: dict[str, Any]) -> tuple[bytes, bytes, dict[str, Any]]:
    """Apply one typed tuple edit and return an independent serialized inverse residual."""
    if type(source_ir_json) is not bytes or not source_ir_json:
        raise ValueError("SOURCE_IR_REQUIRED")
    if type(selection) is not dict or not {"operation", "parent_path", "index"}.issubset(selection):
        raise ValueError("PROJECTION_SELECTION_INVALID")
    if set(selection) - {"operation", "parent_path", "index", "component", "permutation"}:
        raise ValueError("PROJECTION_SELECTION_UNKNOWN_FIELD")
    operation = selection["operation"]
    if type(operation) is not str:
        raise ValueError("PROJECTION_OPERATION_TYPE_INVALID")
    if operation not in {"REMOVE", "INSERT", "REPLACE", "PERMUTE"}:
        raise ValueError("PROJECTION_OPERATION_UNSUPPORTED")
    path, index = selection["parent_path"], selection["index"]
    if type(path) is not list or any(type(part) is not int or part < 0 for part in path):
        raise ValueError("PROJECTION_PATH_INVALID")
    if type(index) is not int or index < 0:
        raise ValueError("PROJECTION_INDEX_INVALID")
    try:
        target = json.loads(source_ir_json.decode("utf-8"))
    except Exception as exc:
        raise ValueError("SOURCE_IR_INVALID") from exc
    _validate_typed_ir_component(target)
    parent = _ir_at_path(target, path)
    if parent.get("kind") != "structure" or type(parent.get("children")) is not list:
        raise ValueError("PROJECTION_PARENT_NOT_TUPLE")
    children = parent["children"]
    original_parent_signature = parent.get("signature")
    payload = {"schema": "IR_TYPED_STRUCTURAL_RESIDUAL_V1", "contract_id": STRUCTURAL_PROJECTION_CONTRACT,
        "operation": operation, "parent_path": path, "original_index": index,
        "expected_original_parent_signature": original_parent_signature}
    if operation == "REMOVE":
        if index >= len(children):
            raise ValueError("PROJECTION_INDEX_OUT_OF_RANGE")
        payload["component"] = copy.deepcopy(children.pop(index))
    elif operation == "INSERT":
        component = selection.get("component")
        _validate_typed_ir_component(component)
        if index > len(children):
            raise ValueError("PROJECTION_INDEX_OUT_OF_RANGE")
        children.insert(index, copy.deepcopy(component))
        payload["component"] = copy.deepcopy(component)
    elif operation == "REPLACE":
        component = selection.get("component")
        _validate_typed_ir_component(component)
        if index >= len(children):
            raise ValueError("PROJECTION_INDEX_OUT_OF_RANGE")
        payload["component"] = copy.deepcopy(children[index])
        payload["forward_component"] = copy.deepcopy(component)
        children[index] = copy.deepcopy(component)
    else:
        permutation = selection.get("permutation")
        if type(permutation) is not list or any(type(pos) is not int for pos in permutation):
            raise ValueError("PROJECTION_PERMUTATION_TYPE_INVALID")
        if sorted(permutation) != list(range(len(children))):
            raise ValueError("PROJECTION_PERMUTATION_INVALID")
        payload["permutation"] = permutation
        children[:] = [children[pos] for pos in permutation]
    original_parent_signature = parent.get("signature")
    _refresh_ir_signatures(target, path)
    _validate_typed_ir_component(target)
    target_bytes = json.dumps(target, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    payload["target_ir_sha256"] = hashlib.sha256(target_bytes).hexdigest()
    residual = _seal_structural_residual(payload)
    evidence = {"source_ir_sha256": hashlib.sha256(source_ir_json).hexdigest(),
        "target_ir_sha256": hashlib.sha256(target_bytes).hexdigest(),
        "residual_sha256": hashlib.sha256(residual).hexdigest(), "source_retained": False,
        "operation": operation, "residual_component_type": payload.get("component", {}).get("signature") if isinstance(payload.get("component"), dict) else None,
        "residual_position": index,
        "residual_minimality": "NOT_ESTABLISHED"}
    return target_bytes, residual, evidence


def reverse_tuple_component_projection(target_ir_json: bytes, residual_json: bytes) -> bytes:
    """Restore the selected tuple component from target and residual only."""
    if type(target_ir_json) is not bytes or not target_ir_json:
        raise ValueError("TARGET_IR_REQUIRED")
    if type(residual_json) is not bytes or not residual_json:
        raise ValueError("STRUCTURAL_RESIDUAL_REQUIRED")
    try:
        target = json.loads(target_ir_json.decode("utf-8"))
        envelope = json.loads(residual_json.decode("utf-8"))
    except Exception as exc:
        raise ValueError("STRUCTURAL_REVERSE_JSON_INVALID") from exc
    _validate_typed_ir_component(target)
    if type(envelope) is not dict or set(envelope) != {"payload", "payload_sha256"}:
        raise ValueError("STRUCTURAL_RESIDUAL_ENVELOPE_INVALID")
    payload = envelope["payload"]
    if type(payload) is not dict:
        raise ValueError("STRUCTURAL_RESIDUAL_PAYLOAD_INVALID")
    operation = payload.get("operation")
    if type(operation) is not str:
        raise ValueError("STRUCTURAL_RESIDUAL_OPERATION_TYPE_INVALID")
    required_payload_fields = {"schema", "contract_id", "operation", "parent_path", "original_index",
        "expected_original_parent_signature", "target_ir_sha256"}
    operation_fields = {"REMOVE": {"component"}, "INSERT": {"component"},
        "REPLACE": {"component", "forward_component"}, "PERMUTE": {"permutation"}}
    if operation not in operation_fields or set(payload) != required_payload_fields | operation_fields[operation]:
        raise ValueError("STRUCTURAL_RESIDUAL_FIELDS_INVALID")
    digest = hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True,
        separators=(",", ":")).encode("utf-8")).hexdigest()
    if type(envelope["payload_sha256"]) is not str or envelope["payload_sha256"] != digest:
        raise ValueError("STRUCTURAL_RESIDUAL_DIGEST_MISMATCH")
    if payload.get("schema") != "IR_TYPED_STRUCTURAL_RESIDUAL_V1" or payload.get("contract_id") != STRUCTURAL_PROJECTION_CONTRACT:
        raise ValueError("STRUCTURAL_RESIDUAL_CONTRACT_UNSUPPORTED")
    canonical_target = json.dumps(target, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    if payload.get("target_ir_sha256") != hashlib.sha256(canonical_target).hexdigest():
        raise ValueError("STRUCTURAL_TARGET_DIGEST_MISMATCH")
    if operation not in {"REMOVE", "INSERT", "REPLACE", "PERMUTE"}:
        raise ValueError("STRUCTURAL_RESIDUAL_OPERATION_UNSUPPORTED")
    path, index = payload.get("parent_path"), payload.get("original_index")
    if type(path) is not list or any(type(part) is not int or part < 0 for part in path):
        raise ValueError("STRUCTURAL_RESIDUAL_PATH_INVALID")
    if type(index) is not int or index < 0:
        raise ValueError("RESIDUAL_ORDINAL_TYPE_INVALID")
    parent = _ir_at_path(target, path)
    if parent.get("kind") != "structure" or type(parent.get("children")) is not list:
        raise ValueError("TARGET_PARENT_NOT_TUPLE")
    children = parent["children"]
    component = payload.get("component")
    if operation == "REMOVE":
        _validate_typed_ir_component(component)
        if index > len(children):
            raise ValueError("RESIDUAL_ORDINAL_OUT_OF_RANGE")
        children.insert(index, component)
    elif operation == "INSERT":
        _validate_typed_ir_component(component)
        if index >= len(children) or children[index] != component:
            raise ValueError("TARGET_INSERTED_COMPONENT_MISMATCH")
        children.pop(index)
    elif operation == "REPLACE":
        _validate_typed_ir_component(component)
        forward_component = payload.get("forward_component")
        _validate_typed_ir_component(forward_component)
        if index >= len(children) or children[index] != forward_component:
            raise ValueError("TARGET_REPLACEMENT_COMPONENT_MISMATCH")
        children[index] = component
    else:
        permutation = payload.get("permutation")
        if type(permutation) is not list or any(type(pos) is not int for pos in permutation):
            raise ValueError("RESIDUAL_PERMUTATION_TYPE_INVALID")
        if sorted(permutation) != list(range(len(children))) or len(permutation) != len(children):
            raise ValueError("RESIDUAL_PERMUTATION_INVALID")
        restored = [None] * len(children)
        for target_position, source_position in enumerate(permutation):
            restored[source_position] = children[target_position]
        children[:] = restored
    _refresh_ir_signatures(target, path)
    _validate_typed_ir_component(target)
    reconstructed_parent = _ir_at_path(target, path)
    if reconstructed_parent.get("signature") != payload.get("expected_original_parent_signature"):
        raise ValueError("RECONSTRUCTED_SIGNATURE_MISMATCH")
    return json.dumps(target, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _validate_typed_ir_component(component: Any) -> None:
    """Validate the existing typed IR recursively using GLib's signature grammar."""
    if type(component) is not dict or type(component.get("signature")) is not str or not component["signature"]:
        raise ValueError("STRUCTURAL_RESIDUAL_COMPONENT_INVALID")
    kind, signature = component.get("kind"), component["signature"]
    if kind not in {"scalar", "variant", "structure", "dictionary_entry", "array"}:
        raise ValueError("STRUCTURAL_RESIDUAL_COMPONENT_KIND_INVALID")
    if type(component.get("path")) is not str:
        raise ValueError("STRUCTURAL_RESIDUAL_COMPONENT_PATH_MISSING")
    try:
        GLib.VariantType.new(signature)
    except Exception as exc:
        raise ValueError("STRUCTURAL_RESIDUAL_SIGNATURE_INVALID") from exc
    children = component.get("children", [])
    if type(children) is not list:
        raise ValueError("STRUCTURAL_RESIDUAL_CHILDREN_INVALID")
    if kind == "scalar":
        if children or "value" not in component or len(signature) != 1 or signature in "({av":
            raise ValueError("STRUCTURAL_RESIDUAL_SCALAR_SHAPE_INVALID")
        try:
            native_value = ir_native_value(component)
            if signature == "b":
                admissible = type(native_value) is bool
            elif signature in {"y", "q", "u", "t", "h"}:
                upper = {"y": (1 << 8), "q": (1 << 16), "u": (1 << 32),
                         "t": (1 << 64), "h": (1 << 31)}[signature]
                admissible = type(native_value) is int and 0 <= native_value < upper
            elif signature in {"n", "i", "x"}:
                width = {"n": 16, "i": 32, "x": 64}[signature]
                admissible = type(native_value) is int and -(1 << (width - 1)) <= native_value < (1 << (width - 1))
            elif signature == "d":
                admissible = type(native_value) is float
            elif signature == "s":
                admissible = type(native_value) is str
                if admissible:
                    native_value.encode("utf-8", errors="strict")
            elif signature == "o":
                admissible = type(native_value) is str and GLib.Variant.is_object_path(native_value)
            elif signature == "g":
                admissible = type(native_value) is str and GLib.Variant.is_signature(native_value)
            else:
                admissible = False
            if not admissible:
                raise ValueError("SCALAR_VALUE_OUTSIDE_NATIVE_DOMAIN")
            GLib.Variant(signature, native_value)
        except Exception as exc:
            raise ValueError("STRUCTURAL_RESIDUAL_SCALAR_VALUE_INVALID") from exc
        return
    if kind == "variant":
        if signature != "v" or len(children) != 1:
            raise ValueError("STRUCTURAL_RESIDUAL_VARIANT_SHAPE_INVALID")
    elif kind == "structure":
        if not (signature.startswith("(") and signature.endswith(")")):
            raise ValueError("STRUCTURAL_RESIDUAL_STRUCTURE_SIGNATURE_INVALID")
    elif kind == "dictionary_entry":
        if not (signature.startswith("{") and signature.endswith("}") and len(children) == 2):
            raise ValueError("STRUCTURAL_RESIDUAL_DICTIONARY_SHAPE_INVALID")
    elif kind == "array" and not signature.startswith("a"):
        raise ValueError("STRUCTURAL_RESIDUAL_ARRAY_SIGNATURE_INVALID")
    for child in children:
        _validate_typed_ir_component(child)
    if kind == "variant":
        return
    derived = {"structure": "(" + "".join(c["signature"] for c in children) + ")",
               "dictionary_entry": "{" + "".join(c["signature"] for c in children) + "}"}
    if kind == "array":
        element_types = {c["signature"] for c in children}
        if len(element_types) > 1:
            raise ValueError("STRUCTURAL_RESIDUAL_ARRAY_HETEROGENEOUS")
        element = next(iter(element_types), signature[1:])
        derived["array"] = "a" + element
    if signature != derived[kind]:
        raise ValueError("STRUCTURAL_RESIDUAL_KIND_SIGNATURE_MISMATCH")


def _seal_structural_residual(payload: dict[str, Any]) -> bytes:
    digest = hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True,
        separators=(",", ":")).encode("utf-8")).hexdigest()
    return json.dumps({"payload": payload, "payload_sha256": digest}, ensure_ascii=False,
        sort_keys=True, separators=(",", ":")).encode("utf-8")


def _ir_at_path(root: dict, path: list[int]) -> dict:
    node = root
    for index in path:
        children = node.get("children")
        if type(children) is not list or index >= len(children):
            raise ValueError("IR_PATH_NOT_FOUND")
        node = children[index]
    if type(node) is not dict:
        raise ValueError("IR_PATH_TARGET_INVALID")
    return node


def _refresh_ir_signatures(root: dict, changed_path: list[int]) -> None:
    for depth in range(len(changed_path), -1, -1):
        node = _ir_at_path(root, changed_path[:depth])
        kind = node.get("kind")
        children = node.get("children", [])
        if kind == "structure":
            node["signature"] = "(" + "".join(child["signature"] for child in children) + ")"
        elif kind == "dictionary_entry":
            if len(children) != 2:
                raise ValueError("IR_DICTIONARY_ARITY_INVALID")
            node["signature"] = "{" + children[0]["signature"] + children[1]["signature"] + "}"
        elif kind == "array":
            if children:
                element_types = {child["signature"] for child in children}
                if len(element_types) != 1:
                    raise ValueError("IR_ARRAY_HETEROGENEOUS_AFTER_TRANSFORM")
                node["signature"] = "a" + next(iter(element_types))
        _validate_typed_ir_component(node)


def recursive_structural_constraint_profiles() -> dict[str, Any]:
    """Exercise recursive signature propagation against native GLib formation rules."""
    valid_source = GLib.Variant("(a(is))", ([(1, "one"), (2, "two")],))
    source_ir = json.dumps(variant_to_ir(valid_source), ensure_ascii=False,
                           sort_keys=True, separators=(",", ":")).encode("utf-8")
    target, residual, _ = apply_tuple_structure_transform(source_ir, {
        "operation": "REPLACE", "parent_path": [0, 0], "index": 1,
        "component": {"kind": "scalar", "signature": "s", "value": "ONE", "path": "body/0/0/1"}})
    rebuilt = reverse_tuple_component_projection(target, residual)
    assert json.loads(rebuilt) == json.loads(source_ir)
    heterogeneous_refusal = None
    try:
        apply_tuple_structure_transform(source_ir, {"operation": "REMOVE", "parent_path": [0, 0], "index": 0})
    except ValueError as exc:
        heterogeneous_refusal = str(exc)
    if heterogeneous_refusal != "IR_ARRAY_HETEROGENEOUS_AFTER_TRANSFORM":
        raise AssertionError("array homogeneity was not enforced recursively")
    # Python can represent a list with mixed values; GLib's typed array cannot.
    python_mixed_list = [1, "one"]
    native_mixed_list_refused = False
    try:
        GLib.Variant("ai", python_mixed_list)
    except (TypeError, ValueError):
        native_mixed_list_refused = True
    if not native_mixed_list_refused:
        raise AssertionError("native GLib accepted mixed scalar array")
    malformed_source = json.loads(source_ir)
    malformed_source["children"][0]["children"][0]["children"][0]["value"] = "not-an-integer"
    malformed_source_bytes = json.dumps(malformed_source, ensure_ascii=False,
        sort_keys=True, separators=(",", ":")).encode("utf-8")
    untouched_sibling_refusal = None
    try:
        apply_tuple_structure_transform(malformed_source_bytes,
            {"operation": "REMOVE", "parent_path": [0, 0], "index": 1})
    except ValueError as exc:
        untouched_sibling_refusal = str(exc)
    if untouched_sibling_refusal != "STRUCTURAL_RESIDUAL_SCALAR_VALUE_INVALID":
        raise AssertionError("invalid untouched sibling passed whole-tree formation validation")
    return {"valid_nested_replace_and_reverse": True,
            "heterogeneous_parent_array": "REFUSED:" + heterogeneous_refusal,
            "python_mixed_list": "REPRESENTABLE_AS_PYTHON; GLIB_ai_REFUSED",
            "invalid_untouched_sibling": "REFUSED:" + untouched_sibling_refusal,
            "native_engine": "GLib.Variant", "source_blob_retained": False}


def reconstruct_dbus_message_from_ir(ir_json: bytes, byteorder_name: str):
    """Existing candidate IR reverse seam; no source value or source blob input."""
    node = json.loads(ir_json.decode("utf-8"))
    if isinstance(node, dict) and node.get("schema") == "IR_DBUS_MESSAGE_METADATA_V1":
        return reconstruct_dbus_message_from_full_ir(node)
    body = ir_to_variant(node)
    byteorders = {"little": Gio.DBusMessageByteOrder.LITTLE_ENDIAN,
                  "big": Gio.DBusMessageByteOrder.BIG_ENDIAN}
    if byteorder_name not in byteorders:
        raise ValueError("UNSUPPORTED_DBUS_BYTEORDER")
    message = Gio.DBusMessage.new_method_call("org.example.Lab", "/org/example/Lab",
        "org.example.ActiveGrammar", "IntrinsicReverse")
    message.set_byte_order(byteorders[byteorder_name])
    message.set_body(body)
    return message


def dbus_message_to_ir(message) -> dict:
    """Project accessible message headers and typed body through Gio accessors."""
    byteorder = "little" if message.get_byte_order() == Gio.DBusMessageByteOrder.LITTLE_ENDIAN else "big"
    body = message.get_body()
    metadata = {"message_type": int(message.get_message_type()), "flags": int(message.get_flags()),
        "serial": int(message.get_serial()), "reply_serial": int(message.get_reply_serial()),
        "byteorder": byteorder, "signature": message.get_signature(),
        "path": message.get_path(), "interface": message.get_interface(), "member": message.get_member(),
        "destination": message.get_destination(), "sender": message.get_sender(),
        "error_name": message.get_error_name()}
    return {"schema": "IR_DBUS_MESSAGE_METADATA_V1", "metadata": metadata,
        "body": variant_to_ir(body) if body is not None else None,
        "header_projection_source": "Gio.DBusMessage native accessors",
        "transport_state": "NOT_OBSERVED"}


def reconstruct_dbus_message_from_full_ir(node: dict):
    """Construct a message from projected headers/body; never receives source message/blob."""
    if set(node) != {"schema", "metadata", "body", "header_projection_source", "transport_state"}:
        raise ValueError("DBUS_MESSAGE_IR_FIELDS_INVALID")
    meta = node["metadata"]
    required = {"message_type", "flags", "serial", "reply_serial", "byteorder", "signature", "path",
        "interface", "member", "destination", "sender", "error_name"}
    if not isinstance(meta, dict) or set(meta) != required:
        raise ValueError("DBUS_MESSAGE_METADATA_FIELDS_INVALID")
    for field in ("message_type", "flags", "serial", "reply_serial"):
        if type(meta[field]) is not int:
            raise ValueError("DBUS_MESSAGE_INTEGER_FIELD_TYPE_INVALID:" + field)
    if meta["serial"] <= 0:
        raise ValueError("DBUS_MESSAGE_SERIAL_INVALID")
    byteorders = {"little": Gio.DBusMessageByteOrder.LITTLE_ENDIAN,
                  "big": Gio.DBusMessageByteOrder.BIG_ENDIAN}
    if meta["byteorder"] not in byteorders:
        raise ValueError("DBUS_MESSAGE_BYTEORDER_INVALID")
    message_types = {int(Gio.DBusMessageType.METHOD_CALL): "METHOD_CALL",
        int(Gio.DBusMessageType.METHOD_RETURN): "METHOD_RETURN",
        int(Gio.DBusMessageType.ERROR): "ERROR", int(Gio.DBusMessageType.SIGNAL): "SIGNAL"}
    kind = message_types.get(meta["message_type"])
    if kind is None:
        raise ValueError("DBUS_MESSAGE_TYPE_UNSUPPORTED")
    if node["body"] is None:
        body = None
        body_signature = ""
    else:
        body = ir_to_variant(node["body"])
        body_signature = body.get_type_string()
    # Gio's signature accessor omits the enclosing body tuple in its textual form.
    if meta["signature"] != body_signature.strip("()") if body_signature.startswith("(") and body_signature.endswith(")") else meta["signature"] != body_signature:
        raise ValueError("DBUS_MESSAGE_BODY_SIGNATURE_MISMATCH")

    if kind == "METHOD_CALL":
        if not meta["path"] or not meta["member"]:
            raise ValueError("DBUS_METHOD_CALL_REQUIRED_HEADER_MISSING")
        message = Gio.DBusMessage.new_method_call(meta["destination"], meta["path"], meta["interface"], meta["member"])
    elif kind == "SIGNAL":
        if not meta["path"] or not meta["interface"] or not meta["member"]:
            raise ValueError("DBUS_SIGNAL_REQUIRED_HEADER_MISSING")
        message = Gio.DBusMessage.new_signal(meta["path"], meta["interface"], meta["member"])
    else:
        if type(meta["reply_serial"]) is not int or meta["reply_serial"] <= 0:
            raise ValueError("DBUS_REPLY_SERIAL_REQUIRED")
        call = Gio.DBusMessage.new_method_call(meta["sender"], "/org/example/ReverseContext",
            "org.example.ReverseContext", "Context")
        call.set_serial(meta["reply_serial"])
        if kind == "METHOD_RETURN":
            message = call.new_method_reply()
        else:
            if not isinstance(meta["error_name"], str) or not meta["error_name"]:
                raise ValueError("DBUS_ERROR_NAME_REQUIRED")
            message = call.new_method_error_literal(meta["error_name"], "")
    message.set_byte_order(byteorders[meta["byteorder"]])
    message.set_flags(Gio.DBusMessageFlags(meta["flags"]))
    message.set_serial(meta["serial"])
    if meta["reply_serial"] > 0:
        message.set_reply_serial(meta["reply_serial"])
    for key, setter in (("path", "set_path"), ("interface", "set_interface"), ("member", "set_member"),
                        ("destination", "set_destination"), ("sender", "set_sender")):
        if meta[key] is not None:
            getattr(message, setter)(meta[key])
    if meta["error_name"] is not None:
        message.set_error_name(meta["error_name"])
    if body is not None:
        message.set_body(body)
    return message


def dbus_full_message_reverse_profiles() -> dict:
    """Roundtrip four native message kinds through full projected headers/body."""
    flags = Gio.DBusMessageFlags.NONE
    call = Gio.DBusMessage.new_method_call("org.example.Target", "/org/example/Lab",
        "org.example.Lab", "Compute")
    call.set_serial(701)
    call.set_sender("org.example.Source")
    call.set_flags(flags)
    call.set_body(GLib.Variant("(is)", (7, "seven")))
    signal = Gio.DBusMessage.new_signal("/org/example/Lab", "org.example.Lab", "Changed")
    signal.set_serial(702)
    signal.set_sender("org.example.Source")
    signal.set_body(GLib.Variant("(s)", ("changed",)))
    return_context = Gio.DBusMessage.new_method_call("org.example.Source", "/org/example/Lab",
        "org.example.Lab", "ReturnContext")
    return_context.set_serial(703)
    return_context.set_sender("org.example.Target")
    method_return = return_context.new_method_reply()
    method_return.set_serial(704)
    method_return.set_body(GLib.Variant("(s)", ("returned",)))
    error_context = Gio.DBusMessage.new_method_call("org.example.Source", "/org/example/Lab",
        "org.example.Lab", "ErrorContext")
    error_context.set_serial(705)
    error_context.set_sender("org.example.Target")
    error_message = error_context.new_method_error_literal("org.example.Lab.Failure", "failure")
    error_message.set_serial(706)
    messages = [("METHOD_CALL", call), ("SIGNAL", signal),
        ("METHOD_RETURN", method_return), ("ERROR", error_message)]
    rows = []
    for name, message in messages:
        for byteorder_name, byteorder in (("little", Gio.DBusMessageByteOrder.LITTLE_ENDIAN),
                                           ("big", Gio.DBusMessageByteOrder.BIG_ENDIAN)):
            try:
                message.set_byte_order(byteorder)
                source_blob = message.to_blob(Gio.DBusCapabilityFlags.NONE)
                decoded = Gio.DBusMessage.new_from_blob(source_blob, Gio.DBusCapabilityFlags.NONE)
                projected = dbus_message_to_ir(decoded)
                payload = json.dumps(projected, ensure_ascii=False, sort_keys=True,
                    separators=(",", ":")).encode("utf-8")
                rebuilt = reconstruct_dbus_message_from_ir(payload, byteorder_name)
                rebuilt_blob = rebuilt.to_blob(Gio.DBusCapabilityFlags.NONE)
                reparsed = Gio.DBusMessage.new_from_blob(rebuilt_blob, Gio.DBusCapabilityFlags.NONE)
                rebuilt_ir = dbus_message_to_ir(reparsed)
                meta_equal = projected["metadata"] == rebuilt_ir["metadata"]
                body_equal = (projected["body"] == rebuilt_ir["body"])
                rows.append({"message_kind": name, "byteorder": byteorder_name,
                    "metadata_extracted": projected["metadata"], "metadata_preserved": meta_equal,
                    "body_type_and_values_preserved": body_equal,
                    "full_message_bytes_identical": source_blob == rebuilt_blob,
                    "source_blob_retained": False, "source_message_passed_to_reverse": False,
                    "status": "PASS" if meta_equal and body_equal and source_blob == rebuilt_blob else "MISMATCH"})
            except Exception as exc:
                rows.append({"message_kind": name, "byteorder": byteorder_name,
                    "status": "REFUSED", "diagnostic_type": type(exc).__name__,
                    "diagnostic": str(exc)[:240]})
    base_ir = dbus_message_to_ir(call)
    metadata_negative_cases = [
        ("unsupported_type", "message_type", 99, "DBUS_MESSAGE_TYPE_UNSUPPORTED"),
        ("non_integer_serial", "serial", True, "DBUS_MESSAGE_INTEGER_FIELD_TYPE_INVALID:serial"),
        ("zero_serial", "serial", 0, "DBUS_MESSAGE_SERIAL_INVALID"),
        ("unknown_byteorder", "byteorder", "network", "DBUS_MESSAGE_BYTEORDER_INVALID"),
        ("missing_call_path", "path", None, "DBUS_METHOD_CALL_REQUIRED_HEADER_MISSING"),
        ("mismatched_body_signature", "signature", "s", "DBUS_MESSAGE_BODY_SIGNATURE_MISMATCH"),
    ]
    metadata_constraints = []
    for case_name, field, value, expected in metadata_negative_cases:
        mutated = copy.deepcopy(base_ir)
        mutated["metadata"][field] = value
        try:
            reconstruct_dbus_message_from_full_ir(mutated)
            observed, diagnostic = "ACCEPTED", None
        except Exception as exc:
            observed, diagnostic = "REFUSED", str(exc)
        metadata_constraints.append({"case": case_name, "field": field, "expected": expected,
            "observed": observed, "diagnostic": diagnostic, "passed": observed == "REFUSED" and diagnostic == expected})
    handle_constraint = {"signature": "h", "glib_type_descriptor_valid": GLib.VariantType.string_is_valid("h"),
        "handle_value_constructed": False, "unix_fd_list_attached": False,
        "transport_performed": False, "qualification": "STRUCTURAL_HANDLE_TYPE_ONLY; FD RESOURCE AND TRANSPORT NOT QUALIFIED"}
    return {"schema": "IR_DBUS_FULL_MESSAGE_REVERSE_PROFILE_V1", "message_kinds": [name for name, _ in messages],
        "profiles": len(rows), "passed": sum(row["status"] == "PASS" for row in rows),
        "refused_or_mismatched": sum(row["status"] != "PASS" for row in rows),
        "metadata_fields": ["message_type", "flags", "serial", "reply_serial", "byteorder", "signature",
            "path", "interface", "member", "destination", "sender", "error_name"],
        "transport_performed": False, "service_method_invoked": False, "source_blob_retained": False,
        "rows": rows, "metadata_constraint_profiles": metadata_constraints,
        "metadata_constraint_profiles_passed": sum(row["passed"] for row in metadata_constraints),
        "handle_resource_constraint": handle_constraint,
        "limits": ["fixed synthetic messages only", "no transport state reconstructed",
            "unix fd handles are type-checked only and not transported",
            "optional/required header rules are tested only on these four message profiles"]}


def structural_transform_composition_profiles() -> dict:
    """Exercise parameterized tuple edits and their source-independent residual inverses."""
    original = GLib.Variant("((isb))", ((7, "seven", True),))
    source_tree = variant_to_ir(original)
    source_json = json.dumps(source_tree, ensure_ascii=False, sort_keys=True,
        separators=(",", ":")).encode("utf-8")
    replacement = variant_to_ir(GLib.Variant("u", 99))
    operations = [
        {"operation": "REMOVE", "index": 0},
        {"operation": "REMOVE", "index": 1},
        {"operation": "REMOVE", "index": 2},
        {"operation": "INSERT", "index": 1, "component": replacement},
        {"operation": "REPLACE", "index": 0, "component": replacement},
        {"operation": "PERMUTE", "index": 0, "permutation": [2, 0, 1]},
    ]
    rows = []
    for operation in operations:
        selection = {"parent_path": [0], **operation}
        try:
            target, residual, evidence = apply_tuple_structure_transform(source_json, selection)
            target_variant = ir_to_variant(json.loads(target.decode("utf-8")))
            # Native constructor validates the transformed candidate; this is not execution/transport.
            target_blob_rows = []
            for byteorder_name, byteorder in (("little", Gio.DBusMessageByteOrder.LITTLE_ENDIAN),
                                               ("big", Gio.DBusMessageByteOrder.BIG_ENDIAN)):
                msg = Gio.DBusMessage.new_method_call("org.example.Lab", "/org/example/Lab",
                    "org.example.Lab", "TransformProfile")
                msg.set_serial(900)
                msg.set_byte_order(byteorder)
                msg.set_body(target_variant)
                blob = msg.to_blob(Gio.DBusCapabilityFlags.NONE)
                parsed = Gio.DBusMessage.new_from_blob(blob, Gio.DBusCapabilityFlags.NONE)
                target_blob_rows.append({"byteorder": byteorder_name, "native_parse": "PASS",
                    "body_signature": parsed.get_body().get_type_string()})
            reconstructed = reverse_tuple_component_projection(target, residual)
            reconstructed_variant = ir_to_variant(json.loads(reconstructed.decode("utf-8")))
            rows.append({"operation": operation["operation"], "selection": operation,
                "status": "PASS" if reconstructed == source_json and reconstructed_variant.equal(original) else "MISMATCH",
                "inverse_arguments": ["target_ir_json", "residual_json"], "source_passed_to_inverse": False,
                "target_ir_sha256": evidence["target_ir_sha256"], "residual_sha256": evidence["residual_sha256"],
                "residual_bytes": len(residual), "residual_minimality": "NOT_ESTABLISHED",
                "target_native_validation": target_blob_rows,
                "type_and_value_reconstructed": reconstructed_variant.equal(original)})
        except Exception as exc:
            rows.append({"operation": operation["operation"], "status": "REFUSED",
                "diagnostic_type": type(exc).__name__, "diagnostic": str(exc)[:220]})

    # Compose two projections, then consume their residuals in reverse order.
    target_a, residual_a, _ = apply_tuple_structure_transform(source_json,
        {"operation": "REMOVE", "parent_path": [0], "index": 0})
    target_b, residual_b, _ = apply_tuple_structure_transform(target_a,
        {"operation": "PERMUTE", "parent_path": [0], "index": 0, "permutation": [1, 0]})
    intermediate = reverse_tuple_component_projection(target_b, residual_b)
    composed_reconstruction = reverse_tuple_component_projection(intermediate, residual_a)
    composition = {"sequence": ["REMOVE index 0", "PERMUTE [1,0]"],
        "inverse_sequence": ["reverse PERMUTE residual", "reverse REMOVE residual"],
        "source_independent_inverse": composed_reconstruction == source_json,
        "native_structure_equal": ir_to_variant(json.loads(composed_reconstruction.decode("utf-8"))).equal(original),
        "residuals_independently_serialized": True,
        "residual_count": 2, "status": "PASS" if composed_reconstruction == source_json else "MISMATCH"}

    singleton = GLib.Variant("((i))", ((5,),))
    singleton_ir = json.dumps(variant_to_ir(singleton), ensure_ascii=False, sort_keys=True,
        separators=(",", ":")).encode("utf-8")
    empty_target, _, _ = apply_tuple_structure_transform(singleton_ir,
        {"operation": "REMOVE", "parent_path": [0], "index": 0})
    try:
        empty_variant = ir_to_variant(json.loads(empty_target.decode("utf-8")))
        empty_message = Gio.DBusMessage.new_method_call("org.example.Lab", "/org/example/Lab",
            "org.example.Lab", "EmptyTupleBoundary")
        empty_message.set_body(empty_variant)
        empty_message.to_blob(Gio.DBusCapabilityFlags.NONE)
        empty_tuple_status = "UNEXPECTEDLY_ACCEPTED"
        empty_tuple_diagnostic = None
    except Exception as exc:
        empty_tuple_status = "NATIVE_GIO_DBUS_REFUSED"
        empty_tuple_diagnostic = str(exc)[:220]

    # Negative controls check target integrity, Boolean ordinals, and incomplete typed payloads.
    negative = []
    target, residual, _ = apply_tuple_structure_transform(source_json,
        {"operation": "REMOVE", "parent_path": [0], "index": 2})
    for case_name, bad_target, bad_residual, expected in (
        ("target_value_changed", target.replace(b"seven", b"other"), residual, "STRUCTURAL_TARGET_DIGEST_MISMATCH"),
        ("residual_missing_component", target, _mutate_structural_residual(residual,
            lambda payload: payload.pop("component")), "STRUCTURAL_RESIDUAL_FIELDS_INVALID"),
        ("boolean_ordinal", target, _mutate_structural_residual(residual,
            lambda payload: payload.__setitem__("original_index", False)), "RESIDUAL_ORDINAL_TYPE_INVALID"),
    ):
        try:
            reverse_tuple_component_projection(bad_target, bad_residual)
            observed = "ACCEPTED"
            diagnostic = None
        except Exception as exc:
            observed = "REFUSED"
            diagnostic = str(exc)
        negative.append({"case": case_name, "expected": expected, "observed": observed,
            "diagnostic": diagnostic, "passed": observed == "REFUSED" and diagnostic == expected})
    return {"schema": "IR_STRUCTURAL_TRANSFORMATION_COMPOSITION_PROFILE_V1",
        "operations_tested": len(operations), "operation_profiles_passed": sum(row["status"] == "PASS" for row in rows),
        "operation_profiles_refused_or_failed": sum(row["status"] != "PASS" for row in rows),
        "operations": rows, "composed_path": composition, "negative_controls": negative,
        "negative_controls_passed": sum(row["passed"] for row in negative),
        "empty_tuple_boundary": {"projection_created_structural_candidate": True,
            "native_glib_status": empty_tuple_status, "diagnostic": empty_tuple_diagnostic,
            "gvariant_value_constructed": "empty_variant" in locals(),
            "d_bus_tuple_validity": "REFUSED" if empty_tuple_status == "NATIVE_GIO_DBUS_REFUSED" else "NOT_QUALIFIED"},
        "source_or_blob_available_to_inverse": False, "transport_performed": False,
        "limits": ["one typed tuple profile", "synthetic edit operations only", "residual minimality not proved",
            "no equivalence claim for non-identity transforms"]}


def _mutate_structural_residual(residual: bytes, mutator) -> bytes:
    envelope = json.loads(residual.decode("utf-8"))
    payload = envelope["payload"]
    mutator(payload)
    envelope["payload_sha256"] = hashlib.sha256(json.dumps(payload, ensure_ascii=False,
        sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
    return json.dumps(envelope, ensure_ascii=False, sort_keys=True,
        separators=(",", ":")).encode("utf-8")


def active_grammar_intrinsic_reverse_profiles() -> dict:
    """Pass every prior 512-signature term through the existing IR Reverse organs."""
    pool, _ = active_grammar.grow_grammar(depth_limit=3, total_budget=512,
                                         per_production_budget=96)
    rows = []
    for signature, record in sorted(pool.items()):
        term = record["term"]
        value = active_grammar.witness(term)
        body_signature = "(" + signature + ")"
        contains_handle = "h" in signature
        for byteorder_name, byteorder in (("little", Gio.DBusMessageByteOrder.LITTLE_ENDIAN),
                                           ("big", Gio.DBusMessageByteOrder.BIG_ENDIAN)):
            try:
                original_body = GLib.Variant(body_signature, (value,))
                source_message = Gio.DBusMessage.new_method_call("org.example.Lab", "/org/example/Lab",
                    "org.example.ActiveGrammar", "IntrinsicReverse")
                source_message.set_byte_order(byteorder)
                source_message.set_body(original_body)
                source_blob = source_message.to_blob(Gio.DBusCapabilityFlags.NONE)
                decoded_message = Gio.DBusMessage.new_from_blob(source_blob, Gio.DBusCapabilityFlags.NONE)
                decoded_body = decoded_message.get_body()
                ir_tree = variant_to_ir(decoded_body)
                ir_payload = json.dumps(ir_tree, ensure_ascii=False, sort_keys=True,
                                        separators=(",", ":")).encode("utf-8")
                # The inverse receives only serialized IR and selected message byte order.
                rebuilt_message = reconstruct_dbus_message_from_ir(ir_payload, byteorder_name)
                rebuilt_blob = rebuilt_message.to_blob(Gio.DBusCapabilityFlags.NONE)
                final_message = Gio.DBusMessage.new_from_blob(rebuilt_blob, Gio.DBusCapabilityFlags.NONE)
                final_body = final_message.get_body()
                body_type_equal = decoded_body.get_type_string() == final_body.get_type_string()
                body_value_equal = decoded_body.equal(final_body)
                exact_message_bytes = source_blob == rebuilt_blob
                passed = body_type_equal and body_value_equal and exact_message_bytes
                rows.append({"signature": signature, "body_signature": body_signature,
                    "production": record["production"], "derivation_depth": term.depth,
                    "byteorder": byteorder_name, "contains_handle_type": contains_handle,
                    "type_preserved": body_type_equal, "value_and_order_preserved": body_value_equal,
                    "cardinality_preserved": decoded_body.n_children() == final_body.n_children(),
                    "typed_tree_preserved": body_type_equal and body_value_equal,
                    "ir_serialized_independently": True, "source_blob_retained": False,
                    "source_value_passed_to_reverse": False,
                    "body_bytes_identity": None,
                    "full_message_bytes_identity_for_fixed_headers": exact_message_bytes,
                    "header_contract": "fixed lab method-call fields recreated by the bounded constructor; not represented in projected IR",
                    "transport_qualified": False, "fd_transport_qualified": False if contains_handle else None,
                    "ir_sha256": hashlib.sha256(ir_payload).hexdigest(),
                    "source_blob_sha256": hashlib.sha256(source_blob).hexdigest(),
                    "reconstructed_blob_sha256": hashlib.sha256(rebuilt_blob).hexdigest(),
                    "status": "IR_INTRINSIC_RECONSTRUCTION_PASS" if passed else "IR_INTRINSIC_RECONSTRUCTION_MISMATCH"})
            except Exception as exc:
                rows.append({"signature": signature, "body_signature": body_signature,
                    "production": record["production"], "derivation_depth": term.depth,
                    "byteorder": byteorder_name, "contains_handle_type": contains_handle,
                    "ir_serialized_independently": False, "source_blob_retained": False,
                    "source_value_passed_to_reverse": False, "transport_qualified": False,
                    "status": "IR_INTRINSIC_RECONSTRUCTION_REFUSED",
                    "diagnostic_type": type(exc).__name__, "diagnostic": str(exc)[:240]})
    return {"schema": "IR_ACTIVE_DBUS_INTRINSIC_REVERSE_V2",
        "existing_projection": "variant_to_ir", "existing_reverse": "ir_to_variant",
        "reverse_constructor": "reconstruct_dbus_message_from_ir(ir_json, byteorder_name)",
        "unique_generated_signatures": len(pool), "signature_term_profiles": len(pool),
        "byteorder_profiles_per_term": 2, "profile_trials": len(rows),
        "intrinsic_reconstruction_passed": sum(row["status"] == "IR_INTRINSIC_RECONSTRUCTION_PASS" for row in rows),
        "intrinsic_reconstruction_refused": sum(row["status"] == "IR_INTRINSIC_RECONSTRUCTION_REFUSED" for row in rows),
        "full_message_byte_equal_profiles": sum(row.get("full_message_bytes_identity_for_fixed_headers") is True for row in rows),
        "profiles_with_handles": sum(row["contains_handle_type"] for row in rows),
        "profiles_without_handles": sum(not row["contains_handle_type"] for row in rows),
        "source_blob_retained": False, "source_value_passed_to_reverse": False,
        "message_sent_to_bus": False, "service_method_invoked": False,
        "header_metadata_general_reverse": "NOT_QUALIFIED; lab header recreated from a fixed constructor, not represented in projected IR",
        "rows": rows,
        "scope": "all 512 previous generated type signatures projected to serializable IR and reconstructed by existing organs, each under little and big endian; local blob parsing only, no transport claim"}


def balanced_generator_intrinsic_reverse_profiles(*, values_per_derivation: int = 2) -> dict:
    """Feed the balanced generator's serialized derivation records to existing Reverse organs."""
    derivations = active_grammar.grow_balanced_derivations(total_budget=512,
        per_production_depth_budget=64)
    rows = []
    for candidate in derivations:
        term = active_grammar._term_from_wire(candidate["term_wire"])
        # Candidate records, not a second signature generator, are the reverse input.
        if term.signature != candidate["signature"]:
            rows.append({"term_identity_sha256": candidate["term_identity_sha256"],
                "status": "GENERATOR_SIGNATURE_TERM_MISMATCH"})
            continue
        values = active_grammar.value_witnesses(term, limit=values_per_derivation)
        for value_index, value in enumerate(values):
            body_signature = "(" + candidate["signature"] + ")"
            for byteorder_name, byteorder in (("little", Gio.DBusMessageByteOrder.LITTLE_ENDIAN),
                                               ("big", Gio.DBusMessageByteOrder.BIG_ENDIAN)):
                try:
                    body = GLib.Variant(body_signature, (value,))
                    source = Gio.DBusMessage.new_method_call("org.example.Lab", "/org/example/Lab",
                        "org.example.ActiveGrammar", "IntrinsicReverse")
                    source.set_byte_order(byteorder)
                    source.set_serial(41)
                    source.set_body(body)
                    source_blob = source.to_blob(Gio.DBusCapabilityFlags.NONE)
                    decoded = Gio.DBusMessage.new_from_blob(source_blob, Gio.DBusCapabilityFlags.NONE)
                    decoded_body = decoded.get_body()
                    projected = variant_to_ir(decoded_body)
                    ir_payload = json.dumps(projected, ensure_ascii=False, sort_keys=True,
                        separators=(",", ":")).encode("utf-8")
                    rebuilt = reconstruct_dbus_message_from_ir(ir_payload, byteorder_name)
                    rebuilt.set_serial(41)
                    rebuilt_blob = rebuilt.to_blob(Gio.DBusCapabilityFlags.NONE)
                    parsed_rebuilt = Gio.DBusMessage.new_from_blob(rebuilt_blob, Gio.DBusCapabilityFlags.NONE)
                    reconstructed_body = parsed_rebuilt.get_body()
                    equal_type = decoded_body.get_type_string() == reconstructed_body.get_type_string()
                    equal_value = decoded_body.equal(reconstructed_body)
                    equal_blob = source_blob == rebuilt_blob
                    rows.append({"term_identity_sha256": candidate["term_identity_sha256"],
                        "derivation_tree": _wire_derivation_tree(candidate["term_wire"], candidate["production"]),
                        "signature": candidate["signature"], "production": candidate["production"],
                        "depth": candidate["depth"], "value_index": value_index,
                        "value_sha256": hashlib.sha256(json.dumps(_json_safe(value), ensure_ascii=False,
                            sort_keys=True, default=repr).encode("utf-8")).hexdigest(),
                        "byteorder": byteorder_name, "native_type_checked": True,
                        "native_value_constructed": True, "type_preserved": equal_type,
                        "value_and_order_preserved": equal_value,
                        "full_message_byte_equal_fixed_headers": equal_blob,
                        "source_value_passed_to_reverse": False, "source_blob_retained": False,
                        "fixed_header_reconstructed_from_ir": False,
                        "ir_projection_sha256": hashlib.sha256(ir_payload).hexdigest(),
                        "status": "PASS" if equal_type and equal_value and equal_blob else "MISMATCH"})
                except Exception as exc:
                    rows.append({"term_identity_sha256": candidate["term_identity_sha256"],
                        "signature": candidate["signature"], "production": candidate["production"],
                        "depth": candidate["depth"], "value_index": value_index,
                        "byteorder": byteorder_name, "source_value_passed_to_reverse": False,
                        "source_blob_retained": False, "status": "NATIVE_OR_REVERSE_REFUSED",
                        "diagnostic_type": type(exc).__name__, "diagnostic": str(exc)[:240]})
    return {"schema": "IR_BALANCED_GENERATOR_EXISTING_REVERSE_CONSUMPTION_V1",
        "input_contract": ["serialized derivation tree", "native signature", "native witness", "production provenance",
            "native grammar constraints", "selected byte order"],
        "generator": "grow_balanced_derivations", "projection": "existing variant_to_ir",
        "reverse": "existing ir_to_variant and reconstruct_dbus_message_from_ir",
        "generated_derivation_trees": len(derivations),
        "unique_signatures": len({row["signature"] for row in derivations}),
        "values_per_derivation_limit": values_per_derivation,
        "value_profile_count": len({(row["term_identity_sha256"], row["value_index"]) for row in rows}),
        "native_byteorder_trials": len(rows), "passed": sum(row["status"] == "PASS" for row in rows),
        "refused_or_mismatched": sum(row["status"] != "PASS" for row in rows),
        "source_blob_retained": False, "message_sent_to_bus": False,
        "rows": rows, "scope": "balanced derivation trees are passed directly into the existing reverse projection/reconstruction organs; local native blobs only"}


def _wire_derivation_tree(wire, production):
    return {"production": production, "kind": wire["kind"], "code": wire.get("code", ""),
        "children": [_wire_derivation_tree(child, "RECURSIVE_CHILD") for child in wire.get("children", [])]}


def _json_safe(value):
    if isinstance(value, GLib.Variant):
        return {"signature": value.get_type_string(), "value": _json_safe(value.unpack())}
    if isinstance(value, (bytes, bytearray)):
        return {"bytes_hex": bytes(value).hex()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    return value


def refine_automatically_valid_tuple_mutations() -> dict:
    """Qualify accepted tuple-tail mutations as structural projections with residuals."""
    pool, _ = active_grammar.grow_grammar(depth_limit=3, total_budget=512,
                                         per_production_budget=96)
    mutations = active_grammar.automatic_counterexamples(pool)
    valid = [row for row in mutations if row["mutation_rule"] == "REMOVE_FINAL_TUPLE_COMPONENT" and
             row["status"] == "MUTATION_STILL_VALID_UNDER_NATIVE_SIGNATURE_GRAMMAR"]
    rows = []
    for mutation in valid:
        base = pool.get(mutation["base_signature"])
        if base is None or base["term"].kind != "STRUCT" or len(base["term"].children) < 2:
            rows.append({**mutation, "status": "STRUCTURAL_ORIGIN_UNAVAILABLE"})
            continue
        original_term = base["term"]
        retained_children = original_term.children[:-1]
        removed_child = original_term.children[-1]
        if not retained_children:
            rows.append({**mutation, "status": "MUTATION_REFINEMENT_OUTSIDE_SUPPORTED_FRAGMENT",
                         "removed_child_kind": removed_child.kind})
            continue
        projected_term = active_grammar.TypeTerm("STRUCT", children=retained_children)
        if projected_term.signature != mutation["candidate_signature"]:
            rows.append({**mutation, "status": "TEXTUAL_AND_STRUCTURAL_MUTATION_DISAGREE",
                         "structural_candidate": projected_term.signature})
            continue
        source_value = active_grammar.witness(original_term)
        projected_value = source_value[:-1]
        residual_tail_value = source_value[-1]
        removed_component = GLib.Variant(removed_child.signature, residual_tail_value)
        removed_component_ir = variant_to_ir(removed_component)
        expected_original_body = GLib.Variant("(" + original_term.signature + ")", (source_value,))
        source_tree = variant_to_ir(expected_original_body)
        source_ir_json = json.dumps(source_tree, ensure_ascii=False, sort_keys=True,
            separators=(",", ":")).encode("utf-8")
        qualified_rows = []
        for byteorder_name, byteorder in (("little", Gio.DBusMessageByteOrder.LITTLE_ENDIAN),
                                           ("big", Gio.DBusMessageByteOrder.BIG_ENDIAN)):
            try:
                projected_body = GLib.Variant("(" + projected_term.signature + ")", (projected_value,))
                projected_message = Gio.DBusMessage.new_method_call("org.example.Lab", "/org/example/Lab",
                    "org.example.ActiveGrammar", "TupleProjection")
                projected_message.set_byte_order(byteorder)
                projected_message.set_body(projected_body)
                projected_blob = projected_message.to_blob(Gio.DBusCapabilityFlags.NONE)
                parsed_projection = Gio.DBusMessage.new_from_blob(projected_blob, Gio.DBusCapabilityFlags.NONE)
                target_tree = variant_to_ir(parsed_projection.get_body())
                target_json = json.dumps(target_tree, ensure_ascii=False, sort_keys=True,
                                         separators=(",", ":")).encode("utf-8")
                target_body_rebuilt = ir_to_variant(json.loads(target_json.decode("utf-8")))
                target_roundtrip = target_body_rebuilt.equal(parsed_projection.get_body())
                projected_ir_json, structural_residual, projection_evidence = project_tuple_component(
                    source_ir_json, {"parent_path": [0], "index": len(original_term.children) - 1})
                projected_ir_equal = projected_ir_json == target_json
                reconstructed_ir_json = reverse_tuple_component_projection(target_json, structural_residual)
                rebuilt_original_body = ir_to_variant(json.loads(reconstructed_ir_json.decode("utf-8")))
                rebuilt_message = Gio.DBusMessage.new_method_call("org.example.Lab", "/org/example/Lab",
                    "org.example.ActiveGrammar", "TupleProjection")
                rebuilt_message.set_byte_order(byteorder)
                rebuilt_message.set_body(rebuilt_original_body)
                rebuilt_blob = rebuilt_message.to_blob(Gio.DBusCapabilityFlags.NONE)
                parsed_rebuilt = Gio.DBusMessage.new_from_blob(rebuilt_blob, Gio.DBusCapabilityFlags.NONE)
                full_roundtrip = (expected_original_body.equal(parsed_rebuilt.get_body()) and
                                  rebuilt_blob == _message_blob_for_body(expected_original_body, byteorder))
                qualified_rows.append({"byteorder": byteorder_name,
                    "mutated_structure_native_valid": True, "projected_ir_reverse_pass": target_roundtrip,
                    "projected_ir_matches_native_projection": projected_ir_equal,
                    "projection_evidence": projection_evidence,
                    "structural_residual_sha256": hashlib.sha256(structural_residual).hexdigest(),
                    "structural_residual_bytes": len(structural_residual),
                    "inverse_arguments": ["target_ir_json", "structural_residual_json"],
                    "original_term_or_source_value_passed_to_inverse": False,
                    "removed_component_residual_type": removed_child.signature,
                    "original_type_reconstructed": parsed_rebuilt.get_body().get_type_string() == expected_original_body.get_type_string(),
                    "original_value_reconstructed": expected_original_body.equal(parsed_rebuilt.get_body()),
                    "source_blob_retained": False, "source_tuple_passed_to_inverse": False,
                    "residual_required_for_original": True, "equivalent_to_original_without_residual": False,
                    "roundtrip_pass": full_roundtrip})
            except Exception as exc:
                qualified_rows.append({"byteorder": byteorder_name, "roundtrip_pass": False,
                    "status": "NATIVE_REVERSE_REFUSED", "diagnostic_type": type(exc).__name__,
                    "diagnostic": str(exc)[:220]})
        rows.append({**mutation, "original_signature": original_term.signature,
            "structurally_projected_signature": projected_term.signature,
            "original_arity": len(original_term.children), "projected_arity": len(retained_children),
            "removed_component_signature": removed_child.signature,
            "removed_component_ir": removed_component_ir,
            "mutation_is_projection_not_equivalence": True, "native_profiles": qualified_rows,
            "status": "NATIVE_PROJECTION_AND_RESIDUAL_REVERSE_PASS" if all(row.get("roundtrip_pass") for row in qualified_rows)
                else "PROJECTION_REVERSE_PARTIAL_OR_REFUSED"})
    return {"schema": "IR_AUTOMATIC_TUPLE_MUTATION_REFINEMENT_V1",
        "mutations_total": len(mutations), "mutated_signatures_distinct": len({row["candidate_signature"] for row in mutations}),
        "valid_tuple_component_removals": len(valid), "structural_projection_profiles": len(rows),
        "native_byteorder_trials": sum(len(row.get("native_profiles", [])) for row in rows),
        "residual_reverse_passed": sum(row["status"] == "NATIVE_PROJECTION_AND_RESIDUAL_REVERSE_PASS" for row in rows),
        "knowledge_candidate": {"rule": "dropping a final field from a well-formed tuple may produce a different well-formed tuple when at least one field remains",
            "status": "FINITE_NATIVE_PROFILE_VALIDATED_NOT_UNIVERSAL",
            "inverse": "removed typed component plus position is necessary for this tested projection profile",
            "equivalence_claimed": False},
        "rows": rows, "message_sent_to_bus": False,
        "scope": "mutations derived from generated signatures, structurally checked against derivation terms and validated through existing GLib/Gio and IR reverse organs"}


def _message_blob_for_body(body, byteorder):
    message = Gio.DBusMessage.new_method_call("org.example.Lab", "/org/example/Lab",
        "org.example.ActiveGrammar", "TupleProjection")
    message.set_byte_order(byteorder)
    message.set_body(body)
    return message.to_blob(Gio.DBusCapabilityFlags.NONE)


def invalid_native_generations():
    generated = []
    for signature in ("(", "a", "a{sv", "?", "a{vv}", "a{sv}x"):
        valid = GLib.VariantType.string_is_valid(signature)
        if valid:
            try:
                GLib.Variant(signature, None)
                generated.append({"candidate": signature, "status": "UNEXPECTEDLY_CONSTRUCTED"})
            except Exception as exc:
                generated.append({"candidate": signature, "status": "NATIVE_GLIB_REFUSED_AS_VALUE",
                                  "diagnostic_type": type(exc).__name__, "diagnostic": str(exc)[:180]})
            continue
        generated.append({"candidate": signature, "status": "NATIVE_GLIB_TYPE_GRAMMAR_REFUSED",
                          "diagnostic": "GLib.VariantType.string_is_valid returned false"})
    for signature, values in (("(i)", ("not-an-integer",)), ("(ii)", (1,)), ("(s)", (None,))):
        try:
            GLib.Variant(signature, values)
            generated.append({"candidate": {"signature": signature, "values": str(values)},
                              "status": "UNEXPECTEDLY_CONSTRUCTED"})
        except Exception as exc:
            generated.append({"candidate": {"signature": signature, "values": str(values)},
                              "status": "NATIVE_GLIB_REFUSED", "diagnostic_type": type(exc).__name__,
                              "diagnostic": str(exc)[:180]})
    return generated


def extended_formation_profiles():
    """Exercise additional nested signature formations locally through GLib/Gio."""
    nested_dictionary = {"entry": GLib.Variant("i", 3), "enabled": GLib.Variant("b", True)}
    cases = [
        ("nested_array_structures", "(a(is))", ([(1, "one"), (2, "two")],)),
        ("dictionary_of_struct_arrays", "(a{sa(ii)})", ({"pair": [(1, 2), (3, 4)]},)),
        ("array_of_variants", "(av)", ([GLib.Variant("i", 5), GLib.Variant("s", "five")],)),
        ("nested_variant", "(v)", (GLib.Variant("v", GLib.Variant("s", "nested")),)),
        ("dictionary_of_variants", "(a{sv})", (nested_dictionary,)),
        ("nested_tuple_dictionary", "((a{sv}(is)))", ((nested_dictionary, (7, "seven")),)),
    ]
    results = []
    for byteorder_name, byteorder in (("little", Gio.DBusMessageByteOrder.LITTLE_ENDIAN),
                                      ("big", Gio.DBusMessageByteOrder.BIG_ENDIAN)):
        for name, signature, values in cases:
            try:
                body = GLib.Variant(signature, values)
                message = Gio.DBusMessage.new_method_call("org.example.Lab", "/org/example/Lab",
                    "org.example.Lab.Formation", "NestedRoundTrip")
                message.set_byte_order(byteorder)
                message.set_body(body)
                blob = message.to_blob(Gio.DBusCapabilityFlags.NONE)
                parsed = Gio.DBusMessage.new_from_blob(blob, Gio.DBusCapabilityFlags.NONE)
                ir = variant_to_ir(body)
                rebuilt_body = ir_to_variant(ir)
                rebuilt = Gio.DBusMessage.new_method_call("org.example.Lab", "/org/example/Lab",
                    "org.example.Lab.Formation", "NestedRoundTrip")
                rebuilt.set_byte_order(byteorder)
                rebuilt.set_body(rebuilt_body)
                rebuilt_blob = rebuilt.to_blob(Gio.DBusCapabilityFlags.NONE)
                parsed_ir = Gio.DBusMessage.new_from_blob(rebuilt_blob, Gio.DBusCapabilityFlags.NONE)
                passed = body.equal(parsed.get_body()) and body.equal(parsed_ir.get_body()) and blob == rebuilt_blob
                results.append({"case": name, "signature": signature, "byteorder": byteorder_name,
                    "native_parse_equal": body.equal(parsed.get_body()),
                    "ir_intrinsic_rebuild_equal": body.equal(parsed_ir.get_body()),
                    "binary_equal": blob == rebuilt_blob,
                    "status": "NATIVE_AND_IR_ROUNDTRIP_PASS" if passed else "ROUNDTRIP_MISMATCH"})
            except Exception as exc:
                results.append({"case": name, "signature": signature, "byteorder": byteorder_name,
                    "status": "NATIVE_FIXTURE_REFUSED", "diagnostic_type": type(exc).__name__,
                    "diagnostic": str(exc)[:240]})
    invalid = []
    for signature, values in (("((ii))", ((1,),)), ("(a{is})", ({"key": 1},)),
                              ("(a(ii))", ([(1,)],)), ("(av)", (["not-a-variant"],))):
        try:
            GLib.Variant(signature, values)
            invalid.append({"signature": signature, "status": "UNEXPECTEDLY_ACCEPTED"})
        except Exception as exc:
            invalid.append({"signature": signature, "status": "NATIVE_GLIB_REFUSED",
                            "diagnostic_type": type(exc).__name__, "diagnostic": str(exc)[:200]})
    return {"profiles_run": len(results), "passed": sum(r["status"] == "NATIVE_AND_IR_ROUNDTRIP_PASS" for r in results),
            "records": results, "invalid_candidates": invalid,
            "invalid_refused": sum(r["status"] == "NATIVE_GLIB_REFUSED" for r in invalid),
            "message_sent_to_bus": False, "service_method_invoked": False,
            "scope": "additional nested D-Bus body signatures in local Gio message objects; little/big endian; no transport"}


def generated_recursive_profiles():
    """Generate bounded recursive signature/value combinations and native negatives."""
    # Production rules compose primitive seeds into scalar fields, arrays,
    # two-field records, arrays of records, and arrays of arrays.
    seed_types = [("i", 7), ("s", "seed"), ("b", True), ("u", 9)]
    generated: dict[str, tuple[str, tuple]] = {}
    productions = []

    def add(rule: str, signature: str, values: tuple) -> None:
        generated.setdefault(signature, (rule, values))

    for type_code, value in seed_types:
        add("BODY_SCALAR", f"({type_code})", (value,))
    for type_code, value in seed_types:
        add("ARRAY_OF_SCALAR", f"(a{type_code})", ([value, value],))
    for left_index, (left_type, left_value) in enumerate(seed_types):
        for right_type, right_value in seed_types[left_index + 1:]:
            record_type = f"({left_type}{right_type})"
            record_value = (left_value, right_value)
            add("TUPLE_OF_TWO_SCALARS", f"({record_type})", (record_value,))
            add("ARRAY_OF_RECORDS", f"(a{record_type})", ([record_value, record_value],))
    for type_code, value in seed_types[:2]:
        add("ARRAY_OF_ARRAYS", f"(aa{type_code})", ([[value, value], [value]],))
    for array_type, array_value, scalar_type, scalar_value in (
            ("i", 7, "s", "tag"), ("s", "seed", "i", 9)):
        record_type = f"(a{array_type}{scalar_type})"
        add("RECORD_CONTAINING_ARRAY_AND_SCALAR", f"({record_type})",
            (([array_value, array_value], scalar_value),))
    add("ARRAY_OF_VARIANTS", "(av)",
        ([GLib.Variant("i", 7), GLib.Variant("s", "seven")],))
    add("DICTIONARY_STRING_TO_VARIANT", "(a{sv})",
        ({"enabled": GLib.Variant("b", True), "count": GLib.Variant("u", 2)},))
    candidates = [(signature, values, rule) for signature, (rule, values) in generated.items()]
    productions = sorted({rule for _, _, rule in candidates})
    records = []
    for byteorder_name, byteorder in (("little", Gio.DBusMessageByteOrder.LITTLE_ENDIAN),
                                      ("big", Gio.DBusMessageByteOrder.BIG_ENDIAN)):
        for signature, values, rule in candidates:
            try:
                original = GLib.Variant(signature, values)
                message = Gio.DBusMessage.new_method_call("org.example.Lab", "/org/example/Lab",
                    "org.example.Lab.Generated", "GeneratedRoundTrip")
                message.set_byte_order(byteorder)
                message.set_body(original)
                blob = message.to_blob(Gio.DBusCapabilityFlags.NONE)
                tree = variant_to_ir(original)
                rebuilt_body = ir_to_variant(tree)
                rebuilt = Gio.DBusMessage.new_method_call("org.example.Lab", "/org/example/Lab",
                    "org.example.Lab.Generated", "GeneratedRoundTrip")
                rebuilt.set_byte_order(byteorder)
                rebuilt.set_body(rebuilt_body)
                rebuilt_blob = rebuilt.to_blob(Gio.DBusCapabilityFlags.NONE)
                parsed = Gio.DBusMessage.new_from_blob(rebuilt_blob, Gio.DBusCapabilityFlags.NONE)
                passed = original.equal(parsed.get_body()) and blob == rebuilt_blob
                records.append({"signature": signature, "production": rule, "byteorder": byteorder_name,
                    "container_nesting_depth": max(0, signature.count("a") + signature.count("(") - 1),
                    "body_type_preserved": original.get_type_string() == parsed.get_body().get_type_string(),
                    "value_preserved": original.equal(parsed.get_body()),
                    "bytes_equal": blob == rebuilt_blob, "source_blob_retained": False,
                    "status": "GENERATED_RECURSIVE_ROUNDTRIP_PASS" if passed else "ROUNDTRIP_MISMATCH"})
            except Exception as exc:
                records.append({"signature": signature, "production": rule, "byteorder": byteorder_name,
                    "status": "GENERATOR_OR_NATIVE_REFUSAL", "diagnostic_type": type(exc).__name__,
                    "diagnostic": str(exc)[:220]})
    invalids = [
        ("(i)", ("not-int",)), ("(a(is))", ([(1,)],)),
        ("(a{sv})", ({"x": "not-variant"},)), ("((is))", ((1,),)),
        ("(a(ii))", ([(1, 2, 3)],)), ("(av)", (["not-variant"],)),
    ]
    negative_records = []
    for signature, values in invalids:
        try:
            GLib.Variant(signature, values)
            negative_records.append({"signature": signature, "status": "UNEXPECTEDLY_ACCEPTED"})
        except Exception as exc:
            negative_records.append({"signature": signature, "status": "NATIVE_GLIB_REFUSED",
                "diagnostic_type": type(exc).__name__, "diagnostic": str(exc)[:220]})
    return {"generator": "bounded_recursive_signature_productions_v1", "max_depth": 3,
        "production_rules": productions,
        "generated_valid_candidates": len(candidates), "endian_profiles": len(records),
        "passed": sum(item["status"] == "GENERATED_RECURSIVE_ROUNDTRIP_PASS" for item in records),
        "records": records, "invalid_candidates_generated": len(negative_records),
        "invalid_refused": sum(item["status"] == "NATIVE_GLIB_REFUSED" for item in negative_records),
        "invalid_records": negative_records, "native_engine": "GLib.Variant + Gio.DBusMessage",
        "message_sent_to_bus": False, "source_blob_retained": False,
        "scope": "bounded generated structures, values, local native serialization and parse; not a universal D-Bus grammar proof"}


def run_profile():
    records = []
    intrinsic_reverse_records = []
    for byteorder_name, byteorder in (("little", Gio.DBusMessageByteOrder.LITTLE_ENDIAN),
                                      ("big", Gio.DBusMessageByteOrder.BIG_ENDIAN)):
        for case, signature, values in samples():
            try:
                message = Gio.DBusMessage.new_method_call("org.example.Lab", "/org/example/Lab",
                                                           "org.example.Lab.Profile", "RoundTrip")
                message.set_byte_order(byteorder)
                body = GLib.Variant(signature, values)
                message.set_body(body)
                blob = message.to_blob(Gio.DBusCapabilityFlags.NONE)
                rebuilt = Gio.DBusMessage.new_from_blob(blob, Gio.DBusCapabilityFlags.NONE)
                rebuilt_blob = rebuilt.to_blob(Gio.DBusCapabilityFlags.NONE)
                rebuilt_body = rebuilt.get_body()
                passed = body.equal(rebuilt_body) and blob == rebuilt_blob
                ir_body = variant_to_ir(body)
                reconstructed_body = ir_to_variant(ir_body)
                rebuilt_message = Gio.DBusMessage.new_method_call("org.example.Lab", "/org/example/Lab",
                                                                   "org.example.Lab.Profile", "RoundTrip")
                rebuilt_message.set_byte_order(byteorder)
                rebuilt_message.set_body(reconstructed_body)
                intrinsic_blob = rebuilt_message.to_blob(Gio.DBusCapabilityFlags.NONE)
                intrinsic_parse = Gio.DBusMessage.new_from_blob(intrinsic_blob, Gio.DBusCapabilityFlags.NONE)
                intrinsic_pass = (body.equal(intrinsic_parse.get_body()) and blob == intrinsic_blob)
                intrinsic_reverse_records.append({"case": case, "signature": signature, "byteorder": byteorder_name,
                                                  "body_equal_after_ir_reconstruction": body.equal(intrinsic_parse.get_body()),
                                                  "message_bytes_equal_after_ir_reconstruction": blob == intrinsic_blob,
                                                  "ir_tree_sha256": hashlib.sha256(json.dumps(ir_body, sort_keys=True,
                                                      ensure_ascii=False, separators=(",", ":")).encode()).hexdigest(),
                                                  "source_blob_retained_in_ir": False,
                                                  "status": "INTRINSIC_IR_REVERSE_PASS" if intrinsic_pass else "INTRINSIC_IR_REVERSE_MISMATCH"})
                records.append({"case": case, "signature": signature, "byteorder": byteorder_name,
                                "body_type_after_parse": rebuilt_body.get_type_string(),
                                "input_body_equals_parsed_body": body.equal(rebuilt_body),
                                "message_bytes_roundtrip_exact": blob == rebuilt_blob,
                                "blob_length": len(blob), "blob_sha256": hashlib.sha256(blob).hexdigest(),
                                "status": "NATIVE_GIO_PROFILE_PASS" if passed else "FAIL"})
            except Exception as exc:
                records.append({"case": case, "signature": signature, "byteorder": byteorder_name,
                                "status": "FIXTURE_CONSTRUCTION_REFUSED", "reason": f"{type(exc).__name__}:{exc}"})
    seed = Gio.DBusMessage.new_method_call("org.example.Lab", "/org/example/Lab", "org.example.Lab.Profile", "RoundTrip")
    seed.set_body(GLib.Variant("(u)", (17,)))
    seed_blob = seed.to_blob(Gio.DBusCapabilityFlags.NONE)
    negative_profiles = []
    invalid_cases = [("invalid_message_type", 1, 0), ("invalid_endianness_marker", 0, ord("?")),
                     ("invalid_protocol_version", 3, 2)]
    for case, offset, replacement in invalid_cases:
        altered = bytearray(seed_blob)
        altered[offset] = replacement
        try:
            Gio.DBusMessage.new_from_blob(bytes(altered), Gio.DBusCapabilityFlags.NONE)
            negative_profiles.append({"case": case, "status": "UNEXPECTEDLY_ACCEPTED"})
        except Exception as exc:
            negative_profiles.append({"case": case, "status": "NATIVE_GIO_REFUSED",
                                      "diagnostic_type": type(exc).__name__, "diagnostic": str(exc)[:240]})
    try:
        Gio.DBusMessage.new_from_blob(seed_blob[:-1], Gio.DBusCapabilityFlags.NONE)
        negative_profiles.append({"case": "truncated_message_blob", "status": "UNEXPECTEDLY_ACCEPTED"})
    except Exception as exc:
        negative_profiles.append({"case": "truncated_message_blob", "status": "NATIVE_GIO_REFUSED",
                                  "diagnostic_type": type(exc).__name__, "diagnostic": str(exc)[:240]})
    generated_invalid = invalid_native_generations()
    extended = extended_formation_profiles()
    recursive = generated_recursive_profiles()
    recursive_constraints = recursive_structural_constraint_profiles()
    native_refused_statuses = {"NATIVE_GLIB_REFUSED", "NATIVE_GLIB_REFUSED_AS_VALUE",
                               "NATIVE_GLIB_TYPE_GRAMMAR_REFUSED"}
    return {"schema": "P1_DBUS_GIO_BINARY_REPRESENTATION_PROFILE_V1", "native_engine": "Gio.DBusMessage",
            "gio_version": "2.0", "profiles": records,
            "profiles_run": len(records), "passed": sum(r["status"].endswith("PASS") for r in records),
            "intrinsic_reverse": {"profiles_run": len(intrinsic_reverse_records),
                                  "passed": sum(r["status"] == "INTRINSIC_IR_REVERSE_PASS" for r in intrinsic_reverse_records),
                                  "records": intrinsic_reverse_records,
                                  "contract": "native typed values -> recursive candidate IR tree -> new Gio.Variant/message -> native parse",
                                  "source_blob_retained": False},
            "generated_structures": {"candidate_count": len(generated_invalid),
                                      "native_refused": sum(r["status"] in native_refused_statuses for r in generated_invalid),
                                      "records": generated_invalid},
            "negative_profiles": negative_profiles,
            "extended_formation_profiles": extended,
            "recursive_generation": recursive,
            "recursive_structural_constraints": recursive_constraints,
            "negative_refused": sum(r["status"] == "NATIVE_GIO_REFUSED" for r in negative_profiles),
            "message_sent_to_bus": False, "service_method_invoked": False,
            "scope": "local D-Bus message marshalling and parse roundtrip only; no service behavior claim",
            "losses_or_unknowns": ["body bytes are qualified for listed signatures only",
                                   "header serial/transport correlation is not tested",
                                   "platform-specific native Gio build and version scope applies"]}


if __name__ == "__main__":
    print(json.dumps(run_profile(), ensure_ascii=False, sort_keys=True))
