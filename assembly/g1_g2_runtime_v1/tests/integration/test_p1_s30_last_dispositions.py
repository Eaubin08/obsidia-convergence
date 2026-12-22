from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.x509.oid import NameOID

from scripts import obsidia_caisson_vide_v1 as caisson
from scripts import obsidia_constitutional_jurisdiction_v1 as jurisdiction
from scripts.obsidia_p1_admin_cli_v1 import _canonical


def _signer(label: str):
    now = datetime.now(timezone.utc)
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, label)])
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
        .public_key(key.public_key()).serial_number(x509.random_serial_number())
        .not_valid_before((now - timedelta(days=1)).replace(tzinfo=None))
        .not_valid_after((now + timedelta(days=30)).replace(tzinfo=None))
        .sign(key, hashes.SHA256()))
    return key, cert


def _spki_sha256(cert: x509.Certificate) -> str:
    der = cert.public_key().public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    return sha256(der).hexdigest()


def _cert_sha256(cert: x509.Certificate) -> str:
    return sha256(cert.public_bytes(serialization.Encoding.DER)).hexdigest()


def _signed_evidence(*, key, cert, signer_id: str, fields: dict, expired: bool = False,
                     nonce: str | None = None):
    now = datetime.now(timezone.utc)
    issued = now - timedelta(minutes=2)
    expires = now - timedelta(seconds=1) if expired else now + timedelta(minutes=10)
    issued_text = issued.isoformat().replace("+00:00", "Z")
    expires_text = expires.isoformat().replace("+00:00", "Z")
    nonce = nonce or f"lab-nonce-{signer_id}-{now.timestamp()}"
    payload = {"verifier_id": signer_id, "machine_id": "P1-S30-SYNTHETIC-LAB",
        "issuer_id": signer_id, "scope": "P1_CONSTITUTIONAL_EVIDENCE_LAB",
        "nonce": nonce, "issued_at_utc": issued_text, "expires_at_utc": expires_text,
        **fields}
    der = cert.public_bytes(serialization.Encoding.DER)
    signature = key.sign(_canonical(payload), padding.PKCS1v15(), hashes.SHA256())
    return {"schema": "P1_SIGNED_EVIDENCE_ATTESTATION_V1",
        "verifier_id": signer_id, "machine_id": "P1-S30-SYNTHETIC-LAB",
        "issuer_id": signer_id, "public_key_fingerprint_sha256": _spki_sha256(cert),
        "certificate_der_sha256": sha256(der).hexdigest(),
        "certificate_der_base64": base64.b64encode(der).decode("ascii"),
        "scope": "P1_CONSTITUTIONAL_EVIDENCE_LAB", "nonce": nonce,
        "issued_at_utc": issued_text, "expires_at_utc": expires_text,
        "signature_base64": base64.b64encode(signature).decode("ascii"),
        "signed_payload": payload}


def _evidence_ref(bundle: dict) -> str:
    return f"sha256:{jurisdiction._canonical_record_sha256(bundle)}"


def _claims(bundle: dict) -> dict:
    fixed = {"verifier_id", "machine_id", "issuer_id", "scope", "nonce",
             "issued_at_utc", "expires_at_utc"}
    return {key: value for key, value in bundle["signed_payload"].items() if key not in fixed}


