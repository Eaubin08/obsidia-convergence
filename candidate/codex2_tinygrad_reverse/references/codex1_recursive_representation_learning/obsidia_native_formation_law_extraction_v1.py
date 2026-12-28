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
    variables: dict[str, dict[str, Any]] = {}
    variable_by_samples: dict[str, str] = {}
    paths_by_sample: dict[str, list[Any]] = {}
    sequence_patterns: list[dict[str, Any]] = []

    def variable(samples: list[Any], path: str) -> dict[str, Any]:
        sample_key = _canonical(samples)
        variable_id = variable_by_samples.get(sample_key)
        if variable_id is None:
            variable_id = f"V{len(variables)}"
            variable_by_samples[sample_key] = variable_id
        type_names = sorted({type(item).__name__ for item in samples})
        distinct = {_canonical(item) for item in samples}
        record = variables.setdefault(variable_id, {"variable": variable_id, "paths": [], "binding": "FREE",
            "variable_kind": "TYPED" if type_names else "FREE",
            "type_constraint": {"kind": "EXACT_PYTHON_TYPE_SET", "allowed": type_names,
                                "status": "OBSERVED_CANDIDATE_NOT_NATIVE_TYPE_PROOF"},
            "observed_types": type_names, "observed_distinct_values": len(distinct),
            "sample_value_sha256": sorted(hashlib.sha256(v.encode("utf-8")).hexdigest() for v in distinct)[:20]})
        if path not in record["paths"]:
            record["paths"].append(path)
        if len(record["paths"]) > 1:
            record["binding"] = "BOUND_EQUAL_CAPTURE"
        paths_by_sample.setdefault(sample_key, []).append(path)
        return {"$term_variable": {"id": variable_id, "type_constraint": record["type_constraint"]}}

    def walk(samples: list[Any], path: str, *, abstract_values: bool = False) -> Any:
        if (not abstract_values and
                all(type(item) is type(samples[0]) and item == samples[0] for item in samples[1:])):
            return samples[0]
        if all(type(item) is dict for item in samples):
            keys = [set(item) for item in samples]
            if all(keyset == keys[0] for keyset in keys[1:]):
                return {key: walk([item[key] for item in samples], f"{path}/{key}",
                                  abstract_values=abstract_values) for key in sorted(keys[0])}
        if all(type(item) is list for item in samples):
            lengths = {len(item) for item in samples}
            if len(lengths) == 1:
                width = next(iter(lengths))
                return [walk([item[index] for item in samples], f"{path}/{index}",
                             abstract_values=abstract_values) for index in range(width)]
            flattened_items = [child for sample in samples for child in sample]
            sequence_id = f"S{len(sequence_patterns)}"
            element_pattern = (walk(flattened_items, f"{path}/*", abstract_values=True)
                               if flattened_items else None)
            lengths_ordered = sorted(lengths)
            record = {"sequence": sequence_id, "path": path or "/",
                      "element_pattern": element_pattern,
                      "length_constraint": {"minimum_observed": lengths_ordered[0],
                          "maximum_observed": lengths_ordered[-1], "observed_lengths": lengths_ordered,
                          "status": "INDUCED_FROM_TRAINING_OBSERVATIONS",
                          "native_contract": False, "formal_proof": False},
                      "element_scope": "each collection element is checked with fresh local bindings"}
            sequence_patterns.append(record)
            return {"$term_sequence": record}
        if abstract_values:
            return variable(samples, path or "/")
        return variable(samples, path or "/")

    pattern = walk(values, "")

    # Infer a deliberately small relational fragment from all training examples.
    flattened: dict[str, list[Any]] = {}

    def flatten(item: Any, path: str = "") -> None:
        flattened.setdefault(path or "/", []).append(item)
        if type(item) is dict:
            for key, child in item.items():
                flatten(child, f"{path}/{key}")
        elif type(item) is list:
            for index, child in enumerate(item):
                flatten(child, f"{path}/{index}")
        else:
            flattened.setdefault(path or "/", []).append(item)

    for sample in values:
        flatten(sample)
    constraints = []

    def get_path(item: Any, path: str) -> Any:
        current = item
        for segment in path.strip("/").split("/") if path.strip("/") else []:
            if type(current) is dict and segment in current:
                current = current[segment]
            elif type(current) is list and segment.isdigit() and int(segment) < len(current):
                current = current[int(segment)]
            else:
                return None
        return current

    paths = sorted(flattened)
    path_values = {path: [get_path(sample, path) for sample in values] for path in paths}
    dynamic = {path for path, observations in path_values.items()
               if len({_canonical(item) for item in observations}) > 1}
    def induced(kind: str, **fields: Any) -> None:
        constraints.append({"kind": kind, **fields, "status": "INDUCED_FROM_TRAINING_OBSERVATIONS",
            "training_examples": len(values), "native_contract": False, "formal_proof": False})

    for numeric_path in paths:
        numeric_samples = path_values[numeric_path]
        if type(numeric_samples[0]) is not int:
            continue
        for collection_path in paths:
            collection_samples = path_values[collection_path]
            if all(type(value) is list for value in collection_samples) and all(
                    number == len(collection) for number, collection in zip(numeric_samples, collection_samples)):
                induced("FIELD_EQUALS_LIST_LENGTH", left_path=numeric_path, right_path=collection_path)
        for other_path in paths:
            other_samples = path_values[other_path]
            if other_path != numeric_path and all(type(value) is int for value in other_samples):
                if all(left == right for left, right in zip(numeric_samples, other_samples)) and (
                        numeric_path in dynamic or other_path in dynamic):
                    induced("FIELD_EQUALS_FIELD", left_path=numeric_path, right_path=other_path)
                elif all(left <= right for left, right in zip(numeric_samples, other_samples)) and (
                        numeric_path in dynamic or other_path in dynamic):
                    induced("FIELD_LESS_EQUAL_FIELD", left_path=numeric_path, right_path=other_path)

    list_paths = [path for path in paths if all(type(value) is list for value in path_values[path])]
    for index, left_path in enumerate(list_paths):
        left_values = path_values[left_path]
        for right_path in list_paths[index + 1:]:
            right_values = path_values[right_path]
            if len(values) >= 3 and all(len(left) == len(right) for left, right in zip(left_values, right_values)) and (
                    left_path in dynamic or right_path in dynamic):
                induced("LIST_LENGTH_EQUALS_LIST_LENGTH", left_path=left_path, right_path=right_path)
        if len(values) >= 3 and left_path in dynamic and all(
                len({_canonical(item) for item in collection}) == len(collection) for collection in left_values):
            induced("LIST_ELEMENTS_UNIQUE", list_path=left_path)
        for scalar_path in paths:
            scalar_values = path_values[scalar_path]
            if len(values) >= 3 and all(any(type(value) is type(item) and value == item for item in collection)
                   for value, collection in zip(scalar_values, left_values)) and (
                    scalar_path in dynamic or left_path in dynamic):
                induced("FIELD_MEMBER_OF_LIST", field_path=scalar_path, list_path=left_path)
    for record in variables.values():
        record["paths"].sort()
        properties = []
        if record["type_constraint"]["allowed"]:
            properties.append("TYPED")
        constrained_paths = {constraint.get(key) for constraint in constraints
            for key in ("left_path", "right_path", "list_path", "field_path")}
        if any(path in constrained_paths for path in record["paths"]):
            properties.append("CONSTRAINED")
        if record["binding"] == "BOUND_EQUAL_CAPTURE":
            properties.append("BOUND")
        if not properties:
            properties.append("FREE")
        record["variable_properties"] = properties
        if record["binding"] == "BOUND_EQUAL_CAPTURE":
            record["variable_kind"] = "BOUND"
        elif "CONSTRAINED" in properties:
            record["variable_kind"] = "CONSTRAINED"
        elif not record["type_constraint"]["allowed"]:
            record["variable_kind"] = "FREE"
        else:
            record["variable_kind"] = "TYPED"
    return {"pattern": pattern, "variables": list(variables.values()), "constraints": constraints,
            "sequence_patterns": sequence_patterns,
            "constraint_families_available": ["FIELD_EQUALS_LIST_LENGTH", "FIELD_EQUALS_FIELD",
                "FIELD_LESS_EQUAL_FIELD", "LIST_LENGTH_EQUALS_LIST_LENGTH", "LIST_ELEMENTS_UNIQUE",
                "FIELD_MEMBER_OF_LIST"],
            "sample_count": len(values),
            "scope": "recursive structural anti-unification; collection elements retain recursive schemas and observed host-kind constraints; sequence length is bounded by the observed range; relational constraints are induced candidates only; no native admissibility and no semantic equivalence implied"}


