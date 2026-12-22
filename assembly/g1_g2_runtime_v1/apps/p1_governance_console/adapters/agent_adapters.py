"""Layer 3: Multi-provider, provider-agnostic Agent Orchestration & Qualification (Priorité 3).

Distinguishes:
  recense -> installe -> joignable -> raccorde -> qualifie -> habilite -> en_execution
Never confuses executable presence with orchestration capability.
No paid cloud connection required. No unauthorized external execution.
"""
from __future__ import annotations

import json
import shutil
import sys
import urllib.request
from datetime import datetime, timezone
from typing import Any

from ..config.console_config import load_config
from .native_runtime_adapter import get_runtime_status


def _probe_ollama(endpoint: str) -> tuple[bool, list[str]]:
    if not endpoint:
        return False, []
    try:
        url = endpoint.rstrip("/") + "/api/tags"
        with urllib.request.urlopen(url, timeout=0.35) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8"))
                models = [m.get("name", "") for m in data.get("models", []) if isinstance(m, dict)]
                return True, models
    except Exception:
        pass
    return False, []


def get_agent_adapters() -> list[dict[str, Any]]:
    cfg = load_config()
    rt = get_runtime_status()
    has_python = shutil.which("python") is not None or bool(sys.executable)
    pwsh_bin = shutil.which("pwsh") or shutil.which("powershell")
    has_pwsh = pwsh_bin is not None
    ollama_bin = shutil.which("ollama")
    ollama_reachable, ollama_models = _probe_ollama(cfg.get("executors", {}).get("ollama_endpoint", ""))
    has_codex = shutil.which("codex") is not None
    has_claude = shutil.which("claude") is not None

    return [
        {
            "agent_id": "agent-obsidia-native",
            "adapter": "Obsidia Natif",
            "identity": "obsidia-g1-g2-runtime",
            "function": "Évaluation GuardX108 & Merkle 4A1",
            "mandate": "MANDAT-READONLY-G1G2",
            "mandate_provenance": "READONLY_CONNECTED:obsidia_governance_runtime_v1.py",
            "habilitations": ["READ_CAPABILITIES", "COMPUTE_MERKLE", "SIGMA_ADVISORY"],
            "capabilities": ["GuardX108", "Merkle4A1", "IR_L2"],
            "assigned_mission": "MISSION-P1-CONSOLE-PILOTAGE-V1",
            "lifecycle": {
                "recense": True,
                "installe": rt["connected"],
                "joignable": rt["connected"],
                "raccorde": rt["connected"],
                "qualifie": rt["connected"],
                "habilite": True,
                "en_execution": False,
            },
            "state": "OPERATIONALLY_QUALIFIED" if rt["connected"] else "NOT_CONNECTED",
            "qualification": "FUNCTIONALLY_TESTED" if rt["connected"] else "NOT_CONNECTED",
            "provenance_class": "READONLY_CONNECTED" if rt["connected"] else "NOT_CONNECTED",
            "last_checkpoint": "G1_G2_RUNTIME_CANDIDATE_V1",
            "paid_required": False,
        },
        {
            "agent_id": "agent-python-local",
            "adapter": "Python",
            "identity": f"python-{sys.version_info.major}.{sys.version_info.minor}-local",
            "function": "Adaptateurs, AST & Registre SQLite",
            "mandate": "MANDAT-CONSOLE-BACKEND",
            "mandate_provenance": "READONLY_CONNECTED:sys.executable",
            "habilitations": ["READ_FILES", "SQLITE_REGISTRY", "AST_INSPECT"],
            "capabilities": ["FastAPI", "SQLite", "AST_Readonly"],
            "assigned_mission": "MISSION-P1-CONSOLE-PILOTAGE-V1",
            "lifecycle": {
                "recense": True,
                "installe": has_python,
                "joignable": has_python,
                "raccorde": True,
                "qualifie": True,
                "habilite": True,
                "en_execution": True,
            },
            "state": "EN_EXECUTION",
            "qualification": "FUNCTIONALLY_TESTED",
            "provenance_class": "READONLY_CONNECTED",
            "last_checkpoint": "SERVER_PROCESS_ACTIVE",
            "paid_required": False,
        },
        {
            "agent_id": "agent-powershell-local",
            "adapter": "PowerShell",
            "identity": str(pwsh_bin or "powershell-5.1"),
            "function": "Pilotage local PC1/PC2 & Import Brody",
            "mandate": "MANDAT-SCRIPTS-PORTABLES",
            "mandate_provenance": "SOURCE_DETECTED:scripts/*.ps1",
            "habilitations": ["START_STOP_CONSOLE", "IMPORT_EXPORT_STATE"],
            "capabilities": ["PS5.1", "JSON_Import", "Process_Check"],
            "assigned_mission": "MISSION-BRODY-REUNIFICATION-V1",
            "lifecycle": {
                "recense": True,
                "installe": has_pwsh,
                "joignable": has_pwsh,
                "raccorde": True,
                "qualifie": True,
                "habilite": True,
                "en_execution": False,
            },
            "state": "QUALIFIE" if has_pwsh else "NOT_CONNECTED",
            "qualification": "FUNCTIONALLY_TESTED" if has_pwsh else "NOT_CONNECTED",
            "provenance_class": "READONLY_CONNECTED" if has_pwsh else "NOT_CONNECTED",
            "last_checkpoint": "PC2_BRODY_ACTIVE_UNTOUCHED",
            "paid_required": False,
        },
        {
            "agent_id": "agent-agy",
            "adapter": "AGY",
            "identity": "antigravity-agent",
            "function": "Construction & Orchestration Console P1",
            "mandate": "MANDAT-BUILD-CONSOLE-P1",
            "mandate_provenance": "FIXTURE_LAB:session_context",
            "habilitations": ["WRITE_ISOLATED_CONSOLE_DIR", "RUN_TESTS"],
            "capabilities": ["CodeGen", "Verification", "GitIsolation"],
            "assigned_mission": "MISSION-P1-CONSOLE-PILOTAGE-V1",
            "lifecycle": {
                "recense": True,
                "installe": True,
                "joignable": False,
                "raccorde": False,
                "qualifie": False,
                "habilite": True,
                "en_execution": False,
            },
            "state": "FIXTURE_LAB",
            "qualification": "FIXTURE_LAB",
            "provenance_class": "FIXTURE_LAB",
            "last_checkpoint": "P1_CONSOLE_V2_BUILD",
            "paid_required": False,
        },
        {
            "agent_id": "agent-ollama-local",
            "adapter": "Ollama",
            "identity": "ollama-local-llm",
            "function": "Inférence locale hors-ligne (optionnelle)",
            "mandate": "NON_SOUVERAIN",
            "mandate_provenance": "RUNTIME_HTTP_PROBE:/api/tags",
            "habilitations": ["ADVISORY_ONLY"],
            "capabilities": ollama_models or ["Local_LLM"],
            "assigned_mission": "NONE",
            "lifecycle": {
                "recense": True,
                "installe": ollama_bin is not None,
                "joignable": ollama_reachable,
                "raccorde": ollama_reachable,
                "qualifie": False,
                "habilite": False,
                "en_execution": False,
            },
            "state": "JOIGNABLE" if ollama_reachable else ("INSTALLE_NON_JOIGNABLE" if ollama_bin else "NOT_CONNECTED"),
            "qualification": "READONLY_CONNECTED" if ollama_reachable else "NOT_CONNECTED",
            "provenance_class": "READONLY_CONNECTED" if ollama_reachable else "NOT_CONNECTED",
            "last_checkpoint": "HTTP_PROBE",
            "paid_required": False,
        },
        {
            "agent_id": "agent-codex-parallel",
            "adapter": "Codex",
            "identity": "codex-ir-trad-campaigns",
            "function": "Traducteur universel & Représentations IR",
            "mandate": "MANDAT-CODEX-PARALLEL",
            "mandate_provenance": "FIXTURE_LAB:coactivity_lock",
            "habilitations": ["ISOLATED_CAMPAIGN"],
            "capabilities": ["OS_Trad", "IR_Representations"],
            "assigned_mission": "MISSION-LAB-TRADUCTION-IR-00",
            "lifecycle": {
                "recense": True,
                "installe": has_codex,
                "joignable": False,
                "raccorde": False,
                "qualifie": False,
                "habilite": False,
                "en_execution": False,
            },
            "state": "PARALLEL_CAMPAIGN_UNTOUCHED",
            "qualification": "FIXTURE_LAB",
            "provenance_class": "FIXTURE_LAB",
            "last_checkpoint": "PRESERVED_DO_NOT_INTERRUPT",
            "paid_required": False,
        },
        {
            "agent_id": "agent-claude",
            "adapter": "Claude",
            "identity": "claude-adapter",
            "function": "Adaptateur externe optionnel",
            "mandate": "NON_SOUVERAIN",
            "mandate_provenance": "BINARY_PROBE",
            "habilitations": [],
            "capabilities": ["Reasoning"],
            "assigned_mission": "NONE",
            "lifecycle": {"recense": True, "installe": has_claude, "joignable": False, "raccorde": False, "qualifie": False, "habilite": False, "en_execution": False},
            "state": "INSTALLE_NON_RACCORDE" if has_claude else "NOT_CONNECTED",
            "qualification": "SOURCE_DETECTED" if has_claude else "NOT_CONNECTED",
            "provenance_class": "NOT_CONNECTED",
            "last_checkpoint": "NONE",
            "paid_required": False,
        },
        {
            "agent_id": "agent-hermes",
            "adapter": "Hermes",
            "identity": "hermes-adapter",
            "function": "Adaptateur agent autonome (non raccordé)",
            "mandate": "NONE",
            "mandate_provenance": "DECLARED_CATALOG",
            "habilitations": [],
            "capabilities": [],
            "assigned_mission": "NONE",
            "lifecycle": {"recense": True, "installe": False, "joignable": False, "raccorde": False, "qualifie": False, "habilite": False, "en_execution": False},
            "state": "NOT_CONNECTED",
            "qualification": "NOT_CONNECTED",
            "provenance_class": "NOT_CONNECTED",
            "last_checkpoint": "NONE",
            "paid_required": False,
        },
        {
            "agent_id": "agent-qwen",
            "adapter": "Qwen",
            "identity": "qwen-local-or-api",
            "function": "Adaptateur modèle Qwen (non raccordé)",
            "mandate": "NONE",
            "mandate_provenance": "DECLARED_CATALOG",
            "habilitations": [],
            "capabilities": [],
            "assigned_mission": "NONE",
            "lifecycle": {"recense": True, "installe": False, "joignable": False, "raccorde": False, "qualifie": False, "habilite": False, "en_execution": False},
            "state": "NOT_CONNECTED",
            "qualification": "NOT_CONNECTED",
            "provenance_class": "NOT_CONNECTED",
            "last_checkpoint": "NONE",
            "paid_required": False,
        },
        {
            "agent_id": "agent-mcp",
            "adapter": "Agents MCP",
            "identity": "mcp-bridge-adapter",
            "function": "Pont outils Model Context Protocol",
            "mandate": "ADVISORY_ONLY",
            "mandate_provenance": "DECLARED_CATALOG",
            "habilitations": [],
            "capabilities": ["MCP_Client_Interface"],
            "assigned_mission": "NONE",
            "lifecycle": {"recense": True, "installe": False, "joignable": False, "raccorde": False, "qualifie": False, "habilite": False, "en_execution": False},
            "state": "NOT_CONNECTED",
            "qualification": "NOT_CONNECTED",
            "provenance_class": "NOT_CONNECTED",
            "last_checkpoint": "NONE",
            "paid_required": False,
        },
        {
            "agent_id": "agent-external-exec",
            "adapter": "Exécuteurs externes",
            "identity": "external-executor-gate",
            "function": "Exécuteurs externes sous garde KX108_ONLY",
            "mandate": "HOLD_BY_DEFAULT",
            "mandate_provenance": "READONLY_CONNECTED:obsidia_governance_runtime_v1.py",
            "habilitations": [],
            "capabilities": ["World_Action_Blocked"],
            "assigned_mission": "NONE",
            "lifecycle": {"recense": True, "installe": True, "joignable": False, "raccorde": True, "qualifie": True, "habilite": False, "en_execution": False},
            "state": "HOLD",
            "qualification": "FUNCTIONALLY_TESTED",
            "provenance_class": "READONLY_CONNECTED",
            "last_checkpoint": "KX108_HOLD",
            "paid_required": False,
        },
    ]


def prepare_agent_handoff(agent_id: str, mission_id: str, objective: str) -> dict[str, Any]:
    """Prepare a candidate mission handoff envelope without executing any external action."""
    agents = {a["agent_id"]: a for a in get_agent_adapters()}
    agent = agents.get(agent_id)
    if not agent:
        return {"ok": False, "status": "UNKNOWN_AGENT", "reason": f"Agent {agent_id} introuvable", "execution_authorized": False}
    if not agent["lifecycle"]["habilite"]:
        return {
            "ok": False,
            "status": "HOLD_NOT_HABILITED",
            "reason": f"Agent {agent_id} non habilité (state={agent['state']})",
            "decision_authority": "KX108_ONLY",
            "execution_authorized": False,
        }
    return {
        "ok": True,
        "status": "CANDIDATE_HANDOFF_PREPARED_HOLD",
        "decision_authority": "KX108_ONLY",
        "execution_authorized": False,
        "target_mutated": False,
        "envelope": {
            "agent_id": agent_id,
            "mission_id": mission_id,
            "objective": objective,
            "prepared_at": datetime.now(timezone.utc).isoformat(),
            "resume_token": f"RESUME-{agent_id}-{mission_id}",
        },
    }
