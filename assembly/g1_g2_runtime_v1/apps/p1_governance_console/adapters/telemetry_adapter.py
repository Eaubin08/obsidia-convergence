"""Layer 3: Real local system & process telemetry adapter (Priorité 4).

Never invents measurements. Any unobservable metric is explicitly 'UNKNOWN'.
"""
from __future__ import annotations

import ctypes
import os
import platform
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..config.console_config import load_config

_START_TIME = time.monotonic()
_HISTORY: deque[dict[str, Any]] = deque(maxlen=60)


class _MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


def _get_windows_memory() -> dict[str, Any]:
    if platform.system() != "Windows":
        return {"ram_percent": "UNKNOWN", "ram_used_mb": "UNKNOWN", "ram_total_mb": "UNKNOWN", "source": "NON_WINDOWS"}
    try:
        stat = _MEMORYSTATUSEX()
        stat.dwLength = ctypes.sizeof(_MEMORYSTATUSEX)
        ok = ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
        if not ok:
            return {"ram_percent": "UNKNOWN", "ram_used_mb": "UNKNOWN", "ram_total_mb": "UNKNOWN", "source": "WIN32_ERROR"}
        total_mb = round(stat.ullTotalPhys / (1024 * 1024), 1)
        avail_mb = round(stat.ullAvailPhys / (1024 * 1024), 1)
        used_mb = round(total_mb - avail_mb, 1)
        return {
            "ram_percent": int(stat.dwMemoryLoad),
            "ram_used_mb": used_mb,
            "ram_total_mb": total_mb,
            "source": "Win32:GlobalMemoryStatusEx",
        }
    except Exception:
        return {"ram_percent": "UNKNOWN", "ram_used_mb": "UNKNOWN", "ram_total_mb": "UNKNOWN", "source": "UNKNOWN"}


def _get_cpu_percent() -> tuple[Any, str]:
    try:
        import psutil  # type: ignore
        return round(float(psutil.cpu_percent(interval=0.05)), 1), "psutil.cpu_percent"
    except Exception:
        if hasattr(os, "getloadavg"):
            try:
                return round(os.getloadavg()[0], 2), "os.getloadavg"
            except OSError:
                pass
        return "UNKNOWN", "NO_PSUTIL_OR_LOADAVG"


def collect_telemetry_snapshot() -> dict[str, Any]:
    cfg = load_config()
    db_path = Path(cfg["paths"]["database_path"])
    db_size_kb = round(db_path.stat().st_size / 1024, 2) if db_path.exists() else 0.0
    mem = _get_windows_memory()
    cpu_val, cpu_src = _get_cpu_percent()
    uptime_s = round(time.monotonic() - _START_TIME, 1)
    now = datetime.now(timezone.utc).isoformat()

    snap = {
        "timestamp": now,
        "qualification": "READONLY_CONNECTED",
        "process": {
            "pid": os.getpid(),
            "uptime_seconds": uptime_s,
            "state": "RUNNING",
            "python_version": platform.python_version(),
        },
        "cpu": {"percent": cpu_val, "source": cpu_src},
        "ram": mem,
        "storage": {
            "registry_db_kb": db_size_kb,
            "source": "filesystem:stat",
        },
    }
    _HISTORY.append({
        "timestamp": now,
        "ram_percent": mem["ram_percent"] if isinstance(mem["ram_percent"], (int, float)) else None,
        "cpu_percent": cpu_val if isinstance(cpu_val, (int, float)) else None,
        "uptime_seconds": uptime_s,
    })
    return snap


def get_telemetry_history() -> list[dict[str, Any]]:
    if not _HISTORY:
        collect_telemetry_snapshot()
    return list(_HISTORY)
