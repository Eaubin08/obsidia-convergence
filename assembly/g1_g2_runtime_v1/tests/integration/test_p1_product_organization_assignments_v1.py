from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from obsidia_product_organization_assignments_v1 import (
    actors_for_function,
    assignments_at,
    build_organization_actor_assignment_extension,
    build_organization_actor_assignment_profile,
    declared_responsibilities,
    functions_for_actor,
    incomplete_assignments,
    list_declared_actors,
    prepare_assignment_mandate_candidate,
    resources_for_actor,
)
from periphery.company_model_v0 import (
    company_model_snapshot_v0,
    company_node_v0,
    company_relation_v0,
)
from scripts.obsidia_founder_genesis_candidate_v1 import prepare_authority_mandate

NOW = "2026-06-15T12:00:00+00:00"
START = "2026-01-01T00:00:00+00:00"
END = "2027-01-01T00:00:00+00:00"


def c1(org="org:alpha", roles=("role:review", "role:finance", "role:operations")):
    nodes = [company_node_v0(
        organization_id=org, record_id=org, kind="ORGANIZATION",
        claim_state="DECLARED", valid_at=START, provenance_refs=["fixture:org"],
    )]
    for role in roles:
        nodes.append(company_node_v0(
            organization_id=org, record_id=role, kind="TEAM_ROLE",
            claim_state="DECLARED", valid_at=START, provenance_refs=["fixture:org"],
        ))
    for ref, kind in (("responsibility:review", "RESPONSIBILITY"),
                      ("tool:ledger", "TOOL_INSTANCE"),
                      ("process:triage", "PROCESS"),
                      ("source:policy", "SOURCE")):
        nodes.append(company_node_v0(
            organization_id=org, record_id=ref, kind=kind,
            claim_state="DECLARED", valid_at=START, provenance_refs=["fixture:org"],
        ))
    relations = []
    targets = [(role, "HAS_ROLE") for role in roles]
    targets += [("responsibility:review", "HAS_RESPONSIBILITY"),
                ("tool:ledger", "USES_TOOL"), ("process:triage", "OPERATES_PROCESS"),
                ("source:policy", "HAS_SOURCE")]
    for i, (target, kind) in enumerate(targets):
        relations.append(company_relation_v0(
            organization_id=org, relation_id=f"edge:{i}", from_record_id=org,
            to_record_id=target, relation_kind=kind, claim_state="DECLARED",
            valid_at=START, provenance_refs=["fixture:org"],
        ))
    return company_model_snapshot_v0(org, nodes, relations)


def actor(ref, kind="NATURAL_PERSON", relationships=("EMPLOYMENT",)):
    return {"actor_ref": ref, "actor_kind": kind, "identity_ref": f"identity:{ref.split(':')[-1]}",
            "identity_status": "DECLARED", "organization_relationships": list(relationships),
            "claim_state": "DECLARED", "provenance_refs": [f"fixture:{ref}"],
            "evidence_refs": [f"evidence:{ref}"]}


def assignment(ref, actor_ref="actor:alice", *, org="org:alpha", function="function:review",
               role="role:review", unit="unit:operations", responsibilities=("responsibility:review",),
               resources=("tool:ledger",), status="DECLARED_ACTIVE", start=START, end=END,
               validity_kind="FIXED_TERM", extra=None):
    row = {"assignment_ref": ref, "organization_ref": org, "actor_ref": actor_ref,
           "function_ref": function, "role_record_id": role, "unit_ref": unit,
           "responsibility_refs": list(responsibilities), "resource_refs": list(resources),
           "mission_ref": None, "contract_ref": None,
           "organization_relationship_kind": "EMPLOYMENT", "scope_refs": ["scope:alpha"],
           "mandate_ref": None, "declaration_sha256": "a" * 64,
           "claim_state": "DECLARED", "lifecycle_state": status,
           "valid_from_utc": start, "expires_utc": end, "validity_kind": validity_kind,
           "temporal_basis_refs": ["policy:synthetic-time"],
           "provenance_refs": [f"fixture:{ref}"], "evidence_refs": [f"evidence:{ref}"]}
    if extra:
        row.update(extra)
    return row


