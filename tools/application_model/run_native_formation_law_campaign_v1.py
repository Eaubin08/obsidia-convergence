from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
RUNTIME = ROOT / "assembly" / "g1_g2_runtime_v1"
OUT = ROOT / "P1_CONSOLIDATION" / "07_VALIDATION" / "P1_TRANSLATOR_CODEX1_MATHEMATICAL_FORMATION_LAWS_20261215"
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(RUNTIME))

import obsidia_application_model_discovery_v1 as native
from obsidia_native_formation_law_extraction_v1 import (
    com_descriptors, com_method_shape, common_ordered_signature, etw_event_shape, gobject_callable_shape, gobject_descriptors,
    summarize_descriptor_forms, winrt_descriptors, winrt_method_shape,
)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def safe_profile(name: str, fn):
    try:
        return {"status": "READ", "data": fn()}
    except Exception as exc:
        return {"status": "UNAVAILABLE_OR_REFUSED", "reason": f"{type(exc).__name__}:{str(exc)[:500]}"}


def etw_id(item: dict[str, Any]) -> str:
    return ":".join(str(item.get(k, "")) for k in ("event", "value", "version", "task", "opcode")) + ":" + json.dumps(item, sort_keys=True)


def winrt_type_shape(item: dict[str, Any]) -> dict[str, Any]:
    return {"attributes": item.get("attributes"), "interface_count": len(item.get("interfaces", [])),
            "generic_method_count": sum(bool(m.get("genericParameterCount")) for m in item.get("methods", [])),
            "property_count": len(item.get("properties", [])), "event_count": len(item.get("events", []))}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--espace-gi", action="append", default=[], help="espace GObject lu en plus des quatre par défaut (à répéter) ; un espace non installé est une erreur")
    declared = tuple(parser.parse_args().espace_gi)
    print("COM metadata extraction starting", flush=True)
    com_profile = safe_profile("COM", lambda: native.inspect_registered_com_typelibs(
        max_entries=512, max_libraries=512, max_types_per_library=64, max_members_per_type=64))
    print("COM metadata extraction finished", flush=True)
    winmd_profile = safe_profile("WinRT", _discover_winmd_catalog_built_helper)
    print("WinMD metadata extraction finished", flush=True)
    gobject_profile = safe_profile("GObject_GI", lambda: native.discover_wsl_gobject_catalog(
        declared=declared, max_namespaces=64, max_types_per_namespace=128, max_members_per_type=128))
    print("GObject/GI metadata extraction finished", flush=True)
    etw_profile = safe_profile("ETW", lambda: {
        "catalog": native.discover_windows_etw_provider_catalog(max_providers=4096),
        "metadata": [native.describe_windows_etw_provider(provider, max_events=2048)
                     for provider in ("Microsoft-Windows-Kernel-Process", "Microsoft-Windows-Kernel-File",
                                      "Microsoft-Windows-UIAutomationCore", "Microsoft-Windows-Win32k",
                                      "Microsoft-Windows-Shell-Core", "Microsoft-Windows-Kernel-EventTracing")]
    })
    print("ETW metadata extraction finished", flush=True)

    families: list[dict[str, Any]] = []
    cross_family_signatures: list[dict[str, Any]] = []
    if com_profile["status"] == "READ":
        raw = com_profile["data"]
        types, methods, properties = com_descriptors(raw)
        if methods:
            method = methods[0]
            parameters = []
            for argument in method.get("parameters", []):
                flags = int(argument.get("parameter_flags", 0))
                fin, fout = bool(flags & 1), bool(flags & 2)
                direction = "INOUT" if fin and fout else "IN" if fin else "OUT" if fout else "UNSPECIFIED"
                parameters.append({"native_type": {"system": "COM_VARTYPE", "name": argument.get("type_name"),
                                                      "raw_vartype": argument.get("vartype")},
                                   "direction": direction, "direction_source": "ITypeInfo PARAMFLAG bits",
                                   "optional": bool(flags & 16)})
            cross_family_signatures.append(common_ordered_signature(
                "COM", method["id"], parameters,
                {"system": "COM_VARTYPE", "name": method.get("return_type_name"),
                 "raw_vartype": method.get("return_vartype")}))
        families += [
            summarize_descriptor_forms("COM_TYPE", types, identity=lambda x: x["id"],
                                       group_id=lambda x: x["holdout_group"],
                                       shape=lambda x: {"type_kind": x["type_kind"],
                                                        "declared_method_count": x["functions_total"],
                                                        "declared_property_count": x["variables_total"],
                                                        "implemented_interface_count": len(x["implemented_interfaces"]) }),
            summarize_descriptor_forms("COM_METHOD", methods, identity=lambda x: x["id"],
                                       shape=com_method_shape, group_id=lambda x: x["holdout_group"]),
            summarize_descriptor_forms("COM_PROPERTY_OR_FIELD", properties, identity=lambda x: x["id"],
                                       group_id=lambda x: x["holdout_group"],
                                       shape=lambda x: {"vartype": x.get("type_name"), "flags": x.get("flags")}),
        ]
        com_counts = {"registered_libids_seen": raw.get("registered_libids_seen"),
                      "existing_paths_discovered": raw.get("existing_paths_discovered"),
                      "libraries_considered": raw.get("libraries_considered"),
                      "metadata_read": raw.get("metadata_read"), "unreadable": raw.get("unreadable"),
                      "types_analyzed": len(types), "methods_analyzed": len(methods),
                      "properties_or_fields_analyzed": len(properties), "truncated": raw.get("truncated"),
                      "servers_instantiated": False, "members_invoked": False}
    else:
        com_counts = {"status": com_profile["status"], "reason": com_profile.get("reason")}

    if winmd_profile["status"] == "READ":
        raw = winmd_profile["data"]
        types, methods, members = winrt_descriptors(raw)
        if methods:
            method = methods[0]
            parameters = [{"native_type": {"system": "WINRT_SIGNATURE_TYPE", "native": t},
                           "direction": "NOT_EXPOSED_BY_THIS_READER", "direction_source": "UNAVAILABLE",
                           "optional": "NOT_EXPOSED"} for t in method.get("parameters", [])]
            cross_family_signatures.append(common_ordered_signature(
                "WinRT", method["id"], parameters,
                {"system": "WINRT_SIGNATURE_TYPE", "native": method.get("returnType")}))
        families += [
            summarize_descriptor_forms("WINRT_TYPE", types, identity=lambda x: x["id"], shape=winrt_type_shape,
                                       group_id=lambda x: x["holdout_group"]),
            summarize_descriptor_forms("WINRT_METHOD", methods, identity=lambda x: x["id"], shape=winrt_method_shape,
                                       group_id=lambda x: x["holdout_group"]),
            summarize_descriptor_forms("WINRT_PROPERTY_OR_EVENT", members, identity=lambda x: x["id"],
                                       group_id=lambda x: x["holdout_group"],
                                       shape=lambda x: {"member_family": x.get("member_family"), "type": x.get("type", x.get("eventType")),
                                                        "index_arity": len(x.get("indexParameters", [])),
                                                        "getter": bool(x.get("getter")), "setter": bool(x.get("setter"))}),
        ]
        winmd_counts = {"files_discovered": raw.get("files_discovered"), "files_considered": raw.get("files_considered"),
                        "types_analyzed": len(types), "methods_analyzed": len(methods),
                        "properties_and_events_analyzed": len(members),
                        "metadata_refusals": sum(r.get("status") != "METADATA_READ" for r in raw.get("records", [])),
                        "classes_activated": False, "methods_invoked": False}
    else:
        winmd_counts = {"status": winmd_profile["status"], "reason": winmd_profile.get("reason")}

    if gobject_profile["status"] == "READ":
        raw = gobject_profile["data"]
        types, callables, members = gobject_descriptors(raw)
        if callables:
            callable_item = callables[0]
            direction_names = {0: "IN", 1: "OUT", 2: "INOUT"}
            parameters = [{"native_type": {"system": "GI_TYPE_TAG", "native": a.get("type_tag")},
                           "direction": direction_names.get(a.get("direction"), "UNKNOWN_NATIVE_DIRECTION"),
                           "direction_source": "GIRepository ArgInfo.get_direction",
                           "optional": a.get("may_be_null", "NOT_EXPOSED")} for a in callable_item.get("arguments", [])]
            cross_family_signatures.append(common_ordered_signature(
                "GObject_GI", callable_item["id"], parameters,
                {"system": "GI_TYPE_TAG", "native": callable_item.get("return_type_tag")}))
        families += [
            summarize_descriptor_forms("GOBJECT_TYPE", types, identity=lambda x: x["id"],
                                       group_id=lambda x: x["holdout_group"],
                                       shape=lambda x: {"introspection_kind": x.get("info_type")}),
            summarize_descriptor_forms("GOBJECT_CALLABLE", callables, identity=lambda x: x["id"],
                                       shape=gobject_callable_shape, group_id=lambda x: x["holdout_group"]),
            summarize_descriptor_forms("GOBJECT_PROPERTY_OR_SIGNAL", members, identity=lambda x: x["id"],
                                       group_id=lambda x: x["holdout_group"],
                                       shape=lambda x: {"member_family": x.get("member_family"),
                                                        "type_tag": x.get("type_tag", x.get("return_type_tag")),
                                                        "argument_count": x.get("argument_count"), "flags": x.get("flags")}),
        ]
        gobject_counts = {"namespaces_available": len(raw.get("catalog", {}).get("namespaces", {})),
                          "namespaces_considered": raw.get("namespaces_considered"), "types_analyzed": len(types),
                          "callables_analyzed": len(callables), "properties_and_signals_analyzed": len(members),
                          "constructors_called": False, "members_invoked": False,
                          "namespace_refusals": sum(r.get("status") != "PROFILE_INSPECTED" for r in raw.get("records", []))}
    else:
        gobject_counts = {"status": gobject_profile["status"], "reason": gobject_profile.get("reason")}

    if etw_profile["status"] == "READ":
        raw = etw_profile["data"]
        events = [{**event, "holdout_group": str(provider.get("provider_name") or provider.get("name")
                                                    or provider.get("provider") or f"ALLOWLIST_PROVIDER_{index}")}
                  for index, provider in enumerate(raw["metadata"])
                  for event in provider.get("events", [])]
        families.append(summarize_descriptor_forms("ETW_EVENT_DECLARATION", events,
                                                    identity=etw_id, shape=etw_event_shape,
                                                    group_id=lambda x: x["holdout_group"]))
        etw_counts = {"providers_discovered": raw["catalog"].get("provider_count_reported"),
                      "allowlisted_manifests_inspected": len(raw["metadata"]),
                      "event_descriptors_analyzed": len(events), "trace_sessions_started": False,
                      "events_captured": False}
    else:
        etw_counts = {"status": etw_profile["status"], "reason": etw_profile.get("reason")}

    dbus_script = RUNTIME / "tools" / "application_model" / "dbus_binary_representation_profile_wsl.py"
    dbus_profile = safe_profile("D-Bus binary", lambda: _run_dbus_profile(dbus_script))
    print("D-Bus binary profiles finished", flush=True)
    dbus_data = dbus_profile.get("data", {}) if dbus_profile["status"] == "READ" else {}

    write_json(OUT / "IR_CROSS_FAMILY_FORMATION_LAW_REUSE.json", {
        "schema": "IR_CROSS_FAMILY_FORMATION_LAW_REUSE_V1",
        "law": {"name": "ordered argument slots with a distinct result slot",
                "origin": "native signatures exposed by ITypeInfo, System.Reflection.Metadata and GIRepository",
                "scope": "structural formation only; type systems and invocation semantics remain distinct"},
        "applications": cross_family_signatures,
        "families_applied": sorted({item["source_family"] for item in cross_family_signatures}),
        "all_formed": all([item.get("formation_status") == "WELL_FORMED_NATIVE_TYPES_OPAQUE"
                            and [p["position"] for p in item["parameters"]] == list(range(item["parameter_count"]))
                            for item in cross_family_signatures]),
        "type_equivalence_across_families_asserted": False,
        "status": "CROSS_FAMILY_STRUCTURAL_RULE_REUSED" if len(cross_family_signatures) >= 2
                  and all(item.get("formation_status") == "WELL_FORMED_NATIVE_TYPES_OPAQUE"
                          for item in cross_family_signatures) else "INSUFFICIENT_OR_UNQUALIFIED_FAMILIES",
    })

    result = {
        "schema": "IR_NATIVE_FORMATION_LAW_EXTRACTION_V1",
        "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "extraction_modes": {"contract_extraction": True, "empirical_form_grouping": True,
                             "rule_induction_claimed": False, "application_classes_activated": False,
                             "described_methods_invoked": False},
        "sources": {
            "COM": {"native_interfaces": "ITypeLib/ITypeInfo via LoadTypeLibEx(REGKIND_NONE)",
                    "source_sha256": sha(RUNTIME / "obsidia_application_model_discovery_v1.py"), **com_counts},
            "WinRT": {"native_interfaces": "System.Reflection.Metadata / PEReader", **winmd_counts},
            "GObject_GI": {"native_interfaces": "GIRepository through installed PyGObject introspection", **gobject_counts},
            "ETW": {"native_interfaces": "logman provider catalog + wevtutil allowlisted provider metadata",
                    **etw_counts},
            "D-Bus_binary": dbus_data if dbus_data else dbus_profile,
        },
        "formation_rules_extracted": [
            {"rule_id": "COM-METHOD-SIGNATURE-ORDERED-V1", "origin": "native ITypeInfo FUNCDESC metadata",
             "formation": "method descriptor = invocation kind + ordered parameter descriptors + return VARTYPE",
             "constraints": ["parameter order preserved", "parameter flags are native bit fields", "type GUID identity is scoped by typelib/type GUID"],
             "status": "NATIVE_DECLARATION_EXTRACTION; no method invocation"},
            {"rule_id": "WINRT-METHOD-SIGNATURE-V1", "origin": "System.Reflection.Metadata MethodDefinition.DecodeSignature",
             "formation": "method = ordered parameter type sequence + return type + generic parameter count + metadata attributes",
             "constraints": ["metadata token scoped to assembly", "generic parameters retained as signature terms"],
             "status": "NATIVE_DECLARATION_EXTRACTION; no class activation"},
            {"rule_id": "GOBJECT-CALLABLE-CONTRACT-V1", "origin": "GIRepository callable info",
             "formation": "callable = ordered arguments(direction,type,nullability) + return type + declared GError capability",
             "constraints": ["type tags are GI-local identifiers", "runtime invocation not implied"],
             "status": "NATIVE_DECLARATION_EXTRACTION"},
            {"rule_id": "ETW-EVENT-DESCRIPTOR-V1", "origin": "wevtutil provider metadata",
             "formation": "event declaration = only fields exposed by provider manifest reader",
             "constraints": ["missing template fields remain unknown", "declared event is not captured instance"],
             "status": "PARTIAL_NATIVE_METADATA_EXTRACTION"},
            {"rule_id": "DBUS-GIO-BINARY-ROUNDTRIP-V1", "origin": "Gio.DBusMessage.to_blob/new_from_blob",
             "formation": "typed body signature + selected byte order -> message octets -> parsed typed body",
             "constraints": ["only listed signatures", "no bus transmission", "no service call"],
             "status": "PROFILE_QUALIFIED" if dbus_data.get("profiles_run", 0) == dbus_data.get("passed", -1) else "PARTIAL_OR_UNAVAILABLE"},
        ],
        "family_form_summaries": families,
        "limits": ["structural recurrence in a deterministic holdout does not prove a universal rule",
                   "metadata counts are declarations, not executable capabilities", "no behavior inferred from method signatures",
                   "binary D-Bus profile is bounded to listed messages/signatures", "raw COM/WinRT/ETW wire ABI was not inferred"],
    }
    write_json(OUT / "IR_NATIVE_FORMATION_RULE_EXTRACTION.json", result)
    write_json(OUT / "IR_STRUCTURAL_GENERALIZATION_RESULTS.json", {
        "schema": "IR_STRUCTURAL_GENERALIZATION_RESULTS_V1", "status": "EMPIRICAL_BOUNDED",
        "algorithm": "canonical descriptor shape grouping; deterministic 80/20 hash holdout; no universal induction",
        "families": families, "rules_used_out_of_sample": False,
        "holdout_interpretation": "frequency/reuse of seen structural shapes only; does not validate semantic correctness",
    })
    write_json(OUT / "IR_CONSTRAINT_EXTRACTION_RESULTS.json", {
        "schema": "IR_CONSTRAINT_EXTRACTION_RESULTS_V1", "extracted_contract_constraint_categories": [
            "ordered parameter cardinality", "parameter native type", "parameter direction flags",
            "optional/default parameter flags where exposed", "return type", "generic parameter count",
            "interface/type identity scope", "GI argument direction/nullability", "GI declared GError capability",
            "ETW event descriptor fields present in metadata", "D-Bus signature/type/alignment enforced by Gio parser/serializer"],
        "not_extracted": ["unexposed COM wire layout", "WinRT runtime behavior", "ETW payload schema fields omitted by native query", "unlisted D-Bus types"],
        "native_validation": {"Gio_binary_roundtrip_profiles": dbus_data.get("passed", 0), "attempted": dbus_data.get("profiles_run", 0)},
        "universal_constraints_claimed": False,
    })
    write_json(OUT / "IR_NATIVE_VALIDATOR_LEARNING_RESULTS.json", {
        "schema": "IR_NATIVE_VALIDATOR_LEARNING_RESULTS_V1", "native_validators": [
            {"validator": "Gio.DBusMessage.new_from_blob", "input": "serialized message octets", "accepted_profiles": dbus_data.get("passed", 0),
             "rejected_profiles": dbus_data.get("profiles_run", 0) - dbus_data.get("passed", 0),
             "invalid_message_profiles_refused": dbus_data.get("negative_refused", 0),
             "scope": "listed typed bodies and endian profiles"},
            {"validator": "LoadTypeLibEx(REGKIND_NONE)", "input": "local registered type library file", "scope": "metadata decode only; records refusals"},
            {"validator": "System.Reflection.Metadata/PEReader", "input": "Windows WinMD files", "scope": "metadata read only"}],
        "invalid_structures_generated": 0,
        "reason": "this extraction pass uses native readers and binary roundtrips; no invalid native files were written or loaded",
        "no_universal_acceptance_claim": True,
    })
    print(json.dumps({"out": str(OUT), "com": com_counts, "winmd": winmd_counts,
                      "gobject": gobject_counts, "etw": etw_counts,
                      "dbus_binary": {"profiles_run": dbus_data.get("profiles_run"), "passed": dbus_data.get("passed")},
                      "families": len(families)}, indent=2))


