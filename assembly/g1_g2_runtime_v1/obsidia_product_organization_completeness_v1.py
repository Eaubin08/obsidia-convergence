"""Deterministic, read-only organizational completeness profile for Company Model C1.

This diagnostic reuses the native C1 snapshot verifier. It reports what C1
represents and what it cannot establish; it never recognizes an organization,
grants authority, activates a mandate, or authorizes execution.
"""
from __future__ import annotations

from typing import Any

from periphery.company_model_compat_v0 import canonical_hash
from periphery.company_model_v0 import (
    RELATIONS,
    SCHEMA,
    verify_company_model_snapshot_v0,
)

PROFILE_VERSION = "P1_PRODUCT_ORGANIZATION_COMPLETENESS_V1"
_DIMENSIONS = (
    ("A_ORGANIZATIONAL_IDENTITY", "PARTIAL", ("ORGANIZATION",), ()),
    ("B_STRUCTURE", "PARTIAL", ("TEAM_ROLE", "RESPONSIBILITY"), ("HAS_ROLE", "HAS_RESPONSIBILITY", "REPORTS_TO")),
    ("C_ACTORS", "NOT_REPRESENTED", (), ()),
    ("D_FUNCTIONS", "PARTIAL", ("TEAM_ROLE", "RESPONSIBILITY"), ("HAS_ROLE", "HAS_RESPONSIBILITY")),
    ("E_GOVERNANCE", "PARTIAL", ("TEAM_ROLE", "RESPONSIBILITY"), ("HAS_ROLE", "HAS_RESPONSIBILITY")),
    ("F_INFRASTRUCTURE", "PARTIAL", ("TOOL_INSTANCE", "PROCESS", "DEPENDENCY", "SOURCE", "DOMAIN_BINDING"), ("USES_TOOL", "OPERATES_PROCESS", "DEPENDS_ON", "HAS_SOURCE", "BINDS_DOMAIN")),
    ("G_COHERENCE", "PARTIAL", (), tuple(sorted(RELATIONS))),
    ("H_PROVENANCE", "PARTIAL", (), ()),
)


