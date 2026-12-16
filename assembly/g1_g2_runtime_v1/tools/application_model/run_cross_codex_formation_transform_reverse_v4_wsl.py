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

C2_NAME = "P1_TRANSLATOR_CODEX2_TYPED_LAW_CAPITALIZATION_AND_GENERATIVE_CONVERGENCE_20261215.zip"
C2_SHA = "fd0ed15c60ba9f3c8879f7f82b4606e7a210ad095a317c24bda88374160ef4ad"
C2_MEMBER = "codex2_tinygrad_reverse/obsidia_codex2/binary_representation.py"


def load_c2(path: Path):
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != C2_SHA:
        raise ValueError("CODEX2_ARCHIVE_SHA256_MISMATCH")
    with zipfile.ZipFile(path) as archive:
        if len(archive.namelist()) != 640 or archive.testzip() is not None:
            raise ValueError("CODEX2_ARCHIVE_ENTRY_OR_CRC_MISMATCH")
        source = archive.read(C2_MEMBER)
    temp = tempfile.TemporaryDirectory(prefix="codex1-c2-v4-readonly-")
    module_path = Path(temp.name) / "binary_representation.py"
    module_path.write_bytes(source)
    spec = importlib.util.spec_from_file_location("codex2_binary_law_v4_readonly", module_path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return temp, module, digest


def main() -> int:
    if len(sys.argv) != 4:
        raise SystemExit("usage: run_cross_codex_formation_transform_reverse_v4_wsl.py C2_ZIP STORED_INTROSPECTION_XML OUTPUT_JSON")
    c2_path, xml_path, output_path = map(Path, sys.argv[1:])
    temp, c2, c2_digest = load_c2(c2_path)
    try:
        raw_xml = xml_path.read_bytes()
        xml_text = raw_xml.decode("utf-8")
        node = Gio.DBusNodeInfo.new_for_xml(xml_text)
        iface = next(item for item in node.interfaces if item.name == "org.freedesktop.DBus")
        method = next(item for item in iface.methods if item.name == "RequestName")
        args = [{"name": arg.name or f"arg_{i}", "signature": arg.signature}
                for i, arg in enumerate(method.in_args or [])]
        if [arg["signature"] for arg in args] != ["s", "u"]:
            raise ValueError("STORED_NATIVE_METHOD_SIGNATURE_CHANGED")
        param_records = [{"name": arg["name"], "type": arg["signature"]} for arg in args]
        source_signature = "".join(arg["signature"] for arg in args)
        source_values = ("org.example.Codex1.Lab", 1)
        source_body = GLib.Variant("(" + source_signature + ")", source_values)
        if not GLib.VariantType.new("(" + source_signature + ")").is_definite():
            raise ValueError("NATIVE_SOURCE_SIGNATURE_REFUSED")

        cardinality = len(param_records)
        predicate = c2.pred("cardinality_is", "parameters", cardinality)
        truth = c2.evaluate(predicate, {"parameters": param_records})
        if truth is not c2.Truth.TRUE:
            raise ValueError("CODEX2_FORMATION_PRECONDITION_NOT_TRUE")
        encoded = c2.encode_unsigned(cardinality, width=16, byteorder="little")
        decoded = c2.decode_unsigned(encoded, width=16, byteorder="little")
        postcondition = c2.evaluate(c2.pred("eq", c2.var("cardinality"), c2.lit(cardinality)),
            {"cardinality": decoded})
        if postcondition is not c2.Truth.TRUE:
            raise ValueError("CODEX2_CARDINALITY_POSTCONDITION_NOT_TRUE")

        source_ir = reverse.variant_to_ir(source_body)
        source_json = json.dumps(source_ir, ensure_ascii=False, sort_keys=True,
            separators=(",", ":")).encode("utf-8")
        target_json, residual, evidence = reverse.project_tuple_component(source_json,
            {"parent_path": [], "index": decoded - 1})
        target = reverse.ir_to_variant(json.loads(target_json))
        restored_ir = reverse.reverse_tuple_component_projection(target_json, residual)
        restored = reverse.ir_to_variant(json.loads(restored_ir))
        local = Gio.DBusMessage.new_method_call("org.example.Lab", "/org/example/Lab",
            "org.example.Lab", "Codex1Codex2V4")
        local.set_serial(951)
        local.set_body(restored)
        blob = local.to_blob(Gio.DBusCapabilityFlags.NONE)
        parsed = Gio.DBusMessage.new_from_blob(blob, Gio.DBusCapabilityFlags.NONE)
        report = {"schema": "IR_CROSS_CODEX_EXECUTABLE_COMPOSITION_V4",
            "codex2_archive": {"name": C2_NAME, "sha256": c2_digest, "entries": 640,
                "crc": "PASS", "opened_read_only": True, "worktree_modified": False},
            "formation_source": {"artifact": xml_path.name,
                "sha256": hashlib.sha256(raw_xml).hexdigest(),
                "parser": "Gio.DBusNodeInfo.new_for_xml", "native_parse": "PASS",
                "interface": iface.name, "member": method.name,
                "parameter_contract": param_records, "signature": source_signature,
                "method_invoked": False},
            "shared_organ_consumption": {"codex2_predicate": "cardinality_is(parameters, 2)",
                "predicate_result": truth.value, "codex2_codec": "encode_unsigned/decode_unsigned",
                "codec_width": 16, "byteorder": "little", "encoded_hex": encoded.hex(),
                "decoded_cardinality": decoded, "postcondition": postcondition.value,
                "domain_contract_kept_distinct": True},
            "formation": {"native_source_signature": source_body.get_type_string(),
                "ordered_parameter_count": cardinality, "candidate_formed": True},
            "transformation": {"existing_codex1_law": "REMOVE_TUPLE_COMPONENT",
                "index_selected_from_decoded_cardinality": decoded - 1,
                "target_signature": target.get_type_string(), "native_glib_value_constructed": True},
            "reverse": {"arguments": ["target_ir_json", "independent_residual_json"],
                "source_or_blob_passed_to_inverse": False,
                "source_independent": restored.equal(source_body),
                "native_gio_reparse_equal": parsed.get_body().equal(source_body),
                "target_sha256": evidence["target_ir_sha256"],
                "residual_sha256": evidence["residual_sha256"],
                "residual_minimality": "NOT_ESTABLISHED"},
            "transport_performed": False, "business_method_invoked": False,
            "qualification": "BOUNDED_CROSS_CODEX_FORMATION_CODEC_TRANSFORM_REVERSE_CANDIDATE",
            "open": ["not a unified Codex1/Codex2 rule registry", "no universal D-Bus type-domain claim",
                "Lean model does not establish Python runtime conformance"]}
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
                               encoding="utf-8")
        print(json.dumps({"predicate": truth.value, "codec_postcondition": postcondition.value,
            "source_independent_reverse": restored.equal(source_body),
            "native_gio_reparse": parsed.get_body().equal(source_body), "status": report["qualification"]},
            sort_keys=True))
        return int(not (restored.equal(source_body) and parsed.get_body().equal(source_body)))
    finally:
        temp.cleanup()


if __name__ == "__main__":
    raise SystemExit(main())
