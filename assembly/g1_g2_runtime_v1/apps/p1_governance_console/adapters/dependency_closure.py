"""Layer 3: Dependency closure & uncommitted native module inspector (V3).

Identifies the exact 9 uncommitted native dependencies with SHA-256, origin,
version, transitive imports, active campaign ownership, and necessity for console.
Never modifies or commits active Codex work.
"""
from __future__ import annotations

import ast
import hashlib
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..config.console_config import REPO_ROOT

_REQUIRED_NATIVE_MODULES: list[dict[str, str]] = [
    {"path": "assembly/g1_g2_runtime_v1/obsidia_governance_runtime_v1.py", "campaign": "P1_CORE", "necessity": "REQUIRED_CORE"},
    {"path": "assembly/g1_g2_runtime_v1/obsidia_governance_cli_v1.py", "campaign": "P1_CORE", "necessity": "REQUIRED_CORE"},
    {"path": "assembly/g1_g2_runtime_v1/sigma_registry_descriptor_v1.py", "campaign": "P1_SIGMA", "necessity": "OPTIONAL_READONLY_ADAPTER"},
    {"path": "assembly/g1_g2_runtime_v1/proofs/audit_merkle_readonly_4a1.py", "campaign": "P1_PROOFS", "necessity": "REQUIRED_CORE"},
    {"path": "assembly/g1_g2_runtime_v1/sigma/guard.py", "campaign": "P1_SIGMA", "necessity": "REQUIRED_CORE"},
    {"path": "assembly/g1_g2_runtime_v1/sigma/contracts.py", "campaign": "P1_SIGMA", "necessity": "REQUIRED_CORE"},
    {"path": "assembly/g1_g2_runtime_v1/sigma/aggregation.py", "campaign": "P1_SIGMA", "necessity": "REQUIRED_CORE"},
    {"path": "assembly/g1_g2_runtime_v1/obsidia_ir_l2_v1.py", "campaign": "CODEX_IR_TRAD", "necessity": "OPTIONAL_READONLY_ADAPTER"},
    {"path": "assembly/g1_g2_runtime_v1/obsidia_translation_composition_v1.py", "campaign": "CODEX_IR_TRAD", "necessity": "OPTIONAL_READONLY_ADAPTER"},
    {"path": "assembly/g1_g2_runtime_v1/scripts/obsidia_constitutional_jurisdiction_v1.py", "campaign": "P1_CONSTITUTION", "necessity": "OPTIONAL_READONLY_ADAPTER"},
    {"path": "assembly/g1_g2_runtime_v1/periphery/company_model_v0.py", "campaign": "P1_MODEL", "necessity": "OPTIONAL_READONLY_ADAPTER"},
    {"path": "assembly/g1_g2_runtime_v1/apps/obsidia_api/brody_code_state.py", "campaign": "BRODY_INSPECT", "necessity": "OPTIONAL_READONLY_ADAPTER"},
    {"path": "assembly/g1_g2_runtime_v1/contracts/ObsidiaKernelLanguageBoundaryV1_1.lean", "campaign": "CODEX_IR_TRAD", "necessity": "OPTIONAL_READONLY_ADAPTER"},
    {"path": "assembly/g1_g2_runtime_v1/contracts/REVERSE_OS_INTERLANGUAGE_CANON_V1/evidence/reverse_os_interlanguage_canon_v1.json", "campaign": "CODEX_IR_TRAD", "necessity": "OPTIONAL_READONLY_ADAPTER"},
]


