import json
import hashlib

import pytest

from scripts.obsidia_founder_genesis_candidate_v1 import (
    prepare_constituent_declaration,
    prepare_mandate,
    validate_proof_bundle,
)
from scripts.obsidia_p1_admin_cli_v1 import genesis_review, main


def _declaration():
    return prepare_constituent_declaration(
        declared_identity_id="FOUNDER-SYNTHETIC",
        constitution_ref="CONSTITUTION-V0.3-CANDIDATE",
        g4p_public_key_id="EXISTING-KEY-REF",
        constituent_scope="INITIAL_INTERNAL_AUTHORITY_DECLARATION",
        contract_version="1.0-candidate",
        source_ref="TEST_FIXTURE",
    )


def test_declaration_is_provenance_bound_unsigned_and_non_authorizing():
    record = _declaration()
    assert record["provenance"]["payload_sha256"]
    payload = json.dumps(record["declaration"], sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    assert record["provenance"]["payload_sha256"] == hashlib.sha256(payload).hexdigest()
    assert record["signature"] is None
    assert record["qualification"]["identity_key_binding"] == "MISSING_OR_UNVERIFIED"
    assert record["qualification"]["execution_admissibility"] == "KX108_ONLY_PER_OPERATION"
    assert record["authorizing"] is False


def test_identity_proof_cannot_substitute_for_binding_or_execution_approval():
    result = validate_proof_bundle({
        "requires_identity_key_binding": True,
        "requires_key_possession": True,
        "proofs": [
            {"kind": "CIVIL_IDENTITY", "evidence_ref": "civil"},
            {"kind": "OPERATION_APPROVAL", "evidence_ref": "approval"},
        ],
    })
    assert result["status"] == "HOLD"
    assert "IDENTITY_KEY_BINDING_REQUIRED" in result["errors"]
    assert "KEY_POSSESSION_REQUIRED" in result["errors"]
    assert result["authenticated"] is False
    assert result["authorizing"] is False


def test_unknown_proof_category_fails_closed():
    result = validate_proof_bundle({"proofs": [{"kind": "IDENTITY", "evidence_ref": "x"}]})
    assert result["status"] == "HOLD"
    assert result["errors"] == ["PROOF_KIND_UNKNOWN"]


def test_mandate_is_scope_bounded_and_delegator_responsibility_remains():
    with pytest.raises(ValueError, match="MANDATE_RIGHTS_EXCEED_ORIGIN"):
        prepare_mandate(
            mandate_id="M-1", kind="ADMINISTRATOR", origin_ref="ACT-1",
            jurisdiction="P1", rights=["read", "execute"], duties=["record"],
            limits=["KX108"], parent_rights=["read"],
        )
    mandate = prepare_mandate(
        mandate_id="M-2", kind="REGISTRAR", origin_ref="ACT-1",
        jurisdiction="G4Q_CANDIDATE", rights=["record_candidate"], duties=["verify"],
        limits=["no_policy_decision"], parent_rights=["record_candidate", "read"],
        delegable_rights=["record_candidate"],
    )
    assert mandate["status"] == "CANDIDATE_NOT_REGISTERED"
    assert mandate["causal_responsibility_retained_by_delegator"] is True
    assert mandate["independence_checks_per_operation"] is True
    assert mandate["authorizing"] is False


def test_genesis_cli_prepares_candidate_without_signing_or_activation(tmp_path):
    output = tmp_path / "declaration.json"
    code = main([
        "founder", "prepare", "--identity", "FOUNDER-SYNTHETIC",
        "--constitution-ref", "CONSTITUTION-V0.3-CANDIDATE",
        "--key-id", "EXISTING-KEY-REF", "--scope", "INITIAL_INTERNAL_AUTHORITY_DECLARATION",
        "--contract-version", "1.0-candidate", "--output", str(output),
    ])
    assert code == 0
    record = json.loads(output.read_text(encoding="utf-8"))
    assert record["status"] == "PREPARED_UNSIGNED_CANDIDATE"
    assert record["signature"] is None
    assert record["sovereign_activation"] is False
    assert record["authorizing"] is False


def test_review_corrects_role_ambiguity_without_removing_independent_proof():
    result = genesis_review()
    states = result["genesis_candidate_states"]
    reconciliation = result["genesis_cycle"]["requirement_reconciliation"]
    assert states["identity_verified"] is False
    assert states["key_possession_verified"] is False
    assert states["key_possession_evidence_present"] is True
    assert states["identity_key_binding"] == "MISSING_OR_UNVERIFIED"
    assert states["mandate_registered"] is False
    assert states["mandate_active"] is False
    assert states["sovereign_activation"] is False
    assert reconciliation["identity_issuer_requirement_retained"] is True
    assert reconciliation["key_possession_requirement_retained"] is True
    assert reconciliation["fresh_revocation_requirement_retained"] is True
    assert reconciliation["founder_execution_authority"] is False
    assert reconciliation["kx108_final_admissibility_unchanged"] is True
    assert result["genesis_cycle"]["functional_authorities"]["execution_admissibility"] == "KX108_EXCLUSIVE"
