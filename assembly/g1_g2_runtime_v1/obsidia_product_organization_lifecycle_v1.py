"""Read-only organization structure, change projection, impact and replay tools.

BUILD03 is an additive product view over the existing C1 and BUILD02 contracts.
It stores no canonical state, performs no registry operation and has no
authority to activate an assignment, permission, mandate or execution.
"""
from __future__ import annotations

import copy
import datetime as dt
import json
import re
from typing import Any, Iterable

from obsidia_product_organization_assignments_v1 import (
    build_organization_actor_assignment_profile,
    _assignment_temporal_status,
)
from periphery.company_model_compat_v0 import canonical_hash
from periphery.company_model_v0 import verify_company_model_snapshot_v0

SCHEMA = "OBSIDIA_P1_ORGANIZATION_LIFECYCLE_EXTENSION_V1"
PROFILE_SCHEMA = "P1_PRODUCT_ORGANIZATION_LIFECYCLE_PROFILE_V1"
UNIT_KINDS = frozenset({
    "ORGANIZATION", "GROUP", "ENTITY", "SUBSIDIARY", "ESTABLISHMENT",
    "DIRECTORATE", "DEPARTMENT", "SERVICE", "TEAM", "PROJECT",
    "WORKING_GROUP", "FUNCTIONAL_UNIT", "TECHNICAL_UNIT",
    "TEMPORARY_STRUCTURE", "UNKNOWN",
})
RELATION_KINDS = frozenset({
    "UNIT_BELONGS_TO_ORGANIZATION", "UNIT_PARENT_OF_UNIT",
    "UNIT_FUNCTIONALLY_REPORTS_TO", "UNIT_SUPERVISED_BY",
    "UNIT_COORDINATES_WITH", "UNIT_COLLABORATES_WITH",
    "UNIT_DEPENDS_ON_UNIT", "UNIT_RESPONSIBLE_FOR_RESOURCE",
    "UNIT_RESPONSIBLE_FOR_SERVICE", "UNIT_INTERORGANIZATION_RELATION",
})
TRANSITION_KINDS = frozenset({
    "UNIT_CREATE", "UNIT_CLOSE", "ASSIGN", "MODIFY_ASSIGNMENT",
    "RENEW_ASSIGNMENT", "SUSPEND_ASSIGNMENT", "RESUME_ASSIGNMENT",
    "TRANSFER_ASSIGNMENT", "TEMPORARY_REPLACEMENT",
    "PERMANENT_REPLACEMENT", "CHANGE_FUNCTION", "END_ASSIGNMENT",
    "ARCHIVE_ASSIGNMENT",
})
_REF = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:/-]{0,200}$")
_HASH = re.compile(r"^[a-f0-9]{64}$")
_UNIT_FIELDS = {
    "unit_ref", "organization_ref", "owner_organization_ref", "unit_kind", "label_ref", "claim_state", "state",
    "valid_from_utc", "valid_until_utc", "function_refs", "actor_refs",
    "resource_refs", "provenance_refs", "evidence_refs",
}
_REL_FIELDS = {
    "relation_ref", "organization_ref", "relation_kind", "from_ref", "to_ref",
    "claim_state", "valid_from_utc", "valid_until_utc", "provenance_refs",
    "evidence_refs",
}
_EVENT_FIELDS = {
    "transition_ref", "organization_ref", "transition_kind", "source_assignment_ref",
    "target_assignment_ref", "target_unit_ref", "proposed_assignment", "proposed_unit",
    "initial_state", "proposed_state", "reference_time_utc", "effective_at_utc",
    "reason_ref", "scope_refs", "provenance_refs", "evidence_refs",
    "dependency_refs", "expected_c1_snapshot_hash", "expected_build02_extension_hash",
    "claim_state",
}
_GUARANTEES = {
    "organization_recognized": False,
    "identity_authenticated": False,
    "authority_granted": False,
    "permission_granted": False,
    "mandate_activated": False,
    "execution_authorized": False,
    "registry_mutated": False,
}


def build_organization_lifecycle_extension(
    *, company_model_snapshot: dict[str, Any], actor_assignment_extension: dict[str, Any],
    units: Iterable[dict[str, Any]] = (), relations: Iterable[dict[str, Any]] = (),
    transitions: Iterable[dict[str, Any]] = (),
) -> dict[str, Any]:
    """Create a deterministic declared structure and transition candidate."""
    valid, reason = verify_company_model_snapshot_v0(company_model_snapshot)
    if not valid:
        raise ValueError(f"C1_SNAPSHOT_INVALID:{reason}")
    b02 = build_organization_actor_assignment_profile(
        company_model_snapshot=company_model_snapshot,
        actor_assignment_extension=actor_assignment_extension,
        reference_time_utc="2000-01-01T00:00:00Z",
    )
    if b02.get("organization_reference") != company_model_snapshot["organization_id"]:
        raise ValueError("BUILD02_EXTENSION_INVALID_OR_UNBOUND")
    b02_hash = b02.get("actor_assignment_extension_reference")
    if not isinstance(b02_hash, str) or not _HASH.fullmatch(b02_hash):
        raise ValueError("BUILD02_EXTENSION_HASH_REQUIRED")
    body = {
        "schema": SCHEMA,
        "organization_id": company_model_snapshot["organization_id"],
        "company_model_snapshot_hash": company_model_snapshot["snapshot_hash"],
        "actor_assignment_extension_hash": actor_assignment_extension.get("extension_hash"),
        "units": _normalize_units(units, company_model_snapshot["organization_id"]),
        "relations": _normalize_relations(relations, company_model_snapshot["organization_id"]),
        "transitions": _normalize_transitions(
            transitions, company_model_snapshot["organization_id"],
            company_model_snapshot["snapshot_hash"], b02_hash),
    }
    _ensure_json(body)
    return {**body, "extension_hash": canonical_hash(body)}


def build_organization_lifecycle_profile(
    *, company_model_snapshot: dict[str, Any], actor_assignment_extension: dict[str, Any],
    organization_lifecycle_extension: Any, reference_time_utc: str,
) -> dict[str, Any]:
    """Compose C1, BUILD01, BUILD02 and BUILD03 at an explicit instant."""
    base = build_organization_actor_assignment_profile(
        company_model_snapshot=company_model_snapshot,
        actor_assignment_extension=actor_assignment_extension,
        reference_time_utc=reference_time_utc,
    )
    errors = _verify_lifecycle_extension(organization_lifecycle_extension)
    diagnostics: list[dict[str, Any]] = []
    at, time_error = _parse_time(reference_time_utc)
    if time_error:
        diagnostics.append(_diag("ERROR", "REFERENCE_TIME_INVALID", None, time_error))
    diagnostics.extend(_diag("ERROR", e, None, e) for e in errors)
    b02_ref = base.get("actor_assignment_extension_reference")
    c1_status = base.get("build01_organization_profile", {}).get("c1_verification", {}).get("status")
    bound = (not errors and not time_error and c1_status == "STRUCTURALLY_VALID_UNAUTHENTICATED_CLAIMS"
             and isinstance(b02_ref, str) and _HASH.fullmatch(b02_ref) is not None
             and organization_lifecycle_extension["organization_id"] == base.get("organization_reference")
             and organization_lifecycle_extension["company_model_snapshot_hash"] == base.get("company_model_snapshot_reference")
             and organization_lifecycle_extension["actor_assignment_extension_hash"] == b02_ref)
    if not errors and not bound:
        diagnostics.append(_diag("ERROR", "LIFECYCLE_REFERENCE_MISMATCH", None,
                                 "C1, BUILD02, organization or snapshot references differ."))
    units = copy.deepcopy(organization_lifecycle_extension["units"]) if bound else []
    relations = copy.deepcopy(organization_lifecycle_extension["relations"]) if bound else []
    transitions = copy.deepcopy(organization_lifecycle_extension["transitions"]) if bound else []
    if bound:
        diagnostics.extend(_structure_diagnostics(base, organization_lifecycle_extension, at))
        for event in transitions:
            effective, error = _parse_time(event.get("effective_at_utc"))
            if error or effective is None:
                diagnostics.append(_diag("ERROR", "TRANSITION_EFFECTIVE_TIME_INVALID", event.get("transition_ref"), error or "Missing effective time."))
            elif effective > at:
                diagnostics.append(_diag("UNKNOWN", "TRANSITION_FUTURE_AT_REFERENCE_TIME", event.get("transition_ref"), "Candidate is later than the explicit profile time."))
    diagnostics = _sort_diagnostics(diagnostics)
    structure = _structure_view(base, units, relations, at) if bound else {"units": [], "relations": []}
    assignments = copy.deepcopy(base.get("assignments", [])) if bound else []
    result = {
        "schema": PROFILE_SCHEMA,
        "status": "BOUND_DECLARATIVE_PROFILE" if bound else "HOLD_INVALID_OR_UNBOUND",
        "state_kind": "DECLARED_STATE",
        "organization_reference": base.get("organization_reference"),
        "company_model_snapshot_reference": base.get("company_model_snapshot_reference"),
        "build01_profile": base.get("build01_organization_profile"),
        "build02_profile": base,
        "build03_extension_reference": organization_lifecycle_extension.get("extension_hash") if bound else None,
        "reference_time_utc": _format_time(at),
        "structure": structure,
        "assignments": assignments,
        "transition_candidates": transitions,
        "diagnostics": diagnostics,
        "incoherences": [d for d in diagnostics if d["category"] == "ERROR"],
        "unknowns": [d for d in diagnostics if d["category"] == "UNKNOWN"],
        "external_proofs_required": [
            "ORGANIZATION_AND_UNIT_IDENTITY_AUTHENTICATION",
            "ACTOR_IDENTITY_AND_ASSIGNMENT_AUTHENTICATION",
            "RELATIONSHIP_AND_EVIDENCE_AUTHENTICITY",
            "SEPARATE_NATIVE_MANDATE_OR_PERMISSION_REVIEW_WHERE_REFERENCED",
        ],
        "contract_limits": [
            "C1_SCHEMA_UNCHANGED_AND_DOES_NOT_REPRESENT_FULL_ORGANIZATIONAL_STRUCTURE",
            "BUILD03_STRUCTURE_AND_TRANSITIONS_ARE_ADDITIVE_DECLARATIONS",
            "DECLARED_EFFECTIVE_TIME_DOES_NOT_ACTIVATE_OR_REVOKE_CANONICAL_STATE",
            "LOCAL_HASH_CHAIN_IS_NOT_EXTERNALLY_TRUSTED_OR_ANTI_ROLLBACK",
        ],
        **_GUARANTEES,
    }
    result["profile_hash"] = canonical_hash(result)
    return result