def extension(snapshot=None, *, actors=None, assignments=None, **extra):
    snapshot = snapshot or c1()
    return build_organization_actor_assignment_extension(
        company_model_snapshot=snapshot,
        actors=actors if actors is not None else [actor("actor:alice")],
        units=extra.pop("units", [{"unit_ref": "unit:operations", "unit_kind": "TEAM",
                                   "owner_organization_ref": snapshot["organization_id"],
                                   "provenance_refs": ["fixture:unit"], "evidence_refs": ["evidence:unit"]}]),
        responsibilities=extra.pop("responsibilities", [{"responsibility_ref": "responsibility:review",
                                 "responsibility_kind": "VALIDATION", "description_ref": "description:review",
                                 "scope_refs": ["scope:alpha"], "provenance_refs": ["fixture:responsibility"],
                                 "evidence_refs": ["evidence:responsibility"]}]),
        assignments=assignments if assignments is not None else [assignment("assignment:alice")],
        resources=extra.pop("resources", []),
        relations=extra.pop("relations", []),
        expected_functions=extra.pop("expected_functions", []),
        **extra,
    )


def profile(ext=None, snapshot=None, at=NOW):
    snapshot = snapshot or c1()
    ext = ext or extension(snapshot)
    return build_organization_actor_assignment_profile(
        company_model_snapshot=snapshot, actor_assignment_extension=ext,
        reference_time_utc=at,
    )


def test_additive_profile_reuses_build01_and_keeps_c1_snapshot_unchanged():
    source = c1()
    before = copy.deepcopy(source)
    build01 = profile(extension(source), source)["build01_organization_profile"]
    composed = profile(extension(source), source)
    assert composed["organization_reference"] == source["organization_id"]
    assert composed["company_model_snapshot_reference"] == source["snapshot_hash"]
    assert composed["build01_organization_profile"] == build01
    assert source == before
    assert composed["identity_authenticated"] is False


def test_actor_kinds_and_professional_relationship_are_separate():
    snapshot = c1()
    actors = [actor("actor:alice", "NATURAL_PERSON", ("EMPLOYMENT", "EXECUTIVE")),
              actor("actor:company", "LEGAL_PERSON", ("PROVIDER_CONTRACT",)),
              actor("actor:agent", "AI_AGENT", ("PROVIDER_CONTRACT",)),
              actor("actor:service", "SERVICE_ACCOUNT", ("UNKNOWN",)),
              actor("actor:software", "SOFTWARE", ("EXTERNAL",)),
              actor("actor:unknown", "UNKNOWN", ("UNKNOWN",))]
    ext = extension(snapshot, actors=actors, assignments=[])
    result = profile(ext, snapshot)
    assert result["status"] == "DIAGNOSTIC_READY"
    assert {row["actor_kind"] for row in result["actors"]} == {
        "NATURAL_PERSON", "LEGAL_PERSON", "AI_AGENT", "SERVICE_ACCOUNT", "SOFTWARE", "UNKNOWN"
    }
    alice = next(row for row in result["actors"] if row["actor_ref"] == "actor:alice")
    assert "EXECUTIVE" in alice["organization_relationships"]
    assert result["identity_authenticated"] is False


def test_multiple_functions_per_actor_and_multiple_actors_per_function_queries():
    snapshot = c1()
    ext = extension(snapshot, actors=[actor("actor:alice"), actor("actor:bob")], assignments=[
        assignment("assignment:a-review", "actor:alice", function="function:review"),
        assignment("assignment:a-finance", "actor:alice", function="function:finance", role="role:finance"),
        assignment("assignment:b-review", "actor:bob", function="function:review"),
    ])
    result = profile(ext, snapshot)
    assert result["status"] == "DIAGNOSTIC_READY"
    assert functions_for_actor(result, "actor:alice") == ["function:finance", "function:review"]
    assert actors_for_function(result, "function:review") == ["actor:alice", "actor:bob"]
    assert len(list_declared_actors(result, organization_ref="org:alpha")) == 2
    assert list_declared_actors(result, organization_ref="org:other") == []


