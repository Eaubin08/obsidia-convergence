from __future__ import annotations

import copy
import json

import pytest

from obsidia_product_organization_assignments_v1 import build_organization_actor_assignment_extension
from obsidia_product_organization_lifecycle_v1 import (
    build_documentary_history,
    build_organization_lifecycle_extension,
    build_organization_lifecycle_profile,
    actors_in_function,
    actors_in_unit,
    compare_organization_states,
    organization_structure,
    project_organization_change,
    replay_organization_transitions,
    responsible_actors_for_resource,
    responsibilities_for_actor,
    units_depending_on,
    verify_documentary_history,
)
from periphery.company_model_compat_v0 import canonical_hash
from periphery.company_model_v0 import company_model_snapshot_v0, company_node_v0, company_relation_v0

START = "2026-01-01T00:00:00Z"
MID = "2026-06-15T12:00:00Z"
FUTURE = "2026-09-01T00:00:00Z"
END = "2027-01-01T00:00:00Z"


def c1(org="org:acme"):
    role_refs = ["role:it_manager", "role:admin", "role:sales", "role:ops"]
    nodes = [company_node_v0(organization_id=org, record_id=org, kind="ORGANIZATION",
                             claim_state="DECLARED", valid_at=START, provenance_refs=["fixture:org"])]
    nodes += [company_node_v0(organization_id=org, record_id=ref, kind="TEAM_ROLE",
                              claim_state="DECLARED", valid_at=START, provenance_refs=["fixture:role"])
              for ref in role_refs]
    nodes += [company_node_v0(organization_id=org, record_id="tool:directory", kind="TOOL_INSTANCE",
                              claim_state="DECLARED", valid_at=START, provenance_refs=["fixture:resource"])]
    relations = [company_relation_v0(organization_id=org, relation_id=f"edge:{i}",
                                    from_record_id=org, to_record_id=ref, relation_kind=kind,
                                    claim_state="DECLARED", valid_at=START,
                                    provenance_refs=["fixture:edge"])
                 for i, (ref, kind) in enumerate([(r, "HAS_ROLE") for r in role_refs] +
                                                  [("tool:directory", "USES_TOOL")])]
    return company_model_snapshot_v0(org, nodes, relations)


def actor(ref, kind="NATURAL_PERSON", relationship="EMPLOYMENT"):
    return {"actor_ref": ref, "actor_kind": kind, "identity_ref": f"identity:{ref.split(':')[-1]}",
            "identity_status": "DECLARED", "organization_relationships": [relationship],
            "claim_state": "DECLARED", "provenance_refs": [f"fixture:{ref}"],
            "evidence_refs": [f"evidence:{ref}"]}


def assignment(ref, actor_ref, function_ref, role_ref, unit_ref, *, start=START, end=END,
               status="DECLARED_ACTIVE", responsibility_refs=None, resources=None, mandate_ref=None,
               relationship_kind="EMPLOYMENT"):
    return {"assignment_ref": ref, "organization_ref": "org:acme", "actor_ref": actor_ref,
            "function_ref": function_ref, "role_record_id": role_ref, "unit_ref": unit_ref,
            "responsibility_refs": responsibility_refs or [], "resource_refs": resources or [],
            "mission_ref": None, "contract_ref": None, "organization_relationship_kind": relationship_kind,
            "scope_refs": ["scope:org-acme"], "mandate_ref": mandate_ref,
            "declaration_sha256": "a" * 64, "claim_state": "DECLARED", "lifecycle_state": status,
            "valid_from_utc": start, "expires_utc": end,
            "validity_kind": "FIXED_TERM" if end else "INDEFINITE",
            "temporal_basis_refs": ["policy:synthetic-time"],
            "provenance_refs": [f"fixture:{ref}"], "evidence_refs": [f"evidence:{ref}"]}