def organization_structure(profile: dict[str, Any]) -> dict[str, Any]:
    """Return the declared organization structure projection without mutation."""
    return copy.deepcopy(profile.get("structure", {"units": [], "relations": []}))


def actors_in_unit(profile: dict[str, Any], unit_ref: str) -> list[dict[str, Any]]:
    """List declared actors with an in-effect assignment to one unit."""
    actors = {a.get("actor_ref"): a for a in profile.get("build02_profile", {}).get("actors", [])}
    refs = sorted({a.get("actor_ref") for a in profile.get("assignments", [])
                   if a.get("unit_ref") == unit_ref and a.get("temporal_status") == "IN_EFFECT_AS_DECLARED"})
    return [copy.deepcopy(actors[ref]) for ref in refs if ref in actors]


def actors_in_function(profile: dict[str, Any], function_ref: str) -> list[dict[str, Any]]:
    """List actors holding a declared function at the profile's explicit time."""
    actors = {a.get("actor_ref"): a for a in profile.get("build02_profile", {}).get("actors", [])}
    refs = sorted({a.get("actor_ref") for a in profile.get("assignments", [])
                   if a.get("function_ref") == function_ref and a.get("temporal_status") == "IN_EFFECT_AS_DECLARED"})
    return [copy.deepcopy(actors[ref]) for ref in refs if ref in actors]


def units_depending_on(profile: dict[str, Any], unit_ref: str) -> list[dict[str, Any]]:
    """List units with an explicitly declared dependency on the target unit."""
    units = {u.get("unit_ref"): u for u in profile.get("structure", {}).get("units", [])}
    rels = profile.get("structure", {}).get("relations", [])
    refs = sorted({r.get("from_ref") for r in rels if r.get("relation_kind") == "UNIT_DEPENDS_ON_UNIT" and r.get("to_ref") == unit_ref})
    return [copy.deepcopy(units[ref]) for ref in refs if ref in units]


def responsible_actors_for_resource(profile: dict[str, Any], resource_ref: str) -> list[dict[str, Any]]:
    """List actors linked to a resource by currently declared assignments."""
    actors = {a.get("actor_ref"): a for a in profile.get("build02_profile", {}).get("actors", [])}
    refs = sorted({a.get("actor_ref") for a in profile.get("assignments", [])
                   if resource_ref in a.get("resource_refs", []) and a.get("temporal_status") == "IN_EFFECT_AS_DECLARED"})
    return [copy.deepcopy(actors[ref]) for ref in refs if ref in actors]


def responsibilities_for_actor(profile: dict[str, Any], actor_ref: str) -> list[dict[str, Any]]:
    """List declared responsibilities reached through in-effect assignments."""
    refs = sorted({responsibility for a in profile.get("assignments", [])
                   if a.get("actor_ref") == actor_ref and a.get("temporal_status") == "IN_EFFECT_AS_DECLARED"
                   for responsibility in a.get("responsibility_refs", [])})
    records = {r.get("responsibility_ref"): r for r in profile.get("build02_profile", {}).get("responsibilities", [])}
    return [copy.deepcopy(records[ref]) for ref in refs if ref in records]


def project_organization_change(
    *, company_model_snapshot: dict[str, Any], actor_assignment_extension: dict[str, Any],
    organization_lifecycle_extension: Any, reference_time_utc: str,
    transition_refs: Iterable[str] | None = None,
) -> dict[str, Any]:
    """Return a detached candidate projection; never mutates its inputs."""
    profile = build_organization_lifecycle_profile(
        company_model_snapshot=company_model_snapshot,
        actor_assignment_extension=actor_assignment_extension,
        organization_lifecycle_extension=organization_lifecycle_extension,
        reference_time_utc=reference_time_utc,
    )
    refs = set(transition_refs) if transition_refs is not None else None
    all_events = organization_lifecycle_extension.get("transitions", []) if type(organization_lifecycle_extension) is dict else []
    events = [copy.deepcopy(e) for e in all_events if refs is None or e.get("transition_ref") in refs]
    before_assignments = copy.deepcopy(profile.get("build02_profile", {}).get("assignments", []))
    before_units = copy.deepcopy(profile.get("build02_profile", {}).get("units", []))
    diagnostics = list(profile["diagnostics"])
    if refs is not None:
        found = {e.get("transition_ref") for e in events}
        diagnostics.extend(_diag("ERROR", "TRANSITION_REFERENCE_UNKNOWN", x, "Requested transition reference does not exist.") for x in sorted(refs - found))
    if profile["status"] != "BOUND_DECLARATIVE_PROFILE":
        return _projection_result(profile, before_assignments, before_units, diagnostics, applied=[])
    seen: set[str] = set()
    duplicate_refs = {e.get("transition_ref") for e in events if e.get("transition_ref") in seen or seen.add(e.get("transition_ref"))}
    if duplicate_refs:
        diagnostics.extend(_diag("ERROR", "TRANSITION_DUPLICATE", ref, "Transition identifiers must be unique.") for ref in sorted(duplicate_refs))
    c1_hash = company_model_snapshot.get("snapshot_hash")
    b02_hash = actor_assignment_extension.get("extension_hash")
    for event in events:
        if event.get("expected_c1_snapshot_hash") not in (None, c1_hash):
            diagnostics.append(_diag("ERROR", "STALE_C1_SNAPSHOT", event.get("transition_ref"), "Candidate was prepared against a different C1 snapshot."))
        if event.get("expected_build02_extension_hash") not in (None, b02_hash):
            diagnostics.append(_diag("ERROR", "STALE_BUILD02_EXTENSION", event.get("transition_ref"), "Candidate was prepared against a different BUILD02 extension."))
    if any(d["category"] == "ERROR" for d in diagnostics):
        return _projection_result(profile, before_assignments, before_units, diagnostics, applied=[])
    at, _ = _parse_time(reference_time_utc)
    eligible = []
    for event in events:
        effective, error = _parse_time(event.get("effective_at_utc"))
        if error or effective is None:
            continue
        if effective <= at:
            eligible.append(event)
    eligible.sort(key=lambda e: (_parse_time(e["effective_at_utc"])[0], e["transition_ref"]))
    conflicts = _same_target_same_instant_conflicts(eligible)
    if conflicts:
        diagnostics.extend(_diag("ERROR", "CONCURRENT_TRANSITION_CONFLICT", ref, "Multiple incompatible candidates target the same record at one instant.") for ref in conflicts)
        return _projection_result(profile, before_assignments, before_units, diagnostics, applied=[])
    after_assignments = copy.deepcopy(before_assignments)
    after_units = copy.deepcopy(before_units)
    applied: list[str] = []
    assignment_index = {a.get("assignment_ref"): i for i, a in enumerate(after_assignments)}
    unit_index = {u.get("unit_ref"): i for i, u in enumerate(after_units)}
    for event in eligible:
        ok, code, detail = _apply_transition(event, after_assignments, assignment_index, after_units, unit_index)
        if not ok:
            diagnostics.append(_diag("ERROR", code, event.get("transition_ref"), detail))
            break
        applied.append(event["transition_ref"])
    ref_time, _ = _parse_time(reference_time_utc)
    if ref_time is not None:
        for row in after_assignments:
            row["temporal_status"] = _assignment_temporal_status(row, ref_time)
    if any(d["category"] == "ERROR" for d in diagnostics):
        return _projection_result(profile, before_assignments, before_units, diagnostics, applied=[])
    diagnostics.extend(_projected_state_diagnostics(profile, after_assignments, after_units, applied))
    comparison = compare_organization_states(
        {"assignments": before_assignments, "units": before_units},
        {"assignments": after_assignments, "units": after_units},
    )
    impacts = analyze_organization_change(
        before_assignments=before_assignments, after_assignments=after_assignments,
        units=after_units, relations=organization_lifecycle_extension["relations"],
        applied_transition_refs=applied,
        transition_causes=_transition_cause_map(eligible, set(applied)),
    )
    return _projection_result(profile, after_assignments, after_units, diagnostics,
                              applied=applied, comparison=comparison, impacts=impacts)


