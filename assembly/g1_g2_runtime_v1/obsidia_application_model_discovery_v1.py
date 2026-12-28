"""Bounded, read-only discovery adapters for native application models.

Discovery and description never instantiate COM servers or invoke discovered
members.  The only D-Bus calls exposed here are fixed read-only methods on the
bus daemon (ListNames and GetId), suitable for a local lab receipt.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from obsidia_ir_l2_v1 import IR_SOURCE_CONTRACT, IR_SOURCE_SPEC_SHA256, IR_TOKENS, decode_ir_to_value, encode_json_text_to_ir


MAX_DBUS_XML_BYTES = 1_000_000
_APPLICATION_OPERATIONAL_CONTRACT = Path(__file__).parent / "contracts" / "P1_APPLICATION_OPERATIONAL_IR_PROJECTION_CANDIDATE_V1.json"
_DBUS_NAME = re.compile(r"^(?:[A-Za-z_][A-Za-z0-9_]*)(?:\.[A-Za-z_][A-Za-z0-9_]*)+$")
_DBUS_PATH = re.compile(r"^/(?:[A-Za-z0-9_]+(?:/[A-Za-z0-9_]+)*)?$")
_DBUS_BASIC_TYPES = frozenset("ybnqiuxthdsogv")
_SAFE_BUS_METHODS = {"ListNames", "GetId"}

_APPLICATION_NODE_KIND_EXACT = frozenset({
    "DBUS_LAB_CALL", "DBUS_LAB_RETURN", "DBUS_LAB_EVENT", "DBUS_LAB_STATE", "CLOCK_METADATA",
    "DBUS_INTERFACE", "DBUS_METHOD", "DBUS_RETURN_SIGNATURE", "DBUS_SIGNAL",
    "DBUS_PROPERTY_CONTRACT", "DBUS_PROPERTY_ACCESS", "AT-SPI_ACCESSIBLE", "AT-SPI_ATTRIBUTE",
    "AT-SPI_ACTION_CONTRACT", "AT-SPI_RELATION", "ETW_PROVIDER", "ETW_EVENT_DESCRIPTOR",
    "INTERFACE_REFERENCE", "WINDOWS_UIA_CONTROL", "WINDOWS_UIA_CONTROL_PATTERN", "WINDOWS_UIA_WINDOW",
    "PROPERTY_GETTER", "PROPERTY_SETTER",
})
_APPLICATION_NODE_KIND_FAMILY_SUFFIXES = frozenset({"TYPE", "METHOD", "RETURN_SIGNATURE", "PARAMETER", "PROPERTY", "EVENT"})
_APPLICATION_NODE_KIND_FAMILY_PREFIXES = ("COM_TYPELIB_", "WINRT_WINMD_", "GOBJECT_GI_")
_APPLICATION_EPISTEMIC_STATUSES = frozenset({
    "DECLARED_NOT_EXECUTED", "HOST_MONOTONIC_CAPTURE_WINDOW", "INTERFACE_DECLARED",
    "NATIVE_INTROSPECTION_DECLARED", "LAB_INVOCATION_OBSERVED", "NATIVE_METHOD_RETURN_OBSERVED",
    "NATIVE_SIGNAL_OBSERVED", "SIGNAL_NOT_OBSERVED", "NATIVE_PROPERTY_READ_OBSERVED",
    "PROVIDER_METADATA_DECLARED", "EVENT_DESCRIPTOR_DECLARED_NOT_OBSERVED",
    "NATIVE_ATSPI_TREE_OBSERVED", "NATIVE_ATSPI_PROPERTY_OBSERVED", "AVAILABLE_NOT_INVOKED",
    "NATIVE_MONOTONIC_CAPTURE", "TYPE_DECLARED_NOT_INSTANTIATED", "INTERFACE_RELATION_DECLARED",
    "RETURN_SIGNATURE_DECLARED", "PARAMETER_DECLARED", "PROPERTY_DECLARED_NOT_READ",
    "READ_OPERATION_DECLARED", "WRITE_OPERATION_DECLARED", "EVENT_DECLARED_NOT_OBSERVED",
    "WINDOWS_UIA_PROVIDER_CAPTURE_CLAIM", "NATIVE_METADATA_DECLARED", "WINDOWS_PROVIDER_METADATA",
    "SINGLE_ALLOWLISTED_FIXTURE_OPERATION_NO_NATIVE_MESSAGE_SERIAL",
    "HARNESS_COLLECTION_ORDER_NO_CAUSALITY_ASSERTION", "SHARED_CAPTURE_WINDOW_NOT_EVENT_TIMESTAMP",
})
_APPLICATION_RELATION_RULES = {
    "LAB_HARNESS_ASSOCIATED_RESPONSE": (lambda s: s == "DBUS_LAB_CALL", lambda t: t == "DBUS_LAB_RETURN"),
    "LAB_HARNESS_ASSOCIATED_SIGNAL": (lambda s: s == "DBUS_LAB_CALL", lambda t: t == "DBUS_LAB_EVENT"),
    "LAB_HARNESS_ASSOCIATED_RESULT_STATE": (lambda s: s == "DBUS_LAB_CALL", lambda t: t == "DBUS_LAB_STATE"),
    "CAPTURE_WINDOW_CONTAINS": (lambda s: s == "CLOCK_METADATA", lambda t: True),
    "DECLARES_METHOD": (lambda s: s.endswith("_TYPE") or s == "DBUS_INTERFACE",
                        lambda t: t.endswith("_METHOD") or t == "DBUS_METHOD"),
    "HAS_DECLARED_RETURN_SIGNATURE": (lambda s: s == "DBUS_METHOD", lambda t: t == "DBUS_RETURN_SIGNATURE"),
    "HAS_RETURN_SIGNATURE": (lambda s: s.endswith("_METHOD"), lambda t: t.endswith("_RETURN_SIGNATURE")),
    "HAS_PARAMETER_SIGNATURE": (lambda s: s.endswith("_METHOD"), lambda t: t.endswith("_PARAMETER")),
    "DECLARES_SIGNAL": (lambda s: s == "DBUS_INTERFACE", lambda t: t == "DBUS_SIGNAL"),
    "DECLARES_EVENT_OR_SIGNAL": (lambda s: s.endswith("_TYPE"), lambda t: t.endswith("_EVENT")),
    "DECLARES_PROPERTY": (lambda s: s == "DBUS_INTERFACE", lambda t: t == "DBUS_PROPERTY_CONTRACT"),
    "DECLARES_PROPERTY_OR_FIELD": (lambda s: s.endswith("_TYPE"), lambda t: t.endswith("_PROPERTY")),
    "READ_ACCESS_DECLARED": (lambda s: s == "DBUS_PROPERTY_CONTRACT", lambda t: t == "DBUS_PROPERTY_ACCESS"),
    "WRITE_ACCESS_DECLARED": (lambda s: s == "DBUS_PROPERTY_CONTRACT", lambda t: t == "DBUS_PROPERTY_ACCESS"),
    "GETTER_DECLARED": (lambda s: s.endswith("_PROPERTY"), lambda t: t == "PROPERTY_GETTER"),
    "SETTER_DECLARED": (lambda s: s.endswith("_PROPERTY"), lambda t: t == "PROPERTY_SETTER"),
    "DECLARES_EVENT_DESCRIPTOR": (lambda s: s == "ETW_PROVIDER", lambda t: t == "ETW_EVENT_DESCRIPTOR"),
    "ADVERTISES_CONTROL_PATTERN": (lambda s: s == "WINDOWS_UIA_CONTROL", lambda t: t == "WINDOWS_UIA_CONTROL_PATTERN"),
    "ADVERTISES_ACTION": (lambda s: s == "AT-SPI_ACCESSIBLE", lambda t: t == "AT-SPI_ACTION_CONTRACT"),
    "HAS_OBSERVED_ATTRIBUTE": (lambda s: s == "AT-SPI_ACCESSIBLE", lambda t: t == "AT-SPI_ATTRIBUTE"),
    "ACCESSIBLE_TREE_CHILD": (lambda s: s == "AT-SPI_ACCESSIBLE", lambda t: t == "AT-SPI_ACCESSIBLE"),
    "ACCESSIBILITY_RELATION": (lambda s: s == "AT-SPI_ACCESSIBLE", lambda t: t == "AT-SPI_RELATION"),
    "IMPLEMENTS_OR_REFERENCES_INTERFACE": (lambda s: s.endswith("_TYPE"), lambda t: t == "INTERFACE_REFERENCE"),
}
_APPLICATION_RELATION_VOCABULARY = frozenset(_APPLICATION_RELATION_RULES) | frozenset({
    "DECLARES_PROPERTY", "DECLARES_SIGNAL", "DECLARES_EVENT_OR_SIGNAL", "DECLARES_METHOD",
    "HAS_DECLARED_RETURN_SIGNATURE", "HAS_RETURN_SIGNATURE", "HAS_PARAMETER_SIGNATURE",
    "DECLARES_PROPERTY_OR_FIELD", "READ_ACCESS_DECLARED", "WRITE_ACCESS_DECLARED",
    "GETTER_DECLARED", "SETTER_DECLARED", "DECLARES_EVENT_DESCRIPTOR", "ADVERTISES_CONTROL_PATTERN",
    "ADVERTISES_ACTION", "HAS_OBSERVED_ATTRIBUTE", "ACCESSIBLE_TREE_CHILD", "ACCESSIBILITY_RELATION",
    "IMPLEMENTS_OR_REFERENCES_INTERFACE", "LAB_HARNESS_ASSOCIATED_RESPONSE",
    "LAB_HARNESS_ASSOCIATED_SIGNAL", "LAB_HARNESS_ASSOCIATED_RESULT_STATE",
    "NEXT_IN_LAB_CAPTURE_ORDER_NOT_CAUSALITY", "CAPTURE_WINDOW_CONTAINS",
})


def _is_builtin_application_node_kind(value: str) -> bool:
    if value in _APPLICATION_NODE_KIND_EXACT:
        return True
    return any(value.startswith(prefix) and value[len(prefix):] in _APPLICATION_NODE_KIND_FAMILY_SUFFIXES
               for prefix in _APPLICATION_NODE_KIND_FAMILY_PREFIXES)


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _ensure_dbus_attributes(element: ET.Element, allowed: set[str], reason: str) -> None:
    if "}" in element.tag or set(element.attrib) - allowed:
        raise ValueError(reason)


def _ensure_dbus_attributes(element: ET.Element, allowed: set[str], reason: str) -> None:
    if "}" in element.tag or set(element.attrib) - allowed:
        raise ValueError(reason)


def _one_dbus_type(signature: str, offset: int = 0, *, dictionary_allowed: bool = False, depth: int = 0) -> int:
    if depth > 32 or offset >= len(signature):
        raise ValueError("DBUS_SIGNATURE_INVALID")
    token = signature[offset]
    if token in _DBUS_BASIC_TYPES:
        return offset + 1
    if token == "a":
        return _one_dbus_type(signature, offset + 1, dictionary_allowed=True, depth=depth + 1)
    if token == "(":
        cursor = offset + 1
        fields = 0
        while cursor < len(signature) and signature[cursor] != ")":
            cursor = _one_dbus_type(signature, cursor, depth=depth + 1)
            fields += 1
        if cursor >= len(signature) or fields == 0:
            raise ValueError("DBUS_SIGNATURE_INVALID")
        return cursor + 1
    if token == "{" and dictionary_allowed:
        cursor = offset + 1
        if cursor >= len(signature) or signature[cursor] not in "ybnqiuxthdsog":
            raise ValueError("DBUS_SIGNATURE_INVALID")
        cursor += 1
        cursor = _one_dbus_type(signature, cursor, depth=depth + 1)
        if cursor >= len(signature) or signature[cursor] != "}":
            raise ValueError("DBUS_SIGNATURE_INVALID")
        return cursor + 1
    raise ValueError("DBUS_SIGNATURE_INVALID")


def _valid_single_dbus_signature(signature: str) -> bool:
    try:
        return 0 < len(signature) <= 255 and _one_dbus_type(signature) == len(signature)
    except ValueError:
        return False


def _dbus_annotations(element: ET.Element) -> list[dict[str, str]]:
    annotations: list[dict[str, str]] = []
    for child in element:
        if _local_name(child.tag) != "annotation":
            continue
        _ensure_dbus_attributes(child, {"name", "value"}, "DBUS_ANNOTATION_ATTRIBUTE_UNSUPPORTED")
        _ensure_dbus_attributes(child, {"name", "value"}, "DBUS_ANNOTATION_ATTRIBUTE_UNSUPPORTED")
        name, value = child.get("name", ""), child.get("value")
        if not _DBUS_NAME.fullmatch(name) or value is None:
            raise ValueError("DBUS_ANNOTATION_INVALID")
        annotations.append({"name": name, "value": value})
    names = [item["name"] for item in annotations]
    if len(names) != len(set(names)):
        raise ValueError("DBUS_ANNOTATION_DUPLICATE")
    return annotations


def _dbus_element(element: ET.Element, kind: str) -> dict[str, Any]:
    """Project one standard D-Bus introspection element without losing annotations."""
    attributes = {"interface": {"name"}, "method": {"name"}, "signal": {"name"},
                  "property": {"name", "type", "access"}}[kind]
    _ensure_dbus_attributes(element, attributes, "DBUS_ELEMENT_ATTRIBUTE_UNSUPPORTED")
    attributes = {"interface": {"name"}, "method": {"name"}, "signal": {"name"},
                  "property": {"name", "type", "access"}}[kind]
    _ensure_dbus_attributes(element, attributes, "DBUS_ELEMENT_ATTRIBUTE_UNSUPPORTED")
    result: dict[str, Any] = {"annotations": _dbus_annotations(element)}
    name = element.get("name")
    if name is not None:
        result["name"] = name
    if kind == "interface":
        result.update(methods=[], signals=[], properties=[])
        seen: dict[str, set[str]] = {"method": set(), "signal": set(), "property": set()}
        for child in element:
            tag = _local_name(child.tag)
            if tag == "annotation":
                continue
            if tag in {"method", "signal"}:
                member_name = child.get("name", "")
                if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", member_name):
                    raise ValueError("DBUS_MEMBER_NAME_INVALID")
                if member_name in seen[tag]:
                    raise ValueError(f"DBUS_{tag.upper()}_NAME_AMBIGUOUS")
                seen[tag].add(member_name)
                member = _dbus_element(child, tag)
                args = []
                for arg in child:
                    if _local_name(arg.tag) == "annotation":
                        continue
                    if _local_name(arg.tag) != "arg":
                        raise ValueError("DBUS_MEMBER_CHILD_UNSUPPORTED")
                    _ensure_dbus_attributes(arg, {"name", "type", "direction"}, "DBUS_ARGUMENT_ATTRIBUTE_UNSUPPORTED")
                    _ensure_dbus_attributes(arg, {"name", "type", "direction"}, "DBUS_ARGUMENT_ATTRIBUTE_UNSUPPORTED")
                    sig = arg.get("type", "")
                    direction = arg.get("direction", "out" if tag == "signal" else "in")
                    if not _valid_single_dbus_signature(sig):
                        raise ValueError("DBUS_SIGNATURE_INVALID")
                    if direction not in {"in", "out"}:
                        raise ValueError("DBUS_ARGUMENT_DIRECTION_INVALID")
                    if tag == "signal" and direction != "out":
                        raise ValueError("DBUS_SIGNAL_ARGUMENT_DIRECTION_INVALID")
                    args.append({"name": arg.get("name"), "signature": sig, "direction": direction,
                                 "annotations": _dbus_annotations(arg)})
                member["args"] = args
                result["methods" if tag == "method" else "signals"].append(member)
            elif tag == "property":
                prop_name, sig, access = child.get("name", ""), child.get("type", ""), child.get("access", "")
                if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", prop_name) or not _valid_single_dbus_signature(sig):
                    raise ValueError("DBUS_PROPERTY_CONTRACT_INVALID")
                if prop_name in seen["property"]:
                    raise ValueError("DBUS_PROPERTY_NAME_AMBIGUOUS")
                seen["property"].add(prop_name)
                if access not in {"read", "write", "readwrite"}:
                    raise ValueError("DBUS_PROPERTY_ACCESS_INVALID")
                prop = _dbus_element(child, "property")
                prop.update(signature=sig, access=access)
                result["properties"].append(prop)
            else:
                raise ValueError("DBUS_INTERFACE_CHILD_UNSUPPORTED")
    elif kind in {"method", "signal"}:
        # The caller supplies `args` after validating each argument.
        pass
    elif kind == "property":
        pass
    return result


def parse_dbus_introspection_xml(xml_text: str, *, source_ref: str) -> dict[str, Any]:
    """Parse D-Bus introspection into a structural contract and historical IR.

    This consumes the standard XML contract only.  It does not imply that any
    member is safe or authorized to invoke.
    """
    if type(xml_text) is not str or not xml_text or len(xml_text.encode("utf-8")) > MAX_DBUS_XML_BYTES:
        raise ValueError("DBUS_XML_SIZE_OR_TYPE_INVALID")
    upper = xml_text.upper()
    if "<!ENTITY" in upper:
        raise ValueError("DBUS_XML_EXTERNAL_ENTITY_REFUSED")
    # D-Bus mandates this well-known public DTD. ElementTree does not resolve
    # external DTDs; strip only that exact declaration before parsing.
    standard_dtd = re.compile(
        r'<!DOCTYPE\s+node\s+PUBLIC\s+"-//freedesktop//DTD D-BUS Object Introspection 1\.0//EN"'
        r'\s+"http://www\.freedesktop\.org/standards/dbus/1\.0/introspect\.dtd"\s*>', re.IGNORECASE)
    xml_text, dtd_count = standard_dtd.subn("", xml_text, count=1)
    if "<!DOCTYPE" in xml_text.upper() or " SYSTEM " in xml_text.upper():
        raise ValueError("DBUS_XML_EXTERNAL_ENTITY_REFUSED")
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise ValueError("DBUS_XML_PARSE_ERROR") from exc
    if _local_name(root.tag) != "node":
        raise ValueError("DBUS_INTROSPECTION_ROOT_INVALID")
    _ensure_dbus_attributes(root, {"name"}, "DBUS_NODE_ATTRIBUTE_UNSUPPORTED")
    _ensure_dbus_attributes(root, {"name"}, "DBUS_NODE_ATTRIBUTE_UNSUPPORTED")

    interfaces: list[dict[str, Any]] = []
    interface_names: set[str] = set()
    for interface in (e for e in root if _local_name(e.tag) == "interface"):
        name = interface.get("name", "")
        if not _DBUS_NAME.fullmatch(name):
            raise ValueError("DBUS_INTERFACE_NAME_INVALID")
        if name in interface_names:
            raise ValueError("DBUS_INTERFACE_NAME_AMBIGUOUS")
        interface_names.add(name)
        item = _dbus_element(interface, "interface")
        item["name"] = name
        interfaces.append(item)

    nodes: list[dict[str, Any]] = []
    for e in root:
        tag = _local_name(e.tag)
        if tag == "interface":
            continue
        if tag == "annotation":
            continue
        if tag != "node":
            raise ValueError("DBUS_NODE_CHILD_UNSUPPORTED")
        nodes.append(_parse_dbus_node(e))
    contract = {
        "schema": "P1_DBUS_INTROSPECTION_CONTRACT_CANDIDATE_V1",
        "source_ref": source_ref,
        "epistemic_status": "NATIVE_INTROSPECTION_DECLARED",
        "root_node_name": root.get("name"),
        "root_annotations": _dbus_annotations(root),
        "interfaces": interfaces,
        "child_nodes": [node.get("name") for node in nodes],
        "nodes": nodes,
        "xml_source_sha256": __import__("hashlib").sha256(xml_text.encode("utf-8")).hexdigest(),
        "structural_scope": "SUPPORTED_DBUS_INTROSPECTION_ELEMENTS_AND_ANNOTATIONS",
        "invocation_authorized": False,
        "methods_invoked": False,
        "external_authenticity": "NOT_ESTABLISHED_BY_XML_OR_HASH",
    }
    contract["source_structure_sha256"] = _contract_fingerprint(contract)
    ir = encode_json_text_to_ir(json.dumps(contract, sort_keys=True, separators=(",", ":")), source_ref=source_ref)
    try:
        decoded = decode_ir_to_value(ir)
    except Exception as exc:
        raise ValueError("DBUS_CONTRACT_IR_ENCODING_FAILED") from exc
    if decoded != contract:
        raise ValueError("DBUS_CONTRACT_IR_ENCODING_FAILED")
    return {"contract": contract, "ir": ir}


def _parse_dbus_node(element: ET.Element) -> dict[str, Any]:
    _ensure_dbus_attributes(element, {"name"}, "DBUS_NODE_ATTRIBUTE_UNSUPPORTED")
    _ensure_dbus_attributes(element, {"name"}, "DBUS_NODE_ATTRIBUTE_UNSUPPORTED")
    name = element.get("name")
    if name is not None and (not name or "/" in name):
        raise ValueError("DBUS_CHILD_NODE_INVALID")
    interfaces = []
    children = []
    interface_names: set[str] = set()
    child_names: set[str] = set()
    for child in element:
        tag = _local_name(child.tag)
        if tag == "annotation":
            continue
        if tag == "interface":
            iface_name = child.get("name", "")
            if not _DBUS_NAME.fullmatch(iface_name):
                raise ValueError("DBUS_INTERFACE_NAME_INVALID")
            if iface_name in interface_names:
                raise ValueError("DBUS_INTERFACE_NAME_AMBIGUOUS")
            interface_names.add(iface_name)
            item = _dbus_element(child, "interface")
            item["name"] = iface_name
            interfaces.append(item)
        elif tag == "node":
            parsed_child = _parse_dbus_node(child)
            if parsed_child.get("name") in child_names:
                raise ValueError("DBUS_CHILD_NODE_NAME_AMBIGUOUS")
            child_names.add(parsed_child.get("name"))
            children.append(parsed_child)
        else:
            raise ValueError("DBUS_NODE_CHILD_UNSUPPORTED")
    return {"name": name, "annotations": _dbus_annotations(element), "interfaces": interfaces, "nodes": children}


def _contract_fingerprint(contract: dict[str, Any]) -> str:
    import hashlib
    material = {key: contract.get(key) for key in ("root_node_name", "root_annotations", "interfaces", "nodes", "child_nodes")}
    return hashlib.sha256(json.dumps(material, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _xml_add_annotations(parent: ET.Element, annotations: list[dict[str, str]]) -> None:
    for annotation in annotations:
        ET.SubElement(parent, "annotation", {"name": annotation["name"], "value": annotation["value"]})


def _xml_add_interface(parent: ET.Element, iface: dict[str, Any]) -> None:
    element = ET.SubElement(parent, "interface", {"name": iface["name"]})
    _xml_add_annotations(element, iface.get("annotations", []))
    for tag in ("method", "signal"):
        for member in iface.get("methods" if tag == "method" else "signals", []):
            item = ET.SubElement(element, tag, {"name": member["name"]})
            _xml_add_annotations(item, member.get("annotations", []))
            for arg in member.get("args", []):
                attrs = {"type": arg["signature"]}
                if arg.get("name") is not None:
                    attrs["name"] = arg["name"]
                if tag == "method" or arg.get("direction", "out") != "out":
                    attrs["direction"] = arg["direction"]
                a = ET.SubElement(item, "arg", attrs)
                _xml_add_annotations(a, arg.get("annotations", []))
    for prop in iface.get("properties", []):
        p = ET.SubElement(element, "property", {"name": prop["name"], "type": prop["signature"], "access": prop["access"]})
        _xml_add_annotations(p, prop.get("annotations", []))


def _xml_add_node(parent: ET.Element, node: dict[str, Any], *, is_root: bool = False) -> ET.Element:
    attrs = {} if node.get("name") is None else {"name": node["name"]}
    element = parent if is_root else ET.SubElement(parent, "node", attrs)
    if is_root:
        if attrs:
            element.attrib.update(attrs)
    _xml_add_annotations(element, node.get("annotations", []))
    for iface in node.get("interfaces", []):
        _xml_add_interface(element, iface)
    for child in node.get("nodes", []):
        _xml_add_node(element, child)
    return element


def reconstruct_dbus_introspection_xml(contract: dict[str, Any]) -> dict[str, Any]:
    """Rebuild standard introspection XML from a parsed structural contract."""
    if type(contract) is not dict or contract.get("schema") != "P1_DBUS_INTROSPECTION_CONTRACT_CANDIDATE_V1":
        raise ValueError("DBUS_CONTRACT_SCHEMA_REFUSED")
    node = ET.Element("node")
    _xml_add_node(node, {"name": contract.get("root_node_name"), "annotations": contract.get("root_annotations", []),
                         "interfaces": contract.get("interfaces", []), "nodes": contract.get("nodes", [])}, is_root=True)
    text = ET.tostring(node, encoding="unicode")
    rebuilt = parse_dbus_introspection_xml(text, source_ref="p1-reconstructed-contract")
    expected_source_fingerprint = contract.get("source_structure_sha256")
    input_fingerprint = _contract_fingerprint(contract)
    output_fingerprint = _contract_fingerprint(rebuilt["contract"])
    verified = (type(expected_source_fingerprint) is str
                and input_fingerprint == expected_source_fingerprint
                and output_fingerprint == expected_source_fingerprint)
    return {"xml": text, "structural_roundtrip": verified,
            "classification": "STRUCTURAL_CONTRACT_RECONSTRUCTION" if verified else "STRUCTURAL_RECONSTRUCTION_WITH_LOSS",
            "supported_structure_sha256": _contract_fingerprint(rebuilt["contract"]),
            "object_created": False, "method_invoked": False,
            "authenticity": "NOT_ESTABLISHED_BY_HASH_OR_ROUNDTRIP"}


def _run_wsl_gdbus(args: list[str], *, timeout_seconds: float = 8.0) -> str:
    if type(args) is not list or any(type(a) is not str or "\x00" in a for a in args):
        raise ValueError("DBUS_ARGUMENTS_INVALID")
    completed = subprocess.run(["wsl.exe", "-e", "gdbus", *args], capture_output=True, text=True,
                               timeout=timeout_seconds, check=False)
    if completed.returncode != 0:
        raise RuntimeError(f"DBUS_GDBUS_FAILED:{completed.returncode}:{completed.stderr[-500:]}")
    if len(completed.stdout.encode("utf-8")) > MAX_DBUS_XML_BYTES:
        raise ValueError("DBUS_RESPONSE_TOO_LARGE")
    return completed.stdout


def validate_dbus_introspection_with_gio(xml_text: str) -> dict[str, Any]:
    """Use GLib/Gio's native D-Bus introspection parser as an independent check."""
    if type(xml_text) is not str or len(xml_text.encode("utf-8")) > MAX_DBUS_XML_BYTES:
        raise ValueError("DBUS_XML_SIZE_OR_TYPE_INVALID")
    helper = Path(__file__).with_name("obsidia_dbus_native_validate_v1.py")
    translated = subprocess.run(["wsl.exe", "-e", "wslpath", "-a", str(helper)], capture_output=True,
                                text=True, timeout=5, check=False)
    if translated.returncode != 0:
        raise RuntimeError("DBUS_NATIVE_VALIDATOR_PATH_FAILED")
    completed = subprocess.run(["wsl.exe", "-e", "/usr/bin/python3", translated.stdout.strip()],
                               input=xml_text, capture_output=True, text=True, timeout=10, check=False)
    try:
        result = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"DBUS_NATIVE_VALIDATOR_OUTPUT_INVALID:{completed.stderr[-300:]}") from exc
    if completed.returncode not in (0, 3):
        raise RuntimeError(f"DBUS_NATIVE_VALIDATOR_FAILED:{completed.returncode}:{result}")
    return result


