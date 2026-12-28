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

from obsidia_ir_l2_v1 import decode_ir_to_value, encode_json_text_to_ir


MAX_DBUS_XML_BYTES = 1_000_000
_DBUS_NAME = re.compile(r"^(?:[A-Za-z_][A-Za-z0-9_]*)(?:\.[A-Za-z_][A-Za-z0-9_]*)+$")
_DBUS_PATH = re.compile(r"^/(?:[A-Za-z0-9_]+(?:/[A-Za-z0-9_]+)*)?$")
_DBUS_BASIC_TYPES = frozenset("ybnqiuxthdsogv")
_SAFE_BUS_METHODS = {"ListNames", "GetId"}


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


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

    interfaces: list[dict[str, Any]] = []
    for interface in (e for e in root if _local_name(e.tag) == "interface"):
        name = interface.get("name", "")
        if not _DBUS_NAME.fullmatch(name):
            raise ValueError("DBUS_INTERFACE_NAME_INVALID")
        methods: list[dict[str, Any]] = []
        signals: list[dict[str, Any]] = []
        properties: list[dict[str, Any]] = []
        for member in interface:
            tag = _local_name(member.tag)
            member_name = member.get("name", "")
            if tag in {"method", "signal"}:
                if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", member_name):
                    raise ValueError("DBUS_MEMBER_NAME_INVALID")
                args = []
                for arg in (x for x in member if _local_name(x.tag) == "arg"):
                    sig = arg.get("type", "")
                    direction = arg.get("direction", "out" if tag == "signal" else "in")
                    if not _valid_single_dbus_signature(sig):
                        raise ValueError("DBUS_SIGNATURE_INVALID")
                    if direction not in {"in", "out"}:
                        raise ValueError("DBUS_ARGUMENT_DIRECTION_INVALID")
                    args.append({"name": arg.get("name"), "signature": sig, "direction": direction})
                (methods if tag == "method" else signals).append({"name": member_name, "args": args})
            elif tag == "property":
                prop_name, sig, access = member_name, member.get("type", ""), member.get("access", "")
                if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", prop_name) or not _valid_single_dbus_signature(sig):
                    raise ValueError("DBUS_PROPERTY_CONTRACT_INVALID")
                if access not in {"read", "write", "readwrite"}:
                    raise ValueError("DBUS_PROPERTY_ACCESS_INVALID")
                properties.append({"name": prop_name, "signature": sig, "access": access})
        interfaces.append({"name": name, "methods": methods, "signals": signals, "properties": properties})

    children = [e.get("name") for e in root if _local_name(e.tag) == "node"]
    contract = {
        "schema": "P1_DBUS_INTROSPECTION_CONTRACT_CANDIDATE_V1",
        "source_ref": source_ref,
        "epistemic_status": "NATIVE_INTROSPECTION_DECLARED",
        "interfaces": interfaces,
        "child_nodes": children,
        "invocation_authorized": False,
        "methods_invoked": False,
        "external_authenticity": "NOT_ESTABLISHED_BY_XML_OR_HASH",
    }
    ir = encode_json_text_to_ir(json.dumps(contract, sort_keys=True, separators=(",", ":")), source_ref=source_ref)
    try:
        decoded = decode_ir_to_value(ir)
    except Exception as exc:
        raise ValueError("DBUS_CONTRACT_IR_ENCODING_FAILED") from exc
    if decoded != contract:
        raise ValueError("DBUS_CONTRACT_IR_ENCODING_FAILED")
    return {"contract": contract, "ir": ir}


def _contract_fingerprint(contract: dict[str, Any]) -> tuple[Any, ...]:
    return tuple((i["name"],
                  tuple((m["name"], tuple((a.get("name"), a["signature"], a["direction"]) for a in m["args"])) for m in i["methods"]),
                  tuple((s["name"], tuple((a.get("name"), a["signature"], a["direction"]) for a in s["args"])) for s in i["signals"]),
                  tuple((p["name"], p["signature"], p["access"]) for p in i["properties"])) for i in contract["interfaces"])


