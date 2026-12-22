"""Active schema acquisition through installed JSON Schema and XML Schema engines.

This module learns no grammar from sample frequency: the native schema
validators decide candidate validity. The bounded producer supports only a
declared subset of JSON Schema constructs and reports unsupported keywords.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
from typing import Any

from jsonschema import Draft202012Validator
from lxml import etree


JSON_SCHEMAS = {
    "method_signature": {
        "$schema": "https://json-schema.org/draft/2020-12/schema", "type": "object",
        "properties": {"parameters": {"type": "array", "items": {"type": "object",
            "properties": {"name": {"type": "string", "minLength": 1},
                           "type": {"type": "string", "minLength": 1}},
            "required": ["name", "type"], "additionalProperties": False}, "minItems": 1}},
        "required": ["parameters"], "additionalProperties": False},
    "event_signature": {
        "$schema": "https://json-schema.org/draft/2020-12/schema", "type": "object",
        "properties": {"events": {"type": "array", "items": {"type": "object",
            "properties": {"source": {"type": "string", "minLength": 1},
                           "code": {"type": "integer", "minimum": 0, "maximum": 65535}},
            "required": ["source", "code"], "additionalProperties": False}, "minItems": 1}},
        "required": ["events"], "additionalProperties": False},
}


def supported_keywords(schema: Any, path: str = "#") -> list[dict[str, str]]:
    found = []
    if type(schema) is dict:
        for keyword in ("type", "properties", "required", "items", "minItems", "maxItems", "minimum",
                        "maximum", "minLength", "maxLength", "enum", "additionalProperties"):
            if keyword in schema:
                found.append({"path": path, "keyword": keyword})
        for key in ("properties",):
            for name, child in schema.get(key, {}).items():
                found.extend(supported_keywords(child, f"{path}/{key}/{name}"))
        if "items" in schema:
            found.extend(supported_keywords(schema["items"], f"{path}/items"))
    return found


def generate_from_schema(schema: dict[str, Any]) -> Any:
    """Produce one minimum-form witness from an explicit schema subset."""
    if "enum" in schema:
        return copy.deepcopy(schema["enum"][0])
    kind = schema.get("type")
    if kind == "object":
        props = schema.get("properties", {})
        return {key: generate_from_schema(props[key]) for key in schema.get("required", [])}
    if kind == "array":
        count = schema.get("minItems", 0)
        return [generate_from_schema(schema["items"]) for _ in range(count)]
    if kind == "string":
        return "x" * max(1, schema.get("minLength", 0))
    if kind == "integer":
        return schema.get("minimum", 0)
    if kind == "number":
        return schema.get("minimum", 0)
    if kind == "boolean":
        return True
    if kind == "null":
        return None
    raise ValueError("SCHEMA_PRODUCER_UNSUPPORTED_TYPE:" + str(kind))


def mixed_radix_domain_assignments(domains: dict[str, list[Any]], *, budget: int,
                                  start_index: int = 0):
    """Enumerate finite field domains by mixed-radix ordinal without diagonal aliasing."""
    if type(domains) is not dict or not domains or type(budget) is not int or budget < 0:
        raise ValueError("MIXED_RADIX_DOMAIN_OR_BUDGET_INVALID")
    if type(start_index) is not int or start_index < 0:
        raise ValueError("MIXED_RADIX_START_INDEX_INVALID")
    fields = sorted(domains)
    values = []
    for field in fields:
        domain = domains[field]
        if type(field) is not str or not field or type(domain) is not list or not domain:
            raise ValueError("MIXED_RADIX_FIELD_DOMAIN_INVALID")
        values.append(domain)
    cardinalities = [len(domain) for domain in values]
    total = math.prod(cardinalities)
    stop = min(total, start_index + budget)
    for ordinal in range(start_index, stop):
        assignment = {}
        for i, field in enumerate(fields):
            stride = math.prod(cardinalities[i + 1:])
            digit = (ordinal // stride) % cardinalities[i]
            assignment[field] = copy.deepcopy(values[i][digit])
        yield ordinal, assignment


def generate_non_singleton_candidates(schema: dict[str, Any], domains: dict[str, list[Any]], *,
                                      relation_constraints: list[tuple[str, Any]] | None = None,
                                      budget: int = 64) -> dict[str, Any]:
    """Generate bounded schema-valid candidates and consume cross-field predicates."""
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)
    if schema.get("type") != "object" or type(schema.get("properties")) is not dict:
        raise ValueError("NON_SINGLETON_SCHEMA_ROOT_MUST_BE_OBJECT")
    props = schema["properties"]
    if not set(domains).issubset(props):
        raise ValueError("NON_SINGLETON_DOMAIN_FIELD_NOT_IN_SCHEMA")
    relations = relation_constraints or []
    if any(type(name) is not str or not name or not callable(predicate)
           for name, predicate in relations):
        raise ValueError("NON_SINGLETON_RELATION_CONSTRAINT_INVALID")
    total = math.prod(len(values) for values in domains.values())
    if budget < 0:
        raise ValueError("NON_SINGLETON_BUDGET_INVALID")
    generated = schema_valid = relation_refused = schema_refused = 0
    seen = set(); candidates = []; rejected = []
    for ordinal, assignment in mixed_radix_domain_assignments(domains, budget=budget):
        generated += 1
        candidate = generate_from_schema(schema)
        candidate.update(copy.deepcopy(assignment))
        errors = error_paths(validator, candidate)
        if errors:
            schema_refused += 1
            rejected.append({"ordinal": ordinal, "stage": "NATIVE_JSON_SCHEMA", "errors": errors})
            continue
        schema_valid += 1
        failed = [name for name, predicate in relations if not predicate(candidate)]
        if failed:
            relation_refused += 1
            rejected.append({"ordinal": ordinal, "stage": "RELATIONAL_CONSTRAINT", "constraints": failed,
                             "candidate": candidate})
            continue
        identity = hashlib.sha256(json.dumps(candidate, sort_keys=True,
            separators=(",", ":")).encode()).hexdigest()
        if identity not in seen:
            seen.add(identity)
            candidates.append({"ordinal": ordinal, "candidate_sha256": identity, "value": candidate,
                               "schema_validation": "PASS", "relations": "PASS"})
    return {"domain_cardinality": total, "budget": budget, "enumerated": generated,
        "schema_valid": schema_valid, "schema_refused": schema_refused,
        "relation_refused": relation_refused, "distinct_admissible_candidates": len(candidates),
        "candidates": candidates, "rejected": rejected,
        "enumeration": "MIXED_RADIX_LEXICOGRAPHIC", "deduplicated_by": "SHA256_CANONICAL_JSON"}


def error_paths(validator: Draft202012Validator, value: Any) -> list[dict[str, Any]]:
    return [{"instance_path": "/" + "/".join(map(str, error.absolute_path)),
             "schema_path": "/" + "/".join(map(str, error.absolute_schema_path)),
             "validator": error.validator, "message": error.message[:200]}
            for error in sorted(validator.iter_errors(value), key=lambda error: list(map(str, error.absolute_path)))]


def json_schema_profiles() -> dict[str, Any]:
    profiles = []
    for name, schema in JSON_SCHEMAS.items():
        Draft202012Validator.check_schema(schema)
        validator = Draft202012Validator(schema)
        witness = generate_from_schema(schema)
        cases = [{"kind": "generated_minimal_witness", "value": witness},
                 {"kind": "generated_cardinality_257", "value": {
                     next(iter(schema["required"])): [generate_from_schema(schema["properties"][next(iter(schema["required"]))]["items"])
                         for _ in range(257)]}},
                 {"kind": "generated_empty_collection_boundary", "value": {
                     next(iter(schema["required"])): []}}]
        # Mutations are derived from the schema's required/type/item contracts.
        collection_key = next(iter(schema["required"]))
        item_schema = schema["properties"][collection_key]["items"]
        required_item = item_schema["required"]
        base_item = generate_from_schema(item_schema)
        missing_required = copy.deepcopy(base_item)
        missing_required.pop(required_item[0], None)
        wrong_property_type = copy.deepcopy(base_item)
        wrong_property_type[required_item[0]] = False if item_schema["properties"][required_item[0]]["type"] == "string" else "wrong"
        cases.extend([
            {"kind": "mutation_remove_required_member", "value": {collection_key: [missing_required]}},
            {"kind": "mutation_wrong_native_json_type", "value": {collection_key: [wrong_property_type]}},
            {"kind": "mutation_wrong_root_type", "value": []},
        ])
        results = []
        for case in cases:
            errors = error_paths(validator, case["value"])
            results.append({**case, "validation": "ACCEPTED" if not errors else "REFUSED",
                            "diagnostics": errors})
        profiles.append({"name": name, "dialect": schema["$schema"], "validator": "jsonschema Draft202012Validator",
            "schema_sha256": __import__("hashlib").sha256(json.dumps(schema, sort_keys=True,
                separators=(",", ":")).encode()).hexdigest(), "schema_validation": "PASS",
            "extracted_constraints": supported_keywords(schema), "cases": results,
            "native_upper_cardinality": "UNBOUNDED_BY_SCHEMA" if "maxItems" not in schema["properties"][collection_key] else "BOUNDED",
            "generator_status": "BOUNDED_SUBSET_PRODUCER_NOT_GENERAL_JSON_SCHEMA_GENERATOR"})
    return {"engine": "python-jsonschema Draft202012Validator", "profiles": profiles,
        "schema_count": len(profiles), "cases": sum(len(profile["cases"]) for profile in profiles),
        "scope": "schema-defined domains validated by the native library; producer implements a documented subset only"}


XSD = b'''<?xml version="1.0"?>
<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">
  <xs:simpleType name="BasicCode"><xs:restriction base="xs:string">
    <xs:enumeration value="y"/><xs:enumeration value="b"/><xs:enumeration value="n"/>
    <xs:enumeration value="q"/><xs:enumeration value="i"/><xs:enumeration value="u"/>
    <xs:enumeration value="x"/><xs:enumeration value="t"/><xs:enumeration value="d"/>
    <xs:enumeration value="s"/><xs:enumeration value="o"/><xs:enumeration value="g"/>
    <xs:enumeration value="h"/></xs:restriction></xs:simpleType>
  <xs:element name="type" type="TypeNode"/>
  <xs:complexType name="TypeNode"><xs:choice>
    <xs:element name="basic" type="BasicCode"/>
    <xs:element name="array"><xs:complexType><xs:sequence><xs:element ref="type"/></xs:sequence></xs:complexType></xs:element>
    <xs:element name="record"><xs:complexType><xs:sequence><xs:element ref="type" minOccurs="1" maxOccurs="unbounded"/></xs:sequence></xs:complexType></xs:element>
    <xs:element name="variant"><xs:complexType><xs:sequence><xs:element ref="type"/></xs:sequence></xs:complexType></xs:element>
  </xs:choice></xs:complexType>
  <xs:element name="signature"><xs:complexType><xs:sequence>
    <xs:element name="parameter" minOccurs="0" maxOccurs="unbounded"><xs:complexType><xs:sequence>
      <xs:element ref="type"/></xs:sequence><xs:attribute name="position" type="xs:nonNegativeInteger" use="required"/>
    </xs:complexType></xs:element>
  </xs:sequence></xs:complexType><xs:key name="uniquePosition"><xs:selector xpath="parameter"/><xs:field xpath="@position"/></xs:key></xs:element>
</xs:schema>'''


def xml_schema_profiles() -> dict[str, Any]:
    schema_doc = etree.fromstring(XSD)
    validator = etree.XMLSchema(schema_doc)

    def document(count: int, *, duplicate_position: bool = False, invalid_type: bool = False,
                 missing_position: bool = False) -> bytes:
        root = etree.Element("signature")
        for index in range(count):
            attrs = {} if missing_position and index == 0 else {"position": str(0 if duplicate_position and index == 1 else index)}
            parameter = etree.SubElement(root, "parameter", **attrs)
            type_node = etree.SubElement(parameter, "type")
            etree.SubElement(type_node, "basic").text = "FAKE" if invalid_type and index == 0 else "i"
        return etree.tostring(root)

    cases = []
    for name, data in (("zero_parameters", document(0)), ("one_parameter", document(1)),
                       ("257_parameters", document(257)),
                       ("mutation_duplicate_position", document(2, duplicate_position=True)),
                       ("mutation_unknown_native_type", document(1, invalid_type=True)),
                       ("mutation_missing_position", document(1, missing_position=True))):
        root = etree.fromstring(data)
        try:
            validator.assertValid(root)
            accepted = True
            diagnostics = []
        except etree.DocumentInvalid as exc:
            accepted = False
            diagnostics = [str(exc)[:200]]
        cases.append({"name": name, "parameter_count": len(root.findall("parameter")),
            "validation": "ACCEPTED" if accepted else "REFUSED",
            "diagnostics": diagnostics})
    return {"engine": "lxml.etree.XMLSchema (libxml2)", "schema_sha256": __import__("hashlib").sha256(XSD).hexdigest(),
        "schema_compile": "PASS", "cases": cases, "max_occurs": "unbounded",
        "unique_key_constraint": "parameter/@position unique", "recursive_type_node": True,
        "scope": "XML Schema profile is a controlled representation grammar; it does not assert universal D-Bus equivalence"}


def run_profile() -> dict[str, Any]:
    return {"schema": "IR_ACTIVE_SCHEMA_GRAMMAR_ACQUISITION_V1", "json_schema": json_schema_profiles(),
        "xml_schema": xml_schema_profiles(), "generator_source_execution": False,
        "macros_or_external_documents": False,
        "scope": "offline synthetic schema and instances only; validation delegated to installed industrial libraries"}


if __name__ == "__main__":
    print(json.dumps(run_profile(), ensure_ascii=False, indent=2, sort_keys=True))