def discover_wsl_dbus_introspection(destination: str, object_path: str) -> dict[str, Any]:
    """Read native introspection XML from a syntactically bounded D-Bus address."""
    if type(destination) is not str or not _DBUS_NAME.fullmatch(destination):
        raise ValueError("DBUS_DESTINATION_INVALID")
    if type(object_path) is not str or not _DBUS_PATH.fullmatch(object_path):
        raise ValueError("DBUS_OBJECT_PATH_INVALID")
    xml_text = _run_wsl_gdbus(["introspect", "--session", "--dest", destination, "--object-path", object_path, "--xml"])
    parsed = parse_dbus_introspection_xml(xml_text, source_ref=f"wsl-dbus:{destination}:{object_path}")
    parsed["native_validation"] = validate_dbus_introspection_with_gio(xml_text)
    return parsed


def call_wsl_dbus_readonly_lab_method(method: str) -> dict[str, Any]:
    """Invoke only the two fixed, side-effect-free bus-daemon methods."""
    if method not in _SAFE_BUS_METHODS:
        raise ValueError("DBUS_LAB_METHOD_NOT_ALLOWLISTED")
    output = _run_wsl_gdbus(["call", "--session", "--dest", "org.freedesktop.DBus", "--object-path",
                             "/org/freedesktop/DBus", "--method", f"org.freedesktop.DBus.{method}"])
    return {"service": "org.freedesktop.DBus", "object_path": "/org/freedesktop/DBus", "method": method,
            "stdout": output.strip(), "epistemic_status": "NATIVE_METHOD_RETURN_OBSERVED", "method_allowlist": sorted(_SAFE_BUS_METHODS),
            "other_methods_invoked": False, "invocation_authorized": False}