def test_article11_brody_native_checker_consumes_actual_content_and_preserves_conflict(tmp_path):
    candidate = jurisdiction.prepare_article11_multi_perspective_candidate(
        analysis_ref="analysis:s30-content", purpose_ref="purpose:compare-lab",
        scope_ref="scope:synthetic-measurement",
        perspective_records=[
            {"perspective_ref": "perspective:source-a", "claim_refs": ["claim:a"],
             "support_refs": ["support:a"], "counterargument_refs": ["counter:a"],
             "uncertainty_refs": ["uncertainty:a"]},
            {"perspective_ref": "perspective:source-b", "claim_refs": ["claim:b"],
             "support_refs": ["support:b"], "counterargument_refs": ["counter:b"],
             "uncertainty_refs": ["uncertainty:b"]},
        ])
    produced = ("La pression de vanne X est de 10 bars. "
                "Une autre source indique que la pression de vanne X est de 12 bars.")
    review = jurisdiction.review_article11_multi_perspective_candidate(
        candidate=candidate, produced_content=produced)
    assert review["status"] == "MULTIPERSPECTIVE_CONTENT_CONFLICTS_PRESERVED_REQUIRES_REVIEW"
    assert review["brody_native_source_sha256"]
    assert review["brody_claims_extracted"] >= 2
    assert review["conflicts_count"] == 1
    assert review["conflicting_claims_preserved"] is True
    assert review["semantic_balance_verified"] is False
    assert review["ideological_steering_absence_proven"] is False
    one_sided = jurisdiction.review_article11_multi_perspective_candidate(
        candidate=candidate, produced_content="La pression de vanne X est de 10 bars.")
    assert one_sided["status"] == "HOLD_ARTICLE11_NO_COMPARABLE_CONTENT_CONFLICT_DETECTED"
    from scripts.obsidia_cognitive_runtime_bridge_v1 import run_isolated_cognitive_p1_pipeline
    pipeline = run_isolated_cognitive_p1_pipeline(
        {"note": "synthetic article 11 content review"}, isolated_m1_root=tmp_path / "article11",
        article11_multi_perspective_request={"analysis_ref": "analysis:s30-content",
            "perspective_records": candidate["perspectives"], "purpose_ref": "purpose:compare-lab",
            "scope_ref": "scope:synthetic-measurement", "produced_content": produced})
    assert pipeline["article11_multi_perspective_review"]["status"] == (
        "MULTIPERSPECTIVE_CONTENT_CONFLICTS_PRESERVED_REQUIRES_REVIEW")
    assert pipeline["article11_multi_perspective_review"]["semantic_balance_verified"] is False
    assert pipeline["native_memory_written"] is False
    assert pipeline["execution_authorized"] is False


def test_article16_bounded_caisson_entry_collection_memory_transmission_and_use(tmp_path, monkeypatch):
    store = caisson.ProvisionalExperienceStore()
    location = store.ingest_untrusted({"nested": {"gps_coordinates": [48.0, 2.0]}},
                                      source_id="s30-lab-source")
    assert location["status"] == "HOLD"
    assert location["reason"] == "ARTICLE16_SURVEILLANCE_COLLECTION_NOT_ADMISSIBLE_AT_UNTRUSTED_INGRESS"
    assert location["provisional_experience_created"] is False
    assert store.experiences == {}
    assert "48.0" not in json.dumps(location)
    identifying_source = store.ingest_untrusted({"observation": "synthetic"},
                                                source_id="researcher@example.invalid")
    assert identifying_source["status"] == "HOLD"
    assert identifying_source["reason"] == "ARTICLE16_SOURCE_IDENTIFIER_MUST_BE_OPAQUE"

    accepted = store.ingest_untrusted({"observation": "public synthetic input"},
                                      source_id="s30-lab-source")
    assert accepted["status"] == "CONFINED_PROVISIONAL"
    assert accepted["native_memory_written"] is False
    assert accepted["promoted"] is False
    saved = json.dumps(store.experiences, ensure_ascii=False)
    assert "public synthetic input" not in saved
    assert "s30-lab-source" not in saved
    assert accepted["observation"]["source_class"] == "UNTRUSTED_EXTERNAL"
    assert "source_id" not in accepted["observation"]

    outbound = caisson.sanitize_outbound_response({"body": "safe", "private_key": "SYNTHETIC_SECRET"})
    assert "SYNTHETIC_SECRET" not in json.dumps(outbound)
    traceability = jurisdiction.prepare_enhanced_traceability_candidate(
        operation_ref="REVIEW_ENHANCED_TRACEABILITY", jurisdiction_ref="jurisdiction:lab-review",
        justification_ref="justification:s30", scope_refs=["scope:one-case"],
        proportionality_evidence_refs=["evidence:synthetic"], reassessment_ref="review:expiry")
    assert traceability["traceability_enabled"] is False
    assert traceability["identity_disclosed"] is False
    assert traceability["privacy_rights_removed"] is False
    from test_p1_priority_closure_contracts import _c875_lab_inputs
    route = jurisdiction.route_constitutional_review_to_c875(
        review_candidate=traceability,
        c875_inputs=_c875_lab_inputs(tmp_path=tmp_path / "article16-c875",
            rights=["REVIEW_ENHANCED_TRACEABILITY"], operation="REVIEW_ENHANCED_TRACEABILITY"))
    assert route["status"] == "REVIEW_ROUTED_CANDIDATE_NOT_DECIDED"
    assert route["execution_authorized"] is False

    # Exercise the actual bridge return boundary with a hostile synthetic
    # intermediate result; no favorable authority or memory result is mocked.
    from scripts import obsidia_cognitive_runtime_bridge_v1 as bridge
    monkeypatch.setattr(bridge._CV, "bridge_caisson_to_memory_promotion_readonly",
        lambda *_args, **_kwargs: {"status": "HOLD", "promoted": False,
                                   "private_key": "SYNTHETIC_OUTBOUND_SECRET"})
    pipeline = bridge.run_isolated_cognitive_p1_pipeline(
        {"observation": "public synthetic input"}, isolated_m1_root=tmp_path / "article16-bridge",
        source_id="s30-lab-source", human_validation_packet={})
    outbound = json.dumps(pipeline, ensure_ascii=False)
    assert "SYNTHETIC_OUTBOUND_SECRET" not in outbound
    assert "public synthetic input" not in outbound
    assert "s30-lab-source" not in outbound
    assert pipeline["human_bridge_result"]["private_key"] == "[REDACTED_INTERNAL_SECRET]"
    assert pipeline["native_memory_written"] is False
    assert pipeline["execution_authorized"] is False