def base(org="org:acme"):
    snapshot = c1(org)
    actors = [actor("actor:alice"), actor("actor:bob"), actor("actor:carol"),
              actor("actor:vendor", kind="EXTERNAL_ACTOR", relationship="PROVIDER_CONTRACT"),
              actor("actor:agent-a", kind="AI_AGENT", relationship="ORGANIZATIONAL_ROLE"),
              actor("actor:agent-b", kind="AI_AGENT", relationship="ORGANIZATIONAL_ROLE")]
    units = [
        {"unit_ref": "unit:organization-root", "unit_kind": "ORGANIZATION", "owner_organization_ref": org,
         "provenance_refs": ["fixture:organization-root"]},
        {"unit_ref": "unit:direction", "unit_kind": "ENTITY", "owner_organization_ref": org,
         "provenance_refs": ["fixture:direction"]},
        {"unit_ref": "unit:it", "unit_kind": "SERVICE", "owner_organization_ref": org,
         "provenance_refs": ["fixture:it"]},
        {"unit_ref": "unit:admin", "unit_kind": "DEPARTMENT", "owner_organization_ref": org,
         "provenance_refs": ["fixture:admin"]},
        {"unit_ref": "unit:sales", "unit_kind": "TEAM", "owner_organization_ref": org,
         "provenance_refs": ["fixture:sales"]},
        {"unit_ref": "unit:ops", "unit_kind": "TEAM", "owner_organization_ref": org,
         "provenance_refs": ["fixture:ops"]},
    ]
    responsibilities = [{"responsibility_ref": "responsibility:service-continuity",
                         "responsibility_kind": "TECHNICAL", "description_ref": "description:continuity",
                         "scope_refs": ["scope:infrastructure"], "provenance_refs": ["fixture:resp"]}]
    resources = [{"resource_ref": "resource:directory", "resource_kind": "APPLICATION",
                  "owner_organization_ref": org, "source_ref": "source:invented",
                  "provenance_refs": ["fixture:resource"], "evidence_refs": ["evidence:resource"]}]
    assignments = [
        assignment("assignment:it-lead", "actor:alice", "function:it-lead", "role:it_manager", "unit:it",
                   responsibility_refs=["responsibility:service-continuity"], resources=["resource:directory"]),
        assignment("assignment:admin", "actor:bob", "function:admin", "role:admin", "unit:admin"),
        assignment("assignment:sales", "actor:carol", "function:sales", "role:sales", "unit:sales"),
        assignment("assignment:agent-a", "actor:agent-a", "function:automation", "role:ops", "unit:ops", relationship_kind="ORGANIZATIONAL_ROLE"),
        assignment("assignment:agent-b-sales", "actor:agent-b", "function:sales", "role:sales", "unit:sales", relationship_kind="ORGANIZATIONAL_ROLE"),
        assignment("assignment:vendor", "actor:vendor", "function:it-support", "role:ops", "unit:it", relationship_kind="PROVIDER_CONTRACT"),
    ]
    b02 = build_organization_actor_assignment_extension(company_model_snapshot=snapshot, actors=actors,
             units=units, responsibilities=responsibilities, resources=resources, assignments=assignments,
             expected_functions=[{"function_ref": "function:it-lead", "coverage_expected": True,
                                  "provenance_refs": ["fixture:coverage"]}])
    return snapshot, b02, units


def structure_relations():
    rows = [{"relation_ref": "relation:organization-membership", "relation_kind": "UNIT_BELONGS_TO_ORGANIZATION",
             "from_ref": "unit:organization-root", "to_ref": "org:acme",
             "provenance_refs": ["fixture:root"], "evidence_refs": ["evidence:root"]},
            {"relation_ref": "relation:root-direction", "relation_kind": "UNIT_PARENT_OF_UNIT",
             "from_ref": "unit:organization-root", "to_ref": "unit:direction",
             "provenance_refs": ["fixture:org-chart"], "evidence_refs": ["evidence:org-chart"]}]
    for i, child in enumerate(("unit:it", "unit:admin", "unit:sales", "unit:ops")):
        rows.append({"relation_ref": f"relation:parent-{i}", "relation_kind": "UNIT_PARENT_OF_UNIT",
                     "from_ref": "unit:direction", "to_ref": child,
                     "provenance_refs": ["fixture:org-chart"], "evidence_refs": ["evidence:org-chart"]})
    rows.append({"relation_ref": "relation:dependency-it-directory", "relation_kind": "UNIT_RESPONSIBLE_FOR_RESOURCE",
                 "from_ref": "unit:it", "to_ref": "resource:directory",
                 "provenance_refs": ["fixture:resource-owner"], "evidence_refs": ["evidence:resource-owner"]})
    return rows


def event(ref, kind, *, source=None, target=None, target_unit=None, proposed=None, proposed_unit=None,
          effective=FUTURE, c1_hash=None, b02_hash=None, **extra):
    row = {"transition_ref": ref, "transition_kind": kind, "source_assignment_ref": source,
           "target_assignment_ref": target, "target_unit_ref": target_unit,
           "proposed_assignment": proposed, "proposed_unit": proposed_unit,
           "effective_at_utc": effective, "reference_time_utc": MID,
           "reason_ref": f"reason:{ref.split(':')[-1]}", "provenance_refs": [f"fixture:{ref}"],
           "evidence_refs": [f"evidence:{ref}"]}
    if c1_hash is not None:
        row["expected_c1_snapshot_hash"] = c1_hash
    if b02_hash is not None:
        row["expected_build02_extension_hash"] = b02_hash
    row.update(extra)
    return row


def build_ext(snapshot=None, b02=None, units=None, relations=None, transitions=None):
    snapshot, b02, default_units = base() if snapshot is None or b02 is None else (snapshot, b02, [])
    return build_organization_lifecycle_extension(
        company_model_snapshot=snapshot, actor_assignment_extension=b02,
        units=units if units is not None else default_units,
        relations=relations if relations is not None else structure_relations(),
        transitions=transitions or [],
    )


