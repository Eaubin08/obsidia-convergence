"""Structural IR L2 bridge for Product 1.

This implements the data-only portion of the historical IR alphabet contract.
It preserves structured input in a reversible node tree; it does not infer
intent, qualify meaning, decide, authorize, or execute.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET
from typing import Any


IR_SCHEMA = "OBSIDIA_IR_L2_STRUCTURAL_V1"
IR_SOURCE_SPEC_SHA256 = "5df672eeb8c354747dcece451c118e9654622a334d7cf9487929df24d657bded"
IR_SOURCE_SPEC_PATH = (Path(__file__).resolve().parent / "contracts" /
                       "REVERSE_OS_INTERLANGUAGE_CANON_V1" / "evidence" /
                       "reverse_os_interlanguage_canon_v1.json")
_MAX_NODES = 4096
_MAX_DEPTH = 64
_OBSERVED_PROVENANCE_CLAIMS = {
    "CLIENT_DECLARED_AFTER_INPUT_PARSER": "CLIENT_DECLARED_STRUCTURE",
    "WINDOWS_UIA_PROVIDER_CAPTURE_CLAIM": "WINDOWS_UIA_PROVIDER_CAPTURE_CLAIM",
    "BROWSER_DOM_PROVIDER_CAPTURE_CLAIM": "BROWSER_DOM_PROVIDER_CAPTURE_CLAIM",
}


class IRStructureError(ValueError):
    """Raised when input or an IR tree cannot be represented losslessly."""


def _load_ir_contract() -> tuple[dict[str, Any], frozenset[str]]:
    try:
        raw = IR_SOURCE_SPEC_PATH.read_bytes()
        if hashlib.sha256(raw).hexdigest() != IR_SOURCE_SPEC_SHA256:
            raise RuntimeError("IR_SOURCE_SPEC_HASH_MISMATCH")
        spec = json.loads(raw.decode("utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise RuntimeError("IR_SOURCE_SPEC_UNAVAILABLE_OR_INVALID") from exc
    if (type(spec) is not dict
            or spec.get("schema") != "OBSIDIA_REVERSE_OS_INTERLANGUAGE_TRANSDUCTION_V1"
            or spec.get("status") != "CANON_DRAFT_RUNTIME_BOUNDARY"
            or spec.get("authority", {}).get("decision_authority") != "KX108_ONLY"
            or spec.get("authority", {}).get("allowed_to_decide") is not False
            or spec.get("authority", {}).get("readonly") is not True):
        raise RuntimeError("IR_SOURCE_CONTRACT_BOUNDARY_INVALID")
    tokens = spec.get("ir_alphabet")
    if (type(tokens) is not list or len(tokens) != 12
            or any(type(token) is not str for token in tokens)
            or len(set(tokens)) != 12):
        raise RuntimeError("IR_SOURCE_ALPHABET_INVALID")
    return spec, frozenset(tokens)


IR_SOURCE_CONTRACT, IR_TOKENS = _load_ir_contract()


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def _sha256(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _check_json_value(value: Any, *, depth: int = 0) -> None:
    if depth > _MAX_DEPTH:
        raise IRStructureError("IR_INPUT_DEPTH_LIMIT")
    if value is None or type(value) in (str, bool, int):
        return
    if type(value) is float:
        if not math.isfinite(value):
            raise IRStructureError("IR_NONFINITE_NUMBER")
        return
    if type(value) is list:
        if len(value) > _MAX_NODES:
            raise IRStructureError("IR_INPUT_SIZE_LIMIT")
        for item in value:
            _check_json_value(item, depth=depth + 1)
        return
    if type(value) is dict:
        if len(value) > _MAX_NODES or any(type(key) is not str for key in value):
            raise IRStructureError("IR_OBJECT_FIELDS_INVALID")
        for item in value.values():
            _check_json_value(item, depth=depth + 1)
        return
    raise IRStructureError("IR_VALUE_TYPE_UNSUPPORTED")


def _pointer(path: str, token: str | int) -> str:
    escaped = str(token).replace("~", "~0").replace("/", "~1")
    return f"{path}/{escaped}"


def _value_type(value: Any) -> str:
    if value is None:
        return "NULL"
    if type(value) is bool:
        return "BOOLEAN"
    if type(value) is int:
        return "INTEGER"
    if type(value) is float:
        return "NUMBER"
    if type(value) is str:
        return "STRING"
    if type(value) is dict:
        return "OBJECT"
    if type(value) is list:
        return "ARRAY"
    raise IRStructureError("IR_VALUE_TYPE_UNSUPPORTED")


def encode_value_to_ir(value: Any, *, source_ref: str = "input:structured-value",
                       media_type: str = "application/json",
                       information_loss: list[str] | None = None,
                       source_provenance: str = "CLIENT_DECLARED_AFTER_INPUT_PARSER") -> dict[str, Any]:
    """Encode a parsed JSON-compatible value into deterministic IR L2 nodes."""
    if type(source_ref) is not str or not source_ref.strip() or len(source_ref) > 1024:
        raise IRStructureError("IR_SOURCE_REF_INVALID")
    if type(media_type) is not str or not media_type.strip() or len(media_type) > 128:
        raise IRStructureError("IR_MEDIA_TYPE_INVALID")
    if (type(source_provenance) is not str
            or source_provenance not in _OBSERVED_PROVENANCE_CLAIMS):
        raise IRStructureError("IR_SOURCE_PROVENANCE_CLAIM_INVALID")
    node_provenance = _OBSERVED_PROVENANCE_CLAIMS[source_provenance]
    _check_json_value(value)
    nodes: list[dict[str, Any]] = []

    def visit(current: Any, path: str, *, member_key: str | None = None,
              index: int | None = None, depth: int = 0) -> str:
        if depth > _MAX_DEPTH or len(nodes) >= _MAX_NODES:
            raise IRStructureError("IR_NODE_LIMIT")
        kind = "STATE" if type(current) is dict else "FLOW" if type(current) is list else "VALUE"
        node_id = "irn_" + hashlib.sha256(path.encode("utf-8")).hexdigest()[:20]
        node = {
            "node_id": node_id,
            "primitive": kind,
            "path": path,
            "member_key": member_key,
            "index": index,
            "value_type": _value_type(current),
            "value": current if kind == "VALUE" else None,
            "children": [],
            "source_ref": source_ref + "#" + path,
            "provenance": node_provenance,
        }
        nodes.append(node)
        if kind == "STATE":
            for key, child in current.items():
                child_id = visit(child, _pointer(path, key), member_key=key, depth=depth + 1)
                node["children"].append({"member_key": key, "node_ref": child_id})
        elif kind == "FLOW":
            for child_index, child in enumerate(current):
                child_id = visit(child, _pointer(path, child_index), index=child_index,
                                 depth=depth + 1)
                node["children"].append({"index": child_index, "node_ref": child_id})
        return node_id

    root_id = visit(value, "")
    body = {
        "schema": IR_SCHEMA,
        "source_spec_sha256": IR_SOURCE_SPEC_SHA256,
        "ir_alphabet": sorted(IR_TOKENS),
        "root_node_ref": root_id,
        "nodes": nodes,
        "source": {
            "media_type": media_type,
            "source_ref": source_ref,
            "source_value_sha256": _sha256(_canonical(value)),
            "raw_source_bytes_observed": False,
            "provenance": source_provenance,
        },
        "information_loss": list(information_loss or []),
        "unknowns": ["SEMANTIC_INTERPRETATION_NOT_PERFORMED"] + (
            ["CAPTURE_SOURCE_AUTHENTICITY_NOT_ESTABLISHED"]
            if source_provenance != "CLIENT_DECLARED_AFTER_INPUT_PARSER" else []),
        "contradictions": [],
        "authority": {
            "decision_authority": "KX108_ONLY",
            "allowed_to_decide": False,
            "allowed_to_act": False,
            "execution_authorized": False,
            "readonly": True,
        },
    }
    body["ir_sha256"] = _sha256(_canonical(body))
    return body


def decode_ir_to_value(ir: Any) -> Any:
    """Rebuild the JSON-compatible structural value and check its source hash."""
    root_fields = {
        "schema", "source_spec_sha256", "ir_alphabet", "root_node_ref", "nodes",
        "source", "information_loss", "unknowns", "contradictions", "authority",
        "ir_sha256",
    }
    if type(ir) is not dict or set(ir) != root_fields or ir.get("schema") != IR_SCHEMA:
        raise IRStructureError("IR_ENVELOPE_INVALID")
    if ir.get("source_spec_sha256") != IR_SOURCE_SPEC_SHA256:
        raise IRStructureError("IR_SOURCE_SPEC_MISMATCH")
    if ir.get("ir_alphabet") != sorted(IR_TOKENS):
        raise IRStructureError("IR_ALPHABET_MISMATCH")
    supplied_digest = ir.get("ir_sha256")
    digest_body = {key: value for key, value in ir.items() if key != "ir_sha256"}
    if type(supplied_digest) is not str or _sha256(_canonical(digest_body)) != supplied_digest:
        raise IRStructureError("IR_DIGEST_MISMATCH")
    source = ir.get("source")
    source_fields = {"media_type", "source_ref", "source_value_sha256",
                     "raw_source_bytes_observed", "provenance"}
    if (type(source) is not dict or set(source) != source_fields
            or type(source.get("media_type")) is not str
            or type(source.get("source_ref")) is not str
            or type(source.get("source_value_sha256")) is not str
            or type(source.get("raw_source_bytes_observed")) is not bool
            or source.get("provenance") not in _OBSERVED_PROVENANCE_CLAIMS):
        raise IRStructureError("IR_SOURCE_PROVENANCE_INVALID")
    authority = ir.get("authority")
    if (type(authority) is not dict
            or authority.get("decision_authority") != "KX108_ONLY"
            or authority.get("allowed_to_decide") is not False
            or authority.get("allowed_to_act") is not False
            or authority.get("execution_authorized") is not False
            or authority.get("readonly") is not True):
        raise IRStructureError("IR_AUTHORITY_BOUNDARY_INVALID")
    nodes = ir.get("nodes")
    if type(nodes) is not list or not 1 <= len(nodes) <= _MAX_NODES:
        raise IRStructureError("IR_NODES_INVALID")
    by_id: dict[str, dict[str, Any]] = {}
    fields = {"node_id", "primitive", "path", "member_key", "index", "value_type",
              "value", "children", "source_ref", "provenance"}
    for node in nodes:
        if type(node) is not dict or set(node) != fields:
            raise IRStructureError("IR_NODE_FIELDS_INVALID")
        node_id = node.get("node_id")
        if type(node_id) is not str or node_id in by_id:
            raise IRStructureError("IR_NODE_ID_INVALID_OR_DUPLICATE")
        if node.get("primitive") not in {"STATE", "FLOW", "VALUE"}:
            raise IRStructureError("IR_NODE_PRIMITIVE_UNSUPPORTED")
        if type(node.get("path")) is not str or type(node.get("children")) is not list:
            raise IRStructureError("IR_NODE_SHAPE_INVALID")
        if node.get("provenance") != _OBSERVED_PROVENANCE_CLAIMS[source["provenance"]]:
            raise IRStructureError("IR_NODE_PROVENANCE_MISMATCH")
        by_id[node_id] = node
    visited: set[str] = set()
    root_node = by_id.get(ir["root_node_ref"])
    if (root_node is None or root_node.get("path") != ""
            or root_node.get("member_key") is not None
            or root_node.get("index") is not None
            or root_node.get("source_ref") != source["source_ref"] + "#"):
        raise IRStructureError("IR_ROOT_BINDING_INVALID")

    def build(node_id: str, depth: int = 0) -> Any:
        if depth > _MAX_DEPTH or node_id in visited:
            raise IRStructureError("IR_GRAPH_CYCLE_OR_DEPTH")
        node = by_id.get(node_id)
        if node is None:
            raise IRStructureError("IR_NODE_REFERENCE_MISSING")
        visited.add(node_id)
        primitive = node["primitive"]
        children = node["children"]
        if primitive == "VALUE":
            if children or node["value_type"] not in {"NULL", "BOOLEAN", "INTEGER", "NUMBER", "STRING"}:
                raise IRStructureError("IR_VALUE_NODE_INVALID")
            value = node["value"]
            if _value_type(value) != node["value_type"]:
                raise IRStructureError("IR_VALUE_TYPE_MISMATCH")
            return value
        if node["value"] is not None:
            raise IRStructureError("IR_CONTAINER_VALUE_INVALID")
        if primitive == "STATE":
            if node["value_type"] != "OBJECT":
                raise IRStructureError("IR_STATE_TYPE_INVALID")
            output: dict[str, Any] = {}
            for relation in children:
                if type(relation) is not dict or set(relation) != {"member_key", "node_ref"}:
                    raise IRStructureError("IR_STATE_RELATION_INVALID")
                key = relation["member_key"]
                if type(key) is not str or key in output:
                    raise IRStructureError("IR_STATE_MEMBER_INVALID")
                child = by_id.get(relation["node_ref"])
                expected_path = _pointer(node["path"], key)
                if (child is None or child.get("member_key") != key
                        or child.get("path") != expected_path
                        or child.get("source_ref") != source["source_ref"] + "#" + expected_path
                        or child.get("index") is not None):
                    raise IRStructureError("IR_STATE_MEMBER_BINDING_MISMATCH")
                output[key] = build(relation["node_ref"], depth + 1)
            return output
        if node["value_type"] != "ARRAY":
            raise IRStructureError("IR_FLOW_TYPE_INVALID")
        output_list = []
        for expected_index, relation in enumerate(children):
            if type(relation) is not dict or set(relation) != {"index", "node_ref"}:
                raise IRStructureError("IR_FLOW_RELATION_INVALID")
            if relation["index"] != expected_index:
                raise IRStructureError("IR_FLOW_ORDER_INVALID")
            child = by_id.get(relation["node_ref"])
            expected_path = _pointer(node["path"], expected_index)
            if (child is None or child.get("index") != expected_index
                    or child.get("path") != expected_path
                    or child.get("source_ref") != source["source_ref"] + "#" + expected_path
                    or child.get("member_key") is not None):
                raise IRStructureError("IR_FLOW_INDEX_BINDING_MISMATCH")
            output_list.append(build(relation["node_ref"], depth + 1))
        return output_list

    value = build(ir["root_node_ref"])
    if len(visited) != len(nodes):
        raise IRStructureError("IR_UNREACHABLE_NODES")
    if _sha256(_canonical(value)) != ir["source"].get("source_value_sha256"):
        raise IRStructureError("IR_SOURCE_VALUE_DIGEST_MISMATCH")
    return value


def parse_json_text_to_value(text: str) -> Any:
    """Parse JSON with duplicate-key and non-finite-number rejection."""
    if type(text) is not str or len(text.encode("utf-8")) > 1_048_576:
        raise IRStructureError("IR_JSON_SOURCE_INVALID_OR_TOO_LARGE")

    def unique_fields(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise IRStructureError("IR_JSON_DUPLICATE_KEY")
            result[key] = value
        return result

    try:
        value = json.loads(text, object_pairs_hook=unique_fields,
                           parse_constant=lambda _value: (_ for _ in ()).throw(
                               IRStructureError("IR_NONFINITE_NUMBER")))
    except IRStructureError:
        raise
    except (ValueError, json.JSONDecodeError) as exc:
        raise IRStructureError("IR_JSON_PARSE_FAILED") from exc
    _check_json_value(value)
    return value


def encode_json_text_to_ir(text: str, *, source_ref: str = "input:json") -> dict[str, Any]:
    """Use the standard JSON parser; reject duplicate keys and non-finite values."""
    value = parse_json_text_to_value(text)
    return encode_value_to_ir(value, source_ref=source_ref, media_type="application/json")


def _xml_value(element: ET.Element) -> dict[str, Any]:
    return {
        "$xml_tag": element.tag,
        "$xml_attributes": dict(element.attrib),
        "$xml_text": element.text or "",
        "$xml_children": [
            {"element": _xml_value(child), "tail": child.tail or ""}
            for child in list(element)
        ],
        "$xml_tail": element.tail or "",
    }


def parse_xml_text_to_structure(text: str) -> dict[str, Any]:
    """Parse XML with the standard library into the supported tree structure."""
    if type(text) is not str or len(text.encode("utf-8")) > 1_048_576:
        raise IRStructureError("IR_XML_SOURCE_INVALID_OR_TOO_LARGE")
    if "<!DOCTYPE" in text.upper() or "<!ENTITY" in text.upper():
        raise IRStructureError("IR_XML_DTD_OR_ENTITY_FORBIDDEN")
    try:
        root = ET.fromstring(text)
    except (ET.ParseError, ValueError) as exc:
        raise IRStructureError("IR_XML_PARSE_FAILED") from exc
    return _xml_value(root)


def encode_xml_text_to_ir(text: str, *, source_ref: str = "input:xml") -> dict[str, Any]:
    """Parse XML with ElementTree into structural IR, reporting lexical loss."""
    value = parse_xml_text_to_structure(text)
    return encode_value_to_ir(
        value, source_ref=source_ref, media_type="application/xml",
        information_loss=[
            "XML_PREFIX_CDATA_COMMENT_AND_DECLARATION_LEXICAL_FORMS_NOT_PRESERVED",
        ],
    )


def project_ir_to_json_structure(ir: Any) -> dict[str, Any]:
    """Project a verified IR value back to canonical JSON bytes and structure.

    This is a structure-preserving projection for the supported JSON tree
    subset. It does not claim semantic or causal inversion.
    """
    value = decode_ir_to_value(ir)
    if ir["source"].get("media_type") not in {
            "application/json", "application/vnd.obsidia.ir-l2+json"}:
        raise IRStructureError("IR_JSON_REVERSE_SOURCE_FORMAT_UNSUPPORTED")
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True,
                         separators=(",", ":"), allow_nan=False)
    return {
        "status": "STRUCTURAL_PROJECTION_BUILT",
        "source_ir_sha256": ir["ir_sha256"],
        "target_format": "application/json",
        "target_text": encoded,
        "target_structure": value,
        "relationships_preserved": True,
        "provenance": {
            "source_ref": ir["source"]["source_ref"],
            "source_provenance": ir["source"]["provenance"],
            "raw_source_bytes_observed": ir["source"]["raw_source_bytes_observed"],
            "authenticity": "NOT_AUTHENTICATED",
        },
        "information_loss": list(ir["information_loss"]),
        "semantic_inverse": "NOT_CLAIMED",
        "causal_inverse": "NOT_CLAIMED",
    }


def _xml_element_from_structure(value: Any, *, depth: int = 0) -> ET.Element:
    required = {"$xml_tag", "$xml_attributes", "$xml_text", "$xml_children", "$xml_tail"}
    if (depth > 256 or type(value) is not dict or set(value) != required
            or type(value["$xml_tag"]) is not str or not value["$xml_tag"]
            or type(value["$xml_attributes"]) is not dict
            or type(value["$xml_text"]) is not str
            or type(value["$xml_tail"]) is not str
            or type(value["$xml_children"]) is not list):
        raise IRStructureError("IR_XML_REVERSE_STRUCTURE_UNSUPPORTED")
    if any(type(key) is not str or type(item) is not str
           for key, item in value["$xml_attributes"].items()):
        raise IRStructureError("IR_XML_REVERSE_ATTRIBUTES_INVALID")
    element = ET.Element(value["$xml_tag"], value["$xml_attributes"])
    element.text = value["$xml_text"]
    for relation in value["$xml_children"]:
        if (type(relation) is not dict or set(relation) != {"element", "tail"}
                or type(relation["tail"]) is not str):
            raise IRStructureError("IR_XML_REVERSE_RELATION_INVALID")
        child = _xml_element_from_structure(relation["element"], depth=depth + 1)
        child.tail = relation["tail"]
        element.append(child)
    element.tail = value["$xml_tail"]
    return element


def project_ir_to_xml_structure(ir: Any) -> dict[str, Any]:
    """Rebuild the supported ElementTree subset and verify structural parity."""
    value = decode_ir_to_value(ir)
    if ir["source"].get("media_type") != "application/xml":
        raise IRStructureError("IR_XML_REVERSE_SOURCE_FORMAT_UNSUPPORTED")
    root = _xml_element_from_structure(value)
    text = ET.tostring(root, encoding="unicode", short_empty_elements=True)
    check = encode_xml_text_to_ir(text, source_ref=ir["source"]["source_ref"])
    if decode_ir_to_value(check) != value:
        raise IRStructureError("IR_XML_REVERSE_STRUCTURAL_ROUNDTRIP_FAILED")
    losses = sorted(set(ir["information_loss"] + [
        "XML_PREFIX_CDATA_COMMENT_AND_DECLARATION_LEXICAL_FORMS_NOT_PRESERVED"]))
    return {
        "status": "STRUCTURAL_PROJECTION_BUILT",
        "source_ir_sha256": ir["ir_sha256"],
        "target_format": "application/xml",
        "target_text": text,
        "target_structure": value,
        "relationships_preserved": True,
        "provenance": {
            "source_ref": ir["source"]["source_ref"],
            "source_provenance": ir["source"]["provenance"],
            "raw_source_bytes_observed": ir["source"]["raw_source_bytes_observed"],
            "authenticity": "NOT_AUTHENTICATED",
        },
        "information_loss": losses,
        "semantic_inverse": "NOT_CLAIMED",
        "causal_inverse": "NOT_CLAIMED",
    }


def project_ir_to_compatible_structure(ir: Any, target_format: str) -> dict[str, Any]:
    """Dispatch only defined structural reverse projections; refuse others."""
    if type(target_format) is not str:
        raise IRStructureError("IR_REVERSE_TARGET_FORMAT_INVALID")
    if target_format == "application/json":
        return project_ir_to_json_structure(ir)
    if target_format == "application/xml":
        return project_ir_to_xml_structure(ir)
    raise IRStructureError("IR_REVERSE_PROJECTION_UNDEFINED")


def evaluate_ir_domain_observation_readonly(ir: Any) -> dict[str, Any]:
    """Consume an IR L2 observation through the existing OS4/Sigma adapter.

    This is a structural bridge only: the decoded observation remains
    caller-declared and OS4 is required to remain readonly and HOLD.
    """
    try:
        value = decode_ir_to_value(ir)
    except IRStructureError as exc:
        return {
            "status": "HOLD", "reason": str(exc), "kx108_gate": "HOLD",
            "input_ir_verified": False, "decision_authority": "KX108_ONLY",
            "execution_authorized": False, "readonly": True,
        }
    required = {"domain", "metric", "value", "unit", "evidence_ref"}
    if type(value) is not dict or set(value) != required:
        return {
            "status": "HOLD", "reason": "IR_OS4_OBSERVATION_SCHEMA_INVALID",
            "kx108_gate": "HOLD", "input_ir_verified": True,
            "decision_authority": "KX108_ONLY", "execution_authorized": False,
            "readonly": True,
        }
    try:
        from obsidia_os4_sigma_adapter_v1 import evaluate_domain_observation_readonly
        result = evaluate_domain_observation_readonly(value)
    except Exception:
        return {
            "status": "HOLD", "reason": "IR_OS4_CONSUMER_FAILED", "kx108_gate": "HOLD",
            "input_ir_verified": True, "decision_authority": "KX108_ONLY",
            "execution_authorized": False, "readonly": True,
        }
    if (type(result) is not dict or result.get("kx108_gate") != "HOLD"
            or result.get("decision_authority") != "KX108_ONLY"
            or result.get("execution_authorized") is not False
            or result.get("readonly") is not True):
        return {
            "status": "HOLD", "reason": "IR_OS4_CONSUMER_BOUNDARY_INVALID",
            "kx108_gate": "HOLD", "input_ir_verified": True,
            "decision_authority": "KX108_ONLY", "execution_authorized": False,
            "readonly": True,
        }
    return {
        **result,
        "input_ir_verified": True,
        "input_ir_sha256": ir["ir_sha256"],
        "decoded_value_sha256": ir["source"]["source_value_sha256"],
        "decision_authority": "KX108_ONLY",
        "execution_authorized": False,
        "readonly": True,
    }
