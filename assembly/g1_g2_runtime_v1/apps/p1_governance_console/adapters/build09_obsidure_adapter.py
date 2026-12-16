"""Layer 3: Obsidure Engineering & BUILD09 Adapter (V8 Section 12).

Probes P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD09/.
Maintains NATIVE_BUILD09_NOT_DELIVERED if absent. Exposes existing read-only
Obsidure intake without reconstructing Obsidure or applying patches.
"""
from __future__ import annotations

import sys
from typing import Any

from ..config.console_config import ASSEMBLY_ROOT, REPO_ROOT

BUILD09_DIR = REPO_ROOT / "P1_CONSOLIDATION" / "07_VALIDATION" / "P1_PRODUCT_BUILD09"


def inspect_build09_and_obsidure() -> dict[str, Any]:
    b09_found = BUILD09_DIR.exists()
    obsidure_readonly_available = (ASSEMBLY_ROOT / "obsidure_governed_boundary_v1.py").exists() and (ASSEMBLY_ROOT / "obsidure_r10_repair_intake_v1.py").exists()

    r10_summary: dict[str, Any] = {"connected": False}
    if obsidure_readonly_available:
        s = str(ASSEMBLY_ROOT)
        if s not in sys.path:
            sys.path.insert(0, s)
        try:
            from obsidure_r10_repair_intake_v1 import inspect_obsidure_r10_repair
            r10_summary = {"connected": True, "sample": inspect_obsidure_r10_repair()}
        except Exception as exc:
            r10_summary = {"connected": False, "error": str(exc)}

    return {
        "schema": "OBSIDIA_BUILD09_OBSIDURE_V8",
        "build09_found": b09_found,
        "build09_status": "BUILD09_FOUND" if b09_found else "NATIVE_BUILD09_NOT_DELIVERED",
        "checked_path": str(BUILD09_DIR),
        "obsidure_reconstructed": False,
        "patches_applied": False,
        "obsidure_readonly_intake": r10_summary,
        "tracks_prepared": [
            "Construction", "Adaptation", "Réparation", "Transformation", "Migration",
            "Patch candidat", "Contrôle des effets", "Conservation", "Tests", "Mesures",
            "Preuves", "Demande d'intégration candidate",
        ],
    }
