from pathlib import Path

from scripts.obsidia_p1_governed_interface_evidence_v1 import (
    collect_governed_interface_evidence,
)


def test_interface_evidence_hashes_sources_and_keeps_global_actions_unknown():
    runtime = Path(__file__).resolve().parents[2]
    evidence = collect_governed_interface_evidence(runtime)

    assert evidence["schema"] == "P1_GOVERNED_INTERFACE_EVIDENCE_V1"
    assert all(row["status"] == "SOURCE_BYTES_OBSERVED"
               for row in evidence["source_files"].values())
    facts = evidence["observed_interface_facts"]
    assert facts["legacy_bounded_apply_fail_closed"] is True
    assert facts["execution_driver_git_disposition"] is False
    assert facts["governed_apply_exposes_human_commit_review_eligibility"] is True
    assert facts["writer_commit_word_refers_to_capability_state"] is True
    guarantees = evidence["action_guarantees"]
    assert guarantees["global_commit_prohibition"] == "UNKNOWN"
    assert guarantees["global_push_prohibition"] == "UNKNOWN"
    assert guarantees["global_merge_prohibition"] == "UNKNOWN"
    assert guarantees["os_isolation"] == "UNKNOWN_NOT_ATTESTED_BY_THIS_PRODUCER"
    assert evidence["authority"]["writer_invoked"] is False
