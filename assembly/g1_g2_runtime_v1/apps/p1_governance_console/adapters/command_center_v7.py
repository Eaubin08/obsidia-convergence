"""Layer 3: Cross-Cutting Search, Command Center & Validation Tracker (V7 Sections 7, 8, 10)."""
from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..config.console_config import is_path_allowed, load_config
from .agent_adapters import get_agent_adapters


COMMAND_TYPES = (
    "AGENT_INSTRUCTION",
    "POWERSHELL",
    "PYTHON",
    "REPLAY",
    "GIT_DOC",
    "DIAGNOSTIC",
    "STARTUP",
)


def search_workspace_bounded(registry: Any, query: str) -> dict[str, Any]:
    q = (query or "").strip()
    if not q:
        return {"ok": True, "query": q, "results": [], "total": 0}

    # Refuse out-of-scope path queries explicitly
    if ".." in q or (len(q) > 2 and q[1] == ":" and not is_path_allowed(Path(q), load_config())):
        return {
            "ok": False,
            "status": "REFUSED_OUT_OF_SCOPE",
            "reason": "Recherche hors périmètre autorisé refusée.",
            "results": [],
        }

    ql = q.lower()
    results: list[dict[str, Any]] = []

    for p in registry.list_projects():
        if ql in (p.get("project_id", "") + " " + p.get("name", "")).lower():
            results.append({"kind": "PROJECT", "id": p["project_id"], "label": p["name"], "view": "campaigns"})

    for m in registry.list_missions():
        blob = f"{m.get('mission_id', '')} {m.get('title', '')} {m.get('objective', '')}".lower()
        if ql in blob:
            results.append({"kind": "MISSION", "id": m["mission_id"], "label": m["title"], "view": "missions"})

    for c in registry.list_campaigns():
        blob = f"{c.get('campaign_id', '')} {c.get('name', '')} {c.get('branch', '')}".lower()
        if ql in blob:
            results.append({"kind": "CAMPAIGN", "id": c["campaign_id"], "label": c["name"], "view": "campaigns"})

    for s in registry.list_heritage_sources():
        blob = f"{s.get('source_id', '')} {s.get('name', '')} {s.get('origin', '')}".lower()
        if ql in blob:
            results.append({"kind": "HERITAGE_SOURCE", "id": s["source_id"], "label": s["name"], "view": "heritage"})

    for op in registry.list_operations(limit=200):
        blob = f"{op.get('op_id', '')} {op.get('kind', '')} {op.get('intent', '')} {op.get('fingerprint_sha256', '')}".lower()
        if ql in blob:
            results.append({"kind": "PROOF_OPERATION", "id": op["op_id"], "label": op["intent"], "view": "audit"})

    for a in get_agent_adapters():
        blob = f"{a.get('agent_id', '')} {a.get('adapter', '')} {a.get('function', '')}".lower()
        if ql in blob:
            results.append({"kind": "AGENT", "id": a["agent_id"], "label": a["adapter"], "view": "agents"})

    return {"ok": True, "query": q, "total": len(results), "results": results[:100]}


def prepare_command_entry(payload: dict[str, Any]) -> dict[str, Any]:
    cmd_type = str(payload.get("command_type") or "POWERSHELL")
    if cmd_type not in COMMAND_TYPES:
        cmd_type = "POWERSHELL"
    cmd_text = str(payload.get("command_text") or "").strip()
    entry = {
        "command_id": f"CMD-{uuid.uuid4().hex[:8].upper()}",
        "command_type": cmd_type,
        "command_text": cmd_text,
        "origin": str(payload.get("origin") or "operator:command-center"),
        "objective": str(payload.get("objective") or "Préparation documentaire"),
        "project_id": str(payload.get("project_id") or "PROJ-P1-GOV"),
        "mission_id": str(payload.get("mission_id") or ""),
        "target_machine": str(payload.get("target_machine") or "PC1"),
        "working_dir": str(payload.get("working_dir") or "."),
        "prerequisites": payload.get("prerequisites") or ["READONLY_SCOPE"],
        "declared_effects": payload.get("declared_effects") or ["NO_CLIENT_REAL_EFFECT"],
        "restrictions": payload.get("restrictions") or ["NO_AUTO_EXECUTION", "BUILD07_REQUIRED_FOR_NATIVE"],
        "applicable_contract": str(payload.get("applicable_contract") or "KX108_ONLY"),
        "authorization_state": "PREPARED_DOCUMENTARY_NO_AUTO_EXEC",
        "auto_executed": False,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    entry["command_sha256"] = hashlib.sha256(
        json.dumps(entry, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return entry


def compare_validation_milestones(run_a: dict[str, Any], run_b: dict[str, Any]) -> dict[str, Any]:
    """Compare two validation milestones without double-counting cumulative totals."""
    return {
        "campaign_id": run_b.get("campaign_id") or run_a.get("campaign_id"),
        "milestone_a": run_a.get("milestone"),
        "milestone_b": run_b.get("milestone"),
        "delta_new_tests": int(run_b.get("new_tests", 0)) - int(run_a.get("new_tests", 0)),
        "delta_passed": int(run_b.get("passed", 0)) - int(run_a.get("passed", 0)),
        "delta_failed": int(run_b.get("failed", 0)) - int(run_a.get("failed", 0)),
        "cumulative_double_count_prevented": True,
        "run_a": run_a,
        "run_b": run_b,
    }
