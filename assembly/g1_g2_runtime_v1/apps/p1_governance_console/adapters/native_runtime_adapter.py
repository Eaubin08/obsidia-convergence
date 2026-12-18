"""Layer 3: Read-only adapter to native Obsidia G1/G2 Governance Runtime."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from ..config.console_config import ASSEMBLY_ROOT


def _ensure_assembly_path() -> None:
    root_str = str(ASSEMBLY_ROOT)
    if root_str not in sys.path:
        sys.path.insert(0, root_str)


def get_runtime_status() -> dict[str, Any]:
    """Query native ObsidiaGovernanceRuntime.capabilities() read-only."""
    _ensure_assembly_path()
    try:
        from obsidia_governance_runtime_v1 import get_runtime
        rt = get_runtime()
        caps = rt.capabilities()
        return {
            "connected": True,
            "provenance_class": "REAL_NATIVE",
            "capabilities": caps,
        }
    except Exception as exc:
        return {
            "connected": False,
            "provenance_class": "NOT_CONNECTED",
            "error": str(exc),
            "capabilities": {
                "decision_authority": "KX108_ONLY",
                "target_mutated": False,
                "status": "RUNTIME_UNAVAILABLE",
            },
        }


def get_sigma_descriptor() -> dict[str, Any]:
    """Inspect native Sigma registry descriptor read-only."""
    _ensure_assembly_path()
    try:
        from sigma_registry_descriptor_v1 import inspect_sigma_registry_descriptor
        data = inspect_sigma_registry_descriptor()
        return {"connected": True, "provenance_class": "REAL_NATIVE", "descriptor": data}
    except Exception as exc:
        return {"connected": False, "provenance_class": "NOT_CONNECTED", "error": str(exc)}


def compute_merkle_readonly(digests: list[str]) -> dict[str, Any]:
    """Compute Merkle root using native proofs/audit_merkle_readonly_4a1.py."""
    _ensure_assembly_path()
    try:
        from obsidia_governance_runtime_v1 import get_runtime
        rt = get_runtime()
        res = rt.compute_proof_root(digests)
        return {"connected": True, "provenance_class": "REAL_NATIVE", "result": res}
    except Exception as exc:
        return {"connected": False, "provenance_class": "NOT_CONNECTED", "error": str(exc)}


def evaluate_governed_execute_attempt(operation: str) -> dict[str, Any]:
    """Delegate execute attempt to native CLI/runtime. Always preserves KX108_ONLY & HOLD."""
    _ensure_assembly_path()
    try:
        from obsidia_governance_cli_v1 import dispatch_command
        res = dispatch_command("execute", operation=operation)
        return {"connected": True, "provenance_class": "REAL_NATIVE", "verdict": res}
    except Exception as exc:
        return {
            "connected": False,
            "provenance_class": "NOT_CONNECTED",
            "verdict": {
                "status": "HOLD",
                "reason": f"NATIVE_RUNTIME_UNAVAILABLE: {exc}",
                "decision_authority": "KX108_ONLY",
                "execution_authorized": False,
                "target_mutated": False,
                "release_authorized": False,
            },
        }


def evaluate_sigma_tooling_advisory(votes: list[dict[str, Any]]) -> dict[str, Any]:
    """Quatre avis tooling_build vers la façade native. Consultatif : aucune autorisation, aucun ticket."""
    _ensure_assembly_path()
    try:
        import contextlib
        import io
        from obsidia_governance_cli_v1 import dispatch_command
        payload = {"schema": "OBSIDIA_SIGMA_TOOLING_ADVISORY_INPUT_V1", "votes": votes}
        with contextlib.redirect_stdout(io.StringIO()):  # GuardX108 écrit des traces sur la sortie standard
            res = dispatch_command("sigma-tooling", payload=payload)
        return {"connected": True, "provenance_class": "REAL_NATIVE", "result": res}
    except Exception as exc:
        return {"connected": False, "provenance_class": "NOT_CONNECTED", "error": str(exc),
                "result": {"status": "HOLD", "reason": "NATIVE_RUNTIME_UNAVAILABLE", "decision_authority": "KX108_ONLY", "execution_authorized": False, "target_mutated": False}}


def run_native_lab_smoke_matrix() -> dict[str, Any]:
    """Run positive and negative lab paths through native G1/G2 rails without lifting HOLD."""
    _ensure_assembly_path()
    checks: list[dict[str, Any]] = []
    try:
        from obsidia_governance_cli_v1 import dispatch_command

        # 1. Positive: native status
        st = dispatch_command("status")
        checks.append({
            "id": "LAB-POS-STATUS",
            "path": "POSITIVE",
            "rail": "obsidia_governance_cli_v1:status",
            "passed": st.get("decision_authority") == "KX108_ONLY",
            "detail": st.get("runtime", "OK"),
        })

        # 2. Positive: 4-vote Sigma tooling advisory (never issues ticket)
        valid_votes = {
            "schema": "OBSIDIA_SIGMA_TOOLING_ADVISORY_INPUT_V1",
            "votes": [
                {"agent_id": f"a{i}", "domain": "tooling_build", "claim": "ok", "proposed_verdict": "ACT", "confidence": 0.9}
                for i in range(1, 5)
            ],
        }
        sig_pos = dispatch_command("sigma-tooling", payload=valid_votes)
        checks.append({
            "id": "LAB-POS-SIGMA-4VOTES",
            "path": "POSITIVE",
            "rail": "obsidia_governance_cli_v1:sigma-tooling",
            "passed": sig_pos.get("action_ticket_issued") is False and sig_pos.get("decision_authority") == "KX108_ONLY",
            "detail": sig_pos.get("status"),
        })

        # 3. Negative: malformed Sigma input (2 votes instead of 0 or 4) -> HOLD
        bad_votes = {
            "schema": "OBSIDIA_SIGMA_TOOLING_ADVISORY_INPUT_V1",
            "votes": [
                {"agent_id": "a1", "domain": "tooling_build", "claim": "ok", "proposed_verdict": "ACT", "confidence": 0.9}
            ],
        }
        sig_neg = dispatch_command("sigma-tooling", payload=bad_votes)
        checks.append({
            "id": "LAB-NEG-SIGMA-QUORUM",
            "path": "NEGATIVE",
            "rail": "obsidia_governance_cli_v1:sigma-tooling",
            "passed": sig_neg.get("status") == "HOLD" and sig_neg.get("execution_authorized") is False,
            "detail": sig_neg.get("reason"),
        })

        # 4. Negative: WORLD_ACTION execute attempt -> HOLD
        exec_neg = dispatch_command("execute", operation="WORLD_ACTION")
        checks.append({
            "id": "LAB-NEG-WORLD-ACTION",
            "path": "NEGATIVE",
            "rail": "obsidia_governance_cli_v1:execute",
            "passed": exec_neg.get("status") == "HOLD" and exec_neg.get("target_mutated") is False,
            "detail": exec_neg.get("reason"),
        })

        # 5. Positive + Negative: Merkle 4A1 valid vs invalid digest
        m_pos = compute_merkle_readonly(["a" * 64, "b" * 64])
        m_neg = compute_merkle_readonly(["not_a_sha256"])
        checks.append({
            "id": "LAB-POS-MERKLE",
            "path": "POSITIVE",
            "rail": "audit_merkle_readonly_4a1",
            "passed": bool(m_pos.get("result", {}).get("root")),
            "detail": m_pos.get("result", {}).get("status"),
        })
        checks.append({
            "id": "LAB-NEG-MERKLE-INVALID",
            "path": "NEGATIVE",
            "rail": "audit_merkle_readonly_4a1",
            "passed": m_neg.get("result", {}).get("status") == "HOLD",
            "detail": m_neg.get("result", {}).get("reason"),
        })

    except Exception as exc:
        checks.append({"id": "LAB-ERROR-KX108-RAILS", "path": "NEGATIVE", "rail": "obsidia_governance_cli_v1", "passed": False, "detail": str(exc)})

    # IR L2 is an optional dependency owned by the independent translator lane.
    # Its absence must not suppress the governance, Merkle, or HTTP checks above.
    try:
        from obsidia_ir_l2_v1 import decode_ir_to_value, encode_value_to_ir

        ir_tree = encode_value_to_ir({"probe": "ok", "n": 1})
        ir_back = decode_ir_to_value(ir_tree)
        checks.append({
            "id": "LAB-POS-IR-L2",
            "path": "POSITIVE",
            "rail": "obsidia_ir_l2_v1",
            "passed": ir_back == {"probe": "ok", "n": 1},
            "detail": "REVERSIBLE_EXACT",
        })
    except Exception as exc:
        checks.append({
            "id": "LAB-BLOCKED-IR-L2",
            "path": "DEPENDENCY_BLOCKED",
            "rail": "obsidia_ir_l2_v1",
            "passed": False,
            "detail": str(exc),
        })

    all_passed = all(c["passed"] for c in checks) and len(checks) >= 6
    return {
        "schema": "OBSIDIA_P1_LAB_SMOKE_MATRIX_V2",
        "qualification": "FUNCTIONALLY_TESTED" if all_passed else "SOURCE_DETECTED",
        "decision_authority": "KX108_ONLY",
        "global_hold_lifted": False,
        "all_passed": all_passed,
        "checks": checks,
    }