def run_wsl_dbus_synthetic_lab_profile() -> dict[str, Any]:
    """Run one fixed Increment call against an in-process synthetic Gio service.

    The operation is confined to the fixture in obsidia_dbus_lab_service_v1.py;
    it never targets an installed/user service. The fixture owns and is stopped
    by this function. Captured gdbus signal text is a native event observation.
    """
    import queue
    import threading
    import time
    service_source = Path(__file__).with_name("obsidia_dbus_lab_service_v1.py")
    translated = subprocess.run(["wsl.exe", "-e", "wslpath", "-a", str(service_source)],
                                capture_output=True, text=True, timeout=5, check=False)
    if translated.returncode != 0:
        raise RuntimeError("DBUS_LAB_SERVICE_PATH_TRANSLATION_FAILED")
    service_path = translated.stdout.strip()
    service = subprocess.Popen(["wsl.exe", "-e", "/usr/bin/python3", service_path, "--serve"],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    service_lines: queue.Queue[str] = queue.Queue()
    service_errors: queue.Queue[str] = queue.Queue()
    def collect(stream, target):
        for line in iter(stream.readline, ""):
            target.put(line.rstrip())
    threading.Thread(target=collect, args=(service.stdout, service_lines), daemon=True).start()
    threading.Thread(target=collect, args=(service.stderr, service_errors), daemon=True).start()
    monitor = None
    monitor_lines: queue.Queue[str] = queue.Queue()
    pid = None
    try:
        ready = None
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            try:
                line = service_lines.get(timeout=0.1)
            except queue.Empty:
                if service.poll() is not None:
                    error = " | ".join(list(service_errors.queue))[-500:]
                    raise RuntimeError(f"DBUS_LAB_SERVICE_EXITED:{service.returncode}:{error}")
                continue
            if line.startswith("DBUS_LAB_READY"):
                ready = line
                break
        if ready is None:
            raise RuntimeError("DBUS_LAB_SERVICE_START_TIMEOUT")
        try:
            pid = int(ready.split("pid=", 1)[1])
        except (IndexError, ValueError):
            raise RuntimeError("DBUS_LAB_SERVICE_PID_MISSING")
        BUS_NAME = "org.example.ObsidiaP1Lab"
        OBJECT_PATH = "/org/example/ObsidiaP1Lab"
        INTERFACE = "org.example.ObsidiaP1Lab.Counter"
        introspection = _run_wsl_gdbus(["introspect", "--session", "--dest", BUS_NAME,
                                        "--object-path", OBJECT_PATH, "--xml"])
        parsed = parse_dbus_introspection_xml(introspection, source_ref="wsl:synthetic-dbus-lab")
        native_validation = validate_dbus_introspection_with_gio(introspection)
        if native_validation.get("status") != "NATIVE_PARSE_ACCEPTED":
            raise RuntimeError("DBUS_LAB_NATIVE_CONTRACT_REJECTED")
        monitor = subprocess.Popen(["wsl.exe", "-e", "gdbus", "monitor", "--session", "--dest",
                                    BUS_NAME, "--object-path", OBJECT_PATH],
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        threading.Thread(target=collect, args=(monitor.stdout, monitor_lines), daemon=True).start()
        marker_deadline = time.monotonic() + 4
        monitor_ready = False
        while time.monotonic() < marker_deadline:
            try:
                line = monitor_lines.get(timeout=0.1)
                if "Monitoring signals" in line:
                    monitor_ready = True
                    break
            except queue.Empty:
                if monitor.poll() is not None:
                    break
        if not monitor_ready:
            raise RuntimeError("DBUS_LAB_SIGNAL_MONITOR_NOT_READY")
        started = time.monotonic_ns()
        method_result = _run_wsl_gdbus(["call", "--session", "--dest", BUS_NAME, "--object-path",
                                        OBJECT_PATH, "--method", f"{INTERFACE}.Increment", "1"])
        ended = time.monotonic_ns()
        signal = None
        signal_deadline = time.monotonic() + 3
        while time.monotonic() < signal_deadline:
            try:
                line = monitor_lines.get(timeout=0.1)
            except queue.Empty:
                continue
            if "CountChanged" in line:
                signal = line
                break
        property_result = _run_wsl_gdbus(["call", "--session", "--dest", BUS_NAME, "--object-path",
                                          OBJECT_PATH, "--method", "org.freedesktop.DBus.Properties.Get",
                                          INTERFACE, "Count"])
        return {"schema": "P1_DBUS_SYNTHETIC_LAB_TRACE_V1", "service": BUS_NAME,
                "object_path": OBJECT_PATH, "interface": INTERFACE,
                "contract": parsed["contract"], "contract_epistemic_status": "NATIVE_INTROSPECTION_DECLARED",
                "native_gio_validation": native_validation,
                "events": [{"primitive": "CALL", "member": "Increment", "parameters": {"amount": 1},
                            "status": "LAB_INVOCATION_OBSERVED"},
                           {"primitive": "RETURN", "stdout": method_result.strip(),
                            "status": "NATIVE_METHOD_RETURN_OBSERVED"},
                           {"primitive": "EVENT", "signal": signal,
                            "status": "NATIVE_SIGNAL_OBSERVED" if signal else "SIGNAL_NOT_OBSERVED"},
                           {"primitive": "STATE", "property": "Count", "stdout": property_result.strip(),
                            "status": "NATIVE_PROPERTY_READ_OBSERVED"}],
                "capture_window": {"started_monotonic_ns": started, "ended_monotonic_ns": ended,
                                   "clock": "WINDOWS_MONOTONIC_NS"},
                "method_allowlist": ["org.example.ObsidiaP1Lab.Counter.Increment(amount=1)"],
                "other_services_contacted": False, "arbitrary_methods_invoked": False,
                "authority": {"allowed_to_act": False, "execution_authorized": False, "readonly": True}}
    finally:
        if monitor is not None and monitor.poll() is None:
            monitor.terminate()
            try:
                monitor.wait(timeout=2)
            except subprocess.TimeoutExpired:
                monitor.kill()
        if pid is not None:
            subprocess.run(["wsl.exe", "-e", "/bin/kill", "-TERM", str(pid)],
                           capture_output=True, text=True, timeout=3, check=False)
        if service.poll() is None:
            try:
                service.wait(timeout=2)
            except subprocess.TimeoutExpired:
                service.terminate()
                try:
                    service.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    service.kill()


def discover_wsl_gobject_namespace(namespace: str = "Gio", *, declared: tuple[str, ...] = ()) -> dict[str, Any]:
    """Use the installed PyGObject/GIRepository metadata reader in WSL. `declared`: namespaces explicitly named beyond the four defaults."""
    if type(declared) is not tuple or any(type(n) is not str or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,63}", n) for n in declared):
        raise ValueError("GI_DECLARED_NAMESPACES_INVALID")
    if type(namespace) is not str or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,63}", namespace):
        raise ValueError("GI_NAMESPACE_NAME_INVALID")
    helper = Path(__file__).with_name("obsidia_gobject_introspection_probe_v1.py")
    if not helper.is_file():
        raise RuntimeError("GI_PROBE_SOURCE_UNAVAILABLE")
    translated = subprocess.run(["wsl.exe", "-e", "wslpath", "-a", str(helper)], capture_output=True,
                                text=True, timeout=5, check=False)
    if translated.returncode != 0:
        raise RuntimeError("GI_PROBE_PATH_TRANSLATION_FAILED")
    completed = subprocess.run(["wsl.exe", "-e", "/usr/bin/python3", translated.stdout.strip(), namespace, *declared],
                               capture_output=True, text=True, timeout=15, check=False)
    if completed.returncode != 0:
        try:
            failure = json.loads(completed.stdout)
        except json.JSONDecodeError:
            failure = {"error": completed.stderr[-300:]}
        if failure.get("error") == "ValueError" and "NOT_ALLOWLISTED" in failure.get("detail", ""):
            raise ValueError("GI_NAMESPACE_NOT_ALLOWLISTED")
        if failure.get("error") == "ValueError" and "TYPELIB_UNAVAILABLE" in failure.get("detail", ""):
            raise ValueError("GI_NAMESPACE_TYPELIB_UNAVAILABLE")
        raise RuntimeError(f"GI_PROBE_FAILED:{completed.returncode}:{completed.stderr[-500:]}")
    if len(completed.stdout.encode("utf-8")) > 2_000_000:
        raise ValueError("GI_PROBE_RESULT_TOO_LARGE")
    try:
        result = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise ValueError("GI_PROBE_RESULT_INVALID_JSON") from exc
    if result.get("schema") != "P1_GOBJECT_INTROSPECTION_CANDIDATE_V1" or result.get("members_invoked") is not False:
        raise ValueError("GI_PROBE_RESULT_CONTRACT_INVALID")
    return result


def discover_wsl_gobject_catalog(*, declared: tuple[str, ...] = (), max_namespaces: int = 64,
                                 max_types_per_namespace: int = 128,
                                 max_members_per_type: int = 128) -> dict[str, Any]:
    """Enumerate installed GI typelibs and inspect bounded namespace metadata."""
    if type(max_namespaces) is not int or not 1 <= max_namespaces <= 256:
        raise ValueError("GI_NAMESPACE_LIMIT_INVALID")
    helper = Path(__file__).with_name("obsidia_gobject_introspection_probe_v1.py")
    translated = subprocess.run(["wsl.exe", "-e", "wslpath", "-a", str(helper)], capture_output=True,
                                text=True, timeout=5, check=False)
    if translated.returncode != 0:
        raise RuntimeError("GI_PROBE_PATH_TRANSLATION_FAILED")
    completed = subprocess.run(["wsl.exe", "-e", "/usr/bin/python3", translated.stdout.strip(), "__AVAILABLE__"],
                               capture_output=True, text=True, timeout=15, check=False)
    if completed.returncode != 0:
        raise RuntimeError(f"GI_CATALOG_FAILED:{completed.returncode}:{completed.stderr[-500:]}")
    catalog = json.loads(completed.stdout)
    if catalog.get("schema") != "P1_GOBJECT_TYPELIB_CATALOG_V1":
        raise ValueError("GI_CATALOG_SCHEMA_INVALID")
    installed = list(catalog.get("namespaces", {}))
    unknown = sorted(set(declared) - set(installed))
    if unknown:                                       # a declaration naming nothing installed is an error, not a silent no-op
        raise ValueError("GI_DECLARED_NAMESPACES_NOT_INSTALLED:" + ",".join(unknown))
    namespace_names = installed[:max_namespaces]
    records = []
    for namespace in namespace_names:
        try:
            result = discover_wsl_gobject_namespace(namespace, declared=declared)
            result["types"] = result.get("types", [])[:max_types_per_namespace]
            for item in result["types"]:
                item["methods"] = item.get("methods", [])[:max_members_per_type]
                item["properties"] = item.get("properties", [])[:max_members_per_type]
                item["signals"] = item.get("signals", [])[:max_members_per_type]
            records.append({"namespace": namespace, "status": "PROFILE_INSPECTED", "result": result})
        except Exception as exc:
            records.append({"namespace": namespace, "status": "REFUSED_OR_UNREADABLE",
                            "reason": f"{type(exc).__name__}:{str(exc)[:300]}"})
    return {"schema": "P1_GOBJECT_FAMILY_CATALOG_V1", "catalog": catalog,
            "namespaces_considered": len(namespace_names), "records": records, "declared": list(declared),
            "namespaces_loaded": [r["namespace"] for r in records if r["status"] == "PROFILE_INSPECTED"],
            "namespaces_refused_undeclared": [r["namespace"] for r in records if "NOT_ALLOWLISTED" in r.get("reason", "")],
            "members_invoked": False, "constructors_called": False,
            "truncated": len(catalog.get("namespaces", {})) > len(namespace_names)}


def discover_wsl_atspi_tree(*, max_depth: int = 8, max_nodes: int = 512) -> dict[str, Any]:
    """Capture the currently exposed AT-SPI tree through native PyAT-SPI.

    This is read-only. It neither activates the registry nor invokes advertised
    actions. An empty desktop is returned as an observed environmental state.
    """
    if type(max_depth) is not int or not 0 <= max_depth <= 16 or type(max_nodes) is not int or not 1 <= max_nodes <= 4096:
        raise ValueError("ATSPI_CAPTURE_LIMIT_INVALID")
    helper = Path(__file__).with_name("obsidia_atspi_accessibility_probe_v1.py")
    translated = subprocess.run(["wsl.exe", "-e", "wslpath", "-a", str(helper)], capture_output=True,
                                text=True, timeout=5, check=False)
    if translated.returncode != 0:
        raise RuntimeError("ATSPI_PROBE_PATH_TRANSLATION_FAILED")
    completed = subprocess.run(["wsl.exe", "-e", "/usr/bin/python3", translated.stdout.strip(),
                                str(max_depth), str(max_nodes)], capture_output=True, text=True,
                               timeout=15, check=False)
    if completed.returncode != 0:
        raise RuntimeError(f"ATSPI_PROBE_FAILED:{completed.returncode}:{completed.stderr[-500:]}")
    if len(completed.stdout.encode("utf-8")) > 2_000_000:
        raise ValueError("ATSPI_PROBE_RESULT_TOO_LARGE")
    try:
        capture = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise ValueError("ATSPI_PROBE_RESULT_INVALID_JSON") from exc
    if capture.get("schema") != "P1_ATSPI_ACCESSIBILITY_TREE_CANDIDATE_V1":
        raise ValueError("ATSPI_PROBE_SCHEMA_INVALID")
    if capture.get("actions_invoked") is not False:
        raise ValueError("ATSPI_PROBE_AUTHORITY_INVARIANT_FAILED")
    return {"model": capture, **application_model_to_ir(capture, source_ref="wsl:atspi:desktop-snapshot")}


def discover_windows_winmd_metadata(path: str) -> dict[str, Any]:
    """Read Windows SDK/system WinMD declarations through Microsoft's .NET metadata reader."""
    if type(path) is not str:
        raise ValueError("WINMD_PATH_INVALID")
    helper = Path(__file__).parent / "tools" / "application_model" / "WinMDMetadataReader" / "WinMDMetadataReader.csproj"
    if not helper.is_file():
        raise RuntimeError("WINMD_READER_SOURCE_UNAVAILABLE")
    completed = subprocess.run(["dotnet", "run", "--project", str(helper), "--", path], capture_output=True,
                               text=True, timeout=60, check=False)
    if completed.returncode != 0:
        raise RuntimeError(f"WINMD_READER_FAILED:{completed.returncode}:{completed.stderr[-500:]}")
    if len(completed.stdout.encode("utf-8")) > 8_000_000:
        raise ValueError("WINMD_RESULT_TOO_LARGE")
    try:
        result = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise ValueError("WINMD_RESULT_INVALID_JSON") from exc
    if result.get("schema") != "P1_WINRT_WINMD_METADATA_CANDIDATE_V1" or result.get("classInstantiated") is not False:
        raise ValueError("WINMD_RESULT_CONTRACT_INVALID")
    return result


def discover_windows_winmd_catalog(directory: str = r"C:\Windows\System32\WinMetadata", *,
                                   max_files: int = 64) -> dict[str, Any]:
    """Read a bounded set of local WinMD files; classes are never activated."""
    if type(directory) is not str or type(max_files) is not int or not 1 <= max_files <= 512:
        raise ValueError("WINMD_CATALOG_LIMIT_INVALID")
    root = Path(directory)
    if not root.is_dir():
        return {"schema": "P1_WINRT_WINMD_CATALOG_V1", "directory": directory,
                "status": "UNAVAILABLE", "files_discovered": 0, "records": [],
                "class_instantiated": False, "method_invoked": False}
    files = sorted(root.glob("*.winmd"), key=lambda path: path.name.casefold())
    records = []
    for path in files[:max_files]:
        try:
            result = discover_windows_winmd_metadata(str(path))
            records.append({"path": str(path), "assembly": result.get("assembly"),
                            "status": "METADATA_READ", "types_returned": len(result.get("types", [])),
                            "truncated": result.get("truncated"), "result": result})
        except Exception as exc:
            records.append({"path": str(path), "status": "REFUSED_OR_UNREADABLE",
                            "reason": f"{type(exc).__name__}:{str(exc)[:300]}"})
    return {"schema": "P1_WINRT_WINMD_CATALOG_V1", "directory": str(root),
            "files_discovered": len(files), "files_considered": len(records),
            "records": records, "truncated": len(files) > len(records),
            "class_instantiated": False, "method_invoked": False,
            "qualification_scope": "BOUNDED_LOCAL_METADATA_PROFILES"}


def discover_windows_winmd_catalog(directory: str = r"C:\Windows\System32\WinMetadata", *,
                                   max_files: int = 64) -> dict[str, Any]:
    """Read a bounded set of local WinMD files; classes are never activated."""
    if type(directory) is not str or type(max_files) is not int or not 1 <= max_files <= 512:
        raise ValueError("WINMD_CATALOG_LIMIT_INVALID")
    root = Path(directory)
    if not root.is_dir():
        return {"schema": "P1_WINRT_WINMD_CATALOG_V1", "directory": directory,
                "status": "UNAVAILABLE", "files_discovered": 0, "records": [],
                "class_instantiated": False, "method_invoked": False}
    files = sorted(root.glob("*.winmd"), key=lambda path: path.name.casefold())
    records = []
    for path in files[:max_files]:
        try:
            result = discover_windows_winmd_metadata(str(path))
            records.append({"path": str(path), "assembly": result.get("assembly"),
                            "status": "METADATA_READ", "types_returned": len(result.get("types", [])),
                            "truncated": result.get("truncated"), "result": result})
        except Exception as exc:
            records.append({"path": str(path), "status": "REFUSED_OR_UNREADABLE",
                            "reason": f"{type(exc).__name__}:{str(exc)[:300]}"})
    return {"schema": "P1_WINRT_WINMD_CATALOG_V1", "directory": str(root),
            "files_discovered": len(files), "files_considered": len(records),
            "records": records, "truncated": len(files) > len(records),
            "class_instantiated": False, "method_invoked": False,
            "qualification_scope": "BOUNDED_LOCAL_METADATA_PROFILES"}


def discover_registered_com_typelibs(*, max_entries: int = 512) -> dict[str, Any]:
    """Enumerate registered COM TypeLib registry metadata without activation."""
    if type(max_entries) is not int or not 1 <= max_entries <= 4096:
        raise ValueError("COM_TYPELIB_LIMIT_INVALID")
    import winreg

    root = winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, "TypeLib")
    guids: list[dict[str, Any]] = []
    total = winreg.QueryInfoKey(root)[0]
    for index in range(min(total, max_entries)):
        guid = winreg.EnumKey(root, index)
        guid_key = winreg.OpenKey(root, guid)
        try:
            library_name = winreg.QueryValue(guid_key, None)
        except OSError:
            library_name = ""
        versions = []
        for vi in range(winreg.QueryInfoKey(guid_key)[0]):
            version = winreg.EnumKey(guid_key, vi)
            vk = winreg.OpenKey(guid_key, version)
            for li in range(winreg.QueryInfoKey(vk)[0]):
                lcid = winreg.EnumKey(vk, li)
                lk = winreg.OpenKey(vk, lcid)
                paths = {}
                for arch in ("win64", "win32"):
                    try:
                        path = winreg.QueryValue(winreg.OpenKey(lk, arch), None)
                    except OSError:
                        continue
                    expanded = Path(os.path.expandvars(path))
                    paths[arch] = {"registered_path": path, "exists": expanded.is_file()}
                if paths:
                    versions.append({"version": version, "lcid": lcid, "platform_paths": paths})
        guids.append({"libid": guid, "name": library_name, "versions": versions})
    return {"schema": "P1_COM_TYPELIB_DISCOVERY_V1", "registered_libids_seen": len(guids), "registry_libid_total": total,
            "truncated": total > max_entries, "entries": guids, "servers_instantiated": False, "methods_invoked": False,
            "provenance": "LOCAL_REGISTRY_DECLARATION_NOT_EXTERNAL_ATTESTATION"}


