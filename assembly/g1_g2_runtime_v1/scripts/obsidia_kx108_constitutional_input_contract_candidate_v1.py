"""Standalone non-authorizing KX108 constitutional admissibility contract.

The legacy candidate functions remain shape/integrity-only. The standalone
path reuses native G4Q, C655, C675, C875 and C132 verifiers and returns a
deterministic qualification assessment. It never issues an ACT, authorizes
execution, invokes PRE/KX108, or mutates a sovereign registry.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Any

SCHEMA = "OBSIDIA_KX108_CONSTITUTIONAL_ADMISSIBILITY_CONTEXT_CANDIDATE_V1"
DECISION_AUTHORITY = "KX108_ONLY"
_HEX = re.compile(r"^[0-9a-f]{64}$")
_TOP = {"schema", "transaction_ref", "operation", "mandate", "anchor",
        "resolution", "effective_scope", "trust_policy", "proof_refs", "validity"}
_OPERATION = {"actor_ref", "function_ref", "jurisdiction_ref", "operation_ref", "scope_ref"}
_MANDATE = {"mandate_ref", "registration_receipt_ref", "mandate_sha256",
            "registry_snapshot_sha256", "lifecycle_head_sha256", "qualification_ref"}
_ANCHOR = {"anchor_ref", "proof_ref", "merkle_root", "continuity_ref"}
_RESOLUTION = {"resolution_ref", "resolution_sha256", "input_sha256"}
_EFFECTIVE_SCOPE = {"authority_ref", "jurisdiction_ref", "qualification_state", "rights",
                    "duties", "limits", "operation_refs", "c875_input_sha256"}
_TRUST = {"policy_ref", "policy_version", "policy_sha256", "revocation_snapshot_ref",
          "revocation_snapshot_sha256"}
_VALIDITY = {"not_before_utc", "expires_utc", "time_source_ref"}

STANDALONE_INPUT_SCHEMA = "OBSIDIA_KX108_CONSTITUTIONAL_ADMISSIBILITY_INPUT_V1"
STANDALONE_RESULT_SCHEMA = "OBSIDIA_KX108_CONSTITUTIONAL_ADMISSIBILITY_RESULT_V1"
_STANDALONE_TOP = {"schema", "evaluation_ref", "evaluated_at_utc", "transaction_ref", "operation",
                   "required_constraint_refs", "required_evidence_refs", "native_inputs"}
_STANDALONE_OPERATION = {"transaction_ref", "actor_ref", "function_ref", "jurisdiction_ref",
                         "operation_ref", "scope_ref"}
_STANDALONE_NATIVE = {"g4q_policy", "g4q_policy_predecessors", "g4q_evidence", "c655_database_path", "c655_receipts",
                      "c675_request", "c675_receipt", "c675_public_key_path",
                      "c132_trust_policy", "c132_measurement", "c132_challenge", "c132_bundle",
                      "c132_replay_database_path", "c132_external_checkpoint_evidence",
                      "c675_timestamp_proof"}
_STANDALONE_NATIVE_REQUIRED = _STANDALONE_NATIVE - {
    "c675_timestamp_proof", "g4q_policy_predecessors", "c132_external_checkpoint_evidence"}
_C675_TIMESTAMP_PROOF_FIELDS = {"evidence_ref", "token_path", "subject_path", "subject_sha256",
    "tsa_ca_bundle_path", "tsa_chain_path", "trust_policy_ref", "c675_anchor_ref"}
_NON_DELEGABLE_RIGHTS = frozenset({"EXECUTE", "EXECUTE_WRITE", "AUTHORIZE", "OVERRIDE_KX108",
                                   "CHANGE_OBSIDIA_CONSTITUTION", "CONSTITUTE_INDIVIDUALS"})
_STANDALONE_CANDIDATE_ROOT = __import__("pathlib").Path(__file__).resolve().parents[1] / "candidate_artifacts" / "p1_standalone_admissibility"


def _digest(value: dict[str, Any]) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"),
                     ensure_ascii=False, allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _is_ref(value: Any) -> bool:
    return isinstance(value, str) and len(value.strip()) >= 3 and ":" in value and not any(c.isspace() for c in value)


def _is_hash(value: Any) -> bool:
    return isinstance(value, str) and _HEX.fullmatch(value) is not None


def prepare_constitutional_input_candidate(payload: dict[str, Any]) -> dict[str, Any]:
    """Prepare a closed, hash-linked KX input candidate from native references.

    All values are references or content digests. Assertions such as
    ``recognized=True`` or ``authorized=True`` are rejected by the closed
    schemas. The result is not proof of semantic KX108 consumption.
    """
    if type(payload) is not dict or set(payload) != _TOP or payload.get("schema") != SCHEMA:
        return {"status": "HOLD", "reason": "KX_CONSTITUTIONAL_INPUT_SCHEMA_INVALID",
                "consumed_by_kx108": False, "execution_authorized": False}
    nested = (("operation", _OPERATION), ("mandate", _MANDATE), ("anchor", _ANCHOR),
              ("resolution", _RESOLUTION), ("effective_scope", _EFFECTIVE_SCOPE),
              ("trust_policy", _TRUST), ("validity", _VALIDITY))
    for name, fields in nested:
        value = payload.get(name)
        if type(value) is not dict or set(value) != fields:
            return {"status": "HOLD", "reason": "KX_CONSTITUTIONAL_INPUT_FIELDS_INVALID",
                    "field": name, "consumed_by_kx108": False, "execution_authorized": False}
    if not _is_ref(payload["transaction_ref"]) or not _is_ref(payload["operation"]["actor_ref"]):
        return {"status": "HOLD", "reason": "KX_CONSTITUTIONAL_INPUT_REFERENCE_INVALID",
                "consumed_by_kx108": False, "execution_authorized": False}
    for name in ("function_ref", "jurisdiction_ref", "operation_ref", "scope_ref"):
        if not _is_ref(payload["operation"][name]):
            return {"status": "HOLD", "reason": "KX_CONSTITUTIONAL_INPUT_REFERENCE_INVALID",
                    "field": f"operation.{name}", "consumed_by_kx108": False,
                    "execution_authorized": False}
    for section, keys in (("mandate", ("mandate_ref", "registration_receipt_ref", "qualification_ref")),
                          ("anchor", ("anchor_ref", "proof_ref", "continuity_ref")),
                          ("resolution", ("resolution_ref",)),
                          ("effective_scope", ("authority_ref", "jurisdiction_ref")),
                          ("trust_policy", ("policy_ref", "revocation_snapshot_ref")),
                          ("validity", ("time_source_ref",))):
        for key in keys:
            if not _is_ref(payload[section][key]):
                return {"status": "HOLD", "reason": "KX_CONSTITUTIONAL_INPUT_REFERENCE_INVALID",
                        "field": f"{section}.{key}", "consumed_by_kx108": False,
                        "execution_authorized": False}
    for section, keys in (("mandate", ("mandate_sha256", "registry_snapshot_sha256", "lifecycle_head_sha256")),
                          ("anchor", ("merkle_root",)),
                          ("resolution", ("resolution_sha256", "input_sha256")),
                          ("effective_scope", ("c875_input_sha256",)),
                          ("trust_policy", ("policy_sha256", "revocation_snapshot_sha256"))):
        for key in keys:
            if not _is_hash(payload[section][key]):
                return {"status": "HOLD", "reason": "KX_CONSTITUTIONAL_INPUT_HASH_INVALID",
                        "field": f"{section}.{key}", "consumed_by_kx108": False,
                        "execution_authorized": False}
    scope = payload["effective_scope"]
    if (scope.get("jurisdiction_ref") != payload["operation"]["jurisdiction_ref"]
            or scope.get("qualification_state") not in {
                "UNQUALIFIED", "PROVISIONAL", "RESTRICTED", "QUALIFIED", "EXPIRED", "SUSPENDED", "REVOKED"}
            or any(type(scope.get(k)) is not list or any(not _is_ref(v) for v in scope[k])
                   for k in ("rights", "duties", "limits", "operation_refs"))):
        return {"status": "HOLD", "reason": "KX_CONSTITUTIONAL_EFFECTIVE_SCOPE_INVALID",
                "consumed_by_kx108": False, "execution_authorized": False}
    if payload["operation"]["operation_ref"] not in scope["operation_refs"]:
        return {"status": "HOLD", "reason": "KX_CONSTITUTIONAL_OPERATION_OUTSIDE_SCOPE",
                "consumed_by_kx108": False, "execution_authorized": False}
    refs = payload.get("proof_refs")
    if type(refs) is not list or not refs or any(not _is_ref(item) for item in refs):
        return {"status": "HOLD", "reason": "KX_CONSTITUTIONAL_INPUT_PROOFS_INVALID",
                "consumed_by_kx108": False, "execution_authorized": False}
    validity = payload["validity"]
    try:
        not_before = datetime.fromisoformat(validity["not_before_utc"].replace("Z", "+00:00"))
        expires = datetime.fromisoformat(validity["expires_utc"].replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError):
        return {"status": "HOLD", "reason": "KX_CONSTITUTIONAL_INPUT_VALIDITY_INVALID",
                "consumed_by_kx108": False, "execution_authorized": False}
    if (not not_before.tzinfo or not expires.tzinfo or not_before >= expires
            or not isinstance(payload["trust_policy"]["policy_version"], str)
            or not payload["trust_policy"]["policy_version"].strip()):
        return {"status": "HOLD", "reason": "KX_CONSTITUTIONAL_INPUT_VALIDITY_INVALID",
                "consumed_by_kx108": False, "execution_authorized": False}
    body = json.loads(json.dumps(payload, sort_keys=True, ensure_ascii=False, allow_nan=False))
    result = {"schema": "OBSIDIA_KX108_INPUT_BINDING_CANDIDATE_V1",
              "status": "CANDIDATE_INPUT_STRUCTURALLY_COMPLETE_NOT_CONSUMED",
              "body": body, "body_sha256": _digest(body),
              "semantic_qualification_performed": False,
              "issuer_or_authority_authenticated": False,
              "policy_recognition_verified": False,
              "mandate_resolution_verified": False,
              "anchor_verification_performed": False,
              "consumed_by_kx108": False,
              "authorization": None,
              "decision_authority": DECISION_AUTHORITY,
              "required_native_consumers": ["G4Q", "C655", "C675", "C875", "Sigma/Guard", "KX108"],
              "candidate_only": True}
    result["binding_sha256"] = _digest(result)
    return result


def verify_constitutional_input_candidate(candidate: dict[str, Any]) -> dict[str, Any]:
    """Verify only local canonical integrity; never infer recognition or authority."""
    if (type(candidate) is not dict
            or candidate.get("schema") != "OBSIDIA_KX108_INPUT_BINDING_CANDIDATE_V1"
            or candidate.get("status") != "CANDIDATE_INPUT_STRUCTURALLY_COMPLETE_NOT_CONSUMED"
            or candidate.get("candidate_only") is not True
            or candidate.get("consumed_by_kx108") is not False
            or candidate.get("authorization") is not None):
        return {"status": "HOLD", "reason": "KX_INPUT_BINDING_CANDIDATE_UNSUPPORTED",
                "consumed_by_kx108": False, "execution_authorized": False}
    if candidate.get("body_sha256") != _digest(candidate.get("body")):
        return {"status": "HOLD", "reason": "KX_INPUT_BINDING_BODY_INTEGRITY_FAILURE",
                "consumed_by_kx108": False, "execution_authorized": False}
    unsigned = {key: value for key, value in candidate.items() if key != "binding_sha256"}
    if candidate.get("binding_sha256") != _digest(unsigned):
        return {"status": "HOLD", "reason": "KX_INPUT_BINDING_INTEGRITY_FAILURE",
                "consumed_by_kx108": False, "execution_authorized": False}
    return {"status": "LOCAL_BINDING_INTEGRITY_VERIFIED_NOT_AUTHENTICATED",
            "consumed_by_kx108": False, "execution_authorized": False,
            "semantic_qualification_performed": False,
            "authority": DECISION_AUTHORITY, "candidate_only": True}


def _standalone_hold(code: str, *, dependency: str, reference: str | None = None,
                     digest: str | None = None) -> dict[str, Any]:
    return {"code": code, "dependency": dependency,
            "reference": reference, "sha256": digest}


def _parse_aware_utc(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return None
    return parsed.astimezone(timezone.utc)


def _standalone_ref_list(value: Any, *, allow_empty: bool = True) -> bool:
    return (type(value) is list and (allow_empty or bool(value))
            and all(_is_ref(item) for item in value)
            and len(value) == len(set(value)))


def validate_standalone_input(payload: dict[str, Any]) -> dict[str, Any]:
    """Validate the versioned standalone evaluation request with a closed schema.

    The request carries raw native artifacts and operation identity. It has no
    fields for caller-certified trust, authority, verdict, or execution.
    """
    if type(payload) is not dict or set(payload) != _STANDALONE_TOP:
        return {"status": "HOLD", "reason": "STANDALONE_INPUT_FIELDS_INVALID",
                "unknown_fields": sorted(set(payload) - _STANDALONE_TOP) if type(payload) is dict else [],
                "missing_fields": sorted(_STANDALONE_TOP - set(payload)) if type(payload) is dict else sorted(_STANDALONE_TOP)}
    if payload.get("schema") != STANDALONE_INPUT_SCHEMA:
        return {"status": "HOLD", "reason": "STANDALONE_INPUT_SCHEMA_UNSUPPORTED"}
    if not _is_ref(payload.get("evaluation_ref")):
        return {"status": "HOLD", "reason": "STANDALONE_EVALUATION_REFERENCE_INVALID"}
    as_of = _parse_aware_utc(payload.get("evaluated_at_utc"))
    if as_of is None:
        return {"status": "HOLD", "reason": "STANDALONE_EVALUATION_TIME_INVALID"}
    operation = payload.get("operation")
    if type(operation) is not dict or set(operation) != _STANDALONE_OPERATION:
        return {"status": "HOLD", "reason": "STANDALONE_OPERATION_FIELDS_INVALID"}
    if any(not _is_ref(operation.get(name)) for name in _STANDALONE_OPERATION):
        return {"status": "HOLD", "reason": "STANDALONE_OPERATION_REFERENCE_INVALID"}
    if not _is_ref(payload.get("transaction_ref")):
        return {"status": "HOLD", "reason": "STANDALONE_TRANSACTION_REFERENCE_INVALID"}
    if operation.get("transaction_ref") != payload.get("transaction_ref"):
        return {"status": "HOLD", "reason": "STANDALONE_TRANSACTION_BINDING_MISMATCH"}
    if not _standalone_ref_list(payload.get("required_constraint_refs"), allow_empty=False):
        return {"status": "HOLD", "reason": "STANDALONE_CONSTRAINT_REFERENCES_INVALID"}
    if not _standalone_ref_list(payload.get("required_evidence_refs")):
        return {"status": "HOLD", "reason": "STANDALONE_EVIDENCE_REFERENCES_INVALID"}
    native = payload.get("native_inputs")
    if (type(native) is not dict
            or not _STANDALONE_NATIVE_REQUIRED.issubset(native)
            or set(native) - _STANDALONE_NATIVE):
        return {"status": "HOLD", "reason": "STANDALONE_NATIVE_INPUT_FIELDS_INVALID",
                "missing_fields": sorted(_STANDALONE_NATIVE_REQUIRED - set(native)) if type(native) is dict else sorted(_STANDALONE_NATIVE_REQUIRED),
                "unknown_fields": sorted(set(native) - _STANDALONE_NATIVE) if type(native) is dict else []}
    for field in ("c655_database_path", "c675_public_key_path", "c132_replay_database_path"):
        value = native.get(field)
        if value is not None and (not isinstance(value, str) or not value.strip()):
            return {"status": "HOLD", "reason": "STANDALONE_NATIVE_PATH_INVALID", "field": field}
    for field in ("c655_receipts",):
        if type(native.get(field)) is not list:
            return {"status": "HOLD", "reason": "STANDALONE_NATIVE_LIST_INVALID", "field": field}
    for field in ("g4q_policy", "g4q_evidence", "c675_request", "c675_receipt", "c132_trust_policy",
                  "c132_measurement", "c132_challenge", "c132_bundle", "c132_external_checkpoint_evidence"):
        if native.get(field) is not None and type(native[field]) is not dict:
            return {"status": "HOLD", "reason": "STANDALONE_NATIVE_OBJECT_INVALID", "field": field}
    c132_external = native.get("c132_external_checkpoint_evidence")
    if c132_external is not None:
        required_external_fields = {"request", "local_checkpoint", "receipt", "witness_public_key_path"}
        if (set(c132_external) not in (required_external_fields,
                required_external_fields | {"previous_receipt"})
                or any(type(c132_external.get(k)) is not dict
                       for k in ("request", "local_checkpoint", "receipt"))
                or not isinstance(c132_external.get("witness_public_key_path"), str)
                or not c132_external["witness_public_key_path"].strip()
                or ("previous_receipt" in c132_external
                    and type(c132_external["previous_receipt"]) is not dict)):
            return {"status": "HOLD", "reason": "STANDALONE_C132_EXTERNAL_CHECKPOINT_EVIDENCE_INVALID"}
    predecessors = native.get("g4q_policy_predecessors")
    if predecessors is not None and (type(predecessors) is not list
            or not predecessors or any(type(item) is not dict for item in predecessors)):
        return {"status": "HOLD", "reason": "STANDALONE_POLICY_PREDECESSOR_HISTORY_INVALID"}
    timestamp_proof = native.get("c675_timestamp_proof")
    if timestamp_proof is not None:
        if (type(timestamp_proof) is not dict or set(timestamp_proof) != _C675_TIMESTAMP_PROOF_FIELDS
                or not _is_ref(timestamp_proof.get("evidence_ref"))
                or not _HEX.fullmatch(str(timestamp_proof.get("subject_sha256", "")))
                or any(not isinstance(timestamp_proof.get(k), str) or not timestamp_proof[k].strip()
                    for k in _C675_TIMESTAMP_PROOF_FIELDS - {"evidence_ref", "subject_sha256"})):
            return {"status": "HOLD", "reason": "STANDALONE_C675_TIMESTAMP_PROOF_FIELDS_INVALID"}
        if timestamp_proof["evidence_ref"] not in payload["required_evidence_refs"]:
            return {"status": "HOLD", "reason": "C675_TIMESTAMP_PROOF_NOT_REQUIRED_BY_INPUT_POLICY"}
    return {"status": "STANDALONE_INPUT_VALID", "evaluated_at_utc": as_of.isoformat(),
            "operation_sha256": _digest(operation), "input_sha256": _digest(payload)}


class _PinnedPolicyRegistrarResolver:
    """Read-only registrar lookup requiring native signature and lineage review."""
    def __init__(self, policy: dict[str, Any], policy_sha256: str,
                 predecessor_envelopes: list[dict[str, Any]] | None = None,
                 now: datetime | None = None):
        self._policy = policy
        self._policy_sha256 = policy_sha256
        from scripts.obsidia_p1_genesis_g4q_v1 import verify_constituent_policy_for_consumption
        self._policy_consumption_review = verify_constituent_policy_for_consumption(
            policy=policy, predecessor_envelopes=predecessor_envelopes, now=now)

    def resolve_registrar(self, *, registrar_id: str, public_key_sha256: str,
                          scope: str, jurisdiction_ref: str,
                          reviewed_at_utc: str) -> dict[str, Any]:
        if (self._policy_consumption_review.get("policy_consumption_valid") is not True
                or self._policy_consumption_review.get("policy_sha256") != self._policy_sha256):
            return {"schema": "OBSIDIA_C655_REGISTRAR_POLICY_REVIEW_V1",
                "status": "HOLD_POLICY_SUCCESSION_NOT_VERIFIED",
                "recognized": False, "reason": self._policy_consumption_review.get(
                    "policy_consumption_reason", "POLICY_SUCCESSION_NOT_VERIFIED"),
                "registrar_id": registrar_id, "public_key_sha256": public_key_sha256,
                "scope": scope, "jurisdiction_ref": jurisdiction_ref,
                "policy_consumption_review": self._policy_consumption_review,
                "reviewed_at_utc": reviewed_at_utc, "authorizing": False}
        rows = self._policy.get("registrars")
        row = next((item for item in rows if type(item) is dict
                    and item.get("registrar_id") == registrar_id), None) if type(rows) is list else None
        scopes = row.get("scopes", []) if isinstance(row, dict) else []
        rights = row.get("rights", []) if isinstance(row, dict) else []
        delegable = row.get("delegable_rights", []) if isinstance(row, dict) else []
        delegation_conditions = row.get("delegation_conditions", []) if isinstance(row, dict) else []
        jurisdictions = row.get("jurisdictions", []) if isinstance(row, dict) else []
        duties = row.get("duties", []) if isinstance(row, dict) else []
        limits = row.get("limits", []) if isinstance(row, dict) else []
        registrar_mandate = row.get("mandate") if isinstance(row, dict) else None
        temporal_ok = False
        mandate_review = {"valid": False, "reason": "D4_REGISTRAR_MANDATE_MISSING"}
        try:
            current = datetime.fromisoformat(reviewed_at_utc.replace("Z", "+00:00"))
            start = datetime.fromisoformat(str(row["valid_from_utc"]).replace("Z", "+00:00"))
            raw_end = row.get("expires_utc")
            end = (datetime.fromisoformat(str(raw_end).replace("Z", "+00:00"))
                   if raw_end is not None else None)
            row_kind = row.get("validity_kind") or ("FIXED_TERM" if raw_end is not None else None)
            temporal_ok = bool(current.tzinfo and start.tzinfo
                and (end is None or end.tzinfo)
                and (end is None or start < end)
                and (end is None or current < end)
                and start <= current
                and registrar_mandate.get("validity_kind", "FIXED_TERM") == row_kind)
        except (KeyError, TypeError, ValueError, AttributeError):
            pass
        try:
            from scripts.obsidia_p1_authority_registry_extension_v1 import validate_candidate_mandate
            mandate_review = validate_candidate_mandate(registrar_mandate, now=current)
        except Exception as exc:
            mandate_review = {"valid": False, "reason": "D4_REGISTRAR_MANDATE_REVIEW_ERROR:" + type(exc).__name__}
        # A policy row is a qualification record, not a mere key allowlist.
        # Its signed fields must carry the D4 mandate bounds. The caller only
        # constructs this resolver after verifying the constituent signature.
        required_right = "C655_MANDATE_REGISTRATION_AND_LIFECYCLE"
        required_duties = {"verify_origin_scope_duration_rights_limits_and_delegation"}
        required_limits = {"no_authority_creation", "no_execution_admissibility"}
        row_shape_ok = bool(isinstance(row, dict)
            and isinstance(registrar_mandate, dict)
            and mandate_review.get("valid") is True
            and _HEX.fullmatch(str(row.get("mandate_sha256", "")))
            and row.get("mandate_sha256") == mandate_review.get("mandate_sha256")
            and registrar_mandate.get("holder") == registrar_id
            and registrar_mandate.get("jurisdiction") == jurisdiction_ref
            and registrar_mandate.get("function") == "registrar"
            and registrar_mandate.get("origin_authority_ref") == row.get("origin_authority_ref")
            and registrar_mandate.get("parent_mandate_ref") is None
            and registrar_mandate.get("rights") == rights
            and registrar_mandate.get("duties") == duties
            and registrar_mandate.get("limits") == limits
            and registrar_mandate.get("delegable_rights") == delegable
            and registrar_mandate.get("delegable_functions", []) == row.get("delegable_functions", [])
            and registrar_mandate.get("delegated_relationship_required", False) == row.get("delegated_relationship_required", False)
            and registrar_mandate.get("delegated_relationship_kinds", []) == row.get("delegated_relationship_kinds", [])
            and registrar_mandate.get("delegation_conditions") == delegation_conditions
            and registrar_mandate.get("valid_from_utc") == row.get("valid_from_utc")
            and registrar_mandate.get("expires_utc") == row.get("expires_utc")
            and registrar_mandate.get("validity_kind", "FIXED_TERM") == (row.get("validity_kind") or (
                "FIXED_TERM" if row.get("expires_utc") is not None else None))
            and row.get("origin_authority_ref") == "FOUNDER_AS_INITIAL_CONSTITUENT_UNDER_ARTICLE_31"
            and isinstance(jurisdictions, list) and all(isinstance(v, str) and v for v in jurisdictions)
            and isinstance(duties, list) and bool(duties)
            and isinstance(limits, list) and bool(limits)
            and required_duties.issubset(set(duties))
            and required_limits.issubset(set(limits))
            and isinstance(rights, list) and required_right in rights
            and isinstance(delegable, list) and set(delegable).issubset(set(rights))
            and isinstance(delegation_conditions, list)
            and (not delegable or bool(delegation_conditions))
            and row.get("revocation_status") == "NOT_REVOKED"
            and row.get("revoked_at_utc") is None
            and row.get("policy_sha256") in {None, self._policy_sha256})
        binding_ok = bool(row_shape_ok and temporal_ok
            and row.get("status") == "RECOGNIZED"
            and row.get("public_key_sha256") == public_key_sha256
            and scope in scopes
            and jurisdiction_ref in jurisdictions)
        recognized = binding_ok
        return {"schema": "OBSIDIA_C655_REGISTRAR_POLICY_REVIEW_V1",
                "status": "RECOGNIZED" if recognized else "HOLD_REGISTRAR_NOT_RECOGNIZED",
                "recognized": recognized, "registrar_id": registrar_id,
                "public_key_sha256": public_key_sha256, "scope": scope,
                "jurisdiction_ref": jurisdiction_ref,
                "mandate_sha256": row.get("mandate_sha256") if isinstance(row, dict) else None,
                "d4_qualification_record_valid": binding_ok,
                "d4_mandate_validation": mandate_review,
                "reviewed_at_utc": reviewed_at_utc,
                "policy_sha256": self._policy_sha256, "authorizing": False}


def _classify_c875_blockers(blockers: list[str]) -> str:
    text = " ".join(blockers).upper()
    if any(token in text for token in ("REVOKED", "REVOKATION")):
        return "MANDATE_REVOKED"
    if "EXPIRED" in text or "NOT_YET_VALID" in text:
        return "MANDATE_EXPIRED"
    if any(token in text for token in ("OUTSIDE_MANDATE", "EXCEEDS_PARENT", "JURISDICTION_MISMATCH",
                                        "SCOPE", "RIGHTS_NOT_EFFECTIVE", "OPERATION_OUTSIDE")):
        return "RESTRICTION_APPLIES"
    if any(token in text for token in ("MISMATCH", "DIVERGENT", "DIFFERENT_EXTENSION", "CONTRADICT")):
        return "EVIDENCE_DIVERGENCE"
    if any(token in text for token in ("REQUIRED", "MISSING", "NOT_RECOGNIZED", "NOT_VERIFIED", "UNVERIFIED")):
        return "EVIDENCE_INSUFFICIENT"
    return "CONSTITUTIONAL_CONSTRAINT_UNSATISFIED"


def _policy_c675_signer_ids(policy: dict[str, Any], public_key_path: str | None) -> set[str]:
    """Bind each recognized C675 signer id to its key in the pinned policy."""
    if not isinstance(public_key_path, str) or not public_key_path:
        return set()
    try:
        from pathlib import Path
        from cryptography.hazmat.primitives import serialization
        key = serialization.load_pem_public_key(Path(public_key_path).resolve(strict=True).read_bytes())
        key_der = key.public_bytes(serialization.Encoding.DER,
                                   serialization.PublicFormat.SubjectPublicKeyInfo)
    except Exception:
        return set()
    fingerprint = hashlib.sha256(key_der).hexdigest()
    rows = policy.get("c675_witnesses")
    if not isinstance(rows, list):
        return set()
    return {row["signer_id"] for row in rows if isinstance(row, dict)
        and row.get("status") == "RECOGNIZED"
        and isinstance(row.get("signer_id"), str)
        and row.get("public_key_sha256") == fingerprint}


def _evaluate_constraint_rows(*, rows: Any, expected_refs: list[str], operation: dict[str, Any],
                              record: dict[str, Any]) -> tuple[list[str], list[str], list[str], list[str]]:
    """Evaluate only the closed deterministic predicates admitted by this contract."""
    satisfied: list[str] = []
    unsatisfied: list[str] = []
    restrictions: list[str] = []
    insufficient: list[str] = []
    if type(rows) is not list:
        return [], [], [], ["SIGNED_CONSTRAINT_SEMANTICS_MISSING"]
    if any(type(row) is not dict or set(row) != {"constraint_ref", "predicate", "value"}
           for row in rows):
        return [], [], [], ["SIGNED_CONSTRAINT_ROW_SCHEMA_INVALID"]
    refs = [row["constraint_ref"] for row in rows]
    if any(not _is_ref(ref) for ref in refs) or len(refs) != len(set(refs)) or refs != expected_refs:
        return [], [], [], ["SIGNED_CONSTRAINT_ROWS_DO_NOT_MATCH_REQUIRED_REFERENCES"]
    mandate = record.get("mandate", {})
    rights = set(record.get("effective_rights", mandate.get("rights", [])))
    duties = set(mandate.get("duties", []))
    limits = set(mandate.get("limits", []))
    state = record.get("qualification_state", "UNQUALIFIED")
    for row in rows:
        ref, predicate, value = row["constraint_ref"], row["predicate"], row["value"]
        passed: bool | None
        if predicate == "RIGHT_PRESENT" and isinstance(value, str):
            passed = value in rights
        elif predicate == "DUTY_PRESENT" and isinstance(value, str):
            passed = value in duties
        elif predicate == "LIMIT_PRESENT" and isinstance(value, str):
            passed = value in limits
        elif predicate == "RIGHT_ABSENT" and isinstance(value, str):
            passed = value not in rights
        elif predicate == "OPERATION_IN_SCOPE" and isinstance(value, str):
            passed = value == operation["operation_ref"] and value in rights
        elif predicate == "JURISDICTION_MATCH" and isinstance(value, str):
            passed = value == operation["jurisdiction_ref"] == mandate.get("jurisdiction")
        elif predicate == "QUALIFICATION_STATE_IN" and type(value) is list and value:
            passed = state in value
        elif predicate in {"AUTHORITY_FAMILY_IN", "PRINCIPAL_KIND_IN"} and type(value) is list and value:
            try:
                from scripts.obsidia_founder_genesis_candidate_v1 import AUTHORITY_FAMILIES, PRINCIPAL_KINDS
                field = "authority_family" if predicate == "AUTHORITY_FAMILY_IN" else "principal_kind"
                allowed_values = AUTHORITY_FAMILIES if predicate == "AUTHORITY_FAMILY_IN" else PRINCIPAL_KINDS
                passed = (all(isinstance(item, str) and item in allowed_values for item in value)
                          and mandate.get(field) in value)
            except Exception:
                passed = None
        else:
            passed = None
        if passed is True:
            satisfied.append(ref)
        elif passed is False and predicate in {"RIGHT_ABSENT"}:
            restrictions.append("CONSTRAINT_RESTRICTED:" + ref)
        elif passed is False:
            unsatisfied.append("CONSTRAINT_UNSATISFIED:" + ref)
        else:
            insufficient.append("CONSTRAINT_PREDICATE_UNSUPPORTED_OR_INVALID:" + ref)
    return satisfied, unsatisfied, restrictions, insufficient


def _result_from_reviews(*, payload: dict[str, Any], operation_policy: dict[str, Any],
                         reviews: dict[str, Any], laboratory_only: bool = False) -> dict[str, Any]:
    operation = payload["operation"]
    c875 = reviews.get("c875") if isinstance(reviews.get("c875"), dict) else {}
    causes: list[dict[str, Any]] = []
    satisfied: list[str] = []
    unsatisfied: list[str] = []
    insufficient: list[str] = []
    divergence: list[str] = []
    restrictions: list[str] = []
    dependencies: list[dict[str, Any]] = []
    expected_binding = {
        "resolved_identity": operation["actor_ref"],
        "resolved_function": operation["function_ref"],
        "resolved_jurisdiction": operation["jurisdiction_ref"],
        "resolved_operation": operation["operation_ref"],
    }
    if c875.get("status") != "CANDIDATE_CHAIN_RESOLVED_NOT_ACTIVE":
        blockers = c875.get("blockers", []) if isinstance(c875.get("blockers"), list) else ["C875_REVIEW_MISSING"]
        classification = _classify_c875_blockers([str(x) for x in blockers])
        cause = _standalone_hold("C875_" + classification, dependency="C875",
            reference=c875.get("mandate_id"), digest=c875.get("deterministic_input_sha256"))
        causes.append(cause)
        if classification == "EVIDENCE_DIVERGENCE": divergence.extend(blockers)
        elif classification == "RESTRICTION_APPLIES": restrictions.extend(blockers)
        elif classification == "MANDATE_EXPIRED": unsatisfied.extend(blockers)
        elif classification == "MANDATE_REVOKED": unsatisfied.extend(blockers)
        elif classification == "EVIDENCE_INSUFFICIENT": insufficient.extend(blockers)
        else: unsatisfied.extend(blockers)
    else:
        for field, expected in expected_binding.items():
            if c875.get(field) != expected:
                divergence.append("C875_OPERATION_BINDING_MISMATCH:" + field)
        if divergence:
            causes.extend(_standalone_hold(code, dependency="C875",
                reference=operation.get("operation_ref"), digest=c875.get("deterministic_input_sha256"))
                for code in divergence)
        else:
            op_policy_binding = operation_policy.get("operation_ref") == operation["operation_ref"]
            policy_scope_binding = (operation_policy.get("jurisdiction_ref") == operation["jurisdiction_ref"]
                and operation_policy.get("scope_ref") == operation["scope_ref"])
            if not op_policy_binding or not policy_scope_binding:
                divergence.append("SIGNED_POLICY_OPERATION_BINDING_MISMATCH")
                causes.append(_standalone_hold("SIGNED_POLICY_OPERATION_BINDING_MISMATCH",
                    dependency="G4Q_OPERATION_POLICY", reference=operation_policy.get("policy_ref"),
                    digest=reviews.get("g4q_policy_sha256")))
            else:
                candidate_id = c875.get("mandate_id")
                record = next((r for r in reviews.get("c655_records", [])
                    if isinstance(r, dict) and isinstance(r.get("mandate"), dict)
                    and r["mandate"].get("mandate_id") == candidate_id), None)
                if not isinstance(record, dict):
                    insufficient.append("C655_RESOLVED_MANDATE_RECORD_NOT_AVAILABLE")
                else:
                    from scripts.obsidia_p1_vertical_convergence_v1 import (
                        verify_c875_constraint_projection,
                    )
                    projection_review = verify_c875_constraint_projection(c875)
                    mandate = record["mandate"]
                    expected_projection = {
                        "mandate_id": mandate.get("mandate_id"),
                        "mandate_sha256": record.get("mandate_sha256"),
                        "extension_state_sha256": record.get("extension_state_sha256"),
                        "lifecycle_head_sha256": record.get("lifecycle_head_sha256"),
                        "identity": mandate.get("holder"),
                        "function": mandate.get("function"),
                        "jurisdiction": mandate.get("jurisdiction"),
                        "operation": operation["operation_ref"],
                        "effective_status": record.get("effective_status", mandate.get("status")),
                        "qualification_state": record.get("qualification_state", "UNQUALIFIED"),
                        "qualification_record_sha256": record.get("qualification_record_sha256"),
                        "valid_from_utc": mandate.get("valid_from_utc"),
                        "expires_utc": mandate.get("expires_utc"),
                        "rights": list(record.get("effective_rights", mandate.get("rights", []))),
                        "duties": list(mandate.get("duties", [])),
                        "responsibilities": list(mandate.get("responsibilities", [])),
                        "limits": list(mandate.get("limits", [])),
                        "delegable_rights": list(mandate.get("delegable_rights", [])),
                        "organization_binding": mandate.get("organization_binding"),
                        "organization_relation_review_sha256": (
                            _sha256(c875.get("organization_relation_review"))
                            if isinstance(c875.get("organization_relation_review"), dict) else None
                        ),
                    }
                    if (projection_review.get("status") != "C875_CONSTRAINT_PROJECTION_VERIFIED_CANDIDATE"
                            or c875.get("resolved_constraints") != expected_projection):
                        divergence.append("C875_EFFECTIVE_CONSTRAINTS_DIVERGE_FROM_C655_RECORD")
                        causes.append(_standalone_hold(
                            "C875_EFFECTIVE_CONSTRAINTS_DIVERGE_FROM_C655_RECORD",
                            dependency="C655/C875", reference=candidate_id,
                            digest=c875.get("resolved_constraints_sha256")))
                    else:
                        mandate = record["mandate"]
                    rights = set(record.get("effective_rights", mandate.get("rights", [])))
                    duties = set(mandate.get("duties", []))
                    limits = set(mandate.get("limits", []))
                    required_duties = set(operation_policy.get("required_duty_refs", []))
                    required_limits = set(operation_policy.get("required_limit_refs", []))
                    prohibited_rights = set(operation_policy.get("prohibited_right_refs", [])) | _NON_DELEGABLE_RIGHTS
                    if operation["operation_ref"] not in rights:
                        restrictions.append("OPERATION_OUTSIDE_EFFECTIVE_MANDATE_RIGHTS")
                    missing_duties = sorted(required_duties - duties)
                    missing_limits = sorted(required_limits - limits)
                    if missing_duties: unsatisfied.extend("REQUIRED_DUTY_MISSING:" + x for x in missing_duties)
                    if missing_limits: unsatisfied.extend("REQUIRED_LIMIT_MISSING:" + x for x in missing_limits)
                    forbidden = sorted(rights & prohibited_rights)
                    if forbidden: restrictions.extend("NON_DELEGABLE_RIGHT_PRESENT:" + x for x in forbidden)
                    constraint_satisfied, constraint_unsatisfied, constraint_restrictions, constraint_insufficient = _evaluate_constraint_rows(
                        rows=operation_policy.get("constraints"),
                        expected_refs=payload["required_constraint_refs"], operation=operation,
                        record=record)
                    satisfied.extend(constraint_satisfied)
                    unsatisfied.extend(constraint_unsatisfied)
                    restrictions.extend(constraint_restrictions)
                    insufficient.extend(constraint_insufficient)
    if restrictions:
        causes.extend(_standalone_hold(code, dependency="C655/C875",
            reference=operation.get("operation_ref"), digest=c875.get("deterministic_input_sha256"))
            for code in restrictions)
    if unsatisfied:
        causes.extend(_standalone_hold(code, dependency="SIGNED_OPERATION_POLICY",
            reference=operation.get("operation_ref"), digest=reviews.get("g4q_policy_sha256"))
            for code in unsatisfied)
    for dependency in ("G4Q", "G4Q_EVIDENCE", "C655", "C675", "C675_TIMESTAMP", "C875", "C132"):
        review = reviews.get(dependency.lower())
        status = review.get("status", "NOT_PROVIDED") if isinstance(review, dict) else "NOT_PROVIDED"
        digest = review.get("review_sha256") or review.get("evidence_package_sha256") or review.get("deterministic_input_sha256") if isinstance(review, dict) else None
        dependencies.append({"component": dependency, "status": status,
                             "reference": review.get("reference") if isinstance(review, dict) else None,
                             "sha256": digest})
    c132_required = operation_policy.get("c132_required") is True
    c132 = reviews.get("c132") if isinstance(reviews.get("c132"), dict) else None
    if c132_required and not (isinstance(c132, dict) and c132.get("verified") is True
                              and c132.get("cryptographic_signature_valid") is True
                              and c132.get("issuer_policy_recognized") is True
                              and c132.get("revocation_snapshot_trusted_and_fresh") is True
                              and c132.get("independence_claims_authenticated") is True
                              and c132.get("rollback_resistance_proven") is True
                              and c132.get("authorizing") is False):
        insufficient.append("C132_REQUIRED_ATTESTATION_NOT_VERIFIED")
        causes.append(_standalone_hold("C132_REQUIRED_ATTESTATION_NOT_VERIFIED",
            dependency="C132", reference=operation.get("operation_ref"),
            digest=(c132 or {}).get("challenge_sha256") if isinstance(c132, dict) else None))
    verified_refs: set[str] = set()
    digest_keys = {"evidence_package_sha256", "receipt_sha256", "anchor_sha256",
                   "attestation_sha256", "measurement_sha256"}
    def collect_verified_refs(value: Any) -> None:
        if isinstance(value, dict):
            for key, child in value.items():
                if key in digest_keys and _is_hash(child):
                    verified_refs.add("sha256:" + child)
                elif isinstance(child, (dict, list)):
                    collect_verified_refs(child)
        elif isinstance(value, list):
            for child in value:
                collect_verified_refs(child)
    collect_verified_refs(reviews)
    reviews["verified_evidence_refs"] = sorted(verified_refs)
    for ref in payload["required_evidence_refs"]:
        if ref not in reviews.get("verified_evidence_refs", []):
            insufficient.append("REQUIRED_EVIDENCE_NOT_VERIFIED:" + ref)
            causes.append(_standalone_hold("REQUIRED_EVIDENCE_NOT_VERIFIED",
                dependency="EVIDENCE", reference=ref))
    if divergence:
        status = "EVIDENCE_DIVERGENCE"
    elif restrictions:
        status = "RESTRICTION_APPLIES"
    elif any("REVOKED" in x for x in unsatisfied):
        status = "MANDATE_REVOKED"
    elif any("EXPIRED" in x for x in unsatisfied):
        status = "MANDATE_EXPIRED"
    elif insufficient:
        status = "EVIDENCE_INSUFFICIENT"
    elif unsatisfied:
        status = "CONSTITUTIONAL_CONSTRAINTS_UNSATISFIED"
    elif c875.get("status") != "CANDIDATE_CHAIN_RESOLVED_NOT_ACTIVE":
        status = "HOLD_LOCALIZED"
    else:
        status = "CONSTRAINTS_SATISFIED_NON_AUTHORIZING"
    result = {"schema": STANDALONE_RESULT_SCHEMA,
        "contract_version": 1,
        "status": ("LAB_" + status if laboratory_only else status),
        "evaluation_ref": payload["evaluation_ref"],
        "evaluated_at_utc": payload["evaluated_at_utc"],
        "transaction_ref": payload["transaction_ref"], "operation": dict(operation),
        "constraints": {"satisfied": sorted(set(satisfied)),
            "unsatisfied": sorted(set(unsatisfied)), "insufficient_evidence": sorted(set(insufficient)),
            "divergent": sorted(set(divergence)), "restrictions": sorted(set(restrictions))},
        "causes": causes, "dependencies": dependencies,
        "native_resolution": c875,
        "evidence_refs": sorted(set(payload["required_evidence_refs"])),
        "input_sha256": _digest(payload), "policy_sha256": reviews.get("g4q_policy_sha256"),
        "local_hold": status != "CONSTRAINTS_SATISFIED_NON_AUTHORIZING",
        "laboratory_only": laboratory_only,
        "consumed_by_kx108": False, "authorization": None,
        "act_emitted": False, "execution_authorized": False,
        "writer_invoked": False, "registry_mutated": False,
        "decision_authority": DECISION_AUTHORITY}
    result["evaluation_sha256"] = _digest(result)
    return result


def evaluate_laboratory_resolution(payload: dict[str, Any], *, c875_inputs: dict[str, Any]) -> dict[str, Any]:
    """Exercise the local constraint engine with explicitly synthetic C875 inputs.

    This API can only return LAB_* results; it never feeds the production
    verifier path or the PRE/KX108 decision channel.
    """
    checked = validate_standalone_input(payload)
    if checked.get("status") != "STANDALONE_INPUT_VALID":
        return _standalone_invalid_result(payload, checked.get("reason", "STANDALONE_INPUT_INVALID"))
    if (type(c875_inputs) is not dict
            or not isinstance(c875_inputs.get("g4q_evidence"), dict)
            or c875_inputs["g4q_evidence"].get("laboratory_only") is not True
            or not isinstance(c875_inputs.get("genesis_transition"), dict)
            or c875_inputs["genesis_transition"].get("laboratory_only") is not True
            or not isinstance(c875_inputs.get("origin_authority"), dict)
            or c875_inputs["origin_authority"].get("laboratory_only") is not True
            or not isinstance(c875_inputs.get("c655_registration_receipt_review"), dict)
            or c875_inputs["c655_registration_receipt_review"].get("laboratory_only") is not True
            or not isinstance(c875_inputs.get("c675_anchor_verification"), dict)
            or c875_inputs["c675_anchor_verification"].get("laboratory_only") is not True):
        return _standalone_invalid_result(payload, "LAB_FIXTURE_NOT_EXPLICITLY_NON_SOVEREIGN")
    op = payload["operation"]
    expected = {"identity": op["actor_ref"], "function": op["function_ref"],
                "jurisdiction": op["jurisdiction_ref"], "operation": op["operation_ref"]}
    if any(c875_inputs.get(k) != v for k, v in expected.items()):
        return _standalone_invalid_result(payload, "LAB_OPERATION_BINDING_MISMATCH")
    operation_policy = c875_inputs.get("lab_operation_policy")
    if (type(operation_policy) is not dict or operation_policy.get("laboratory_only") is not True
            or operation_policy.get("operation_ref") != op["operation_ref"]
            or operation_policy.get("jurisdiction_ref") != op["jurisdiction_ref"]
            or operation_policy.get("scope_ref") != op["scope_ref"]
            or operation_policy.get("required_constraint_refs") != payload["required_constraint_refs"]
            or operation_policy.get("required_evidence_refs") != payload["required_evidence_refs"]):
        return _standalone_invalid_result(payload, "LAB_CONSTRAINT_POLICY_NOT_EXPLICITLY_BOUND")
    try:
        from scripts.obsidia_p1_vertical_convergence_v1 import resolve_c875_mandate_chain
        native_inputs = {k: v for k, v in c875_inputs.items() if k != "lab_operation_policy"}
        c875 = resolve_c875_mandate_chain(**native_inputs)
    except Exception as exc:
        c875 = {"schema": "OBSIDIA_C875_MANDATE_RESOLUTION_V1", "status": "HOLD",
                "blockers": ["C875_NATIVE_RESOLVER_ERROR:" + type(exc).__name__],
                "authority_granted": False, "execution_authorized": False}
    reviews = {"c875": c875,
        "c655_records": c875_inputs.get("mandate_records", []),
        "g4q": {"status": "VERIFIED_LAB_ONLY", "authorizing": False},
        "c655": {"status": "VERIFIED_LAB_ONLY", "authorizing": False},
        "c675": {"status": "VERIFIED_LAB_ONLY", "authorizing": False},
        "c132": {"status": "NOT_REQUIRED_BY_LAB_FIXTURE", "verified": False}}
    return _result_from_reviews(payload=payload, operation_policy=operation_policy,
                                reviews=reviews, laboratory_only=True)


def compile_contextual_rule_constraint_rows(rule: dict[str, Any], *, operation_ref: str) -> dict[str, Any]:
    """Compile an existing S9 rule candidate into D9's closed predicate language.

    This compiler is a translation aid, not a policy issuer: it produces only
    candidate rows and never authenticates the rule's origin. Production D9
    still obtains executable rows exclusively from the root-verified G4Q
    operation policy. The compiler is consumed by the isolated D9 lab path.
    """
    if not _is_ref(operation_ref):
        return {"status": "HOLD", "reason": "D9_RULE_OPERATION_REFERENCE_INVALID"}
    try:
        from scripts.obsidia_constitutional_jurisdiction_v1 import prepare_contextual_rule_candidate
        candidate = prepare_contextual_rule_candidate(rule)
    except Exception as exc:
        return {"status": "HOLD", "reason": "D9_RULE_NATIVE_VALIDATOR_ERROR:" + type(exc).__name__}
    if candidate.get("status") != "CANDIDATE_UNQUALIFIED":
        return {"status": "HOLD", "reason": "D9_RULE_CANDIDATE_INVALID",
                "rule_review": candidate}
    rows: list[dict[str, Any]] = []

    def add(family: str, predicate: str, value: Any) -> None:
        rows.append({"constraint_ref": f"rule:{candidate['rule_id']}:{family}:{len(rows):03d}",
                     "predicate": predicate, "value": value})

    # D9 checks the operation against C655's effective rights and C875's
    # resolved jurisdiction; rule terms are requirements, never grants.
    add("operation", "OPERATION_IN_SCOPE", operation_ref)
    add("jurisdiction", "JURISDICTION_MATCH", candidate["jurisdiction_ref"])
    for right in candidate["rights"]:
        add("right", "RIGHT_PRESENT", right)
    for duty in candidate["duties"]:
        add("duty", "DUTY_PRESENT", duty)
    for limit in candidate["limits"]:
        add("limit", "LIMIT_PRESENT", limit)
    allowed_qualification_states = {"UNQUALIFIED", "PROVISIONAL", "RESTRICTED", "QUALIFIED",
                                    "EXPIRED", "SUSPENDED", "REVOKED"}
    for condition in candidate["preconditions"]:
        field = condition["field"]
        native_predicate = None
        allowed_values: Any = None
        if field in {"qualification_state", "qualification.state"}:
            native_predicate, allowed_values = "QUALIFICATION_STATE_IN", allowed_qualification_states
        elif field in {"authority_family", "mandate.authority_family"}:
            from scripts.obsidia_founder_genesis_candidate_v1 import AUTHORITY_FAMILIES
            native_predicate, allowed_values = "AUTHORITY_FAMILY_IN", AUTHORITY_FAMILIES
        elif field in {"principal_kind", "mandate.principal_kind"}:
            from scripts.obsidia_founder_genesis_candidate_v1 import PRINCIPAL_KINDS
            native_predicate, allowed_values = "PRINCIPAL_KIND_IN", PRINCIPAL_KINDS
        if native_predicate is None:
            continue
        if condition["op"] == "EQ" and isinstance(condition.get("value"), str):
            values = [condition["value"]]
        elif condition["op"] == "IN" and type(condition.get("value")) is list:
            values = condition["value"]
        else:
            return {"status": "HOLD", "reason": "D9_NATIVE_MANDATE_PREDICATE_NOT_DETERMINISTIC"}
        if not values or any(not isinstance(value, str) or value not in allowed_values for value in values):
            return {"status": "HOLD", "reason": "D9_NATIVE_MANDATE_PREDICATE_VALUE_INVALID"}
        add(native_predicate.lower(), native_predicate, sorted(set(values)))
    return {"status": "D9_RULE_CONSTRAINTS_COMPILED_CANDIDATE",
            "rule_id": candidate["rule_id"], "rule_version": candidate["version"],
            "rule_contract_sha256": candidate["contract_sha256"],
            "constraint_refs": [row["constraint_ref"] for row in rows],
            "constraints": rows, "candidate_only": True,
            "policy_authenticated": False, "sovereign_authority": False,
            "execution_authorized": False}


def _contextual_rule_hold_result(payload: Any, reason: str, *, rule_review: dict[str, Any] | None = None) -> dict[str, Any]:
    operation = payload.get("operation") if isinstance(payload, dict) else None
    result = {"schema": STANDALONE_RESULT_SCHEMA, "contract_version": 1,
        "status": "LAB_HOLD_LOCALIZED", "evaluation_ref": payload.get("evaluation_ref") if isinstance(payload, dict) else None,
        "evaluated_at_utc": payload.get("evaluated_at_utc") if isinstance(payload, dict) else None,
        "transaction_ref": payload.get("transaction_ref") if isinstance(payload, dict) else None,
        "operation": operation, "causes": [_standalone_hold(reason, dependency="D9_CONTEXTUAL_RULE")],
        "constraints": {"satisfied": [], "unsatisfied": [], "insufficient_evidence": [reason],
            "divergent": [], "restrictions": []}, "contextual_rule_review": rule_review,
        "local_hold": True, "laboratory_only": True, "consumed_by_kx108": False,
        "authorization": None, "act_emitted": False, "execution_authorized": False,
        "writer_invoked": False, "registry_mutated": False,
        "decision_authority": DECISION_AUTHORITY}
    result["evaluation_sha256"] = _digest(result)
    return result


def evaluate_contextual_rule_laboratory(payload: dict[str, Any], *, rule: dict[str, Any],
                                        rule_context: dict[str, Any],
                                        c875_inputs: dict[str, Any],
                                        lifecycle_events: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Run the native S9 rule consumer and D9/C655/C675/C875 as one lab path.

    This API accepts no production trust assertions. Synthetic authority
    material must satisfy ``evaluate_laboratory_resolution``'s explicit lab
    confinement, and the result remains ineligible for Sigma/PRE production
    bindings and never invokes KX108.
    """
    checked = validate_standalone_input(payload)
    if checked.get("status") != "STANDALONE_INPUT_VALID":
        return _standalone_invalid_result(payload, checked.get("reason", "STANDALONE_INPUT_INVALID"))
    try:
        from scripts.obsidia_constitutional_jurisdiction_v1 import (
            consume_contextual_rule_candidate, prepare_contextual_rule_candidate,
        )
        candidate = prepare_contextual_rule_candidate(rule)
        if candidate.get("status") != "CANDIDATE_UNQUALIFIED":
            return _contextual_rule_hold_result(payload, "D9_CONTEXTUAL_RULE_CANDIDATE_INVALID",
                                                rule_review=candidate)
        supplied_origin = c875_inputs.get("origin_authority") if type(c875_inputs) is dict else None
        if (type(supplied_origin) is not dict or supplied_origin.get("laboratory_only") is not True
                or supplied_origin.get("authority_ref") != candidate.get("origin_authority_ref")):
            return _contextual_rule_hold_result(payload, "D9_CONTEXTUAL_RULE_ORIGIN_NOT_BOUND_TO_C875_LAB",
                rule_review={"status": "HOLD", "rule_contract_sha256": candidate["contract_sha256"]})
        operation = payload["operation"]
        if (candidate["jurisdiction_ref"] != operation["jurisdiction_ref"]
                or candidate["applicable_scope"] != operation["scope_ref"]):
            return _contextual_rule_hold_result(payload, "D9_CONTEXTUAL_RULE_OPERATION_SCOPE_MISMATCH",
                rule_review={"status": "HOLD", "rule_contract_sha256": candidate["contract_sha256"]})
        if type(rule_context) is not dict:
            return _contextual_rule_hold_result(payload, "D9_CONTEXTUAL_RULE_CONTEXT_INVALID")
        context_binding = {"actor_ref": operation["actor_ref"],
            "function_ref": operation["function_ref"],
            "jurisdiction_ref": operation["jurisdiction_ref"],
            "scope_ref": operation["scope_ref"],
            "operation_ref": operation["operation_ref"],
            "transaction_ref": operation["transaction_ref"]}
        if any(key in rule_context and rule_context[key] != value
               for key, value in context_binding.items()):
            return _contextual_rule_hold_result(payload, "D9_CONTEXTUAL_RULE_CONTEXT_BINDING_MISMATCH")
        bound_rule_context = {**rule_context, **context_binding}
        rule_review = consume_contextual_rule_candidate(rule=candidate, context=bound_rule_context,
            mode="laboratory", lifecycle_events=lifecycle_events)
        if rule_review.get("status") != "LAB_MATCH_NON_SOVEREIGN":
            return _contextual_rule_hold_result(payload,
                "D9_CONTEXTUAL_RULE_" + str(rule_review.get("reason", rule_review.get("status", "HOLD"))),
                rule_review=rule_review)
        compiled = compile_contextual_rule_constraint_rows(candidate,
            operation_ref=operation["operation_ref"])
        if compiled.get("status") != "D9_RULE_CONSTRAINTS_COMPILED_CANDIDATE":
            return _contextual_rule_hold_result(payload, compiled.get("reason", "D9_RULE_COMPILE_HOLD"),
                                                rule_review=rule_review)
    except Exception as exc:
        return _contextual_rule_hold_result(payload,
            "D9_CONTEXTUAL_RULE_NATIVE_REVIEW_ERROR:" + type(exc).__name__)

    lab_payload = json.loads(json.dumps(payload, ensure_ascii=False))
    lab_payload["required_constraint_refs"] = compiled["constraint_refs"]
    native_inputs = dict(c875_inputs) if type(c875_inputs) is dict else {}
    native_inputs["lab_operation_policy"] = {
        "laboratory_only": True,
        "operation_ref": operation["operation_ref"],
        "jurisdiction_ref": operation["jurisdiction_ref"],
        "scope_ref": operation["scope_ref"],
        "required_constraint_refs": compiled["constraint_refs"],
        "required_evidence_refs": lab_payload["required_evidence_refs"],
        "constraints": compiled["constraints"],
        "required_duty_refs": [], "required_limit_refs": [], "prohibited_right_refs": [],
        "c132_required": False,
    }
    result = evaluate_laboratory_resolution(lab_payload, c875_inputs=native_inputs)
    result["contextual_rule_review"] = {"status": rule_review["status"],
        "rule_id": candidate["rule_id"], "rule_version": candidate["version"],
        "rule_contract_sha256": candidate["contract_sha256"],
        "rule_evaluation_trace": rule_review.get("evaluation_trace"),
        "constraint_compilation_sha256": _digest(compiled),
        "policy_authenticated": False, "candidate_only": True}
    result["evaluation_sha256"] = _digest({k: v for k, v in result.items() if k != "evaluation_sha256"})
    return result


