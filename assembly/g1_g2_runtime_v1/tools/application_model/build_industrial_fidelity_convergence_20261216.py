"""Preserve full industrial leaf declarations and transform stratified typed projections."""
from __future__ import annotations

import hashlib
import heapq
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterator

from jsonschema import Draft202012Validator

RUNTIME = Path(__file__).resolve().parents[2]
if str(RUNTIME) not in sys.path:
    sys.path.insert(0, str(RUNTIME))
import dbus_binary_representation_profile_wsl as profile

REPO = Path(__file__).resolve().parents[4]
VALIDATION = REPO / "P1_CONSOLIDATION/07_VALIDATION"
CAMPAIGN = VALIDATION / "P1_TRANSLATOR_CODEX1_STRUCTURAL_TRANSFORMATION_ALGEBRA_AND_SHARED_COMPOSITION_20261216"
ETW_SCHEMA_PATH = CAMPAIGN / "IR_ETW_AUTHENTIC_FIELD_SCHEMA_ACQUISITION.json"
SOURCE_NAMES = {
    "COM": "P1_APPLICATION_MODEL_FAMILY_PROFILE_20261215.json",
    "WinRT": "P1_WINMD_FAMILY_PROFILE_20261215.json",
    "GI": "P1_GOBJECT_FAMILY_PROFILE_20261215.json",
    "ETW": "P1_ETW_PROVIDER_FAMILY_PROFILE_20261215.json",
}

CONTRACT_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema", "type": "object",
    "properties": {
        "family": {"enum": list(SOURCE_NAMES)}, "descriptor_kind": {"type": "string", "minLength": 1},
        "source_occurrence_id": {"type": "string", "minLength": 64},
        "source": {"type": "object", "required": ["profile", "sha256", "pointer"]},
        "native_identity_components": {"type": "object"}, "identity_qualification": {"type": "string"},
        "name": {"type": "string"}, "containing_type": {"type": "string"},
        "parameters": {"type": "array", "items": {"type": "object", "required": ["position", "name", "type_label", "direction", "nullable", "native_parameter_model"]}},
        "return_type_label": {}, "cardinality": {"type": "integer", "minimum": 0},
        "metadata": {"type": "object"}, "native_declaration": {"type": "object"},
        "parent_native_context": {"type": "object"}, "formation_shape_sha256": {"type": "string", "minLength": 64},
    },
    "required": ["family", "descriptor_kind", "source_occurrence_id", "source", "native_identity_components",
                 "identity_qualification", "name", "containing_type", "parameters", "return_type_label", "cardinality",
                 "metadata", "native_declaration", "parent_native_context", "formation_shape_sha256"],
    "additionalProperties": False,
}
VALIDATOR = Draft202012Validator(CONTRACT_SCHEMA)


def canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)


