"""Read-only additive actor, assignment, responsibility and relation profiles.

BUILD02 adds product representation beside Company Model C1. It is not an
identity registry or authority registry. References and statuses remain
declarations unless an external native contract independently verifies them.
"""
from __future__ import annotations

import copy
import datetime as dt
import json
import re
from typing import Any, Iterable

from obsidia_product_organization_completeness_v1 import (
    build_organization_completeness_profile,
)
from periphery.company_model_compat_v0 import canonical_hash
from periphery.company_model_v0 import verify_company_model_snapshot_v0

SCHEMA = "OBSIDIA_P1_ORGANIZATION_ACTOR_ASSIGNMENT_EXTENSION_V1"
PROFILE_SCHEMA = "P1_PRODUCT_ORGANIZATION_ACTOR_ASSIGNMENT_PROFILE_V1"
ACTOR_KINDS = frozenset({
    "NATURAL_PERSON", "LEGAL_PERSON", "AI_AGENT", "SERVICE_ACCOUNT",
    "TECHNICAL_SERVICE", "SOFTWARE", "EXTERNAL_ACTOR", "UNKNOWN",
})
ORGANIZATION_RELATIONSHIPS = frozenset({
    "EMPLOYMENT", "EXECUTIVE", "ADMINISTRATOR", "PROVIDER_CONTRACT",
    "MEMBERSHIP", "EXTERNAL", "ORGANIZATIONAL_ROLE", "UNKNOWN",
})
RESPONSIBILITY_KINDS = frozenset({
    "ORGANIZATIONAL", "OPERATIONAL", "TECHNICAL", "SUPERVISION",
    "VALIDATION", "UNKNOWN",
})
UNIT_KINDS = frozenset({"ENTITY", "DEPARTMENT", "SERVICE", "TEAM", "GROUP", "UNKNOWN"})
RESOURCE_KINDS = frozenset({
    "SOFTWARE", "APPLICATION", "AI_AGENT", "API", "SERVICE", "DATA_RESOURCE", "TOOL", "PROCESS", "OTHER", "UNKNOWN",
})
LIFECYCLE_STATES = frozenset({
    "DECLARED_ACTIVE", "SUSPENDED_DECLARED", "REVOKED_DECLARED", "UNKNOWN",
})
CLAIM_STATES = frozenset({"DECLARED", "OBSERVED_CLAIM", "TESTED_CLAIM", "PROVEN_CLAIM"})
RELATION_KINDS = frozenset({
    "ORGANIZATION_CONTAINS_UNIT", "ACTOR_BELONGS_TO_ORGANIZATION",
    "ACTOR_ASSIGNED_TO_UNIT", "ACTOR_HAS_ROLE", "ACTOR_PERFORMS_FUNCTION",
    "ACTOR_HAS_RESPONSIBILITY", "ACTOR_RESPONSIBLE_FOR_RESOURCE",
    "ACTOR_ASSIGNED_TO_MISSION", "ACTOR_REPORTS_TO_ACTOR",
    "ACTOR_SUPERVISES_ACTOR", "ACTOR_COORDINATES_WITH_ACTOR",
    "UNIT_PARENT_OF_UNIT", "UNIT_COORDINATES_WITH_UNIT",
})
_REF = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:/-]{0,200}$")
_HASH = re.compile(r"^[a-f0-9]{64}$")
_TOP_FIELDS = {
    "schema", "organization_id", "company_model_snapshot_hash", "actors",
    "units", "responsibilities", "resources", "assignments", "relations",
    "expected_functions", "extension_hash",
}
_RECORD_FIELDS = {
    "actors": {
        "actor_ref", "actor_kind", "identity_ref", "identity_status",
        "organization_relationships", "claim_state", "provenance_refs", "evidence_refs",
    },
    "units": {
        "unit_ref", "unit_kind", "label_ref", "owner_organization_ref",
        "claim_state", "provenance_refs", "evidence_refs",
    },
    "responsibilities": {
        "responsibility_ref", "responsibility_kind", "description_ref", "scope_refs",
        "claim_state", "provenance_refs", "evidence_refs",
    },
    "resources": {
        "resource_ref", "resource_kind", "owner_organization_ref", "source_ref",
        "claim_state", "provenance_refs", "evidence_refs",
    },
    "assignments": {
        "assignment_ref", "organization_ref", "actor_ref", "function_ref",
        "role_record_id", "unit_ref", "responsibility_refs", "resource_refs",
        "mission_ref", "contract_ref", "organization_relationship_kind", "scope_refs",
        "mandate_ref", "declaration_sha256",
        "claim_state", "lifecycle_state", "valid_from_utc", "expires_utc",
        "validity_kind", "temporal_basis_refs", "provenance_refs", "evidence_refs",
    },
    "relations": {
        "relation_ref", "organization_ref", "relation_kind", "from_ref", "to_ref",
        "claim_state", "provenance_refs", "evidence_refs",
    },
    "expected_functions": {"function_ref", "coverage_expected", "provenance_refs"},
}
_PRIMARY = {
    "actors": "actor_ref", "units": "unit_ref", "responsibilities": "responsibility_ref",
    "resources": "resource_ref", "assignments": "assignment_ref",
    "relations": "relation_ref", "expected_functions": "function_ref",
}
_DEFAULTS: dict[str, dict[str, Any]] = {
    "actors": {"identity_ref": None, "identity_status": "UNKNOWN", "organization_relationships": [],
                "claim_state": "DECLARED", "provenance_refs": [], "evidence_refs": []},
    "units": {"unit_kind": "UNKNOWN", "label_ref": None, "owner_organization_ref": None,
              "claim_state": "DECLARED", "provenance_refs": [], "evidence_refs": []},
    "responsibilities": {"responsibility_kind": "UNKNOWN", "description_ref": None, "scope_refs": [],
                          "claim_state": "DECLARED", "provenance_refs": [], "evidence_refs": []},
    "resources": {"resource_kind": "UNKNOWN", "owner_organization_ref": None, "source_ref": None,
                   "claim_state": "DECLARED", "provenance_refs": [], "evidence_refs": []},
    "assignments": {"organization_ref": None, "actor_ref": None, "function_ref": None,
                    "role_record_id": None, "unit_ref": None, "responsibility_refs": [],
                    "resource_refs": [], "mission_ref": None, "contract_ref": None,
                    "organization_relationship_kind": None, "scope_refs": [], "mandate_ref": None,
                    "declaration_sha256": None, "claim_state": "DECLARED",
                    "lifecycle_state": "UNKNOWN", "valid_from_utc": None, "expires_utc": None,
                    "validity_kind": None, "temporal_basis_refs": [], "provenance_refs": [],
                    "evidence_refs": []},
    "relations": {"organization_ref": None, "claim_state": "DECLARED",
                  "provenance_refs": [], "evidence_refs": []},
    "expected_functions": {"coverage_expected": True, "provenance_refs": []},
}


