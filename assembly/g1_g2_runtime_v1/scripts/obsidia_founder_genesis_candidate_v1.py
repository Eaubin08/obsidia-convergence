"""Non-authorizing founder Genesis declaration and signature contracts.

This module keeps identity evidence, key possession, identity-key binding,
constituent declaration, mandates, approvals, technical attestations and
execution admissibility as separate evidence classes. It prepares records;
it never loads a private key, registers or activates authority, or decides execution.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from typing import Any


SCHEMA = "OBSIDIA_FOUNDER_CONSTITUENT_DECLARATION_CANDIDATE_V1"
PROOF_KINDS = frozenset({
    "CIVIL_IDENTITY", "KEY_POSSESSION", "IDENTITY_KEY_BINDING",
    "CONSTITUENT_DECLARATION", "INTERNAL_MANDATE", "OPERATION_APPROVAL",
    "TECHNICAL_ATTESTATION",
})
MANDATE_KINDS = frozenset({
    "FOUNDER", "ARCHITECT", "POLICY_OWNER", "ADMINISTRATOR", "REGISTRAR",
    "INDEPENDENT_VERIFIER", "FUNCTIONAL_AUTHORITY",
})

# Descriptive mandate classifications. These labels help consumers route a
# mandate; they never add rights or establish a hierarchy by themselves.
AUTHORITY_FAMILIES = frozenset({
    "FOUNDING", "CONSTITUENT", "ARCHITECTURAL", "ADMINISTRATIVE",
    "FUNCTIONAL", "INDIVIDUAL", "ORGANIZATIONAL", "HIERARCHICAL", "CONTRACTUAL", "SCIENTIFIC",
    "INSTITUTIONAL", "VERIFIER", "EXECUTIVE", "DECISIONAL", "TECHNICAL",
    # Article 53 V0.3 authority families. These remain descriptive classifications;
    # adding a family never grants rights, rank, or execution authority.
    "GOVERNANCE", "SYSTEMIC", "COGNITIVE", "ARBITRAL",
})
PRINCIPAL_KINDS = frozenset({"INDIVIDUAL", "ORGANIZATION", "SYSTEM_COMPONENT", "AGENT", "EXTERNAL_INSTITUTION"})


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _aware_utc(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed.astimezone(timezone.utc) if parsed.tzinfo is not None else None


def review_mandate_temporal_scope(mandate: dict[str, Any] | None, *,
                                  parent: dict[str, Any] | None = None,
                                  now: datetime | None = None,
                                  check_current: bool = True) -> dict[str, Any]:
    """Review fixed or indefinite mandate validity and optional parent bounds.

    Legacy records with a concrete expiry retain their fixed-term meaning.
    An absent expiry is indefinite only when the record says so explicitly.
    """
    if type(mandate) is not dict:
        return {"valid": False, "blockers": ["MANDATE_TEMPORAL_RECORD_INVALID"],
                "authorizing": False}

    def window(record: dict[str, Any], label: str) -> tuple[datetime | None, datetime | None, str | None, list[str]]:
        blockers: list[str] = []
        start = _aware_utc(record.get("valid_from_utc"))
        raw_end = record.get("expires_utc")
        kind = record.get("validity_kind")
        if kind is None and raw_end is not None:
            kind = "FIXED_TERM"  # backward-compatible interpretation of dated candidates
        if start is None:
            blockers.append(f"{label}_VALID_FROM_MISSING_OR_INVALID")
        if kind == "FIXED_TERM":
            end = _aware_utc(raw_end)
            if end is None:
                blockers.append(f"{label}_FIXED_EXPIRY_MISSING_OR_INVALID")
            elif start is not None and end <= start:
                blockers.append(f"{label}_VALIDITY_WINDOW_INVALID")
        elif kind == "INDEFINITE":
            end = None
            if raw_end is not None:
                blockers.append(f"{label}_INDEFINITE_EXPIRY_MUST_BE_NULL")
            temporal_context = record.get("temporal_context")
            basis_refs = (temporal_context.get("basis_refs", [])
                          if isinstance(temporal_context, dict) else [])
            if not isinstance(basis_refs, list) or not basis_refs or any(
                    not isinstance(value, str) or not value.strip() for value in basis_refs):
                blockers.append(f"{label}_INDEFINITE_TEMPORAL_BASIS_MISSING")
            triggers = (set(temporal_context.get("reevaluation_triggers", []))
                        if isinstance(temporal_context, dict)
                        and isinstance(temporal_context.get("reevaluation_triggers"), list) else set())
            required_triggers = {"FUNCTION_CHANGED", "JURISDICTION_CHANGED",
                                 "C655_RESTRICTION_SUSPENSION_OR_REVOCATION"}
            if record.get("parent_mandate_ref") is not None:
                required_triggers.add("PARENT_SCOPE_OR_STATUS_CHANGED")
            if record.get("organization_binding") is not None or record.get("delegated_relationship_required") is True:
                required_triggers.add("ORGANIZATION_RELATION_CHANGED")
            org_binding = record.get("organization_binding")
            if isinstance(org_binding, dict) and org_binding.get("contract_ref"):
                required_triggers.add("CONTRACT_CHANGED_OR_ENDED")
            if isinstance(org_binding, dict) and org_binding.get("mission_ref"):
                required_triggers.add("MISSION_CHANGED_OR_COMPLETED")
            if not required_triggers.issubset(triggers):
                blockers.append(f"{label}_INDEFINITE_REEVALUATION_TRIGGERS_INCOMPLETE")
        else:
            end = None
            blockers.append(f"{label}_VALIDITY_KIND_MISSING_OR_INVALID")
        return start, end, kind, blockers

    child_start, child_end, _child_kind, blockers = window(mandate, "MANDATE")
    clock = now or datetime.now(timezone.utc)
    if clock.tzinfo is None or clock.utcoffset() is None:
        blockers.append("MANDATE_REVIEW_TIMEZONE_REQUIRED")
        clock = datetime(1970, 1, 1, tzinfo=timezone.utc)
    else:
        clock = clock.astimezone(timezone.utc)
    if check_current and child_start is not None and clock < child_start:
        blockers.append("MANDATE_NOT_YET_VALID")
    if check_current and child_end is not None and clock >= child_end:
        blockers.append("MANDATE_EXPIRED")

    if parent is not None:
        parent_start, parent_end, _parent_kind, parent_blockers = window(parent, "PARENT_MANDATE")
        blockers.extend(parent_blockers)
        if check_current and parent_start is not None and clock < parent_start:
            blockers.append("PARENT_MANDATE_NOT_YET_VALID")
        if check_current and parent_end is not None and clock >= parent_end:
            blockers.append("PARENT_MANDATE_EXPIRED")
        if child_start is not None and parent_start is not None and child_start < parent_start:
            blockers.append("CHILD_MANDATE_START_PRECEDES_PARENT")
        if parent_end is not None and (child_end is None or child_end > parent_end):
            blockers.append("CHILD_MANDATE_EXPIRY_EXCEEDS_PARENT")
        if mandate.get("jurisdiction") != parent.get("jurisdiction"):
            blockers.append("CHILD_MANDATE_JURISDICTION_EXCEEDS_PARENT")
        child_rights = mandate.get("rights", [])
        parent_rights = set(parent.get("rights", []))
        parent_delegable = set(parent.get("delegable_rights", []))
        if (not isinstance(child_rights, list)
                or not set(child_rights).issubset(parent_rights & parent_delegable)):
            blockers.append("CHILD_MANDATE_RIGHTS_EXCEED_PARENT_DELEGABLE_RIGHTS")
        child_limits = mandate.get("limits", [])
        parent_limits = set(parent.get("limits", []))
        if not isinstance(child_limits, list) or not parent_limits.issubset(set(child_limits)):
            blockers.append("CHILD_MANDATE_RELAXES_PARENT_LIMITS")
        parent_functions = parent.get("delegable_functions")
        if (isinstance(parent_functions, list)
                and mandate.get("function") not in parent_functions):
            blockers.append("CHILD_MANDATE_FUNCTION_NOT_EXPLICITLY_DELEGABLE")
        parent_org = parent.get("organization_binding")
        child_org = mandate.get("organization_binding")
        if parent.get("delegated_relationship_required") is True and not isinstance(child_org, dict):
            blockers.append("CHILD_MANDATE_ORGANIZATION_RELATION_PROOF_REQUIRED")
        parent_relationship_kinds = parent.get("delegated_relationship_kinds", [])
        if not isinstance(parent_relationship_kinds, list):
            parent_relationship_kinds = []
            blockers.append("PARENT_DELEGATED_RELATIONSHIP_KINDS_INVALID")
        if (parent.get("delegated_relationship_required") is True
                and "EMPLOYMENT" in parent_relationship_kinds):
            delegated_org = parent.get("delegated_organization_ref")
            if not isinstance(delegated_org, str) or not delegated_org.strip():
                blockers.append("PARENT_DELEGATED_ORGANIZATION_SCOPE_NOT_CONFIGURED")
            elif (not isinstance(child_org, dict)
                    or child_org.get("organization_ref") != delegated_org):
                blockers.append("CHILD_MANDATE_ORGANIZATION_SCOPE_MISMATCH")
        if (parent.get("principal_kind") == "ORGANIZATION"
                or parent.get("authority_family") == "ORGANIZATIONAL"):
            if (not isinstance(child_org, dict)
                    or child_org.get("organization_ref") != parent.get("holder")):
                blockers.append("CHILD_MANDATE_ORGANIZATION_SCOPE_MISMATCH")
        allowed_relationship_kinds = parent.get("delegated_relationship_kinds")
        if (isinstance(allowed_relationship_kinds, list) and isinstance(child_org, dict)
                and child_org.get("relationship_kind") not in allowed_relationship_kinds):
            blockers.append("CHILD_MANDATE_ORGANIZATION_RELATION_KIND_NOT_ALLOWED")
        if isinstance(parent_org, dict):
            if (not isinstance(child_org, dict)
                    or child_org.get("organization_ref") != parent_org.get("organization_ref")):
                blockers.append("CHILD_MANDATE_ORGANIZATION_SCOPE_MISMATCH")
            for field in ("contract_ref", "mission_ref"):
                parent_ref = parent_org.get(field)
                if parent_ref is not None and (not isinstance(child_org, dict)
                        or child_org.get(field) != parent_ref):
                    blockers.append(f"CHILD_MANDATE_{field.upper()}_SCOPE_MISMATCH")

    return {"valid": not blockers, "blockers": list(dict.fromkeys(blockers)),
            "valid_from_utc": child_start.isoformat().replace("+00:00", "Z") if child_start else None,
            "expires_utc": child_end.isoformat().replace("+00:00", "Z") if child_end else None,
            "validity_kind": mandate.get("validity_kind") or (
                "FIXED_TERM" if mandate.get("expires_utc") is not None else None),
            "parent_bounds_checked": parent is not None, "authorizing": False}


def prepare_constituent_declaration(*, declared_identity_id: str,
                                    constitution_ref: str,
                                    g4p_public_key_id: str,
                                    constituent_scope: str,
                                    contract_version: str,
                                    source_ref: str = "USER_INPUT") -> dict[str, Any]:
    """Return a provenance-bound declaration candidate, without a signature."""
    values = {
        "declared_identity_id": declared_identity_id,
        "constitution_ref": constitution_ref,
        "g4p_public_key_id": g4p_public_key_id,
        "constituent_scope": constituent_scope,
        "contract_version": contract_version,
    }
    if any(not isinstance(value, str) or not value.strip() for value in values.values()):
        raise ValueError("GENESIS_REQUIRED_INPUT_MISSING")
    normalized = {key: value.strip() for key, value in values.items()}
    created = datetime.now(timezone.utc).isoformat()
    record: dict[str, Any] = {
        "schema": SCHEMA,
        "status": "PREPARED_UNSIGNED_CANDIDATE",
        "declaration": normalized,
        "provenance": {
            "source_ref": source_ref,
            "prepared_utc": created,
            "payload_sha256": _sha256(json.dumps(normalized, sort_keys=True,
                                                   separators=(",", ":"),
                                                   ensure_ascii=False).encode("utf-8")),
        },
        "qualification": {
            "state": "NOT_QUALIFIED",
            "civil_identity": "UNVERIFIED",
            "key_possession": "UNVERIFIED",
            "identity_key_binding": "MISSING_OR_UNVERIFIED",
            "constituent_authority": "DECLARATION_ONLY_NOT_CONSTITUTED",
            "mandates": "NOT_ISSUED_OR_REGISTERED",
            "execution_admissibility": "KX108_ONLY_PER_OPERATION",
        },
        "signature": None,
        "registration_receipt": None,
        "sovereign_activation": False,
        "authorizing": False,
    }
    return record


def validate_proof_bundle(bundle: dict[str, Any] | None) -> dict[str, Any]:
    """Check proof category separation; this does not authenticate evidence."""
    if not isinstance(bundle, dict):
        return {"status": "HOLD", "reason": "PROOF_BUNDLE_MISSING", "authenticated": False}
    seen: set[str] = set()
    errors: list[str] = []
    for entry in bundle.get("proofs", []):
        if not isinstance(entry, dict):
            errors.append("PROOF_ENTRY_MALFORMED")
            continue
        kind = entry.get("kind")
        if kind not in PROOF_KINDS:
            errors.append("PROOF_KIND_UNKNOWN")
            continue
        seen.add(kind)
        if not entry.get("evidence_ref"):
            errors.append(f"{kind}_EVIDENCE_REF_MISSING")
    # Identity or approval evidence cannot stand in for the external binding.
    if bundle.get("requires_identity_key_binding") and "IDENTITY_KEY_BINDING" not in seen:
        errors.append("IDENTITY_KEY_BINDING_REQUIRED")
    if bundle.get("requires_key_possession") and "KEY_POSSESSION" not in seen:
        errors.append("KEY_POSSESSION_REQUIRED")
    return {
        "status": "STRUCTURE_VALID_UNAUTHENTICATED" if not errors else "HOLD",
        "errors": errors,
        "proof_kinds": sorted(seen),
        "authenticated": False,
        "authorizing": False,
    }


def prepare_mandate(*, mandate_id: str, kind: str, origin_ref: str,
                    jurisdiction: str, rights: list[str], duties: list[str],
                    limits: list[str], parent_rights: list[str] | None = None,
                    delegable_rights: list[str] | None = None) -> dict[str, Any]:
    if kind not in MANDATE_KINDS:
        raise ValueError("MANDATE_KIND_UNSUPPORTED")
    if not all(isinstance(v, str) and v.strip() for v in
               (mandate_id, origin_ref, jurisdiction)):
        raise ValueError("MANDATE_ORIGIN_JURISDICTION_REQUIRED")
    rights_set = set(rights)
    if parent_rights is not None and not rights_set.issubset(set(parent_rights)):
        raise ValueError("MANDATE_RIGHTS_EXCEED_ORIGIN")
    if delegable_rights is not None and not rights_set.issubset(set(delegable_rights)):
        raise ValueError("MANDATE_RIGHTS_NOT_DELEGABLE_BY_ORIGIN")
    return {
        "schema": "OBSIDIA_INTERNAL_MANDATE_CANDIDATE_V1",
        "mandate_id": mandate_id,
        "kind": kind,
        "origin_ref": origin_ref,
        "jurisdiction": jurisdiction,
        "rights": sorted(rights_set),
        "duties": sorted(set(duties)),
        "limits": sorted(set(limits)),
        "status": "CANDIDATE_NOT_REGISTERED",
        "causal_responsibility_retained_by_delegator": True,
        "independence_checks_per_operation": True,
        "authorizing": False,
    }


def prepare_authority_mandate(*, mandate_id: str, holder_id: str, function: str,
                              jurisdiction: str, rights: list[str], duties: list[str],
                              limits: list[str], origin_authority_ref: str,
                              source_declaration_sha256: str,
                              provenance_refs: list[str],
                              parent_mandate: dict[str, Any] | None = None,
                              delegable_rights: list[str] | None = None,
                              delegable_functions: list[str] | None = None,
                              delegation_conditions: list[str] | None = None,
                              valid_from_utc: str | None = None,
                              expires_utc: str | None = None,
                              validity_kind: str | None = None,
                              temporal_basis_refs: list[str] | None = None,
                              organization_binding: dict[str, Any] | None = None,
                              delegated_relationship_required: bool = False,
                              delegated_relationship_kinds: list[str] | None = None,
                              delegated_organization_ref: str | None = None,
                              authority_family: str = "FUNCTIONAL",
                              principal_kind: str = "INDIVIDUAL") -> dict[str, Any]:
    """Prepare the internal-authority record shape, never an active mandate."""
    required = (mandate_id, holder_id, function, jurisdiction, origin_authority_ref,
                source_declaration_sha256)
    if not all(isinstance(value, str) and value.strip() for value in required):
        raise ValueError("MANDATE_REQUIRED_FIELD_MISSING")
    right_set, duty_set, limit_set = set(rights), set(duties), set(limits)
    delegable_set = set(delegable_rights or [])
    delegable_function_set = set(delegable_functions or [])
    resolved_validity_kind = validity_kind or ("FIXED_TERM" if expires_utc is not None else None)
    if (not right_set or not duty_set or not limit_set
            or any(not isinstance(value, str) or not value.strip()
                   for values in (right_set, duty_set, limit_set, delegable_set, delegable_function_set)
                   for value in values)):
        raise ValueError("MANDATE_RIGHTS_DUTIES_LIMITS_REQUIRED")
    if not delegable_set.issubset(right_set):
        raise ValueError("DELEGABLE_RIGHTS_EXCEED_MANDATE_RIGHTS")
    if authority_family not in AUTHORITY_FAMILIES:
        raise ValueError("MANDATE_AUTHORITY_FAMILY_INVALID")
    if principal_kind not in PRINCIPAL_KINDS:
        raise ValueError("MANDATE_PRINCIPAL_KIND_INVALID")
    if type(delegated_relationship_required) is not bool:
        raise ValueError("MANDATE_DELEGATED_RELATIONSHIP_REQUIREMENT_INVALID")
    delegated_relation_kind_set = set(delegated_relationship_kinds or [])
    if any(not isinstance(value, str) or not value.strip() for value in delegated_relation_kind_set):
        raise ValueError("MANDATE_DELEGATED_RELATIONSHIP_KIND_INVALID")
    if delegated_relation_kind_set and not delegated_relationship_required:
        raise ValueError("MANDATE_DELEGATED_RELATIONSHIP_KIND_WITHOUT_REQUIREMENT")
    if (delegated_organization_ref is not None
            and (not isinstance(delegated_organization_ref, str)
                 or not delegated_organization_ref.strip())):
        raise ValueError("MANDATE_DELEGATED_ORGANIZATION_REFERENCE_INVALID")
    temporal_basis_set = set(temporal_basis_refs or [])
    if any(not isinstance(value, str) or not value.strip() for value in temporal_basis_set):
        raise ValueError("MANDATE_TEMPORAL_BASIS_REFERENCE_INVALID")
    parent_ref = None
    parent_check = "ROOT_ORIGIN"
    if parent_mandate is not None:
        parent_ref = parent_mandate.get("mandate_id")
        if not parent_ref:
            raise ValueError("PARENT_MANDATE_REFERENCE_MISSING")
        parent_rights = set(parent_mandate.get("rights", []))
        transferable = set(parent_mandate.get("delegable_rights", []))
        if not right_set.issubset(parent_rights):
            raise ValueError("MANDATE_RIGHTS_EXCEED_PARENT")
        if not right_set.issubset(transferable):
            raise ValueError("MANDATE_RIGHTS_NOT_DELEGABLE_BY_PARENT")
        if parent_mandate.get("jurisdiction") != jurisdiction:
            raise ValueError("MANDATE_JURISDICTION_NOT_PROVEN_SUBSET_OF_PARENT")
        if not set(parent_mandate.get("limits", [])).issubset(limit_set):
            raise ValueError("MANDATE_RELAXES_PARENT_LIMITS")
        parent_functions = parent_mandate.get("delegable_functions")
        if isinstance(parent_functions, list) and function not in parent_functions:
            raise ValueError("MANDATE_FUNCTION_NOT_EXPLICITLY_DELEGABLE_BY_PARENT")
        parent_check = "STRUCTURALLY_BOUNDED_PARENT_NOT_AUTHENTICATED"
    temporal_triggers = {"FUNCTION_CHANGED", "JURISDICTION_CHANGED",
        "C655_RESTRICTION_SUSPENSION_OR_REVOCATION"}
    if parent_ref is not None:
        temporal_triggers.add("PARENT_SCOPE_OR_STATUS_CHANGED")
    if organization_binding is not None or delegated_relationship_required:
        temporal_triggers.add("ORGANIZATION_RELATION_CHANGED")
    if isinstance(organization_binding, dict) and organization_binding.get("contract_ref"):
        temporal_triggers.add("CONTRACT_CHANGED_OR_ENDED")
    if isinstance(organization_binding, dict) and organization_binding.get("mission_ref"):
        temporal_triggers.add("MISSION_CHANGED_OR_COMPLETED")
    candidate = {
        "schema": "OBSIDIA_INTERNAL_AUTHORITY_MANDATE_CANDIDATE_V1",
        "mandate_id": mandate_id.strip(),
        "holder": holder_id.strip(),
        "function": function.strip(),
        "authority_family": authority_family,
        "principal_kind": principal_kind,
        "jurisdiction": jurisdiction.strip(),
        "rights": sorted(right_set),
        "duties": sorted(duty_set),
        "limits": sorted(limit_set),
        "origin_authority_ref": origin_authority_ref.strip(),
        "parent_mandate_ref": parent_ref,
        "delegable_rights": sorted(delegable_set),
        "delegated_relationship_required": delegated_relationship_required,
        "delegated_relationship_kinds": sorted(delegated_relation_kind_set),
        "delegated_organization_ref": delegated_organization_ref.strip()
            if isinstance(delegated_organization_ref, str) else None,
        "delegation_conditions": sorted(set(delegation_conditions or [])),
        "valid_from_utc": valid_from_utc,
        "expires_utc": expires_utc,
        "validity_kind": resolved_validity_kind,
        "temporal_context": {
            "basis_refs": sorted(temporal_basis_set),
            "reevaluation_triggers": sorted(temporal_triggers),
            "fixed_duration_default_seconds": None,
        },
        "status": "CANDIDATE",
        "suspended_at_utc": None,
        "suspension_ref": None,
        "revoked_at_utc": None,
        "revocation_ref": None,
        "provenance": {
            "source_constituent_declaration_sha256": source_declaration_sha256,
            "evidence_refs": sorted(set(provenance_refs)),
            "parent_scope_check": parent_check,
        },
        "causal_responsibility": {
            "delegator_responsibility_retained": parent_ref is not None,
            "delegate_responsibility_follows_causal_contribution": True,
            "causal_assessment_required_for_incident": True,
            "delegation_does_not_discharge_origin_authority": True,
            "allocation_state": "NOT_ASSESSED_WITHOUT_CASE_CONTEXT",
        },
        "registration": {
            "registry": "C655_CANDIDATE_EXTENSION_REQUIRED",
            "registered": False,
            "receipt": None,
            "c675_anchored": False,
            "c875_consumed": False,
        },
        "authorizing": False,
    }
    if delegable_functions is not None:
        candidate["delegable_functions"] = sorted(delegable_function_set)
    if organization_binding is not None:
        if (type(organization_binding) is not dict
                or not isinstance(organization_binding.get("organization_ref"), str)
                or not organization_binding["organization_ref"].strip()
                or not isinstance(organization_binding.get("relationship_ref"), str)
                or not organization_binding["relationship_ref"].strip()
                or not isinstance(organization_binding.get("relationship_kind"), str)
                or not organization_binding["relationship_kind"].strip()
                or organization_binding.get("function_ref") != function
                or organization_binding.get("jurisdiction_ref") != jurisdiction):
            raise ValueError("MANDATE_ORGANIZATION_BINDING_INVALID")
        candidate["organization_binding"] = dict(organization_binding)
        candidate["qualification_required"] = True
    if resolved_validity_kind is not None or valid_from_utc is not None or expires_utc is not None:
        temporal_review = review_mandate_temporal_scope(
            candidate, parent=parent_mandate, check_current=False)
        if not temporal_review.get("valid"):
            raise ValueError("MANDATE_TEMPORAL_SCOPE_INVALID:" + ",".join(temporal_review.get("blockers", [])))
    return candidate


def resolve_authority_mandate(mandate: dict[str, Any] | None, *,
                              identity: str, function: str, jurisdiction: str,
                              operation: str, proof_state: dict[str, Any] | None = None,
                              parent_mandate: dict[str, Any] | None = None,
                              c655_lifecycle: dict[str, Any] | None = None,
                              parent_c655_lifecycle: dict[str, Any] | None = None,
                              organization_relation_evidence_reviews: dict[str, dict[str, Any]] | None = None,
                              now: datetime | None = None) -> dict[str, Any]:
    """Resolve an authority candidate fail-closed; never grants execution."""
    if not isinstance(mandate, dict):
        return {"status": "HOLD", "reason": "MANDATE_MISSING", "authorizing": False}
    query = {"identity": identity, "function": function,
             "jurisdiction": jurisdiction, "operation": operation}
    blockers: list[str] = []
    if mandate.get("holder") != identity:
        blockers.append("MANDATE_IDENTITY_MISMATCH")
    if mandate.get("function") != function:
        blockers.append("MANDATE_FUNCTION_MISMATCH")
    if mandate.get("jurisdiction") != jurisdiction:
        blockers.append("MANDATE_JURISDICTION_MISMATCH")
    if operation not in mandate.get("rights", []):
        blockers.append("OPERATION_OUTSIDE_MANDATE_RIGHTS")
    status = mandate.get("status")
    if status == "REVOKED" or mandate.get("revoked_at_utc"):
        blockers.append("MANDATE_REVOKED")
    elif status == "SUSPENDED" or mandate.get("suspended_at_utc"):
        blockers.append("MANDATE_SUSPENDED")
    elif status != "ACTIVE":
        blockers.append("MANDATE_NOT_ACTIVE")
    current = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    temporal_review = review_mandate_temporal_scope(mandate, now=current)
    blockers.extend(temporal_review.get("blockers", []))
    registration = mandate.get("registration") or {}
    if registration.get("registered") is not True or not registration.get("receipt"):
        blockers.append("MANDATE_REGISTRATION_RECEIPT_MISSING")
    if registration.get("c675_anchored") is not True:
        blockers.append("C675_MANDATE_STATE_ANCHOR_MISSING")
    if registration.get("c875_consumed") is not True:
        blockers.append("C875_MANDATE_STATE_NOT_CONSUMED")
    if mandate.get("parent_mandate_ref"):
        if not isinstance(parent_mandate, dict):
            blockers.append("PARENT_MANDATE_MISSING")
        else:
            if parent_mandate.get("mandate_id") != mandate.get("parent_mandate_ref"):
                blockers.append("PARENT_MANDATE_REFERENCE_MISMATCH")
            if parent_mandate.get("status") != "ACTIVE":
                blockers.append("PARENT_MANDATE_NOT_ACTIVE")
            if parent_mandate.get("status") == "REVOKED" or parent_mandate.get("revoked_at_utc"):
                blockers.append("PARENT_MANDATE_REVOKED")
            if parent_mandate.get("status") == "SUSPENDED" or parent_mandate.get("suspended_at_utc"):
                blockers.append("PARENT_MANDATE_SUSPENDED")
            parent_temporal_review = review_mandate_temporal_scope(
                mandate, parent=parent_mandate, now=current)
            blockers.extend(parent_temporal_review.get("blockers", []))
            parent_registration = parent_mandate.get("registration") or {}
            if parent_registration.get("registered") is not True or not parent_registration.get("receipt"):
                blockers.append("PARENT_MANDATE_REGISTRATION_MISSING")
            if parent_registration.get("c675_anchored") is not True:
                blockers.append("PARENT_MANDATE_C675_ANCHOR_MISSING")
            if parent_registration.get("c875_consumed") is not True:
                blockers.append("PARENT_MANDATE_C875_CONSUMPTION_MISSING")
            parent_rights = set(parent_mandate.get("rights", []))
            parent_delegable = set(parent_mandate.get("delegable_rights", []))
            if not set(mandate.get("rights", [])).issubset(parent_rights & parent_delegable):
                blockers.append("DERIVED_MANDATE_EXCEEDS_PARENT_DELEGABLE_RIGHTS")
    if isinstance(mandate.get("organization_binding"), dict):
        try:
            from scripts.obsidia_p1_authority_registry_extension_v1 import (
                review_mandate_organization_relationship,
            )
            relationship_review = review_mandate_organization_relationship(
                mandate, lifecycle=c655_lifecycle or {},
                current_evidence_reviews=organization_relation_evidence_reviews,
                now=current)
            if relationship_review.get("verified") is not True:
                blockers.append("ORGANIZATION_RELATION_NOT_CURRENTLY_VERIFIED")
        except Exception:
            blockers.append("ORGANIZATION_RELATION_REVIEW_UNAVAILABLE")
    if isinstance(parent_mandate, dict) and isinstance(parent_mandate.get("organization_binding"), dict):
        try:
            from scripts.obsidia_p1_authority_registry_extension_v1 import (
                review_mandate_organization_relationship,
            )
            parent_relationship_review = review_mandate_organization_relationship(
                parent_mandate, lifecycle=parent_c655_lifecycle or {},
                current_evidence_reviews=organization_relation_evidence_reviews,
                now=current)
            if parent_relationship_review.get("verified") is not True:
                blockers.append("PARENT_ORGANIZATION_RELATION_NOT_CURRENTLY_VERIFIED")
        except Exception:
            blockers.append("PARENT_ORGANIZATION_RELATION_REVIEW_UNAVAILABLE")
    proofs = proof_state or {}
    required_proofs = {
        "civil_identity_verified": "CIVIL_IDENTITY_UNVERIFIED",
        "key_possession_fresh": "FRESH_KEY_POSSESSION_MISSING",
        "identity_key_binding_verified": "IDENTITY_KEY_BINDING_MISSING",
        "revocation_current": "CURRENT_REVOCATION_STATUS_MISSING",
        "registry_chain_verified": "C655_C675_REGISTRY_CHAIN_UNVERIFIED",
        "operation_approval_verified": "OPERATION_APPROVAL_MISSING",
    }
    blockers.extend(reason for field, reason in required_proofs.items()
                    if proofs.get(field) is not True)
    return {
        "status": "HOLD" if blockers else "MANDATE_SCOPE_MATCH_NON_EXECUTING",
        "reason": blockers[0] if blockers else None,
        "blockers": blockers,
        "query": query,
        "mandate_id": mandate.get("mandate_id"),
        "eligible_for_kx108_evaluation": not blockers,
        "execution_authorized": False,
        "decision_authority": "KX108_ONLY",
        "authorizing": False,
    }


def prepare_constituent_signature_dossier(**kwargs: Any) -> dict[str, Any]:
    """Prepare Genesis signing bytes through the dedicated domain contract."""
    from scripts.obsidia_founder_constituent_signature_v1 import prepare_constituent_signature_dossier as prepare
    return prepare(**kwargs)


def import_constituent_signature(**kwargs: Any) -> dict[str, Any]:
    """Structurally import, but do not authenticate, a human signature package."""
    from scripts.obsidia_founder_constituent_signature_v1 import import_constituent_signature as import_signature
    return import_signature(**kwargs)


def verify_constituent_signature(**kwargs: Any) -> dict[str, Any]:
    """Verify a Genesis signature and produce a non-authorizing receipt."""
    from scripts.obsidia_founder_constituent_signature_v1 import verify_constituent_signature as verify
    return verify(**kwargs)