def discover_windows_etw_provider_catalog(*, max_providers: int = 4096) -> dict[str, Any]:
    """List installed ETW provider metadata names with logman; starts no trace session."""
    if type(max_providers) is not int or not 1 <= max_providers <= 8192:
        raise ValueError("ETW_PROVIDER_LIMIT_INVALID")
    completed = subprocess.run(["logman.exe", "query", "providers"], capture_output=True,
                               timeout=60, check=False)
    if completed.returncode != 0:
        raise RuntimeError(f"ETW_PROVIDER_CATALOG_FAILED:{completed.returncode}")
    output = completed.stdout.decode("mbcs", errors="replace")
    provider_pattern = re.compile(r"^\s*(.*?)\s+\{([0-9A-Fa-f-]{36})\}\s*$")
    records = []
    for line in output.splitlines():
        match = provider_pattern.fullmatch(line)
        if match and match.group(1).strip():
            records.append({"name": match.group(1).strip(), "guid": match.group(2).lower(),
                            "status": "DETECTED_PROVIDER_DECLARATION"})
    if not records:
        raise ValueError("ETW_PROVIDER_CATALOG_PARSE_EMPTY")
    return {"schema": "P1_WINDOWS_ETW_PROVIDER_CATALOG_V1", "provider_count_reported": len(records),
            "providers_returned": records[:max_providers], "truncated": len(records) > max_providers,
            "source": "WINDOWS_LOGMAN_QUERY_PROVIDERS", "trace_session_started": False,
            "events_captured": False, "epistemic_status": "LOCAL_PROVIDER_CATALOG_DECLARED"}


