import json
import hashlib
import sqlite3

import pytest

from scripts.obsidia_founder_genesis_candidate_v1 import (
    prepare_authority_mandate,
    prepare_constituent_declaration,
    resolve_authority_mandate,
)
from scripts.obsidia_p1_genesis_g4q_v1 import (
    consume_mandate_candidate,
    inspect_g4p_evidence,
    inspect_g4q_proofs,
    native_convergence_status,
    prepare_genesis_g4q_transition,
)
from scripts import obsidia_p1_authority_registry_extension_v1 as registry_extension
from scripts.obsidia_p1_admin_cli_v1 import main as admin_main, PHYSICAL_WITNESS_CLAIM


def declaration():
    return prepare_constituent_declaration(
        declared_identity_id="FOUNDER-ETIENNE",
        constitution_ref="CONSTITUTION-V0.3-CANDIDATE",
        g4p_public_key_id="3482ccfe2d182d89ce7266a25387d0511c6c8e22ff9623ef2c04ca1cfa65e7a2",
        constituent_scope="INITIAL_INTERNAL_AUTHORITY_DECLARATION",
        contract_version="1.0-candidate",
        source_ref="TEST_INPUT",
    )


def mandate(*, status="CANDIDATE", parent=None):
    result = prepare_authority_mandate(
        mandate_id="M-ADMIN-1", holder_id="FOUNDER-ETIENNE", function="ADMINISTRATOR",
        jurisdiction="P1_G4Q_LAB", rights=["review"], duties=["record"],
        limits=["no_execution_authority"], origin_authority_ref="DECL-1",
        source_declaration_sha256="a" * 64, provenance_refs=["G4P:EVIDENCE"],
        parent_mandate=parent, delegation_conditions=["no scope expansion"],
        valid_from_utc="2026-01-01T00:00:00Z", expires_utc="2030-01-01T00:00:00Z",
    )
    result["status"] = status
    return result


def test_existing_g4p_bundle_is_cryptographically_consumed_as_historical_only():
    result = inspect_g4p_evidence()
    assert result["historical_proof_present"] is True
    assert result["cryptographic_chain_verified"] is True
    assert result["challenge_fresh_at_recorded_consumption"] is True
    assert result["fresh_possession"] == "HISTORICAL_ONLY"
    assert result["civil_identity"] == "UNVERIFIED"
    assert result["identity_key_binding"] == "MISSING_INDEPENDENT_G4Q_BINDING"
    assert result["revocation_state"] == "MISSING_CURRENT_SIGNED_REVOCATION_SNAPSHOT"
    assert result["authorizing"] is False


def test_transition_binds_g4p_and_explicitly_leaves_missing_g4q_slots_empty():
    result = prepare_genesis_g4q_transition(declaration=declaration(), mandate=mandate())
    assert result["status"] == "PREPARED_WITH_BLOCKERS"
    assert result["historical_g4p_evidence"]["source_sha256"] == (
        "6261864f7b0480ec129f634fdd72073d2646f3433f9eab9aa5a5c4e9bbdd26fe")
    assert result["g4p_freshness"]["historical_proof_present"] is True
    assert result["g4p_freshness"]["fresh_at_recorded_verification"] is True
    assert result["g4p_freshness"]["current_freshness"] == "NOT_ESTABLISHED"
    assert result["fresh_g4p_possession"]["fresh_possession"] is False
    assert "FRESH_G4P_CHALLENGE_REQUIRED" in result["blockers"]
    assert result["g4p_freshness"]["authorizing"] is False
    assert result["declaration_ref"]["g4p_key_reference_matches_existing_certificate"] is True
    binding = result["g4q"]["binding_input"]
    assert binding["public_certificate_sha256"]
    assert binding["public_key_spki_sha256"]
    assert binding["native_binding_candidate"]["g4p_certificate_der_sha256"] == binding["public_certificate_sha256"]
    assert binding["native_binding_candidate"]["independent_attestation_verified"] is False
    assert binding["signature_base64"] is None
    assert binding["issuer_id"] is None
    assert result["g4q"]["revocation_input"]["signature_base64"] is None
    assert result["registration_request"]["registered"] is False
    assert result["c675"]["authority_extension_in_snapshot"] is False
    assert result["c875"]["mandate_permission_granted"] is False
    assert result["authorizing"] is False