def test_responsibility_unit_resource_and_c1_role_relations_are_queryable():
    snapshot = c1()
    ext = extension(snapshot)
    result = profile(ext, snapshot)
    assert declared_responsibilities(result, actor_ref="actor:alice")[0]["responsibility_ref"] == "responsibility:review"
    assert resources_for_actor(result, "actor:alice") == ["tool:ledger"]
    assert result["assignments"][0]["unit_ref"] == "unit:operations"
    assert result["assignments"][0]["role_record_id"] == "role:review"


def test_explicit_function_coverage_only_warns_when_no_actor_is_present():
    snapshot = c1()
    ext = extension(snapshot, assignments=[], expected_functions=[
        {"function_ref": "function:uncovered", "coverage_expected": True,
         "provenance_refs": ["fixture:coverage"]},
        {"function_ref": "function:optional", "coverage_expected": False,
         "provenance_refs": ["fixture:coverage"]},
    ])
    result = profile(ext, snapshot)
    assert result["status"] == "DIAGNOSTIC_READY"
    inventory = {row["function_ref"]: row for row in result["functions"]}
    assert inventory["function:uncovered"]["coverage_status"] == "NO_ACTOR_DECLARED"
    assert inventory["function:optional"]["coverage_status"] == "NOT_ASSESSED"
    assert any(d["code"] == "EXPECTED_FUNCTION_WITHOUT_IN_EFFECT_ACTOR" for d in result["diagnostics"])


def test_orphan_actor_role_unit_responsibility_and_resource_are_distinguished():
    snapshot = c1()
    bad = assignment("assignment:orphan", "actor:missing", role="role:missing", unit="unit:missing",
                     responsibilities=("responsibility:missing",), resources=("resource:missing",))
    result = profile(extension(snapshot, assignments=[bad]), snapshot)
    codes = {d["code"] for d in result["diagnostics"]}
    assert {"ASSIGNMENT_ACTOR_ORPHAN", "ROLE_REFERENCE_UNKNOWN", "UNIT_REFERENCE_UNKNOWN",
            "RESPONSIBILITY_REFERENCE_UNKNOWN", "RESOURCE_REFERENCE_UNKNOWN"} <= codes
    assert incomplete_assignments(result)[0]["assignment_ref"] == "assignment:orphan"


def test_unknown_actor_and_function_are_reported_without_inventing_requirements():
    snapshot = c1()
    row = assignment("assignment:unknown", actor_ref=None, function=None, role=None,
                     responsibilities=(), resources=(), status="UNKNOWN", start=None, end=None,
                     validity_kind=None)
    result = profile(extension(snapshot, assignments=[row]), snapshot)
    codes = {d["code"] for d in result["diagnostics"]}
    assert "ASSIGNMENT_ACTOR_UNKNOWN" in codes
    assert "ASSIGNMENT_FUNCTION_AND_ROLE_UNKNOWN" in codes
    assert result["status"] == "DIAGNOSTIC_READY"


def test_temporal_statuses_use_explicit_reference_time():
    snapshot = c1()
    rows = [
        assignment("assignment:current"),
        assignment("assignment:future", start="2027-01-01T00:00:00+00:00", end="2028-01-01T00:00:00+00:00"),
        assignment("assignment:expired", start="2024-01-01T00:00:00+00:00", end="2025-01-01T00:00:00+00:00"),
        assignment("assignment:suspended", status="SUSPENDED_DECLARED"),
        assignment("assignment:revoked", status="REVOKED_DECLARED"),
        assignment("assignment:unknown", status="UNKNOWN"),
        assignment("assignment:inverted", start=END, end=START),
        assignment("assignment:indefinite", end=None, validity_kind="INDEFINITE"),
    ]
    ext = extension(snapshot, assignments=rows)
    result = profile(ext, snapshot)
    statuses = {row["assignment_ref"]: row["temporal_status"] for row in result["assignments"]}
    assert statuses == {
        "assignment:current": "IN_EFFECT_AS_DECLARED", "assignment:future": "FUTURE",
        "assignment:expired": "EXPIRED", "assignment:suspended": "SUSPENDED_DECLARED",
        "assignment:revoked": "REVOKED_DECLARED", "assignment:unknown": "UNKNOWN",
        "assignment:inverted": "INVALID_INTERVAL", "assignment:indefinite": "IN_EFFECT_AS_DECLARED",
    }
    assert [row["assignment_ref"] for row in assignments_at(result, NOW)] == [
        "assignment:current", "assignment:indefinite"
    ]


