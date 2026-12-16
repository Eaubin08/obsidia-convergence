"""Layer 3: Heritage Explorer & 150k Synthetic Inventory Benchmark (V5 Section 4).

Never executes imported scripts, never interprets document content as system
instructions, refuses out-of-scope paths and dangerous ZIP archives (ZipSlip/ZipBomb).
"""
from __future__ import annotations

import hashlib
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..config.console_config import is_path_allowed, load_config

_MAX_PREVIEW_BYTES = 16_384
_MAX_ZIP_UNCOMPRESSED_BYTES = 50 * 1024 * 1024


def inspect_local_heritage_source(file_or_dir_path: str, *, project_id: str = "PROJ-P1-GOV") -> dict[str, Any]:
    cfg = load_config()
    p = Path(file_or_dir_path).expanduser().resolve()
    if not is_path_allowed(p, cfg):
        return {"ok": False, "status": "REFUSED_OUT_OF_SCOPE", "error": f"Chemin hors périmètre autorisé : {p}"}
    if not p.exists():
        return {"ok": False, "status": "SOURCE_ABSENTE", "error": f"Chemin introuvable : {p}"}

    if p.is_dir():
        children = []
        for idx, child in enumerate(sorted(p.iterdir(), key=lambda x: x.name.lower())):
            if idx >= 100:
                break
            children.append({
                "name": child.name,
                "kind": "DIR" if child.is_dir() else "FILE",
                "size_bytes": child.stat().st_size if child.is_file() else 0,
            })
        is_git = (p / ".git").exists()
        return {
            "ok": True,
            "project_id": project_id,
            "name": p.name,
            "origin": str(p),
            "format": "GIT_REPO_READONLY" if is_git else "DIRECTORY",
            "size_bytes": 0,
            "sha256": "DIR_TREE",
            "availability": "READONLY_CONNECTED",
            "read_limits": "Bounded 100 entries/page, read-only",
            "reference_date": datetime.fromtimestamp(p.stat().st_mtime, tz=timezone.utc).isoformat(),
            "children": children,
        }

    suffix = p.suffix.lower()
    size_bytes = p.stat().st_size
    raw_bytes = p.read_bytes()
    sha = hashlib.sha256(raw_bytes).hexdigest()

    if suffix == ".zip":
        try:
            with zipfile.ZipFile(p, "r") as zf:
                total_uncompressed = 0
                entries: list[str] = []
                for info in zf.infolist():
                    if info.filename.startswith(("/", "\\")) or ".." in Path(info.filename).parts:
                        return {"ok": False, "status": "REFUSED_DANGEROUS_ARCHIVE", "error": f"ZipSlip détecté : {info.filename}"}
                    total_uncompressed += info.file_size
                    if total_uncompressed > _MAX_ZIP_UNCOMPRESSED_BYTES:
                        return {"ok": False, "status": "REFUSED_DANGEROUS_ARCHIVE", "error": "Archive dépasse la limite de décompression (50 MB)."}
                    entries.append(info.filename)
                return {
                    "ok": True,
                    "project_id": project_id,
                    "name": p.name,
                    "origin": str(p),
                    "format": "ZIP_ARCHIVE",
                    "size_bytes": size_bytes,
                    "sha256": sha,
                    "availability": "IMPORT_VERIFIED",
                    "read_limits": f"Inspection en-têtes uniquement ({len(entries)} entrées)",
                    "reference_date": datetime.fromtimestamp(p.stat().st_mtime, tz=timezone.utc).isoformat(),
                    "zip_entries_sample": entries[:50],
                }
        except zipfile.BadZipFile as exc:
            return {"ok": False, "status": "REFUSED_DANGEROUS_ARCHIVE", "error": f"Archive ZIP invalide : {exc}"}

    preview = raw_bytes[:_MAX_PREVIEW_BYTES].decode("utf-8-sig", errors="replace")
    return {
        "ok": True,
        "project_id": project_id,
        "name": p.name,
        "origin": str(p),
        "format": suffix.lstrip(".").upper() or "FILE",
        "size_bytes": size_bytes,
        "sha256": sha,
        "availability": "IMPORT_VERIFIED",
        "read_limits": f"Lecture bornée à {_MAX_PREVIEW_BYTES} octets, aucune exécution",
        "reference_date": datetime.fromtimestamp(p.stat().st_mtime, tz=timezone.utc).isoformat(),
        "preview_data_only": preview[:2000],
    }