def test_g4q_proof_input_absence_is_explicit_and_never_promoted():
    result = inspect_g4q_proofs(binding_path=None, revocation_path=None,
                                issuer_public_key_path=None, expected_nonce=None)
    assert result["status"] == "HOLD_MISSING_EVIDENCE_OR_VERIFIER_INPUT"
    assert result["cryptographic_validity"] == "NOT_VERIFIED"
    assert result["issuer_policy_recognized"] is False
    assert result["authorizing"] is False


def test_mandate_schema_has_jurisdiction_delegation_lifecycle_and_provenance():
    result = mandate()
    assert result["jurisdiction"] == "P1_G4Q_LAB"
    assert result["parent_mandate_ref"] is None
    assert result["delegable_rights"] == []
    assert result["valid_from_utc"] and result["expires_utc"]
    assert result["suspended_at_utc"] is None
    assert result["revoked_at_utc"] is None
    assert result["provenance"]["source_constituent_declaration_sha256"] == "a" * 64
    assert result["registration"]["registered"] is False
    assert result["authorizing"] is False


def test_parent_scope_limits_delegation_and_rejects_escalation():
    parent = {"mandate_id": "PARENT", "rights": ["review", "record"],
              "delegable_rights": ["review"], "jurisdiction": "P1"}
    child = prepare_authority_mandate(
        mandate_id="CHILD", holder_id="USER-1", function="FUNCTIONAL_AUTHORITY",
        jurisdiction="P1", rights=["review"], duties=["record"], limits=["no-write"],
        origin_authority_ref="ACT-1", source_declaration_sha256="b" * 64,
        provenance_refs=[], parent_mandate=parent,
    )
    assert child["parent_mandate_ref"] == "PARENT"
    assert child["provenance"]["parent_scope_check"] == "STRUCTURALLY_BOUNDED_PARENT_NOT_AUTHENTICATED"
    with pytest.raises(ValueError, match="MANDATE_RIGHTS_NOT_DELEGABLE_BY_PARENT"):
        prepare_authority_mandate(
            mandate_id="CHILD-2", holder_id="USER-1", function="FUNCTIONAL_AUTHORITY",
            jurisdiction="P1", rights=["record"], duties=["record"], limits=["no-write"],
            origin_authority_ref="ACT-1", source_declaration_sha256="b" * 64,
            provenance_refs=[], parent_mandate=parent,
        )


def test_candidate_mandate_never_becomes_active_permission():
    result = resolve_authority_mandate(
        mandate(), identity="FOUNDER-ETIENNE", function="ADMINISTRATOR",
        jurisdiction="P1_G4Q_LAB", operation="review",
        proof_state={"civil_identity_verified": True, "key_possession_fresh": True,
                     "identity_key_binding_verified": True, "revocation_current": True,
                     "registry_chain_verified": True, "operation_approval_verified": True},
    )
    assert result["status"] == "HOLD"
    assert "MANDATE_NOT_ACTIVE" in result["blockers"]
    assert "MANDATE_REGISTRATION_RECEIPT_MISSING" in result["blockers"]
    assert result["execution_authorized"] is False
    assert result["authorizing"] is False


def test_revoked_parent_blocks_derived_mandate():
    parent = {"mandate_id": "PARENT", "status": "REVOKED", "revoked_at_utc": "2026-12-01T00:00:00Z",
              "rights": ["review"], "delegable_rights": ["review"], "jurisdiction": "P1_G4Q_LAB",
              "valid_from_utc": "2026-01-01T00:00:00Z", "expires_utc": "2030-01-01T00:00:00Z"}
    child = mandate(parent=parent)
    child["parent_mandate_ref"] = "PARENT"
    result = resolve_authority_mandate(
        child, identity="FOUNDER-ETIENNE", function="ADMINISTRATOR",
        jurisdiction="P1_G4Q_LAB", operation="review", parent_mandate=parent,
    )
    assert "PARENT_MANDATE_REVOKED" in result["blockers"]
    assert result["execution_authorized"] is False


