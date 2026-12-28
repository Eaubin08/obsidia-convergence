from __future__ import annotations

import json
from pathlib import Path

from brody.memory.brody_memory_candidate_builder import BrodyMemoryCandidateBuilder
from brody.memory.brody_memory_human_validation_gate import BrodyMemoryHumanValidationGate
from brody.memory.brody_memory_education_packet import BrodyMemoryEducationPacketBuilder
from brody.memory.brody_memory_replay_packet import BrodyMemoryReplayPacketBuilder
from brody.memory.brody_project_memory_adapter import build_project_memory_snapshot


def main() -> None:
    trace = {
        "trace_id": "S19-SYNTHETIC-TRACE-01",
        "message_excerpt": "synthetic continuity lesson",
        "response_excerpt": "synthetic-only, no private data",
        "memory_relevance_score": 0.8,
        "path_coherence_score": 0.9,
        "useful_path_tags": ["checkpoint", "continuity"],
        "weak_signal_tags": [],
        "risk_flags": [],
        "dead_path_tags": [],
        "proof_refs": ["S19-SYNTHETIC-EVIDENCE-002"],
        "source_ref": "synthetic:S19",
    }
    session = {"session_id": "S19-SYNTHETIC-SESSION", "scope": "individual"}
    candidate = BrodyMemoryCandidateBuilder().build(
        memory_trace_packet=trace,
        session_context=session,
        source_confidence=0.8,
        human_validation_state="pending",
    )
    education = BrodyMemoryEducationPacketBuilder().build(
        memory_candidate=candidate,
        trace_packet=trace,
        session_context=session,
        learning_scope="individual-lab",
    )
    replay = BrodyMemoryReplayPacketBuilder().build(
        memory_candidate=candidate,
        trace_packet=trace,
        replay_scope="individual-lab",
    )
    validation = BrodyMemoryHumanValidationGate().prepare(
        memory_candidate=candidate,
        education_packet=education,
        replay_packet=replay,
        reviewer_state={"reviewer_id": "synthetic:human-reviewer", "decision": "pending"},
    )
    project = build_project_memory_snapshot(
        workspace_root=Path(__file__).resolve().parents[1] / "DEMO_ENV",
        freeze_metrics={},
    )
    print(json.dumps({
        "candidate_builder": {
            "validation_state": candidate.get("human_validation_state"),
            "candidate_type": candidate.get("candidate_type"),
            "memory_write": candidate.get("memory_write"),
            "canonical_write": candidate.get("canonical_write"),
        },
        "education_packet": {
            "education_type": education.get("education_type"),
            "canonical_write": education.get("canonical_write"),
        },
        "replay_packet": {
            "replay_type": replay.get("replay_type"),
            "canonical_write": replay.get("canonical_write"),
        },
        "human_validation_gate": {
            "validation_status": validation.get("validation_status"),
            "validation_action": validation.get("validation_action"),
            "canonical_write": validation.get("canonical_write"),
            "human_validation_required": validation.get("human_validation_required"),
        },
        "project_memory_adapter": {
            "status": project.get("status"),
            "readonly": project.get("readonly"),
            "memory_write": project.get("memory_write"),
        },
        "intake_gate": {
            "interface": "load_candidates",
            "not_invoked_because": "run_dry_run writes plan and report files",
        },
        "ledger": {
            "read_interfaces": ["load_json_from_raw", "validate_brody_response", "load_index"],
            "write_interfaces_not_invoked": ["build_record", "write_md_record"],
        },
        "experience_memory": {
            "readonly_interfaces": ["verify_episode", "verify_memory_bundle"],
            "write_interfaces_not_invoked": ["record_episode", "finalize_index"],
        },
        "automatic_admission": False,
        "operational_write": False,
        "decision_authority": "KX108_ONLY",
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
