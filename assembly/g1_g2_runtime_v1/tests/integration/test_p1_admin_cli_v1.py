import base64
import hashlib
import json
from pathlib import Path

import pytest

from scripts import obsidia_batch_execution as execution
from scripts import obsidia_pre_execution_context as pre_context
from scripts.obsidia_p1_admin_cli_v1 import (
    PHYSICAL_WITNESS_CLAIM,
    authority_mutation_gate,
    build_review,
    founder_review,
    genesis_review,
    lab_registry_initialize,
    main,
    prepare_authority_request,
    prepare_create_absence_candidate,
    prepare_sigma_request,
    sigma_review,
    status_snapshot,
    trust_review,
    validate_authority_request,
    validate_sigma_approval,
    verifier_review,
    writer_plan,
    _decision_status,
)
from sigma.contracts import RULE_CONTRACT_REGISTRY


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def test_status_preserves_corrected_physical_witness_as_non_sovereign_claim():
    before = set(RULE_CONTRACT_REGISTRY)
    result = status_snapshot()
    assert result["physical_witness"] == PHYSICAL_WITNESS_CLAIM
    assert result["physical_witness"]["physical_lab_witness"] == "PASS"
    assert result["physical_witness"]["sovereign_authority"] is False
    assert result["governance"]["sovereign_allow"] is False
    assert result["governance"]["sigma_registry_mutated"] is False
    assert set(RULE_CONTRACT_REGISTRY) == before


def test_founder_review_does_not_promote_historical_possession_to_identity():
    result = founder_review()
    assert result["historical_possession_signature_present"] is True
    assert result["founder_approved"] is False
    assert result["human_identity_authenticated"] is False
    assert result["trust_anchor_registered_historical_claim"] is False
    assert result["trust_anchor_current_state"] == "NOT_REVALIDATED"
    assert result["status"] == "HOLD"


def test_trust_request_preparation_is_unsigned_and_mutations_fail_closed(tmp_path):
    source = tmp_path / "request.json"
    source.write_text(json.dumps({"schema": "fixture", "scope": "lab"}), encoding="utf-8")
    result = prepare_authority_request(kind="G4Q_ENROLLMENT", request_path=source,
                                       output_path=tmp_path / "candidate.json")
    assert result["authority_created"] is False
    checked = validate_authority_request(result["request_path"])
    assert checked["status"] == "STRUCTURE_VALID_UNTRUSTED"
    assert checked["signature_authenticity"] == "NOT_VERIFIED_NO_POLICY_TRUST_ROOT"
    assert authority_mutation_gate("G4Q_ENROLL")["registry_mutated"] is False
    review = trust_review()
    assert review["policy_changed"] is False
    assert review["sovereign_anchor_auto_registered"] is False


def test_genesis_contract_does_not_invent_first_issuer_or_founder_link():
    result = genesis_review()
    assert result["recognized_issuer_count_in_candidate_contract"] == 0
    assert result["genesis_cycle"]["assessment"] == "GENESIS_NOT_COMPLETE_IN_HISTORICAL_CONTRACTS"
    assert result["founder_existing_key"]["certificate_matches_contract"] is True
    assert result["founder_existing_key"]["spki_sha256_recomputed"] == "574af12da7e5f5c4e2fd68f4ba0554ce9c5be456053226cc5f00a02c115f7312"
    assert result["identity_attestation_expected"]["issuer_already_named_by_policy"] is False
    assert result["identity_attestation_expected"]["la_poste_attestation_assumed"] is False
    assert result["sovereign_authority"] is False