def test_article15_signed_identity_consent_provenance_are_consumed_unqualified(tmp_path):
    now = datetime.now(timezone.utc)
    identity_key, identity_cert = _signer("SYNTHETIC-IDENTITY-ISSUER")
    subject_key, subject_cert = _signer("SYNTHETIC-SUBJECT-KEY")
    source_key, source_cert = _signer("SYNTHETIC-SOURCE")
    representation = "representation:s30-person"
    person = "person:synthetic-s30"
    purpose = "purpose:synthetic-consented-use"
    audience = "audience:synthetic-lab"
    content_hash = sha256(b"synthetic representation bytes").hexdigest()
    identity = _signed_evidence(key=identity_key, cert=identity_cert,
        signer_id="synthetic-identity-issuer", fields={
            "evidence_kind": "IDENTITY_KEY_BINDING", "case_ref": representation,
            "subject_ref": person, "purpose_ref": purpose, "audience_ref": audience,
            "bound_subject_key_spki_sha256": _spki_sha256(subject_cert)})
    consent = _signed_evidence(key=subject_key, cert=subject_cert,
        signer_id="synthetic-subject", fields={
            "evidence_kind": "PERSON_CONSENT", "case_ref": representation,
            "subject_ref": person, "purpose_ref": purpose, "audience_ref": audience,
            "representation_ref": representation, "content_sha256": content_hash,
            "consent_statement": "CONSENT_TO_THIS_REPRESENTATION"})
    provenance = _signed_evidence(key=source_key, cert=source_cert,
        signer_id="synthetic-source", fields={
            "evidence_kind": "REPRESENTATION_PROVENANCE", "case_ref": representation,
            "representation_ref": representation, "purpose_ref": purpose,
            "content_sha256": content_hash})
    evidence = [identity, consent, provenance]
    candidate = jurisdiction.review_article15_representation_use_candidate(
        representation_ref=representation, declared_class="DECLARED_CLAIM",
        purpose_ref=purpose, audience_ref=audience, disclosure_ref=None,
        provenance_refs=[f"sha256:{content_hash}"], real_person_ref=person,
        use_intent="CONSENTED_REPRESENTATION", signed_evidence_attestations=evidence,
        signed_evidence_revoked_certificate_sha256=[])
    assert candidate["status"] == "SIGNED_REPRESENTATION_CANDIDATE_UNQUALIFIED"
    consumed = jurisdiction.consume_article15_representation_use_candidate(candidate=candidate)
    assert consumed["status"] == "SIGNED_REPRESENTATION_CRYPTO_PROOFS_CONSUMED_UNQUALIFIED"
    assert consumed["cryptographic_evidence_verified"] is True
    assert consumed["identity_qualified"] is False
    assert consumed["consent_authenticated"] is False
    assert consumed["provenance_authenticated"] is False
    assert consumed["truth_verified"] is False
    assert consumed["execution_authorized"] is False
    from scripts.obsidia_cognitive_runtime_bridge_v1 import run_isolated_cognitive_p1_pipeline
    pipeline = run_isolated_cognitive_p1_pipeline(
        {"note": "synthetic representation content"}, isolated_m1_root=tmp_path / "article15",
        article15_representation_request={
            "representation_ref": representation, "declared_class": "DECLARED_CLAIM",
            "purpose_ref": purpose, "audience_ref": audience, "disclosure_ref": None,
            "provenance_refs": [f"sha256:{content_hash}"], "real_person_ref": person,
            "use_intent": "CONSENTED_REPRESENTATION",
            "signed_evidence_attestations": evidence,
            "signed_evidence_revoked_certificate_sha256": []})
    assert pipeline["article15_representation_review"]["status"] == (
        "SIGNED_REPRESENTATION_CRYPTO_PROOFS_CONSUMED_UNQUALIFIED")
    assert pipeline["native_memory_written"] is False
    assert pipeline["execution_authorized"] is False

    substituted_key, substituted_cert = _signer("SYNTHETIC-SUBSTITUTED-SUBJECT")
    substituted_consent = _signed_evidence(key=substituted_key, cert=substituted_cert,
        signer_id="synthetic-subject-substitute", fields=_claims(consent))
    key_substitution = jurisdiction.review_article15_representation_use_candidate(
        representation_ref=representation, declared_class="DECLARED_CLAIM",
        purpose_ref=purpose, audience_ref=audience, disclosure_ref=None,
        provenance_refs=[f"sha256:{content_hash}"], real_person_ref=person,
        use_intent="CONSENTED_REPRESENTATION",
        signed_evidence_attestations=[identity, substituted_consent, provenance],
        signed_evidence_revoked_certificate_sha256=[])
    assert key_substitution["status"] == "HOLD"
    assert key_substitution["signed_evidence_review"]["reason"] == "ARTICLE15_IDENTITY_TO_CONSENT_KEY_BINDING_MISMATCH"

    revoked = jurisdiction.review_article15_representation_use_candidate(
        representation_ref=representation, declared_class="DECLARED_CLAIM",
        purpose_ref=purpose, audience_ref=audience, disclosure_ref=None,
        provenance_refs=[f"sha256:{content_hash}"], real_person_ref=person,
        use_intent="CONSENTED_REPRESENTATION", signed_evidence_attestations=evidence,
        signed_evidence_revoked_certificate_sha256=[_cert_sha256(subject_cert)])
    assert revoked["status"] == "HOLD"

    expired_consent = _signed_evidence(key=subject_key, cert=subject_cert,
        signer_id="synthetic-subject-expired", fields=_claims(consent), expired=True)
    expired = jurisdiction.review_article15_representation_use_candidate(
        representation_ref=representation, declared_class="DECLARED_CLAIM",
        purpose_ref=purpose, audience_ref=audience, disclosure_ref=None,
        provenance_refs=[f"sha256:{content_hash}"], real_person_ref=person,
        use_intent="CONSENTED_REPRESENTATION", signed_evidence_attestations=[
            identity, expired_consent, provenance], signed_evidence_revoked_certificate_sha256=[])
    assert expired["status"] == "HOLD"