def _run_dbus_profile(script: Path) -> dict[str, Any]:
    translated = subprocess.run(["wsl.exe", "-e", "wslpath", "-a", str(script)], capture_output=True,
                                text=True, encoding="utf-8", errors="strict", timeout=10, check=False)
    if translated.returncode != 0:
        raise RuntimeError("WSL_PATH_TRANSLATION_FAILED")
    completed = subprocess.run(["wsl.exe", "-e", "/usr/bin/python3", translated.stdout.strip()],
                               capture_output=True, text=True, encoding="utf-8", errors="strict", timeout=30, check=False)
    if completed.returncode != 0:
        raise RuntimeError("DBUS_GIO_BINARY_PROFILE_FAILED:" + completed.stderr[-600:])
    return json.loads(completed.stdout)


def _discover_winmd_catalog_built_helper() -> dict[str, Any]:
    """Use the already-built metadata reader once per file, avoiding repeated builds."""
    root = Path(r"C:\Windows\System32\WinMetadata")
    helper = RUNTIME / "tools" / "application_model" / "WinMDMetadataReader" / "bin" / "Debug" / "net10.0" / "WinMDMetadataReader.dll"
    if not helper.is_file() or not root.is_dir():
        return native.discover_windows_winmd_catalog(max_files=64)
    files = sorted(root.glob("*.winmd"), key=lambda path: path.name.casefold())[:64]
    records = []
    for path in files:
        try:
            completed = subprocess.run(["dotnet", str(helper), str(path)], capture_output=True,
                                       text=True, timeout=30, check=False)
            if completed.returncode != 0:
                records.append({"path": path.name, "status": "REFUSED_OR_UNREADABLE",
                                "reason": completed.stderr[-300:]})
                continue
            data = json.loads(completed.stdout)
            if data.get("schema") != "P1_WINRT_WINMD_METADATA_CANDIDATE_V1" or data.get("classInstantiated") is not False:
                raise ValueError("WINMD_METADATA_CONTRACT_MISMATCH")
            records.append({"path": path.name, "assembly": data.get("assembly"), "status": "METADATA_READ",
                            "types_returned": len(data.get("types", [])), "truncated": data.get("typeEnumerationTruncated"),
                            "result": data})
        except Exception as exc:
            records.append({"path": path.name, "status": "REFUSED_OR_UNREADABLE",
                            "reason": f"{type(exc).__name__}:{str(exc)[:300]}"})
    return {"schema": "P1_WINRT_WINMD_CATALOG_V1", "directory": str(root), "files_discovered": len(list(root.glob("*.winmd"))),
            "files_considered": len(records), "records": records, "truncated": len(list(root.glob("*.winmd"))) > len(records),
            "class_instantiated": False, "method_invoked": False,
            "qualification_scope": "BOUNDED_LOCAL_METADATA_PROFILES_USING_BUILT_SYSTEM_REFLECTION_METADATA_READER"}


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
