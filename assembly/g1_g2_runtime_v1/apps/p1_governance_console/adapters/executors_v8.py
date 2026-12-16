"""Layer 3: Operational Executor Registry, MCP Discovery & Candidate Task Routing (V8 Sections 4-10).

Covers Python, PowerShell, Obsidia Native, Ollama, Qwen, Hermes, AGY, Codex,
Claude, MCP, Obsidure, Ragnarok, and native skills without fabricating connectors
or invoking paid/mutating tools automatically.
"""
from __future__ import annotations

import json
import os
import platform
import shutil
import sys
import urllib.request
from typing import Any

from ..config.console_config import ASSEMBLY_ROOT, load_config
from .native_runtime_adapter import get_runtime_status


def _probe_ollama_full(endpoint: str) -> dict[str, Any]:
    if not endpoint:
        return {"reachable": False, "version": "UNKNOWN", "models": []}
    ver = "UNKNOWN"
    models: list[str] = []
    try:
        with urllib.request.urlopen(endpoint.rstrip("/") + "/api/version", timeout=0.35) as r:
            if r.status == 200:
                ver = str(json.loads(r.read().decode("utf-8")).get("version", "UNKNOWN"))
    except Exception:
        pass
    try:
        with urllib.request.urlopen(endpoint.rstrip("/") + "/api/tags", timeout=0.35) as r:
            if r.status == 200:
                data = json.loads(r.read().decode("utf-8"))
                models = [m.get("name", "") for m in data.get("models", []) if isinstance(m, dict)]
                return {"reachable": True, "version": ver, "models": models}
    except Exception:
        pass
    return {"reachable": False, "version": ver, "models": []}


def discover_mcp_and_skills() -> dict[str, Any]:
    """Discover schemas/skills locally without auto-invoking tools or opening network services."""
    mcp_bin = shutil.which("mcp")
    native_skills = [
        {"skill_id": "SKL-IR-L2", "name": "IR L2 Structural Encode/Decode", "module": "obsidia_ir_l2_v1.py", "available": (ASSEMBLY_ROOT / "obsidia_ir_l2_v1.py").exists(), "qualification": "READONLY_CONNECTED"},
        {"skill_id": "SKL-MERKLE-4A1", "name": "Merkle Root 4A1", "module": "proofs/audit_merkle_readonly_4a1.py", "available": (ASSEMBLY_ROOT / "proofs/audit_merkle_readonly_4a1.py").exists(), "qualification": "READONLY_CONNECTED"},
        {"skill_id": "SKL-B07-EVAL", "name": "BUILD07 Contract & Operation Eval", "module": "obsidia_product_governed_execution_v1.py", "available": (ASSEMBLY_ROOT / "obsidia_product_governed_execution_v1.py").exists(), "qualification": "READONLY_CONNECTED"},
        {"skill_id": "SKL-B08-OPT", "name": "BUILD08 Structural Analysis", "module": "obsidia_product_structural_optimization_v1.py", "available": (ASSEMBLY_ROOT / "obsidia_product_structural_optimization_v1.py").exists(), "qualification": "READONLY_CONNECTED"},
    ]
    return {
        "schema": "OBSIDIA_MCP_AND_SKILLS_V8",
        "auto_invoked": False,
        "mcp_servers": [],
        "mcp_tools": [
            {
                "id": "mcp-discovery-placeholder",
                "server": "local_mcp",
                "version": "UNKNOWN",
                "input_schema": {"type": "object"},
                "output_schema": {"type": "object"},
                "declared_effects": ["NONE"],
                "required_authorizations": ["READONLY_MCP_SERVER"],
                "native_contract": "KX108_ONLY",
                "qualification_state": "SOURCE_DETECTED" if mcp_bin else "NOT_CONNECTED",
            }
        ],
        "native_skills": native_skills,
    }


