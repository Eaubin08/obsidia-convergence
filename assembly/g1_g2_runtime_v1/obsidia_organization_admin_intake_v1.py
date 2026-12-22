"""Read-only organization intake composed from existing P1 Company Model organs.

This module validates the existing C1 claim graph, routes it through Product 1
structural IR, and optionally prepares a bounded organizational-role mandate
with the existing constitutional consumer. It never registers, anchors,
resolves or activates an authority.
"""
from __future__ import annotations

from typing import Any

from obsidia_product_structural_router_v1 import translate_product_input
from periphery.company_model_v0 import verify_company_model_snapshot_v0


def intake_organization(*, company_model: dict[str, Any], source_ref: str,
                         role_mandate_request: dict[str, Any] | None = None
                         ) -> dict[str, Any]:
    valid, reason = verify_company_model_snapshot_v0(company_model)
    if not valid:
        return _hold("COMPANY_MODEL_REJECTED", detail=reason)
    routed = translate_product_input(source_format="COMPANY_MODEL_V0",
                                     source=company_model, source_ref=source_ref)
    if routed.get("status") != "STRUCTURAL_TRANSLATION_CANDIDATE":
        return _hold("PRODUCT_STRUCTURAL_ROUTER_REFUSED",
                     router_result=routed)

    nodes = company_model["nodes"]
    relations = company_model["relations"]
    claims_by_state = {state: sum(n["claim_state"] == state for n in nodes)
                       + sum(e["claim_state"] == state for e in relations)
                       for state in ("DECLARED", "OBSERVED_CLAIM",
                                     "TESTED_CLAIM", "PROVEN_CLAIM")}
    graph = {
        "organization_id": company_model["organization_id"],
        "snapshot_hash": company_model["snapshot_hash"],
        "node_count": len(nodes), "relation_count": len(relations),
        "roles_declared": sorted(n["record_id"] for n in nodes
                                 if n["kind"] == "TEAM_ROLE"),
        "claim_counts": claims_by_state,
        "declared_authority_recognized": False,
        "software_permissions_promoted": False,
        "canonical_truth": False,
    }
    mandate_result = None
    if role_mandate_request is not None:
        if type(role_mandate_request) is not dict:
            mandate_result = _hold("ROLE_MANDATE_REQUEST_INVALID")
        else:
            from scripts.obsidia_constitutional_jurisdiction_v1 import (
                prepare_company_role_mandate_candidate,
            )
            try:
                mandate_result = prepare_company_role_mandate_candidate(
                    company_model_snapshot=company_model,
                    **role_mandate_request)
            except TypeError as exc:
                mandate_result = _hold("ROLE_MANDATE_REQUEST_FIELDS_INVALID",
                                       detail=str(exc))

    status = ("ORGANIZATION_CLAIM_GRAPH_READY" if mandate_result is None else
              mandate_result.get("status", "HOLD"))
    return {
        "schema": "OBSIDIA_P1_ORGANIZATION_ADMIN_INTAKE_V1",
        "status": status,
        "structural_translation": routed,
        "organization_claim_graph": graph,
        "role_mandate_preparation": mandate_result,
        "recognition": "NOT_PERFORMED",
        "missing_or_external_dependencies": [
            "IDENTITY_AND_ASSIGNMENT_AUTHENTICATION",
            "C655_REGISTRATION_BY_QUALIFIED_AUTHORITY",
            "C675_INDEPENDENT_ANCHOR_WHERE_REQUIRED",
            "C875_CONTEXTUAL_RESOLUTION_WHERE_REQUIRED",
        ],
        "not_inferred_or_not_represented_as_company_model_kinds": [
            "NATURAL_OR_SERVICE_ACTOR_IDENTITY",
            "EMPLOYMENT_OR_ROLE_ASSIGNMENT_AUTHENTICITY",
            "SOFTWARE_PERMISSION_AS_OBSIDIA_MANDATE",
            "INDEPENDENT_DELEGATION_AUTHORITY",
            "JURISDICTIONAL_COMPETENCE",
        ],
        "decision_authority": "KX108_ONLY",
        "readonly": True,
        "allowed_to_decide": False,
        "allowed_to_act": False,
        "execution_authorized": False,
        "target_mutated": False,
        "c655_registered": False,
        "c675_anchored": False,
        "c875_consumed": False,
        "permission_active": False,
    }


def _hold(reason: str, **fields: Any) -> dict[str, Any]:
    return {"schema": "OBSIDIA_P1_ORGANIZATION_ADMIN_INTAKE_V1",
            "status": "HOLD", "reason": reason,
            "decision_authority": "KX108_ONLY", "readonly": True,
            "allowed_to_decide": False, "allowed_to_act": False,
            "execution_authorized": False, "target_mutated": False,
            "c655_registered": False, "c675_anchored": False,
            "c875_consumed": False, "permission_active": False, **fields}


__all__ = ["intake_organization"]