def match_anti_unified_structure(pattern: Any, value: Any, *, constraints: list[dict[str, Any]] | None = None) -> bool:
    """Check exact shape, observed type constraints, bindings, and supplied relations."""
    if type(pattern) is dict and {"pattern", "variables", "constraints"}.issubset(pattern):
        constraints = pattern["constraints"]
        variable_rules = {item["variable"]: item for item in pattern["variables"]}
        pattern = pattern["pattern"]
    else:
        variable_rules = {}
    captures: dict[str, Any] = {}

    def walk(node: Any, candidate: Any, active_captures: dict[str, Any]) -> bool:
        if type(node) is dict and set(node) == {"$term_sequence"}:
            sequence = node["$term_sequence"]
            if type(sequence) is not dict or type(candidate) is not list:
                return False
            length_rule = sequence.get("length_constraint", {})
            minimum = length_rule.get("minimum_observed")
            maximum = length_rule.get("maximum_observed")
            if (type(minimum) is not int or type(maximum) is not int or
                    not minimum <= len(candidate) <= maximum):
                return False
            element_pattern = sequence.get("element_pattern")
            return all(walk(element_pattern, item, {}) for item in candidate)
        if type(node) is dict and set(node) == {"$term_variable"}:
            marker = node["$term_variable"]
            key = marker["id"] if type(marker) is dict else marker
            rule = variable_rules.get(key, {})
            type_rule = rule.get("type_constraint", marker.get("type_constraint", {}) if type(marker) is dict else {})
            allowed = type_rule.get("allowed") if type(type_rule) is dict else None
            if allowed and type(candidate).__name__ not in allowed:
                return False
            if key in active_captures:
                return type(active_captures[key]) is type(candidate) and active_captures[key] == candidate
            active_captures[key] = candidate
            return True
        if type(node) is dict:
            return type(candidate) is dict and set(node) == set(candidate) and all(
                walk(node[key], candidate[key], active_captures) for key in node)
        if type(node) is list:
            return type(candidate) is list and len(node) == len(candidate) and all(
                walk(left, right, active_captures) for left, right in zip(node, candidate))
        return type(node) is type(candidate) and node == candidate

    if not walk(pattern, value, captures):
        return False

    def resolve(path: str) -> Any:
        current = value
        for segment in path.strip("/").split("/") if path.strip("/") else []:
            if type(current) is list and segment.isdigit() and int(segment) < len(current):
                current = current[int(segment)]
            elif type(current) is dict and segment in current:
                current = current[segment]
            else:
                return _MISSING
        return current

    for constraint in constraints or []:
        if constraint.get("kind") == "FIELD_EQUALS_LIST_LENGTH":
            left, right = resolve(constraint["left_path"]), resolve(constraint["right_path"])
            if type(left) is not int or type(right) is not list or left != len(right):
                return False
        elif constraint.get("kind") in {"FIELD_EQUALS_FIELD", "FIELD_LESS_EQUAL_FIELD"}:
            left, right = resolve(constraint["left_path"]), resolve(constraint["right_path"])
            if type(left) not in {int, float} or type(left) is bool or type(left) is not type(right):
                return False
            if constraint["kind"] == "FIELD_EQUALS_FIELD" and left != right:
                return False
            if constraint["kind"] == "FIELD_LESS_EQUAL_FIELD" and left > right:
                return False
        elif constraint.get("kind") == "LIST_LENGTH_EQUALS_LIST_LENGTH":
            left, right = resolve(constraint["left_path"]), resolve(constraint["right_path"])
            if type(left) is not list or type(right) is not list or len(left) != len(right):
                return False
        elif constraint.get("kind") == "LIST_ELEMENTS_UNIQUE":
            collection = resolve(constraint["list_path"])
            if type(collection) is not list or len({_canonical(item) for item in collection}) != len(collection):
                return False
        elif constraint.get("kind") == "FIELD_MEMBER_OF_LIST":
            field, collection = resolve(constraint["field_path"]), resolve(constraint["list_path"])
            if type(collection) is not list or not any(type(field) is type(item) and field == item for item in collection):
                return False
        else:
            return False
    return True