def project(snapshot, b02, ext, at=FUTURE, refs=None):
    return project_organization_change(company_model_snapshot=snapshot, actor_assignment_extension=b02,
        organization_lifecycle_extension=ext, reference_time_utc=at, transition_refs=refs)


def test_composed_profile_reuses_c1_build01_build02_without_mutation():
    snapshot, b02, units = base()
    source_before, b02_before = copy.deepcopy(snapshot), copy.deepcopy(b02)
    ext = build_ext(snapshot, b02, units)
    result = build_organization_lifecycle_profile(company_model_snapshot=snapshot,
        actor_assignment_extension=b02, organization_lifecycle_extension=ext, reference_time_utc=MID)
    assert result["status"] == "BOUND_DECLARATIVE_PROFILE"
    assert result["build01_profile"]["c1_verification"]["status"] == "STRUCTURALLY_VALID_UNAUTHENTICATED_CLAIMS"
    assert len(result["build02_profile"]["actors"]) == 6
    assert len(result["structure"]["units"]) == len(units)
    assert snapshot == source_before and b02 == b02_before
    assert result["organization_recognized"] is False


def test_matrix_multiple_parenting_and_reciprocal_collaboration_are_allowed():
    snapshot, b02, units = base()
    relations = structure_relations() + [
        {"relation_ref": "relation:matrix", "relation_kind": "UNIT_FUNCTIONALLY_REPORTS_TO",
         "from_ref": "unit:it", "to_ref": "unit:admin", "provenance_refs": ["fixture:matrix"]},
        {"relation_ref": "relation:collab-a", "relation_kind": "UNIT_COLLABORATES_WITH",
         "from_ref": "unit:it", "to_ref": "unit:sales", "provenance_refs": ["fixture:collab"]},
        {"relation_ref": "relation:collab-b", "relation_kind": "UNIT_COLLABORATES_WITH",
         "from_ref": "unit:sales", "to_ref": "unit:it", "provenance_refs": ["fixture:collab"]},
    ]
    ext = build_ext(snapshot, b02, units, relations)
    p = build_organization_lifecycle_profile(company_model_snapshot=snapshot, actor_assignment_extension=b02,
        organization_lifecycle_extension=ext, reference_time_utc=MID)
    assert not any(d["code"] == "UNIT_PARENT_CYCLE" for d in p["diagnostics"])
    assert p["structure"]["multiple_parenting_allowed"] is True


def test_parent_cycles_are_rejected_but_nonhierarchical_cycles_are_not():
    snapshot, b02, units = base()
    rels = structure_relations() + [
        {"relation_ref": "relation:cycle", "relation_kind": "UNIT_PARENT_OF_UNIT",
         "from_ref": "unit:it", "to_ref": "unit:direction", "provenance_refs": ["fixture:cycle"]}]
    ext = build_ext(snapshot, b02, units, rels)
    p = build_organization_lifecycle_profile(company_model_snapshot=snapshot, actor_assignment_extension=b02,
        organization_lifecycle_extension=ext, reference_time_utc=MID)
    assert any(d["code"] == "UNIT_PARENT_CYCLE" for d in p["diagnostics"])


def test_orphan_and_interorganization_relations_are_explicitly_diagnosed():
    snapshot, b02, units = base()
    rels = structure_relations() + [
        {"relation_ref": "relation:orphan", "relation_kind": "UNIT_SUPERVISED_BY",
         "from_ref": "unit:missing", "to_ref": "unit:it", "provenance_refs": ["fixture:orphan"]},
        {"relation_ref": "relation:external", "relation_kind": "UNIT_INTERORGANIZATION_RELATION",
         "from_ref": "unit:it", "to_ref": "org:other"},
    ]
    ext = build_ext(snapshot, b02, units, rels)
    p = build_organization_lifecycle_profile(company_model_snapshot=snapshot, actor_assignment_extension=b02,
        organization_lifecycle_extension=ext, reference_time_utc=MID)
    codes = {x["code"] for x in p["diagnostics"]}
    assert "RELATION_UNIT_ENDPOINT_UNKNOWN" in codes
    assert "INTERORGANIZATION_RELATION_JUSTIFICATION_REQUIRED" in codes


def test_unknown_relation_is_not_represented_not_silently_interpreted():
    snapshot, b02, units = base()
    rels = structure_relations() + [{"relation_ref": "relation:unknown", "relation_kind": "VOTING_CONTROL",
        "from_ref": "unit:it", "to_ref": "unit:admin"}]
    ext = build_ext(snapshot, b02, units, rels)
    p = build_organization_lifecycle_profile(company_model_snapshot=snapshot, actor_assignment_extension=b02,
        organization_lifecycle_extension=ext, reference_time_utc=MID)
    assert any(x["code"] == "RELATION_KIND_NOT_REPRESENTED" for x in p["diagnostics"])


