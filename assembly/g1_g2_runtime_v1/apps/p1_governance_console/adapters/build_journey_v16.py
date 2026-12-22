"""BUILD03/04/05 : dossier administratif et parcours en lecture seule, bâtis sur ce que l'utilisateur déclare.

Rien n'est inventé : les valeurs non fournies restent inconnues. Aucune autorité, aucun mandat, aucune exécution.
"""
from __future__ import annotations

import hashlib
import re
import sys
from typing import Any

from ..config.console_config import ASSEMBLY_ROOT

PROVENANCE = ["p1:product-ui-declaration"]
TRANSITION_KINDS = {"TRANSFER_ASSIGNMENT": "Changer de service", "END_ASSIGNMENT": "Fin d’affectation (départ)", "SUSPEND_ASSIGNMENT": "Suspendre l’affectation"}


def _ensure_path() -> None:
    root = str(ASSEMBLY_ROOT)
    if root not in sys.path:
        sys.path.insert(0, root)


def _slug(text: str, prefix: str) -> str:
    return f"{prefix}-" + hashlib.sha256(text.strip().casefold().encode("utf-8")).hexdigest()[:12].upper()


def function_ref(role: str) -> str:
    return _slug(role, "FN")


def empty_records() -> dict[str, list[dict[str, Any]]]:
    return {"missions": [], "delegations": [], "transitions": [], "assignment_starts": {}}


def _units(state: dict[str, Any]) -> dict[str, str]:
    return {str(s.get("name", "")).casefold(): str(s["id"]) for s in state.get("services") or [] if isinstance(s, dict) and s.get("id")}


def assignment_ref(person_id: str) -> str:
    return f"ASG-{person_id}"


def assignment_row(person: dict[str, Any], organization_id: str, units_by_name: dict[str, str], start_utc: str | None) -> dict[str, Any]:
    """Affectation déclarée. Une période n'est ajoutée que si l'utilisateur a déclaré une date de début."""
    row = {"assignment_ref": assignment_ref(str(person["id"])), "organization_ref": organization_id, "actor_ref": str(person["id"]),
           "function_ref": function_ref(str(person.get("role") or "")), "role_record_id": str(person["id"]),
           "unit_ref": units_by_name.get(str(person.get("service", "")).casefold()), "provenance_refs": PROVENANCE}
    if start_utc:
        row.update({"valid_from_utc": start_utc, "validity_kind": "INDEFINITE", "lifecycle_state": "DECLARED_ACTIVE"})
    return row


