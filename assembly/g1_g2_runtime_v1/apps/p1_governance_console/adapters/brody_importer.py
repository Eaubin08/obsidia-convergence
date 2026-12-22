"""Layer 3: Read-only importer for Brody PC2 manifests (JSON, JSONL, CSV, SQLite, logs/checkpoints)."""
from __future__ import annotations

import csv
import json
import sqlite3
from pathlib import Path
from typing import Any

from ..config.console_config import is_path_allowed, load_config


def inspect_and_import_brody_file(file_path: str) -> dict[str, Any]:
    """Read a JSON, JSONL, CSV, SQLite, or log/checkpoint file safely without mutating it."""
    cfg = load_config()
    p = Path(file_path).expanduser().resolve()
    if not p.exists() or not p.is_file():
        return {"ok": False, "error": f"FILE_NOT_FOUND: {file_path}"}
    if not is_path_allowed(p, cfg):
        return {"ok": False, "error": f"PATH_NOT_IN_ALLOWED_DIRS: {p}"}

    suffix = p.suffix.lower()
    if suffix == ".json":
        data = json.loads(p.read_text(encoding="utf-8-sig"))
        count = len(data) if isinstance(data, (list, dict)) else 1
        keys = list(data.keys())[:20] if isinstance(data, dict) else []
        return {
            "ok": True,
            "source_path": str(p),
            "source_format": "JSON",
            "record_count": count,
            "summary": {"top_keys": keys, "sample": data if count <= 20 else "TRUNCATED"},
        }
    if suffix == ".jsonl":
        lines = [ln.strip() for ln in p.read_text(encoding="utf-8-sig").splitlines() if ln.strip()]
        sample = [json.loads(ln) for ln in lines[:5]]
        return {
            "ok": True,
            "source_path": str(p),
            "source_format": "JSONL",
            "record_count": len(lines),
            "summary": {"sample_rows": sample},
        }
    if suffix == ".csv":
        with p.open("r", encoding="utf-8-sig", newline="") as f:
            reader = list(csv.DictReader(f))
        return {
            "ok": True,
            "source_path": str(p),
            "source_format": "CSV",
            "record_count": len(reader),
            "summary": {"columns": list(reader[0].keys()) if reader else [], "sample_rows": reader[:5]},
        }
    if suffix in {".db", ".sqlite", ".sqlite3"}:
        conn = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
        try:
            tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
            counts = {}
            for tbl in tables[:20]:
                counts[tbl] = conn.execute(f'SELECT COUNT(*) FROM "{tbl}"').fetchone()[0]
        finally:
            conn.close()
        return {
            "ok": True,
            "source_path": str(p),
            "source_format": "SQLITE_READONLY",
            "record_count": sum(counts.values()),
            "summary": {"tables": counts},
        }
    if suffix in {".log", ".txt", ".ps1"}:
        lines = p.read_text(encoding="utf-8-sig", errors="replace").splitlines()
        return {
            "ok": True,
            "source_path": str(p),
            "source_format": "LOG_CHECKPOINT",
            "record_count": len(lines),
            "summary": {"tail": lines[-15:]},
        }
    return {"ok": False, "error": f"UNSUPPORTED_FORMAT: {suffix}"}