def build_organization_actor_assignment_extension(
    *, company_model_snapshot: dict[str, Any], actors: Iterable[dict[str, Any]] = (),
    units: Iterable[dict[str, Any]] = (), responsibilities: Iterable[dict[str, Any]] = (),
    resources: Iterable[dict[str, Any]] = (), assignments: Iterable[dict[str, Any]] = (),
    relations: Iterable[dict[str, Any]] = (),
    expected_functions: Iterable[dict[str, Any]] = (),
) -> dict[str, Any]:
    """Create a deterministic, additive declaration extension bound to C1."""
    valid, reason = verify_company_model_snapshot_v0(company_model_snapshot)
    if not valid:
        raise ValueError(f"C1_SNAPSHOT_INVALID:{reason}")
    payload: dict[str, Any] = {
        "schema": SCHEMA,
        "organization_id": company_model_snapshot["organization_id"],
        "company_model_snapshot_hash": company_model_snapshot["snapshot_hash"],
    }
    for collection in _RECORD_FIELDS:
        payload[collection] = _normalize_records(collection, locals()[collection])
    _ensure_json(payload)
    return {**payload, "extension_hash": canonical_hash(payload)}


def build_organization_actor_assignment_profile(
    *, company_model_snapshot: dict[str, Any], actor_assignment_extension: Any,
    reference_time_utc: str,
) -> dict[str, Any]:
    """Compose C1 BUILD01 and BUILD02 diagnostics at an explicit reference time."""
    c1_profile = build_organization_completeness_profile(company_model_snapshot)
    reference_time, time_error = _parse_time(reference_time_utc)
    extension_errors = _verify_extension(actor_assignment_extension)
    diagnostics: list[dict[str, Any]] = []
    if time_error:
        diagnostics.append(_diagnostic("ERROR", "REFERENCE_TIME_INVALID", None, time_error))
    if extension_errors:
        diagnostics.extend(_diagnostic("ERROR", code, None, code) for code in extension_errors)
    c1_valid, c1_reason = verify_company_model_snapshot_v0(company_model_snapshot)
    if not c1_valid:
        diagnostics.append(_diagnostic("ERROR", "C1_SNAPSHOT_INVALID", None, c1_reason or "C1_SNAPSHOT_INVALID"))
    elif not extension_errors:
        if actor_assignment_extension["company_model_snapshot_hash"] != company_model_snapshot["snapshot_hash"]:
            diagnostics.append(_diagnostic("ERROR", "C1_SNAPSHOT_REFERENCE_MISMATCH", None,
                                            "Extension is bound to another C1 snapshot."))
        if actor_assignment_extension["organization_id"] != company_model_snapshot["organization_id"]:
            diagnostics.append(_diagnostic("ERROR", "ORGANIZATION_REFERENCE_MISMATCH", None,
                                            "Extension organization differs from C1."))

    bound = (c1_valid and not extension_errors and not time_error
             and actor_assignment_extension["company_model_snapshot_hash"] == company_model_snapshot["snapshot_hash"]
             and actor_assignment_extension["organization_id"] == company_model_snapshot["organization_id"])
    if bound:
        diagnostics.extend(_diagnose_records(company_model_snapshot, actor_assignment_extension, reference_time))
        actors = copy.deepcopy(actor_assignment_extension["actors"])
        assignments = _with_temporal_status(actor_assignment_extension["assignments"], reference_time)
        units = copy.deepcopy(actor_assignment_extension["units"])
        responsibilities = copy.deepcopy(actor_assignment_extension["responsibilities"])
        resources = copy.deepcopy(actor_assignment_extension["resources"])
        relations = copy.deepcopy(actor_assignment_extension["relations"])
        expected_functions = copy.deepcopy(actor_assignment_extension["expected_functions"])
        ext_hash = actor_assignment_extension["extension_hash"]
    else:
        actors, assignments, units, responsibilities, resources, relations, expected_functions = [], [], [], [], [], [], []
        ext_hash = None

    diagnostics.sort(key=lambda d: (d["category"], d["code"], d["object_ref"] or "", d["detail"]))
    categories = {key: sum(item["category"] == key for item in diagnostics)
                  for key in ("ERROR", "WARNING", "UNKNOWN", "NOT_APPLICABLE",
                              "NOT_REPRESENTED", "EXTERNAL_PROOF_REQUIRED")}
    status = "INVALID" if categories["ERROR"] else ("DIAGNOSTIC_READY" if bound else "HOLD")
    functions = _function_inventory(assignments, expected_functions)
    result: dict[str, Any] = {
        "schema": PROFILE_SCHEMA,
        "status": status,
        "organization_reference": (company_model_snapshot.get("organization_id")
                                    if c1_valid else None),
        "company_model_snapshot_reference": (company_model_snapshot.get("snapshot_hash")
                                             if c1_valid else None),
        "actor_assignment_extension_reference": ext_hash,
        "reference_time_utc": reference_time.isoformat().replace("+00:00", "Z") if reference_time else None,
        "build01_organization_profile": c1_profile,
        "actors": actors,
        "units": units,
        "assignments": assignments,
        "functions": functions,
        "responsibilities": responsibilities,
        "resources": resources,
        "typed_relations": relations,
        "diagnostics": diagnostics,
        "diagnostic_counts": categories,
        "missing_information": [d for d in diagnostics if d["category"] in {"WARNING", "UNKNOWN"}],
        "incoherences": [d for d in diagnostics if d["category"] == "ERROR"],
        "not_represented_by_c1": [
            "ACTOR_IDENTITIES_AND_ORGANIZATION_ASSIGNMENTS",
            "ORGANIZATIONAL_UNITS_AND_TYPED_ACTOR_RELATIONS",
            "DECLARED_RESPONSIBILITY_DETAILS_AND_RESOURCE_ASSIGNMENTS",
        ],
        "external_proofs_required": [
            "ACTOR_IDENTITY_AUTHENTICATION",
            "ORGANIZATION_MEMBERSHIP_OR_EMPLOYMENT_AUTHENTICATION",
            "ASSIGNMENT_AND_RESPONSIBILITY_AUTHENTICITY",
            "RESOURCE_OWNERSHIP_OR_CONTROL_WHERE_RELEVANT",
            "MANDATE_PARENT_AUTHENTICITY_AND_AUTHORITY_WHERE_CANDIDACY_IS_REQUESTED",
        ],
        "limitations": [
            "BUILD02_EXTENSION_IS_ADDITIVE_AND_DOES_NOT_CHANGE_C1",
            "REFERENCES_AND_CLAIM_STATES_ARE_NOT_AUTHENTICATED_BY_BUILD02",
            "EMPLOYEE_EXECUTIVE_AND_ADMINISTRATOR_ARE_DECLARED_RELATIONSHIPS_NOT_ACTOR_NATURES",
            "ROLE_DOES_NOT_GRANT_PERMISSION_AND_ASSIGNMENT_DOES_NOT_CREATE_MANDATE",
            "TEMPORAL_DIAGNOSTIC_IS_DECLARED_STATE_AT_EXPLICIT_REFERENCE_TIME_ONLY",
        ],
        **_non_authorizing_guarantees(),
    }
    result["profile_hash"] = canonical_hash(result)
    return result


