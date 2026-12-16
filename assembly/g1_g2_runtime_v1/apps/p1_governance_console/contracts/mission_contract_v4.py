"""Agent-independent versioned mission & task contracts and event schemas (V4 Sections 5 & 7)."""
from __future__ import annotations

import hashlib
import json
from typing import Any


AVAILABILITY_LEVELS = (
    "Interface construite",
    "Adaptateur détecté",
    "Adaptateur connecté",
    "Exécution isolée démontrée",
    "Capacité native disponible",
    "Autorisation manquante",
    "Fonctionnalité non construite",
)

EXECUTION_EVENT_STAGES = (
    "DEMANDE_EXECUTION",
    "RECEPTION",
    "DEMARRAGE",
    "INTERRUPTION",
    "CHECKPOINT",
    "REPRISE",
    "RETOUR",
    "VERIFICATION",
    "CLOTURE",
)

PROTECTED_CONTRACT_FIELDS = (
    "objective",
    "authorized_scope",
    "forbidden_scope",
    "conservation_requirements",
    "acceptance_criteria",
    "execution_constraints",
)


def compute_contract_sha256(contract_body: dict[str, Any]) -> str:
    clean = {k: v for k, v in contract_body.items() if k != "contract_sha256"}
    raw = json.dumps(clean, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def build_task_contract(
    *,
    mission_id: str,
    task_id: str,
    contract_version: int = 1,
    objective: str,
    authorized_scope: list[str] | None = None,
    forbidden_scope: list[str] | None = None,
    inputs: list[str] | None = None,
    expected_outputs: list[str] | None = None,
    conservation_requirements: list[str] | None = None,
    acceptance_criteria: list[str] | None = None,
    required_capabilities: list[str] | None = None,
    dependencies: list[str] | None = None,
    execution_constraints: list[str] | None = None,
    stop_conditions: list[str] | None = None,
    checkpoint_policy: str = "CHECKPOINT_BEFORE_SUBSTITUTION_AND_AFTER_STAGE",
    substitution_policy: str = "PRESERVE_CONTRACT_SHA256_ON_SUBSTITUTION",
) -> dict[str, Any]:
    body: dict[str, Any] = {
        "schema": "OBSIDIA_TASK_CONTRACT_V4",
        "mission_id": mission_id,
        "task_id": task_id,
        "contract_version": int(contract_version),
        "objective": objective,
        "authorized_scope": authorized_scope or ["isolated_readonly_scope"],
        "forbidden_scope": forbidden_scope or ["sovereign_mutation", "brody_real_sources", "codex_active_files"],
        "inputs": inputs or [],
        "expected_outputs": expected_outputs or ["structured_result", "proof_sha256"],
        "conservation_requirements": conservation_requirements or ["NO_SILENT_DROP", "PROVENANCE_PRESERVED"],
        "acceptance_criteria": acceptance_criteria or ["proof_sha256_present", "scope_respected"],
        "required_capabilities": required_capabilities or ["READONLY_INSPECT"],
        "dependencies": dependencies or [],
        "execution_constraints": execution_constraints or ["KX108_ONLY", "NO_PAID_CLOUD_REQUIRED"],
        "stop_conditions": stop_conditions or ["UNAUTHORIZED_SCOPE_ATTEMPT", "MISSING_PROOF"],
        "checkpoint_policy": checkpoint_policy,
        "substitution_policy": substitution_policy,
        "decision_authority": "KX108_ONLY",
    }
    body["contract_sha256"] = compute_contract_sha256(body)
    return body


def diff_contract_revisions(old_contract: dict[str, Any], new_contract: dict[str, Any]) -> dict[str, Any]:
    all_keys = sorted(set(old_contract.keys()) | set(new_contract.keys()))
    changes: list[dict[str, Any]] = []
    protected_changed: list[str] = []
    for k in all_keys:
        if k in {"contract_version", "contract_sha256"}:
            continue
        v_old = old_contract.get(k)
        v_new = new_contract.get(k)
        if v_old != v_new:
            is_protected = k in PROTECTED_CONTRACT_FIELDS
            if is_protected:
                protected_changed.append(k)
            changes.append({"field": k, "old": v_old, "new": v_new, "protected": is_protected})
    return {
        "old_version": old_contract.get("contract_version"),
        "new_version": new_contract.get("contract_version"),
        "old_sha256": old_contract.get("contract_sha256"),
        "new_sha256": new_contract.get("contract_sha256"),
        "protected_fields_changed": protected_changed,
        "changes": changes,
    }
