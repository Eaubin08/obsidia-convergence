"""Unified Real Cognitive Join C1 V1 (shadow readonly, KX108_ONLY).

Source: obsidia-brody/apps/obsidia_api/brody_real_cognitive_join.py
Combines OS Trad IR, lexical/corpus calibration, C265-C274 pre-reasoning calibration,
C275 pre-response calibration, C276 pre-action calibration, cognitive trees, Sigma,
and Reverse OS into one governed readonly join packet.
"""
from __future__ import annotations

from typing import Any

from brody.cognition.action_meaning_validator import validate_action_meaning
from brody.cognition.final_sense_halo import build_final_sense_halo
from brody.cognition.pre_action_calibrator import calibrate_pre_action
from brody.cognition.pre_reasoning_calibrator import calibrate_pre_reasoning
from brody.cognition.pre_response_calibrator import calibrate_pre_response
from brody.linguistic.lexical_calibrator import calibrate_lexical_with_corpus

VERSION = "REAL_COGNITIVE_JOIN_C1_V1"
RAIL_MODE = "SHADOW_READONLY_SUPERPOSED"
TREE_PROVENANCE = "HEURISTIC_TEXT_DERIVED"

BOUNDARY: dict[str, Any] = {
    "decision_authority": "KX108_ONLY",
    "readonly": True,
    "advisory_only": True,
    "context_signal_only": True,
    "allowed_to_decide": False,
    "allowed_to_act": False,
    "emits_act": False,
    "emits_verdict": False,
    "memory_write": False,
    "kernel_mutation": False,
    "x108_mutation": False,
    "real_execution": False,
}


def build_pre_turn_cognitive_join(
    *,
    user_message: str,
    language: str,
    os_trad_ir: dict[str, Any],
    cognitive_packet: dict[str, Any],
) -> dict[str, Any]:
    """Build pre-reasoning lexical + C265-C274 calibration state for a turn."""
    lexical_calibration = calibrate_lexical_with_corpus(user_message, language=language)
    pre_reasoning = calibrate_pre_reasoning(
        user_message=user_message,
        language=language,
        lexical_calibration=lexical_calibration,
        ir_candidate=os_trad_ir,
    )
    bal_state = cognitive_packet.get("balance_state", {}) if isinstance(cognitive_packet, dict) else {}
    pc_21d = cognitive_packet.get("point_cloud_21d", {}) if isinstance(cognitive_packet, dict) else {}
    bal_coord = (
        cognitive_packet.get("balance_coordinator")
        if isinstance(cognitive_packet, dict) and isinstance(cognitive_packet.get("balance_coordinator"), dict)
        else (bal_state.get("coordinator", {}) if isinstance(bal_state, dict) else {})
    )
    raw_balances = (
        cognitive_packet.get("balances")
        if isinstance(cognitive_packet, dict) and cognitive_packet.get("balances") is not None
        else (bal_state.get("balances", []) if isinstance(bal_state, dict) else [])
    )
    bal_items = raw_balances.values() if isinstance(raw_balances, dict) else (raw_balances if isinstance(raw_balances, list) else [])
    bal_tensions = [
        str(b.get("balance"))
        for b in bal_items
        if isinstance(b, dict) and b.get("seuil_depasse")
    ]
    return {
        "version": VERSION,
        "rail_mode": RAIL_MODE,
        "tree_provenance": TREE_PROVENANCE,
        "language": language,
        "lexical_calibration": lexical_calibration,
        "pre_reasoning_calibration": pre_reasoning,
        "dominant_trees": cognitive_packet.get("dominant_trees", [])
        if isinstance(cognitive_packet, dict)
        else [],
        "balance_tensions": bal_tensions,
        "balance_hold_required": bool(bal_coord.get("hold_required", False)),
        "active_layers": list(pc_21d.get("active_layers", []) or []) if isinstance(pc_21d, dict) else [],
        "forbidden_layers": list(pc_21d.get("forbidden_layers", []) or []) if isinstance(pc_21d, dict) else [],
        "layer_budget": pc_21d.get("budget_estimate") if isinstance(pc_21d, dict) and pc_21d.get("budget_estimate") is not None else (pc_21d.get("budget") if isinstance(pc_21d, dict) else None),
        **BOUNDARY,
    }