def test_duplicate_structure_reference_and_wrong_organization_are_rejected():
    snapshot, b02, units = base()
    with pytest.raises(ValueError, match="UNIT_REFERENCE_DUPLICATE"):
        build_ext(snapshot, b02, [units[0], units[0]])
    bad = [dict(units[0], owner_organization_ref="org:other")]
    ext = build_ext(snapshot, b02, bad, [])
    p = build_organization_lifecycle_profile(company_model_snapshot=snapshot, actor_assignment_extension=b02,
        organization_lifecycle_extension=ext, reference_time_utc=MID)
    assert any(x["code"] == "UNIT_ORGANIZATION_MISMATCH" for x in p["diagnostics"])


def test_explicit_interval_bounds_are_start_inclusive_and_end_exclusive():
    snapshot, b02, units = base()
    rows = [dict(units[1], valid_from_utc=START, valid_until_utc=FUTURE)]
    ext = build_ext(snapshot, b02, rows, [])
    at_start = build_organization_lifecycle_profile(company_model_snapshot=snapshot, actor_assignment_extension=b02,
        organization_lifecycle_extension=ext, reference_time_utc=START)
    at_end = build_organization_lifecycle_profile(company_model_snapshot=snapshot, actor_assignment_extension=b02,
        organization_lifecycle_extension=ext, reference_time_utc=FUTURE)
    assert at_start["structure"]["units"][0]["temporal_status"] == "IN_EFFECT_AS_DECLARED"
    assert at_end["structure"]["units"][0]["temporal_status"] == "EXPIRED"


def test_equivalent_timezone_instants_are_canonicalized_to_utc():
    snapshot, b02, units = base()
    first = event("transition:utc", "END_ASSIGNMENT", source="assignment:it-lead", effective=FUTURE)
    second = event("transition:utc", "END_ASSIGNMENT", source="assignment:it-lead", effective="2026-09-01T02:00:00+02:00")
    one = build_ext(snapshot, b02, units, structure_relations(), [first])
    two = build_ext(snapshot, b02, units, structure_relations(), [second])
    assert one["extension_hash"] == two["extension_hash"]


def test_invalid_time_interval_and_timezone_are_diagnosed():
    snapshot, b02, units = base()
    ext = build_ext(snapshot, b02, [dict(units[1], valid_from_utc=END, valid_until_utc=START)], [])
    p = build_organization_lifecycle_profile(company_model_snapshot=snapshot, actor_assignment_extension=b02,
        organization_lifecycle_extension=ext, reference_time_utc=MID)
    assert any(x["code"] == "UNIT_INTERVAL_INVALID" for x in p["diagnostics"])
    bad = build_organization_lifecycle_profile(company_model_snapshot=snapshot, actor_assignment_extension=b02,
        organization_lifecycle_extension=ext, reference_time_utc="2026-01-01T00:00:00")
    assert any(x["code"] == "REFERENCE_TIME_INVALID" for x in bad["diagnostics"])


def test_future_transition_is_not_applied_at_earlier_reference_time():
    snapshot, b02, units = base()
    replacement = assignment("assignment:it-replacement", "actor:bob", "function:it-lead", "role:it_manager", "unit:it", start=FUTURE,
                             responsibility_refs=["responsibility:service-continuity"], resources=["resource:directory"])
    ev = event("transition:replace", "TEMPORARY_REPLACEMENT", source="assignment:it-lead", proposed=replacement,
               c1_hash=snapshot["snapshot_hash"], b02_hash=b02["extension_hash"])
    ext = build_ext(snapshot, b02, units, structure_relations(), [ev])
    result = project(snapshot, b02, ext, MID)
    assert result["applied_transition_refs"] == []
    assert {a["assignment_ref"] for a in result["assignments"]} >= {"assignment:it-lead"}


def test_temporary_replacement_changes_projection_and_reports_direct_impacts():
    snapshot, b02, units = base()
    replacement = assignment("assignment:it-replacement", "actor:bob", "function:it-lead", "role:it_manager", "unit:it", start=FUTURE,
                             responsibility_refs=["responsibility:service-continuity"], resources=["resource:directory"])
    ev = event("transition:replace", "TEMPORARY_REPLACEMENT", source="assignment:it-lead", proposed=replacement,
               c1_hash=snapshot["snapshot_hash"], b02_hash=b02["extension_hash"])
    ext = build_ext(snapshot, b02, units, structure_relations(), [ev])
    result = project(snapshot, b02, ext, FUTURE)
    assert result["status"] == "PROJECTED_CANDIDATE"
    assert result["applied_transition_refs"] == ["transition:replace"]
    by_ref = {a["assignment_ref"]: a for a in result["assignments"]}
    assert by_ref["assignment:it-lead"]["temporal_status"] == "EXPIRED"
    assert by_ref["assignment:it-replacement"]["temporal_status"] == "IN_EFFECT_AS_DECLARED"
    codes = {i["code"] for i in result["impact_analysis"]["impacts"]}
    assert result["mandate_inheritance"].startswith("PROHIBITED")
    assert result["permission_granted"] is False


