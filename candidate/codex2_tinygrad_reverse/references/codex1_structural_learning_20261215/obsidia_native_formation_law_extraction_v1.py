"""Bounded structural extraction from native application-model descriptors.

This module groups inspectable metadata into recurring formation profiles. It
does not infer runtime behavior, activate classes, or claim universal laws.
"""
from __future__ import annotations

from collections import Counter
import hashlib
import json
from typing import Any, Callable, Iterable


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def anti_unify_structures(values: list[Any]) -> dict[str, Any]:
    """Build a bounded structural pattern for same-shaped JSON-like terms.

    Variables retain their observed runtime kind and distinct sample values;
    this is a candidate generalization, not a semantic law or validator proof.
    """
    if type(values) is not list or len(values) < 2:
        raise ValueError("ANTI_UNIFICATION_REQUIRES_AT_LEAST_TWO_TERMS")
    variables: list[dict[str, Any]] = []

    def variable(samples: list[Any], path: str) -> dict[str, Any]:
        variable_id = f"V{len(variables)}"
        type_names = sorted({type(item).__name__ for item in samples})
        distinct = {_canonical(item) for item in samples}
        variables.append({"variable": variable_id, "path": path, "observed_types": type_names,
                          "observed_distinct_values": len(distinct),
                          "sample_value_sha256": sorted(hashlib.sha256(v.encode("utf-8")).hexdigest()
                                                         for v in distinct)[:20]})
        return {"$term_variable": variable_id}

    def walk(samples: list[Any], path: str) -> Any:
        if all(type(item) is type(samples[0]) and item == samples[0] for item in samples[1:]):
            return samples[0]
        if all(type(item) is dict for item in samples):
            keys = [set(item) for item in samples]
            if all(keyset == keys[0] for keyset in keys[1:]):
                return {key: walk([item[key] for item in samples], f"{path}/{key}") for key in sorted(keys[0])}
        if all(type(item) is list for item in samples):
            lengths = {len(item) for item in samples}
            if len(lengths) == 1:
                width = next(iter(lengths))
                return [walk([item[index] for item in samples], f"{path}/{index}") for index in range(width)]
        return variable(samples, path or "/")

    pattern = walk(values, "")
    return {"pattern": pattern, "variables": variables, "sample_count": len(values),
            "scope": "structural anti-unification over supplied finite terms; no semantic equivalence or universal law implied"}


def match_anti_unified_structure(pattern: Any, value: Any) -> bool:
    """Check one term against an anti-unification pattern with typed captures."""
    captures: dict[str, Any] = {}

    def walk(node: Any, candidate: Any) -> bool:
        if type(node) is dict and set(node) == {"$term_variable"}:
            key = node["$term_variable"]
            if key in captures:
                return type(captures[key]) is type(candidate) and captures[key] == candidate
            captures[key] = candidate
            return True
        if type(node) is dict:
            return type(candidate) is dict and set(node) == set(candidate) and all(
                walk(node[key], candidate[key]) for key in node)
        if type(node) is list:
            return type(candidate) is list and len(node) == len(candidate) and all(
                walk(left, right) for left, right in zip(node, candidate))
        return type(node) is type(candidate) and node == candidate

    return walk(pattern, value)


