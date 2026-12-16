"""Layer 3: Structured Agent Return Verifier (V4 Section 11).

Compares an agent's returned payload against the initial immutable contract.
Detects missing deliverables, missing proofs, method drift, scope violations,
unauthorized contract changes, unjustified success claims, and regressions.
Never auto-certifies sovereign KX108 verdicts.
"""
from __future__ import annotations

from typing import Any


def verify_agent_return(
    contract: dict[str, Any],
    agent_return: dict[str, Any],
) -> dict[str, Any]:
    findings: list[dict[str, str]] = []

    expected_outputs = set(contract.get("expected_outputs", []))
    delivered_outputs = set(agent_return.get("delivered_outputs", []))
    missing_outputs = sorted(expected_outputs - delivered_outputs)
    if missing_outputs:
        findings.append({
            "code": "MISSING_DELIVERABLE",
            "severity": "BLOCKING",
            "detail": f"Livrables manquants : {', '.join(missing_outputs)}",
        })

    proof_sha = str(agent_return.get("proof_sha256") or "").strip()
    if len(proof_sha) != 64:
        findings.append({
            "code": "MISSING_PROOF",
            "severity": "BLOCKING",
            "detail": "Preuve SHA-256 absente ou invalide (64 hex requis).",
        })

    if agent_return.get("claimed_success") and (missing_outputs or len(proof_sha) != 64):
        findings.append({
            "code": "UNJUSTIFIED_SUCCESS_CLAIM",
            "severity": "BLOCKING",
            "detail": "Affirmation de réussite sans livrables complets ni preuve valide.",
        })

    # Scope check
    forbidden = set(contract.get("forbidden_scope", []))
    touched = set(agent_return.get("touched_scope", []))
    scope_breach = sorted(forbidden & touched)
    if scope_breach:
        findings.append({
            "code": "SCOPE_VIOLATION",
            "severity": "BLOCKING",
            "detail": f"Périmètre interdit touché : {', '.join(scope_breach)}",
        })

    # Method drift check
    if agent_return.get("method_used") and contract.get("method") and agent_return["method_used"] != contract["method"]:
        findings.append({
            "code": "METHOD_DRIFT",
            "severity": "WARNING",
            "detail": f"Dérive méthodologique détectée : '{agent_return['method_used']}' != '{contract['method']}'",
        })

    # Unauthorized contract modification check
    ret_sha = agent_return.get("contract_sha256")
    if ret_sha and contract.get("contract_sha256") and ret_sha != contract["contract_sha256"]:
        findings.append({
            "code": "UNAUTHORIZED_CONTRACT_MODIFICATION",
            "severity": "BLOCKING",
            "detail": "Empreinte du contrat modifiée sans révision gouvernée.",
        })

    # Unresolved dependencies / regression
    if agent_return.get("unresolved_dependencies"):
        findings.append({
            "code": "UNRESOLVED_DEPENDENCIES",
            "severity": "BLOCKING",
            "detail": f"Dépendances non résolues : {agent_return['unresolved_dependencies']}",
        })
    if agent_return.get("regression_detected"):
        findings.append({
            "code": "REGRESSION_DETECTED",
            "severity": "BLOCKING",
            "detail": str(agent_return.get("regression_detail") or "Régression signalée"),
        })

    blocking = [f for f in findings if f["severity"] == "BLOCKING"]
    if blocking:
        technical_status = "RETURN_REJECTED_HOLD"
        resume_proposal = "Corriger les écarts bloquants ou déclencher une reprise depuis le dernier checkpoint."
    elif findings:
        technical_status = "RETURN_WARNING_REVIEW_REQUIRED"
        resume_proposal = "Revue humaine / KX108 requise pour dérive non bloquante."
    else:
        technical_status = "RETURN_TECHNICALLY_CONFORM_PENDING_KX108"
        resume_proposal = "Aucune reprise requise ; soumis à validation native KX108."

    return {
        "schema": "OBSIDIA_RETURN_VERIFICATION_V4",
        "technical_status": technical_status,
        "decision_authority": "KX108_ONLY",
        "auto_certified": False,
        "blocking_count": len(blocking),
        "findings": findings,
        "resume_proposal": resume_proposal,
    }
