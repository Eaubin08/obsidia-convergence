"""Layer 3: Extensible Placeholder for Future Codex 3 BUILD08 (V6 Section 14).

Never reconstructs BUILD08; preserves NATIVE_BUILD08_NOT_DELIVERED until
Codex 3 delivers and verifies BUILD08 contracts.
"""
from __future__ import annotations

from typing import Any

_BUILD08_SLOTS = (
    "ANALYSE_STRUCTURELLE",
    "CONSTATS",
    "POSSIBILITES_CANDIDATES",
    "COMPARAISON_MULTICRITERE",
    "SIMULATION",
    "OPTIMISATION",
    "CONSERVATION",
    "MESURES_AVANT_APRES",
)


def get_build08_placeholders() -> dict[str, Any]:
    return {
        "schema": "OBSIDIA_BUILD08_EXTENSIBLE_SLOTS_V6",
        "overall_status": "NATIVE_BUILD08_NOT_DELIVERED",
        "slots": [
            {
                "slot_id": f"B08-{slot}",
                "name": slot,
                "status": "NATIVE_BUILD08_NOT_DELIVERED",
                "connected": False,
                "decision_authority": "KX108_ONLY",
            }
            for slot in _BUILD08_SLOTS
        ],
    }
