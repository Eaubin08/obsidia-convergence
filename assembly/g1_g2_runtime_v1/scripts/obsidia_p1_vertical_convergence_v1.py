"""Vertical, fail-closed composition of existing P1 candidate contracts.

This module is an orchestration boundary, not a new authority or policy engine.
It composes the existing constitutional-context and Genesis mandate resolvers,
and records transaction evidence without inventing absent events.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any, Iterable

from scripts.obsidia_constitutional_jurisdiction_v1 import (
    evaluate_contextual_scope,
    evaluate_information_flow,
    prepare_constitutional_context,
)
from scripts.obsidia_founder_genesis_candidate_v1 import resolve_authority_mandate


TRANSACTION_STAGES = (
    "BRODY_PROPOSAL",
    "OBSIDURE_PROPOSAL",
    "CONSTITUTIONAL_CONTEXT",
    "C655_REGISTRAR_EVENT",
    "C675_ANCHOR",
    "C875_AUTHORITY_RESOLUTION",
    "AUTHORITY_RESOLUTION",
    "JURISDICTION_FLOW",
    "SIGMA_QUALIFICATION",
    "GUARD_DECISION",
    "HUMAN_APPROVAL",
    "C132_ATTESTATION",
    "KX108_PRE",
    "BINDER_PREPARATION",
    "WRITER_WAL",
    "WRITER_RESULT",
    "ROLLBACK_OR_RECOVERY",
    "POST_RECEIPT",
)


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def _sha256(value: Any) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


def resolve_vertical_authority(*, context_input: dict[str, Any] | None,
                               required_scope: str, mandate: dict[str, Any] | None,
                               operation: str, proof_state: dict[str, Any] | None = None,
                               parent_mandate: dict[str, Any] | None = None) -> dict[str, Any]:
    """Compose context qualification and mandate resolution without granting.

    The public anonymous ingest remains available only through the existing
    fixed public scope. Jurisdictional operations require verified context,
    proof-backed identity, and active registry resolution; all caller-supplied
    qualification booleans are ignored by the native resolvers.
    """
    context = prepare_constitutional_context(context_input, required_scope=required_scope)
    public = context.get("status") == "PUBLIC_UNTRUSTED_SCOPE_BOUND"
    scope_result = (context if context.get("status") == "HOLD" else evaluate_contextual_scope(
        context,
        required_scope=required_scope,
        requires_jurisdiction=not public,
        requires_verified_identity=not public,
        requires_active_mandate=not public,
    ))
    if public:
        return {
            "schema": "OBSIDIA_P1_VERTICAL_AUTHORITY_RESOLUTION_V1",
            "status": scope_result.get("status", "HOLD"),
            "context": context,
            "scope_resolution": scope_result,
            "mandate_resolution": {"status": "NOT_APPLICABLE_PUBLIC_UNTRUSTED_INGEST",
                                  "execution_authorized": False},
            "execution_authorized": False,
            "candidate_only": True,
            "decision_authority": "KX108_ONLY",
        }
    mandate_result = resolve_authority_mandate(
        mandate,
        identity=str(context.get("declared_identity_ref") or ""),
        function=str(context.get("function_ref") or ""),
        jurisdiction=str(context.get("jurisdiction_ref") or ""),
        operation=operation,
        proof_state=proof_state,
        parent_mandate=parent_mandate,
    )
    # Existing resolver is non-executing; retain that invariant at composition.
    return {
        "schema": "OBSIDIA_P1_VERTICAL_AUTHORITY_RESOLUTION_V1",
        "status": ("HOLD" if scope_result.get("status") == "HOLD"
                   or mandate_result.get("status") == "HOLD"
                   else mandate_result.get("status", "HOLD")),
        "blockers": ([scope_result.get("reason")] if scope_result.get("status") == "HOLD" else [])
                    + list(mandate_result.get("blockers", [])),
        "context": context,
        "scope_resolution": scope_result,
        "mandate_resolution": mandate_result,
        "execution_authorized": False,
        "candidate_only": True,
        "decision_authority": "KX108_ONLY",
    }


def resolve_c655_candidate_authority(*, db_path: str, mandate_id: str,
                                    context_input: dict[str, Any] | None,
                                    required_scope: str, operation: str,
                                    proof_state: dict[str, Any] | None = None,
                                    parent_mandate: dict[str, Any] | None = None) -> dict[str, Any]:
    """Read the existing C655 candidate extension and compose its resolution.

    C655/C675/C875 lifecycle state is never inferred from this read. The
    native extension returns unsigned, unanchored candidate records; the
    downstream mandate resolver retains all registration/proof blockers.
    """
    from scripts.obsidia_p1_authority_registry_extension_v1 import read_candidate_mandate

    stored = read_candidate_mandate(db_path, mandate_id)
    if stored.get("status") != "CANDIDATE_STORED_UNANCHORED":
        return {
            "schema": "OBSIDIA_P1_VERTICAL_AUTHORITY_RESOLUTION_V1",
            "status": "HOLD",
            "reason": stored.get("reason", stored.get("status", "C655_CANDIDATE_UNAVAILABLE")),
            "c655_read": stored,
            "execution_authorized": False,
            "candidate_only": True,
            "decision_authority": "KX108_ONLY",
        }
    result = resolve_vertical_authority(
        context_input=context_input,
        required_scope=required_scope,
        mandate=stored.get("mandate"),
        operation=operation,
        proof_state=proof_state,
        parent_mandate=parent_mandate,
    )
    result["c655_read"] = stored
    result["registry_chain_state"] = {
        "c655_registered": stored.get("c655_registered", False),
        "c675_anchored": stored.get("c675_anchored", False),
        "c875_consumed": stored.get("c875_consumed", False),
        "permission_active": stored.get("permission_active", False),
    }
    result["execution_authorized"] = False
    return result


def resolve_c655_candidate_hat(*, db_path: str, mandate_id: str, identity: str,
                               function: str, jurisdiction: str, operation: str) -> dict[str, Any]:
    """Resolve one stored candidate casquette without unioning rights or granting it.

    The returned handoff carries the exact mandate/lifecycle references for
    native consumers. C675/C875, G4Q and KX108 remain separate gates.
    """
    from scripts.obsidia_p1_authority_registry_extension_v1 import read_candidate_mandate

    stored = read_candidate_mandate(db_path, mandate_id)
    if stored.get("status") != "CANDIDATE_STORED_UNANCHORED":
        return {"schema": "OBSIDIA_C655_CASQUETTE_CONTEXT_CANDIDATE_V1",
                "status": "HOLD", "blockers": [stored.get("reason", stored.get("status"))],
                "candidate_only": True, "execution_authorized": False,
                "decision_authority": "KX108_ONLY"}
    mandate = stored.get("mandate", {})
    qualification = stored.get("qualification_record")
    qualification_state = stored.get("qualification_state", "UNQUALIFIED")
    qualification_required = bool(mandate.get("qualification_required") is True
        or mandate.get("qualification_policy_ref"))
    checks = {
        "identity": mandate.get("holder") == identity,
        "function": mandate.get("function") == function,
        "jurisdiction": mandate.get("jurisdiction") == jurisdiction,
        "operation": operation in stored.get("effective_rights", mandate.get("rights", [])),
        "lifecycle": stored.get("effective_status") == "CANDIDATE",
    }
    blockers = ["MANDATE_" + name.upper() + "_MISMATCH" for name, ok in checks.items() if not ok]
    if qualification_required and not isinstance(qualification, dict):
        blockers.append("C655_REQUIRED_CONTEXTUAL_QUALIFICATION_MISSING")
    if isinstance(qualification, dict):
        if qualification_state in {"UNQUALIFIED", "EXPIRED", "SUSPENDED", "REVOKED"}:
            blockers.append(f"C655_QUALIFICATION_{qualification_state}")
        if operation not in stored.get("qualification_operation_refs", []):
            blockers.append("OPERATION_OUTSIDE_CONTEXTUAL_QUALIFICATION")
        if not set(qualification.get("requested_rights", [])).issubset(
                set(stored.get("effective_qualification_rights", []))):
            blockers.append("C655_QUALIFICATION_RIGHTS_NOT_EFFECTIVE")
        review = stored.get("qualification_review")
        if (not isinstance(review, dict) or review.get("authorizing") is not False
                or review.get("effective") is not False):
            blockers.append("C655_QUALIFICATION_REVIEW_UNVERIFIED")
        # A local wall clock and a restorable C655 database cannot prove that
        # a time-bounded qualification is still current. Keep this operation
        # on HOLD outside an isolated lab until an independently recognized
        # monotonic witness or non-restorable counter is available.
        if not stored.get("laboratory_only_store"):
            blockers.append("QUALIFICATION_EXTERNAL_CURRENT_STATE_ANCHOR_REQUIRED")
    return {
        "schema": "OBSIDIA_C655_CASQUETTE_CONTEXT_CANDIDATE_V1",
        "status": "HOLD" if blockers else "CANDIDATE_CASQUETTE_BOUND_NOT_ACTIVE",
        "blockers": blockers,
        "identity_ref": identity,
        "function_ref": function,
        "jurisdiction_ref": jurisdiction,
        "operation_ref": operation if not blockers else None,
        "mandate_ref": mandate_id,
        "mandate_sha256": stored.get("mandate_sha256"),
        "authority_family": mandate.get("authority_family", "UNSPECIFIED_LEGACY"),
        "principal_kind": mandate.get("principal_kind", "UNSPECIFIED_LEGACY"),
        "rights": list(stored.get("effective_rights", mandate.get("rights", []))),
        "duties": list(mandate.get("duties", [])),
        "limits": list(mandate.get("limits", [])),
        "lifecycle_state": stored.get("effective_status"),
        "lifecycle_head_sha256": stored.get("lifecycle_head_sha256"),
        "qualification_required": qualification_required,
        "qualification_state": qualification_state,
        "qualification_record": qualification,
        "qualification_record_sha256": stored.get("qualification_record_sha256"),
        "qualification_rights": list(stored.get("effective_qualification_rights", [])),
        "qualification_operation_refs": list(stored.get("qualification_operation_refs", [])),
        "qualification_expires_utc": qualification.get("expires_utc") if isinstance(qualification, dict) else None,
        "qualification_evidence_refs": list(qualification.get("evidence_refs", [])) if isinstance(qualification, dict) else [],
        "qualification_missing_evidence": list(stored.get("qualification_review", {}).get("missing_evidence", []))
            if isinstance(stored.get("qualification_review"), dict) else [],
        "qualification_policy_ref": qualification.get("policy_ref") if isinstance(qualification, dict) else mandate.get("qualification_policy_ref"),
        "qualification_anti_rollback": ("LAB_ONLY_NOT_PROVEN" if stored.get("laboratory_only_store")
            else "EXTERNAL_ANCHOR_PENDING"),
        "c655_registered": False, "c675_anchored": False, "c875_consumed": False,
        "recognized_authority": False, "rights_union_performed": False,
        "execution_authorized": False, "candidate_only": True,
        "decision_authority": "KX108_ONLY",
    }


_ARTICLE_33_POWER_FAMILIES = {
    "CONSTITUTE_AUTHORITIES": frozenset({"FOUNDER", "CONSTITUENT"}),
    "DECIDE_EXECUTION_ADMISSIBILITY": frozenset({"DECISIONAL_KX108"}),
    "ARCHITECTURE_AND_CONTRACTS": frozenset({"ARCHITECTURAL", "ARCHITECT"}),
    "RESOURCES_AND_ADMINISTRATION": frozenset({"ADMINISTRATIVE", "ADMINISTRATOR"}),
    "EVIDENCE_AND_COMPLIANCE": frozenset({"VERIFIER", "VERIFICATORY"}),
    "REGISTER_AUTHORITIES": frozenset({"REGISTRAR"}),
    "PERSONAL_JURISDICTION": frozenset({"INDIVIDUAL", "PERSONAL"}),
    "ORGANIZATIONAL_JURISDICTION": frozenset({"ORGANIZATIONAL", "ORGANIZATION"}),
}

# No use-specific basis verifier is currently recognized in P1. This empty
# native allow-set is intentional: a function supplied by a caller is not an
# authenticated authority merely because it returns a positive status.
_RECOGNIZED_TRANSFER_BASIS_VERIFIER_IDS: frozenset[str] = frozenset()


def qualify_article33_power(*, c875_resolution: dict[str, Any],
                            requested_power: str, operation: str,
                            jurisdiction: str) -> dict[str, Any]:
    """Qualify the Article 33 allocation against an existing C875 candidate.

    This checks only the functional allocation written in Article 33. It does
    not infer authority from a title, union rights between hats, or decide an
    execution. The only admissibility decision remains KX108's.
    """
    base = {"schema": "OBSIDIA_ARTICLE_33_POWER_QUALIFICATION_V1",
            "candidate_only": True, "authorizing": False,
            "execution_authorized": False, "decision_authority": "KX108_ONLY",
            "rights_union_performed": False, "authority_transferred": False}
    allowed = _ARTICLE_33_POWER_FAMILIES.get(requested_power)
    if not allowed or not all(isinstance(v, str) and v.strip()
                              for v in (operation, jurisdiction)):
        return {**base, "status": "HOLD", "reason": "ARTICLE_33_REQUEST_INVALID"}
    if (type(c875_resolution) is not dict
            or c875_resolution.get("schema") != "OBSIDIA_C875_MANDATE_RESOLUTION_V1"
            or c875_resolution.get("status") != "CANDIDATE_CHAIN_RESOLVED_NOT_ACTIVE"
            or not isinstance(c875_resolution.get("deterministic_input_sha256"), str)
            or c875_resolution.get("authority_granted") is not False
            or c875_resolution.get("execution_authorized") is not False):
        return {**base, "status": "HOLD", "reason": "ARTICLE_33_C875_CANDIDATE_REQUIRED"}
    projection = verify_c875_constraint_projection(c875_resolution)
    if projection.get("status") != "C875_CONSTRAINT_PROJECTION_VERIFIED_CANDIDATE":
        return {**base, "status": "HOLD", "reason": "ARTICLE_33_C875_CONSTRAINT_PROJECTION_INVALID",
                "projection_review": projection}
    family = c875_resolution.get("authority_family")
    if family not in allowed:
        return {**base, "status": "BLOCK", "reason": "ARTICLE_33_POWER_FAMILY_MISMATCH",
                "resolved_authority_family": family, "requested_power": requested_power}
    if (c875_resolution.get("resolved_jurisdiction") != jurisdiction
            or operation not in c875_resolution.get("resolved_rights", [])):
        return {**base, "status": "BLOCK", "reason": "ARTICLE_33_SCOPE_OR_RIGHT_MISMATCH",
                "resolved_jurisdiction": c875_resolution.get("resolved_jurisdiction"),
                "requested_jurisdiction": jurisdiction}
    return {**base, "status": "CANDIDATE_POWER_SCOPE_QUALIFIED_NOT_ACTIVE",
            "requested_power": requested_power, "operation_ref": operation,
            "jurisdiction_ref": jurisdiction,
            "mandate_ref": c875_resolution.get("mandate_id"),
            "c875_input_sha256": c875_resolution.get("deterministic_input_sha256")}


def verify_authenticated_transfer_basis(*, proof: dict[str, Any] | None,
                                        expected_binding: dict[str, Any],
                                        verifier: Any = None,
                                        laboratory: bool = False) -> dict[str, Any]:
    """Consume an authenticated, use-bound basis receipt without defining it.

    The verifier supplies the meaning and legitimacy of the basis. This
    contract checks a receipt's complete binding to the proposed flow, but
    never treats a reference, a caller flag, or a synthetic lab receipt as a
    production authorization.
    """
    import hashlib
    import json
    base = {"schema": "OBSIDIA_AUTHENTICATED_TRANSFER_BASIS_REVIEW_V1",
            "authorizing": False, "data_transferred": False,
            "execution_authorized": False, "decision_authority": "KX108_ONLY"}
    if type(expected_binding) is not dict or not expected_binding:
        return {**base, "status": "HOLD", "reason": "TRANSFER_BASIS_BINDING_REQUIRED"}
    if type(proof) is not dict:
        return {**base, "status": "HOLD", "reason": "AUTHENTICATED_BASIS_PROOF_REQUIRED"}
    if not callable(verifier):
        return {**base, "status": "HOLD", "reason": "LEGITIMATE_BASIS_VERIFIER_UNAVAILABLE"}
    try:
        review = verifier(proof)
    except Exception as exc:
        return {**base, "status": "HOLD", "reason": f"BASIS_VERIFIER_FAILED:{type(exc).__name__}"}
    if type(review) is not dict or review.get("status") not in {
            "VERIFIED_AUTHENTICATED_BASIS", "VERIFIED_LAB_ONLY"}:
        return {**base, "status": "HOLD", "reason": "BASIS_PROOF_NOT_AUTHENTICATED",
                "verifier_status": review.get("status") if isinstance(review, dict) else None}
    if review.get("status") == "VERIFIED_AUTHENTICATED_BASIS" and (
            review.get("verifier_ref") not in _RECOGNIZED_TRANSFER_BASIS_VERIFIER_IDS
            or review.get("native_contract_verified") is not True):
        return {**base, "status": "HOLD", "reason": "LEGITIMATE_BASIS_VERIFIER_NOT_RECOGNIZED"}
    if review.get("binding") != expected_binding:
        return {**base, "status": "HOLD", "reason": "BASIS_PROOF_CONTEXT_BINDING_MISMATCH"}
    if review.get("status") == "VERIFIED_LAB_ONLY":
        if not laboratory or review.get("laboratory_only") is not True:
            return {**base, "status": "HOLD", "reason": "LAB_BASIS_NOT_ADMISSIBLE_IN_PRODUCTION"}
        status = "VERIFIED_LAB_ONLY_NON_AUTHORIZING"
    else:
        if laboratory:
            status = "VERIFIED_AUTHENTICATED_BASIS_CANDIDATE_NON_AUTHORIZING"
        else:
            status = "VERIFIED_AUTHENTICATED_BASIS_CANDIDATE_NON_AUTHORIZING"
    receipt = {"status": review.get("status"), "binding": review.get("binding"),
               "verifier_ref": review.get("verifier_ref"),
               "proof_ref": review.get("proof_ref")}
    receipt_sha = hashlib.sha256(json.dumps(receipt, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False).encode("utf-8")).hexdigest()
    return {**base, "status": status, "proof_ref": review.get("proof_ref"),
            "verifier_ref": review.get("verifier_ref"), "receipt_sha256": receipt_sha,
            "basis_authenticated": True, "basis_content_interpreted": False}


def evaluate_c655_linked_information_flow(*, source_authority_request: dict[str, Any],
                                          destination_authority_request: dict[str, Any],
                                          information_class: str, purpose_ref: str,
                                          source_obligations: str,
                                          destination_entitlement_ref: str,
                                          consent_or_basis_ref: str | None,
                                          provenance_ref: str,
                                          mode: str = "production",
                                          source_c875_request: dict[str, Any] | None = None,
                                          destination_c875_request: dict[str, Any] | None = None,
                                          transfer_basis_proof: dict[str, Any] | None = None,
                                          transfer_basis_verifier: Any = None) -> dict[str, Any]:
    """Resolve both jurisdiction endpoints before preparing a flow candidate.

    C655/C875 candidate receipts are re-read by the native resolver. This
    function never transfers data or infers issuer recognition. Laboratory
    mode demonstrates only that both scoped candidate mandates and the flow
    fields agree; production remains HOLD until recognized authority/policy
    inputs are supplied by their native consumers.
    """
    from scripts.obsidia_constitutional_jurisdiction_v1 import evaluate_information_flow

    base = {"schema": "OBSIDIA_C655_LINKED_INFORMATION_FLOW_CANDIDATE_V1",
            "candidate_only": True, "execution_authorized": False,
            "data_transferred": False, "persistent_learning_permitted": False,
            "rights_union_performed": False, "cognitive_patrimony_merged": False,
            "authority_resolution_level": "C655_CANDIDATE_ONLY",
            "c675_anchored": False, "c875_consumed": False,
            "consent_or_basis_authenticated": False,
            "source_obligations_independently_verified": False,
            "required_before_transmission": ["recognized_C655_origin_receipt",
                "recognized_C675_anchor", "recognized_C875_resolution",
                "authenticated_consent_or_other_applicable_basis",
                "verified_source_obligations", "recognized_flow_policy"],
            "decision_authority": "KX108_ONLY"}
    if mode not in {"production", "laboratory"}:
        return {**base, "status": "HOLD", "reason": "FLOW_MODE_INVALID"}
    if (type(source_authority_request) is not dict
            or type(destination_authority_request) is not dict
            or any(not isinstance(v, str) or not v.strip() for v in
                   (information_class, purpose_ref, destination_entitlement_ref,
                    provenance_ref))
            or source_obligations not in {"SATISFIED", "UNSATISFIED"}
            or not isinstance(consent_or_basis_ref, str) or not consent_or_basis_ref.strip()):
        return {**base, "status": "HOLD", "reason": "FLOW_EVIDENCE_OR_ENDPOINTS_INCOMPLETE"}
    required = {"db_path", "mandate_id", "identity", "function", "jurisdiction", "operation"}
    if (set(source_authority_request) != required
            or set(destination_authority_request) != required
            or any(not isinstance(v, str) or not v.strip()
                   for request in (source_authority_request, destination_authority_request)
                   for v in request.values())):
        return {**base, "status": "HOLD", "reason": "FLOW_C655_REQUEST_SCHEMA_INVALID"}
    source = resolve_c655_candidate_hat(**source_authority_request)
    destination = resolve_c655_candidate_hat(**destination_authority_request)
    if source.get("status") != "CANDIDATE_CASQUETTE_BOUND_NOT_ACTIVE":
        return {**base, "status": "HOLD", "reason": "SOURCE_JURISDICTION_AUTHORITY_UNRESOLVED",
                "source_resolution": source}
    if destination.get("status") != "CANDIDATE_CASQUETTE_BOUND_NOT_ACTIVE":
        return {**base, "status": "HOLD", "reason": "DESTINATION_JURISDICTION_AUTHORITY_UNRESOLVED",
                "source_resolution": source, "destination_resolution": destination}
    if source.get("jurisdiction_ref") == destination.get("jurisdiction_ref"):
        return {**base, "status": "HOLD", "reason": "CROSS_JURISDICTION_FLOW_REQUIRED_FOR_THIS_CONTRACT"}
    if destination_entitlement_ref not in destination.get("rights", []):
        return {**base, "status": "HOLD", "reason": "DESTINATION_ENTITLEMENT_NOT_IN_RESOLVED_MANDATE",
                "source_resolution": source, "destination_resolution": destination}
    c875_resolutions = None
    if source_c875_request is None or destination_c875_request is None:
        if mode == "production":
            return {**base, "status": "HOLD",
                    "reason": "C875_SOURCE_AND_DESTINATION_RESOLUTION_REQUIRED",
                    "source_resolution": source, "destination_resolution": destination}
    else:
        required_c875 = {"mandate_records", "c675_request", "c675_anchor_verification",
            "g4q_evidence", "genesis_transition", "origin_authority", "identity",
            "function", "jurisdiction", "operation"}
        if any(type(request) is not dict or required_c875 - set(request)
               or set(request) - (required_c875 | {"now", "c655_registration_receipt_review"})
               for request in (source_c875_request, destination_c875_request)):
            return {**base, "status": "HOLD", "reason": "FLOW_C875_REQUEST_SCHEMA_INVALID",
                    "source_resolution": source, "destination_resolution": destination}
        c875_resolutions = [resolve_c875_mandate_chain(**source_c875_request),
                            resolve_c875_mandate_chain(**destination_c875_request)]
        if any(row.get("status") != "CANDIDATE_CHAIN_RESOLVED_NOT_ACTIVE"
               for row in c875_resolutions):
            return {**base, "status": "HOLD", "reason": "FLOW_C875_CHAIN_NOT_RESOLVED",
                    "source_resolution": source, "destination_resolution": destination,
                    "c875_resolutions": c875_resolutions}
    flow = evaluate_information_flow(
        source_jurisdiction=source["jurisdiction_ref"],
        destination_jurisdiction=destination["jurisdiction_ref"],
        information_class=information_class, purpose_ref=purpose_ref,
        flow_grant="GRANTED", source_obligations=source_obligations,
        destination_entitlement=destination_entitlement_ref,
        source_specific_details_present=information_class != "GENERAL_ABSTRACTION",
        anonymized=False,
    )
    if flow.get("status") != "CANDIDATE_FLOW_WITHIN_SCOPE":
        return {**base, "status": "HOLD", "reason": flow.get("reason", "FLOW_SCOPE_HOLD"),
                "source_resolution": source, "destination_resolution": destination,
                "flow_contract": flow}
    body = {"source_mandate_ref": source["mandate_ref"],
            "source_mandate_sha256": source["mandate_sha256"],
            "source_lifecycle_head_sha256": source["lifecycle_head_sha256"],
            "source_identity_ref": source["identity_ref"],
            "source_function_ref": source["function_ref"],
            "source_jurisdiction_ref": source["jurisdiction_ref"],
            "source_operation_ref": source["operation_ref"],
            "destination_mandate_ref": destination["mandate_ref"],
            "destination_mandate_sha256": destination["mandate_sha256"],
            "destination_lifecycle_head_sha256": destination["lifecycle_head_sha256"],
            "destination_identity_ref": destination["identity_ref"],
            "destination_function_ref": destination["function_ref"],
            "destination_jurisdiction_ref": destination["jurisdiction_ref"],
            "destination_operation_ref": destination["operation_ref"],
            "information_class": information_class, "purpose_ref": purpose_ref,
            "destination_entitlement_ref": destination_entitlement_ref,
            "consent_or_basis_ref": consent_or_basis_ref, "provenance_ref": provenance_ref,
            "source_obligations": source_obligations}
    basis_review = None
    if transfer_basis_proof is not None or transfer_basis_verifier is not None:
        basis_review = verify_authenticated_transfer_basis(proof=transfer_basis_proof,
            expected_binding=body, verifier=transfer_basis_verifier,
            laboratory=mode == "laboratory")
        if basis_review.get("status") == "HOLD":
            return {**base, "status": "HOLD", "reason": basis_review.get("reason"),
                    "source_resolution": source, "destination_resolution": destination,
                    "c875_resolutions": c875_resolutions, "flow_contract": flow,
                    "flow_binding": body, "transfer_basis_review": basis_review}
    return {**base,
        "status": "LAB_C655_FLOW_SHAPE_MATCH_NOT_TRANSMITTED" if mode == "laboratory" else "HOLD",
        "reason": ("LAB_ONLY_C655_CANDIDATE_ENDPOINTS_NOT_RECOGNIZED" if mode == "laboratory"
                   else "RECOGNIZED_SOURCE_AND_DESTINATION_AUTHORITIES_REQUIRED"),
        "source_resolution": source, "destination_resolution": destination,
        "c875_resolutions": c875_resolutions,
        "flow_contract": flow, "flow_binding": body,
        "flow_binding_sha256": _sha256(body),
        "transfer_basis_review": basis_review,
        "consent_or_basis_authenticated": bool(basis_review and basis_review.get("basis_authenticated")),
        "external_policy_recognized": False, "recognized_authority": False,
        "authorization_admissible": False}


def prepare_constitutional_context_handoff(*, context_input: dict[str, Any] | None,
                                           required_scope: str,
                                           c655_hat_context: dict[str, Any] | None) -> dict[str, Any]:
    """Bind a minimal constitutional context to exactly one candidate hat.

    This object is safe to pass between existing organs as a non-authorizing
    reference envelope. Consumers must still resolve C655/C675/C875 themselves.
    """
    from scripts.obsidia_constitutional_jurisdiction_v1 import (
        evaluate_contextual_scope, prepare_constitutional_context,
    )
    context = prepare_constitutional_context(context_input, required_scope=required_scope)
    if context.get("status") == "HOLD":
        return {"schema": "OBSIDIA_CONSTITUTIONAL_CONTEXT_HANDOFF_CANDIDATE_V1",
                "status": "HOLD", "reason": context.get("reason"),
                "context": context, "execution_authorized": False}
    if (type(c655_hat_context) is not dict
            or c655_hat_context.get("schema") != "OBSIDIA_C655_CASQUETTE_CONTEXT_CANDIDATE_V1"
            or c655_hat_context.get("status") != "CANDIDATE_CASQUETTE_BOUND_NOT_ACTIVE"):
        return {"schema": "OBSIDIA_CONSTITUTIONAL_CONTEXT_HANDOFF_CANDIDATE_V1",
                "status": "HOLD", "reason": "C655_CANDIDATE_CASQUETTE_NOT_RESOLVED",
                "context": context, "c655_hat_context": c655_hat_context,
                "execution_authorized": False, "candidate_only": True,
                "decision_authority": "KX108_ONLY"}
    bindings = {
        "identity_ref": context.get("declared_identity_ref"),
        "function_ref": context.get("function_ref"),
        "jurisdiction_ref": context.get("jurisdiction_ref"),
    }
    if any(c655_hat_context.get(k) != v for k, v in bindings.items()):
        return {"schema": "OBSIDIA_CONSTITUTIONAL_CONTEXT_HANDOFF_CANDIDATE_V1",
                "status": "HOLD", "reason": "CONSTITUTIONAL_CONTEXT_C655_SCOPE_MISMATCH",
                "context": context, "c655_hat_context": c655_hat_context,
                "execution_authorized": False, "candidate_only": True,
                "decision_authority": "KX108_ONLY"}
    if context.get("requested_action_ref") != c655_hat_context.get("operation_ref"):
        return {"schema": "OBSIDIA_CONSTITUTIONAL_CONTEXT_HANDOFF_CANDIDATE_V1",
                "status": "HOLD", "reason": "CONSTITUTIONAL_CONTEXT_C655_OPERATION_MISMATCH",
                "context": context, "c655_hat_context": c655_hat_context,
                "execution_authorized": False, "candidate_only": True,
                "decision_authority": "KX108_ONLY"}
    scope = evaluate_contextual_scope(context, required_scope=required_scope,
        requires_jurisdiction=False, requires_verified_identity=False,
        requires_active_mandate=False)
    body = {"schema": "OBSIDIA_CONSTITUTIONAL_CONTEXT_HANDOFF_CANDIDATE_V1",
        "status": "CANDIDATE_CONTEXT_BOUND_NOT_AUTHORITY_RECOGNIZED",
        "context_ref": context.get("provenance_ref"), "actor_ref": context.get("actor_ref"),
        "identity_ref": bindings["identity_ref"], "function_ref": bindings["function_ref"],
        "jurisdiction_ref": bindings["jurisdiction_ref"],
        "operation_ref": c655_hat_context.get("operation_ref"),
        "requested_action_ref": context.get("requested_action_ref"),
        "information_class": context.get("information_class"),
        "purpose_ref": context.get("purpose_ref"),
        "obligation_refs": list(context.get("obligation_refs", [])),
        "limit_refs": list(context.get("limit_refs", [])),
        "mandate_ref": c655_hat_context["mandate_ref"],
        "mandate_sha256": c655_hat_context["mandate_sha256"],
        "lifecycle_head_sha256": c655_hat_context["lifecycle_head_sha256"],
        "authority_family": c655_hat_context["authority_family"],
        "principal_kind": c655_hat_context["principal_kind"],
        "rights": list(c655_hat_context["rights"]),
        "duties": list(c655_hat_context["duties"]),
        "limits": list(c655_hat_context["limits"]),
        "qualification_required": c655_hat_context.get("qualification_required", False),
        "qualification_state": c655_hat_context.get("qualification_state", "UNQUALIFIED"),
        "qualification_record_sha256": c655_hat_context.get("qualification_record_sha256"),
        "qualification_rights": list(c655_hat_context.get("qualification_rights", [])),
        "qualification_operation_refs": list(c655_hat_context.get("qualification_operation_refs", [])),
        "qualification_expires_utc": c655_hat_context.get("qualification_expires_utc"),
        "qualification_evidence_refs": list(c655_hat_context.get("qualification_evidence_refs", [])),
        "qualification_missing_evidence": list(c655_hat_context.get("qualification_missing_evidence", [])),
        "qualification_policy_ref": c655_hat_context.get("qualification_policy_ref"),
        "qualification_anti_rollback": c655_hat_context.get("qualification_anti_rollback", "NOT_APPLICABLE"),
        "scope_resolution": scope,
        "c655_registered": False, "c675_anchored": False, "c875_consumed": False,
        "recognized_authority": False, "rights_union_performed": False,
        "cognitive_patrimony_merged": False, "cross_jurisdiction_flow_permitted": False,
        "execution_authorized": False, "candidate_only": True,
        "decision_authority": "KX108_ONLY"}
    body["context_handoff_sha256"] = _sha256(body)
    return body


def verify_constitutional_context_handoff(*, db_path: str,
                                          handoff: dict[str, Any],
                                          context_input: dict[str, Any],
                                          required_scope: str) -> dict[str, Any]:
    """Re-read C655 and reconstruct a handoff before a native consumer uses it."""
    if (type(handoff) is not dict
            or handoff.get("schema") != "OBSIDIA_CONSTITUTIONAL_CONTEXT_HANDOFF_CANDIDATE_V1"
            or handoff.get("status") != "CANDIDATE_CONTEXT_BOUND_NOT_AUTHORITY_RECOGNIZED"):
        return {"status": "HOLD", "reason": "CONSTITUTIONAL_CONTEXT_HANDOFF_INVALID",
                "execution_authorized": False, "candidate_only": True}
    current_hat = resolve_c655_candidate_hat(
        db_path=db_path, mandate_id=str(handoff.get("mandate_ref") or ""),
        identity=str(handoff.get("identity_ref") or ""),
        function=str(handoff.get("function_ref") or ""),
        jurisdiction=str(handoff.get("jurisdiction_ref") or ""),
        operation=str(handoff.get("operation_ref") or ""))
    current = prepare_constitutional_context_handoff(
        context_input=context_input, required_scope=required_scope,
        c655_hat_context=current_hat)
    if (current.get("status") != "CANDIDATE_CONTEXT_BOUND_NOT_AUTHORITY_RECOGNIZED"
            or current.get("context_handoff_sha256") != handoff.get("context_handoff_sha256")
            or current != handoff):
        return {"status": "HOLD", "reason": "CONSTITUTIONAL_CONTEXT_HANDOFF_STALE_OR_DIVERGENT",
                "current_context_handoff": current, "execution_authorized": False,
                "candidate_only": True, "decision_authority": "KX108_ONLY"}
    return {"status": "CANDIDATE_CONTEXT_HANDOFF_REVERIFIED_NOT_AUTHORIZING",
            "context_handoff_sha256": current["context_handoff_sha256"],
            "c655_state_reloaded": True, "c675_anchored": False,
            "c875_consumed": False, "recognized_authority": False,
            "execution_authorized": False, "candidate_only": True,
            "decision_authority": "KX108_ONLY"}


def resolve_c875_mandate_chain(*, mandate_records: list[dict[str, Any]],
                               c675_request: dict[str, Any] | None,
                               c675_anchor_verification: dict[str, Any] | None,
                               c675_receipt: dict[str, Any] | None = None,
                               g4q_evidence: dict[str, Any] | None,
                               genesis_transition: dict[str, Any] | None,
                               origin_authority: dict[str, Any] | None,
                               identity: str, function: str, jurisdiction: str,
                               operation: str, now=None,
                               c655_registration_receipt_review: dict[str, Any] | None = None,
                               organization_relation_evidence_reviews: dict[str, dict[str, Any]] | None = None,
                               c132_external_checkpoint_evidence: dict[str, Any] | None = None,
                               require_c132_external_checkpoint: bool = False) -> dict[str, Any]:
    """Resolve candidate mandates only when every evidence link is explicit.

    C875 peer trust is not consulted as a substitute for this authority chain.
    Even a complete candidate chain remains non-active until the native
    registrar receipt and governing decision are recognized.
    """
    from scripts.obsidia_p1_authority_registry_extension_v1 import (
        canonical, sha256, verify_c675_registry_merkle_seal,
        review_mandate_organization_relationship,
    )
    from scripts.obsidia_founder_genesis_candidate_v1 import review_mandate_temporal_scope
    blockers: list[str] = []
    c132_checkpoint_review = None
    review_time = now or datetime.now(timezone.utc)
    review_time_valid = (isinstance(review_time, datetime) and review_time.tzinfo is not None
                         and review_time.utcoffset() is not None)
    if not review_time_valid:
        blockers.append("C875_REVIEW_TIMEZONE_REQUIRED")
        review_clock = datetime(1970, 1, 1, tzinfo=timezone.utc)
    else:
        review_clock = review_time.astimezone(timezone.utc)
    if not isinstance(mandate_records, list) or not mandate_records:
        return {"schema": "OBSIDIA_C875_MANDATE_RESOLUTION_V1", "status": "HOLD",
                "blockers": ["C655_MANDATE_RECORDS_MISSING"],
                "authority_granted": False, "execution_authorized": False, "authorizing": False}
    by_id: dict[str, dict[str, Any]] = {}
    record_by_id: dict[str, dict[str, Any]] = {}
    extension_hashes: set[str] = set()
    extension_versions: set[int] = set()
    for record in mandate_records:
        if not isinstance(record, dict) or record.get("status") != "CANDIDATE_STORED_UNANCHORED":
            blockers.append("C655_RECORD_NOT_INTEGRITY_VERIFIED_CANDIDATE")
            continue
        mandate = record.get("mandate")
        if not isinstance(mandate, dict) or sha256(canonical(mandate)) != record.get("mandate_sha256"):
            blockers.append("C655_MANDATE_CONTENT_HASH_MISMATCH")
            continue
        if record.get("mandate_validation", {}).get("valid") is not True:
            blockers.append("C655_MANDATE_CONTRACT_INVALID")
        for field in ("responsibilities", "delegable_rights"):
            value = mandate.get(field, []) if isinstance(mandate, dict) else None
            if (type(value) is not list
                    or any(type(item) is not str or not item.strip() for item in value)):
                blockers.append(f"C655_MANDATE_{field.upper()}_INVALID")
        lifecycle = record.get("lifecycle")
        if (not isinstance(lifecycle, dict)
                or lifecycle.get("lifecycle_chain_valid") is not True):
            blockers.append("C655_MANDATE_LIFECYCLE_CHAIN_UNVERIFIED")
        mandate_id = mandate.get("mandate_id")
        if not isinstance(mandate_id, str) or mandate_id in by_id:
            blockers.append("C655_MANDATE_ID_MISSING_OR_DUPLICATED")
            continue
        by_id[mandate_id] = mandate
        record_by_id[mandate_id] = record
        ext_hash = record.get("extension_state_sha256")
        if not isinstance(ext_hash, str):
            blockers.append("C655_EXTENSION_STATE_HASH_MISSING")
        else:
            extension_hashes.add(ext_hash)
        version = record.get("extension_version")
        if type(version) is int and version >= 0:
            extension_versions.add(version)
        elif version is not None:
            blockers.append("C655_EXTENSION_VERSION_INVALID")
        status = record.get("effective_status", mandate.get("revocation_status", record.get("revocation_status")))
        lifecycle_blocker = {"REVOKED": "C655_MANDATE_REVOKED",
            "SUSPENDED": "C655_MANDATE_SUSPENDED", "EXPIRED": "C655_MANDATE_EXPIRED",
            "HOLD_INVALID_EXPIRY": "C655_MANDATE_EXPIRY_INVALID"}.get(status)
        if lifecycle_blocker:
            blockers.append(lifecycle_blocker)
        if mandate.get("revoked") is True or record.get("revoked") is True:
            blockers.append("C655_MANDATE_REVOKED")
        if mandate.get("status") in {"ACTIVE", "CANDIDATE"} and (not isinstance(status, str)
                or status not in {"ACTIVE", "NOT_REVOKED", "CANDIDATE"}):
            blockers.append("C655_ACTIVE_MANDATE_REVOCATION_STATUS_UNVERIFIED")
        temporal_review = review_mandate_temporal_scope(mandate, now=review_clock)
        for temporal_blocker in temporal_review.get("blockers", []):
            if temporal_blocker == "MANDATE_EXPIRED":
                blockers.append("C655_MANDATE_EXPIRED")
            elif temporal_blocker == "MANDATE_NOT_YET_VALID":
                blockers.append("C655_MANDATE_NOT_YET_VALID")
            else:
                blockers.append("C655_MANDATE_VALIDITY_WINDOW_INVALID")
    if len(extension_hashes) != 1:
        blockers.append("C655_MANDATE_RECORDS_NOT_FROM_ONE_EXTENSION_SNAPSHOT")
    if len(extension_versions) > 1:
        blockers.append("C655_MANDATE_RECORDS_FROM_DIFFERENT_EXTENSION_VERSIONS")
    if not isinstance(c655_registration_receipt_review, dict):
        blockers.append("C655_SOVEREIGN_REGISTRATION_RECEIPT_REQUIRED")
    elif (c655_registration_receipt_review.get("status") != "VERIFIED_RECOGNIZED_NON_AUTHORIZING"
            or c655_registration_receipt_review.get("authorizing") is not False):
        blockers.append("C655_REGISTRATION_RECEIPT_NOT_VERIFIED_BY_RECOGNIZED_POLICY")
    if c132_external_checkpoint_evidence is not None:
        expected_evidence_fields = {"request", "local_checkpoint", "receipt", "witness_public_key_path"}
        if (type(c132_external_checkpoint_evidence) is not dict
                or set(c132_external_checkpoint_evidence) not in (
                    expected_evidence_fields, expected_evidence_fields | {"previous_receipt"})):
            c132_checkpoint_review = {"status": "HOLD_C132_EXTERNAL_EVIDENCE_SCHEMA_INVALID",
                "c675_binding_verified": False, "witness_recognized": False,
                "anti_rollback_proven": False, "authorizing": False}
        elif not isinstance(c675_receipt, dict) or not isinstance(c675_request, dict):
            c132_checkpoint_review = {"status": "HOLD_C132_C675_ANCHOR_INPUT_MISSING",
                "c675_binding_verified": False, "witness_recognized": False,
                "anti_rollback_proven": False, "authorizing": False}
        else:
            try:
                from scripts.obsidia_sigma_rule_measurements_v1 import verify_c132_external_checkpoint_for_c675
                c132_checkpoint_review = verify_c132_external_checkpoint_for_c675(
                    local_checkpoint=c132_external_checkpoint_evidence["local_checkpoint"],
                    external_request=c132_external_checkpoint_evidence["request"],
                    receipt=c132_external_checkpoint_evidence["receipt"],
                    witness_public_key_path=c132_external_checkpoint_evidence["witness_public_key_path"],
                    c675_request=c675_request, c675_receipt=c675_receipt,
                    previous_receipt=c132_external_checkpoint_evidence.get("previous_receipt"),
                    now=review_clock)
            except Exception as exc:
                c132_checkpoint_review = {"status": "HOLD_C132_EXTERNAL_CHECKPOINT_REVIEW_ERROR",
                    "reason": type(exc).__name__, "c675_binding_verified": False,
                    "witness_recognized": False, "anti_rollback_proven": False,
                    "authorizing": False}
    if require_c132_external_checkpoint:
        if not isinstance(c132_checkpoint_review, dict):
            blockers.append("C132_EXTERNAL_CURRENT_STATE_CHECKPOINT_REQUIRED")
        elif c132_checkpoint_review.get("status") not in {
                "C132_C675_CHECKPOINT_CRYPTOGRAPHICALLY_BOUND_RECOGNIZED_WITNESS",
                "C132_C675_CHECKPOINT_HARDWARE_MONOTONICITY_ATTESTED"}:
            blockers.append("C132_EXTERNAL_WITNESS_NOT_RECOGNIZED_OR_ANTI_ROLLBACK_UNPROVEN")
    if not isinstance(c675_request, dict):
        blockers.append("C675_EXTENSION_ANCHOR_REQUEST_MISSING")
    else:
        c675_merkle_review = None
        if c675_request.get("schema") == "OBSIDIA_C675_AUTHORITY_EXTENSION_ANCHOR_REQUEST_CANDIDATE_V1":
            c675_merkle_review = verify_c675_registry_merkle_seal(c675_request)
            if c675_merkle_review.get("status") != "LOCAL_INTEGRITY_VERIFIED":
                blockers.append("C675_MERKLE_SEAL_INVALID_OR_DIVERGENT")
        payload = c675_request.get("candidate_anchor_payload")
        binding = payload.get("authority_extension") if isinstance(payload, dict) else None
        hashes = binding.get("mandate_sha256_by_id") if isinstance(binding, dict) else None
        record_hashes = {mid: record.get("mandate_sha256") for mid, record in record_by_id.items()}
        if (not isinstance(binding, dict) or len(extension_hashes) != 1
                or binding.get("state_sha256") not in extension_hashes
                or not isinstance(hashes, dict)
                or binding.get("candidate_count") != len(record_hashes)
                or hashes != record_hashes):
            blockers.append("C675_REQUEST_DOES_NOT_BIND_THE_C655_EXTENSION_AND_MANDATES")
        else:
            if isinstance(c655_registration_receipt_review, dict):
                base_snapshot = c675_request.get("native_c675_base_snapshot")
                if (not isinstance(base_snapshot, dict)
                        or c655_registration_receipt_review.get("registry_id") != base_snapshot.get("registry_id")
                        or c655_registration_receipt_review.get("registry_version") != base_snapshot.get("registry_version")
                        or c655_registration_receipt_review.get("state_sha256") != base_snapshot.get("state_sha256")):
                    blockers.append("C655_REGISTRATION_RECEIPT_NOT_CURRENT_IN_C675_SNAPSHOT")
            expected_statuses = {mid: record.get("effective_status", "CANDIDATE")
                                 for mid, record in record_by_id.items()}
            expected_rights = {mid: record.get("effective_rights", [])
                               for mid, record in record_by_id.items()}
            if binding.get("effective_status_by_mandate_id") != expected_statuses:
                blockers.append("C675_REQUEST_DOES_NOT_BIND_C655_MANDATE_LIFECYCLE_STATES")
            if binding.get("effective_rights_by_mandate_id") != expected_rights:
                blockers.append("C675_REQUEST_DOES_NOT_BIND_C655_EFFECTIVE_RIGHTS")
            expected_qualification_states = {mid: record.get("qualification_state", "UNQUALIFIED")
                for mid, record in record_by_id.items()}
            expected_qualification_hashes = {mid: record.get("qualification_record_sha256")
                for mid, record in record_by_id.items()}
            expected_qualification_rights = {mid: record.get("effective_qualification_rights", [])
                for mid, record in record_by_id.items()}
            expected_qualification_operations = {mid: record.get("qualification_operation_refs", [])
                for mid, record in record_by_id.items()}
            if binding.get("qualification_state_by_mandate_id") != expected_qualification_states:
                blockers.append("C675_REQUEST_DOES_NOT_BIND_QUALIFICATION_STATES")
            if binding.get("qualification_record_sha256_by_mandate_id") != expected_qualification_hashes:
                blockers.append("C675_REQUEST_DOES_NOT_BIND_QUALIFICATION_RECORDS")
            if binding.get("effective_qualification_rights_by_mandate_id") != expected_qualification_rights:
                blockers.append("C675_REQUEST_DOES_NOT_BIND_QUALIFICATION_RIGHTS")
            if binding.get("qualification_operation_refs_by_mandate_id") != expected_qualification_operations:
                blockers.append("C675_REQUEST_DOES_NOT_BIND_QUALIFICATION_OPERATIONS")
            lifecycle_counts = {record.get("lifecycle_event_count") for record in record_by_id.values()}
            lifecycle_heads = {record.get("lifecycle_head_sha256") for record in record_by_id.values()}
            if len(lifecycle_counts) != 1 or len(lifecycle_heads) != 1:
                blockers.append("C655_RECORDS_DO_NOT_SHARE_ONE_LIFECYCLE_SNAPSHOT")
            elif (binding.get("lifecycle_event_count") != next(iter(lifecycle_counts))
                    or binding.get("lifecycle_head_sha256") != next(iter(lifecycle_heads))):
                blockers.append("C675_REQUEST_DOES_NOT_BIND_C655_LIFECYCLE_EVENT_HEAD")
        if not isinstance(c675_anchor_verification, dict):
            blockers.append("C675_SIGNED_ANCHOR_NOT_VERIFIED")
        elif (c675_anchor_verification.get("cryptographic_signature_valid") is not True
              or c675_anchor_verification.get("candidate_request_sha256") != c675_request.get("request_sha256")):
            blockers.append("C675_ANCHOR_SIGNATURE_OR_REQUEST_BINDING_INVALID")
        elif c675_anchor_verification.get("native_chain_verified") is not True:
            blockers.append("C675_NATIVE_CHAIN_C655_HISTORY_OR_CURRENT_EXTENSION_UNVERIFIED")
        elif c675_anchor_verification.get("signer_policy_recognized") is not True:
            blockers.append("C675_ANCHOR_SIGNER_NOT_POLICY_RECOGNIZED")
        if isinstance(c675_anchor_verification, dict) and c675_anchor_verification.get("fresh_at_review") is not True:
            blockers.append("C675_ANCHOR_STALE_OR_TIME_INVALID")
    if not (isinstance(g4q_evidence, dict)
            and g4q_evidence.get("issuer_policy_recognized") is True
            and g4q_evidence.get("identity_key_bound") is True
            and g4q_evidence.get("revocation_current") is True):
        blockers.append("G4Q_IDENTITY_BINDING_ISSUER_OR_REVOCATION_NOT_RECOGNIZED")
    declaration_ref = genesis_transition.get("declaration_ref") if isinstance(genesis_transition, dict) else None
    if not (isinstance(declaration_ref, dict)
            and declaration_ref.get("constituent_signature_verification", {}).get("cryptographic_signature_valid") is True):
        blockers.append("GENESIS_CONSTITUENT_EVIDENCE_NOT_VERIFIED")
    if not (isinstance(origin_authority, dict)
            and origin_authority.get("status") == "RECOGNIZED_CONSTITUENT_AUTHORITY"
            and origin_authority.get("verified") is True):
        blockers.append("ORIGIN_AUTHORITY_NOT_RECOGNIZED")

    leaves = [m for m in by_id.values() if m.get("holder") == identity
              and m.get("function") == function and m.get("jurisdiction") == jurisdiction]
    leaf = leaves[0] if len(leaves) == 1 else None
    organization_relation_review = None
    if not leaves:
        blockers.append("REQUESTED_MANDATE_NOT_FOUND_IN_C655_CANDIDATES")
    elif len(leaves) > 1:
        blockers.append("REQUESTED_MANDATE_AMBIGUOUS_FOR_IDENTITY_FUNCTION_JURISDICTION")
    else:
        leaf_record = record_by_id.get(leaf.get("mandate_id"), {})
        if isinstance(leaf.get("organization_binding"), dict):
            organization_relation_review = review_mandate_organization_relationship(
                leaf, lifecycle=leaf_record.get("lifecycle") or {},
                current_evidence_reviews=organization_relation_evidence_reviews,
                now=review_clock)
            if organization_relation_review.get("verified") is not True:
                blockers.append("C875_ORGANIZATION_RELATION_NOT_CURRENTLY_VERIFIED")
        if (isinstance(c655_registration_receipt_review, dict)
                and c655_registration_receipt_review.get("mandate_sha256") != leaf_record.get("mandate_sha256")):
            blockers.append("C655_REGISTRATION_RECEIPT_DOES_NOT_BIND_RESOLVED_MANDATE")
        leaf_rights = leaf_record.get("effective_rights", leaf.get("rights", []))
        if operation not in leaf_rights: blockers.append("OPERATION_OUTSIDE_MANDATE_RIGHTS")
        leaf_qualification_required = bool(leaf.get("qualification_required") is True
            or leaf.get("qualification_policy_ref"))
        qualification_record = leaf_record.get("qualification_record")
        qualification_state = leaf_record.get("qualification_state", "UNQUALIFIED")
        if leaf_qualification_required and not isinstance(qualification_record, dict):
            blockers.append("C655_REQUIRED_CONTEXTUAL_QUALIFICATION_MISSING")
        if isinstance(qualification_record, dict):
            qualification_review = (leaf_record.get("lifecycle", {}).get("qualification_review")
                if isinstance(leaf_record.get("lifecycle"), dict) else None)
            request_operation = qualification_record.get("requested_operation_ref")
            request_rights = qualification_record.get("requested_rights", [])
            if qualification_state in {"EXPIRED", "SUSPENDED", "REVOKED", "UNQUALIFIED"}:
                blockers.append(f"C655_QUALIFICATION_{qualification_state}")
            if operation not in leaf_record.get("qualification_operation_refs", []):
                blockers.append("OPERATION_OUTSIDE_CONTEXTUAL_QUALIFICATION")
            if operation != request_operation:
                blockers.append("C655_QUALIFICATION_OPERATION_CONTEXT_MISMATCH")
            if not set(request_rights).issubset(set(leaf_record.get("effective_qualification_rights", []))):
                blockers.append("C655_QUALIFICATION_RIGHTS_NOT_EFFECTIVE")
            if (not isinstance(qualification_review, dict)
                    or qualification_review.get("authorizing") is not False
                    or qualification_review.get("effective") is not False):
                blockers.append("C655_QUALIFICATION_EVENT_PROVENANCE_UNVERIFIED")
        leaf_state = leaf_record.get("effective_status", leaf.get("status"))
        if leaf_state != "CANDIDATE":
            blockers.append("C655_MANDATE_LIFECYCLE_STATE_NOT_CURRENTLY_CANDIDATE")
        if leaf.get("status") not in {"ACTIVE", "CANDIDATE"}:
            blockers.append("CANDIDATE_MANDATE_NOT_SOVEREIGNLY_ACTIVE")
        parent_ref = leaf.get("parent_mandate_ref")
        seen: set[str] = set()
        current = leaf
        while parent_ref:
            if parent_ref in seen:
                blockers.append("MANDATE_DELEGATION_CYCLE")
                break
            seen.add(parent_ref)
            parent = by_id.get(parent_ref)
            if parent is None:
                blockers.append("MANDATE_DELEGATION_PARENT_MISSING")
                break
            parent_record = record_by_id.get(parent_ref, {})
            parent_state = parent_record.get("effective_status", parent.get("status"))
            if parent_state != "CANDIDATE": blockers.append("MANDATE_DELEGATION_PARENT_NOT_CURRENT_CANDIDATE")
            if parent.get("status") != "ACTIVE": blockers.append("MANDATE_DELEGATION_PARENT_NOT_ACTIVE")
            if isinstance(parent.get("organization_binding"), dict):
                parent_relation_review = review_mandate_organization_relationship(
                    parent, lifecycle=parent_record.get("lifecycle") or {},
                    current_evidence_reviews=organization_relation_evidence_reviews,
                    now=review_clock)
                if parent_relation_review.get("verified") is not True:
                    blockers.append("C875_PARENT_ORGANIZATION_RELATION_NOT_CURRENTLY_VERIFIED")
            current_record = record_by_id.get(current.get("mandate_id"), {})
            current_rights = current_record.get("effective_rights", current.get("rights", []))
            parent_rights = parent_record.get("effective_rights", parent.get("rights", []))
            bound_review = review_mandate_temporal_scope(current, parent=parent, now=review_clock)
            bound_blockers = set(bound_review.get("blockers", []))
            if ("CHILD_MANDATE_RIGHTS_EXCEED_PARENT_DELEGABLE_RIGHTS" in bound_blockers
                    or not set(current.get("rights", [])).issubset(set(parent.get("delegable_rights", [])))):
                blockers.append("MANDATE_DELEGATION_EXCEEDS_PARENT")
            if ("CHILD_MANDATE_RIGHTS_EXCEED_PARENT_DELEGABLE_RIGHTS" in bound_blockers
                    or not set(current_rights).issubset(set(parent_rights))):
                blockers.append("MANDATE_DELEGATION_EXCEEDS_PARENT_EFFECTIVE_RIGHTS")
            if "CHILD_MANDATE_JURISDICTION_EXCEEDS_PARENT" in bound_blockers:
                blockers.append("MANDATE_DELEGATION_JURISDICTION_MISMATCH")
            if any(value.startswith("CHILD_MANDATE_") and value not in {
                    "CHILD_MANDATE_RIGHTS_EXCEED_PARENT_DELEGABLE_RIGHTS",
                    "CHILD_MANDATE_JURISDICTION_EXCEEDS_PARENT"} for value in bound_blockers):
                blockers.append("MANDATE_DELEGATION_PARENT_BOUND_MISMATCH")
            if "PARENT_MANDATE_EXPIRED" in bound_blockers:
                blockers.append("MANDATE_DELEGATION_PARENT_OUTSIDE_VALIDITY")
            if "PARENT_MANDATE_NOT_YET_VALID" in bound_blockers:
                blockers.append("MANDATE_DELEGATION_PARENT_OUTSIDE_VALIDITY")
            current, parent_ref = parent, parent.get("parent_mandate_ref")
    resolved_record = record_by_id.get(leaf.get("mandate_id"), {}) if leaf else {}
    resolved_constraints = ({
        "mandate_id": leaf.get("mandate_id"),
        "mandate_sha256": resolved_record.get("mandate_sha256"),
        "extension_state_sha256": next(iter(extension_hashes)) if len(extension_hashes) == 1 else None,
        "lifecycle_head_sha256": resolved_record.get("lifecycle_head_sha256"),
        "identity": leaf.get("holder"), "function": leaf.get("function"),
        "jurisdiction": leaf.get("jurisdiction"), "operation": operation,
        "effective_status": resolved_record.get("effective_status", leaf.get("status")),
        "qualification_state": resolved_record.get("qualification_state", "UNQUALIFIED"),
        "qualification_record_sha256": resolved_record.get("qualification_record_sha256"),
        "valid_from_utc": leaf.get("valid_from_utc"), "expires_utc": leaf.get("expires_utc"),
        "rights": list(resolved_record.get("effective_rights", leaf.get("rights", []))),
        "duties": list(leaf.get("duties", [])),
        "responsibilities": list(leaf.get("responsibilities", [])),
        "limits": list(leaf.get("limits", [])),
        "delegable_rights": list(leaf.get("delegable_rights", [])),
        "organization_binding": leaf.get("organization_binding"),
        "organization_relation_review_sha256": (sha256(canonical(organization_relation_review))
            if organization_relation_review is not None else None),
    } if leaf else None)
    return {"schema": "OBSIDIA_C875_MANDATE_RESOLUTION_V1",
        "status": "HOLD" if blockers else "CANDIDATE_CHAIN_RESOLVED_NOT_ACTIVE",
        "blockers": list(dict.fromkeys(blockers)), "mandate_id": leaf.get("mandate_id") if leaf else None,
        "authority_family": leaf.get("authority_family", "UNSPECIFIED_LEGACY") if leaf else None,
        "principal_kind": leaf.get("principal_kind", "UNSPECIFIED_LEGACY") if leaf else None,
        "resolved_identity": identity if leaf else None,
        "resolved_function": function if leaf else None,
        "resolved_jurisdiction": jurisdiction if leaf else None,
        "resolved_operation": operation if leaf else None,
        "resolved_rights": list(resolved_record.get("effective_rights", leaf.get("rights", []))) if leaf else [],
        "resolved_duties": list(leaf.get("duties", [])) if leaf else [],
        "resolved_responsibilities": list(leaf.get("responsibilities", [])) if leaf else [],
        "resolved_limits": list(leaf.get("limits", [])) if leaf else [],
        "resolved_delegable_rights": list(leaf.get("delegable_rights", [])) if leaf else [],
        "resolved_qualification_state": (resolved_record.get("qualification_state", "UNQUALIFIED")
                                          if leaf else "UNQUALIFIED"),
        "resolved_valid_from_utc": leaf.get("valid_from_utc") if leaf else None,
        "resolved_expires_utc": leaf.get("expires_utc") if leaf else None,
        "resolved_constraints": resolved_constraints,
        "c132_external_checkpoint_review": c132_checkpoint_review,
        "anti_rollback_proven": bool(isinstance(c132_checkpoint_review, dict)
            and c132_checkpoint_review.get("anti_rollback_proven") is True),
        "resolved_constraints_sha256": _sha256(resolved_constraints) if resolved_constraints else None,
        "organization_relation_review": organization_relation_review,
        "mandate_chain_ids": list(by_id), "c655_extension_state_sha256": next(iter(extension_hashes)) if len(extension_hashes) == 1 else None,
        "c655_extension_versions": sorted(extension_versions),
        "mandate_revocation_review": "CONTRACT_NOT_AVAILABLE_FOR_SOVEREIGN_STATUS" if any(
            m.get("status") == "ACTIVE" for m in by_id.values()) else "CANDIDATE_ONLY_NO_ACTIVE_AUTHORITY",
        "deterministic_input_sha256": sha256(canonical({
            "mandates": {mid: sha256(canonical(m)) for mid, m in sorted(by_id.items())},
            "extension_state_sha256": sorted(extension_hashes),
            "c675_request_sha256": c675_request.get("request_sha256") if isinstance(c675_request, dict) else None,
            "c675_anchor_sha256": c675_anchor_verification.get("anchor_sha256") if isinstance(c675_anchor_verification, dict) else None,
            "c655_registration_receipt_sha256": c655_registration_receipt_review.get("receipt_sha256") if isinstance(c655_registration_receipt_review, dict) else None,
            "c132_external_checkpoint_review_sha256": sha256(canonical(c132_checkpoint_review))
                if isinstance(c132_checkpoint_review, dict) else None,
            "g4q_evidence_sha256": sha256(canonical(g4q_evidence)) if isinstance(g4q_evidence, dict) else None,
            "genesis_transition_sha256": sha256(canonical(genesis_transition)) if isinstance(genesis_transition, dict) else None,
            "origin_authority_sha256": sha256(canonical(origin_authority)) if isinstance(origin_authority, dict) else None,
            "reviewed_at_utc": review_clock.isoformat(),
        })),
        "reviewed_at_utc": review_clock.isoformat(),
        "c675_request_sha256": c675_request.get("request_sha256") if isinstance(c675_request, dict) else None,
        "c675_anchor_sha256": c675_anchor_verification.get("anchor_sha256") if isinstance(c675_anchor_verification, dict) else None,
        "c675_merkle_seal_review": c675_merkle_review if isinstance(c675_request, dict) else None,
        "c655_registration_receipt_sha256": c655_registration_receipt_review.get("receipt_sha256") if isinstance(c655_registration_receipt_review, dict) else None,
        "g4q_evidence_sha256": sha256(canonical(g4q_evidence)) if isinstance(g4q_evidence, dict) else None,
        "origin_authority_sha256": sha256(canonical(origin_authority)) if isinstance(origin_authority, dict) else None,
        "c875_peer_trust_used_as_authority": False, "authority_granted": False,
        "permission_active": False, "execution_authorized": False,
        "decision_authority": "KX108_ONLY", "authorizing": False}


def resolve_c875_reciprocal_jurisdictions(*, source_request: dict[str, Any],
                                           destination_request: dict[str, Any]) -> dict[str, Any]:
    """Resolve two jurisdiction chains independently and preserve their boundary.

    This is a read-only composition of the native C875 resolver. It detects
    unresolved endpoints and accidental scope substitution, but deliberately
    does not decide which jurisdiction prevails when their policies conflict.
    No rights are unioned, delegated, or made active by this result.
    """
    base = {"schema": "OBSIDIA_C875_RECIPROCAL_JURISDICTION_REVIEW_V1",
            "candidate_only": True, "authorizing": False,
            "authority_transferred": False, "rights_union_performed": False,
            "precedence_assigned": False, "execution_authorized": False,
            "decision_authority": "KX108_ONLY"}
    required = {"mandate_records", "c675_request", "c675_anchor_verification",
        "g4q_evidence", "genesis_transition", "origin_authority", "identity",
        "function", "jurisdiction", "operation"}
    allowed = required | {"now", "c655_registration_receipt_review"}
    requests = (source_request, destination_request)
    if any(type(request) is not dict or required - set(request) or set(request) - allowed
           for request in requests):
        return {**base, "status": "HOLD", "reason": "C875_RECIPROCAL_REQUEST_SCHEMA_INVALID"}
    try:
        source = resolve_c875_mandate_chain(**source_request)
        destination = resolve_c875_mandate_chain(**destination_request)
    except (TypeError, ValueError, KeyError) as exc:
        return {**base, "status": "HOLD", "reason": "C875_RECIPROCAL_RESOLUTION_INPUT_INVALID",
                "error_type": type(exc).__name__}
    endpoints = {"source": source, "destination": destination}
    blockers: list[str] = []
    for label, request, resolution in zip(("source", "destination"), requests,
                                          (source, destination)):
        if resolution.get("schema") != "OBSIDIA_C875_MANDATE_RESOLUTION_V1":
            blockers.append(f"{label.upper()}_C875_RESOLUTION_SCHEMA_INVALID")
        elif resolution.get("status") != "CANDIDATE_CHAIN_RESOLVED_NOT_ACTIVE":
            blockers.extend(f"{label.upper()}_{item}" for item in
                            (resolution.get("blockers") or ["C875_CHAIN_UNRESOLVED"]))
        for field in ("identity", "function", "jurisdiction", "operation"):
            resolved_field = {"identity": "resolved_identity", "function": "resolved_function",
                              "jurisdiction": "resolved_jurisdiction", "operation": "resolved_operation"}[field]
            if resolution.get(resolved_field) != request.get(field):
                blockers.append(f"{label.upper()}_C875_{field.upper()}_BINDING_MISMATCH")
        if resolution.get("authority_granted") is not False or resolution.get("execution_authorized") is not False:
            blockers.append(f"{label.upper()}_C875_AUTHORITY_BOUNDARY_INVALID")
        if verify_c875_constraint_projection(resolution).get("status") != "C875_CONSTRAINT_PROJECTION_VERIFIED_CANDIDATE":
            blockers.append(f"{label.upper()}_C875_CONSTRAINT_PROJECTION_INVALID")
    if not blockers and source.get("resolved_jurisdiction") == destination.get("resolved_jurisdiction"):
        blockers.append("C875_RECIPROCAL_JURISDICTIONS_NOT_DISTINCT")
    if blockers:
        return {**base, "status": "HOLD", "reason": "RECIPROCAL_JURISDICTION_REVIEW_INCOMPLETE",
                "blockers": list(dict.fromkeys(blockers)), "endpoints": endpoints,
                "resolved_endpoint_count": sum(r.get("status") == "CANDIDATE_CHAIN_RESOLVED_NOT_ACTIVE"
                                                for r in (source, destination))}
    body = {
        "source": {"mandate_id": source.get("mandate_id"),
            "resolution_sha256": source.get("deterministic_input_sha256"),
            "identity": source.get("resolved_identity"),
            "function": source.get("resolved_function"),
            "jurisdiction": source.get("resolved_jurisdiction"),
            "operation": source.get("resolved_operation"),
            "rights": list(source.get("resolved_rights", [])),
            "duties": list(source.get("resolved_duties", [])),
            "responsibilities": list(source.get("resolved_responsibilities", [])),
            "limits": list(source.get("resolved_limits", [])),
            "delegable_rights": list(source.get("resolved_delegable_rights", [])),
            "qualification_state": source.get("resolved_qualification_state"),
            "expires_utc": source.get("resolved_expires_utc")},
        "destination": {"mandate_id": destination.get("mandate_id"),
            "resolution_sha256": destination.get("deterministic_input_sha256"),
            "identity": destination.get("resolved_identity"),
            "function": destination.get("resolved_function"),
            "jurisdiction": destination.get("resolved_jurisdiction"),
            "operation": destination.get("resolved_operation"),
            "rights": list(destination.get("resolved_rights", [])),
            "duties": list(destination.get("resolved_duties", [])),
            "responsibilities": list(destination.get("resolved_responsibilities", [])),
            "limits": list(destination.get("resolved_limits", [])),
            "delegable_rights": list(destination.get("resolved_delegable_rights", [])),
            "qualification_state": destination.get("resolved_qualification_state"),
            "expires_utc": destination.get("resolved_expires_utc")},
    }
    return {**base, "status": "CANDIDATE_JURISDICTIONS_RESOLVED_SEPARATELY_NOT_ACTIVE",
            "endpoints": endpoints, "scope_projection": body,
            "scope_projection_sha256": _sha256(body),
            "conflict_status": "REQUIRES_APPLICABLE_CONTEXTUAL_POLICY",
            "data_transferred": False, "permissions_activated": False}


def verify_c875_constraint_projection(resolution: dict[str, Any] | None) -> dict[str, Any]:
    """Verify the resolved rights/duties/limits snapshot before a consumer uses it."""
    if (type(resolution) is not dict
            or resolution.get("schema") != "OBSIDIA_C875_MANDATE_RESOLUTION_V1"
            or resolution.get("status") != "CANDIDATE_CHAIN_RESOLVED_NOT_ACTIVE"
            or type(resolution.get("resolved_constraints")) is not dict):
        return {"status": "HOLD", "reason": "C875_CONSTRAINT_PROJECTION_MISSING_OR_UNRESOLVED",
                "authorizing": False, "execution_authorized": False}
    constraints = resolution["resolved_constraints"]
    if resolution.get("resolved_constraints_sha256") != _sha256(constraints):
        return {"status": "HOLD", "reason": "C875_CONSTRAINT_PROJECTION_DIGEST_MISMATCH",
                "authorizing": False, "execution_authorized": False}
    expected = {
        "mandate_id": resolution.get("mandate_id"),
        "identity": resolution.get("resolved_identity"),
        "function": resolution.get("resolved_function"),
        "jurisdiction": resolution.get("resolved_jurisdiction"),
        "operation": resolution.get("resolved_operation"),
        "rights": resolution.get("resolved_rights"),
        "duties": resolution.get("resolved_duties"),
        "responsibilities": resolution.get("resolved_responsibilities"),
        "limits": resolution.get("resolved_limits"),
        "delegable_rights": resolution.get("resolved_delegable_rights"),
        "qualification_state": resolution.get("resolved_qualification_state"),
        "expires_utc": resolution.get("resolved_expires_utc"),
    }
    if any(constraints.get(key) != value for key, value in expected.items()):
        return {"status": "HOLD", "reason": "C875_CONSTRAINT_PROJECTION_FIELD_DIVERGENCE",
                "authorizing": False, "execution_authorized": False}
    for field in ("rights", "duties", "responsibilities", "limits", "delegable_rights"):
        values = constraints.get(field)
        if type(values) is not list or any(type(value) is not str or not value.strip() for value in values):
            return {"status": "HOLD", "reason": "C875_CONSTRAINT_PROJECTION_TERMS_INVALID",
                    "field": field, "authorizing": False, "execution_authorized": False}
    return {"status": "C875_CONSTRAINT_PROJECTION_VERIFIED_CANDIDATE",
            "constraints_sha256": resolution["resolved_constraints_sha256"],
            "candidate_only": True, "authorizing": False, "execution_authorized": False}


def qualify_native_memory_retrieval(*, retrieval: dict[str, Any] | None,
                                   source_jurisdiction: str | None,
                                   destination_jurisdiction: str | None,
                                   purpose_ref: str | None, flow_grant: str | None,
                                   source_obligations: str,
                                   destination_entitlement: str | None) -> dict[str, Any]:
    """Consume the authentic readonly native-memory retrieval envelope.

    This does not claim that the separate hierarchical fractal-memory design
    is implemented. It only binds an existing readonly retrieval result to the
    candidate jurisdiction-flow contract; it never stores or returns excerpts.
    """
    if not isinstance(retrieval, dict):
        return {"status": "HOLD", "reason": "NATIVE_MEMORY_RETRIEVAL_MISSING",
                "items_exposed": False, "memory_write": False,
                "execution_authorized": False}
    boundary = {
        "readonly": True, "memory_authority": False, "memory_write": False,
        "canonical_write": False, "auto_promotion": False,
        "kernel_mutation": False, "x108_mutation": False,
        "emits_act": False, "emits_verdict": False,
        "allowed_to_decide": False, "allowed_to_act": False,
        "decision_authority": "KX108_ONLY",
    }
    if (retrieval.get("schema_version") != "OBSIDIA_NATIVE_MEMORY_RETRIEVAL_V1"
            or any(retrieval.get(key) is not value for key, value in boundary.items())):
        return {"status": "HOLD", "reason": "NATIVE_MEMORY_BOUNDARY_INVALID",
                "items_exposed": False, "memory_write": False,
                "execution_authorized": False}
    if retrieval.get("status") != "MEMORY_USABLE":
        return {"status": "HOLD", "reason": "NATIVE_MEMORY_NOT_USABLE",
                "source_status": retrieval.get("status"), "items_exposed": False,
                "memory_write": False, "execution_authorized": False}
    flow = evaluate_information_flow(
        source_jurisdiction=source_jurisdiction,
        destination_jurisdiction=destination_jurisdiction,
        information_class="SKILL_REFERENCE",
        purpose_ref=purpose_ref,
        flow_grant=flow_grant,
        source_obligations=source_obligations,
        destination_entitlement=destination_entitlement,
        source_specific_details_present=True,
        anonymized=False,
    )
    return {
        "status": "CANDIDATE_MEMORY_FLOW" if flow.get("status") == "CANDIDATE_FLOW_WITHIN_SCOPE" else "HOLD",
        "reason": flow.get("reason"),
        "flow_decision": flow,
        "native_retrieval_status": retrieval.get("status"),
        "selected_items_count": retrieval.get("selected_items_count", 0),
        "items_exposed": False,
        "memory_write": False,
        "hierarchical_fractal_memory_claimed": False,
        "execution_authorized": False,
        "candidate_only": True,
        "decision_authority": "KX108_ONLY",
    }


def build_transaction_evidence_spine(events: Iterable[dict[str, Any]] | None) -> dict[str, Any]:
    """Bind only supplied events to one transaction and make absences explicit.

    The caller must pass the same transaction_id and binding_sha256 on each
    event. Existing R06 validators remain responsible for checking the
    semantic proposal/approval/PRE fields represented by that binding.
    """
    supplied: dict[str, dict[str, Any]] = {}
    errors: list[str] = []
    transaction_ids: set[str] = set()
    binding_hashes: set[str] = set()
    for event in events or ():
        if not isinstance(event, dict):
            errors.append("EVENT_NOT_OBJECT")
            continue
        stage = event.get("stage")
        event_id = event.get("event_id")
        payload = event.get("payload")
        if stage not in TRANSACTION_STAGES:
            errors.append("EVENT_STAGE_UNKNOWN")
            continue
        if stage in supplied:
            errors.append(f"DUPLICATE_STAGE:{stage}")
            continue
        transaction_id = event.get("transaction_id")
        binding_sha256 = event.get("binding_sha256")
        if (not isinstance(event_id, str) or not event_id.strip()
                or not isinstance(payload, dict)
                or not isinstance(transaction_id, str) or not transaction_id.strip()
                or not isinstance(binding_sha256, str) or len(binding_sha256) != 64
                or any(ch not in "0123456789abcdef" for ch in binding_sha256.lower())):
            errors.append(f"EVENT_FIELDS_INVALID:{stage}")
            continue
        transaction_ids.add(transaction_id)
        binding_hashes.add(binding_sha256.lower())
        supplied[stage] = {"event_id": event_id, "payload_sha256": _sha256(payload)}
    if len(transaction_ids) > 1:
        errors.append("TRANSACTION_ID_MISMATCH")
    if len(binding_hashes) > 1:
        errors.append("TRANSACTION_BINDING_HASH_MISMATCH")
    spine = [{"stage": stage, "state": "PRESENT", **supplied[stage]}
             if stage in supplied else {"stage": stage, "state": "ABSENT"}
             for stage in TRANSACTION_STAGES]
    return {
        "schema": "OBSIDIA_P1_TRANSACTION_EVIDENCE_SPINE_V1",
        "status": "STRUCTURE_VALID_CANDIDATE" if not errors else "HOLD",
        "events": spine,
        "missing_stages": [row["stage"] for row in spine if row["state"] == "ABSENT"],
        "errors": errors,
        "transaction_id": next(iter(transaction_ids)) if len(transaction_ids) == 1 else None,
        "binding_sha256": next(iter(binding_hashes)) if len(binding_hashes) == 1 else None,
        "spine_sha256": _sha256(spine),
        "evidence_fabricated": False,
        "execution_authorized": False,
        "candidate_only": True,
        "decision_authority": "KX108_ONLY",
    }


def evaluate_contextual_rule_vertical_chain(*, rule: dict[str, Any],
                                           rule_context: dict[str, Any],
                                           context_input: dict[str, Any] | None,
                                           required_scope: str,
                                           mandate: dict[str, Any] | None,
                                           operation: str,
                                           sigma_aggregate: Any,
                                           mode: str = "production",
                                           c875_inputs: dict[str, Any] | None = None,
                                           constitutional_context_handoff: dict[str, Any] | None = None,
                                           transaction_events: Iterable[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Compose a candidate rule with the native jurisdiction, authority, and KX108 consumers.

    The aggregate must be supplied by the existing Sigma producer. This
    adapter never fabricates votes, changes the Sigma registry, calls PRE, or
    executes an effect; absent authority or evidence remains visible as HOLD.
    """
    from scripts.obsidia_constitutional_jurisdiction_v1 import (
        build_action_effect_record,
        verify_action_effect_record,
        consume_contextual_rule_candidate,
    )
    from sigma.guard import GuardX108

    evaluation = consume_contextual_rule_candidate(rule=rule, context=rule_context, mode=mode)
    authority = resolve_vertical_authority(
        context_input=context_input, required_scope=required_scope, mandate=mandate,
        operation=operation)
    c875 = None
    if c875_inputs is not None:
        expected_c875 = {"mandate_records", "c675_request", "c675_anchor_verification",
                         "g4q_evidence", "genesis_transition", "origin_authority",
                         "identity", "function", "jurisdiction", "operation"}
        if (not isinstance(c875_inputs, dict)
                or expected_c875 - set(c875_inputs)
                or set(c875_inputs) - (expected_c875 | {"now"})
                or not isinstance(c875_inputs.get("mandate_records"), list)
                or any(not isinstance(c875_inputs.get(key), str) or not c875_inputs[key].strip()
                       for key in ("identity", "function", "jurisdiction", "operation"))):
            c875 = {"schema": "OBSIDIA_C875_MANDATE_RESOLUTION_V1", "status": "HOLD",
                    "blockers": ["C875_VERTICAL_CHAIN_INPUT_INVALID"],
                    "authority_granted": False, "execution_authorized": False}
        else:
            try:
                c875 = resolve_c875_mandate_chain(**c875_inputs)
            except (TypeError, ValueError, KeyError) as exc:
                c875 = {"schema": "OBSIDIA_C875_MANDATE_RESOLUTION_V1", "status": "HOLD",
                        "blockers": ["C875_VERTICAL_CHAIN_INPUT_INVALID"],
                        "input_error": type(exc).__name__,
                        "authority_granted": False, "execution_authorized": False}
    decision = GuardX108().decide(sigma_aggregate)
    gate = getattr(decision.x108_gate, "value", decision.x108_gate)
    effect = build_action_effect_record(
        actor_ref=rule_context.get("actor_ref"),
        action_ref=rule_context.get("action_ref"),
        declared_intent_ref=rule_context.get("intent_ref"),
        direct_effect_refs=[], indirect_effect_refs=[],
        evidence_refs=rule_context.get("evidence_refs", []),
        necessity_state="UNKNOWN", proportionality_state="UNKNOWN")
    effect_integrity = verify_action_effect_record(effect)
    spine = build_transaction_evidence_spine(transaction_events)
    blockers = []
    if evaluation.get("status") == "HOLD":
        blockers.append("CONTEXTUAL_RULE_HOLD")
    if authority.get("status") == "HOLD":
        blockers.extend(authority.get("blockers", []) or [authority.get("reason", "AUTHORITY_HOLD")])
    if c875 is not None and c875.get("status") == "HOLD":
        blockers.extend(c875.get("blockers", []) or [c875.get("reason", "C875_AUTHORITY_HOLD")])
    if constitutional_context_handoff is not None:
        if (type(constitutional_context_handoff) is not dict
                or constitutional_context_handoff.get("schema") != "OBSIDIA_CONSTITUTIONAL_CONTEXT_HANDOFF_CANDIDATE_V1"
                or constitutional_context_handoff.get("candidate_only") is not True
                or constitutional_context_handoff.get("execution_authorized") is not False):
            blockers.append("CONSTITUTIONAL_CONTEXT_HANDOFF_INVALID")
        else:
            handoff_body = {k: v for k, v in constitutional_context_handoff.items()
                            if k != "context_handoff_sha256"}
            if constitutional_context_handoff.get("context_handoff_sha256") != _sha256(handoff_body):
                blockers.append("CONSTITUTIONAL_CONTEXT_HANDOFF_INTEGRITY_FAILURE")
            if (isinstance(c875_inputs, dict)
                    and constitutional_context_handoff.get("identity_ref") != c875_inputs.get("identity")):
                blockers.append("CONSTITUTIONAL_CONTEXT_HANDOFF_IDENTITY_MISMATCH")
            if constitutional_context_handoff.get("jurisdiction_ref") != rule_context.get("jurisdiction_ref"):
                blockers.append("CONSTITUTIONAL_CONTEXT_HANDOFF_JURISDICTION_MISMATCH")
            if constitutional_context_handoff.get("operation_ref") != operation:
                blockers.append("CONSTITUTIONAL_CONTEXT_HANDOFF_OPERATION_MISMATCH")
            if constitutional_context_handoff.get("requested_action_ref") != rule_context.get("action_ref"):
                blockers.append("CONSTITUTIONAL_CONTEXT_HANDOFF_ACTION_BINDING_MISMATCH")
    if gate != "ALLOW":
        blockers.append("KX108_" + str(gate) + ":" + str(decision.reason_code))
    if effect_integrity.get("status") != "ACTION_EFFECT_RECORD_INTEGRITY_VERIFIED":
        blockers.append("ACTION_EFFECT_RECORD_INTEGRITY_FAILURE")
    if spine.get("missing_stages"):
        blockers.append("TRANSACTION_EVIDENCE_STAGES_ABSENT")
    return {
        "schema": "OBSIDIA_P1_CONTEXTUAL_RULE_VERTICAL_CHAIN_V1",
        "status": "HOLD" if blockers else "CANDIDATE_CHAIN_ONLY",
        "rule_evaluation": evaluation,
        "constitutional_authority_resolution": authority,
        "c875_mandate_resolution": c875,
        "constitutional_context_handoff": constitutional_context_handoff,
        "sigma_kx108_gate": {"gate": gate, "reason_code": decision.reason_code,
                             "decision_id": decision.decision_id,
                             "registry_mutated": False},
        "effect_record": effect,
        "transaction_evidence_spine": spine,
        "blockers": blockers,
        "execution_authorized": False,
        "writer_invoked": False,
        "candidate_only": True,
        "decision_authority": "KX108_ONLY",
    }