def _standalone_invalid_result(payload: Any, reason: str) -> dict[str, Any]:
    result = {"schema": STANDALONE_RESULT_SCHEMA, "contract_version": 1,
        "status": "HOLD_LOCALIZED", "reason": reason,
        "evaluation_ref": payload.get("evaluation_ref") if isinstance(payload, dict) else None,
        "causes": [_standalone_hold(reason, dependency="INPUT")],
        "constraints": {"satisfied": [], "unsatisfied": [], "insufficient_evidence": [reason],
                        "divergent": [], "restrictions": []},
        "local_hold": True, "laboratory_only": False,
        "consumed_by_kx108": False, "authorization": None,
        "act_emitted": False, "execution_authorized": False,
        "writer_invoked": False, "registry_mutated": False,
        "decision_authority": DECISION_AUTHORITY}
    result["evaluation_sha256"] = _digest(result)
    return result


def evaluate_constitutional_admissibility(payload: dict[str, Any]) -> dict[str, Any]:
    """Verify native production evidence and return a non-authorizing assessment.

    The policy, C655 rows, signatures, C675 proof and C132 attestation are
    re-read/reverified here. Caller-supplied recognition or status fields are
    not accepted. Missing native trust adapters remain localized HOLDs.
    """
    checked = validate_standalone_input(payload)
    if checked.get("status") != "STANDALONE_INPUT_VALID":
        return _standalone_invalid_result(payload, checked.get("reason", "STANDALONE_INPUT_INVALID"))
    native = payload["native_inputs"]
    operation = payload["operation"]
    as_of = _parse_aware_utc(payload["evaluated_at_utc"])
    reviews: dict[str, Any] = {}
    operation_policy: dict[str, Any] = {}
    try:
        from scripts.obsidia_p1_genesis_g4q_v1 import verify_constituent_policy_for_consumption
        policy_review = verify_constituent_policy_for_consumption(
            policy=native.get("g4q_policy"),
            predecessor_envelopes=native.get("g4q_policy_predecessors"), now=as_of)
    except Exception as exc:
        policy_review = {"status": "HOLD", "reason": "G4Q_NATIVE_POLICY_VERIFIER_ERROR:" + type(exc).__name__,
                         "cryptographic_signature_valid": False, "root_recognized": False}
    raw_policy = native.get("g4q_policy") if isinstance(native.get("g4q_policy"), dict) else {}
    policy = raw_policy.get("policy", raw_policy) if isinstance(raw_policy, dict) else {}
    policy_ok = bool(policy_review.get("cryptographic_signature_valid") is True
        and policy_review.get("root_recognized") is True
        and policy_review.get("policy_consumption_valid") is True
        and policy.get("status") == "CONSTITUENTLY_RECOGNIZED"
        and policy.get("sovereign_activation") is False)
    reviews["g4q"] = {**policy_review, "status": "PINNED_POLICY_VERIFIED" if policy_ok else "HOLD",
        "authorizing": False, "reference": policy.get("policy_id")}
    reviews["g4q_policy_sha256"] = policy_review.get("policy_sha256")
    evidence = native.get("g4q_evidence")
    if isinstance(evidence, dict):
        try:
            from scripts.obsidia_p1_genesis_g4q_v1 import verify_g4q_evidence_candidate
            binding = evidence.get("founder_key_binding", {})
            nonce = binding.get("challenge_nonce") if isinstance(binding, dict) else None
            g4q_evidence_review = verify_g4q_evidence_candidate(
                evidence, expected_nonce=nonce, policy=policy,
                policy_predecessor_envelopes=native.get("g4q_policy_predecessors"),
                trusted_constituent_root_sha256=policy_review.get("root_sha256"),
                now=as_of, replay_store=None)
        except Exception as exc:
            g4q_evidence_review = {"status": "HOLD", "reason": "G4Q_NATIVE_EVIDENCE_REVIEW_ERROR:" + type(exc).__name__,
                "cryptographic_validity": False, "issuer_policy_recognized": False,
                "identity_key_bound": False, "revocation_current": False, "authorizing": False}
    else:
        g4q_evidence_review = {"status": "HOLD_G4Q_EVIDENCE_MISSING", "cryptographic_validity": False,
            "issuer_policy_recognized": False, "identity_key_bound": False,
            "revocation_current": False, "authorizing": False}
    reviews["g4q_evidence"] = g4q_evidence_review
    operation_rows = policy.get("operation_constraints") if policy_ok else None
    if type(operation_rows) is list:
        operation_policy = next((row for row in operation_rows if isinstance(row, dict)
            and row.get("operation_ref") == operation["operation_ref"]
            and row.get("jurisdiction_ref") == operation["jurisdiction_ref"]
            and row.get("scope_ref") == operation["scope_ref"]), {})
    if not operation_policy:
        operation_policy = {"operation_ref": None, "jurisdiction_ref": None, "scope_ref": None,
                            "required_duty_refs": [], "required_limit_refs": [],
                            "prohibited_right_refs": [], "c132_required": True}
        reviews["g4q"]["reason"] = "SIGNED_OPERATION_CONSTRAINT_POLICY_MISSING_OR_MISMATCHED"
    if (operation_policy.get("required_constraint_refs") != payload["required_constraint_refs"]
            or operation_policy.get("required_evidence_refs") != payload["required_evidence_refs"]):
        reviews["g4q"]["reason"] = "CALLER_CONSTRAINT_LIST_DIFFERS_FROM_SIGNED_POLICY"
        operation_policy = {**operation_policy, "operation_ref": None}
    c655_records: list[dict[str, Any]] = []
    db_path = native.get("c655_database_path")
    if isinstance(db_path, str) and db_path:
        try:
            from scripts.obsidia_p1_authority_registry_extension_v1 import (
                list_candidate_mandates, read_candidate_mandate, verify_c655_mandate_registration_receipt,
            )
            listed = list_candidate_mandates(db_path)
            if listed.get("status") == "CANDIDATES_READ_UNANCHORED":
                c655_records = [read_candidate_mandate(db_path, item.get("mandate_id"), now=as_of)
                                for item in listed.get("mandates", [])]
            receipts = native.get("c655_receipts", [])
            registrar_resolver = (_PinnedPolicyRegistrarResolver(policy,
                str(policy_review.get("policy_sha256")),
                predecessor_envelopes=native.get("g4q_policy_predecessors"), now=as_of)
                if policy_ok else None)
            receipt_reviews = []
            for item in receipts:
                if type(item) is not dict or set(item) != {"mandate", "receipt", "registry_id", "public_key_path"}:
                    receipt_reviews.append({"status": "HOLD", "blockers": ["C655_RECEIPT_INPUT_SCHEMA_INVALID"],
                        "authorizing": False})
                else:
                    receipt_reviews.append(verify_c655_mandate_registration_receipt(
                        item["receipt"], item["mandate"], expected_registry_id=item["registry_id"],
                        signer_public_key_path=item["public_key_path"],
                        registrar_policy_resolver=registrar_resolver,
                        jurisdiction_ref=item["mandate"].get("jurisdiction"), now=as_of))
            reviews["c655"] = {"status": "VERIFIED" if receipt_reviews and all(
                    r.get("status") == "VERIFIED_RECOGNIZED_NON_AUTHORIZING" for r in receipt_reviews)
                    else "HOLD", "receipts": receipt_reviews,
                "records_status": listed.get("status"), "authorizing": False,
                "reference": str(db_path)}
        except Exception as exc:
            reviews["c655"] = {"status": "HOLD", "reason": "C655_NATIVE_REVIEW_ERROR:" + type(exc).__name__,
                "authorizing": False, "reference": str(db_path)}
    else:
        reviews["c655"] = {"status": "HOLD", "reason": "C655_DATABASE_NOT_CONFIGURED", "authorizing": False}
    reviews["c655_records"] = c655_records
    recognized_signers = (_policy_c675_signer_ids(policy, native.get("c675_public_key_path"))
                          if policy_ok else set())
    if native.get("c675_request") and native.get("c675_receipt") and native.get("c675_public_key_path"):
        try:
            from scripts.obsidia_p1_authority_registry_extension_v1 import verify_c675_mandate_anchor
            c675_review = verify_c675_mandate_anchor(native["c675_request"], native["c675_receipt"],
                signer_public_key_path=native["c675_public_key_path"],
                recognized_signer_ids=recognized_signers, now=as_of,
                c132_external_checkpoint_evidence=native.get("c132_external_checkpoint_evidence"))
        except Exception as exc:
            c675_review = {"status": "HOLD", "reason": "C675_NATIVE_REVIEW_ERROR:" + type(exc).__name__,
                           "authorizing": False}
    else:
        c675_review = {"status": "HOLD", "reason": "C675_SIGNED_ANCHOR_INPUT_MISSING", "authorizing": False}
    reviews["c675"] = c675_review
    timestamp_proof = native.get("c675_timestamp_proof")
    if timestamp_proof is not None:
        if not isinstance(native.get("c675_request"), dict):
            timestamp_review = {"status": "HOLD", "reason": "C675_REQUEST_REQUIRED_FOR_TIMESTAMP_BINDING",
                "proof_admitted": False, "execution_authorized": False}
        else:
            try:
                from scripts.obsidia_p1_authority_registry_extension_v1 import (
                    verify_rfc3161_c675_seal_candidate,
                )
                candidate_mandate_ids = [record.get("mandate", {}).get("mandate_id")
                    for record in c655_records if isinstance(record, dict)
                    and isinstance(record.get("mandate"), dict)
                    and isinstance(record["mandate"].get("mandate_id"), str)]
                timestamp_review = verify_rfc3161_c675_seal_candidate(
                    token_path=timestamp_proof["token_path"],
                    subject_path=timestamp_proof["subject_path"],
                    subject_sha256=timestamp_proof["subject_sha256"],
                    tsa_ca_bundle_path=timestamp_proof["tsa_ca_bundle_path"],
                    tsa_chain_path=timestamp_proof["tsa_chain_path"],
                    trust_policy_ref=timestamp_proof["trust_policy_ref"],
                    c675_request=native["c675_request"],
                    c675_anchor_ref=timestamp_proof["c675_anchor_ref"],
                    c655_db_path=native.get("c655_database_path"),
                    mandate_ids=candidate_mandate_ids if native.get("c655_database_path") else None)
                timestamp_review["evidence_ref"] = timestamp_proof["evidence_ref"]
                timestamp_review["required_by_input_policy"] = True
            except Exception as exc:
                timestamp_review = {"status": "HOLD", "reason": "C675_TIMESTAMP_NATIVE_REVIEW_ERROR:" + type(exc).__name__,
                    "proof_admitted": False, "evidence_ref": timestamp_proof["evidence_ref"],
                    "required_by_input_policy": True, "execution_authorized": False}
    else:
        timestamp_review = {"status": "NOT_PROVIDED", "proof_admitted": False,
            "required_by_input_policy": False, "execution_authorized": False}
    reviews["c675_timestamp"] = timestamp_review
    c875_inputs = {"mandate_records": c655_records, "c675_request": native.get("c675_request"),
        "c675_anchor_verification": c675_review, "c655_registration_receipt_review": None,
        "c675_receipt": native.get("c675_receipt"),
        "c132_external_checkpoint_evidence": native.get("c132_external_checkpoint_evidence"),
        "require_c132_external_checkpoint": operation_policy.get("c132_required") is True,
        "g4q_evidence": {"issuer_policy_recognized": g4q_evidence_review.get("issuer_policy_recognized") is True,
                         "identity_key_bound": g4q_evidence_review.get("identity_key_bound") is True,
                         "revocation_current": g4q_evidence_review.get("revocation_current") is True,
                         "authorizing": False},
        "genesis_transition": {"declaration_ref": {"constituent_signature_verification":
            {"cryptographic_signature_valid": bool(g4q_evidence_review.get("cryptographic_components", {}).get(
                "genesis_historical_reference", {}).get("verified") is True)}}, "authorizing": False},
        "origin_authority": {"status": "HOLD_ORIGIN_AUTHORITY_NOT_RESOLVED", "verified": False,
                             "authorizing": False},
        "identity": operation["actor_ref"], "function": operation["function_ref"],
        "jurisdiction": operation["jurisdiction_ref"], "operation": operation["operation_ref"],
        "now": as_of}
    receipts = reviews.get("c655", {}).get("receipts", [])
    matched_receipt = next((r for r in receipts if r.get("status") == "VERIFIED_RECOGNIZED_NON_AUTHORIZING"
        and r.get("mandate_sha256") in {m.get("mandate_sha256") for m in c655_records}), None)
    c875_inputs["c655_registration_receipt_review"] = matched_receipt
    try:
        from scripts.obsidia_p1_vertical_convergence_v1 import resolve_c875_mandate_chain
        c875 = resolve_c875_mandate_chain(**c875_inputs)
    except Exception as exc:
        c875 = {"schema": "OBSIDIA_C875_MANDATE_RESOLUTION_V1", "status": "HOLD",
                "blockers": ["C875_NATIVE_RESOLVER_ERROR:" + type(exc).__name__],
                "authority_granted": False, "execution_authorized": False}
    reviews["c875"] = c875
    c132_required = operation_policy.get("c132_required") is True
    if c132_required:
        if all(isinstance(native.get(k), dict) for k in ("c132_measurement", "c132_challenge", "c132_bundle")):
            replay_path = native.get("c132_replay_database_path")
            if not isinstance(replay_path, str) or not replay_path:
                c132_review = {"status": "HOLD_C132_CANDIDATE_REPLAY_STORE_REQUIRED", "verified": False,
                               "authorizing": False}
            else:
                try:
                    from scripts.obsidia_sigma_rule_measurements_v1 import (
                        CandidateSQLiteNonceStore, verify_c132_measurement_attestation,
                    )
                    candidate_root = __import__("pathlib").Path(__file__).resolve().parents[1] / "candidate_artifacts" / "p1_standalone_admissibility"
                    store = CandidateSQLiteNonceStore(replay_path, allowed_root=candidate_root)
                    c132_review = verify_c132_measurement_attestation(
                        native["c132_measurement"], challenge=native["c132_challenge"],
                        bundle=native["c132_bundle"], now=as_of, replay_store=store,
                        trust_policy=native.get("c132_trust_policy"))
                except Exception as exc:
                    c132_review = {"status": "HOLD_C132_NATIVE_REVIEW_ERROR:" + type(exc).__name__,
                                   "verified": False, "authorizing": False}
        else:
            c132_review = {"status": "HOLD_C132_REQUIRED_ATTESTATION_MISSING", "verified": False,
                           "authorizing": False}
    else:
        c132_review = {"status": "NOT_REQUIRED_BY_VERIFIED_OPERATION_POLICY", "verified": False,
                       "authorizing": False}
    reviews["c132"] = c132_review
    reviews["verified_evidence_refs"] = []
    if operation_policy.get("operation_ref") is None:
        # A caller cannot shrink the signed policy's requirements by changing its JSON list.
        c875 = {**c875, "status": "HOLD", "blockers": list(c875.get("blockers", []))
            + ["SIGNED_POLICY_OPERATION_CONSTRAINTS_NOT_BOUND"], "authority_granted": False,
            "execution_authorized": False, "authorizing": False}
        reviews["c875"] = c875
    return _result_from_reviews(payload=payload, operation_policy=operation_policy,
                                reviews=reviews, laboratory_only=False)