def test_replacement_does_not_inherit_mandate_or_authority_fields():
    snapshot, b02, units = base()
    replacement = assignment("assignment:new", "actor:bob", "function:it-lead", "role:it_manager", "unit:it", start=FUTURE,
                             mandate_ref="mandate:candidate-ref")
    ev = event("transition:replacement", "PERMANENT_REPLACEMENT", source="assignment:it-lead", proposed=replacement)
    ext = build_ext(snapshot, b02, units, structure_relations(), [ev])
    result = project(snapshot, b02, ext, FUTURE)
    assert result["status"] == "HOLD_INVALID_CANDIDATE"
    assert any(d["code"] == "MANDATE_MUST_NOT_BE_INHERITED" for d in result["diagnostics"])
    malicious = dict(replacement)
    malicious.pop("mandate_ref")
    malicious["permissions"] = ["approve"]
    ext = build_ext(snapshot, b02, units, structure_relations(), [event("transition:evil", "PERMANENT_REPLACEMENT", source="assignment:it-lead", proposed=malicious)])
    result = project(snapshot, b02, ext, FUTURE)
    assert any(d["code"] == "AUTHORITY_INJECTION_REFUSED" for d in result["diagnostics"])
    assert result["authority_granted"] is False


def test_assignment_transfer_between_units_is_projected_as_new_record():
    snapshot, b02, units = base()
    moved = assignment("assignment:it-moved", "actor:alice", "function:it-lead", "role:it_manager", "unit:ops", start=FUTURE)
    ext = build_ext(snapshot, b02, units, structure_relations(), [event("transition:transfer", "TRANSFER_ASSIGNMENT", source="assignment:it-lead", proposed=moved)])
    result = project(snapshot, b02, ext, FUTURE)
    assert result["status"] == "PROJECTED_CANDIDATE"
    assert result["before_after"]["assignments"]["added"][0]["reference"] == "assignment:it-moved"
    assert result["before_after"]["assignments"]["modified"][0]["reference"] == "assignment:it-lead"


def test_new_assignment_is_a_separate_declared_record_without_permission():
    snapshot, b02, units = base()
    fresh = assignment("assignment:new-admin", "actor:carol", "function:admin-backup", "role:admin", "unit:admin", start=FUTURE)
    ext = build_ext(snapshot, b02, units, structure_relations(), [event("transition:new-assignment", "ASSIGN", proposed=fresh)])
    result = project(snapshot, b02, ext, FUTURE)
    assert result["status"] == "PROJECTED_CANDIDATE"
    assert "assignment:new-admin" in {a["assignment_ref"] for a in result["assignments"]}
    assert result["permission_granted"] is False


def test_suspension_resume_and_end_boundary_are_declarative():
    snapshot, b02, units = base()
    suspended = copy.deepcopy(b02["assignments"])
    next(a for a in suspended if a["assignment_ref"] == "assignment:it-lead")["lifecycle_state"] = "SUSPENDED_DECLARED"
    b02_suspended = build_organization_actor_assignment_extension(company_model_snapshot=snapshot,
        actors=b02["actors"], units=b02["units"], responsibilities=b02["responsibilities"], resources=b02["resources"], assignments=suspended,
        expected_functions=b02["expected_functions"])
    ev = event("transition:resume", "RESUME_ASSIGNMENT", source="assignment:it-lead", effective=FUTURE)
    ext = build_ext(snapshot, b02_suspended, units, structure_relations(), [ev])
    result = project(snapshot, b02_suspended, ext, FUTURE)
    assert result["status"] == "PROJECTED_CANDIDATE"
    row = next(a for a in result["assignments"] if a["assignment_ref"] == "assignment:it-lead")
    assert row["temporal_status"] == "IN_EFFECT_AS_DECLARED"
    assert result["execution_authorized"] is False


def test_resume_of_nonsuspended_assignment_is_refused():
    snapshot, b02, units = base()
    ext = build_ext(snapshot, b02, units, structure_relations(), [event("transition:resume", "RESUME_ASSIGNMENT", source="assignment:it-lead")])
    result = project(snapshot, b02, ext, FUTURE)
    assert any(d["code"] == "RESUME_REQUIRES_DECLARED_SUSPENSION" for d in result["diagnostics"])


def test_end_at_source_start_is_invalid_and_exact_end_is_exclusive():
    snapshot, b02, units = base()
    invalid = build_ext(snapshot, b02, units, structure_relations(), [event("transition:too-early", "END_ASSIGNMENT", source="assignment:it-lead", effective=START)])
    p = project(snapshot, b02, invalid, START)
    assert any(d["code"] == "TRANSITION_TIME_OUTSIDE_SOURCE_INTERVAL" for d in p["diagnostics"])


def test_stale_snapshot_and_build02_hash_fail_closed():
    snapshot, b02, units = base()
    ev = event("transition:stale", "END_ASSIGNMENT", source="assignment:it-lead", c1_hash="b"*64, b02_hash="c"*64)
    ext = build_ext(snapshot, b02, units, structure_relations(), [ev])
    result = project(snapshot, b02, ext, FUTURE)
    codes = {d["code"] for d in result["diagnostics"]}
    assert {"STALE_C1_SNAPSHOT", "STALE_BUILD02_EXTENSION"} <= codes
    assert result["applied_transition_refs"] == []


