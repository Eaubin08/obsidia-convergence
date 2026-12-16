"""Candidate relation composition projected through the native Company Model C1."""
from __future__ import annotations

import hashlib
import sys
from datetime import datetime, timezone
from dataclasses import asdict, fields
from typing import Any

from ..config.console_config import ASSEMBLY_ROOT


def _company_model():
    root = str(ASSEMBLY_ROOT)
    if root not in sys.path:
        sys.path.insert(0, root)
    from periphery import company_model_v0
    return company_model_v0


def _stable_tool_id(value: str) -> str:
    return "TOOL-" + hashlib.sha256(value.encode("utf-8")).hexdigest()[:20].upper()


def inventory(state: dict[str, Any], api_services: list[dict[str, Any]], mcp_servers: list[dict[str, Any]], resources: list[dict[str, Any]], provider_capabilities: list[str] | None = None) -> list[dict[str, str]]:
    organization_id = str(state.get("organization_id") or "")
    company = state.get("company") or {}
    nodes: list[dict[str, str]] = [{"record_id": organization_id, "kind": "ORGANIZATION", "label": str(company.get("name") or organization_id)}]
    for service in state.get("services") or []:
        if isinstance(service, dict) and service.get("id"):
            nodes.append({"record_id": str(service["id"]), "kind": "DOMAIN_BINDING", "label": str(service.get("name") or service["id"])})
    for person in state.get("collaborators") or []:
        if not isinstance(person, dict) or not person.get("id"):
            continue
        person_id = str(person["id"])
        nodes.append({"record_id": person_id, "kind": "TEAM_ROLE", "label": f"{person.get('name', person_id)} · {person.get('role', '')}".strip()})
        responsibility = str(person.get("transversal_responsibility") or "").strip()
        if responsibility:
            resp_id = f"RESP-{person_id}"
            nodes.append({"record_id": resp_id, "kind": "RESPONSIBILITY", "label": responsibility})
    for workflow in state.get("workflows") or []:
        if isinstance(workflow, dict) and workflow.get("id"):
            nodes.append({"record_id": str(workflow["id"]), "kind": "PROCESS", "label": str(workflow.get("name") or workflow["id"])})
    for service in api_services:
        service_id = str(service.get("service_id") or "")
        if service_id:
            nodes.append({"record_id": service_id, "kind": "TOOL_INSTANCE", "label": f"API · {service.get('name', service_id)}"})
        for operation in service.get("operations") or []:
            if isinstance(operation, dict):
                value = f"API:{service.get('name')}/{operation.get('method')} {operation.get('path')}"
                nodes.append({"record_id": _stable_tool_id(value), "kind": "TOOL_INSTANCE", "label": value})
    for server in mcp_servers:
        server_id = str(server.get("server_id") or "")
        if server_id:
            nodes.append({"record_id": server_id, "kind": "TOOL_INSTANCE", "label": f"MCP · {server.get('name', server_id)}"})
        selected = set(server.get("selected_tools") or [])
        for tool in server.get("tools") or []:
            if isinstance(tool, dict) and tool.get("name") in selected:
                value = f"MCP:{server.get('name')}/{tool.get('name')}"
                nodes.append({"record_id": _stable_tool_id(value), "kind": "TOOL_INSTANCE", "label": value})
    for capability in provider_capabilities or []:
        value = str(capability).strip()
        if value.startswith(("GMAIL:", "GITHUB:")):
            nodes.append({"record_id": _stable_tool_id(value), "kind": "TOOL_INSTANCE", "label": value})
    for resource in resources:
        record_id = str(resource.get("resource_id") or resource.get("id") or "")
        if record_id:
            nodes.append({"record_id": record_id, "kind": "SOURCE", "label": str(resource.get("name") or record_id)})
    unique: dict[str, dict[str, str]] = {}
    for node in nodes:
        unique.setdefault(node["record_id"], node)
    return list(unique.values())


def snapshot(organization_id: str, nodes: list[dict[str, str]], relations: list[dict[str, Any]]) -> dict[str, Any]:
    cm = _company_model()
    now = datetime.now(timezone.utc).isoformat()
    native_nodes = [cm.company_node_v0(
        organization_id=organization_id,
        record_id=node["record_id"],
        kind=node["kind"],
        claim_state="DECLARED",
        valid_at=now,
        provenance_refs=[f"p1:composition-candidate:{node['record_id']}"],
    ) for node in nodes]
    relation_fields = {field.name for field in fields(cm.CompanyRelationV0)}
    native_relations = [cm.CompanyRelationV0(**{
        **{key: value for key, value in relation.items() if key in relation_fields},
        "provenance_refs": tuple(relation.get("provenance_refs") or ()),
        "evidence_refs": tuple(relation.get("evidence_refs") or ()),
    }) for relation in relations]
    model = cm.company_model_snapshot_v0(organization_id, native_nodes, native_relations)
    ok, reason = cm.verify_company_model_snapshot_v0(model)
    if not ok:
        raise ValueError(reason or "COMPANY_MODEL_SNAPSHOT_INVALID")
    return model


RELATION_RULES = {
    "HAS_ROLE": ({"ORGANIZATION"}, {"TEAM_ROLE"}),
    "BINDS_DOMAIN": ({"ORGANIZATION"}, {"DOMAIN_BINDING"}),
    "HAS_RESPONSIBILITY": ({"TEAM_ROLE"}, {"RESPONSIBILITY"}),
    "REPORTS_TO": ({"TEAM_ROLE"}, {"TEAM_ROLE"}),
    "OPERATES_PROCESS": ({"TEAM_ROLE"}, {"PROCESS"}),
    "USES_TOOL": ({"PROCESS"}, {"TOOL_INSTANCE"}),
    "HAS_SOURCE": ({"PROCESS", "ORGANIZATION"}, {"SOURCE"}),
    "DEPENDS_ON": ({"PROCESS"}, {"PROCESS", "SOURCE"}),
}


def create_relation(organization_id: str, relation_id: str, source_id: str, target_id: str, relation_kind: str) -> dict[str, Any]:
    cm = _company_model()
    item = cm.company_relation_v0(
        organization_id=organization_id,
        relation_id=relation_id,
        from_record_id=source_id,
        to_record_id=target_id,
        relation_kind=relation_kind,
        claim_state="DECLARED",
        valid_at=datetime.now(timezone.utc).isoformat(),
        provenance_refs=["p1:frontend-user-declared-candidate"],
    )
    return asdict(item)