def test_temporal_boundaries_and_reference_time_validation_are_explicit():
    snapshot = c1()
    ext = extension(snapshot, assignments=[assignment("assignment:boundary")])
    result = profile(ext, snapshot, at=END)
    assert result["assignments"][0]["temporal_status"] == "EXPIRED"
    naive = build_organization_actor_assignment_profile(
        company_model_snapshot=snapshot, actor_assignment_extension=ext,
        reference_time_utc="2026-06-15T12:00:00",
    )
    assert naive["status"] == "INVALID"
    assert naive["diagnostics"][0]["code"] == "REFERENCE_TIME_INVALID"


def test_invalid_interval_and_status_are_diagnosed():
    snapshot = c1()
    row = assignment("assignment:invalid", extra={"validity_kind": "FIXED_TERM", "expires_utc": "bad"})
    result = profile(extension(snapshot, assignments=[row]), snapshot)
    assert any(d["code"] == "ASSIGNMENT_INTERVAL_INVALID" for d in result["diagnostics"])


def test_separate_organizations_do_not_share_actor_or_resource_views():
    left = c1("org:left")
    right = c1("org:right")
    ext_left = extension(left, actors=[actor("actor:left")], assignments=[assignment(
        "assignment:left", "actor:left", org="org:left")])
    ext_right = extension(right, actors=[actor("actor:right")], assignments=[assignment(
        "assignment:right", "actor:right", org="org:right")])
    left_profile = profile(ext_left, left)
    right_profile = profile(ext_right, right)
    assert [a["actor_ref"] for a in left_profile["actors"]] == ["actor:left"]
    assert [a["actor_ref"] for a in right_profile["actors"]] == ["actor:right"]
    assert list_declared_actors(left_profile, organization_ref="org:right") == []
    cross = profile(ext_left, right)
    assert cross["status"] == "INVALID"
    assert cross["actors"] == []


def test_cross_organization_assignment_and_owned_resource_are_flagged():
    snapshot = c1()
    ext = extension(snapshot, assignments=[assignment("assignment:cross", org="org:other")],
                    resources=[{"resource_ref": "resource:foreign", "resource_kind": "API",
                                "owner_organization_ref": "org:other", "provenance_refs": ["fixture:foreign"]}])
    result = profile(ext, snapshot)
    codes = {d["code"] for d in result["diagnostics"]}
    assert "ASSIGNMENT_ORGANIZATION_MISMATCH" in codes
    assert "CROSS_ORGANIZATION_REFERENCE_UNJUSTIFIED" in codes
    assert result["organization_recognized"] is False


def test_relationship_cycles_are_only_rejected_for_explicit_unit_parent_semantics():
    snapshot = c1()
    units = [{"unit_ref": ref, "unit_kind": "TEAM", "provenance_refs": [f"fixture:{ref}"]}
             for ref in ("unit:operations", "unit:finance")]
    unit_cycle = [
        {"relation_ref": "relation:p1", "organization_ref": "org:alpha",
         "relation_kind": "UNIT_PARENT_OF_UNIT", "from_ref": "unit:operations", "to_ref": "unit:finance"},
        {"relation_ref": "relation:p2", "organization_ref": "org:alpha",
         "relation_kind": "UNIT_PARENT_OF_UNIT", "from_ref": "unit:finance", "to_ref": "unit:operations"},
    ]
    cycle_result = profile(extension(snapshot, assignments=[], units=units, relations=unit_cycle), snapshot)
    assert sum(d["code"] == "UNIT_PARENT_CYCLE" for d in cycle_result["diagnostics"]) == 2
    actor_cycle = [
        {"relation_ref": "relation:r1", "organization_ref": "org:alpha",
         "relation_kind": "ACTOR_REPORTS_TO_ACTOR", "from_ref": "actor:alice", "to_ref": "actor:bob"},
        {"relation_ref": "relation:r2", "organization_ref": "org:alpha",
         "relation_kind": "ACTOR_REPORTS_TO_ACTOR", "from_ref": "actor:bob", "to_ref": "actor:alice"},
    ]
    ext = extension(snapshot, actors=[actor("actor:alice"), actor("actor:bob")], assignments=[], relations=actor_cycle)
    no_cycle_rule = profile(ext, snapshot)
    assert not any(d["code"] == "UNIT_PARENT_CYCLE" for d in no_cycle_rule["diagnostics"])


