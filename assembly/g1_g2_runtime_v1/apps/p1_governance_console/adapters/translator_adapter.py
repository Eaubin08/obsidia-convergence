"""Layer 3: Read-only adapter to Universal Translator (OS Trad, IR L2, OS Reverse, Kernel Language).

Never modifies or interrupts active Codex campaigns.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from ..config.console_config import ASSEMBLY_ROOT


def _ensure_path() -> None:
    s = str(ASSEMBLY_ROOT)
    if s not in sys.path:
        sys.path.insert(0, s)


def get_translator_capabilities() -> dict[str, Any]:
    _ensure_path()
    ir_info: dict[str, Any] = {"connected": False}
    try:
        import obsidia_ir_l2_v1 as ir
        ir_info = {
            "connected": True,
            "schema": ir.IR_SCHEMA,
            "source_spec_sha256": ir.IR_SOURCE_SPEC_SHA256,
            "tokens_count": len(getattr(ir, "IR_TOKENS", [])),
            "tokens_sample": sorted(list(getattr(ir, "IR_TOKENS", [])))[:24],
            "reversible": True,
        }
    except Exception as exc:
        ir_info = {"connected": False, "error": str(exc)}

    comp_info: dict[str, Any] = {"connected": False}
    try:
        import obsidia_translation_composition_v1 as tc
        comp_info = {
            "connected": True,
            "contract_status": getattr(tc, "CONTRACT_STATUS", "UNKNOWN"),
            "max_text_bytes": getattr(tc, "_MAX_TEXT", 0),
        }
    except Exception as exc:
        comp_info = {"connected": False, "error": str(exc)}

    kernel_lean_exists = (ASSEMBLY_ROOT / "contracts" / "ObsidiaKernelLanguageBoundaryV1_1.lean").exists()
    reverse_canon_exists = (ASSEMBLY_ROOT / "contracts" / "REVERSE_OS_INTERLANGUAGE_CANON_V1").exists()

    return {
        "provenance_class": "REAL_NATIVE" if ir_info.get("connected") else "NOT_CONNECTED",
        "codex_campaigns_untouched": True,
        "ir_l2": ir_info,
        "translation_composition": comp_info,
        "kernel_language": {
            "connected": kernel_lean_exists,
            "artifact": "contracts/ObsidiaKernelLanguageBoundaryV1_1.lean",
            "status": "AVAILABLE_READONLY" if kernel_lean_exists else "UNAVAILABLE",
        },
        "os_reverse": {
            "connected": reverse_canon_exists,
            "artifact": "contracts/REVERSE_OS_INTERLANGUAGE_CANON_V1",
            "status": "AVAILABLE_READONLY" if reverse_canon_exists else "UNAVAILABLE",
        },
        "supported_structures": [
            "JSON / JSONL",
            "Python AST / Bytecode (read-only)",
            "SQLite EXPLAIN (read-only)",
            "IR L2 Structural Node Tree",
            "Lean4 Kernel Language Boundary",
        ],
    }


def inspect_ir_l2(value: Any) -> dict[str, Any]:
    """Encode a JSON value into IR L2 and decode it back to prove reversibility read-only."""
    _ensure_path()
    try:
        from obsidia_ir_l2_v1 import decode_ir_to_value, encode_value_to_ir
        ir_tree = encode_value_to_ir(value)
        roundtrip = decode_ir_to_value(ir_tree)
        return {
            "ok": True,
            "provenance_class": "REAL_NATIVE",
            "reversible_exact": roundtrip == value,
            "ir_tree": ir_tree,
            "decoded": roundtrip,
        }
    except Exception as exc:
        return {"ok": False, "provenance_class": "REAL_NATIVE", "error": str(exc)}
