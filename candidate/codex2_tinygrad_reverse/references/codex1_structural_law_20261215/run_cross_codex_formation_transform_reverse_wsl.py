from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import zipfile

import gi
gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib

import active_dbus_grammar_acquisition_wsl as grammar
import dbus_binary_representation_profile_wsl as reverse

C2_NAME = "P1_TRANSLATOR_CODEX2_NATIVE_CONSTRAINT_LEARNING_AND_ACTIVE_LAW_CONVERGENCE_20261215.zip"
C2_SHA = "fd766ab20f9917ba7137875f46e1ca2a293b0c5d21ab352cc9f22deda3e5eedb"
C2_MEMBER = "codex2_tinygrad_reverse/obsidia_codex2/binary_representation.py"


def load_c2(path: Path):
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != C2_SHA:
        raise ValueError("CODEX2_ARCHIVE_SHA256_MISMATCH")
    with zipfile.ZipFile(path) as archive:
        if archive.testzip() is not None:
            raise ValueError("CODEX2_ARCHIVE_CRC_FAILURE")
        source = archive.read(C2_MEMBER)
    temp = tempfile.TemporaryDirectory(prefix="codex1-c2-law-readonly-")
    module_path = Path(temp.name) / "binary_representation.py"
    module_path.write_bytes(source)
    spec = importlib.util.spec_from_file_location("codex2_binary_law_readonly", module_path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return temp, module, digest


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit("usage: run_cross_codex_formation_transform_reverse_wsl.py OUTPUT_JSON")
    c2_path = Path("/mnt/c/Users/User/Downloads") / C2_NAME
    temp, c2, c2_digest = load_c2(c2_path)
    try:
        acquired = grammar.acquire_fixed_session_bus_introspection()
        iface = next(item for item in Gio.DBusNodeInfo.new_for_xml(acquired["raw_xml"]).interfaces
                     if item.name == "org.freedesktop.DBus")
        method = next(item for item in iface.methods if item.name == "RequestName")
        args = [{"name": arg.name, "signature": arg.signature} for arg in (method.in_args or [])]
        if [arg["signature"] for arg in args] != ["s", "u"]:
            raise ValueError("AUTHENTIC_METHOD_SIGNATURE_CHANGED")
        values = ("org.example.Codex1.Lab", 1)
        source_signature = "".join(arg["signature"] for arg in args)
        source_body = GLib.Variant("(" + source_signature + ")", values)
        native_source_type = GLib.VariantType.new("(" + source_signature + ")")
        if not native_source_type.is_definite() or not GLib.Variant.is_signature(source_signature):
            raise ValueError("NATIVE_SOURCE_SIGNATURE_REFUSED")

        param_records = [{"name": arg["name"], "type": arg["signature"]} for arg in args]
        cardinality_predicate = c2.pred("cardinality_is", "parameters", 2)
        formation_env = {"parameters": param_records}
        formation_truth = c2.evaluate(cardinality_predicate, formation_env)
        if formation_truth is not c2.Truth.TRUE:
            raise ValueError("CODEX2_FORMATION_PRECONDITION_NOT_TRUE")
        encoded_count = c2.encode_unsigned(len(param_records), width=16, byteorder="little")
        decoded_count = c2.decode_unsigned(encoded_count, width=16, byteorder="little")
        count_equality = c2.evaluate(c2.pred("eq", c2.var("cardinality"), c2.lit(len(param_records))),
                                     {"cardinality": decoded_count})
        if count_equality is not c2.Truth.TRUE:
            raise ValueError("CODEX2_CARDINALITY_TRANSFORM_POSTCONDITION_NOT_TRUE")

        source_ir = reverse.variant_to_ir(source_body)
        source_json = json.dumps(source_ir, ensure_ascii=False, sort_keys=True,
            separators=(",", ":")).encode("utf-8")
        # A true predicate selects the parameterized last-component projection rule.
        target_json, residual, projection_evidence = reverse.project_tuple_component(source_json,
            {"parent_path": [], "index": decoded_count - 1})
        target_body = reverse.ir_to_variant(json.loads(target_json.decode("utf-8")))
        target_valid = GLib.VariantType.new(target_body.get_type_string()).is_definite()
        reconstructed_ir = reverse.reverse_tuple_component_projection(target_json, residual)
        reconstructed_body = reverse.ir_to_variant(json.loads(reconstructed_ir.decode("utf-8")))
        source_equal = reconstructed_body.equal(source_body)
        # The reconstructed body is parsed by Gio through a local synthetic message, never sent.
        local = Gio.DBusMessage.new_method_call("org.example.Lab", "/org/example/Lab",
            "org.example.Lab", "ComposedProfile")
        local.set_serial(950)
        local.set_body(reconstructed_body)
        blob = local.to_blob(Gio.DBusCapabilityFlags.NONE)
        reparsed = Gio.DBusMessage.new_from_blob(blob, Gio.DBusCapabilityFlags.NONE)
        native_reverse_valid = reparsed.get_body().equal(source_body)
        result = {"schema": "IR_CROSS_CODEX_EXECUTABLE_COMPOSITION_V3",
            "codex2_archive": {"name": C2_NAME, "sha256": c2_digest, "crc": "PASS", "read_only": True,
                "worktree_modified": False},
            "authentic_formation_source": {"bus": "SESSION", "service": "org.freedesktop.DBus",
                "object_path": "/org/freedesktop/DBus", "introspection_method": "Introspect",
                "interface": iface.name, "method": method.name, "parameters": param_records,
                "source_signature": source_signature, "native_contract_parsed": True,
                "operation_invoked": False},
            "pipeline": ["native Introspect contract", "typed parameter records", "Codex2 cardinality predicate",
                "Codex2 uint16 encoding and decoding", "predicate-selected tuple projection", "typed IR target and residual",
                "source-independent structural reverse", "native GLib/Gio reconstruction validation"],
            "formation": {"native_source_body_type": source_body.get_type_string(),
                "native_signature_valid": True, "parameter_count": len(param_records),
                "codex2_cardinality_predicate": formation_truth.value},
            "transformation": {"codec": "Codex2 encode_unsigned/decode_unsigned width=16 little-endian",
                "encoded_hex": encoded_count.hex(), "decoded_cardinality": decoded_count,
                "postcondition": count_equality.value, "selected_rule": "REMOVE_TUPLE_COMPONENT at index cardinality-1",
                "target_body_type": target_body.get_type_string(), "target_native_type_valid": target_valid},
            "reverse": {"arguments": ["target_ir_json", "residual_json"], "source_or_blob_passed": False,
                "source_independent": True, "source_body_equal_after_reverse": source_equal,
                "native_gio_reparse_equal": native_reverse_valid,
                "target_sha256": projection_evidence["target_ir_sha256"],
                "residual_sha256": projection_evidence["residual_sha256"],
                "residual_minimality": "NOT_ESTABLISHED"},
            "qualification": "PROFILE_QUALIFIED_FOR_THIS_NATIVE_INTROSPECTION_METHOD_AND_TYPED_FIXTURE",
            "open": ["not a general Codex1/Codex2 rule registry unification", "method invocation not tested",
                "no message sent to the bus", "no universal D-Bus type-domain claim"]}
        out = Path(sys.argv[1])
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"formation_predicate": formation_truth.value, "decoded_cardinality": decoded_count,
            "target_type": target_body.get_type_string(), "source_independent_reverse": source_equal,
            "native_gio_reparse": native_reverse_valid, "status": result["qualification"]}, sort_keys=True))
        return int(not (source_equal and native_reverse_valid and target_valid))
    finally:
        temp.cleanup()


if __name__ == "__main__":
    raise SystemExit(main())
