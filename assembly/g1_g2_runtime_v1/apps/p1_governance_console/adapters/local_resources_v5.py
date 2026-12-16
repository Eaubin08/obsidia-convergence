"""Layer 3: Local Resource Connection Registry (V5 Section 8).

Checks Python, PowerShell, Obsidia Native, Ollama (inventory only, no download
or costly inference), Qwen (model presence != executor qualification), Hermes
(without interfering with active sessions), and local MCP (discovery only).
"""
from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
import urllib.request
from typing import Any

from ..config.console_config import load_config
from .native_runtime_adapter import get_runtime_status


def _probe_ollama_inventory(endpoint: str) -> tuple[bool, list[str]]:
    if not endpoint:
        return False, []
    try:
        with urllib.request.urlopen(endpoint.rstrip("/") + "/api/tags", timeout=0.35) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8"))
                return True, [m.get("name", "") for m in data.get("models", []) if isinstance(m, dict)]
    except Exception:
        pass
    return False, []


def inspect_local_resources() -> dict[str, Any]:
    cfg = load_config()
    node = os.environ.get("COMPUTERNAME") or platform.node() or "LOCAL"
    rt = get_runtime_status()

    pwsh_bin = shutil.which("pwsh") or shutil.which("powershell")
    ps_version = "UNKNOWN"
    if pwsh_bin:
        try:
            ps_version = subprocess.check_output(
                [pwsh_bin, "-NoProfile", "-Command", "$PSVersionTable.PSVersion.ToString()"],
                text=True, timeout=3, stderr=subprocess.DEVNULL,
            ).strip()
        except Exception:
            ps_version = "DETECTED"

    ollama_endpoint = cfg.get("executors", {}).get("ollama_endpoint", "http://127.0.0.1:11434")
    ollama_up, ollama_models = _probe_ollama_inventory(ollama_endpoint)
    qwen_models = [m for m in ollama_models if "qwen" in m.lower()]
    hermes_bin = shutil.which("hermes")
    mcp_bin = shutil.which("mcp")

    resources = [
        {
            "id": "RES-PYTHON",
            "name": "Python",
            "exists": True,
            "available": True,
            "interface": sys.executable,
            "capabilities": ["AST_Readonly", "SQLite_Readonly", "FastAPI"],
            "restrictions": "Read-only & isolated temp tasks only",
            "machine": node,
            "version": platform.python_version(),
            "required_authorizations": ["LOCAL_USER_PROCESS"],
            "connection_state": "READONLY_CONNECTED",
            "visual_badge": "Connecté en lecture seule",
        },
        {
            "id": "RES-POWERSHELL",
            "name": "PowerShell",
            "exists": pwsh_bin is not None,
            "available": pwsh_bin is not None,
            "interface": str(pwsh_bin or "NONE"),
            "capabilities": ["Console_Lifecycle", "Manifest_Import_Export"],
            "restrictions": "No Brody PC2 interruption",
            "machine": node,
            "version": ps_version,
            "required_authorizations": ["LOCAL_EXECUTION_POLICY"],
            "connection_state": "READONLY_CONNECTED" if pwsh_bin else "NOT_CONNECTED",
            "visual_badge": "Connecté en lecture seule" if pwsh_bin else "Non raccordé",
        },
        {
            "id": "RES-OBSIDIA-NATIVE",
            "name": "Obsidia Natif",
            "exists": rt["connected"],
            "available": rt["connected"],
            "interface": "inproc:ObsidiaGovernanceRuntime",
            "capabilities": ["GuardX108_Advisory", "Merkle_4A1", "IR_L2"],
            "restrictions": "KX108_ONLY; execution rails in HOLD",
            "machine": node,
            "version": rt.get("capabilities", {}).get("runtime", "UNKNOWN"),
            "required_authorizations": ["KX108_SOVEREIGN_GATE_FOR_WRITE"],
            "connection_state": "READONLY_CONNECTED" if rt["connected"] else "NOT_CONNECTED",
            "visual_badge": "Connecté en lecture seule" if rt["connected"] else "Non raccordé",
        },
        {
            "id": "RES-OLLAMA",
            "name": "Ollama",
            "exists": shutil.which("ollama") is not None or ollama_up,
            "available": ollama_up,
            "interface": ollama_endpoint,
            "capabilities": ollama_models or ["Inventory_Only"],
            "restrictions": "Inventory only; no model download, no costly inference",
            "machine": node,
            "version": "LOCAL_HTTP_API" if ollama_up else "UNKNOWN",
            "required_authorizations": ["LOCAL_OLLAMA_DAEMON"],
            "connection_state": "READONLY_CONNECTED" if ollama_up else "NOT_CONNECTED",
            "visual_badge": "Connecté en lecture seule" if ollama_up else "Non raccordé",
        },
        {
            "id": "RES-QWEN",
            "name": "Qwen",
            "exists": len(qwen_models) > 0,
            "available": False,
            "interface": "ollama:qwen" if qwen_models else "NONE",
            "capabilities": qwen_models,
            "restrictions": "Model presence != executor qualification",
            "machine": node,
            "version": qwen_models[0] if qwen_models else "NONE",
            "required_authorizations": ["EXECUTOR_QUALIFICATION_REQUIRED"],
            "connection_state": "SOURCE_DETECTED" if qwen_models else "NOT_CONNECTED",
            "visual_badge": "En attente de qualification" if qwen_models else "Non raccordé",
        },
        {
            "id": "RES-HERMES",
            "name": "Hermes",
            "exists": hermes_bin is not None,
            "available": False,
            "interface": str(hermes_bin or "TERMINAL_GATEWAY_ONLY"),
            "capabilities": ["Documentary_Gateway"],
            "restrictions": "Do not interfere with active Hermes sessions",
            "machine": node,
            "version": "UNKNOWN",
            "required_authorizations": ["BUILD07_OR_EXPLICIT_HANDOFF"],
            "connection_state": "NOT_CONNECTED",
            "visual_badge": "Non raccordé",
        },
        {
            "id": "RES-MCP-LOCAL",
            "name": "MCP Local",
            "exists": mcp_bin is not None,
            "available": False,
            "interface": str(mcp_bin or "NONE"),
            "capabilities": ["Schema_Discovery_Only"],
            "restrictions": "No mutating tool invocation",
            "machine": node,
            "version": "UNKNOWN",
            "required_authorizations": ["READONLY_MCP_SERVER"],
            "connection_state": "NOT_CONNECTED",
            "visual_badge": "Non raccordé",
        },
    ]

    return {
        "schema": "OBSIDIA_LOCAL_RESOURCES_V5",
        "machine": node,
        "build07_execution_hold": True,
        "resources": resources,
    }
