"""Read-only Tinygrad UOp graph projection and bounded structural reverse.

This module intentionally has no Tinygrad dependency. It consumes UOp-like
objects through the public ``op``, ``src``, ``arg`` and ``dtype`` attributes,
and never realizes, compiles, or executes a graph. Its output is a candidate
operation graph, not an IR trace and not a historical IR payload contract.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import hashlib
import json
import math
from typing import Any, Callable


SCHEMA = "OBSIDIA_TINYGRAD_UOP_GRAPH_CANDIDATE_V1"
IR_ALPHABET = (
    "VALUE", "STATE", "READ", "WRITE", "FLOW", "COND", "LOOP",
    "CALL", "RETURN", "EVENT", "TIME", "ERROR",
)
AUTHORITY = {
    "decision_authority": "KX108_ONLY",
    "allowed_to_decide": False,
    "allowed_to_act": False,
    "execution_authorized": False,
    "readonly": True,
}

# These are lexical/structural candidate correspondences only. The IR
# alphabet is the historical one; no Tinygrad operation is promoted to a new
# IR primitive here.
_CANDIDATE_PRIMITIVE = {
    "CONST": "VALUE",
    "PARAM": "VALUE",
    "ADD": "VALUE",
    "SUB": "VALUE",
    "MUL": "VALUE",
    "DIV": "VALUE",
    "FDIV": "VALUE",
    "TRUNCDIV": "VALUE",
    "MOD": "VALUE",
    "TRUNCMOD": "VALUE",
    "POW": "VALUE",
    "MAX": "VALUE",
    "CMPLT": "VALUE",
    "CMPNE": "VALUE",
    "CMPEQ": "VALUE",
    "AND": "VALUE",
    "OR": "VALUE",
    "XOR": "VALUE",
    "LOAD": "READ",
    "STORE": "WRITE",
    "IF": "COND",
    "RANGE": "LOOP",
    "BACKEDGE": "LOOP",
    "CALL": "CALL",
}


class UOpGraphError(ValueError):
    """Malformed or unsupported candidate UOp graph."""


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def _sha(value: Any) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


def _name(value: Any) -> str:
    name = getattr(value, "name", None)
    if type(name) is str and name:
        return name
    if type(value) is str and value:
        return value
    raise UOpGraphError("UOP_OPERATION_NAME_UNAVAILABLE")


def _argument(value: Any, *, include_arguments: bool) -> tuple[Any, bool]:
    """Serialize basic immutable values; redact them unless explicitly opted in."""
    if value is None:
        safe = None
    elif type(value).__name__ == "DType" and all(hasattr(value, key) for key in ("name", "bitsize", "priority", "fmt")):
        safe = {"$dtype": _dtype_descriptor(value)}
    elif (type(value).__name__ == "ParamArg"
          and all(hasattr(value, key) for key in ("slot", "dtype", "vmin_vmax", "multiple_of", "name", "addrspace", "axis", "device", "volatile"))):
        fields = {}
        for key in ("slot", "dtype", "vmin_vmax", "multiple_of", "name", "addrspace", "axis", "device", "volatile"):
            encoded, ok = _argument(getattr(value, key), include_arguments=True)
            if not ok:
                return {"redacted": True, "type": "ParamArg"}, False
            fields[key] = encoded
        safe = {"$record": {"type": "ParamArg", "fields": fields}}
    elif type(value) in (str, bool, int):
        safe = value
    elif type(value) is float and math.isfinite(value):
        safe = value
    elif isinstance(value, Enum):
        safe = {"enum_type": type(value).__name__, "member": value.name}
    elif type(value) in (tuple, list):
        values = []
        for item in value:
            encoded, ok = _argument(item, include_arguments=True)
            if not ok:
                return {"redacted": True, "type": type(value).__name__}, False
            values.append(encoded)
        safe = {"$tuple" if type(value) is tuple else "$list": values}
    else:
        return {"redacted": True, "type": type(value).__name__}, False
    if isinstance(value, Enum):
        safe = {"$enum": {"type": type(value).__name__, "member": value.name}}
    if include_arguments:
        return safe, True
    if safe is None:
        return None, True
    # Store a digest for audit comparison without copying arbitrary literals,
    # symbols, names, buffer handles, or user data into the exported graph.
    return {"redacted": True, "type": type(value).__name__,
            "sha256": _sha(safe)}, False


def _dtype_name(value: Any) -> str | None:
    if value is None:
        return None
    name = getattr(value, "name", None)
    if type(name) is str:
        return name
    if type(value) is str:
        return value
    # Tinygrad DType exposes a stable display name; avoid repr() because it
    # may include version-specific or runtime-specific details.
    try:
        rendered = str(value)
    except Exception:
        return None
    return rendered if rendered and len(rendered) <= 80 else None


def _dtype_descriptor(value: Any) -> dict[str, Any] | None:
    """Capture Tinygrad's scalar DType fields, not just its display name.

    Tinygrad 0.14.0 exposes scalar DType values. Vector shape and address
    space are carried by UOp structure/operations, not a PtrDType in this
    release. Other type families remain non-reversible unless a complete
    descriptor can be resolved by the native catalogue at reconstruction.
    """
    if value is None:
        return None
    if type(value).__name__ != "DType":
        return {"native_type": type(value).__name__, "reconstructible": False}
    try:
        name, bitsize, priority, fmt = value.name, value.bitsize, value.priority, value.fmt
    except Exception:
        return {"native_type": "DType", "reconstructible": False}
    if (type(name) is not str or not name or type(bitsize) is not int
            or type(priority) is not int or (fmt is not None and type(fmt) is not str)):
        return {"native_type": "DType", "reconstructible": False}
    return {"native_type": "DType", "name": name, "bitsize": bitsize,
            "priority": priority, "fmt": fmt, "reconstructible": True}


def _dtype_is_reconstructible(descriptor: Any) -> bool:
    return (descriptor is None or
            (type(descriptor) is dict and set(descriptor) == {"native_type", "name", "bitsize", "priority", "fmt", "reconstructible"}
             and descriptor.get("native_type") == "DType"
             and descriptor.get("reconstructible") is True
             and type(descriptor.get("name")) is str
             and type(descriptor.get("bitsize")) is int
             and type(descriptor.get("priority")) is int
             and (descriptor.get("fmt") is None or type(descriptor.get("fmt")) is str)))


def _mapping_note(op: str, primitive: str | None) -> str | None:
    if op in {"LOAD", "STORE"}:
        return "Native memory operator; IR payload and memory model equivalence are not established."
    if op == "CALL":
        return "Tinygrad compiled-program call; this does not establish a source-level function call."
    if primitive == "VALUE":
        return "Candidate value-operation family; numeric and type semantics still require a matching contract."
    return None


def _native_ops_catalogue(op_value: Any) -> list[str]:
    owner = type(op_value)
    members = getattr(owner, "__members__", None)
    if members is not None and hasattr(members, "items"):
        names = [name for name, value in members.items()
                 if type(name) is str and getattr(value, "name", None) == name]
        if names:
            return sorted(set(names))
    name = _name(op_value)
    return [name]


def _is_redacted(value: Any) -> bool:
    if type(value) is dict and value.get("redacted") is True:
        return True
    if type(value) is dict:
        return any(_is_redacted(item) for item in value.values())
    if type(value) in (tuple, list):
        return any(_is_redacted(item) for item in value)
    return False


def _encoded_value_valid(value: Any) -> bool:
    if value is None or type(value) in (str, bool, int):
        return True
    if type(value) is float:
        return math.isfinite(value)
    if type(value) is list:
        return all(_encoded_value_valid(item) for item in value)
    if type(value) is dict:
        if value.get("redacted") is True:
            return (set(value).issubset({"redacted", "type", "sha256"})
                    and type(value.get("type")) is str
                    and ("sha256" not in value or (type(value["sha256"]) is str
                                                    and len(value["sha256"]) == 64)))
        if set(value) in ({"$tuple"}, {"$list"}):
            payload = value.get("$tuple", value.get("$list"))
            return type(payload) is list and all(_encoded_value_valid(item) for item in payload)
        if set(value) == {"$enum"}:
            item = value["$enum"]
            return (type(item) is dict and set(item) == {"type", "member"}
                    and type(item["type"]) is str and type(item["member"]) is str)
        if set(value) == {"$record"}:
            item = value["$record"]
            return (type(item) is dict and set(item) == {"type", "fields"}
                    and item["type"] == "ParamArg" and type(item["fields"]) is dict
                    and set(item["fields"]) == {"slot", "dtype", "vmin_vmax", "multiple_of", "name", "addrspace", "axis", "device", "volatile"}
                    and all(type(key) is str and _encoded_value_valid(child)
                            for key, child in item["fields"].items()))
        if set(value) == {"$dtype"}:
            return _dtype_is_reconstructible(value["$dtype"])
        return False
    return False


def _shape(value: Any) -> list[int] | None:
    try:
        shape = getattr(value, "shape")
    except Exception:
        return None
    if type(shape) not in (tuple, list) or any(type(v) is not int for v in shape):
        return None
    return list(shape)


def export_uop_graph(root: Any, *, source_ref: str,
                     tinygrad_version: str = "UNKNOWN",
                     include_arguments: bool = False,
                     max_nodes: int = 4096) -> dict[str, Any]:
    """Project a controlled UOp root into a hashed, read-only candidate DAG.

    ``src`` is retained as a typed native dependency relation. It is not
    interpreted as a causal edge, and op-to-IR matches remain candidate-only.
    """
    if type(source_ref) is not str or not source_ref.strip():
        raise UOpGraphError("SOURCE_REF_REQUIRED")
    if type(tinygrad_version) is not str or not tinygrad_version:
        raise UOpGraphError("TINYGRAD_VERSION_INVALID")

    ordered: list[Any] = []
    visited: set[int] = set()
    active: set[int] = set()
    cyclic = False

    def visit(node: Any) -> None:
        nonlocal cyclic
        key = id(node)
        if key in active:
            cyclic = True
            return
        if key in visited:
            return
        if len(visited) + len(active) >= max_nodes:
            raise UOpGraphError("UOP_GRAPH_NODE_LIMIT_EXCEEDED")
        sources = getattr(node, "src", None)
        if type(sources) not in (tuple, list):
            raise UOpGraphError("UOP_SOURCE_LIST_INVALID")
        active.add(key)
        for child in sources:
            visit(child)
        active.remove(key)
        visited.add(key)
        ordered.append(node)

    visit(root)
    node_id = {id(node): f"uop:{i}" for i, node in enumerate(ordered)}
    nodes: list[dict[str, Any]] = []
    relations: list[dict[str, Any]] = []
    reversible_args = True
    reversible_dtypes = True
    reversible_tags = True
    reversible_metadata = True
    native_ops_catalogue = _native_ops_catalogue(getattr(root, "op", None))
    for sequence, node in enumerate(ordered):
        op = _name(getattr(node, "op", None))
        src = tuple(getattr(node, "src"))
        arg, arg_reversible = _argument(
            getattr(node, "arg", None), include_arguments=include_arguments)
        reversible_args = reversible_args and arg_reversible
        dtype = _dtype_descriptor(getattr(node, "dtype", None))
        dtype_reversible = _dtype_is_reconstructible(dtype)
        reversible_dtypes = reversible_dtypes and dtype_reversible
        tag, tag_reversible = _argument(getattr(node, "tag", None), include_arguments=True)
        metadata, metadata_reversible = _argument(getattr(node, "metadata", None), include_arguments=True)
        reversible_tags = reversible_tags and tag_reversible
        reversible_metadata = reversible_metadata and metadata_reversible
        primitive = _CANDIDATE_PRIMITIVE.get(op)
        mapping_note = _mapping_note(op, primitive)
        nodes.append({
            "node_id": node_id[id(node)],
            "sequence": sequence,
            "native_op": op,
            "source_count": len(src),
            "candidate_ir_primitive": primitive,
            "mapping_status": ("CANDIDATE_NAME_AND_ROLE_MATCH" if primitive
                               else "UNMAPPED_NATIVE_OPERATION"),
            "mapping_note": mapping_note,
            "dtype": _dtype_name(getattr(node, "dtype", None)),
            "dtype_descriptor": dtype,
            "dtype_reversible": dtype_reversible,
            "shape": _shape(node),
            "arg": arg,
            "arg_reversible": arg_reversible,
            "tag": tag,
            "tag_reversible": tag_reversible,
            "metadata": metadata,
            "metadata_reversible": metadata_reversible,
        })
        for operand_index, child in enumerate(src):
            relations.append({
                "from_node": node_id[id(child)],
                "to_node": node_id[id(node)],
                "relation": "UOP_SOURCE_DEPENDENCY",
                "operand_index": operand_index,
                "causal": False,
            })

    losses = [
        "Original source text, comments, and high-level tensor expression provenance are not carried by UOps.",
        "UOp source edges preserve native dependency structure; operand roles are not upgraded to data/control semantics.",
        "Tinygrad UOps are not the historical Obsidia IR and do not replace its twelve primitives.",
    ]
    if not reversible_args:
        losses.append("Some operation arguments are redacted or not in the portable scalar/enum subset.")
    if cyclic:
        losses.append("A cyclic/backedge graph was observed; direct topological UOp reconstruction is unavailable.")
    body = {
        "schema": SCHEMA,
        "contract_status": "CANDIDATE_NOT_HISTORICAL_CANON",
        "representation": "TINYGRAD_UOP_OPERATION_GRAPH",
        "source_ref": source_ref,
        "tinygrad_version": tinygrad_version,
        "source_object_kind": type(root).__name__,
        "native_ops_catalogue": native_ops_catalogue,
        "ir_alphabet": list(IR_ALPHABET),
        "nodes": nodes,
        "relations": relations,
        "unknowns": [node["native_op"] for node in nodes
                     if node["candidate_ir_primitive"] is None],
        "information_loss": losses,
        "graph_cyclic": cyclic,
        "structural_reverse_available": (not cyclic and reversible_args and reversible_dtypes
                                          and reversible_tags and reversible_metadata),
        "authority": dict(AUTHORITY),
    }
    return {**body, "graph_sha256": _sha(body)}


def verify_uop_graph(graph: Any, *, ops_catalogue: Any = None) -> dict[str, Any]:
    """Validate the candidate contract and graph semantics, then its digest.

    A matching digest proves byte integrity only. It never substitutes for the
    allowlists, consistency rules, topology, or authority checks below.
    """
    if type(graph) is not dict or graph.get("schema") != SCHEMA:
        raise UOpGraphError("UOP_GRAPH_SCHEMA_INVALID")
    required = {"schema", "contract_status", "representation", "source_ref", "tinygrad_version",
                "source_object_kind", "native_ops_catalogue", "ir_alphabet", "nodes", "relations", "unknowns",
                "information_loss", "graph_cyclic", "structural_reverse_available", "authority",
                "graph_sha256"}
    if set(graph) != required:
        raise UOpGraphError("UOP_GRAPH_FIELDS_INVALID")
    for key in ("source_ref", "tinygrad_version", "source_object_kind"):
        if type(graph.get(key)) is not str or not graph[key]:
            raise UOpGraphError(f"UOP_GRAPH_{key.upper()}_INVALID")
    digest = graph.get("graph_sha256")
    body = {key: value for key, value in graph.items() if key != "graph_sha256"}
    if graph.get("contract_status") != "CANDIDATE_NOT_HISTORICAL_CANON":
        raise UOpGraphError("UOP_GRAPH_STATUS_INVALID")
    if graph.get("representation") != "TINYGRAD_UOP_OPERATION_GRAPH":
        raise UOpGraphError("UOP_GRAPH_REPRESENTATION_INVALID")
    if graph.get("ir_alphabet") != list(IR_ALPHABET):
        raise UOpGraphError("IR_ALPHABET_MISMATCH")
    catalogue = graph.get("native_ops_catalogue")
    if (type(catalogue) is not list or not catalogue
            or any(type(name) is not str or not name for name in catalogue)
            or catalogue != sorted(set(catalogue))):
        raise UOpGraphError("UOP_NATIVE_OP_CATALOGUE_INVALID")
    if ops_catalogue is not None:
        supplied = catalog_tinygrad_ops(ops_catalogue, tinygrad_version=graph["tinygrad_version"])
        if [item["native_op"] for item in supplied["operations"]] != catalogue:
            raise UOpGraphError("UOP_NATIVE_OP_CATALOGUE_MISMATCH")
    if graph.get("authority") != AUTHORITY:
        raise UOpGraphError("AUTHORITY_BOUNDARY_INVALID")
    nodes = graph.get("nodes")
    if type(nodes) is not list or not nodes or len(nodes) > 4096:
        raise UOpGraphError("UOP_GRAPH_NODES_INVALID")
    ids = [node.get("node_id") for node in nodes if type(node) is dict]
    if (len(ids) != len(nodes) or any(type(node_id) is not str for node_id in ids)
            or len(set(ids)) != len(ids)):
        raise UOpGraphError("UOP_GRAPH_NODE_IDS_INVALID")
    id_set = set(ids)
    if not all(node_id == f"uop:{index}" for index, node_id in enumerate(ids)):
        raise UOpGraphError("UOP_GRAPH_NODE_ID_SEQUENCE_INVALID")
    for sequence, node in enumerate(nodes):
        node_fields = {"node_id", "sequence", "native_op", "source_count", "candidate_ir_primitive", "mapping_status",
                       "mapping_note", "dtype", "dtype_descriptor", "dtype_reversible", "shape", "arg",
                       "arg_reversible", "tag", "tag_reversible", "metadata", "metadata_reversible"}
        if type(node) is not dict or set(node) != node_fields:
            raise UOpGraphError("UOP_GRAPH_NODE_FIELDS_INVALID")
        if type(node["sequence"]) is not int or node["sequence"] != sequence:
            raise UOpGraphError("UOP_GRAPH_NODE_SEQUENCE_INVALID")
        op = node["native_op"]
        if type(op) is not str or not op:
            raise UOpGraphError("UOP_GRAPH_NATIVE_OP_INVALID")
        if op not in catalogue:
            raise UOpGraphError("UOP_GRAPH_NATIVE_OP_NOT_IN_CATALOGUE")
        if type(node["source_count"]) is not int or node["source_count"] < 0:
            raise UOpGraphError("UOP_GRAPH_SOURCE_COUNT_INVALID")
        expected_primitive = _CANDIDATE_PRIMITIVE.get(op)
        if node["candidate_ir_primitive"] != expected_primitive:
            raise UOpGraphError("UOP_GRAPH_IR_MAPPING_INVALID")
        expected_status = "CANDIDATE_NAME_AND_ROLE_MATCH" if expected_primitive else "UNMAPPED_NATIVE_OPERATION"
        if node["mapping_status"] != expected_status or node["mapping_note"] != _mapping_note(op, expected_primitive):
            raise UOpGraphError("UOP_GRAPH_MAPPING_STATUS_INVALID")
        if (node["dtype"] is not None and type(node["dtype"]) is not str) or type(node["dtype_reversible"]) is not bool:
            raise UOpGraphError("UOP_GRAPH_DTYPE_INVALID")
        descriptor = node["dtype_descriptor"]
        if descriptor is not None and not _dtype_is_reconstructible(descriptor):
            if (type(descriptor) is not dict or set(descriptor) != {"native_type", "reconstructible"}
                    or type(descriptor.get("native_type")) is not str
                    or descriptor.get("reconstructible") is not False):
                raise UOpGraphError("UOP_GRAPH_DTYPE_DESCRIPTOR_INVALID")
        if descriptor is None and node["dtype"] is not None:
            raise UOpGraphError("UOP_GRAPH_DTYPE_DESCRIPTOR_MISSING")
        if descriptor is not None and _dtype_is_reconstructible(descriptor) and node["dtype"] != descriptor["name"]:
            raise UOpGraphError("UOP_GRAPH_DTYPE_NAME_MISMATCH")
        if node["dtype_reversible"] != _dtype_is_reconstructible(descriptor):
            raise UOpGraphError("UOP_GRAPH_DTYPE_REVERSIBILITY_INVALID")
        shape = node["shape"]
        if shape is not None and (type(shape) is not list or any(type(dim) is not int or dim < 0 for dim in shape)):
            raise UOpGraphError("UOP_GRAPH_SHAPE_INVALID")
        for field in ("arg_reversible", "tag_reversible", "metadata_reversible"):
            if type(node[field]) is not bool:
                raise UOpGraphError("UOP_GRAPH_REVERSIBILITY_FLAG_INVALID")
        for field in ("arg", "tag", "metadata"):
            if not _encoded_value_valid(node[field]):
                raise UOpGraphError(f"UOP_GRAPH_{field.upper()}_ENCODING_INVALID")
        if node["arg_reversible"] != (not _is_redacted(node["arg"])):
            raise UOpGraphError("UOP_GRAPH_ARGUMENT_REVERSIBILITY_INVALID")
        if node["tag_reversible"] != (not _is_redacted(node["tag"])):
            raise UOpGraphError("UOP_GRAPH_TAG_REVERSIBILITY_INVALID")
        if node["metadata_reversible"] != (not _is_redacted(node["metadata"])):
            raise UOpGraphError("UOP_GRAPH_METADATA_REVERSIBILITY_INVALID")

    relations = graph.get("relations")
    if type(relations) is not list:
        raise UOpGraphError("UOP_GRAPH_RELATIONS_INVALID")
    operand_indices: dict[str, list[int]] = {node_id: [] for node_id in ids}
    edge_keys: set[tuple[str, str, int]] = set()
    adjacency: dict[str, list[str]] = {node_id: [] for node_id in ids}
    for edge in relations:
        if (type(edge) is not dict or edge.get("relation") != "UOP_SOURCE_DEPENDENCY"
                or set(edge) != {"from_node", "to_node", "relation", "operand_index", "causal"}
                or edge.get("from_node") not in id_set
                or edge.get("to_node") not in id_set
                or type(edge.get("operand_index")) is not int or edge["operand_index"] < 0
                or edge.get("causal") is not False):
            raise UOpGraphError("UOP_GRAPH_RELATION_INVALID")
        key = (edge["to_node"], edge["from_node"], edge["operand_index"])
        if key in edge_keys:
            raise UOpGraphError("UOP_GRAPH_DUPLICATE_RELATION")
        edge_keys.add(key)
        operand_indices[edge["to_node"]].append(edge["operand_index"])
        adjacency[edge["to_node"]].append(edge["from_node"])
    for node_id, indices in operand_indices.items():
        count = nodes[int(node_id.split(":", 1)[1])]["source_count"]
        if sorted(indices) != list(range(count)):
            raise UOpGraphError("UOP_OPERAND_INDICES_INVALID")

    colors: dict[str, int] = {}
    cyclic = False
    def visit(node_id: str) -> None:
        nonlocal cyclic
        color = colors.get(node_id, 0)
        if color == 1:
            cyclic = True
            return
        if color == 2:
            return
        colors[node_id] = 1
        for source_id in adjacency[node_id]:
            visit(source_id)
        colors[node_id] = 2
    for node_id in ids:
        visit(node_id)
    if graph["graph_cyclic"] is not cyclic:
        raise UOpGraphError("UOP_GRAPH_CYCLE_DECLARATION_MISMATCH")
    if not cyclic:
        sequence_by_id = {node_id: index for index, node_id in enumerate(ids)}
        if any(sequence_by_id[e["from_node"]] >= sequence_by_id[e["to_node"]] for e in relations):
            raise UOpGraphError("UOP_GRAPH_TOPOLOGY_INVALID")
    unknowns = [node["native_op"] for node in nodes if node["candidate_ir_primitive"] is None]
    if graph["unknowns"] != unknowns:
        raise UOpGraphError("UOP_GRAPH_UNKNOWNS_MISMATCH")
    if type(graph["information_loss"]) is not list or any(type(item) is not str for item in graph["information_loss"]):
        raise UOpGraphError("UOP_GRAPH_INFORMATION_LOSS_INVALID")
    expected_reverse = (not cyclic and all(node["arg_reversible"] and node["dtype_reversible"]
                                           and node["tag_reversible"] and node["metadata_reversible"]
                                           for node in nodes))
    if type(graph["structural_reverse_available"]) is not bool or graph["structural_reverse_available"] != expected_reverse:
        raise UOpGraphError("UOP_GRAPH_REVERSE_DECLARATION_MISMATCH")
    if type(digest) is not str or _sha(body) != digest:
        raise UOpGraphError("UOP_GRAPH_DIGEST_MISMATCH")
    return {
        "status": "UOP_GRAPH_CANDIDATE_VERIFIED",
        "node_count": len(nodes),
        "relation_count": len(relations),
        "unknown_op_count": len(graph.get("unknowns", [])),
        "causality_claimed": False,
        "execution_performed": False,
        "decision_authority": "KX108_ONLY",
        "execution_authorized": False,
    }


def catalog_tinygrad_ops(ops: Any, *, tinygrad_version: str, group_op: Any = None) -> dict[str, Any]:
    """Expose an installed Tinygrad Ops registry without inventing entries.

    Pass the actual ``tinygrad.uop.ops.Ops`` enum supplied by the caller. This
    function reads members only; it does not instantiate, compile, or execute
    operations.
    """
    if type(tinygrad_version) is not str or not tinygrad_version:
        raise UOpGraphError("TINYGRAD_VERSION_REQUIRED")
    members = getattr(ops, "__members__", None)
    if type(members) is dict:
        names = sorted(name for name, value in members.items()
                       if type(name) is str and getattr(value, "name", None) == name)
    else:
        names = sorted(name for name in dir(ops) if name.isupper()
                       and not name.startswith("_")
                       and getattr(getattr(ops, name), "name", None) == name)
    if not names:
        raise UOpGraphError("TINYGRAD_OPS_CATALOG_EMPTY")
    groups_by_op: dict[str, list[str]] = {name: [] for name in names}
    if group_op is not None:
        for group_name in dir(group_op):
            if group_name.startswith("_"):
                continue
            try:
                group = getattr(group_op, group_name)
            except Exception:
                continue
            if not isinstance(group, (set, frozenset, tuple, list)):
                continue
            for member in group:
                member_name = _name(member)
                if member_name in groups_by_op:
                    groups_by_op[member_name].append(group_name)
    entries = [{
        "native_op": name,
        "candidate_ir_primitive": _CANDIDATE_PRIMITIVE.get(name),
        "mapping_status": ("CANDIDATE_NAME_AND_ROLE_MATCH" if name in _CANDIDATE_PRIMITIVE
                           else "UNMAPPED_NATIVE_OPERATION"),
        "native_families": sorted(groups_by_op[name]),
    } for name in names]
    body = {
        "schema": "OBSIDIA_TINYGRAD_OPS_CATALOG_CANDIDATE_V1",
        "catalog_status": "AVAILABLE_REGISTRY_READ_ONLY",
        "tinygrad_version": tinygrad_version,
        "source": "caller-supplied Tinygrad Ops registry",
        "ir_alphabet": list(IR_ALPHABET),
        "operations": entries,
        "operation_count": len(entries),
        "execution_performed": False,
        "authority": dict(AUTHORITY),
    }
    return {**body, "catalog_sha256": _sha(body)}


def catalog_tinygrad_dtypes(dtype_catalogue: Any, *, tinygrad_version: str) -> dict[str, Any]:
    """Catalog native DType values and declared scalar families by release."""
    if type(tinygrad_version) is not str or not tinygrad_version:
        raise UOpGraphError("TINYGRAD_VERSION_REQUIRED")
    owner = type(dtype_catalogue)
    if not hasattr(owner, "__dict__"):
        raise UOpGraphError("TINYGRAD_DTYPE_CATALOG_INVALID")
    aliases: dict[int, list[str]] = {}
    objects: dict[int, Any] = {}
    for name, value in vars(owner).items():
        if name.startswith("_") or type(value).__name__ != "DType":
            continue
        aliases.setdefault(id(value), []).append(name)
        objects[id(value)] = value
    entries = []
    for identity, value in objects.items():
        descriptor = _dtype_descriptor(value)
        entries.append({"aliases": sorted(aliases[identity]), "descriptor": descriptor,
                        "scalar_type": True})
    entries.sort(key=lambda item: (item["descriptor"]["name"], item["descriptor"]["bitsize"]))
    families: dict[str, list[str]] = {}
    for family in ("all", "ints", "sints", "uints", "floats", "fp8s", "weaks"):
        values = getattr(dtype_catalogue, family, None)
        if isinstance(values, (tuple, list)):
            families[family] = sorted({value.name for value in values if type(value).__name__ == "DType"})
    body = {
        "schema": "OBSIDIA_TINYGRAD_DTYPE_CATALOG_CANDIDATE_V1",
        "catalog_status": "AVAILABLE_REGISTRY_READ_ONLY",
        "tinygrad_version": tinygrad_version,
        "native_type_class": "DType",
        "type_count": len(entries),
        "types": entries,
        "families": families,
        "vector_dtype_class_available": False,
        "vector_representation_observed": "UOp.shape via STACK/MOVEMENT operations",
        "pointer_dtype_class_available": False,
        "execution_performed": False,
        "authority": dict(AUTHORITY),
    }
    return {**body, "catalog_sha256": _sha(body)}


def reverse_uop_graph(graph: Any) -> list[dict[str, Any]]:
    """Recover normalized constructor specs where the exported data is complete.

    This reconstructs an equivalent structural specification, not original
    Python objects, source syntax, or the user's source program.
    """
    verify_uop_graph(graph)
    if graph.get("graph_cyclic"):
        raise UOpGraphError("CYCLIC_UOP_GRAPH_NOT_RECONSTRUCTIBLE")
    if not graph.get("structural_reverse_available"):
        raise UOpGraphError("UOP_ARGUMENTS_INCOMPLETE_FOR_REVERSE")
    nodes = graph["nodes"]
    if any(not node.get("arg_reversible") for node in nodes):
        raise UOpGraphError("UOP_ARGUMENTS_INCOMPLETE_FOR_REVERSE")
    by_id = {node["node_id"]: node for node in nodes}
    sources: dict[str, list[tuple[int, str]]] = {node_id: [] for node_id in by_id}
    for edge in graph["relations"]:
        sources[edge["to_node"]].append((edge["operand_index"], edge["from_node"]))
    result = []
    for node in nodes:
        ordered_sources = sorted(sources[node["node_id"]])
        if [index for index, _ in ordered_sources] != list(range(len(ordered_sources))):
            raise UOpGraphError("UOP_OPERAND_INDICES_INVALID")
        result.append({
            "native_op": node["native_op"],
            "dtype_observed": node["dtype"],
            "dtype_descriptor": node["dtype_descriptor"],
            "shape_observed": node["shape"],
            "arg": node["arg"],
            "tag": node["tag"],
            "metadata": node["metadata"],
            "src": [source_id for _, source_id in ordered_sources],
        })
    return result


def _decode_argument(value: Any, enum_types: dict[str, Any], dtype_catalogue: Any,
                     native_types: dict[str, Any]) -> Any:
    if type(value) is dict:
        if set(value) == {"$dtype"}:
            return _resolve_dtype(value["$dtype"], dtype_catalogue)
        if set(value) == {"$tuple"}:
            return tuple(_decode_argument(item, enum_types, dtype_catalogue, native_types) for item in value["$tuple"])
        if set(value) == {"$list"}:
            return [_decode_argument(item, enum_types, dtype_catalogue, native_types) for item in value["$list"]]
        if set(value) == {"$record"}:
            record = value["$record"]
            if type(record) is not dict or set(record) != {"type", "fields"}:
                raise UOpGraphError("TINYGRAD_RECORD_ARGUMENT_INVALID")
            constructor = native_types.get(record["type"])
            if constructor is None:
                raise UOpGraphError(f"TINYGRAD_RECORD_TYPE_UNAVAILABLE:{record['type']}")
            fields = {key: _decode_argument(item, enum_types, dtype_catalogue, native_types)
                      for key, item in record["fields"].items()}
            try:
                return constructor(**fields)
            except Exception as exc:
                raise UOpGraphError("TINYGRAD_RECORD_CONSTRUCTOR_REJECTED") from exc
        if set(value) == {"$enum"}:
            enum = value["$enum"]
            if type(enum) is not dict or set(enum) != {"type", "member"}:
                raise UOpGraphError("UOP_ENUM_ARGUMENT_INVALID")
            enum_type = enum_types.get(enum["type"])
            if enum_type is None:
                raise UOpGraphError(f"TINYGRAD_ENUM_TYPE_UNAVAILABLE:{enum['type']}")
            try:
                return getattr(enum_type, enum["member"])
            except AttributeError as exc:
                raise UOpGraphError("TINYGRAD_ENUM_MEMBER_UNAVAILABLE") from exc
    return value


def _resolve_dtype(descriptor: Any, dtype_catalogue: Any) -> Any:
    if descriptor is None:
        return None
    if not _dtype_is_reconstructible(descriptor):
        raise UOpGraphError("TINYGRAD_DTYPE_DESCRIPTOR_NOT_RECONSTRUCTIBLE")
    if dtype_catalogue is None:
        raise UOpGraphError("TINYGRAD_DTYPE_CATALOG_REQUIRED")
    owner = type(dtype_catalogue)
    members = vars(owner).items() if hasattr(owner, "__dict__") else ()
    for _, candidate in members:
        if (type(candidate).__name__ == "DType"
                and candidate.name == descriptor["name"]
                and candidate.bitsize == descriptor["bitsize"]
                and candidate.priority == descriptor["priority"]
                and candidate.fmt == descriptor["fmt"]):
            return candidate
    # Also support a caller-provided mapping of exact native dtype objects.
    if type(dtype_catalogue) is dict:
        for candidate in dtype_catalogue.values():
            if (type(candidate).__name__ == "DType"
                    and candidate.name == descriptor["name"]
                    and candidate.bitsize == descriptor["bitsize"]
                    and candidate.priority == descriptor["priority"]
                    and candidate.fmt == descriptor["fmt"]):
                return candidate
    raise UOpGraphError(f"TINYGRAD_DTYPE_UNAVAILABLE:{descriptor['name']}")


def construct_tinygrad_uops(graph: Any, *, ops: Any, uop_type: Any,
                            dtype_catalogue: Any = None,
                            enum_types: dict[str, Any] | None = None,
                            native_types: dict[str, Any] | None = None) -> list[Any]:
    """Build UOp objects from reversible specs without compiling or executing."""
    specs = reverse_uop_graph(graph)
    enum_types = enum_types or {}
    native_types = native_types or {}
    constructed: dict[str, Any] = {}
    output: list[Any] = []
    for index, (node, spec) in enumerate(zip(graph["nodes"], specs)):
        op_name = spec["native_op"]
        try:
            native_op = getattr(ops, op_name)
        except AttributeError as exc:
            raise UOpGraphError(f"TINYGRAD_OP_UNAVAILABLE:{op_name}") from exc
        src = tuple(constructed[source_id] for source_id in spec["src"])
        dtype = _resolve_dtype(spec["dtype_descriptor"], dtype_catalogue)
        decoded_arg = _decode_argument(spec["arg"], enum_types, dtype_catalogue, native_types)
        decoded_tag = _decode_argument(spec["tag"], enum_types, dtype_catalogue, native_types)
        decoded_metadata = _decode_argument(spec["metadata"], enum_types, dtype_catalogue, native_types)
        if decoded_metadata is not None and type(decoded_metadata) is not tuple:
            raise UOpGraphError("TINYGRAD_METADATA_SHAPE_INVALID")
        try:
            rebuilt = uop_type(native_op, dtype=dtype, src=src, arg=decoded_arg,
                               tag=decoded_tag, metadata=decoded_metadata)
        except Exception as exc:
            raise UOpGraphError(f"TINYGRAD_UOP_CONSTRUCTOR_REJECTED:{op_name}") from exc
        observed_dtype = _dtype_name(getattr(rebuilt, "dtype", None))
        if spec["dtype_observed"] is not None and observed_dtype != spec["dtype_observed"]:
            raise UOpGraphError(f"TINYGRAD_RECONSTRUCTED_DTYPE_MISMATCH:{op_name}")
        rebuilt_shape = _shape(rebuilt)
        if spec["shape_observed"] is not None and rebuilt_shape != spec["shape_observed"]:
            raise UOpGraphError(f"TINYGRAD_RECONSTRUCTED_SHAPE_MISMATCH:{op_name}")
        rebuilt_arg, _ = _argument(getattr(rebuilt, "arg", None), include_arguments=True)
        rebuilt_tag, _ = _argument(getattr(rebuilt, "tag", None), include_arguments=True)
        rebuilt_metadata, _ = _argument(getattr(rebuilt, "metadata", None), include_arguments=True)
        if rebuilt_arg != spec["arg"] or rebuilt_tag != spec["tag"] or rebuilt_metadata != spec["metadata"]:
            raise UOpGraphError(f"TINYGRAD_RECONSTRUCTED_PAYLOAD_MISMATCH:{op_name}")
        constructed[node["node_id"]] = rebuilt
        output.append(rebuilt)
    return output


@dataclass(frozen=True)
class KernelLanguageDisposition:
    """Evidence-based disposition; this type is not a Kernel Language signal."""
    status: str
    reason: str
    historical_source_family: str
    signal_emitted: bool = False
    decision_authority: str = "KX108_ONLY"
    allowed_to_decide: bool = False
    execution_authorized: bool = False


def kernel_language_disposition_for_tinygrad() -> KernelLanguageDisposition:
    """Refuse to invent a historical Kernel Language family for Tinygrad."""
    return KernelLanguageDisposition(
        status="BLOCKED_NO_HISTORICAL_SOURCE_FAMILY",
        reason="Tinygrad is absent from the historical SourceFamily inductive; the historical binding defines only UNKNOWN_INPUT_FAMILY refusal for unknown families.",
        historical_source_family="UNKNOWN_INPUT_FAMILY",
    )


__all__ = ["AUTHORITY", "IR_ALPHABET", "KernelLanguageDisposition", "SCHEMA",
           "UOpGraphError", "catalog_tinygrad_dtypes", "catalog_tinygrad_ops", "construct_tinygrad_uops", "export_uop_graph",
           "kernel_language_disposition_for_tinygrad", "reverse_uop_graph",
           "verify_uop_graph"]
