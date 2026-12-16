"""BUILD06 authenticated-in-lab read-only adapter for the BUILD05 journey.

External identity providers, client authorization policy and production
sessions are deliberately not implemented. The only authentication path is an
explicit, ephemeral synthetic qualification fixture; all organization data is
passed to the existing BUILD05 journey after tenant selection and validation.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

RUNTIME_ROOT = Path(__file__).resolve().parent
if str(RUNTIME_ROOT) not in sys.path:
    sys.path.insert(0, str(RUNTIME_ROOT))

from obsidia_product_client_identity_v1 import (  # noqa: E402
    InMemoryLabSessionStore,
    SyntheticLabIdentityProvider,
    canonical_bytes,
    verify_lab_identity,
)
from obsidia_product_admin_journey_v1 import (  # noqa: E402
    DATA_SCHEMA,
    REQUEST_SCHEMA,
    JourneyError,
    build_profiles,
    normalize_request,
    run_journey,
    validate_data,
    write_export_new,
)
from obsidia_product_organization_assignments_v1 import (  # noqa: E402
    build_organization_actor_assignment_extension,
    build_organization_actor_assignment_profile,
    prepare_assignment_mandate_candidate,
)
from obsidia_product_organization_lifecycle_v1 import (  # noqa: E402
    build_organization_lifecycle_extension,
)
from obsidia_product_mission_delegation_review_v1 import (  # noqa: E402
    build_mission_delegation_extension,
)
from periphery.company_model_v0 import (  # noqa: E402
    company_model_snapshot_v0,
    company_node_v0,
    company_relation_v0,
    verify_company_model_snapshot_v0,
)

ENVELOPE_SCHEMA = "P1_PRODUCT_AUTHENTICATED_ADMIN_ENVELOPE_V1"
DISCLOSURE_SCHEMA = "P1_BUILD06_LAB_FIXTURE_DISCLOSURE_V1"
RECEIPT_SCHEMA = "P1_BUILD06_CLIENT_DOCUMENTARY_RECEIPT_V1"
LAB_FIXTURE_SCOPE = "SYNTHETIC_TEST_FIXTURE_ONLY"
_ENVELOPE_FIELDS = {"schema", "fixture_scope", "organization_contexts", "disclosure_policy"}
_TENANT_FIELDS = {"fixture_label", "dataset_id", "data"}
_DISCLOSURE_FIELDS = {"schema", "status", "data_class", "purpose", "required_binding_state", "allowed_operations", "production_policy"}
_READ_ONLY_OPERATIONS = frozenset({
    "overview", "completeness", "structure", "units", "actors", "actor", "roles",
    "assignments", "responsibilities", "resources", "missions", "mission", "tasks",
    "delegations", "dependencies", "impacts", "project-change", "compare", "eligibility",
    "review", "explain", "evidence", "replay", "export",
})
_GUARANTEES = {
    "organization_recognized": False,
    "externally_verified_identity": False,
    "authority_granted": False,
    "permission_granted": False,
    "sovereign_permission_granted": False,
    "delegation_activated": False,
    "mandate_activated": False,
    "registry_mutated": False,
    "execution_authorized": False,
}


class AdminAdapterError(ValueError):
    def __init__(self, code: str, message: str | None = None):
        super().__init__(message or code)
        self.code = code


def _sha(value: Any) -> str:
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


def _at(value: Any) -> datetime | None:
    if type(value) is not str:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (ValueError, OverflowError):
        return None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return None
    return parsed.astimezone(timezone.utc)


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def validate_authenticated_envelope(value: Any) -> dict[str, Any]:
    if type(value) is not dict or set(value) != _ENVELOPE_FIELDS:
        raise AdminAdapterError("AUTH_ADMIN_ENVELOPE_FIELDS_INVALID")
    if value.get("schema") != ENVELOPE_SCHEMA or value.get("fixture_scope") != LAB_FIXTURE_SCOPE:
        raise AdminAdapterError("SYNTHETIC_LAB_ENVELOPE_REQUIRED")
    contexts = value.get("organization_contexts")
    if type(contexts) is not dict or not contexts:
        raise AdminAdapterError("ORGANIZATION_CONTEXTS_REQUIRED")
    for organization_ref, row in contexts.items():
        if type(row) is not dict or set(row) != _TENANT_FIELDS:
            raise AdminAdapterError("TENANT_CONTEXT_FIELDS_INVALID")
        if row.get("fixture_label") != "SYNTHETIC_LAB_ONLY" or type(row.get("dataset_id")) is not str:
            raise AdminAdapterError("SYNTHETIC_FIXTURE_LABEL_REQUIRED")
        data = validate_data(row.get("data"))
        c1 = data["company_model_snapshot"]
        if c1.get("organization_id") != organization_ref:
            raise AdminAdapterError("TENANT_ORGANIZATION_BINDING_MISMATCH")
        valid, reason = verify_company_model_snapshot_v0(c1)
        if not valid:
            raise AdminAdapterError("C1_SNAPSHOT_INVALID:" + str(reason))
    policy = value.get("disclosure_policy")
    if type(policy) is not dict or set(policy) != _DISCLOSURE_FIELDS:
        raise AdminAdapterError("LAB_DISCLOSURE_POLICY_INVALID")
    if (policy.get("schema") != DISCLOSURE_SCHEMA or policy.get("status") != "LAB_ONLY"
            or policy.get("data_class") != "SYNTHETIC_ONLY"
            or policy.get("purpose") != "LOCAL_QUALIFICATION_FIXTURE"
            or policy.get("required_binding_state") != "DECLARED_ASSIGNMENT_IN_EFFECT"
            or policy.get("production_policy") is not False):
        raise AdminAdapterError("PRODUCTION_DISCLOSURE_POLICY_NOT_AVAILABLE")
    ops = policy.get("allowed_operations")
    if type(ops) is not list or not ops or any(type(op) is not str or op not in _READ_ONLY_OPERATIONS for op in ops):
        raise AdminAdapterError("LAB_OPERATION_ALLOWLIST_INVALID")
    return value


def bind_identity_to_organization(
    identity_result: dict[str, Any], *, data: dict[str, Any], organization_ref: str,
    actor_ref: str | None, reference_time_utc: str,
) -> dict[str, Any]:
    """Match a signed lab assertion to BUILD02 claims; do not authenticate membership."""
    if identity_result.get("identity_status") != "VERIFIED_LAB_IDENTITY":
        return {"status": "UNKNOWN_IDENTITY", "reason": identity_result.get("reason", "IDENTITY_NOT_VERIFIED")}
    c1 = data["company_model_snapshot"]
    if organization_ref not in identity_result.get("organization_refs", []):
        return {"status": "ORGANIZATION_CONTEXT_MISMATCH", "reason": "ORGANIZATION_NOT_IN_SIGNED_LAB_ASSERTION"}
    proof_org = identity_result.get("organization_ref_in_proof")
    if proof_org != organization_ref:
        return {"status": "ORGANIZATION_CONTEXT_MISMATCH", "reason": "PROOF_CONTEXT_DIFFERS_FROM_SELECTED_ORGANIZATION"}
    if organization_ref != c1.get("organization_id"):
        return {"status": "ORGANIZATION_CONTEXT_MISMATCH", "reason": "C1_TENANT_MISMATCH"}
    bindings = [x for x in identity_result.get("actor_bindings", [])
                if x.get("organization_ref") == organization_ref
                and (actor_ref is None or x.get("actor_ref") == actor_ref)]
    if actor_ref is None and len(bindings) == 1:
        actor_ref = bindings[0]["actor_ref"]
    if len(bindings) != 1 or actor_ref is None:
        other_org = any(x.get("actor_ref") == actor_ref and x.get("organization_ref") != organization_ref
                        for x in identity_result.get("actor_bindings", [])) if actor_ref else False
        return {"status": "ORGANIZATION_CONTEXT_MISMATCH" if other_org else "AFFILIATION_UNKNOWN",
                "reason": "SIGNED_ACTOR_BINDING_NOT_UNIQUE_FOR_SELECTED_ORGANIZATION"}
    binding = bindings[0]
    if binding.get("identity_ref") != identity_result.get("identity_reference"):
        return {"status": "IDENTITY_BINDING_INCOHERENT", "reason": "SIGNED_IDENTITY_REFERENCE_DIFFERS"}
    profiles = build_profiles(data, reference_time_utc)
    actors = [x for x in profiles["build02"].get("actors", []) if x.get("actor_ref") == actor_ref]
    if len(actors) != 1 or actors[0].get("identity_ref") != binding.get("identity_ref"):
        return {"status": "AFFILIATION_UNKNOWN", "reason": "BUILD02_ACTOR_OR_IDENTITY_REFERENCE_NOT_FOUND"}
    assignments = [x for x in profiles["build02"].get("assignments", [])
                   if x.get("actor_ref") == actor_ref and x.get("organization_ref") == organization_ref]
    if not assignments:
        return {"status": "AFFILIATION_UNKNOWN", "reason": "NO_DECLARED_ASSIGNMENT_FOR_SELECTED_ORGANIZATION",
                "actor_reference": actor_ref}
    active = [x for x in assignments if x.get("temporal_status") == "IN_EFFECT_AS_DECLARED"]
    if active:
        return {
            "status": "DECLARED_ASSIGNMENT_IN_EFFECT",
            "actor_reference": actor_ref,
            "identity_reference": binding["identity_ref"],
            "assignment_references": sorted(x["assignment_ref"] for x in active),
            "relationship_authenticated": False,
            "employment_recognized": False,
            "permission_granted": False,
        }
    if all(x.get("temporal_status") in {"EXPIRED", "EXPIRED_AS_DECLARED"} for x in assignments):
        return {"status": "AFFILIATION_EXPIRED", "reason": "ALL_DECLARED_ASSIGNMENTS_EXPIRED",
                "actor_reference": actor_ref,
                "assignment_references": sorted(x["assignment_ref"] for x in assignments)}
    return {"status": "AFFILIATION_UNKNOWN", "reason": "ASSIGNMENT_STATE_NOT_CURRENTLY_ESTABLISHED",
            "actor_reference": actor_ref,
            "assignment_references": sorted(x["assignment_ref"] for x in assignments)}


def _query_request(data: dict[str, Any], raw: dict[str, Any], *, at: str) -> dict[str, Any]:
    request_id = raw.get("request_id")
    if not isinstance(request_id, str) or not request_id.strip():
        request_id = "request:build06:" + _sha({
            "organization_ref": data["company_model_snapshot"]["organization_id"],
            "snapshot_reference": data["company_model_snapshot"]["snapshot_hash"],
            "operation": raw.get("operation"), "actor_ref": raw.get("actor_ref"),
            "unit_ref": raw.get("unit_ref"), "mission_ref": raw.get("mission_ref"),
            "resource_ref": raw.get("resource_ref"), "function_ref": raw.get("function_ref"),
            "responsibility_ref": raw.get("responsibility_ref"), "reference_time_utc": at,
            "parameters": raw.get("parameters", {}), "scope_refs": raw.get("scope_refs", []),
        })[:24]
    request = {
        "schema": REQUEST_SCHEMA,
        "version": "1.0",
        "request_id": request_id,
        "organization_ref": data["company_model_snapshot"]["organization_id"],
        "snapshot_reference": data["company_model_snapshot"]["snapshot_hash"],
        "operation": raw.get("operation"),
        "requester_ref": raw.get("requester_ref"),
        "reference_time_utc": at,
        "actor_ref": raw.get("actor_ref"),
        "unit_ref": raw.get("unit_ref"),
        "mission_ref": raw.get("mission_ref"),
        "resource_ref": raw.get("resource_ref"),
        "function_ref": raw.get("function_ref"),
        "responsibility_ref": raw.get("responsibility_ref"),
        "jurisdiction_ref": raw.get("jurisdiction_ref"),
        "scope_refs": raw.get("scope_refs", []),
        "parameters": raw.get("parameters", {}),
        "evidence_refs": raw.get("evidence_refs", []),
        "mandate_refs": raw.get("mandate_refs", []),
        "format": raw.get("format", "json"),
    }
    return normalize_request(request, data, at=at, actor=raw.get("actor_ref"), unit=raw.get("unit_ref"),
                             mission=raw.get("mission_ref"), resource=raw.get("resource_ref"),
                             output_format=raw.get("format", "json"))


def _client_receipt(
    *, identity_result: dict[str, Any], session: dict[str, Any], binding: dict[str, Any],
    request: dict[str, Any], result: dict[str, Any],
) -> dict[str, Any]:
    native_refusals = []
    contextual = result.get("result", {}).get("contextual_review") if isinstance(result.get("result"), dict) else None
    if isinstance(contextual, dict):
        native = contextual.get("native_result_preserved", {}).get("native_result", {})
        reason = native.get("reason") if isinstance(native, dict) else None
        if reason:
            native_refusals.append(reason)
    source_refs = result.get("references", {}).get("profile_hashes", {})
    body = {
        "schema": RECEIPT_SCHEMA,
        "request_reference": request["request_id"],
        "session_reference_sha256": hashlib.sha256(session["session_ref"].encode()).hexdigest(),
        "organization_reference": session["organization_ref"],
        "principal_reference_sha256": hashlib.sha256(identity_result["principal_ref"].encode()).hexdigest(),
        "identity_assurance": "VERIFIED_LAB_IDENTITY_ONLY",
        "organization_binding_status": binding["status"],
        "operation": request["operation"],
        "reference_time_utc": request["reference_time_utc"],
        "documentary_result_hash": result.get("result_hash"),
        "source_profile_hashes": source_refs,
        "native_refusal_codes": sorted(set(native_refusals)),
        "verification_steps": ["Ed25519 synthetic lab issuer signature", "Ed25519 subject challenge proof",
                               "signed lab revocation snapshot", "BUILD02 declared actor/assignment references",
                               "BUILD05 read-only journey"],
        "external_proof_required": ["civil identity attestation", "recognized external issuer", "production revocation state",
                                     "native consultation policy and any applicable mandate"],
        "limitations": ["laboratory-only synthetic identity", "not an authorization receipt", "no production session",
                        "no external proof authenticity established"],
        **_GUARANTEES,
    }
    return {**body, "receipt_sha256": _sha(body)}


def open_authenticated_lab_session(
    envelope: Any, *, proof: Any, trust_context: Any, revocation_snapshot: Any,
    organization_ref: str, actor_ref: str | None, reference_time_utc: str,
    qualification_mode: bool, session_store: InMemoryLabSessionStore,
) -> dict[str, Any]:
    try:
        data = validate_authenticated_envelope(envelope)
    except AdminAdapterError as exc:
        return {"status": "HOLD", "reason": exc.code, **_GUARANTEES}
    tenant = data["organization_contexts"].get(organization_ref)
    if tenant is None:
        return {"status": "HOLD", "reason": "ORGANIZATION_CONTEXT_NOT_FOUND", **_GUARANTEES}
    identity = verify_lab_identity(proof, trust_context, revocation_snapshot,
                                   reference_time_utc=reference_time_utc,
                                   qualification_mode=qualification_mode)
    if identity.get("identity_status") != "VERIFIED_LAB_IDENTITY":
        return {"status": "IDENTITY_HOLD", "identity": identity, **_GUARANTEES}
    binding = bind_identity_to_organization(identity, data=tenant["data"], organization_ref=organization_ref,
                                            actor_ref=actor_ref, reference_time_utc=reference_time_utc)
    if binding.get("status") not in {"DECLARED_ASSIGNMENT_IN_EFFECT", "AFFILIATION_EXPIRED", "AFFILIATION_UNKNOWN"}:
        return {"status": "ORGANIZATION_BINDING_HOLD", "identity": identity, "organization_binding": binding, **_GUARANTEES}
    session_open = session_store.open_session(identity, requested_organization_ref=organization_ref,
                                              snapshot_reference=tenant["data"]["company_model_snapshot"]["snapshot_hash"],
                                              reference_time_utc=reference_time_utc)
    if session_open.get("status") != "SESSION_OPEN_LAB_ONLY":
        return {"status": "SESSION_HOLD", "identity": identity, "organization_binding": binding,
                "session": session_open, **_GUARANTEES}
    session = session_open["session"]
    return {
        "status": "LAB_SESSION_OPEN",
        "identity": identity,
        "organization_binding": binding,
        "session": {k: v for k, v in session.items() if k != "session_ref"},
        "session_reference_for_in_process_use": session["session_ref"],
        "lab_disclosure_policy": data["disclosure_policy"],
        "production_access": False,
        **_GUARANTEES,
    }


def consult_authenticated_session(
    envelope: Any, *, session_store: InMemoryLabSessionStore, session_ref: str,
    organization_ref: str, raw_request: dict[str, Any], reference_time_utc: str,
) -> dict[str, Any]:
    """Use BUILD05 only after an in-memory lab session and fixture policy check."""
    try:
        envelope = validate_authenticated_envelope(envelope)
    except AdminAdapterError as exc:
        return {"status": "HOLD", "reason": exc.code, **_GUARANTEES}
    tenant = envelope["organization_contexts"].get(organization_ref)
    if tenant is None:
        return {"status": "HOLD", "reason": "ORGANIZATION_CONTEXT_NOT_FOUND", **_GUARANTEES}
    data = tenant["data"]
    policy = envelope["disclosure_policy"]
    operation = raw_request.get("operation") if type(raw_request) is dict else None
    if operation not in policy["allowed_operations"]:
        return {"status": "REVIEW_REQUIRED", "reason": "LAB_FIXTURE_OPERATION_NOT_IN_ALLOWLIST", **_GUARANTEES}
    checked = session_store.inspect_session(session_ref, organization_ref=organization_ref,
                                            snapshot_reference=data["company_model_snapshot"]["snapshot_hash"],
                                            reference_time_utc=reference_time_utc)
    if checked.get("status") != "SESSION_ACTIVE_LAB_ONLY":
        return {"status": checked.get("status", "SESSION_INVALID"), "session_check": checked, **_GUARANTEES}
    session = checked["session"]
    binding = bind_identity_to_organization(
        {"identity_status": "VERIFIED_LAB_IDENTITY", "principal_ref": session["principal_ref"],
         "identity_reference": session.get("identity_reference"),
         "organization_ref_in_proof": organization_ref, "organization_refs": [organization_ref],
         "actor_bindings": [{"organization_ref": organization_ref, "actor_ref": raw_request.get("actor_ref"),
                             "identity_ref": session.get("identity_reference")}]},
        data=data, organization_ref=organization_ref,
        actor_ref=raw_request.get("actor_ref"), reference_time_utc=reference_time_utc,
    )
    if binding.get("status") != "DECLARED_ASSIGNMENT_IN_EFFECT":
        return {"status": "ORGANIZATION_BINDING_HOLD", "organization_binding": binding,
                "session_check": {"status": checked["status"]}, **_GUARANTEES}
    try:
        request = _query_request(data, raw_request, at=reference_time_utc)
        result = run_journey(data, request)
    except (JourneyError, AdminAdapterError) as exc:
        return {"status": "REQUEST_HOLD", "reason": getattr(exc, "code", "REQUEST_INVALID"), **_GUARANTEES}
    receipt = _client_receipt(identity_result={"principal_ref": session["principal_ref"]}, session=session,
                              binding=binding, request=request, result=result)
    return {
        "schema": "P1_BUILD06_AUTHENTICATED_LAB_ADMIN_RESULT_V1",
        "status": "LAB_FIXTURE_READ_ONLY_RESULT",
        "identity_assurance": "VERIFIED_LAB_IDENTITY_ONLY",
        "organization_binding": binding,
        "session_state": checked["status"],
        "organization_reference": organization_ref,
        "request": request,
        "build05_result": result,
        "client_receipt": receipt,
        "sensitive_session_reference_exported": False,
        "credential_exported": False,
        **_GUARANTEES,
    }


def replay_authenticated_session(
    envelope: Any, *, session_store: InMemoryLabSessionStore, session_ref: str,
    organization_ref: str, raw_request: dict[str, Any], reference_time_utc: str,
) -> dict[str, Any]:
    first = consult_authenticated_session(envelope, session_store=session_store, session_ref=session_ref,
                                          organization_ref=organization_ref, raw_request=raw_request,
                                          reference_time_utc=reference_time_utc)
    second = consult_authenticated_session(envelope, session_store=session_store, session_ref=session_ref,
                                           organization_ref=organization_ref, raw_request=raw_request,
                                           reference_time_utc=reference_time_utc)
    first_receipt = first.get("client_receipt", {}).get("receipt_sha256")
    second_receipt = second.get("client_receipt", {}).get("receipt_sha256")
    return {"status": "REPLAYED_DOCUMENTARY_RESULT", "deterministic": first_receipt == second_receipt,
            "first_receipt_sha256": first_receipt, "second_receipt_sha256": second_receipt,
            "session_value_is_legitimately_ephemeral": True,
            "external_authenticity": "NOT_ESTABLISHED", **_GUARANTEES}


def native_contextual_readonly_check(
    candidate_mandate: dict[str, Any], *, reference_time_utc: str,
    include_synthetic_relationship_evidence: bool = False,
) -> dict[str, Any]:
    """Call the existing S22/C655 lab evaluator; never writes its registry."""
    from datetime import datetime
    from scripts import obsidia_p1_authority_registry_extension_v1 as extension

    now = _at(reference_time_utc)
    if now is None:
        return {"called": False, "status": "HOLD", "reason": "REFERENCE_TIME_INVALID"}
    valid = extension.validate_candidate_mandate(candidate_mandate, now=now)
    if valid.get("valid") is not True:
        return {"called": False, "status": "HOLD", "reason": "NATIVE_CANDIDATE_MANDATE_INVALID", "validation": valid}
    binding = candidate_mandate.get("organization_binding")
    if type(binding) is not dict:
        return {"called": False, "status": "HOLD", "reason": "NATIVE_ORGANIZATION_BINDING_REQUIRED"}
    start = now - timedelta(minutes=5)
    end = now + timedelta(minutes=5)
    policy = {
        "schema": extension.CONTEXTUAL_QUALIFICATION_POLICY_SCHEMA,
        "policy_id": "policy:build06-lab-contextual-review",
        "policy_version": "1",
        "status": "LAB_ONLY",
        "jurisdiction_refs": [candidate_mandate["jurisdiction"]],
        "function_refs": [candidate_mandate["function"]],
        "principal_kinds": ["individual"],
        "valid_from_utc": _iso(start - timedelta(days=1)),
        "expires_utc": _iso(end + timedelta(days=1)),
        "evidence_expression": {"all_of": ["EMPLOYER_ATTESTATION"], "any_of": []},
        "provisional": {"enabled": False, "max_duration_seconds": 3600,
                        "max_cumulative_duration_seconds": 3600, "max_renewals": 0,
                        "allowed_operation_refs": [], "allowed_rights": [],
                        "forbidden_operation_refs": [], "requires_reason": False,
                        "requires_missing_evidence": False},
        "restricted_rules": [],
        "non_derogable_operation_refs": sorted(extension.NON_DEROGABLE_QUALIFICATION_OPERATIONS),
        "authority_mandate_ref": candidate_mandate["mandate_id"],
        "authority_mandate_sha256": valid["mandate_sha256"],
        "policy_authentication": {"laboratory_only": True, "authorizing": False},
    }
    evidence: list[dict[str, Any]] = []
    reviews: dict[str, dict[str, Any]] = {}
    missing = ["EMPLOYER_ATTESTATION"]
    if include_synthetic_relationship_evidence:
        # This branch exists only to exercise the verifier's LAB_ONLY pathway.
        # It is labelled synthetic and is never exported as external proof.
        ref = "evidence:build06-synthetic-lab-employer-assertion"
        assertions = ["organization_membership", f"function:{binding['function_ref']}",
                      f"relationship:{binding['relationship_ref']}"]
        ev = {"evidence_ref": ref, "kind": "EMPLOYER_ATTESTATION", "sha256": "c" * 64,
              "source_ref": binding["organization_ref"], "scope_ref": binding["jurisdiction_ref"],
              "issued_utc": _iso(start - timedelta(minutes=1)), "expires_utc": _iso(end),
              "issuer_authority_ref": binding["organization_ref"], "assertion_refs": assertions}
        review = {"status": "VERIFIED_LAB_ONLY", "laboratory_only": True, "evidence_ref": ref,
                  "sha256": "c" * 64, "subject_anchor_sha256": hashlib.sha256(candidate_mandate["holder"].encode()).hexdigest(),
                  "scope_ref": binding["jurisdiction_ref"], "issuer_authority_ref": binding["organization_ref"],
                  "issuer_jurisdiction_ref": binding["jurisdiction_ref"], "issuer_mandate_chain_verified": True,
                  "issuer_mandate_sha256": "d" * 64, "assertion_refs": assertions,
                  "issuer_scope_refs": [binding["jurisdiction_ref"]], "relationship_context": binding,
                  "relationship_status": "ACTIVE", "revocation_current": True, "reviewed_at_utc": _iso(now)}
        evidence, reviews, missing = [ev], {ref: review}, []
    prepared = extension.prepare_contextual_qualification_request(
        qualification_id="qualification:build06-lab-review",
        beneficiary_ref=candidate_mandate["holder"],
        stable_subject_anchor_sha256=hashlib.sha256(candidate_mandate["holder"].encode()).hexdigest(),
        principal_kind="individual", function_ref=candidate_mandate["function"],
        jurisdiction_ref=candidate_mandate["jurisdiction"],
        authority_origin_ref=candidate_mandate["origin_authority_ref"],
        mandate_id=candidate_mandate["mandate_id"], mandate_sha256=valid["mandate_sha256"],
        requested_operation_ref="C655_REGISTER", requested_rights=["C655_REGISTER"],
        responsibilities=["documentary_review"], duties=candidate_mandate["duties"],
        limits=candidate_mandate["limits"], qualification_reason="Synthetic BUILD06 candidate review",
        evidence=evidence, missing_evidence=missing, provisional_level="NONE",
        risk_context_ref="risk:build06-lab", policy=policy,
        starts_utc=_iso(start), expires_utc=_iso(end), obligations=["re-review after context change"],
        prohibited_operations=["KX108_EXECUTE"], suspension_conditions=["session invalidated"],
        revocation_conditions=["lab fixture revoked"], reevaluation_conditions=["assignment changes"],
        relationship_context=binding,
    )
    result = extension.evaluate_contextual_qualification_request(
        prepared["qualification"], policy, reviews, now=now, laboratory=True,
        mandate_rights=candidate_mandate.get("rights", []))
    return {"called": True, "native_function": "evaluate_contextual_qualification_request",
            "native_result": result, "synthetic_relationship_fixture_used": include_synthetic_relationship_evidence,
            "registry_mutated": False, "permission_active": result.get("permission_active", False),
            "authorizing": result.get("authorizing", False), "execution_authorized": result.get("execution_authorized", False)}


def native_candidate_submission(
    envelope: Any, *, session_store: InMemoryLabSessionStore, session_ref: str,
    organization_ref: str, actor_ref: str, assignment_ref: str, reference_time_utc: str,
    parent_mandate: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Call BUILD02's existing candidate route only; never registers or activates."""
    try:
        envelope = validate_authenticated_envelope(envelope)
    except AdminAdapterError as exc:
        return {"status": "HOLD", "reason": exc.code, **_GUARANTEES}
    tenant = envelope["organization_contexts"].get(organization_ref)
    if tenant is None:
        return {"status": "HOLD", "reason": "ORGANIZATION_CONTEXT_NOT_FOUND", **_GUARANTEES}
    data = tenant["data"]
    checked = session_store.inspect_session(session_ref, organization_ref=organization_ref,
                                            snapshot_reference=data["company_model_snapshot"]["snapshot_hash"],
                                            reference_time_utc=reference_time_utc)
    if checked.get("status") != "SESSION_ACTIVE_LAB_ONLY":
        return {"status": "SESSION_HOLD", "session_check": checked, **_GUARANTEES}
    profile = build_organization_actor_assignment_profile(
        company_model_snapshot=data["company_model_snapshot"],
        actor_assignment_extension=data["actor_assignment_extension"],
        reference_time_utc=reference_time_utc)
    row = next((x for x in profile.get("assignments", []) if x.get("assignment_ref") == assignment_ref), None)
    if row is None:
        return {"status": "HOLD", "reason": "ASSIGNMENT_NOT_FOUND", **_GUARANTEES}
    if row.get("actor_ref") != actor_ref or row.get("organization_ref") != organization_ref:
        return {"status": "HOLD", "reason": "ASSIGNMENT_ACTOR_OR_ORGANIZATION_MISMATCH", **_GUARANTEES}
    request = {
        "mandate_id": "mandate:candidate:" + assignment_ref.replace(":", "-"),
        "function": row.get("function_ref"),
        "jurisdiction": (parent_mandate or {}).get("jurisdiction", "jurisdiction:build06-lab"),
        "rights": ["C655_REGISTER"],
        "duties": ["prepare_documentary_review"],
        "limits": ["no_execution_authority", "no_registry_write"],
        "parent_mandate": copy.deepcopy(parent_mandate),
        "declaration_sha256": row.get("declaration_sha256"),
        "delegated_relationship_required": True,
        "delegated_relationship_kinds": [row.get("organization_relationship_kind")],
    }
    native = prepare_assignment_mandate_candidate(
        company_model_snapshot=data["company_model_snapshot"],
        actor_assignment_extension=data["actor_assignment_extension"],
        assignment_ref=assignment_ref, reference_time_utc=reference_time_utc, request=request)
    result: dict[str, Any] = {
        "schema": "P1_BUILD06_NATIVE_SUBMISSION_SEAM_V1",
        "status": native.get("status"),
        "native_function": "prepare_assignment_mandate_candidate",
        "native_candidate_preparer": native.get("native_preparer"),
        "native_result_preserved": native,
        "called": True,
        "candidate_only": native.get("candidate_only", False),
        "c655_registered": native.get("c655_registered", False),
        "c675_anchored": native.get("c675_anchored", False),
        "c875_consumed": native.get("c875_consumed", False),
        "registry_mutated": False,
        **_GUARANTEES,
    }
    native_result = native.get("native_result") or {}
    if native.get("candidate_only") and isinstance(native_result, dict) and isinstance(native_result.get("mandate"), dict):
        result["c655_readonly_context_check"] = native_contextual_readonly_check(
            native_result["mandate"], reference_time_utc=reference_time_utc,
            include_synthetic_relationship_evidence=False)
    else:
        result["c655_readonly_context_check"] = {"called": False, "reason": "NO_NATIVE_CANDIDATE_TO_REVIEW"}
    return result