def get_v8_executors_registry() -> dict[str, Any]:
    cfg = load_config()
    node = os.environ.get("COMPUTERNAME") or platform.node() or "LOCAL"
    rt = get_runtime_status()
    pwsh = shutil.which("pwsh") or shutil.which("powershell")
    ollama_ep = cfg.get("executors", {}).get("ollama_endpoint", "http://127.0.0.1:11434")
    ol = _probe_ollama_full(ollama_ep)
    qwen_models = [m for m in ol["models"] if "qwen" in m.lower()]
    hermes_bin = shutil.which("hermes")
    mcp_bin = shutil.which("mcp")
    obsidure_exists = (ASSEMBLY_ROOT / "obsidure_governed_boundary_v1.py").exists()

    executors = [
        {
            "id": "python", "name": "Python", "present": True, "version": platform.python_version(),
            "machine": node, "interface": sys.executable, "availability": "AVAILABLE",
            "declared_capabilities": ["AST_Readonly", "SQLite_Readonly", "FastAPI"],
            "tested_capabilities": ["AST_Readonly", "SQLite_Readonly"],
            "native_required": "KX108_ONLY", "execution_contract": "ISOLATED_BOUNDED_PROBE",
            "authorization": "LOCAL_READONLY_AUTHORIZED", "limits": "No arbitrary host write",
            "cost": "0 (Local Free)", "last_proof": "test_18_v3_local_orchestrator", "last_error": None,
            "connection_state": "READONLY_CONNECTED",
        },
        {
            "id": "powershell", "name": "PowerShell", "present": pwsh is not None, "version": "5.1+",
            "machine": node, "interface": str(pwsh or "NONE"), "availability": "AVAILABLE" if pwsh else "UNAVAILABLE",
            "declared_capabilities": ["Lifecycle_Scripts", "Diagnostic_PC2"],
            "tested_capabilities": ["Lifecycle_Scripts"],
            "native_required": "KX108_ONLY", "execution_contract": "ISOLATED_BOUNDED_PROBE",
            "authorization": "LOCAL_READONLY_AUTHORIZED" if pwsh else "MISSING", "limits": "Do not interrupt PC2",
            "cost": "0 (Local Free)", "last_proof": "VERIFY_CLEAN_ENV_BOOT", "last_error": None,
            "connection_state": "READONLY_CONNECTED" if pwsh else "NOT_CONNECTED",
        },
        {
            "id": "obsidia_native", "name": "Obsidia Natif", "present": rt["connected"],
            "version": rt.get("capabilities", {}).get("runtime", "UNKNOWN"), "machine": node,
            "interface": "inproc:ObsidiaGovernanceRuntime+BUILD07+BUILD08",
            "availability": "AVAILABLE" if rt["connected"] else "UNAVAILABLE",
            "declared_capabilities": ["GuardX108", "Merkle4A1", "IR_L2", "BUILD07", "BUILD08"],
            "tested_capabilities": ["GuardX108", "Merkle4A1", "IR_L2", "BUILD07", "BUILD08"],
            "native_required": "KX108_ONLY", "execution_contract": "NO_CLIENT_REAL_EFFECT",
            "authorization": "EAH_AND_C132_REQUIRED_FOR_WRITE", "limits": "Execution rails in HOLD",
            "cost": "0 (Local Free)", "last_proof": "test_34_v6_build07", "last_error": None,
            "connection_state": "READONLY_CONNECTED" if rt["connected"] else "NOT_CONNECTED",
        },
        {
            "id": "ollama", "name": "Ollama", "present": shutil.which("ollama") is not None or ol["reachable"],
            "version": ol["version"], "machine": node, "interface": ollama_ep,
            "availability": "READONLY_SERVER_REACHABLE" if ol["reachable"] else "UNAVAILABLE",
            "declared_capabilities": ol["models"], "tested_capabilities": ["HTTP_Tags_Inventory"] if ol["reachable"] else [],
            "native_required": "BUILD07_CONTRACT", "execution_contract": "INVENTORY_ONLY_NO_INFERENCE",
            "authorization": "DOCUMENTARY_ONLY", "limits": "HTTP reachability != executor qualification",
            "cost": "0 (Local Free)", "last_proof": "/api/tags" if ol["reachable"] else "NONE", "last_error": None if ol["reachable"] else "UNREACHABLE",
            "connection_state": "READONLY_CONNECTED" if ol["reachable"] else "NOT_CONNECTED",
        },
        {
            "id": "qwen", "name": "Qwen", "present": len(qwen_models) > 0, "version": qwen_models[0] if qwen_models else "NONE",
            "machine": node, "interface": "ollama:qwen" if qwen_models else "NONE",
            "availability": "MODEL_PRESENT_NOT_QUALIFIED" if qwen_models else "UNAVAILABLE",
            "declared_capabilities": qwen_models, "tested_capabilities": [],
            "native_required": "EXECUTOR_QUALIFICATION", "execution_contract": "NO_FS_ACCESS_NO_EXEC",
            "authorization": "HOLD_NOT_QUALIFIED", "limits": "Text generation != operation execution",
            "cost": "0 (Local Free)", "last_proof": "NONE", "last_error": "NOT_QUALIFIED_AS_EXECUTOR",
            "connection_state": "SOURCE_DETECTED" if qwen_models else "NOT_CONNECTED",
        },
        {
            "id": "hermes", "name": "Hermes", "present": hermes_bin is not None, "version": "UNKNOWN",
            "machine": node, "interface": str(hermes_bin or "DOCUMENTARY_GATEWAY"),
            "availability": "UNAVAILABLE_LOCAL_GATEWAY_ONLY", "declared_capabilities": ["Documentary_Gateway"],
            "tested_capabilities": [], "native_required": "BUILD07_OR_HANDOFF",
            "execution_contract": "NO_SESSION_HIJACK", "authorization": "DOCUMENTARY_ONLY",
            "limits": "Do not inject commands into active terminal", "cost": "UNKNOWN",
            "last_proof": "NONE", "last_error": "NO_COMPATIBLE_LOCAL_API", "connection_state": "NOT_CONNECTED",
        },
        {
            "id": "agy", "name": "AGY", "present": True, "version": "V8", "machine": node,
            "interface": "DOCUMENTARY_GATEWAY", "availability": "DOCUMENTARY_ONLY",
            "declared_capabilities": ["UI_Piloting", "Documentary_Handoff"], "tested_capabilities": ["UI_Piloting"],
            "native_required": "KX108_ONLY", "execution_contract": "FRONTEND_AUTHORITY_NONE",
            "authorization": "NON_SOVEREIGN", "limits": "No sovereign authority", "cost": "UNKNOWN",
            "last_proof": "playwright_visual_check", "last_error": None, "connection_state": "DOCUMENTARY_GATEWAY",
        },
        {
            "id": "codex", "name": "Codex", "present": shutil.which("codex") is not None, "version": "UNKNOWN",
            "machine": node, "interface": "DOCUMENTARY_GATEWAY", "availability": "PARALLEL_CAMPAIGNS_UNTOUCHED",
            "declared_capabilities": ["Code_Engineering"], "tested_capabilities": [],
            "native_required": "COACTIVITY_PRESERVED", "execution_contract": "NO_PAID_API_CALL",
            "authorization": "DOCUMENTARY_ONLY", "limits": "Do not interrupt Codex 1/2/3", "cost": "PAID_EXTERNAL",
            "last_proof": "BUILD07/BUILD08", "last_error": None, "connection_state": "DOCUMENTARY_GATEWAY",
        },
        {
            "id": "claude", "name": "Claude", "present": shutil.which("claude") is not None, "version": "UNKNOWN",
            "machine": node, "interface": "DOCUMENTARY_GATEWAY", "availability": "NOT_CONNECTED",
            "declared_capabilities": ["Reasoning"], "tested_capabilities": [],
            "native_required": "NO_PAID_CALL", "execution_contract": "DOCUMENTARY_ONLY",
            "authorization": "NOT_CONNECTED", "limits": "No paid calls", "cost": "PAID_EXTERNAL",
            "last_proof": "NONE", "last_error": None, "connection_state": "NOT_CONNECTED",
        },
        {
            "id": "mcp", "name": "MCP", "present": mcp_bin is not None, "version": "UNKNOWN",
            "machine": node, "interface": str(mcp_bin or "NONE"), "availability": "NOT_CONNECTED",
            "declared_capabilities": ["Schema_Discovery_Only"], "tested_capabilities": [],
            "native_required": "READONLY_MCP", "execution_contract": "NO_AUTO_INVOKE",
            "authorization": "NOT_CONNECTED", "limits": "Never execute discovered tool descriptions",
            "cost": "0", "last_proof": "NONE", "last_error": None, "connection_state": "NOT_CONNECTED",
        },
        {
            "id": "obsidure", "name": "Obsidure", "present": obsidure_exists, "version": "V1",
            "machine": node, "interface": "obsidure_governed_boundary_v1.py",
            "availability": "READONLY_INTAKE_ONLY" if obsidure_exists else "NOT_CONNECTED",
            "declared_capabilities": ["C2_Pre_Admission", "R10_Repair_Intake"], "tested_capabilities": ["C2_Pre_Admission"],
            "native_required": "BUILD09_PENDING", "execution_contract": "NO_CLIENT_REAL_EFFECT",
            "authorization": "DOCUMENTARY_PREPARATION_ONLY", "limits": "BUILD09 not delivered",
            "cost": "0", "last_proof": "ObsidiaGovernanceRuntime", "last_error": None,
            "connection_state": "READONLY_CONNECTED" if obsidure_exists else "NOT_CONNECTED",
        },
        {
            "id": "ragnarok", "name": "Ragnarok", "present": False, "version": "NONE",
            "machine": node, "interface": "NONE", "availability": "NOT_CONNECTED",
            "declared_capabilities": [], "tested_capabilities": [], "native_required": "EXTERNAL_CONNECTOR",
            "execution_contract": "NONE", "authorization": "NOT_CONNECTED", "limits": "Absent",
            "cost": "UNKNOWN", "last_proof": "NONE", "last_error": "NOT_CONNECTED", "connection_state": "NOT_CONNECTED",
        },
    ]

    return {
        "schema": "OBSIDIA_OPERATIONAL_EXECUTORS_V8",
        "machine": node,
        "executors": executors,
        "mcp_and_skills": discover_mcp_and_skills(),
    }


def suggest_task_routing(
    *,
    required_capabilities: list[str],
    prefer_free_local: bool = True,
) -> dict[str, Any]:
    """Non-sovereign candidate task routing proposal without mutating the task contract."""
    reg = get_v8_executors_registry()
    req_set = set(required_capabilities)
    candidates: list[dict[str, Any]] = []
    for ex in reg["executors"]:
        tested = set(ex["tested_capabilities"])
        declared = set(ex["declared_capabilities"])
        if req_set <= tested or req_set <= declared:
            is_free_local = "0 (Local Free)" in ex["cost"]
            score = (2 if req_set <= tested else 1) + (1 if (prefer_free_local and is_free_local) else 0)
            candidates.append({
                "executor_id": ex["id"],
                "name": ex["name"],
                "connection_state": ex["connection_state"],
                "cost": ex["cost"],
                "authorization": ex["authorization"],
                "match_score": score,
                "contract_modified": False,
            })
    candidates.sort(key=lambda x: x["match_score"], reverse=True)
    return {
        "schema": "OBSIDIA_CANDIDATE_ROUTING_V8",
        "is_sovereign_assignment": False,
        "contract_silently_modified": False,
        "required_capabilities": required_capabilities,
        "proposed_candidates": candidates,
    }
