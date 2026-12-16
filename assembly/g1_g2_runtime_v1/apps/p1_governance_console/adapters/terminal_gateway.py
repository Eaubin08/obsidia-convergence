"""Layer 3: Documentary Gateway for External Terminals & Agents (V5 Section 7).

Supports AGY, Codex, Claude, Hermes, and other declared executors without
interrupting or taking control of their active sessions.
Distinguishes the 6 technical tracking states (never sovereign KX108 verdicts).
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any

from .return_verifier import verify_agent_return

GATEWAY_TRACKING_STATES = (
    "INSTRUCTION_PREPARED",
    "INSTRUCTION_EXPORTED",
    "EXTERNAL_TRANSMISSION_DECLARED",
    "RETURN_IMPORTED",
    "RETURN_CHECKED",
    "NATIVE_VALIDATION_REQUIRED",
)


def _sha256(obj: Any) -> str:
    raw = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def build_candidate_instruction(
    *,
    project_id: str,
    mission_id: str,
    task_id: str,
    contract_version: int,
    contract_sha256: str,
    agent_target: str,
    objective: str,
    constraints: list[str] | None = None,
    expected_outputs: list[str] | None = None,
) -> dict[str, Any]:
    body = {
        "schema": "OBSIDIA_TERMINAL_INSTRUCTION_V5",
        "project_id": project_id,
        "mission_id": mission_id,
        "task_id": task_id,
        "contract_version": contract_version,
        "contract_sha256": contract_sha256,
        "agent_target": agent_target,
        "objective": objective,
        "constraints": constraints or ["KX108_ONLY", "READONLY_UNLESS_AUTHORIZED", "NO_SILENT_CONTRACT_EDIT"],
        "expected_outputs": expected_outputs or ["structured_result", "proof_sha256"],
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    sha = _sha256(body)
    txt = (
        f"# OBSIDIA P1 INSTRUCTION CANDIDATE\n"
        f"Project: {project_id} | Mission: {mission_id} | Task: {task_id}\n"
        f"Contract: v{contract_version} ({contract_sha256})\n"
        f"Target Agent: {agent_target}\n"
        f"Objective: {objective}\n"
        f"Constraints: {', '.join(body['constraints'])}\n"
        f"Expected Outputs: {', '.join(body['expected_outputs'])}\n"
        f"Instruction SHA-256: {sha}\n"
    )
    return {
        "project_id": project_id,
        "mission_id": mission_id,
        "task_id": task_id,
        "agent_target": agent_target,
        "tracking_state": "INSTRUCTION_PREPARED",
        "agent_activated": False,
        "auto_transmitted": False,
        "instruction_sha256": sha,
        "instruction_json": body,
        "instruction_txt": txt,
    }


def compare_instruction_and_return(handoff: dict[str, Any], returned_payload: dict[str, Any]) -> dict[str, Any]:
    instr = handoff.get("instruction_json", {})
    contract_proxy = {
        "task_id": instr.get("task_id", ""),
        "contract_sha256": instr.get("contract_sha256", ""),
        "expected_outputs": instr.get("expected_outputs", ["structured_result", "proof_sha256"]),
        "forbidden_scope": ["sovereign_mutation"],
    }
    verification = verify_agent_return(contract_proxy, returned_payload)
    next_state = "NATIVE_VALIDATION_REQUIRED" if verification["blocking_count"] == 0 else "RETURN_CHECKED"

    resume_txt = ""
    if verification["blocking_count"] > 0:
        missing = "; ".join(f["detail"] for f in verification["findings"])
        resume_txt = (
            f"# INSTRUCTION DE REPRISE ({handoff.get('handoff_id')})\n"
            f"Mission: {instr.get('mission_id')} | Task: {instr.get('task_id')}\n"
            f"Éléments manquants / bloquants à corriger : {missing}\n"
        )

    return {
        "tracking_state": next_state,
        "is_sovereign_verdict": False,
        "decision_authority": "KX108_ONLY",
        "verification": verification,
        "resume_instruction_txt": resume_txt,
    }