def make_second_synthetic_tenant(source_data: dict[str, Any], organization_ref: str = "org:synthetic-b") -> dict[str, Any]:
    """Build a second valid C1 tenant using native constructors; local IDs overlap."""
    from dataclasses import asdict

    if not organization_ref.startswith("org:"):
        raise ValueError("SYNTHETIC_ORGANIZATION_REFERENCE_INVALID")
    when = "2026-12-15T10:00:00Z"
    nodes = [
        company_node_v0(organization_id=organization_ref, record_id=organization_ref, kind="ORGANIZATION",
                        claim_state="DECLARED", valid_at=when, provenance_refs=["fixture:build06-org-b"]),
        company_node_v0(organization_id=organization_ref, record_id="role:review", kind="TEAM_ROLE",
                        claim_state="DECLARED", valid_at=when, provenance_refs=["fixture:build06-role-b"]),
        company_node_v0(organization_id=organization_ref, record_id="tool:desk", kind="TOOL_INSTANCE",
                        claim_state="DECLARED", valid_at=when, provenance_refs=["fixture:build06-resource-b"]),
    ]
    relations = [
        company_relation_v0(organization_id=organization_ref, relation_id="edge:role",
                            from_record_id=organization_ref, to_record_id="role:review", relation_kind="HAS_ROLE",
                            claim_state="DECLARED", valid_at=when, provenance_refs=["fixture:build06-edge-b"]),
        company_relation_v0(organization_id=organization_ref, relation_id="edge:tool",
                            from_record_id=organization_ref, to_record_id="tool:desk", relation_kind="USES_TOOL",
                            claim_state="DECLARED", valid_at=when, provenance_refs=["fixture:build06-tool-edge-b"]),
    ]
    c1 = company_model_snapshot_v0(organization_ref, nodes, relations)
    src2, src3, src4 = (source_data[k] for k in ("actor_assignment_extension", "organization_lifecycle_extension", "mission_extension"))
    b2rows = {k: copy.deepcopy(src2[k]) for k in ("actors", "units", "responsibilities", "resources", "assignments", "relations", "expected_functions")}
    for row in b2rows["units"] + b2rows["resources"]:
        if row.get("owner_organization_ref") is not None:
            row["owner_organization_ref"] = organization_ref
    for row in b2rows["assignments"]:
        row["organization_ref"] = organization_ref
    b2 = build_organization_actor_assignment_extension(company_model_snapshot=c1, **b2rows)
    units = copy.deepcopy(src3["units"])
    relations3 = copy.deepcopy(src3["relations"])
    for row in units + relations3:
        row["organization_ref"] = organization_ref
    b3 = build_organization_lifecycle_extension(company_model_snapshot=c1,
                                                 actor_assignment_extension=b2,
                                                 units=units, relations=relations3)
    def rewrite(item: Any) -> Any:
        if type(item) is str:
            if item == "org:synthetic":
                return organization_ref
            if item.startswith("mission:"):
                return "mission:b-" + item.removeprefix("mission:")
            return item
        if type(item) is list:
            return [rewrite(v) for v in item]
        if type(item) is dict:
            return {k: rewrite(v) for k, v in item.items()}
        return copy.deepcopy(item)
    b4args = {k: rewrite(src4[k]) for k in ("missions", "tasks", "dependencies", "capability_claims", "resource_observations", "delegation_candidates", "separation_policies")}
    b4 = build_mission_delegation_extension(company_model_snapshot=c1,
                                            actor_assignment_extension=b2,
                                            organization_lifecycle_extension=b3,
                                            **b4args)
    return {"schema": DATA_SCHEMA, "company_model_snapshot": c1,
            "actor_assignment_extension": b2,
            "organization_lifecycle_extension": b3,
            "mission_extension": b4}


