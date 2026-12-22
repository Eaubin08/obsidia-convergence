"""Layer 3: API Security Boundary & Guardrail Verifier V10 (Section 13).

Enforces strict non-sovereign boundaries on console API inputs:
- Rejects path traversal (..), null bytes, and out-of-scope paths
- Rejects authority fabrication attempts (KX108_ONLY = TRUE)
- Rejects constitutional mutation attempts (CONSTITUTION_MUTATION = FALSE)
- Rejects arbitrary shell command execution or unauthorized patch application
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from ..config.console_config import CONSOLE_ROOT, REPO_ROOT


def validate_safe_path(raw_path: str, allowed_roots: tuple[Path, ...] | None = None) -> dict[str, Any]:
    """Validate that raw_path stays inside allowed_roots and has no traversal."""
    if not raw_path or "\x00" in raw_path:
        return {"ok": False, "reason": "INVALID_OR_NULL_PATH"}
    normalized = raw_path.replace("\\", "/")
    if ".." in normalized.split("/"):
        return {"ok": False, "reason": "PATH_TRAVERSAL_REJECTED"}
    p = Path(raw_path)
    if not p.is_absolute():
        p = (REPO_ROOT / p).resolve()
    else:
        p = p.resolve()
    roots = allowed_roots or (CONSOLE_ROOT.resolve(), REPO_ROOT.resolve())
    for root in roots:
        try:
            p.relative_to(root.resolve())
            return {"ok": True, "resolved_path": str(p)}
        except ValueError:
            continue
    return {"ok": False, "reason": "PATH_OUT_OF_AUTHORIZED_SCOPE", "resolved_path": str(p)}


def guard_boundary_payload(action: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Reject forbidden sovereignty, mutation, or arbitrary execution payloads."""
    act = action.upper().strip()
    if act in {"MUTATE_CONSTITUTION", "AMEND_ARTICLE", "OVERRIDE_INVARIANT"}:
        return {
            "allowed": False,
            "status": "REFUSED_CONSTITUTION_MUTATION",
            "invariant": "CONSTITUTION_MUTATION = FALSE",
        }
    if act in {"GRANT_EAH", "BYPASS_KX108", "FORCE_AUTHORIZATION", "APPLY_PATCH_DIRECT"}:
        return {
            "allowed": False,
            "status": "REFUSED_AUTHORITY_FABRICATION",
            "invariant": "KX108_ONLY = TRUE / FRONTEND_AUTHORITY = NONE",
        }
    if act in {"EXEC_SHELL", "ARBITRARY_COMMAND", "RUN_IMPORTED_SCRIPT"}:
        return {
            "allowed": False,
            "status": "REFUSED_ARBITRARY_EXECUTION",
            "invariant": "NO_UNRESTRICTED_SHELL",
        }
    if payload.get("force_authorize") or payload.get("bypass_kx108") or payload.get("mutate_constitution"):
        return {
            "allowed": False,
            "status": "REFUSED_FORBIDDEN_FLAG",
            "invariant": "KX108_ONLY = TRUE",
        }
    return {"allowed": True, "status": "BOUNDARY_CHECK_PASSED"}


def get_security_boundary_summary(host: str = "127.0.0.1") -> dict[str, Any]:
    """Return factual security posture of the console boundaries."""
    return {
        "schema": "OBSIDIA_SECURITY_BOUNDARY_V10",
        "bind_host": host,
        "public_network_exposure": host not in {"127.0.0.1", "localhost", "::1"},
        "frontend_authority": "NONE",
        "kx108_only": True,
        "constitution_mutation": False,
        "arbitrary_shell_allowed": False,
        "patch_apply_allowed": False,
        "secrets_exposed": False,
        "protected_boundaries": [
            "PATH_TRAVERSAL_AND_SCOPE_CHECK",
            "AUTHORITY_FABRICATION_REFUSAL",
            "CONSTITUTION_MUTATION_REFUSAL",
            "ARBITRARY_COMMAND_REFUSAL",
            "PATCH_APPLICATION_REFUSAL",
            "BACKUP_OVERWRITE_PROTECTION",
        ],
    }
