"""Portable configuration loader/saver for PC1 and PC2 interoperability.

Never hardcodes user-specific Windows paths. Resolves relative paths against
the console root directory and supports OBSIDIA_P1_CONFIG env override.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

CONSOLE_ROOT = Path(__file__).resolve().parents[1]
# Modules natifs : ceux de ce dépôt, ou ceux du socle P1 que l'hôte a vérifié et désigné (chemin absolu, lecture seule).
_SOCLE = os.environ.get("OBSIDIA_P1_ASSEMBLY", "").strip()
ASSEMBLY_ROOT = Path(_SOCLE) if _SOCLE and Path(_SOCLE).is_absolute() and Path(_SOCLE).is_dir() else CONSOLE_ROOT.parents[1]  # assembly/g1_g2_runtime_v1
REPO_ROOT = ASSEMBLY_ROOT.parents[1]
DEFAULT_CONFIG_PATH = CONSOLE_ROOT / "data" / "console_config.local.json"


def default_config() -> dict[str, Any]:
    return {
        "schema": "OBSIDIA_P1_CONSOLE_CONFIG_V1",
        "host": os.environ.get("OBSIDIA_P1_HOST", "127.0.0.1"),
        "port": int(os.environ.get("OBSIDIA_P1_PORT", "8410")),
        "machine_role": os.environ.get("COMPUTERNAME", "PORTABLE_NODE"),
        "paths": {
            "sources_dir": str(ASSEMBLY_ROOT),
            "manifests_dir": str(CONSOLE_ROOT / "data" / "manifests"),
            "checkpoints_dir": str(CONSOLE_ROOT / "data" / "checkpoints"),
            "database_path": str(CONSOLE_ROOT / "data" / "p1_console_registry.db"),
            "allowed_dirs": [
                str(REPO_ROOT),
                str(CONSOLE_ROOT / "data"),
            ],
        },
        "native_api": {
            "runtime_root": str(ASSEMBLY_ROOT),
            "external_api_url": os.environ.get("OBSIDIA_NATIVE_API_URL", ""),
        },
        "executors": {
            "python_enabled": True,
            "powershell_enabled": True,
            "ollama_endpoint": os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434"),
            "paid_cloud_required": False,
        },
    }


def _resolve_path(raw: str, base: Path) -> str:
    if not raw:
        return ""
    p = Path(os.path.expandvars(raw)).expanduser()
    if not p.is_absolute():
        p = (base / p).resolve()
    return str(p)


def get_config_path() -> Path:
    env_path = os.environ.get("OBSIDIA_P1_CONFIG", "").strip()
    if env_path:
        return Path(env_path).expanduser().resolve()
    return DEFAULT_CONFIG_PATH


def load_config() -> dict[str, Any]:
    cfg = default_config()
    cfg_path = get_config_path()
    if cfg_path.exists():
        try:
            loaded = json.loads(cfg_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                for section in ("paths", "native_api", "executors"):
                    if isinstance(loaded.get(section), dict):
                        cfg[section].update(loaded[section])
                for key in ("host", "port", "machine_role"):
                    if key in loaded:
                        cfg[key] = loaded[key]
        except (OSError, json.JSONDecodeError):
            pass

    paths = cfg["paths"]
    for key in ("sources_dir", "manifests_dir", "checkpoints_dir", "database_path"):
        paths[key] = _resolve_path(str(paths.get(key, "")), CONSOLE_ROOT)
    paths["allowed_dirs"] = [
        _resolve_path(str(d), CONSOLE_ROOT) for d in paths.get("allowed_dirs", []) if str(d).strip()
    ]
    cfg["native_api"]["runtime_root"] = _resolve_path(
        str(cfg["native_api"].get("runtime_root", str(ASSEMBLY_ROOT))), CONSOLE_ROOT
    )
    return cfg


def save_config(updates: dict[str, Any]) -> dict[str, Any]:
    current = load_config()
    if isinstance(updates.get("paths"), dict):
        current["paths"].update(updates["paths"])
    if isinstance(updates.get("native_api"), dict):
        current["native_api"].update(updates["native_api"])
    if isinstance(updates.get("executors"), dict):
        current["executors"].update(updates["executors"])
    if "machine_role" in updates and isinstance(updates["machine_role"], str):
        current["machine_role"] = updates["machine_role"]

    cfg_path = get_config_path()
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(json.dumps(current, indent=2, ensure_ascii=False), encoding="utf-8")
    return load_config()


def is_path_allowed(target: Path, cfg: dict[str, Any] | None = None) -> bool:
    cfg = cfg or load_config()
    resolved = target.expanduser().resolve()
    for allowed in cfg.get("paths", {}).get("allowed_dirs", []):
        try:
            allowed_p = Path(allowed).resolve()
            if resolved == allowed_p or allowed_p in resolved.parents:
                return True
        except OSError:
            continue
    return False
