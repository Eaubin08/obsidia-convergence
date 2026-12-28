"""Explicit candidate-only projection from verified P1 structure to KX108 context.

IR's 12 primitives and Kernel Language's 14 atoms are different alphabets.
The mapping here is a fixed consultative signal shape, not token renaming and
not an historical canonical binding. Its family label is a caller-declared
candidate and remains unauthenticated.
"""
from __future__ import annotations

from typing import Any

from obsidia_ir_l2_v1 import IRStructureError, decode_ir_to_value
from obsidia_ir_trace_v1 import IRTraceError, verify_trace_ir, _TRACE_PROFILES


_SUPPORTED_CANDIDATE_FAMILIES = {"CONTEXT_RUNTIME_HOOK_PACKET"}
_SAFE_ATOMS = ["SOURCE", "CONTEXT", "READONLY_SIGNAL", "NON_DECISION",
               "ADVISORY_SIGNAL", "HASH", "PROOF_REQUIRED"]
_REFUSAL_ATOMS = ["REFUSE", "NON_DECISION", "READONLY_SIGNAL"]


class KernelLanguageBindingError(ValueError):
    pass


def _verify_ir(ir: Any) -> None:
    if type(ir) is not dict:
        raise KernelLanguageBindingError("IR_ENVELOPE_INVALID")
    try:
        if ir.get("profile") in _TRACE_PROFILES:
            verify_trace_ir(ir)
        else:
            decode_ir_to_value(ir)
    except (IRStructureError, IRTraceError) as exc:
        raise KernelLanguageBindingError(f"IR_VERIFICATION_FAILED:{exc}") from exc


def project_verified_ir_to_kernel_language_candidate(
        ir: Any, *, source_family: str) -> dict[str, Any]:
    """Produce a safe candidate signal or explicit refusal for unknown families."""
    _verify_ir(ir)
    if type(source_family) is not str:
        raise KernelLanguageBindingError("SOURCE_FAMILY_TYPE_INVALID")
    supported = source_family in _SUPPORTED_CANDIDATE_FAMILIES
    family = source_family if supported else "UNKNOWN_INPUT_FAMILY"
    signal = {
        "source_family": family,
        "status": ("ACCEPTED_READONLY_CONTEXT_SIGNAL" if supported
                   else "REFUSE_TRANSLATION"),
        "atoms": list(_SAFE_ATOMS if supported else _REFUSAL_ATOMS),
        "readonly": True,
        "advisory_only": True,
        "allowed_to_inform_kx108": supported,
        "allowed_to_decide": False,
        "emits_allow_hold_block": False,
        "modules_execution": False,
        "gates_execution": False,
        "gates_decision": False,
        "kernel_mutation": False,
        "x108_mutation": False,
        "memory_decision": False,
        "documentation_decision": False,
        "decision_authority": "KX108_ONLY",
    }
    return {
        "schema": "P1_KERNEL_LANGUAGE_BINDING_CANDIDATE_V1",
        "binding_status": "CANDIDATE_NOT_CANONICAL",
        "ir_sha256": ir["ir_sha256"],
        "ir_primitive_alphabet": list(ir.get("ir_alphabet", [])),
        "kernel_language_atom_alphabet": [
            "TRACE", "SOURCE", "CONTEXT", "READONLY_SIGNAL", "NON_DECISION",
            "MEMORY", "MODULE_SHADOW", "GATE_REVIEW", "BOUNDARY", "HASH",
            "PROOF_REQUIRED", "KERNEL_COMPATIBLE", "ADVISORY_SIGNAL", "REFUSE"],
        "one_to_one_primitive_mapping": False,
        "source_family_claim": "DECLARED_UNAUTHENTICATED",
        "signal": signal,
        "readonly_boundary_candidate": "SATISFIED_BY_FIXED_CONSTRUCTOR",
        "formal_lean_candidate": "SEE_P1_KERNEL_LANGUAGE_BINDING_CANDIDATE_V1.lean",
        "python_lean_correspondence": "FORMAL_LEAN_SERIALIZATION_VECTOR_TESTED",
        "runtime_conformance": "NOT_ESTABLISHED",
        "kernel_invoked": False,
        "execution_authorized": False,
        "decision_authority": "KX108_ONLY",
    }


__all__ = ["KernelLanguageBindingError",
           "project_verified_ir_to_kernel_language_candidate"]