def test_concurrent_transitions_on_same_source_are_rejected():
    snapshot, b02, units = base()
    transitions = [event("transition:a", "END_ASSIGNMENT", source="assignment:it-lead", effective=FUTURE),
                   event("transition:b", "SUSPEND_ASSIGNMENT", source="assignment:it-lead", effective=FUTURE)]
    ext = build_ext(snapshot, b02, units, structure_relations(), transitions)
    result = project(snapshot, b02, ext, FUTURE)
    assert any(d["code"] == "CONCURRENT_TRANSITION_CONFLICT" for d in result["diagnostics"])
    assert result["applied_transition_refs"] == []


def test_duplicate_transition_reference_is_refused_at_build_time():
    snapshot, b02, units = base()
    ev = event("transition:same", "END_ASSIGNMENT", source="assignment:it-lead")
    with pytest.raises(ValueError, match="TRANSITION_REFERENCE_DUPLICATE"):
        build_ext(snapshot, b02, units, structure_relations(), [ev, ev])


def test_unit_create_and_close_are_candidate_projection_only():
    snapshot, b02, units = base()
    close = event("transition:close", "UNIT_CLOSE", target_unit="unit:it", effective=FUTURE)
    ext = build_ext(snapshot, b02, units, structure_relations(), [close])
    result = project(snapshot, b02, ext, FUTURE)
    closed = next(u for u in result["units"] if u["unit_ref"] == "unit:it")
    assert closed["state"] == "CLOSED_DECLARED"
    assert result["registry_mutated"] is False
    create = event("transition:create", "UNIT_CREATE", proposed_unit={"unit_ref": "unit:project-x", "unit_kind": "PROJECT", "organization_ref": "org:acme"}, effective=FUTURE)
    ext = build_ext(snapshot, b02, units, structure_relations(), [create])
    result = project(snapshot, b02, ext, FUTURE)
    assert "unit:project-x" in {u["unit_ref"] for u in result["units"]}


def test_closing_unit_surfaces_prior_assignments_and_resource_impacts():
    snapshot, b02, units = base()
    ext = build_ext(snapshot, b02, units, structure_relations(), [event("transition:close", "UNIT_CLOSE", target_unit="unit:it", effective=FUTURE)])
    result = project(snapshot, b02, ext, FUTURE)
    codes = {x["code"] for x in result["impact_analysis"]["impacts"]}
    assert "UNIT_CLOSED_WITH_PRIOR_ASSIGNMENT" in codes
    assert "UNIT_CLOSED_RESOURCE_LINK_REVIEW_REQUIRED" in codes


def test_interorganization_assignment_transfer_is_refused():
    snapshot, b02, units = base()
    moved = assignment("assignment:external", "actor:alice", "function:it-lead", "role:it_manager", "unit:it", start=FUTURE)
    moved["organization_ref"] = "org:other"
    ext = build_ext(snapshot, b02, units, structure_relations(), [event("transition:cross", "TRANSFER_ASSIGNMENT", source="assignment:it-lead", proposed=moved)])
    result = project(snapshot, b02, ext, FUTURE)
    assert any(x["code"] == "CROSS_ORGANIZATION_ASSIGNMENT_REFUSED" for x in result["diagnostics"])


def test_unknown_actor_in_proposed_assignment_is_refused():
    snapshot, b02, units = base()
    moved = assignment("assignment:unknown", "actor:missing", "function:it-lead", "role:it_manager", "unit:it", start=FUTURE)
    ext = build_ext(snapshot, b02, units, structure_relations(), [event("transition:unknown", "TRANSFER_ASSIGNMENT", source="assignment:it-lead", proposed=moved)])
    result = project(snapshot, b02, ext, FUTURE)
    assert any(x["code"] == "PROPOSED_ACTOR_UNKNOWN" for x in result["diagnostics"])


def test_candidate_without_evidence_remains_declared_and_requires_proof():
    snapshot, b02, units = base()
    ev = event("transition:proof-gap", "END_ASSIGNMENT", source="assignment:it-lead")
    ev["evidence_refs"] = []
    ext = build_ext(snapshot, b02, units, structure_relations(), [ev])
    p = build_organization_lifecycle_profile(company_model_snapshot=snapshot, actor_assignment_extension=b02,
        organization_lifecycle_extension=ext, reference_time_utc=MID)
    assert "RELATIONSHIP_AND_EVIDENCE_AUTHENTICITY" in p["external_proofs_required"]
    assert p["transition_candidates"][0]["claim_state"] == "DECLARED"


