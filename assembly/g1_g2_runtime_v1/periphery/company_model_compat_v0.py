"""Hash compatibility primitive for the recovered C0/C1 claim contract."""
from __future__ import annotations
import hashlib
import json
from typing import Any

def canonical_hash(value: Any) -> str:
    payload = json.dumps(value, sort_keys=True, ensure_ascii=False, default=str, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()
