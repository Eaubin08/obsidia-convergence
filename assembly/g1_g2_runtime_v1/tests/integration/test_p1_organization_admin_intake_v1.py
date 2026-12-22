from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from obsidia_organization_admin_intake_v1 import intake_organization
from periphery.company_model_v0 import (
    company_model_snapshot_v0, company_node_v0, company_relation_v0,
)


NOW = "2026-12-14T12:00:00+00:00"


def _model(*, roles=("role:review",), extra_relations=()):
    org = "org:acme"
    nodes = [company_node_v0(
        organization_id=org, record_id=org, kind="ORGANIZATION",
        claim_state="DECLARED", valid_at=NOW, provenance_refs=["client:hr"],
    )]
    nodes += [company_node_v0(
        organization_id=org, record_id=role, kind="TEAM_ROLE",
        claim_state="DECLARED", valid_at=NOW, provenance_refs=["client:hr"],
    ) for role in roles]
    relations = [company_relation_v0(
        organization_id=org, relation_id=f"edge:{role}", from_record_id=org,
        to_record_id=role, relation_kind="HAS_ROLE", claim_state="DECLARED",
        valid_at=NOW, provenance_refs=["client:hr"],
    ) for role in roles]
    relations.extend(extra_relations)
    return company_model_snapshot_v0(org, nodes, relations)


def test_declared_org_and_multiple_roles_route_into_ir_without_recognition():
    result = intake_organization(company_model=_model(roles=("role:a", "role:b")),
                                 source_ref="client:organization:acme")
    assert result["status"] == "ORGANIZATION_CLAIM_GRAPH_READY"
    assert result["organization_claim_graph"]["roles_declared"] == ["role:a", "role:b"]
    assert result["organization_claim_graph"]["declared_authority_recognized"] is False
    assert result["recognition"] == "NOT_PERFORMED"
    assert result["structural_translation"]["capability"]["adapter"] == "COMPANY_MODEL_C1_V0"
    assert result["allowed_to_act"] is False
    assert result["c655_registered"] is result["c675_anchored"] is False
    assert result["c875_consumed"] is result["permission_active"] is False


def test_partial_org_is_retained_as_partial_claim_graph():
    result = intake_organization(company_model=_model(roles=()),
                                 source_ref="client:organization:partial")
    assert result["status"] == "ORGANIZATION_CLAIM_GRAPH_READY"
    assert result["organization_claim_graph"]["node_count"] == 1
    assert result["organization_claim_graph"]["roles_declared"] == []


def test_cross_tenant_permission_injection_or_tampered_snapshot_is_held():
    model = _model()
    model["allowed_to_act"] = True
    result = intake_organization(company_model=model,
                                 source_ref="client:organization:tampered")
    assert result["status"] == "HOLD"
    assert result["reason"] == "COMPANY_MODEL_REJECTED"
    with pytest.raises(ValueError, match="COMPANY_MODEL_KIND_OR_STATE_INVALID"):
        company_node_v0(organization_id="org:acme", record_id="permission:admin",
                        kind="PERMISSION", claim_state="DECLARED", valid_at=NOW,
                        provenance_refs=["client:software"])


@pytest.mark.parametrize("parent_status", ["EXPIRED", "REVOKED"])
def test_expired_or_revoked_parent_mandate_holds_role_mandate(parent_status):
    result = intake_organization(
        company_model=_model(), source_ref="client:organization:acme",
        role_mandate_request={
            "organization_ref": "org:acme", "role_record_id": "role:review",
            "holder_ref": "actor:alice", "assignment_ref": "assignment:1",
            "mandate_id": "mandate:alice", "function": "review",
            "jurisdiction": "jurisdiction:eu", "rights": ["read"],
            "duties": ["record-source"], "limits": ["no-write"],
            "parent_mandate": {
                "schema": "OBSIDIA_INTERNAL_AUTHORITY_MANDATE_CANDIDATE_V1",
                "mandate_id": "parent:org", "holder": "org:acme",
                "jurisdiction": "jurisdiction:eu", "status": parent_status,
            },
            "declaration_sha256": "a" * 64, "evidence_refs": ["client:evidence:1"],
        })
    assert result["status"] == "HOLD"
    assert result["role_mandate_preparation"]["reason"] == \
        "COMPANY_ROLE_PARENT_MANDATE_NOT_EFFECTIVE"
    assert result["execution_authorized"] is False


def test_incompatible_or_conflicting_relations_are_preserved_not_resolved():
    org = "org:acme"
    nodes = [company_node_v0(organization_id=org, record_id=org,
                            kind="ORGANIZATION", claim_state="DECLARED",
                            valid_at=NOW, provenance_refs=["client:hr"])]
    nodes += [company_node_v0(organization_id=org, record_id=f"role:{n}",
                             kind="TEAM_ROLE", claim_state="DECLARED",
                             valid_at=NOW, provenance_refs=["client:hr"])
              for n in ("a", "b")]
    edges = [company_relation_v0(
        organization_id=org, relation_id=f"edge:{n}", from_record_id=org,
        to_record_id=f"role:{n}", relation_kind="HAS_ROLE", claim_state="DECLARED",
        valid_at=NOW, provenance_refs=["client:hr"])
        for n in ("a", "b")]
    model = company_model_snapshot_v0(org, nodes, edges)
    result = intake_organization(company_model=model, source_ref="client:hr:conflicting")
    assert result["organization_claim_graph"]["roles_declared"] == ["role:a", "role:b"]
    assert result["recognition"] == "NOT_PERFORMED"
    assert result["missing_or_external_dependencies"]