def compare_organization_states(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    """Stable structural comparison of declared or projected state bundles."""
    changes: dict[str, Any] = {}
    for collection in ("units", "relations", "actors", "assignments", "responsibilities", "resources"):
        left = _records_by_ref(before.get(collection, []), collection)
        right = _records_by_ref(after.get(collection, []), collection)
        added = sorted(set(right) - set(left))
        removed = sorted(set(left) - set(right))
        modified = sorted(ref for ref in set(left) & set(right) if canonical_hash(left[ref]) != canonical_hash(right[ref]))
        changes[collection] = {
            "added": [{"reference": ref, "value": right[ref]} for ref in added],
            "removed": [{"reference": ref, "value": left[ref]} for ref in removed],
            "modified": [{"reference": ref, "before": left[ref], "after": right[ref]} for ref in modified],
            "unchanged_references": sorted(ref for ref in set(left) & set(right) if ref not in modified),
        }
    changes["mandates_to_reexamine"] = sorted({
        item.get("mandate_ref") for item in [*before.get("assignments", []), *after.get("assignments", [])]
        if item.get("mandate_ref") and item.get("assignment_ref") in {
            x["reference"] for x in changes["assignments"]["modified"]
        } | {x["reference"] for x in changes["assignments"]["removed"]}
    })
    changes["unknowns_remaining"] = [
        "AUTHENTICITY_OF_DECLARED_STRUCTURE_AND_TRANSITIONS",
        "LEGAL_OR_SOVEREIGN_EFFECT_OF_ASSIGNMENT_OR_MANDATE_REFERENCES",
    ]
    changes["state_kinds"] = {"before": "OBSERVED_OR_DECLARED_INPUT", "after": "PROJECTED_STATE"}
    changes["projection_authorized"] = False
    changes["comparison_hash"] = canonical_hash(changes)
    return changes


def analyze_organization_change(
    *, before_assignments: list[dict[str, Any]], after_assignments: list[dict[str, Any]],
    units: list[dict[str, Any]], relations: list[dict[str, Any]],
    applied_transition_refs: list[str], transition_causes: dict[str, list[str]] | None = None,
) -> dict[str, Any]:
    """Explain direct and relation-supported potential impacts without scoring."""
    before = _in_effect(before_assignments)
    after = _in_effect(after_assignments)
    impacts: list[dict[str, Any]] = []
    before_ids, after_ids = {a.get("assignment_ref") for a in before}, {a.get("assignment_ref") for a in after}
    causes = transition_causes or {}
    for old in before:
        if old.get("assignment_ref") in after_ids:
            continue
        ref = old.get("assignment_ref")
        path = [*causes.get(ref, []), ref]
        cause = _impact("DIRECT", "ASSIGNMENT_CHANGED", ref, path,
                        "A declared in-effect assignment is absent from the projected in-effect set.")
        impacts.append(cause)
        if old.get("function_ref") and not any(a.get("function_ref") == old["function_ref"] for a in after):
            impacts.append(_impact("DIRECT", "FUNCTION_WITHOUT_IN_EFFECT_DECLARED_HOLDER", old["function_ref"], [*causes.get(ref, []), ref, old["function_ref"]], "Function was covered before and has no projected in-effect declared assignment."))
        for resp in old.get("responsibility_refs", []):
            if not any(resp in a.get("responsibility_refs", []) for a in after):
                impacts.append(_impact("DIRECT", "RESPONSIBILITY_WITHOUT_PROJECTED_ASSIGNMENT", resp, [*causes.get(ref, []), ref, resp], "Responsibility reference loses its in-effect assignment link; substantive coverage remains unknown."))
        for resource in old.get("resource_refs", []):
            if not any(resource in a.get("resource_refs", []) for a in after):
                impacts.append(_impact("DIRECT", "RESOURCE_RESPONSIBLE_ACTOR_LINK_CHANGED", resource, [*causes.get(ref, []), ref, resource], "No projected in-effect assignment retains this resource reference."))
        if old.get("mandate_ref"):
            impacts.append(_impact("DIRECT", "MANDATE_REEXAMINATION_REQUIRED", old["mandate_ref"], [*causes.get(ref, []), ref, old["mandate_ref"]], "The assignment changed; the mandate reference is not transferred or revoked and requires separate native review."))
    for new in after:
        if new.get("assignment_ref") not in before_ids and new.get("mandate_ref"):
            impacts.append(_impact("POTENTIAL", "NEW_ASSIGNMENT_MANDATE_NOT_INHERITED", new["assignment_ref"], [*causes.get(new.get("assignment_ref"), []), new["assignment_ref"]], "A new assignment does not inherit mandate, permission, delegation or approval rights."))
    for unit in units:
        if unit.get("state") != "CLOSED_DECLARED":
            continue
        ref = unit.get("unit_ref")
        linked = [a for a in before if a.get("unit_ref") == ref]
        for row in sorted(linked, key=lambda a: a.get("assignment_ref", "")):
            assignment_ref = row.get("assignment_ref")
            impacts.append(_impact("DIRECT", "UNIT_CLOSED_WITH_PRIOR_ASSIGNMENT", ref, [*causes.get(ref, []), assignment_ref, ref], "Unit closure intersects a prior in-effect assignment; reassignment is not inferred."))
            for responsibility_ref in row.get("responsibility_refs", []):
                impacts.append(_impact("POTENTIAL", "UNIT_CLOSED_RESPONSIBILITY_REVIEW_REQUIRED", responsibility_ref, [*causes.get(ref, []), assignment_ref, ref, responsibility_ref], "The assignment linked to this responsibility was attached to a closed unit; coverage must be reviewed."))
            for resource_ref in row.get("resource_refs", []):
                impacts.append(_impact("POTENTIAL", "UNIT_CLOSED_RESOURCE_LINK_REVIEW_REQUIRED", resource_ref, [*causes.get(ref, []), assignment_ref, ref, resource_ref], "The resource link was attached to an assignment in a closed unit; ownership or stewardship is not inferred."))
    if not applied_transition_refs:
        impacts.append(_impact("UNKNOWN", "NO_APPLIED_TRANSITIONS", None, [], "No transition was effective by the requested reference time."))
    # Singleton support is observable only; this does not label the situation as an issue.
    actor_counts: dict[str, int] = {}
    for row in after:
        actor_counts[row.get("actor_ref")] = actor_counts.get(row.get("actor_ref"), 0) + 1
    for actor_ref, count in sorted(actor_counts.items()):
        if count == 1:
            impacts.append(_impact("POTENTIAL", "SINGLE_DECLARED_ASSIGNMENT_DEPENDENCY_OBSERVED", actor_ref, [actor_ref], "One projected in-effect assignment is observable for this actor; qualification requires an explicit continuity or coverage rule."))
    responsibilities_by_actor: dict[str, set[str]] = {}
    responsibility_holders: dict[str, set[str]] = {}
    responsibility_assignments: dict[str, set[str]] = {}
    resource_holders: dict[str, set[str]] = {}
    resource_assignments: dict[str, set[str]] = {}
    for row in after:
        actor_ref = row.get("actor_ref")
        assignment_ref = row.get("assignment_ref")
        for responsibility_ref in row.get("responsibility_refs", []):
            responsibilities_by_actor.setdefault(actor_ref, set()).add(responsibility_ref)
            responsibility_holders.setdefault(responsibility_ref, set()).add(actor_ref)
            responsibility_assignments.setdefault(responsibility_ref, set()).add(assignment_ref)
        for resource_ref in row.get("resource_refs", []):
            resource_holders.setdefault(resource_ref, set()).add(actor_ref)
            resource_assignments.setdefault(resource_ref, set()).add(assignment_ref)
    for actor_ref, refs in sorted(responsibilities_by_actor.items()):
        if len(refs) > 1:
            path = sorted({*refs, *(a for ref in refs for a in responsibility_assignments.get(ref, set()))})
            impacts.append(_impact("POTENTIAL", "RESPONSIBILITY_CONCENTRATION_OBSERVED", actor_ref, path,
                                   f"This declared actor is linked to {len(refs)} distinct in-effect responsibility references; no risk or criticality threshold is inferred."))
    for responsibility_ref, holders in sorted(responsibility_holders.items()):
        if len(holders) == 1:
            impacts.append(_impact("POTENTIAL", "SINGLE_DECLARED_RESPONSIBILITY_HOLDER_OBSERVED", responsibility_ref,
                                   sorted({responsibility_ref, *holders, *responsibility_assignments[responsibility_ref]}),
                                   "One actor reference is linked to this responsibility in the projected assignment set; whether this is acceptable requires an explicit coverage rule."))
    for resource_ref, holders in sorted(resource_holders.items()):
        if len(holders) == 1:
            impacts.append(_impact("POTENTIAL", "SINGLE_DECLARED_RESOURCE_STEWARD_OBSERVED", resource_ref,
                                   sorted({resource_ref, *holders, *resource_assignments[resource_ref]}),
                                   "One actor reference is linked to this resource in the projected assignment set; this is descriptive and not an anomaly by itself."))
    # Indirect impacts are only emitted when an explicit dependency relation connects a changed unit.
    changed_units = {u.get("unit_ref") for u in units if u.get("state") == "CLOSED_DECLARED"}
    for relation in relations:
        if relation.get("relation_kind") == "UNIT_DEPENDS_ON_UNIT" and relation.get("to_ref") in changed_units:
            impacts.append(_impact("INDIRECT", "DECLARED_UNIT_DEPENDENCY_AFFECTED", relation.get("from_ref"), [*causes.get(relation.get("to_ref"), []), relation.get("relation_ref"), relation.get("from_ref"), relation.get("to_ref")], "An explicit unit dependency points to a changed unit; operational effect is not inferred."))
    impacts.sort(key=lambda x: (x["impact_type"], x["code"], x.get("object_ref") or "", tuple(x["justification_path"])))
    return {"schema": "P1_PRODUCT_BUILD03_IMPACT_ANALYSIS_V1", "impacts": impacts,
            "counts_by_type": {k: sum(1 for x in impacts if x["impact_type"] == k) for k in ("DIRECT", "INDIRECT", "POTENTIAL", "UNKNOWN")},
            "observed_responsibility_concentrations": [{"actor_ref": ref, "declared_responsibility_count": len(values), "responsibility_refs": sorted(values)} for ref, values in sorted(responsibilities_by_actor.items()) if len(values) > 1],
            "single_holder_observations": {"responsibilities": {ref: sorted(holders) for ref, holders in sorted(responsibility_holders.items()) if len(holders) == 1}, "resources": {ref: sorted(holders) for ref, holders in sorted(resource_holders.items()) if len(holders) == 1}},
            "economic_impact_assessed": False, "legal_fault_assessed": False,
            "automatic_revocation": False, "score": None, "impact_hash": canonical_hash(impacts)}


def replay_organization_transitions(
    *, company_model_snapshot: dict[str, Any], actor_assignment_extension: dict[str, Any],
    organization_lifecycle_extension: dict[str, Any], reference_time_utc: str,
) -> dict[str, Any]:
    """Replay document-local candidate transitions and report deterministic hashes."""
    first = project_organization_change(
        company_model_snapshot=company_model_snapshot,
        actor_assignment_extension=actor_assignment_extension,
        organization_lifecycle_extension=organization_lifecycle_extension,
        reference_time_utc=reference_time_utc,
    )
    second = project_organization_change(
        company_model_snapshot=company_model_snapshot,
        actor_assignment_extension=actor_assignment_extension,
        organization_lifecycle_extension=organization_lifecycle_extension,
        reference_time_utc=reference_time_utc,
    )
    return {
        "schema": "P1_PRODUCT_BUILD03_DOCUMENTARY_REPLAY_V1",
        "status": "MATCH" if first["projection_hash"] == second["projection_hash"] else "DIVERGED",
        "input_extension_hash": organization_lifecycle_extension.get("extension_hash"),
        "first_projection_hash": first["projection_hash"],
        "replayed_projection_hash": second["projection_hash"],
        "replay_matches": first["projection_hash"] == second["projection_hash"],
        "history_chain": build_documentary_history(organization_lifecycle_extension),
        "externally_trusted": False, "anti_rollback": False,
        "projection_authorized": False,
        "result": first,
        **_GUARANTEES,
    }


def build_documentary_history(extension: dict[str, Any]) -> dict[str, Any]:
    """Hash a local candidate history without claiming external trust."""
    events = sorted(copy.deepcopy(extension.get("transitions", [])), key=lambda e: (e.get("effective_at_utc") or "", e.get("transition_ref") or ""))
    prior = "0" * 64
    rows = []
    for index, event in enumerate(events, 1):
        body = {"sequence": index, "previous_hash": prior, "transition": event}
        digest = canonical_hash(body)
        rows.append({**body, "entry_hash": digest})
        prior = digest
    verified = verify_documentary_history({"entries": rows, "head_hash": prior})
    return {"schema": "P1_PRODUCT_BUILD03_LOCAL_HISTORY_V1", "entries": rows,
            "head_hash": prior, "verification": verified,
            "trust_scope": "LOCAL_UNKEYED_HASH_CHAIN_ONLY", "anti_rollback": False}


def verify_documentary_history(history: Any) -> dict[str, Any]:
    if type(history) is not dict or set(history) != {"entries", "head_hash"} or type(history.get("entries")) is not list:
        return {"valid": False, "reason": "HISTORY_SCHEMA_INVALID"}
    prior = "0" * 64
    for index, row in enumerate(history["entries"], 1):
        if type(row) is not dict or row.get("sequence") != index or row.get("previous_hash") != prior:
            return {"valid": False, "reason": "HISTORY_LINK_INVALID", "index": index}
        body = {k: row[k] for k in ("sequence", "previous_hash", "transition")}
        expected = canonical_hash(body)
        if row.get("entry_hash") != expected:
            return {"valid": False, "reason": "HISTORY_ENTRY_HASH_INVALID", "index": index}
        prior = expected
    if history.get("head_hash") != prior:
        return {"valid": False, "reason": "HISTORY_HEAD_HASH_INVALID"}
    return {"valid": True, "entries_checked": len(history["entries"]), "external_authenticity": "NOT_ESTABLISHED"}


def _projection_result(profile: dict[str, Any], assignments: list[dict[str, Any]], units: list[dict[str, Any]],
                       diagnostics: list[dict[str, Any]], *, applied: list[str],
                       comparison: dict[str, Any] | None = None, impacts: dict[str, Any] | None = None) -> dict[str, Any]:
    ordered = _sort_diagnostics(diagnostics)
    result = {
        "schema": "P1_PRODUCT_BUILD03_PROJECTION_V1",
        "status": "PROJECTED_CANDIDATE" if not any(d["category"] == "ERROR" for d in ordered) else "HOLD_INVALID_CANDIDATE",
        "state_kind": "PROJECTED_STATE",
        "organization_reference": profile.get("organization_reference"),
        "company_model_snapshot_reference": profile.get("company_model_snapshot_reference"),
        "build02_extension_reference": profile.get("build02_profile", {}).get("actor_assignment_extension_reference"),
        "reference_time_utc": profile.get("reference_time_utc"),
        "assignments": assignments,
        "units": units,
        "applied_transition_refs": applied,
        "diagnostics": ordered,
        "before_after": comparison or compare_organization_states({"assignments": [], "units": []}, {"assignments": assignments, "units": units}),
        "impact_analysis": impacts or {"schema": "P1_PRODUCT_BUILD03_IMPACT_ANALYSIS_V1", "impacts": [], "score": None},
        "permission_inheritance": "PROHIBITED_NOT_PROJECTED",
        "mandate_inheritance": "PROHIBITED_REQUIRES_SEPARATE_NATIVE_REVIEW",
        "projection_authorized": False,
        **_GUARANTEES,
    }
    result["projection_hash"] = canonical_hash(result)
    return result


def _apply_transition(event: dict[str, Any], assignments: list[dict[str, Any]], assignment_index: dict[str, int],
                      units: list[dict[str, Any]], unit_index: dict[str, int]) -> tuple[bool, str, str]:
    kind, ref = event["transition_kind"], event.get("transition_ref")
    effective = event["effective_at_utc"]
    if kind == "UNIT_CREATE":
        unit = event.get("proposed_unit")
        if type(unit) is not dict or unit.get("unit_ref") in unit_index:
            return False, "PROPOSED_UNIT_INVALID_OR_DUPLICATE", "UNIT_CREATE requires a new typed unit reference."
        try:
            unit = _normalize_units([unit], event.get("organization_ref"))[0]
        except (TypeError, ValueError):
            return False, "PROPOSED_UNIT_SCHEMA_INVALID", "Proposed unit does not satisfy the BUILD03 unit contract."
        unit_index[unit["unit_ref"]] = len(units)
        units.append(copy.deepcopy(unit))
        return True, "", ""
    if kind == "UNIT_CLOSE":
        unit_ref = event.get("target_unit_ref")
        idx = unit_index.get(unit_ref)
        if idx is None:
            return False, "UNIT_CLOSE_REFERENCE_UNKNOWN", "UNIT_CLOSE source reference must identify a declared unit."
        units[idx]["state"] = "CLOSED_DECLARED"
        units[idx]["valid_until_utc"] = effective
        return True, "", ""
    if kind == "ASSIGN":
        proposed = event.get("proposed_assignment")
        if type(proposed) is not dict:
            return False, "PROPOSED_ASSIGNMENT_REQUIRED", "ASSIGN requires a new separately declared assignment record."
        code, detail = _validate_proposed_assignment(proposed, event, assignments, assignment_index, None)
        if code:
            return False, code, detail
        proposed = copy.deepcopy(proposed)
        proposed["lifecycle_state"] = "DECLARED_ACTIVE"
        assignment_index[proposed["assignment_ref"]] = len(assignments)
        assignments.append(proposed)
        return True, "", ""
    source_ref = event.get("source_assignment_ref") or event.get("target_assignment_ref")
    idx = assignment_index.get(source_ref)
    if kind == "ASSIGN" and source_ref is None:
        idx = None
    elif idx is None:
        return False, "SOURCE_ASSIGNMENT_UNKNOWN", "Transition references an assignment absent from the base snapshot."
    if kind in {"SUSPEND_ASSIGNMENT", "RESUME_ASSIGNMENT"}:
        row = assignments[idx]
        if kind == "SUSPEND_ASSIGNMENT":
            row["lifecycle_state"] = "SUSPENDED_DECLARED"
        else:
            if row.get("lifecycle_state") != "SUSPENDED_DECLARED":
                return False, "RESUME_REQUIRES_DECLARED_SUSPENSION", "Only a declared suspended assignment can be resumed in projection."
            row["lifecycle_state"] = "DECLARED_ACTIVE"
        return True, "", ""
    if kind in {"END_ASSIGNMENT", "ARCHIVE_ASSIGNMENT", "TRANSFER_ASSIGNMENT", "TEMPORARY_REPLACEMENT", "PERMANENT_REPLACEMENT", "CHANGE_FUNCTION", "MODIFY_ASSIGNMENT", "RENEW_ASSIGNMENT"}:
        source = assignments[idx]
        start, start_error = _parse_time(source.get("valid_from_utc"))
        end, end_error = _parse_time(source.get("expires_utc")) if source.get("expires_utc") else (None, None)
        at, at_error = _parse_time(effective)
        if start_error or at_error or at is None or (end_error is None and end and at >= end) or (start and at <= start):
            return False, "TRANSITION_TIME_OUTSIDE_SOURCE_INTERVAL", "Effective time must fall strictly after source start and before source end; end bounds are exclusive."
        source["expires_utc"] = effective
        source["validity_kind"] = "FIXED_TERM"
        proposed = event.get("proposed_assignment")
        if kind != "END_ASSIGNMENT" and kind != "ARCHIVE_ASSIGNMENT":
            if type(proposed) is not dict:
                return False, "PROPOSED_ASSIGNMENT_REQUIRED", "This transition requires a separately declared target assignment."
            code, detail = _validate_proposed_assignment(proposed, event, assignments, assignment_index, source_ref)
            if code:
                return False, code, detail
            proposed = copy.deepcopy(proposed)
            proposed["lifecycle_state"] = "DECLARED_ACTIVE"
            assignment_index[proposed["assignment_ref"]] = len(assignments)
            assignments.append(proposed)
        return True, "", ""
    return False, "TRANSITION_KIND_NOT_SUPPORTED", f"Unsupported transition kind: {kind!r}."


def _projected_state_diagnostics(profile: dict[str, Any], assignments: list[dict[str, Any]], units: list[dict[str, Any]], applied: list[str]) -> list[dict[str, Any]]:
    out = []
    actor_refs = {a.get("actor_ref") for a in profile.get("build02_profile", {}).get("actors", [])}
    unit_refs = {u.get("unit_ref") for u in units}
    resource_refs = {r.get("resource_ref") for r in profile.get("build02_profile", {}).get("resources", [])}
    for row in assignments:
        if row.get("temporal_status") == "INVALID_INTERVAL":
            out.append(_diag("ERROR", "PROJECTED_ASSIGNMENT_INTERVAL_INVALID", row.get("assignment_ref"), "Projected assignment has an invalid or contradictory interval."))
        if row.get("actor_ref") not in actor_refs:
            out.append(_diag("ERROR", "PROJECTED_ACTOR_UNKNOWN", row.get("assignment_ref"), "Projected assignment actor is not in the organization-bound BUILD02 profile."))
        if row.get("unit_ref") and row.get("unit_ref") not in unit_refs:
            out.append(_diag("ERROR", "PROJECTED_UNIT_UNKNOWN", row.get("assignment_ref"), "Projected assignment unit is not in the declared structure."))
        missing_resources = sorted(set(row.get("resource_refs", [])) - resource_refs)
        for resource in missing_resources:
            out.append(_diag("UNKNOWN", "PROJECTED_RESOURCE_UNKNOWN", resource, "Resource reference is not resolved by the current BUILD02 profile."))
    return out


def _validate_proposed_assignment(proposed: dict[str, Any], event: dict[str, Any],
                                  assignments: list[dict[str, Any]], assignment_index: dict[str, int],
                                  source_ref: str | None) -> tuple[str | None, str]:
    if type(proposed) is not dict or set(proposed) - {
        "assignment_ref", "organization_ref", "actor_ref", "function_ref", "role_record_id", "unit_ref",
        "responsibility_refs", "resource_refs", "mission_ref", "contract_ref", "organization_relationship_kind",
        "scope_refs", "mandate_ref", "declaration_sha256", "claim_state", "lifecycle_state", "valid_from_utc",
        "expires_utc", "validity_kind", "temporal_basis_refs", "provenance_refs", "evidence_refs",
        "permissions", "rights", "delegations", "authorizations", "approval_power", "execution_authorized",
    }:
        return "PROPOSED_ASSIGNMENT_SCHEMA_INVALID", "Proposed assignment contains fields outside the BUILD02 contract."
    if not isinstance(proposed.get("assignment_ref"), str) or proposed.get("assignment_ref") in assignment_index or proposed.get("assignment_ref") == source_ref:
        return "PROPOSED_ASSIGNMENT_REFERENCE_DUPLICATE", "The proposed assignment must use a new reference."
    if proposed.get("organization_ref") != event.get("organization_ref"):
        return "CROSS_ORGANIZATION_ASSIGNMENT_REFUSED", "A product projection cannot transfer assignment across organizations without a separate justified contract."
    if proposed.get("actor_ref") not in {a.get("actor_ref") for a in assignments}:
        return "PROPOSED_ACTOR_UNKNOWN", "The proposed actor must already be declared in BUILD02."
    if any(k in proposed for k in ("permissions", "rights", "delegations", "authorizations", "approval_power", "execution_authorized")):
        return "AUTHORITY_INJECTION_REFUSED", "Assignment projection accepts no authority-bearing properties."
    if proposed.get("mandate_ref") is not None:
        return "MANDATE_MUST_NOT_BE_INHERITED", "A projected target assignment must not inherit a mandate reference."
    if proposed.get("valid_from_utc") != event.get("effective_at_utc"):
        return "PROPOSED_ASSIGNMENT_EFFECTIVE_TIME_MISMATCH", "Target assignment start must equal transition effective time."
    return None, ""


def _structure_view(base: dict[str, Any], units: list[dict[str, Any]], relations: list[dict[str, Any]], at: dt.datetime) -> dict[str, Any]:
    assignments = base.get("assignments", [])
    rows = []
    for unit in units:
        status = _interval_status(unit.get("valid_from_utc"), unit.get("valid_until_utc"), at)
        rows.append({**copy.deepcopy(unit), "temporal_status": "CLOSED_DECLARED" if unit.get("state") == "CLOSED_DECLARED" and status != "FUTURE" else status,
                     "in_effect_assignment_refs": sorted(a.get("assignment_ref") for a in assignments if a.get("unit_ref") == unit.get("unit_ref") and a.get("temporal_status") == "IN_EFFECT_AS_DECLARED")})
    active_relations = [{**copy.deepcopy(r), "temporal_status": _interval_status(r.get("valid_from_utc"), r.get("valid_until_utc"), at)}
                        for r in relations]
    return {"units": sorted(rows, key=lambda x: x["unit_ref"]), "relations": active_relations,
            "multiple_parenting_allowed": True, "state_kind": "DECLARED_STATE"}


def _structure_diagnostics(base: dict[str, Any], ext: dict[str, Any], at: dt.datetime) -> list[dict[str, Any]]:
    out = []
    units = {u["unit_ref"]: u for u in ext["units"]}
    known_units = set(units) | {u.get("unit_ref") for u in base.get("units", [])}
    actors = {a.get("actor_ref") for a in base.get("actors", [])}
    resources = {r.get("resource_ref") for r in base.get("resources", [])}
    assignment_by_ref = {a.get("assignment_ref"): a for a in base.get("assignments", [])}
    ids = [u.get("unit_ref") for u in ext["units"]]
    ids.extend(r.get("relation_ref") for r in ext["relations"])
    ids.extend(e.get("transition_ref") for e in ext["transitions"])
    duplicates = sorted({x for x in ids if ids.count(x) > 1})
    out.extend(_diag("ERROR", "DUPLICATE_STRUCTURE_REFERENCE", x, "Unit, relation and transition references must be unique within BUILD03.") for x in duplicates)
    for unit in ext["units"]:
        ref = unit["unit_ref"]
        if unit.get("organization_ref") != ext["organization_id"]:
            out.append(_diag("ERROR", "UNIT_ORGANIZATION_MISMATCH", ref, "Unit organization differs from the bound organization."))
        if unit.get("state") not in {"DECLARED_ACTIVE", "CLOSED_DECLARED", "UNKNOWN"}:
            out.append(_diag("ERROR", "UNIT_STATE_INVALID", ref, "Unit state is outside the declarative vocabulary."))
        if _interval_status(unit.get("valid_from_utc"), unit.get("valid_until_utc"), at) == "INVALID_INTERVAL":
            out.append(_diag("ERROR", "UNIT_INTERVAL_INVALID", ref, "Unit validity interval is invalid; end is exclusive."))
        for field, universe in (("actor_refs", actors), ("resource_refs", resources)):
            for value in unit.get(field, []):
                if value not in universe:
                    out.append(_diag("UNKNOWN", f"UNIT_{field.upper()}_UNKNOWN", value, "Reference is not present in the organization-bound BUILD02 profile."))
    parent_edges = []
    relation_refs = set()
    for rel in ext["relations"]:
        ref, kind = rel["relation_ref"], rel["relation_kind"]
        if rel.get("organization_ref") != ext["organization_id"]:
            out.append(_diag("ERROR", "RELATION_ORGANIZATION_MISMATCH", ref, "Relation is not bound to the extension organization."))
        if ref in relation_refs:
            out.append(_diag("ERROR", "DUPLICATE_RELATION_REFERENCE", ref, "Relation references must be unique."))
        relation_refs.add(ref)
        if kind not in RELATION_KINDS:
            out.append(_diag("NOT_REPRESENTED", "RELATION_KIND_NOT_REPRESENTED", ref, f"Relation kind {kind!r} is outside this version's explicit vocabulary."))
            continue
        if _interval_status(rel.get("valid_from_utc"), rel.get("valid_until_utc"), at) == "INVALID_INTERVAL":
            out.append(_diag("ERROR", "RELATION_INTERVAL_INVALID", ref, "Relation interval is invalid; end is exclusive."))
        if kind == "UNIT_BELONGS_TO_ORGANIZATION":
            if rel.get("from_ref") not in units or rel.get("to_ref") != ext["organization_id"]:
                out.append(_diag("ERROR", "UNIT_ORGANIZATION_RELATION_INVALID", ref, "Unit-to-organization relation endpoints do not match."))
        elif kind == "UNIT_INTERORGANIZATION_RELATION":
            if not rel.get("evidence_refs") or not rel.get("provenance_refs"):
                out.append(_diag("EXTERNAL_PROOF_REQUIRED", "INTERORGANIZATION_RELATION_JUSTIFICATION_REQUIRED", ref, "Cross-organization links require declared provenance and evidence references; references are not authenticated proof."))
            if rel.get("from_ref") not in known_units:
                out.append(_diag("ERROR", "RELATION_SOURCE_UNKNOWN", ref, "Relation source unit is unknown."))
        elif kind in {"UNIT_RESPONSIBLE_FOR_RESOURCE", "UNIT_RESPONSIBLE_FOR_SERVICE"}:
            if rel.get("from_ref") not in known_units:
                out.append(_diag("ERROR", "RELATION_SOURCE_UNKNOWN", ref, "Relation source unit is unknown."))
            if rel.get("to_ref") not in resources and not any(a.get("resource_ref") == rel.get("to_ref") for a in base.get("resources", [])):
                out.append(_diag("UNKNOWN", "RELATION_RESOURCE_UNKNOWN", ref, "Resource/service target is not represented in BUILD02."))
        else:
            for endpoint in (rel.get("from_ref"), rel.get("to_ref")):
                if endpoint not in known_units:
                    out.append(_diag("ERROR", "RELATION_UNIT_ENDPOINT_UNKNOWN", ref, f"Unit endpoint {endpoint!r} is unknown."))
        if kind == "UNIT_PARENT_OF_UNIT":
            parent_edges.append((rel["from_ref"], rel["to_ref"], ref))
    for source, target, ref in _cycles(parent_edges):
        out.append(_diag("ERROR", "UNIT_PARENT_CYCLE", ref, f"Explicit parent relation cycle includes {source!r} and {target!r}."))
    for unit in ext["units"]:
        if unit.get("unit_kind") != "ORGANIZATION" and unit["unit_ref"] not in {e[0] for e in parent_edges} and unit.get("state") != "CLOSED_DECLARED":
            out.append(_diag("UNKNOWN", "UNIT_HAS_NO_PARENT_RELATION", unit["unit_ref"], "No parent relation is declared; BUILD03 does not require every organization to be a tree."))
    for transition in ext["transitions"]:
        if transition.get("organization_ref") != ext["organization_id"]:
            out.append(_diag("ERROR", "TRANSITION_ORGANIZATION_MISMATCH", transition.get("transition_ref"), "Transition is not bound to the extension organization."))
        if transition.get("transition_kind") not in TRANSITION_KINDS:
            out.append(_diag("NOT_REPRESENTED", "TRANSITION_KIND_NOT_REPRESENTED", transition.get("transition_ref"), "Transition kind is not represented by this version."))
        if transition.get("source_assignment_ref") and transition.get("source_assignment_ref") not in assignment_by_ref and transition.get("transition_kind") not in {"UNIT_CREATE", "UNIT_CLOSE"}:
            out.append(_diag("ERROR", "TRANSITION_SOURCE_ASSIGNMENT_UNKNOWN", transition.get("transition_ref"), "Transition source assignment is not in BUILD02."))
    return out


def _normalize_units(values: Iterable[dict[str, Any]], org: str) -> list[dict[str, Any]]:
    rows = []
    for item in values:
        if type(item) is not dict or set(item) - _UNIT_FIELDS:
            raise ValueError("UNIT_SCHEMA_INVALID")
        source = copy.deepcopy(item)
        owner_ref = source.pop("owner_organization_ref", None)
        if owner_ref is not None:
            if "organization_ref" in source and source["organization_ref"] != owner_ref:
                raise ValueError("UNIT_ORGANIZATION_REFERENCE_CONFLICT")
            source["organization_ref"] = owner_ref
        row = {"unit_ref": None, "organization_ref": org, "unit_kind": "UNKNOWN", "label_ref": None,
               "claim_state": "DECLARED", "state": "DECLARED_ACTIVE", "valid_from_utc": None, "valid_until_utc": None,
               "function_refs": [], "actor_refs": [], "resource_refs": [], "provenance_refs": [], "evidence_refs": []}
        row.update(source)
        row["valid_from_utc"] = _canonical_time_or_original(row["valid_from_utc"])
        row["valid_until_utc"] = _canonical_time_or_original(row["valid_until_utc"])
        _check_ref(row["unit_ref"], "UNIT_REFERENCE_INVALID")
        _check_optional_ref(row["organization_ref"], "UNIT_ORGANIZATION_REFERENCE_INVALID")
        if row["claim_state"] not in {"DECLARED", "OBSERVED_CLAIM", "TESTED_CLAIM", "PROVEN_CLAIM"}:
            raise ValueError("UNIT_CLAIM_STATE_INVALID")
        if row["unit_kind"] not in UNIT_KINDS:
            raise ValueError("UNIT_KIND_INVALID")
        if row["state"] not in {"DECLARED_ACTIVE", "CLOSED_DECLARED", "UNKNOWN"}:
            raise ValueError("UNIT_STATE_INVALID")
        for field in ("function_refs", "actor_refs", "resource_refs", "provenance_refs", "evidence_refs"):
            row[field] = _ref_list(row[field], f"UNIT_{field.upper()}_INVALID")
        _check_optional_ref(row["label_ref"], "UNIT_LABEL_REFERENCE_INVALID")
        rows.append(row)
    return _unique_sorted(rows, "unit_ref", "UNIT_REFERENCE_DUPLICATE")


def _normalize_relations(values: Iterable[dict[str, Any]], org: str) -> list[dict[str, Any]]:
    rows = []
    for item in values:
        if type(item) is not dict or set(item) - _REL_FIELDS:
            raise ValueError("RELATION_SCHEMA_INVALID")
        row = {"relation_ref": None, "organization_ref": org, "relation_kind": None,
               "from_ref": None, "to_ref": None, "claim_state": "DECLARED",
               "valid_from_utc": None, "valid_until_utc": None,
               "provenance_refs": [], "evidence_refs": []}
        row.update(copy.deepcopy(item))
        row["valid_from_utc"] = _canonical_time_or_original(row["valid_from_utc"])
        row["valid_until_utc"] = _canonical_time_or_original(row["valid_until_utc"])
        _check_ref(row["relation_ref"], "RELATION_REFERENCE_INVALID")
        _check_ref(row["from_ref"], "RELATION_FROM_REFERENCE_INVALID")
        _check_ref(row["to_ref"], "RELATION_TO_REFERENCE_INVALID")
        _check_optional_ref(row["organization_ref"], "RELATION_ORGANIZATION_REFERENCE_INVALID")
        if row["relation_kind"] not in RELATION_KINDS:
            # Preserve unknown tokens as NOT_REPRESENTED diagnostics, while requiring a safe token.
            _check_ref(row["relation_kind"], "RELATION_KIND_INVALID")
        for field in ("provenance_refs", "evidence_refs"):
            row[field] = _ref_list(row[field], f"RELATION_{field.upper()}_INVALID")
        rows.append(row)
    return _unique_sorted(rows, "relation_ref", "RELATION_REFERENCE_DUPLICATE")


def _normalize_transitions(values: Iterable[dict[str, Any]], org: str, snapshot_hash: str, b02_hash: Any) -> list[dict[str, Any]]:
    rows = []
    for item in values:
        if type(item) is not dict or set(item) - _EVENT_FIELDS:
            raise ValueError("TRANSITION_SCHEMA_INVALID")
        row = {"transition_ref": None, "organization_ref": org, "transition_kind": None,
        "source_assignment_ref": None, "target_assignment_ref": None, "target_unit_ref": None,
               "proposed_assignment": None, "proposed_unit": None,
               "initial_state": "DECLARED", "proposed_state": "DECLARED",
               "reference_time_utc": None, "effective_at_utc": None,
               "reason_ref": None, "scope_refs": [], "provenance_refs": [],
               "evidence_refs": [], "dependency_refs": [],
               "expected_c1_snapshot_hash": None, "expected_build02_extension_hash": None,
               "claim_state": "DECLARED"}
        row.update(copy.deepcopy(item))
        row["reference_time_utc"] = _canonical_time_or_original(row["reference_time_utc"])
        row["effective_at_utc"] = _canonical_time_or_original(row["effective_at_utc"])
        if row["expected_c1_snapshot_hash"] is None:
            row["expected_c1_snapshot_hash"] = snapshot_hash
        if row["expected_build02_extension_hash"] is None:
            row["expected_build02_extension_hash"] = b02_hash
        _check_ref(row["transition_ref"], "TRANSITION_REFERENCE_INVALID")
        _check_ref(row["transition_kind"], "TRANSITION_KIND_INVALID")
        for field in ("source_assignment_ref", "target_assignment_ref", "target_unit_ref", "reason_ref"):
            _check_optional_ref(row[field], f"TRANSITION_{field.upper()}_INVALID")
        for field in ("scope_refs", "provenance_refs", "evidence_refs", "dependency_refs"):
            row[field] = _ref_list(row[field], f"TRANSITION_{field.upper()}_INVALID")
        for field in ("expected_c1_snapshot_hash", "expected_build02_extension_hash"):
            if row[field] is not None and (not isinstance(row[field], str) or not _HASH.fullmatch(row[field])):
                raise ValueError(f"TRANSITION_{field.upper()}_INVALID")
        if row["proposed_assignment"] is not None and type(row["proposed_assignment"]) is not dict:
            raise ValueError("PROPOSED_ASSIGNMENT_SCHEMA_INVALID")
        if type(row["proposed_assignment"]) is dict:
            for time_field in ("valid_from_utc", "expires_utc"):
                if time_field in row["proposed_assignment"]:
                    row["proposed_assignment"][time_field] = _canonical_time_or_original(row["proposed_assignment"][time_field])
        if row["proposed_unit"] is not None and type(row["proposed_unit"]) is not dict:
            raise ValueError("PROPOSED_UNIT_SCHEMA_INVALID")
        if type(row["proposed_unit"]) is dict:
            row["proposed_unit"] = _normalize_units([row["proposed_unit"]], org)[0]
        rows.append(row)
    return _unique_sorted(rows, "transition_ref", "TRANSITION_REFERENCE_DUPLICATE")


def _verify_lifecycle_extension(ext: Any) -> list[str]:
    if type(ext) is not dict or set(ext) != {"schema", "organization_id", "company_model_snapshot_hash", "actor_assignment_extension_hash", "units", "relations", "transitions", "extension_hash"}:
        return ["LIFECYCLE_EXTENSION_SCHEMA_INVALID"]
    if ext.get("schema") != SCHEMA:
        return ["LIFECYCLE_EXTENSION_VERSION_INVALID"]
    if not isinstance(ext.get("extension_hash"), str) or canonical_hash({k: v for k, v in ext.items() if k != "extension_hash"}) != ext["extension_hash"]:
        return ["LIFECYCLE_EXTENSION_HASH_INVALID"]
    for name in ("units", "relations", "transitions"):
        if type(ext.get(name)) is not list:
            return ["LIFECYCLE_EXTENSION_COLLECTION_INVALID"]
    unit_keys = _UNIT_FIELDS - {"owner_organization_ref"}
    for collection, keys, id_key in (("units", unit_keys, "unit_ref"),
                                     ("relations", _REL_FIELDS, "relation_ref"),
                                     ("transitions", _EVENT_FIELDS, "transition_ref")):
        rows = ext[collection]
        if any(type(row) is not dict or set(row) != keys for row in rows):
            return [f"LIFECYCLE_{collection.upper()}_RECORD_SCHEMA_INVALID"]
        refs = [row.get(id_key) for row in rows]
        if any(not isinstance(ref, str) or not _REF.fullmatch(ref) for ref in refs) or len(refs) != len(set(refs)):
            return [f"LIFECYCLE_{collection.upper()}_REFERENCE_INVALID"]
        for row in rows:
            if collection == "units":
                if row.get("unit_kind") not in UNIT_KINDS or row.get("state") not in {"DECLARED_ACTIVE", "CLOSED_DECLARED", "UNKNOWN"}:
                    return ["LIFECYCLE_UNIT_ENUM_INVALID"]
                if any(type(row.get(field)) is not list for field in ("function_refs", "actor_refs", "resource_refs", "provenance_refs", "evidence_refs")):
                    return ["LIFECYCLE_UNIT_REFERENCE_LIST_INVALID"]
            elif collection == "relations":
                if not all(isinstance(row.get(field), str) for field in ("relation_kind", "organization_ref", "from_ref", "to_ref")):
                    return ["LIFECYCLE_RELATION_ENDPOINT_INVALID"]
            elif collection == "transitions":
                if not isinstance(row.get("transition_kind"), str) or not isinstance(row.get("organization_ref"), str):
                    return ["LIFECYCLE_TRANSITION_KIND_INVALID"]
                if any(type(row.get(field)) is not list for field in ("scope_refs", "provenance_refs", "evidence_refs", "dependency_refs")):
                    return ["LIFECYCLE_TRANSITION_REFERENCE_LIST_INVALID"]
    return []


def _interval_status(start_s: Any, end_s: Any, at: dt.datetime) -> str:
    start, e1 = _parse_time(start_s) if start_s is not None else (None, "MISSING_START")
    end, e2 = _parse_time(end_s) if end_s is not None else (None, None)
    if e1 and e1 != "MISSING_START" or e2 or (start is not None and end is not None and end <= start):
        return "INVALID_INTERVAL"
    if start is None:
        return "UNKNOWN"
    if start > at:
        return "FUTURE"
    if end is not None and at >= end:
        return "EXPIRED"
    return "IN_EFFECT_AS_DECLARED"


def _parse_time(value: Any) -> tuple[dt.datetime | None, str | None]:
    if not isinstance(value, str):
        return None, "TIME_REQUIRED"
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            return None, "TIMEZONE_REQUIRED"
        return parsed.astimezone(dt.timezone.utc), None
    except (TypeError, ValueError):
        return None, "TIME_INVALID"


def _format_time(value: dt.datetime | None) -> str | None:
    return value.isoformat().replace("+00:00", "Z") if value else None


def _canonical_time_or_original(value: Any) -> Any:
    if value is None:
        return None
    parsed, error = _parse_time(value)
    return _format_time(parsed) if error is None else value


def _records_by_ref(values: Any, collection: str) -> dict[str, dict[str, Any]]:
    key = {"units": "unit_ref", "relations": "relation_ref", "actors": "actor_ref", "assignments": "assignment_ref", "responsibilities": "responsibility_ref", "resources": "resource_ref"}[collection]
    if type(values) is not list:
        return {}
    return {r[key]: r for r in values if type(r) is dict and isinstance(r.get(key), str)}


def _in_effect(assignments: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [a for a in assignments if a.get("lifecycle_state") == "DECLARED_ACTIVE" and a.get("temporal_status", "IN_EFFECT_AS_DECLARED") == "IN_EFFECT_AS_DECLARED"]


def _transition_cause_map(events: list[dict[str, Any]], applied: set[str]) -> dict[str, list[str]]:
    result: dict[str, set[str]] = {}
    for event in events:
        transition_ref = event.get("transition_ref")
        if transition_ref not in applied:
            continue
        refs = {event.get("source_assignment_ref"), event.get("target_assignment_ref"),
                event.get("target_unit_ref"), (event.get("proposed_assignment") or {}).get("assignment_ref"),
                (event.get("proposed_unit") or {}).get("unit_ref")}
        for ref in refs:
            if isinstance(ref, str):
                result.setdefault(ref, set()).add(transition_ref)
    return {ref: sorted(values) for ref, values in result.items()}


def _same_target_same_instant_conflicts(events: list[dict[str, Any]]) -> set[str]:
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for e in events:
        target = (e.get("target_unit_ref") or (e.get("proposed_unit") or {}).get("unit_ref")
                  or e.get("source_assignment_ref") or e.get("target_assignment_ref")
                  or (e.get("proposed_assignment") or {}).get("assignment_ref"))
        grouped.setdefault((str(target), e.get("effective_at_utc", "")), []).append(e)
    return {e["transition_ref"] for rows in grouped.values() if len(rows) > 1 for e in rows}


def _cycles(edges: list[tuple[str, str, str]]) -> list[tuple[str, str, str]]:
    adjacency: dict[str, list[str]] = {}
    for a, b, _ in edges:
        adjacency.setdefault(a, []).append(b)
    result = []
    for a, b, ref in edges:
        if a == b or _reachable(b, a, adjacency, set()):
            result.append((a, b, ref))
    return sorted(result)


def _reachable(start: str, goal: str, graph: dict[str, list[str]], seen: set[str]) -> bool:
    if start == goal:
        return True
    if start in seen:
        return False
    seen.add(start)
    return any(_reachable(n, goal, graph, seen) for n in graph.get(start, []))


def _impact(kind: str, code: str, obj: str | None, path: list[str], detail: str) -> dict[str, Any]:
    return {"impact_type": kind, "code": code, "object_ref": obj,
            "justification_path": path, "detail": detail}


def _diag(category: str, code: str, obj: str | None, detail: str) -> dict[str, Any]:
    return {"category": category, "code": code, "object_ref": obj, "detail": detail}


def _sort_diagnostics(values: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(values, key=lambda d: (d["category"], d["code"], d.get("object_ref") or "", d["detail"]))


def _unique_sorted(rows: list[dict[str, Any]], key: str, duplicate_error: str) -> list[dict[str, Any]]:
    refs = [row[key] for row in rows]
    if len(refs) != len(set(refs)):
        raise ValueError(duplicate_error)
    return sorted(rows, key=lambda x: (str(x.get(key) or ""), canonical_hash(x)))


def _check_ref(value: Any, message: str) -> None:
    if not isinstance(value, str) or not _REF.fullmatch(value):
        raise ValueError(message)


def _check_optional_ref(value: Any, message: str) -> None:
    if value is not None:
        _check_ref(value, message)


def _ref_list(values: Any, message: str) -> list[str]:
    if type(values) is not list or any(not isinstance(x, str) or not _REF.fullmatch(x) for x in values) or len(values) != len(set(values)):
        raise ValueError(message)
    return sorted(values)


def _ensure_json(value: Any) -> None:
    try:
        json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ValueError("BUILD03_DATA_NOT_JSON_SERIALIZABLE") from exc
