"""Loss-aware adapter to the audited Codex 1/2 common-knowledge envelope.

This module serializes existing Codex 2 law records; it is not a new predicate
engine, IR alphabet, registry, or composition runtime. Unknown source contracts
remain opaque and are never interpreted as executable code.
"""
from __future__ import annotations

from typing import Any


SCHEMA = "IR_COMMON_MATHEMATICAL_KNOWLEDGE_SCHEMA_CANDIDATE_V1"
QUALIFICATION_STATES = {"DECLARED", "CONTRACT_EXTRACTED", "PROFILE_TESTED",
                        "BOUNDED_PROVEN", "UNKNOWN", "REFUSED"}
PRECONDITION_VARIANTS = {"codex1_exact_atom", "codex2_predicate_ast", "opaque_extension"}


def validate_common_envelope(record: Any) -> None:
    if type(record) is not dict or record.get("schema") != SCHEMA or record.get("canonical") is not False:
        raise ValueError("COMMON_ENVELOPE_SCHEMA_OR_CANONICAL_FLAG_INVALID")
    required = {"schema", "canonical", "identity", "source_representation", "target_representation",
                "preconditions", "postconditions", "invariants", "losses", "provenance",
                "qualification", "composition"}
    if set(record) != required:
        raise ValueError("COMMON_ENVELOPE_FIELDS_INVALID")
    identity = record["identity"]
    if (type(identity) is not dict or not identity.get("source_specific_id")
            or not identity.get("source_system") or not identity.get("record_sha256")):
        raise ValueError("COMMON_ENVELOPE_IDENTITY_INVALID")
    for key in ("source_representation", "target_representation"):
        rep = record[key]
        if (type(rep) is not dict or not all(k in rep for k in ("native_id", "family", "type_descriptor", "scope"))
                or not isinstance(rep["native_id"], str) or not isinstance(rep["family"], str)
                or not isinstance(rep["type_descriptor"], dict) or not isinstance(rep["scope"], str)):
            raise ValueError("COMMON_ENVELOPE_REPRESENTATION_INVALID:" + key)
    for key in ("preconditions", "postconditions"):
        rows = record[key]
        if type(rows) is not list:
            raise ValueError("COMMON_ENVELOPE_PREDICATES_INVALID:" + key)
        for row in rows:
            if type(row) is not dict or row.get("variant") not in PRECONDITION_VARIANTS or "value" not in row:
                raise ValueError("COMMON_ENVELOPE_PREDICATE_VARIANT_INVALID")
    for key in ("invariants", "losses"):
        if type(record[key]) is not list:
            raise ValueError("COMMON_ENVELOPE_EVIDENCE_LIST_INVALID:" + key)
    if type(record["provenance"]) is not dict or "origin" not in record["provenance"]:
        raise ValueError("COMMON_ENVELOPE_PROVENANCE_INVALID")
    qualification = record["qualification"]
    if (type(qualification) is not dict or qualification.get("state") not in QUALIFICATION_STATES
            or qualification.get("evidence_digest_is_authenticity") is not False):
        raise ValueError("COMMON_ENVELOPE_QUALIFICATION_INVALID")
    composition = record["composition"]
    if type(composition) is not dict or composition.get("seam") not in {"RESOLVED", "CONTRADICTED", "OPEN"}:
        raise ValueError("COMMON_ENVELOPE_COMPOSITION_INVALID")


def codex2_law_to_common_envelope(law: dict[str, Any], profile: dict[str, Any]) -> dict[str, Any]:
    """Adapt one already selected profile; preserve unknowns and evidence scope."""
    if profile.get("selection_consumed") is not True or profile.get("law") != law.get("identity"):
        raise ValueError("COMMON_ENVELOPE_PROFILE_NOT_BOUND_TO_LAW")
    if law.get("candidate_ir_schema") != "OBSIDIA_IR_TYPED_GRAMMAR_CANDIDATE_V1":
        raise ValueError("COMMON_ENVELOPE_SOURCE_IR_SCHEMA_UNKNOWN")
    identity = law["identity"]
    digest = law["record_sha256"]
    width = law["domain"]["width_bits"]
    source_type = {"family": "integer", "width_bits": width, "signed": True,
                   "native_dtype": law["domain"]["tinygrad_dtype"], "shape": []}
    target_type = {"family": "integer", "width_bits": width, "signed": True,
                   "native_types": ["MLIR i32", "LLVM i32", "WASM i32"]}
    envelope = {
        "schema": SCHEMA,
        "canonical": False,
        "identity": {"source_system": "Codex2", "source_specific_id": identity,
                     "record_sha256": digest, "source_graph_sha256": law["input_uop_graph_sha256"],
                     "candidate_ir_sha256": law["input_candidate_ir_sha256"]},
        "source_representation": {"native_id": law["input_uop_graph_sha256"],
            "family": "Tinygrad UOp graph", "type_descriptor": source_type,
            "scope": "input graph; Tinygrad 0.14.0"},
        "target_representation": {"native_id": profile["wasm_wat_roundtrip"]["source_wasm_sha256"],
            "family": "WASM32 module", "type_descriptor": target_type,
            "scope": profile["selected_route"]},
        "preconditions": [
            {"variant": "codex2_predicate_ast", "value": {"op": "and", "args": [
                {"op": "type_is", "args": ["value", "signed-int32"]},
                {"op": "ge", "args": [{"op": "var", "args": ["value"]}, {"op": "literal", "args": [-100]}]},
                {"op": "le", "args": [{"op": "var", "args": ["value"]}, {"op": "literal", "args": [100]}]}
            ]}},
            {"variant": "opaque_extension", "value": {"contract": "validated candidate graph digest",
                "sha256": law["input_candidate_ir_sha256"], "interpretation": "identity binding only; no predicate evaluation"}}
        ],
        "postconditions": [
            {"variant": "opaque_extension", "value": {"op": "result_expression", "expression": law["result_expression"]}},
            {"variant": "opaque_extension", "value": {"native_contract": "WASM module validated by WABT",
                "meaning": "valid module only; no behavioral execution or cross-runtime equivalence claim"}}
        ],
        "invariants": [{"property": "function type i32 -> i32 preserved", "scope": "MLIR/LLVM/WASM profile",
                         "evidence": "native verifiers and structural inspection", "status": "PROFILE_TESTED"}],
        "losses": [{"information": "original source program and pre-optimization history not recoverable from final WASM",
                     "scope": "optimized identity function", "invertibility_proof": False}],
        "provenance": {"origin": law["origin"], "tinygrad_version": "0.14.0",
                       "native_graph_digest": law["input_uop_graph_sha256"],
                       "candidate_ir_digest": law["input_candidate_ir_sha256"],
                       "target_artifacts": profile.get("artifacts", []),
                       "digest_is_external_authenticity": False},
        "qualification": {"state": "PROFILE_TESTED", "scope": "two-law bounded i32 pipeline",
                          "evidence_digest": profile["wasm_wat_roundtrip"]["source_wasm_sha256"],
                          "evidence_digest_is_authenticity": False,
                          "runtime_execution": False},
        "composition": {"seam": "RESOLVED", "route": profile["selected_route"],
                         "selection_id": profile["selection_id"],
                         "unknown_predicate_policy": "candidate envelope only; native consumers must validate"}
    }
    validate_common_envelope(envelope)
    return envelope
