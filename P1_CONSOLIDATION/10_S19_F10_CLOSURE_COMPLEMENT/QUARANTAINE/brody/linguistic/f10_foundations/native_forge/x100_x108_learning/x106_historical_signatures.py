from __future__ import annotations
from typing import Any, Dict, Tuple
import hashlib
import json

def historical_signature(obs: Dict[str, Any]) -> Tuple[str, str]:
    ast_sig = hashlib.sha256(json.dumps([obs['status'], obs.get('group_kinds', []), obs.get('spans', [])], sort_keys=True).encode('utf-8')).hexdigest()[:16]
    graph_sig = hashlib.sha256(json.dumps([obs['status'], obs['subject'], obs['direct_object'], obs['agent'], obs.get('group_kinds', [])], sort_keys=True).encode('utf-8')).hexdigest()[:16]
    return (ast_sig, graph_sig)