def prepare_assignment_mandate_candidate(
    *, company_model_snapshot: dict[str, Any], actor_assignment_extension: dict[str, Any],
    assignment_ref: str, reference_time_utc: str, request: Any,
) -> dict[str, Any]:
    """Route an explicit assignment request to the native candidate preparer.

    This function never creates or supplies a parent mandate. The caller must
    pass it in `request`; the existing native preparer controls acceptance.
    """
    profile = build_organization_actor_assignment_profile(
        company_model_snapshot=company_model_snapshot,
        actor_assignment_extension=actor_assignment_extension,
        reference_time_utc=reference_time_utc,
    )
    if profile["status"] not in {"DIAGNOSTIC_READY", "INVALID"}:
        return _candidate_hold("ORGANIZATION_PROFILE_NOT_BOUND", profile=profile)
    if profile["status"] == "INVALID":
        return _candidate_hold("ORGANIZATION_PROFILE_HAS_ERRORS", profile=profile)
    assignment = next((item for item in profile["assignments"]
                       if item["assignment_ref"] == assignment_ref), None)
    if assignment is None:
        return _candidate_hold("ASSIGNMENT_NOT_FOUND", profile=profile)
    if assignment["organization_ref"] != company_model_snapshot["organization_id"]:
        return _candidate_hold("ASSIGNMENT_ORGANIZATION_MISMATCH", profile=profile)
    if assignment["actor_ref"] is None:
        return _candidate_hold("ASSIGNMENT_ACTOR_UNKNOWN", profile=profile)
    actor = next((item for item in profile["actors"] if item["actor_ref"] == assignment["actor_ref"]), None)
    if actor is None:
        return _candidate_hold("ASSIGNMENT_ACTOR_NOT_DECLARED", profile=profile)
    if actor["actor_kind"] != "NATURAL_PERSON":
        return _candidate_hold("NATIVE_MANDATE_REQUIRES_INDIVIDUAL_PRINCIPAL", profile=profile)
    if assignment["temporal_status"] != "IN_EFFECT_AS_DECLARED":
        return _candidate_hold("ASSIGNMENT_NOT_IN_EFFECT_AS_DECLARED", profile=profile,
                               assignment_temporal_status=assignment["temporal_status"])
    if not isinstance(assignment["role_record_id"], str):
        return _candidate_hold("C1_TEAM_ROLE_REFERENCE_REQUIRED", profile=profile)
    role_ids = {node["record_id"] for node in company_model_snapshot["nodes"]
                if node["kind"] == "TEAM_ROLE"}
    role_edges = [edge for edge in company_model_snapshot["relations"]
                  if edge["from_record_id"] == company_model_snapshot["organization_id"]
                  and edge["to_record_id"] == assignment["role_record_id"]
                  and edge["relation_kind"] == "HAS_ROLE"]
    if assignment["role_record_id"] not in role_ids:
        return _candidate_hold("COMPANY_ROLE_NOT_UNIQUE_IN_MODEL", profile=profile)
    if len(role_edges) != 1:
        return _candidate_hold("COMPANY_ROLE_ORGANIZATION_EDGE_MISSING_OR_AMBIGUOUS", profile=profile)
    if not isinstance(assignment["function_ref"], str):
        return _candidate_hold("ASSIGNMENT_FUNCTION_REQUIRED", profile=profile)
    relationship_kind = assignment.get("organization_relationship_kind")
    if relationship_kind not in ORGANIZATION_RELATIONSHIPS or relationship_kind == "UNKNOWN":
        return _candidate_hold("ASSIGNMENT_ORGANIZATION_RELATIONSHIP_UNKNOWN", profile=profile)
    if relationship_kind not in actor.get("organization_relationships", []):
        return _candidate_hold("ACTOR_ASSIGNMENT_RELATIONSHIP_MISMATCH", profile=profile)
    if type(request) is not dict:
        return _candidate_hold("NATIVE_MANDATE_REQUEST_REQUIRED", profile=profile)
    required = {"mandate_id", "function", "jurisdiction", "rights", "duties", "limits",
                "parent_mandate", "declaration_sha256"}
    optional = {"delegable_rights", "delegable_functions", "delegation_conditions",
                "valid_from_utc", "expires_utc", "validity_kind", "temporal_basis_refs",
                "contract_ref", "mission_ref",
                "delegated_relationship_required", "delegated_relationship_kinds"}
    if type(request.get("parent_mandate")) is not dict:
        return _candidate_hold("EXPLICIT_PARENT_MANDATE_REQUIRED", profile=profile)
    if not required.issubset(request) or set(request) - required - optional:
        return _candidate_hold("NATIVE_MANDATE_REQUEST_FIELDS_INVALID", profile=profile)
    if request.get("function") != assignment["function_ref"]:
        return _candidate_hold("NATIVE_MANDATE_FUNCTION_ASSIGNMENT_MISMATCH", profile=profile)
    for relation_field in ("contract_ref", "mission_ref"):
        if relation_field in request and request[relation_field] != assignment.get(relation_field):
            return _candidate_hold(f"NATIVE_MANDATE_{relation_field.upper()}_ASSIGNMENT_MISMATCH", profile=profile)
    if not isinstance(assignment.get("declaration_sha256"), str) or not _HASH.fullmatch(assignment["declaration_sha256"]):
        return _candidate_hold("ASSIGNMENT_DECLARATION_DIGEST_REQUIRED", profile=profile)
    if request["declaration_sha256"] != assignment["declaration_sha256"]:
        return _candidate_hold("DECLARATION_DIGEST_ASSIGNMENT_MISMATCH", profile=profile)
    native_request = {
        **copy.deepcopy(request),
        "company_model_snapshot": company_model_snapshot,
        "organization_ref": company_model_snapshot["organization_id"],
        "role_record_id": assignment["role_record_id"],
        "holder_ref": assignment["actor_ref"],
        "assignment_ref": assignment["assignment_ref"],
        "evidence_refs": copy.deepcopy(assignment["evidence_refs"]),
        "valid_from_utc": request.get("valid_from_utc", assignment["valid_from_utc"]),
        "expires_utc": request.get("expires_utc", assignment["expires_utc"]),
        "validity_kind": request.get("validity_kind", assignment["validity_kind"]),
        "temporal_basis_refs": copy.deepcopy(request.get("temporal_basis_refs",
                                                           assignment["temporal_basis_refs"])),
        "relationship_kind": relationship_kind,
        "contract_ref": assignment.get("contract_ref"),
        "mission_ref": assignment.get("mission_ref"),
    }
    if not _candidate_window_within_assignment(assignment, native_request):
        return _candidate_hold("CANDIDATE_VALIDITY_EXCEEDS_OR_UNKNOWN_ASSIGNMENT_WINDOW", profile=profile)
    try:
        from scripts.obsidia_constitutional_jurisdiction_v1 import prepare_company_role_mandate_candidate
        native_result = prepare_company_role_mandate_candidate(**native_request)
    except (ImportError, TypeError, ValueError) as exc:
        native_result = {"status": "HOLD", "reason": "NATIVE_PREPARER_REFUSED",
                         "detail": type(exc).__name__}
    success = native_result.get("status") == "COMPANY_ROLE_MANDATE_CANDIDATE_PREPARED"
    return {
        "schema": "P1_PRODUCT_ASSIGNMENT_NATIVE_MANDATE_BINDING_V1",
        "status": "CANDIDATE_PREPARED" if success else "HOLD",
        "native_preparer": "prepare_company_role_mandate_candidate",
        "native_result": native_result,
        "assignment_reference": assignment_ref,
        "company_model_snapshot_reference": company_model_snapshot["snapshot_hash"],
        "candidate_only": success,
        "parent_mandate_created_by_build02": False,
        "c655_registered": False,
        "c675_anchored": False,
        "c875_consumed": False,
        "identity_authenticated": False,
        "organizational_assignment_authenticated": False,
        **_non_authorizing_guarantees(),
    }