def test_unattached_responsibility_is_a_warning_not_a_legal_determination():
    snapshot = c1()
    ext = extension(snapshot, assignments=[], responsibilities=[{
        "responsibility_ref": "responsibility:review", "responsibility_kind": "VALIDATION",
        "provenance_refs": ["fixture:responsibility"],
    }])
    result = profile(ext, snapshot)
    assert any(d["code"] == "RESPONSIBILITY_WITHOUT_ACTOR_OR_ASSIGNMENT" for d in result["diagnostics"])
    assert result["authority_granted"] is False


def test_mission_and_scope_are_references_not_authenticated_contracts():
    snapshot = c1()
    row = assignment("assignment:scoped", extra={"mission_ref": "mission:synthetic"})
    result = profile(extension(snapshot, assignments=[row]), snapshot)
    codes = {d["code"] for d in result["diagnostics"]}
    assert "MISSION_CONTRACT_NOT_INTEGRATED" in codes
    assert "ASSIGNMENT_SCOPE_NOT_AUTHENTICATED" in codes


def test_injected_authority_and_unsupported_identity_status_are_rejected():
    snapshot = c1()
    with pytest.raises(ValueError, match="ACTORS_RECORD_FIELDS_INVALID"):
        build_organization_actor_assignment_extension(
            company_model_snapshot=snapshot,
            actors=[{**actor("actor:alice"), "permission_granted": True}],
        )
    ext = extension(snapshot, actors=[actor("actor:alice")], assignments=[])
    ext["actors"][0]["identity_status"] = "AUTHENTICATED"
    # Resealing only proves the altered JSON has a new digest, not that it is contract-valid.
    from periphery.company_model_compat_v0 import canonical_hash
    payload = {key: value for key, value in ext.items() if key != "extension_hash"}
    ext["extension_hash"] = canonical_hash(payload)
    result = profile(ext, snapshot)
    assert result["status"] == "INVALID"
    assert any(d["code"] == "IDENTITY_STATUS_UNSUPPORTED" for d in result["diagnostics"])


def test_extension_tampering_snapshot_mismatch_and_duplicate_references_hold():
    snapshot = c1()
    ext = extension(snapshot)
    ext["actors"][0]["actor_kind"] = "SOFTWARE"
    assert profile(ext, snapshot)["status"] == "INVALID"
    other_snapshot = c1("org:other")
    assert profile(extension(snapshot), other_snapshot)["status"] == "INVALID"
    duplicate = extension(snapshot, actors=[actor("actor:alice"), actor("actor:alice")])
    result = profile(duplicate, snapshot)
    assert any(d["code"] == "IDENTIFIER_DUPLICATE" for d in result["diagnostics"])


def test_invalid_typed_relation_and_unknown_endpoint_are_reported():
    snapshot = c1()
    relations = [{"relation_ref": "relation:bad", "organization_ref": "org:alpha",
                  "relation_kind": "INVENTED_AUTHORITY", "from_ref": "actor:alice", "to_ref": "org:alpha"}]
    result = profile(extension(snapshot, relations=relations), snapshot)
    assert any(d["code"] == "RELATION_KIND_INVALID" for d in result["diagnostics"])
    relations = [{"relation_ref": "relation:orphan", "organization_ref": "org:alpha",
                  "relation_kind": "ACTOR_REPORTS_TO_ACTOR", "from_ref": "actor:alice", "to_ref": "actor:missing"}]
    result = profile(extension(snapshot, relations=relations), snapshot)
    assert any(d["code"] == "RELATION_ENDPOINT_UNKNOWN" for d in result["diagnostics"])