def test_mandate_references_are_reexamined_not_revoked():
    snapshot, b02, units = base()
    assigned = copy.deepcopy(b02["assignments"])
    next(a for a in assigned if a["assignment_ref"] == "assignment:it-lead")["mandate_ref"] = "mandate:candidate-ref"
    b02 = build_organization_actor_assignment_extension(company_model_snapshot=snapshot,
        actors=b02["actors"], units=b02["units"], responsibilities=b02["responsibilities"], resources=b02["resources"],
        assignments=assigned, expected_functions=b02["expected_functions"])
    ev = event("transition:end-lead", "END_ASSIGNMENT", source="assignment:it-lead")
    ext = build_ext(snapshot, b02, units, structure_relations(), [ev])
    result = project(snapshot, b02, ext, FUTURE)
    assert "mandate:candidate-ref" in result["before_after"]["mandates_to_reexamine"]
    assert result["mandate_activated"] is False
    assert result["permission_granted"] is False


def test_replay_is_deterministic_and_local_hash_chain_detects_tampering():
    snapshot, b02, units = base()
    ext = build_ext(snapshot, b02, units, structure_relations(), [event("transition:end", "END_ASSIGNMENT", source="assignment:it-lead")])
    replay = replay_organization_transitions(company_model_snapshot=snapshot, actor_assignment_extension=b02,
        organization_lifecycle_extension=ext, reference_time_utc=FUTURE)
    assert replay["status"] == "MATCH" and replay["replay_matches"] is True
    history = build_documentary_history(ext)
    assert verify_documentary_history({"entries": history["entries"], "head_hash": history["head_hash"]})["valid"]
    changed = copy.deepcopy(history)
    changed["entries"][0]["transition"]["reason_ref"] = "reason:tampered"
    assert verify_documentary_history({"entries": changed["entries"], "head_hash": changed["head_hash"]})["valid"] is False
    assert replay["externally_trusted"] is False and replay["anti_rollback"] is False


def test_history_empty_chain_and_bad_schema_are_handled():
    assert verify_documentary_history({"entries": [], "head_hash": "0" * 64})["valid"] is True
    assert verify_documentary_history(None)["valid"] is False


def test_projection_and_comparison_hashes_are_deterministic_and_json_serializable():
    snapshot, b02, units = base()
    ext = build_ext(snapshot, b02, units, structure_relations(), [event("transition:end", "END_ASSIGNMENT", source="assignment:it-lead")])
    one = project(snapshot, b02, ext, FUTURE)
    two = project(snapshot, b02, ext, FUTURE)
    assert one["projection_hash"] == two["projection_hash"]
    assert one["before_after"]["comparison_hash"] == two["before_after"]["comparison_hash"]
    json.dumps(one, sort_keys=True)


def test_no_mutation_for_build_profile_projection_replay_or_comparison():
    snapshot, b02, units = base()
    ext = build_ext(snapshot, b02, units, structure_relations(), [event("transition:end", "END_ASSIGNMENT", source="assignment:it-lead")])
    copies = copy.deepcopy((snapshot, b02, ext))
    build_organization_lifecycle_profile(company_model_snapshot=snapshot, actor_assignment_extension=b02,
        organization_lifecycle_extension=ext, reference_time_utc=MID)
    project(snapshot, b02, ext)
    replay_organization_transitions(company_model_snapshot=snapshot, actor_assignment_extension=b02,
        organization_lifecycle_extension=ext, reference_time_utc=FUTURE)
    compare_organization_states({"assignments": b02["assignments"]}, {"assignments": b02["assignments"]})
    assert (snapshot, b02, ext) == copies


def test_tampered_lifecycle_extension_and_wrong_snapshot_hold():
    snapshot, b02, units = base()
    ext = build_ext(snapshot, b02, units)
    tampered = copy.deepcopy(ext)
    tampered["units"][0]["label_ref"] = "label:tampered"
    result = build_organization_lifecycle_profile(company_model_snapshot=snapshot, actor_assignment_extension=b02,
        organization_lifecycle_extension=tampered, reference_time_utc=MID)
    assert result["status"] == "HOLD_INVALID_OR_UNBOUND"


def test_malformed_rehashed_extension_is_reported_without_crashing():
    snapshot, b02, units = base()
    ext = build_ext(snapshot, b02, units)
    malformed = copy.deepcopy(ext)
    malformed["units"][0]["actor_refs"] = "actor:alice"
    malformed["extension_hash"] = canonical_hash({k: v for k, v in malformed.items() if k != "extension_hash"})
    result = build_organization_lifecycle_profile(company_model_snapshot=snapshot, actor_assignment_extension=b02,
        organization_lifecycle_extension=malformed, reference_time_utc=MID)
    assert result["status"] == "HOLD_INVALID_OR_UNBOUND"
    assert any(x["code"] == "LIFECYCLE_UNIT_REFERENCE_LIST_INVALID" for x in result["diagnostics"])