def list_declared_actors(profile: dict[str, Any], *, organization_ref: str | None = None) -> list[dict[str, Any]]:
    if organization_ref is not None and organization_ref != profile.get("organization_reference"):
        return []
    return copy.deepcopy(profile.get("actors", []))


def functions_for_actor(profile: dict[str, Any], actor_ref: str) -> list[str]:
    refs = {a["function_ref"] for a in profile.get("assignments", [])
            if a.get("actor_ref") == actor_ref and isinstance(a.get("function_ref"), str)}
    refs.update(r["to_ref"] for r in profile.get("typed_relations", [])
                if r.get("relation_kind") == "ACTOR_PERFORMS_FUNCTION"
                and r.get("from_ref") == actor_ref and isinstance(r.get("to_ref"), str))
    return sorted(refs)


def actors_for_function(profile: dict[str, Any], function_ref: str) -> list[str]:
    refs = {a["actor_ref"] for a in profile.get("assignments", [])
            if a.get("function_ref") == function_ref and isinstance(a.get("actor_ref"), str)}
    refs.update(r["from_ref"] for r in profile.get("typed_relations", [])
                if r.get("relation_kind") == "ACTOR_PERFORMS_FUNCTION"
                and r.get("to_ref") == function_ref and isinstance(r.get("from_ref"), str))
    return sorted(refs)


def declared_responsibilities(profile: dict[str, Any], *, actor_ref: str | None = None) -> list[dict[str, Any]]:
    if actor_ref is None:
        return copy.deepcopy(profile.get("responsibilities", []))
    refs = {ref for assignment in profile.get("assignments", [])
            if assignment.get("actor_ref") == actor_ref
            for ref in assignment.get("responsibility_refs", [])}
    refs.update(r["to_ref"] for r in profile.get("typed_relations", [])
                if r.get("relation_kind") == "ACTOR_HAS_RESPONSIBILITY"
                and r.get("from_ref") == actor_ref)
    return copy.deepcopy([item for item in profile.get("responsibilities", [])
                          if item.get("responsibility_ref") in refs])


def resources_for_actor(profile: dict[str, Any], actor_ref: str) -> list[str]:
    refs = {ref for assignment in profile.get("assignments", [])
            if assignment.get("actor_ref") == actor_ref
            for ref in assignment.get("resource_refs", [])}
    refs.update(r["to_ref"] for r in profile.get("typed_relations", [])
                if r.get("relation_kind") == "ACTOR_RESPONSIBLE_FOR_RESOURCE"
                and r.get("from_ref") == actor_ref)
    return sorted(refs)


def assignments_at(profile: dict[str, Any], reference_time_utc: str) -> list[dict[str, Any]]:
    reference_time, error = _parse_time(reference_time_utc)
    if error or reference_time is None:
        return []
    rows = _with_temporal_status(profile.get("assignments", []), reference_time)
    return [row for row in rows if row["temporal_status"] == "IN_EFFECT_AS_DECLARED"]


def incomplete_assignments(profile: dict[str, Any]) -> list[dict[str, Any]]:
    assignment_refs = {d.get("object_ref") for d in profile.get("diagnostics", [])
                       if d.get("category") in {"ERROR", "WARNING", "UNKNOWN"}
                       and d.get("object_ref")}
    return copy.deepcopy([item for item in profile.get("assignments", [])
                          if item.get("assignment_ref") in assignment_refs])