def build_sigma_tooling_build_binding(result: dict[str, Any]) -> dict[str, Any]:
    """Prepare a referential Sigma mapping; native Sigma must revalidate it."""
    verified = verify_standalone_result(result)
    if verified.get("status") != "RESULT_INTEGRITY_VERIFIED_NON_AUTHORIZING":
        return {"status": "HOLD", "reason": verified.get("reason", "RESULT_INVALID"),
                "votes_added": False, "execution_authorized": False}
    if result.get("laboratory_only") is True or str(result.get("status", "")).startswith("LAB_"):
        return {"status": "HOLD", "reason": "LAB_RESULT_CANNOT_ENTER_SIGMA_PRODUCTION_BINDING",
                "votes_added": False, "rule_measurements_added": False,
                "tooling_build_state_mutated": False, "execution_authorized": False}
    status = result.get("status", "HOLD")
    held = not status.endswith("CONSTRAINTS_SATISFIED_NON_AUTHORIZING")
    blockers = [str(c.get("code")) for c in result.get("causes", []) if isinstance(c, dict)]
    binding = {"schema": "OBSIDIA_KX108_STANDALONE_SIGMA_BINDING_V1",
        "status": "REFERENTIAL_ONLY_REQUIRES_NATIVE_REVALIDATION", "evaluation_ref": result.get("evaluation_ref"),
        "evaluation_sha256": result["evaluation_sha256"], "operation": result.get("operation"),
        "unknowns": sorted(set(blockers + ["KX108_NATIVE_REVALIDATION_REQUIRED"])),
        "contradictions": result.get("constraints", {}).get("divergent", []),
        "risk_flags": ["P1_CONSTITUTIONAL_ADMISSIBILITY_HOLD"] if held else ["ADVISORY_RESULT_NOT_AUTHENTICATED_FOR_PRODUCTION"],
        "reported_standalone_status": status,
        "votes_added": False, "rule_measurements_added": False,
        "tooling_build_state_mutated": False, "execution_authorized": False,
        "native_revalidation_required": True,
        "decision_authority": DECISION_AUTHORITY}
    binding["binding_sha256"] = _digest(binding)
    return binding


