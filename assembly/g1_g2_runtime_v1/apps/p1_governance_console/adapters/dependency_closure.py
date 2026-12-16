"""Layer 3: Dependency closure & uncommitted native module inspector (Priorité 8).

Identifies native modules consumed by V1/V2 and checks whether they are committed
or uncommitted in the main worktree without modifying or committing them.
"""
from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from ..config.console_config import ASSEMBLY_ROOT, REPO_ROOT

_REQUIRED_NATIVE_MODULES = [
    "assembly/g1_g2_runtime_v1/obsidia_governance_runtime_v1.py",
    "assembly/g1_g2_runtime_v1/obsidia_governance_cli_v1.py",
    "assembly/g1_g2_runtime_v1/sigma_registry_descriptor_v1.py",
    "assembly/g1_g2_runtime_v1/proofs/audit_merkle_readonly_4a1.py",
    "assembly/g1_g2_runtime_v1/sigma/guard.py",
    "assembly/g1_g2_runtime_v1/sigma/contracts.py",
    "assembly/g1_g2_runtime_v1/sigma/aggregation.py",
    "assembly/g1_g2_runtime_v1/obsidia_ir_l2_v1.py",
    "assembly/g1_g2_runtime_v1/obsidia_translation_composition_v1.py",
    "assembly/g1_g2_runtime_v1/scripts/obsidia_constitutional_jurisdiction_v1.py",
    "assembly/g1_g2_runtime_v1/periphery/company_model_v0.py",
    "assembly/g1_g2_runtime_v1/apps/obsidia_api/brody_code_state.py",
    "assembly/g1_g2_runtime_v1/contracts/ObsidiaKernelLanguageBoundaryV1_1.lean",
    "assembly/g1_g2_runtime_v1/contracts/REVERSE_OS_INTERLANGUAGE_CANON_V1/evidence/reverse_os_interlanguage_canon_v1.json",
]


def inspect_dependency_closure() -> dict[str, Any]:
    git_status_map: dict[str, str] = {}
    git_ok = False
    try:
        out = subprocess.check_output(
            ["git", "status", "--porcelain", "--", "assembly/g1_g2_runtime_v1"],
            cwd=str(REPO_ROOT),
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=3,
        )
        git_ok = True
        for line in out.splitlines():
            if len(line) >= 4:
                code = line[:2].strip() or "MODIFIED"
                rel = line[3:].strip().strip('"')
                git_status_map[rel] = code
    except Exception:
        git_ok = False

    items: list[dict[str, Any]] = []
    uncommitted_count = 0
    missing_count = 0
    for rel in _REQUIRED_NATIVE_MODULES:
        exists = (REPO_ROOT / rel).exists()
        if not exists:
            missing_count += 1
        g_state = git_status_map.get(rel, "COMMITTED_CLEAN" if (git_ok and exists) else ("MISSING" if not exists else "UNKNOWN"))
        if g_state not in {"COMMITTED_CLEAN", "MISSING", "UNKNOWN"}:
            uncommitted_count += 1
        items.append({
            "module": rel,
            "present_on_disk": exists,
            "git_state": g_state,
            "auto_commit_allowed": False,
        })

    return {
        "schema": "OBSIDIA_P1_DEPENDENCY_CLOSURE_V2",
        "git_available": git_ok,
        "total_required": len(items),
        "missing_count": missing_count,
        "uncommitted_in_worktree_count": uncommitted_count,
        "codex_campaigns_preserved": True,
        "modules": items,
    }
