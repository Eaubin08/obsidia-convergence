from __future__ import annotations

import importlib.util
from pathlib import Path


HERE = Path(__file__).resolve()
CANDIDATE = HERE.parents[1] / "CANDIDATE"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, CANDIDATE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


def test_source_scope_integrity_does_not_imply_authenticity_or_integration(tmp_path):
    import hashlib
    import json

    gate = _load("p1_s21_source_recognition_candidate")
    payload = tmp_path / "source.bin"
    payload.write_bytes(b"synthetic-source")
    scope = {"schema": "P1_SOURCE_SCOPE_V1", "files": [{
        "path": "source.bin", "sha256": hashlib.sha256(payload.read_bytes()).hexdigest()}]}
    checked = gate.verify_source_scope(scope, tmp_path)
    assert checked["status"] == "CURRENT_INTEGRITY_MATCH"
    assert checked["historical_authenticity"] == "NOT_ESTABLISHED"
    assert checked["integration_authorized"] is False
    request = gate.prepare_recognition_request(scope, competent_authority_ref="authority:review")
    held = gate.validate_recognition_attestation(
        request, {"scope_sha256": request["scope_sha256"], "recognition_decision": "RECOGNIZE"},
        source_admissibility="UNRESOLVED")
    assert held["status"] == "HOLD"
    assert held["historical_git_provenance_created"] is False


def test_s22_article65_reads_native_c655_snapshot_instead_of_empty_caller_array(tmp_path, monkeypatch):
    import sys

    repo_root = HERE.parents[3]
    runtime_root = repo_root / "assembly" / "g1_g2_runtime_v1"
    if str(runtime_root) not in sys.path:
        sys.path.insert(0, str(runtime_root))
    integration_path = runtime_root / "tests" / "integration" / "test_p1_s11_native_mandate_lifecycle.py"
    integration_spec = importlib.util.spec_from_file_location("s22_native_c655_fixture", integration_path)
    integration = importlib.util.module_from_spec(integration_spec)
    assert integration_spec and integration_spec.loader
    integration_spec.loader.exec_module(integration)

    continuity = _load("p1_s21_personal_continuity_candidate")
    extension = integration.extension
    monkeypatch.setattr(extension, "G4Q_LAB_ROOT", tmp_path)
    from scripts.obsidia_p1_genesis_g4q_v1 import C675_ROOT
    c655 = extension._native_module("s22_c655_fixture", C675_ROOT / "src" / "g4q_lab_registry.py")
    db = tmp_path / "s22-c655-native-lab.sqlite"
    registry, admin_key = integration._native_c655(db, c655)
    mandate = integration._mandate("M-S22-CONNECTOR-1")
    staged = integration._stage_native_candidate(db, registry, admin_key, mandate)
    assert staged["registered"] is False

    request = {
        "c655_db_path": str(db),
        # A stale/empty caller array must never override the native registry.
        "mandate_records": [],
        "c675_request": None, "c675_anchor_verification": None,
        "c655_registration_receipt_review": None, "g4q_evidence": None,
        "genesis_transition": None, "origin_authority": None,
        "identity": "actor:lab-user", "function": "registrar",
        "jurisdiction": "jurisdiction:lab-alpha", "operation": "review",
    }
    materialized, evidence = continuity._materialize_native_c655_request(request)
    assert evidence["status"] == "C655_NATIVE_RECORDS_READ_UNANCHORED"
    assert evidence["c655_record_count"] == 1
    assert evidence["permission_active"] is False
    assert materialized is not None
    assert materialized["mandate_records"][0]["mandate"]["mandate_id"] == "M-S22-CONNECTOR-1"
    assert materialized["mandate_records"][0]["status"] == "CANDIDATE_STORED_UNANCHORED"
    assert "c655_db_path" not in materialized

    from scripts.obsidia_p1_vertical_convergence_v1 import resolve_c875_mandate_chain
    resolution = resolve_c875_mandate_chain(**materialized)
    assert "C655_MANDATE_RECORDS_MISSING" not in resolution["blockers"]
    assert "REQUESTED_MANDATE_NOT_FOUND_IN_C655_CANDIDATES" not in resolution["blockers"]
    assert resolution["mandate_id"] == "M-S22-CONNECTOR-1"
    assert resolution["status"] == "HOLD"
    assert resolution["authorizing"] is False
    assert resolution["execution_authorized"] is False
    assert "C655_SOVEREIGN_REGISTRATION_RECEIPT_REQUIRED" in resolution["blockers"]
    assert "C675_EXTENSION_ANCHOR_REQUEST_MISSING" in resolution["blockers"]
    assert "G4Q_IDENTITY_BINDING_ISSUER_OR_REVOCATION_NOT_RECOGNIZED" in resolution["blockers"]
    assert "GENESIS_CONSTITUENT_EVIDENCE_NOT_VERIFIED" in resolution["blockers"]
    assert "ORIGIN_AUTHORITY_NOT_RECOGNIZED" in resolution["blockers"]

    source_context = {"context_ref": "context:s22-lab-source",
        "purpose_ref": "purpose:s22-lab-continuity",
        "jurisdiction_ref": "jurisdiction:lab-alpha", "memory_domain": "INDIVIDUAL"}
    destination_context = {"context_ref": "context:s22-lab-destination",
        "purpose_ref": source_context["purpose_ref"],
        "jurisdiction_ref": source_context["jurisdiction_ref"],
        "memory_domain": "INDIVIDUAL", "identity_data_ref": "actor:lab-user",
        "function_ref": "registrar", "operation_ref": "review"}
    memory_record = {"schema": "P1_MEMORY_CONTEXT_BINDING_V1",
        "checkpoint_id": "checkpoint:s22-synthetic", **source_context,
        "identity_data_ref": "actor:lab-user",
        "cognitive_data": {"summary_ref": "cognitive:s22-synthetic"},
        "learning_contribution": {"candidate_ref": "learning:s22-synthetic"},
        "provenance": [{"source_ref": "source:s22-synthetic", "sha256": "a" * 64}]}
    candidate = continuity.prepare_personal_continuity_candidate(
        checkpoint={"checkpoint_id": memory_record["checkpoint_id"]},
        source_context=source_context, destination_context=destination_context,
        memory_record=memory_record)
    consumed = continuity.evaluate_personal_continuity_with_current_hat(
        candidate=candidate, memory_record=memory_record,
        current_context=destination_context, current_rights_request=request)
    assert consumed["status"] == "HOLD"
    assert consumed["c655_registry_read"]["status"] == "C655_NATIVE_RECORDS_READ_UNANCHORED"
    assert "C655_MANDATE_RECORDS_MISSING" not in consumed["current_rights_blockers"]
    assert "C655_SOVEREIGN_REGISTRATION_RECEIPT_REQUIRED" in consumed["current_rights_blockers"]
    assert consumed["rights_rechecked_at_restore"] is True
    assert consumed["payload_released"] is False
    assert consumed["authorizing"] is False

    unconfigured, hold = continuity._materialize_native_c655_request({
        **request, "c655_db_path": "", "mandate_records": []})
    assert unconfigured is None
    assert hold["reason"] == "C655_REGISTRY_SOURCE_NOT_CONFIGURED"


