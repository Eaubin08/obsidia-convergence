import json
import sqlite3
from datetime import datetime, timedelta, timezone
import pytest

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519

from scripts.obsidia_founder_genesis_candidate_v1 import prepare_authority_mandate
from scripts import obsidia_p1_authority_registry_extension_v1 as extension
from scripts.obsidia_p1_vertical_convergence_v1 import resolve_c875_mandate_chain


def _native_c655(path, module):
    issuer = ed25519.Ed25519PrivateKey.generate()
    admin = ed25519.Ed25519PrivateKey.generate()
    receipt = ed25519.Ed25519PrivateKey.generate()
    trust = module.LabTrustContext("LAB-ISSUER", issuer.public_key(),
        "LAB-ADMIN", admin.public_key(), receipt, lab_only=True)
    return module.G4QLabRegistry(path, trust), admin


def _mandate(mandate_id="M-LIFECYCLE-1", *, valid_from="2026-01-01T00:00:00Z",
             expires="2030-01-01T00:00:00Z"):
    return prepare_authority_mandate(
        mandate_id=mandate_id, holder_id="actor:lab-user", function="registrar",
        jurisdiction="jurisdiction:lab-alpha", rights=["read", "review"],
        duties=["record_events"], limits=["no_execution_authority"],
        origin_authority_ref="authority:lab-root", source_declaration_sha256="a" * 64,
        provenance_refs=["evidence:synthetic-lab"], delegable_rights=["read"],
        delegation_conditions=["same-jurisdiction-only"],
        valid_from_utc=valid_from, expires_utc=expires)