def test_article50_appeal_signed_evidence_is_consumed_by_transition_review(tmp_path):
    transition_ref = "transition:s30-appeal"
    subject_ref = "subject:s30-appeal"
    jurisdiction_ref = "jurisdiction:lab-review"
    operation = "REVIEW_APPEAL_EVIDENCE"
    key, cert = _signer("SYNTHETIC-APPEAL-WITNESS")
    bundle = _signed_evidence(key=key, cert=cert, signer_id="synthetic-appeal-witness",
        fields={"evidence_kind": "APPEAL_NEW_EVIDENCE", "case_ref": transition_ref,
            "subject_ref": subject_ref, "jurisdiction_ref": jurisdiction_ref,
            "operation_ref": operation, "evidence_claim": "synthetic-new-measurement"})
    source = {"subject_ref": subject_ref, "version_ref": "version:1", "state": "INITIAL_REVIEW"}
    effect_refs = ["effect:s30-appeal-review"]
    target = {"subject_ref": subject_ref, "version_ref": "version:2",
        "state": "APPEAL_EVIDENCE_REVIEW", "predecessor_state_sha256":
            jurisdiction._canonical_record_sha256(source), "effect_refs": effect_refs}
    transition = jurisdiction.prepare_governance_transition(
        transition_ref=transition_ref, kind="APPEAL_REFERRAL", subject_ref=subject_ref,
        source_version_ref="version:1", target_version_ref="version:2",
        jurisdiction_ref=jurisdiction_ref, operation_ref=operation,
        authority_request_ref="authority-request:s30-appeal", constitutional_refs=["50"],
        evidence_refs=["fixture:initial", _evidence_ref(bundle)], source_state=source,
        target_state=target, condition_refs=["condition:appeal-evidence"], effect_refs=effect_refs)
    from test_p1_priority_closure_contracts import _c875_lab_inputs
    c875 = _c875_lab_inputs(tmp_path=tmp_path / "article50-c875", rights=[operation],
        operation=operation, jurisdiction=jurisdiction_ref)
    review = jurisdiction.verify_governance_transition_candidate(
        transition=transition, source_state=source, target_state=target, c875_inputs=c875,
        evidence_attestations=[bundle], evidence_revoked_certificate_sha256=[],
        evidence_replay_nonces=set())
    assert review["state_continuity_verified"] is True
    assert review["evidence_cryptographically_verified"] is True
    assert review["evidence_attestation_results"][0]["issuer_qualified"] is False
    assert review["source_version_preserved"] is True
    assert review["activation_performed"] is False
    assert review["execution_authorized"] is False

    tampered = {**bundle, "signed_payload": {**bundle["signed_payload"],
        "evidence_claim": "substituted-after-signature"}}
    rejected = jurisdiction.verify_governance_transition_candidate(
        transition=transition, source_state=source, target_state=target, c875_inputs=c875,
        evidence_attestations=[tampered], evidence_revoked_certificate_sha256=[],
        evidence_replay_nonces=set())
    assert "TRANSITION_SIGNED_EVIDENCE_REQUIRES_VALID_CONTEXT_BOUND_ATTESTATION" in rejected["blockers"]
    assert rejected["evidence_cryptographically_verified"] is False


