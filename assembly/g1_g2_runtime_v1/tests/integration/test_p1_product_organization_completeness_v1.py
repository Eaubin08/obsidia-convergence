from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from obsidia_product_organization_completeness_v1 import (
    build_organization_completeness_profile,
)
from periphery.company_model_v0 import (
    company_model_snapshot_v0,
    company_node_v0,
    company_relation_v0,
    verify_company_model_snapshot_v0,
)

NOW = "2026-12-15T10:00:00+00:00"


def model(*, full: bool = False, role_link: bool = True):
    org = "org:synthetic"
    records = [company_node_v0(
        organization_id=org, record_id=org, kind="ORGANIZATION",
        claim_state="DECLARED", valid_at=NOW, provenance_refs=["fixture:org"],
    )]
    if full:
        for rid, kind in (("role:review", "TEAM_ROLE"),
                          ("tool:ledger", "TOOL_INSTANCE"),
                          ("process:review", "PROCESS"),
                          ("responsibility:review", "RESPONSIBILITY"),
                          ("source:policy", "SOURCE")):
            records.append(company_node_v0(
                organization_id=org, record_id=rid, kind=kind,
                claim_state="DECLARED", valid_at=NOW,
                provenance_refs=["fixture:org"],
            ))
    links = []
    if full and role_link:
        for idx, (source, target, relation) in enumerate((
            (org, "role:review", "HAS_ROLE"),
            (org, "tool:ledger", "USES_TOOL"),
            (org, "process:review", "OPERATES_PROCESS"),
            (org, "responsibility:review", "HAS_RESPONSIBILITY"),
            ("process:review", "source:policy", "HAS_SOURCE"),
        )):
            links.append(company_relation_v0(
                organization_id=org, relation_id=f"edge:{idx}",
                from_record_id=source, to_record_id=target,
                relation_kind=relation, claim_state="DECLARED", valid_at=NOW,
                provenance_refs=["fixture:org"],
            ))
    return company_model_snapshot_v0(org, records, links)


def test_minimal_valid_company_model_is_profiled_without_recognition():
    source = model()
    valid, reason = verify_company_model_snapshot_v0(source)
    result = build_organization_completeness_profile(source)
    assert valid and reason is None
    assert result["c1_verification"]["status"] == "STRUCTURALLY_VALID_UNAUTHENTICATED_CLAIMS"
    assert result["organization_reference"] == "org:synthetic"
    assert result["missing_elements"] == [
        {"item": "TEAM_ROLE", "status": "MISSING_FROM_SNAPSHOT", "required_by_c1": False},
        {"item": "RELATION", "status": "MISSING_FROM_SNAPSHOT", "required_by_c1": False},
    ]
    assert result["organization_recognized"] is False


def test_fuller_valid_model_reports_represented_claims_and_limits():
    result = build_organization_completeness_profile(model(full=True))
    assert result["c1_verification"]["hash_integrity"] == "RECOMPUTED_AND_VALID"
    assert len(result["present_elements"]) == 11
    assert result["missing_elements"] == []
    assert result["completeness_counts"]["represented_node_count"] == 6
    assert "ACTOR_IDENTITIES_AND_ASSIGNMENTS_NOT_REPRESENTED_BY_C1" in result["contract_limits"]


@pytest.mark.parametrize("bad", [None, [], "snapshot", {"schema": "wrong"}, {"schema": "OBSIDIA_V01_COMPANY_MODEL_V0"}])
def test_malformed_or_unknown_snapshot_returns_invalid_profile(bad):
    result = build_organization_completeness_profile(bad)
    assert result["c1_verification"]["status"] == "INVALID"
    assert result["dimensions_examined"] == []
    assert result["authority_granted"] is result["permission_granted"] is False


def test_invalid_unserializable_references_are_not_echoed():
    result = build_organization_completeness_profile({
        "schema": "OBSIDIA_V01_COMPANY_MODEL_V0",
        "organization_id": object(), "snapshot_hash": object(),
    })
    assert result["organization_reference"] is None
    assert result["snapshot_reference"] is None
    json.dumps(result, sort_keys=True)


def test_snapshot_hash_tampering_is_rejected():
    source = model()
    source["snapshot_hash"] = "0" * 64
    result = build_organization_completeness_profile(source)
    assert result["c1_verification"]["status"] == "INVALID"


def test_unknown_org_claim_is_not_promoted_to_recognized_identity():
    result = build_organization_completeness_profile(model())
    assert "ORGANIZATION_IDENTITY_AUTHENTICITY" in result["unknown_elements"]
    assert result["organization_recognized"] is False
    assert "INDEPENDENT_ORGANIZATION_IDENTITY_AND_REPRESENTATIVE_AUTHENTICATION" in result["external_proofs_required"]


def test_actor_orphan_is_reported_as_outside_contract_not_semantic_failure():
    result = build_organization_completeness_profile(model())
    actor_dimension = next(d for d in result["dimensions_examined"] if d["dimension"] == "C_ACTORS")
    assert actor_dimension["contract_support"] == "NOT_REPRESENTED"
    assert actor_dimension["status"] == "NOT_REPRESENTED"
    assert result["inconsistencies"] == []


def test_role_without_link_is_valid_when_c1_does_not_require_assignment():
    source = model(full=True, role_link=False)
    assert verify_company_model_snapshot_v0(source) == (True, None)
    result = build_organization_completeness_profile(source)
    assert result["c1_verification"]["status"] == "STRUCTURALLY_VALID_UNAUTHENTICATED_CLAIMS"
    assert result["inconsistencies"] == []