def build_pre_admissibility_binding(result: dict[str, Any], *, operation: dict[str, Any]) -> dict[str, Any]:
    """Prepare operation-bound PRE evidence; no PRE verdict or KX call is made."""
    verified = verify_standalone_result(result)
    if verified.get("status") != "RESULT_INTEGRITY_VERIFIED_NON_AUTHORIZING":
        return {"status": "HOLD", "reason": verified.get("reason", "RESULT_INVALID"),
                "pre_called": False, "execution_authorized": False}
    if result.get("laboratory_only") is True or str(result.get("status", "")).startswith("LAB_"):
        return {"status": "HOLD", "reason": "LAB_RESULT_CANNOT_ENTER_PRE_BINDING",
                "pre_called": False, "consumed_by_kx108": False, "execution_authorized": False}
    if type(operation) is not dict or operation != result.get("operation"):
        return {"status": "HOLD", "reason": "PRE_OPERATION_BINDING_MISMATCH",
                "pre_called": False, "execution_authorized": False}
    satisfied = result.get("status", "").endswith("CONSTRAINTS_SATISFIED_NON_AUTHORIZING")
    binding = {"schema": "OBSIDIA_KX108_STANDALONE_PRE_BINDING_V1",
        "status": "PREPARED_FOR_NATIVE_PRE_REVALIDATION" if satisfied else "HOLD_LOCALIZED",
        "evaluation_ref": result.get("evaluation_ref"), "evaluation_sha256": result["evaluation_sha256"],
        "transaction_ref": result.get("transaction_ref"), "operation": dict(operation),
        "reported_standalone_status": result.get("status"),
        "precondition_satisfied": None, "native_revalidation_required": True, "pre_verdict": None,
        "pre_called": False, "consumed_by_kx108": False,
        "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}
    binding["binding_sha256"] = _digest(binding)
    return binding


def verify_standalone_result(result: dict[str, Any]) -> dict[str, Any]:
    if (type(result) is not dict or result.get("schema") != STANDALONE_RESULT_SCHEMA
            or result.get("consumed_by_kx108") is not False
            or result.get("authorization") is not None
            or result.get("execution_authorized") is not False
            or result.get("act_emitted") is not False):
        return {"status": "HOLD", "reason": "STANDALONE_RESULT_SCHEMA_OR_AUTHORITY_BOUNDARY_INVALID"}
    supplied = result.get("evaluation_sha256")
    body = {key: value for key, value in result.items() if key != "evaluation_sha256"}
    if not isinstance(supplied, str) or supplied != _digest(body):
        return {"status": "HOLD", "reason": "STANDALONE_RESULT_INTEGRITY_FAILURE"}
    return {"status": "RESULT_INTEGRITY_VERIFIED_NON_AUTHORIZING",
            "evaluation_sha256": supplied, "execution_authorized": False,
            "decision_authority": DECISION_AUTHORITY}


def append_evaluation_journal(path: str, result: dict[str, Any]) -> dict[str, Any]:
    """Append a local hash-chained record; this is integrity, not anti-rollback."""
    from pathlib import Path
    import os
    verified = verify_standalone_result(result)
    if verified.get("status") != "RESULT_INTEGRITY_VERIFIED_NON_AUTHORIZING":
        return {"status": "HOLD", "reason": verified.get("reason"), "journal_written": False}
    target = Path(path).resolve()
    try:
        target.relative_to(_STANDALONE_CANDIDATE_ROOT.resolve())
    except ValueError:
        return {"status": "HOLD_JOURNAL_OUTSIDE_STANDALONE_CANDIDATE_ROOT",
                "journal_written": False, "anti_rollback_proven": False}
    previous = "0" * 64
    if target.exists():
        chain = verify_evaluation_journal(str(target))
        if chain.get("status") != "JOURNAL_CHAIN_VALID_LOCAL_ONLY":
            return {"status": "HOLD", "reason": "EVALUATION_JOURNAL_CHAIN_INVALID", "journal_written": False}
        previous = chain["head_sha256"]
    record = {"schema": "OBSIDIA_KX108_STANDALONE_JOURNAL_RECORD_V1",
        "sequence": 1 if not target.exists() else chain["record_count"] + 1,
        "previous_sha256": previous, "evaluation_ref": result.get("evaluation_ref"),
        "evaluation_sha256": result["evaluation_sha256"], "status": result.get("status"),
        "operation": result.get("operation"), "evaluated_at_utc": result.get("evaluated_at_utc")}
    record["record_sha256"] = _digest(record)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        with os.fdopen(fd, "a", encoding="utf-8", newline="\n", closefd=False) as stream:
            stream.write(payload); stream.flush(); os.fsync(stream.fileno())
    finally:
        os.close(fd)
    return {"status": "APPENDED_LOCAL_HASH_CHAIN_ONLY", "journal_written": True,
            "record_sha256": record["record_sha256"], "anti_rollback_proven": False}


def verify_evaluation_journal(path: str) -> dict[str, Any]:
    from pathlib import Path
    target = Path(path)
    previous = "0" * 64
    count = 0
    if not target.is_file():
        return {"status": "HOLD_JOURNAL_MISSING", "record_count": 0}
    try:
        for line in target.read_text(encoding="utf-8").splitlines():
            record = json.loads(line)
            supplied = record.get("record_sha256")
            body = {key: value for key, value in record.items() if key != "record_sha256"}
            if (record.get("schema") != "OBSIDIA_KX108_STANDALONE_JOURNAL_RECORD_V1"
                    or record.get("sequence") != count + 1
                    or record.get("previous_sha256") != previous
                    or supplied != _digest(body)):
                return {"status": "HOLD_JOURNAL_CHAIN_DIVERGENCE", "record_count": count,
                        "anti_rollback_proven": False}
            previous, count = supplied, count + 1
    except Exception as exc:
        return {"status": "HOLD_JOURNAL_UNREADABLE:" + type(exc).__name__,
                "record_count": count, "anti_rollback_proven": False}
    return {"status": "JOURNAL_CHAIN_VALID_LOCAL_ONLY", "record_count": count,
            "head_sha256": previous, "anti_rollback_proven": False,
            "rollback_guarantee": "LOCAL_CHAIN_CAN_BE_RESTORED_WITH_THE_JOURNAL"}