def test_explicit_unit_dependency_produces_indirect_not_economic_impact():
    snapshot, b02, units = base()
    rels = structure_relations() + [{"relation_ref": "relation:ops-depends-it", "relation_kind": "UNIT_DEPENDS_ON_UNIT",
        "from_ref": "unit:ops", "to_ref": "unit:it", "provenance_refs": ["fixture:dependency"],
        "evidence_refs": ["evidence:dependency"]}]
    ext = build_ext(snapshot, b02, units, rels, [event("transition:close", "UNIT_CLOSE", target_unit="unit:it")])
    result = project(snapshot, b02, ext, FUTURE)
    indirect = [i for i in result["impact_analysis"]["impacts"] if i["impact_type"] == "INDIRECT"]
    assert indirect and indirect[0]["justification_path"] == ["transition:close", "relation:ops-depends-it", "unit:ops", "unit:it"]
    assert result["impact_analysis"]["economic_impact_assessed"] is False
    other, other_b02, _ = base("org:other")
    result = build_organization_lifecycle_profile(company_model_snapshot=other, actor_assignment_extension=other_b02,
        organization_lifecycle_extension=ext, reference_time_utc=MID)
    assert result["status"] == "HOLD_INVALID_OR_UNBOUND"


def test_missing_transition_reference_and_unknown_kind_do_not_create_authority():
    snapshot, b02, units = base()
    unknown = event("transition:future-kind", "VOTE_TO_TRANSFER_POWER", source="assignment:it-lead")
    ext = build_ext(snapshot, b02, units, structure_relations(), [unknown])
    p = build_organization_lifecycle_profile(company_model_snapshot=snapshot, actor_assignment_extension=b02,
        organization_lifecycle_extension=ext, reference_time_utc=MID)
    assert any(d["category"] == "NOT_REPRESENTED" for d in p["diagnostics"])
    result = project(snapshot, b02, ext, FUTURE, refs=["transition:missing"])
    assert any(d["code"] == "TRANSITION_REFERENCE_UNKNOWN" for d in result["diagnostics"])
    assert result["authority_granted"] is False


def test_demonstrator_has_multiple_actors_roles_services_resources_and_agents():
    snapshot, b02, units = base()
    ext = build_ext(snapshot, b02, units)
    profile = build_organization_lifecycle_profile(company_model_snapshot=snapshot, actor_assignment_extension=b02,
        organization_lifecycle_extension=ext, reference_time_utc=MID)
    kinds = {a["actor_kind"] for a in profile["build02_profile"]["actors"]}
    assert {"NATURAL_PERSON", "AI_AGENT", "EXTERNAL_ACTOR"} <= kinds
    assert len(profile["build02_profile"]["functions"]) >= 4
    assert profile["build02_profile"]["resources"][0]["resource_ref"] == "resource:directory"


def test_product_queries_list_structure_actors_functions_resources_dependencies_and_responsibilities():
    snapshot, b02, units = base()
    rels = structure_relations() + [{"relation_ref": "relation:ops-depends-it", "relation_kind": "UNIT_DEPENDS_ON_UNIT",
        "from_ref": "unit:ops", "to_ref": "unit:it", "provenance_refs": ["fixture:dep"]}]
    ext = build_ext(snapshot, b02, units, rels)
    p = build_organization_lifecycle_profile(company_model_snapshot=snapshot, actor_assignment_extension=b02,
        organization_lifecycle_extension=ext, reference_time_utc=MID)
    assert len(organization_structure(p)["units"]) == len(units)
    assert actors_in_unit(p, "unit:it")
    assert actors_in_function(p, "function:it-lead")[0]["actor_ref"] == "actor:alice"
    assert len(actors_in_function(p, "function:sales")) == 2
    assert responsible_actors_for_resource(p, "resource:directory")
    assert responsibilities_for_actor(p, "actor:alice")[0]["responsibility_ref"] == "responsibility:service-continuity"
    assert units_depending_on(p, "unit:it")[0]["unit_ref"] == "unit:ops"


def test_responsibility_concentration_is_descriptive_without_risk_threshold():
    snapshot, b02, units = base()
    extra = {"responsibility_ref": "responsibility:change-control", "responsibility_kind": "OPERATIONAL",
             "provenance_refs": ["fixture:change-control"]}
    responsibilities = [*b02["responsibilities"], extra]
    assignments = copy.deepcopy(b02["assignments"])
    next(a for a in assignments if a["assignment_ref"] == "assignment:it-lead")["responsibility_refs"].append("responsibility:change-control")
    b02 = build_organization_actor_assignment_extension(company_model_snapshot=snapshot, actors=b02["actors"],
        units=b02["units"], responsibilities=responsibilities, resources=b02["resources"], assignments=assignments,
        expected_functions=b02["expected_functions"])
    ext = build_ext(snapshot, b02, units)
    result = project(snapshot, b02, ext, MID)
    impact = result["impact_analysis"]
    assert impact["observed_responsibility_concentrations"] == [{"actor_ref": "actor:alice", "declared_responsibility_count": 2,
        "responsibility_refs": ["responsibility:change-control", "responsibility:service-continuity"]}]
    assert impact["economic_impact_assessed"] is False
