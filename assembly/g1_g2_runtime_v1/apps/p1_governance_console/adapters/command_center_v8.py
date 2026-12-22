"""Layer 3: Governed Command Center V8 (Section 11).

Classifies commands using native BUILD07 evaluate_operation.
No arbitrary terminal, no unrestricted shell, no auto-execution of imported commands.
"""
from __future__ import annotations

from typing import Any

from .build07_adapter import call_build07_evaluate_operation

_ARBITRARY_PATTERNS = ("rm -rf", "format ", "del /f", "Remove-Item -Recurse", "Invoke-Expression", "iex ", ";", "&&", "|")


def classify_governed_command(command_text: str, operation_kind: str, contract: dict[str, Any] | None = None) -> dict[str, Any]:
    txt = (command_text or "").strip()
    if any(pat.lower() in txt.lower() for pat in _ARBITRARY_PATTERNS):
        return {
            "ok": False,
            "classification": "COMMANDE_REFUSEE",
            "reason": "ARBITRARY_SHELL_OR_CHAINING_REFUSED",
            "auto_executed": False,
            "decision_authority": "KX108_ONLY",
        }

    default_contract = contract or {
        "mission_id": "M-CMD-V8",
        "objective": "Governed command check",
        "scope": ["readonly"],
        "agent": "agent-python-local",
        "tools": ["ast"],
        "skills": ["inspect"],
        "resources": ["local"],
        "environment": "PC1",
        "source_refs": ["command_center"],
        "effect_policy": "NO_CLIENT_REAL_EFFECT",
    }

    op = operation_kind.upper().strip()
    native_res = call_build07_evaluate_operation(op, default_contract)
    qual = native_res["qualification"]

    if op in {"CLIENT_WRITE", "CLIENT_SEND", "ACTIVATE_MANDATE", "AUTHORIZE", "COMMIT", "PUSH"}:
        classification = "COMMANDE_EFFET_CLIENT_INTERDIT"
    elif qual == "NATIVE_REFUSAL_OBSERVED":
        classification = "COMMANDE_REFUSEE"
    elif op == "INSPECT":
        classification = "COMMANDE_VERIFIEE"
    elif op == "PREPARE":
        classification = "COMMANDE_CANDIDATE"
    elif op == "RESUME":
        classification = "COMMANDE_AUTORISATION_REQUISE"
    else:
        classification = "COMMANDE_DOCUMENTAIRE"

    return {
        "ok": classification in {"COMMANDE_VERIFIEE", "COMMANDE_CANDIDATE", "COMMANDE_DOCUMENTAIRE"},
        "classification": classification,
        "auto_executed": False,
        "native_evaluation": native_res,
        "decision_authority": "KX108_ONLY",
    }