def test_dangling_relation_and_cross_organization_snapshot_are_rejected_natively():
    source = model()
    dangling = company_relation_v0(
        organization_id="org:synthetic", relation_id="edge:dangling",
        from_record_id="missing", to_record_id="org:synthetic",
        relation_kind="HAS_ROLE", claim_state="DECLARED", valid_at=NOW,
        provenance_refs=["fixture:org"],
    )
    source["relations"] = [{
        **dangling.__dict__, "provenance_refs": list(dangling.provenance_refs),
        "evidence_refs": list(dangling.evidence_refs),
    }]
    invalid_relation = build_organization_completeness_profile(source)
    assert invalid_relation["c1_verification"]["status"] == "INVALID"
    assert invalid_relation["invalid_relations"] == [
        "INVALID_RELATION_OR_SNAPSHOT_STRUCTURE_UNRESOLVED_BY_NATIVE_ERROR"
    ]
    other = company_node_v0(
        organization_id="org:other", record_id="org:other", kind="ORGANIZATION",
        claim_state="DECLARED", valid_at=NOW, provenance_refs=["fixture:other"],
    )
    mixed = model()
    mixed["nodes"].append({
        "schema": other.schema, "organization_id": other.organization_id,
        "record_id": other.record_id, "kind": other.kind,
        "claim_state": other.claim_state, "valid_at": other.valid_at,
        "provenance_refs": list(other.provenance_refs),
        "evidence_refs": list(other.evidence_refs),
        "verification": other.verification, "decision_authority": other.decision_authority,
        "allowed_to_decide": other.allowed_to_decide, "allowed_to_act": other.allowed_to_act,
        "node_hash": other.node_hash,
    })
    assert build_organization_completeness_profile(mixed)["c1_verification"]["status"] == "INVALID"


def test_duplicate_ids_and_invalid_references_are_refused_by_native_contract():
    with pytest.raises(ValueError, match="COMPANY_MODEL_ID_INVALID"):
        company_node_v0(organization_id="org:synthetic", record_id="bad id", kind="TEAM_ROLE",
                        claim_state="DECLARED", valid_at=NOW, provenance_refs=["fixture:org"])
    source = model()
    source["nodes"].append(copy.deepcopy(source["nodes"][0]))
    assert build_organization_completeness_profile(source)["c1_verification"]["status"] == "INVALID"
    with pytest.raises(ValueError, match="COMPANY_MODEL_REF_INVALID"):
        company_node_v0(organization_id="org:synthetic", record_id="role:1", kind="TEAM_ROLE",
                        claim_state="DECLARED", valid_at=NOW, provenance_refs=["invalid reference"])


def test_permission_and_mandate_fields_cannot_be_injected_as_authority():
    source = model()
    source["permission_granted"] = True
    source["mandate_activated"] = True
    result = build_organization_completeness_profile(source)
    assert result["c1_verification"]["status"] == "INVALID"
    assert result["permission_granted"] is False
    assert result["mandate_activated"] is False
    assert result["execution_authorized"] is False


def test_duplicate_or_invalid_relation_records_are_refused():
    source = model(full=True)
    source["relations"].append(copy.deepcopy(source["relations"][0]))
    assert build_organization_completeness_profile(source)["c1_verification"]["status"] == "INVALID"


def test_provenance_references_are_not_treated_as_external_proof():
    result = build_organization_completeness_profile(model())
    assert result["provenance"]["references_are_declarations_not_proofs"] is True
    assert result["unknown_elements"]
    assert result["external_proofs_required"]


def test_deterministic_hash_and_json_serialization():
    source = model(full=True)
    left = build_organization_completeness_profile(source)
    right = build_organization_completeness_profile(source)
    assert left == right
    assert len(left["profile_hash"]) == 64
    unsigned = {key: value for key, value in left.items() if key != "profile_hash"}
    from periphery.company_model_compat_v0 import canonical_hash
    assert left["profile_hash"] == canonical_hash(unsigned)
    json.dumps(left, sort_keys=True)


def test_inputs_are_not_mutated_and_profile_has_no_authorizing_output():
    source = model(full=True)
    before = copy.deepcopy(source)
    result = build_organization_completeness_profile(source)
    assert source == before
    assert all(result[key] is False for key in (
        "organization_recognized", "authority_granted", "permission_granted",
        "mandate_activated", "execution_authorized", "registry_mutated",
    ))
    assert not any(value in {"ALLOW", "ACT"} for value in _walk_strings(result))


def test_dimension_absent_non_applicable_and_not_supported_are_distinguished():
    result = build_organization_completeness_profile(model())
    dimensions = {d["dimension"]: d for d in result["dimensions_examined"]}
    assert dimensions["B_STRUCTURE"]["status"] == "NOT_APPLICABLE_OR_ABSENT"
    assert dimensions["C_ACTORS"]["status"] == "NOT_REPRESENTED"
    assert dimensions["A_ORGANIZATIONAL_IDENTITY"]["status"] == "PRESENT"
    assert result["completeness_counts"]["dimensions_with_represented_elements"]["denominator"] == 7


def _walk_strings(value):
    if isinstance(value, dict):
        for key, child in value.items():
            yield from _walk_strings(key)
            yield from _walk_strings(child)
    elif isinstance(value, (list, tuple)):
        for child in value:
            yield from _walk_strings(child)
    elif isinstance(value, str):
        yield value