def test_native_mandate_candidate_requires_explicit_parent_and_preserves_native_result():
    snapshot = c1(roles=("role:review",))
    ext = extension(snapshot, assignments=[assignment("assignment:alice")])
    missing_parent = {"mandate_id": "mandate:child", "function": "function:review",
                      "jurisdiction": "jurisdiction:alpha", "rights": ["review"],
                      "duties": ["record"], "limits": ["no-execution"],
                      "declaration_sha256": "a" * 64}
    result = prepare_assignment_mandate_candidate(
        company_model_snapshot=snapshot, actor_assignment_extension=ext,
        assignment_ref="assignment:alice", reference_time_utc=NOW, request=missing_parent,
    )
    assert result["status"] == "HOLD"
    assert result["reason"] == "EXPLICIT_PARENT_MANDATE_REQUIRED"
    assert result["parent_mandate_created_by_build02"] is False


def _synthetic_parent(org="org:alpha", status="CANDIDATE"):
    parent = prepare_authority_mandate(
        mandate_id="mandate:parent-fixture", holder_id=org, function="function:review",
        jurisdiction="jurisdiction:alpha", rights=["review"], duties=["record"],
        limits=["no-execution"], origin_authority_ref="authority:synthetic-fixture",
        source_declaration_sha256="b" * 64, provenance_refs=["fixture:parent"],
        delegable_rights=["review"], delegable_functions=["function:review"],
        delegation_conditions=["explicit-review"], valid_from_utc=START, expires_utc="2028-01-01T00:00:00+00:00",
        validity_kind="FIXED_TERM", delegated_relationship_required=True,
        delegated_relationship_kinds=["EMPLOYMENT"], delegated_organization_ref=org,
        authority_family="ORGANIZATIONAL", principal_kind="ORGANIZATION",
    )
    parent["status"] = status
    return parent


def native_request(parent=None, **extra):
    return {"mandate_id": "mandate:child-fixture", "function": "function:review",
            "jurisdiction": "jurisdiction:alpha", "rights": ["review"],
            "duties": ["record"], "limits": ["no-execution"],
            "parent_mandate": parent if parent is not None else _synthetic_parent(),
            "declaration_sha256": "a" * 64, "valid_from_utc": START,
            "expires_utc": END, "validity_kind": "FIXED_TERM",
            "temporal_basis_refs": ["policy:synthetic-time"], **extra}


def test_native_candidate_preparation_reuses_existing_consumer_without_registration():
    snapshot = c1(roles=("role:review",))
    ext = extension(snapshot, assignments=[assignment("assignment:alice")])
    result = prepare_assignment_mandate_candidate(
        company_model_snapshot=snapshot, actor_assignment_extension=ext,
        assignment_ref="assignment:alice", reference_time_utc=NOW,
        request=native_request(),
    )
    assert result["status"] == "CANDIDATE_PREPARED"
    assert result["native_preparer"] == "prepare_company_role_mandate_candidate"
    assert result["native_result"]["candidate_only"] is True
    assert result["native_result"]["mandate"]["status"] == "CANDIDATE"
    assert result["candidate_only"] is True
    assert result["c655_registered"] is result["c675_anchored"] is result["c875_consumed"] is False
    assert result["permission_granted"] is result["execution_authorized"] is False


@pytest.mark.parametrize("parent_status", ["EXPIRED", "REVOKED", "SUSPENDED"])
def test_native_parent_refusals_are_not_replaced_or_promoted(parent_status):
    snapshot = c1(roles=("role:review",))
    ext = extension(snapshot, assignments=[assignment("assignment:alice")])
    result = prepare_assignment_mandate_candidate(
        company_model_snapshot=snapshot, actor_assignment_extension=ext,
        assignment_ref="assignment:alice", reference_time_utc=NOW,
        request=native_request(_synthetic_parent(status=parent_status)),
    )
    assert result["status"] == "HOLD"
    assert result["native_result"]["reason"] == "COMPANY_ROLE_PARENT_MANDATE_NOT_EFFECTIVE"
    assert result["authority_granted"] is False