_MISSING = object()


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
    scope_guid_counts: Counter[tuple[str, str]] = Counter()
    null_guids = {"", "{00000000-0000-0000-0000-000000000000}", "00000000-0000-0000-0000-000000000000"}
    # Count across repeated profile records sharing the same native library scope.
    # This catches duplicate native type GUIDs even when the profile enumerated a
    # typelib more than once through separate registry paths.
    for library in profile.get("records", []):
        result = library.get("result", {})
        version = f"{result.get('major_version', 'unknown')}.{result.get('minor_version', 'unknown')}"
        library_guid = result.get("library_guid") or library.get("libid")
        library_path = result.get("path") or library.get("path") or result.get("library_path")
        library_identity = library_guid or ("PATH_SHA256:" + hashlib.sha256(str(library_path).encode("utf-8")).hexdigest()[:20]
                                             if library_path else "UNKNOWN_COM_LIBRARY")
        scope = f"{library_identity}:v{version}:lcid:{result.get('lcid', library.get('lcid', 'unknown'))}:arch:{library.get('architecture', 'unknown')}"
        for descriptor in result.get("types_returned", []):
            raw_guid = descriptor.get("guid")
            normalized = str(raw_guid).strip().upper() if raw_guid is not None else ""
            if normalized not in null_guids:
                scope_guid_counts[(scope, normalized)] += 1
    for library in profile.get("records", []):
        result = library.get("result", {})
        version = f"{result.get('major_version', 'unknown')}.{result.get('minor_version', 'unknown')}"
        library_guid = result.get("library_guid") or library.get("libid")
        library_path = result.get("path") or library.get("path") or result.get("library_path")
        library_identity = library_guid or ("PATH_SHA256:" + hashlib.sha256(str(library_path).encode("utf-8")).hexdigest()[:20]
                                            if library_path else "UNKNOWN_COM_LIBRARY")
        library_scope = f"{library_identity}:v{version}:lcid:{result.get('lcid', library.get('lcid', 'unknown'))}:arch:{library.get('architecture', 'unknown')}"
        for ordinal, item in enumerate(result.get("types_returned", [])):
            raw_type_guid = item.get("guid")
            normalized_guid = str(raw_type_guid).strip().upper() if raw_type_guid is not None else ""
            null_guids = {"", "{00000000-0000-0000-0000-000000000000}", "00000000-0000-0000-0000-000000000000"}
            if normalized_guid not in null_guids and scope_guid_counts[(library_scope, normalized_guid)] == 1:
                type_identity = f"GUID:{normalized_guid}"
                identity_status = "NATIVE_TYPE_GUID"
            elif normalized_guid not in null_guids:
                type_identity = f"GUID:{normalized_guid}:ORDINAL:{ordinal}"
                identity_status = "SCOPED_ORDINAL_FALLBACK_DUPLICATE_NATIVE_GUID"
            else:
                native_name = item.get("name")
                if type(native_name) is str and native_name.strip():
                    type_identity = f"NO_GUID_NAME_KIND_ORDINAL:{native_name.strip()}:{item.get('type_kind')}:{ordinal}"
                    identity_status = "SCOPED_ORDINAL_FALLBACK_NULL_GUID"
                else:
                    type_identity = f"NO_GUID_ORDINAL:{ordinal}"
                    identity_status = "SCOPED_ORDINAL_FALLBACK_NULL_GUID_AND_NAME"
            type_key = f"{library_scope}:{type_identity}"
            types.append({"id": type_key, "identity_status": identity_status, "native_type_guid": raw_type_guid,
                          "type_name": item.get("name"), "type_ordinal": ordinal, "type_kind": item.get("type_kind"),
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

    expected_systems = {"COM": {"COM_VARTYPE"}, "WinRT": {"WINRT_SIGNATURE_TYPE"},
                        "GObject_GI": {"GI_TYPE_TAG"}}

    def native_type_status(value: Any) -> str:
        if type(value) is not dict or not value or type(value.get("system")) is not str or not value["system"].strip():
            return "TYPE_ABSENT_OR_MALFORMED"
        has_native = "native" in value
        native = value.get("native")
        if has_native:
            if type(native) is str and native.strip():
                payload_valid = True
            elif type(native) is int:
                payload_valid = True
            elif type(native) is dict and native and all(type(k) is str and k.strip() for k in native):
                payload_valid = True
            else:
                payload_valid = False
        else:
            payload_valid = False
        raw_vartype = value.get("raw_vartype")
        if type(raw_vartype) is int and 0 <= raw_vartype <= 0xFFFF:
            payload_valid = True
        name = value.get("name")
        if type(name) is str and name.strip():
            payload_valid = True
        if not payload_valid:
            return "TYPE_EMPTY_OR_MALFORMED_PAYLOAD"
        if family in known_families and value["system"] not in expected_systems[family]:
            return "UNKNOWN_NATIVE_TYPE_SYSTEM"
        return "RECOGNIZED_NATIVE_TYPE_SYSTEM_OPAQUE"

    result_type_status = native_type_status(result_type)
    if result_type_status in {"TYPE_ABSENT_OR_MALFORMED", "TYPE_EMPTY_OR_MALFORMED_PAYLOAD"}:
        raise ValueError("RESULT_NATIVE_TYPE_ABSENT_OR_MALFORMED")
    slots = []
    parameter_type_statuses = []
    for index, parameter in enumerate(parameters):
        if type(parameter) is not dict:
            raise ValueError("PARAMETER_DESCRIPTOR_INVALID")
        native_type = parameter.get("native_type")
        type_status = native_type_status(native_type)
        if type_status in {"TYPE_ABSENT_OR_MALFORMED", "TYPE_EMPTY_OR_MALFORMED_PAYLOAD"}:
            raise ValueError("NATIVE_PARAMETER_TYPE_ABSENT_OR_MALFORMED")
        parameter_type_statuses.append(type_status)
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
    native_types_recognized = result_type_status == "RECOGNIZED_NATIVE_TYPE_SYSTEM_OPAQUE" and all(
        item == "RECOGNIZED_NATIVE_TYPE_SYSTEM_OPAQUE" for item in parameter_type_statuses)
    formation_status = ("WELL_FORMED_NATIVE_TYPES_OPAQUE" if native_family_recognized and native_types_recognized
                        else "TRANSPORTABLE_UNKNOWN_FAMILY" if not native_family_recognized
                        else "TRANSPORTABLE_UNKNOWN_NATIVE_TYPE_SYSTEM")
    return {"candidate_term": "ORDERED_CALL_SIGNATURE", "source_family": family, "source_identity": identity,
            "parameter_count": len(slots), "parameters": slots, "result_type": result_type,
            "type_equivalence_across_families": "NOT_ASSERTED",
            "formation_rule": "ordered indexed parameter slots plus one distinct result slot",
            "provenance": {"family": family, "native_identity": identity,
                           "status": "DECLARED_BY_CALLER_NOT_ATTESTED"},
            "native_family_status": "RECOGNIZED_FAMILY_METADATA_PROFILE" if native_family_recognized else "UNKNOWN_FAMILY",
            "native_type_system_statuses": {"parameters": parameter_type_statuses, "result": result_type_status},
            "native_type_provenance": "CALLER_SUPPLIED; authenticity not independently attested",
            "formation_status": formation_status,
            "qualification": "STRUCTURAL_FORMATION_ONLY; NATIVE_TYPE_SEMANTICS_NOT_QUALIFIED"
                             if native_family_recognized and native_types_recognized
                             else "UNQUALIFIED_UNKNOWN_FAMILY" if not native_family_recognized
                             else "UNQUALIFIED_UNKNOWN_NATIVE_TYPE_SYSTEM"}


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
