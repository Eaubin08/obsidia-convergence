from __future__ import annotations
from typing import Any, Dict, List
import hashlib
import json

def canonical_signature(transformation: Dict[str, Any]) -> str:
    payload = json.dumps(transformation, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload.encode('utf-8')).hexdigest()
