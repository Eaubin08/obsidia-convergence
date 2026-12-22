"""Layer 3: Non-Destructive Bounded Machine Diagnostic & Receipt Importer (V6 Section 11).

Never downloads models, never runs inference, never stops processes, never reads
credentials, and never marks PC2 connected before real execution on PC2.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
from datetime import datetime, timezone
from typing import Any

from .local_resources_v5 import inspect_local_resources


def run_bounded_local_diagnostic() -> dict[str, Any]:
    res = inspect_local_resources()
    receipt = {
        "schema": "OBSIDIA_MACHINE_DIAGNOSTIC_RECEIPT_V6",
        "machine": os.environ.get("COMPUTERNAME") or platform.node() or "UNKNOWN",
        "platform": platform.platform(),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "non_destructive": True,
        "credentials_read": False,
        "resources": res["resources"],
    }
    receipt["receipt_sha256"] = hashlib.sha256(
        json.dumps(receipt, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return receipt


def validate_imported_diagnostic_receipt(receipt: Any) -> dict[str, Any]:
    if not isinstance(receipt, dict) or receipt.get("schema") != "OBSIDIA_MACHINE_DIAGNOSTIC_RECEIPT_V6":
        return {"ok": False, "status": "INVALID_DIAGNOSTIC_RECEIPT", "error": "Schema OBSIDIA_MACHINE_DIAGNOSTIC_RECEIPT_V6 requis."}
    if "machine" not in receipt or not isinstance(receipt.get("resources"), list):
        return {"ok": False, "status": "INVALID_DIAGNOSTIC_RECEIPT", "error": "Champs 'machine' et 'resources' requis."}
    return {
        "ok": True,
        "status": "DIAGNOSTIC_RECEIPT_IMPORTED",
        "machine": receipt["machine"],
        "resource_count": len(receipt["resources"]),
        "receipt": receipt,
    }