def test_article52_c875_consumes_conflicting_signed_evidence_without_finding(tmp_path):
    case = "incident:s30-contradictory-corruption-report"
    jurisdiction_ref = "jurisdiction:lab-review"
    operation = "REVIEW_ANTI_CORRUPTION_EVIDENCE"
    key_a, cert_a = _signer("SYNTHETIC-WITNESS-A")
    key_b, cert_b = _signer("SYNTHETIC-WITNESS-B")
    first = _signed_evidence(key=key_a, cert=cert_a, signer_id="synthetic-witness-a",
        fields={"evidence_kind": "CORRUPTION_WITNESS_STATEMENT", "case_ref": case,
            "jurisdiction_ref": jurisdiction_ref, "operation_ref": operation,
            "statement_ref": "statement:a", "position": "supports-allegation"})
    second = _signed_evidence(key=key_b, cert=cert_b, signer_id="synthetic-witness-b",
        fields={"evidence_kind": "CORRUPTION_WITNESS_STATEMENT", "case_ref": case,
            "jurisdiction_ref": jurisdiction_ref, "operation_ref": operation,
            "statement_ref": "statement:b", "position": "contradicts-allegation"})
    candidate = jurisdiction.prepare_article43_anti_corruption_review_candidate(
        incident_ref=case, reporter_ref="reporter:synthetic", source_ref="source:synthetic",
        jurisdiction_ref=jurisdiction_ref,
        evidence_refs=[_evidence_ref(first), _evidence_ref(second)],
        provenance_refs=["provenance:synthetic-a", "provenance:synthetic-b"])
    from test_p1_priority_closure_contracts import _c875_lab_inputs
    c875 = _c875_lab_inputs(tmp_path=tmp_path / "article52-c875", rights=[operation],
        operation=operation, jurisdiction=jurisdiction_ref)
    route = jurisdiction.route_constitutional_review_to_c875(
        review_candidate=candidate, c875_inputs=c875,
        evidence_attestations=[first, second],
        evidence_revoked_certificate_sha256=[], evidence_replay_nonces=set())
    assert route["status"] == "REVIEW_ROUTED_CANDIDATE_NOT_DECIDED", route
    assert route["evidence_cryptographically_verified"] is True
    assert route["evidence_authenticated"] is False
    assert route["evidence_issuer_qualified"] is False
    assert route["evidence_facts_verified"] is False
    assert route["finding_established"] is False
    assert route["sanction_selected"] is False
    assert route["execution_authorized"] is False

    altered = {**first, "signed_payload": {**first["signed_payload"], "position": "changed"}}
    rejected = jurisdiction.route_constitutional_review_to_c875(
        review_candidate=candidate, c875_inputs=c875,
        evidence_attestations=[altered, second],
        evidence_revoked_certificate_sha256=[], evidence_replay_nonces=set())
    assert rejected["status"] == "HOLD"
    assert rejected["reason"] == "C875_SIGNED_EVIDENCE_INVALID_OR_UNBOUND"