def _stage_native_candidate(db, registry, admin_key, mandate):
    digest = extension.validate_candidate_mandate(mandate)["mandate_sha256"]
    with registry._connection() as con:
        version = int(registry._meta(con)["version"])
    approval = {"schema": "OBSIDIA_C655_LAB_MANDATE_EVENT_APPROVAL_V1",
        "operation": "MANDATE_CANDIDATE_STAGED", "admin_id": registry.trust.admin_id,
        "mandate_id": mandate["mandate_id"], "mandate_sha256": digest,
        "nonce": "lab-stage-nonce-" + mandate["mandate_id"],
        "expected_registry_version": version, "scope": "C655_CANDIDATE_STAGING_ONLY",
        "expires_utc": (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()}
    approval["signature_base64"] = registry._native_module.sign_object(admin_key, approval) if hasattr(registry, "_native_module") else None
    # The native module owns the lab approval signing helper.
    if approval["signature_base64"] is None:
        from scripts.obsidia_p1_genesis_g4q_v1 import C675_ROOT
        native = extension._native_module("s11_c655_signer", C675_ROOT / "src" / "g4q_lab_registry.py")
        approval["signature_base64"] = native.sign_object(admin_key, {k: v for k, v in approval.items() if k != "signature_base64"})
    return extension.stage_candidate_mandate_with_native_event_lab(
        db, mandate, registry=registry, nonce=approval["nonce"], approval=approval)


def _lifecycle_event(db, registry, admin_key, mandate_id, operation, nonce, payload=None):
    from scripts.obsidia_p1_genesis_g4q_v1 import C675_ROOT
    native = extension._native_module("s11_c655_lifecycle_signer", C675_ROOT / "src" / "g4q_lab_registry.py")
    request = extension.prepare_mandate_lifecycle_approval_request_lab(
        db, mandate_id, operation=operation, nonce=nonce, admin_id=registry.trust.admin_id,
        payload=payload or {},
        expires_utc=(datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat())
    approval = dict(request["approval_body"])
    approval["signature_base64"] = native.sign_object(admin_key, approval)
    return extension.record_mandate_lifecycle_event_lab(
        db, mandate_id, registry=registry, operation=operation, nonce=nonce,
        approval=approval, payload=payload or {})


def _restoration_review(mandate, lifecycle, restorer_ref, *, categories=None, reviewed_at=None,
                        requested_rights=None):
    reviewed_at = reviewed_at or datetime.now(timezone.utc)
    names = set(categories) if categories is not None else {"assignment_conditions", "facts_and_gravity",
        "corrections", "current_evidence", "applicable_restrictions", "historical_events"}
    if categories is None and lifecycle["status"] == "REVOKED":
        names.add("revocation_disposition")
    evidence_ref = lambda name: {"evidence_ref": f"lab:{name}", "source_ref": "source:synthetic-lab",
        "sha256": (name.encode("utf-8").hex() + "0" * 64)[:64],
        "provenance_ref": f"provenance:{name}", "observed_at_utc": reviewed_at.isoformat()}
    return {"schema": "OBSIDIA_C655_CONDITIONAL_RESTORATION_REVIEW_V1",
        "mandate_id": mandate["mandate_id"],
        "mandate_sha256": extension.validate_candidate_mandate(mandate)["mandate_sha256"],
        "prior_lifecycle_head_sha256": lifecycle["lifecycle_head_sha256"],
        "prior_lifecycle_event_ids": list(lifecycle["event_ids"]),
        "prior_effective_status": lifecycle["status"],
        "competent_authority_ref": mandate["origin_authority_ref"],
        "competent_authority_mandate_ref": mandate["origin_authority_ref"],
        "competent_authority_mandate_sha256": "a" * 64,
        "restorer_ref": restorer_ref, "subject_ref": mandate["holder"],
        "function_ref": mandate["function"], "jurisdiction_ref": mandate["jurisdiction"],
        "reviewed_at_utc": reviewed_at.isoformat(),
        "requested_rights": list(requested_rights or mandate["rights"]),
        "condition_reviews": {name: {"status": "SUPPORTED_SYNTHETIC_LAB",
            "evidence_refs": [evidence_ref(name)]} for name in sorted(names)},
        "qualification_snapshot": None, "organization_relation_evidence_reviews": {},
        "review_status": "CONDITIONS_REVIEWED_SYNTHETIC_LAB",
        "laboratory_only": True, "authorizing": False}


def test_s11_lifecycle_uses_native_c655_receipts_and_c675_c875_current_snapshot(tmp_path, monkeypatch):
    monkeypatch.setattr(extension, "G4Q_LAB_ROOT", tmp_path)
    from scripts.obsidia_p1_genesis_g4q_v1 import C675_ROOT
    c655 = extension._native_module("s11_c655_registry", C675_ROOT / "src" / "g4q_lab_registry.py")
    c675 = extension._native_module("s11_c675_anchor", C675_ROOT / "src" / "g4q_external_state_anchor.py")
    db = tmp_path / "existing-c655.sqlite"
    registry, admin_key = _native_c655(db, c655)
    candidate = _mandate()
    staged = _stage_native_candidate(db, registry, admin_key, candidate)
    assert staged["status"] == "CANDIDATE_NATIVE_EVENT_APPENDED_LAB_ONLY"
    assert staged["registered"] is False

    restricted = _lifecycle_event(db, registry, admin_key, candidate["mandate_id"],
        "RESTRICT", "lab-restrict-nonce-0001", {"effective_rights": ["review"]})
    assert restricted["status"] == "LIFECYCLE_EVENT_APPENDED_LAB_ONLY"
    assert restricted["effective_status"] == "RESTRICTED"
    assert restricted["permission_active"] is False
    assert restricted["sovereign_registration"] is False
    assert restricted["native_history_verification"]["valid"] is True

    record = extension.read_candidate_mandate(db, candidate["mandate_id"])
    assert record["effective_status"] == "RESTRICTED"
    assert record["effective_rights"] == ["review"]
    assert record["lifecycle"]["lifecycle_chain_valid"] is True
    assert record["native_lifecycle_event_count"] == 1

    request = extension.prepare_c675_anchor_request(db, "P1-S11-LAB")
    bound = request["candidate_anchor_payload"]["authority_extension"]
    assert bound["lifecycle_event_count"] == 1
    assert bound["effective_status_by_mandate_id"][candidate["mandate_id"]] == "RESTRICTED"
    assert bound["effective_rights_by_mandate_id"][candidate["mandate_id"]] == ["review"]

    anchor_key = ed25519.Ed25519PrivateKey.generate()
    anchor_service = c675.G4QExternalStateAnchorCandidate(
        tmp_path / "c675-lab.sqlite", "SYNTHETIC-C675", anchor_key)
    published = extension.publish_c675_mandate_anchor_candidate(
        request, anchor_service=anchor_service, nonce="lab-c675-s11-nonce-0001")
    public_key = tmp_path / "c675-lab-public.pem"
    public_key.write_bytes(anchor_key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
    verified = extension.verify_c675_mandate_anchor(request, published["native_publisher_result"],
        signer_public_key_path=public_key, recognized_signer_ids={"SYNTHETIC-C675"},
        c655_registry=registry, c675_anchor_service=anchor_service)
    assert verified["cryptographic_signature_valid"] is True
    assert verified["native_chain_verified"] is True
    assert verified["native_c655_extension_current"] is True
    assert verified["sovereign_anchor"] is False

    resolution = resolve_c875_mandate_chain(mandate_records=[record], c675_request=request,
        c675_anchor_verification=verified, g4q_evidence=None, genesis_transition=None,
        origin_authority=None, identity="actor:lab-user", function="registrar",
        jurisdiction="jurisdiction:lab-alpha", operation="review")
    assert "C675_REQUEST_DOES_NOT_BIND_THE_C655_EXTENSION_AND_MANDATES" not in resolution["blockers"]
    assert "C655_MANDATE_LIFECYCLE_STATE_NOT_CURRENTLY_CANDIDATE" in resolution["blockers"]
    assert resolution["authority_granted"] is False
    assert resolution["execution_authorized"] is False

    suspended = _lifecycle_event(db, registry, admin_key, candidate["mandate_id"],
        "SUSPEND", "lab-suspend-nonce-0001")
    assert suspended["effective_status"] == "SUSPENDED"
    assert extension.read_candidate_mandate(db, candidate["mandate_id"])["effective_rights"] == []
    revoked = _lifecycle_event(db, registry, admin_key, candidate["mandate_id"],
        "REVOKE", "lab-revoke-nonce-0001")
    assert revoked["effective_status"] == "REVOKED"
    assert revoked["native_history_verification"]["valid"] is True
    assert extension.read_candidate_mandate(db, candidate["mandate_id"])["revocation_status"] == "REVOKED"

    with sqlite3.connect(db) as con:
        con.execute("UPDATE authority_mandate_lifecycle_events SET event_json=? WHERE sequence=2",
                    (json.dumps({"tampered": True}),))
    tampered = extension.read_candidate_mandate(db, candidate["mandate_id"])
    assert tampered["status"] == "HOLD_EXTENSION_ROW_INVALID"
    assert tampered["authorizing"] is False


def _qualification_policy(now):
    return {"schema": extension.CONTEXTUAL_QUALIFICATION_POLICY_SCHEMA,
        "policy_id": "org-policy:lab-alpha", "policy_version": "1",
        "status": "LAB_ONLY", "jurisdiction_refs": ["jurisdiction:lab-alpha"],
        "function_refs": ["registrar"], "principal_kinds": ["individual"],
        "valid_from_utc": (now - timedelta(days=1)).isoformat(),
        "expires_utc": (now + timedelta(days=30)).isoformat(),
        "evidence_expression": {"all_of": ["CIVIL_CERTIFICATION"], "any_of": []},
        "provisional": {"enabled": True, "max_duration_seconds": 7200,
            "max_cumulative_duration_seconds": 10800, "max_renewals": 1,
            "allowed_operation_refs": ["read"], "allowed_rights": ["read"],
            "forbidden_operation_refs": ["execute"], "requires_reason": True,
            "requires_missing_evidence": True},
        "restricted_rules": [],
        "non_derogable_operation_refs": sorted(extension.NON_DEROGABLE_QUALIFICATION_OPERATIONS),
        "authority_mandate_ref": "mandate:lab-root",
        "authority_mandate_sha256": "b" * 64,
        "policy_authentication": {"laboratory_only": True, "authorizing": False}}


def _qualification_request(mandate, policy, now, *, qualification_id="qual-1", expiry_seconds=600,
                           operation="read", rights=None, renewal_number=0, cumulative=0, previous=None):
    return extension.prepare_contextual_qualification_request(
        qualification_id=qualification_id, beneficiary_ref=mandate["holder"],
        stable_subject_anchor_sha256="c" * 64, principal_kind="individual",
        function_ref=mandate["function"], jurisdiction_ref=mandate["jurisdiction"],
        authority_origin_ref=mandate["origin_authority_ref"], mandate_id=mandate["mandate_id"],
        mandate_sha256=extension.validate_candidate_mandate(mandate)["mandate_sha256"],
        requested_operation_ref=operation, requested_rights=rights or ["read"],
        responsibilities=["record_events"], duties=mandate["duties"], limits=mandate["limits"],
        qualification_reason="civil proof pending; limited read activity", evidence=[{
            "evidence_ref": "evidence:civil-pending", "kind": "CIVIL_CERTIFICATION",
            "sha256": "d" * 64, "source_ref": "issuer:unrecognized-pending",
            "scope_ref": mandate["jurisdiction"], "issued_utc": now.isoformat(),
            "expires_utc": (now + timedelta(days=1)).isoformat()}],
        missing_evidence=["CIVIL_CERTIFICATION"], provisional_level="LOW_RISK_LIMITED",
        risk_context_ref="risk-context:lab-read", policy=policy,
        starts_utc=(now - timedelta(seconds=1)).isoformat(),
        expires_utc=(now + timedelta(seconds=expiry_seconds)).isoformat(),
        obligations=["obtain civil attestation"], prohibited_operations=["execute"],
        suspension_conditions=["mandate suspended"], revocation_conditions=["issuer revokes"],
        reevaluation_conditions=["new evidence received"], authority_signature_ref=None,
        evidence_refs=["evidence:civil-pending"], previous_qualification_ref=previous,
        renewal_number=renewal_number, cumulative_provisional_seconds=cumulative)["qualification"]


def _qualification_event(db, registry, admin_key, mandate, policy, now, *, nonce="lab-qualification-nonce-0001",
                         qualification=None, evidence_reviews=None):
    from scripts.obsidia_p1_genesis_g4q_v1 import C675_ROOT
    native = extension._native_module("s11_c655_qualification_signer", C675_ROOT / "src" / "g4q_lab_registry.py")
    qualification = qualification or _qualification_request(mandate, policy, now)
    payload = extension.build_mandate_qualification_snapshot(db, mandate["mandate_id"],
        qualification=qualification, policy=policy, evidence_reviews=evidence_reviews or {}, evaluated_at_utc=now.isoformat())
    request = extension.prepare_mandate_lifecycle_approval_request_lab(
        db, mandate["mandate_id"], operation="QUALIFICATION_UPDATE", nonce=nonce,
        admin_id=registry.trust.admin_id, payload=payload,
        expires_utc=(datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat())
    approval = dict(request["approval_body"])
    approval["signature_base64"] = native.sign_object(admin_key, approval)
    result = extension.record_mandate_lifecycle_event_lab(db, mandate["mandate_id"],
        registry=registry, operation="QUALIFICATION_UPDATE", nonce=nonce,
        approval=approval, payload=payload, now=datetime.now(timezone.utc))
    return result, qualification


def test_contextual_provisional_qualification_is_scoped_logged_and_expiry_removes_rights(tmp_path, monkeypatch):
    monkeypatch.setattr(extension, "G4Q_LAB_ROOT", tmp_path)
    from scripts.obsidia_p1_genesis_g4q_v1 import C675_ROOT
    c655 = extension._native_module("contextual_c655_registry", C675_ROOT / "src" / "g4q_lab_registry.py")
    db = tmp_path / "existing-c655.sqlite"
    registry, admin_key = _native_c655(db, c655)
    mandate = _mandate("M-QUALIFICATION-1")
    _stage_native_candidate(db, registry, admin_key, mandate)
    now = datetime.now(timezone.utc)
    policy = _qualification_policy(now)
    result, qualification = _qualification_event(db, registry, admin_key, mandate, policy, now)
    assert result["status"] == "LIFECYCLE_EVENT_APPENDED_LAB_ONLY"
    assert result["authorizing"] is False and result["sovereign_registration"] is False

    record = extension.read_candidate_mandate(db, mandate["mandate_id"], now=now)
    assert record["qualification_state"] == "PROVISIONAL"
    assert record["effective_qualification_rights"] == ["read"]
    assert record["qualification_operation_refs"] == ["read"]
    assert record["permission_active"] is False and record["lifecycle"]["lifecycle_chain_valid"] is True

    c675_request = extension.prepare_c675_anchor_request(db, "P1-QUAL-LAB", now=now)
    bound = c675_request["candidate_anchor_payload"]["authority_extension"]
    assert bound["qualification_state_by_mandate_id"][mandate["mandate_id"]] == "PROVISIONAL"
    assert bound["qualification_record_sha256_by_mandate_id"][mandate["mandate_id"]] == extension.sha256(extension.canonical(qualification))
    c875 = resolve_c875_mandate_chain(mandate_records=[record], c675_request=c675_request,
        c675_anchor_verification=None, g4q_evidence=None, genesis_transition=None,
        origin_authority=None, identity="actor:lab-user", function="registrar",
        jurisdiction="jurisdiction:lab-alpha", operation="read")
    assert not any("QUALIFICATION" in blocker for blocker in c875["blockers"])
    assert "C675_REQUEST_DOES_NOT_BIND_QUALIFICATION_STATES" not in c875["blockers"]
    out_of_scope = resolve_c875_mandate_chain(mandate_records=[record], c675_request=c675_request,
        c675_anchor_verification=None, g4q_evidence=None, genesis_transition=None,
        origin_authority=None, identity="actor:lab-user", function="registrar",
        jurisdiction="jurisdiction:lab-alpha", operation="review")
    assert "OPERATION_OUTSIDE_CONTEXTUAL_QUALIFICATION" in out_of_scope["blockers"]
    expired_at = now + timedelta(seconds=601)
    expired = extension.read_candidate_mandate(db, mandate["mandate_id"], now=expired_at)
    assert expired["qualification_state"] == "EXPIRED"
    assert expired["effective_qualification_rights"] == []
    assert expired["qualification_operation_refs"] == []
    expired_snapshot = extension.prepare_c675_anchor_request(db, "P1-QUAL-LAB", now=expired_at)
    assert expired_snapshot["candidate_anchor_payload"]["authority_extension"]["qualification_state_by_mandate_id"][mandate["mandate_id"]] == "EXPIRED"


def test_new_verified_lab_evidence_reevaluates_without_restarting_provisional_deadline(tmp_path, monkeypatch):
    monkeypatch.setattr(extension, "G4Q_LAB_ROOT", tmp_path)
    from scripts.obsidia_p1_genesis_g4q_v1 import C675_ROOT
    c655 = extension._native_module("contextual_upgrade_c655_registry", C675_ROOT / "src" / "g4q_lab_registry.py")
    db = tmp_path / "existing-c655.sqlite"
    registry, admin_key = _native_c655(db, c655)
    mandate = _mandate("M-QUALIFICATION-UPGRADE")
    _stage_native_candidate(db, registry, admin_key, mandate)
    now = datetime.now(timezone.utc)
    policy = _qualification_policy(now)
    _qualification_event(db, registry, admin_key, mandate, policy, now)
    prior = extension.read_candidate_mandate(db, mandate["mandate_id"], now=now)["qualification_record"]
    new_evidence = {"evidence_ref": "evidence:civil-arrived", "kind": "CIVIL_CERTIFICATION",
        "sha256": "e" * 64, "source_ref": "issuer:synthetic-lab-only",
        "scope_ref": mandate["jurisdiction"], "issued_utc": now.isoformat(),
        "expires_utc": (now + timedelta(days=1)).isoformat()}
    review = {"status": "VERIFIED_LAB_ONLY", "laboratory_only": True,
        "evidence_ref": new_evidence["evidence_ref"], "sha256": new_evidence["sha256"],
        "subject_anchor_sha256": prior["stable_subject_anchor_sha256"],
        "scope_ref": new_evidence["scope_ref"]}
    reevaluated = extension.prepare_contextual_qualification_reevaluation(db, mandate["mandate_id"],
        qualification_id="qual-upgraded", new_evidence=[new_evidence],
        evidence_reviews={new_evidence["evidence_ref"]: review}, now=now)
    assert reevaluated["review"]["qualification_state"] == "QUALIFIED"
    assert reevaluated["deadline_preserved"] is True
    assert reevaluated["renewal_history_preserved"] is True
    assert reevaluated["authorizing"] is False
    appended, _ = _qualification_event(db, registry, admin_key, mandate, policy, now,
        nonce="lab-qualification-upgrade-nonce", qualification=reevaluated["qualification"],
        evidence_reviews=reevaluated["evidence_reviews"])
    assert appended["status"] == "LIFECYCLE_EVENT_APPENDED_LAB_ONLY"
    current = extension.read_candidate_mandate(db, mandate["mandate_id"], now=now)
    assert current["qualification_state"] == "QUALIFIED"
    assert current["qualification_record"]["expires_utc"] == prior["expires_utc"]


def test_contextual_qualification_holds_without_policy_and_blocks_non_derogable_or_right_escalation(tmp_path):
    now = datetime.now(timezone.utc)
    mandate = _mandate("M-QUALIFICATION-2")
    policy = _qualification_policy(now)
    qualification = _qualification_request(mandate, policy, now)
    no_policy = extension.evaluate_contextual_qualification_request(qualification, None, {}, now=now, laboratory=True)
    assert no_policy["status"] == "HOLD"
    assert no_policy["authorizing"] is False
    caller_claimed_evidence = {qualification["evidence"][0]["evidence_ref"]: {
        "status": "VERIFIED_AUTHENTICATED_EVIDENCE", "native_consumer_verified": True,
        "issuer_recognized": True, "evidence_ref": qualification["evidence"][0]["evidence_ref"],
        "sha256": qualification["evidence"][0]["sha256"],
        "subject_anchor_sha256": qualification["stable_subject_anchor_sha256"],
        "scope_ref": qualification["evidence"][0]["scope_ref"]}}
    production_hold = extension.evaluate_contextual_qualification_request(qualification, policy,
        caller_claimed_evidence, now=now, laboratory=False, mandate_rights=mandate["rights"])
    assert production_hold["status"] == "HOLD"
    assert production_hold["reason"] == "QUALIFICATION_POLICY_RECOGNITION_REQUIRED"
    forbidden = _qualification_request(mandate, policy, now, operation="OVERRIDE_KX108_EXECUTION_ADMISSIBILITY")
    denied = extension.evaluate_contextual_qualification_request(forbidden, policy, {}, now=now,
        laboratory=True, mandate_rights=mandate["rights"])
    assert denied["status"] == "BLOCK"
    excess = _qualification_request(mandate, policy, now, rights=["read", "admin"])
    denied_excess = extension.evaluate_contextual_qualification_request(excess, policy, {}, now=now,
        laboratory=True, mandate_rights=mandate["rights"])
    assert denied_excess["status"] == "BLOCK"


def test_organization_attestation_is_scoped_to_issuer_mandate_and_not_civil_identity():
    now = datetime.now(timezone.utc)
    mandate = _mandate("M-ORGANIZATION-SCOPE")
    policy = _qualification_policy(now)
    policy["evidence_expression"] = {"all_of": ["EMPLOYER_ATTESTATION"], "any_of": []}
    qualification = _qualification_request(mandate, policy, now)
    item = qualification["evidence"][0]
    item.update({"kind": "EMPLOYER_ATTESTATION", "issuer_authority_ref": "org:lab-alpha",
        "assertion_refs": ["organization_membership", "function:registrar"]})
    item["source_ref"] = "org:lab-alpha"
    qualification["missing_evidence"] = []
    lab_review = {"status": "VERIFIED_LAB_ONLY", "laboratory_only": True,
        "evidence_ref": item["evidence_ref"], "sha256": item["sha256"],
        "subject_anchor_sha256": qualification["stable_subject_anchor_sha256"],
        "scope_ref": item["scope_ref"], "issuer_authority_ref": "org:lab-alpha",
        "issuer_mandate_sha256": "f" * 64, "issuer_mandate_chain_verified": True,
        "issuer_jurisdiction_ref": mandate["jurisdiction"],
        "issuer_scope_refs": [mandate["jurisdiction"]],
        "assertion_refs": ["organization_membership", "function:registrar"]}
    review = extension.evaluate_contextual_qualification_request(qualification, policy,
        {item["evidence_ref"]: lab_review}, now=now, laboratory=True, mandate_rights=mandate["rights"])
    assert review["qualification_state"] == "QUALIFIED"
    assert review["effective_rights"] == ["read"]
    assert review["authorizing"] is False
    assert "civil_identity" not in item["assertion_refs"]
    lab_review["issuer_scope_refs"] = ["jurisdiction:unrelated"]
    out_of_scope = extension.evaluate_contextual_qualification_request(qualification, policy,
        {item["evidence_ref"]: lab_review}, now=now, laboratory=True, mandate_rights=mandate["rights"])
    assert out_of_scope["qualification_state"] == "UNQUALIFIED"


def test_c875_holds_only_a_mandate_requiring_missing_contextual_qualification(tmp_path, monkeypatch):
    monkeypatch.setattr(extension, "G4Q_LAB_ROOT", tmp_path)
    from scripts.obsidia_p1_genesis_g4q_v1 import C675_ROOT
    c655 = extension._native_module("contextual_required_c655_registry", C675_ROOT / "src" / "g4q_lab_registry.py")
    db = tmp_path / "existing-c655.sqlite"
    registry, admin_key = _native_c655(db, c655)
    mandate = _mandate("M-QUALIFICATION-REQUIRED")
    mandate["qualification_required"] = True
    _stage_native_candidate(db, registry, admin_key, mandate)
    record = extension.read_candidate_mandate(db, mandate["mandate_id"])
    c675_request = extension.prepare_c675_anchor_request(db, "P1-QUAL-REQUIRED-LAB")
    resolution = resolve_c875_mandate_chain(mandate_records=[record], c675_request=c675_request,
        c675_anchor_verification=None, g4q_evidence=None, genesis_transition=None,
        origin_authority=None, identity="actor:lab-user", function="registrar",
        jurisdiction="jurisdiction:lab-alpha", operation="read")
    assert "C655_REQUIRED_CONTEXTUAL_QUALIFICATION_MISSING" in resolution["blockers"]
    assert resolution["execution_authorized"] is False


def test_contextual_qualification_prevents_subject_policy_renewal_counter_reset(tmp_path, monkeypatch):
    monkeypatch.setattr(extension, "G4Q_LAB_ROOT", tmp_path)
    from scripts.obsidia_p1_genesis_g4q_v1 import C675_ROOT
    c655 = extension._native_module("contextual_reset_c655_registry", C675_ROOT / "src" / "g4q_lab_registry.py")
    db = tmp_path / "existing-c655.sqlite"
    registry, admin_key = _native_c655(db, c655)
    mandate = _mandate("M-QUALIFICATION-3")
    _stage_native_candidate(db, registry, admin_key, mandate)
    now = datetime.now(timezone.utc)
    policy = _qualification_policy(now)
    _qualification_event(db, registry, admin_key, mandate, policy, now)
    second_now = datetime.now(timezone.utc)
    renewal = _qualification_request(mandate, policy, second_now, qualification_id="qual-2",
        renewal_number=0, cumulative=0, previous=None)
    payload = extension.build_mandate_qualification_snapshot(db, mandate["mandate_id"],
        qualification=renewal, policy=policy, evidence_reviews={}, evaluated_at_utc=second_now.isoformat())
    request = extension.prepare_mandate_lifecycle_approval_request_lab(db, mandate["mandate_id"],
        operation="QUALIFICATION_UPDATE", nonce="lab-qualification-reset-nonce", admin_id=registry.trust.admin_id,
        payload=payload, expires_utc=(datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat())
    native = extension._native_module("s11_c655_qualification_signer_reset", C675_ROOT / "src" / "g4q_lab_registry.py")
    approval = dict(request["approval_body"])
    approval["signature_base64"] = native.sign_object(admin_key, approval)
    with pytest.raises(ValueError, match="REVIEW_MISMATCH"):
        extension.record_mandate_lifecycle_event_lab(db, mandate["mandate_id"], registry=registry,
            operation="QUALIFICATION_UPDATE", nonce="lab-qualification-reset-nonce",
            approval=approval, payload=payload)


def test_admin_cli_prepares_qualification_lifecycle_request_without_mutation(tmp_path, monkeypatch):
    monkeypatch.setattr(extension, "G4Q_LAB_ROOT", tmp_path)
    from scripts.obsidia_p1_genesis_g4q_v1 import C675_ROOT
    from scripts.obsidia_p1_admin_cli_v1 import main as admin_main
    c655 = extension._native_module("contextual_cli_c655_registry", C675_ROOT / "src" / "g4q_lab_registry.py")
    db = tmp_path / "existing-c655.sqlite"
    registry, admin_key = _native_c655(db, c655)
    mandate = _mandate("M-QUALIFICATION-CLI")
    _stage_native_candidate(db, registry, admin_key, mandate)
    now = datetime.now(timezone.utc)
    policy = _qualification_policy(now)
    qualification = _qualification_request(mandate, policy, now)
    bundle_path, output_path = tmp_path / "qualification-bundle.json", tmp_path / "qualification-request.json"
    bundle_path.write_text(json.dumps({"qualification": qualification, "policy": policy,
        "evidence_reviews": {}, "evaluated_at_utc": now.isoformat()}), encoding="utf-8")
    with registry._connection() as con:
        before = (int(registry._meta(con)["version"]), registry._meta(con)["state_sha256"])
    result = admin_main(["founder", "mandate-qualification-request", "--db", str(db),
        "--mandate-id", mandate["mandate_id"], "--admin-id", "LAB-ADMIN",
        "--bundle", str(bundle_path), "--nonce", "synthetic-cli-qualification-nonce-01",
        "--output", str(output_path)])
    assert result == 0
    prepared = json.loads(output_path.read_text(encoding="utf-8"))
    assert prepared["status"] == "PREPARED_UNSIGNED_LAB_ONLY"
    assert prepared["approval_signature_required"] is True
    assert prepared["registry_mutated"] is False
    with registry._connection() as con:
        after = (int(registry._meta(con)["version"]), registry._meta(con)["state_sha256"])
    assert before == after


def test_s11_cli_prepares_unsigned_lifecycle_request_without_mutating_registry(tmp_path, monkeypatch):
    from scripts.obsidia_p1_admin_cli_v1 import main as admin_main
    from scripts.obsidia_p1_genesis_g4q_v1 import C675_ROOT
    monkeypatch.setattr(extension, "G4Q_LAB_ROOT", tmp_path)
    c655 = extension._native_module("s11_cli_c655_registry", C675_ROOT / "src" / "g4q_lab_registry.py")
    db = tmp_path / "existing-c655.sqlite"
    registry, _admin_key = _native_c655(db, c655)
    candidate = _mandate()
    extension.stage_candidate_mandate(db, candidate,
        stored_utc=datetime.now(timezone.utc).isoformat())
    with registry._connection() as con:
        before = (int(registry._meta(con)["version"]), registry._meta(con)["state_sha256"])
    output = tmp_path / "lifecycle-request.json"
    result = admin_main(["founder", "mandate-lifecycle-request", "--db", str(db),
        "--mandate-id", candidate["mandate_id"], "--admin-id", "LAB-ADMIN",
        "--operation", "RESTRICT", "--nonce", "synthetic-cli-lifecycle-nonce-01",
        "--payload", str(tmp_path / "payload.json"), "--output", str(output)])
    # Missing optional payload files are rejected instead of silently turning
    # a restriction into an empty or broader permission set.
    assert result != 0
    payload_path = tmp_path / "payload.json"
    payload_path.write_text(json.dumps({"effective_rights": ["review"]}), encoding="utf-8")
    result = admin_main(["founder", "mandate-lifecycle-request", "--db", str(db),
        "--mandate-id", candidate["mandate_id"], "--admin-id", "LAB-ADMIN",
        "--operation", "RESTRICT", "--nonce", "synthetic-cli-lifecycle-nonce-02",
        "--payload", str(payload_path), "--output", str(output)])
    assert result == 0
    request = json.loads(output.read_text(encoding="utf-8"))
    assert request["status"] == "PREPARED_UNSIGNED_LAB_ONLY"
    assert request["approval_signature_required"] is True
    assert request["permission_active"] is False
    with registry._connection() as con:
        after = (int(registry._meta(con)["version"]), registry._meta(con)["state_sha256"])
    assert after == before


def test_s11_registration_receipt_consumer_separates_signature_from_registrar_recognition(
        tmp_path):
    candidate = _mandate()
    mandate_hash = extension.validate_candidate_mandate(candidate)["mandate_sha256"]
    key = ed25519.Ed25519PrivateKey.generate()
    public_key = tmp_path / "synthetic-lab-registrar-public.pem"
    public_key.write_bytes(key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
    now = datetime.now(timezone.utc)
    receipt = {"schema": extension.C655_REGISTRATION_RECEIPT_SCHEMA,
        "environment": "LAB_ONLY", "registrar_id": "SYNTHETIC-LAB-REGISTRAR",
        "registry_id": "P1-S11-LAB", "mandate_id": candidate["mandate_id"],
        "mandate_sha256": mandate_hash, "registration_status": "REGISTERED",
        "revocation_status": "NOT_REVOKED", "registry_version": 1,
        "state_sha256": "b" * 64,
        "event_receipt": {"schema": "OBSIDIA_C655_NATIVE_MANDATE_EVENT_RECEIPT_V1",
            "event_id": "lab-event-1", "operation": "MANDATE_REGISTERED",
            "registry_id": "P1-S11-LAB", "mandate_id": candidate["mandate_id"],
            "mandate_sha256": mandate_hash, "registry_version_before": 0,
            "registry_version_after": 1, "state_sha256_before": "c" * 64,
            "state_sha256": "b" * 64, "nonce_sha256": "d" * 64,
            "occurred_utc": now.isoformat(), "signature_algorithm": "Ed25519"},
        "issued_utc": now.isoformat(),
        "expires_utc": (now + timedelta(minutes=5)).isoformat(),
        "signature_algorithm": "Ed25519"}
    receipt["event_receipt"]["signature_base64"] = __import__("base64").b64encode(
        key.sign(extension.canonical(receipt["event_receipt"]))).decode("ascii")
    receipt["signature_base64"] = __import__("base64").b64encode(
        key.sign(extension.canonical(receipt))).decode("ascii")
    reviewed = extension.verify_c655_mandate_registration_receipt(
        receipt, candidate, expected_registry_id="P1-S11-LAB",
        signer_public_key_path=public_key, now=now)
    assert reviewed["cryptographic_signature_valid"] is True
    assert reviewed["registrar_recognized"] is False
    assert reviewed["status"] == "HOLD_REGISTRAR_UNRECOGNIZED_OR_RECEIPT_INVALID"
    assert "C655_RECEIPT_NOT_SOVEREIGN_REGISTRATION_CONTRACT" in reviewed["blockers"]
    assert "C655_REGISTRAR_POLICY_NOT_RECOGNIZED" in reviewed["blockers"]
    assert reviewed["authorizing"] is False

    # Consume the already signed D4 policy and its existing signed predecessor
    # envelopes. The receipt signer remains synthetic and is not substituted
    # for the real registrar key from the signed policy.
    from scripts import obsidia_p1_genesis_g4q_v1 as genesis
    from scripts.obsidia_kx108_constitutional_input_contract_candidate_v1 import (
        _PinnedPolicyRegistrarResolver,
    )
    from test_p1_g4q_policy_succession_consumers import _policy_evidence

    initial, d4_v1, v2 = _policy_evidence()
    successor = v2["policy"]
    row = successor["registrars"][0]
    policy_review = genesis.verify_constituent_policy_for_consumption(
        policy=successor, predecessor_envelopes=[initial, d4_v1], now=now)
    assert policy_review["cryptographic_signature_valid"] is True
    assert policy_review["policy_consumption_valid"] is True
    assert policy_review["succession_review"]["status"] == (
        "POLICY_SUCCESSION_LINKS_VERIFIED_CANDIDATE")
    no_history_resolver = _PinnedPolicyRegistrarResolver(
        successor, policy_review["policy_sha256"], predecessor_envelopes=None, now=now)
    no_history = no_history_resolver.resolve_registrar(
        registrar_id=row["registrar_id"],
        public_key_sha256=row["public_key_sha256"],
        scope="C655_MANDATE_REGISTRATION_AND_LIFECYCLE",
        jurisdiction_ref=row["jurisdictions"][0],
        reviewed_at_utc=now.isoformat())
    assert no_history["status"] == "HOLD_POLICY_SUCCESSION_NOT_VERIFIED"
    assert no_history["policy_consumption_review"]["cryptographic_signature_valid"] is True
    assert no_history["policy_consumption_review"]["policy_consumption_reason"] == (
        "POLICY_SUCCESSION_PREDECESSOR_HISTORY_REQUIRED")
    resolver = _PinnedPolicyRegistrarResolver(successor, policy_review["policy_sha256"],
        predecessor_envelopes=[initial, d4_v1], now=now)
    lab_review = extension.verify_c655_mandate_registration_receipt(
        receipt, candidate, expected_registry_id="P1-S11-LAB",
        signer_public_key_path=public_key, registrar_policy_resolver=resolver,
        jurisdiction_ref=candidate["jurisdiction"], now=now)
    assert lab_review["cryptographic_signature_valid"] is True
    assert lab_review["registrar_recognized"] is False
    assert lab_review["status"] == "HOLD_REGISTRAR_UNRECOGNIZED_OR_RECEIPT_INVALID"
    assert "C655_RECEIPT_NOT_SOVEREIGN_REGISTRATION_CONTRACT" in lab_review["blockers"]
    assert "C655_REGISTRAR_POLICY_NOT_RECOGNIZED" in lab_review["blockers"]
    assert lab_review["authorizing"] is False
    actual_registrar = resolver.resolve_registrar(
        registrar_id=row["registrar_id"], public_key_sha256=row["public_key_sha256"],
        scope=row["scopes"][0], jurisdiction_ref=row["jurisdictions"][0],
        reviewed_at_utc=now.isoformat())
    assert actual_registrar["recognized"] is True
    assert actual_registrar["authorizing"] is False
    wrong_jurisdiction = resolver.resolve_registrar(
        registrar_id=row["registrar_id"],
        public_key_sha256=row["public_key_sha256"],
        scope="C655_MANDATE_REGISTRATION_AND_LIFECYCLE",
        jurisdiction_ref="jurisdiction:lab-other",
        reviewed_at_utc=now.isoformat())
    assert wrong_jurisdiction["recognized"] is False
    assert wrong_jurisdiction["authorizing"] is False
    wrong_key = resolver.resolve_registrar(
        registrar_id=row["registrar_id"], public_key_sha256="0" * 64,
        scope="C655_MANDATE_REGISTRATION_AND_LIFECYCLE",
        jurisdiction_ref=row["jurisdictions"][0], reviewed_at_utc=now.isoformat())
    assert wrong_key["recognized"] is False


def test_s11_native_c655_registration_receipt_emitter_binds_c675_and_c875_lab_only(tmp_path, monkeypatch):
    monkeypatch.setattr(extension, "G4Q_LAB_ROOT", tmp_path)
    from scripts.obsidia_p1_genesis_g4q_v1 import C675_ROOT

    c655 = extension._native_module("s11_registration_emit_c655", C675_ROOT / "src" / "g4q_lab_registry.py")
    c675 = extension._native_module("s11_registration_emit_c675", C675_ROOT / "src" / "g4q_external_state_anchor.py")
    db = tmp_path / "registration-emitter-c655.sqlite"
    registry, admin_key = _native_c655(db, c655)
    candidate = _mandate("M-S11-REGISTRATION-EMITTER")
    _stage_native_candidate(db, registry, admin_key, candidate)
    registration_request = extension.prepare_mandate_registration_request(candidate)
    mandate_hash = extension.validate_candidate_mandate(candidate)["mandate_sha256"]
    nonce = "s11-lab-registration-nonce-01"
    registry_id = "P1-S11-REGISTRATION-LAB"
    registrar_id = "LAB_ONLY:" + registry.trust.admin_id
    now = datetime.now(timezone.utc)
    with registry._connection() as con:
        base = registry._meta(con)
        ext = con.execute(
            "SELECT version FROM authority_candidate_extension_meta WHERE id=1").fetchone()
        extension_hash = extension._extension_state_hash(con)
    approval = {"schema": "OBSIDIA_C655_LAB_REGISTRATION_APPROVAL_V1",
        "operation": "MANDATE_REGISTERED", "admin_id": registry.trust.admin_id,
        "registrar_id": registrar_id, "registry_id": registry_id,
        "mandate_id": candidate["mandate_id"], "mandate_sha256": mandate_hash,
        "registration_request_sha256": registration_request["request_sha256"],
        "nonce": nonce, "expected_registry_version": int(base["version"]),
        "expected_extension_version": int(ext["version"]),
        "expected_extension_state_sha256": extension_hash,
        "scope": "C655_LAB_REGISTRATION_SIMULATION_ONLY",
        "expires_utc": (now + timedelta(minutes=5)).isoformat()}
    from scripts.obsidia_p1_genesis_g4q_v1 import C675_ROOT as native_root
    native = extension._native_module("s11_registration_emit_signer", native_root / "src" / "g4q_lab_registry.py")
    approval["signature_base64"] = native.sign_object(admin_key, approval)

    emitted = extension.emit_c655_mandate_registration_receipt_lab(
        db, candidate["mandate_id"], registration_request=registration_request,
        registry=registry, registry_id=registry_id, nonce=nonce, approval=approval,
        registrar_id=registrar_id, now=now)
    assert emitted["status"] == "LAB_ONLY_RECEIPT_EMITTED"
    assert emitted["native_history_verification"]["valid"] is True
    assert emitted["native_receipt_verification"]["valid"] is True
    assert emitted["laboratory_only"] is True
    assert emitted["registrar_recognized"] is False
    assert emitted["registered_authority"] is False
    assert emitted["authorizing"] is False
    with sqlite3.connect(db) as con:
        saved = con.execute(
            "SELECT receipt_json,receipt_sha256,native_event_id FROM authority_mandate_registration_receipts"
        ).fetchone()
        assert saved is not None
        assert json.loads(saved[0]) == emitted["receipt"]
        assert saved[1] == emitted["receipt_sha256"]
        assert saved[2] == emitted["native_event_receipt"]["event_id"]

    public_key = tmp_path / "lab-registrar-public.pem"
    public_key.write_text(emitted["registrar_public_key_pem"], encoding="ascii")
    reviewed = extension.verify_c655_mandate_registration_receipt(
        emitted["receipt"], candidate, expected_registry_id=registry_id,
        signer_public_key_path=public_key, now=now)
    assert reviewed["cryptographic_signature_valid"] is True
    assert reviewed["registrar_recognized"] is False
    assert reviewed["status"] == "HOLD_REGISTRAR_UNRECOGNIZED_OR_RECEIPT_INVALID"
    assert "C655_RECEIPT_NOT_SOVEREIGN_REGISTRATION_CONTRACT" in reviewed["blockers"]
    assert "C655_REGISTRAR_POLICY_NOT_RECOGNIZED" in reviewed["blockers"]

    record = extension.read_candidate_mandate(db, candidate["mandate_id"])
    request = extension.prepare_c675_anchor_request(db, registry_id)
    anchor_key = ed25519.Ed25519PrivateKey.generate()
    anchor_service = c675.G4QExternalStateAnchorCandidate(
        tmp_path / "registration-emitter-c675.sqlite", "SYNTHETIC-C675", anchor_key)
    published = extension.publish_c675_mandate_anchor_candidate(
        request, anchor_service=anchor_service, nonce="s11-c675-after-registration-nonce")
    anchor_public_key = tmp_path / "registration-emitter-c675-public.pem"
    anchor_public_key.write_bytes(anchor_key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
    anchor_review = extension.verify_c675_mandate_anchor(
        request, published["native_publisher_result"], signer_public_key_path=anchor_public_key,
        recognized_signer_ids={"SYNTHETIC-C675"}, c655_registry=registry,
        c675_anchor_service=anchor_service)
    assert anchor_review["native_chain_verified"] is True
    assert anchor_review["native_c655_extension_current"] is True
    assert anchor_review["sovereign_anchor"] is False

    resolution = resolve_c875_mandate_chain(mandate_records=[record], c675_request=request,
        c675_anchor_verification=anchor_review, c655_registration_receipt_review=reviewed,
        g4q_evidence=None, genesis_transition=None, origin_authority=None,
        identity="actor:lab-user", function="registrar",
        jurisdiction="jurisdiction:lab-alpha", operation="review")
    assert "C655_REGISTRATION_RECEIPT_NOT_VERIFIED_BY_RECOGNIZED_POLICY" in resolution["blockers"]
    assert "C655_REGISTRATION_RECEIPT_NOT_CURRENT_IN_C675_SNAPSHOT" not in resolution["blockers"]
    assert "C675_REQUEST_DOES_NOT_BIND_THE_C655_EXTENSION_AND_MANDATES" not in resolution["blockers"]
    assert resolution["authority_granted"] is False
    assert resolution["execution_authorized"] is False


def test_s11_c655_origin_grant_preparation_binds_exact_mandate_without_signing():
    candidate = _mandate("M-S11-ORIGIN-GRANT-PREPARE")
    candidate["origin_authority_ref"] = "FOUNDER_AS_INITIAL_CONSTITUENT_UNDER_ARTICLE_31"
    declaration = extension.prepare_c655_genesis_origin_grant_declaration(
        candidate, constitution_ref="constitution:lab:SHA256:" + "a" * 64,
        g4p_public_key_id="b" * 64)
    expected_hash = extension.validate_candidate_mandate(candidate)["mandate_sha256"]
    assert declaration["declaration"]["constituent_scope"] == (
        "C655_MANDATE_ASSIGNMENT_V1|" + expected_hash)
    # The source-decision reference remains separate from the grant payload;
    # equating them would make the mandate hash and declaration hash circular.
    assert declaration["provenance"]["payload_sha256"] != (
        candidate["provenance"]["source_constituent_declaration_sha256"])
    assert declaration["signature"] is None
    assert declaration["qualification"]["constituent_authority"] == "DECLARATION_ONLY_NOT_CONSTITUTED"
    assert declaration["authorizing"] is False
    review = extension.verify_c655_genesis_origin_authority_proof(candidate, {
        "status": "RECOGNIZED_CONSTITUENT_AUTHORITY", "verified": True,
        "authority_ref": candidate["origin_authority_ref"], "authorizing": False})
    assert review["status"] == "HOLD"
    assert "C655_ORIGIN_AUTHORITY_PROOF_PACKAGE_MISSING_OR_INVALID" in review["blockers"]
    assert review["authority_qualified_for_scope"] is False
    assert review["authorizing"] is False


def test_s11_parent_suspension_is_propagated_to_dependent_delegation(tmp_path, monkeypatch):
    monkeypatch.setattr(extension, "G4Q_LAB_ROOT", tmp_path)
    from scripts.obsidia_p1_genesis_g4q_v1 import C675_ROOT
    c655 = extension._native_module("s11_delegation_c655", C675_ROOT / "src" / "g4q_lab_registry.py")
    db = tmp_path / "existing-c655.sqlite"
    registry, admin_key = _native_c655(db, c655)
    parent = _mandate("M-PARENT-1")
    child = prepare_authority_mandate(
        mandate_id="M-CHILD-1", holder_id="actor:lab-user", function="delegate",
        jurisdiction=parent["jurisdiction"], rights=["read"], duties=["record"],
        limits=["no_execution_authority"], origin_authority_ref=parent["mandate_id"],
        source_declaration_sha256="c" * 64, provenance_refs=["evidence:synthetic-lab-child"],
        parent_mandate=parent, delegable_rights=[], delegation_conditions=[],
        valid_from_utc="2026-01-01T00:00:00Z", expires_utc="2030-01-01T00:00:00Z")
    extension.stage_candidate_mandate(db, parent,
        stored_utc=datetime.now(timezone.utc).isoformat())
    extension.stage_candidate_mandate(db, child,
        stored_utc=datetime.now(timezone.utc).isoformat())
    result = _lifecycle_event(db, registry, admin_key, parent["mandate_id"],
        "SUSPEND", "lab-parent-suspend-nonce-01")
    assert result["effective_status"] == "SUSPENDED"
    records = [extension.read_candidate_mandate(db, mandate_id)
        for mandate_id in (parent["mandate_id"], child["mandate_id"])]
    resolution = resolve_c875_mandate_chain(mandate_records=records,
        c675_request=None, c675_anchor_verification=None,
        g4q_evidence=None, genesis_transition=None, origin_authority=None,
        identity="actor:lab-user", function="delegate",
        jurisdiction=parent["jurisdiction"], operation="read")
    assert "C655_MANDATE_SUSPENDED" in resolution["blockers"]
    assert "MANDATE_DELEGATION_PARENT_NOT_CURRENT_CANDIDATE" in resolution["blockers"]
    assert resolution["authority_granted"] is False
    assert resolution["execution_authorized"] is False


def test_s11_article90_conditional_restore_preserves_history_and_remains_candidate_only(tmp_path, monkeypatch):
    monkeypatch.setattr(extension, "G4Q_LAB_ROOT", tmp_path)
    from scripts.obsidia_p1_genesis_g4q_v1 import C675_ROOT
    c655 = extension._native_module("s11_art90_c655_registry", C675_ROOT / "src" / "g4q_lab_registry.py")
    db = tmp_path / "article90-conditional-restore.sqlite"
    registry, admin_key = _native_c655(db, c655)
    mandate = _mandate("M-ARTICLE-90-RESTORE")
    _stage_native_candidate(db, registry, admin_key, mandate)

    suspended = _lifecycle_event(db, registry, admin_key, mandate["mandate_id"],
        "SUSPEND", "lab-art90-suspend-nonce-01")
    assert suspended["effective_status"] == "SUSPENDED"
    before = extension.read_candidate_mandate(db, mandate["mandate_id"])
    assert before["effective_status"] == "SUSPENDED"
    assert before["effective_rights"] == []
    assert before["lifecycle"]["lifecycle_chain_valid"] is True

    review = _restoration_review(mandate, before["lifecycle"], registry.trust.admin_id)
    restored = _lifecycle_event(db, registry, admin_key, mandate["mandate_id"], "RESTORE",
        "lab-art90-restore-nonce-01", {"restoration_review": review})
    assert restored["status"] == "LIFECYCLE_EVENT_APPENDED_LAB_ONLY"
    assert restored["effective_status"] == "CANDIDATE"
    assert restored["authorizing"] is False and restored["permission_active"] is False
    assert restored["sovereign_registration"] is False
    assert restored["native_history_verification"]["valid"] is True
    assert restored["native_receipt_verification"]["valid"] is True

    current = extension.read_candidate_mandate(db, mandate["mandate_id"])
    assert current["effective_status"] == "CANDIDATE"
    assert current["effective_rights"] == mandate["rights"]
    assert current["revocation_status"] == "RESTORATION_CANDIDATE_AFTER_SUSPENSION"
    assert current["lifecycle"]["event_count"] == 2
    assert current["lifecycle"]["event_ids"][0] == before["lifecycle"]["event_ids"][0]
    assert current["lifecycle"]["lifecycle_chain_valid"] is True

    resolution = resolve_c875_mandate_chain(mandate_records=[current], c675_request=None,
        c675_anchor_verification=None, g4q_evidence=None, genesis_transition=None,
        origin_authority=None, identity=mandate["holder"], function=mandate["function"],
        jurisdiction=mandate["jurisdiction"], operation="read")
    assert "C655_MANDATE_SUSPENDED" not in resolution["blockers"]
    assert "C655_SOVEREIGN_REGISTRATION_RECEIPT_REQUIRED" in resolution["blockers"]
    assert resolution["authority_granted"] is False
    assert resolution["execution_authorized"] is False


def test_s11_article90_revocation_is_preserved_and_restoration_requires_current_bound_review(tmp_path, monkeypatch):
    monkeypatch.setattr(extension, "G4Q_LAB_ROOT", tmp_path)
    from scripts.obsidia_p1_genesis_g4q_v1 import C675_ROOT
    c655 = extension._native_module("s11_art90_revoke_c655_registry", C675_ROOT / "src" / "g4q_lab_registry.py")
    db = tmp_path / "article90-revocation-history.sqlite"
    registry, admin_key = _native_c655(db, c655)
    mandate = _mandate("M-ARTICLE-90-REVOKED")
    _stage_native_candidate(db, registry, admin_key, mandate)
    revoked = _lifecycle_event(db, registry, admin_key, mandate["mandate_id"],
        "REVOKE", "lab-art90-revoke-nonce-01")
    current = extension.read_candidate_mandate(db, mandate["mandate_id"])
    assert current["effective_status"] == "REVOKED"
    assert current["permission_active"] is False

    incomplete = _restoration_review(mandate, current["lifecycle"], registry.trust.admin_id,
        categories={"assignment_conditions", "facts_and_gravity", "corrections",
            "current_evidence", "applicable_restrictions", "historical_events"})
    with pytest.raises(ValueError, match="CONDITION_REVIEW_SET_INCOMPLETE"):
        _lifecycle_event(db, registry, admin_key, mandate["mandate_id"], "RESTORE",
            "lab-art90-restore-revoked-denied-01", {"restoration_review": incomplete})

    review = _restoration_review(mandate, current["lifecycle"], registry.trust.admin_id)
    restored = _lifecycle_event(db, registry, admin_key, mandate["mandate_id"], "RESTORE",
        "lab-art90-restore-revoked-01", {"restoration_review": review})
    after = extension.read_candidate_mandate(db, mandate["mandate_id"])
    assert restored["effective_status"] == "CANDIDATE"
    assert after["revocation_status"] == "RESTORATION_CANDIDATE_AFTER_REVOCATION"
    assert after["lifecycle"]["event_ids"][0] == current["lifecycle"]["event_ids"][0]
    assert after["lifecycle"]["event_count"] == 2
    assert after["lifecycle"]["lifecycle_chain_valid"] is True
    assert after["permission_active"] is False and after["authorizing"] is False


def test_s11_article90_restoration_cannot_exceed_restrictions_or_reuse_stale_history(tmp_path, monkeypatch):
    monkeypatch.setattr(extension, "G4Q_LAB_ROOT", tmp_path)
    from scripts.obsidia_p1_genesis_g4q_v1 import C675_ROOT
    c655 = extension._native_module("s11_art90_restrict_c655_registry", C675_ROOT / "src" / "g4q_lab_registry.py")
    db = tmp_path / "article90-restricted-rights.sqlite"
    registry, admin_key = _native_c655(db, c655)
    mandate = _mandate("M-ARTICLE-90-RESTRICTED",)
    _stage_native_candidate(db, registry, admin_key, mandate)
    _lifecycle_event(db, registry, admin_key, mandate["mandate_id"], "RESTRICT",
        "lab-art90-restrict-nonce-01", {"effective_rights": ["read"]})
    _lifecycle_event(db, registry, admin_key, mandate["mandate_id"], "SUSPEND",
        "lab-art90-suspend-restricted-nonce-01")
    current = extension.read_candidate_mandate(db, mandate["mandate_id"])
    too_broad = _restoration_review(mandate, current["lifecycle"], registry.trust.admin_id,
        requested_rights=mandate["rights"])
    with pytest.raises(ValueError, match="RIGHTS_EXCEED_CURRENT_RESTRICTIONS"):
        _lifecycle_event(db, registry, admin_key, mandate["mandate_id"], "RESTORE",
            "lab-art90-restore-broad-nonce-01", {"restoration_review": too_broad})

    stale = _restoration_review(mandate, current["lifecycle"], registry.trust.admin_id,
        requested_rights=["read"])
    stale["prior_lifecycle_head_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="BINDING_OR_AUTHORITY_MISMATCH"):
        _lifecycle_event(db, registry, admin_key, mandate["mandate_id"], "RESTORE",
            "lab-art90-restore-stale-nonce-01", {"restoration_review": stale})

    reviewed = _restoration_review(mandate, current["lifecycle"], registry.trust.admin_id,
        requested_rights=["read"])
    restored = _lifecycle_event(db, registry, admin_key, mandate["mandate_id"], "RESTORE",
        "lab-art90-restore-restricted-nonce-01", {"restoration_review": reviewed})
    after = extension.read_candidate_mandate(db, mandate["mandate_id"])
    assert restored["effective_status"] == "CANDIDATE"
    assert after["effective_rights"] == ["read"]
    assert after["lifecycle"]["restricted_rights"] == ["read"]
    assert after["lifecycle"]["lifecycle_chain_valid"] is True
    assert after["permission_active"] is False


def test_s11_article90_restoration_refuses_mandates_outside_their_validity_window(tmp_path, monkeypatch):
    monkeypatch.setattr(extension, "G4Q_LAB_ROOT", tmp_path)
    from scripts.obsidia_p1_genesis_g4q_v1 import C675_ROOT
    c655 = extension._native_module("s11_art90_temporal_c655_registry", C675_ROOT / "src" / "g4q_lab_registry.py")
    registry, admin_key = _native_c655(tmp_path / "article90-temporal.sqlite", c655)
    now = datetime.now(timezone.utc)
    future = _mandate("M-ARTICLE-90-NOT-YET-VALID", valid_from=(now + timedelta(days=1)).isoformat())
    _stage_native_candidate(registry.path, registry, admin_key, future)
    _lifecycle_event(registry.path, registry, admin_key, future["mandate_id"], "SUSPEND",
        "lab-art90-temporal-suspend-nonce-00")
    current = extension.read_candidate_mandate(registry.path, future["mandate_id"])
    review = _restoration_review(future, current["lifecycle"], registry.trust.admin_id,
        reviewed_at=now)
    with pytest.raises(ValueError, match="MANDATE_TEMPORAL_SCOPE_INVALID"):
        _lifecycle_event(registry.path, registry, admin_key, future["mandate_id"], "RESTORE",
            "lab-art90-temporal-restore-nonce-00", {"restoration_review": review})
    unchanged = extension.read_candidate_mandate(registry.path, future["mandate_id"])
    assert unchanged["effective_status"] == "SUSPENDED"
    assert unchanged["lifecycle"]["event_count"] == 1
    assert unchanged["permission_active"] is False

    expired = _mandate("M-ARTICLE-90-EXPIRED", expires=(now - timedelta(days=1)).isoformat())
    with pytest.raises(ValueError, match="C655_MANDATE_CANDIDATE_INVALID:mandate_expired"):
        _stage_native_candidate(registry.path, registry, admin_key, expired)


def test_s11_c675_merkle_seal_commits_registry_extension_and_proves_mandate_inclusion(tmp_path, monkeypatch):
    monkeypatch.setattr(extension, "G4Q_LAB_ROOT", tmp_path)
    from scripts.obsidia_p1_genesis_g4q_v1 import C675_ROOT
    c655 = extension._native_module("s11_merkle_c655", C675_ROOT / "src" / "g4q_lab_registry.py")
    db = tmp_path / "merkle-c655.sqlite"
    registry, admin_key = _native_c655(db, c655)
    mandate = _mandate("M-MERKLE-INCLUSION")
    staged = _stage_native_candidate(db, registry, admin_key, mandate)
    assert staged["registered"] is False

    request = extension.prepare_c675_anchor_request(db, "P1-S11-MERKLE-LAB")
    seal = extension.verify_c675_registry_merkle_seal(request)
    assert seal["status"] == "LOCAL_INTEGRITY_VERIFIED"
    assert seal["leaf_count"] >= 3
    assert seal["external_anchor_status"] == "EXTERNAL_ANCHOR_PENDING"
    assert seal["anti_rollback_status"] == "ANTI_ROLLBACK_NOT_PROVEN"
    assert seal["witness_recognized"] is False

    proof = extension.prepare_c675_mandate_inclusion_proof(request, mandate["mandate_id"])
    assert proof["status"] == "INCLUSION_PROOF_PREPARED_NOT_ANCHORED"
    verified = extension.verify_c675_mandate_inclusion_proof(request, proof)
    assert verified["status"] == "INCLUSION_PROOF_VERIFIED_LOCAL_CANDIDATE"
    assert verified["authorizing"] is False

    tampered = json.loads(json.dumps(request))
    tampered["candidate_anchor_payload"]["authority_extension"]["effective_status_by_mandate_id"][
        mandate["mandate_id"]] = "REVOKED"
    assert extension.verify_c675_registry_merkle_seal(tampered)["status"] == "HOLD"
    assert extension.verify_c675_mandate_inclusion_proof(tampered, proof)["status"] == "HOLD"


def test_p1_c675_c875_two_snapshot_merkle_continuity_and_stale_anchor_refusal(tmp_path, monkeypatch):
    """Exercise the existing native publisher, Merkle adapter and C875 together."""
    import base64
    monkeypatch.setattr(extension, "G4Q_LAB_ROOT", tmp_path)
    from scripts.obsidia_p1_genesis_g4q_v1 import C675_ROOT
    c655 = extension._native_module("p1_c675_c875_continuity_c655",
        C675_ROOT / "src" / "g4q_lab_registry.py")
    c675 = extension._native_module("p1_c675_c875_continuity_c675",
        C675_ROOT / "src" / "g4q_external_state_anchor.py")
    db = tmp_path / "c675-c875-continuity-c655.sqlite"
    registry, admin_key = _native_c655(db, c655)
    anchor_key = ed25519.Ed25519PrivateKey.generate()
    anchor_service = c675.G4QExternalStateAnchorCandidate(
        tmp_path / "c675-c875-continuity-anchor.sqlite", "SYNTHETIC-C675-CONTINUITY", anchor_key)
    public_key = tmp_path / "c675-c875-continuity-public.pem"
    public_key.write_bytes(anchor_key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
    signer_ids = {"SYNTHETIC-C675-CONTINUITY"}

    first = _mandate("M-C675-C875-CONTINUITY-1")
    _stage_native_candidate(db, registry, admin_key, first)
    request_v1 = extension.prepare_c675_anchor_request(db, "P1-C675-C875-CONTINUITY-LAB")
    publish_v1 = extension.publish_c675_mandate_anchor_candidate(
        request_v1, anchor_service=anchor_service, nonce="c675-c875-continuity-v1-nonce")
    assert publish_v1["status"] == "PUBLISHED_LAB_ONLY"
    anchor_v1 = publish_v1["native_publisher_result"]
    verify_v1 = extension.verify_c675_mandate_anchor(
        request_v1, anchor_v1, signer_public_key_path=public_key,
        recognized_signer_ids=signer_ids, c655_registry=registry,
        c675_anchor_service=anchor_service)
    assert verify_v1["native_chain_verified"] is True
    assert verify_v1["merkle_seal_review"]["status"] == "LOCAL_INTEGRITY_VERIFIED"

    second = _mandate("M-C675-C875-CONTINUITY-2")
    _stage_native_candidate(db, registry, admin_key, second)
    request_v2 = extension.prepare_c675_anchor_request(db, "P1-C675-C875-CONTINUITY-LAB")
    assert request_v2["merkle_seal"]["merkle_root_sha256"] != request_v1["merkle_seal"]["merkle_root_sha256"]
    publish_v2 = extension.publish_c675_mandate_anchor_candidate(
        request_v2, anchor_service=anchor_service, nonce="c675-c875-continuity-v2-nonce")
    assert publish_v2["status"] == "PUBLISHED_LAB_ONLY"
    anchor_v2 = publish_v2["native_publisher_result"]
    assert anchor_v2["anchor"]["anchor_version"] == anchor_v1["anchor"]["anchor_version"] + 1
    assert anchor_v2["anchor"]["previous_anchor_id"] == anchor_v1["anchor"]["anchor_id"]
    verify_v2 = extension.verify_c675_mandate_anchor(
        request_v2, anchor_v2, signer_public_key_path=public_key,
        recognized_signer_ids=signer_ids, c655_registry=registry,
        c675_anchor_service=anchor_service)
    assert verify_v2["native_chain_verified"] is True
    assert verify_v2["native_c655_snapshot_current"] is True
    assert verify_v2["native_c655_extension_current"] is True
    assert verify_v2["native_anchor_is_latest"] is True
    assert verify_v2["native_c675_chain"]["record_count"] == 2
    assert verify_v2["merkle_seal_review"]["status"] == "LOCAL_INTEGRITY_VERIFIED"

    # Bind an independent checkpoint request to the exact current C675/C655
    # snapshot. The lab signature may verify, but it cannot recognize its own
    # witness or prove durable anti-rollback.
    from scripts.obsidia_sigma_rule_measurements_v1 import (
        CandidateSQLiteNonceStore, _canonical, _sha256, c132_c675_consumer_binding,
    )
    c132_store = CandidateSQLiteNonceStore(tmp_path / "c132-c675" / "replay.sqlite",
        allowed_root=tmp_path / "c132-c675")
    c132_store.consume("n-c132-c675-native-continuity", "e" * 64, "f" * 64,
        datetime.now(timezone.utc).isoformat())
    c132_checkpoint = c132_store.checkpoint()
    c132_binding = c132_c675_consumer_binding(request_v2, anchor_v2)
    c132_request = c132_store.prepare_external_checkpoint_request(consumer_binding=c132_binding)
    witness_key = ed25519.Ed25519PrivateKey.generate()
    issued = datetime.now(timezone.utc)
    witness_body = {"schema": "OBSIDIA_C132_MONOTONIC_WITNESS_RECEIPT_V1",
        "namespace": "P1_C132_NONCE_REPLAY", "witness_id": "SYNTHETIC-C132-WITNESS",
        "monotonic_counter": c132_checkpoint["sequence"],
        "checkpoint_sha256": c132_checkpoint["checkpoint_sha256"],
        "chain_head_sha256": c132_checkpoint["chain_head_sha256"],
        "merkle_root_sha256": c132_checkpoint["merkle_root_sha256"],
        "request_sha256": c132_request["request_sha256"],
        "consumer_binding": c132_binding,
        "consumer_binding_sha256": _sha256(c132_binding),
        "issued_utc": issued.isoformat(),
        "expires_utc": (issued + timedelta(minutes=5)).isoformat()}
    c132_receipt = {**witness_body, "signature_base64": base64.b64encode(
        witness_key.sign(_canonical(witness_body))).decode("ascii")}
    c132_public = tmp_path / "c132-c675-witness.pem"
    c132_public.write_bytes(witness_key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
    c132_external = {"request": c132_request, "local_checkpoint": c132_checkpoint,
        "receipt": c132_receipt, "witness_public_key_path": str(c132_public)}
    verify_v2 = extension.verify_c675_mandate_anchor(
        request_v2, anchor_v2, signer_public_key_path=public_key,
        recognized_signer_ids=signer_ids, c655_registry=registry,
        c675_anchor_service=anchor_service,
        c132_external_checkpoint_evidence=c132_external)
    c132_review = verify_v2["c132_external_checkpoint_review"]
    assert c132_review["cryptographic_signature_valid"] is True
    assert c132_review["c675_binding_verified"] is True
    assert c132_review["witness_recognized"] is False
    assert c132_review["anti_rollback_proven"] is False

    proofs = [extension.prepare_c675_mandate_inclusion_proof(request_v2, mandate_id)
        for mandate_id in (first["mandate_id"], second["mandate_id"])]
    assert all(extension.verify_c675_mandate_inclusion_proof(request_v2, proof)["status"]
        == "INCLUSION_PROOF_VERIFIED_LOCAL_CANDIDATE"
        for proof in proofs)
    assert all(extension.verify_c675_mandate_inclusion_proof(request_v1, proof)["status"] == "HOLD"
        for proof in proofs)

    records = [extension.read_candidate_mandate(db, mandate_id)
        for mandate_id in (first["mandate_id"], second["mandate_id"])]
    current = resolve_c875_mandate_chain(mandate_records=records,
        c675_request=request_v2, c675_anchor_verification=verify_v2,
        c675_receipt=anchor_v2, c132_external_checkpoint_evidence=c132_external,
        require_c132_external_checkpoint=True,
        c655_registration_receipt_review=None, g4q_evidence=None,
        genesis_transition=None, origin_authority=None,
        identity="actor:lab-user", function="registrar",
        jurisdiction="jurisdiction:lab-alpha", operation="read")
    assert "C675_MERKLE_SEAL_INVALID_OR_DIVERGENT" not in current["blockers"]
    assert "C675_REQUEST_DOES_NOT_BIND_THE_C655_EXTENSION_AND_MANDATES" not in current["blockers"]
    assert "C675_NATIVE_CHAIN_C655_HISTORY_OR_CURRENT_EXTENSION_UNVERIFIED" not in current["blockers"]
    assert "G4Q_IDENTITY_BINDING_ISSUER_OR_REVOCATION_NOT_RECOGNIZED" in current["blockers"]
    assert "C132_EXTERNAL_WITNESS_NOT_RECOGNIZED_OR_ANTI_ROLLBACK_UNPROVEN" in current["blockers"]
    assert current["c132_external_checkpoint_review"]["c675_binding_verified"] is True
    assert current["anti_rollback_proven"] is False
    assert current["authority_granted"] is False and current["execution_authorized"] is False

    stale_v1 = extension.verify_c675_mandate_anchor(
        request_v1, anchor_v1, signer_public_key_path=public_key,
        recognized_signer_ids=signer_ids, c655_registry=registry,
        c675_anchor_service=anchor_service)
    stale = resolve_c875_mandate_chain(mandate_records=records,
        c675_request=request_v1, c675_anchor_verification=stale_v1,
        c655_registration_receipt_review=None, g4q_evidence=None,
        genesis_transition=None, origin_authority=None,
        identity="actor:lab-user", function="registrar",
        jurisdiction="jurisdiction:lab-alpha", operation="read")
    assert stale_v1["native_anchor_is_latest"] is False
    assert "C655_MANDATE_RECORDS_NOT_FROM_ONE_EXTENSION_SNAPSHOT" not in stale["blockers"]
    assert "C675_REQUEST_DOES_NOT_BIND_THE_C655_EXTENSION_AND_MANDATES" in stale["blockers"]
    assert "C675_NATIVE_CHAIN_C655_HISTORY_OR_CURRENT_EXTENSION_UNVERIFIED" in stale["blockers"]
    assert stale["authority_granted"] is False and stale["execution_authorized"] is False


def test_p1_rfc3161_query_is_prepared_offline_over_exact_subject_bytes(tmp_path):
    import hashlib
    from scripts.obsidia_p1_authority_registry_extension_v1 import (
        prepare_rfc3161_timestamp_request_candidate,
    )
    subject = tmp_path / "subject.bin"
    subject.write_bytes(b"P1 candidate subject\x00exact bytes")
    result = prepare_rfc3161_timestamp_request_candidate(
        subject_path=subject, subject_sha256=hashlib.sha256(subject.read_bytes()).hexdigest(),
        trust_policy_ref="policy:unrecognized-lab", c675_anchor_ref="anchor:lab-ref")
    assert result["status"] == "UNSIGNED_QUERY_PREPARED_NOT_SUBMITTED"
    assert result["tsa_contacted"] is False
    assert result["nonce_consumed"] is False
    assert result["query_nonce_present"] is True
    assert result["subject_sha256"] == hashlib.sha256(subject.read_bytes()).hexdigest()
    assert result["proof_admitted"] is False
    assert result["execution_authorized"] is False


def test_p1_rfc3161_query_binds_the_native_c675_merkle_seal(tmp_path, monkeypatch):
    import base64
    import hashlib
    from scripts.obsidia_p1_authority_registry_extension_v1 import (
        canonical, prepare_rfc3161_c675_seal_request_candidate,
    )
    monkeypatch.setattr(extension, "G4Q_LAB_ROOT", tmp_path)
    from scripts.obsidia_p1_genesis_g4q_v1 import C675_ROOT
    c655 = extension._native_module("s11_rfc3161_c675_c655",
        C675_ROOT / "src" / "g4q_lab_registry.py")
    db = tmp_path / "rfc3161-c655.sqlite"
    registry, admin_key = _native_c655(db, c655)
    mandate = _mandate("M-RFC3161-C675-SEAL")
    _stage_native_candidate(db, registry, admin_key, mandate)
    request = extension.prepare_c675_anchor_request(db, "P1-RFC3161-C675-LAB")
    result = prepare_rfc3161_c675_seal_request_candidate(
        c675_request=request, trust_policy_ref="policy:timestamp-lab-unrecognized")
    seal_bytes = canonical(request["merkle_seal"])
    assert result["status"] == "UNSIGNED_QUERY_PREPARED_NOT_SUBMITTED"
    assert result["c675_local_integrity"]["status"] == "LOCAL_INTEGRITY_VERIFIED"
    assert result["subject_kind"] == "CANONICAL_C675_MERKLE_SEAL_BYTES"
    assert result["subject_sha256"] == hashlib.sha256(seal_bytes).hexdigest()
    assert base64.b64decode(result["query"]["request_der_base64"], validate=True)
    assert result["tsa_contacted"] is False
    assert result["external_anchor_status"] == "PENDING"
    assert result["anti_rollback"] == "NOT_PROVEN"
    assert result["authorizing"] is False


def test_p1_rfc3161_c675_verifier_rejects_noncanonical_seal_subject(tmp_path, monkeypatch):
    import hashlib
    from scripts.obsidia_p1_authority_registry_extension_v1 import (
        canonical, verify_rfc3161_c675_seal_candidate,
    )
    monkeypatch.setattr(extension, "G4Q_LAB_ROOT", tmp_path)
    from scripts.obsidia_p1_genesis_g4q_v1 import C675_ROOT
    c655 = extension._native_module("s11_rfc3161_c675_verify_c655",
        C675_ROOT / "src" / "g4q_lab_registry.py")
    db = tmp_path / "rfc3161-c675-verify.sqlite"
    registry, admin_key = _native_c655(db, c655)
    mandate = _mandate("M-RFC3161-C675-VERIFY")
    _stage_native_candidate(db, registry, admin_key, mandate)
    request = extension.prepare_c675_anchor_request(db, "P1-RFC3161-C675-VERIFY-LAB")
    expected_bytes = canonical(request["merkle_seal"])
    subject = tmp_path / "different-subject.json"
    subject.write_bytes(expected_bytes + b" ")
    result = verify_rfc3161_c675_seal_candidate(
        token_path=tmp_path / "unused.tsr", subject_path=subject,
        subject_sha256=hashlib.sha256(expected_bytes).hexdigest(),
        tsa_ca_bundle_path=tmp_path / "unused-ca.pem",
        tsa_chain_path=tmp_path / "unused-chain.pem", trust_policy_ref="policy:lab",
        c675_request=request, c675_anchor_ref=request["request_sha256"])
    assert result["status"] == "HOLD"
    assert result["reason"] == "RFC3161_TOKEN_SUBJECT_IS_NOT_EXACT_C675_SEAL_BYTES"
    assert result["proof_admitted"] is False
    assert result["execution_authorized"] is False


def test_s11_expiration_is_derived_and_refused_at_resolution_time(tmp_path, monkeypatch):
    monkeypatch.setattr(extension, "G4Q_LAB_ROOT", tmp_path)
    db = tmp_path / "existing-c655.sqlite"
    # A fixture C655 schema is created without a native identity or authority.
    from test_p1_genesis_g4q_convergence_v1 import _create_native_c655_fixture
    _create_native_c655_fixture(db)
    candidate = _mandate()
    extension.stage_candidate_mandate(db, candidate,
        stored_utc="2026-12-01T00:00:00Z")
    record = extension.read_candidate_mandate(db, candidate["mandate_id"])
    resolution = resolve_c875_mandate_chain(mandate_records=[record],
        c675_request=None, c675_anchor_verification=None,
        g4q_evidence=None, genesis_transition=None, origin_authority=None,
        identity="actor:lab-user", function="registrar",
        jurisdiction="jurisdiction:lab-alpha", operation="read",
        now=datetime(2031, 1, 1, tzinfo=timezone.utc))
    assert "C655_MANDATE_EXPIRED" in resolution["blockers"]
    assert resolution["execution_authorized"] is False


def test_s11_same_identity_keeps_distinct_functions_jurisdictions_and_rights(tmp_path, monkeypatch):
    monkeypatch.setattr(extension, "G4Q_LAB_ROOT", tmp_path)
    from scripts.obsidia_p1_genesis_g4q_v1 import C675_ROOT
    c655 = extension._native_module("s11_hats_c655", C675_ROOT / "src" / "g4q_lab_registry.py")
    db = tmp_path / "existing-c655.sqlite"
    _registry, _admin = _native_c655(db, c655)
    registrar = _mandate("M-HAT-REGISTRAR")
    architect = prepare_authority_mandate(
        mandate_id="M-HAT-ARCHITECT", holder_id=registrar["holder"], function="architect",
        jurisdiction="jurisdiction:lab-beta", rights=["design"], duties=["document_design"],
        limits=["no_execution_authority"], origin_authority_ref="authority:lab-root",
        source_declaration_sha256="d" * 64, provenance_refs=["evidence:synthetic-lab-architect"],
        parent_mandate=None, delegable_rights=[], delegation_conditions=[],
        valid_from_utc="2026-01-01T00:00:00Z", expires_utc="2030-01-01T00:00:00Z")
    extension.stage_candidate_mandate(db, registrar,
        stored_utc=datetime.now(timezone.utc).isoformat())
    extension.stage_candidate_mandate(db, architect,
        stored_utc=datetime.now(timezone.utc).isoformat())
    first = extension.read_candidate_mandate(db, registrar["mandate_id"])
    second = extension.read_candidate_mandate(db, architect["mandate_id"])
    assert first["mandate"]["holder"] == second["mandate"]["holder"]
    assert first["mandate"]["function"] != second["mandate"]["function"]
    assert first["mandate"]["jurisdiction"] != second["mandate"]["jurisdiction"]
    assert first["effective_rights"] == ["read", "review"]
    assert second["effective_rights"] == ["design"]
    resolved = resolve_c875_mandate_chain(mandate_records=[first, second],
        c675_request=None, c675_anchor_verification=None,
        g4q_evidence=None, genesis_transition=None, origin_authority=None,
        identity="actor:lab-user", function="architect",
        jurisdiction="jurisdiction:lab-beta", operation="design")
    assert "REQUESTED_MANDATE_NOT_FOUND_IN_C655_CANDIDATES" not in resolved["blockers"]
    assert "OPERATION_OUTSIDE_MANDATE_RIGHTS" not in resolved["blockers"]
    assert resolved["authority_granted"] is False
    assert resolved["execution_authorized"] is False


def test_contextual_qualification_is_transmitted_to_all_native_os_bindings(tmp_path, monkeypatch):
    monkeypatch.setattr(extension, "G4Q_LAB_ROOT", tmp_path)
    from scripts.obsidia_p1_genesis_g4q_v1 import C675_ROOT
    c655 = extension._native_module("contextual_os_c655_registry", C675_ROOT / "src" / "g4q_lab_registry.py")
    db = tmp_path / "existing-c655.sqlite"
    registry, admin_key = _native_c655(db, c655)
    mandate = _mandate("M-QUALIFICATION-ALL-OS")
    _stage_native_candidate(db, registry, admin_key, mandate)
    now = datetime.now(timezone.utc)
    policy = _qualification_policy(now)
    _qualification_event(db, registry, admin_key, mandate, policy, now)
    from scripts.obsidia_os_authority_bindings_v1 import bind_native_layer_context

    context = {"actor_ref": "actor:lab-user", "declared_identity_ref": "actor:lab-user",
        "identity_state": "DECLARED_UNVERIFIED", "identity_evidence_refs": [],
        "function_ref": "registrar", "active_hat_ref": mandate["mandate_id"],
        "jurisdiction_ref": "jurisdiction:lab-alpha", "domain_ref": "domain:lab",
        "requested_action_ref": "read", "capability_ref": "capability:read",
        "habilitation_ref": mandate["mandate_id"], "provenance_ref": "fixture:contextual-qualification",
        "information_class": "WORK_PRODUCT", "purpose_ref": "purpose:lab-validation",
        "obligation_refs": ["obligation:record"], "limit_refs": ["limit:no-execution"],
        "competent_authority_ref": "authority:lab-root", "evidence_refs": ["fixture:lab-only"]}
    request = {"db_path": str(db), "mandate_id": mandate["mandate_id"],
        "identity": mandate["holder"], "function": mandate["function"],
        "jurisdiction": mandate["jurisdiction"], "operation": "read"}

    for os_id in ("OS0", "OS1", "OS2", "OS3", "OS4"):
        result = bind_native_layer_context(os_id=os_id, context_input=context,
            required_scope=f"{os_id}_QUALIFICATION_CANDIDATE", c655_authority_request=request)
        assert result["status"] == "OS_CONTEXT_BOUND_NOT_AUTHORIZING"
        qualification = result["effective_qualification"]
        assert qualification["state"] == "PROVISIONAL"
        assert qualification["rights"] == ["read"]
        assert qualification["operation_refs"] == ["read"]
        assert qualification["expires_utc"]
        assert qualification["evidence_refs"] == ["evidence:civil-pending"]
        assert qualification["anti_rollback"] == "LAB_ONLY_NOT_PROVEN"
        assert qualification["authorizing"] is False
        assert result["execution_authorized"] is False


def test_contextual_evidence_contract_never_accepts_caller_trust_flags():
    contract = extension.describe_contextual_evidence_contract("CIVIL_CERTIFICATION")
    assert contract["consumer"] == "G4Q"
    assert contract["producer"]
    assert contract["demonstrable_guarantee"]
    assert contract["consumption_scope"]
    assert contract["external_dependency"]
    assert contract["caller_assertion_sufficient"] is False
    assert contract["proof_admitted"] is False
    assert contract["execution_authorized"] is False
    intake = extension.prepare_contextual_evidence_intake(
        evidence_ref="evidence:mail-receipt-candidate", kind="EMAIL_VALIDATION",
        subject_anchor_sha256="a" * 64, scope_ref="jurisdiction:lab-alpha",
        source_ref="source:caller-supplied", content_sha256="b" * 64,
        issued_utc="2026-12-09T10:00:00Z", expires_utc="2026-12-10T10:00:00Z",
        provenance_refs=["fixture:synthetic-only"])
    assert intake["status"] == "UNVERIFIED_INTAKE_CANDIDATE"
    assert intake["verification_status"] == "PENDING_NATIVE_CONSUMER"
    assert intake["issuer_recognized"] is False
    assert intake["authenticated"] is False
    assert intake["admitted"] is False
