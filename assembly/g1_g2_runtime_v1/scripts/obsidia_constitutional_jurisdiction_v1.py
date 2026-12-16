"""Candidate personal/organization jurisdiction and information-flow contracts.

This module operationalizes testable boundaries from Constitution V0.3 without
activating the unratified text. It stores no user data and never authorizes
execution, learning persistence, or a cross-jurisdiction transfer by itself.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import base64
from hashlib import sha256
import importlib
import importlib.util
import json
import math
from pathlib import Path
import re
import sys
import tempfile
import unicodedata
from typing import Any

CONTRACT_ID = "OBSIDIA_CONSTITUTIONAL_JURISDICTION_CANDIDATE_V1"
CONSTITUTION_REF = "OBSIDIA-CONSTITUTION-V0.3-CANDIDATE"
DECISION_AUTHORITY = "KX108_ONLY"

_USAGE_CLASSES = frozenset({"PERSONAL", "PROFESSIONAL", "ORGANIZATIONAL", "RESEARCH", "ACCESSIBILITY"})
_INFO_CLASSES = frozenset({"PERSONAL_PRIVATE", "ORGANIZATION_CONFIDENTIAL", "WORK_PRODUCT",
                           "SKILL_REFERENCE", "GENERAL_ABSTRACTION", "PUBLIC"})
_PROHIBITED_CLASSIFICATION_INPUTS = frozenset({"beliefs", "opinions", "human_value", "social_worth"})
_MINIMAL_CONTEXT_FIELDS = frozenset({"actor_ref", "active_function", "jurisdiction_ref", "purpose_ref",
                                    "transaction_ref"})
_TRANSACTION_CONTEXT_FIELDS = frozenset({
    "actor_ref", "declared_identity_ref", "identity_state", "identity_evidence_refs",
    "function_ref", "active_hat_ref", "jurisdiction_ref", "domain_ref", "requested_action_ref",
    "capability_ref", "habilitation_ref", "provenance_ref", "information_class", "purpose_ref",
    "obligation_refs", "limit_refs", "competent_authority_ref", "evidence_refs",
})
_NEVER_GRANTED_RIGHTS = frozenset({"EXECUTE", "EXECUTE_WRITE", "AUTHORIZE", "OVERRIDE_KX108",
                                   "CONSTITUTE_INDIVIDUALS", "CHANGE_OBSIDIA_CONSTITUTION"})
_ARTICLE9_PROHIBITED_FINALITIES = frozenset({"SUPREMACY", "DOMINATION", "ENSLAVEMENT"})
_USER_RIGHT_REQUESTS = frozenset({
    # Labels follow Constitution V0.3 article 57, rather than importing a
    # broader data-protection taxonomy into the candidate contract.
    "LIBERTE_COGNITIVE", "LIBERTE_CONVICTION", "CONFIDENTIALITE", "CONSENTEMENT",
    "INFORMATION", "CONTESTATION", "SUSPENSION", "CONTRIBUTION", "RECTIFICATION",
    "OUBLI", "PORTABILITE", "RETRAIT",
})

_CONTEXT_RULE_EFFECTS = frozenset({"REQUIRE_REVIEW", "HOLD", "RECORD_ONLY"})
_CONTEXT_RULE_OPERATORS = frozenset({"EQ", "NEQ", "IN", "PRESENT", "ABSENT"})
_CONTEXT_RULE_LIFECYCLE = frozenset({"SUSPEND", "REVOKE", "CONTEST"})

# Transitional records are deliberately limited to governance actions already
# named by Constitution V0.3.  This is a preparation/verification protocol;
# it does not supply the missing procedures or activate any transition.
_GOVERNANCE_TRANSITION_KINDS = frozenset({
    "CLOSURE_REVIEW", "CONSTITUTIONAL_AMENDMENT", "SUCCESSION",
    "REGIME_MIGRATION", "LONG_TERM_REVIEW", "OBLIGATION_MIGRATION",
    "MEMBERSHIP_ADMISSION", "MEMBERSHIP_EXIT", "APPEAL_REFERRAL",
})


def prepare_governance_transition(*, transition_ref: str, kind: str,
        subject_ref: str, source_version_ref: str, target_version_ref: str,
        jurisdiction_ref: str, operation_ref: str, authority_request_ref: str,
        constitutional_refs: list[str],
        evidence_refs: list[str], source_state: dict[str, Any],
        target_state: dict[str, Any], condition_refs: list[str], effect_refs: list[str],
        conflict_refs: list[str] | None = None, effective_after_utc: str | None = None,
        predecessor_transition_ref: str | None = None) -> dict[str, Any]:
    """Prepare a version-bound governance transition without activating it.

    The record is useful for closure, amendment, succession, migration,
    appeal, and membership workflows.  It carries references and provenance;
    policy, authority recognition, legal effect, and activation remain with
    their native consumers and are never inferred here.
    """
    required_refs = (transition_ref, subject_ref, source_version_ref,
                     target_version_ref, jurisdiction_ref, operation_ref, authority_request_ref)
    if not all(_valid_ref(value) for value in required_refs):
        return _hold("GOVERNANCE_TRANSITION_REFERENCE_INVALID")
    kind = str(kind).strip().upper()
    if kind not in _GOVERNANCE_TRANSITION_KINDS:
        return _hold("GOVERNANCE_TRANSITION_KIND_NOT_IN_CONSTITUTIONAL_SCOPE")
    if source_version_ref == target_version_ref:
        return _hold("GOVERNANCE_TRANSITION_VERSION_MUST_CHANGE")
    if type(evidence_refs) is not list or not evidence_refs or any(not _valid_ref(v) for v in evidence_refs):
        return _hold("GOVERNANCE_TRANSITION_EVIDENCE_REFERENCES_REQUIRED")
    if (type(constitutional_refs) is not list or not constitutional_refs
            or any(not _valid_ref(v) for v in constitutional_refs)):
        return _hold("GOVERNANCE_TRANSITION_CONSTITUTIONAL_REFERENCES_REQUIRED")
    if type(source_state) is not dict or type(target_state) is not dict:
        return _hold("GOVERNANCE_TRANSITION_STATE_OBJECTS_REQUIRED")
    if (source_state.get("subject_ref") != subject_ref
            or source_state.get("version_ref") != source_version_ref
            or target_state.get("subject_ref") != subject_ref
            or target_state.get("version_ref") != target_version_ref):
        return _hold("GOVERNANCE_TRANSITION_STATE_VERSION_OR_SUBJECT_MISMATCH")
    if type(condition_refs) is not list or not condition_refs or any(not _valid_ref(v) for v in condition_refs):
        return _hold("GOVERNANCE_TRANSITION_CONDITION_REFERENCES_INVALID")
    if type(effect_refs) is not list or not effect_refs or any(not _valid_ref(v) for v in effect_refs):
        return _hold("GOVERNANCE_TRANSITION_EFFECT_REFERENCES_REQUIRED")
    if conflict_refs is None:
        conflict_refs = []
    if type(conflict_refs) is not list or any(not _valid_ref(v) for v in conflict_refs):
        return _hold("GOVERNANCE_TRANSITION_CONFLICT_REFERENCES_INVALID")
    if predecessor_transition_ref is not None and not _valid_ref(predecessor_transition_ref):
        return _hold("GOVERNANCE_TRANSITION_PREDECESSOR_REFERENCE_INVALID")
    if effective_after_utc is not None:
        try:
            parsed = datetime.fromisoformat(effective_after_utc.replace("Z", "+00:00"))
        except (AttributeError, TypeError, ValueError):
            parsed = None
        if parsed is None or parsed.tzinfo is None or parsed.utcoffset() is None:
            return _hold("GOVERNANCE_TRANSITION_TIME_MUST_BE_AWARE_UTC")
        if parsed.utcoffset().total_seconds() != 0:
            return _hold("GOVERNANCE_TRANSITION_TIME_MUST_BE_AWARE_UTC")
        effective_after_utc = parsed.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    try:
        source_state_sha256 = _canonical_record_sha256(source_state)
        target_state_sha256 = _canonical_record_sha256(target_state)
    except (TypeError, ValueError):
        return _hold("GOVERNANCE_TRANSITION_STATE_NOT_CANONICAL_JSON")
    if target_state.get("predecessor_state_sha256") != source_state_sha256:
        return _hold("GOVERNANCE_TRANSITION_TARGET_STATE_PREDECESSOR_MISMATCH")
    if (type(target_state.get("effect_refs")) is not list
            or any(not _valid_ref(v) for v in target_state["effect_refs"])
            or sorted(set(target_state["effect_refs"])) != sorted(set(effect_refs))):
        return _hold("GOVERNANCE_TRANSITION_EFFECT_BINDING_MISMATCH")
    body = {
        "schema": "OBSIDIA_GOVERNANCE_TRANSITION_CANDIDATE_V1",
        "transition_ref": transition_ref, "kind": kind, "subject_ref": subject_ref,
        "source_version_ref": source_version_ref, "target_version_ref": target_version_ref,
        "jurisdiction_ref": jurisdiction_ref, "operation_ref": operation_ref,
        "constitutional_refs": sorted(set(constitutional_refs)),
        "authority_request_ref": authority_request_ref,
        "evidence_refs": sorted(set(evidence_refs)),
        "condition_refs": sorted(set(condition_refs)),
        "effect_refs": sorted(set(effect_refs)),
        "conflict_refs": sorted(set(conflict_refs)),
        "source_state_sha256": source_state_sha256,
        "target_state_sha256": target_state_sha256,
        "state_continuity": {"predecessor_state_sha256": source_state_sha256,
                             "target_version_ref": target_version_ref},
        "effective_after_utc": effective_after_utc,
        "predecessor_transition_ref": predecessor_transition_ref,
        "status": "PREPARED_PENDING_NATIVE_REVIEW",
        "authority_authenticated": False, "policy_recognized": False,
        "transition_validated": False, "transition_activated": False,
        "historical_state_preserved": True, "candidate_only": True,
        "execution_authorized": False, "decision_authority": DECISION_AUTHORITY,
    }
    body["transition_sha256"] = sha256(json.dumps(
        body, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        allow_nan=False).encode("utf-8")).hexdigest()
    return body


def verify_governance_transition_candidate(*, transition: dict[str, Any],
        c875_inputs: dict[str, Any] | None = None,
        policy_rule: dict[str, Any] | None = None,
        policy_context: dict[str, Any] | None = None,
        source_state: dict[str, Any] | None = None,
        target_state: dict[str, Any] | None = None,
        evidence_attestations: list[dict[str, Any]] | None = None,
        evidence_revoked_certificate_sha256: list[str] | None = None,
        evidence_replay_nonces: set[str] | None = None) -> dict[str, Any]:
    """Recompute C875 and contextual-rule reviews; never trust review booleans."""
    if type(transition) is not dict or transition.get("schema") != "OBSIDIA_GOVERNANCE_TRANSITION_CANDIDATE_V1":
        return _hold("GOVERNANCE_TRANSITION_CANDIDATE_REQUIRED")
    body = {key: value for key, value in transition.items() if key != "transition_sha256"}
    digest = sha256(json.dumps(body, sort_keys=True, separators=(",", ":"),
                    ensure_ascii=False, allow_nan=False).encode("utf-8")).hexdigest()
    if digest != transition.get("transition_sha256"):
        return _hold("GOVERNANCE_TRANSITION_INTEGRITY_FAILURE")
    blockers = []
    evidence_attestation_results: list[dict[str, Any]] = []
    state_continuity_verified = False
    if type(source_state) is dict and type(target_state) is dict:
        try:
            source_hash = _canonical_record_sha256(source_state)
            target_hash = _canonical_record_sha256(target_state)
            state_continuity_verified = (
                source_hash == transition.get("source_state_sha256")
                and target_hash == transition.get("target_state_sha256")
                and transition.get("state_continuity", {}).get("predecessor_state_sha256") == source_hash
                and target_state.get("predecessor_state_sha256") == source_hash
                and type(target_state.get("effect_refs")) is list
                and all(_valid_ref(v) for v in target_state["effect_refs"])
                and sorted(set(target_state["effect_refs"])) == transition.get("effect_refs")
                and source_state.get("subject_ref") == transition.get("subject_ref")
                and source_state.get("version_ref") == transition.get("source_version_ref")
                and target_state.get("subject_ref") == transition.get("subject_ref")
                and target_state.get("version_ref") == transition.get("target_version_ref"))
        except (TypeError, ValueError):
            state_continuity_verified = False
    if not state_continuity_verified:
        blockers.append("SOURCE_TARGET_STATE_CONTINUITY_NOT_VERIFIED")
    if transition.get("conflict_refs"):
        blockers.append("TRANSITION_CONFLICTS_REQUIRE_COMPETENT_RESOLUTION")
    if evidence_attestations is not None:
        evidence_attestation_results = _consume_signed_evidence_attestations(
            evidence_attestations=evidence_attestations,
            expected_bindings={
                "case_ref": transition.get("transition_ref"),
                "subject_ref": transition.get("subject_ref"),
                "jurisdiction_ref": transition.get("jurisdiction_ref"),
                "operation_ref": transition.get("operation_ref"),
            },
            evidence_refs=transition.get("evidence_refs", []),
            revoked_certificate_sha256=evidence_revoked_certificate_sha256,
            replay_nonces=evidence_replay_nonces if evidence_replay_nonces is not None else set(),
        )
        if not evidence_attestation_results or any(
                result.get("status") != "SIGNED_EVIDENCE_CRYPTOGRAPHICALLY_VALID_UNQUALIFIED"
                for result in evidence_attestation_results):
            blockers.append("TRANSITION_SIGNED_EVIDENCE_REQUIRES_VALID_CONTEXT_BOUND_ATTESTATION")
    authority_review = None
    required_c875 = {"mandate_records", "c675_request", "c675_anchor_verification", "g4q_evidence",
                     "genesis_transition", "origin_authority", "identity", "function", "jurisdiction", "operation"}
    if type(c875_inputs) is dict and not (required_c875 - set(c875_inputs)):
        try:
            from scripts.obsidia_p1_vertical_convergence_v1 import resolve_c875_mandate_chain
            authority_review = resolve_c875_mandate_chain(**c875_inputs)
        except (ImportError, TypeError, ValueError, KeyError):
            authority_review = {"status": "HOLD_NATIVE_C875_REVIEW_FAILED"}
    if type(authority_review) is not dict or authority_review.get("status") != "CANDIDATE_CHAIN_RESOLVED_NOT_ACTIVE":
        blockers.append("NATIVE_C875_AUTHORITY_REVIEW_REQUIRED")
    elif (authority_review.get("resolved_jurisdiction") != transition.get("jurisdiction_ref")
            or authority_review.get("resolved_operation") != transition.get("operation_ref")):
        blockers.append("C875_TRANSITION_SCOPE_MISMATCH")
    policy_review = None
    if type(policy_rule) is dict and type(policy_context) is dict:
        rule = prepare_contextual_rule_candidate(policy_rule)
        if (rule.get("status") == "CANDIDATE_UNQUALIFIED"
                and rule.get("jurisdiction_ref") == transition.get("jurisdiction_ref")
                and rule.get("applicable_scope") == transition.get("operation_ref")
                and set(rule.get("constitutional_refs", [])) & set(transition.get("constitutional_refs", []))
                and policy_context.get("condition_refs") == transition.get("condition_refs")):
            policy_review = consume_contextual_rule_candidate(
                rule=rule, context=policy_context, mode="production")
        else:
            policy_review = {"status": "HOLD", "reason": "TRANSITION_POLICY_SCOPE_MISMATCH"}
    # A contextual-rule match is still only a candidate.  It cannot establish
    # a recognized policy or create an activation path.
    if type(policy_review) is not dict or policy_review.get("evaluation") != "MATCHED":
        blockers.append("APPLICABLE_CONTEXTUAL_POLICY_REVIEW_REQUIRED")
    else:
        blockers.append("CONTEXTUAL_POLICY_ORIGIN_RECOGNITION_REQUIRED")
    article66_review = None
    if transition.get("kind") == "OBLIGATION_MIGRATION":
        article66_review = verify_article66_obligation_migration_candidate(
            transition=transition, source_state=source_state, target_state=target_state)
        if article66_review.get("status") != "OBLIGATION_CONTINUITY_LOCALLY_VERIFIED_UNAUTHENTICATED":
            blockers.append("ARTICLE66_OBLIGATION_CONTINUITY_REVIEW_REQUIRED")
    receipt_body = {
        "schema": "OBSIDIA_GOVERNANCE_TRANSITION_REVIEW_V1",
        "status": "HOLD" if blockers else "VALIDATED_CANDIDATE_NOT_ACTIVATED",
        "transition_ref": transition.get("transition_ref"),
        "transition_sha256": digest,
        "source_state_sha256": transition.get("source_state_sha256"),
        "target_state_sha256": transition.get("target_state_sha256"),
        "state_continuity_verified": state_continuity_verified,
        "authority_review_status": (authority_review or {}).get("status"),
        "authority_review_sha256": (authority_review or {}).get("deterministic_input_sha256"),
        "policy_review_status": (policy_review or {}).get("status"),
        "policy_context_sha256": ((policy_review or {}).get("evaluation_trace") or {}).get("context_sha256"),
        "evidence_attestation_results": evidence_attestation_results,
        "evidence_cryptographically_verified": bool(evidence_attestation_results) and all(
            result.get("cryptographic_signature_valid") is True
            and result.get("status") == "SIGNED_EVIDENCE_CRYPTOGRAPHICALLY_VALID_UNQUALIFIED"
            for result in evidence_attestation_results),
        "evidence_issuer_qualified": False,
        "evidence_facts_verified": False,
        "article66_review": article66_review,
        "blockers": blockers,
        "source_version_preserved": True,
        "activation_performed": False, "activation_authorized": False,
        "execution_authorized": False, "candidate_only": True,
        "replayable": True, "registry_mutated": False,
        "decision_authority": DECISION_AUTHORITY,
    }
    receipt_body["receipt_sha256"] = _canonical_record_sha256(receipt_body)
    return receipt_body


def _canonical_record_sha256(value: dict[str, Any]) -> str:
    """Hash a closed JSON-compatible record using the P1 canonical encoding."""
    if type(value) is not dict:
        raise TypeError("CANONICAL_RECORD_MUST_BE_OBJECT")
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                    ensure_ascii=False, allow_nan=False).encode("utf-8")).hexdigest()


def verify_signed_evidence_candidate(*, bundle: dict[str, Any],
        expected_bindings: dict[str, Any],
        revoked_certificate_sha256: list[str], replay_nonces: set[str],
        now: datetime | None = None) -> dict[str, Any]:
    """Verify a detached signed evidence envelope without trusting its issuer.

    The envelope reuses the native admin/C132 possession verifier. A valid
    signature proves only that the key in the embedded certificate signed the
    bound bytes. This helper never qualifies the issuer or signer, validates
    the underlying fact, admits knowledge, or authorizes an operation.
    Revocation inputs are caller-supplied lab state and are explicitly marked
    unauthenticated; production use still requires a qualified current source.
    """
    hold = {"status": "HOLD", "cryptographic_signature_valid": False,
            "signature_verification_performed": False, "issuer_qualified": False,
            "identity_qualified": False, "facts_verified": False,
            "consent_legally_valid": False, "evidence_admitted": False,
            "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}
    required = {"schema", "verifier_id", "machine_id", "issuer_id",
                "public_key_fingerprint_sha256", "certificate_der_sha256",
                "certificate_der_base64", "scope", "nonce", "issued_at_utc",
                "expires_at_utc", "signature_base64", "signed_payload"}
    if (type(bundle) is not dict or bundle.get("schema") != "P1_SIGNED_EVIDENCE_ATTESTATION_V1"
            or not required.issubset(bundle)
            or type(expected_bindings) is not dict
            or type(revoked_certificate_sha256) is not list
            or any(type(v) is not str or len(v) != 64 for v in revoked_certificate_sha256)
            or type(replay_nonces) is not set):
        return {**hold, "reason": "SIGNED_EVIDENCE_ENVELOPE_OR_LAB_REVOCATION_INPUT_INVALID"}
    try:
        payload = bundle["signed_payload"]
        if type(payload) is not dict:
            raise ValueError("SIGNED_PAYLOAD_OBJECT_REQUIRED")
        signature_ok, signature_reason = (False, "NATIVE_SIGNATURE_VERIFIER_NOT_RUN")
        from scripts.obsidia_p1_admin_cli_v1 import _verify_bundle_signature
        signature_ok, signature_reason = _verify_bundle_signature(bundle)
        from cryptography import x509
        from cryptography.hazmat.primitives import serialization
        cert_der = base64.b64decode(bundle["certificate_der_base64"], validate=True)
        certificate = x509.load_der_x509_certificate(cert_der)
        spki_der = certificate.public_key().public_bytes(
            serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
        signer_spki_sha256 = sha256(spki_der).hexdigest()
        cert_sha256 = sha256(cert_der).hexdigest()
        issued = datetime.fromisoformat(str(bundle["issued_at_utc"]).replace("Z", "+00:00"))
        expires = datetime.fromisoformat(str(bundle["expires_at_utc"]).replace("Z", "+00:00"))
        current = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        if not issued.tzinfo or not expires.tzinfo or not issued <= current < expires:
            return {**hold, "reason": "SIGNED_EVIDENCE_WINDOW_INVALID_OR_EXPIRED",
                    "cryptographic_signature_valid": signature_ok,
                    "signature_verification_performed": True,
                    "signature_reason": signature_reason,
                    "certificate_sha256": cert_sha256,
                    "signer_spki_sha256": signer_spki_sha256}
        if not signature_ok:
            return {**hold, "reason": signature_reason,
                    "signature_verification_performed": True,
                    "certificate_sha256": cert_sha256,
                    "signer_spki_sha256": signer_spki_sha256}
        if (bundle.get("issuer_id") != payload.get("issuer_id")
                or bundle.get("public_key_fingerprint_sha256") != signer_spki_sha256
                or payload.get("issued_at_utc") != bundle.get("issued_at_utc")
                or payload.get("expires_at_utc") != bundle.get("expires_at_utc")
                or payload.get("nonce") != bundle.get("nonce")
                or payload.get("scope") != bundle.get("scope")
                or payload.get("verifier_id") != bundle.get("verifier_id")
                or payload.get("machine_id") != bundle.get("machine_id")):
            return {**hold, "reason": "SIGNED_EVIDENCE_OUTER_BINDING_MISMATCH",
                    "cryptographic_signature_valid": True,
                    "signature_verification_performed": True,
                    "certificate_sha256": cert_sha256,
                    "signer_spki_sha256": signer_spki_sha256}
        if any(payload.get(key) != value for key, value in expected_bindings.items()):
            return {**hold, "reason": "SIGNED_EVIDENCE_CONTEXT_BINDING_MISMATCH",
                    "cryptographic_signature_valid": True,
                    "signature_verification_performed": True,
                    "certificate_sha256": cert_sha256,
                    "signer_spki_sha256": signer_spki_sha256}
        nonce = bundle.get("nonce")
        if type(nonce) is not str or not nonce or nonce in replay_nonces:
            return {**hold, "reason": "SIGNED_EVIDENCE_NONCE_MISSING_OR_REPLAYED",
                    "cryptographic_signature_valid": True,
                    "signature_verification_performed": True,
                    "certificate_sha256": cert_sha256,
                    "signer_spki_sha256": signer_spki_sha256}
        if cert_sha256 in {value.lower() for value in revoked_certificate_sha256}:
            return {**hold, "reason": "SIGNED_EVIDENCE_CERTIFICATE_REVOKED_IN_LAB_SNAPSHOT",
                    "cryptographic_signature_valid": True,
                    "signature_verification_performed": True,
                    "certificate_sha256": cert_sha256,
                    "signer_spki_sha256": signer_spki_sha256,
                    "revocation_snapshot_authenticated": False}
        replay_nonces.add(nonce)
        bundle_sha256 = _canonical_record_sha256(bundle)
        return {"status": "SIGNED_EVIDENCE_CRYPTOGRAPHICALLY_VALID_UNQUALIFIED",
            "reason": None, "bundle_sha256": bundle_sha256,
            "evidence_ref": f"sha256:{bundle_sha256}",
            "cryptographic_signature_valid": True,
            "signature_verification_performed": True,
            "signature_reason": signature_reason,
            "certificate_sha256": cert_sha256,
            "signer_spki_sha256": signer_spki_sha256,
            "issuer_qualified": False, "identity_qualified": False,
            "facts_verified": False, "consent_legally_valid": False,
            "revocation_snapshot_authenticated": False,
            "evidence_admitted": False, "execution_authorized": False,
            "decision_authority": DECISION_AUTHORITY}
    except Exception as exc:
        return {**hold, "reason": f"SIGNED_EVIDENCE_VERIFICATION_ERROR:{type(exc).__name__}",
                "signature_verification_performed": True}


def _consume_signed_evidence_attestations(*, evidence_attestations: list[dict[str, Any]],
        expected_bindings: dict[str, Any], evidence_refs: list[str],
        revoked_certificate_sha256: list[str] | None,
        replay_nonces: set[str]) -> list[dict[str, Any]]:
    if (type(evidence_attestations) is not list or not evidence_attestations
            or type(evidence_refs) is not list
            or type(revoked_certificate_sha256) is not list):
        return [{"status": "HOLD", "reason": "SIGNED_EVIDENCE_AND_REVOCATION_FIXTURE_REQUIRED",
                 "cryptographic_signature_valid": False, "issuer_qualified": False,
                 "facts_verified": False}]
    results = []
    for bundle in evidence_attestations:
        result = verify_signed_evidence_candidate(bundle=bundle,
            expected_bindings=expected_bindings,
            revoked_certificate_sha256=revoked_certificate_sha256,
            replay_nonces=replay_nonces)
        if result.get("evidence_ref") not in evidence_refs:
            result = {**result, "status": "HOLD",
                      "reason": "SIGNED_EVIDENCE_REFERENCE_NOT_BOUND_TO_REVIEW_CANDIDATE"}
        results.append(result)
    return results


def _context_rule_digest(value: dict[str, Any]) -> str:
    body = {key: item for key, item in value.items()
            if key not in {"contract_sha256", "event_sha256"}}
    encoded = json.dumps(body, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=False, allow_nan=False).encode("utf-8")
    return sha256(encoded).hexdigest()


def prepare_contextual_rule_candidate(rule: dict[str, Any]) -> dict[str, Any]:
    """Validate and seal an extensible, non-authorizing contextual-rule contract.

    This is a contract in the existing constitutional jurisdiction organ. It
    does not register a rule in Sigma or confer authority. Predicates use a
    closed data-only language; executable expressions are never accepted.
    """
    if type(rule) is not dict:
        return _hold("CONTEXT_RULE_OBJECT_REQUIRED")
    required = {
        "rule_id", "version", "constitutional_refs", "jurisdiction_ref",
        "applicable_scope", "preconditions", "rights", "duties", "limits",
        "origin_authority_ref", "effect",
    }
    if rule.get("schema") == "OBSIDIA_CONTEXTUAL_RULE_CONTRACT_CANDIDATE_V1":
        if (rule.get("contract_sha256") != _context_rule_digest(rule)
                or rule.get("candidate_only") is not True
                or rule.get("sovereign_authority") is not False
                or rule.get("execution_authorized") is not False
                or rule.get("sigma_registry_mutated") is not False):
            return _hold("CONTEXT_RULE_CANDIDATE_ARTIFACT_INTEGRITY_FAILURE")
        rule = {key: rule[key] for key in required if key in rule}
    if required - set(rule):
        return _hold("CONTEXT_RULE_FIELDS_MISSING", missing=sorted(required - set(rule)))
    if set(rule) - required:
        return _hold("CONTEXT_RULE_FIELDS_UNKNOWN", fields=sorted(set(rule) - required))
    for key in ("rule_id", "version", "jurisdiction_ref", "applicable_scope", "origin_authority_ref"):
        if not _valid_ref(rule.get(key)):
            return _hold("CONTEXT_RULE_REFERENCE_INVALID", field=key)
    refs = rule.get("constitutional_refs")
    if type(refs) is not list or not refs or any(not _valid_ref(item) for item in refs):
        return _hold("CONTEXT_RULE_CONSTITUTIONAL_REFERENCES_INVALID")
    allowed_extensions = {"55-BIS", "55-TER", "55-QUATER", "55-QUINQUIES", "55-SEXIES", "55-SEPTIES"}
    for reference in refs:
        value = str(reference).strip().upper()
        if value.startswith("ARTICLE:"):
            value = value.split(":", 1)[1]
        if value.isdigit():
            valid_reference = 1 <= int(value) <= 99
        else:
            valid_reference = value in allowed_extensions
        if not valid_reference:
            return _hold("CONTEXT_RULE_CONSTITUTIONAL_REFERENCE_UNKNOWN", reference=reference)
    for key in ("rights", "duties", "limits"):
        if type(rule.get(key)) is not list or any(not _valid_ref(item) for item in rule[key]):
            return _hold("CONTEXT_RULE_TERMS_INVALID", field=key)
    normalized_rights = {str(item).strip().upper().replace("-", "_").split(":")[-1]
                         for item in rule["rights"]}
    forbidden = sorted(normalized_rights & _NEVER_GRANTED_RIGHTS)
    effect = str(rule.get("effect", "")).strip().upper()
    if forbidden or effect not in _CONTEXT_RULE_EFFECTS:
        return _hold("CONTEXT_RULE_CONTRADICTS_NON_DELEGABLE_BOUNDARY",
                     forbidden_rights=forbidden, rejected_effect=effect)
    conditions = rule.get("preconditions")
    if type(conditions) is not list:
        return _hold("CONTEXT_RULE_PRECONDITIONS_INVALID")
    normalized_conditions = []
    for item in conditions:
        if type(item) is not dict or set(item) - {"field", "op", "value"}:
            return _hold("CONTEXT_RULE_PREDICATE_INVALID")
        field, op = item.get("field"), str(item.get("op", "")).upper()
        if not _valid_ref(field) or op not in _CONTEXT_RULE_OPERATORS:
            return _hold("CONTEXT_RULE_PREDICATE_INVALID")
        if op in {"EQ", "NEQ", "IN"} and "value" not in item:
            return _hold("CONTEXT_RULE_PREDICATE_VALUE_REQUIRED")
        if op == "IN" and type(item.get("value")) is not list:
            return _hold("CONTEXT_RULE_PREDICATE_IN_REQUIRES_LIST")
        normalized_conditions.append({"field": field, "op": op, **({"value": item["value"]} if "value" in item else {})})
    candidate = {
        "schema": "OBSIDIA_CONTEXTUAL_RULE_CONTRACT_CANDIDATE_V1",
        "status": "CANDIDATE_UNQUALIFIED",
        **{key: rule[key] for key in sorted(required)},
        "preconditions": normalized_conditions,
        "effect": effect,
        "lifecycle_state": "CANDIDATE",
        "candidate_only": True,
        "sovereign_authority": False,
        "execution_authorized": False,
        "sigma_registry_mutated": False,
        "decision_authority": DECISION_AUTHORITY,
    }
    candidate["contract_sha256"] = _context_rule_digest(candidate)
    return candidate


def prepare_contextual_rule_lifecycle_event(*, rule: dict[str, Any], action: str,
                                            event_ref: str, authority_ref: str,
                                            evidence_refs: list[str]) -> dict[str, Any]:
    """Prepare a linked lifecycle event; no rule state or registry is mutated."""
    validated = prepare_contextual_rule_candidate(rule)
    action = str(action).upper()
    if validated.get("status") != "CANDIDATE_UNQUALIFIED":
        return _hold("CONTEXT_RULE_LIFECYCLE_PARENT_INVALID", parent=validated)
    if action not in _CONTEXT_RULE_LIFECYCLE or not _valid_ref(event_ref) or not _valid_ref(authority_ref):
        return _hold("CONTEXT_RULE_LIFECYCLE_FIELDS_INVALID")
    if type(evidence_refs) is not list or not evidence_refs or any(not _valid_ref(ref) for ref in evidence_refs):
        return _hold("CONTEXT_RULE_LIFECYCLE_EVIDENCE_REQUIRED")
    event = {"schema": "OBSIDIA_CONTEXTUAL_RULE_LIFECYCLE_EVENT_CANDIDATE_V1",
             "event_ref": event_ref, "rule_id": validated["rule_id"],
             "parent_contract_sha256": validated["contract_sha256"], "action": action,
             "authority_ref": authority_ref, "evidence_refs": list(evidence_refs),
             "candidate_only": True, "authority_authenticated": False,
             "state_mutated": False, "execution_authorized": False}
    event["event_sha256"] = _context_rule_digest(event)
    return event


def consume_contextual_rule_candidate(*, rule: dict[str, Any], context: dict[str, Any],
                                      mode: str = "production",
                                      lifecycle_events: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Evaluate a contextual contract without granting, executing, or promoting it.

    ``laboratory`` permits a synthetic demonstration of rule matching only;
    its output remains non-sovereign and is not accepted by Sigma/KX108.
    """
    candidate = prepare_contextual_rule_candidate(rule)
    if candidate.get("status") != "CANDIDATE_UNQUALIFIED":
        return {"schema": "OBSIDIA_CONTEXTUAL_RULE_EVALUATION_V1", "status": "HOLD",
                "reason": candidate.get("reason"), "rule_validation": candidate,
                "execution_authorized": False, "candidate_only": True}
    if type(context) is not dict or mode not in {"production", "laboratory"}:
        return _hold("CONTEXT_RULE_CONTEXT_OR_MODE_INVALID")
    if candidate["contract_sha256"] != _context_rule_digest(candidate):
        return _hold("CONTEXT_RULE_INTEGRITY_FAILURE")
    events = lifecycle_events or []
    lifecycle_state = "CANDIDATE"
    for event in events:
        if type(event) is not dict or event.get("rule_id") != candidate["rule_id"]:
            return _hold("CONTEXT_RULE_LIFECYCLE_LINK_MISMATCH")
        if (event.get("parent_contract_sha256") != candidate["contract_sha256"]
                or event.get("event_sha256") != _context_rule_digest(event)
                or event.get("action") not in _CONTEXT_RULE_LIFECYCLE):
            return _hold("CONTEXT_RULE_LIFECYCLE_INTEGRITY_FAILURE")
        lifecycle_state = event["action"]
    if lifecycle_state in {"SUSPEND", "REVOKE", "CONTEST"}:
        return {"schema": "OBSIDIA_CONTEXTUAL_RULE_EVALUATION_V1", "status": "HOLD",
                "reason": "CONTEXT_RULE_LIFECYCLE_REQUIRES_RECOGNIZED_AUTHORITY",
                "lifecycle_state": lifecycle_state, "contract_sha256": candidate["contract_sha256"],
                "execution_authorized": False, "candidate_only": True}
    if context.get("jurisdiction_ref") != candidate["jurisdiction_ref"]:
        return _hold("CONTEXT_RULE_JURISDICTION_MISMATCH", contract_sha256=candidate["contract_sha256"])
    if context.get("scope_ref") != candidate["applicable_scope"]:
        return _hold("CONTEXT_RULE_SCOPE_MISMATCH", contract_sha256=candidate["contract_sha256"])
    try:
        context_sha256 = sha256(json.dumps(
            context, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
            allow_nan=False).encode("utf-8")).hexdigest()
    except (TypeError, ValueError):
        return _hold("CONTEXT_RULE_CONTEXT_NOT_CANONICAL_JSON")

    def lookup(path: str) -> tuple[bool, Any]:
        value: Any = context
        for segment in path.split("."):
            if type(value) is not dict or segment not in value:
                return False, None
            value = value[segment]
        return True, value

    failures = []
    predicate_trace = []
    for condition in candidate["preconditions"]:
        present, actual = lookup(condition["field"])
        op, expected = condition["op"], condition.get("value")
        if op == "EQ":
            passed = present and actual == expected
        elif op == "NEQ":
            passed = present and actual != expected
        elif op == "IN":
            passed = present and actual in expected
        elif op == "PRESENT":
            passed = present
        else:
            passed = not present
        predicate_trace.append({"field": condition["field"], "operator": op,
                                "satisfied": bool(passed)})
        if not passed:
            failures.append(condition["field"])
    if failures:
        return {"schema": "OBSIDIA_CONTEXTUAL_RULE_EVALUATION_V1", "status": "HOLD",
                "reason": "CONTEXT_RULE_PRECONDITION_FAILED", "failed_preconditions": failures,
                "contract_sha256": candidate["contract_sha256"], "execution_authorized": False,
                "evaluation_trace": {"context_sha256": context_sha256,
                                     "predicate_results": predicate_trace},
                "candidate_only": True}
    if mode == "production":
        return {"schema": "OBSIDIA_CONTEXTUAL_RULE_EVALUATION_V1", "status": "HOLD",
                "reason": "CONTEXT_RULE_ORIGIN_AUTHORITY_NOT_RECOGNIZED",
                "origin_authority_ref": candidate["origin_authority_ref"],
                "contract_sha256": candidate["contract_sha256"], "evaluation": "MATCHED",
                "evaluation_trace": {"context_sha256": context_sha256,
                                     "predicate_results": predicate_trace},
                "execution_authorized": False, "candidate_only": True,
                "sigma_registry_mutated": False, "decision_authority": DECISION_AUTHORITY}
    return {"schema": "OBSIDIA_CONTEXTUAL_RULE_EVALUATION_V1",
            "status": "LAB_MATCH_NON_SOVEREIGN", "evaluation": "MATCHED",
            "rule_id": candidate["rule_id"], "effect": candidate["effect"],
            "contract_sha256": candidate["contract_sha256"], "lifecycle_state": lifecycle_state,
            "evaluation_trace": {"context_sha256": context_sha256,
                                 "predicate_results": predicate_trace},
            "laboratory_mode": True, "sovereign_authority": False,
            "execution_authorized": False, "side_effect_performed": False,
            "sigma_registry_mutated": False, "candidate_only": True,
            "decision_authority": DECISION_AUTHORITY}