def test_article52_c132_receipt_binds_exact_c875_candidate_but_keeps_witness_unrecognized(tmp_path):
    import base64
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ed25519
    from scripts.obsidia_sigma_rule_measurements_v1 import (
        CandidateSQLiteNonceStore, _canonical, _sha256,
        verify_c132_external_checkpoint_receipt,
    )

    candidate = jurisdiction.prepare_article43_anti_corruption_review_candidate(
        incident_ref="incident:s30-c132-binding", reporter_ref="reporter:synthetic",
        source_ref="source:synthetic", jurisdiction_ref="jurisdiction:lab-review",
        evidence_refs=["fixture:synthetic-contradiction"],
        provenance_refs=["provenance:synthetic-contradiction"])
    consumer_binding = {"consumer": "ARTICLE52_C875_REVIEW_CANDIDATE",
        "candidate_sha256": candidate["candidate_sha256"],
        "jurisdiction_ref": candidate["jurisdiction_ref"]}
    store = CandidateSQLiteNonceStore(tmp_path / "c132" / "replay.sqlite",
                                      allowed_root=tmp_path / "c132")
    store.consume("nonce-s30-article52", "a" * 64, "b" * 64, "2026-12-12T00:00:00Z")
    checkpoint = store.checkpoint()
    request = store.prepare_external_checkpoint_request(consumer_binding=consumer_binding)
    now = datetime.now(timezone.utc)
    witness = ed25519.Ed25519PrivateKey.generate()
    body = {"schema": "OBSIDIA_C132_MONOTONIC_WITNESS_RECEIPT_V1",
        "namespace": "P1_C132_NONCE_REPLAY", "witness_id": "SYNTHETIC-WITNESS-S30",
        "monotonic_counter": checkpoint["sequence"],
        "checkpoint_sha256": checkpoint["checkpoint_sha256"],
        "chain_head_sha256": checkpoint["chain_head_sha256"],
        "merkle_root_sha256": checkpoint["merkle_root_sha256"],
        "request_sha256": request["request_sha256"],
        "consumer_binding": consumer_binding,
        "consumer_binding_sha256": _sha256(consumer_binding),
        "issued_utc": (now - timedelta(seconds=1)).isoformat(),
        "expires_utc": (now + timedelta(minutes=5)).isoformat()}
    receipt = {**body, "signature_base64": base64.b64encode(
        witness.sign(_canonical(body))).decode("ascii")}
    public_key = tmp_path / "c132-witness-public.pem"
    public_key.write_bytes(witness.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
    review = verify_c132_external_checkpoint_receipt(checkpoint, receipt,
        witness_public_key_path=public_key,
        expected_request_sha256=request["request_sha256"],
        expected_consumer_binding=consumer_binding, now=now)
    assert review["cryptographic_signature_valid"] is True
    assert review["status"] == "EXTERNAL_SIGNATURE_VALID_UNTRUSTED"
    assert review["witness_recognized"] is False
    assert review["anti_rollback_proven"] is False
    assert review["external_anchor_status"] == "EXTERNAL_ANCHOR_PENDING"