def _normalize_records(collection: str, values: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    if isinstance(values, (str, bytes, dict)):
        raise ValueError(f"{collection.upper()}_SEQUENCE_REQUIRED")
    try:
        rows = list(values)
    except TypeError as exc:
        raise ValueError(f"{collection.upper()}_SEQUENCE_REQUIRED") from exc
    limit = 3000 if collection in {"assignments", "relations"} else 1000
    if len(rows) > limit:
        raise ValueError(f"{collection.upper()}_BOUNDS_EXCEEDED")
    normalized = []
    allowed = _RECORD_FIELDS[collection]
    for row in rows:
        if type(row) is not dict or set(row) - allowed:
            raise ValueError(f"{collection.upper()}_RECORD_FIELDS_INVALID")
        item = copy.deepcopy(_DEFAULTS[collection])
        item.update(copy.deepcopy(row))
        if _PRIMARY[collection] not in item:
            raise ValueError(f"{collection.upper()}_REFERENCE_REQUIRED")
        normalized.append(item)
    return sorted(normalized, key=lambda item: (str(item.get(_PRIMARY[collection]) or ""), canonical_hash(item)))


def _verify_extension(extension: Any) -> list[str]:
    try:
        if type(extension) is not dict:
            return ["ACTOR_ASSIGNMENT_EXTENSION_INVALID"]
        if set(extension) != _TOP_FIELDS or extension.get("schema") != SCHEMA:
            return ["ACTOR_ASSIGNMENT_EXTENSION_FIELDS_OR_SCHEMA_INVALID"]
        payload = {key: value for key, value in extension.items() if key != "extension_hash"}
        _ensure_json(payload)
        if not isinstance(extension.get("extension_hash"), str) or canonical_hash(payload) != extension["extension_hash"]:
            return ["ACTOR_ASSIGNMENT_EXTENSION_HASH_INVALID"]
        for collection in _RECORD_FIELDS:
            if type(extension.get(collection)) is not list:
                return [f"{collection.upper()}_COLLECTION_INVALID"]
            for record in extension[collection]:
                if type(record) is not dict or set(record) != _RECORD_FIELDS[collection]:
                    return [f"{collection.upper()}_RECORD_FIELDS_INVALID"]
                if any(value is not None and not isinstance(value, str)
                       for key, value in record.items()
                       if key in {_PRIMARY[collection], "actor_ref", "organization_ref", "function_ref",
                                  "role_record_id", "unit_ref", "mission_ref", "contract_ref",
                                  "mandate_ref", "identity_ref", "owner_organization_ref",
                                  "label_ref", "description_ref", "source_ref", "declaration_sha256",
                                  "valid_from_utc", "expires_utc", "validity_kind", "relation_kind",
                                  "from_ref", "to_ref", "organization_relationship_kind"}):
                    return [f"{collection.upper()}_REFERENCE_FIELD_TYPE_INVALID"]
        for field in ("organization_id", "company_model_snapshot_hash"):
            if not isinstance(extension.get(field), str):
                return ["ACTOR_ASSIGNMENT_EXTENSION_BINDING_INVALID"]
        return []
    except (TypeError, ValueError, UnicodeError, RecursionError):
        return ["ACTOR_ASSIGNMENT_EXTENSION_INVALID"]


def _diagnose_records(c1: dict[str, Any], ext: dict[str, Any], reference_time: dt.datetime) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    org = c1["organization_id"]
    nodes = c1["nodes"]
    c1_nodes = {item["record_id"]: item for item in nodes}
    c1_roles = {item["record_id"] for item in nodes if item["kind"] == "TEAM_ROLE"}
    c1_resources = {item["record_id"] for item in nodes
                    if item["kind"] in {"TOOL_INSTANCE", "PROCESS", "DEPENDENCY", "SOURCE", "DOMAIN_BINDING"}}
    maps: dict[str, dict[str, dict[str, Any]]] = {}
    for collection, key in (("actors", "actor_ref"), ("units", "unit_ref"),
                            ("responsibilities", "responsibility_ref"), ("resources", "resource_ref"),
                            ("assignments", "assignment_ref"), ("expected_functions", "function_ref")):
        rows = ext[collection]
        mapping: dict[str, dict[str, Any]] = {}
        for row in rows:
            ref = row.get(key)
            if not _valid_ref(ref):
                out.append(_diagnostic("ERROR", "REFERENCE_INVALID", str(ref) if ref is not None else None,
                                       f"{collection}.{key} must be a valid reference."))
                continue
            if ref in mapping:
                out.append(_diagnostic("ERROR", "IDENTIFIER_DUPLICATE", ref,
                                       f"Duplicate {key} in {collection}."))
            mapping[ref] = row
            if "claim_state" in row and (
                    not isinstance(row.get("claim_state"), str) or row.get("claim_state") not in CLAIM_STATES):
                out.append(_diagnostic("ERROR", "CLAIM_STATE_INVALID", ref, "Unsupported claim state."))
            for field in ("identity_ref", "owner_organization_ref", "label_ref", "description_ref", "source_ref"):
                value = row.get(field)
                if value is not None and not _valid_ref(value):
                    out.append(_diagnostic("ERROR", "REFERENCE_INVALID", ref, f"{field} is malformed."))
            for field in ("provenance_refs", "evidence_refs"):
                if field in row and not _valid_ref_sequence(row[field]):
                    out.append(_diagnostic("ERROR", "REFERENCE_LIST_INVALID", ref, f"{field} is malformed."))
        maps[collection] = mapping

    actors = maps["actors"]
    units = maps["units"]
    responsibilities = maps["responsibilities"]
    resources = maps["resources"]
    assignments = maps["assignments"]
    role_edge_counts: dict[tuple[str, str], int] = {}
    for edge in c1["relations"]:
        if edge["relation_kind"] == "HAS_ROLE":
            key = (edge["from_record_id"], edge["to_record_id"])
            role_edge_counts[key] = role_edge_counts.get(key, 0) + 1

    for actor in ext["actors"]:
        ref = actor.get("actor_ref")
        if not isinstance(actor.get("actor_kind"), str) or actor.get("actor_kind") not in ACTOR_KINDS:
            out.append(_diagnostic("ERROR", "ACTOR_KIND_INVALID", ref, "Actor nature is not in the BUILD02 vocabulary."))
        if not isinstance(actor.get("identity_status"), str) or actor.get("identity_status") not in {"DECLARED", "UNKNOWN"}:
            out.append(_diagnostic("ERROR", "IDENTITY_STATUS_UNSUPPORTED", ref,
                                   "BUILD02 cannot assert externally authenticated identity."))
        if not isinstance(actor.get("identity_ref"), (str, type(None))):
            out.append(_diagnostic("ERROR", "IDENTITY_REFERENCE_INVALID", ref, "Identity reference must be text or unknown."))
        elif actor.get("identity_ref") is not None and not _valid_ref(actor["identity_ref"]):
            out.append(_diagnostic("ERROR", "IDENTITY_REFERENCE_INVALID", ref, "Identity reference is malformed."))
        if not _valid_ref_sequence(actor.get("organization_relationships")) or any(
                v not in ORGANIZATION_RELATIONSHIPS for v in actor.get("organization_relationships", [])):
            out.append(_diagnostic("ERROR", "ORGANIZATION_RELATIONSHIP_INVALID", ref,
                                   "Professional or membership relation is malformed."))
        elif not actor.get("organization_relationships"):
            out.append(_diagnostic("UNKNOWN", "ACTOR_ORGANIZATION_RELATIONSHIP_UNKNOWN", ref,
                                   "No organization relationship is declared for this actor."))
        out.append(_diagnostic("EXTERNAL_PROOF_REQUIRED", "ACTOR_IDENTITY_NOT_AUTHENTICATED", ref,
                               "Actor reference and identity are declarations only."))
        if not actor.get("provenance_refs"):
            out.append(_diagnostic("WARNING", "ACTOR_PROVENANCE_MISSING", ref,
                                   "No actor provenance reference is declared."))
        if not actor.get("evidence_refs"):
            out.append(_diagnostic("EXTERNAL_PROOF_REQUIRED", "ACTOR_EVIDENCE_NOT_SUPPLIED", ref,
                                   "No actor evidence reference is declared."))
        if actor.get("identity_status") == "UNKNOWN":
            out.append(_diagnostic("UNKNOWN", "ACTOR_IDENTITY_UNKNOWN", ref, "Identity status is unknown."))

    for collection, key in (("units", "unit_ref"), ("responsibilities", "responsibility_ref"),
                            ("resources", "resource_ref")):
        for item in ext[collection]:
            ref = item.get(key)
            owner = item.get("owner_organization_ref")
            if owner is not None and owner != org:
                out.append(_diagnostic("EXTERNAL_PROOF_REQUIRED", "CROSS_ORGANIZATION_REFERENCE_UNJUSTIFIED", ref,
                                       "Referenced object declares another organization as owner."))
            if collection == "responsibilities" and (not isinstance(item.get("responsibility_kind"), str)
                                                       or item.get("responsibility_kind") not in RESPONSIBILITY_KINDS):
                out.append(_diagnostic("ERROR", "RESPONSIBILITY_KIND_INVALID", ref,
                                       "Responsibility category is not supported."))
            if collection == "units" and (not isinstance(item.get("unit_kind"), str)
                                           or item.get("unit_kind") not in UNIT_KINDS):
                out.append(_diagnostic("ERROR", "UNIT_KIND_INVALID", ref, "Unit category is unsupported."))
            if collection == "resources" and (not isinstance(item.get("resource_kind"), str)
                                               or item.get("resource_kind") not in RESOURCE_KINDS):
                out.append(_diagnostic("ERROR", "RESOURCE_KIND_INVALID", ref, "Resource category is unsupported."))
            if collection == "responsibilities" and not _valid_ref_sequence(item.get("scope_refs")):
                out.append(_diagnostic("ERROR", "RESPONSIBILITY_SCOPE_INVALID", ref,
                                       "Responsibility scope references are malformed."))

    relation_refs: set[str] = set()
    parent_edges: list[tuple[str, str, str]] = []
    linked_responsibilities: set[str] = set()
    for relation in ext["relations"]:
        ref = relation.get("relation_ref")
        kind, source, target = relation.get("relation_kind"), relation.get("from_ref"), relation.get("to_ref")
        if not _valid_ref(ref):
            out.append(_diagnostic("ERROR", "RELATION_REFERENCE_INVALID", None,
                                   "Relation reference is malformed."))
            continue
        if ref in relation_refs:
            out.append(_diagnostic("ERROR", "IDENTIFIER_DUPLICATE", ref, "Duplicate relation reference."))
        relation_refs.add(ref)
        if not isinstance(kind, str) or kind not in RELATION_KINDS:
            out.append(_diagnostic("ERROR", "RELATION_KIND_INVALID", ref, "Typed relation kind is unsupported."))
            continue
        if relation.get("organization_ref") != org:
            out.append(_diagnostic("ERROR", "RELATION_ORGANIZATION_MISMATCH", ref,
                                   "Relation organization differs from C1."))
        if not isinstance(relation.get("claim_state"), str) or relation.get("claim_state") not in CLAIM_STATES:
            out.append(_diagnostic("ERROR", "CLAIM_STATE_INVALID", ref, "Unsupported relation claim state."))
        expected_collection = _RELATION_ENDPOINTS.get(kind)
        if expected_collection:
            for endpoint, collection in ((source, expected_collection[0]), (target, expected_collection[1])):
                if not _endpoint_exists(endpoint, collection, org, actors, units, responsibilities,
                                        resources, c1_nodes, ext["expected_functions"], ext["assignments"]):
                    out.append(_diagnostic("ERROR", "RELATION_ENDPOINT_UNKNOWN", ref,
                                           f"Endpoint {endpoint!r} does not resolve as {collection}."))
        if kind == "UNIT_PARENT_OF_UNIT" and _valid_ref(source) and _valid_ref(target):
            parent_edges.append((source, target, ref))
        if kind == "ACTOR_HAS_RESPONSIBILITY" and _valid_ref(target):
            linked_responsibilities.add(target)

    for assignment in ext["assignments"]:
        ref = assignment.get("assignment_ref")
        if assignment.get("organization_ref") != org:
            out.append(_diagnostic("ERROR", "ASSIGNMENT_ORGANIZATION_MISMATCH", ref,
                                   "Assignment organization differs from the bound C1 organization."))
        for field in ("responsibility_refs", "resource_refs", "scope_refs", "temporal_basis_refs"):
            if not _valid_ref_sequence(assignment.get(field)):
                out.append(_diagnostic("ERROR", "REFERENCE_LIST_INVALID", ref, f"{field} is malformed."))
        for field in ("mission_ref", "contract_ref", "mandate_ref"):
            value = assignment.get(field)
            if value is not None and not _valid_ref(value):
                out.append(_diagnostic("ERROR", f"{field.upper()}_REFERENCE_INVALID", ref,
                                       f"{field} is malformed."))
        if assignment.get("organization_relationship_kind") is not None and assignment.get(
                "organization_relationship_kind") not in ORGANIZATION_RELATIONSHIPS:
            out.append(_diagnostic("ERROR", "ASSIGNMENT_ORGANIZATION_RELATIONSHIP_INVALID", ref,
                                   "Declared organization relationship kind is unsupported."))
        actor_ref = assignment.get("actor_ref")
        if actor_ref is None:
            out.append(_diagnostic("UNKNOWN", "ASSIGNMENT_ACTOR_UNKNOWN", ref, "No actor reference is declared."))
        elif not _valid_ref(actor_ref):
            out.append(_diagnostic("ERROR", "ASSIGNMENT_ACTOR_REFERENCE_INVALID", ref,
                                   "Actor reference is malformed."))
        elif actor_ref not in actors:
            out.append(_diagnostic("ERROR", "ASSIGNMENT_ACTOR_ORPHAN", ref, "Actor reference has no actor declaration."))
        actor = actors.get(actor_ref) if _valid_ref(actor_ref) else None
        relationship_kind = assignment.get("organization_relationship_kind")
        if actor is not None and relationship_kind is not None and relationship_kind not in actor.get(
                "organization_relationships", []):
            out.append(_diagnostic("ERROR", "ACTOR_ASSIGNMENT_RELATIONSHIP_MISMATCH", ref,
                                   "Assignment relationship is absent from the actor's organization declarations."))
        function_ref = assignment.get("function_ref")
        role_ref = assignment.get("role_record_id")
        if not function_ref and not role_ref:
            out.append(_diagnostic("UNKNOWN", "ASSIGNMENT_FUNCTION_AND_ROLE_UNKNOWN", ref,
                                   "Neither function nor role is declared."))
        if function_ref is not None and not _valid_ref(function_ref):
            out.append(_diagnostic("ERROR", "FUNCTION_REFERENCE_INVALID", ref, "Function reference is malformed."))
        if role_ref is not None and not _valid_ref(role_ref):
            out.append(_diagnostic("ERROR", "ROLE_REFERENCE_INVALID", ref, "Role reference is malformed."))
        elif role_ref is not None:
            if role_ref not in c1_roles:
                out.append(_diagnostic("ERROR", "ROLE_REFERENCE_UNKNOWN", ref,
                                       "Role reference does not identify a C1 TEAM_ROLE."))
            elif role_edge_counts.get((org, role_ref), 0) == 0:
                out.append(_diagnostic("ERROR", "ROLE_ORGANIZATION_LINK_MISSING", ref,
                                       "C1 has no organization HAS_ROLE edge for this role."))
            elif role_edge_counts[(org, role_ref)] > 1:
                out.append(_diagnostic("ERROR", "ROLE_ORGANIZATION_LINK_AMBIGUOUS", ref,
                                       "C1 has more than one organization HAS_ROLE edge for this role."))
        unit_ref = assignment.get("unit_ref")
        if unit_ref is not None and not _valid_ref(unit_ref):
            out.append(_diagnostic("ERROR", "UNIT_REFERENCE_INVALID", ref, "Unit reference is malformed."))
        elif unit_ref is not None and unit_ref not in units:
            out.append(_diagnostic("ERROR", "UNIT_REFERENCE_UNKNOWN", ref, "Unit reference is not declared."))
        for resp_ref in (assignment.get("responsibility_refs", []) if _valid_ref_sequence(
                assignment.get("responsibility_refs")) else []):
            if resp_ref not in responsibilities:
                out.append(_diagnostic("ERROR", "RESPONSIBILITY_REFERENCE_UNKNOWN", ref,
                                       f"Responsibility {resp_ref!r} is not declared."))
            else:
                linked_responsibilities.add(resp_ref)
        for resource_ref in (assignment.get("resource_refs", []) if _valid_ref_sequence(
                assignment.get("resource_refs")) else []):
            if resource_ref not in resources and resource_ref not in c1_resources:
                out.append(_diagnostic("ERROR", "RESOURCE_REFERENCE_UNKNOWN", ref,
                                       f"Resource {resource_ref!r} is not declared in BUILD02 or C1."))
            owner = resources.get(resource_ref, {}).get("owner_organization_ref")
            if owner is not None and owner != org:
                out.append(_diagnostic("EXTERNAL_PROOF_REQUIRED", "RESOURCE_ORGANIZATION_SCOPE_UNVERIFIED", ref,
                                       f"Resource {resource_ref!r} names another organization."))
        if assignment.get("mission_ref") is not None:
            out.append(_diagnostic("NOT_REPRESENTED", "MISSION_CONTRACT_NOT_INTEGRATED", ref,
                                   "Mission remains an external reference."))
        if assignment.get("scope_refs"):
            out.append(_diagnostic("EXTERNAL_PROOF_REQUIRED", "ASSIGNMENT_SCOPE_NOT_AUTHENTICATED", ref,
                                   "Scope references are declarations; scope semantics are not authenticated."))
        declaration_hash = assignment.get("declaration_sha256")
        if declaration_hash is not None and (not isinstance(declaration_hash, str)
                                             or not _HASH.fullmatch(declaration_hash)):
            out.append(_diagnostic("ERROR", "ASSIGNMENT_DECLARATION_DIGEST_INVALID", ref,
                                   "Declaration digest must be a SHA-256 reference."))
        if not isinstance(assignment.get("lifecycle_state"), str) or assignment.get("lifecycle_state") not in LIFECYCLE_STATES:
            out.append(_diagnostic("ERROR", "ASSIGNMENT_LIFECYCLE_STATE_INVALID", ref,
                                   "Assignment lifecycle state is not supported."))
        if assignment.get("mandate_ref") is not None:
            out.append(_diagnostic("EXTERNAL_PROOF_REQUIRED", "MANDATE_REFERENCE_NOT_RESOLVED", ref,
                                   "A mandate reference is not a mandate validation or activation."))
        if not assignment.get("provenance_refs"):
            out.append(_diagnostic("WARNING", "ASSIGNMENT_PROVENANCE_MISSING", ref,
                                   "No assignment provenance reference is declared."))
        if not assignment.get("evidence_refs"):
            out.append(_diagnostic("EXTERNAL_PROOF_REQUIRED", "ASSIGNMENT_EVIDENCE_NOT_SUPPLIED", ref,
                                   "No assignment evidence reference is declared; authenticity is unknown."))
        temporal = _assignment_temporal_status(assignment, reference_time)
        if temporal == "INVALID_INTERVAL":
            out.append(_diagnostic("ERROR", "ASSIGNMENT_INTERVAL_INVALID", ref,
                                   "Assignment validity interval is malformed or inverted."))
        elif temporal == "FUTURE":
            out.append(_diagnostic("WARNING", "ASSIGNMENT_FUTURE", ref,
                                   "Assignment starts after the explicit reference time."))
        elif temporal == "EXPIRED":
            out.append(_diagnostic("WARNING", "ASSIGNMENT_EXPIRED", ref,
                                   "Assignment expiry is at or before the explicit reference time."))
        elif temporal in {"SUSPENDED_DECLARED", "REVOKED_DECLARED"}:
            out.append(_diagnostic("WARNING", f"ASSIGNMENT_{temporal}", ref,
                                   "Lifecycle state is a declaration and is not a canonical registry event."))
        elif temporal == "UNKNOWN":
            out.append(_diagnostic("UNKNOWN", "ASSIGNMENT_TEMPORAL_STATE_UNKNOWN", ref,
                                   "Validity bounds or declared lifecycle state are incomplete."))
        out.append(_diagnostic("EXTERNAL_PROOF_REQUIRED", "ASSIGNMENT_NOT_AUTHENTICATED", ref,
                               "Assignment, relationship, role and responsibility claims are not authenticated."))

    for responsibility in ext["responsibilities"]:
        ref = responsibility.get("responsibility_ref")
        if ref not in linked_responsibilities:
            out.append(_diagnostic("WARNING", "RESPONSIBILITY_WITHOUT_ACTOR_OR_ASSIGNMENT", ref,
                                   "Responsibility is declared but not linked to an actor or assignment."))
    covered_functions = {a.get("function_ref") for a in ext["assignments"]
                         if _assignment_temporal_status(a, reference_time) == "IN_EFFECT_AS_DECLARED"
                         and a.get("actor_ref") in actors}
    for expected in ext["expected_functions"]:
        function_ref = expected.get("function_ref")
        if type(expected.get("coverage_expected")) is not bool:
            out.append(_diagnostic("ERROR", "FUNCTION_COVERAGE_EXPECTATION_INVALID", function_ref,
                                   "coverage_expected must be a boolean."))
        elif expected["coverage_expected"] and function_ref not in covered_functions:
            out.append(_diagnostic("WARNING", "EXPECTED_FUNCTION_WITHOUT_IN_EFFECT_ACTOR", function_ref,
                                   "Explicitly expected function has no in-effect declared actor."))
    for source, target, ref in _find_unit_parent_cycles(parent_edges):
        out.append(_diagnostic("ERROR", "UNIT_PARENT_CYCLE", ref,
                               f"Parent-unit cycle includes {source!r} and {target!r}."))
    return out


_RELATION_ENDPOINTS = {
    "ORGANIZATION_CONTAINS_UNIT": ("organization", "units"),
    "ACTOR_BELONGS_TO_ORGANIZATION": ("actors", "organization"),
    "ACTOR_ASSIGNED_TO_UNIT": ("actors", "units"),
    "ACTOR_HAS_ROLE": ("actors", "c1_roles"),
    "ACTOR_PERFORMS_FUNCTION": ("actors", "functions"),
    "ACTOR_HAS_RESPONSIBILITY": ("actors", "responsibilities"),
    "ACTOR_RESPONSIBLE_FOR_RESOURCE": ("actors", "resources"),
    "ACTOR_ASSIGNED_TO_MISSION": ("actors", "missions"),
    "ACTOR_REPORTS_TO_ACTOR": ("actors", "actors"),
    "ACTOR_SUPERVISES_ACTOR": ("actors", "actors"),
    "ACTOR_COORDINATES_WITH_ACTOR": ("actors", "actors"),
    "UNIT_PARENT_OF_UNIT": ("units", "units"),
    "UNIT_COORDINATES_WITH_UNIT": ("units", "units"),
}


def _endpoint_exists(endpoint: Any, kind: str, org: str, actors: dict, units: dict,
                     responsibilities: dict, resources: dict, c1_nodes: dict,
                     expected_functions: list, assignments: list) -> bool:
    if kind == "organization":
        return endpoint == org
    if kind == "actors":
        return endpoint in actors
    if kind == "units":
        return endpoint in units
    if kind == "responsibilities":
        return endpoint in responsibilities
    if kind == "resources":
        return endpoint in resources or endpoint in c1_nodes
    if kind == "c1_roles":
        return endpoint in c1_nodes and c1_nodes[endpoint]["kind"] == "TEAM_ROLE"
    if kind == "functions":
        return (any(f.get("function_ref") == endpoint for f in expected_functions)
                or any(a.get("function_ref") == endpoint for a in assignments))
    if kind == "missions":
        return any(a.get("mission_ref") == endpoint for a in assignments)
    return False


def _find_unit_parent_cycles(edges: list[tuple[str, str, str]]) -> list[tuple[str, str, str]]:
    adjacency: dict[str, list[tuple[str, str]]] = {}
    for source, target, ref in edges:
        adjacency.setdefault(source, []).append((target, ref))
    cycle_edges: set[tuple[str, str, str]] = set()
    for source, target, ref in edges:
        if source == target or _reachable(target, source, adjacency, set()):
            cycle_edges.add((source, target, ref))
    return sorted(cycle_edges)


def _reachable(start: str, wanted: str, adjacency: dict[str, list[tuple[str, str]]], seen: set[str]) -> bool:
    if start == wanted:
        return True
    if start in seen:
        return False
    seen.add(start)
    return any(_reachable(next_node, wanted, adjacency, seen) for next_node, _ in adjacency.get(start, []))


def _with_temporal_status(assignments: Iterable[dict[str, Any]], reference_time: dt.datetime) -> list[dict[str, Any]]:
    return [{**copy.deepcopy(item), "temporal_status": _assignment_temporal_status(item, reference_time)}
            for item in assignments]


def _assignment_temporal_status(assignment: dict[str, Any], reference_time: dt.datetime) -> str:
    state = assignment.get("lifecycle_state")
    if state == "SUSPENDED_DECLARED":
        return "SUSPENDED_DECLARED"
    if state == "REVOKED_DECLARED":
        return "REVOKED_DECLARED"
    if state != "DECLARED_ACTIVE":
        return "UNKNOWN"
    start, start_error = _parse_time(assignment.get("valid_from_utc"))
    end, end_error = _parse_time(assignment.get("expires_utc")) if assignment.get("expires_utc") is not None else (None, None)
    kind = assignment.get("validity_kind")
    if start_error or (assignment.get("expires_utc") is not None and end_error):
        return "INVALID_INTERVAL"
    if kind not in {"FIXED_TERM", "INDEFINITE"} or start is None:
        return "UNKNOWN"
    if kind == "FIXED_TERM" and end is None:
        return "UNKNOWN"
    if kind == "INDEFINITE" and end is not None:
        return "INVALID_INTERVAL"
    if end is not None and end <= start:
        return "INVALID_INTERVAL"
    if start > reference_time:
        return "FUTURE"
    if end is not None and reference_time >= end:
        return "EXPIRED"
    return "IN_EFFECT_AS_DECLARED"


def _candidate_window_within_assignment(assignment: dict[str, Any], request: dict[str, Any]) -> bool:
    assignment_start, e1 = _parse_time(assignment.get("valid_from_utc"))
    candidate_start, e2 = _parse_time(request.get("valid_from_utc"))
    assignment_end = None
    e3 = None
    if assignment.get("expires_utc") is not None:
        assignment_end, e3 = _parse_time(assignment["expires_utc"])
    candidate_end = None
    e4 = None
    if request.get("expires_utc") is not None:
        candidate_end, e4 = _parse_time(request["expires_utc"])
    if any((e1, e2, e3, e4)) or assignment_start is None or candidate_start is None:
        return False
    if candidate_start < assignment_start:
        return False
    if assignment_end is None:
        if assignment.get("validity_kind") != "INDEFINITE" and request.get("validity_kind") != "INDEFINITE":
            return False
    elif candidate_end is None or candidate_end > assignment_end:
        return False
    return True


def _function_inventory(assignments: list[dict[str, Any]], expected: list[dict[str, Any]]) -> list[dict[str, Any]]:
    functions: dict[str, dict[str, Any]] = {}
    for item in expected:
        ref = item.get("function_ref")
        if isinstance(ref, str):
            functions[ref] = {"function_ref": ref, "coverage_expected": item.get("coverage_expected") is True,
                              "declared_actor_refs": [], "in_effect_actor_refs": [],
                              "expected_source": "EXPLICIT_EXPECTATION"}
    for assignment in assignments:
        ref = assignment.get("function_ref")
        if isinstance(ref, str):
            row = functions.setdefault(ref, {"function_ref": ref, "coverage_expected": False,
                                              "declared_actor_refs": [], "in_effect_actor_refs": [],
                                              "expected_source": "NOT_SPECIFIED"})
            actor = assignment.get("actor_ref")
            if isinstance(actor, str) and actor not in row["declared_actor_refs"]:
                row["declared_actor_refs"].append(actor)
            if (isinstance(actor, str) and actor not in row["in_effect_actor_refs"]
                    and assignment.get("temporal_status") == "IN_EFFECT_AS_DECLARED"):
                row["in_effect_actor_refs"].append(actor)
    for item in functions.values():
        item["declared_actor_refs"].sort()
        item["in_effect_actor_refs"].sort()
        item["coverage_status"] = ("COVERED_AS_DECLARED" if item["in_effect_actor_refs"]
                                    else "NO_ACTOR_DECLARED" if item["coverage_expected"] else "NOT_ASSESSED")
    return [functions[key] for key in sorted(functions)]


def _parse_time(value: Any) -> tuple[dt.datetime | None, str | None]:
    if not isinstance(value, str):
        return None, "A timezone-aware ISO-8601 datetime is required."
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (ValueError, OverflowError):
        return None, "Datetime is not valid ISO-8601."
    if parsed.utcoffset() is None:
        return None, "Datetime timezone is required."
    return parsed.astimezone(dt.timezone.utc), None


def _valid_ref(value: Any) -> bool:
    return isinstance(value, str) and bool(_REF.fullmatch(value))


def _valid_ref_sequence(values: Any) -> bool:
    return (type(values) is list and len(values) <= 1000
            and all(_valid_ref(value) for value in values)
            and len(set(values)) == len(values))


def _diagnostic(category: str, code: str, ref: Any, detail: str) -> dict[str, Any]:
    return {"category": category, "code": code, "object_ref": ref if isinstance(ref, str) else None,
            "detail": detail}


def _ensure_json(value: Any) -> None:
    json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def _non_authorizing_guarantees() -> dict[str, Any]:
    return {
        "organization_recognized": False,
        "identity_authenticated": False,
        "authority_granted": False,
        "permission_granted": False,
        "mandate_activated": False,
        "execution_authorized": False,
        "registry_mutated": False,
        "decision_authority": "KX108_ONLY",
    }


def _candidate_hold(reason: str, **fields: Any) -> dict[str, Any]:
    return {"schema": "P1_PRODUCT_ASSIGNMENT_NATIVE_MANDATE_BINDING_V1", "status": "HOLD",
            "reason": reason, "candidate_only": False, "parent_mandate_created_by_build02": False,
            "c655_registered": False, "c675_anchored": False, "c875_consumed": False,
            "identity_authenticated": False, "organizational_assignment_authenticated": False,
            **_non_authorizing_guarantees(), **fields}


__all__ = [
    "build_organization_actor_assignment_extension",
    "build_organization_actor_assignment_profile",
    "prepare_assignment_mandate_candidate",
    "list_declared_actors", "functions_for_actor", "actors_for_function",
    "declared_responsibilities", "resources_for_actor", "assignments_at",
    "incomplete_assignments",
]