def test_c655_c675_registrar_initializes_an_empty_isolated_lab_registry(tmp_path, monkeypatch):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from scripts import obsidia_p1_admin_cli_v1 as admin

    lab_root = tmp_path / "g4q_lab"
    monkeypatch.setattr(admin, "G4Q_LAB_ROOT", lab_root)
    keys = {}
    for label in ("issuer", "admin", "receipt", "anchor"):
        key = Ed25519PrivateKey.generate()
        is_private = label in {"receipt", "anchor"}
        encoded = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                    serialization.NoEncryption()) if is_private else key.public_key().public_bytes(
                                        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
        path = tmp_path / f"{label}.pem"
        path.write_bytes(encoded)
        keys[label] = path
    config = {
        "schema": "OBSIDIA_G4Q_LAB_REGISTRAR_CONFIG_V1", "lab_only": True,
        "identity_issuer_id": "fixture-lab-issuer", "identity_issuer_public_key_path": str(keys["issuer"]),
        "admin_id": "fixture-lab-admin", "admin_public_key_path": str(keys["admin"]),
        "receipt_private_key_path": str(keys["receipt"]), "c675_anchor_signer_id": "fixture-anchor",
        "c675_anchor_private_key_path": str(keys["anchor"]), "registry_id": "fixture-registry",
    }
    config_path = tmp_path / "lab-config.json"
    config_path.write_text(json.dumps(config), encoding="utf-8")
    result = lab_registry_initialize(config_path, lab_root / "candidate.sqlite")
    assert result["status"] == "EMPTY_LAB_REGISTRY_READY"
    assert result["no_anchor_enrolled"] is True
    assert result["policy_registry_changed"] is False
    assert result["sovereign_authority"] is False


def test_verifier_review_never_auto_qualifies_pc2(tmp_path):
    bundle = {
        "verifier_id": "PC2-CANDIDATE", "machine_id": "PC2-LAB-V2", "issuer_id": "candidate",
        "public_key_fingerprint_sha256": "a" * 64, "certificate_der_sha256": "a" * 64,
        "certificate_der_base64": "not-a-cert", "scope": "TOOLING_BUILD_RULE_MEASUREMENTS",
        "nonce": "n" * 24, "issued_at_utc": "2026-12-02T00:00:00Z",
        "expires_at_utc": "2026-12-03T00:00:00Z", "signature_base64": "signature",
        "signed_payload": {},
        "revocation_snapshot": {"present": True},
        "independence_evidence": {"physical": True, "cryptographic": True, "administrative": True},
    }
    path = tmp_path / "verifier.json"
    path.write_text(json.dumps(bundle), encoding="utf-8")
    result = verifier_review(path)
    assert result["status"] == "HOLD"
    assert result["cryptographic_signature_valid"] is False
    assert result["pc2_auto_qualified"] is False
    assert result["registration"]["status"] == "HOLD"


def test_sigma_review_exposes_nine_atomic_rules_without_registry_mutation(tmp_path):
    before = set(RULE_CONTRACT_REGISTRY)
    review = sigma_review()
    assert len(review["exact_promotion_diff"]["registry_additions"]) == 9
    assert review["exact_promotion_diff"]["active_registry_mutated"] is False
    assert "RULELESS_VOTE_CANNOT_AUTHORIZE" in review["exact_promotion_diff"]["preserve"]
    prepared = prepare_sigma_request(tmp_path / "sigma-request.json")
    approval = {"diff_sha256": prepared["diff_sha256"], "policy_owner_id": "reviewer",
                "nonce": "n", "issued_at_utc": "2026-12-02T00:00:00Z",
                "expires_at_utc": "2026-12-03T00:00:00Z", "signature": "present"}
    approval_path = tmp_path / "approval.json"
    approval_path.write_text(json.dumps(approval), encoding="utf-8")
    checked = validate_sigma_approval(approval_path)
    assert checked["status"] == "STRUCTURE_COMPLETE_UNTRUSTED"
    assert checked["signature_verified"] is False
    assert checked["registry_mutated"] is False
    assert set(RULE_CONTRACT_REGISTRY) == before


def test_writer_plans_never_create_os_resources():
    for action in ("account-plan", "deploy-plan", "ipc-plan", "acl-verify", "restore-plan"):
        result = writer_plan(action)
        assert result["mutation_performed"] is False
        assert result["governed_writer_invoked"] is False
    assert writer_plan("account-plan")["plan"]["available"] is False
    assert writer_plan("ipc-plan")["plan"]["available"] is False


def test_c132_cli_exports_candidate_checkpoint_and_prepares_unsigned_witness_request(tmp_path, monkeypatch):
    from cryptography.hazmat.primitives import serialization
    from scripts import obsidia_p1_admin_cli_v1 as admin
    from scripts.obsidia_sigma_rule_measurements_v1 import CandidateSQLiteNonceStore

    root = tmp_path / "g4q_lab"
    monkeypatch.setattr(admin, "G4Q_LAB_ROOT", root)
    ledger_root = root / "c132_candidate"
    db = ledger_root / "nonce_candidate.sqlite"
    store = CandidateSQLiteNonceStore(db, allowed_root=ledger_root)
    checkpoint = store.consume("n" * 32, "a" * 64, "b" * 64, "2026-12-09T18:00:00+00:00")
    checkpoint_file = tmp_path / "export" / "checkpoint.json"
    request_file = tmp_path / "export" / "witness-request.json"

    assert main(["c132", "checkpoint-export", "--db", str(db), "--output", str(checkpoint_file)]) == 0
    assert main(["c132", "witness-request", "--db", str(db), "--output", str(request_file)]) == 0

    assert json.loads(checkpoint_file.read_text(encoding="utf-8"))["checkpoint_sha256"] == checkpoint["checkpoint_sha256"]
    request = json.loads(request_file.read_text(encoding="utf-8"))
    assert request["status"] == "PREPARED_NOT_PUBLISHED"
    assert request["authorizing"] is False
    assert request["published"] is False
    with pytest.raises(FileExistsError):
        admin.export_c132_candidate_checkpoint(db_path=db, output_path=checkpoint_file)


def test_c132_external_witness_cli_checks_signature_but_never_recognizes_witness(tmp_path, monkeypatch):
    from datetime import datetime, timedelta, timezone
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from scripts import obsidia_p1_admin_cli_v1 as admin
    from scripts.obsidia_p1_admin_cli_v1 import _canonical
    from scripts.obsidia_sigma_rule_measurements_v1 import CandidateSQLiteNonceStore

    root = tmp_path / "g4q_lab"
    monkeypatch.setattr(admin, "G4Q_LAB_ROOT", root)
    ledger_root = root / "c132_candidate"
    db = ledger_root / "nonce_candidate.sqlite"
    store = CandidateSQLiteNonceStore(db, allowed_root=ledger_root)
    checkpoint = store.consume("m" * 32, "c" * 64, "d" * 64, "2026-12-09T18:00:00+00:00")
    checkpoint_file = tmp_path / "checkpoint.json"
    checkpoint_file.write_text(json.dumps(checkpoint), encoding="utf-8")

    now = datetime.now(timezone.utc)
    body = {
        "schema": "OBSIDIA_C132_MONOTONIC_WITNESS_RECEIPT_V1",
        "namespace": "P1_C132_NONCE_REPLAY",
        "monotonic_counter": checkpoint["sequence"],
        "checkpoint_sha256": checkpoint["checkpoint_sha256"],
        "chain_head_sha256": checkpoint["chain_head_sha256"],
        "merkle_root_sha256": checkpoint["merkle_root_sha256"],
        "witness_id": "lab-witness-unrecognized",
        "issued_utc": (now - timedelta(seconds=1)).isoformat(),
        "expires_utc": (now + timedelta(minutes=5)).isoformat(),
        "previous_receipt_sha256": None,
        "previous_checkpoint_sha256": None,
    }
    private = Ed25519PrivateKey.generate()
    receipt = {**body, "signature_base64": base64.b64encode(private.sign(_canonical(body))).decode("ascii")}
    receipt_file = tmp_path / "receipt.json"
    receipt_file.write_text(json.dumps(receipt), encoding="utf-8")
    public_key_file = tmp_path / "witness-public.pem"
    public_key_file.write_bytes(private.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
    review_file = tmp_path / "review.json"

    assert main(["c132", "witness-review", "--checkpoint", str(checkpoint_file),
                 "--receipt", str(receipt_file), "--witness-public-key", str(public_key_file),
                 "--output", str(review_file)]) == 0
    result = json.loads(review_file.read_text(encoding="utf-8"))
    assert result["cryptographic_signature_valid"] is True
    assert result["witness_recognized"] is False
    assert result["anti_rollback_proven"] is False
    assert result["authorizing"] is False


def test_x108_company_model_claims_bind_to_candidate_c655_mandate_without_authority():
    from periphery.company_model_v0 import company_model_snapshot_v0, company_node_v0
    from scripts.obsidia_constitutional_jurisdiction_v1 import (
        prepare_organization_authority_mandate, prepare_organization_jurisdiction,
    )

    organization_id = "org:company-model-lab"
    node = company_node_v0(
        organization_id=organization_id, record_id=organization_id,
        kind="ORGANIZATION", claim_state="DECLARED",
        valid_at="2026-12-09T00:00:00Z", provenance_refs=["record:hr-claim"],
    )
    snapshot = company_model_snapshot_v0(organization_id, [node], [])
    org_context = prepare_organization_jurisdiction(
        organization_ref=organization_id,
        organization_jurisdiction="jurisdiction:company-model-lab",
        functions=["function:review"], rights=["operation:review"],
        duties=["duty:record"], limits=["limit:no-act"],
    )
    result = prepare_organization_authority_mandate(
        organization_context=org_context, mandate_id="M-COMPANY-MODEL-LAB",
        holder_ref=organization_id, origin_authority_ref="authority:unrecognized-origin",
        declaration_sha256="e" * 64, provenance_refs=["charter:candidate"],
        company_model_snapshot=snapshot,
    )
    assert result["status"] == "ORGANIZATION_MANDATE_CANDIDATE_PREPARED"
    assert result["company_model_review"]["status"] == "CLAIM_GRAPH_INTEGRITY_VALID_UNAUTHENTICATED"
    assert result["company_model_review"]["organization_authority_verified"] is False
    assert result["company_claims_authenticated"] is False
    assert result["mandate"]["authorizing"] is False
    assert "company-model-snapshot:" + snapshot["snapshot_hash"] in result["mandate"]["provenance"]["evidence_refs"]

    tampered = {**snapshot, "allowed_to_act": True}
    refused = prepare_organization_authority_mandate(
        organization_context=org_context, mandate_id="M-COMPANY-MODEL-TAMPER",
        holder_ref=organization_id, origin_authority_ref="authority:unrecognized-origin",
        declaration_sha256="e" * 64, provenance_refs=["charter:candidate"],
        company_model_snapshot=tampered,
    )
    assert refused["status"] == "HOLD"
    assert refused["reason"] == "COMPANY_MODEL_CLAIM_SNAPSHOT_INVALID"


def test_company_role_mandate_is_bounded_by_company_graph_and_parent_c655_scope(tmp_path):
    from periphery.company_model_v0 import (
        company_model_snapshot_v0, company_node_v0, company_relation_v0,
    )
    from scripts.obsidia_founder_genesis_candidate_v1 import prepare_authority_mandate
    from scripts.obsidia_constitutional_jurisdiction_v1 import prepare_company_role_mandate_candidate

    org = "org:role-lab"
    role = "role:reviewer"
    org_node = company_node_v0(organization_id=org, record_id=org, kind="ORGANIZATION",
        claim_state="DECLARED", valid_at="2026-12-09T00:00:00Z", provenance_refs=["claim:org"])
    role_node = company_node_v0(organization_id=org, record_id=role, kind="TEAM_ROLE",
        claim_state="DECLARED", valid_at="2026-12-09T00:00:00Z", provenance_refs=["claim:role"])
    edge = company_relation_v0(organization_id=org, relation_id="relation:has-reviewer",
        from_record_id=org, to_record_id=role, relation_kind="HAS_ROLE", claim_state="DECLARED",
        valid_at="2026-12-09T00:00:00Z", provenance_refs=["claim:charter"])
    snapshot = company_model_snapshot_v0(org, [org_node, role_node], [edge])
    parent = prepare_authority_mandate(mandate_id="M-ORG-ROOT", holder_id=org,
        function="function:org-admin", jurisdiction="jurisdiction:org-lab",
        rights=["operation:review", "operation:record"], duties=["duty:review"],
        limits=["limit:no-execution"], origin_authority_ref="authority:root-candidate",
        source_declaration_sha256="a" * 64, provenance_refs=["charter:org"],
        delegable_rights=["operation:review"])

    args = dict(company_model_snapshot=snapshot, organization_ref=org, role_record_id=role,
        holder_ref="person:worker-1", assignment_ref="assignment:declared-1",
        mandate_id="M-ROLE-1", function="function:reviewer", jurisdiction="jurisdiction:org-lab",
        rights=["operation:review"], duties=["duty:review"], limits=["limit:no-execution"],
        parent_mandate=parent, declaration_sha256="b" * 64, evidence_refs=["evidence:employment-claim"])
    result = prepare_company_role_mandate_candidate(**args)
    assert result["status"] == "COMPANY_ROLE_MANDATE_CANDIDATE_PREPARED"
    assert result["mandate"]["registration"]["registered"] is False
    assert result["mandate"]["authorizing"] is False
    assert result["parent_c875_resolution_required_before_use"] is True
    assert "company-model-snapshot:" + snapshot["snapshot_hash"] in result["mandate"]["provenance"]["evidence_refs"]

    too_wide = prepare_company_role_mandate_candidate(**{**args, "rights": ["operation:record"]})
    assert too_wide["status"] == "HOLD"
    assert too_wide["reason"] == "COMPANY_ROLE_MANDATE_CONSTRUCTION_REFUSED"
    no_edge = company_model_snapshot_v0(org, [org_node, role_node], [])
    missing_role = prepare_company_role_mandate_candidate(**{**args, "company_model_snapshot": no_edge})
    assert missing_role["status"] == "HOLD"
    assert missing_role["reason"] == "COMPANY_ROLE_ORGANIZATION_EDGE_MISSING_OR_AMBIGUOUS"

    request_path = tmp_path / "role-mandate-request.json"
    output_path = tmp_path / "role-mandate-result.json"
    request_path.write_text(json.dumps({**args, "parent_mandate": parent}, default=lambda x: x.__dict__), encoding="utf-8")
    assert main(["constitution", "evaluate", "--operation", "organization-role-mandate",
                 "--request", str(request_path), "--output", str(output_path)]) == 0
    cli_result = json.loads(output_path.read_text(encoding="utf-8"))
    assert cli_result["status"] == "COMPANY_ROLE_MANDATE_CANDIDATE_PREPARED"
    assert cli_result["execution_authorized"] is False


def test_unified_cli_routes_expected_read_review_and_blocked_mutation_commands(capsys, tmp_path):
    for command in (
        ["status"], ["founder", "review"], ["trust", "review"],
        ["verifier", "prepare", "--verifier-id", "PC2-CAND", "--machine-id", "PC2", "--output", "unused.json"],
        ["sigma", "review"], ["writer", "account-plan"], ["pre", "status"], ["post", "status"],
    ):
        if command[0] == "verifier":
            # Candidate request output path points into the test's current directory only
            # in direct function tests; skip command execution for this mutating prepare.
            continue
        assert main(command) in (0, 2)
        capsys.readouterr()
    config = tmp_path / "lab-config.json"
    config.write_text(json.dumps({"schema": "OBSIDIA_G4Q_LAB_REGISTRAR_CONFIG_V1", "lab_only": True}), encoding="utf-8")
    assert main(["trust", "register", "--config", str(config), "--db", str(tmp_path / "outside.sqlite"),
                 "--request", "unused.json", "--certificate", "unused.der"]) == 2
    result = json.loads(capsys.readouterr().out)
    assert result["registry_mutated"] is False
    assert result["reason"] == "ValueError:LAB_REGISTRY_PATH_MUST_REMAIN_UNDER_LOCAL_G4Q_LAB_ROOT"


def test_article19_typed_indicator_is_available_through_native_cli_without_interpretation(capsys, tmp_path):
    request = {
        "indicator_ref": "indicator:lab-1",
        "indicator_type": "INFORMATIONAL_RELIABILITY_SCORE",
        "subject_ref": "subject:lab",
        "context_ref": "context:lab-review",
        "value_ref": "opaque-value:lab",
        "method_ref": "method:unqualified",
        "source_refs": ["source:synthetic-lab"],
    }
    request_path = tmp_path / "indicator-request.json"
    output_path = tmp_path / "indicator-candidate.json"
    request_path.write_text(json.dumps(request), encoding="utf-8")

    assert main(["constitution", "evaluate", "--operation", "typed-indicator",
                 "--request", str(request_path), "--output", str(output_path)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "CANDIDATE_INDICATOR_TYPED_NOT_VERIFIED"
    assert result["indicator_type"] == "INFORMATIONAL_RELIABILITY_SCORE"
    assert result["source_authenticated"] is False
    assert result["policy_recognized"] is False
    assert result["value_interpreted"] is False
    assert result["dimensions_aggregated"] is False
    assert result["confers_rights_or_authority"] is False
    assert result["execution_authorized"] is False


def test_article19_typed_indicator_rejects_non_constitutional_dimensions(capsys, tmp_path):
    request_path = tmp_path / "indicator-request.json"
    for metric in ("T_MEAN_THRESHOLD", "T_MEAN", "H_SCORE", "A_SCORE", "S"):
        output_path = tmp_path / f"indicator-hold-{metric}.json"
        request = {
            "indicator_ref": "indicator:lab-2", "indicator_type": metric,
            "subject_ref": "subject:lab", "context_ref": "context:lab-review",
            "value_ref": "opaque-value:lab", "method_ref": "method:historical",
            "source_refs": ["source:x108-historical"],
        }
        request_path.write_text(json.dumps(request), encoding="utf-8")
        assert main(["constitution", "evaluate", "--operation", "typed-indicator",
                     "--request", str(request_path), "--output", str(output_path)]) == 2
        result = json.loads(capsys.readouterr().out)
        assert result["status"] == "HOLD"
        assert result["reason"] == "INDICATOR_TYPE_NOT_IN_CONSTITUTION_V03"
        assert result["execution_authorized"] is False


def test_timestamped_document_cli_consumes_exact_bytes_but_keeps_unrecognized_issuer_on_hold(capsys, tmp_path):
    from scripts.obsidia_p1_authority_registry_extension_v1 import verify_rfc3161_timestamp_candidate

    subject = tmp_path / "subject.bin"
    token = tmp_path / "invalid.tsr"
    ca_bundle = tmp_path / "unrecognized-ca.pem"
    tsa_chain = tmp_path / "unrecognized-chain.pem"
    subject.write_bytes(b"exact timestamped subject\x00")
    token.write_bytes(b"not an RFC3161 token")
    ca_bundle.write_text("unrecognized trust material", encoding="ascii")
    tsa_chain.write_text("unrecognized signer chain", encoding="ascii")
    request = {
        "token_path": str(token), "subject_path": str(subject),
        "subject_sha256": _sha(subject.read_bytes()),
        "tsa_ca_bundle_path": str(ca_bundle), "tsa_chain_path": str(tsa_chain),
        "trust_policy_ref": "policy:timestamp-unconfigured",
        "c675_anchor_ref": "anchor:lab-only",
    }
    request_path = tmp_path / "timestamp-review.json"
    output_path = tmp_path / "timestamp-review-result.json"
    request_path.write_text(json.dumps(request), encoding="utf-8")

    mismatch = verify_rfc3161_timestamp_candidate(**{
        **request, "subject_sha256": "0" * 64,
    })
    assert mismatch["status"] == "HOLD"
    assert mismatch["reason"] == "RFC3161_SUBJECT_BYTES_DIGEST_MISMATCH"

    assert main(["constitution", "evaluate", "--operation", "timestamped-document",
                 "--request", str(request_path), "--output", str(output_path)]) == 2
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "HOLD"
    assert result["proof_admitted"] is False
    assert result["issuer_recognized"] is False
    assert result["policy_recognized"] is False
    assert result["current_freshness"] == "NOT_ESTABLISHED"
    assert result["anti_rollback"] == "NOT_PROVEN"
    assert result["c132_attestation"] is False
    assert result["c675_anchor_resolution"] == "REFERENCE_ONLY_NOT_VERIFIED"
    assert result["d9_evidence_state"] == "CANDIDATE_REFERENCE_ONLY_NOT_ADMITTED"
    assert result["execution_authorized"] is False


def test_timestamp_request_cli_prepares_unsigned_query_without_network_or_registry_mutation(capsys, tmp_path):
    subject = tmp_path / "c675-subject.bin"
    subject.write_bytes(b"candidate merkle seal bytes")
    request_path = tmp_path / "timestamp-query-request.json"
    output_path = tmp_path / "timestamp-query-candidate.json"
    request_path.write_text(json.dumps({
        "subject_path": str(subject),
        "subject_sha256": _sha(subject.read_bytes()),
        "trust_policy_ref": "policy:tsa-not-configured",
        "c675_anchor_ref": "c675:lab-candidate-request",
    }), encoding="utf-8")
    assert main(["constitution", "evaluate", "--operation", "timestamp-request-prepare",
        "--request", str(request_path), "--output", str(output_path)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "UNSIGNED_QUERY_PREPARED_NOT_SUBMITTED"
    assert result["tsa_contacted"] is False
    assert result["nonce_consumed"] is False
    assert result["proof_admitted"] is False
    assert result["execution_authorized"] is False
    assert output_path.is_file()


def test_current_pre_status_revalidates_the_persisted_hold_and_build_approval():
    root = Path.home() / "AppData" / "Local" / "Obsidia" / "p1_native_pre" / "2cc400452cc04eb1b183cef2f50e9f9f"
    pre = _decision_status("PRE_EXECUTION")
    record = next(item for item in pre["records"] if item.get("decision_record_id") == "kxpre-37ca3e8f8137f0d0ce3508f8f420c361")
    assert record["structural_valid"] is True
    assert record["authenticity_valid"] is True
    assert record["x108_gate"] == "HOLD"
    assert record["approval_binding"]["matches_decision"] is True
    build = build_review(root / "approval_request.json", root / "execution")
    assert build["status"] == "APPROVAL_REVALIDATED"
    assert build["approval"]["approval_id"] == "appr-build-ee7baeafe487407c9e86a667e8eb4198"
    assert build["approval"]["cryptographic_human_signature_present"] is False


def test_create_absence_proof_is_bound_to_native_create_context_and_stays_candidate(tmp_path, monkeypatch):
    root = tmp_path / "execution-root"
    root.mkdir()
    target = "new_module.py"
    content = b"candidate source\n"
    content_path = tmp_path / "content.py"
    content_path.write_bytes(content)
    proposal = tmp_path / "proposal.json"
    proposal.write_text('{"proposal":"exact"}', encoding="utf-8")
    patch = tmp_path / "candidate.patch"
    patch.write_text("diff --git a/new_module.py b/new_module.py\nnew file mode 100644\n+++ b/new_module.py\n+candidate source\n", encoding="utf-8")
    eah = "e" * 64
    envelope = {"integrity_verified": True, "execution_authority_hash": eah,
                "pre_execution_context_id": "ctx-test"}
    child = {"child_execution_id": "child-test", "target_path": target,
             "target_pre_sha256": None, "operation_type": "CREATE_TARGET_FROM_SOURCE",
             "source_content_sha256": _sha(content), "approved_scope": [target]}
    monkeypatch.setattr(execution, "_load_execution", lambda *_: {**envelope, "children": [child]})
    monkeypatch.setattr(execution, "compute_execution_authority_hash", lambda _e: eah)
    context = {"execution_worktree_path": str(root), "context_record_hash": "c" * 64,
               "approved_scope": [target]}
    monkeypatch.setattr(pre_context, "load_pre_execution_context_record", lambda *_: context)
    monkeypatch.setattr(pre_context, "verify_pre_execution_context_record", lambda _ctx: (True, None))

    result = prepare_create_absence_candidate(
        root=root, target_path=target, proposed_content_path=content_path,
        candidate_patch_path=patch, proposal_file=proposal, proposal_id="proposal-test",
        proposal_sha256=_sha(proposal.read_bytes()), batch_execution_id="batch-test",
        child_execution_id="child-test", execution_dir=tmp_path, pre_context_dir=tmp_path,
        policy_id="candidate-create-v1", output_path=tmp_path / "absence.json",
    )
    assert result["status"] == "CANDIDATE_PREPARED_NOT_AUTHORIZED"
    assert result["target_pre_sha256"] is None
    assert result["candidate_absence_proof"]["absence_verified"] is True
    assert result["candidate_absence_proof"]["proposed_content_sha256"] == _sha(content)
    assert result["native_create_contract"]["authorized"] is False
    assert result["active_create_policy_mutated"] is False
    assert result["target_mutated"] is False
    assert not (root / target).exists()