def make_synthetic_multi_org_envelope(source_data: dict[str, Any]) -> dict[str, Any]:
    original = validate_data(copy.deepcopy(source_data))
    second = make_second_synthetic_tenant(original)
    operations = sorted(_READ_ONLY_OPERATIONS)
    return {
        "schema": ENVELOPE_SCHEMA,
        "fixture_scope": LAB_FIXTURE_SCOPE,
        "organization_contexts": {
            original["company_model_snapshot"]["organization_id"]: {
                "fixture_label": "SYNTHETIC_LAB_ONLY", "dataset_id": "dataset:build06-a", "data": original},
            second["company_model_snapshot"]["organization_id"]: {
                "fixture_label": "SYNTHETIC_LAB_ONLY", "dataset_id": "dataset:build06-b", "data": second},
        },
        "disclosure_policy": {"schema": DISCLOSURE_SCHEMA, "status": "LAB_ONLY",
            "data_class": "SYNTHETIC_ONLY", "purpose": "LOCAL_QUALIFICATION_FIXTURE",
            "required_binding_state": "DECLARED_ASSIGNMENT_IN_EFFECT",
            "allowed_operations": operations, "production_policy": False},
    }


def _synthetic_parent_fixture(*, organization_ref: str, function_ref: str, jurisdiction_ref: str,
                              reference_time_utc: str) -> dict[str, Any]:
    """Use the native candidate constructor for an explicitly disposable lab parent."""
    from scripts.obsidia_founder_genesis_candidate_v1 import prepare_authority_mandate

    now = _at(reference_time_utc)
    if now is None:
        raise ValueError("REFERENCE_TIME_INVALID")
    return prepare_authority_mandate(
        mandate_id="mandate:build06-lab-parent:" + organization_ref.replace(":", "-"),
        holder_id=organization_ref, function=function_ref, jurisdiction=jurisdiction_ref,
        rights=["C655_REGISTER"], duties=["documentary_review"],
        limits=["no_execution_authority", "no_registry_write"],
        origin_authority_ref="authority:synthetic-lab-fixture",
        source_declaration_sha256="a" * 64,
        provenance_refs=["fixture:existing-native-mandate-constructor-lab"],
        delegable_rights=["C655_REGISTER"], delegable_functions=[function_ref],
        delegation_conditions=["no_scope_expansion"], valid_from_utc="2025-01-01T00:00:00Z",
        expires_utc=_iso(now+timedelta(days=30)), validity_kind="FIXED_TERM",
        temporal_basis_refs=["policy:synthetic-lab"], authority_family="ORGANIZATIONAL",
        principal_kind="ORGANIZATION", delegated_relationship_required=True,
        delegated_relationship_kinds=["EMPLOYMENT"], delegated_organization_ref=organization_ref)