def reconstruct_dbus_introspection_xml(contract: dict[str, Any]) -> dict[str, Any]:
    """Rebuild standard introspection XML from a parsed structural contract."""
    if type(contract) is not dict or contract.get("schema") != "P1_DBUS_INTROSPECTION_CONTRACT_CANDIDATE_V1":
        raise ValueError("DBUS_CONTRACT_SCHEMA_REFUSED")
    node = ET.Element("node")
    for iface in contract.get("interfaces", []):
        iel = ET.SubElement(node, "interface", {"name": iface["name"]})
        for method in iface.get("methods", []):
            mel = ET.SubElement(iel, "method", {"name": method["name"]})
            for arg in method.get("args", []):
                attrs = {"type": arg["signature"], "direction": arg["direction"]}
                if arg.get("name"):
                    attrs["name"] = arg["name"]
                ET.SubElement(mel, "arg", attrs)
        for signal in iface.get("signals", []):
            sel = ET.SubElement(iel, "signal", {"name": signal["name"]})
            for arg in signal.get("args", []):
                attrs = {"type": arg["signature"]}
                if arg.get("name"):
                    attrs["name"] = arg["name"]
                ET.SubElement(sel, "arg", attrs)
        for prop in iface.get("properties", []):
            ET.SubElement(iel, "property", {"name": prop["name"], "type": prop["signature"], "access": prop["access"]})
    for child in contract.get("child_nodes", []):
        if type(child) is not str or not re.fullmatch(r"[A-Za-z0-9_]+", child):
            raise ValueError("DBUS_CHILD_NODE_INVALID")
        ET.SubElement(node, "node", {"name": child})
    text = ET.tostring(node, encoding="unicode")
    rebuilt = parse_dbus_introspection_xml(text, source_ref="p1-reconstructed-contract")
    return {"xml": text, "structural_roundtrip": _contract_fingerprint(contract) == _contract_fingerprint(rebuilt["contract"]),
            "classification": "STRUCTURAL_CONTRACT_RECONSTRUCTION", "object_created": False, "method_invoked": False}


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


def discover_wsl_dbus_introspection(destination: str, object_path: str) -> dict[str, Any]:
    """Read native introspection XML from a syntactically bounded D-Bus address."""
    if type(destination) is not str or not _DBUS_NAME.fullmatch(destination):
        raise ValueError("DBUS_DESTINATION_INVALID")
    if type(object_path) is not str or not _DBUS_PATH.fullmatch(object_path):
        raise ValueError("DBUS_OBJECT_PATH_INVALID")
    xml_text = _run_wsl_gdbus(["introspect", "--session", "--dest", destination, "--object-path", object_path, "--xml"])
    return parse_dbus_introspection_xml(xml_text, source_ref=f"wsl-dbus:{destination}:{object_path}")


def call_wsl_dbus_readonly_lab_method(method: str) -> dict[str, Any]:
    """Invoke only the two fixed, side-effect-free bus-daemon methods."""
    if method not in _SAFE_BUS_METHODS:
        raise ValueError("DBUS_LAB_METHOD_NOT_ALLOWLISTED")
    output = _run_wsl_gdbus(["call", "--session", "--dest", "org.freedesktop.DBus", "--object-path",
                             "/org/freedesktop/DBus", "--method", f"org.freedesktop.DBus.{method}"])
    return {"service": "org.freedesktop.DBus", "object_path": "/org/freedesktop/DBus", "method": method,
            "stdout": output.strip(), "epistemic_status": "NATIVE_METHOD_RETURN_OBSERVED", "method_allowlist": sorted(_SAFE_BUS_METHODS),
            "other_methods_invoked": False, "invocation_authorized": False}


def discover_wsl_gobject_namespace(namespace: str = "Gio") -> dict[str, Any]:
    """Use the installed PyGObject/GIRepository metadata reader in WSL."""
    if namespace not in {"GLib", "GObject", "Gio", "GModule"}:
        raise ValueError("GI_NAMESPACE_NOT_ALLOWLISTED")
    helper = Path(__file__).with_name("obsidia_gobject_introspection_probe_v1.py")
    if not helper.is_file():
        raise RuntimeError("GI_PROBE_SOURCE_UNAVAILABLE")
    translated = subprocess.run(["wsl.exe", "-e", "wslpath", "-a", str(helper)], capture_output=True,
                                text=True, timeout=5, check=False)
    if translated.returncode != 0:
        raise RuntimeError("GI_PROBE_PATH_TRANSLATION_FAILED")
    completed = subprocess.run(["wsl.exe", "-e", "/usr/bin/python3", translated.stdout.strip(), namespace],
                               capture_output=True, text=True, timeout=15, check=False)
    if completed.returncode != 0:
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
                    paths[arch] = {"registered_path": path, "exists": expanded.exists()}
                if paths:
                    versions.append({"version": version, "lcid": lcid, "platform_paths": paths})
        guids.append({"libid": guid, "name": library_name, "versions": versions})
    return {"schema": "P1_COM_TYPELIB_DISCOVERY_V1", "registered_libids_seen": len(guids), "registry_libid_total": total,
            "truncated": total > max_entries, "entries": guids, "servers_instantiated": False, "methods_invoked": False,
            "provenance": "LOCAL_REGISTRY_DECLARATION_NOT_EXTERNAL_ATTESTATION"}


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
           "call_wsl_dbus_readonly_lab_method", "discover_wsl_gobject_namespace", "discover_windows_winmd_metadata", "discover_registered_com_typelibs", "introspect_com_typelib_file",
           "application_model_to_ir", "describe_windows_uia_control_model"]
