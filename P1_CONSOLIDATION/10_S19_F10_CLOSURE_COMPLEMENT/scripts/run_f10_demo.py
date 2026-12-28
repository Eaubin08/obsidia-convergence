from __future__ import annotations

import json
from types import SimpleNamespace

from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_memory import (
    persistent_fractal_memory as native,
)


PROOF = "S19-SYNTHETIC-EVIDENCE-002"


def session(session_id: str) -> SimpleNamespace:
    return SimpleNamespace(
        session_id=session_id,
        cognitive_ledger={
            "active_proofs": [PROOF],
            "rejected_proofs": [],
            "active_relations": [{
                "source": "synthetic:checkpoint",
                "target": "synthetic:continuity",
                "type": "DIRECT",
                "strength": "MEDIUM",
                "direction": "->",
                "evidence": PROOF,
                "governance": "KX108_ONLY",
            }],
        },
    )


def main() -> None:
    origin = session("S19-SYNTHETIC-SESSION-ORIGIN-V2")
    built = native.build_fractal_checkpoint(origin)
    body = native.validate_checkpoint(built)
    persisted = native.persist_fractal_checkpoint(built, explicit_local_save=True)
    restored = native.reload_fractal_checkpoint(built["checkpoint_id"])
    current = session("S19-SYNTHETIC-SESSION-CURRENT-V2")
    continuity = native.project_checkpoint_continuity(current, built["checkpoint_id"])
    association = native.associate_checkpoint(current, built["checkpoint_id"])
    output = {
        "build": built["status"],
        "validate": "PASS" if body["schema"] else "FAIL",
        "persist": persisted,
        "reload": restored["status"],
        "continuity": {
            "status": continuity["status"],
            "eligible_link_count": continuity["eligible_link_count"],
            "held_link_count": continuity["held_link_count"],
        },
        "association": association,
        "checkpoint_id": built["checkpoint_id"],
        "proof_reference": PROOF,
        "proof_authenticity_verified": body["proof_authenticity_verified"],
        "knowledge_admission": body["knowledge_admission"],
        "execution_authorized": body["execution_authorized"],
    }
    print(json.dumps(output, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