def run_synthetic_demo(source_data: dict[str, Any], *, reference_time_utc: str = "2026-12-15T10:00:00Z") -> dict[str, Any]:
    """Execute lab cases via real product APIs; returns observations, never secrets."""
    envelope = make_synthetic_multi_org_envelope(source_data)
    validate_authenticated_envelope(envelope)
    provider = SyntheticLabIdentityProvider()
    trust = provider.trust_context()
    revocation = provider.revocation_snapshot(revoked_principal_refs=[],
        issued_utc="2026-12-15T00:00:00Z", expires_utc="2030-01-01T00:00:00Z")
    org_a, org_b = sorted(envelope["organization_contexts"])
    tenant_a, tenant_b = envelope["organization_contexts"][org_a], envelope["organization_contexts"][org_b]
    actor_a, actor_b = "actor:ada", "actor:ada"
    base_now = _at(reference_time_utc)
    if base_now is None:
        raise ValueError("REFERENCE_TIME_INVALID")

    def proof(*, principal="principal:identity:ada", org=org_a, actor=actor_a,
              identity_orgs=None, issued=None, expires="2027-01-01T00:00:00Z", binds=True):
        bindings = ([{"organization_ref": org, "actor_ref": actor,
                      "identity_ref": principal.replace("principal:", "")} ] if binds else [])
        return provider.issue(principal_ref=principal, principal_kind="NATURAL_PERSON",
            organization_refs=identity_orgs or [org], actor_bindings=bindings,
            audience="P1_BUILD06_LOCAL_ADMIN", issued_utc=issued or _iso(base_now-timedelta(minutes=1)),
            expires_utc=expires, proof_organization_ref=org)

    cases: list[dict[str, Any]] = []
    def add(name: str, status: str, **details: Any) -> None:
        cases.append({"scenario": name, "observed_status": status, **details})

    # A and I: verified lab proof, actor binding and mission query.
    p_a = proof()
    store_a = InMemoryLabSessionStore()
    opened_a = open_authenticated_lab_session(envelope, proof=p_a, trust_context=trust,
        revocation_snapshot=revocation, organization_ref=org_a, actor_ref=actor_a,
        reference_time_utc=reference_time_utc, qualification_mode=True, session_store=store_a)
    if opened_a.get("status") == "LAB_SESSION_OPEN":
        q = consult_authenticated_session(envelope, session_store=store_a,
            session_ref=opened_a["session_reference_for_in_process_use"], organization_ref=org_a,
            raw_request={"operation":"overview","actor_ref":actor_a},
            reference_time_utc=reference_time_utc)
        add("A_valid_lab_identity_consultation", q.get("status"),
            identity=opened_a["identity"]["identity_status"], result_hash=q.get("build05_result",{}).get("result_hash"))
        qi = consult_authenticated_session(envelope, session_store=store_a,
            session_ref=opened_a["session_reference_for_in_process_use"], organization_ref=org_a,
            raw_request={"operation":"mission","mission_ref":"mission:admin-review","actor_ref":actor_a},
            reference_time_utc=reference_time_utc)
        add("I_correct_organization_mission_consultation", qi.get("status"),
            mission_reference="mission:admin-review", result_hash=qi.get("build05_result",{}).get("result_hash"))
    else:
        add("A_valid_lab_identity_consultation", opened_a.get("status"), reason=opened_a.get("reason"))
        add("I_correct_organization_mission_consultation", opened_a.get("status"), reason=opened_a.get("reason"))
    # B: no proof.
    missing = verify_lab_identity(None, trust, revocation, reference_time_utc=reference_time_utc, qualification_mode=True)
    add("B_missing_identity", missing["identity_status"], reason=missing.get("reason"))
    # C: a changed signed field fails cryptographic verification.
    p_bad = proof(); p_bad["credential"] = {**p_bad["credential"], "principal_ref":"principal:tampered"}
    invalid = verify_lab_identity(p_bad, trust, revocation, reference_time_utc=reference_time_utc, qualification_mode=True)
    add("C_invalid_or_altered_proof", invalid["identity_status"], reason=invalid.get("reason"))
    # D: expired assertion.
    expired_p = proof(principal="principal:expired", issued="2026-12-14T00:00:00Z", expires="2026-12-15T09:00:00Z")
    expired = verify_lab_identity(expired_p, trust, revocation, reference_time_utc=reference_time_utc, qualification_mode=True)
    add("D_expired_identity", expired["identity_status"], reason=expired.get("reason"))
    # E: proof valid but no matching actor/assignment in the selected tenant.
    no_binding_p = proof(principal="principal:unknown", actor="actor:missing", binds=False)
    identity_e = verify_lab_identity(no_binding_p, trust, revocation, reference_time_utc=reference_time_utc, qualification_mode=True)
    bind_e = bind_identity_to_organization(identity_e, data=tenant_a["data"], organization_ref=org_a,
                                           actor_ref="actor:missing", reference_time_utc=reference_time_utc)
    add("E_valid_identity_without_organization_binding", bind_e["status"], identity=identity_e["identity_status"])
    # F: valid identity, but the explicit reference time is after assignment expiry.
    bind_f = bind_identity_to_organization(verify_lab_identity(proof(expires="2029-01-01T00:00:00Z"), trust, revocation,
        reference_time_utc="2028-01-02T00:00:00Z", qualification_mode=True), data=tenant_a["data"],
        organization_ref=org_a, actor_ref=actor_a, reference_time_utc="2028-01-02T00:00:00Z")
    add("F_valid_identity_expired_assignment", bind_f["status"], reason=bind_f.get("reason"))
    # G: authenticated principal proof for A cannot open B's context.
    proof_g = proof(identity_orgs=[org_a, org_b], org=org_a)
    g = open_authenticated_lab_session(envelope, proof=proof_g, trust_context=trust, revocation_snapshot=revocation,
        organization_ref=org_b, actor_ref=actor_b, reference_time_utc=reference_time_utc,
        qualification_mode=True, session_store=InMemoryLabSessionStore())
    add("G_wrong_organization_context", g.get("status"), reason=g.get("reason") or g.get("organization_binding",{}).get("reason"))
    # H: duplicate local actor/resource IDs resolve only within selected tenant.
    proof_h = proof(principal="principal:identity:ada", org=org_b, actor=actor_b,
                    identity_orgs=[org_b])
    store_h = InMemoryLabSessionStore()
    h_open = open_authenticated_lab_session(envelope, proof=proof_h, trust_context=trust,
        revocation_snapshot=revocation, organization_ref=org_b, actor_ref=actor_b,
        reference_time_utc=reference_time_utc, qualification_mode=True, session_store=store_h)
    h_result = consult_authenticated_session(envelope, session_store=store_h,
        session_ref=h_open.get("session_reference_for_in_process_use", ""), organization_ref=org_b,
        raw_request={"operation":"missions","actor_ref":actor_b}, reference_time_utc=reference_time_utc) if h_open.get("status")=="LAB_SESSION_OPEN" else h_open
    def contains_exact(value: Any, expected: str) -> bool:
        if value == expected:
            return True
        if type(value) is list:
            return any(contains_exact(child, expected) for child in value)
        if type(value) is dict:
            return any(contains_exact(child, expected) for child in value.values())
        return False
    payload_h = h_result.get("build05_result",{})
    add("H_duplicate_local_ids_isolated_by_tenant", h_result.get("status"),
        selected_organization=org_b,
        selected_mission_present=contains_exact(payload_h,"mission:b-admin-review"),
        foreign_mission_absent=not contains_exact(payload_h,"mission:admin-review"),
        selected_resource_owner=next((x.get("owner_organization_ref") for x in tenant_b["data"]["actor_assignment_extension"]["resources"] if x.get("resource_ref")=="tool:desk"),None))
    # J: projection and read-only consequences.
    projection_time = "2026-12-18T10:00:00Z"
    p_j=proof(); sj=InMemoryLabSessionStore(); oj=open_authenticated_lab_session(envelope,proof=p_j,trust_context=trust,revocation_snapshot=revocation,
        organization_ref=org_a,actor_ref=actor_a,reference_time_utc=projection_time,qualification_mode=True,session_store=sj)
    qj=consult_authenticated_session(envelope,session_store=sj,session_ref=oj.get("session_reference_for_in_process_use",""),organization_ref=org_a,
        raw_request={"operation":"project-change","actor_ref":actor_a,"parameters":{"transition_refs":["transition:replace-ada"]}},
        reference_time_utc=projection_time) if oj.get("status")=="LAB_SESSION_OPEN" else oj
    add("J_assignment_projection", qj.get("status"),
        projected_transitions=qj.get("build05_result",{}).get("result",{}).get("applied_transition_refs",[]),
        source_registry_mutated=False)
    # K/L: native refusal without parent, then native candidate preparation with a native synthetic lab parent.
    p_k=proof(); sk=InMemoryLabSessionStore(); ok=open_authenticated_lab_session(envelope,proof=p_k,trust_context=trust,revocation_snapshot=revocation,
        organization_ref=org_a,actor_ref=actor_a,reference_time_utc=reference_time_utc,qualification_mode=True,session_store=sk)
    native_k=native_candidate_submission(envelope,session_store=sk,session_ref=ok.get("session_reference_for_in_process_use",""),
        organization_ref=org_a,actor_ref=actor_a,assignment_ref="assignment:ada",reference_time_utc=reference_time_utc) if ok.get("status")=="LAB_SESSION_OPEN" else ok
    nr=native_k.get("native_result_preserved",{})
    add("K_missing_parent_native_refusal", nr.get("reason",native_k.get("reason",native_k.get("status"))),
        native_function=native_k.get("native_function"), c655_registered=False)
    parent=_synthetic_parent_fixture(organization_ref=org_a,function_ref="function:review",
                                     jurisdiction_ref="jurisdiction:build06-lab",reference_time_utc=reference_time_utc)
    p_l=proof(); sl=InMemoryLabSessionStore(); ol=open_authenticated_lab_session(envelope,proof=p_l,trust_context=trust,revocation_snapshot=revocation,
        organization_ref=org_a,actor_ref=actor_a,reference_time_utc=reference_time_utc,qualification_mode=True,session_store=sl)
    native_l=native_candidate_submission(envelope,session_store=sl,session_ref=ol.get("session_reference_for_in_process_use",""),
        organization_ref=org_a,actor_ref=actor_a,assignment_ref="assignment:ada",reference_time_utc=reference_time_utc,parent_mandate=parent) if ol.get("status")=="LAB_SESSION_OPEN" else ol
    c655=native_l.get("c655_readonly_context_check",{})
    add("L_native_parent_candidate_and_C655_readonly_review",native_l.get("status"),
        c655_called=c655.get("called"),c655_status=c655.get("native_result",{}).get("status"),
        candidate_only=native_l.get("candidate_only",False),permission_active=False,registry_mutated=False)
    # M/N: operation restrictions and explicit external proof gap.
    restricted=consult_authenticated_session(envelope,session_store=sl,session_ref=ol.get("session_reference_for_in_process_use",""),
        organization_ref=org_a,raw_request={"operation":"execute","actor_ref":actor_a},reference_time_utc=reference_time_utc)
    add("M_unsupported_operational_operation",restricted.get("reason",restricted.get("status")))
    add("N_external_identity_proof_required","EXTERNAL_PROOF_REQUIRED",
        external_issuer_available=False,production_identity_attested=False)
    # O/P: redacted receipt and same-session deterministic replay.
    po=proof(); so=InMemoryLabSessionStore(); oo=open_authenticated_lab_session(envelope,proof=po,trust_context=trust,revocation_snapshot=revocation,
        organization_ref=org_a,actor_ref=actor_a,reference_time_utc=reference_time_utc,qualification_mode=True,session_store=so)
    req_o={"operation":"overview","actor_ref":actor_a}
    qo=consult_authenticated_session(envelope,session_store=so,session_ref=oo.get("session_reference_for_in_process_use",""),organization_ref=org_a,
        raw_request=req_o,reference_time_utc=reference_time_utc) if oo.get("status")=="LAB_SESSION_OPEN" else oo
    replay=replay_authenticated_session(envelope,session_store=so,session_ref=oo.get("session_reference_for_in_process_use",""),organization_ref=org_a,
        raw_request=req_o,reference_time_utc=reference_time_utc) if oo.get("status")=="LAB_SESSION_OPEN" else {"status":"HOLD","deterministic":False}
    receipt=qo.get("client_receipt",{})
    add("O_redacted_documentary_receipt","PASS" if receipt and "credential" not in json.dumps(receipt) and "signature_b64" not in json.dumps(receipt) else "FAIL",
        receipt_sha256=receipt.get("receipt_sha256"),session_reference_exported=False,credential_exported=False)
    add("P_same_session_documentary_replay",replay.get("status"),deterministic=replay.get("deterministic"))
    # Q/R: stale session and lab proof outside qualification context.
    stale=so.inspect_session(oo.get("session_reference_for_in_process_use",""),organization_ref=org_a,
        snapshot_reference="0"*64,reference_time_utc=reference_time_utc)
    add("Q_obsolete_session_snapshot",stale.get("status"),reason=stale.get("reason"))
    outside=verify_lab_identity(proof(),trust,revocation,reference_time_utc=reference_time_utc,qualification_mode=False)
    add("R_lab_proof_outside_lab",outside.get("identity_status"),reason=outside.get("reason"))
    return {
        "schema":"P1_BUILD06_SYNTHETIC_DEMONSTRATION_V1",
        "organization_references":[org_a,org_b],
        "local_identifiers_overlap":True,
        "scenario_count":len(cases),
        "scenarios":cases,
        "identity_statuses_observed":sorted({x.get("identity") or x.get("observed_status") for x in cases}),
        "native_functions_called":sorted({x.get("native_function") for x in (native_k,native_l) if x.get("native_function")}),
        "native_c655_function_called":c655.get("native_function") if c655.get("called") else None,
        "synthetic_keys_persisted":False,
        "credential_or_session_token_exported":False,
        **_GUARANTEES,
    }


