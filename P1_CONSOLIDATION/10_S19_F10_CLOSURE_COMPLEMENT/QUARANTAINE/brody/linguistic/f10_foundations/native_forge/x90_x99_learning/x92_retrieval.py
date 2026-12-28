from __future__ import annotations
from typing import Any, Dict, List

def retrieve_experiences(request: RepairRequest, *, mode: str, ledger: List[Dict[str, Any]] | None=None) -> List[Dict[str, Any]]:
    """Retrieve historical experiences for Brody/Obsidure during diagnosis.

    mode='A': Baseline (no historical experience)
    mode='B': Targeted (top-1 matching experience)
    mode='C': Composed (top-k complementary experiences with score > 0)
    """
    if mode == 'A':
        return []
    entries = ledger if ledger is not None else load_experience_ledger()
    blob = ' '.join([request.objective.lower(), request.summary.lower(), *(ec.error_type.lower() for ec in request.error_contexts), *(ec.raw_details.lower() for ec in request.error_contexts), *(k.lower() for ec in request.error_contexts for k in ec.violated_keywords)])
    scored: List[tuple[int, Dict[str, Any]]] = []
    for entry in entries:
        score = sum((1 for kw in entry.get('keywords', []) if kw in blob))
        if score > 0:
            scored.append((score, entry))
    scored.sort(key=lambda item: item[0], reverse=True)
    if mode == 'B':
        return [scored[0][1]] if scored else []
    if mode == 'C':
        return [item[1] for item in scored[:3]]
    raise ValueError(f'UNKNOWN_EXPERIENCE_MODE:{mode}')