def test_c875_peer_trust_is_not_mandate_authority():
    result = consume_mandate_candidate(
        {"status": "TRUSTED_LAB_ONLY"}, mandate(), identity="FOUNDER-ETIENNE",
        function="ADMINISTRATOR", jurisdiction="P1_G4Q_LAB", operation="review",
    )
    assert result["status"] == "HOLD"
    assert "C875_LAB_PEER_TRUST_DOES_NOT_CONSTITUTE_INTERNAL_MANDATE" in result["blockers"]
    assert result["permission_active"] is False
    assert result["authorizing"] is False


def test_native_status_reports_real_g4p_and_unconfigured_registry_without_promotion():
    result = native_convergence_status()
    assert result["g4p"]["cryptographic_chain_verified"] is True
    assert result["c655"]["status"] == "NOT_CONFIGURED"
    assert result["c675"]["verified"] is False
    assert result["c875"]["authority_mandate_consumer"] is False
    assert result["c685_c695"]["status"] == "EVIDENCE_CLAIM_NOT_PROVIDED"
    assert result["readiness"].startswith("HOLD_")
    assert result["authorizing"] is False
    witnessed = native_convergence_status(physical_witness_claim=PHYSICAL_WITNESS_CLAIM)
    assert witnessed["c685_c695"]["status"] == "WITNESSED_LAB_ONLY"
    assert witnessed["c685_c695"]["physical_witness_claim"] is PHYSICAL_WITNESS_CLAIM
    assert witnessed["c685_c695"]["network_campaign_repeated"] is False