def describe_windows_etw_provider(provider_name: str, *, max_events: int = 2048) -> dict[str, Any]:
    """Read an installed ETW provider's event manifest metadata only."""
    fixed = {"Microsoft-Windows-Kernel-Process", "Microsoft-Windows-Kernel-File",
             "Microsoft-Windows-UIAutomationCore", "Microsoft-Windows-Win32k",
             "Microsoft-Windows-Shell-Core", "Microsoft-Windows-Kernel-EventTracing"}
    if type(provider_name) is not str or provider_name not in fixed:
        raise ValueError("ETW_PROVIDER_NOT_ALLOWLISTED_FOR_METADATA_PROFILE")
    if type(max_events) is not int or not 1 <= max_events <= 8192:
        raise ValueError("ETW_EVENT_LIMIT_INVALID")
    completed = subprocess.run(["wevtutil.exe", "gp", provider_name, "/ge:true", "/gm:true"],
                               capture_output=True, timeout=30, check=False)
    output = completed.stdout.decode("mbcs", errors="replace")
    if completed.returncode != 0:
        raise RuntimeError(f"ETW_PROVIDER_METADATA_UNAVAILABLE:{provider_name}:{completed.returncode}:"
                           f"{completed.stderr.decode('mbcs', errors='replace')[-300:]}")
    scalar: dict[str, str] = {}
    events: list[dict[str, str]] = []
    current: dict[str, str] | None = None
    for line in output.splitlines():
        stripped = line.strip()
        if stripped == "event:":
            if current is not None:
                events.append(current)
            current = {}
            continue
        if ":" in stripped:
            key, value = stripped.split(":", 1)
            key, value = key.strip(), value.strip()
            if current is not None:
                current[key] = value
            elif not line[:1].isspace() and key in {"name", "guid", "helpLink", "resourceFileName", "messageFileName", "channels"}:
                scalar[key] = value
    if current is not None:
        events.append(current)
    if not scalar.get("name") or not scalar.get("guid"):
        raise ValueError("ETW_PROVIDER_METADATA_PARSE_INVALID")
    total_events = len(events)
    events = events[:max_events]
    return {"schema": "P1_WINDOWS_ETW_PROVIDER_METADATA_CANDIDATE_V1", "provider": scalar,
            "events": events, "event_descriptors_returned": len(events),
            "truncated": total_events > len(events), "source": "WINDOWS_WEVTUTIL_PROVIDER_METADATA",
            "trace_session_started": False, "event_data_captured": False,
            "epistemic_status": "PROVIDER_EVENT_SCHEMA_DECLARED_NOT_OBSERVED"}


def inspect_registered_com_typelibs(*, max_entries: int = 512, max_libraries: int = 64,
                                    max_types_per_library: int = 64,
                                    max_members_per_type: int = 64) -> dict[str, Any]:
    """Inspect bounded registered TypeLib files without activating COM servers."""
    if type(max_libraries) is not int or not 1 <= max_libraries <= 512:
        raise ValueError("COM_TYPELIB_PROFILE_LIMIT_INVALID")
    registry = discover_registered_com_typelibs(max_entries=max_entries)
    candidates = []
    seen_paths: set[str] = set()
    for entry in registry["entries"]:
        for version in entry["versions"]:
            for arch, path_info in version["platform_paths"].items():
                registered_path = path_info["registered_path"]
                expanded = os.path.expandvars(registered_path)
                key = os.path.normcase(os.path.abspath(expanded))
                if path_info["exists"] and key not in seen_paths:
                    seen_paths.add(key)
                    candidates.append({"libid": entry["libid"], "name": entry["name"],
                                       "version": version["version"], "lcid": version["lcid"],
                                       "architecture": arch, "path": expanded})
    records = []
    for candidate in candidates[:max_libraries]:
        try:
            result = introspect_com_typelib_file(candidate["path"], max_types=max_types_per_library,
                                                 max_members_per_type=max_members_per_type)
            records.append({**candidate, "status": "TYPELIB_METADATA_READ",
                            "type_count": result["type_count"], "types_returned": len(result["types_returned"]),
                            "result": result})
        except Exception as exc:
            records.append({**candidate, "status": "REFUSED_OR_UNREADABLE",
                            "reason": f"{type(exc).__name__}:{str(exc)[:300]}",
                            "server_instantiated": False, "members_invoked": False})
    return {"schema": "P1_COM_TYPELIB_FAMILY_PROFILE_V1", "registered_libids_seen": registry["registered_libids_seen"],
            "registered_libids_total": registry["registry_libid_total"],
            "existing_paths_discovered": len(candidates), "libraries_considered": len(records),
            "metadata_read": sum(item["status"] == "TYPELIB_METADATA_READ" for item in records),
            "unreadable": sum(item["status"] != "TYPELIB_METADATA_READ" for item in records),
            "records": records, "truncated": len(candidates) > len(records),
            "servers_instantiated": False, "members_invoked": False,
            "qualification_scope": "REGISTERED_TYPELIB_FILE_METADATA_ONLY"}


def inspect_registered_com_typelibs(*, max_entries: int = 512, max_libraries: int = 64,
                                    max_types_per_library: int = 64,
                                    max_members_per_type: int = 64) -> dict[str, Any]:
    """Inspect bounded registered TypeLib files without activating COM servers."""
    if type(max_libraries) is not int or not 1 <= max_libraries <= 512:
        raise ValueError("COM_TYPELIB_PROFILE_LIMIT_INVALID")
    registry = discover_registered_com_typelibs(max_entries=max_entries)
    candidates = []
    seen_paths: set[str] = set()
    for entry in registry["entries"]:
        for version in entry["versions"]:
            for arch, path_info in version["platform_paths"].items():
                registered_path = path_info["registered_path"]
                expanded = os.path.expandvars(registered_path)
                key = os.path.normcase(os.path.abspath(expanded))
                if path_info["exists"] and key not in seen_paths:
                    seen_paths.add(key)
                    candidates.append({"libid": entry["libid"], "name": entry["name"],
                                       "version": version["version"], "lcid": version["lcid"],
                                       "architecture": arch, "path": expanded})
    records = []
    for candidate in candidates[:max_libraries]:
        try:
            result = introspect_com_typelib_file(candidate["path"], max_types=max_types_per_library,
                                                 max_members_per_type=max_members_per_type)
            records.append({**candidate, "status": "TYPELIB_METADATA_READ",
                            "type_count": result["type_count"], "types_returned": len(result["types_returned"]),
                            "result": result})
        except Exception as exc:
            records.append({**candidate, "status": "REFUSED_OR_UNREADABLE",
                            "reason": f"{type(exc).__name__}:{str(exc)[:300]}",
                            "server_instantiated": False, "members_invoked": False})
    return {"schema": "P1_COM_TYPELIB_FAMILY_PROFILE_V1", "registered_libids_seen": registry["registered_libids_seen"],
            "registered_libids_total": registry["registry_libid_total"],
            "existing_paths_discovered": len(candidates), "libraries_considered": len(records),
            "metadata_read": sum(item["status"] == "TYPELIB_METADATA_READ" for item in records),
            "unreadable": sum(item["status"] != "TYPELIB_METADATA_READ" for item in records),
            "records": records, "truncated": len(candidates) > len(records),
            "servers_instantiated": False, "members_invoked": False,
            "qualification_scope": "REGISTERED_TYPELIB_FILE_METADATA_ONLY"}


def _vartype_name(vt: int) -> str:
    import comtypes.automation as automation
    for name in dir(automation):
        if name.startswith("VT_") and getattr(automation, name, None) == vt:
            return name
    return f"VT_{vt}"


def introspect_com_typelib_file(path: str, *, max_types: int = 128, max_members_per_type: int = 128) -> dict[str, Any]:
    """Load a TypeLib file with REGKIND_NONE and describe its types/members.

    This uses Windows' ITypeLib/ITypeInfo metadata interfaces. It never calls
    CoCreateInstance and does not execute the described functions.
    """
    p = Path(path)
    if not p.is_absolute() or not p.is_file():
        raise ValueError("COM_TYPELIB_FILE_UNAVAILABLE")
    if not (1 <= max_types <= 512 and 1 <= max_members_per_type <= 512):
        raise ValueError("COM_TYPELIB_LIMIT_INVALID")
    import comtypes.typeinfo as ti
    lib = ti.LoadTypeLibEx(str(p), ti.REGKIND_NONE)
    count = int(lib.GetTypeInfoCount())
    libattr = lib.GetLibAttr()
    types = []
    for index in range(min(count, max_types)):
        info = lib.GetTypeInfo(index)
        attr = info.GetTypeAttr()
        doc_name, doc_help, _, _ = info.GetDocumentation(-1)
        members = []
        for j in range(min(int(attr.cFuncs), max_members_per_type)):
            desc = info.GetFuncDesc(j)
            names = list(info.GetNames(desc.memid, int(desc.cParams) + 1))
            parameters = []
            for param_index in range(int(desc.cParams)):
                elem = desc.lprgelemdescParam[param_index]
                vt = int(elem.tdesc.vt)
                flags = int(elem._.paramdesc.wParamFlags)
                parameters.append({"name": names[param_index + 1] if len(names) > param_index + 1 else None,
                                   "vartype": vt, "type_name": _vartype_name(vt), "parameter_flags": flags})
            members.append({"memid": int(desc.memid), "name": names[0] if names else info.GetDocumentation(desc.memid)[0],
                            "parameters": parameters, "parameter_count": int(desc.cParams),
                            "invocation_kind": int(desc.invkind), "return_vartype": int(desc.elemdescFunc.tdesc.vt),
                            "return_type_name": _vartype_name(int(desc.elemdescFunc.tdesc.vt))})
        variables = []
        for j in range(min(int(attr.cVars), max_members_per_type)):
            desc = info.GetVarDesc(j)
            names = list(info.GetNames(desc.memid, 1))
            variables.append({"memid": int(desc.memid), "name": names[0] if names else info.GetDocumentation(desc.memid)[0],
                              "vartype": int(desc.elemdescVar.tdesc.vt), "type_name": _vartype_name(int(desc.elemdescVar.tdesc.vt)),
                              "flags": int(desc.wVarFlags)})
        implemented_interfaces = []
        for impl_index in range(int(attr.cImplTypes)):
            try:
                href = info.GetRefTypeOfImplType(impl_index)
                ref_info = info.GetRefTypeInfo(href)
                ref_attr = ref_info.GetTypeAttr()
                ref_name = ref_info.GetDocumentation(-1)[0]
                impl_flags = int(info.GetImplTypeFlags(impl_index))
                implemented_interfaces.append({"guid": str(ref_attr.guid), "name": ref_name, "flags": impl_flags})
            except Exception as exc:
                implemented_interfaces.append({"relation": "UNKNOWN", "reason": type(exc).__name__})
        type_guid = str(attr.guid)
        types.append({"name": doc_name, "help": doc_help, "guid": type_guid, "type_kind": int(attr.typekind),
                      "functions_total": int(attr.cFuncs), "variables_total": int(attr.cVars),
                      "members_truncated": int(attr.cFuncs) > max_members_per_type or int(attr.cVars) > max_members_per_type,
                      "methods": members, "properties_or_fields": variables,
                      "implemented_interfaces": implemented_interfaces})
    lib_guid = str(libattr.guid)
    return {"schema": "P1_COM_TYPELIB_DESCRIPTION_V1", "library_name": lib.GetDocumentation(-1)[0],
            "library_guid": lib_guid, "major_version": int(libattr.wMajorVerNum), "minor_version": int(libattr.wMinorVerNum),
            "lcid": int(libattr.lcid), "path": str(p), "type_count": count, "types_returned": types,
            "truncated": count > max_types, "native_interface": "ITypeLib/ITypeInfo via LoadTypeLibEx(REGKIND_NONE)",
            "registration_written": False, "server_instantiated": False, "members_invoked": False,
            "epistemic_status": "LOCAL_TYPELIB_METADATA_READ"}