def build_bundle(model: dict[str, Any], organization_id: str, state: dict[str, Any], records: dict[str, Any]) -> dict[str, Any]:
    """Dossier P1_PRODUCT_ADMIN_DATA_V1 : modèle C1 + extensions BUILD02, BUILD03 et BUILD04."""
    _ensure_path()
    from obsidia_product_admin_journey_v1 import DATA_SCHEMA
    from obsidia_product_mission_delegation_review_v1 import build_mission_delegation_extension
    from obsidia_product_organization_assignments_v1 import build_organization_actor_assignment_extension
    from obsidia_product_organization_lifecycle_v1 import build_organization_lifecycle_extension

    units_by_name = _units(state)
    people = [p for p in state.get("collaborators") or [] if isinstance(p, dict) and p.get("id")]
    actors = [{"actor_ref": str(p["id"]), "actor_kind": "NATURAL_PERSON", "provenance_refs": PROVENANCE} for p in people]
    b2_units = [{"unit_ref": u, "unit_kind": "SERVICE", "owner_organization_ref": organization_id, "provenance_refs": PROVENANCE} for u in sorted(set(units_by_name.values()))]
    assignments = [assignment_row(p, organization_id, units_by_name, (records.get("assignment_starts") or {}).get(str(p["id"])))
                   for p in people if str(p.get("role") or "").strip()]
    b2 = build_organization_actor_assignment_extension(company_model_snapshot=model, actors=actors, units=b2_units, assignments=assignments)

    b3_units = [{"unit_ref": u, "organization_ref": organization_id, "owner_organization_ref": organization_id, "unit_kind": "SERVICE", "state": "UNKNOWN", "provenance_refs": PROVENANCE} for u in sorted(set(units_by_name.values()))]
    transitions = []
    for t in records.get("transitions", []):
        row = {"transition_ref": t["transition_ref"], "organization_ref": organization_id, "transition_kind": t["transition_kind"],
               "source_assignment_ref": assignment_ref(t["person_id"]), "provenance_refs": PROVENANCE, "claim_state": "DECLARED"}
        if t.get("target_unit_ref"):
            row["target_unit_ref"] = t["target_unit_ref"]
        if t.get("effective_at_utc"):
            row["effective_at_utc"] = t["effective_at_utc"]
        if t["transition_kind"] == "TRANSFER_ASSIGNMENT":
            person = next((p for p in people if str(p["id"]) == t["person_id"]), {})
            target_ref = f"{assignment_ref(t['person_id'])}-{t['transition_ref']}"
            proposed = {"assignment_ref": target_ref, "organization_ref": organization_id, "actor_ref": t["person_id"], "function_ref": function_ref(str(person.get("role") or "")),
                        "role_record_id": t["person_id"], "unit_ref": t.get("target_unit_ref"), "validity_kind": "INDEFINITE", "valid_from_utc": t.get("effective_at_utc"), "provenance_refs": PROVENANCE}
            row["proposed_assignment"] = proposed
            row["target_assignment_ref"] = target_ref
        transitions.append(row)
    b3 = build_organization_lifecycle_extension(company_model_snapshot=model, actor_assignment_extension=b2, units=b3_units, relations=[], transitions=transitions)

    missions = []
    for m in records.get("missions", []):
        row = {"mission_ref": m["mission_ref"], "organization_ref": organization_id, "requester_ref": m["requester_id"], "lead_actor_ref": m["lead_id"],
               "candidate_actor_refs": [m["lead_id"]], "document_state": "PROPOSED", "provenance_refs": PROVENANCE}
        if m.get("unit_ref"):
            row["unit_ref"] = m["unit_ref"]
        missions.append(row)
    delegations = []
    for d in records.get("delegations", []):
        assignor = next((p for p in people if str(p["id"]) == d["assignor_id"]), {})
        row = {"delegation_ref": d["delegation_ref"], "organization_ref": organization_id, "mission_ref": d["mission_ref"], "assignor_ref": d["assignor_id"],
               "delegatee_ref": d["delegatee_id"], "assignment_ref": assignment_ref(d["assignor_id"]), "function_ref": function_ref(str(assignor.get("role") or "")),
               "scope_refs": [_slug(s, "SCOPE") for s in d.get("scope", [])], "provenance_refs": PROVENANCE}
        if d.get("expires_utc"):
            row["expires_utc"] = d["expires_utc"]
        delegations.append(row)
    b4 = build_mission_delegation_extension(company_model_snapshot=model, actor_assignment_extension=b2, organization_lifecycle_extension=b3, missions=missions, delegation_candidates=delegations)
    return {"schema": DATA_SCHEMA, "company_model_snapshot": model, "actor_assignment_extension": b2, "organization_lifecycle_extension": b3, "mission_extension": b4}


def run(bundle: dict[str, Any], organization_id: str, operation: str, reference_time_utc: str, *, actor: str | None = None, unit: str | None = None,
        mission: str | None = None, parameters: dict[str, Any] | None = None) -> dict[str, Any]:
    _ensure_path()
    from obsidia_product_admin_journey_v1 import JourneyError, normalize_request, run_journey
    raw: dict[str, Any] = {"organization_ref": organization_id, "reference_time_utc": reference_time_utc, "parameters": parameters or {}}
    try:
        request = normalize_request(raw, bundle, operation_override=operation, actor=actor, unit=unit, mission=mission)
        return {"ok": True, "result": run_journey(bundle, request)}
    except JourneyError as exc:
        return {"ok": False, "code": exc.code, "detail": str(exc)}
