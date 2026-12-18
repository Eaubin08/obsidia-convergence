"""Projections BUILD02/03 en lecture seule sur l'instantané Company Model C1 de l'organisation active."""
from __future__ import annotations

import sys
from typing import Any

from ..config.console_config import ASSEMBLY_ROOT


def _ensure_path() -> None:
    root = str(ASSEMBLY_ROOT)
    if root not in sys.path:
        sys.path.insert(0, root)


def organization_completeness(company_model_snapshot: dict[str, Any]) -> dict[str, Any]:
    """Diagnostic natif de complétude : ce que C1 représente et ce qu'il ne peut pas établir. N'accorde aucune autorité."""
    _ensure_path()
    try:
        from obsidia_product_organization_completeness_v1 import build_organization_completeness_profile
        profile = build_organization_completeness_profile(company_model_snapshot)
        return {"connected": True, "provenance_class": "REAL_NATIVE", "profile": profile}
    except Exception as exc:  # noqa: BLE001 - la raison est renvoyée telle quelle, sans interprétation
        return {"connected": False, "provenance_class": "NOT_CONNECTED", "error": str(exc)[:300], "profile": None}


def _function_ref(role: str) -> str:
    import hashlib
    return "FN-" + hashlib.sha256(role.strip().casefold().encode("utf-8")).hexdigest()[:12].upper()


def organization_assignments(company_model_snapshot: dict[str, Any], organization_id: str, state: dict[str, Any], reference_time_utc: str) -> dict[str, Any]:
    """Profil BUILD02 « qui fait quoi » bâti uniquement sur ce que l'utilisateur a déclaré.

    Rien n'est inventé : identité, relation d'emploi, preuves et validité restent inconnues tant qu'elles ne sont pas fournies.
    """
    _ensure_path()
    provenance = ["p1:product-ui-declaration"]
    units_by_name = {str(s.get("name", "")).casefold(): str(s["id"]) for s in state.get("services") or [] if isinstance(s, dict) and s.get("id")}
    people = [p for p in state.get("collaborators") or [] if isinstance(p, dict) and p.get("id")]
    actors = [{"actor_ref": str(p["id"]), "actor_kind": "NATURAL_PERSON", "provenance_refs": provenance} for p in people]
    units = [{"unit_ref": unit_id, "unit_kind": "SERVICE", "owner_organization_ref": organization_id, "provenance_refs": provenance} for unit_id in sorted(set(units_by_name.values()))]
    assignments = []
    for person in people:
        role = str(person.get("role") or "").strip()
        if not role:
            continue
        assignments.append({"assignment_ref": f"ASG-{person['id']}", "organization_ref": organization_id, "actor_ref": str(person["id"]),
                            "function_ref": _function_ref(role), "role_record_id": str(person["id"]),
                            "unit_ref": units_by_name.get(str(person.get("service", "")).casefold()), "provenance_refs": provenance})
    try:
        from obsidia_product_organization_assignments_v1 import build_organization_actor_assignment_extension, build_organization_actor_assignment_profile
        extension = build_organization_actor_assignment_extension(company_model_snapshot=company_model_snapshot, actors=actors, units=units, assignments=assignments)
        profile = build_organization_actor_assignment_profile(company_model_snapshot=company_model_snapshot, actor_assignment_extension=extension, reference_time_utc=reference_time_utc)
    except Exception as exc:  # noqa: BLE001
        return {"connected": False, "provenance_class": "NOT_CONNECTED", "error": str(exc)[:300], "profile": None, "people": []}
    by_ref: dict[str, list[dict[str, Any]]] = {}
    for diagnostic in profile.get("diagnostics", []):
        by_ref.setdefault(str(diagnostic.get("object_ref")), []).append({k: diagnostic.get(k) for k in ("category", "code", "detail")})
    rows = [{"id": str(p["id"]), "name": p.get("name", ""), "role": p.get("role", ""), "service": p.get("service", ""),
             "diagnostics": by_ref.get(str(p["id"]), []) + by_ref.get(f"ASG-{p['id']}", [])} for p in people]
    return {"connected": True, "provenance_class": "REAL_NATIVE", "profile": profile, "people": rows}


def workflow_structure_analysis(workflow: dict[str, Any]) -> dict[str, Any]:
    """BUILD08 : analyse structurelle native d'un processus, bâtie uniquement sur ses étapes et liens déclarés."""
    _ensure_path()
    workflow_id = str(workflow.get("id") or "")
    source = [f"p1:workflow:{workflow_id}"]
    nodes = [n for n in workflow.get("graph_nodes") or [] if isinstance(n, dict) and n.get("node_id")]
    entities: list[dict[str, Any]] = []
    labels: dict[str, str] = {}
    for node in nodes:
        node_id = str(node["node_id"])
        label = str(node.get("label") or node_id)
        labels[node_id] = label
        labels[f"RESP-{node_id}"] = label
        entities.append({"id": node_id, "kind": "task", "label": label, "source_refs": source})
        entities.append({"id": f"RESP-{node_id}", "kind": "responsibility", "label": f"Responsabilité de « {label} »",
                         "assignee": str(node.get("responsible") or "") or None, "source_refs": source})
    known = {e["id"] for e in entities}
    relations = [{"source": str(e["target"]), "target": str(e["source"]), "kind": "DEPENDS_ON", "source_ref": source[0]}
                 for e in workflow.get("graph_edges") or [] if isinstance(e, dict) and str(e.get("source")) in known and str(e.get("target")) in known]
    try:
        from obsidia_product_structural_optimization_v1 import analyze_structure
        result = analyze_structure({"entities": entities, "relations": relations})
    except Exception as exc:  # noqa: BLE001
        return {"connected": False, "provenance_class": "NOT_CONNECTED", "error": str(exc)[:300], "analysis": None, "labels": labels}
    return {"connected": True, "provenance_class": "REAL_NATIVE", "analysis": result, "labels": labels}


def resource_admission(contract: Any, resource_id: Any, restricted: list[str]) -> dict[str, Any]:
    """BUILD11 : contrôle préalable d'une ressource pour une mission. Jamais autorisant, jamais d'effet."""
    _ensure_path()
    try:
        from obsidia_product_resource_admission_v1 import evaluate_resource_request
        return {"connected": True, "provenance_class": "REAL_NATIVE", "result": evaluate_resource_request(contract, resource_id, restricted_resources=restricted)}
    except Exception as exc:  # noqa: BLE001
        return {"connected": False, "provenance_class": "NOT_CONNECTED", "error": str(exc)[:300],
                "result": {"status": "HOLD", "reason": "NATIVE_BUILD11_UNAVAILABLE", "effect": False, "authorizing": False}}