def test_s22_c655_receipt_c675_anchor_and_c875_consume_one_native_snapshot(tmp_path, monkeypatch):
    import base64
    import sys
    from datetime import datetime, timedelta, timezone

    repo_root = HERE.parents[3]
    runtime_root = repo_root / "assembly" / "g1_g2_runtime_v1"
    if str(runtime_root) not in sys.path:
        sys.path.insert(0, str(runtime_root))
    integration_path = runtime_root / "tests" / "integration" / "test_p1_s11_native_mandate_lifecycle.py"
    integration_spec = importlib.util.spec_from_file_location("s22_receipt_anchor_native_fixture", integration_path)
    integration = importlib.util.module_from_spec(integration_spec)
    assert integration_spec and integration_spec.loader
    integration_spec.loader.exec_module(integration)

    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ed25519
    from scripts.obsidia_founder_genesis_candidate_v1 import prepare_authority_mandate
    from scripts.obsidia_p1_genesis_g4q_v1 import C675_ROOT
    from scripts.obsidia_p1_vertical_convergence_v1 import resolve_c875_mandate_chain

    extension = integration.extension
    monkeypatch.setattr(extension, "G4Q_LAB_ROOT", tmp_path)
    c655 = extension._native_module("s22_receipt_c655", C675_ROOT / "src" / "g4q_lab_registry.py")
    c675 = extension._native_module("s22_receipt_c675", C675_ROOT / "src" / "g4q_external_state_anchor.py")
    db = tmp_path / "s22-c655-c675-c875.sqlite"
    registry, admin_key = integration._native_c655(db, c655)
    mandate = prepare_authority_mandate(
        mandate_id="M-S22-CHAIN-SYNTHETIC", holder_id="actor:s22-lab",
        function="memory-reviewer", jurisdiction="jurisdiction:s22-lab",
        rights=["read_memory"], duties=["record_events"],
        limits=["no_execution_authority"], origin_authority_ref="authority:s22-lab-origin",
        source_declaration_sha256="e" * 64, provenance_refs=["fixture:s22-native-lab"],
        delegable_rights=["read_memory"], delegation_conditions=["same-jurisdiction-only"],
        valid_from_utc="2026-01-01T00:00:00Z", expires_utc="2030-01-01T00:00:00Z")

    registration_request = extension.prepare_mandate_registration_request(
        mandate, g4q_evidence=None, genesis_transition=None, origin_authority=None)
    assert registration_request["status"] == "HOLD_REGISTRATION_PRECONDITIONS"
    assert registration_request["registry_mutated"] is False
    assert "C655_ORIGIN_AUTHORITY_PROOF_PACKAGE_MISSING_OR_INVALID" in registration_request["blockers"]

    staged = integration._stage_native_candidate(db, registry, admin_key, mandate)
    assert staged["status"] == "CANDIDATE_NATIVE_EVENT_APPENDED_LAB_ONLY"
    assert staged["native_event_receipt"]["operation"] == "MANDATE_CANDIDATE_STAGED"
    assert staged["sovereign_registration"] is False
    record = extension.read_candidate_mandate(db, mandate["mandate_id"])
    assert record["status"] == "CANDIDATE_STORED_UNANCHORED"
    assert record["mandate_sha256"] == staged["mandate_sha256"]

    c675_request = extension.prepare_c675_anchor_request(db, "P1-S22-CLOSED-LAB")
    binding = c675_request["candidate_anchor_payload"]["authority_extension"]
    assert binding["state_sha256"] == record["extension_state_sha256"]
    assert binding["mandate_sha256_by_id"][mandate["mandate_id"]] == record["mandate_sha256"]
    assert binding["effective_status_by_mandate_id"][mandate["mandate_id"]] == record["effective_status"]
    assert extension.verify_c675_registry_merkle_seal(c675_request)["status"] == "LOCAL_INTEGRITY_VERIFIED"

    anchor_key = ed25519.Ed25519PrivateKey.generate()
    anchor_service = c675.G4QExternalStateAnchorCandidate(
        tmp_path / "s22-c675-anchor.sqlite", "SYNTHETIC-S22-C675", anchor_key)
    published = extension.publish_c675_mandate_anchor_candidate(
        c675_request, anchor_service=anchor_service, nonce="s22-c675-native-anchor-nonce-01")
    assert published["status"] == "PUBLISHED_LAB_ONLY"
    assert published["sovereign_anchor"] is False
    public_key = tmp_path / "s22-c675-public.pem"
    public_key.write_bytes(anchor_key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
    c675_review = extension.verify_c675_mandate_anchor(
        c675_request, published["native_publisher_result"],
        signer_public_key_path=public_key, recognized_signer_ids={"SYNTHETIC-S22-C675"},
        c655_registry=registry, c675_anchor_service=anchor_service)
    assert c675_review["cryptographic_signature_valid"] is True
    assert c675_review["native_chain_verified"] is True
    assert c675_review["native_c655_extension_current"] is True
    assert c675_review["candidate_request_sha256"] == c675_request["request_sha256"]
    assert c675_review["sovereign_anchor"] is False

    # A synthetic, correctly signed LAB_ONLY receipt vector is bound to the
    # exact C675 base snapshot. It is intentionally not a C655 registration:
    # its event says candidate staging and no registrar policy is recognized.
    registrar_key = ed25519.Ed25519PrivateKey.generate()
    registrar_public_key = tmp_path / "s22-lab-registrar-public.pem"
    registrar_public_key.write_bytes(registrar_key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
    now = datetime.now(timezone.utc)
    base = c675_request["native_c675_base_snapshot"]
    native_event = staged["native_event_receipt"]
    receipt_event = {
        "schema": "OBSIDIA_C655_NATIVE_MANDATE_EVENT_RECEIPT_V1",
        "event_id": native_event["event_id"], "operation": "MANDATE_CANDIDATE_STAGED",
        "registry_id": base["registry_id"], "mandate_id": mandate["mandate_id"],
        "mandate_sha256": record["mandate_sha256"],
        "registry_version_before": native_event["registry_version_before"],
        "registry_version_after": native_event["registry_version_after"],
        "state_sha256_before": native_event["state_sha256_before"],
        "state_sha256": base["state_sha256"],
        "nonce_sha256": native_event["nonce_sha256"],
        "occurred_utc": native_event["occurred_utc"], "signature_algorithm": "Ed25519",
    }
    receipt_event["signature_base64"] = base64.b64encode(
        registrar_key.sign(extension.canonical(receipt_event))).decode("ascii")
    lab_registration_receipt = {
        "schema": extension.C655_REGISTRATION_RECEIPT_SCHEMA, "environment": "LAB_ONLY",
        "registrar_id": "SYNTHETIC-S22-UNRECOGNIZED-REGISTRAR",
        "registry_id": base["registry_id"], "mandate_id": mandate["mandate_id"],
        "mandate_sha256": record["mandate_sha256"], "registration_status": "REGISTERED",
        "revocation_status": "NOT_REVOKED", "registry_version": base["registry_version"],
        "state_sha256": base["state_sha256"], "event_receipt": receipt_event,
        "issued_utc": now.isoformat(), "expires_utc": (now + timedelta(minutes=5)).isoformat(),
        "signature_algorithm": "Ed25519",
    }
    lab_registration_receipt["signature_base64"] = base64.b64encode(
        registrar_key.sign(extension.canonical(lab_registration_receipt))).decode("ascii")
    c655_review = extension.verify_c655_mandate_registration_receipt(
        lab_registration_receipt, mandate, expected_registry_id=base["registry_id"],
        signer_public_key_path=registrar_public_key, now=now)
    assert c655_review["cryptographic_signature_valid"] is True
    assert c655_review["registrar_recognized"] is False
    assert c655_review["status"] == "HOLD_REGISTRAR_UNRECOGNIZED_OR_RECEIPT_INVALID"
    assert "C655_RECEIPT_NOT_SOVEREIGN_REGISTRATION_CONTRACT" in c655_review["blockers"]
    assert "C655_EVENT_RECEIPT_DOES_NOT_BIND_REGISTRATION_STATE" in c655_review["blockers"]

    continuity = _load("p1_s21_personal_continuity_candidate")
    c875_request, c655_read = continuity._materialize_native_c655_request({
        "c655_db_path": str(db), "identity": mandate["holder"],
        "function": mandate["function"], "jurisdiction": mandate["jurisdiction"],
        "operation": "read_memory", "mandate_records": [],
        "c675_request": c675_request, "c675_anchor_verification": c675_review,
        "c655_registration_receipt_review": c655_review,
        "g4q_evidence": None, "genesis_transition": None, "origin_authority": None,
    })
    assert c655_read["status"] == "C655_NATIVE_RECORDS_READ_UNANCHORED"
    assert c875_request is not None
    resolved = resolve_c875_mandate_chain(**c875_request)
    assert resolved["status"] == "HOLD"
    assert resolved["mandate_id"] == mandate["mandate_id"]
    assert resolved["resolved_jurisdiction"] == mandate["jurisdiction"]
    assert "C655_MANDATE_RECORDS_MISSING" not in resolved["blockers"]
    assert "C675_REQUEST_DOES_NOT_BIND_THE_C655_EXTENSION_AND_MANDATES" not in resolved["blockers"]
    assert "C655_REGISTRATION_RECEIPT_NOT_VERIFIED_BY_RECOGNIZED_POLICY" in resolved["blockers"]
    assert "C655_REGISTRATION_RECEIPT_NOT_CURRENT_IN_C675_SNAPSHOT" not in resolved["blockers"]
    assert "C675_ANCHOR_SIGNATURE_OR_REQUEST_BINDING_INVALID" not in resolved["blockers"]
    assert resolved["authorizing"] is False
    assert resolved["execution_authorized"] is False

    missing_receipt = resolve_c875_mandate_chain(**{
        **c875_request, "c655_registration_receipt_review": None})
    assert "C655_SOVEREIGN_REGISTRATION_RECEIPT_REQUIRED" in missing_receipt["blockers"]
    wrong_jurisdiction = resolve_c875_mandate_chain(**{
        **c875_request, "jurisdiction": "jurisdiction:s22-other"})
    assert "REQUESTED_MANDATE_NOT_FOUND_IN_C655_CANDIDATES" in wrong_jurisdiction["blockers"]

    diverged_receipt = {**c655_review, "state_sha256": "f" * 64}
    mismatched_snapshot = resolve_c875_mandate_chain(**{
        **c875_request, "c655_registration_receipt_review": diverged_receipt})
    assert "C655_REGISTRATION_RECEIPT_NOT_CURRENT_IN_C675_SNAPSHOT" in mismatched_snapshot["blockers"]

    invalid_receipt = {**lab_registration_receipt, "signature_base64": base64.b64encode(b"invalid").decode("ascii")}
    invalid_receipt_review = extension.verify_c655_mandate_registration_receipt(
        invalid_receipt, mandate, expected_registry_id=base["registry_id"],
        signer_public_key_path=registrar_public_key, now=now)
    assert invalid_receipt_review["cryptographic_signature_valid"] is False
    assert "C655_REGISTRATION_RECEIPT_SIGNATURE_INVALID" in invalid_receipt_review["blockers"]
    invalid_receipt_resolution = resolve_c875_mandate_chain(**{
        **c875_request, "c655_registration_receipt_review": invalid_receipt_review})
    assert "C655_REGISTRATION_RECEIPT_NOT_VERIFIED_BY_RECOGNIZED_POLICY" in invalid_receipt_resolution["blockers"]

    missing_anchor = resolve_c875_mandate_chain(**{
        **c875_request, "c675_anchor_verification": None})
    assert "C675_SIGNED_ANCHOR_NOT_VERIFIED" in missing_anchor["blockers"]

    revoked = integration._lifecycle_event(
        db, registry, admin_key, mandate["mandate_id"], "REVOKE", "s22-revoke-mandate-nonce-01")
    assert revoked["effective_status"] == "REVOKED"
    revoked_record = extension.read_candidate_mandate(db, mandate["mandate_id"])
    revoked_resolution = resolve_c875_mandate_chain(**{
        **c875_request, "mandate_records": [revoked_record]})
    assert "C655_MANDATE_REVOKED" in revoked_resolution["blockers"]
    assert revoked_resolution["authorizing"] is False
    assert revoked_resolution["execution_authorized"] is False
    stale_anchor = extension.verify_c675_mandate_anchor(
        c675_request, published["native_publisher_result"],
        signer_public_key_path=public_key, recognized_signer_ids={"SYNTHETIC-S22-C675"},
        c655_registry=registry, c675_anchor_service=anchor_service)
    assert stale_anchor["cryptographic_signature_valid"] is True
    assert stale_anchor["native_c655_extension_current"] is False
    assert stale_anchor["native_chain_verified"] is False
    revoked_with_stale_anchor = resolve_c875_mandate_chain(**{
        **c875_request, "mandate_records": [revoked_record],
        "c675_anchor_verification": stale_anchor})
    assert "C655_MANDATE_REVOKED" in revoked_with_stale_anchor["blockers"]
    assert "C675_NATIVE_CHAIN_C655_HISTORY_OR_CURRENT_EXTENSION_UNVERIFIED" in revoked_with_stale_anchor["blockers"]


def test_d10_d12_unsigned_declaration_binds_exact_act_and_native_constitution_digest():
    import hashlib
    import sys

    repo_root = HERE.parents[3]
    sys.path.insert(0, str(repo_root / "assembly" / "g1_g2_runtime_v1"))
    from scripts.obsidia_founder_genesis_candidate_v1 import prepare_constituent_declaration
    from scripts.obsidia_founder_constituent_signature_v1 import _validate_declaration

    act_path = HERE.parents[1] / "ACTE_D10_D12_CANDIDAT.json"
    act = __import__("json").loads(act_path.read_text(encoding="utf-8"))
    digest = hashlib.sha256(act_path.read_bytes()).hexdigest()
    declaration = prepare_constituent_declaration(
        declared_identity_id="identity:synthetic-test-only",
        constitution_ref=f"{act['constitution_ref']}:SHA256:{act['constitution_sha256']}",
        g4p_public_key_id="0" * 64,
        constituent_scope=f"P1_D10_D12_ACT_SHA256:{digest}",
        contract_version="FOUNDER_CONSTITUENT_DECLARATION_V1",
        source_ref=f"synthetic-test:{digest}")
    content, _, constitution_digest = _validate_declaration(declaration)
    assert content["constituent_scope"].endswith(digest)
    assert constitution_digest == act["constitution_sha256"]
    assert declaration["signature"] is None
    assert declaration["authorizing"] is False


def test_article_65_personal_continuity_keeps_rights_and_cross_jurisdiction_fail_closed():
    import sys

    continuity = _load("p1_s21_personal_continuity_candidate")
    demo_env = HERE.parents[2] / "10_S19_F10_CLOSURE_COMPLEMENT" / "DEMO_ENV"
    sys.path.insert(0, str(demo_env))
    from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_memory import (
        persistent_fractal_memory as native_f10,
    )

    from types import SimpleNamespace
    native_session = SimpleNamespace(session_id="S21-SYNTHETIC-ARTICLE65", cognitive_ledger={
        "active_proofs": ["S21-SYNTHETIC-PROOF"], "rejected_proofs": [],
        "active_relations": [{"source": "synthetic:learning", "target": "synthetic:continuity",
            "type": "DIRECT", "strength": "MEDIUM", "direction": "->",
            "evidence": "S21-SYNTHETIC-PROOF", "governance": "KX108_ONLY"}],
    })
    native_checkpoint = native_f10.build_fractal_checkpoint(native_session)
    assert native_f10.validate_checkpoint(native_checkpoint)["schema"]
    associated = native_f10.associate_checkpoint(native_session, native_checkpoint["checkpoint_id"])
    assert associated["status"]
    checkpoint = native_checkpoint
    common = {"purpose_ref": "purpose:continuity", "memory_domain": "INDIVIDUAL"}
    source = {**common, "context_ref": "context:role-a", "jurisdiction_ref": "jurisdiction:person-a"}
    destination = {**common, "context_ref": "context:role-b", "jurisdiction_ref": "jurisdiction:person-a"}
    provenance = [{"source_ref": "source:f10-s19", "sha256": "a" * 64}]
    memory_record = {
        "schema": "P1_MEMORY_CONTEXT_BINDING_V1",
        "checkpoint_id": checkpoint["checkpoint_id"],
        **source,
        "identity_data_ref": "identity-ref:synthetic",
        "cognitive_data": {"summary_ref": "synthetic:cognitive"},
        "learning_contribution": {"candidate_ref": "synthetic:learning"},
        "provenance": provenance,
    }
    candidate = continuity.prepare_personal_continuity_candidate(
        checkpoint=checkpoint, source_context=source, destination_context=destination,
        memory_record=memory_record)
    assert candidate["status"] == "CONTINUITY_ASSOCIATION_CANDIDATE"
    assert candidate["memory_binding_validated_by_s20"] is True
    denied = continuity.assess_personal_continuity(
        candidate, current_rights_status="CANDIDATE_CHAIN_RESOLVED_NOT_ACTIVE",
        context_binding_status="CURRENT_CONTEXT_VERIFIED", memory_record=memory_record)
    assert denied["reason"] == "MEMORY_CONTEXT_OR_JURISDICTION_MISMATCH"
    assert denied["payload_released"] is False
    assert denied["provenance_preserved"] == provenance
    destination_org = {**common, "context_ref": "context:org", "jurisdiction_ref": "jurisdiction:org"}
    cross = continuity.prepare_personal_continuity_candidate(
        checkpoint=checkpoint, source_context=source, destination_context=destination_org,
        memory_record=memory_record)
    denied_cross = continuity.assess_personal_continuity(
        cross, current_rights_status="ACTIVE_VERIFIED", context_binding_status="CURRENT_CONTEXT_VERIFIED",
        memory_record=memory_record)
    assert denied_cross["reason"] == "CROSS_JURISDICTION_TRANSFER_POLICY_NOT_ESTABLISHED"
    assert denied_cross["data_transferred"] is False


def test_s22_f10_temp_persist_restart_and_current_hat_memory_gate(tmp_path, monkeypatch):
    import hashlib
    import json
    import subprocess
    import sys
    from types import SimpleNamespace

    continuity = _load("p1_s21_personal_continuity_candidate")
    demo_env = HERE.parents[2] / "10_S19_F10_CLOSURE_COMPLEMENT" / "DEMO_ENV"
    sys.path.insert(0, str(demo_env))
    from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_memory import (
        persistent_fractal_memory as native_f10,
    )

    store = tmp_path / "s22-isolated-f10-store"
    monkeypatch.setattr(native_f10, "_store", lambda: store)
    proof = "S22-SYNTHETIC-CONTINUITY-PROOF"
    origin = SimpleNamespace(session_id="S22-SYNTHETIC-ORIGIN", cognitive_ledger={
        "active_proofs": [proof], "rejected_proofs": [],
        "active_relations": [{"source": "synthetic:role-a", "target": "synthetic:role-b",
            "type": "DIRECT", "strength": "MEDIUM", "direction": "->",
            "evidence": proof, "governance": "KX108_ONLY"}],
    })
    built = native_f10.build_fractal_checkpoint(origin)
    assert built["status"] == "CHECKPOINT_CANDIDATE"
    native_f10.validate_checkpoint(built)
    persisted = native_f10.persist_fractal_checkpoint(built, explicit_local_save=True)
    assert persisted["status"] == "CHECKPOINT_PERSISTED"
    assert persisted["knowledge_admission"] is False
    association = native_f10.associate_checkpoint(origin, built["checkpoint_id"])
    assert association["knowledge_admission"] is False
    assert association["session_ledger_mutated"] is False

    child = r'''
import json,sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_memory import persistent_fractal_memory as native
native._store=lambda:Path(sys.argv[2])
restored=native.reload_fractal_checkpoint(sys.argv[3])
if restored.get("status")!="CHECKPOINT_RELOADED": raise SystemExit("RELOAD_HOLD:"+str(restored))
body=native.validate_checkpoint({"checkpoint_id":restored["checkpoint_id"],"body":restored["body"]})
print(json.dumps({"status":restored["status"],"checkpoint_id":restored["checkpoint_id"],"schema":body["schema"],"knowledge_admission":body["knowledge_admission"],"execution_authorized":body["execution_authorized"]}))
'''
    process = subprocess.run([sys.executable, "-c", child, str(demo_env), str(store),
                              built["checkpoint_id"]], cwd=str(demo_env),
                             capture_output=True, text=True, check=True)
    restored = json.loads(process.stdout.strip())
    assert restored["status"] == "CHECKPOINT_RELOADED"
    assert restored["checkpoint_id"] == built["checkpoint_id"]
    assert restored["knowledge_admission"] is False
    assert restored["execution_authorized"] is False

    checkpoint = {"checkpoint_id": restored["checkpoint_id"]}
    source = {"context_ref": "context:personal-role-a", "purpose_ref": "purpose:personal-continuity",
              "jurisdiction_ref": "jurisdiction:person-synthetic", "memory_domain": "INDIVIDUAL"}
    destination = {"context_ref": "context:personal-role-b", "purpose_ref": source["purpose_ref"],
                   "jurisdiction_ref": source["jurisdiction_ref"], "memory_domain": "INDIVIDUAL",
                   "identity_data_ref": "identity-ref:synthetic", "function_ref": "function:role-b",
                   "operation_ref": "read_memory"}
    checkpoint_body_sha256 = hashlib.sha256(json.dumps(
        built["body"], sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        allow_nan=False).encode("utf-8")).hexdigest()
    provenance = [{"source_ref": "source:f10-s22:" + built["checkpoint_id"],
                   "sha256": checkpoint_body_sha256}]
    memory_record = {"schema": "P1_MEMORY_CONTEXT_BINDING_V1", "checkpoint_id": checkpoint["checkpoint_id"],
        **source, "identity_data_ref": destination["identity_data_ref"],
        "cognitive_data": {"summary_ref": "cognitive:synthetic"},
        "learning_contribution": {"candidate_ref": "learning:synthetic"}, "provenance": provenance}
    candidate = continuity.prepare_personal_continuity_candidate(
        checkpoint=checkpoint, source_context=source, destination_context=destination,
        memory_record=memory_record)
    assert candidate["memory_binding_validated_by_s20"] is True

    # Give the combined F10/Article 65 path a real native C655 lab source.
    # Its staged synthetic mandate is intentionally unregistered and cannot
    # grant rights; the test must nevertheless exercise current-rights lookup.
    repo_root = HERE.parents[3]
    runtime_root = repo_root / "assembly" / "g1_g2_runtime_v1"
    if str(runtime_root) not in sys.path:
        sys.path.insert(0, str(runtime_root))
    integration_path = runtime_root / "tests" / "integration" / "test_p1_s11_native_mandate_lifecycle.py"
    integration_spec = importlib.util.spec_from_file_location("s22_combined_native_c655_fixture", integration_path)
    integration = importlib.util.module_from_spec(integration_spec)
    assert integration_spec and integration_spec.loader
    integration_spec.loader.exec_module(integration)
    extension = integration.extension
    monkeypatch.setattr(extension, "G4Q_LAB_ROOT", tmp_path)
    from scripts.obsidia_p1_genesis_g4q_v1 import C675_ROOT
    from scripts.obsidia_founder_genesis_candidate_v1 import prepare_authority_mandate
    c655 = extension._native_module("s22_combined_c655_fixture", C675_ROOT / "src" / "g4q_lab_registry.py")
    c655_db = tmp_path / "s22-combined-c655-native-lab.sqlite"
    registry, admin_key = integration._native_c655(c655_db, c655)
    synthetic_mandate = prepare_authority_mandate(
        mandate_id="M-S22-F10-ARTICLE65-SYNTHETIC",
        holder_id=destination["identity_data_ref"], function=destination["function_ref"],
        jurisdiction=destination["jurisdiction_ref"], rights=[destination["operation_ref"]],
        duties=["record_events"], limits=["no_execution_authority"],
        origin_authority_ref="authority:s22-synthetic-lab",
        source_declaration_sha256="b" * 64,
        provenance_refs=["evidence:s22-synthetic-lab"],
        delegable_rights=[destination["operation_ref"]],
        delegation_conditions=["same-jurisdiction-only"],
        valid_from_utc="2026-01-01T00:00:00Z", expires_utc="2030-01-01T00:00:00Z")
    staged = integration._stage_native_candidate(c655_db, registry, admin_key, synthetic_mandate)
    assert staged["registered"] is False

    rights_request = {"c655_db_path": str(c655_db), "mandate_records": [], "c675_request": None,
        "c675_anchor_verification": None, "g4q_evidence": None,
        "genesis_transition": None, "origin_authority": None,
        "identity": destination["identity_data_ref"], "function": destination["function_ref"],
        "jurisdiction": destination["jurisdiction_ref"], "operation": destination["operation_ref"]}
    gate = continuity.evaluate_personal_continuity_with_current_hat(
        candidate=candidate, memory_record=memory_record, current_context=destination,
        current_rights_request=rights_request)
    assert gate["status"] == "HOLD"
    assert gate["destination_hat_context_bound"] is True
    assert gate["reason"] == "CURRENT_C875_RIGHTS_NOT_RESOLVED"
    assert gate["c655_registry_read"]["status"] == "C655_NATIVE_RECORDS_READ_UNANCHORED"
    assert "C655_MANDATE_RECORDS_MISSING" not in gate["current_rights_blockers"]
    assert "C655_SOVEREIGN_REGISTRATION_RECEIPT_REQUIRED" in gate["current_rights_blockers"]
    assert gate["rights_rechecked_at_restore"] is True
    assert gate["payload_released"] is False
    assert gate["data_transferred"] is False
    assert gate["knowledge_admitted"] is False
    assert gate["provenance_preserved"] == provenance


def test_s22_article60_refuses_every_cross_domain_restore():
    gate_path = HERE.parents[2] / "11_S20_MEMORY_CONSTITUTIONAL_CLOSURE" / "CANDIDATE" / "p1_memory_constitutional_gate_v1.py"
    spec = importlib.util.spec_from_file_location("s20_gate_s22_article60", gate_path)
    gate = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(gate)
    record = {
        "schema": "P1_MEMORY_CONTEXT_BINDING_V1", "checkpoint_id": "checkpoint:synthetic",
        "context_ref": "context:individual", "purpose_ref": "purpose:continuity",
        "jurisdiction_ref": "jurisdiction:individual", "memory_domain": "INDIVIDUAL",
        "identity_data_ref": "identity-ref:synthetic",
        "cognitive_data": {"summary_ref": "cognitive:synthetic"},
        "learning_contribution": {"candidate_ref": "learning:synthetic"},
        "provenance": [{"source_ref": "source:synthetic", "sha256": "c" * 64}],
    }
    for domain, jurisdiction in (("PROFESSIONAL", "jurisdiction:professional"),
                                 ("ORGANIZATIONAL", "jurisdiction:organization"),
                                 ("COLLECTIVE", "jurisdiction:collective")):
        result = gate.evaluate_memory_operation(
            record=record, operation="CONSULT", requested_context={
                "context_ref": "context:" + domain.lower(), "purpose_ref": record["purpose_ref"],
                "jurisdiction_ref": jurisdiction, "memory_domain": domain,
            })
        assert result["status"] == "HOLD"
        assert result["payload_released"] is False
        assert result["data_transferred"] is False
        assert result["provenance_preserved"] == record["provenance"]