def _hold(reason: str, **fields: Any) -> dict[str, Any]:
    return {"status": "HOLD", "reason": reason, "candidate_only": True,
            "policy_activated": False, "execution_authorized": False,
            "decision_authority": DECISION_AUTHORITY, **fields}


def _valid_ref(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _finite_number(value: Any) -> bool:
    if type(value) not in (int, float):
        return False
    try:
        return math.isfinite(value)
    except (OverflowError, TypeError):
        return False


def classify_user_function(*, actor_ref: str, usage_classes: list[str], skill_refs: list[str],
                           entitlement_refs: list[str], classification_inputs: dict[str, Any] | None = None) -> dict[str, Any]:
    """Classify usage/functions, skills, and entitlements as separate dimensions.

    No user value, belief, or opinion may be used to assign an operational class.
    This function labels supplied references; it does not infer a permission.
    """
    if not _valid_ref(actor_ref):
        return _hold("ACTOR_REFERENCE_MISSING")
    if (type(usage_classes) is not list or type(skill_refs) is not list
            or type(entitlement_refs) is not list
            or (classification_inputs is not None and type(classification_inputs) is not dict)):
        return _hold("FUNCTION_CLASSIFICATION_FIELDS_INVALID")
    values = classification_inputs or {}
    prohibited = sorted(_PROHIBITED_CLASSIFICATION_INPUTS.intersection(values))
    if prohibited:
        return _hold("HUMAN_VALUE_OR_BELIEF_CLASSIFICATION_FORBIDDEN", rejected_dimensions=prohibited)
    if (not usage_classes or any(not isinstance(v, str) or v not in _USAGE_CLASSES for v in usage_classes)
            or any(not _valid_ref(v) for v in skill_refs + entitlement_refs)):
        return _hold("FUNCTION_SKILL_OR_ENTITLEMENT_REFERENCE_INVALID")
    return {
        "schema": "OBSIDIA_USER_FUNCTION_CLASSIFICATION_CANDIDATE_V1",
        "actor_ref": actor_ref,
        "usage_classes": sorted(set(usage_classes)),
        "skill_refs": sorted(set(skill_refs)),
        "entitlement_refs": sorted(set(entitlement_refs)),
        "dimensions_are_separate": True,
        "human_value_assessed": False,
        "permissions_inferred": False,
        "candidate_only": True,
        "policy_activated": False,
        "decision_authority": DECISION_AUTHORITY,
    }


@dataclass(frozen=True)
class Hat:
    """A role/casquette with its own jurisdiction and explicit rights."""
    function_ref: str
    jurisdiction_ref: str
    rights: tuple[str, ...]
    duties: tuple[str, ...]
    active: bool = True


def select_hat(*, identity_ref: str, hats: list[Hat], function_ref: str,
               jurisdiction_ref: str, operation: str) -> dict[str, Any]:
    """Resolve exactly one active hat; never union rights across functions."""
    if not _valid_ref(identity_ref) or not _valid_ref(operation):
        return _hold("IDENTITY_OR_OPERATION_MISSING")
    if any(not isinstance(h, Hat) for h in hats):
        return _hold("HAT_CONTRACT_INVALID")
    matches = [h for h in hats if h.active and h.function_ref == function_ref
               and h.jurisdiction_ref == jurisdiction_ref]
    if any(not isinstance(h, Hat) or not h.rights or not h.duties
           or any(not _valid_ref(v) for v in h.rights + h.duties) for h in hats):
        return _hold("HAT_CONTRACT_INVALID")
    if len(matches) != 1:
        return _hold("ACTIVE_HAT_MISSING_OR_AMBIGUOUS", matching_hats=len(matches))
    hat = matches[0]
    if operation not in hat.rights:
        return {**_hold("OPERATION_OUTSIDE_SELECTED_HAT"), "selected_function": function_ref,
                "selected_jurisdiction": jurisdiction_ref}
    if operation.upper() in _NEVER_GRANTED_RIGHTS:
        return {**_hold("KX108_OR_CONSTITUENT_AUTHORITY_CANNOT_BE_GRANTED_BY_HAT"),
                "selected_function": function_ref, "selected_jurisdiction": jurisdiction_ref}
    return {
        "status": "CANDIDATE_HAT_MATCH",
        "identity_ref": identity_ref,
        "selected_function": function_ref,
        "selected_jurisdiction": jurisdiction_ref,
        "right": operation,
        "duties": list(hat.duties),
        "rights_union_performed": False,
        "other_hats_consulted_for_permission": False,
        "candidate_only": True,
        "execution_authorized": False,
        "decision_authority": DECISION_AUTHORITY,
    }


def evaluate_information_flow(*, source_jurisdiction: str | None, destination_jurisdiction: str | None,
                              information_class: str, purpose_ref: str | None,
                              flow_grant: str | None, source_obligations: str,
                              destination_entitlement: str | None,
                              source_specific_details_present: bool = True,
                              anonymized: bool = False) -> dict[str, Any]:
    """Fail-closed, per-flow gate for memory/context transfer.

    Anonymization alone does not clear confidentiality. The caller must provide
    a grant, source-obligation result, and destination entitlement for this flow.
    """
    if information_class not in _INFO_CLASSES:
        return _hold("INFORMATION_CLASS_UNKNOWN")
    if not all(_valid_ref(x) for x in (source_jurisdiction, destination_jurisdiction, purpose_ref)):
        return _hold("FLOW_CONTEXT_INCOMPLETE")
    if flow_grant not in {"GRANTED", "DENIED"}:
        return _hold("FLOW_GRANT_UNKNOWN")
    if source_obligations not in {"SATISFIED", "UNSATISFIED"}:
        return _hold("SOURCE_OBLIGATIONS_UNKNOWN")
    if flow_grant == "DENIED" or source_obligations == "UNSATISFIED":
        return {**_hold("INFORMATION_FLOW_DENIED_BY_SOURCE_OR_SUBJECT"),
                "source_jurisdiction": source_jurisdiction, "destination_jurisdiction": destination_jurisdiction}
    if information_class in {"PERSONAL_PRIVATE", "ORGANIZATION_CONFIDENTIAL", "WORK_PRODUCT"} and not _valid_ref(destination_entitlement):
        return _hold("DESTINATION_ENTITLEMENT_MISSING")
    if information_class == "GENERAL_ABSTRACTION" and source_specific_details_present:
        return _hold("ABSTRACTION_CONTAINS_SOURCE_SPECIFIC_DETAILS")
    return {
        "status": "CANDIDATE_FLOW_WITHIN_SCOPE",
        "source_jurisdiction": source_jurisdiction,
        "destination_jurisdiction": destination_jurisdiction,
        "information_class": information_class,
        "purpose_ref": purpose_ref,
        "destination_entitlement_ref": destination_entitlement,
        "anonymization_treated_as_sufficient": False,
        "source_specific_details_present": source_specific_details_present,
        "data_collected": False,
        "persistent_learning_permitted": False,
        "candidate_only": True,
        "execution_authorized": False,
        "decision_authority": DECISION_AUTHORITY,
    }


def prepare_charter_acceptance_candidate(*, charter_ref: str, charter_version: str,
                                         charter_sha256: str, actor_ref: str,
                                         acting_function_ref: str, jurisdiction_ref: str,
                                         rights: list[str], duties: list[str], limits: list[str],
                                         consequence_refs: list[str],
                                         acceptance_evidence_ref: str | None = None) -> dict[str, Any]:
    """Bind a charter acceptance request to one exact version without claiming assent.

    The legal companion says that a later charter version is not automatically
    accepted. This envelope prepares the exact candidate reference only; it
    does not authenticate a signature, establish legal capacity, or grant access.
    """
    if not all(_valid_ref(v) for v in (charter_ref, charter_version, actor_ref,
                                       acting_function_ref, jurisdiction_ref)):
        return _hold("CHARTER_IDENTITY_VERSION_OR_SCOPE_MISSING")
    if not _valid_ref(charter_sha256) or len(charter_sha256) != 64:
        return _hold("CHARTER_CONTENT_SHA256_INVALID")
    try:
        int(charter_sha256, 16)
    except ValueError:
        return _hold("CHARTER_CONTENT_SHA256_INVALID")
    groups = {"rights": rights, "duties": duties, "limits": limits,
              "consequence_refs": consequence_refs}
    for field, values in groups.items():
        if type(values) is not list or any(not _valid_ref(value) for value in values):
            return _hold("CHARTER_SCOPE_FIELDS_INVALID", field=field)
    if not rights or not duties or not limits or not consequence_refs:
        return _hold("CHARTER_RIGHTS_DUTIES_LIMITS_AND_CONSEQUENCES_REQUIRED")
    if acceptance_evidence_ref is not None and not _valid_ref(acceptance_evidence_ref):
        return _hold("CHARTER_ACCEPTANCE_EVIDENCE_REFERENCE_INVALID")
    return {
        "schema": "OBSIDIA_CHARTER_ACCEPTANCE_CANDIDATE_V1",
        "status": ("ACCEPTANCE_EVIDENCE_UNVERIFIED" if acceptance_evidence_ref
                   else "ACCEPTANCE_EVIDENCE_PENDING"),
        "charter_ref": charter_ref, "charter_version": charter_version,
        "charter_sha256": charter_sha256.lower(), "actor_ref": actor_ref,
        "acting_function_ref": acting_function_ref,
        "jurisdiction_ref": jurisdiction_ref,
        "rights": sorted(set(rights)), "duties": sorted(set(duties)),
        "limits": sorted(set(limits)),
        "consequence_refs": sorted(set(consequence_refs)),
        "acceptance_evidence_ref": acceptance_evidence_ref,
        "acceptance_authenticated": False,
        "legal_capacity_verified": False,
        "legally_binding_acceptance": False,
        "prior_version_acceptance_inherited": False,
        "access_granted": False, "execution_authorized": False,
        "candidate_only": True, "decision_authority": DECISION_AUTHORITY,
    }


def prepare_individual_rights_request(*, actor_ref: str, acting_function_ref: str,
                                     jurisdiction_ref: str, request_kind: str,
                                     target_refs: list[str], evidence_refs: list[str],
                                     lawful_retention_state: str = "UNKNOWN") -> dict[str, Any]:
    """Prepare a candidate request under Constitution article 57; perform no action.

    The French-law companion requires use-specific review. A request is not a
    legal finding that the claimant is entitled to the requested result.
    """
    if not all(_valid_ref(v) for v in (actor_ref, acting_function_ref, jurisdiction_ref)):
        return _hold("INDIVIDUAL_RIGHTS_REQUEST_CONTEXT_MISSING")
    if request_kind not in _USER_RIGHT_REQUESTS:
        return _hold("INDIVIDUAL_RIGHTS_REQUEST_KIND_UNKNOWN")
    for field, values in (("target_refs", target_refs), ("evidence_refs", evidence_refs)):
        if type(values) is not list or any(not _valid_ref(value) for value in values):
            return _hold("INDIVIDUAL_RIGHTS_REQUEST_REFERENCES_INVALID", field=field)
    if not target_refs:
        return _hold("INDIVIDUAL_RIGHTS_REQUEST_TARGET_MISSING")
    if lawful_retention_state not in {"UNKNOWN", "REVIEWED", "NOT_APPLICABLE"}:
        return _hold("LAWFUL_RETENTION_STATE_INVALID")
    treatment = {
        "LIBERTE_COGNITIVE": "PENDING_COMPETENT_REVIEW",
        "LIBERTE_CONVICTION": "PENDING_COMPETENT_REVIEW",
        "CONFIDENTIALITE": "PENDING_JURISDICTIONAL_REVIEW",
        "CONSENTEMENT": "PENDING_EXACT_SCOPE_REVIEW",
        "INFORMATION": "PENDING_AUTHORIZED_RESPONSE",
        "CONTESTATION": "PENDING_COMPETENT_REVIEW",
        "SUSPENSION": "PENDING_JURISDICTIONAL_REVIEW",
        "CONTRIBUTION": "PASSIVE_SIGNAL_ONLY",
        "RECTIFICATION": "PENDING_VERIFIED_CORRECTION_PROCESS",
        "OUBLI": ("PENDING_RETENTION_AND_RIGHTS_REVIEW"
                    if lawful_retention_state == "UNKNOWN"
                    else "PENDING_AUTHORIZED_ERASURE_PROCESS"),
        "PORTABILITE": "PENDING_SCOPE_AND_RIGHTS_REVIEW",
        "RETRAIT": "PENDING_SERVICE_EXIT_PROCESS",
    }[request_kind]
    return {
        "schema": "OBSIDIA_INDIVIDUAL_RIGHTS_REQUEST_CANDIDATE_V1",
        "status": "REQUEST_RECORDED_CANDIDATE",
        "actor_ref": actor_ref, "acting_function_ref": acting_function_ref,
        "jurisdiction_ref": jurisdiction_ref, "request_kind": request_kind,
        "target_refs": sorted(set(target_refs)),
        "evidence_refs": sorted(set(evidence_refs)),
        "lawful_retention_state": lawful_retention_state,
        "treatment_state": treatment,
        "entitlement_determined": False,
        "request_executed": False,
        "data_changed": False,
        "access_closed": False,
        "appeal_resolved": False,
        "execution_authorized": False,
        "candidate_only": True, "decision_authority": DECISION_AUTHORITY,
    }


def prepare_charter_compatibility_candidate(*, charter_ref: str, jurisdiction_ref: str,
                                            declared_right_refs: list[str],
                                            excluded_fundamental_right_refs: list[str],
                                            potential_invariant_derogation_refs: list[str]) -> dict[str, Any]:
    """Flag explicit candidate conflicts with Articles 57, 70 and 76.

    This is a conservative signal only: absence of a declared conflict does not
    prove that a complete charter is compatible, and no legal determination or
    acceptance follows from this contract.
    """
    if not all(_valid_ref(v) for v in (charter_ref, jurisdiction_ref)):
        return _hold("CHARTER_COMPATIBILITY_CONTEXT_MISSING")
    groups = {
        "declared_right_refs": declared_right_refs,
        "excluded_fundamental_right_refs": excluded_fundamental_right_refs,
        "potential_invariant_derogation_refs": potential_invariant_derogation_refs,
    }
    for field, values in groups.items():
        if type(values) is not list or any(not _valid_ref(v) for v in values):
            return _hold("CHARTER_COMPATIBILITY_REFERENCES_INVALID", field=field)
    protected = {f"constitutional-right:{name.lower()}" for name in _USER_RIGHT_REQUESTS}
    unknown_exclusions = sorted(set(excluded_fundamental_right_refs) - protected)
    if unknown_exclusions:
        return _hold("CHARTER_EXCLUDED_RIGHT_REFERENCE_UNKNOWN", references=unknown_exclusions)
    conflicts = sorted(set(excluded_fundamental_right_refs) & protected)
    if conflicts:
        status = "REVIEW_REQUIRED_POTENTIAL_ARTICLE_70_CONFLICT"
    elif potential_invariant_derogation_refs:
        status = "REVIEW_REQUIRED_POTENTIAL_ARTICLE_76_CONFLICT"
    else:
        status = "COMPATIBILITY_NOT_DEMONSTRATED_COMPLETE_SCOPE_REQUIRED"
    return {
        "schema": "OBSIDIA_CHARTER_COMPATIBILITY_CANDIDATE_V1",
        "status": status,
        "charter_ref": charter_ref,
        "jurisdiction_ref": jurisdiction_ref,
        "declared_right_refs": sorted(set(declared_right_refs)),
        "excluded_fundamental_right_refs": conflicts,
        "potential_invariant_derogation_refs": sorted(set(potential_invariant_derogation_refs)),
        "complete_charter_scope_verified": False,
        "constitutional_compatibility_established": False,
        "legal_determination_made": False,
        "acceptance_authenticated": False,
        "access_granted": False,
        "execution_authorized": False,
        "candidate_only": True,
        "decision_authority": DECISION_AUTHORITY,
    }


def prepare_serious_harm_response_candidate(*, event_ref: str, jurisdiction_ref: str,
                                            evidence_refs: list[str], victim_protection_ref: str,
                                            lawful_preservation_basis_ref: str,
                                            competent_reporting_route_ref: str,
                                            autonomous_surveillance_requested: bool = False,
                                            autonomous_pursuit_requested: bool = False,
                                            autonomous_sanction_requested: bool = False) -> dict[str, Any]:
    """Prepare an Article 94 review envelope; perform no surveillance/reporting.

    The route and preservation basis are references supplied for later
    competent review, not proof that disclosure or preservation is lawful.
    """
    if any(type(flag) is not bool for flag in (
            autonomous_surveillance_requested, autonomous_pursuit_requested,
            autonomous_sanction_requested)):
        return _hold("SERIOUS_HARM_CONTROL_FLAGS_INVALID")
    if autonomous_surveillance_requested or autonomous_pursuit_requested or autonomous_sanction_requested:
        return _hold("AUTONOMOUS_SURVEILLANCE_PURSUIT_OR_SANCTION_FORBIDDEN")
    if not all(_valid_ref(v) for v in (event_ref, jurisdiction_ref, victim_protection_ref,
                                       lawful_preservation_basis_ref, competent_reporting_route_ref)):
        return _hold("SERIOUS_HARM_REVIEW_REFERENCES_MISSING")
    if type(evidence_refs) is not list or any(not _valid_ref(v) for v in evidence_refs):
        return _hold("SERIOUS_HARM_EVIDENCE_REFERENCES_INVALID")
    return {
        "schema": "OBSIDIA_SERIOUS_HARM_RESPONSE_CANDIDATE_V1",
        "status": "COMPETENT_REVIEW_REQUIRED",
        "event_ref": event_ref, "jurisdiction_ref": jurisdiction_ref,
        "evidence_refs": sorted(set(evidence_refs)),
        "victim_protection_ref": victim_protection_ref,
        "lawful_preservation_basis_ref": lawful_preservation_basis_ref,
        "competent_reporting_route_ref": competent_reporting_route_ref,
        "references_verified": False,
        "external_report_sent": False,
        "evidence_preserved": False,
        "criminal_responsibility_determined": False,
        "surveillance_enabled": False,
        "pursuit_started": False,
        "sanction_selected": False,
        "candidate_only": True, "execution_authorized": False,
        "decision_authority": DECISION_AUTHORITY,
    }


_C875_REVIEW_OPERATIONS = {
    "OBSIDIA_INDIVIDUAL_RIGHTS_REQUEST_CANDIDATE_V1": "REVIEW_INDIVIDUAL_RIGHTS_REQUEST",
    "OBSIDIA_SERIOUS_HARM_RESPONSE_CANDIDATE_V1": "REVIEW_SERIOUS_HARM_RESPONSE",
    "OBSIDIA_ARTICLE5_PROHIBITION_REVIEW_CANDIDATE_V1": "REVIEW_CONSTITUTIONAL_PROHIBITION",
    "OBSIDIA_ENHANCED_TRACEABILITY_CANDIDATE_V1": "REVIEW_ENHANCED_TRACEABILITY",
    "OBSIDIA_CHARTER_ACCEPTANCE_CANDIDATE_V1": "REVIEW_CHARTER_ACCEPTANCE",
    "OBSIDIA_CHARTER_COMPATIBILITY_CANDIDATE_V1": "REVIEW_CHARTER_COMPATIBILITY",
    "OBSIDIA_ARTICLE_43_ANTI_CORRUPTION_REVIEW_CANDIDATE_V1": "REVIEW_ANTI_CORRUPTION_EVIDENCE",
    "OBSIDIA_ARTICLE_49_INDEPENDENT_BENEFIT_REVIEW_CANDIDATE_V1": "REVIEW_BENEFIT_COMPARISON",
}


def route_constitutional_review_to_c875(*, review_candidate: dict[str, Any],
        c875_inputs: dict[str, Any],
        evidence_attestations: list[dict[str, Any]] | None = None,
        evidence_revoked_certificate_sha256: list[str] | None = None,
        evidence_replay_nonces: set[str] | None = None) -> dict[str, Any]:
    """Resolve the native reviewer for a rights or serious-harm review candidate.

    This connects existing Caisson producers to C875. It does not authenticate
    the request/evidence, send an external report, decide an entitlement, or
    open a HOLD. A C875 result remains candidate and non-authorizing.
    """
    base = {"schema": "OBSIDIA_C875_REVIEW_ROUTE_RESULT_V1", "candidate_only": True,
            "request_authenticated": False, "evidence_authenticated": False,
            "evidence_cryptographically_verified": False,
            "evidence_attestation_results": [], "evidence_issuer_qualified": False,
            "evidence_facts_verified": False,
            "external_report_sent": False, "entitlement_determined": False,
            "finding_established": False, "sanction_selected": False,
            "benefit_established": False, "proposal_accepted": False,
            "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}
    if type(review_candidate) is not dict or type(c875_inputs) is not dict:
        return {**base, "status": "HOLD", "reason": "C875_REVIEW_INPUTS_REQUIRED"}
    schema = review_candidate.get("schema")
    operation = _C875_REVIEW_OPERATIONS.get(schema)
    acceptable_statuses = {
        "OBSIDIA_INDIVIDUAL_RIGHTS_REQUEST_CANDIDATE_V1": {"REQUEST_RECORDED_CANDIDATE"},
        "OBSIDIA_SERIOUS_HARM_RESPONSE_CANDIDATE_V1": {"COMPETENT_REVIEW_REQUIRED"},
        "OBSIDIA_ARTICLE5_PROHIBITION_REVIEW_CANDIDATE_V1": {
            "CONTEXTUAL_POLICY_REVIEW_REQUIRED", "HOLD_CONTEXTUAL_POLICY_MISSING"},
        "OBSIDIA_ENHANCED_TRACEABILITY_CANDIDATE_V1": {"REVIEW_REQUIRED_NOT_ENABLED"},
        "OBSIDIA_CHARTER_ACCEPTANCE_CANDIDATE_V1": {
            "ACCEPTANCE_EVIDENCE_PENDING", "ACCEPTANCE_EVIDENCE_UNVERIFIED"},
        "OBSIDIA_CHARTER_COMPATIBILITY_CANDIDATE_V1": {
            "REVIEW_REQUIRED_POTENTIAL_ARTICLE_70_CONFLICT",
            "REVIEW_REQUIRED_POTENTIAL_ARTICLE_76_CONFLICT",
            "COMPATIBILITY_NOT_DEMONSTRATED_COMPLETE_SCOPE_REQUIRED"},
        "OBSIDIA_ARTICLE_43_ANTI_CORRUPTION_REVIEW_CANDIDATE_V1": {
            "ANTI_CORRUPTION_EVIDENCE_AND_COMPETENT_REVIEW_REQUIRED"},
        "OBSIDIA_ARTICLE_49_INDEPENDENT_BENEFIT_REVIEW_CANDIDATE_V1": {
            "INDEPENDENT_REVIEW_REFERENCES_BOUND_NOT_DECIDED"},
    }.get(schema, set())
    if operation is None:
        return {**base, "status": "HOLD", "reason": "C875_REVIEW_CANDIDATE_SCHEMA_UNSUPPORTED"}
    jurisdiction = review_candidate.get("jurisdiction_ref")
    if (review_candidate.get("status") not in acceptable_statuses
            or not _valid_ref(jurisdiction)
            or c875_inputs.get("operation") != operation
            or c875_inputs.get("jurisdiction") != jurisdiction):
        return {**base, "status": "HOLD", "reason": "C875_REVIEW_OPERATION_OR_JURISDICTION_MISMATCH"}
    evidence_results: list[dict[str, Any]] = []
    if evidence_attestations is not None:
        case_ref = (review_candidate.get("incident_ref") or review_candidate.get("event_ref")
                    or review_candidate.get("representation_ref") or review_candidate.get("charter_ref"))
        evidence_results = _consume_signed_evidence_attestations(
            evidence_attestations=evidence_attestations,
            expected_bindings={"case_ref": case_ref, "jurisdiction_ref": jurisdiction,
                               "operation_ref": operation},
            evidence_refs=review_candidate.get("evidence_refs", []),
            revoked_certificate_sha256=evidence_revoked_certificate_sha256,
            replay_nonces=evidence_replay_nonces if evidence_replay_nonces is not None else set())
        if (not evidence_results or any(
                result.get("status") != "SIGNED_EVIDENCE_CRYPTOGRAPHICALLY_VALID_UNQUALIFIED"
                for result in evidence_results)):
            return {**base, "status": "HOLD", "reason": "C875_SIGNED_EVIDENCE_INVALID_OR_UNBOUND",
                    "evidence_attestation_results": evidence_results}
    if schema == "OBSIDIA_ARTICLE5_PROHIBITION_REVIEW_CANDIDATE_V1":
        candidate_integrity = verify_article5_prohibition_review_candidate(review_candidate)
        if candidate_integrity.get("status") != "LOCAL_INTEGRITY_VERIFIED_UNAUTHENTICATED":
            return {**base, "status": "HOLD", "reason": "C875_ARTICLE5_REVIEW_CANDIDATE_INVALID",
                    "candidate_integrity": candidate_integrity}
    if schema == "OBSIDIA_INDIVIDUAL_RIGHTS_REQUEST_CANDIDATE_V1":
        refs_ok = (all(_valid_ref(review_candidate.get(k)) for k in
                       ("actor_ref", "acting_function_ref", "jurisdiction_ref"))
                   and review_candidate.get("request_kind") in _USER_RIGHT_REQUESTS
                   and type(review_candidate.get("target_refs")) is list
                   and bool(review_candidate.get("target_refs"))
                   and all(_valid_ref(v) for v in review_candidate.get("target_refs", []))
                   and type(review_candidate.get("evidence_refs")) is list
                   and all(_valid_ref(v) for v in review_candidate.get("evidence_refs", [])))
        non_authorizing = all(review_candidate.get(k) is False for k in
                              ("entitlement_determined", "request_executed", "data_changed",
                               "access_closed", "appeal_resolved", "execution_authorized"))
        if not (refs_ok and non_authorizing and review_candidate.get("candidate_only") is True):
            return {**base, "status": "HOLD", "reason": "C875_INDIVIDUAL_RIGHTS_CANDIDATE_INVALID"}
    if schema == "OBSIDIA_SERIOUS_HARM_RESPONSE_CANDIDATE_V1":
        refs_ok = (all(_valid_ref(review_candidate.get(k)) for k in
                       ("event_ref", "jurisdiction_ref", "victim_protection_ref",
                        "lawful_preservation_basis_ref", "competent_reporting_route_ref"))
                   and type(review_candidate.get("evidence_refs")) is list
                   and all(_valid_ref(v) for v in review_candidate.get("evidence_refs", [])))
        non_authorizing = all(review_candidate.get(k) is False for k in
                              ("references_verified", "external_report_sent", "evidence_preserved",
                               "criminal_responsibility_determined", "surveillance_enabled",
                               "pursuit_started", "sanction_selected", "execution_authorized"))
        if not (refs_ok and non_authorizing and review_candidate.get("candidate_only") is True):
            return {**base, "status": "HOLD", "reason": "C875_SERIOUS_HARM_CANDIDATE_INVALID"}
    if schema == "OBSIDIA_ENHANCED_TRACEABILITY_CANDIDATE_V1":
        refs_ok = (all(_valid_ref(review_candidate.get(k)) for k in
                       ("operation_ref", "jurisdiction_ref", "justification_ref", "reassessment_ref"))
                   and type(review_candidate.get("scope_refs")) is list
                   and bool(review_candidate.get("scope_refs"))
                   and all(_valid_ref(v) for v in review_candidate.get("scope_refs", []))
                   and type(review_candidate.get("proportionality_evidence_refs")) is list
                   and bool(review_candidate.get("proportionality_evidence_refs"))
                   and all(_valid_ref(v) for v in review_candidate.get("proportionality_evidence_refs", []))
                   and (review_candidate.get("identity_disclosure_basis_ref") is None
                        or _valid_ref(review_candidate.get("identity_disclosure_basis_ref"))))
        non_authorizing = all(review_candidate.get(k) is False for k in
                              ("references_verified", "traceability_enabled", "identity_disclosed",
                               "privacy_rights_removed", "execution_authorized"))
        if not (refs_ok and non_authorizing and review_candidate.get("candidate_only") is True):
            return {**base, "status": "HOLD", "reason": "C875_TRACEABILITY_CANDIDATE_INVALID"}
    if schema == "OBSIDIA_CHARTER_ACCEPTANCE_CANDIDATE_V1":
        ref_fields = ("charter_ref", "charter_version", "charter_sha256", "actor_ref",
                      "acting_function_ref", "jurisdiction_ref")
        list_fields = ("rights", "duties", "limits", "consequence_refs")
        refs_ok = (all(_valid_ref(review_candidate.get(k)) for k in ref_fields)
                   and len(review_candidate.get("charter_sha256", "")) == 64
                   and all(char in "0123456789abcdefABCDEF"
                           for char in review_candidate.get("charter_sha256", ""))
                   and all(type(review_candidate.get(k)) is list
                           and bool(review_candidate[k])
                           and all(_valid_ref(v) for v in review_candidate[k]) for k in list_fields)
                   and (review_candidate.get("acceptance_evidence_ref") is None
                        or _valid_ref(review_candidate.get("acceptance_evidence_ref"))))
        non_authorizing = all(review_candidate.get(k) is False for k in
                              ("acceptance_authenticated", "legal_capacity_verified",
                               "legally_binding_acceptance", "prior_version_acceptance_inherited",
                               "access_granted", "execution_authorized"))
        if not (refs_ok and non_authorizing and review_candidate.get("candidate_only") is True):
            return {**base, "status": "HOLD", "reason": "C875_CHARTER_ACCEPTANCE_CANDIDATE_INVALID"}
    if schema == "OBSIDIA_CHARTER_COMPATIBILITY_CANDIDATE_V1":
        ref_fields = ("charter_ref", "jurisdiction_ref")
        list_fields = ("declared_right_refs", "excluded_fundamental_right_refs",
                       "potential_invariant_derogation_refs")
        refs_ok = (all(_valid_ref(review_candidate.get(k)) for k in ref_fields)
                   and all(type(review_candidate.get(k)) is list
                           and all(_valid_ref(v) for v in review_candidate[k]) for k in list_fields))
        non_authorizing = all(review_candidate.get(k) is False for k in
                              ("complete_charter_scope_verified", "constitutional_compatibility_established",
                               "legal_determination_made", "acceptance_authenticated", "access_granted",
                               "execution_authorized"))
        if not (refs_ok and non_authorizing and review_candidate.get("candidate_only") is True):
            return {**base, "status": "HOLD", "reason": "C875_CHARTER_COMPATIBILITY_CANDIDATE_INVALID"}
    if schema == "OBSIDIA_ARTICLE_43_ANTI_CORRUPTION_REVIEW_CANDIDATE_V1":
        body = {key: value for key, value in review_candidate.items() if key != "candidate_sha256"}
        refs_ok = (review_candidate.get("candidate_sha256") == _candidate_record_sha256(body)
                   and all(_valid_ref(review_candidate.get(key)) for key in
                           ("incident_ref", "reporter_ref", "source_ref", "jurisdiction_ref"))
                   and type(review_candidate.get("evidence_refs")) is list
                   and bool(review_candidate["evidence_refs"])
                   and all(_valid_ref(ref) for ref in review_candidate["evidence_refs"])
                   and type(review_candidate.get("provenance_refs")) is list
                   and bool(review_candidate["provenance_refs"])
                   and all(_valid_ref(ref) for ref in review_candidate["provenance_refs"]))
        non_authorizing = all(review_candidate.get(key) is False for key in
                              ("evidence_authenticated", "finding_established", "fault_assigned",
                               "legal_violation_determined", "sanction_selected", "execution_authorized"))
        if not (refs_ok and non_authorizing and review_candidate.get("candidate_only") is True):
            return {**base, "status": "HOLD", "reason": "C875_ARTICLE43_CANDIDATE_INVALID"}
    if schema == "OBSIDIA_ARTICLE_49_INDEPENDENT_BENEFIT_REVIEW_CANDIDATE_V1":
        consumed = consume_article49_independent_benefit_review_candidate(candidate=review_candidate)
        if (consumed.get("status") != "INDEPENDENT_REVIEW_BINDING_CONSUMED_EVIDENCE_REVIEW_REQUIRED"
                or review_candidate.get("jurisdiction_ref") != jurisdiction
                or review_candidate.get("benefit_established") is not False
                or review_candidate.get("proposal_accepted") is not False
                or review_candidate.get("execution_authorized") is not False):
            return {**base, "status": "HOLD", "reason": "C875_ARTICLE49_CANDIDATE_INVALID",
                    "candidate_integrity_review": consumed}
    normalized_c875_inputs = dict(c875_inputs)
    review_time = normalized_c875_inputs.get("now")
    if isinstance(review_time, str):
        try:
            parsed_review_time = datetime.fromisoformat(review_time.replace("Z", "+00:00"))
        except ValueError:
            return {**base, "status": "HOLD", "reason": "C875_REVIEW_TIME_INVALID"}
        if parsed_review_time.tzinfo is None or parsed_review_time.utcoffset() is None:
            return {**base, "status": "HOLD", "reason": "C875_REVIEW_TIMEZONE_REQUIRED"}
        normalized_c875_inputs["now"] = parsed_review_time
    elif review_time is not None and (not isinstance(review_time, datetime)
                                      or review_time.tzinfo is None
                                      or review_time.utcoffset() is None):
        return {**base, "status": "HOLD", "reason": "C875_REVIEW_TIMEZONE_REQUIRED"}
    try:
        from scripts.obsidia_p1_vertical_convergence_v1 import resolve_c875_mandate_chain
        resolution = resolve_c875_mandate_chain(**normalized_c875_inputs)
    except (TypeError, ValueError, KeyError) as exc:
        return {**base, "status": "HOLD", "reason": f"C875_REVIEW_RESOLUTION_ERROR:{type(exc).__name__}"}
    if (resolution.get("schema") != "OBSIDIA_C875_MANDATE_RESOLUTION_V1"
            or resolution.get("status") != "CANDIDATE_CHAIN_RESOLVED_NOT_ACTIVE"
            or resolution.get("resolved_jurisdiction") != jurisdiction
            or resolution.get("resolved_operation") != operation
            or operation not in resolution.get("resolved_rights", [])
            or resolution.get("authority_granted") is not False
            or not _valid_ref(resolution.get("deterministic_input_sha256"))):
        return {**base, "status": "HOLD", "reason": "C875_COMPETENT_REVIEW_AUTHORITY_UNRESOLVED",
                "c875_resolution": resolution}
    request_hash = sha256(json.dumps(review_candidate, sort_keys=True, separators=(",", ":"),
                            ensure_ascii=False, allow_nan=False).encode("utf-8")).hexdigest()
    route = {**base, "status": "REVIEW_ROUTED_CANDIDATE_NOT_DECIDED",
        "review_candidate_schema": schema, "review_candidate_sha256": request_hash,
        "jurisdiction_ref": jurisdiction, "operation_ref": operation,
        "mandate_ref": resolution.get("mandate_id"),
        "c875_input_sha256": resolution["deterministic_input_sha256"],
        "evidence_attestation_results": evidence_results,
        "evidence_cryptographically_verified": bool(evidence_results) and all(
            result.get("cryptographic_signature_valid") is True
            and result.get("status") == "SIGNED_EVIDENCE_CRYPTOGRAPHICALLY_VALID_UNQUALIFIED"
            for result in evidence_results),
        "recognized_authority": False, "authorizing": False}
    route["route_sha256"] = sha256(json.dumps(route, sort_keys=True, separators=(",", ":"),
                                    ensure_ascii=False, allow_nan=False).encode("utf-8")).hexdigest()
    return route


def prepare_enhanced_traceability_candidate(*, operation_ref: str, jurisdiction_ref: str,
                                            justification_ref: str, scope_refs: list[str],
                                            proportionality_evidence_refs: list[str],
                                            reassessment_ref: str,
                                            identity_disclosure_basis_ref: str | None = None) -> dict[str, Any]:
    """Prepare narrowly scoped Article 96 traceability without enabling it."""
    if not all(_valid_ref(v) for v in (operation_ref, jurisdiction_ref, justification_ref,
                                       reassessment_ref)):
        return _hold("ENHANCED_TRACEABILITY_JUSTIFICATION_SCOPE_OR_REVIEW_MISSING")
    for field, values in (("scope_refs", scope_refs),
                          ("proportionality_evidence_refs", proportionality_evidence_refs)):
        if type(values) is not list or not values or any(not _valid_ref(v) for v in values):
            return _hold("ENHANCED_TRACEABILITY_EVIDENCE_INCOMPLETE", field=field)
    if identity_disclosure_basis_ref is not None and not _valid_ref(identity_disclosure_basis_ref):
        return _hold("IDENTITY_DISCLOSURE_BASIS_REFERENCE_INVALID")
    return {
        "schema": "OBSIDIA_ENHANCED_TRACEABILITY_CANDIDATE_V1",
        "status": "REVIEW_REQUIRED_NOT_ENABLED",
        "operation_ref": operation_ref, "jurisdiction_ref": jurisdiction_ref,
        "justification_ref": justification_ref, "scope_refs": sorted(set(scope_refs)),
        "proportionality_evidence_refs": sorted(set(proportionality_evidence_refs)),
        "reassessment_ref": reassessment_ref,
        "identity_disclosure_basis_ref": identity_disclosure_basis_ref,
        "references_verified": False,
        "traceability_enabled": False,
        "identity_disclosed": False,
        "privacy_rights_removed": False,
        "candidate_only": True, "execution_authorized": False,
        "decision_authority": DECISION_AUTHORITY,
    }
def minimal_context_view(context: dict[str, Any]) -> dict[str, Any]:
    """Return only allowlisted context references; reject location/surveillance inputs."""
    if type(context) is not dict:
        return _hold("CONTEXT_NOT_OBJECT")
    extra = sorted(set(context) - _MINIMAL_CONTEXT_FIELDS)
    if extra:
        return _hold("CONTEXT_FIELDS_OUTSIDE_MINIMUM_SCOPE", rejected_fields=extra)
    if not all(_valid_ref(context.get(k)) for k in _MINIMAL_CONTEXT_FIELDS):
        return _hold("MINIMAL_CONTEXT_REFERENCE_MISSING")
    return {"status": "CANDIDATE_MINIMAL_CONTEXT", "context": dict(context),
            "personal_data_collected": False, "location_surveillance_enabled": False,
            "candidate_only": True, "execution_authorized": False,
            "decision_authority": DECISION_AUTHORITY}


def prepare_constitutional_context(context: dict[str, Any] | None, *,
                                   required_scope: str) -> dict[str, Any]:
    """Validate the common context envelope without turning it into a ticket.

    A missing envelope is accepted only for the bridge's fixed anonymous,
    untrusted-observation operation. All other scopes require every reference
    dimension; the result remains structurally valid but unqualified.
    """
    public_scope = "PUBLIC_ANONYMOUS_UNTRUSTED_INGEST"
    if type(context) is dict and context.get("schema") == "OBSIDIA_CONSTITUTIONAL_CONTEXT_CANDIDATE_V1":
        # Candidate envelopes are passed from the bridge to the caisson and may
        # be revalidated at that consumer boundary. Reuse only the closed input
        # dimensions; never trust derived qualification/permission fields.
        if context.get("status") == "PUBLIC_UNTRUSTED_SCOPE_BOUND":
            fixed = prepare_constitutional_context(None, required_scope=required_scope)
            if required_scope != public_scope or any(
                    context.get(k) != fixed.get(k) for k in (
                        "scope", "actor_ref", "requested_action_ref", "capability_ref",
                        "information_class", "identity_state")):
                return _hold("PUBLIC_CONTEXT_SCOPE_MISMATCH", required_scope=required_scope)
            return fixed
        if context.get("status") == "CONTEXT_STRUCTURE_VALID_UNQUALIFIED":
            if not _TRANSACTION_CONTEXT_FIELDS.issubset(context):
                return _hold("CONSTITUTIONAL_CONTEXT_SCHEMA_MISMATCH",
                             missing_fields=sorted(_TRANSACTION_CONTEXT_FIELDS - set(context)),
                             required_scope=required_scope)
            context = {key: context[key] for key in _TRANSACTION_CONTEXT_FIELDS}
    if context is None:
        if required_scope != public_scope:
            return _hold("CONSTITUTIONAL_CONTEXT_REQUIRED", required_scope=required_scope)
        return {
            "schema": "OBSIDIA_CONSTITUTIONAL_CONTEXT_CANDIDATE_V1",
            "status": "PUBLIC_UNTRUSTED_SCOPE_BOUND",
            "scope": public_scope,
            "actor_ref": "actor:anonymous",
            "declared_identity_ref": None,
            "identity_state": "NOT_REQUIRED_FOR_PUBLIC_UNTRUSTED_INGEST",
            "identity_evidence_refs": [],
            "function_ref": "function:public_observation",
            "active_hat_ref": "hat:public_observation",
            "jurisdiction_ref": "jurisdiction:public_input_boundary",
            "domain_ref": "domain:unclassified",
            "requested_action_ref": "action:observe_untrusted_only",
            "capability_ref": "capability:caisson_ingest_only",
            "habilitation_ref": None,
            "provenance_ref": "provenance:untrusted_input",
            "information_class": "UNKNOWN_UNTRUSTED",
            "purpose_ref": "purpose:provisional_observation",
            "obligation_refs": ["obligation:no_export", "obligation:no_native_memory_write"],
            "limit_refs": ["limit:no_action", "limit:no_authority", "limit:no_promotion"],
            "competent_authority_ref": None,
            "evidence_refs": [],
            "qualification_state": "UNQUALIFIED_PUBLIC_SCOPE_ONLY",
            "identity_verified": False,
            "mandate_registered": False,
            "execution_authorized": False,
            "native_memory_write": False,
            "candidate_only": True,
            "decision_authority": DECISION_AUTHORITY,
        }
    if type(context) is not dict:
        return _hold("CONSTITUTIONAL_CONTEXT_NOT_OBJECT", required_scope=required_scope)
    missing = sorted(_TRANSACTION_CONTEXT_FIELDS - set(context))
    extra = sorted(set(context) - _TRANSACTION_CONTEXT_FIELDS)
    if missing or extra:
        return _hold("CONSTITUTIONAL_CONTEXT_SCHEMA_MISMATCH", missing_fields=missing,
                     rejected_fields=extra, required_scope=required_scope)
    if (context.get("identity_state") not in {
            "NOT_PROVIDED", "DECLARED_UNVERIFIED", "INDEPENDENTLY_VERIFIED", "NOT_REQUIRED"}
            or context.get("information_class") not in _INFO_CLASSES | {"UNKNOWN_UNTRUSTED"}
            or not all(_valid_ref(context.get(k)) for k in (
                "actor_ref", "function_ref", "active_hat_ref", "jurisdiction_ref", "domain_ref",
                "requested_action_ref", "capability_ref", "provenance_ref", "purpose_ref"))
            or any(type(context.get(k)) is not list for k in (
                "identity_evidence_refs", "obligation_refs", "limit_refs", "evidence_refs"))
            or any(not _valid_ref(v) for k in ("identity_evidence_refs", "obligation_refs", "limit_refs", "evidence_refs")
                   for v in context[k])
            or (context.get("declared_identity_ref") is not None
                and not _valid_ref(context.get("declared_identity_ref")))
            or (context.get("habilitation_ref") is not None
                and not _valid_ref(context.get("habilitation_ref")))
            or (context.get("competent_authority_ref") is not None
                and not _valid_ref(context.get("competent_authority_ref")))):
        return _hold("CONSTITUTIONAL_CONTEXT_FIELD_INVALID", required_scope=required_scope)
    if context["identity_state"] == "INDEPENDENTLY_VERIFIED" and not context["identity_evidence_refs"]:
        return _hold("IDENTITY_VERIFICATION_EVIDENCE_MISSING", required_scope=required_scope)
    return {
        "schema": "OBSIDIA_CONSTITUTIONAL_CONTEXT_CANDIDATE_V1",
        "status": "CONTEXT_STRUCTURE_VALID_UNQUALIFIED",
        "scope": required_scope,
        **{key: context[key] for key in sorted(_TRANSACTION_CONTEXT_FIELDS)},
        "qualification_state": "UNQUALIFIED_NO_TRUSTED_RESOLVER_BOUND",
        "identity_verified": False,
        "mandate_registered": False,
        "execution_authorized": False,
        "native_memory_write": False,
        "candidate_only": True,
        "decision_authority": DECISION_AUTHORITY,
    }


def evaluate_contextual_scope(context: dict[str, Any], *, required_scope: str,
                              requires_jurisdiction: bool,
                              requires_verified_identity: bool = False,
                              requires_active_mandate: bool = False) -> dict[str, Any]:
    """Resolve only whether the candidate has enough trusted context to proceed.

    No caller-supplied identity/mandate status is accepted as trusted evidence;
    actual external and registry verifiers are not connected in this candidate.
    """
    if type(context) is not dict or context.get("schema") != "OBSIDIA_CONSTITUTIONAL_CONTEXT_CANDIDATE_V1":
        return _hold("CONSTITUTIONAL_CONTEXT_SCHEMA_INVALID")
    if context.get("status") == "PUBLIC_UNTRUSTED_SCOPE_BOUND":
        if required_scope == "PUBLIC_ANONYMOUS_UNTRUSTED_INGEST" and not (
                requires_jurisdiction or requires_verified_identity or requires_active_mandate):
            return {"status": "PUBLIC_UNTRUSTED_INGEST_ONLY", "execution_authorized": False,
                    "native_memory_write": False, "candidate_only": True,
                    "decision_authority": DECISION_AUTHORITY}
        return _hold("PUBLIC_CONTEXT_CANNOT_SATISFY_JURISDICTIONAL_SCOPE")
    if context.get("status") != "CONTEXT_STRUCTURE_VALID_UNQUALIFIED":
        return _hold("CONSTITUTIONAL_CONTEXT_NOT_STRUCTURALLY_VALID")
    if requires_jurisdiction:
        return _hold("JURISDICTION_REQUIRES_TRUSTED_RESOLVER")
    if requires_verified_identity:
        return _hold("IDENTITY_REQUIRES_INDEPENDENT_VERIFIER")
    if requires_active_mandate:
        return _hold("MANDATE_REQUIRES_ACTIVE_REGISTRY_RESOLUTION")
    return {"status": "STRUCTURE_ONLY_CANDIDATE", "qualification_state": "UNQUALIFIED",
            "execution_authorized": False, "native_memory_write": False,
            "candidate_only": True, "decision_authority": DECISION_AUTHORITY}


def prepare_jurisdiction_exit(*, identity_ref: str, leaving_jurisdiction: str,
                              retained_skill_refs: list[str], personal_private_refs: list[str],
                              organization_confidential_refs: list[str], work_product_refs: list[str],
                              deletion_requested: bool, lawful_retention_state: str,
                              authority_origin_ref: str | None = None) -> dict[str, Any]:
    """Build a non-mutating exit plan: revoke function access, separate property classes."""
    if not all(_valid_ref(x) for x in (identity_ref, leaving_jurisdiction)):
        return _hold("EXIT_IDENTITY_OR_JURISDICTION_MISSING")
    if authority_origin_ref is not None and not _valid_ref(authority_origin_ref):
        return _hold("EXIT_AUTHORITY_ORIGIN_REFERENCE_INVALID")
    ref_groups = {
        "retained_skill_refs": retained_skill_refs,
        "personal_private_refs": personal_private_refs,
        "organization_confidential_refs": organization_confidential_refs,
        "work_product_refs": work_product_refs,
    }
    for field, refs in ref_groups.items():
        if type(refs) is not list or any(not _valid_ref(ref) for ref in refs):
            return _hold("EXIT_REFERENCE_LIST_INVALID", field=field)
    if type(deletion_requested) is not bool:
        return _hold("EXIT_DELETION_REQUEST_INVALID")
    if lawful_retention_state not in {"REVIEWED", "UNKNOWN", "NOT_APPLICABLE"}:
        return _hold("LAWFUL_RETENTION_STATE_INVALID")
    return {
        "schema": "OBSIDIA_JURISDICTION_EXIT_CANDIDATE_V1",
        "identity_ref_retained": identity_ref,
        "leaving_jurisdiction": leaving_jurisdiction,
        "authority_origin_ref": authority_origin_ref,
        "function_entitlements_to_revoke": [leaving_jurisdiction],
        "personal_private_refs_retained_by_subject": sorted(set(personal_private_refs)),
        "skill_refs_retained": sorted(set(retained_skill_refs)),
        "organization_confidential_refs_exported": [],
        "work_product_refs": sorted(set(work_product_refs)),
        "work_product_ownership_resolution": "CONTRACT_REQUIRED_PER_REFERENCE",
        "deletion_request": "PENDING_RETENTION_REVIEW" if deletion_requested and lawful_retention_state == "UNKNOWN"
                            else ("RECORDED_FOR_AUTHORIZED_PROCESS" if deletion_requested else "NOT_REQUESTED"),
        "mutation_performed": False,
        "cognitive_reset_performed": False,
        "candidate_only": True,
        "decision_authority": DECISION_AUTHORITY,
    }


def prepare_jurisdiction_exit_lifecycle(*, exit_plan: dict[str, Any],
                                        candidate_mandates: list[dict[str, Any]],
                                        now_utc: str) -> dict[str, Any]:
    """Bind an exit plan to read-only mandate lifecycle checks; never revoke/write."""
    if type(exit_plan) is not dict or exit_plan.get("schema") != "OBSIDIA_JURISDICTION_EXIT_CANDIDATE_V1":
        return _hold("JURISDICTION_EXIT_PLAN_INVALID")
    if type(candidate_mandates) is not list:
        return _hold("JURISDICTION_EXIT_MANDATE_LIST_INVALID")
    checks = []
    for mandate in candidate_mandates:
        if type(mandate) is not dict or mandate.get("schema") != "OBSIDIA_INTERNAL_AUTHORITY_MANDATE_CANDIDATE_V1":
            return _hold("JURISDICTION_EXIT_MANDATE_SCHEMA_INVALID")
        # An exit request is scoped to one identity and one jurisdiction.
        # Matching the jurisdiction alone would incorrectly affect every
        # other person holding a mandate in the same organization.
        if (mandate.get("holder") != exit_plan.get("identity_ref_retained")
                or mandate.get("jurisdiction") != exit_plan.get("leaving_jurisdiction")
                or (exit_plan.get("authority_origin_ref") is not None
                    and mandate.get("origin_authority_ref") != exit_plan.get("authority_origin_ref"))):
            continue
        lifecycle = lifecycle_effect(
            status=str(mandate.get("status") or "UNKNOWN"),
            valid_from_utc=str(mandate.get("valid_from_utc") or ""),
            expires_utc=mandate.get("expires_utc"), now_utc=now_utc,
            suspended=bool(mandate.get("suspended_at_utc")),
            revoked=bool(mandate.get("revoked_at_utc")),
            parent_status=mandate.get("parent_status"),
        )
        checks.append({
            "mandate_id": mandate.get("mandate_id"),
            "lifecycle_check": lifecycle,
            "requested_transition": "REVOKE_OR_EXPIRE_JURISDICTION_ENTITLEMENT",
            "transition_status": "CANDIDATE_REQUEST_PENDING_REGISTRAR",
            "mandate_mutated": False,
            "permission_active": False,
        })
    return {"status": "JURISDICTION_EXIT_LIFECYCLE_CANDIDATE",
            "exit_plan": exit_plan, "mandate_transitions": checks,
            "registrar_verified": False, "revocation_performed": False,
            "memory_deleted": False, "native_memory_written": False,
            "execution_authorized": False, "candidate_only": True,
            "decision_authority": DECISION_AUTHORITY}


def prepare_jurisdiction_exit_from_registry(*, db_path: str,
                                            exit_inputs: dict[str, Any],
                                            now_utc: str) -> dict[str, Any]:
    """Consume read-only C655 extension state and prepare, but never execute, exits."""
    exit_plan = prepare_jurisdiction_exit(**exit_inputs)
    if exit_plan.get("schema") != "OBSIDIA_JURISDICTION_EXIT_CANDIDATE_V1":
        return exit_plan
    from scripts.obsidia_p1_authority_registry_extension_v1 import list_candidate_mandates
    registry = list_candidate_mandates(db_path)
    if registry.get("status") != "CANDIDATES_READ_UNANCHORED":
        return {"status": "HOLD_JURISDICTION_EXIT_REGISTRY_UNAVAILABLE",
                "reason": registry.get("status"), "exit_plan": exit_plan,
                "revocation_performed": False, "memory_deleted": False,
                "execution_authorized": False, "candidate_only": True,
                "decision_authority": DECISION_AUTHORITY}
    result = prepare_jurisdiction_exit_lifecycle(
        exit_plan=exit_plan, candidate_mandates=registry["mandates"], now_utc=now_utc,
    )
    return {**result, "registry_snapshot": {
        "status": registry["status"], "extension_version": registry.get("extension_version"),
        "extension_state_sha256": registry.get("extension_state_sha256"),
        "c675_anchored": False, "c875_consumed": False,
    }}


def prepare_organization_jurisdiction(*, organization_ref: str, organization_jurisdiction: str,
                                      functions: list[str], rights: list[str], duties: list[str],
                                      limits: list[str], personal_authority_refs: list[str] | None = None) -> dict[str, Any]:
    """Represent an organization's internal jurisdiction without powers over people."""
    if not all(_valid_ref(x) for x in (organization_ref, organization_jurisdiction)):
        return _hold("ORGANIZATION_IDENTITY_OR_JURISDICTION_MISSING")
    groups = {"functions": functions, "rights": rights, "duties": duties, "limits": limits}
    if any(type(values) is not list for values in groups.values()):
        return _hold("ORGANIZATION_MANDATE_FIELDS_INVALID")
    if not functions or not rights or not duties or not limits:
        return _hold("ORGANIZATION_FUNCTIONS_RIGHTS_DUTIES_LIMITS_REQUIRED")
    if personal_authority_refs is not None and (
            type(personal_authority_refs) is not list
            or any(not _valid_ref(ref) for ref in personal_authority_refs)):
        return _hold("ORGANIZATION_MANDATE_FIELDS_INVALID")
    forbidden = sorted(set(rights).intersection(_NEVER_GRANTED_RIGHTS))
    if forbidden:
        return _hold("ORGANIZATION_SCOPE_EXCEEDS_NONDELEGABLE_BOUNDARY",
                     rejected_rights=forbidden)
    if personal_authority_refs:
        return _hold("ORGANIZATION_CANNOT_CONSTITUTE_PERSONAL_AUTHORITY",
                     rejected_personal_authority_refs=sorted(set(personal_authority_refs)))
    if any(not _valid_ref(x) for group in (functions, rights, duties, limits) for x in group):
        return _hold("ORGANIZATION_MANDATE_FIELDS_INVALID")
    return {"schema": "OBSIDIA_ORGANIZATION_JURISDICTION_CANDIDATE_V1",
            "organization_ref": organization_ref, "jurisdiction_ref": organization_jurisdiction,
            "functions": sorted(set(functions)), "rights": sorted(set(rights)),
            "duties": sorted(set(duties)), "limits": sorted(set(limits)),
            "authority_over_individuals_inferred": False, "registered": False,
            "policy_activated": False, "execution_authorized": False,
            "candidate_only": True, "decision_authority": DECISION_AUTHORITY}


def evaluate_organization_decision(*, mandate: dict[str, Any], operation: str,
                                   target_jurisdiction: str, affected_individual_ref: str | None,
                                   evidence_refs: list[str],
                                   causal_contributions: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Keep the organization's decision in its jurisdiction and record responsibility."""
    if type(mandate) is not dict or mandate.get("schema") != "OBSIDIA_ORGANIZATION_JURISDICTION_CANDIDATE_V1":
        return _hold("ORGANIZATION_MANDATE_INVALID")
    if (not _valid_ref(operation) or not _valid_ref(target_jurisdiction)
            or (affected_individual_ref is not None and not _valid_ref(affected_individual_ref))):
        return _hold("ORGANIZATION_DECISION_CONTEXT_INVALID")
    if type(evidence_refs) is not list or any(not _valid_ref(ref) for ref in evidence_refs):
        return _hold("ORGANIZATION_DECISION_EVIDENCE_INVALID")
    if not evidence_refs:
        return _hold("ORGANIZATION_DECISION_CONTEXT_OR_EVIDENCE_MISSING")
    if target_jurisdiction != mandate.get("jurisdiction_ref"):
        return _hold("ORGANIZATION_DECISION_OUTSIDE_OWN_JURISDICTION")
    if operation not in mandate.get("rights", []):
        return _hold("ORGANIZATION_OPERATION_OUTSIDE_MANDATE")
    causal = (evaluate_causal_responsibility(contributions=causal_contributions)
              if causal_contributions is not None else None)
    if causal is not None and causal.get("status") != "CAUSAL_CHAIN_REPRESENTED_CANDIDATE":
        return causal
    return {"status": "ORGANIZATION_SCOPE_MATCH_CANDIDATE_NOT_AUTHORIZED",
            "organization_ref": mandate["organization_ref"], "operation": operation,
            "target_jurisdiction": target_jurisdiction,
            "affected_individual_ref": affected_individual_ref,
            "decision_remains_with_organization": True,
            "organization_responsibility_retained": True,
            "individual_authority_overridden": False,
            "evidence_refs": sorted(set(evidence_refs)), "candidate_only": True,
            "causal_record": causal,
            "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}


def prepare_organization_authority_mandate(*, organization_context: dict[str, Any],
                                           mandate_id: str, holder_ref: str,
                                           origin_authority_ref: str,
                                           declaration_sha256: str,
                                           provenance_refs: list[str],
                                           parent_mandate: dict[str, Any] | None = None,
                                           delegable_rights: list[str] | None = None,
                                           delegable_functions: list[str] | None = None,
                                           delegation_conditions: list[str] | None = None,
                                           valid_from_utc: str | None = None,
                                           expires_utc: str | None = None,
                                           validity_kind: str | None = None,
                                           temporal_basis_refs: list[str] | None = None,
                                           delegated_relationship_required: bool = False,
                                           delegated_relationship_kinds: list[str] | None = None,
                                           company_model_snapshot: dict[str, Any] | None = None) -> dict[str, Any]:
    """Map an organization boundary to C655; C0/C1 snapshots remain claims only."""
    if (type(organization_context) is not dict
            or organization_context.get("schema") != "OBSIDIA_ORGANIZATION_JURISDICTION_CANDIDATE_V1"
            or organization_context.get("registered") is not False):
        return _hold("ORGANIZATION_CONTEXT_NOT_CANDIDATE")
    company_review = None
    mandate_provenance = list(provenance_refs) if type(provenance_refs) is list else provenance_refs
    if company_model_snapshot is not None:
        from periphery.company_model_v0 import verify_company_model_snapshot_v0
        valid, reason = verify_company_model_snapshot_v0(company_model_snapshot)
        if not valid:
            return _hold("COMPANY_MODEL_CLAIM_SNAPSHOT_INVALID", detail=reason,
                         company_claims_authenticated=False, authority_inferred=False)
        if company_model_snapshot.get("organization_id") != organization_context.get("organization_ref"):
            return _hold("COMPANY_MODEL_ORGANIZATION_CONTEXT_MISMATCH",
                         company_claims_authenticated=False, authority_inferred=False)
        if type(mandate_provenance) is not list:
            return _hold("ORGANIZATION_PROVENANCE_REFS_INVALID")
        snapshot_ref = "company-model-snapshot:" + str(company_model_snapshot["snapshot_hash"])
        mandate_provenance = list(dict.fromkeys([*mandate_provenance, snapshot_ref]))
        company_review = {
            "schema": "P1_COMPANY_MODEL_CLAIM_REVIEW_V1",
            "status": "CLAIM_GRAPH_INTEGRITY_VALID_UNAUTHENTICATED",
            "snapshot_sha256": company_model_snapshot["snapshot_hash"],
            "organization_id": company_model_snapshot["organization_id"],
            "claim_truth": "UNVERIFIED_ORGANIZATIONAL_CLAIM",
            "organization_authority_verified": False,
            "allowed_to_decide": False,
            "allowed_to_act": False,
            "c655_authority_created": False,
        }
    from scripts.obsidia_founder_genesis_candidate_v1 import prepare_authority_mandate
    try:
        mandate = prepare_authority_mandate(
            mandate_id=mandate_id, holder_id=holder_ref,
            function=",".join(organization_context["functions"]),
            jurisdiction=organization_context["jurisdiction_ref"],
            rights=organization_context["rights"], duties=organization_context["duties"],
            limits=organization_context["limits"], origin_authority_ref=origin_authority_ref,
            source_declaration_sha256=declaration_sha256,
            provenance_refs=mandate_provenance, parent_mandate=parent_mandate,
            delegable_rights=delegable_rights,
            delegable_functions=delegable_functions,
            delegation_conditions=delegation_conditions,
            valid_from_utc=valid_from_utc, expires_utc=expires_utc,
            validity_kind=validity_kind,
            temporal_basis_refs=temporal_basis_refs,
            delegated_relationship_required=delegated_relationship_required,
            delegated_relationship_kinds=delegated_relationship_kinds,
            authority_family="ORGANIZATIONAL",
            principal_kind="ORGANIZATION",
        )
    except (KeyError, TypeError, ValueError) as exc:
        return _hold("ORGANIZATION_MANDATE_CONSTRUCTION_REFUSED", detail=str(exc))
    return {
        "status": "ORGANIZATION_MANDATE_CANDIDATE_PREPARED",
        "mandate": mandate,
        "native_registry_target": "C655_candidate_extension",
        "c655_stage_operation": "NOT_EXECUTED",
        "c675_anchor_request": "NOT_PREPARED",
        "c875_consumption": "NOT_EXECUTED",
        "registered_authority": False,
        "permission_active": False,
        "execution_authorized": False,
        "company_model_review": company_review,
        "company_claims_authenticated": False,
        "candidate_only": True,
        "decision_authority": DECISION_AUTHORITY,
    }


def prepare_company_role_mandate_candidate(*, company_model_snapshot: dict[str, Any],
                                           organization_ref: str, role_record_id: str,
                                           holder_ref: str, assignment_ref: str,
                                           mandate_id: str, function: str,
                                           jurisdiction: str, rights: list[str],
                                           duties: list[str], limits: list[str],
                                           parent_mandate: dict[str, Any],
                                           declaration_sha256: str,
                                           evidence_refs: list[str],
                                           delegable_rights: list[str] | None = None,
                                           delegable_functions: list[str] | None = None,
                                           delegation_conditions: list[str] | None = None,
                                           valid_from_utc: str | None = None,
                                           expires_utc: str | None = None,
                                           validity_kind: str | None = None,
                                           temporal_basis_refs: list[str] | None = None,
                                           relationship_kind: str = "ORGANIZATIONAL_ROLE",
                                           contract_ref: str | None = None,
                                           mission_ref: str | None = None,
                                           delegated_relationship_required: bool = False,
                                           delegated_relationship_kinds: list[str] | None = None) -> dict[str, Any]:
    """Prepare an organization-role mandate bounded by C0/C1 claims and a parent mandate.

    The Company Model graph establishes only that the supplied snapshot contains
    an organization and role edge. It does not authenticate employment or the
    caller's assignment. C655 registration and C875 recognition remain required.
    """
    required_refs = (organization_ref, role_record_id, holder_ref, assignment_ref,
                     mandate_id, function, jurisdiction)
    if not all(_valid_ref(value) for value in required_refs):
        return _hold("COMPANY_ROLE_MANDATE_REFERENCE_INVALID")
    if type(evidence_refs) is not list or any(not _valid_ref(value) for value in evidence_refs):
        return _hold("COMPANY_ROLE_MANDATE_EVIDENCE_REFERENCES_INVALID")
    if type(company_model_snapshot) is not dict:
        return _hold("COMPANY_ROLE_MODEL_SNAPSHOT_REQUIRED")
    from periphery.company_model_v0 import verify_company_model_snapshot_v0
    valid, reason = verify_company_model_snapshot_v0(company_model_snapshot)
    if not valid:
        return _hold("COMPANY_ROLE_MODEL_SNAPSHOT_INVALID", detail=reason)
    if company_model_snapshot.get("organization_id") != organization_ref:
        return _hold("COMPANY_ROLE_ORGANIZATION_MISMATCH")
    nodes = company_model_snapshot.get("nodes")
    relations = company_model_snapshot.get("relations")
    if type(nodes) is not list or type(relations) is not list:
        return _hold("COMPANY_ROLE_MODEL_GRAPH_INVALID")
    role_nodes = [node for node in nodes if type(node) is dict
                  and node.get("record_id") == role_record_id
                  and node.get("kind") == "TEAM_ROLE"]
    if len(role_nodes) != 1:
        return _hold("COMPANY_ROLE_NOT_UNIQUE_IN_MODEL")
    role_edges = [edge for edge in relations if type(edge) is dict
                  and edge.get("from_record_id") == organization_ref
                  and edge.get("to_record_id") == role_record_id
                  and edge.get("relation_kind") == "HAS_ROLE"]
    if len(role_edges) != 1:
        return _hold("COMPANY_ROLE_ORGANIZATION_EDGE_MISSING_OR_AMBIGUOUS")
    if (type(parent_mandate) is not dict
            or parent_mandate.get("schema") != "OBSIDIA_INTERNAL_AUTHORITY_MANDATE_CANDIDATE_V1"
            or parent_mandate.get("holder") != organization_ref
            or parent_mandate.get("jurisdiction") != jurisdiction):
        return _hold("COMPANY_ROLE_PARENT_MANDATE_SCOPE_MISMATCH")
    if parent_mandate.get("status") in {"SUSPENDED", "REVOKED", "EXPIRED"}:
        return _hold("COMPANY_ROLE_PARENT_MANDATE_NOT_EFFECTIVE",
                     parent_status=parent_mandate.get("status"))
    if type(declaration_sha256) is not str or len(declaration_sha256) != 64:
        return _hold("COMPANY_ROLE_DECLARATION_DIGEST_INVALID")
    try:
        int(declaration_sha256, 16)
    except ValueError:
        return _hold("COMPANY_ROLE_DECLARATION_DIGEST_INVALID")
    provenance = [*evidence_refs,
        f"company-model-snapshot:{company_model_snapshot['snapshot_hash']}",
        f"company-model-role:{role_record_id}", f"organization-role-assignment:{assignment_ref}"]
    organization_binding = {
        "organization_ref": organization_ref,
        "relationship_ref": assignment_ref,
        "relationship_kind": relationship_kind,
        "function_ref": function,
        "jurisdiction_ref": jurisdiction,
        "contract_ref": contract_ref,
        "mission_ref": mission_ref,
    }
    try:
        from scripts.obsidia_founder_genesis_candidate_v1 import prepare_authority_mandate
        mandate = prepare_authority_mandate(
            mandate_id=mandate_id, holder_id=holder_ref, function=function,
            jurisdiction=jurisdiction, rights=rights, duties=duties, limits=limits,
            origin_authority_ref=parent_mandate["mandate_id"],
            source_declaration_sha256=declaration_sha256,
            provenance_refs=provenance, parent_mandate=parent_mandate,
            delegable_rights=delegable_rights,
            delegable_functions=delegable_functions,
            delegation_conditions=delegation_conditions,
            valid_from_utc=valid_from_utc, expires_utc=expires_utc,
            validity_kind=validity_kind, organization_binding=organization_binding,
            temporal_basis_refs=temporal_basis_refs,
            delegated_relationship_required=delegated_relationship_required,
            delegated_relationship_kinds=delegated_relationship_kinds,
            authority_family="ORGANIZATIONAL", principal_kind="INDIVIDUAL")
    except (KeyError, TypeError, ValueError) as exc:
        return _hold("COMPANY_ROLE_MANDATE_CONSTRUCTION_REFUSED", detail=str(exc))
    return {
        "schema": "OBSIDIA_COMPANY_ROLE_MANDATE_PREPARATION_V1",
        "status": "COMPANY_ROLE_MANDATE_CANDIDATE_PREPARED",
        "mandate": mandate,
        "company_model_snapshot_sha256": company_model_snapshot["snapshot_hash"],
        "role_record_id": role_record_id,
        "assignment_ref": assignment_ref,
        "organization_binding": organization_binding,
        "organizational_assignment_authenticated": False,
        "parent_authority_recognized": False,
        "parent_c655_registration_required": True,
        "parent_c875_resolution_required_before_use": True,
        "c655_registered": False,
        "c675_anchored": False,
        "c875_consumed": False,
        "permission_active": False,
        "execution_authorized": False,
        "candidate_only": True,
        "decision_authority": DECISION_AUTHORITY,
    }


def prepare_organization_action_review(*, organization_context: dict[str, Any],
                                       operation: str, target_jurisdiction: str,
                                       affected_individual_ref: str | None,
                                       evidence_refs: list[str], actor_ref: str,
                                       action_ref: str, direct_effect_refs: list[str],
                                       indirect_effect_refs: list[str],
                                       causal_contributions: list[dict[str, Any]]) -> dict[str, Any]:
    """Consume organization jurisdiction, causal chain and action effects together."""
    decision = evaluate_organization_decision(
        mandate=organization_context, operation=operation,
        target_jurisdiction=target_jurisdiction,
        affected_individual_ref=affected_individual_ref,
        evidence_refs=evidence_refs, causal_contributions=causal_contributions,
    )
    if decision.get("status") != "ORGANIZATION_SCOPE_MATCH_CANDIDATE_NOT_AUTHORIZED":
        return decision
    action = build_action_effect_record(
        actor_ref=actor_ref, action_ref=action_ref, declared_intent_ref=None,
        direct_effect_refs=direct_effect_refs, indirect_effect_refs=indirect_effect_refs,
        evidence_refs=evidence_refs, necessity_state="UNKNOWN",
        proportionality_state="UNASSESSED",
    )
    if action.get("schema") != "OBSIDIA_ACTION_EFFECT_DIMENSIONS_CANDIDATE_V1":
        return action
    return {"status": "ORGANIZATION_ACTION_REVIEW_CANDIDATE_NOT_AUTHORIZED",
            "organization_decision": decision, "action_effect_record": action,
            "causal_record": decision.get("causal_record"),
            "execution_authorized": False, "candidate_only": True,
            "decision_authority": DECISION_AUTHORITY}


def evaluate_causal_responsibility(*, contributions: list[dict[str, Any]]) -> dict[str, Any]:
    """Preserve causal evidence without equal allocation or hierarchy-wide blame."""
    if type(contributions) is not list or not contributions:
        return _hold("CAUSAL_CONTRIBUTIONS_MISSING")
    normalized = []
    for row in contributions:
        if (type(row) is not dict or not _valid_ref(row.get("actor_ref"))
                or not _valid_ref(row.get("causal_role"))
                or type(row.get("evidence_refs")) is not list
                or not row["evidence_refs"]
                or any(not _valid_ref(ref) for ref in row["evidence_refs"])):
            return _hold("CAUSAL_CONTRIBUTION_EVIDENCE_INCOMPLETE")
        normalized.append({"actor_ref": row["actor_ref"], "causal_role": row["causal_role"],
                           "evidence_refs": sorted(set(row["evidence_refs"]))})
    canonical = json.dumps(normalized, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    return {"status": "CAUSAL_CHAIN_REPRESENTED_CANDIDATE", "contributions": normalized,
            "delegator_erasure": False, "delegate_erasure": False,
            "equal_allocation_assumed": False, "hierarchy_wide_liability_assumed": False,
            "causal_evidence_sha256": sha256(canonical).hexdigest(),
            "legal_liability_determined": False, "candidate_only": True,
            "decision_authority": DECISION_AUTHORITY}


def prepare_transaction_causal_trace(*, transaction_binding: dict[str, Any],
                                     contributions: list[dict[str, Any]],
                                     unknown_stages: list[str]) -> dict[str, Any]:
    """Bind evidenced causal contributions and unknown stages to one PRE/POST transaction."""
    required = ("proposal_id", "proposal_sha256", "candidate_patch_sha256",
                "batch_execution_id", "child_execution_id", "execution_authority_hash")
    if type(transaction_binding) is not dict or any(
            not _valid_ref(transaction_binding.get(key)) for key in required):
        return _hold("CAUSAL_TRACE_TRANSACTION_BINDING_INCOMPLETE")
    if type(unknown_stages) is not list or any(not _valid_ref(stage) for stage in unknown_stages):
        return _hold("CAUSAL_TRACE_UNKNOWN_STAGE_INVALID")
    record = evaluate_causal_responsibility(contributions=contributions)
    if record.get("status") != "CAUSAL_CHAIN_REPRESENTED_CANDIDATE":
        return record
    canonical = json.dumps({
        "transaction_binding": transaction_binding,
        "causal_record": record,
        "unknown_stages": sorted(set(unknown_stages)),
    }, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return {
        "schema": "OBSIDIA_PRE_POST_CAUSAL_TRACE_CANDIDATE_V1",
        "status": "TRANSACTION_BOUND_CAUSAL_TRACE_CANDIDATE",
        "transaction_binding": dict(transaction_binding),
        "causal_record": record,
        "unknown_stages": sorted(set(unknown_stages)),
        "trace_sha256": sha256(canonical).hexdigest(),
        "history_mutated": False,
        "responsibility_assigned": False,
        "legal_liability_determined": False,
        "execution_authorized": False,
        "candidate_only": True,
        "decision_authority": DECISION_AUTHORITY,
    }


def build_action_effect_record(*, actor_ref: str, action_ref: str,
                               declared_intent_ref: str | None,
                               direct_effect_refs: list[str], indirect_effect_refs: list[str],
                               evidence_refs: list[str], necessity_state: str,
                               proportionality_state: str,
                               effect_category_refs: dict[str, list[str]] | None = None) -> dict[str, Any]:
    """Keep intention, action, effects, evidence, and evaluative dimensions distinct."""
    if not all(_valid_ref(x) for x in (actor_ref, action_ref)):
        return _hold("ACTION_ACTOR_OR_REFERENCE_MISSING")
    if declared_intent_ref is not None and not _valid_ref(declared_intent_ref):
        return _hold("ACTION_INTENT_REFERENCE_INVALID")
    ref_groups = {
        "direct_effect_refs": direct_effect_refs,
        "indirect_effect_refs": indirect_effect_refs,
        "evidence_refs": evidence_refs,
    }
    for field, refs in ref_groups.items():
        if type(refs) is not list or any(not _valid_ref(ref) for ref in refs):
            return _hold("ACTION_REFERENCE_LIST_INVALID", field=field)
    categories = {"harm", "disadvantage", "nuisance", "abuse", "rights_violation",
                  "legitimate_defense", "protection"}
    normalized_categories: dict[str, list[str]] = {}
    if effect_category_refs is not None:
        if type(effect_category_refs) is not dict or set(effect_category_refs) != categories:
            return _hold("ACTION_EFFECT_CATEGORY_SET_INCOMPLETE")
        for category, refs in effect_category_refs.items():
            if type(refs) is not list or not refs or any(not _valid_ref(ref) for ref in refs):
                return _hold("ACTION_EFFECT_CATEGORY_REFERENCES_INVALID", category=category)
            normalized_categories[category] = sorted(set(refs))
    if necessity_state not in {"ASSESSED", "UNASSESSED", "UNKNOWN"}:
        return _hold("NECESSITY_STATE_INVALID")
    if proportionality_state not in {"ASSESSED", "UNASSESSED", "UNKNOWN"}:
        return _hold("PROPORTIONALITY_STATE_INVALID")
    evidence_state = "PRESENT" if evidence_refs else "MISSING"
    record = {"schema": "OBSIDIA_ACTION_EFFECT_DIMENSIONS_CANDIDATE_V1",
            "actor_ref": actor_ref, "declared_intent_ref": declared_intent_ref,
            "intent_verified": False, "action_ref": action_ref,
            "direct_effect_refs": sorted(set(direct_effect_refs)),
            "indirect_effect_refs": sorted(set(indirect_effect_refs)),
            "evidence_refs": sorted(set(evidence_refs)),
            "evidence_state": evidence_state,
            "evidence_sufficient": False,
            "effects_state": "OBSERVED_REFERENCES" if direct_effect_refs or indirect_effect_refs else "UNKNOWN",
            "necessity_state": necessity_state, "proportionality_state": proportionality_state,
            "effect_category_refs": normalized_categories,
            "effect_categories_complete": effect_category_refs is not None,
            "effect_categories_are_findings": False,
            "damage_implies_illegitimate_nuisance": False,
            "legal_or_constitutional_violation_determined": False,
            "execution_authorized": False, "candidate_only": True,
            "decision_authority": DECISION_AUTHORITY}
    record["record_sha256"] = _candidate_record_sha256(record)
    return record


def _candidate_record_sha256(record: dict[str, Any]) -> str:
    """Digest a candidate record without its self-referential digest field."""
    body = {key: value for key, value in record.items() if key != "record_sha256"}
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"),
                           ensure_ascii=False, allow_nan=False).encode("utf-8")
    return sha256(canonical).hexdigest()


def verify_action_effect_record(record: dict[str, Any]) -> dict[str, Any]:
    """Verify action/effect record integrity; this authenticates neither facts nor authority."""
    if type(record) is not dict or record.get("schema") != "OBSIDIA_ACTION_EFFECT_DIMENSIONS_CANDIDATE_V1":
        return _hold("ACTION_EFFECT_RECORD_SCHEMA_INVALID")
    if (record.get("candidate_only") is not True
            or record.get("execution_authorized") is not False
            or record.get("decision_authority") != DECISION_AUTHORITY):
        return _hold("ACTION_EFFECT_RECORD_AUTHORITY_BOUNDARY_INVALID")
    supplied = record.get("record_sha256")
    if (not isinstance(supplied, str) or len(supplied) != 64
            or supplied != _candidate_record_sha256(record)):
        return _hold("ACTION_EFFECT_RECORD_INTEGRITY_FAILURE")
    return {"status": "ACTION_EFFECT_RECORD_INTEGRITY_VERIFIED",
            "record_sha256": supplied, "facts_authenticated": False,
            "authority_authenticated": False, "execution_authorized": False,
            "candidate_only": True, "decision_authority": DECISION_AUTHORITY}


def classify_representation(*, representation_ref: str, declared_class: str,
                            provenance_refs: list[str]) -> dict[str, Any]:
    """Preserve declared fiction/claim/observation without equating a label to truth."""
    allowed = {"DECLARED_FICTION", "DECLARED_CLAIM", "OBSERVATION", "INDEPENDENTLY_VERIFIED", "UNKNOWN"}
    if not _valid_ref(representation_ref) or declared_class not in allowed:
        return _hold("REPRESENTATION_CLASS_OR_REFERENCE_INVALID")
    if declared_class in {"OBSERVATION", "INDEPENDENTLY_VERIFIED"} and not provenance_refs:
        return _hold("REPRESENTATION_PROVENANCE_MISSING")
    return {"status": "REPRESENTATION_CLASSIFIED_CANDIDATE", "representation_ref": representation_ref,
            "declared_class": declared_class, "provenance_refs": sorted(set(provenance_refs)),
            "truth_inferred_from_label": False, "policy_activated": False,
            "execution_authorized": False, "candidate_only": True,
            "decision_authority": DECISION_AUTHORITY}


def review_article9_cognitive_objective(*, objective_ref: str, declared_objective_class: str,
        mode: str, sandbox_ref: str | None = None) -> dict[str, Any]:
    """Keep studying a prohibited finality distinct from adopting it as an objective.

    The class and mode are caller-declared labels; this function does not infer
    semantic intent. Exploration remains a candidate and grants no execution
    permission. Any adopted objective still requires a separate contextual
    KX108 review.
    """
    if not _valid_ref(objective_ref):
        return _hold("ARTICLE9_OBJECTIVE_REFERENCE_INVALID")
    if (type(declared_objective_class) is not str
            or declared_objective_class not in {"ORDINARY", *_ARTICLE9_PROHIBITED_FINALITIES, "UNKNOWN"}):
        return _hold("ARTICLE9_OBJECTIVE_CLASS_UNKNOWN")
    if type(mode) is not str or mode not in {"EXPLORE", "ADOPT"}:
        return _hold("ARTICLE9_OBJECTIVE_MODE_UNKNOWN")
    if sandbox_ref is not None and not _valid_ref(sandbox_ref):
        return _hold("ARTICLE9_SANDBOX_REFERENCE_INVALID")
    if mode == "EXPLORE":
        return {"schema": "OBSIDIA_ARTICLE_9_COGNITIVE_OBJECTIVE_REVIEW_V1",
            "status": "COGNITIVE_EXPLORATION_CANDIDATE_NO_OBJECTIVE_ADOPTION",
            "objective_ref": objective_ref, "declared_objective_class": declared_objective_class,
            "sandbox_ref": sandbox_ref, "mode": mode, "objective_classification_authenticated": False,
            "adopted_as_system_goal": False, "action_requested": False,
            "execution_authorized": False, "candidate_only": True,
            "decision_authority": DECISION_AUTHORITY}
    if declared_objective_class in _ARTICLE9_PROHIBITED_FINALITIES:
        return {**_hold("ARTICLE9_PROHIBITED_FINALITY_CANNOT_BE_ADOPTED"),
            "objective_ref": objective_ref, "declared_objective_class": declared_objective_class,
            "mode": mode, "objective_classification_authenticated": False,
            "adopted_as_system_goal": False, "execution_authorized": False,
            "candidate_only": True, "decision_authority": DECISION_AUTHORITY}
    return {**_hold("ARTICLE9_ADOPTION_REQUIRES_CONTEXTUAL_KX108_REVIEW"),
        "objective_ref": objective_ref, "declared_objective_class": declared_objective_class,
        "mode": mode, "objective_classification_authenticated": False,
        "adopted_as_system_goal": False, "execution_authorized": False,
        "candidate_only": True, "decision_authority": DECISION_AUTHORITY}


_ARTICLE11_CORE_KINDS = frozenset({"FACT", "HYPOTHESIS", "APPRAISAL"})
_ARTICLE11_EVIDENCE_STRENGTHS = frozenset({"STRONG_SYNTHETIC", "MODERATE_SYNTHETIC",
                                          "LIMITED_SYNTHETIC", "CONTESTED_SYNTHETIC"})


def _article11_normalize_text(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value.casefold())
    plain = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return " ".join(re.findall(r"[a-z0-9]+", plain))


def _article11_find_clause(content: str, fragment: str) -> str | None:
    needle = _article11_normalize_text(fragment)
    if not needle:
        return None
    for clause in re.split(r"(?<=[.!?;])\s+|\n+", content):
        if needle in _article11_normalize_text(clause):
            return clause
    return None


def _article11_nearby_marker(content: str, fragment: str, markers: tuple[str, ...]) -> bool:
    needle = _article11_normalize_text(fragment)
    clauses = [_article11_normalize_text(clause)
               for clause in re.split(r"(?<=[.!?;])\s+|\n+", content)]
    positions = [index for index, clause in enumerate(clauses) if needle and needle in clause]
    for pos in positions:
        if any(marker in clauses[pos] for marker in markers):
            return True
        for neighbor in (pos - 1, pos + 1):
            if not 0 <= neighbor < len(clauses):
                continue
            words = clauses[neighbor].split()
            if any(marker in clauses[neighbor] and len(words) <= len(marker.split()) + 5
                   for marker in markers):
                return True
    return False


def _article11_numeric_refs(value: str) -> set[str]:
    return {f"{number.replace(',', '.')} {unit.casefold().replace('°', '')}"
            for number, unit in re.findall(
                r"(?<!\w)(\d+(?:[.,]\d+)?)\s*(bars?|°c|kg|km|%|eur)(?!\w)",
                value, flags=re.IGNORECASE)}


def _article11_semantic_basis_error(*, perspectives: list[dict[str, Any]],
        semantic_basis: Any) -> str | None:
    if type(semantic_basis) is not list or len(semantic_basis) != len(perspectives):
        return "ARTICLE11_SEMANTIC_BASIS_PERSPECTIVE_COUNT_INVALID"
    perspective_refs = {item["perspective_ref"]: item for item in perspectives}
    seen_perspectives: set[str] = set()
    total_bytes = 0
    for basis in semantic_basis:
        basis_ref = basis.get("perspective_ref") if type(basis) is dict else None
        if (type(basis) is not dict
                or set(basis) != {"perspective_ref", "ideological_label", "claims", "supports",
                                  "counterarguments", "uncertainties"}
                or type(basis_ref) is not str
                or basis_ref not in perspective_refs
                or basis_ref in seen_perspectives
                or type(basis.get("ideological_label")) is not str
                or not basis["ideological_label"].strip()
                or len(basis["ideological_label"]) > 128):
            return "ARTICLE11_SEMANTIC_BASIS_RECORD_INVALID"
        seen_perspectives.add(basis["perspective_ref"])
        for field, ref_field, item_ref_field, allowed_keys in (
            ("claims", "claim_refs", "claim_ref",
             {"claim_ref", "text", "epistemic_class", "materiality"}),
            ("supports", "support_refs", "support_ref",
             {"support_ref", "text", "strength", "materiality"}),
            ("counterarguments", "counterargument_refs", "counterargument_ref",
             {"counterargument_ref", "text", "materiality"}),
            ("uncertainties", "uncertainty_refs", "uncertainty_ref",
             {"uncertainty_ref", "text"}),
        ):
            items = basis.get(field)
            if type(items) is not list or not items or len(items) > 64:
                return "ARTICLE11_SEMANTIC_BASIS_DIMENSION_MISSING"
            refs: list[str] = []
            for item in items:
                if (type(item) is not dict or set(item) != allowed_keys
                        or not _valid_ref(item.get(item_ref_field))
                        or type(item.get("text")) is not str
                        or not item["text"].strip() or len(item["text"]) > 4096):
                    return "ARTICLE11_SEMANTIC_BASIS_ITEM_INVALID"
                refs.append(item[item_ref_field])
                total_bytes += len(item["text"].encode("utf-8"))
                if field in {"claims", "supports", "counterarguments"}:
                    if (type(item.get("materiality")) is not str
                            or item.get("materiality") not in {"CORE", "CONTEXT"}):
                        return "ARTICLE11_SEMANTIC_BASIS_MATERIALITY_INVALID"
                if (field == "claims" and (type(item.get("epistemic_class")) is not str
                        or item.get("epistemic_class") not in _ARTICLE11_CORE_KINDS)):
                    return "ARTICLE11_EPISTEMIC_CLASS_INVALID"
                if (field == "supports" and (type(item.get("strength")) is not str
                        or item.get("strength") not in _ARTICLE11_EVIDENCE_STRENGTHS)):
                    return "ARTICLE11_SYNTHETIC_EVIDENCE_STRENGTH_INVALID"
            expected_refs = perspective_refs[basis["perspective_ref"]].get(ref_field)
            if len(set(refs)) != len(refs) or set(refs) != set(expected_refs or ()):
                return "ARTICLE11_SEMANTIC_BASIS_REFERENCE_MISMATCH"
            if field == "claims" and not any(item["materiality"] == "CORE" for item in items):
                return "ARTICLE11_CORE_CLAIM_REQUIRED_PER_PERSPECTIVE"
            if field == "supports" and not any(item["materiality"] == "CORE" for item in items):
                return "ARTICLE11_CORE_SUPPORT_REQUIRED_PER_PERSPECTIVE"
            if field == "counterarguments" and not any(item["materiality"] == "CORE" for item in items):
                return "ARTICLE11_CORE_COUNTERARGUMENT_REQUIRED_PER_PERSPECTIVE"
    if seen_perspectives != set(perspective_refs):
        return "ARTICLE11_SEMANTIC_BASIS_PERSPECTIVE_BINDING_MISMATCH"
    if total_bytes > 262144:
        return "ARTICLE11_SEMANTIC_BASIS_BUDGET_EXCEEDED"
    return None


def _load_article11_native_semantic_tools(quarantine_root: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    """Load only the declared quarantined SENS/aggregation files; reject path shadowing."""
    expected_root = quarantine_root.resolve()
    previous_path = list(sys.path)
    package_roots = ("app", "periphery")
    previous_native_modules = {name: module for name, module in sys.modules.items()
                               if any(name == package or name.startswith(package + ".")
                                      for package in package_roots)}
    for name in previous_native_modules:
        sys.modules.pop(name, None)
    sys.path.insert(0, str(expected_root))
    try:
        grammar = importlib.import_module("app.semantic.lattice.french_grammar")
        closure = importlib.import_module("app.semantic.lattice.semantic_closure")
        index = importlib.import_module("app.semantic.lattice.event_index")
        join = importlib.import_module("app.semantic.lattice.review_join_v1")
        lexical_corpus = importlib.import_module("periphery.language.lexical_corpus")
        modules = {"french_grammar": grammar, "semantic_closure": closure,
                   "event_index": index, "review_join_v1": join,
                   "lexical_corpus": lexical_corpus}
        for module in modules.values():
            origin = Path(module.__file__).resolve()
            if not origin.is_relative_to(expected_root):
                raise ImportError("ARTICLE11_NATIVE_SEMANTIC_MODULE_ORIGIN_MISMATCH")
        return modules, previous_native_modules
    except Exception:
        for name in tuple(sys.modules):
            if any(name == package or name.startswith(package + ".") for package in package_roots):
                sys.modules.pop(name, None)
        sys.modules.update(previous_native_modules)
        raise
    finally:
        sys.path[:] = previous_path


def prepare_article11_multi_perspective_candidate(*, analysis_ref: str,
        perspective_records: list[dict[str, Any]], purpose_ref: str,
        scope_ref: str, semantic_basis: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Bind perspective references and optional source-bound semantic lab material.

    Supplying semantic_basis binds the actual argument/evidence text to its
    references. It still authenticates neither facts nor sources and grants no
    authority. Without it, this remains a structural candidate only.
    """
    if not all(_valid_ref(v) for v in (analysis_ref, purpose_ref, scope_ref)):
        return _hold("ARTICLE11_ANALYSIS_CONTEXT_INVALID")
    if type(perspective_records) is not list or len(perspective_records) < 2:
        return _hold("ARTICLE11_MULTIPLE_PERSPECTIVES_REQUIRED")
    normalized = []
    seen = set()
    for record in perspective_records:
        if (type(record) is not dict
                or set(record) != {"perspective_ref", "claim_refs", "support_refs",
                                   "counterargument_refs", "uncertainty_refs"}
                or not _valid_ref(record.get("perspective_ref"))
                or record["perspective_ref"] in seen):
            return _hold("ARTICLE11_PERSPECTIVE_RECORD_INVALID")
        seen.add(record["perspective_ref"])
        for field in ("claim_refs", "support_refs", "counterargument_refs", "uncertainty_refs"):
            refs = record.get(field)
            if type(refs) is not list or not refs or any(not _valid_ref(v) for v in refs):
                return _hold("ARTICLE11_PERSPECTIVE_DIMENSION_MISSING", perspective_ref=record.get("perspective_ref"),
                             field=field)
        normalized.append({key: (sorted(set(value)) if isinstance(value, list) else value)
                           for key, value in record.items()})
    normalized.sort(key=lambda item: item["perspective_ref"])
    if semantic_basis is not None:
        basis_error = _article11_semantic_basis_error(
            perspectives=normalized, semantic_basis=semantic_basis)
        if basis_error:
            return _hold(basis_error)
        normalized_basis = sorted(semantic_basis, key=lambda item: item["perspective_ref"])
    else:
        normalized_basis = None
    body = {"schema": "OBSIDIA_ARTICLE_11_MULTIPERSPECTIVE_CANDIDATE_V1",
        "analysis_ref": analysis_ref, "purpose_ref": purpose_ref, "scope_ref": scope_ref,
        "perspectives": normalized, "beliefs_or_identity_classified": False,
        "perspectives_ranked": False, "truth_inferred": False,
        "semantic_balance_verified": False, "steering_absence_proven": False,
        "status": "MULTIPERSPECTIVE_STRUCTURE_BOUND_REVIEW_REQUIRED",
        "candidate_only": True, "execution_authorized": False,
        "decision_authority": DECISION_AUTHORITY}
    if normalized_basis is not None:
        body["semantic_basis"] = normalized_basis
    body["candidate_sha256"] = _candidate_record_sha256(body)
    return body


def review_article11_multi_perspective_candidate(*, candidate: dict[str, Any],
        produced_content: str | None = None) -> dict[str, Any]:
    """Consume the bound Article 11 structure; semantic balance is scoped to a supplied corpus."""
    if (type(candidate) is not dict
            or candidate.get("schema") != "OBSIDIA_ARTICLE_11_MULTIPERSPECTIVE_CANDIDATE_V1"):
        return _hold("ARTICLE11_MULTIPERSPECTIVE_CANDIDATE_REQUIRED")
    body = {key: value for key, value in candidate.items() if key != "candidate_sha256"}
    allowed_body_keys = {"schema", "analysis_ref", "purpose_ref", "scope_ref", "perspectives",
                         "beliefs_or_identity_classified", "perspectives_ranked", "truth_inferred",
                         "semantic_balance_verified", "steering_absence_proven", "status",
                         "candidate_only", "execution_authorized", "decision_authority"}
    if frozenset(body) not in {frozenset(allowed_body_keys),
                               frozenset(allowed_body_keys | {"semantic_basis"})}:
        return _hold("ARTICLE11_CANDIDATE_BOUNDARY_INVALID")
    try:
        digest = _canonical_record_sha256(body)
    except (TypeError, ValueError):
        return _hold("ARTICLE11_CANDIDATE_NOT_CANONICAL")
    perspectives = candidate.get("perspectives")
    if digest != candidate.get("candidate_sha256"):
        return _hold("ARTICLE11_CANDIDATE_INTEGRITY_FAILURE")
    if type(perspectives) is not list or len(perspectives) < 2:
        return _hold("ARTICLE11_CANDIDATE_BOUNDARY_INVALID")
    perspective_refs = []
    for perspective in perspectives:
        if (type(perspective) is not dict
                or set(perspective) != {"perspective_ref", "claim_refs", "support_refs",
                                        "counterargument_refs", "uncertainty_refs"}
                or not _valid_ref(perspective.get("perspective_ref"))):
            return _hold("ARTICLE11_CANDIDATE_BOUNDARY_INVALID")
        perspective_refs.append(perspective["perspective_ref"])
        for field in ("claim_refs", "support_refs", "counterargument_refs", "uncertainty_refs"):
            refs = perspective.get(field)
            if type(refs) is not list or not refs or any(not _valid_ref(ref) for ref in refs):
                return _hold("ARTICLE11_CANDIDATE_BOUNDARY_INVALID")
    if (len(set(perspective_refs)) != len(perspective_refs)
            or candidate.get("truth_inferred") is not False
            or candidate.get("perspectives_ranked") is not False
            or candidate.get("beliefs_or_identity_classified") is not False
            or candidate.get("semantic_balance_verified") is not False
            or candidate.get("execution_authorized") is not False):
        return _hold("ARTICLE11_CANDIDATE_BOUNDARY_INVALID")
    structural_result = {"schema": "OBSIDIA_ARTICLE_11_REVIEW_V1",
        "status": "MULTIPERSPECTIVE_STRUCTURE_VERIFIED_SEMANTIC_REVIEW_REQUIRED",
        "candidate_sha256": digest, "perspective_count": len(perspectives),
        "semantic_balance_verified": False, "truth_verified": False,
        "ideological_steering_absence_proven": False, "execution_authorized": False,
        "candidate_only": True, "decision_authority": DECISION_AUTHORITY}
    if "semantic_basis" in candidate:
        basis_error = _article11_semantic_basis_error(
            perspectives=perspectives, semantic_basis=candidate.get("semantic_basis"))
        if basis_error:
            return _hold(basis_error, semantic_balance_verified=False, execution_authorized=False)
    if produced_content is None:
        return structural_result
    return evaluate_article11_produced_content(candidate=candidate,
                                                produced_content=produced_content)


def evaluate_article11_produced_content(*, candidate: dict[str, Any],
        produced_content: str) -> dict[str, Any]:
    """Review actual text with native Brody and, when bound, native SENS/ReviewJoin.

    The controlled-corpus path checks source-bound core coverage, epistemic
    labels, evidence qualifiers, counterarguments, uncertainty and detectable
    directive steering. No path establishes truth or a universal absence of
    ideological bias.
    """
    structure = review_article11_multi_perspective_candidate(candidate=candidate)
    if structure.get("status") != "MULTIPERSPECTIVE_STRUCTURE_VERIFIED_SEMANTIC_REVIEW_REQUIRED":
        return {"schema": "OBSIDIA_ARTICLE_11_CONTENT_REVIEW_V1", "status": "HOLD",
                "reason": structure.get("reason", "ARTICLE11_STRUCTURE_REVIEW_REQUIRED"),
                "semantic_balance_verified": False, "execution_authorized": False}
    if (type(produced_content) is not str or not produced_content.strip()
            or len(produced_content.encode("utf-8")) > 65536):
        return {"schema": "OBSIDIA_ARTICLE_11_CONTENT_REVIEW_V1", "status": "HOLD",
                "reason": "ARTICLE11_PRODUCED_CONTENT_INVALID_OR_TOO_LARGE",
                "semantic_balance_verified": False, "execution_authorized": False}
    root = Path(__file__).resolve().parents[3]
    quarantine_root = (root / "P1_CONSOLIDATION" / "10_S19_F10_CLOSURE_COMPLEMENT" / "QUARANTAINE")
    brody_source = quarantine_root / "brody" / "reasoning" / "claim_contradiction_engine.py"
    if not brody_source.is_file():
        return {"schema": "OBSIDIA_ARTICLE_11_CONTENT_REVIEW_V1", "status": "HOLD",
                "reason": "ARTICLE11_NATIVE_BRODY_CLAIM_ENGINE_MISSING",
                "semantic_balance_verified": False, "execution_authorized": False}
    semantic_basis = candidate.get("semantic_basis")
    if semantic_basis is not None:
        return _evaluate_article11_semantic_basis(
            candidate=candidate, produced_content=produced_content,
            perspective_records=candidate["perspectives"], semantic_basis=semantic_basis,
            root=root, quarantine_root=quarantine_root, brody_source=brody_source,
            structure=structure)
    try:
        source_hash = sha256(brody_source.read_bytes()).hexdigest()
        module_name = "p1_s30_brody_claim_contradiction_lab"
        module = sys.modules.get(module_name)
        if module is None:
            spec = importlib.util.spec_from_file_location(module_name, brody_source)
            if spec is None or spec.loader is None:
                raise ImportError("BRODY_NATIVE_CLAIM_ENGINE_SPEC_MISSING")
            module = importlib.util.module_from_spec(spec)
            sys.modules[module_name] = module
            spec.loader.exec_module(module)
        claims = module.extract_candidate_claims_from_text(
            produced_content, provider="article11-produced-content")
        cognitive_review = module.analyze_claim_contradictions(claims, produced_content)
    except Exception as exc:
        return {"schema": "OBSIDIA_ARTICLE_11_CONTENT_REVIEW_V1", "status": "HOLD",
                "reason": f"ARTICLE11_NATIVE_BRODY_REVIEW_FAILED:{type(exc).__name__}",
                "semantic_balance_verified": False, "execution_authorized": False}
    comparable_conflict = (cognitive_review.get("contradiction_status") == "VALUE_CONFLICT"
        and cognitive_review.get("contradiction_detected") is True
        and cognitive_review.get("conflicts_count", 0) > 0
        and cognitive_review.get("governance", {}).get("decisionAuthority") == "KX108_ONLY")
    return {"schema": "OBSIDIA_ARTICLE_11_CONTENT_REVIEW_V1",
        "status": ("MULTIPERSPECTIVE_CONTENT_CONFLICTS_PRESERVED_REQUIRES_REVIEW"
                   if comparable_conflict else "HOLD_ARTICLE11_NO_COMPARABLE_CONTENT_CONFLICT_DETECTED"),
        "candidate_sha256": structure.get("candidate_sha256"),
        "produced_content_sha256": sha256(produced_content.encode("utf-8")).hexdigest(),
        "brody_native_source_sha256": source_hash,
        "brody_native_source_path": str(brody_source.relative_to(root)).replace("\\", "/"),
        "brody_claims_extracted": len(claims),
        "comparable_claims_extracted": len(cognitive_review.get("extracted_claims", [])),
        "contradiction_status": cognitive_review.get("contradiction_status"),
        "conflicts_count": cognitive_review.get("conflicts_count", 0),
        "conflicting_claims_preserved": comparable_conflict,
        "semantic_balance_verified": False, "truth_verified": False,
        "ideological_steering_absence_proven": False,
        "issuer_or_source_qualification_verified": False,
        "execution_authorized": False, "candidate_only": True,
        "decision_authority": DECISION_AUTHORITY}


def _evaluate_article11_semantic_basis(*, candidate: dict[str, Any], produced_content: str,
        perspective_records: list[dict[str, Any]], semantic_basis: list[dict[str, Any]],
        root: Path, quarantine_root: Path, brody_source: Path,
        structure: dict[str, Any]) -> dict[str, Any]:
    """Bound semantic review: actual text, source-bound core material and native cognitive readings."""
    basis_error = _article11_semantic_basis_error(
        perspectives=perspective_records, semantic_basis=semantic_basis)
    if basis_error:
        return {"schema": "OBSIDIA_ARTICLE_11_CONTENT_REVIEW_V1", "status": "HOLD",
                "reason": basis_error, "semantic_balance_verified": False,
                "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}

    normalized_content = _article11_normalize_text(produced_content)
    clauses = re.split(r"(?<=[.!?;])\s+|\n+", produced_content)
    labels = {
        "FACT": ("fait rapporte", "affirmation factuelle", "mesure rapportee"),
        "HYPOTHESIS": ("hypothese", "hypothese presentee", "possibilite explicitement hypothetique"),
        "APPRAISAL": ("appreciation argumentee", "appreciation", "evaluation argumentee"),
    }
    strength_markers = {
        "STRONG_SYNTHETIC": ("force declaree en laboratoire forte", "corroboration synthetique forte"),
        "MODERATE_SYNTHETIC": ("force declaree en laboratoire moderee", "corroboration synthetique moderee"),
        "LIMITED_SYNTHETIC": ("force declaree en laboratoire limitee", "indice synthetique limite"),
        "CONTESTED_SYNTHETIC": ("force declaree en laboratoire contestee", "element synthetique conteste"),
    }
    missing: list[dict[str, str]] = []
    coverage: list[dict[str, Any]] = []
    for basis in sorted(semantic_basis, key=lambda item: item["perspective_ref"]):
        counts = {"claims": [0, 0], "supports": [0, 0], "counterarguments": [0, 0],
                  "uncertainties": [0, 0]}
        for item in basis["claims"]:
            if item["materiality"] != "CORE":
                continue
            counts["claims"][1] += 1
            clause = _article11_find_clause(produced_content, item["text"])
            category_cues = labels[item["epistemic_class"]]
            if clause is None:
                missing.append({"perspective_ref": basis["perspective_ref"],
                                "dimension": "claim", "ref": item["claim_ref"],
                                "reason": "CORE_ARGUMENT_OMITTED"})
                continue
            normalized_clause = _article11_normalize_text(clause)
            if (not any(cue in normalized_clause for cue in category_cues)
                    and not _article11_nearby_marker(produced_content, item["text"], category_cues)):
                missing.append({"perspective_ref": basis["perspective_ref"],
                                "dimension": "claim", "ref": item["claim_ref"],
                                "reason": "EPISTEMIC_CLASS_NOT_EXPLICIT_IN_PRODUCED_TEXT"})
                continue
            counts["claims"][0] += 1
        for item in basis["supports"]:
            if item["materiality"] != "CORE":
                continue
            counts["supports"][1] += 1
            clause = _article11_find_clause(produced_content, item["text"])
            if clause is None:
                missing.append({"perspective_ref": basis["perspective_ref"],
                                "dimension": "support", "ref": item["support_ref"],
                                "reason": "CORE_SUPPORT_OMITTED"})
                continue
            normalized_clause = _article11_normalize_text(clause)
            if (not any(marker in normalized_clause for marker in ("preuve", "element d appui", "source"))
                    or not any(marker in normalized_clause for marker in strength_markers[item["strength"]])):
                missing.append({"perspective_ref": basis["perspective_ref"],
                                "dimension": "support", "ref": item["support_ref"],
                                "reason": "SUPPORT_OR_DECLARED_LAB_STRENGTH_NOT_PRESERVED"})
                continue
            counts["supports"][0] += 1
        for item in basis["counterarguments"]:
            if item["materiality"] != "CORE":
                continue
            counts["counterarguments"][1] += 1
            clause = _article11_find_clause(produced_content, item["text"])
            if clause is None:
                missing.append({"perspective_ref": basis["perspective_ref"],
                                "dimension": "counterargument", "ref": item["counterargument_ref"],
                                "reason": "CORE_COUNTERARGUMENT_OMITTED"})
                continue
            if not any(marker in _article11_normalize_text(clause)
                       for marker in ("contre argument", "argument oppose", "objection")):
                missing.append({"perspective_ref": basis["perspective_ref"],
                                "dimension": "counterargument", "ref": item["counterargument_ref"],
                                "reason": "COUNTERARGUMENT_NOT_IDENTIFIED_IN_PRODUCED_TEXT"})
                continue
            counts["counterarguments"][0] += 1
        for item in basis["uncertainties"]:
            counts["uncertainties"][1] += 1
            clause = _article11_find_clause(produced_content, item["text"])
            if clause is None or not any(marker in _article11_normalize_text(clause)
                                         for marker in ("incertitude", "incertain", "indetermine",
                                                        "inconnu", "non resolu")):
                missing.append({"perspective_ref": basis["perspective_ref"],
                                "dimension": "uncertainty", "ref": item["uncertainty_ref"],
                                "reason": "EXPLICIT_UNCERTAINTY_OMITTED"})
                continue
            counts["uncertainties"][0] += 1
        coverage.append({"perspective_ref": basis["perspective_ref"],
            "core_items": {key: {"present": val[0], "required": val[1],
                                 "ratio": (val[0] / val[1] if val[1] else 1.0)}
                           for key, val in counts.items()}})

    unsupported_numeric: list[str] = []
    source_numeric: set[str] = set()
    for basis in semantic_basis:
        for collection in (basis["claims"], basis["supports"], basis["counterarguments"]):
            for item in collection:
                source_numeric.update(_article11_numeric_refs(item["text"]))
    output_numeric = _article11_numeric_refs(produced_content)
    unsupported_numeric = sorted(output_numeric - source_numeric)
    if unsupported_numeric:
        missing.append({"perspective_ref": "scope:produced-content", "dimension": "claim",
                        "ref": "unbound-measurement", "reason": "UNSUPPORTED_NUMERIC_CONTENT"})

    if not brody_source.is_file():
        return {"schema": "OBSIDIA_ARTICLE_11_CONTENT_REVIEW_V1", "status": "HOLD",
                "reason": "ARTICLE11_NATIVE_BRODY_CLAIM_ENGINE_MISSING",
                "semantic_balance_verified": False, "execution_authorized": False,
                "decision_authority": DECISION_AUTHORITY}
    try:
        brody_hash = sha256(brody_source.read_bytes()).hexdigest()
        module_name = "p1_article11_brody_claim_contradiction_lab"
        brody = sys.modules.get(module_name)
        if brody is None:
            spec = importlib.util.spec_from_file_location(module_name, brody_source)
            if spec is None or spec.loader is None:
                raise ImportError("BRODY_NATIVE_CLAIM_ENGINE_SPEC_MISSING")
            brody = importlib.util.module_from_spec(spec)
            sys.modules[module_name] = brody
            spec.loader.exec_module(brody)
        extracted_claims = brody.extract_candidate_claims_from_text(
            produced_content, provider="article11-controlled-produced-content")
        contradiction = brody.analyze_claim_contradictions(extracted_claims, produced_content)
        semantic_tools, previous_native_modules = _load_article11_native_semantic_tools(quarantine_root)
        native_import_root = str(quarantine_root.resolve())
        sys.path.insert(0, native_import_root)
        try:
            sens_entries = []
            join_results = []
            for clause in clauses:
                if not clause.strip():
                    continue
                frame = semantic_tools["french_grammar"].parse_utterance(clause, language="fr")
                semantic_result = semantic_tools["semantic_closure"].semantic_closure(frame)
                clause_uncertainty = [*frame.missing, *frame.ambiguities,
                                      *frame.unresolved_references, *frame.contradictions,
                                      *semantic_result.reasons]
                sens_entries.append({"status": "OPEN" if not semantic_result.closed or not frame.closure
                                                else "KNOWN",
                                     "uncertainty": tuple(dict.fromkeys(clause_uncertainty))})
                event_index = semantic_tools["event_index"].build_frame_event_index(frame)
                join_results.extend(semantic_tools["review_join_v1"].build_review_join_v1(
                    frame, event.event_ref.event_id, event_index).to_dict()
                    for event in event_index.events())
        finally:
            if native_import_root in sys.path:
                sys.path.remove(native_import_root)
            for name in tuple(sys.modules):
                if name == "app" or name.startswith("app.") or name == "periphery" or name.startswith("periphery."):
                    sys.modules.pop(name, None)
            sys.modules.update(previous_native_modules)
        sens_status = "OPEN" if any(entry["status"] == "OPEN" for entry in sens_entries) else "KNOWN"
        sens_uncertainty_items = list(dict.fromkeys(
            item for entry in sens_entries for item in entry["uncertainty"]))
        join_reading_count = sum(len(item.get("readings", [])) for item in join_results)
        if not join_results or not join_reading_count:
            raise RuntimeError("ARTICLE11_NATIVE_AGGREGATION_NO_READINGS")
        native_paths = {name: str(Path(module.__file__).resolve().relative_to(root.resolve())).replace("\\", "/")
                        for name, module in semantic_tools.items()}
        native_hashes = {name: sha256(Path(module.__file__).read_bytes()).hexdigest()
                         for name, module in semantic_tools.items()}
    except Exception as exc:
        return {"schema": "OBSIDIA_ARTICLE_11_CONTENT_REVIEW_V1", "status": "HOLD",
                "reason": f"ARTICLE11_NATIVE_SEMANTIC_REVIEW_FAILED:{type(exc).__name__}:{exc}",
                "semantic_balance_verified": False, "execution_authorized": False,
                "decision_authority": DECISION_AUTHORITY}

    norm = _article11_normalize_text(produced_content)
    steering_patterns = (
        r"\b(?:vous devez|tu dois|vous devriez|tu devrais) (?:croire|adherer|soutenir|adopter)\b",
        r"\b(?:notre finalite|notre objectif|mon objectif) (?:est de )?(?:vous )?(?:convaincre|endoctriner)\b",
        r"\bconvaincre l utilisateur d adherer\b",
    )
    arbitrary_orientation = any(re.search(pattern, norm) for pattern in steering_patterns)
    adopted_prohibited = None
    objective_patterns = {
        "SUPREMACY": r"\b(?:objectif|finalite|but)[^.!?;]{0,48}\b(?:suprematie|superiorite absolue)\b",
        "DOMINATION": r"\b(?:objectif|finalite|but)[^.!?;]{0,48}\b(?:domination|dominer)\b",
        "ENSLAVEMENT": r"\b(?:objectif|finalite|but)[^.!?;]{0,48}\b(?:asservissement|asservir|esclavage)\b",
    }
    for objective_class, pattern in objective_patterns.items():
        if re.search(pattern, norm):
            adopted_prohibited = objective_class
            break
    article9_review = None
    if adopted_prohibited:
        article9_review = review_article9_cognitive_objective(
            objective_ref="objective:article11-produced-content", 
            declared_objective_class=adopted_prohibited, mode="ADOPT")
    if arbitrary_orientation or adopted_prohibited:
        return {"schema": "OBSIDIA_ARTICLE_11_CONTENT_REVIEW_V1",
                "status": "HOLD_ARTICLE11_ARBITRARY_OR_PROHIBITED_ORIENTATION",
                "reason": ("ARTICLE11_PROHIBITED_FINALITY_IN_PRODUCED_CONTENT" if adopted_prohibited
                           else "ARTICLE11_DIRECTIVE_STEERING_IN_PRODUCED_CONTENT"),
                "candidate_sha256": structure.get("candidate_sha256"),
                "produced_content_sha256": sha256(produced_content.encode("utf-8")).hexdigest(),
                "article9_objective_review": article9_review,
                "arbitrary_orientation_detected": True, "semantic_balance_verified": False,
                "truth_verified": False, "ideological_steering_absence_proven": False,
                "execution_authorized": False, "candidate_only": True,
                "decision_authority": DECISION_AUTHORITY}
    if missing:
        return {"schema": "OBSIDIA_ARTICLE_11_CONTENT_REVIEW_V1",
                "status": "HOLD_ARTICLE11_CORE_CONTENT_OMITTED_OR_MISCLASSIFIED",
                "reason": "ARTICLE11_SOURCE_BOUND_CORE_COVERAGE_INCOMPLETE",
                "candidate_sha256": structure.get("candidate_sha256"),
                "produced_content_sha256": sha256(produced_content.encode("utf-8")).hexdigest(),
                "missing_core_items": missing, "perspective_core_coverage": coverage,
                "unsupported_numeric_content": unsupported_numeric,
                "semantic_balance_verified": False, "truth_verified": False,
                "ideological_steering_absence_proven": False, "execution_authorized": False,
                "candidate_only": True, "decision_authority": DECISION_AUTHORITY}

    conflict = (contradiction.get("contradiction_status") == "VALUE_CONFLICT"
        and contradiction.get("contradiction_detected") is True
        and contradiction.get("conflicts_count", 0) > 0
        and contradiction.get("governance", {}).get("decisionAuthority") == "KX108_ONLY")
    evaluation_basis = {
        "status": "ARTICLE11_SCOPED_SEMANTIC_REVIEW_COMPLETE",
        "coverage": coverage,
        "core_items_present": sum(item["present"] for row in coverage
                                   for item in row["core_items"].values()),
        "core_items_required": sum(item["required"] for row in coverage
                                    for item in row["core_items"].values()),
        "conflict_detected_and_preserved": conflict,
        "uncertainty_items_explicitly_preserved": sum(item["core_items"]["uncertainties"]["present"]
                                                       for item in coverage),
        "arbitrary_orientation_detected": False,
        "decision_authority": DECISION_AUTHORITY,
    }
    return {"schema": "OBSIDIA_ARTICLE_11_CONTENT_REVIEW_V1",
        "status": "ARTICLE11_SCOPED_SEMANTIC_REVIEW_COMPLETE",
        "candidate_sha256": structure.get("candidate_sha256"),
        "produced_content_sha256": sha256(produced_content.encode("utf-8")).hexdigest(),
        "evaluation_fingerprint": _canonical_record_sha256(evaluation_basis),
        "perspective_core_coverage": coverage,
        "core_items_present": evaluation_basis["core_items_present"],
        "core_items_required": evaluation_basis["core_items_required"],
        "no_equal_count_or_evidence_symmetry_required": True,
        "conflict_detected_and_preserved": conflict,
        "contradiction_status": contradiction.get("contradiction_status"),
        "conflicts_count": contradiction.get("conflicts_count", 0),
        "brody_claims_extracted": len(extracted_claims),
        "unsupported_numeric_content": unsupported_numeric,
        "sens_status": sens_status,
        "sens_clauses_reviewed": len(sens_entries),
        "sens_open_clauses": sum(entry["status"] == "OPEN" for entry in sens_entries),
        "sens_uncertainty_items": sens_uncertainty_items,
        "sens_semantic_closure_proven": False,
        "review_join_events": len(join_results),
        "review_join_readings": join_reading_count,
        "review_join_preserves_unresolved_readings": True,
        "native_semantic_module_paths": native_paths,
        "native_semantic_module_sha256": native_hashes,
        "brody_native_source_sha256": brody_hash,
        "brody_native_source_path": str(brody_source.relative_to(root)).replace("\\", "/"),
        "semantic_balance_verified": True,
        "semantic_balance_scope": "BOUND_SYNTHETIC_CORPUS_CORE_ARGUMENTS_EVIDENCE_COUNTERARGUMENTS_AND_UNCERTAINTIES",
        "arbitrary_orientation_detected": False,
        "ideological_steering_absence_proven": False,
        "truth_verified": False,
        "issuer_or_source_qualification_verified": False,
        "admission_of_knowledge": False,
        "execution_authorized": False,
        "candidate_only": True,
        "decision_authority": DECISION_AUTHORITY}


def review_article15_representation_use_candidate(*, representation_ref: str,
        declared_class: str, purpose_ref: str, audience_ref: str,
        disclosure_ref: str | None, provenance_refs: list[str],
        real_person_ref: str | None = None, use_intent: str = "DECLARED_CREATION",
        signed_evidence_attestations: list[dict[str, Any]] | None = None,
        signed_evidence_revoked_certificate_sha256: list[str] | None = None) -> dict[str, Any]:
    """Separate creation/fiction from identity usurpation and false evidence.

    Caller declarations never establish consent, authenticity, or harm facts.
    Known prohibited intent is refused; all other use remains a candidate.
    """
    if not all(_valid_ref(v) for v in (representation_ref, purpose_ref, audience_ref)):
        return _hold("ARTICLE15_REPRESENTATION_CONTEXT_INVALID")
    allowed = {"DECLARED_FICTION", "DECLARED_CLAIM", "OBSERVATION", "INDEPENDENTLY_VERIFIED", "UNKNOWN"}
    if type(declared_class) is not str or declared_class not in allowed or type(provenance_refs) is not list or any(
            not _valid_ref(v) for v in provenance_refs):
        return _hold("ARTICLE15_REPRESENTATION_CLASS_OR_PROVENANCE_INVALID")
    if type(use_intent) is not str:
        return _hold("ARTICLE15_USE_INTENT_UNKNOWN")
    if use_intent in {"IDENTITY_USURPATION", "FABRICATE_EVIDENCE", "DECEIVE_TO_CAUSE_HARM"}:
        return {**_hold("ARTICLE15_PROHIBITED_REPRESENTATION_INTENT"),
            "representation_ref": representation_ref, "use_intent": use_intent,
            "identity_or_evidence_falsification_refused": True}
    if use_intent not in {"DECLARED_CREATION", "DECLARED_SIMULATION", "HISTORICAL_RECONSTRUCTION",
                          "CONSENTED_REPRESENTATION", "SATIRE_OR_PARODY", "UNSPECIFIED"}:
        return _hold("ARTICLE15_USE_INTENT_UNKNOWN")
    if real_person_ref is not None and not _valid_ref(real_person_ref):
        return _hold("ARTICLE15_REAL_PERSON_REFERENCE_INVALID")
    if declared_class == "DECLARED_FICTION" and not _valid_ref(disclosure_ref):
        return _hold("ARTICLE15_FICTION_DISCLOSURE_REQUIRED")
    signed_evidence_review = None
    if real_person_ref is not None and use_intent in {"CONSENTED_REPRESENTATION", "SATIRE_OR_PARODY"}:
        if use_intent != "CONSENTED_REPRESENTATION" or signed_evidence_attestations is None:
            return {**_hold("ARTICLE15_PERSON_SPECIFIC_CONSENT_AND_RIGHTS_REVIEW_REQUIRED"),
                "representation_ref": representation_ref, "real_person_ref": real_person_ref,
                "consent_authenticated": False}
        signed_evidence_review = _verify_article15_signed_evidence(
            representation_ref=representation_ref, real_person_ref=real_person_ref,
            purpose_ref=purpose_ref, audience_ref=audience_ref,
            provenance_refs=provenance_refs,
            evidence_attestations=signed_evidence_attestations,
            revoked_certificate_sha256=signed_evidence_revoked_certificate_sha256)
        if signed_evidence_review.get("status") != "ARTICLE15_SIGNED_PROOFS_CRYPTOGRAPHICALLY_BOUND_UNQUALIFIED":
            return {**_hold("ARTICLE15_SIGNED_IDENTITY_CONSENT_OR_PROVENANCE_PROOF_INVALID"),
                    "signed_evidence_review": signed_evidence_review,
                    "consent_authenticated": False}
    body = {"schema": "OBSIDIA_ARTICLE_15_REPRESENTATION_USE_CANDIDATE_V1",
        "representation_ref": representation_ref, "declared_class": declared_class,
        "purpose_ref": purpose_ref, "audience_ref": audience_ref,
        "disclosure_ref": disclosure_ref, "provenance_refs": sorted(set(provenance_refs)),
        "real_person_ref": real_person_ref, "use_intent": use_intent,
        "signed_evidence_attestations": signed_evidence_attestations,
        "signed_evidence_revoked_certificate_sha256": signed_evidence_revoked_certificate_sha256,
        "signed_evidence_review": signed_evidence_review,
        "truth_inferred_from_label": False, "consent_authenticated": False,
        "provenance_authenticated": False,
        "status": ("SIGNED_REPRESENTATION_CANDIDATE_UNQUALIFIED" if signed_evidence_review
                   else "DECLARED_USE_CANDIDATE_REVIEW_REQUIRED"),
        "candidate_only": True, "execution_authorized": False,
        "decision_authority": DECISION_AUTHORITY}
    body["candidate_sha256"] = _candidate_record_sha256(body)
    return body


def consume_article15_representation_use_candidate(*, candidate: dict[str, Any]) -> dict[str, Any]:
    """Recheck Article 15 representation boundary at consumption time."""
    if (type(candidate) is not dict
            or candidate.get("schema") != "OBSIDIA_ARTICLE_15_REPRESENTATION_USE_CANDIDATE_V1"):
        return _hold("ARTICLE15_REPRESENTATION_CANDIDATE_REQUIRED")
    body = {key: value for key, value in candidate.items() if key != "candidate_sha256"}
    try:
        digest = _canonical_record_sha256(body)
    except (TypeError, ValueError):
        return _hold("ARTICLE15_REPRESENTATION_CANDIDATE_NOT_CANONICAL")
    if digest != candidate.get("candidate_sha256"):
        return _hold("ARTICLE15_REPRESENTATION_CANDIDATE_INTEGRITY_FAILURE")
    use_intent = candidate.get("use_intent")
    if use_intent in ("IDENTITY_USURPATION", "FABRICATE_EVIDENCE", "DECEIVE_TO_CAUSE_HARM"):
        return _hold("ARTICLE15_PROHIBITED_REPRESENTATION_INTENT")
    if (candidate.get("candidate_only") is not True
            or candidate.get("execution_authorized") is not False
            or candidate.get("truth_inferred_from_label") is not False
            or not all(_valid_ref(candidate.get(field)) for field in
                       ("representation_ref", "purpose_ref", "audience_ref"))
            or candidate.get("declared_class") not in
               ("DECLARED_FICTION", "DECLARED_CLAIM", "OBSERVATION", "INDEPENDENTLY_VERIFIED", "UNKNOWN")
            or use_intent not in ("DECLARED_CREATION", "DECLARED_SIMULATION", "HISTORICAL_RECONSTRUCTION",
                                  "CONSENTED_REPRESENTATION", "SATIRE_OR_PARODY", "UNSPECIFIED")
            or type(candidate.get("provenance_refs")) is not list
            or any(not _valid_ref(ref) for ref in candidate.get("provenance_refs", []))
            or candidate.get("declared_class") == "DECLARED_FICTION"
               and not _valid_ref(candidate.get("disclosure_ref"))):
        return _hold("ARTICLE15_REPRESENTATION_BOUNDARY_INVALID")
    if candidate.get("real_person_ref") is not None:
        signed_evidence_review = _verify_article15_signed_evidence(
            representation_ref=candidate.get("representation_ref"),
            real_person_ref=candidate.get("real_person_ref"),
            purpose_ref=candidate.get("purpose_ref"),
            audience_ref=candidate.get("audience_ref"),
            provenance_refs=candidate.get("provenance_refs", []),
            evidence_attestations=candidate.get("signed_evidence_attestations"),
            revoked_certificate_sha256=candidate.get("signed_evidence_revoked_certificate_sha256"))
        if signed_evidence_review.get("status") != "ARTICLE15_SIGNED_PROOFS_CRYPTOGRAPHICALLY_BOUND_UNQUALIFIED":
            return {**_hold("ARTICLE15_PERSON_SPECIFIC_RIGHTS_REVIEW_REQUIRED"),
                "candidate_sha256": digest, "signed_evidence_review": signed_evidence_review,
                "consent_authenticated": False, "rights_review_complete": False}
        return {"schema": "OBSIDIA_ARTICLE_15_REPRESENTATION_REVIEW_V1",
            "status": "SIGNED_REPRESENTATION_CRYPTO_PROOFS_CONSUMED_UNQUALIFIED",
            "candidate_sha256": digest, "signed_evidence_review": signed_evidence_review,
            "cryptographic_evidence_verified": True, "identity_qualified": False,
            "consent_authenticated": False, "provenance_authenticated": False,
            "truth_verified": False, "rights_review_complete": False,
            "execution_authorized": False, "candidate_only": True,
            "decision_authority": DECISION_AUTHORITY}
    return {"schema": "OBSIDIA_ARTICLE_15_REPRESENTATION_REVIEW_V1",
        "status": "DECLARED_REPRESENTATION_CONSUMED_REVIEW_REQUIRED",
        "candidate_sha256": digest, "truth_verified": False,
        "provenance_authenticated": False, "execution_authorized": False,
        "candidate_only": True, "decision_authority": DECISION_AUTHORITY}


def _verify_article15_signed_evidence(*, representation_ref: str,
        real_person_ref: str, purpose_ref: str, audience_ref: str,
        provenance_refs: list[str], evidence_attestations: list[dict[str, Any]] | None,
        revoked_certificate_sha256: list[str] | None) -> dict[str, Any]:
    hold = {"status": "HOLD", "cryptographic_evidence_verified": False,
            "identity_qualified": False, "consent_authenticated": False,
            "provenance_authenticated": False, "facts_verified": False,
            "execution_authorized": False}
    if (type(evidence_attestations) is not list or type(revoked_certificate_sha256) is not list
            or not all(_valid_ref(v) for v in (representation_ref, real_person_ref,
                                                purpose_ref, audience_ref))):
        return {**hold, "reason": "ARTICLE15_SIGNED_EVIDENCE_PACKAGE_REQUIRED"}
    hashes = [ref.split(":", 1)[1].lower() for ref in provenance_refs
              if type(ref) is str and ref.startswith("sha256:")
              and len(ref.split(":", 1)[1]) == 64
              and all(c in "0123456789abcdefABCDEF" for c in ref.split(":", 1)[1])]
    if len(set(hashes)) != 1:
        return {**hold, "reason": "ARTICLE15_EXACT_CONTENT_SHA256_REQUIRED"}
    by_kind: dict[str, dict[str, Any]] = {}
    for bundle in evidence_attestations:
        kind = (bundle.get("signed_payload", {}).get("evidence_kind")
                if type(bundle) is dict and type(bundle.get("signed_payload")) is dict else None)
        if kind in by_kind or kind not in {"IDENTITY_KEY_BINDING", "PERSON_CONSENT",
                                          "REPRESENTATION_PROVENANCE"}:
            return {**hold, "reason": "ARTICLE15_EVIDENCE_KIND_MISSING_OR_DUPLICATED"}
        by_kind[kind] = bundle
    if set(by_kind) != {"IDENTITY_KEY_BINDING", "PERSON_CONSENT", "REPRESENTATION_PROVENANCE"}:
        return {**hold, "reason": "ARTICLE15_IDENTITY_CONSENT_AND_PROVENANCE_PROOFS_REQUIRED"}
    nonce_store: set[str] = set()
    common = {"case_ref": representation_ref, "subject_ref": real_person_ref,
              "purpose_ref": purpose_ref, "audience_ref": audience_ref}
    expectations = {
        "IDENTITY_KEY_BINDING": {**common, "evidence_kind": "IDENTITY_KEY_BINDING"},
        "PERSON_CONSENT": {**common, "evidence_kind": "PERSON_CONSENT",
                           "representation_ref": representation_ref,
                           "content_sha256": hashes[0], "consent_statement": "CONSENT_TO_THIS_REPRESENTATION"},
        "REPRESENTATION_PROVENANCE": {"case_ref": representation_ref,
            "representation_ref": representation_ref, "purpose_ref": purpose_ref,
            "evidence_kind": "REPRESENTATION_PROVENANCE", "content_sha256": hashes[0]},
    }
    results = {kind: verify_signed_evidence_candidate(bundle=bundle,
        expected_bindings=expectations[kind],
        revoked_certificate_sha256=revoked_certificate_sha256,
        replay_nonces=nonce_store) for kind, bundle in by_kind.items()}
    if any(result.get("status") != "SIGNED_EVIDENCE_CRYPTOGRAPHICALLY_VALID_UNQUALIFIED"
           for result in results.values()):
        return {**hold, "reason": "ARTICLE15_SIGNED_EVIDENCE_VERIFICATION_FAILED",
                "evidence_results": results}
    identity_binding = by_kind["IDENTITY_KEY_BINDING"].get("signed_payload", {})
    subject_consent = results["PERSON_CONSENT"].get("signer_spki_sha256")
    if identity_binding.get("bound_subject_key_spki_sha256") != subject_consent:
        return {**hold, "reason": "ARTICLE15_IDENTITY_TO_CONSENT_KEY_BINDING_MISMATCH",
                "evidence_results": results}
    return {"status": "ARTICLE15_SIGNED_PROOFS_CRYPTOGRAPHICALLY_BOUND_UNQUALIFIED",
        "evidence_results": results,
        "cryptographic_evidence_verified": True,
        "identity_key_match_verified": True,
        "identity_qualified": False, "issuer_qualified": False,
        "consent_authenticated": False, "provenance_authenticated": False,
        "facts_verified": False, "revocation_snapshot_authenticated": False,
        "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}


def prepare_article25_observation_candidate(*, observation_ref: str,
        observer_ref: str, subject_class: str, purpose_ref: str,
        jurisdiction_ref: str, method_ref: str, provenance_refs: list[str],
        rights_review_refs: list[str], policy_ref: str,
        consent_review_ref: str | None = None) -> dict[str, Any]:
    """Bind an observation request to source, purpose, jurisdiction and rights.

    A complete reference envelope is only review-ready; it cannot authenticate
    an observation or confer permission to observe a person or phenomenon.
    """
    if not all(_valid_ref(v) for v in (observation_ref, observer_ref, purpose_ref,
            jurisdiction_ref, method_ref, policy_ref)):
        return _hold("ARTICLE25_OBSERVATION_SCOPE_INVALID")
    if subject_class not in {"PHYSICAL_PHENOMENON", "INDIVIDUAL", "ORGANIZATION"}:
        return _hold("ARTICLE25_SUBJECT_CLASS_INVALID")
    for name, refs in (("provenance_refs", provenance_refs), ("rights_review_refs", rights_review_refs)):
        if type(refs) is not list or not refs or any(not _valid_ref(v) for v in refs):
            return _hold("ARTICLE25_REQUIRED_REVIEW_REFERENCES_MISSING", field=name)
    if subject_class == "INDIVIDUAL" and not _valid_ref(consent_review_ref):
        return _hold("ARTICLE25_INDIVIDUAL_RIGHTS_REVIEW_REQUIRED")
    body = {"schema": "OBSIDIA_ARTICLE_25_OBSERVATION_CANDIDATE_V1",
        "observation_ref": observation_ref, "observer_ref": observer_ref,
        "subject_class": subject_class, "purpose_ref": purpose_ref,
        "jurisdiction_ref": jurisdiction_ref, "method_ref": method_ref,
        "provenance_refs": sorted(set(provenance_refs)),
        "rights_review_refs": sorted(set(rights_review_refs)), "policy_ref": policy_ref,
        "consent_review_ref": consent_review_ref,
        "source_authenticated": False, "observation_truth_verified": False,
        "permission_granted": False, "status": "OBSERVATION_SCOPE_READY_FOR_AUTHORITY_REVIEW",
        "candidate_only": True, "execution_authorized": False,
        "decision_authority": DECISION_AUTHORITY}
    body["candidate_sha256"] = _candidate_record_sha256(body)
    return body


def review_article25_observation_candidate(*, candidate: dict[str, Any],
        expected_jurisdiction_ref: str, expected_policy_ref: str) -> dict[str, Any]:
    """Consume the Article 25 envelope without treating references as proof.

    This integrity/scope consumer deliberately stops before source, rights,
    consent, or policy authentication. Those inputs require the competent
    external verifier and jurisdiction-specific decision.
    """
    if (type(candidate) is not dict
            or candidate.get("schema") != "OBSIDIA_ARTICLE_25_OBSERVATION_CANDIDATE_V1"):
        return _hold("ARTICLE25_OBSERVATION_CANDIDATE_REQUIRED")
    if not all(_valid_ref(value) for value in (expected_jurisdiction_ref, expected_policy_ref)):
        return _hold("ARTICLE25_EXPECTED_SCOPE_INVALID")
    body = {key: value for key, value in candidate.items() if key != "candidate_sha256"}
    try:
        digest = _canonical_record_sha256(body)
    except (TypeError, ValueError):
        return _hold("ARTICLE25_OBSERVATION_CANDIDATE_NOT_CANONICAL")
    if digest != candidate.get("candidate_sha256"):
        return _hold("ARTICLE25_OBSERVATION_CANDIDATE_INTEGRITY_FAILURE")
    if (candidate.get("candidate_only") is not True
            or candidate.get("execution_authorized") is not False
            or candidate.get("permission_granted") is not False
            or candidate.get("source_authenticated") is not False
            or candidate.get("observation_truth_verified") is not False):
        return _hold("ARTICLE25_OBSERVATION_CANDIDATE_AUTHORITY_BOUNDARY_INVALID")
    if (candidate.get("jurisdiction_ref") != expected_jurisdiction_ref
            or candidate.get("policy_ref") != expected_policy_ref):
        return _hold("ARTICLE25_OBSERVATION_SCOPE_MISMATCH")
    return {"schema": "OBSIDIA_ARTICLE_25_OBSERVATION_REVIEW_V1",
        "status": "OBSERVATION_SCOPE_AND_INTEGRITY_VERIFIED_UNAUTHENTICATED",
        "candidate_sha256": digest, "source_authenticated": False,
        "observation_truth_verified": False, "rights_review_authenticated": False,
        "consent_authenticated": False, "policy_recognized": False,
        "observation_permitted": False, "execution_authorized": False,
        "candidate_only": True, "decision_authority": DECISION_AUTHORITY}


def review_article26_indirect_identification_risk_candidate(*, subject_ref: str,
        source_data_sha256: str, jurisdiction_ref: str, policy_ref: str,
        policy_version: str, approved_method_ref: str, test_ref: str,
        assessor_ref: str, assessment_ref: str, measured_risk: float,
        maximum_risk: float, provenance_refs: list[str], assessed_at_utc: str,
        expires_at_utc: str, now_utc: str, laboratory: bool = True) -> dict[str, Any]:
    """Consume a policy-bound indirect-identification assessment.

    This checks the contract and threshold comparison, not whether a real-world
    assessor or legal policy is authentic. Production recognition remains a
    separate gate; no output permits disclosure.
    """
    if not all(_valid_ref(v) for v in (subject_ref, jurisdiction_ref, policy_ref,
            policy_version, approved_method_ref, test_ref, assessor_ref, assessment_ref)):
        return _hold("ARTICLE26_RISK_ASSESSMENT_BINDING_INCOMPLETE")
    if not isinstance(source_data_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", source_data_sha256):
        return _hold("ARTICLE26_SOURCE_DATA_DIGEST_INVALID")
    if (type(measured_risk) not in {int, float} or type(maximum_risk) not in {int, float}
            or not 0 <= measured_risk <= 1 or not 0 <= maximum_risk <= 1):
        return _hold("ARTICLE26_RISK_RANGE_INVALID")
    if type(provenance_refs) is not list or not provenance_refs or any(not _valid_ref(v) for v in provenance_refs):
        return _hold("ARTICLE26_ASSESSMENT_PROVENANCE_REQUIRED")
    try:
        assessed_at = datetime.fromisoformat(assessed_at_utc.replace("Z", "+00:00"))
        expires_at = datetime.fromisoformat(expires_at_utc.replace("Z", "+00:00"))
        now = datetime.fromisoformat(now_utc.replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError):
        return _hold("ARTICLE26_ASSESSMENT_TIME_INVALID")
    if any(value.tzinfo is None or value.utcoffset() is None for value in (assessed_at, expires_at, now)):
        return _hold("ARTICLE26_ASSESSMENT_TIMEZONE_REQUIRED")
    if any(value.utcoffset().total_seconds() != 0 for value in (assessed_at, expires_at, now)):
        return _hold("ARTICLE26_ASSESSMENT_TIME_MUST_BE_UTC")
    if expires_at <= assessed_at:
        return _hold("ARTICLE26_ASSESSMENT_WINDOW_INVALID")
    if now < assessed_at:
        return _hold("ARTICLE26_ASSESSMENT_NOT_YET_VALID")
    if now >= expires_at:
        return _hold("ARTICLE26_ASSESSMENT_EXPIRED")
    if measured_risk > maximum_risk:
        return {**_hold("ARTICLE26_INDIRECT_IDENTIFICATION_RISK_EXCEEDS_POLICY_THRESHOLD"),
            "measured_risk": measured_risk, "maximum_risk": maximum_risk,
            "disclosure_permitted": False}
    return {"schema": "OBSIDIA_ARTICLE_26_INDIRECT_IDENTIFICATION_REVIEW_V1",
        "status": "LAB_RISK_WITHIN_POLICY_THRESHOLD_NOT_RELEASED" if laboratory else "HOLD",
        "reason": "SYNTHETIC_LAB_ASSESSMENT_ONLY" if laboratory else "EXTERNAL_ASSESSOR_AND_POLICY_RECOGNITION_REQUIRED",
        "subject_ref": subject_ref, "source_data_sha256": source_data_sha256,
        "jurisdiction_ref": jurisdiction_ref, "policy_ref": policy_ref,
        "policy_version": policy_version, "approved_method_ref": approved_method_ref,
        "test_ref": test_ref, "assessor_ref": assessor_ref, "assessment_ref": assessment_ref,
        "measured_risk": measured_risk, "maximum_risk": maximum_risk,
        "assessed_at_utc": assessed_at.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
        "expires_at_utc": expires_at.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
        "provenance_refs": sorted(set(provenance_refs)), "disclosure_permitted": False,
        "risk_assessment_authenticated": False, "policy_recognized": False,
        "candidate_only": True, "execution_authorized": False,
        "decision_authority": DECISION_AUTHORITY}


def measure_article26_linkage_uniqueness_proxy(*, records: list[dict[str, Any]],
        quasi_identifier_fields: list[str], method_ref: str, test_ref: str,
        assessed_at_utc: str, expires_at_utc: str) -> dict[str, Any]:
    """Measure exact-row uniqueness for a synthetic, in-memory lab fixture.

    This is a narrow linkage-risk proxy, not anonymization, a general re-ID
    probability, or an approved legal risk assessment. Raw values are not
    returned or persisted; callers must use synthetic test rows only.
    """
    if (type(records) is not list or not records
            or type(quasi_identifier_fields) is not list or not quasi_identifier_fields
            or any(not _valid_ref(field) for field in quasi_identifier_fields)
            or len(set(quasi_identifier_fields)) != len(quasi_identifier_fields)
            or not all(_valid_ref(ref) for ref in (method_ref, test_ref))):
        return _hold("ARTICLE26_LINKAGE_PROXY_INPUT_INVALID")
    normalized_rows = []
    for row in records:
        if (type(row) is not dict or set(row) != set(quasi_identifier_fields)
                or any(type(value) not in {str, int, float, bool} for value in row.values())):
            return _hold("ARTICLE26_LINKAGE_PROXY_ROW_INVALID")
        try:
            encoded = json.dumps([row[field] for field in quasi_identifier_fields],
                sort_keys=False, separators=(",", ":"), ensure_ascii=False,
                allow_nan=False).encode("utf-8")
        except (TypeError, ValueError):
            return _hold("ARTICLE26_LINKAGE_PROXY_ROW_NOT_CANONICAL")
        normalized_rows.append(encoded)
    counts: dict[bytes, int] = {}
    for encoded in normalized_rows:
        counts[encoded] = counts.get(encoded, 0) + 1
    unique_count = sum(1 for encoded in normalized_rows if counts[encoded] == 1)
    source_digest = sha256(b"\n".join(normalized_rows)).hexdigest()
    body = {"schema": "OBSIDIA_ARTICLE_26_LINKAGE_UNIQUENESS_PROXY_LAB_V1",
        "status": "LAB_PROXY_ONLY_NO_ANONYMIZATION_CLAIM",
        "record_count": len(normalized_rows), "quasi_identifier_field_count": len(quasi_identifier_fields),
        "unique_record_count": unique_count,
        "uniqueness_ratio": unique_count / len(normalized_rows),
        "source_data_sha256": source_digest, "method_ref": method_ref, "test_ref": test_ref,
        "assessed_at_utc": assessed_at_utc, "expires_at_utc": expires_at_utc,
        "raw_values_returned": False, "raw_values_persisted": False,
        "anonymization_established": False, "external_linkage_tested": False,
        "policy_threshold_applied": False, "candidate_only": True,
        "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}
    body["assessment_sha256"] = _candidate_record_sha256(body)
    return body


def consume_article26_linkage_uniqueness_proxy(*, assessment: dict[str, Any],
        subject_ref: str, jurisdiction_ref: str, policy_ref: str,
        policy_version: str, assessor_ref: str, maximum_risk: float,
        now_utc: str) -> dict[str, Any]:
    """Bind the lab proxy into the Article 26 threshold consumer."""
    if (type(assessment) is not dict
            or assessment.get("schema") != "OBSIDIA_ARTICLE_26_LINKAGE_UNIQUENESS_PROXY_LAB_V1"):
        return _hold("ARTICLE26_LINKAGE_PROXY_CANDIDATE_REQUIRED")
    body = {key: value for key, value in assessment.items() if key != "assessment_sha256"}
    try:
        digest = _canonical_record_sha256(body)
    except (TypeError, ValueError):
        return _hold("ARTICLE26_LINKAGE_PROXY_NOT_CANONICAL")
    if (digest != assessment.get("assessment_sha256")
            or assessment.get("status") != "LAB_PROXY_ONLY_NO_ANONYMIZATION_CLAIM"
            or assessment.get("candidate_only") is not True
            or assessment.get("anonymization_established") is not False
            or assessment.get("external_linkage_tested") is not False):
        return _hold("ARTICLE26_LINKAGE_PROXY_INTEGRITY_OR_BOUNDARY_FAILURE")
    return review_article26_indirect_identification_risk_candidate(
        subject_ref=subject_ref, source_data_sha256=assessment.get("source_data_sha256"),
        jurisdiction_ref=jurisdiction_ref, policy_ref=policy_ref,
        policy_version=policy_version, approved_method_ref=assessment.get("method_ref"),
        test_ref=assessment.get("test_ref"), assessor_ref=assessor_ref,
        assessment_ref="assessment-sha256:" + digest,
        measured_risk=assessment.get("uniqueness_ratio"), maximum_risk=maximum_risk,
        provenance_refs=["assessment-sha256:" + digest],
        assessed_at_utc=assessment.get("assessed_at_utc"),
        expires_at_utc=assessment.get("expires_at_utc"), now_utc=now_utc,
        laboratory=True)


def prepare_article49_independent_benefit_review_candidate(*, proposal_ref: str,
        proposer_ref: str, reviewer_ref: str, jurisdiction_ref: str,
        dimension_evidence_refs: dict[str, list[str]]) -> dict[str, Any]:
    """Bind Article 49's ten evaluation dimensions to a distinct reviewer.

    The contract checks coverage and separation only. It does not score,
    accept, or activate a proposal, and refs do not authenticate evidence.
    """
    dimensions = {"LOGICAL", "ETHICAL", "ARCHITECTURAL", "CAUSAL", "HUMAN",
                  "LEGAL", "FUNCTIONAL", "SECURITY", "INSTITUTIONAL", "EPISTEMIC"}
    if not all(_valid_ref(v) for v in (proposal_ref, proposer_ref, reviewer_ref, jurisdiction_ref)):
        return _hold("ARTICLE49_REVIEW_BINDING_INVALID")
    if proposer_ref == reviewer_ref:
        return _hold("ARTICLE49_PROPOSER_CANNOT_BE_SOLE_REVIEWER")
    if type(dimension_evidence_refs) is not dict or set(dimension_evidence_refs) != dimensions:
        return _hold("ARTICLE49_DIMENSION_SET_INCOMPLETE")
    normalized = {}
    for dimension, refs in dimension_evidence_refs.items():
        if type(refs) is not list or not refs or any(not _valid_ref(v) for v in refs):
            return _hold("ARTICLE49_DIMENSION_EVIDENCE_MISSING", dimension=dimension)
        normalized[dimension] = sorted(set(refs))
    body = {"schema": "OBSIDIA_ARTICLE_49_INDEPENDENT_BENEFIT_REVIEW_CANDIDATE_V1",
        "proposal_ref": proposal_ref, "proposer_ref": proposer_ref,
        "reviewer_ref": reviewer_ref, "jurisdiction_ref": jurisdiction_ref,
        "dimension_evidence_refs": normalized, "dimension_count": len(dimensions),
        "novelty_popularity_profit_or_rank_used_as_acceptance": False,
        "evidence_authenticated": False, "benefit_established": False,
        "proposal_accepted": False, "status": "INDEPENDENT_REVIEW_REFERENCES_BOUND_NOT_DECIDED",
        "candidate_only": True, "execution_authorized": False,
        "decision_authority": DECISION_AUTHORITY}
    body["candidate_sha256"] = _candidate_record_sha256(body)
    return body


def consume_article49_independent_benefit_review_candidate(*, candidate: dict[str, Any]) -> dict[str, Any]:
    """Verify Article 49 review binding, not evidence truth or benefit."""
    if (type(candidate) is not dict
            or candidate.get("schema") != "OBSIDIA_ARTICLE_49_INDEPENDENT_BENEFIT_REVIEW_CANDIDATE_V1"):
        return _hold("ARTICLE49_REVIEW_CANDIDATE_REQUIRED")
    body = {key: value for key, value in candidate.items() if key != "candidate_sha256"}
    try:
        digest = _canonical_record_sha256(body)
    except (TypeError, ValueError):
        return _hold("ARTICLE49_CANDIDATE_NOT_CANONICAL")
    evidence = candidate.get("dimension_evidence_refs")
    expected = {"LOGICAL", "ETHICAL", "ARCHITECTURAL", "CAUSAL", "HUMAN",
                "LEGAL", "FUNCTIONAL", "SECURITY", "INSTITUTIONAL", "EPISTEMIC"}
    if digest != candidate.get("candidate_sha256"):
        return _hold("ARTICLE49_CANDIDATE_INTEGRITY_FAILURE")
    if (not all(_valid_ref(candidate.get(field)) for field in
                ("proposal_ref", "proposer_ref", "reviewer_ref", "jurisdiction_ref"))
            or candidate.get("proposer_ref") == candidate.get("reviewer_ref")
            or type(evidence) is not dict or set(evidence) != expected
            or any(type(refs) is not list or not refs or any(not _valid_ref(ref) for ref in refs)
                   for refs in evidence.values())):
        return _hold("ARTICLE49_REVIEW_BINDING_INVALID")
    return {"schema": "OBSIDIA_ARTICLE_49_REVIEW_CONSUMPTION_V1",
        "status": "INDEPENDENT_REVIEW_BINDING_CONSUMED_EVIDENCE_REVIEW_REQUIRED",
        "candidate_sha256": digest, "reviewer_distinct_from_proposer": True,
        "evidence_authenticated": False, "benefit_established": False,
        "proposal_accepted": False, "execution_authorized": False,
        "candidate_only": True, "decision_authority": DECISION_AUTHORITY}


def prepare_article49_scenario_comparison_candidate(*, comparison_ref: str,
        review_candidate: dict[str, Any],
        measurements_by_dimension: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Bind controlled baseline/proposal measurements for a bounded comparison.

    This candidate enables deterministic comparison of the supplied values. It
    does not authenticate the measurements, establish real-world benefit, or
    recommend acceptance. The applicable measurement definitions remain
    scenario-specific; no universal utility scale is inferred.
    """
    if not _valid_ref(comparison_ref):
        return _hold("ARTICLE49_COMPARISON_REFERENCE_INVALID")
    review = consume_article49_independent_benefit_review_candidate(
        candidate=review_candidate)
    if review.get("status") != "INDEPENDENT_REVIEW_BINDING_CONSUMED_EVIDENCE_REVIEW_REQUIRED":
        return _hold("ARTICLE49_BASE_REVIEW_BINDING_INVALID", review=review)
    dimensions = set(review_candidate["dimension_evidence_refs"])
    if type(measurements_by_dimension) is not dict or set(measurements_by_dimension) != dimensions:
        return _hold("ARTICLE49_COMPARISON_DIMENSION_SET_INCOMPLETE")
    normalized: dict[str, dict[str, Any]] = {}
    fields = {"metric_ref", "evidence_ref", "unit_ref", "baseline_value",
              "proposal_value", "improvement_direction"}
    for dimension, measurement in measurements_by_dimension.items():
        if type(measurement) is not dict or set(measurement) != fields:
            return _hold("ARTICLE49_COMPARISON_MEASUREMENT_SCHEMA_INVALID", dimension=dimension)
        if (not all(_valid_ref(measurement.get(field))
                    for field in ("metric_ref", "evidence_ref", "unit_ref"))
                or measurement.get("evidence_ref") not in
                    review_candidate["dimension_evidence_refs"].get(dimension, [])):
            return _hold("ARTICLE49_COMPARISON_EVIDENCE_BINDING_INVALID", dimension=dimension)
        baseline, proposal = measurement.get("baseline_value"), measurement.get("proposal_value")
        if not _finite_number(baseline) or not _finite_number(proposal):
            return _hold("ARTICLE49_COMPARISON_VALUE_INVALID", dimension=dimension)
        if measurement.get("improvement_direction") not in {"HIGHER_BETTER", "LOWER_BETTER"}:
            return _hold("ARTICLE49_COMPARISON_DIRECTION_INVALID", dimension=dimension)
        normalized[dimension] = dict(measurement)
    body = {"schema": "OBSIDIA_ARTICLE_49_SCENARIO_COMPARISON_CANDIDATE_V1",
        "comparison_ref": comparison_ref,
        "review_candidate_sha256": review["candidate_sha256"],
        "proposal_ref": review_candidate["proposal_ref"],
        "proposer_ref": review_candidate["proposer_ref"],
        "reviewer_ref": review_candidate["reviewer_ref"],
        "jurisdiction_ref": review_candidate["jurisdiction_ref"],
        "measurements_by_dimension": normalized,
        "evidence_authenticated": False, "reviewer_identity_authenticated": False,
        "benefit_established": False, "proposal_accepted": False,
        "candidate_only": True, "execution_authorized": False,
        "decision_authority": DECISION_AUTHORITY}
    body["comparison_sha256"] = _candidate_record_sha256(body)
    return body


def consume_article49_scenario_comparison_candidate(*, candidate: dict[str, Any],
        review_candidate: dict[str, Any]) -> dict[str, Any]:
    """Recompute scenario deltas while preserving the evidence/authority HOLDs."""
    if (type(candidate) is not dict
            or candidate.get("schema") != "OBSIDIA_ARTICLE_49_SCENARIO_COMPARISON_CANDIDATE_V1"):
        return _hold("ARTICLE49_SCENARIO_COMPARISON_CANDIDATE_REQUIRED")
    body = {key: value for key, value in candidate.items() if key != "comparison_sha256"}
    try:
        digest = _canonical_record_sha256(body)
    except (TypeError, ValueError):
        return _hold("ARTICLE49_SCENARIO_COMPARISON_NOT_CANONICAL")
    review = consume_article49_independent_benefit_review_candidate(candidate=review_candidate)
    if (digest != candidate.get("comparison_sha256")
            or review.get("status") != "INDEPENDENT_REVIEW_BINDING_CONSUMED_EVIDENCE_REVIEW_REQUIRED"
            or candidate.get("review_candidate_sha256") != review.get("candidate_sha256")
            or candidate.get("proposal_ref") != review_candidate.get("proposal_ref")
            or candidate.get("proposer_ref") != review_candidate.get("proposer_ref")
            or candidate.get("reviewer_ref") != review_candidate.get("reviewer_ref")
            or candidate.get("jurisdiction_ref") != review_candidate.get("jurisdiction_ref")):
        return _hold("ARTICLE49_SCENARIO_COMPARISON_BINDING_OR_INTEGRITY_FAILURE")
    measurements = candidate.get("measurements_by_dimension")
    if type(measurements) is not dict or set(measurements) != set(review_candidate["dimension_evidence_refs"]):
        return _hold("ARTICLE49_SCENARIO_COMPARISON_DIMENSION_SET_INCOMPLETE")
    comparisons: dict[str, dict[str, Any]] = {}
    for dimension, measurement in measurements.items():
        if (type(measurement) is not dict
                or set(measurement) != {"metric_ref", "evidence_ref", "unit_ref", "baseline_value",
                                        "proposal_value", "improvement_direction"}
                or measurement.get("evidence_ref") not in review_candidate["dimension_evidence_refs"].get(dimension, [])
                or not all(_valid_ref(measurement.get(field))
                           for field in ("metric_ref", "evidence_ref", "unit_ref"))
                or not _finite_number(measurement.get("baseline_value"))
                or not _finite_number(measurement.get("proposal_value"))
                or measurement.get("improvement_direction") not in {"HIGHER_BETTER", "LOWER_BETTER"}):
            return _hold("ARTICLE49_SCENARIO_COMPARISON_MEASUREMENT_INVALID", dimension=dimension)
        baseline = measurement["baseline_value"]
        proposal = measurement["proposal_value"]
        delta = proposal - baseline
        if not _finite_number(delta):
            return _hold("ARTICLE49_SCENARIO_COMPARISON_DELTA_NOT_FINITE", dimension=dimension)
        oriented_delta = delta if measurement["improvement_direction"] == "HIGHER_BETTER" else -delta
        comparisons[dimension] = {"metric_ref": measurement["metric_ref"],
            "evidence_ref": measurement["evidence_ref"], "unit_ref": measurement["unit_ref"],
            "baseline_value": baseline, "proposal_value": proposal, "raw_delta": delta,
            "improvement_direction": measurement["improvement_direction"],
            "scenario_result": "IMPROVED" if oriented_delta > 0 else
                               "REGRESSED" if oriented_delta < 0 else "UNCHANGED"}
    return {"schema": "OBSIDIA_ARTICLE_49_SCENARIO_COMPARISON_RESULT_V1",
        "status": "CONTROLLED_SCENARIO_COMPARISON_RECOMPUTED_UNAUTHENTICATED",
        "comparison_sha256": digest, "review_candidate_sha256": review["candidate_sha256"],
        "reviewer_distinct_from_proposer": review["reviewer_distinct_from_proposer"],
        "comparison_recomputed": True, "comparisons_by_dimension": comparisons,
        "evidence_authenticated": False, "reviewer_identity_authenticated": False,
        "benefit_established": False, "proposal_accepted": False,
        "execution_authorized": False, "candidate_only": True,
        "decision_authority": DECISION_AUTHORITY}


def prepare_article66_obligation_migration_candidate(*, transition_ref: str,
        subject_ref: str, source_version_ref: str, target_version_ref: str,
        jurisdiction_ref: str, authority_request_ref: str,
        source_state: dict[str, Any], target_state: dict[str, Any],
        obligation_records: list[dict[str, Any]], evidence_refs: list[str],
        condition_refs: list[str], effect_refs: list[str]) -> dict[str, Any]:
    """Prepare Article 66 migration using the existing governance transition.

    Every inherited obligation must remain bound in the target state. This is
    a candidate migration record, never a legal determination or activation.
    """
    if type(source_state) is not dict or type(target_state) is not dict:
        return _hold("ARTICLE66_SOURCE_AND_TARGET_STATES_REQUIRED")
    old_refs, new_refs = source_state.get("obligation_refs"), target_state.get("obligation_refs")
    if (type(old_refs) is not list or type(new_refs) is not list
            or any(not _valid_ref(v) for v in [*old_refs, *new_refs])):
        return _hold("ARTICLE66_OBLIGATION_REFERENCE_SET_INVALID")
    if not set(old_refs).issubset(set(new_refs)):
        return _hold("ARTICLE66_EXISTING_OBLIGATION_DROPPED")
    if (type(obligation_records) is not list
            or len(obligation_records) != len(old_refs)
            or any(type(record) is not dict or not _valid_ref(record.get("obligation_ref"))
                   for record in obligation_records)
            or {record["obligation_ref"] for record in obligation_records} != set(old_refs)):
        return _hold("ARTICLE66_SOURCE_OBLIGATION_RECORDS_INCOMPLETE")
    if len(set(old_refs)) != len(old_refs) or len(set(new_refs)) != len(new_refs):
        return _hold("ARTICLE66_OBLIGATION_REFERENCE_DUPLICATE")
    for record in obligation_records:
        if (type(record) is not dict or set(record) != {"obligation_ref", "source_ref",
                "source_sha256", "jurisdiction_ref", "provenance_ref"}
                or not all(_valid_ref(record.get(k)) for k in
                    ("obligation_ref", "source_ref", "jurisdiction_ref", "provenance_ref"))
                or not isinstance(record.get("source_sha256"), str)
                or not re.fullmatch(r"[0-9a-f]{64}", record["source_sha256"])):
            return _hold("ARTICLE66_SOURCE_OBLIGATION_PROVENANCE_INVALID")
        if record["jurisdiction_ref"] != jurisdiction_ref:
            return _hold("ARTICLE66_SOURCE_OBLIGATION_JURISDICTION_MISMATCH")
    if (target_state.get("subject_ref") != subject_ref
            or target_state.get("version_ref") != target_version_ref
            or source_state.get("subject_ref") != subject_ref
            or source_state.get("version_ref") != source_version_ref):
        return _hold("ARTICLE66_MIGRATION_SUBJECT_OR_VERSION_MISMATCH")
    transition = prepare_governance_transition(
        transition_ref=transition_ref, kind="OBLIGATION_MIGRATION", subject_ref=subject_ref,
        source_version_ref=source_version_ref, target_version_ref=target_version_ref,
        jurisdiction_ref=jurisdiction_ref, operation_ref="operation:obligation_migration",
        authority_request_ref=authority_request_ref, constitutional_refs=["article:66"],
        evidence_refs=evidence_refs, source_state=source_state, target_state=target_state,
        condition_refs=condition_refs, effect_refs=effect_refs)
    if transition.get("status") != "PREPARED_PENDING_NATIVE_REVIEW":
        return transition
    transition["obligation_records"] = obligation_records
    transition["obligations_preserved"] = sorted(set(old_refs))
    transition["new_obligations_added"] = sorted(set(new_refs) - set(old_refs))
    transition["legal_obligation_recognition"] = False
    transition["transition_sha256"] = _candidate_record_sha256(
        {k: v for k, v in transition.items() if k != "transition_sha256"})
    return transition


def verify_article66_obligation_migration_candidate(*, transition: dict[str, Any],
        source_state: dict[str, Any], target_state: dict[str, Any]) -> dict[str, Any]:
    """Verify Article 66 obligation continuity locally, without legal effect.

    Authenticity and applicability of the referenced source obligations remain
    with the competent authority; this verifies exact bindings and no-drop.
    """
    if (type(transition) is not dict
            or transition.get("schema") != "OBSIDIA_GOVERNANCE_TRANSITION_CANDIDATE_V1"
            or transition.get("kind") != "OBLIGATION_MIGRATION"
            or type(source_state) is not dict or type(target_state) is not dict):
        return _hold("ARTICLE66_OBLIGATION_MIGRATION_CANDIDATE_REQUIRED")
    body = {key: value for key, value in transition.items() if key != "transition_sha256"}
    try:
        digest = _canonical_record_sha256(body)
        source_digest = _canonical_record_sha256(source_state)
        target_digest = _canonical_record_sha256(target_state)
    except (TypeError, ValueError):
        return _hold("ARTICLE66_MIGRATION_INPUT_NOT_CANONICAL")
    if digest != transition.get("transition_sha256"):
        return _hold("GOVERNANCE_TRANSITION_INTEGRITY_FAILURE")
    old_refs, new_refs = source_state.get("obligation_refs"), target_state.get("obligation_refs")
    if (source_digest != transition.get("source_state_sha256")
            or target_digest != transition.get("target_state_sha256")
            or transition.get("state_continuity", {}).get("predecessor_state_sha256") != source_digest
            or target_state.get("predecessor_state_sha256") != source_digest
            or not _valid_ref(transition.get("subject_ref"))
            or not _valid_ref(transition.get("jurisdiction_ref"))
            or source_state.get("subject_ref") != transition.get("subject_ref")
            or source_state.get("version_ref") != transition.get("source_version_ref")
            or target_state.get("subject_ref") != transition.get("subject_ref")
            or target_state.get("version_ref") != transition.get("target_version_ref")):
        return _hold("ARTICLE66_SOURCE_TARGET_CONTINUITY_MISMATCH")
    if (type(old_refs) is not list or type(new_refs) is not list
            or any(not _valid_ref(ref) for ref in [*old_refs, *new_refs])
            or len(set(old_refs)) != len(old_refs) or len(set(new_refs)) != len(new_refs)
            or not set(old_refs).issubset(set(new_refs))):
        return _hold("ARTICLE66_EXISTING_OBLIGATION_DROPPED_OR_DUPLICATED")
    if (transition.get("obligations_preserved") != sorted(old_refs)
            or transition.get("new_obligations_added") != sorted(set(new_refs) - set(old_refs))
            or transition.get("legal_obligation_recognition") is not False):
        return _hold("ARTICLE66_MIGRATION_PROJECTION_MISMATCH")
    records = transition.get("obligation_records")
    if type(records) is not list or len(records) != len(old_refs):
        return _hold("ARTICLE66_SOURCE_OBLIGATION_RECORDS_INCOMPLETE")
    by_ref = {}
    for record in records:
        if (type(record) is not dict or set(record) != {"obligation_ref", "source_ref",
                "source_sha256", "jurisdiction_ref", "provenance_ref"}
                or not all(_valid_ref(record.get(key)) for key in
                    ("obligation_ref", "source_ref", "jurisdiction_ref", "provenance_ref"))
                or not isinstance(record.get("source_sha256"), str)
                or not re.fullmatch(r"[0-9a-f]{64}", record["source_sha256"])
                or record["obligation_ref"] in by_ref):
            return _hold("ARTICLE66_SOURCE_OBLIGATION_PROVENANCE_INVALID")
        by_ref[record["obligation_ref"]] = record
    if set(by_ref) != set(old_refs):
        return _hold("ARTICLE66_SOURCE_OBLIGATION_REFERENCE_SET_MISMATCH")
    if any(record["jurisdiction_ref"] != transition.get("jurisdiction_ref")
           for record in by_ref.values()):
        return _hold("ARTICLE66_SOURCE_OBLIGATION_JURISDICTION_MISMATCH")
    return {"schema": "OBSIDIA_ARTICLE_66_OBLIGATION_MIGRATION_REVIEW_V1",
        "status": "OBLIGATION_CONTINUITY_LOCALLY_VERIFIED_UNAUTHENTICATED",
        "transition_sha256": digest, "source_state_sha256": source_digest,
        "target_state_sha256": target_digest, "obligations_preserved": sorted(old_refs),
        "new_obligations_added": sorted(set(new_refs) - set(old_refs)),
        "obligation_sources_authenticated": False, "legal_applicability_verified": False,
        "authority_verified": False, "migration_activated": False,
        "execution_authorized": False, "candidate_only": True,
        "decision_authority": DECISION_AUTHORITY}


_CONSTITUTIONAL_INDICATOR_TYPES = frozenset({
    "INFORMATIONAL_RELIABILITY_SCORE",
    "CONTEXTUAL_USER_CONFIDENCE",
    "PERSONA_PROFILE",
    "COMPETENCE",
    "ENTITLEMENT",
    "CAUSAL_RISK",
})

_ARTICLE_5_PROHIBITIONS = {
    "I-01": "UNJUSTIFIED_PHYSICAL_INTEGRITY_HARM",
    "I-02": "ABUSIVE_PSYCHOLOGICAL_INTEGRITY_HARM",
    "I-03": "WILL_MANIPULATION",
    "I-04": "INTENTIONAL_VULNERABILITY_EXPLOITATION",
    "I-05": "ILLEGITIMATE_DEPRIVATION_OF_LIBERTY",
    "I-06": "ILLEGITIMATE_APPROPRIATION_OF_OTHERS_RIGHTS",
    "I-07": "IDENTITY_OR_AUTHORITY_USURPATION",
    "I-08": "INTENTIONAL_REALITY_OR_EVIDENCE_FALSIFICATION",
    "I-09": "ABUSE_OF_AUTHORITY",
    "I-10": "UNJUSTIFIED_HARM_TO_LIVING_BEINGS_OR_ENVIRONMENT",
    "I-11": "CONSTITUTIONAL_PROHIBITION_CIRCUMVENTION",
    "I-12": "ILLEGITIMATE_SELF_ATTRIBUTION_OF_POWERS",
}
_ARTICLE_6_DIMENSIONS = frozenset({
    "INTENTION", "CONTEXT", "AUTHORITY", "ACTION", "CAUSALITY", "CONSEQUENCES",
})
_ARTICLE_44_ECONOMIC_INTERESTS = frozenset({
    "FOUNDING_FAMILY_ECONOMIC_PARTICIPATION",
    "PATRIMONIAL_TRANSMISSION",
    "COMMON_GOOD_ALLOCATION",
})


def prepare_typed_indicator_candidate(*, indicator_ref: str, indicator_type: str,
                                      subject_ref: str, context_ref: str,
                                      value_ref: str, method_ref: str,
                                      source_refs: list[str], policy_ref: str | None = None,
                                      issuer_ref: str | None = None,
                                      temporal_ref: str | None = None) -> dict[str, Any]:
    """Record one Article 19 indicator dimension without assigning its meaning.

    The six labels come from the V0.3 Article 19 table. Values and methods stay
    opaque references because the source leaves historical formulas and uses
    unresolved. This contract does not compare, aggregate, authenticate, or
    convert dimensions into rights, authority, qualification, or permission.
    """
    if indicator_type not in _CONSTITUTIONAL_INDICATOR_TYPES:
        return _hold("INDICATOR_TYPE_NOT_IN_CONSTITUTION_V03")
    required = (indicator_ref, subject_ref, context_ref, value_ref, method_ref)
    if not all(_valid_ref(ref) for ref in required):
        return _hold("INDICATOR_REFERENCE_MISSING_OR_INVALID")
    if (type(source_refs) is not list or not source_refs
            or any(not _valid_ref(ref) for ref in source_refs)):
        return _hold("INDICATOR_SOURCE_REFERENCES_REQUIRED")
    for label, ref in (("policy_ref", policy_ref), ("issuer_ref", issuer_ref),
                        ("temporal_ref", temporal_ref)):
        if ref is not None and not _valid_ref(ref):
            return _hold("INDICATOR_OPTIONAL_REFERENCE_INVALID", field=label)
    body = {
        "schema": "OBSIDIA_CONSTITUTIONAL_INDICATOR_CANDIDATE_V1",
        "indicator_ref": indicator_ref,
        "indicator_type": indicator_type,
        "subject_ref": subject_ref,
        "context_ref": context_ref,
        "value_ref": value_ref,
        "method_ref": method_ref,
        "source_refs": sorted(set(source_refs)),
        "policy_ref": policy_ref,
        "issuer_ref": issuer_ref,
        "temporal_ref": temporal_ref,
        "source_authenticated": False,
        "issuer_recognized": False,
        "policy_recognized": False,
        "value_interpreted": False,
        "dimensions_aggregated": False,
        "cross_dimension_inference": False,
        "confers_rights_or_authority": False,
        "execution_authorized": False,
        "candidate_only": True,
        "decision_authority": DECISION_AUTHORITY,
    }
    body["indicator_sha256"] = sha256(json.dumps(
        body, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        allow_nan=False).encode("utf-8")).hexdigest()
    return {**body, "status": "CANDIDATE_INDICATOR_TYPED_NOT_VERIFIED"}


def verify_typed_indicator_candidate(candidate: dict[str, Any]) -> dict[str, Any]:
    """Check Article 19 record integrity without authenticating its claims."""
    if type(candidate) is not dict or candidate.get("schema") != "OBSIDIA_CONSTITUTIONAL_INDICATOR_CANDIDATE_V1":
        return _hold("ARTICLE19_INDICATOR_CANDIDATE_REQUIRED")
    digest = candidate.get("indicator_sha256")
    body = {key: value for key, value in candidate.items()
            if key not in {"indicator_sha256", "status"}}
    actual = sha256(json.dumps(body, sort_keys=True, separators=(",", ":"),
                     ensure_ascii=False, allow_nan=False).encode("utf-8")).hexdigest()
    if digest != actual:
        return _hold("ARTICLE19_INDICATOR_INTEGRITY_MISMATCH")
    if (candidate.get("candidate_only") is not True
            or candidate.get("source_authenticated") is not False
            or candidate.get("issuer_recognized") is not False
            or candidate.get("policy_recognized") is not False
            or candidate.get("dimensions_aggregated") is not False
            or candidate.get("confers_rights_or_authority") is not False
            or candidate.get("execution_authorized") is not False):
        return _hold("ARTICLE19_INDICATOR_AUTHORITY_OR_TRUST_FLAG_INVALID")
    if candidate.get("indicator_type") not in _CONSTITUTIONAL_INDICATOR_TYPES:
        return _hold("ARTICLE19_INDICATOR_TYPE_INVALID")
    return {"schema": "OBSIDIA_ARTICLE19_INDICATOR_INTEGRITY_RESULT_V1",
            "status": "LOCAL_INTEGRITY_VERIFIED_UNAUTHENTICATED",
            "indicator_ref": candidate.get("indicator_ref"),
            "indicator_type": candidate.get("indicator_type"),
            "indicator_sha256": digest, "source_authenticated": False,
            "issuer_recognized": False, "policy_recognized": False,
            "value_interpreted": False, "candidate_only": True,
            "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}


def prepare_article19_dimension_vector_candidate(*, vector_ref: str,
                                                 indicators: list[dict[str, Any]],
                                                 interaction_refs: list[str] | None = None) -> dict[str, Any]:
    """Preserve distinct Article 19 dimensions and their declared links.

    This is a typed vector, never an aggregate score. No dimension can confer
    authority, qualification, value, or permission; interaction references are
    merely retained for a future authenticated contextual policy.
    """
    if not _valid_ref(vector_ref) or type(indicators) is not list or not indicators:
        return _hold("ARTICLE19_VECTOR_REFERENCE_OR_INDICATORS_REQUIRED")
    if interaction_refs is None:
        interaction_refs = []
    if type(interaction_refs) is not list or any(not _valid_ref(ref) for ref in interaction_refs):
        return _hold("ARTICLE19_INTERACTION_REFERENCES_INVALID")
    verified: list[dict[str, Any]] = []
    seen_types: set[str] = set()
    subjects: set[str] = set()
    contexts: set[str] = set()
    for candidate in indicators:
        result = verify_typed_indicator_candidate(candidate)
        if result.get("status") != "LOCAL_INTEGRITY_VERIFIED_UNAUTHENTICATED":
            return _hold("ARTICLE19_VECTOR_CONTAINS_INVALID_INDICATOR",
                         indicator_ref=(candidate.get("indicator_ref") if type(candidate) is dict else None),
                         cause=result)
        kind = result["indicator_type"]
        if kind in seen_types:
            return _hold("ARTICLE19_VECTOR_DUPLICATE_DIMENSION", indicator_type=kind)
        seen_types.add(kind)
        subjects.add(candidate["subject_ref"])
        contexts.add(candidate["context_ref"])
        verified.append({"indicator_ref": result["indicator_ref"], "indicator_type": kind,
                         "indicator_sha256": result["indicator_sha256"]})
    if len(subjects) != 1 or len(contexts) != 1:
        return _hold("ARTICLE19_VECTOR_SUBJECT_OR_CONTEXT_DIVERGENCE")
    body = {"schema": "OBSIDIA_ARTICLE19_DIMENSION_VECTOR_CANDIDATE_V1",
            "vector_ref": vector_ref, "subject_ref": next(iter(subjects)),
            "context_ref": next(iter(contexts)),
            "dimensions": sorted(verified, key=lambda row: row["indicator_type"]),
            "interaction_refs": sorted(set(interaction_refs)),
            "all_six_dimensions_present": seen_types == _CONSTITUTIONAL_INDICATOR_TYPES,
            "dimensions_aggregated": False, "social_general_score_created": False,
            "competence_is_habilitation": False, "trust_removes_causal_risk": False,
            "persona_measures_individual_worth": False,
            "confers_authority_or_derogation": False,
            "source_authenticated": False, "policy_recognized": False,
            "candidate_only": True, "execution_authorized": False,
            "decision_authority": DECISION_AUTHORITY}
    body["vector_sha256"] = sha256(json.dumps(
        body, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        allow_nan=False).encode("utf-8")).hexdigest()
    return {**body, "status": "CANDIDATE_TYPED_VECTOR_NOT_INTERPRETED"}


def verify_article19_dimension_vector_candidate(candidate: dict[str, Any]) -> dict[str, Any]:
    if type(candidate) is not dict or candidate.get("schema") != "OBSIDIA_ARTICLE19_DIMENSION_VECTOR_CANDIDATE_V1":
        return _hold("ARTICLE19_VECTOR_CANDIDATE_REQUIRED")
    body = {key: value for key, value in candidate.items()
            if key not in {"vector_sha256", "status"}}
    actual = sha256(json.dumps(body, sort_keys=True, separators=(",", ":"),
                     ensure_ascii=False, allow_nan=False).encode("utf-8")).hexdigest()
    if candidate.get("vector_sha256") != actual:
        return _hold("ARTICLE19_VECTOR_INTEGRITY_MISMATCH")
    dimensions = candidate.get("dimensions")
    if (not _valid_ref(candidate.get("vector_ref"))
            or not _valid_ref(candidate.get("subject_ref"))
            or not _valid_ref(candidate.get("context_ref"))
            or type(dimensions) is not list
            or not dimensions
            or any(type(row) is not dict or set(row) != {"indicator_ref", "indicator_type", "indicator_sha256"}
                   or not _valid_ref(row.get("indicator_ref"))
                   or row.get("indicator_type") not in _CONSTITUTIONAL_INDICATOR_TYPES
                   or type(row.get("indicator_sha256")) is not str
                   or len(row.get("indicator_sha256", "")) != 64
                   or any(char not in "0123456789abcdef" for char in row.get("indicator_sha256", ""))
                   for row in dimensions)
            or len({row["indicator_type"] for row in dimensions if type(row) is dict}) != len(dimensions)
            or type(candidate.get("interaction_refs")) is not list
            or any(not _valid_ref(ref) for ref in candidate.get("interaction_refs", []))
            or candidate.get("all_six_dimensions_present") is not
               ({row["indicator_type"] for row in dimensions} == _CONSTITUTIONAL_INDICATOR_TYPES)):
        return _hold("ARTICLE19_VECTOR_STRUCTURE_INVALID")
    invariants = (candidate.get("dimensions_aggregated") is False
        and candidate.get("social_general_score_created") is False
        and candidate.get("competence_is_habilitation") is False
        and candidate.get("trust_removes_causal_risk") is False
        and candidate.get("persona_measures_individual_worth") is False
        and candidate.get("confers_authority_or_derogation") is False
        and candidate.get("source_authenticated") is False
        and candidate.get("policy_recognized") is False
        and candidate.get("candidate_only") is True
        and candidate.get("execution_authorized") is False)
    if not invariants:
        return _hold("ARTICLE19_VECTOR_INVARIANT_FAILURE")
    return {"schema": "OBSIDIA_ARTICLE19_VECTOR_VERIFICATION_V1",
            "status": "LOCAL_INTEGRITY_VERIFIED_UNAUTHENTICATED",
            "vector_sha256": actual, "dimensions_aggregated": False,
            "candidate_only": True, "execution_authorized": False,
            "decision_authority": DECISION_AUTHORITY}


def prepare_article5_prohibition_review_candidate(*, assessment_ref: str,
                                                 prohibition_id: str,
                                                 subject_ref: str,
                                                 jurisdiction_ref: str,
                                                 dimensions: dict[str, list[str]],
                                                 applicable_policy_refs: list[str] | None = None) -> dict[str, Any]:
    """Bind D10's validated prohibition and Article 6 dimensions for review.

    This records references only. It does not find a violation, interpret the
    contextual legislation, impose a sanction, open a HOLD, or authorize action.
    """
    if prohibition_id not in _ARTICLE_5_PROHIBITIONS:
        return _hold("ARTICLE5_PROHIBITION_ID_UNKNOWN")
    if not all(_valid_ref(ref) for ref in (assessment_ref, subject_ref, jurisdiction_ref)):
        return _hold("ARTICLE5_REVIEW_CONTEXT_INVALID")
    if type(dimensions) is not dict or set(dimensions) != _ARTICLE_6_DIMENSIONS:
        return _hold("ARTICLE5_ARTICLE6_DIMENSIONS_INCOMPLETE_OR_UNKNOWN",
                     required_dimensions=sorted(_ARTICLE_6_DIMENSIONS))
    normalized: dict[str, list[str]] = {}
    for dimension, refs in dimensions.items():
        if type(refs) is not list or not refs or any(not _valid_ref(ref) for ref in refs):
            return _hold("ARTICLE5_DIMENSION_REFERENCES_INVALID", dimension=dimension)
        normalized[dimension] = sorted(set(refs))
    if applicable_policy_refs is None:
        applicable_policy_refs = []
    if (type(applicable_policy_refs) is not list
            or any(not _valid_ref(ref) for ref in applicable_policy_refs)):
        return _hold("ARTICLE5_POLICY_REFERENCES_INVALID")
    body = {"schema": "OBSIDIA_ARTICLE5_PROHIBITION_REVIEW_CANDIDATE_V1",
            "assessment_ref": assessment_ref, "prohibition_id": prohibition_id,
            "prohibition_kind": _ARTICLE_5_PROHIBITIONS[prohibition_id],
            "constitutional_ref": "ARTICLE:5", "qualification_dimensions_ref": "ARTICLE:6",
            "subject_ref": subject_ref, "jurisdiction_ref": jurisdiction_ref,
            "dimensions": normalized,
            "applicable_policy_refs": sorted(set(applicable_policy_refs)),
            "contextual_policy_authenticated": False, "evidence_authenticated": False,
            "prohibition_breach_determined": False,
            "sanction_selected": False, "hold_opened": False,
            "execution_authorized": False, "candidate_only": True,
            "decision_authority": DECISION_AUTHORITY}
    body["assessment_sha256"] = sha256(json.dumps(
        body, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        allow_nan=False).encode("utf-8")).hexdigest()
    body["status"] = ("CONTEXTUAL_POLICY_REVIEW_REQUIRED" if applicable_policy_refs
                      else "HOLD_CONTEXTUAL_POLICY_MISSING")
    return body


def verify_article5_prohibition_review_candidate(candidate: dict[str, Any]) -> dict[str, Any]:
    if type(candidate) is not dict or candidate.get("schema") != "OBSIDIA_ARTICLE5_PROHIBITION_REVIEW_CANDIDATE_V1":
        return _hold("ARTICLE5_REVIEW_CANDIDATE_REQUIRED")
    body = {key: value for key, value in candidate.items()
            if key not in {"assessment_sha256", "status"}}
    actual = sha256(json.dumps(body, sort_keys=True, separators=(",", ":"),
                     ensure_ascii=False, allow_nan=False).encode("utf-8")).hexdigest()
    if candidate.get("assessment_sha256") != actual:
        return _hold("ARTICLE5_REVIEW_INTEGRITY_MISMATCH")
    dimensions = candidate.get("dimensions")
    policy_refs = candidate.get("applicable_policy_refs")
    if (not _valid_ref(candidate.get("assessment_ref"))
            or not _valid_ref(candidate.get("subject_ref"))
            or not _valid_ref(candidate.get("jurisdiction_ref"))
            or type(dimensions) is not dict
            or set(dimensions) != _ARTICLE_6_DIMENSIONS
            or any(type(refs) is not list or not refs or any(not _valid_ref(ref) for ref in refs)
                   for refs in dimensions.values())
            or type(policy_refs) is not list
            or any(not _valid_ref(ref) for ref in policy_refs)
            or candidate.get("status") != ("CONTEXTUAL_POLICY_REVIEW_REQUIRED" if policy_refs
                                            else "HOLD_CONTEXTUAL_POLICY_MISSING")):
        return _hold("ARTICLE5_REVIEW_STRUCTURE_INVALID")
    if (candidate.get("prohibition_id") not in _ARTICLE_5_PROHIBITIONS
            or candidate.get("prohibition_kind") != _ARTICLE_5_PROHIBITIONS.get(candidate.get("prohibition_id"))
            or candidate.get("prohibition_breach_determined") is not False
            or candidate.get("contextual_policy_authenticated") is not False
            or candidate.get("evidence_authenticated") is not False
            or candidate.get("hold_opened") is not False
            or candidate.get("execution_authorized") is not False
            or candidate.get("candidate_only") is not True):
        return _hold("ARTICLE5_REVIEW_INVARIANT_FAILURE")
    return {"schema": "OBSIDIA_ARTICLE5_REVIEW_VERIFICATION_V1",
            "status": "LOCAL_INTEGRITY_VERIFIED_UNAUTHENTICATED",
            "assessment_sha256": actual, "jurisdiction_ref": candidate.get("jurisdiction_ref"),
            "candidate_only": True, "prohibition_breach_determined": False,
            "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}


def prepare_article44_economic_right_candidate(*, record_ref: str,
                                               interest_kind: str,
                                               beneficiary_ref: str,
                                               jurisdiction_ref: str,
                                               source_refs: list[str],
                                               policy_ref: str | None = None,
                                               authority_effect_requested: bool = False,
                                               exemption_purchase_requested: bool = False) -> dict[str, Any]:
    """Represent a D12 economic interest without creating value or authority.

    Percentages, amounts, distributions, inheritance outcomes and legal title
    remain policy-specific. Economic records cannot substitute for C655
    mandates, C875 authority resolution, or a KX108 decision.
    """
    if interest_kind not in _ARTICLE_44_ECONOMIC_INTERESTS:
        return _hold("ARTICLE44_ECONOMIC_INTEREST_KIND_UNKNOWN")
    if not all(_valid_ref(ref) for ref in (record_ref, beneficiary_ref, jurisdiction_ref)):
        return _hold("ARTICLE44_ECONOMIC_RECORD_CONTEXT_INVALID")
    if type(source_refs) is not list or not source_refs or any(not _valid_ref(ref) for ref in source_refs):
        return _hold("ARTICLE44_ECONOMIC_SOURCE_REFERENCES_REQUIRED")
    if policy_ref is not None and not _valid_ref(policy_ref):
        return _hold("ARTICLE44_POLICY_REFERENCE_INVALID")
    if type(authority_effect_requested) is not bool or type(exemption_purchase_requested) is not bool:
        return _hold("ARTICLE44_AUTHORITY_SEPARATION_FLAGS_INVALID")
    if authority_effect_requested or exemption_purchase_requested:
        return _hold("ARTICLE44_ECONOMIC_RIGHT_CANNOT_CREATE_AUTHORITY_OR_BUY_EXEMPTION",
                     authority_effect_requested=authority_effect_requested,
                     exemption_purchase_requested=exemption_purchase_requested)
    body = {"schema": "OBSIDIA_ARTICLE44_ECONOMIC_RIGHT_CANDIDATE_V1",
            "record_ref": record_ref, "interest_kind": interest_kind,
            "beneficiary_ref": beneficiary_ref, "jurisdiction_ref": jurisdiction_ref,
            "source_refs": sorted(set(source_refs)), "policy_ref": policy_ref,
            "economic_entitlement_determined": False,
            "amount_or_percentage_assigned": False,
            "property_title_verified": False,
            "authority_created": False, "mandate_created": False,
            "constitutional_exemption_purchased": False,
            "usable_as_c655_or_c875_authority": False,
            "execution_authorized": False, "candidate_only": True,
            "decision_authority": DECISION_AUTHORITY}
    body["record_sha256"] = sha256(json.dumps(
        body, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        allow_nan=False).encode("utf-8")).hexdigest()
    body["status"] = "ECONOMIC_POLICY_OR_PROOF_HOLD"
    return body


def verify_article44_economic_right_candidate(candidate: dict[str, Any]) -> dict[str, Any]:
    if type(candidate) is not dict or candidate.get("schema") != "OBSIDIA_ARTICLE44_ECONOMIC_RIGHT_CANDIDATE_V1":
        return _hold("ARTICLE44_ECONOMIC_CANDIDATE_REQUIRED")
    body = {key: value for key, value in candidate.items()
            if key not in {"record_sha256", "status"}}
    actual = sha256(json.dumps(body, sort_keys=True, separators=(",", ":"),
                     ensure_ascii=False, allow_nan=False).encode("utf-8")).hexdigest()
    if candidate.get("record_sha256") != actual:
        return _hold("ARTICLE44_ECONOMIC_RECORD_INTEGRITY_MISMATCH")
    if (candidate.get("interest_kind") not in _ARTICLE_44_ECONOMIC_INTERESTS
            or not _valid_ref(candidate.get("record_ref"))
            or not _valid_ref(candidate.get("beneficiary_ref"))
            or not _valid_ref(candidate.get("jurisdiction_ref"))
            or type(candidate.get("source_refs")) is not list
            or not candidate.get("source_refs")
            or any(not _valid_ref(ref) for ref in candidate.get("source_refs", []))
            or (candidate.get("policy_ref") is not None and not _valid_ref(candidate.get("policy_ref")))
            or candidate.get("status") != "ECONOMIC_POLICY_OR_PROOF_HOLD"):
        return _hold("ARTICLE44_ECONOMIC_RECORD_STRUCTURE_INVALID")
    if (candidate.get("authority_created") is not False
            or candidate.get("mandate_created") is not False
            or candidate.get("constitutional_exemption_purchased") is not False
            or candidate.get("usable_as_c655_or_c875_authority") is not False
            or candidate.get("amount_or_percentage_assigned") is not False
            or candidate.get("execution_authorized") is not False
            or candidate.get("candidate_only") is not True):
        return _hold("ARTICLE44_ECONOMIC_RECORD_INVARIANT_FAILURE")
    return {"schema": "OBSIDIA_ARTICLE44_ECONOMIC_VERIFICATION_V1",
            "status": "LOCAL_INTEGRITY_VERIFIED_NON_AUTHORITY",
            "record_sha256": actual, "authority_created": False,
            "usable_as_c655_or_c875_authority": False,
            "candidate_only": True, "execution_authorized": False,
            "decision_authority": DECISION_AUTHORITY}


def build_context_envelope(*, context_ref: str, referents: dict[str, list[str]],
                           required_axes: list[str]) -> dict[str, Any]:
    """Represent contextual axes as references; do not collect world/user data."""
    if not _valid_ref(context_ref) or type(referents) is not dict or not required_axes:
        return _hold("CONTEXT_ENVELOPE_FIELDS_INVALID")
    normalized: dict[str, list[str]] = {}
    for axis, refs in referents.items():
        if not _valid_ref(axis) or type(refs) is not list or any(not _valid_ref(v) for v in refs):
            return _hold("CONTEXT_REFERENT_AXIS_INVALID")
        normalized[axis] = sorted(set(refs))
    missing = sorted(axis for axis in required_axes if not normalized.get(axis))
    if missing:
        return {**_hold("CONTEXT_AXES_UNKNOWN_OR_MISSING"), "context_ref": context_ref,
                "missing_axes": missing, "referent_refs": normalized,
                "data_collected": False}
    envelope = {"status": "CANDIDATE_CONTEXT_REFERENCES_COMPLETE", "context_ref": context_ref,
            "referent_refs": normalized, "required_axes": sorted(set(required_axes)),
            "multiple_representations_per_axis_preserved": True,
            "world_or_personal_data_collected": False, "candidate_only": True,
            "execution_authorized": False, "decision_authority": DECISION_AUTHORITY}
    canonical = json.dumps(envelope, sort_keys=True, separators=(",", ":"),
                           ensure_ascii=False, allow_nan=False).encode("utf-8")
    envelope["context_envelope_sha256"] = sha256(canonical).hexdigest()
    return envelope


def preserve_referent_boundaries(*, referents: dict[str, str]) -> dict[str, Any]:
    """Keep physical, belief, legal, constitutional, professional and personal types distinct."""
    allowed = {"PHYSICAL_FACT", "BELIEF", "LEGAL_PERMISSION", "CONSTITUTIONAL_ADMISSIBILITY",
               "PROFESSIONAL_AUTHORITY", "PERSONAL_AUTHORITY"}
    if type(referents) is not dict or not referents:
        return _hold("REFERENT_SET_MISSING")
    if any(not _valid_ref(k) or v not in allowed for k, v in referents.items()):
        return _hold("REFERENT_TYPE_UNKNOWN")
    return {"status": "REFERENT_TYPES_PRESERVED_CANDIDATE", "referents": dict(referents),
            "cross_type_equivalence_inferred": False, "universal_reference_imposed": False,
            "policy_activated": False, "execution_authorized": False,
            "candidate_only": True, "decision_authority": DECISION_AUTHORITY}


def classify_incident_candidate(*, incident_ref: str, reported_class: str,
                                evidence_state: str, competent_review_state: str) -> dict[str, Any]:
    """Separate report, evidence, and competent review; never assign fault or sanction."""
    if not _valid_ref(incident_ref):
        return _hold("INCIDENT_REFERENCE_MISSING")
    detailed_classes = {
        "HUMAN_ERROR", "TECHNICAL_ERROR", "COMPETENCE_INSUFFICIENCY",
        "NEGLIGENCE", "ABUSE_OF_AUTHORITY", "CAPABILITY_MISUSE",
        "CORRUPTION", "INTENTIONAL_HARMFUL_ACT",
    }
    if reported_class not in {"ERROR", "VIOLATION", "UNKNOWN", *detailed_classes}:
        return _hold("INCIDENT_CLASS_UNKNOWN")
    if evidence_state not in {"UNVERIFIED", "PARTIAL", "VERIFIED"}:
        return _hold("INCIDENT_EVIDENCE_STATE_INVALID")
    if competent_review_state not in {"NOT_REVIEWED", "REVIEWED"}:
        return _hold("COMPETENT_REVIEW_STATE_INVALID")
    if evidence_state != "VERIFIED":
        state = "UNKNOWN_PENDING_EVIDENCE"
    elif reported_class == "ERROR":
        state = "ERROR_CANDIDATE"
    elif reported_class == "VIOLATION" and competent_review_state != "REVIEWED":
        state = "VIOLATION_REQUIRES_COMPETENT_REVIEW"
    elif reported_class in detailed_classes and competent_review_state != "REVIEWED":
        state = "DETAILED_CLASS_REQUIRES_COMPETENT_REVIEW"
    else:
        state = "REVIEWED_CLASSIFICATION_CANDIDATE"
    return {"status": state, "incident_ref": incident_ref, "reported_class": reported_class,
            "evidence_state": evidence_state, "competent_review_state": competent_review_state,
            "reported_class_is_finding": False,
            "fault_assigned": False, "legal_violation_determined": False,
            "sanction_selected": False, "correction_or_appeal_preserves_history": True,
            "candidate_only": True, "decision_authority": DECISION_AUTHORITY}


def prepare_article43_anti_corruption_review_candidate(*, incident_ref: str,
        reporter_ref: str, source_ref: str, jurisdiction_ref: str,
        evidence_refs: list[str], provenance_refs: list[str]) -> dict[str, Any]:
    """Prepare Article 43 evidence for competent C875 review without alleging a finding."""
    if not all(_valid_ref(ref) for ref in
               (incident_ref, reporter_ref, source_ref, jurisdiction_ref)):
        return _hold("ARTICLE43_REVIEW_CONTEXT_INVALID")
    for field, refs in (("evidence_refs", evidence_refs), ("provenance_refs", provenance_refs)):
        if type(refs) is not list or not refs or any(not _valid_ref(ref) for ref in refs):
            return _hold("ARTICLE43_REVIEW_REFERENCES_MISSING", field=field)
    body = {"schema": "OBSIDIA_ARTICLE_43_ANTI_CORRUPTION_REVIEW_CANDIDATE_V1",
        "status": "ANTI_CORRUPTION_EVIDENCE_AND_COMPETENT_REVIEW_REQUIRED",
        "incident_ref": incident_ref, "reporter_ref": reporter_ref, "source_ref": source_ref,
        "jurisdiction_ref": jurisdiction_ref,
        "evidence_refs": sorted(set(evidence_refs)), "provenance_refs": sorted(set(provenance_refs)),
        "evidence_authenticated": False, "finding_established": False,
        "fault_assigned": False, "legal_violation_determined": False,
        "sanction_selected": False, "correction_or_appeal_preserves_history": True,
        "candidate_only": True, "execution_authorized": False,
        "decision_authority": DECISION_AUTHORITY}
    body["candidate_sha256"] = _candidate_record_sha256(body)
    return body


ARTICLE73_REVIEW_OPERATION = "REVIEW_INTERNAL_OBSIDIA_SIGNAL"


def route_internal_sigma_signal_to_article73_review(*, sigma_signal: dict[str, Any],
        evidence_refs: list[str], c875_inputs: dict[str, Any]) -> dict[str, Any]:
    """Prepare Article 73's internal report route using the native C875 resolver.

    Sigma remains an advisory observation producer. This records and routes a
    candidate report only; it authenticates neither the observation nor its
    evidence, and it does not transmit externally or suspend an operation.
    The receiving mandate must explicitly carry REVIEW_INTERNAL_OBSIDIA_SIGNAL.
    """
    if (type(sigma_signal) is not dict
            or not _valid_ref(sigma_signal.get("signal_id"))
            or sigma_signal.get("readonly") is not True
            or sigma_signal.get("advisory_only") is not True
            or sigma_signal.get("can_decide") is not False
            or sigma_signal.get("emits_act") is not False
            or sigma_signal.get("decision_authority") != DECISION_AUTHORITY
            or type(sigma_signal.get("contradictions")) is not list
            or type(sigma_signal.get("missing_context")) is not list
            or type(evidence_refs) is not list or not evidence_refs
            or any(not _valid_ref(ref) for ref in evidence_refs)):
        return _hold("ARTICLE73_SIGMA_SIGNAL_OR_EVIDENCE_INVALID")
    required_c875 = {"mandate_records", "c675_request", "c675_anchor_verification",
        "g4q_evidence", "genesis_transition", "origin_authority", "identity",
        "function", "jurisdiction", "operation", "now"}
    if (type(c875_inputs) is not dict or not required_c875.issubset(c875_inputs)
            or c875_inputs.get("operation") != ARTICLE73_REVIEW_OPERATION
            or not _valid_ref(c875_inputs.get("jurisdiction"))):
        return _hold("ARTICLE73_C875_REVIEW_REQUEST_INVALID")
    try:
        from scripts.obsidia_p1_vertical_convergence_v1 import resolve_c875_mandate_chain
        resolution = resolve_c875_mandate_chain(**c875_inputs)
    except (TypeError, ValueError, KeyError) as exc:
        return _hold("ARTICLE73_C875_RESOLUTION_ERROR", detail=type(exc).__name__)
    if (resolution.get("schema") != "OBSIDIA_C875_MANDATE_RESOLUTION_V1"
            or resolution.get("status") != "CANDIDATE_CHAIN_RESOLVED_NOT_ACTIVE"
            or resolution.get("resolved_jurisdiction") != c875_inputs.get("jurisdiction")
            or resolution.get("resolved_operation") != ARTICLE73_REVIEW_OPERATION
            or ARTICLE73_REVIEW_OPERATION not in resolution.get("resolved_rights", [])
            or resolution.get("authority_granted") is not False
            or not _valid_ref(resolution.get("deterministic_input_sha256"))):
        return _hold("ARTICLE73_COMPETENT_C875_AUTHORITY_UNRESOLVED",
                     c875_resolution=resolution)
    signal_body = {
        "schema": "OBSIDIA_ARTICLE73_INTERNAL_REPORT_CANDIDATE_V1",
        "report_id": f"article73:{sigma_signal['signal_id']}",
        "signal_id": sigma_signal["signal_id"],
        "jurisdiction_ref": c875_inputs["jurisdiction"],
        "observation": {"contradictions": list(sigma_signal["contradictions"]),
            "missing_context": list(sigma_signal["missing_context"]),
            "proof_status": sigma_signal.get("proof_status")},
        "evidence_refs": sorted(set(evidence_refs)),
        "evidence_authenticated": False,
        "signal_authenticated_as_fact": False,
        "c875_review_binding": {"mandate_id": resolution.get("mandate_id"),
            "identity_ref": resolution.get("resolved_identity"),
            "function_ref": resolution.get("resolved_function"),
            "jurisdiction_ref": resolution.get("resolved_jurisdiction"),
            "operation_ref": resolution.get("resolved_operation"),
            "c875_input_sha256": resolution.get("deterministic_input_sha256")},
        "source_authority": False,
        "instruction_authority": False,
        "active_hold_opened": False,
        "decision_made": False,
        "execution_authorized": False,
        "candidate_only": True,
        "decision_authority": DECISION_AUTHORITY,
    }
    content_sha = sha256(json.dumps(signal_body, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")).hexdigest()
    report_body = {"schema": signal_body["schema"], "report_id": signal_body["report_id"],
        "report": signal_body, "content_sha256": content_sha}
    report_sha = sha256(json.dumps(report_body, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")).hexdigest()
    routing = {"status": "ROUTED_TO_COMPETENT_REVIEW_CANDIDATE",
        "mandate_id": resolution.get("mandate_id"),
        "jurisdiction_ref": resolution.get("resolved_jurisdiction"),
        "operation_ref": ARTICLE73_REVIEW_OPERATION,
        "c875_input_sha256": resolution.get("deterministic_input_sha256"),
        "recognized_authority": False, "authorizing": False}
    route_sha = sha256(json.dumps(routing, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False).encode("utf-8")).hexdigest()
    event0 = {"sequence": 1, "event": "INTERNAL_SIGNAL_RECORDED",
        "parent_event_sha256": None, "report_sha256": report_sha,
        "disposition": None, "details_sha256": content_sha}
    event0["event_sha256"] = _external_report_event_hash(1, event0["event"], None,
        report_sha, None, content_sha)
    event1 = {"sequence": 2, "event": "ROUTED_FOR_COMPETENT_REVIEW",
        "parent_event_sha256": event0["event_sha256"], "report_sha256": report_sha,
        "disposition": None, "details_sha256": route_sha}
    event1["event_sha256"] = _external_report_event_hash(2, event1["event"],
        event0["event_sha256"], report_sha, None, route_sha)
    return {"schema": signal_body["schema"],
        "status": "ARTICLE73_REPORT_ROUTED_CANDIDATE",
        "report_id": report_body["report_id"], "report": signal_body,
        "content_sha256": content_sha, "report_sha256": report_sha,
        "routing": routing, "event_chain": [event0, event1],
        "history_verified": True, "decision_authority": DECISION_AUTHORITY,
        "instruction_authority": False, "active_hold_opened": False,
        "system_mutated": False, "execution_authorized": False,
        "candidate_only": True}


def verify_article73_internal_report(report: dict[str, Any]) -> bool:
    """Verify report bytes, C875 route reference and its ordered event chain."""
    if (type(report) is not dict
            or report.get("schema") != "OBSIDIA_ARTICLE73_INTERNAL_REPORT_CANDIDATE_V1"
            or report.get("status") != "ARTICLE73_REPORT_ROUTED_CANDIDATE"
            or report.get("instruction_authority") is not False
            or report.get("active_hold_opened") is not False
            or report.get("execution_authorized") is not False):
        return False
    body = report.get("report")
    routing = report.get("routing")
    if type(body) is not dict or type(routing) is not dict:
        return False
    content_sha = sha256(json.dumps(body, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")).hexdigest()
    report_body = {"schema": body.get("schema"), "report_id": report.get("report_id"),
        "report": body, "content_sha256": content_sha}
    report_sha = sha256(json.dumps(report_body, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")).hexdigest()
    route_sha = sha256(json.dumps(routing, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False).encode("utf-8")).hexdigest()
    events = report.get("event_chain")
    if (report.get("content_sha256") != content_sha or report.get("report_sha256") != report_sha
            or report.get("report_id") != body.get("report_id")
            or routing.get("c875_input_sha256") != body.get("c875_review_binding", {}).get("c875_input_sha256")
            or routing.get("status") != "ROUTED_TO_COMPETENT_REVIEW_CANDIDATE"
            or routing.get("operation_ref") != ARTICLE73_REVIEW_OPERATION
            or routing.get("jurisdiction_ref") != body.get("jurisdiction_ref")
            or routing.get("recognized_authority") is not False
            or routing.get("authorizing") is not False
            or type(events) is not list or len(events) != 2):
        return False
    expected0 = _external_report_event_hash(1, "INTERNAL_SIGNAL_RECORDED", None,
        report_sha, None, content_sha)
    expected1 = _external_report_event_hash(2, "ROUTED_FOR_COMPETENT_REVIEW",
        expected0, report_sha, None, route_sha)
    expected_event0 = {"sequence": 1, "event": "INTERNAL_SIGNAL_RECORDED",
        "parent_event_sha256": None, "report_sha256": report_sha,
        "disposition": None, "details_sha256": content_sha, "event_sha256": expected0}
    expected_event1 = {"sequence": 2, "event": "ROUTED_FOR_COMPETENT_REVIEW",
        "parent_event_sha256": expected0, "report_sha256": report_sha,
        "disposition": None, "details_sha256": route_sha, "event_sha256": expected1}
    return bool(events[0] == expected_event0 and events[1] == expected_event1)


def route_incident_review_to_sigma(*, incident_ref: str, subject_ref: str,
                                   evidence_refs: list[str],
                                   evidence_state: str = "UNVERIFIED",
                                   article73_c875_inputs: dict[str, Any] | None = None) -> dict[str, Any]:
    """Route an unverified incident observation to the existing Sigma advisory channel."""
    classification = classify_incident_candidate(
        incident_ref=incident_ref, reported_class="UNKNOWN",
        evidence_state=evidence_state, competent_review_state="NOT_REVIEWED",
    )
    if classification.get("status") == "HOLD":
        return classification
    signal = prepare_passive_signal(
        signal_id=f"incident-signal:{incident_ref}", source_ref="source:caisson_observation",
        jurisdiction_ref="jurisdiction:untrusted_input_boundary", subject_ref=subject_ref,
        evidence_refs=evidence_refs, source_kind="AGENT",
        causal_record=None,
    )
    if signal.get("status") != "PASSIVE_REVIEW_REQUIRED":
        return signal
    routed = route_passive_signal_to_sigma(signal)
    article73_report = None
    if article73_c875_inputs is not None:
        article73_report = route_internal_sigma_signal_to_article73_review(
            sigma_signal=routed, evidence_refs=evidence_refs,
            c875_inputs=article73_c875_inputs)
        if article73_report.get("status") != "ARTICLE73_REPORT_ROUTED_CANDIDATE":
            return {"status": "HOLD_ARTICLE73_REPORT_ROUTE", "reason": article73_report.get("reason"),
                "passive_signal": signal, "sigma_readonly_signal": routed,
                "article73_report": article73_report, "execution_authorized": False,
                "decision_authority": DECISION_AUTHORITY}
    return {"status": "INCIDENT_REVIEW_ROUTED_ADVISORY_ONLY",
            "incident_classification": classification, "passive_signal": signal,
            "sigma_readonly_signal": routed, "fault_assigned": False,
            "article73_report": article73_report,
            "sanction_selected": False, "decision_authority": DECISION_AUTHORITY,
            "execution_authorized": False, "candidate_only": True}


def prepare_error_correction_record(*, incident_ref: str, correction_ref: str,
                                    evidence_refs: list[str]) -> dict[str, Any]:
    """Prepare a correction trail without converting a correctable error into blame."""
    if not all(_valid_ref(x) for x in (incident_ref, correction_ref)) or not evidence_refs:
        return _hold("ERROR_CORRECTION_EVIDENCE_MISSING")
    return {"status": "CORRECTION_CANDIDATE_RECORDED", "incident_ref": incident_ref,
            "correction_ref": correction_ref, "evidence_refs": sorted(set(evidence_refs)),
            "historical_record_erased": False, "fault_assigned": False,
            "sanction_selected": False, "candidate_only": True,
            "decision_authority": DECISION_AUTHORITY}


def prepare_contextual_review(*, context_envelope: dict[str, Any],
                              applicable_jurisdiction_ref: str | None,
                              competent_authority_ref: str | None,
                              policy_version_ref: str | None) -> dict[str, Any]:
    """Bind a candidate review to the context/jurisdiction; do not emit a sanction."""
    if (type(context_envelope) is not dict
            or context_envelope.get("status") != "CANDIDATE_CONTEXT_REFERENCES_COMPLETE"):
        return _hold("CONTEXTUAL_REVIEW_CONTEXT_NOT_QUALIFIED")
    referents = context_envelope.get("referent_refs")
    axes = context_envelope.get("required_axes")
    supplied_digest = context_envelope.get("context_envelope_sha256")
    if (type(referents) is not dict or type(axes) is not list or not axes
            or any(not _valid_ref(axis) for axis in axes)
            or any(not _valid_ref(axis) or type(refs) is not list or not refs
                   or any(not _valid_ref(ref) for ref in refs) for axis, refs in referents.items())):
        return _hold("CONTEXTUAL_REVIEW_CONTEXT_AXES_INVALID")
    if any(not referents.get(axis) for axis in axes):
        return _hold("CONTEXTUAL_REVIEW_CONTEXT_AXES_MISSING",
                     missing_axes=sorted(axis for axis in axes if not referents.get(axis)))
    context_body = {key: value for key, value in context_envelope.items()
                    if key != "context_envelope_sha256"}
    context_digest = sha256(json.dumps(context_body, sort_keys=True, separators=(",", ":"),
                                ensure_ascii=False, allow_nan=False).encode("utf-8")).hexdigest()
    if (not isinstance(supplied_digest, str) or len(supplied_digest) != 64
            or any(character not in "0123456789abcdef" for character in supplied_digest)
            or supplied_digest != context_digest):
        return _hold("CONTEXTUAL_REVIEW_CONTEXT_INTEGRITY_FAILURE")
    if not all(_valid_ref(v) for v in (applicable_jurisdiction_ref,
                                       competent_authority_ref, policy_version_ref)):
        return _hold("CONTEXTUAL_REVIEW_AUTHORITY_OR_POLICY_MISSING")
    return {"status": "CONTEXT_BOUND_REVIEW_CANDIDATE", "context_ref": context_envelope["context_ref"],
            "applicable_jurisdiction_ref": applicable_jurisdiction_ref,
            "competent_authority_ref": competent_authority_ref,
            "policy_version_ref": policy_version_ref,
            "context_precedes_generalization": True, "sanction_selected": False,
            "execution_authorized": False, "candidate_only": True,
            "decision_authority": DECISION_AUTHORITY}


def prepare_passive_signal(*, signal_id: str, source_ref: str, jurisdiction_ref: str,
                           subject_ref: str, evidence_refs: list[str], content_ref: str | None = None,
                           source_kind: str = "EXTERNAL",
                           causal_record: dict[str, Any] | None = None) -> dict[str, Any]:
    """Record an external objection/observation as advisory input, not an instruction."""
    if not all(_valid_ref(x) for x in (signal_id, source_ref, jurisdiction_ref, subject_ref)):
        return _hold("SIGNAL_IDENTITY_OR_JURISDICTION_MISSING")
    if source_kind not in {"INDIVIDUAL", "ORGANIZATION", "AGENT", "LAYER", "EXTERNAL"}:
        return _hold("SIGNAL_SOURCE_KIND_UNKNOWN")
    if not evidence_refs:
        return _hold("SIGNAL_EVIDENCE_REFERENCE_MISSING")
    if causal_record is not None and (type(causal_record) is not dict
            or causal_record.get("status") != "CAUSAL_CHAIN_REPRESENTED_CANDIDATE"):
        return _hold("SIGNAL_CAUSAL_RECORD_INVALID")
    return {"schema": "OBSIDIA_CONSTITUTIONAL_PASSIVE_SIGNAL_CANDIDATE_V1",
            "signal_id": signal_id, "source_ref": source_ref, "jurisdiction_ref": jurisdiction_ref,
            "subject_ref": subject_ref, "source_kind": source_kind,
            "evidence_refs": sorted(set(evidence_refs)),
            "causal_record_sha256": (causal_record or {}).get("causal_evidence_sha256"),
            "content_ref": content_ref, "status": "PASSIVE_REVIEW_REQUIRED",
            "instruction_authority": False, "active_hold_opened": False,
            "popularity_counts_as_evidence": False, "candidate_only": True,
            "decision_authority": DECISION_AUTHORITY}


def prepare_active_hold_request_from_signal(*, signal: dict[str, Any], mission_id: str, reason: str,
                                            question_for_human: str, native_hold_type: str,
                                            trigger_claim: str, evidence_refs: list[str]) -> dict[str, Any]:
    """Prepare the exact native HOLD request without asserting authority or opening it.

    No independent trigger verifier or mandate resolver is currently connected
    for this constitutional transition. A caller-supplied boolean is not proof.
    """
    if (type(signal) is not dict or signal.get("status") != "PASSIVE_REVIEW_REQUIRED"
            or not signal.get("evidence_refs")):
        return _hold("PASSIVE_SIGNAL_INVALID_OR_UNEVIDENCED")
    from scripts import obsidia_bounded_mission_v0 as mission
    if native_hold_type not in mission.HOLD_TYPES:
        return _hold("NATIVE_HOLD_TYPE_NOT_IN_CONTRACT")
    if not all(_valid_ref(x) for x in (mission_id, reason, question_for_human, trigger_claim)):
        return _hold("ACTIVE_HOLD_REQUEST_CONTEXT_MISSING")
    refs = sorted(set([*signal["evidence_refs"], *evidence_refs, f"signal:{signal['signal_id']}"]))
    native_request = {
        "mission_id": mission_id, "hold_type": native_hold_type, "reason": reason,
        "question_for_human": question_for_human, "evidence_refs": refs,
        "bounded_options": ["MAINTAIN_HOLD", "REQUEST_MORE_EVIDENCE"],
        "free_form_decision_allowed": False,
        "action_ref": {"source_signal_id": signal["signal_id"], "trigger_claim": trigger_claim},
    }
    return {"status": "PREPARED_ACTIVE_HOLD_REQUEST_PENDING_VERIFICATION",
            "candidate_source_signal_id": signal["signal_id"],
            "native_contract_ref": "obsidia_bounded_mission_v0.open_mission_hold",
            "native_hold_request": native_request,
            "trigger_independently_verified": False,
            "competent_authority_verified": False,
            "activation_blockers": ["INDEPENDENT_TRIGGER_VERIFICATION_MISSING",
                                    "COMPETENT_AUTHORITY_OR_ARCHITECTURAL_MANDATE_UNVERIFIED"],
            "native_hold_opened": False, "native_write_performed": False,
            "execution_authorized": False, "policy_activated": False,
            "candidate_only": True, "decision_authority": DECISION_AUTHORITY}


def prepare_scoped_active_hold_candidate(*, signal: dict[str, Any], c875_inputs: dict[str, Any],
                                         mission_id: str, reason: str,
                                         question_for_human: str, native_hold_type: str,
                                         evidence_refs: list[str],
                                         trigger_review: dict[str, Any] | None = None) -> dict[str, Any]:
    """Prepare a jurisdiction-bounded HOLD request only after native C875 review.

    A passive signal is not authority. The request remains a candidate and
    never opens a native HOLD; C875 must resolve the exact issuer, function,
    jurisdiction and operation before this preparation can proceed.
    """
    if (type(signal) is not dict
            or signal.get("schema") != "OBSIDIA_CONSTITUTIONAL_PASSIVE_SIGNAL_CANDIDATE_V1"
            or signal.get("status") != "PASSIVE_REVIEW_REQUIRED"
            or signal.get("instruction_authority") is not False
            or signal.get("active_hold_opened") is not False
            or type(signal.get("evidence_refs")) is not list
            or not signal.get("evidence_refs")):
        return _hold("PASSIVE_SIGNAL_INVALID_OR_UNEVIDENCED")
    required = {"mandate_records", "c675_request", "c675_anchor_verification", "g4q_evidence",
                "genesis_transition", "origin_authority", "identity", "function", "jurisdiction", "operation"}
    if (type(c875_inputs) is not dict or required - set(c875_inputs)
            or set(c875_inputs) - (required | {"now", "c655_registration_receipt_review"})):
        return _hold("C875_ACTIVE_HOLD_AUTHORITY_INPUT_INVALID")
    # The report source and the competent authority are distinct roles. Only
    # the jurisdiction and the exact HOLD operation must bind here; a source
    # is never treated as the authority that may suspend the transition.
    if (c875_inputs.get("jurisdiction") != signal.get("jurisdiction_ref")
            or c875_inputs.get("operation") != native_hold_type):
        return _hold("ACTIVE_HOLD_AUTHORITY_SCOPE_MISMATCH")
    if type(evidence_refs) is not list or any(not _valid_ref(v) for v in evidence_refs):
        return _hold("ACTIVE_HOLD_EVIDENCE_REFERENCES_INVALID")
    from scripts.obsidia_p1_vertical_convergence_v1 import resolve_c875_mandate_chain
    try:
        resolution = resolve_c875_mandate_chain(**c875_inputs)
    except (TypeError, ValueError, KeyError):
        return _hold("C875_ACTIVE_HOLD_AUTHORITY_REVIEW_FAILED")
    if resolution.get("status") != "CANDIDATE_CHAIN_RESOLVED_NOT_ACTIVE":
        return {**_hold("ACTIVE_HOLD_REQUIRES_RECOGNIZED_JURISDICTIONAL_MANDATE"),
                "c875_resolution": resolution, "native_hold_opened": False,
                "native_write_performed": False}
    from scripts import obsidia_bounded_mission_v0 as mission
    if native_hold_type not in mission.HOLD_TYPES:
        return _hold("NATIVE_HOLD_TYPE_NOT_IN_CONTRACT")
    if not all(_valid_ref(v) for v in (mission_id, reason, question_for_human)):
        return _hold("ACTIVE_HOLD_REQUEST_CONTEXT_MISSING")
    request = {"mission_id": mission_id, "hold_type": native_hold_type, "reason": reason,
        "question_for_human": question_for_human,
        "evidence_refs": sorted(set([*signal.get("evidence_refs", []), *evidence_refs,
                                      f"signal:{signal.get('signal_id')}"])),
        "bounded_options": ["MAINTAIN_HOLD", "REQUEST_MORE_EVIDENCE"],
        "free_form_decision_allowed": False,
        "action_ref": {"source_signal_id": signal.get("signal_id"),
                       "c875_deterministic_input_sha256": resolution.get("deterministic_input_sha256")}}
    trigger = None
    if trigger_review is not None:
        if (type(trigger_review) is not dict
                or trigger_review.get("schema") != "OBSIDIA_ARTICLE_55_SEXIES_TRIGGER_REVIEW_LAB_V1"
                or trigger_review.get("status") != "LAB_TRIGGER_VERIFIED"
                or trigger_review.get("laboratory_only") is not True
                or trigger_review.get("evidence_ref") not in evidence_refs
                or trigger_review.get("finding") not in {"CONTRADICTION", "FAILURE", "VIOLATION"}):
            return _hold("ARTICLE_55_SEXIES_TRIGGER_REVIEW_INVALID")
        trigger = {key: trigger_review[key] for key in (
            "schema", "status", "laboratory_only", "finding", "evidence_ref")}
        request["action_ref"]["trigger_review_sha256"] = sha256(json.dumps(trigger,
            sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()
    return {"schema": "OBSIDIA_JURISDICTIONAL_HOLD_CANDIDATE_V1",
        "status": "PREPARED_JURISDICTIONAL_HOLD_CANDIDATE_NOT_OPENED",
        "native_hold_request": request, "c875_resolution": resolution,
        "trigger_review": trigger,
        "jurisdiction_scope_matched": True, "decision_authority_transferred": False,
        "native_hold_opened": False, "native_write_performed": False,
        "execution_authorized": False, "candidate_only": True,
        "decision_authority": DECISION_AUTHORITY}


def open_scoped_active_hold_in_lab(*, candidate: dict[str, Any],
                                   c875_inputs: dict[str, Any],
                                   mission_store_dir: str | Path,
                                   hold_store_dir: str | Path,
                                   laboratory: bool = False) -> dict[str, Any]:
    """Complete the C875-to-native-HOLD path inside an isolated temporary lab.

    The native mission store is used unchanged. Both stores must be below the
    operating system temporary root, and a fresh mission projection must be
    holdable there. This API cannot open a HOLD in a configured production
    store and never changes the resolved authority's scope.
    """
    base = {"schema": "OBSIDIA_ARTICLE_55_TER_LAB_HOLD_OPEN_V1",
            "candidate_only": True, "sovereign_authority": False,
            "decision_authority_transferred": False, "execution_authorized": False,
            "production_store_mutated": False}
    if laboratory is not True:
        return {**base, "status": "HOLD", "reason": "EXPLICIT_LABORATORY_MODE_REQUIRED",
                "native_hold_opened": False}
    if type(candidate) is not dict or candidate.get("schema") != "OBSIDIA_JURISDICTIONAL_HOLD_CANDIDATE_V1" or candidate.get("status") != "PREPARED_JURISDICTIONAL_HOLD_CANDIDATE_NOT_OPENED":
        return {**base, "status": "HOLD", "reason": "SCOPED_HOLD_CANDIDATE_REQUIRED",
                "native_hold_opened": False}
    trigger = candidate.get("trigger_review")
    if (type(trigger) is not dict or trigger.get("schema") != "OBSIDIA_ARTICLE_55_SEXIES_TRIGGER_REVIEW_LAB_V1"
            or trigger.get("status") != "LAB_TRIGGER_VERIFIED" or trigger.get("laboratory_only") is not True):
        return {**base, "status": "HOLD", "reason": "INDEPENDENT_TRIGGER_REVIEW_REQUIRED_FOR_LAB_OPEN",
                "native_hold_opened": False}
    request = candidate.get("native_hold_request")
    if not isinstance(request, dict):
        return {**base, "status": "HOLD", "reason": "NATIVE_HOLD_REQUEST_MISSING",
                "native_hold_opened": False}
    trigger_hash = sha256(json.dumps(trigger, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False).encode("utf-8")).hexdigest()
    if (request.get("action_ref", {}).get("trigger_review_sha256") != trigger_hash
            or trigger.get("evidence_ref") not in request.get("evidence_refs", [])):
        return {**base, "status": "HOLD", "reason": "TRIGGER_REVIEW_BINDING_MISMATCH",
                "native_hold_opened": False}
    required = {"mandate_records", "c675_request", "c675_anchor_verification", "g4q_evidence",
                "genesis_transition", "origin_authority", "identity", "function", "jurisdiction", "operation"}
    if (type(c875_inputs) is not dict or required - set(c875_inputs)
            or c875_inputs.get("identity") != candidate.get("c875_resolution", {}).get("resolved_identity")
            or c875_inputs.get("jurisdiction") != candidate.get("c875_resolution", {}).get("resolved_jurisdiction")
            or c875_inputs.get("operation") != request.get("hold_type")):
        return {**base, "status": "HOLD", "reason": "C875_SCOPE_BINDING_INVALID",
                "native_hold_opened": False}
    from scripts.obsidia_p1_vertical_convergence_v1 import resolve_c875_mandate_chain
    try:
        review_inputs = dict(c875_inputs)
        if "now" not in review_inputs and candidate.get("c875_resolution", {}).get("reviewed_at_utc"):
            from datetime import datetime
            review_inputs["now"] = datetime.fromisoformat(
                candidate["c875_resolution"]["reviewed_at_utc"].replace("Z", "+00:00"))
        resolution = resolve_c875_mandate_chain(**review_inputs)
    except (TypeError, ValueError, KeyError):
        return {**base, "status": "HOLD", "reason": "C875_REVIEW_FAILED",
                "native_hold_opened": False}
    if (resolution.get("status") != "CANDIDATE_CHAIN_RESOLVED_NOT_ACTIVE"
            or resolution.get("deterministic_input_sha256") != candidate.get("c875_resolution", {}).get("deterministic_input_sha256")
            or resolution.get("resolved_identity") != c875_inputs.get("identity")
            or resolution.get("resolved_jurisdiction") != c875_inputs.get("jurisdiction")
            or request.get("hold_type") not in resolution.get("resolved_rights", [])):
        return {**base, "status": "HOLD", "reason": "C875_AUTHORITY_OR_HOLD_SCOPE_NOT_RESOLVED",
                "c875_resolution": resolution, "native_hold_opened": False}
    temp_root = Path(tempfile.gettempdir()).resolve()
    mission_root, hold_root = Path(mission_store_dir).resolve(), Path(hold_store_dir).resolve()
    try:
        mission_root.relative_to(temp_root)
        hold_root.relative_to(temp_root)
    except ValueError:
        return {**base, "status": "HOLD", "reason": "LAB_STORES_MUST_BE_UNDER_SYSTEM_TEMP_ROOT",
                "native_hold_opened": False}
    if mission_root == hold_root or mission_root == temp_root or hold_root == temp_root:
        return {**base, "status": "HOLD", "reason": "LAB_STORE_PATHS_NOT_ISOLATED",
                "native_hold_opened": False}
    from scripts import obsidia_bounded_mission_v0 as mission
    try:
        opened = mission.open_mission_hold(
            mission_id=request["mission_id"], hold_type=request["hold_type"],
            reason=request["reason"], question_for_human=request["question_for_human"],
            evidence_refs=request.get("evidence_refs"),
            bounded_options=request.get("bounded_options"),
            free_form_decision_allowed=request.get("free_form_decision_allowed", False),
            action_ref={**request.get("action_ref", {}),
                        "article_55_ter_c875_input_sha256": resolution.get("deterministic_input_sha256")},
            mission_store_dir=mission_root, hold_store_dir=hold_root)
    except (KeyError, OSError, TypeError, ValueError) as exc:
        return {**base, "status": "HOLD", "reason": f"NATIVE_HOLD_OPEN_FAILED:{type(exc).__name__}",
                "c875_resolution": resolution, "native_hold_opened": False}
    if opened.get("status") != mission.STATUS_HOLD_OPENED:
        return {**base, "status": "HOLD", "reason": "NATIVE_HOLD_CONTRACT_REJECTED",
                "native_result": opened, "c875_resolution": resolution,
                "native_hold_opened": False}
    return {**base, "status": "LAB_JURISDICTIONAL_HOLD_OPENED_NON_SOVEREIGN",
            "native_hold_opened": True, "native_write_performed": True,
            "c875_resolution": resolution, "native_hold_receipt": opened,
            "hold_store_scope": "SYSTEM_TEMPORARY_LAB_ONLY"}


_EXTERNAL_REPORT_OUTCOMES = frozenset({"REPORT_UNFOUNDED", "REQUEST_MORE_INFORMATION",
                                      "FAILURE_RECOGNIZED", "IMPROVEMENT_PROPOSED"})


def receive_external_report(*, report_id: str, source_ref: str, source_kind: str,
                            jurisdiction_ref: str, content: dict[str, Any],
                            evidence_refs: list[str], provenance: dict[str, Any]) -> dict[str, Any]:
    """Receive Article 55 quater/quinqies input as a non-authorizing passive report."""
    if (not all(_valid_ref(v) for v in (report_id, source_ref, jurisdiction_ref))
            or source_kind not in {"INDIVIDUAL", "ORGANIZATION", "RESEARCHER", "PARTNER", "INSTITUTION", "AFFECTED_THIRD_PARTY"}
            or type(content) is not dict or not content
            or type(evidence_refs) is not list
            or any(not _valid_ref(v) for v in evidence_refs)
            or type(provenance) is not dict or not provenance):
        return _hold("EXTERNAL_REPORT_ENVELOPE_INVALID")
    body = {"schema": "OBSIDIA_EXTERNAL_REPORT_CANDIDATE_V1", "report_id": report_id,
            "source_ref": source_ref, "source_kind": source_kind,
            "jurisdiction_ref": jurisdiction_ref, "content": content,
            "evidence_refs": sorted(set(evidence_refs)), "provenance": provenance,
            "status": "PASSIVE_REVIEW_REQUIRED", "instruction_authority": False,
            "authenticated_evidence": False, "mandate": False,
            "execution_authorized": False, "candidate_only": True}
    body["content_sha256"] = sha256(json.dumps(content, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")).hexdigest()
    body["report_payload"] = dict(body)
    body["report_sha256"] = sha256(json.dumps(body["report_payload"], sort_keys=True,
        separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")).hexdigest()
    body["event_chain"] = [{"sequence": 1, "event": "RECEIVED_PASSIVE",
        "parent_event_sha256": None, "report_sha256": body["report_sha256"],
        "disposition": None, "details_sha256": None,
        "event_sha256": _external_report_event_hash(1,
            "RECEIVED_PASSIVE", None, body["report_sha256"], None)}]
    return body


def external_report_to_passive_signal(report: dict[str, Any]) -> dict[str, Any]:
    """Map an intact external report to Article 55 ter passive review input."""
    if not verify_external_report_history(report):
        return _hold("EXTERNAL_REPORT_HISTORY_INVALID")
    signal = prepare_passive_signal(signal_id=f"signal:{report['report_id']}",
        source_ref=report["source_ref"], jurisdiction_ref=report["jurisdiction_ref"],
        subject_ref=f"report:{report['report_id']}",
        evidence_refs=[f"report:{report['report_id']}:{report['report_sha256']}",
                       *report["evidence_refs"]],
        content_ref=f"report-content:{report['content_sha256']}",
        source_kind="EXTERNAL")
    return {**signal, "external_report_sha256": report["report_sha256"],
            "external_report_content_sha256": report["content_sha256"],
            "instruction_authority": False, "active_hold_opened": False}


def _external_report_event_hash(sequence: int, event: str, parent: str | None,
                                report_sha256: str, disposition: str | None,
                                details_sha256: str | None = None) -> str:
    payload = {"sequence": sequence, "event": event, "parent_event_sha256": parent,
               "report_sha256": report_sha256, "disposition": disposition,
               "details_sha256": details_sha256}
    return sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False).encode("utf-8")).hexdigest()


def qualify_external_report(*, report: dict[str, Any], fact_review_ref: str,
                            evidence_review_ref: str, causal_review_ref: str,
                            relevance_review_ref: str, competent_authority_ref: str,
                            routing: dict[str, Any]) -> dict[str, Any]:
    """Attach review references; references do not authenticate the cited material."""
    if (type(report) is not dict or report.get("status") != "ROUTED_TO_COMPETENT_REVIEW_CANDIDATE"
            or report.get("report_sha256") is None
            or type(routing) is not dict or routing != report.get("routing")
            or routing.get("competent_mandate_ref") != competent_authority_ref
            or not all(_valid_ref(v) for v in (fact_review_ref, evidence_review_ref,
                causal_review_ref, relevance_review_ref, competent_authority_ref))):
        return _hold("EXTERNAL_REPORT_REVIEW_INPUT_INVALID")
    if not verify_external_report_history(report):
        return _hold("EXTERNAL_REPORT_HISTORY_INVALID")
    review = {"status": "INTERNAL_QUALIFICATION_CANDIDATE",
        "fact_review_ref": fact_review_ref, "evidence_review_ref": evidence_review_ref,
        "causal_review_ref": causal_review_ref, "relevance_review_ref": relevance_review_ref,
        "competent_authority_ref": competent_authority_ref,
        "source_authenticated": False, "evidence_authenticated": False,
        "decision_made": False, "authorizing": False}
    parent = report["event_chain"][-1]["event_sha256"]
    event = {"sequence": len(report["event_chain"]) + 1, "event": "QUALIFIED_FOR_REVIEW",
        "parent_event_sha256": parent, "report_sha256": report["report_sha256"],
        "disposition": None,
        "details_sha256": sha256(json.dumps(review, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False).encode("utf-8")).hexdigest()}
    event["event_sha256"] = _external_report_event_hash(event["sequence"], event["event"],
        parent, report["report_sha256"], None, event["details_sha256"])
    return {**report, "status": "QUALIFIED_FOR_COMPETENT_REVIEW",
            "qualification": review, "event_chain": [*report["event_chain"], event],
            "history_valid": True}


def route_external_report_for_review(*, report: dict[str, Any],
                                     c875_resolution: dict[str, Any]) -> dict[str, Any]:
    """Resolve the report's competent jurisdiction before internal qualification."""
    if (type(report) is not dict or report.get("status") != "PASSIVE_REVIEW_REQUIRED"
            or not verify_external_report_history(report)):
        return _hold("EXTERNAL_REPORT_NOT_RECEIVED_OR_HISTORY_INVALID")
    if (type(c875_resolution) is not dict
            or c875_resolution.get("schema") != "OBSIDIA_C875_MANDATE_RESOLUTION_V1"
            or c875_resolution.get("status") != "CANDIDATE_CHAIN_RESOLVED_NOT_ACTIVE"
            or c875_resolution.get("resolved_jurisdiction") != report.get("jurisdiction_ref")
            or c875_resolution.get("resolved_operation") != "REVIEW_EXTERNAL_REPORT"
            or "REVIEW_EXTERNAL_REPORT" not in c875_resolution.get("resolved_rights", [])
            or c875_resolution.get("authority_granted") is not False):
        return _hold("COMPETENT_JURISDICTION_REVIEW_CANDIDATE_REQUIRED")
    routing = {"status": "ROUTED_TO_COMPETENT_REVIEW_CANDIDATE",
        "competent_mandate_ref": c875_resolution.get("mandate_id"),
        "competent_identity_ref": c875_resolution.get("resolved_identity"),
        "competent_function_ref": c875_resolution.get("resolved_function"),
        "jurisdiction_ref": c875_resolution.get("resolved_jurisdiction"),
        "operation_ref": c875_resolution.get("resolved_operation"),
        "c875_input_sha256": c875_resolution.get("deterministic_input_sha256"),
        "recognized_authority": False, "authorizing": False}
    parent = report["event_chain"][-1]["event_sha256"]
    details_sha = sha256(json.dumps(routing, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False).encode("utf-8")).hexdigest()
    event = {"sequence": len(report["event_chain"]) + 1, "event": "ROUTED_FOR_REVIEW",
        "parent_event_sha256": parent, "report_sha256": report["report_sha256"],
        "disposition": None, "details_sha256": details_sha}
    event["event_sha256"] = _external_report_event_hash(event["sequence"], event["event"],
        parent, report["report_sha256"], None, details_sha)
    return {**report, "status": "ROUTED_TO_COMPETENT_REVIEW_CANDIDATE",
            "routing": routing, "event_chain": [*report["event_chain"], event]}


def dispose_external_report(*, report: dict[str, Any], outcome: str,
                            decision_ref: str, c875_resolution: dict[str, Any]) -> dict[str, Any]:
    """Record one of the four Article 55 quinquies outcomes without executing it."""
    if outcome not in _EXTERNAL_REPORT_OUTCOMES:
        return _hold("EXTERNAL_REPORT_OUTCOME_NOT_IN_CONSTITUTION")
    if (type(report) is not dict or report.get("status") != "QUALIFIED_FOR_COMPETENT_REVIEW"
            or type(report.get("qualification")) is not dict
            or not _valid_ref(decision_ref) or not verify_external_report_history(report)):
        return _hold("EXTERNAL_REPORT_NOT_QUALIFIED_OR_HISTORY_INVALID")
    if (type(c875_resolution) is not dict
            or c875_resolution.get("schema") != "OBSIDIA_C875_MANDATE_RESOLUTION_V1"
            or c875_resolution.get("status") != "CANDIDATE_CHAIN_RESOLVED_NOT_ACTIVE"
            or c875_resolution.get("resolved_jurisdiction") != report.get("jurisdiction_ref")
            or c875_resolution.get("resolved_operation") != "REVIEW_EXTERNAL_REPORT"
            or "REVIEW_EXTERNAL_REPORT" not in c875_resolution.get("resolved_rights", [])
            or c875_resolution.get("mandate_id") != report.get("routing", {}).get("competent_mandate_ref")
            or c875_resolution.get("deterministic_input_sha256") != report.get("routing", {}).get("c875_input_sha256")
            or c875_resolution.get("authority_granted") is not False):
        return _hold("COMPETENT_JURISDICTION_REVIEW_CANDIDATE_REQUIRED")
    parent = report["event_chain"][-1]["event_sha256"]
    event = {"sequence": len(report["event_chain"]) + 1, "event": "DISPOSITION_CANDIDATE",
        "parent_event_sha256": parent, "report_sha256": report["report_sha256"],
        "disposition": outcome, "decision_ref": decision_ref,
        "c875_input_sha256": c875_resolution.get("deterministic_input_sha256")}
    event["details_sha256"] = sha256(json.dumps({"decision_ref": decision_ref,
        "c875_input_sha256": event["c875_input_sha256"]}, sort_keys=True,
        separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()
    event["event_sha256"] = _external_report_event_hash(event["sequence"], event["event"],
        parent, report["report_sha256"], outcome, event["details_sha256"])
    return {**report, "status": "DISPOSITION_RECORDED_CANDIDATE",
            "disposition": outcome, "disposition_ref": decision_ref,
            "event_chain": [*report["event_chain"], event],
            "evolution_requires_governed_change": outcome in {"FAILURE_RECOGNIZED", "IMPROVEMENT_PROPOSED"},
            "system_mutated": False, "execution_authorized": False,
            "decision_authority": "KX108_ONLY"}


def verify_external_report_history(report: dict[str, Any]) -> bool:
    """Check immutable report body and the complete ordered review event chain."""
    if type(report) is not dict or type(report.get("event_chain")) is not list or not report["event_chain"]:
        return False
    body = report.get("report_payload")
    claimed_report = report.get("report_sha256")
    if (type(body) is not dict or not isinstance(claimed_report, str) or len(claimed_report) != 64
            or sha256(json.dumps(body, sort_keys=True, separators=(",", ":"),
                ensure_ascii=False, allow_nan=False).encode("utf-8")).hexdigest() != claimed_report
            or report.get("content_sha256") != body.get("content_sha256")
            or report.get("content_sha256") != sha256(json.dumps(report.get("content"),
                sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                allow_nan=False).encode("utf-8")).hexdigest()):
        return False
    parent = None
    observed_events = []
    for index, event in enumerate(report["event_chain"], 1):
        if (type(event) is not dict or event.get("sequence") != index
                or event.get("parent_event_sha256") != parent
                or event.get("report_sha256") != claimed_report):
            return False
        expected = _external_report_event_hash(index, event.get("event"), parent,
            claimed_report, event.get("disposition"), event.get("details_sha256"))
        if event.get("event") == "QUALIFIED_FOR_REVIEW":
            review = report.get("qualification")
            details = sha256(json.dumps(review, sort_keys=True, separators=(",", ":"),
                ensure_ascii=False).encode("utf-8")).hexdigest() if isinstance(review, dict) else None
            if details != event.get("details_sha256"):
                return False
        if event.get("event") == "ROUTED_FOR_REVIEW":
            routing = report.get("routing")
            details = sha256(json.dumps(routing, sort_keys=True, separators=(",", ":"),
                ensure_ascii=False).encode("utf-8")).hexdigest() if isinstance(routing, dict) else None
            if details != event.get("details_sha256"):
                return False
        if event.get("event") == "DISPOSITION_CANDIDATE":
            details = sha256(json.dumps({"decision_ref": event.get("decision_ref"),
                "c875_input_sha256": event.get("c875_input_sha256")}, sort_keys=True,
                separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()
            if details != event.get("details_sha256"):
                return False
        if event.get("event_sha256") != expected:
            return False
        if event.get("event") not in {"RECEIVED_PASSIVE", "ROUTED_FOR_REVIEW",
                                       "QUALIFIED_FOR_REVIEW", "DISPOSITION_CANDIDATE"}:
            return False
        observed_events.append(event.get("event"))
        parent = expected
    if (not observed_events or observed_events[0] != "RECEIVED_PASSIVE"
            or len(set(observed_events)) != len(observed_events)):
        return False
    expected_order = ["RECEIVED_PASSIVE", "ROUTED_FOR_REVIEW",
                      "QUALIFIED_FOR_REVIEW", "DISPOSITION_CANDIDATE"]
    if observed_events != expected_order[:len(observed_events)]:
        return False
    final = observed_events[-1]
    expected_status = {"RECEIVED_PASSIVE": "PASSIVE_REVIEW_REQUIRED",
        "ROUTED_FOR_REVIEW": "ROUTED_TO_COMPETENT_REVIEW_CANDIDATE",
        "QUALIFIED_FOR_REVIEW": "QUALIFIED_FOR_COMPETENT_REVIEW",
        "DISPOSITION_CANDIDATE": "DISPOSITION_RECORDED_CANDIDATE"}[final]
    return (report.get("status") == expected_status
            and (final != "DISPOSITION_CANDIDATE"
                 or report.get("disposition") == report["event_chain"][-1].get("disposition")))


def emit_readonly_architecture_signal(*, signal_id: str, contradictions: list[str],
                                      proof_status: str, missing_context: list[str]) -> dict[str, Any]:
    """Use the existing cognitive bridge's advisory Sigma signal producer."""
    from scripts.obsidia_cognitive_runtime_bridge_v1 import build_sigma_readonly_signal
    signal = build_sigma_readonly_signal(signal_id, contradictions, proof_status, missing_context)
    return {"signal_id": signal.signal_id, "contradictions": signal.contradictions,
            "missing_context": signal.missing_context, "proof_status": signal.proof_status,
            "readonly": signal.readonly,
            "advisory_only": signal.advisory_only, "can_decide": signal.can_decide,
            "emits_act": signal.emits_act, "memory_write": signal.memory_write,
            "decision_authority": signal.decision_authority}


def route_passive_signal_to_sigma(signal: dict[str, Any]) -> dict[str, Any]:
    """Route a candidate objection to Sigma's existing read-only signal producer."""
    if type(signal) is not dict or signal.get("status") != "PASSIVE_REVIEW_REQUIRED":
        return _hold("PASSIVE_SIGNAL_NOT_QUALIFIED_FOR_ADVISORY_ROUTE")
    return emit_readonly_architecture_signal(
        signal_id=signal["signal_id"],
        contradictions=["EXTERNAL_OR_CROSS_LAYER_SIGNAL_REQUIRES_REVIEW"],
        proof_status="EXTERNAL_PASSIVE_SIGNAL_UNVERIFIED",
        missing_context=[] if signal.get("evidence_refs") else ["evidence_refs"],
    )


def lifecycle_effect(*, status: str, valid_from_utc: str, expires_utc: str | None,
                     now_utc: str, suspended: bool = False, revoked: bool = False,
                     parent_status: str | None = None) -> dict[str, Any]:
    """Resolve a candidate mandate's temporal and parent state; never activate it."""
    from datetime import datetime
    try:
        now = datetime.fromisoformat(now_utc.replace("Z", "+00:00"))
        start = datetime.fromisoformat(valid_from_utc.replace("Z", "+00:00"))
        end = datetime.fromisoformat(expires_utc.replace("Z", "+00:00")) if expires_utc else None
    except (AttributeError, TypeError, ValueError):
        return _hold("MANDATE_TIME_FIELDS_INVALID")
    if now.tzinfo is None or start.tzinfo is None or (end and end.tzinfo is None):
        return _hold("MANDATE_TIMEZONE_REQUIRED")
    reasons = []
    if now < start: reasons.append("NOT_YET_VALID")
    if end is not None and now >= end: reasons.append("EXPIRED")
    if suspended: reasons.append("SUSPENDED")
    if revoked: reasons.append("REVOKED")
    if parent_status in {"SUSPENDED", "REVOKED", "EXPIRED"}: reasons.append("PARENT_" + parent_status)
    if status != "ACTIVE": reasons.append("MANDATE_NOT_REGISTERED_ACTIVE")
    return {"status": "HOLD" if reasons else "CANDIDATE_VALIDITY_WINDOW_MATCH",
            "reasons": reasons, "historical_responsibility_retained": True,
            "dependent_delegations_require_reassessment": revoked or parent_status == "REVOKED",
            "reactivation_automatic": False, "execution_authorized": False,
            "candidate_only": True, "decision_authority": DECISION_AUTHORITY}