def finalize_post_turn_cognitive_join(
    *,
    pre_join: dict[str, Any],
    candidate_response: str,
    os_trad_ir: dict[str, Any],
    sigma_readonly_signal: dict[str, Any],
    reverse_os_projection: dict[str, Any],
    monde_engine_selection: dict[str, Any],
) -> dict[str, Any]:
    """Complete the join with C275 pre-response, C276 pre-action, Sigma, Monde, and Reverse OS."""
    pre_reasoning = pre_join.get("pre_reasoning_calibration", {})
    pre_response = calibrate_pre_response(
        candidate_response=candidate_response,
        pre_reasoning_calibration=pre_reasoning,
        language=str(pre_join.get("language") or "unknown"),
    )
    pre_action = calibrate_pre_action(
        ir_candidate=os_trad_ir,
        pre_reasoning_calibration=pre_reasoning,
        pre_response_calibration=pre_response,
    )
    sigma_contras = [
        str(c) for c in (sigma_readonly_signal.get("contradictions", []) if isinstance(sigma_readonly_signal, dict) else []) if c
    ]
    sigma_missing = [
        str(m) for m in (sigma_readonly_signal.get("missing_context", []) if isinstance(sigma_readonly_signal, dict) else []) if m
    ]
    bal_tensions = list(pre_join.get("balance_tensions", []) or [])
    bal_hold = bool(pre_join.get("balance_hold_required", False))
    active_layers = list(pre_join.get("active_layers", []) or [])

    enriched_pre_reasoning = dict(pre_reasoning) if isinstance(pre_reasoning, dict) else {}
    if sigma_contras:
        enriched_pre_reasoning["contradictions"] = list(
            dict.fromkeys(list(enriched_pre_reasoning.get("contradictions", []) or []) + sigma_contras)
        )
    if sigma_missing:
        enriched_pre_reasoning["unknowns"] = list(
            dict.fromkeys(list(enriched_pre_reasoning.get("unknowns", []) or []) + sigma_missing)
        )
    if bal_tensions or bal_hold:
        extra_risks = [f"balance_tension:{t}" for t in bal_tensions] + (["balance_hold_required"] if bal_hold else [])
        enriched_pre_reasoning["risk_flags"] = list(
            dict.fromkeys(list(enriched_pre_reasoning.get("risk_flags", []) or []) + extra_risks)
        )

    enriched_pre_response = dict(pre_response) if isinstance(pre_response, dict) else {}
    if bal_hold or sigma_contras:
        cal_flags = list(enriched_pre_response.get("calibration_flags", []) or [])
        if bal_hold and "BALANCE_HOLD_SIGNAL" not in cal_flags:
            cal_flags.append("BALANCE_HOLD_SIGNAL")
        if sigma_contras and "SIGMA_CONTRADICTION_SIGNAL" not in cal_flags:
            cal_flags.append("SIGMA_CONTRADICTION_SIGNAL")
        enriched_pre_response["calibration_flags"] = cal_flags

    symbolic_ctx = {
        "intent": str(os_trad_ir.get("intent", "") or "") if isinstance(os_trad_ir, dict) else "",
        "source_objective": str(os_trad_ir.get("objective", "") or "") if isinstance(os_trad_ir, dict) else "",
        "language": str(pre_join.get("language") or "unknown"),
        "active_layers": active_layers,
        "sigma_ir_roundtrip_summary": str(os_trad_ir.get("sigma_ir_roundtrip_summary", "") or "")
        if isinstance(os_trad_ir, dict)
        else "",
        "sigma_ir_primitives": list(os_trad_ir.get("sigma_ir_primitives", []) or [])
        if isinstance(os_trad_ir, dict)
        else [],
        "obsidia_os0_ast_summary": os_trad_ir.get("obsidia_os0_ast_summary")
        if isinstance(os_trad_ir, dict)
        else None,
        "hanzi_concepts": list(os_trad_ir.get("hanzi_concepts", []) or [])
        if isinstance(os_trad_ir, dict)
        else [],
        "ltcu_plus": os_trad_ir.get("ltcu_plus") if isinstance(os_trad_ir, dict) else None,
        "hexaflux_transition": os_trad_ir.get("hexaflux_transition") if isinstance(os_trad_ir, dict) else None,
        "reverse_os_text_projection": str(reverse_os_projection.get("text_projection", "") or "")
        if isinstance(reverse_os_projection, dict)
        else "",
    }
    final_sense_halo = build_final_sense_halo(
        calibration_context={
            "pre_reasoning": enriched_pre_reasoning,
            "pre_response": enriched_pre_response,
            "pre_action": pre_action,
        },
        memory_refs=[],
        symbolic_context=symbolic_ctx,
    )
    action_meaning_validator = validate_action_meaning(
        calibration_context={
            "final_sense_halo": final_sense_halo,
            "action_projection": None,
        },
        memory_refs=[],
        symbolic_context=symbolic_ctx,
    )
    return {
        **pre_join,
        "status": "READY_SHADOW_READONLY",
        "pre_response_calibration": pre_response,
        "pre_action_calibration": pre_action,
        "final_sense_halo": final_sense_halo,
        "action_meaning_validator": action_meaning_validator,
        "sigma_readonly_signal": sigma_readonly_signal,
        "reverse_os_projection": reverse_os_projection,
        "monde_engine_selection": monde_engine_selection,
        "components": [
            "lexical_calibrator",
            "pre_reasoning_calibrator_c265_c274",
            "pre_response_calibrator_c275",
            "pre_action_calibrator_c276",
            "final_sense_halo_c277",
            "action_meaning_validator_c278",
            "sigma_readonly_signal",
            "reverse_os_projection",
            "monde_engine_selection",
        ],
    }


__all__ = [
    "VERSION",
    "RAIL_MODE",
    "TREE_PROVENANCE",
    "BOUNDARY",
    "build_pre_turn_cognitive_join",
    "finalize_post_turn_cognitive_join",
]