def summarize_descriptor_forms(family: str, descriptors: Iterable[dict[str, Any]], *,
                               identity: Callable[[dict[str, Any]], str],
                               shape: Callable[[dict[str, Any]], dict[str, Any]],
                               group_id: Callable[[dict[str, Any]], str] | None = None) -> dict[str, Any]:
    """Group descriptors without treating repeated or ambiguous IDs as independent evidence."""
    descriptors = list(descriptors)
    items = []
    records_received = 0
    skipped = 0
    for descriptor in descriptors:
        records_received += 1
        if type(descriptor) is not dict:
            skipped += 1
            continue
        item_id = identity(descriptor)
        if type(item_id) is not str or not item_id.strip():
            skipped += 1
            continue
        item_shape = shape(descriptor)
        if type(item_shape) is not dict:
            skipped += 1
            continue
        key = _canonical(item_shape)
        split = int(hashlib.sha256(item_id.encode("utf-8")).hexdigest()[:8], 16) % 5
        items.append((key, item_shape, split, item_id))
    identity_shapes: dict[str, set[str]] = {}
    identity_records: Counter[str] = Counter()
    identity_groups: dict[str, set[str]] = {}
    for key, _, _, item_id in items:
        identity_shapes.setdefault(item_id, set()).add(key)
        identity_records[item_id] += 1
    if group_id is not None:
        for descriptor in descriptors:
            if type(descriptor) is not dict:
                continue
            native_id = identity(descriptor)
            native_group = group_id(descriptor)
            if type(native_id) is str and native_id.strip() and type(native_group) is str and native_group.strip():
                identity_groups.setdefault(native_id, set()).add(native_group)
    collisions = {item_id: sorted(shapes) for item_id, shapes in identity_shapes.items() if len(shapes) > 1}
    ambiguous_ids = set(collisions)
    clean = [row for row in items if row[3] not in ambiguous_ids]
    # Repeated identical records count once as a native-identity observation.
    unique_identity_shape: dict[tuple[str, str], tuple[str, dict[str, Any], int, str]] = {}
    for row in clean:
        unique_identity_shape.setdefault((row[3], row[0]), row)
    observations = list(unique_identity_shape.values())
    forms = Counter(key for key, _, _, _ in observations)
    train = {key for key, _, split, _ in observations if split != 0}
    holdout = [key for key, _, split, _ in observations if split == 0]
    hits = sum(key in train for key in holdout)
    grouped_holdout = None
    if group_id is not None:
        observed_ids = {row[3] for row in observations}
        ambiguous_group_ids = {native_id for native_id in observed_ids
                               if len(identity_groups.get(native_id, set())) != 1}
        eligible_ids = observed_ids - ambiguous_group_ids
        group_by_id = {native_id: next(iter(groups)) for native_id, groups in identity_groups.items()
                       if native_id in eligible_ids and groups}
        train_ids = {native_id for native_id, group in group_by_id.items()
                     if int(hashlib.sha256(group.encode("utf-8")).hexdigest()[:8], 16) % 5 != 0}
        holdout_ids = set(group_by_id) - train_ids
        train_group_forms = {key for key, _, _, native_id in observations if native_id in train_ids}
        heldout_group_forms = [key for key, _, _, native_id in observations if native_id in holdout_ids]
        grouped_hits = sum(key in train_group_forms for key in heldout_group_forms)
        grouped_holdout = {
            "partition": "deterministic SHA256(source family partition) modulo 5; whole source partitions held out",
            "train_native_identities": len(train_ids), "holdout_native_identities": len(holdout_ids),
            "train_groups": len({group_by_id[i] for i in train_ids}),
            "holdout_groups": len({group_by_id[i] for i in holdout_ids}),
            "holdout_forms_seen_in_train": grouped_hits,
            "holdout_observations": len(heldout_group_forms),
            "holdout_recurrence_ratio": grouped_hits / len(heldout_group_forms) if heldout_group_forms else None,
            "identities_with_ambiguous_group": len(ambiguous_group_ids),
            "identities_missing_group": sum(not identity_groups.get(i) for i in observed_ids),
            "identities_with_multiple_groups": sum(len(identity_groups.get(i, set())) > 1 for i in observed_ids),
            "scope": "cross-library/namespace recurrence only; no validity or universal formation claim",
        }
    exemplars: dict[str, dict[str, Any]] = {}
    for key, item_shape, _, _ in observations:
        exemplars.setdefault(key, item_shape)
    top = sorted(forms.items(), key=lambda pair: (-pair[1], pair[0]))[:30]
    return {
        "family": family,
        "records_received": records_received,
        "records_skipped_invalid_identity_or_shape": skipped,
        "descriptors_analyzed": len(items),
        "distinct_native_identities": len(identity_shapes),
        "distinct_identity_shape_observations": len(observations),
        "duplicate_records_same_identity_and_shape": sum(max(0, count - 1) for item_id, count in identity_records.items()
                                                           if item_id not in ambiguous_ids),
        "ambiguous_identity_collision_count": len(collisions),
        "ambiguous_identity_collisions": [{"native_identity": item_id, "distinct_shape_count": len(shapes),
                                            "shape_sha256": [hashlib.sha256(v.encode("utf-8")).hexdigest() for v in shapes]}
                                           for item_id, shapes in sorted(collisions.items())[:100]],
        "ambiguous_identities_excluded_from_holdout_learning": len(ambiguous_ids),
        "distinct_shape_hashes_all_records_including_collisions": len({key for key, _, _, _ in items}),
        "distinct_structural_forms": len(forms),
        "heldout_split": {"method": "sha256(native identity) modulo 5; deterministic; ambiguous identities excluded",
                          "train": len(observations) - len(holdout),
                          "holdout": len(holdout), "recurring_forms_seen_in_train": hits,
                          "holdout_recurrence_ratio": (hits / len(holdout)) if holdout else None,
                          "scope": "identity-deduplicated empirical recurrence only; not a validity or universality proof"},
        "source_partition_holdout": grouped_holdout,
        "most_frequent_forms": [{"count": count, "shape": exemplars[key]} for key, count in top],
    }


