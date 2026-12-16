from datetime import datetime, timezone
import hashlib
from pathlib import Path

import pytest

from scripts.obsidia_doctrine_authority_boundary_v1 import (
    ACTOR_AGENT, ACTOR_EXECUTIVE, ACTOR_FOUNDER, ACTOR_OBSIDIA_TEAM,
    ActorRequest, evaluate_doctrine_boundary,
)
from scripts.obsidia_founder_genesis_candidate_v1 import (
    prepare_authority_mandate, resolve_authority_mandate,
)
from scripts.obsidia_p1_genesis_g4q_v1 import (
    P1_R06B_G4P_RECEIPT, P1_R06B_G4P_RECEIPT_SHA256,
    import_g4p_possession_receipt,
)


def test_pc2_g4p_receipt_import_checks_exact_digest_without_replay_consumption():
    result = import_g4p_possession_receipt(
        receipt_path=P1_R06B_G4P_RECEIPT,
        expected_sha256=P1_R06B_G4P_RECEIPT_SHA256,
    )
    assert result["status"] == "IMPORTED_HASH_MATCHED_VERIFIER_REPORT_UNAUTHENTICATED"
    assert result["source_sha256"] == P1_R06B_G4P_RECEIPT_SHA256
    assert result["reported_result"]["nonce_consumed_once"] is True
    assert result["nonce_reconsumed"] is False
    assert result["cryptographic_result_independently_reverified"] is False
    assert result["machine_identity_authenticated"] is False
    assert result["authorizing"] is False


def test_g4p_receipt_import_rejects_hash_mismatch_and_changed_authority_fields(tmp_path):
    with pytest.raises(ValueError, match="G4P_RECEIPT_CONTENT_HASH_MISMATCH"):
        import_g4p_possession_receipt(receipt_path=P1_R06B_G4P_RECEIPT,
                                      expected_sha256="0" * 64)
    copied = tmp_path / "receipt.json"
    raw = P1_R06B_G4P_RECEIPT.read_bytes().replace(b'"authorizing": false',
                                                  b'"authorizing": true')
    copied.write_bytes(raw)
    digest = hashlib.sha256(raw).hexdigest()
    with pytest.raises(ValueError, match="G4P_RECEIPT_RESULT_CONTRACT_INVALID"):
        import_g4p_possession_receipt(receipt_path=copied, expected_sha256=digest)


@pytest.mark.parametrize("role", [ACTOR_FOUNDER, ACTOR_OBSIDIA_TEAM, ACTOR_EXECUTIVE, ACTOR_AGENT])
def test_actor_status_never_overrides_active_prohibition(role):
    result = evaluate_doctrine_boundary(ActorRequest(
        actor_id="actor", actor_role=role, requested_action="EXECUTE_WRITE",
        target_domain="TOOLING_BUILD", independently_authenticated=True,
        has_verified_kx108_pre=True, violates_prohibition=True,
    ))
    assert result["verdict"] == "BLOCK"
    assert result["reason"] == "PROHIBITION_VIOLATED_NO_BYPASS"


def test_identity_or_role_does_not_authorize_execution_without_kx108_pre():
    result = evaluate_doctrine_boundary(ActorRequest(
        actor_id="founder", actor_role=ACTOR_FOUNDER, requested_action="EXECUTE_WRITE",
        target_domain="TOOLING_BUILD", independently_authenticated=True,
        has_verified_kx108_pre=False,
    ))
    assert result["verdict"] == "HOLD"
    assert result["reason"] == "KX108_PRE_REQUIRED_NO_ROLE_BYPASS"


def test_delegation_keeps_causal_responsibility_and_bounds_jurisdiction_and_expiry():
    parent = {
        "mandate_id": "PARENT", "holder": "A", "function": "ADMINISTRATOR",
        "jurisdiction": "P1", "rights": ["review", "record"],
        "delegable_rights": ["review"], "status": "ACTIVE",
        "valid_from_utc": "2026-01-01T00:00:00Z", "expires_utc": "2027-01-01T00:00:00Z",
    }
    child = prepare_authority_mandate(
        mandate_id="CHILD", holder_id="B", function="FUNCTIONAL_AUTHORITY",
        jurisdiction="P1", rights=["review"], duties=["record"], limits=["no-execution"],
        origin_authority_ref="PARENT", source_declaration_sha256="a" * 64,
        provenance_refs=["candidate"], parent_mandate=parent,
        delegable_rights=[], valid_from_utc="2026-01-01T00:00:00Z",
        expires_utc="2026-06-01T00:00:00Z",
    )
    assert child["causal_responsibility"]["delegator_responsibility_retained"] is True
    assert child["causal_responsibility"]["delegate_responsibility_follows_causal_contribution"] is True
    assert child["causal_responsibility"]["allocation_state"] == "NOT_ASSESSED_WITHOUT_CASE_CONTEXT"
    with pytest.raises(ValueError, match="MANDATE_JURISDICTION_NOT_PROVEN_SUBSET_OF_PARENT"):
        prepare_authority_mandate(
            mandate_id="CHILD-2", holder_id="B", function="FUNCTIONAL_AUTHORITY",
            jurisdiction="GLOBAL", rights=["review"], duties=["record"], limits=["no-execution"],
            origin_authority_ref="PARENT", source_declaration_sha256="b" * 64,
            provenance_refs=[], parent_mandate=parent,
        )
    resolved = resolve_authority_mandate(
        {**child, "status": "ACTIVE"}, identity="B", function="FUNCTIONAL_AUTHORITY",
        jurisdiction="P1", operation="review", parent_mandate={**parent, "expires_utc":"2026-02-01T00:00:00Z"},
        proof_state={}, now=datetime(2026, 3, 1, tzinfo=timezone.utc),
    )
    # The native temporal contract reports both the parent's current expiry
    # and the child's interval exceeding that parent; the older aggregate
    # blocker name is no longer emitted.
    assert "PARENT_MANDATE_EXPIRED" in resolved["blockers"]
    assert "CHILD_MANDATE_EXPIRY_EXCEEDS_PARENT" in resolved["blockers"]
    assert resolved["execution_authorized"] is False