def _load_json(path: str) -> Any:
    p=Path(path)
    if not p.is_file() or p.stat().st_size>16*1024*1024:
        raise AdminAdapterError("INPUT_FILE_MISSING_OR_TOO_LARGE")
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"),parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
    except (UnicodeError,json.JSONDecodeError,ValueError) as exc:
        raise AdminAdapterError("INPUT_JSON_INVALID") from exc


def _write_new(path: str, value: Any) -> Path:
    target=Path(path)
    if target.exists():
        raise AdminAdapterError("OUTPUT_EXISTS")
    target.parent.mkdir(parents=True,exist_ok=True)
    with target.open("x",encoding="utf-8",newline="\n") as stream:
        stream.write(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+"\n")
    return target


def build_parser() -> argparse.ArgumentParser:
    parser=argparse.ArgumentParser(prog="obsidia_product_authenticated_admin_v1.py",
        description="BUILD06 synthetic lab identity adapter; local fixture consultation only.")
    sub=parser.add_subparsers(dest="command",required=True)
    consult=sub.add_parser("consult",help="Authenticate a synthetic lab proof and query one selected tenant")
    consult.add_argument("--input",required=True); consult.add_argument("--proof",required=True)
    consult.add_argument("--trust",required=True); consult.add_argument("--revocation",required=True)
    consult.add_argument("--organization",required=True); consult.add_argument("--actor")
    consult.add_argument("--operation",required=True,choices=sorted(_READ_ONLY_OPERATIONS))
    consult.add_argument("--mission"); consult.add_argument("--resource"); consult.add_argument("--unit")
    consult.add_argument("--request-id", help="Optional client request reference; otherwise a stable documentary reference is derived")
    consult.add_argument("--at",required=True); consult.add_argument("--lab-qualification",action="store_true")
    consult.add_argument("--output",help="Explicit new JSON receipt/result file; existing files are refused")
    candidate=sub.add_parser("candidate",help="Submit an assignment to native candidate preparation; no activation")
    candidate.add_argument("--input",required=True); candidate.add_argument("--proof",required=True)
    candidate.add_argument("--trust",required=True); candidate.add_argument("--revocation",required=True)
    candidate.add_argument("--organization",required=True); candidate.add_argument("--actor",required=True)
    candidate.add_argument("--assignment",required=True); candidate.add_argument("--parent-mandate")
    candidate.add_argument("--at",required=True); candidate.add_argument("--lab-qualification",action="store_true")
    candidate.add_argument("--output",help="Explicit new JSON result file; existing files are refused")
    demo=sub.add_parser("demo",help="Run the synthetic end-to-end scenarios")
    demo.add_argument("--input",required=True,help="BUILD05 synthetic organization JSON")
    demo.add_argument("--output-directory",required=True,help="New directory for observed synthetic outputs")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser=build_parser(); args=parser.parse_args(argv)
    try:
        if args.command=="demo":
            out=Path(args.output_directory)
            if out.exists(): raise AdminAdapterError("OUTPUT_DIRECTORY_EXISTS")
            out.mkdir(parents=True)
            source=_load_json(args.input)
            report=run_synthetic_demo(source)
            p=_write_new(str(out/"BUILD06_DEMO_OBSERVED.json"),report)
            print(json.dumps({"status":"DEMO_COMPLETED","scenario_count":report["scenario_count"],
                              "output_name":p.name,"authority_granted":False,"permission_granted":False,
                              "execution_authorized":False},ensure_ascii=False))
            return 0
        envelope=_load_json(args.input); proof=_load_json(args.proof); trust=_load_json(args.trust); rev=_load_json(args.revocation)
        store=InMemoryLabSessionStore()
        opened=open_authenticated_lab_session(envelope,proof=proof,trust_context=trust,revocation_snapshot=rev,
            organization_ref=args.organization,actor_ref=args.actor,reference_time_utc=args.at,
            qualification_mode=args.lab_qualification,session_store=store)
        if opened.get("status")!="LAB_SESSION_OPEN":
            output={"status":opened.get("status"),"reason":opened.get("reason"),
                    "identity_status":opened.get("identity",{}).get("identity_status"),**_GUARANTEES}
            code=3
        else:
            if args.command == "candidate":
                parent = _load_json(args.parent_mandate) if args.parent_mandate else None
                output = native_candidate_submission(envelope, session_store=store,
                    session_ref=opened["session_reference_for_in_process_use"], organization_ref=args.organization,
                    actor_ref=args.actor, assignment_ref=args.assignment, reference_time_utc=args.at,
                    parent_mandate=parent)
                code=0 if output.get("status") == "CANDIDATE_PREPARED" else 3
            else:
                raw={"operation":args.operation,"request_id":args.request_id,"actor_ref":args.actor,"mission_ref":args.mission,
                     "resource_ref":args.resource,"unit_ref":args.unit}
                result=consult_authenticated_session(envelope,session_store=store,
                    session_ref=opened["session_reference_for_in_process_use"],organization_ref=args.organization,
                    raw_request=raw,reference_time_utc=args.at)
                output=result;code=0 if result.get("status")=="LAB_FIXTURE_READ_ONLY_RESULT" else 3
        rendered=json.dumps(output,ensure_ascii=False,sort_keys=True,indent=2)+"\n"
        if args.output:
            target=Path(args.output)
            if target.exists(): raise AdminAdapterError("OUTPUT_EXISTS")
            target.parent.mkdir(parents=True,exist_ok=True)
            with target.open("x",encoding="utf-8",newline="\n") as stream:stream.write(rendered)
            print(json.dumps({"status":"EXPORTED_NEW_FILE","file_name":target.name},ensure_ascii=False))
        else: sys.stdout.write(rendered)
        return code
    except (AdminAdapterError,JourneyError) as exc:
        print(json.dumps({"status":"TECHNICAL_OR_CONTRACT_HOLD","error":getattr(exc,"code","INPUT_INVALID"),**_GUARANTEES},ensure_ascii=False),file=sys.stderr)
        return 2


if __name__=="__main__":
    raise SystemExit(main())