def com_descriptors(profile: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    types: list[dict[str, Any]] = []
    methods: list[dict[str, Any]] = []
    properties: list[dict[str, Any]] = []
    for library in profile.get("records", []):
        result = library.get("result", {})
        version = f"{result.get('major_version', 'unknown')}.{result.get('minor_version', 'unknown')}"
        library_scope = f"{result.get('library_guid') or result.get('library_path') or 'UNKNOWN_COM_LIBRARY'}:v{version}"
        for item in result.get("types_returned", []):
            type_key = f"{library_scope}:{item.get('guid')}"
            types.append({"id": type_key, "type_kind": item.get("type_kind"),
                          "holdout_group": library_scope,
                          "functions_total": item.get("functions_total"),
                          "variables_total": item.get("variables_total"),
                          "implemented_interfaces": item.get("implemented_interfaces", [])})
            for member in item.get("methods", []):
                signature_material = {"invocation_kind": member.get("invocation_kind"),
                                      "parameters": [{"vartype": p.get("vartype"),
                                                      "flags": p.get("parameter_flags")}
                                                     for p in member.get("parameters", [])],
                                      "return_vartype": member.get("return_vartype"),
                                      "callconv": member.get("callconv"), "funckind": member.get("funckind")}
                signature_fingerprint = hashlib.sha256(_canonical(signature_material).encode("utf-8")).hexdigest()[:20]
                methods.append({"id": f"{type_key}:memid:{member.get('memid')}:invkind:{member.get('invocation_kind')}:{member.get('name')}:sig:{signature_fingerprint}",
                                "coarse_identity": f"{type_key}:memid:{member.get('memid')}:{member.get('name')}",
                                "signature_fingerprint": signature_fingerprint,
                                "holdout_group": library_scope,
                                "type_kind": item.get("type_kind"), **member})
            for member in item.get("properties_or_fields", []):
                property_material = {"vartype": member.get("vartype"), "type_name": member.get("type_name"),
                                     "flags": member.get("flags")}
                property_fingerprint = hashlib.sha256(_canonical(property_material).encode("utf-8")).hexdigest()[:20]
                properties.append({"id": f"{type_key}:memid:{member.get('memid')}:{member.get('name')}:property:{property_fingerprint}",
                                   "coarse_identity": f"{type_key}:memid:{member.get('memid')}:{member.get('name')}",
                                   "holdout_group": library_scope, **member})
    return types, methods, properties


def com_method_shape(item: dict[str, Any]) -> dict[str, Any]:
    args = item.get("parameters", [])
    return {"type_kind": item.get("type_kind"), "invocation_kind": item.get("invocation_kind"),
            "arity": len(args), "parameter_types": [arg.get("type_name") for arg in args],
            "parameter_flags": [arg.get("parameter_flags") for arg in args],
            "return_type": item.get("return_type_name")}


def winrt_descriptors(catalog: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    types: list[dict[str, Any]] = []
    methods: list[dict[str, Any]] = []
    members: list[dict[str, Any]] = []
    for record in catalog.get("records", []):
        result = record.get("result", {})
        assembly_scope = str(result.get("assembly") or "UNKNOWN_WINMD_ASSEMBLY")
        for item in result.get("types", []):
            type_key = f"{result.get('assembly')}:{item.get('namespace')}:{item.get('name')}:{item.get('token')}"
            types.append({"id": type_key, "holdout_group": assembly_scope, "attributes": item.get("attributes"),
                          "interfaces": item.get("interfaces", [])})
            for method in item.get("methods", []):
                methods.append({"id": f"{type_key}:method:{method.get('token')}", "holdout_group": assembly_scope, **method})
            for group in ("properties", "events"):
                for member in item.get(group, []):
                    members.append({"id": f"{type_key}:{group}:{member.get('token')}", "holdout_group": assembly_scope,
                                    "member_family": group, **member})
    return types, methods, members


def winrt_method_shape(item: dict[str, Any]) -> dict[str, Any]:
    return {"generic_parameter_count": item.get("genericParameterCount", 0),
            "parameter_types": item.get("parameters", []), "return_type": item.get("returnType"),
            "attributes": item.get("attributes")}


def gobject_descriptors(catalog: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    types: list[dict[str, Any]] = []
    callables: list[dict[str, Any]] = []
    members: list[dict[str, Any]] = []
    for record in catalog.get("records", []):
        result = record.get("result", {})
        namespace = result.get("namespace")
        namespace_scope = str(namespace or "UNKNOWN_GI_NAMESPACE")
        for item in result.get("types", []):
            type_key = f"{namespace}:{item.get('name')}:{item.get('g_type_name')}"
            types.append({"id": type_key, "holdout_group": namespace_scope, "info_type": item.get("info_type")})
            for method in item.get("methods", []):
                callables.append({"id": f"{type_key}:method:{method.get('symbol')}",
                                  "holdout_group": namespace_scope, **method})
            for group in ("properties", "signals"):
                for member in item.get(group, []):
                    members.append({"id": f"{type_key}:{group}:{member.get('name')}", "holdout_group": namespace_scope,
                                    "member_family": group, **member})
        for function in result.get("top_level_functions", []):
            callables.append({"id": f"{namespace}:function:{function.get('symbol')}",
                              "holdout_group": namespace_scope, **function})
    return types, callables, members


def gobject_callable_shape(item: dict[str, Any]) -> dict[str, Any]:
    return {"arity": len(item.get("arguments", [])),
            "argument_types": [arg.get("type_tag") for arg in item.get("arguments", [])],
            "directions": [arg.get("direction") for arg in item.get("arguments", [])],
            "nullable": [arg.get("may_be_null") for arg in item.get("arguments", [])],
            "return_type_tag": item.get("return_type_tag"), "can_throw_gerror": item.get("can_throw_gerror")}


def common_ordered_signature(family: str, identity: str, parameters: list[dict[str, Any]],
                             result_type: dict[str, Any]) -> dict[str, Any]:
    """Validate a transportable signature and state exactly what is known.

    Native types remain opaque when their source family encoding is present but
    not interpreted. Missing/empty types and malformed identity/slot metadata
    are rejected. Unknown families form transportable candidates only.
    """
    known_families = {"COM", "WinRT", "GObject_GI"}
    if type(family) is not str or not family.strip():
        raise ValueError("SOURCE_FAMILY_EMPTY_OR_INVALID")
    if type(identity) is not str or not identity.strip():
        raise ValueError("SOURCE_IDENTITY_EMPTY_OR_INVALID")
    if type(parameters) is not list:
        raise ValueError("PARAMETERS_MUST_BE_LIST")
    if type(result_type) is not dict or not result_type:
        raise ValueError("RESULT_TYPE_MISSING_OR_EMPTY")

    def valid_native_type(value: Any) -> bool:
        if type(value) is not dict or not value or type(value.get("system")) is not str or not value["system"].strip():
            return False
        native = value.get("native")
        if native is not None and not (type(native) is str and not native.strip()):
            return True
        if type(value.get("raw_vartype")) is int:
            return True
        return type(value.get("name")) is str and bool(value["name"].strip())

    if not valid_native_type(result_type):
        raise ValueError("RESULT_NATIVE_TYPE_ABSENT_OR_MALFORMED")
    slots = []
    for index, parameter in enumerate(parameters):
        if type(parameter) is not dict:
            raise ValueError("PARAMETER_DESCRIPTOR_INVALID")
        native_type = parameter.get("native_type")
        if not valid_native_type(native_type):
            raise ValueError("NATIVE_PARAMETER_TYPE_ABSENT_OR_MALFORMED")
        direction = parameter.get("direction", "NOT_EXPOSED")
        if direction not in {"IN", "OUT", "INOUT", "UNSPECIFIED", "UNKNOWN_NATIVE_DIRECTION",
                             "NOT_EXPOSED", "NOT_EXPOSED_BY_THIS_READER", "UNKNOWN", "UNAVAILABLE"}:
            raise ValueError("PARAMETER_DIRECTION_INVALID")
        optional = parameter.get("optional", "NOT_EXPOSED")
        if type(optional) is not bool and optional not in {"NOT_EXPOSED", "UNKNOWN"}:
            raise ValueError("PARAMETER_OPTIONALITY_INVALID")
        direction_source = parameter.get("direction_source", "NOT_EXPOSED")
        if type(direction_source) is not str or not direction_source.strip():
            raise ValueError("PARAMETER_DIRECTION_PROVENANCE_INVALID")
        slots.append({"position": index, "native_type": native_type,
                      "direction": direction,
                      "direction_source": direction_source,
                      "optional": optional,
                      "native_identity_preserved": True})
    native_family_recognized = family in known_families
    return {"candidate_term": "ORDERED_CALL_SIGNATURE", "source_family": family, "source_identity": identity,
            "parameter_count": len(slots), "parameters": slots, "result_type": result_type,
            "type_equivalence_across_families": "NOT_ASSERTED",
            "formation_rule": "ordered indexed parameter slots plus one distinct result slot",
            "provenance": {"family": family, "native_identity": identity,
                           "status": "DECLARED_BY_CALLER_NOT_ATTESTED"},
            "native_family_status": "RECOGNIZED_FAMILY_METADATA_PROFILE" if native_family_recognized else "UNKNOWN_FAMILY",
            "formation_status": "WELL_FORMED_NATIVE_TYPES_OPAQUE" if native_family_recognized else "TRANSPORTABLE_UNKNOWN_FAMILY",
            "qualification": "STRUCTURAL_FORMATION_ONLY; NATIVE_TYPE_SEMANTICS_NOT_QUALIFIED" if native_family_recognized
                             else "UNQUALIFIED_UNKNOWN_FAMILY"}


def etw_event_shape(item: dict[str, Any]) -> dict[str, Any]:
    # Native wevtutil text metadata can expose only a subset of template fields;
    # missing fields remain absent rather than guessed.
    return {"available_fields": sorted(item.keys()),
            "version_present": "version" in item, "level_present": "level" in item,
            "task_present": "task" in item, "opcode_present": "opcode" in item,
            "keywords_present": "keywords" in item, "channel_present": "channel" in item}


__all__ = ["anti_unify_structures", "com_descriptors", "com_method_shape", "etw_event_shape", "gobject_callable_shape",
           "common_ordered_signature", "gobject_descriptors", "match_anti_unified_structure", "summarize_descriptor_forms", "winrt_descriptors",
           "winrt_method_shape"]