def application_model_to_ir(model: dict[str, Any], *, source_ref: str) -> dict[str, Any]:
    """Encode a declared application-model descriptor through existing IR L2."""
    if type(model) is not dict or type(source_ref) is not str or not source_ref:
        raise ValueError("APPLICATION_MODEL_INPUT_INVALID")
    payload = json.dumps(model, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    ir = encode_json_text_to_ir(payload, source_ref=source_ref)
    try:
        decoded = decode_ir_to_value(ir)
    except Exception as exc:
        raise ValueError("APPLICATION_MODEL_IR_ENCODING_FAILED") from exc
    if decoded != json.loads(payload):
        raise ValueError("APPLICATION_MODEL_IR_ENCODING_FAILED")
    return {"ir": ir, "model_sha256": __import__("hashlib").sha256(payload.encode("utf-8")).hexdigest(),
            "epistemic_status": model.get("epistemic_status", "DECLARED"), "invocation_authorized": False}


def application_model_to_operational_ir(model: dict[str, Any], *, source_ref: str) -> dict[str, Any]:
    """Project discovered app-model contracts into the historical IR tokens.

    This candidate projection expresses declared operations and observed
    accessibility snapshots separately; it does not execute calls or grant
    authority. Its relation graph is a P1 candidate contract, not historical IR
    canon. Unrecognized fields remain in the original model and are listed as
    retained complements rather than guessed into primitives.
    """
    if type(model) is not dict or type(source_ref) is not str or not source_ref.strip():
        raise ValueError("APPLICATION_OPERATIONAL_MODEL_INVALID")
    import hashlib
    model_json = json.dumps(model, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    model_hash = hashlib.sha256(model_json.encode("utf-8")).hexdigest()
    nodes: list[dict[str, Any]] = []
    relations: list[dict[str, Any]] = []

    def add(primitive: str, path: str, payload: Any, epistemic: str, *, node_kind: str) -> str:
        if primitive not in {"VALUE", "STATE", "READ", "WRITE", "FLOW", "COND", "LOOP",
                             "CALL", "RETURN", "EVENT", "TIME", "ERROR"}:
            raise ValueError("APPLICATION_OPERATIONAL_IR_TOKEN_INVALID")
        node_id = "appir_" + hashlib.sha256(f"{model_hash}:{path}:{primitive}".encode()).hexdigest()[:20]
        nodes.append({"node_id": node_id, "primitive": primitive, "source_ref": f"{source_ref}#{path}",
                      "payload": payload, "epistemic_status": epistemic, "node_kind": node_kind})
        return node_id

    def link(a: str, b: str, relationship: str, evidence: str) -> None:
        relations.append({"from_node": a, "to_node": b, "relationship": relationship,
                          "epistemic_status": evidence, "causality": "NOT_ASSERTED"})

    schema = model.get("schema", "")
    declared = "DECLARED_NOT_EXECUTED"
    if schema == "P1_DBUS_SYNTHETIC_LAB_TRACE_V1":
        if model.get("other_services_contacted") is not False or model.get("arbitrary_methods_invoked") is not False:
            raise ValueError("DBUS_LAB_TRACE_SCOPE_INVALID")
        event_ids = []
        for index, event in enumerate(model.get("events", [])):
            primitive, status = event.get("primitive"), event.get("status")
            expected_status = {"CALL": "LAB_INVOCATION_OBSERVED", "RETURN": "NATIVE_METHOD_RETURN_OBSERVED",
                               "EVENT": "NATIVE_SIGNAL_OBSERVED", "STATE": "NATIVE_PROPERTY_READ_OBSERVED"}
            if primitive not in expected_status or status != expected_status[primitive]:
                raise ValueError("DBUS_LAB_TRACE_EPISTEMIC_STATUS_INVALID")
            event_ids.append(add(primitive, f"dbus_lab/event/{index}", event, status,
                                 node_kind=f"DBUS_LAB_{primitive}"))
        # This fixture performs exactly one allowlisted invocation.  The harness
        # can associate the resulting records with that operation, but the
        # monitor does not expose a native D-Bus serial/reply-serial pair here;
        # therefore none of these relations asserts causality.
        observed_by_primitive = {event.get("primitive"): node_id
                                 for event, node_id in zip(model.get("events", []), event_ids)}
        call_id = observed_by_primitive.get("CALL")
        if call_id:
            for primitive, relationship in (
                    ("RETURN", "LAB_HARNESS_ASSOCIATED_RESPONSE"),
                    ("EVENT", "LAB_HARNESS_ASSOCIATED_SIGNAL"),
                    ("STATE", "LAB_HARNESS_ASSOCIATED_RESULT_STATE")):
                target_id = observed_by_primitive.get(primitive)
                if target_id:
                    link(call_id, target_id, relationship,
                         "SINGLE_ALLOWLISTED_FIXTURE_OPERATION_NO_NATIVE_MESSAGE_SERIAL")
        for left, right in zip(event_ids, event_ids[1:]):
            link(left, right, "NEXT_IN_LAB_CAPTURE_ORDER_NOT_CAUSALITY",
                 "HARNESS_COLLECTION_ORDER_NO_CAUSALITY_ASSERTION")
        if model.get("capture_window"):
            time_id = add("TIME", "dbus_lab/capture_window", model["capture_window"],
                           "HOST_MONOTONIC_CAPTURE_WINDOW", node_kind="CLOCK_METADATA")
            for event_id in event_ids:
                link(time_id, event_id, "CAPTURE_WINDOW_CONTAINS", "SHARED_CAPTURE_WINDOW_NOT_EVENT_TIMESTAMP")
    elif schema == "P1_DBUS_INTROSPECTION_CONTRACT_CANDIDATE_V1":
        def dbus_node(node: dict[str, Any], prefix: str) -> None:
            for iface in node.get("interfaces", []):
                iface_id = add("STATE", f"{prefix}/interface/{iface['name']}",
                               {"interface": iface["name"], "annotations": iface.get("annotations", [])},
                               "INTERFACE_DECLARED", node_kind="DBUS_INTERFACE")
                for method in iface.get("methods", []):
                    call_id = add("CALL", f"{prefix}/method/{iface['name']}.{method['name']}",
                                  {"interface": iface["name"], "member": method["name"],
                                   "arguments": [a for a in method["args"] if a["direction"] == "in"],
                                   "annotations": method.get("annotations", [])}, declared, node_kind="DBUS_METHOD")
                    link(iface_id, call_id, "DECLARES_METHOD", "NATIVE_INTROSPECTION_DECLARED")
                    for index, arg in enumerate(method["args"]):
                        if arg["direction"] == "out":
                            ret = add("RETURN", f"{prefix}/method/{iface['name']}.{method['name']}/return/{index}",
                                      {"signature": arg["signature"], "name": arg.get("name")}, declared,
                                      node_kind="DBUS_RETURN_SIGNATURE")
                            link(call_id, ret, "HAS_DECLARED_RETURN_SIGNATURE", "NATIVE_INTROSPECTION_DECLARED")
                for signal in iface.get("signals", []):
                    event_id = add("EVENT", f"{prefix}/signal/{iface['name']}.{signal['name']}",
                                   {"interface": iface["name"], "member": signal["name"],
                                    "arguments": signal["args"], "annotations": signal.get("annotations", [])},
                                   declared, node_kind="DBUS_SIGNAL")
                    link(iface_id, event_id, "DECLARES_SIGNAL", "NATIVE_INTROSPECTION_DECLARED")
                for prop in iface.get("properties", []):
                    prop_id = add("VALUE", f"{prefix}/property/{iface['name']}.{prop['name']}",
                                  {"signature": prop["signature"], "access": prop["access"],
                                   "annotations": prop.get("annotations", [])}, declared,
                                  node_kind="DBUS_PROPERTY_CONTRACT")
                    link(iface_id, prop_id, "DECLARES_PROPERTY", "NATIVE_INTROSPECTION_DECLARED")
                    if prop["access"] in {"read", "readwrite"}:
                        read_id = add("READ", f"{prefix}/property/{iface['name']}.{prop['name']}/read",
                                      {"property_node": prop_id}, declared, node_kind="DBUS_PROPERTY_ACCESS")
                        link(prop_id, read_id, "READ_ACCESS_DECLARED", "NATIVE_INTROSPECTION_DECLARED")
                    if prop["access"] in {"write", "readwrite"}:
                        write_id = add("WRITE", f"{prefix}/property/{iface['name']}.{prop['name']}/write",
                                       {"property_node": prop_id, "execution": "NOT_PERFORMED"}, declared,
                                       node_kind="DBUS_PROPERTY_ACCESS")
                        link(prop_id, write_id, "WRITE_ACCESS_DECLARED", "NATIVE_INTROSPECTION_DECLARED")
            for child in node.get("nodes", []):
                dbus_node(child, f"{prefix}/node/{child.get('name') or '(unnamed)'}")
        root = {"name": model.get("root_node_name"), "interfaces": model.get("interfaces", []),
                "nodes": model.get("nodes", [])}
        dbus_node(root, "dbus")
    elif schema == "P1_ATSPI_ACCESSIBILITY_TREE_CANDIDATE_V1":
        def accessible(item: dict[str, Any], prefix: str) -> None:
            state_id = add("STATE", prefix, {"name": item.get("name"), "role": item.get("role"),
                                             "states": item.get("states", []),
                                             "accessible_id": item.get("accessible_id"),
                                             "process_id": item.get("process_id")},
                           "NATIVE_ATSPI_TREE_OBSERVED", node_kind="AT-SPI_ACCESSIBLE")
            for key, value in (item.get("attributes") or {}).items():
                val = add("VALUE", f"{prefix}/attribute/{key}", {"name": key, "value": value},
                          "NATIVE_ATSPI_PROPERTY_OBSERVED", node_kind="AT-SPI_ATTRIBUTE")
                link(state_id, val, "HAS_OBSERVED_ATTRIBUTE", "NATIVE_ATSPI_TREE_OBSERVED")
            for action in item.get("actions_available_not_invoked", []):
                call = add("CALL", f"{prefix}/action/{action.get('index')}", action,
                           "AVAILABLE_NOT_INVOKED", node_kind="AT-SPI_ACTION_CONTRACT")
                link(state_id, call, "ADVERTISES_ACTION", "NATIVE_ATSPI_TREE_OBSERVED")
            for relation in item.get("relations", []):
                target = add("FLOW", f"{prefix}/relation/{len(relations)}", relation,
                             "NATIVE_RELATION_DECLARED", node_kind="AT-SPI_RELATION")
                link(state_id, target, "ACCESSIBILITY_RELATION", "NATIVE_ATSPI_TREE_OBSERVED")
            for index, child in enumerate(item.get("children", [])):
                child_id_before = len(nodes)
                accessible(child, f"{prefix}/child/{index}")
                if len(nodes) > child_id_before:
                    link(state_id, nodes[child_id_before]["node_id"], "ACCESSIBLE_TREE_CHILD", "NATIVE_ATSPI_TREE_OBSERVED")
        for i, item in enumerate(model.get("desktop", {}).get("children", [])):
            accessible(item, f"desktop/{i}")
        if model.get("capture_window"):
            add("TIME", "capture_window", model["capture_window"], "NATIVE_MONOTONIC_CAPTURE", node_kind="CLOCK_METADATA")
    elif schema == "P1_WINDOWS_ETW_PROVIDER_METADATA_CANDIDATE_V1":
        provider_id = add("STATE", "ETW/provider", model.get("provider", {}),
                          "PROVIDER_METADATA_DECLARED", node_kind="ETW_PROVIDER")
        for index, event in enumerate(model.get("events", [])):
            event_id = add("EVENT", f"ETW/provider/event/{index}", event,
                          "EVENT_DESCRIPTOR_DECLARED_NOT_OBSERVED", node_kind="ETW_EVENT_DESCRIPTOR")
            link(provider_id, event_id, "DECLARES_EVENT_DESCRIPTOR", "WINDOWS_PROVIDER_METADATA")
    elif schema in {"P1_COM_TYPELIB_DESCRIPTION_V1", "P1_WINRT_WINMD_METADATA_CANDIDATE_V1",
                    "P1_GOBJECT_INTROSPECTION_CANDIDATE_V1"}:
        if schema == "P1_COM_TYPELIB_DESCRIPTION_V1":
            types = model.get("types_returned", [])
            model_family = "COM_TYPELIB"
        else:
            types = model.get("types", [])
            model_family = "WINRT_WINMD" if schema.startswith("P1_WINRT") else "GOBJECT_GI"
        if type(types) is not list:
            raise ValueError("APPLICATION_MODEL_TYPE_LIST_INVALID")
        for type_index, type_model in enumerate(types):
            if type(type_model) is not dict:
                raise ValueError("APPLICATION_MODEL_TYPE_INVALID")
            type_name = type_model.get("name", f"type_{type_index}")
            type_id = add("STATE", f"{model_family}/type/{type_index}",
                          {"namespace": type_model.get("namespace"), "name": type_name,
                           "type_kind": type_model.get("type_kind", type_model.get("info_type")),
                           "guid": type_model.get("guid"), "interfaces": type_model.get("interfaces",
                                                   type_model.get("implemented_interfaces", []))},
                          "TYPE_DECLARED_NOT_INSTANTIATED", node_kind=f"{model_family}_TYPE")
            interface_names = type_model.get("interfaces", type_model.get("implemented_interfaces", []))
            for interface_index, interface_name in enumerate(interface_names):
                iface = add("VALUE", f"{model_family}/type/{type_index}/interface/{interface_index}",
                            {"name": interface_name}, "INTERFACE_RELATION_DECLARED", node_kind="INTERFACE_REFERENCE")
                link(type_id, iface, "IMPLEMENTS_OR_REFERENCES_INTERFACE", "NATIVE_METADATA_DECLARED")
            methods = type_model.get("methods", [])
            for method_index, method in enumerate(methods):
                if type(method) is not dict:
                    continue
                method_name = method.get("name", f"method_{method_index}")
                args = method.get("parameters", method.get("arguments", []))
                call_id = add("CALL", f"{model_family}/type/{type_index}/method/{method_index}",
                              {"name": method_name, "native_symbol": method.get("symbol"),
                               "arguments": args, "can_throw": method.get("can_throw_gerror"),
                               "deprecated": method.get("deprecated"), "invocation": "NOT_PERFORMED"},
                              "DECLARED_NOT_EXECUTED", node_kind=f"{model_family}_METHOD")
                link(type_id, call_id, "DECLARES_METHOD", "NATIVE_METADATA_DECLARED")
                return_type = method.get("returnType", method.get("return_type_tag", method.get("return_type")))
                if return_type is not None:
                    ret_id = add("RETURN", f"{model_family}/type/{type_index}/method/{method_index}/return",
                                 {"native_type": return_type}, "RETURN_SIGNATURE_DECLARED",
                                 node_kind=f"{model_family}_RETURN_SIGNATURE")
                    link(call_id, ret_id, "HAS_RETURN_SIGNATURE", "NATIVE_METADATA_DECLARED")
                for arg_index, arg in enumerate(args if type(args) is list else []):
                    if type(arg) is not dict:
                        continue
                    value_id = add("VALUE", f"{model_family}/type/{type_index}/method/{method_index}/argument/{arg_index}",
                                   arg, "PARAMETER_DECLARED", node_kind=f"{model_family}_PARAMETER")
                    link(call_id, value_id, "HAS_PARAMETER_SIGNATURE", "NATIVE_METADATA_DECLARED")
            properties = type_model.get("properties", type_model.get("properties_or_fields", []))
            for property_index, prop in enumerate(properties):
                if type(prop) is not dict:
                    continue
                property_name = prop.get("name", f"property_{property_index}")
                value_id = add("VALUE", f"{model_family}/type/{type_index}/property/{property_index}",
                               {"name": property_name, "native_type": prop.get("type", prop.get("type_name",
                                                                      prop.get("type_tag", prop.get("vartype")))),
                                "access_flags": prop.get("flags"), "getter": prop.get("getter"),
                                "setter": prop.get("setter")}, "PROPERTY_DECLARED_NOT_READ",
                               node_kind=f"{model_family}_PROPERTY")
                link(type_id, value_id, "DECLARES_PROPERTY_OR_FIELD", "NATIVE_METADATA_DECLARED")
                if prop.get("getter"):
                    read_id = add("READ", f"{model_family}/type/{type_index}/property/{property_index}/read",
                                  {"getter": prop["getter"], "execution": "NOT_PERFORMED"},
                                  "READ_OPERATION_DECLARED", node_kind="PROPERTY_GETTER")
                    link(value_id, read_id, "GETTER_DECLARED", "NATIVE_METADATA_DECLARED")
                if prop.get("setter"):
                    write_id = add("WRITE", f"{model_family}/type/{type_index}/property/{property_index}/write",
                                   {"setter": prop["setter"], "execution": "NOT_PERFORMED"},
                                   "WRITE_OPERATION_DECLARED", node_kind="PROPERTY_SETTER")
                    link(value_id, write_id, "SETTER_DECLARED", "NATIVE_METADATA_DECLARED")
            for event_index, event in enumerate(type_model.get("events", type_model.get("signals", []))):
                if type(event) is not dict:
                    continue
                event_id = add("EVENT", f"{model_family}/type/{type_index}/event/{event_index}", event,
                               "EVENT_DECLARED_NOT_OBSERVED", node_kind=f"{model_family}_EVENT")
                link(type_id, event_id, "DECLARES_EVENT_OR_SIGNAL", "NATIVE_METADATA_DECLARED")
    elif schema == "P1_WINDOWS_UIA_CONTROL_MODEL_CANDIDATE_V1":
        for index, control in enumerate(model.get("controls", [])):
            state = add("STATE", f"UIA/control/{index}", {"automation_id": control.get("automation_id"),
                        "runtime_id": control.get("uia_runtime_id"), "name": control.get("name"),
                        "control_type": control.get("control_type"), "properties": control.get("properties")},
                        "WINDOWS_UIA_PROVIDER_CAPTURE_CLAIM", node_kind="WINDOWS_UIA_CONTROL")
            for action_index, pattern in enumerate(control.get("advertised_patterns", [])):
                call = add("CALL", f"UIA/control/{index}/pattern/{action_index}", {"pattern": pattern},
                           "AVAILABLE_NOT_INVOKED", node_kind="WINDOWS_UIA_CONTROL_PATTERN")
                link(state, call, "ADVERTISES_CONTROL_PATTERN", "WINDOWS_UIA_PROVIDER_CAPTURE_CLAIM")
        if model.get("window"):
            add("STATE", "UIA/window", model["window"], "WINDOWS_UIA_PROVIDER_CAPTURE_CLAIM", node_kind="WINDOWS_UIA_WINDOW")
    else:
        raise ValueError("APPLICATION_OPERATIONAL_PROJECTION_PROFILE_UNSUPPORTED")

    projection = {"schema": "P1_APPLICATION_OPERATIONAL_IR_PROJECTION_CANDIDATE_V1",
                  "contract_status": "CANDIDATE_NOT_HISTORICAL_GRAPH_CANON", "source_schema": schema,
                  "source_model_sha256": model_hash, "source_ref": source_ref,
                  "ir_alphabet": sorted(("VALUE", "STATE", "READ", "WRITE", "FLOW", "COND", "LOOP",
                                          "CALL", "RETURN", "EVENT", "TIME", "ERROR")),
                  "nodes": nodes, "relations": relations, "declared_extensions": [],
                  "unknowns": ["APPLICATION_SEMANTICS_NOT_INFERRED", "CAUSALITY_NOT_INFERRED",
                                "UNMAPPED_SOURCE_FIELDS_RETAINED_IN_SOURCE_MODEL"],
                  "information_loss": [],
                  "authority": {"decision_authority": "KX108_ONLY", "allowed_to_decide": False,
                                "allowed_to_act": False, "execution_authorized": False, "readonly": True}}
    projection["projection_sha256"] = hashlib.sha256(json.dumps(projection, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()
    return {"projection": projection, "source_model": model,
            "source_model_sha256": model_hash, "verified_hash_is_integrity_only": True}


def verify_application_operational_ir_projection(projection: Any, *, source_model: Any = None) -> dict[str, Any]:
    """Validate candidate schema and graph consistency; optionally compare its source model.

    The digest provides internal integrity only.  Supplying ``source_model``
    additionally checks deterministic projection fidelity against the current
    projector; neither check establishes source authenticity or runtime truth.
    """
    import hashlib
    fields = {"schema", "contract_status", "source_schema", "source_model_sha256", "source_ref",
              "ir_alphabet", "nodes", "relations", "declared_extensions", "unknowns",
              "information_loss", "authority", "projection_sha256"}
    if type(projection) is not dict or set(projection) != fields:
        raise ValueError("APPLICATION_OPERATIONAL_IR_FIELDS_INVALID")
    body = {key: value for key, value in projection.items() if key != "projection_sha256"}
    actual = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()
    if projection.get("projection_sha256") != actual:
        raise ValueError("APPLICATION_OPERATIONAL_IR_HASH_MISMATCH")
    try:
        contract = json.loads(_APPLICATION_OPERATIONAL_CONTRACT.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("APPLICATION_OPERATIONAL_IR_CONTRACT_UNAVAILABLE") from exc
    alphabet = sorted(IR_TOKENS)
    contract_node_kinds = (set(contract.get("built_in_candidate_node_kind_exact", []))
                           | {prefix + suffix for prefix in contract.get("built_in_candidate_node_kind_family_prefixes", [])
                              for suffix in contract.get("built_in_candidate_node_kind_family_suffixes", [])})
    code_node_kinds = set(_APPLICATION_NODE_KIND_EXACT) | {
        prefix + suffix for prefix in _APPLICATION_NODE_KIND_FAMILY_PREFIXES
        for suffix in _APPLICATION_NODE_KIND_FAMILY_SUFFIXES}
    if (contract.get("built_in_candidate_epistemic_statuses") != sorted(_APPLICATION_EPISTEMIC_STATUSES)
            or contract.get("built_in_candidate_relation_vocabulary") != sorted(_APPLICATION_RELATION_VOCABULARY)
            or contract_node_kinds != code_node_kinds
            or contract.get("node_fields") != ["node_id", "primitive", "source_ref", "payload", "epistemic_status", "node_kind"]
            or contract.get("relation_fields") != ["from_node", "to_node", "relationship", "epistemic_status", "causality"]):
        raise ValueError("APPLICATION_OPERATIONAL_IR_CODE_CONTRACT_DRIFT")
    if (projection.get("schema") != "P1_APPLICATION_OPERATIONAL_IR_PROJECTION_CANDIDATE_V1"
            or projection.get("contract_status") != "CANDIDATE_NOT_HISTORICAL_GRAPH_CANON"
            or contract.get("schema") != projection.get("schema")
            or contract.get("status") != "P1_CANDIDATE_NOT_HISTORICAL_GRAPH_CANON"
            or contract.get("historical_alphabet_source_sha256") != IR_SOURCE_SPEC_SHA256
            or contract.get("alphabet") != IR_SOURCE_CONTRACT.get("ir_alphabet")
            or projection.get("ir_alphabet") != alphabet):
        raise ValueError("APPLICATION_OPERATIONAL_IR_CONTRACT_INVALID")
    authority = projection.get("authority")
    if (type(authority) is not dict or authority != {"decision_authority": "KX108_ONLY", "allowed_to_decide": False,
            "allowed_to_act": False, "execution_authorized": False, "readonly": True}):
        raise ValueError("APPLICATION_OPERATIONAL_IR_AUTHORITY_INVARIANT")
    for key in ("source_schema", "source_ref"):
        if type(projection.get(key)) is not str or not projection[key].strip():
            raise ValueError("APPLICATION_OPERATIONAL_IR_SOURCE_INVALID")
    digest_pattern = re.compile(r"^[0-9a-f]{64}$")
    if type(projection.get("source_model_sha256")) is not str or not digest_pattern.fullmatch(projection["source_model_sha256"]):
        raise ValueError("APPLICATION_OPERATIONAL_IR_SOURCE_HASH_INVALID")
    for key in ("unknowns", "information_loss"):
        if (type(projection.get(key)) is not list
                or any(type(item) is not str or not item.strip() for item in projection[key])):
            raise ValueError("APPLICATION_OPERATIONAL_IR_EPISTEMIC_LIST_INVALID")
    extensions = projection.get("declared_extensions")
    extension_fields = {"extension_id", "kind", "value", "domain_node_kinds", "range_node_kinds",
                        "qualification_status", "evidence_refs"}
    if type(extensions) is not list:
        raise ValueError("APPLICATION_OPERATIONAL_IR_EXTENSIONS_INVALID")
    extension_by_kind_value: dict[tuple[str, str], dict[str, Any]] = {}
    extension_ids: set[str] = set()
    for extension in extensions:
        if type(extension) is not dict or set(extension) != extension_fields:
            raise ValueError("APPLICATION_OPERATIONAL_IR_EXTENSION_FIELDS_INVALID")
        kind, value, extension_id = (extension.get("kind"), extension.get("value"), extension.get("extension_id"))
        if (type(kind) is not str or kind not in {"NODE_KIND", "EPISTEMIC_STATUS", "RELATION"}
                or type(value) is not str or not value.strip()
                or type(extension_id) is not str or not extension_id.strip()
                or extension_id in extension_ids
                or extension.get("qualification_status") != "DECLARED_UNQUALIFIED"):
            raise ValueError("APPLICATION_OPERATIONAL_IR_EXTENSION_DECLARATION_INVALID")
        domains, ranges, refs = (extension.get("domain_node_kinds"), extension.get("range_node_kinds"),
                                 extension.get("evidence_refs"))
        if (type(domains) is not list or type(ranges) is not list
                or any(type(x) is not str or not x.strip() for x in domains + ranges)
                or type(refs) is not list or any(type(x) is not str or not x.strip() for x in refs)):
            raise ValueError("APPLICATION_OPERATIONAL_IR_EXTENSION_SCOPE_INVALID")
        if (kind == "RELATION") != bool(domains and ranges):
            raise ValueError("APPLICATION_OPERATIONAL_IR_EXTENSION_SCOPE_INVALID")
        key = (kind, value)
        if key in extension_by_kind_value:
            raise ValueError("APPLICATION_OPERATIONAL_IR_EXTENSION_DUPLICATE")
        extension_ids.add(extension_id)
        extension_by_kind_value[key] = extension

    nodes = projection.get("nodes")
    node_fields = {"node_id", "primitive", "source_ref", "payload", "epistemic_status", "node_kind"}
    if type(nodes) is not list:
        raise ValueError("APPLICATION_OPERATIONAL_IR_NODE_INVALID")
    node_by_id: dict[str, dict[str, Any]] = {}
    raw_ids: list[str] = []
    used_extensions: set[str] = set()
    source_prefix = projection["source_ref"] + "#"
    for node in nodes:
        if type(node) is not dict or set(node) != node_fields:
            raise ValueError("APPLICATION_OPERATIONAL_IR_NODE_FIELDS_INVALID")
        if (type(node["node_id"]) is not str or not node["node_id"].strip()
                or node["primitive"] not in alphabet
                or type(node["source_ref"]) is not str or not node["source_ref"].startswith(source_prefix)
                or type(node["epistemic_status"]) is not str or not node["epistemic_status"].strip()
                or type(node["node_kind"]) is not str or not node["node_kind"].strip()):
            raise ValueError("APPLICATION_OPERATIONAL_IR_NODE_INVALID")
        if not _is_builtin_application_node_kind(node["node_kind"]):
            ext = extension_by_kind_value.get(("NODE_KIND", node["node_kind"]))
            if ext is None:
                raise ValueError("APPLICATION_OPERATIONAL_IR_NODE_KIND_UNKNOWN")
            used_extensions.add(ext["extension_id"])
        if node["epistemic_status"] not in _APPLICATION_EPISTEMIC_STATUSES:
            ext = extension_by_kind_value.get(("EPISTEMIC_STATUS", node["epistemic_status"]))
            if ext is None:
                raise ValueError("APPLICATION_OPERATIONAL_IR_EPISTEMIC_STATUS_UNKNOWN")
            used_extensions.add(ext["extension_id"])
        path = node["source_ref"][len(source_prefix):]
        if not path.strip():
            raise ValueError("APPLICATION_OPERATIONAL_IR_NODE_SOURCE_REF_INVALID")
        expected_id = "appir_" + hashlib.sha256(
            f"{projection['source_model_sha256']}:{path}:{node['primitive']}".encode()).hexdigest()[:20]
        if node["node_id"] != expected_id:
            raise ValueError("APPLICATION_OPERATIONAL_IR_NODE_ID_NOT_DETERMINISTIC")
        try:
            json.dumps(node["payload"], ensure_ascii=False, sort_keys=True,
                       separators=(",", ":"), allow_nan=False)
        except (TypeError, ValueError):
            raise ValueError("APPLICATION_OPERATIONAL_IR_NODE_PAYLOAD_INVALID") from None
        raw_ids.append(node["node_id"])
        node_by_id[node["node_id"]] = node
    if len(raw_ids) != len(set(raw_ids)):
        raise ValueError("APPLICATION_OPERATIONAL_IR_NODE_ID_DUPLICATE")
    relations = projection.get("relations")
    relation_fields = {"from_node", "to_node", "relationship", "epistemic_status", "causality"}
    if type(relations) is not list:
        raise ValueError("APPLICATION_OPERATIONAL_IR_RELATION_INVALID")
    for relation in relations:
        if (type(relation) is not dict or set(relation) != relation_fields
                or type(relation["from_node"]) is not str or type(relation["to_node"]) is not str
                or relation["from_node"] not in node_by_id or relation["to_node"] not in node_by_id
                or type(relation["relationship"]) is not str or not relation["relationship"].strip()
                or type(relation["epistemic_status"]) is not str or not relation["epistemic_status"].strip()
                or type(relation["causality"]) is not str or relation["causality"] != "NOT_ASSERTED"):
            raise ValueError("APPLICATION_OPERATIONAL_IR_RELATION_INVALID")
        if relation["epistemic_status"] not in _APPLICATION_EPISTEMIC_STATUSES:
            ext = extension_by_kind_value.get(("EPISTEMIC_STATUS", relation["epistemic_status"]))
            if ext is None:
                raise ValueError("APPLICATION_OPERATIONAL_IR_EPISTEMIC_STATUS_UNKNOWN")
            used_extensions.add(ext["extension_id"])
        source_kind = node_by_id[relation["from_node"]]["node_kind"]
        target_kind = node_by_id[relation["to_node"]]["node_kind"]
        rel = relation["relationship"]
        if rel not in _APPLICATION_RELATION_VOCABULARY:
            ext = extension_by_kind_value.get(("RELATION", rel))
            if ext is None:
                raise ValueError("APPLICATION_OPERATIONAL_IR_RELATION_UNKNOWN")
            if source_kind not in ext["domain_node_kinds"] or target_kind not in ext["range_node_kinds"]:
                raise ValueError("APPLICATION_OPERATIONAL_IR_RELATION_NODE_INCOMPATIBLE")
            used_extensions.add(ext["extension_id"])
        compatibility = _APPLICATION_RELATION_RULES.get(rel)
        if compatibility and (not compatibility[0](source_kind) or not compatibility[1](target_kind)):
            raise ValueError("APPLICATION_OPERATIONAL_IR_RELATION_NODE_INCOMPATIBLE")
        if rel == "NEXT_IN_LAB_CAPTURE_ORDER_NOT_CAUSALITY" and (
                not source_kind.startswith("DBUS_LAB_") or not target_kind.startswith("DBUS_LAB_")):
            raise ValueError("APPLICATION_OPERATIONAL_IR_RELATION_NODE_INCOMPATIBLE")
    if source_model is not None:
        if type(source_model) is not dict:
            raise ValueError("APPLICATION_OPERATIONAL_IR_SOURCE_MODEL_INVALID")
        try:
            expected = application_model_to_operational_ir(
                source_model, source_ref=projection["source_ref"])["projection"]
        except (TypeError, ValueError) as exc:
            raise ValueError(f"APPLICATION_OPERATIONAL_IR_SOURCE_MODEL_INVALID:{exc}") from exc
        if expected != projection:
            raise ValueError("APPLICATION_OPERATIONAL_IR_SOURCE_MODEL_MISMATCH")
    fully_qualified = not used_extensions
    return {"status": ("CANDIDATE_STRUCTURE_VERIFIED" if fully_qualified else
                        "CANDIDATE_STRUCTURE_VALIDATED_WITH_DECLARED_UNQUALIFIED_EXTENSIONS"),
            "qualification": "FULL_BUILTIN_CANDIDATE_RULES" if fully_qualified else "PARTIAL_EXTENSION_UNQUALIFIED",
            "used_declared_extensions": sorted(used_extensions),
            "qualified_builtin_relation_count": sum(r["relationship"] in _APPLICATION_RELATION_VOCABULARY for r in relations),
            "node_count": len(nodes),
            "relation_count": len(relations), "integrity": "INTERNAL_HASH_ONLY",
            "authenticity": "NOT_ESTABLISHED", "runtime_behavior": "NOT_ESTABLISHED",
            "fidelity": "SOURCE_MODEL_MATCHED" if source_model is not None else "NOT_CHECKED_AGAINST_SOURCE_MODEL",
            "causality": "NOT_ASSERTED"}


def describe_windows_uia_control_model(capture: dict[str, Any], *, source_ref: str) -> dict[str, Any]:
    """Project a provider capture's properties and advertised patterns as declarations."""
    if type(capture) is not dict or capture.get("provider") != "WINDOWS_UI_AUTOMATION":
        raise ValueError("UIA_PROVIDER_CAPTURE_REQUIRED")
    snapshot = capture.get("snapshot")
    if type(snapshot) is not dict or type(snapshot.get("controls")) is not list:
        raise ValueError("UIA_SNAPSHOT_INVALID")
    controls = []
    for item in snapshot["controls"]:
        if type(item) is not dict:
            raise ValueError("UIA_CONTROL_INVALID")
        patterns = item.get("available_action_patterns", [])
        if type(patterns) is not list or any(type(p) is not str for p in patterns):
            raise ValueError("UIA_PATTERN_LIST_INVALID")
        controls.append({"automation_id": item.get("automation_id"), "control_type": item.get("control_type"),
                         "name": item.get("name"), "process_id": item.get("process_id"),
                         "uia_runtime_id": item.get("uia_runtime_id"),
                         "properties": {k: item.get(k) for k in ("enabled", "visible", "class_name", "rectangle")},
                         "advertised_patterns": patterns, "pattern_status": "AVAILABLE_NOT_INVOKED"})
    model = {"schema": "P1_WINDOWS_UIA_CONTROL_MODEL_CANDIDATE_V1", "source_ref": source_ref,
             "epistemic_status": "WINDOWS_UIA_PROVIDER_CAPTURE_CLAIM", "window": snapshot.get("window"),
             "controls": controls, "invocation_authorized": False,
             "note": "An advertised Control Pattern is a declared capability, not an observed invocation."}
    return {"model": model, **application_model_to_ir(model, source_ref=source_ref)}


__all__ = ["parse_dbus_introspection_xml", "reconstruct_dbus_introspection_xml", "discover_wsl_dbus_introspection",
           "call_wsl_dbus_readonly_lab_method", "run_wsl_dbus_synthetic_lab_profile", "validate_dbus_introspection_with_gio", "discover_wsl_gobject_namespace", "discover_wsl_gobject_catalog", "discover_windows_winmd_metadata", "discover_windows_winmd_catalog", "discover_registered_com_typelibs", "inspect_registered_com_typelibs", "discover_windows_etw_provider_catalog", "describe_windows_etw_provider", "introspect_com_typelib_file",
           "discover_wsl_atspi_tree", "application_model_to_ir", "application_model_to_operational_ir",
           "verify_application_operational_ir_projection", "describe_windows_uia_control_model"]