def _parse_local_imports(file_path: Path) -> list[str]:
    if file_path.suffix != ".py":
        return []
    try:
        tree = ast.parse(file_path.read_text(encoding="utf-8-sig", errors="replace"))
        imps: list[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    if a.name.startswith(("obsidia", "sigma", "scripts", "periphery", "proofs")):
                        imps.append(a.name)
            elif isinstance(node, ast.ImportFrom) and node.module:
                if node.module.startswith(("obsidia", "sigma", "scripts", "periphery", "proofs")):
                    imps.append(node.module)
        return sorted(set(imps))
    except Exception:
        return []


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
    uncommitted_items: list[dict[str, Any]] = []
    missing_count = 0

    for spec in _REQUIRED_NATIVE_MODULES:
        rel = spec["path"]
        p = REPO_ROOT / rel
        exists = p.exists()
        if not exists:
            missing_count += 1
        sha = hashlib.sha256(p.read_bytes()).hexdigest() if exists else "MISSING"
        mtime = datetime.fromtimestamp(p.stat().st_mtime, tz=timezone.utc).isoformat() if exists else "MISSING"
        g_state = git_status_map.get(rel, "COMMITTED_CLEAN" if (git_ok and exists) else ("MISSING" if not exists else "UNKNOWN"))
        trans = _parse_local_imports(p) if exists else []

        entry = {
            "module": rel,
            "present_on_disk": exists,
            "sha256": sha,
            "origin": f"git:{g_state}",
            "version_mtime_utc": mtime,
            "transitive_dependencies": trans,
            "campaign_ownership": spec["campaign"],
            "necessity_for_console": spec["necessity"],
            "git_state": g_state,
            "available_on_remote": g_state == "COMMITTED_CLEAN",
            "exportable_separately": exists and spec["campaign"] not in {"CODEX_IR_TRAD"},
            "concurrent_campaign_dependent": spec["campaign"] in {"CODEX_IR_TRAD", "BRODY_INSPECT"},
            "required_for_boot": spec["necessity"] == "REQUIRED_CORE",
            "required_for_capability_only": spec["necessity"] != "REQUIRED_CORE",
            "absent_from_clean_env": not exists,
            "auto_commit_allowed": False,
        }
        items.append(entry)
        if g_state not in {"COMMITTED_CLEAN", "MISSING", "UNKNOWN"}:
            uncommitted_items.append(entry)

    return {
        "schema": "OBSIDIA_P1_DEPENDENCY_CLOSURE_V3",
        "git_available": git_ok,
        "total_required": len(items),
        "missing_count": missing_count,
        "uncommitted_in_worktree_count": len(uncommitted_items),
        "uncommitted_inventory": uncommitted_items,
        "codex_campaigns_preserved": True,
        "modules": items,
    }


def compute_portability_level() -> dict[str, Any]:
    """Compute operational portability level A / B / C (V6 Section 12)."""
    from .build07_adapter import inspect_build07_artifacts
    from .local_resources_v5 import inspect_local_resources

    b07 = inspect_build07_artifacts()
    loc = inspect_local_resources()
    extended_connected = any(
        r["id"] in {"RES-OLLAMA", "RES-MCP-LOCAL"} and r["connection_state"] == "READONLY_CONNECTED"
        for r in loc["resources"]
    )
    native_local = any(
        r["id"] == "RES-OBSIDIA-NATIVE" and r["connection_state"] == "READONLY_CONNECTED"
        for r in loc["resources"]
    )

    if native_local and extended_connected:
        level = "NIVEAU_C_RESSOURCES_ETENDUES"
    elif native_local or b07.get("found"):
        level = "NIVEAU_B_CAPACITES_NATIVES_LOCALES"
    else:
        level = "NIVEAU_A_CONSOLE_AUTONOME_DOCUMENTAIRE"

    return {
        "schema": "OBSIDIA_PORTABILITY_LEVEL_V6",
        "active_level": level,
        "levels": {
            "A": "Console autonome avec capacités documentaires",
            "B": "Console avec capacités natives locales disponibles",
            "C": "Console avec ressources supplémentaires effectivement raccordées",
        },
        "build07_found": b07.get("found", False),
        "native_local_connected": native_local,
        "extended_resources_connected": extended_connected,
        "pc2_tested_remotely": False,
    }