def _create_native_c655_fixture(path):
    anchors = []
    nonces = []
    raw = json.dumps({"anchors": anchors, "nonces": nonces}, sort_keys=True,
                     separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    state_hash = hashlib.sha256(raw).hexdigest()
    with sqlite3.connect(path) as con:
        con.executescript("""
          CREATE TABLE registry_meta(id INTEGER PRIMARY KEY, version INTEGER NOT NULL,
            state_sha256 TEXT NOT NULL, schema_name TEXT NOT NULL);
          CREATE TABLE anchors(anchor_id TEXT PRIMARY KEY, founder_admin_id TEXT NOT NULL,
            certificate_der_sha256 TEXT NOT NULL, spki_sha256 TEXT NOT NULL, scopes_json TEXT NOT NULL,
            version INTEGER NOT NULL, status TEXT NOT NULL, created_utc TEXT NOT NULL,
            expires_utc TEXT NOT NULL, predecessor_anchor_id TEXT);
          CREATE TABLE used_nonces(nonce TEXT PRIMARY KEY, operation_id TEXT NOT NULL UNIQUE,
            consumed_utc TEXT NOT NULL);
          CREATE TABLE events(sequence INTEGER PRIMARY KEY AUTOINCREMENT, event_id TEXT NOT NULL UNIQUE,
            operation TEXT NOT NULL, anchor_id TEXT NOT NULL, registry_version_before INTEGER NOT NULL,
            registry_version_after INTEGER NOT NULL, state_sha256_before TEXT NOT NULL,
            state_sha256_after TEXT NOT NULL, nonce_sha256 TEXT NOT NULL, occurred_utc TEXT NOT NULL,
            receipt_json TEXT NOT NULL, receipt_signature TEXT NOT NULL);
        """)
        con.execute("INSERT INTO registry_meta VALUES(1,0,?,?)",
                    (state_hash, "OBSIDIA_G4Q_LAB_ENROLLMENT_V1"))
    return state_hash


def test_candidate_mandate_is_staged_in_same_c655_database_outside_native_hash(tmp_path, monkeypatch):
    db = tmp_path / "existing-c655.sqlite"
    native_state_before = _create_native_c655_fixture(db)
    monkeypatch.setattr(registry_extension, "G4Q_LAB_ROOT", tmp_path)
    stored = registry_extension.stage_candidate_mandate(
        db, mandate(), stored_utc="2026-12-03T12:00:00Z")
    assert stored["status"] == "CANDIDATE_STORED_UNANCHORED"
    assert stored["same_c655_sqlite_file"] is True
    assert stored["c655_base_state_sha256"] == native_state_before
    assert stored["c655_event_chain_includes_candidate"] is False
    assert stored["c675_anchored"] is False
    assert stored["c875_consumed"] is False
    observed = registry_extension.read_candidate_mandate(db, "M-ADMIN-1")
    assert observed["mandate"]["status"] == "CANDIDATE"
    assert observed["permission_active"] is False
    assert observed["authorizing"] is False
    with sqlite3.connect(db) as con:
        base_after = con.execute("SELECT state_sha256 FROM registry_meta WHERE id=1").fetchone()[0]
        tables = {row[0] for row in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert base_after == native_state_before
    assert "authority_mandate_candidates" in tables
    assert "c655_authority_mandates.sqlite" not in tables


def test_exit_plan_consumes_c655_candidate_lifecycle_readonly(tmp_path, monkeypatch):
    from scripts.obsidia_constitutional_jurisdiction_v1 import prepare_jurisdiction_exit_from_registry
    db = tmp_path / "existing-c655.sqlite"
    _create_native_c655_fixture(db)
    monkeypatch.setattr(registry_extension, "G4Q_LAB_ROOT", tmp_path)
    candidate = mandate()
    registry_extension.stage_candidate_mandate(
        db, candidate, stored_utc="2026-12-03T12:00:00Z")
    unrelated = mandate()
    unrelated["mandate_id"] = "M-ADMIN-OTHER"
    unrelated["holder"] = "PERSON-OTHER"
    unrelated["origin_authority_ref"] = "ORG-OTHER"
    unrelated["origin_authority_ref"] = "ORG-OTHER"
    registry_extension.stage_candidate_mandate(
        db, unrelated, stored_utc="2026-12-03T12:00:00Z")
    other_hat = mandate()
    other_hat["mandate_id"] = "M-ADMIN-OTHER-ORG"
    other_hat["origin_authority_ref"] = "ORG-OTHER"
    registry_extension.stage_candidate_mandate(
        db, other_hat, stored_utc="2026-12-03T12:00:00Z")
    listed = registry_extension.list_candidate_mandates(db)
    assert listed["status"] == "CANDIDATES_READ_UNANCHORED"
    assert len(listed["mandates"]) == 3
    assert listed["permission_active"] is False
    result = prepare_jurisdiction_exit_from_registry(db_path=str(db),
        exit_inputs={
            "identity_ref": candidate["holder"],
            "leaving_jurisdiction": candidate["jurisdiction"],
            "authority_origin_ref": candidate["origin_authority_ref"],
            "authority_origin_ref": candidate["origin_authority_ref"],
            "retained_skill_refs": ["skill:test"],
            "personal_private_refs": ["private:test"],
            "organization_confidential_refs": ["secret:org"],
            "work_product_refs": ["work:test"],
            "deletion_requested": True,
            "lawful_retention_state": "UNKNOWN",
        }, now_utc="2026-12-03T12:00:00Z")
    assert result["status"] == "JURISDICTION_EXIT_LIFECYCLE_CANDIDATE"
    assert result["exit_plan"]["identity_ref_retained"] == candidate["holder"]
    assert result["exit_plan"]["skill_refs_retained"] == ["skill:test"]
    assert result["exit_plan"]["organization_confidential_refs_exported"] == []
    assert result["exit_plan"]["cognitive_reset_performed"] is False
    assert result["exit_plan"]["deletion_request"] == "PENDING_RETENTION_REVIEW"
    assert len(result["mandate_transitions"]) == 1
    transition = result["mandate_transitions"][0]
    assert transition["mandate_id"] == candidate["mandate_id"]
    assert transition["transition_status"] == "CANDIDATE_REQUEST_PENDING_REGISTRAR"
    assert transition["mandate_mutated"] is False
    assert transition["permission_active"] is False
    assert result["revocation_performed"] is False
    assert result["memory_deleted"] is False
    assert result["native_memory_written"] is False
    assert result["execution_authorized"] is False
    assert result["registry_snapshot"]["c675_anchored"] is False

    # Exercise the registry/lifecycle request through the real cognitive bridge
    # consumer. Candidate planning may be prepared, but unresolved authority
    # still holds the contextual operation before provisional ingestion.
    from scripts.obsidia_cognitive_runtime_bridge_v1 import run_isolated_cognitive_p1_pipeline
    bridge = run_isolated_cognitive_p1_pipeline(
        {"observation": "exit request fixture"}, isolated_m1_root=tmp_path / "isolated-m1",
        source_id="r07d-exit-bridge",
        operation_context={
            "actor_ref": "actor:fixture", "declared_identity_ref": None,
            "identity_state": "DECLARED_UNVERIFIED", "identity_evidence_refs": [],
            "function_ref": "function:member", "active_hat_ref": "hat:member",
            "jurisdiction_ref": candidate["jurisdiction"], "domain_ref": "domain:org",
            "requested_action_ref": "action:leave_jurisdiction", "capability_ref": "capability:exit_plan",
            "habilitation_ref": None, "provenance_ref": "provenance:fixture",
            "information_class": "PERSONAL_PRIVATE", "purpose_ref": "purpose:exit",
            "obligation_refs": ["obligation:retention_review"], "limit_refs": ["limit:no_direct_revoke"],
            "competent_authority_ref": "authority:registrar", "evidence_refs": ["evidence:exit"],
        },
        jurisdiction_exit_request={
            "db_path": str(db),
            "exit_inputs": {
                "identity_ref": candidate["holder"], "leaving_jurisdiction": candidate["jurisdiction"],
                "retained_skill_refs": ["skill:test"], "personal_private_refs": ["private:test"],
                "organization_confidential_refs": ["secret:org"], "work_product_refs": ["work:test"],
                "deletion_requested": True, "lawful_retention_state": "UNKNOWN",
            },
            "now_utc": "2026-12-03T12:00:00Z",
        })
    assert bridge["status"] == "HOLD"
    assert bridge["reason"] == "JURISDICTION_REQUIRES_TRUSTED_RESOLVER"
    assert bridge["jurisdiction_exit_candidate"]["status"] == "JURISDICTION_EXIT_LIFECYCLE_CANDIDATE"
    assert bridge["jurisdiction_exit_candidate"]["revocation_performed"] is False
    assert bridge["provisional_experience_created"] is False


def test_c675_request_binds_but_does_not_publish_candidate_extension(tmp_path, monkeypatch):
    db = tmp_path / "existing-c655.sqlite"
    _create_native_c655_fixture(db)
    monkeypatch.setattr(registry_extension, "G4Q_LAB_ROOT", tmp_path)
    registry_extension.stage_candidate_mandate(db, mandate(), stored_utc="2026-12-03T12:00:00Z")
    request = registry_extension.prepare_c675_anchor_request(db, "P1-TEST-LAB")
    assert request["status"] == "PREPARED_UNSIGNED_NATIVE_C675_SIGNED_CONTEXT_EXTENSION_LAB_ONLY"
    assert request["authority_extension"]["candidate_count"] == 1
    assert request["authority_extension"]["state_hash_valid"] is True
    assert request["native_c675_payload_includes_authority_extension"] is True
    assert request["native_publisher_supports_authority_extension"] is True
    assert request["native_publisher_input"]["snapshot"]["schema_name"] == "OBSIDIA_G4Q_LAB_ENROLLMENT_V1"
    assert request["native_publisher_input"]["execution_context"]["p1_authority_mandate_snapshot"]["authority_extension"]["candidate_count"] == 1
    assert request["anchor_signature"] is None
    assert request["published"] is False


def test_native_c655_event_and_c675_publisher_bind_complete_mandate_extension(tmp_path, monkeypatch):
    from datetime import datetime, timedelta, timezone
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ed25519
    from scripts.obsidia_p1_authority_registry_extension_v1 import (
        stage_candidate_mandate_with_native_event_lab, publish_c675_mandate_anchor_candidate,
        verify_c675_mandate_anchor,
    )
    monkeypatch.setattr(registry_extension, "G4Q_LAB_ROOT", tmp_path)
    c655 = registry_extension._native_module("s5_native_c655_lab", registry_extension.C675_ROOT / "src" / "g4q_lab_registry.py")
    c675 = registry_extension._native_module("s5_native_c675_anchor", registry_extension.C675_ROOT / "src" / "g4q_external_state_anchor.py")
    issuer_key = ed25519.Ed25519PrivateKey.generate()
    admin_key = ed25519.Ed25519PrivateKey.generate()
    receipt_key = ed25519.Ed25519PrivateKey.generate()
    trust = c655.LabTrustContext("SYNTHETIC-ISSUER", issuer_key.public_key(),
        "SYNTHETIC-ADMIN", admin_key.public_key(), receipt_key, lab_only=True)
    db = tmp_path / "native-c655.sqlite"
    registry = c655.G4QLabRegistry(db, trust)
    candidate = mandate()
    digest = registry_extension.validate_candidate_mandate(candidate)["mandate_sha256"]
    with registry._connection() as con:
        version = int(registry._meta(con)["version"])
    nonce = "synthetic-c655-event-nonce-001"
    approval = {"schema": "OBSIDIA_C655_LAB_MANDATE_EVENT_APPROVAL_V1",
        "operation": "MANDATE_CANDIDATE_STAGED", "admin_id": trust.admin_id,
        "mandate_id": candidate["mandate_id"], "mandate_sha256": digest,
        "nonce": nonce, "expected_registry_version": version,
        "scope": "C655_CANDIDATE_STAGING_ONLY",
        "expires_utc": (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()}
    approval["signature_base64"] = c655.sign_object(admin_key, approval)
    event = stage_candidate_mandate_with_native_event_lab(db, candidate,
        registry=registry, nonce=nonce, approval=approval)
    assert event["status"] == "CANDIDATE_NATIVE_EVENT_APPENDED_LAB_ONLY"
    assert event["native_history"]["valid"] is True
    assert event["registered"] is False
    request = registry_extension.prepare_c675_anchor_request(db, "P1-S5-TEST-LAB")
    anchor_key = ed25519.Ed25519PrivateKey.generate()
    anchor_service = c675.G4QExternalStateAnchorCandidate(
        tmp_path / "native-c675.sqlite", "SYNTHETIC-C675", anchor_key)
    published = publish_c675_mandate_anchor_candidate(
        request, anchor_service=anchor_service, nonce="synthetic-c675-anchor-nonce-001")
    assert published["status"] == "PUBLISHED_LAB_ONLY"
    assert published["native_publisher"] == "G4QExternalStateAnchorCandidate.publish_anchor"
    assert published["sovereign_anchor"] is False
    public_key_path = tmp_path / "synthetic-c675-public.pem"
    public_key_path.write_bytes(anchor_key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
    verified = verify_c675_mandate_anchor(request, published["native_publisher_result"],
        signer_public_key_path=public_key_path, recognized_signer_ids={"SYNTHETIC-C675"},
        c655_registry=registry, c675_anchor_service=anchor_service)
    assert verified["cryptographic_signature_valid"] is True
    assert verified["native_chain_verified"] is True, verified.get("native_c655_snapshot_review_error")
    assert verified["signer_policy_recognized"] is True
    assert verified["authorizing"] is False
    assert verified["sovereign_anchor"] is False
    stored_record = registry_extension.read_candidate_mandate(db, candidate["mandate_id"])
    c875 = __import__("scripts.obsidia_p1_vertical_convergence_v1", fromlist=["resolve_c875_mandate_chain"])
    resolution = c875.resolve_c875_mandate_chain(
        mandate_records=[stored_record], c675_request=request,
        c675_anchor_verification=verified, g4q_evidence=None,
        genesis_transition=None, origin_authority=None,
        identity="FOUNDER-ETIENNE", function="ADMINISTRATOR",
        jurisdiction="P1_G4Q_LAB", operation="review")
    assert "C675_REQUEST_DOES_NOT_BIND_THE_C655_EXTENSION_AND_MANDATES" not in resolution["blockers"]
    assert resolution["deterministic_input_sha256"]
    assert resolution["mandate_revocation_review"] == "CANDIDATE_ONLY_NO_ACTIVE_AUTHORITY"

    # A later candidate extension makes the earlier anchor stale for the
    # complete C655 mandate state, even though its historical signature stays valid.
    later = mandate()
    later["mandate_id"] = "M-ADMIN-2"
    registry_extension.stage_candidate_mandate(db, later,
        stored_utc=datetime.now(timezone.utc).isoformat())
    stale = verify_c675_mandate_anchor(request, published["native_publisher_result"],
        signer_public_key_path=public_key_path, recognized_signer_ids={"SYNTHETIC-C675"},
        c655_registry=registry, c675_anchor_service=anchor_service)
    assert stale["cryptographic_signature_valid"] is True
    assert stale["native_c655_extension_current"] is False
    assert stale["native_chain_verified"] is False
    assert stale["authorizing"] is False
    stale_resolution = c875.resolve_c875_mandate_chain(
        mandate_records=[stored_record], c675_request=request,
        c675_anchor_verification=stale, g4q_evidence=None,
        genesis_transition=None, origin_authority=None,
        identity="FOUNDER-ETIENNE", function="ADMINISTRATOR",
        jurisdiction="P1_G4Q_LAB", operation="review")
    assert "C675_NATIVE_CHAIN_C655_HISTORY_OR_CURRENT_EXTENSION_UNVERIFIED" in stale_resolution["blockers"]


def test_admin_cli_prepares_end_to_end_g4q_transition_from_existing_g4p(tmp_path):
    declaration_path = tmp_path / "declaration.json"
    declaration_path.write_text(json.dumps(declaration()), encoding="utf-8")
    output = tmp_path / "g4q-transition.json"
    result = admin_main(["founder", "g4q-prepare", "--declaration", str(declaration_path),
                         "--output", str(output)])
    assert result == 0
    transition = json.loads(output.read_text(encoding="utf-8"))
    assert transition["g4p"]["cryptographic_chain_verified"] is True
    assert transition["g4q"]["binding_input"]["signature_base64"] is None
    assert transition["registration_request"]["registered"] is False
    assert transition["authorizing"] is False


def test_admin_cli_stages_candidate_and_prepares_c675_request_in_same_c655_file(tmp_path, monkeypatch):
    db = tmp_path / "native-c655.sqlite"
    _create_native_c655_fixture(db)
    monkeypatch.setattr(registry_extension, "G4Q_LAB_ROOT", tmp_path)
    mandate_path = tmp_path / "mandate.json"
    mandate_path.write_text(json.dumps(mandate()), encoding="utf-8")
    result = admin_main(["founder", "mandate-stage", "--db", str(db),
                         "--mandate", str(mandate_path)])
    assert result == 0
    staged = registry_extension.read_candidate_mandate(db, "M-ADMIN-1")
    assert staged["status"] == "CANDIDATE_STORED_UNANCHORED"
    output = tmp_path / "c675-request.json"
    result = admin_main(["founder", "mandate-anchor-request", "--db", str(db),
                         "--registry-id", "P1-TEST-LAB", "--output", str(output)])
    assert result == 0
    request = json.loads(output.read_text(encoding="utf-8"))
    assert request["authority_extension"]["candidate_count"] == 1
    assert request["published"] is False