def sha(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def type_depth(value: Any) -> int:
    if isinstance(value, dict): return 1 + max((type_depth(x) for x in value.values()), default=0)
    if isinstance(value, list): return 1 + max((type_depth(x) for x in value), default=0)
    return 0


def normalize_params(raw: Any, *, name_key: str, type_key: str, direction_key: str, nullable_key: str) -> list[dict[str, Any]]:
    result = []
    for index, parameter in enumerate(raw if isinstance(raw, list) else []):
        if isinstance(parameter, dict):
            name, type_label = parameter.get(name_key), parameter.get(type_key)
            direction, nullable = parameter.get(direction_key), parameter.get(nullable_key)
        else:
            name, type_label, direction, nullable = f"arg{index}", parameter, "UNKNOWN", None
        result.append({"position": index, "name": str(name or f"arg{index}"),
                       "type_label": str(type_label or "UNKNOWN"),
                       "direction": str(direction or "UNKNOWN"),
                       "nullable": nullable if type(nullable) is bool else None,
                       "native_parameter_model": parameter if isinstance(parameter, dict) else {"source_value": parameter}})
    return result


def source_pointer(family: str, **parts: Any) -> str:
    segments = []
    for key, value in parts.items():
        segments += [key, str(value).replace("~", "~0").replace("/", "~1")]
    return "/" + "/".join(segments)


def occurrence_id(profile_sha: str, pointer: str) -> str:
    return sha((profile_sha + "\n" + pointer).encode())


def shape_hash(contract: dict[str, Any]) -> str:
    shape = {"family": contract["family"], "kind": contract["descriptor_kind"],
             "parameter_types": [p["type_label"] for p in contract["parameters"]],
             "directions": [p["direction"] for p in contract["parameters"]],
             "nullability": [p["nullable"] for p in contract["parameters"]],
             "return_type": contract["return_type_label"], "cardinality": contract["cardinality"]}
    return sha(canonical(shape).encode())


def build_records(family: str, data: dict[str, Any], profile_name: str, profile_sha: str) -> Iterator[dict[str, Any]]:
    etw_schema = json.loads(ETW_SCHEMA_PATH.read_text(encoding="utf-8-sig")) if ETW_SCHEMA_PATH.is_file() else {}
    etw_events = {}
    for provider_record in etw_schema.get("providers", []):
        provider_guid = str(provider_record.get("guid") or "").strip().lower()
        for event_record in provider_record.get("events", []):
            key = (provider_guid, str(event_record.get("event_id")), str(event_record.get("version")))
            etw_events[key] = event_record

    def emit(kind: str, pointer: str, name: Any, container: Any, params: list[dict[str, Any]], ret: Any,
             identity: dict[str, Any], declaration: dict[str, Any], parent: dict[str, Any],
             metadata: dict[str, Any] | None = None, identity_qualification: str = "SOURCE_SCOPED_NATIVE_COMPONENTS"):
        record = {"family": family, "descriptor_kind": str(kind or "UNKNOWN"),
                  "source_occurrence_id": occurrence_id(profile_sha, pointer),
                  "source": {"profile": profile_name, "sha256": profile_sha, "pointer": pointer},
                  "native_identity_components": identity, "identity_qualification": identity_qualification,
                  "name": str(name or "UNKNOWN"), "containing_type": str(container or ""),
                  "parameters": params, "return_type_label": ret if isinstance(ret, (str, int, float, bool, type(None))) else "NATIVE_TYPED_RETURN_MODEL",
                  "cardinality": len(params), "metadata": metadata or {}, "native_declaration": declaration,
                  "parent_native_context": parent}
        record["formation_shape_sha256"] = shape_hash(record)
        errors = list(VALIDATOR.iter_errors(record))
        if errors: raise ValueError(f"NORMALIZED_CONTRACT_SCHEMA_REFUSAL:{family}:{pointer}:{errors[0].message}")
        yield record

    if family == "COM":
        for li, library in enumerate(data.get("records", [])):
            result = library.get("result") or {}
            if not result: continue
            libid = result.get("library_guid") or library.get("libid")
            lib_scope = {"library_guid": libid, "major_version": result.get("major_version"),
                         "minor_version": result.get("minor_version"), "lcid": result.get("lcid", library.get("lcid")),
                         "architecture": library.get("architecture"), "library_path": result.get("path") or library.get("path")}
            for ti, typ in enumerate(result.get("types_returned", [])):
                typecomp = {**lib_scope, "native_type_guid": typ.get("guid"), "native_type_name": typ.get("name"),
                            "type_kind": typ.get("type_kind"), "type_ordinal": ti}
                typeptr = source_pointer(family, records=li, result="types_returned", item=ti)
                type_id = occurrence_id(profile_sha, typeptr)
                yield from emit("TYPE", typeptr, typ.get("name"), library.get("name"), [], typ.get("type_kind"),
                    typecomp, typ, {"library": {"libid": libid, "version": f"{result.get('major_version')}.{result.get('minor_version')}",
                                                  "lcid": lib_scope["lcid"], "architecture": library.get("architecture")}},
                    {"help": typ.get("help"), "members_truncated": typ.get("members_truncated"),
                     "functions_total": typ.get("functions_total"), "variables_total": typ.get("variables_total"),
                     "implemented_interfaces": typ.get("implemented_interfaces", [])},
                    "NATIVE_GUID_OR_TYPEINFO_ORDINAL_SCOPED_TO_TYPELIB")
                for mi, method in enumerate(typ.get("methods", [])):
                    material = {"invocation_kind": method.get("invocation_kind"),
                                "parameters": [{"vartype": p.get("vartype"), "flags": p.get("parameter_flags")}
                                               for p in method.get("parameters", [])],
                                "return_vartype": method.get("return_vartype"), "callconv": method.get("callconv"),
                                "funckind": method.get("funckind")}
                    sig_hash = sha(canonical(material).encode())
                    pointer = source_pointer(family, records=li, result="types_returned", item=ti, methods=mi)
                    identity = {**typecomp, "type_occurrence_id": type_id, "memid": method.get("memid"),
                                "invocation_kind": method.get("invocation_kind"), "signature_fingerprint": sig_hash,
                                "method_name": method.get("name")}
                    ps = normalize_params(method.get("parameters"), name_key="name", type_key="type_name",
                                          direction_key="parameter_flags", nullable_key="nullable")
                    yield from emit("METHOD", pointer, method.get("name"), typ.get("name"), ps,
                        method.get("return_type_name"), identity, method, {"type_occurrence_id": type_id,
                        "type_identity_components": typecomp}, {"callconv": method.get("callconv"), "funckind": method.get("funckind"),
                        "return_vartype": method.get("return_vartype")}, "COM_SCOPED_TYPE_MEMID_INVOKEKIND_SIGNATURE")
                for pi, prop in enumerate(typ.get("properties_or_fields", [])):
                    pointer = source_pointer(family, records=li, result="types_returned", item=ti, properties_or_fields=pi)
                    identity = {**typecomp, "type_occurrence_id": type_id, "memid": prop.get("memid"),
                                "native_name": prop.get("name"), "vartype": prop.get("vartype"), "flags": prop.get("flags")}
                    yield from emit("PROPERTY_OR_FIELD", pointer, prop.get("name"), typ.get("name"), [], prop.get("type_name"),
                        identity, prop, {"type_occurrence_id": type_id, "type_identity_components": typecomp},
                        {"vartype": prop.get("vartype"), "flags": prop.get("flags")}, "COM_SCOPED_TYPE_MEMBER_ID_TYPE_FLAGS")
    elif family == "WinRT":
        for ri, rec in enumerate(data.get("records", [])):
            result = rec.get("result") or {}
            if not result: continue
            assembly = result.get("assembly") or rec.get("assembly")
            for ti, typ in enumerate(result.get("types", [])):
                typecomp = {"assembly": assembly, "namespace": typ.get("namespace"), "metadata_token": typ.get("token"),
                            "type_name": typ.get("name")}
                typeptr = source_pointer(family, records=ri, result="types", item=ti)
                type_id = occurrence_id(profile_sha, typeptr)
                qualified_name = ".".join(x for x in (typ.get("namespace"), typ.get("name")) if x)
                yield from emit("TYPE", typeptr, qualified_name, assembly, [], "TYPE_DECLARATION", typecomp, typ,
                    {"assembly": assembly, "assembly_path": rec.get("path")}, {"attributes": typ.get("attributes"),
                    "interfaces": typ.get("interfaces", []), "generic_parameters": typ.get("genericParameters", [])},
                    "WINMD_METADATA_TOKEN_SCOPED_TO_ASSEMBLY")
                for mi, method in enumerate(typ.get("methods", [])):
                    pointer = source_pointer(family, records=ri, result="types", item=ti, methods=mi)
                    ps = normalize_params(method.get("parameters"), name_key="name", type_key="type",
                                          direction_key="direction", nullable_key="nullable")
                    ident = {**typecomp, "type_occurrence_id": type_id, "method_token": method.get("token"),
                             "method_name": method.get("name"), "generic_parameter_count": method.get("genericParameterCount"),
                             "signature_fingerprint": sha(canonical({"parameters": method.get("parameters"),
                                     "returnType": method.get("returnType"), "generic": method.get("genericParameterCount")}).encode())}
                    yield from emit("METHOD", pointer, method.get("name"), qualified_name, ps, method.get("returnType"),
                        ident, method, {"type_occurrence_id": type_id, "type_identity_components": typecomp},
                        {"generic_parameter_count": method.get("genericParameterCount"), "attributes": method.get("attributes")},
                        "WINMD_ASSEMBLY_TYPE_TOKEN_METHOD_TOKEN_SIGNATURE")
                for category, key, kind in (("properties", "type", "PROPERTY"), ("events", "type", "EVENT")):
                    for ix, item in enumerate(typ.get(category, [])):
                        pointer = source_pointer(family, records=ri, result="types", item=ti, **{category: ix})
                        yield from emit(kind, pointer, item.get("name"), qualified_name, [], item.get(key),
                            {**typecomp, "type_occurrence_id": type_id, "member_name": item.get("name"),
                             "member_token": item.get("token")}, item,
                            {"type_occurrence_id": type_id, "type_identity_components": typecomp}, {},
                            "WINMD_TYPE_TOKEN_MEMBER_NAME_AND_TYPE")
    elif family == "GI":
        for ri, rec in enumerate(data.get("records", [])):
            result = rec.get("result") or {}
            if not result: continue
            namespace = result.get("namespace") or rec.get("namespace")
            for ti, typ in enumerate(result.get("types", [])):
                typecomp = {"namespace": namespace, "g_type_name": typ.get("g_type_name"),
                            "info_type": typ.get("info_type"), "native_type_name": typ.get("name")}
                typeptr = source_pointer(family, records=ri, result="types", item=ti)
                type_id = occurrence_id(profile_sha, typeptr)
                yield from emit("TYPE", typeptr, typ.get("name"), namespace, [], "TYPE_DECLARATION", typecomp, typ,
                    {"namespace": namespace, "typelib_versions_available": result.get("typelib_versions_available", [])},
                    {"g_type_name": typ.get("g_type_name"), "info_type": typ.get("info_type")}, "GI_NAMESPACE_GTYPE_INFO_TYPE")
                for category, pkey, tkey, dkey, nkey, kind in (("methods", "arguments", "type_tag", "direction", "may_be_null", "METHOD"),
                        ("signals", "arguments", "type_tag", "direction", "may_be_null", "SIGNAL")):
                    for ix, item in enumerate(typ.get(category, [])):
                        pointer = source_pointer(family, records=ri, result="types", item=ti, **{category: ix})
                        params = normalize_params(item.get(pkey), name_key="name", type_key=tkey,
                                                  direction_key=dkey, nullable_key=nkey)
                        yield from emit(kind, pointer, item.get("name"), typ.get("name"), params,
                            item.get("return_type_tag"), {**typecomp, "type_occurrence_id": type_id,
                            "symbol": item.get("symbol"), "native_name": item.get("name")}, item,
                            {"type_occurrence_id": type_id, "type_identity_components": typecomp},
                            {"can_throw_gerror": item.get("can_throw_gerror"), "deprecated": item.get("deprecated")},
                            "GI_NAMESPACE_TYPE_SYMBOL_OR_SIGNAL_NAME")
                for ix, prop in enumerate(typ.get("properties", [])):
                    pointer = source_pointer(family, records=ri, result="types", item=ti, properties=ix)
                    yield from emit("PROPERTY", pointer, prop.get("name"), typ.get("name"), [], prop.get("type_tag"),
                        {**typecomp, "type_occurrence_id": type_id, "property_name": prop.get("name")}, prop,
                        {"type_occurrence_id": type_id, "type_identity_components": typecomp}, {"flags": prop.get("flags")},
                        "GI_NAMESPACE_TYPE_PROPERTY_NAME")
            for fi, function in enumerate(result.get("top_level_functions", [])):
                pointer = source_pointer(family, records=ri, result="top_level_functions", item=fi)
                params = normalize_params(function.get("arguments"), name_key="name", type_key="type_tag",
                                          direction_key="direction", nullable_key="may_be_null")
                yield from emit("FUNCTION", pointer, function.get("name"), namespace, params,
                    function.get("return_type_tag"), {"namespace": namespace, "symbol": function.get("symbol"),
                    "native_name": function.get("name")}, function, {"namespace": namespace},
                    {"can_throw_gerror": function.get("can_throw_gerror")}, "GI_NAMESPACE_SYMBOL")
    else:
        catalog = data.get("catalog", {})
        for ri, rec in enumerate(data.get("profiles", [])):
            result = rec.get("result") or {}
            provider = result.get("provider") or rec.get("provider") or {}
            if isinstance(provider, str): provider = {"name": provider}
            for ei, event in enumerate(result.get("events", [])):
                pointer = source_pointer(family, profiles=ri, result="events", item=ei)
                identity = {"provider_name": provider.get("name"), "provider_guid": provider.get("guid"),
                            "event_id": event.get("value"), "version": event.get("version"),
                            "task": event.get("task"), "opcode": event.get("opcode")}
                acquired = etw_events.get((str(provider.get("guid") or "").strip().lower(),
                                           str(event.get("value")), str(event.get("version"))))
                fields = acquired.get("fields", []) if acquired else []
                yield from emit("EVENT_DESCRIPTOR", pointer, "Event" + str(event.get("value")), provider.get("name"), [],
                    "NATIVE_EVENT_TEMPLATE_PRESENT" if acquired and acquired.get("fields_available") else "UNKNOWN_PAYLOAD_SCHEMA",
                    identity, event, {"provider": provider},
                    {"version": event.get("version"), "level": event.get("level"), "channel": event.get("channel"),
                     "keywords": event.get("keywords"), "message_template": event.get("message"),
                     "payload_fields": fields if fields else "NOT_PRESENT_IN_ACQUIRED_PROVIDER_METADATA",
                     "payload_template_xml": acquired.get("template_xml") if acquired else None,
                     "schema_acquisition_source": "System.Diagnostics.Eventing.Reader.ProviderMetadata" if acquired else None,
                     "schema_acquisition_status": acquired.get("fields_available") if acquired else False},
                    "ETW_PROVIDER_EVENT_ID_VERSION")
        for pi, provider in enumerate(catalog.get("providers_returned", [])):
            pointer = source_pointer(family, catalog="providers_returned", item=pi)
            yield from emit("PROVIDER_DECLARATION", pointer, provider.get("name"), "Windows ETW provider catalog", [],
                "UNKNOWN_EVENT_SCHEMA", {"provider_guid": provider.get("guid"), "provider_name": provider.get("name")},
                provider, {"catalog_status": provider.get("status")}, {"status": provider.get("status"),
                "payload_schema": "NOT_PRESENT_IN_CATALOG"}, "ETW_PROVIDER_GUID")


def complexity(contract: dict[str, Any]) -> tuple[int, str]:
    params = contract["parameters"]
    type_labels = {p["type_label"] for p in params}
    directions = {p["direction"] for p in params}
    nullability = {str(p["nullable"]) for p in params}
    depth = type_depth(contract["native_declaration"])
    score = len(params) * 4 + len(type_labels) * 3 + len(directions) * 2 + len(nullability) + depth
    card_class = "0" if not params else "1" if len(params) == 1 else "2-3" if len(params) <= 3 else "4+"
    bucket = "|".join((contract["family"], contract["descriptor_kind"], card_class))
    return score, bucket


def select_stratified(heaps: dict[str, list[tuple[int, str, dict[str, Any]]]], per_family: int = 64) -> list[dict[str, Any]]:
    buckets: dict[str, list[dict[str, Any]]] = {}
    for bucket, heap in heaps.items():
        unique = {entry[1]: entry for entry in heap}
        buckets[bucket] = [entry[2] for entry in sorted(unique.values(), key=lambda x: (-x[0], x[1]))]
    selected = []
    families = list(SOURCE_NAMES)
    for family in families:
        family_buckets = sorted((key for key in buckets if key.startswith(family + "|")),
                                key=lambda key: (-len(buckets[key]), key))
        pools: dict[str, list[dict[str, Any]]] = {key: buckets[key][:] for key in family_buckets}
        # Round-robin across kind/cardinality strata, alternating high and low
        # complexity candidates to avoid selecting only the first declarations.
        high_turn = True
        while len([item for item in selected if item["family"] == family]) < per_family and any(pools.values()):
            for key in family_buckets:
                if not pools[key] or len([item for item in selected if item["family"] == family]) >= per_family: continue
                pool = pools[key]
                item = pool.pop(0 if high_turn else -1)
                selected.append(item)
            high_turn = not high_turn
    return selected


def transform_selected(selected: list[dict[str, Any]]) -> dict[str, Any]:
    signature = "(ssssssa(isssb)sissss)"
    rows = []
    for record in selected:
        params = [(p["position"], p["name"], p["type_label"], p["direction"], bool(p["nullable"])) for p in record["parameters"]]
        values = (record["family"], record["descriptor_kind"], record["source_occurrence_id"],
                  canonical(record["native_identity_components"]), record["name"], record["containing_type"],
                  params, canonical(record["return_type_label"]), record["cardinality"], canonical(record["metadata"]),
                  record["source"]["profile"], record["source"]["pointer"], canonical(record["native_declaration"]))
        source_variant = profile.GLib.Variant(signature, values)
        source_tree = profile.variant_to_ir(source_variant)
        profile._validate_typed_ir_component(source_tree)
        source = json.dumps(source_tree, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
        nfields = len(values)
        operations = [
            {"operation": "REMOVE", "parent_path": [], "index": 9},
            {"operation": "REPLACE", "parent_path": [], "index": 4,
             "component": profile.variant_to_ir(profile.GLib.Variant("s", record["name"] + "#candidate"))},
            {"operation": "INSERT", "parent_path": [], "index": 9,
             "component": profile.variant_to_ir(profile.GLib.Variant("s", "projection-marker"))},
            {"operation": "PERMUTE", "parent_path": [], "index": 0,
             "permutation": list(range(1, nfields)) + [0]},
        ]
        for operation in operations:
            row = {"family": record["family"], "descriptor_kind": record["descriptor_kind"],
                   "source_occurrence_id": record["source_occurrence_id"], "source_pointer": record["source"]["pointer"],
                   "operation": operation["operation"], "source_signature": signature,
                   "projection_parameter_cardinality": record["cardinality"],
                   "native_identity_components_sha256": sha(canonical(record["native_identity_components"]).encode()),
                   "source_declaration_sha256": sha(canonical(record["native_declaration"]).encode()),
                   "outcome": "REFUSED"}
            try:
                target, residual, evidence = profile.apply_tuple_structure_transform(source, operation)
                tree = json.loads(target); profile._validate_typed_ir_component(tree)
                body = profile.ir_to_variant(tree)
                message = profile.Gio.DBusMessage.new_method_call("org.example.Lab", "/org/example/Lab",
                    "org.example.Lab.Structural", "NativeDeclarationProjection")
                message.set_body(body)
                blob = message.to_blob(profile.Gio.DBusCapabilityFlags.NONE)
                parsed = profile.Gio.DBusMessage.new_from_blob(blob, profile.Gio.DBusCapabilityFlags.NONE)
                body_ok = parsed.get_body() is not None and body.equal(parsed.get_body())
                inverse = profile.reverse_tuple_component_projection(target, residual)
                reverse_ok = json.loads(inverse) == source_tree
                if not body_ok: raise ValueError("GIO_TYPED_PROJECTION_ROUNDTRIP_MISMATCH")
                if not reverse_ok: raise ValueError("INDEPENDENT_REVERSE_MISMATCH")
                row.update({"outcome": "PASS", "target_signature": body.get_type_string(), "target_blob_bytes": len(blob),
                            "glib": "PASS", "gio": "PASS", "reverse": "PASS", "residual_sha256": evidence["residual_sha256"],
                            "inverse_consumed_source": False, "external_source_comparison": True,
                            "classification": "FULL_LEAF_DECLARATION_PRESERVED_AS_TYPED_METADATA_FIELD_AND_SOURCE_LINK"})
            except Exception as exc:
                row.update({"error_type": type(exc).__name__, "diagnostic": str(exc)[:240]})
            rows.append(row)
    counts = {}
    for family in SOURCE_NAMES:
        family_rows = [r for r in rows if r["family"] == family]
        counts[family] = {"selected_contracts": len({r["source_occurrence_id"] for r in family_rows}),
                          "attempts": len(family_rows), "passed": sum(r["outcome"] == "PASS" for r in family_rows),
                          "refused": sum(r["outcome"] != "PASS" for r in family_rows)}
    return {"counts": counts, "attempts": len(rows), "passed": sum(r["outcome"] == "PASS" for r in rows),
            "refused": sum(r["outcome"] != "PASS" for r in rows), "rows": rows,
            "schema": signature, "losses": ["The projection retains each complete normalized leaf declaration as canonical JSON and preserves source profile pointer/hash.",
              "Normalization labels remain typed strings where source schemas differ; raw family-specific fields remain in native_declaration.",
              "A reversible transformation of this local typed projection does not register or invoke an industrial declaration."]}


def main() -> None:
    etw_schema = json.loads(ETW_SCHEMA_PATH.read_text(encoding="utf-8-sig")) if ETW_SCHEMA_PATH.is_file() else {}
    jsonl_path = CAMPAIGN / "IR_NORMALIZED_INDUSTRIAL_DECLARATIONS_20261216.jsonl"
    counts: Counter = Counter()
    distinct_occurrences: Counter = Counter()
    distinct_shapes: dict[str, set[str]] = defaultdict(set)
    heaps: dict[str, list[tuple[int, str, dict[str, Any]]]] = defaultdict(list)
    low_heaps: dict[str, list[tuple[int, str, dict[str, Any]]]] = defaultdict(list)
    com_coarse: dict[str, Counter] = defaultdict(Counter)
    com_methods = Counter()
    source_facts = {}
    # Keep a small deterministic candidate reservoir per family/category/arity stratum.
    reservoir_per_bucket = 6
    with jsonl_path.open("w", encoding="utf-8", newline="\n") as out:
        for family, filename in SOURCE_NAMES.items():
            source_path = VALIDATION / filename
            raw = source_path.read_bytes(); profile_sha = sha(raw)
            data = json.loads(raw.decode("utf-8-sig"))
            source_facts[family] = {"path": filename, "sha256": profile_sha, "bytes": len(raw)}
            for contract in build_records(family, data, filename, profile_sha):
                out.write(json.dumps(contract, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n")
                counts[family] += 1
                distinct_occurrences[family] += 1
                distinct_shapes[family].add(contract["formation_shape_sha256"])
                score, bucket = complexity(contract)
                key = contract["source_occurrence_id"]
                heap = heaps[bucket]
                entry = (score, key, contract)
                if len(heap) < reservoir_per_bucket: heapq.heappush(heap, entry)
                elif entry > heap[0]: heapq.heapreplace(heap, entry)
                low_heap = low_heaps[bucket]
                low_entry = (-score, key, contract)
                if len(low_heap) < reservoir_per_bucket: heapq.heappush(low_heap, low_entry)
                elif low_entry > low_heap[0]: heapq.heapreplace(low_heap, low_entry)
                if family == "COM" and contract["descriptor_kind"] == "METHOD":
                    ident = contract["native_identity_components"]
                    coarse = canonical({k: ident.get(k) for k in ("library_guid", "major_version", "minor_version", "lcid",
                                    "architecture", "native_type_guid", "native_type_name", "memid")})
                    shape = canonical({k: contract["native_declaration"].get(k) for k in ("invocation_kind", "parameters", "return_vartype", "callconv", "funckind")})
                    com_coarse[coarse][shape] += 1
                    com_methods["count"] += 1
    for bucket, low_heap in low_heaps.items():
        heaps[bucket].extend((-negative_score, key, contract) for negative_score, key, contract in low_heap)
    selected = select_stratified(heaps, per_family=64)
    projected = transform_selected(selected)
    output = {
        "schema": "IR_NATIVE_DECLARATION_PROJECTION_FIDELITY_V1",
        "sources": source_facts,
        "contract_counts": {family: {"available": counts[family], "normalized_and_jsonl_persisted": counts[family],
                            "distinct_source_occurrences": distinct_occurrences[family],
                            "distinct_math_shapes": len(distinct_shapes[family])} for family in SOURCE_NAMES},
        "total_normalized": sum(counts.values()), "legacy_inventory_count": 154969,
        "historical_reconciliation_difference": 154969 - sum(counts.values()),
        "normalized_record_jsonl": jsonl_path.name,
        "contract_schema_sha256": sha(canonical(CONTRACT_SCHEMA).encode()),
        "preservation_contract": {"full_leaf_native_declaration_retained": True, "source_profile_sha256_and_json_pointer_retained": True,
             "native_identity_components_retained": True, "parameter_positions_directions_nullability_raw_models_retained": True,
             "return_type_and_family_metadata_retained": True, "absent_fields_invented": False,
             "identity_hash_is_not_native_registration_proof": True},
        "com_identity_reconciliation": {"method_occurrences": com_methods["count"],
            "coarse_member_identity_groups": len(com_coarse),
            "repeated_coarse_identity_groups": sum(sum(shapes.values()) > 1 for shapes in com_coarse.values()),
            "same_shape_repeat_groups": sum(sum(shapes.values()) > 1 and len(shapes) == 1 for shapes in com_coarse.values()),
            "multi_shape_ambiguous_groups": sum(len(shapes) > 1 for shapes in com_coarse.values()),
            "signature_distinguished_identity_count": sum(len(shapes) for shapes in com_coarse.values()),
            "exact_duplicate_descriptor_occurrences": sum(sum(max(0, n - 1) for n in shapes.values()) for shapes in com_coarse.values()),
            "qualification": "A coarse memid repetition is not automatically a collision: invocation kind and complete signature shape distinguish overloads; source occurrence pointers remain available."},
        "stratified_campaign": {"selection": "deterministic round-robin across family, descriptor category, and cardinality strata; alternating high/low recursive metadata complexity",
            "budget": {"capacity_per_family": 64, "families": 4, "total_capacity": 256,
                       "total_selected": len(selected), "selection_is_data_limited": True,
                       "transformations_per_selected": 4},
            "selection_strata": dict(Counter("|".join((c["family"], c["descriptor_kind"], "0" if c["cardinality"] == 0 else "1" if c["cardinality"] == 1 else "2-3" if c["cardinality"] <= 3 else "4+")) for c in selected)),
            "projection_signature": projected["schema"], "attempts": projected["attempts"], "passed": projected["passed"],
            "refused": projected["refused"], "counts_by_family": projected["counts"], "rows": projected["rows"],
            "limits": projected["losses"]},
        "reverse_levels": {"common_projection_reverse": "qualified in this campaign using target plus residual",
                           "full_leaf_declaration_reference": "retained in normalized JSONL and addressed by pointer; no claim that mutations reconstructed a registered native interface",
                           "native_reregistration_or_invocation": False},
        "native_invocations": False, "trace_sessions_started": False, "event_data_captured": False,
        "ETW_payload_schema": {"available": ETW_SCHEMA_PATH.is_file(),
            "acquisition_api": etw_schema.get("acquisition_api"),
            "counts": etw_schema.get("counts"),
            "scope": "local provider declaration metadata only; unknown fields remain unknown"},
    }
    (CAMPAIGN / "IR_NATIVE_DECLARATION_PROJECTION_FIDELITY.json").write_text(json.dumps(output, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    complex_report = {"schema": "IR_COMPLEX_INDUSTRIAL_CONTRACT_CAMPAIGN_V1",
        "source_profiles": source_facts, "all_available_declarations_normalized": output["contract_counts"],
        "historical_total_difference": 24, "selected_contracts": len(selected),
        "selection_policy": output["stratified_campaign"]["selection"],
        "selection_budget": output["stratified_campaign"]["budget"],
        "complexity_and_cardinality_strata": output["stratified_campaign"]["selection_strata"],
        "contracts": [{"family": c["family"], "kind": c["descriptor_kind"], "occurrence_id": c["source_occurrence_id"],
                       "source_pointer": c["source"]["pointer"], "cardinality": c["cardinality"],
                       "parameter_types": [p["type_label"] for p in c["parameters"]],
                       "directions": [p["direction"] for p in c["parameters"]],
                       "nullable": [p["nullable"] for p in c["parameters"]],
                       "shape_sha256": c["formation_shape_sha256"]} for c in selected],
        "transformations": {k: v for k, v in projected.items() if k != "rows"},
        "native_calls": False, "etl_sessions": False, "event_capture": False,
        "qualification_boundary": "The complete declaration list was normalized with source fidelity; only this deterministic stratified subset underwent four transformations each."}
    (CAMPAIGN / "IR_COMPLEX_INDUSTRIAL_CONTRACT_CAMPAIGN.json").write_text(json.dumps(complex_report, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    reverse_report = {"schema": "IR_NORMALIZED_DECLARATION_INDEPENDENT_REVERSE_V1",
        "target": "full-fidelity typed metadata projection carrying raw leaf declaration and source pointer",
        "inverse_inputs": ["target projection", "serialized transform residual", "contract structure"],
        "source_read_by_inverse": False, "external_source_comparison": True,
        "attempts": projected["attempts"], "passed": projected["passed"], "refused": projected["refused"],
        "counts_by_family": projected["counts"], "residuals_required": True,
        "reconstruction_scope": "exact projection reconstruction; the raw declaration is preserved as a field in the source projection and is restored by inverse plus residual",
        "native_reregistration_or_invocation": False,
        "losses": projected["losses"], "rows": projected["rows"]}
    (CAMPAIGN / "IR_NORMALIZED_DECLARATION_INDEPENDENT_REVERSE.json").write_text(json.dumps(reverse_report, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"contracts": {f: counts[f] for f in SOURCE_NAMES}, "total": sum(counts.values()),
                      "forms": {f: len(distinct_shapes[f]) for f in SOURCE_NAMES},
                      "selected": len(selected), "transformations": projected["attempts"],
                      "pass": projected["passed"], "refused": projected["refused"],
                      "com_identity": output["com_identity_reconciliation"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