def test_native_binding_refuses_nonperson_actor_and_relationship_mismatch():
    snapshot = c1(roles=("role:review",))
    agent_ext = extension(snapshot, actors=[actor("actor:alice", "AI_AGENT")],
                          assignments=[assignment("assignment:alice")])
    result = prepare_assignment_mandate_candidate(
        company_model_snapshot=snapshot, actor_assignment_extension=agent_ext,
        assignment_ref="assignment:alice", reference_time_utc=NOW, request=native_request(),
    )
    assert result["reason"] == "NATIVE_MANDATE_REQUIRES_INDIVIDUAL_PRINCIPAL"
    mismatch = assignment("assignment:alice", extra={"organization_relationship_kind": "EXECUTIVE"})
    mismatch_ext = extension(snapshot, assignments=[mismatch])
    result = prepare_assignment_mandate_candidate(
        company_model_snapshot=snapshot, actor_assignment_extension=mismatch_ext,
        assignment_ref="assignment:alice", reference_time_utc=NOW, request=native_request(),
    )
    assert result["status"] == "HOLD"


def test_native_binding_refuses_role_relation_digest_and_time_scope_mismatch():
    snapshot = c1(roles=("role:review",))
    ext = extension(snapshot, assignments=[assignment("assignment:alice", extra={"declaration_sha256": "c" * 64})])
    result = prepare_assignment_mandate_candidate(
        company_model_snapshot=snapshot, actor_assignment_extension=ext,
        assignment_ref="assignment:alice", reference_time_utc=NOW, request=native_request(),
    )
    assert result["reason"] == "DECLARATION_DIGEST_ASSIGNMENT_MISMATCH"
    too_wide = native_request(expires_utc="2028-01-01T00:00:00+00:00")
    ext = extension(snapshot, assignments=[assignment("assignment:alice")])
    result = prepare_assignment_mandate_candidate(
        company_model_snapshot=snapshot, actor_assignment_extension=ext,
        assignment_ref="assignment:alice", reference_time_utc=NOW, request=too_wide,
    )
    assert result["reason"] == "CANDIDATE_VALIDITY_EXCEEDS_OR_UNKNOWN_ASSIGNMENT_WINDOW"


def test_candidate_request_rights_and_function_are_left_to_native_refusal():
    snapshot = c1(roles=("role:review",))
    ext = extension(snapshot, assignments=[assignment("assignment:alice")])
    too_much = native_request(rights=["admin"], delegable_rights=["admin"])
    result = prepare_assignment_mandate_candidate(
        company_model_snapshot=snapshot, actor_assignment_extension=ext,
        assignment_ref="assignment:alice", reference_time_utc=NOW, request=too_much,
    )
    assert result["status"] == "HOLD"
    assert result["native_result"]["reason"] == "COMPANY_ROLE_MANDATE_CONSTRUCTION_REFUSED"
    mismatch = native_request(function="function:finance")
    result = prepare_assignment_mandate_candidate(
        company_model_snapshot=snapshot, actor_assignment_extension=ext,
        assignment_ref="assignment:alice", reference_time_utc=NOW, request=mismatch,
    )
    assert result["reason"] == "NATIVE_MANDATE_FUNCTION_ASSIGNMENT_MISMATCH"


def test_deterministic_serializable_hash_and_no_input_mutation():
    snapshot = c1()
    ext = extension(snapshot)
    before_c1, before_ext = copy.deepcopy(snapshot), copy.deepcopy(ext)
    first = profile(ext, snapshot)
    second = profile(ext, snapshot)
    assert first == second
    assert len(first["profile_hash"]) == 64
    unsigned = {key: value for key, value in first.items() if key != "profile_hash"}
    from periphery.company_model_compat_v0 import canonical_hash
    assert canonical_hash(unsigned) == first["profile_hash"]
    json.dumps(first, sort_keys=True)
    assert snapshot == before_c1 and ext == before_ext


def test_fake_authority_fields_break_contract_and_cannot_change_guarantees():
    snapshot = c1()
    ext = extension(snapshot)
    ext["authority_granted"] = True
    result = profile(ext, snapshot)
    assert result["status"] == "INVALID"
    assert result["authority_granted"] is False
    assert result["permission_granted"] is False
    assert result["mandate_activated"] is False
    assert result["execution_authorized"] is False
    assert result["registry_mutated"] is False