def build_organization_completeness_profile(
    company_model_snapshot: Any,
) -> dict[str, Any]:
    """Build a stable diagnostic profile without mutating its C1 input.

    The native verifier is authoritative only for C1 structural and hash
    constraints. A passing result does not authenticate claim sources or
    establish organizational truth.
    """
    supplied_org = (company_model_snapshot.get("organization_id")
                    if type(company_model_snapshot) is dict else None)
    supplied_snapshot_ref = (company_model_snapshot.get("snapshot_hash")
                             if type(company_model_snapshot) is dict else None)
    supplied_org = supplied_org if _safe_text(supplied_org, limit=128) else None
    supplied_snapshot_ref = supplied_snapshot_ref if _safe_text(supplied_snapshot_ref, limit=64) else None
    try:
        verified, failure = verify_company_model_snapshot_v0(company_model_snapshot)
    except Exception:
        verified, failure = False, "COMPANY_MODEL_VERIFICATION_FAILED"

    if not verified:
        invalid_relations = ([failure] if failure and "RELATION" in failure else [])
        if (not invalid_relations and failure == "COMPANY_MODEL_VERIFICATION_FAILED"
                and type(company_model_snapshot) is dict
                and company_model_snapshot.get("relations")):
            invalid_relations = ["INVALID_RELATION_OR_SNAPSHOT_STRUCTURE_UNRESOLVED_BY_NATIVE_ERROR"]
        inconsistencies = ([failure] if failure and not invalid_relations else [])
        result: dict[str, Any] = {
            "schema": PROFILE_VERSION,
            "profile_version": PROFILE_VERSION,
            "organization_reference": supplied_org,
            "snapshot_reference": supplied_snapshot_ref,
            "c1_verification": {"status": "INVALID", "reason": failure},
            "dimensions_examined": [],
            "present_elements": [],
            "missing_elements": [],
            "unknown_elements": ["ORGANIZATION_AUTHENTICITY", "ORGANIZATIONAL_TRUTH"],
            "inconsistencies": inconsistencies,
            "invalid_relations": invalid_relations,
            "contract_limits": ["C1_SNAPSHOT_INVALID_NO_CONTENT_DIAGNOSIS"],
            "external_proofs_required": ["AUTHENTICATED_ORGANIZATION_IDENTITY", "AUTHENTICATED_SOURCE_PROVENANCE"],
            "documentary_recommendations": ["PROVIDE_A_VALID_C1_SNAPSHOT_BEFORE_DIAGNOSTIC"],
            "provenance": {"contract": SCHEMA, "verification_method": "NATIVE_C1_SNAPSHOT_VERIFIER"},
            "completeness_counts": {"verified_dimensions": {"numerator": 0, "denominator": 0}},
            **_non_authorizing_guarantees(),
        }
        return _seal(result)

    model = company_model_snapshot
    nodes = model["nodes"]
    relations = model["relations"]
    node_by_id = {node["record_id"]: node for node in nodes}
    present_elements = []
    for node in nodes:
        present_elements.append({
            "element_type": "NODE", "id": node["record_id"], "kind": node["kind"],
            "claim_state": node["claim_state"], "verification": node["verification"],
            "provenance_references": list(node["provenance_refs"]),
            "evidence_references": list(node["evidence_refs"]),
        })
    for relation in relations:
        present_elements.append({
            "element_type": "RELATION", "id": relation["relation_id"],
            "kind": relation["relation_kind"], "from": relation["from_record_id"],
            "to": relation["to_record_id"], "claim_state": relation["claim_state"],
            "verification": relation["verification"],
            "provenance_references": list(relation["provenance_refs"]),
            "evidence_references": list(relation["evidence_refs"]),
        })
    present_elements.sort(key=lambda item: (item["element_type"], item["id"]))

    dimensions = []
    for name, support, kinds, rel_kinds in _DIMENSIONS:
        matched_nodes = [item for item in nodes if item["kind"] in kinds]
        matched_relations = [item for item in relations if item["relation_kind"] in rel_kinds]
        represented_count = len(matched_nodes) + len(matched_relations)
        if name == "H_PROVENANCE":
            represented_count = sum(bool(item["provenance_refs"]) for item in nodes + relations)
        dimensions.append({
            "dimension": name,
            "contract_support": support,
            "status": "PRESENT" if represented_count else ("NOT_APPLICABLE_OR_ABSENT" if support != "NOT_REPRESENTED" else "NOT_REPRESENTED"),
            "represented_kinds": list(kinds),
            "represented_relation_kinds": list(rel_kinds),
            "present_count": represented_count,
            "claim_state_counts": _claim_state_counts(matched_nodes, matched_relations),
            "verification_scope": "C1_STRUCTURE_AND_UNKEYED_HASH_INTEGRITY_ONLY",
        })

    missing = []
    if not any(n["kind"] == "TEAM_ROLE" for n in nodes):
        missing.append({"item": "TEAM_ROLE", "status": "MISSING_FROM_SNAPSHOT", "required_by_c1": False})
    if not relations:
        missing.append({"item": "RELATION", "status": "MISSING_FROM_SNAPSHOT", "required_by_c1": False})
    unknown = ["ORGANIZATION_IDENTITY_AUTHENTICITY", "CLAIM_TRUTH", "PROVENANCE_AUTHENTICITY", "EVIDENCE_AUTHENTICITY"]
    limits = [
        "ACTOR_IDENTITIES_AND_ASSIGNMENTS_NOT_REPRESENTED_BY_C1",
        "APPLICATION_USERS_AND_PROVIDER_IDENTITIES_NOT_REPRESENTED_BY_C1",
        "SOFTWARE_PERMISSIONS_NOT_REPRESENTED_AS_OBSIDIA_AUTHORITY",
        "MANDATE_CANDIDACY_ACTIVATION_AND_REVOCATION_NOT_REPRESENTED_BY_C1",
        "UNKEYED_HASHES_ESTABLISH_INTEGRITY_NOT_AUTHENTICITY_OR_LEGITIMACY",
        "NO_DOMAIN_RULES_FOR_HIERARCHY_CYCLES_OR_CROSS_ORGANIZATION_RELATIONS_IN_C1",
    ]
    external = [
        "INDEPENDENT_ORGANIZATION_IDENTITY_AND_REPRESENTATIVE_AUTHENTICATION",
        "SOURCE_AND_EVIDENCE_AUTHENTICITY_VERIFICATION",
        "ACTOR_IDENTITY_AND_ASSIGNMENT_AUTHENTICATION_IF_NEEDED",
        "SEPARATE_AUTHORITY_AND_MANDATE_PROOF_IF_NEEDED",
    ]
    recommendations = [
        "DOCUMENT_AUTHENTICATED_SOURCE_AND_EVIDENCE_PROVENANCE_OUTSIDE_C1",
        "USE_SEPARATE_GOVERNED_CONTRACTS_FOR_ACTORS_ASSIGNMENTS_AND_MANDATES",
    ]
    result = {
        "schema": PROFILE_VERSION,
        "profile_version": PROFILE_VERSION,
        "organization_reference": model["organization_id"],
        "snapshot_reference": model["snapshot_hash"],
        "c1_verification": {
            "status": "STRUCTURALLY_VALID_UNAUTHENTICATED_CLAIMS",
            "native_verifier": "verify_company_model_snapshot_v0",
            "contract": SCHEMA,
            "organization_reference_matches_snapshot": True,
            "hash_integrity": "RECOMPUTED_AND_VALID",
            "organization_recognized": False,
        },
        "dimensions_examined": dimensions,
        "present_elements": present_elements,
        "missing_elements": missing,
        "unknown_elements": unknown,
        "inconsistencies": [],
        "invalid_relations": [],
        "provenance": {
            "contract": SCHEMA,
            "claim_states": _claim_state_counts(nodes, relations),
            "references_are_declarations_not_proofs": True,
            "native_structural_verification": "PASS",
        },
        "contract_limits": limits,
        "external_proofs_required": external,
        "documentary_recommendations": recommendations,
        "completeness_counts": {
            "represented_node_count": len(nodes),
            "represented_relation_count": len(relations),
            "dimensions_with_represented_elements": {
                "numerator": sum(d["present_count"] > 0 for d in dimensions),
                "denominator": sum(d["contract_support"] != "NOT_REPRESENTED" for d in dimensions),
            },
        },
        **_non_authorizing_guarantees(),
    }
    return _seal(result)


def _claim_state_counts(nodes: list[dict], relations: list[dict]) -> dict[str, int]:
    items = list(nodes) + list(relations)
    return {state: sum(item["claim_state"] == state for item in items)
            for state in ("DECLARED", "OBSERVED_CLAIM", "TESTED_CLAIM", "PROVEN_CLAIM")}


def _safe_text(value: Any, *, limit: int) -> bool:
    if type(value) is not str or len(value) > limit:
        return False
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _non_authorizing_guarantees() -> dict[str, bool]:
    return {
        "organization_recognized": False,
        "authority_granted": False,
        "permission_granted": False,
        "mandate_activated": False,
        "execution_authorized": False,
        "registry_mutated": False,
        "decision_authority": "KX108_ONLY",
    }


def _seal(result: dict[str, Any]) -> dict[str, Any]:
    result["profile_hash"] = canonical_hash(result)
    return result


__all__ = ["build_organization_completeness_profile"]
