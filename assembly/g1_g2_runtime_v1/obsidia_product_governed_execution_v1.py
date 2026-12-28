"""BUILD07 governed mission execution seam.

This adapter composes existing BUILD06 intake and native governance contracts.
It never creates authority and never performs a client effect. Native execution
remains behind the exact human approval and KX108 gates in the existing driver.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Callable

SCHEMA = "P1_BUILD07_GOVERNED_MISSION_V1"
INVARIANTS = {
    "decision_authority": "KX108_ONLY", "kx108_authority_changed": False,
    "sigma_authority": "CONSULTATIVE_ONLY", "brody_sovereignty": "NONE",
    "obsidure_sovereignty": "NONE", "frontend_authority": "NONE",
    "no_client_real_effect": True, "freeze": "HOLD", "release": "HOLD",
    "voie_b": "HOLD",
}
ALLOWED_OPERATIONS = frozenset({"INSPECT", "PREPARE", "RESUME", "VERIFY"})
FORBIDDEN_OPERATIONS = frozenset({"CLIENT_WRITE", "CLIENT_SEND", "ACTIVATE_MANDATE", "AUTHORIZE", "COMMIT", "PUSH"})


def contract_digest(contract: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(contract, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def validate_mission_contract(contract: Any) -> dict[str, Any]:
    if not isinstance(contract, dict):
        return {"valid": False, "reason": "CONTRACT_NOT_OBJECT"}
    required = {"mission_id", "objective", "scope", "agent", "tools", "skills", "resources", "environment", "source_refs", "effect_policy"}
    missing = sorted(required - contract.keys())
    if missing:
        return {"valid": False, "reason": "REQUIRED_FIELDS_MISSING", "missing": missing}
    if not isinstance(contract["scope"], list) or not isinstance(contract["source_refs"], list):
        return {"valid": False, "reason": "SCOPE_OR_PROVENANCE_MALFORMED"}
    if contract["effect_policy"] != "NO_CLIENT_REAL_EFFECT":
        return {"valid": False, "reason": "EFFECT_POLICY_NOT_FAIL_CLOSED"}
    return {"valid": True, "contract_sha256": contract_digest(contract)}


def evaluate_operation(operation: str, *, contract: dict[str, Any], approval: dict[str, Any] | None = None) -> dict[str, Any]:
    checked = validate_mission_contract(contract)
    if not checked["valid"]:
        return {"status": "REJECTED", "reason": checked["reason"], "effect": False}
    if operation in FORBIDDEN_OPERATIONS or operation not in ALLOWED_OPERATIONS:
        return {"status": "REJECTED", "reason": "OPERATION_NOT_AUTHORIZED_BY_BUILD07", "effect": False, "operation": operation}
    if operation == "RESUME" and not (approval and approval.get("checkpoint_sha256") and approval.get("source_sha256")):
        return {"status": "HOLD", "reason": "CHECKPOINT_AND_SOURCE_PROOFS_REQUIRED", "effect": False}
    return {"status": "PREPARED" if operation == "PREPARE" else "ALLOWED_READ_ONLY", "effect": False,
            "operation": operation, "contract_sha256": checked["contract_sha256"], "invariants": INVARIANTS.copy()}


def invoke_native(name: str, call: Callable[..., Any] | None, *, preconditions: dict[str, bool], kwargs: dict[str, Any] | None = None) -> dict[str, Any]:
    """Call a native entry point only when supplied and its declared native preconditions hold."""
    missing = sorted(key for key, satisfied in preconditions.items() if not satisfied)
    if missing:
        return {"component": name, "classification": "NATIVE_PRECONDITION_HOLD", "invoked": False, "missing_preconditions": missing}
    if call is None:
        return {"component": name, "classification": "DOCUMENTARY_PREPARATION", "invoked": False, "reason": "NO_NATIVE_CALLABLE_SUPPLIED"}
    try:
        result = call(**(kwargs or {}))
        return {"component": name, "classification": "REAL_NATIVE_CALL", "invoked": True, "result": result}
    except Exception as exc:  # refusal/error from native API remains observable and fail-closed
        return {"component": name, "classification": "NATIVE_REFUSAL_OR_ERROR", "invoked": True,
                "error_type": type(exc).__name__, "reason": str(exc)}


def make_checkpoint(*, mission_id: str, source_sha256: str, state: dict[str, Any]) -> dict[str, Any]:
    material = {"schema": "P1_BUILD07_CHECKPOINT_V1", "mission_id": mission_id,
                "source_sha256": source_sha256, "state": state}
    material["checkpoint_sha256"] = contract_digest(material)
    return material


def verify_checkpoint(checkpoint: dict[str, Any], *, expected_source_sha256: str) -> dict[str, Any]:
    material = {k: v for k, v in checkpoint.items() if k != "checkpoint_sha256"}
    ok = (checkpoint.get("schema") == "P1_BUILD07_CHECKPOINT_V1"
          and checkpoint.get("source_sha256") == expected_source_sha256
          and checkpoint.get("checkpoint_sha256") == contract_digest(material))
    return {"valid": ok, "reason": None if ok else "CHECKPOINT_INTEGRITY_OR_SOURCE_MISMATCH"}


def substitute_executor(contract: dict[str, Any], replacement: str, *, reviewed: bool) -> dict[str, Any]:
    if not reviewed or not replacement:
        return {"status": "HOLD", "reason": "SUBSTITUTE_REQUIRES_EXPLICIT_REVIEW"}
    candidate = dict(contract)
    candidate["agent"] = replacement
    return {"status": "SUBSTITUTION_CANDIDATE", "contract": candidate,
            "contract_sha256": contract_digest(candidate), "authority_transferred": False}