def benchmark_150k_synthetic_inventory(
    *,
    query: str = "sym_149",
    offset: int = 0,
    limit: int = 50,
    total_entries: int = 150_000,
) -> dict[str, Any]:
    """Generate and query a 150,000-entry synthetic inventory with real timing measurements."""
    t0 = time.perf_counter()
    entries = [
        {
            "id": f"SYN-{i:06d}",
            "name": f"sym_{i}",
            "family": "AST_SYMBOL" if i % 2 == 0 else "SOURCE_FILE",
            "state": "PRESERVED" if i % 5 else "HOLD_UNRESOLVED",
        }
        for i in range(total_entries)
    ]
    t_load_ms = round((time.perf_counter() - t0) * 1000, 2)

    t1 = time.perf_counter()
    q_low = query.lower().strip()
    matched = [e for e in entries if not q_low or q_low in e["name"]]
    t_search_ms = round((time.perf_counter() - t1) * 1000, 2)

    t2 = time.perf_counter()
    page = matched[offset : offset + limit]
    t_page_ms = round((time.perf_counter() - t2) * 1000, 2)

    return {
        "schema": "OBSIDIA_SYNTHETIC_150K_BENCHMARK_V5",
        "is_synthetic_benchmark": True,
        "represents_real_capabilities": False,
        "total_entries": total_entries,
        "matched_count": len(matched),
        "offset": offset,
        "limit": limit,
        "page_count": len(page),
        "timings_ms": {
            "load_ms": t_load_ms,
            "search_ms": t_search_ms,
            "pagination_ms": t_page_ms,
        },
        "sample_page": page[:10],
    }


def benchmark_150k_detailed(*, total_entries: int = 150_000, repetitions: int = 3) -> dict[str, Any]:
    """Multi-repetition benchmark covering load, index, search, multicriteria filter, pagination, export/import, and restart."""
    import json
    import platform
    import statistics
    import tempfile
    from .telemetry_adapter import collect_telemetry_snapshot

    load_runs, idx_runs, search_runs, filter_runs, page_runs = [], [], [], [], []
    entries: list[dict[str, Any]] = []
    index_by_name: dict[str, int] = {}

    for _ in range(max(1, repetitions)):
        t0 = time.perf_counter()
        entries = [
            {
                "id": f"SYN-{i:06d}",
                "name": f"sym_{i % 50000}" if i % 10 == 0 else f"sym_{i}",
                "kind": "VARIANT" if i % 4 == 0 else ("HOMONYM" if i % 10 == 0 else "FUNCTION"),
                "deps": [f"SYN-{(i - 1):06d}"] if i > 0 and i % 7 == 0 else [],
                "state": "PRESERVED" if i % 5 else "HOLD_UNRESOLVED",
            }
            for i in range(total_entries)
        ]
        load_runs.append((time.perf_counter() - t0) * 1000)

        t1 = time.perf_counter()
        index_by_name = {e["name"]: idx for idx, e in enumerate(entries)}
        idx_runs.append((time.perf_counter() - t1) * 1000)

        t2 = time.perf_counter()
        _ = [e for e in entries if "sym_149" in e["name"]]
        search_runs.append((time.perf_counter() - t2) * 1000)

        t3 = time.perf_counter()
        filtered = [e for e in entries if e["kind"] == "VARIANT" and e["state"] == "HOLD_UNRESOLVED"]
        filter_runs.append((time.perf_counter() - t3) * 1000)

        t4 = time.perf_counter()
        _ = filtered[100:150]
        page_runs.append((time.perf_counter() - t4) * 1000)

    # Export / Import / Index-reuse restart timing on compact JSON artifact
    with tempfile.TemporaryDirectory() as tmpd:
        exp_path = Path(tmpd) / "bench_150k.json"
        t_exp0 = time.perf_counter()
        exp_path.write_text(json.dumps({"index_count": len(index_by_name), "sample": entries[:1000]}), encoding="utf-8")
        export_ms = round((time.perf_counter() - t_exp0) * 1000, 3)
        storage_bytes = exp_path.stat().st_size

        t_imp0 = time.perf_counter()
        _ = json.loads(exp_path.read_text(encoding="utf-8"))
        import_ms = round((time.perf_counter() - t_imp0) * 1000, 3)

    snap = collect_telemetry_snapshot()
    return {
        "schema": "OBSIDIA_SYNTHETIC_150K_DETAILED_V6",
        "is_synthetic_benchmark": True,
        "represents_real_capabilities": False,
        "machine": {"platform": platform.platform(), "python": platform.python_version(), "ram": snap.get("ram")},
        "repetitions": repetitions,
        "total_entries": total_entries,
        "storage_sample_bytes": storage_bytes,
        "timings_ms_mean": {
            "load_ms": round(statistics.mean(load_runs), 2),
            "index_ms": round(statistics.mean(idx_runs), 2),
            "search_ms": round(statistics.mean(search_runs), 2),
            "multicriteria_filter_ms": round(statistics.mean(filter_runs), 2),
            "pagination_ms": round(statistics.mean(page_runs), 4),
            "export_sample_ms": export_ms,
            "import_restart_sample_ms": import_ms,
        },
        "note": "Performance documentaire uniquement; pagination_ms mesure le slicing mémoire Python, pas une latence réseau nulle.",
    }
