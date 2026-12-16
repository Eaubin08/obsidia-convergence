import json
import subprocess
from datetime import datetime, timezone
import pytest

from scripts import obsidia_constitutional_jurisdiction_v1 as jurisdiction
from scripts import obsidia_p1_vertical_convergence_v1 as vertical
from scripts import obsidia_sigma_rule_measurements_v1 as sigma
from scripts.obsidia_founder_genesis_candidate_v1 import prepare_authority_mandate


def _c875_lab_inputs(*, tmp_path, rights, operation,
                     authority_family="FUNCTIONAL", identity="actor:lab-reviewer",
                     jurisdiction="jurisdiction:lab-review"):
    mandate = prepare_authority_mandate(
        mandate_id="P1-CLOSURE-LAB-MANDATE", holder_id=identity,
        function="reviewer", jurisdiction=jurisdiction,
        rights=rights, duties=["preserve_report_history"], limits=["no_execution"],
        origin_authority_ref="authority:lab-origin", source_declaration_sha256="a" * 64,
        provenance_refs=["fixture:synthetic-lab"], delegable_rights=[],
        delegation_conditions=[], valid_from_utc="2026-01-01T00:00:00Z",
        expires_utc="2030-01-01T00:00:00Z", authority_family=authority_family,
        principal_kind="INDIVIDUAL")
    from scripts.obsidia_p1_authority_registry_extension_v1 import validate_candidate_mandate
    mandate_hash = validate_candidate_mandate(mandate)["mandate_sha256"]
    lifecycle_head = "b" * 64
    state_hash = "c" * 64
    record = {"status": "CANDIDATE_STORED_UNANCHORED", "mandate": mandate,
        "mandate_sha256": mandate_hash, "mandate_validation": {"valid": True},
        "lifecycle": {"lifecycle_chain_valid": True},
        "qualification_state": "UNQUALIFIED",
        "qualification_record": None,
        "qualification_record_sha256": None,
        "effective_qualification_rights": [],
        "qualification_operation_refs": [],
        "extension_state_sha256": state_hash, "extension_version": 0,
        "effective_status": "CANDIDATE", "effective_rights": list(rights),
        "lifecycle_event_count": 0, "lifecycle_head_sha256": lifecycle_head,
        "revocation_status": "NOT_REVOKED"}
    registry = {"registry_id": "C655-LAB", "registry_version": 1,
                "state_sha256": state_hash}
    c675_request = {"request_sha256": "d" * 64,
        "native_c675_base_snapshot": registry,
        "candidate_anchor_payload": {"authority_extension": {
            "state_sha256": state_hash,
            "mandate_sha256_by_id": {mandate["mandate_id"]: mandate_hash},
            "candidate_count": 1,
            "effective_status_by_mandate_id": {mandate["mandate_id"]: "CANDIDATE"},
            "effective_rights_by_mandate_id": {mandate["mandate_id"]: list(rights)},
            "qualification_state_by_mandate_id": {mandate["mandate_id"]: "UNQUALIFIED"},
            "qualification_record_sha256_by_mandate_id": {mandate["mandate_id"]: None},
            "effective_qualification_rights_by_mandate_id": {mandate["mandate_id"]: []},
            "qualification_operation_refs_by_mandate_id": {mandate["mandate_id"]: []},
            "lifecycle_event_count": 0, "lifecycle_head_sha256": lifecycle_head}}}
    now = datetime(2026, 12, 8, 12, tzinfo=timezone.utc)
    c875 = {"mandate_records": [record], "c675_request": c675_request,
        "c675_anchor_verification": {"cryptographic_signature_valid": True,
            "candidate_request_sha256": c675_request["request_sha256"],
            "native_chain_verified": True, "signer_policy_recognized": True,
            "fresh_at_review": True, "anchor_sha256": "e" * 64},
        "c655_registration_receipt_review": {"status": "VERIFIED_RECOGNIZED_NON_AUTHORIZING",
            "authorizing": False, "registry_id": "C655-LAB", "registry_version": 1,
            "state_sha256": state_hash, "mandate_sha256": mandate_hash,
            "receipt_sha256": "f" * 64},
        "g4q_evidence": {"issuer_policy_recognized": True, "identity_key_bound": True,
            "revocation_current": True, "laboratory_only": True},
        "genesis_transition": {"declaration_ref": {"constituent_signature_verification": {
            "cryptographic_signature_valid": True}, "laboratory_only": True}},
        "origin_authority": {"status": "RECOGNIZED_CONSTITUENT_AUTHORITY",
            "verified": True, "laboratory_only": True},
        "identity": identity, "function": "reviewer",
        "jurisdiction": jurisdiction, "operation": operation,
        "now": now}
    return c875


def _lab_native_mission(tmp_path):
    from scripts import obsidia_bounded_mission_v0 as mission
    repo = tmp_path / "lab-repo"
    repo.mkdir()
    subprocess.run(["git", "init", str(repo)], check=True, capture_output=True, text=True)
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=Lab", "-c",
        "user.email=lab@example.invalid", "commit", "--allow-empty", "-m", "lab"],
        check=True, capture_output=True, text=True)
    base = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], check=True,
        capture_output=True, text=True).stdout.strip()
    work_unit = mission._WU.create_isolated_work_unit(repo_root=repo, base_sha=base,
        branch_name="p1-closure-lab", worktree_path=tmp_path / "lab-worktree",
        work_unit_id="p1-closure-lab", main_worktree_path=repo)
    assert work_unit["status"] == mission._WU.WORK_UNIT_CREATED
    mission_root, hold_root = tmp_path / "mission-store", tmp_path / "hold-store"
    created = mission.create_bounded_mission(objective="isolated hold lab",
        repository_identity="temporary-lab", canonical_base_sha=base,
        branch_name="p1-closure-lab", worktree_path=tmp_path / "lab-worktree",
        main_worktree_path=repo,
        scope={"allowed_operation_shapes": ["APPLY_CANDIDATE_PATCH"],
            "allowed_target_paths": ["fixture.txt"], "max_actions": 1,
            "max_retries_per_action": 0},
        human_mandate_reference="fixture:non-sovereign-lab", mission_store_dir=mission_root,
        created_by="LAB_FIXTURE")
    assert created["status"] == mission.STATUS_MISSION_CREATED
    bound = mission.bind_work_unit(mission_id=created["mission_id"],
        work_unit=work_unit["work_unit"], mission_store_dir=mission_root)
    assert bound["status"] == mission.STATUS_WORKTREE_BOUND
    return created["mission_id"], mission_root, hold_root


def test_article33_power_is_scoped_to_c875_family_and_does_not_transfer_authority(tmp_path):
    c875 = _c875_lab_inputs(tmp_path=tmp_path, rights=["ADMIN_RESOURCES"],
        operation="ADMIN_RESOURCES", authority_family="ADMINISTRATIVE")
    resolved = vertical.resolve_c875_mandate_chain(**c875)
    valid = vertical.qualify_article33_power(c875_resolution=resolved,
        requested_power="RESOURCES_AND_ADMINISTRATION", operation="ADMIN_RESOURCES",
        jurisdiction="jurisdiction:lab-review")
    denied = vertical.qualify_article33_power(c875_resolution=resolved,
        requested_power="DECIDE_EXECUTION_ADMISSIBILITY", operation="ADMIN_RESOURCES",
        jurisdiction="jurisdiction:lab-review")
    assert valid["status"] == "CANDIDATE_POWER_SCOPE_QUALIFIED_NOT_ACTIVE"
    assert valid["execution_authorized"] is False
    assert denied["status"] == "BLOCK"
    assert denied["reason"] == "ARTICLE_33_POWER_FAMILY_MISMATCH"
    tampered = {**resolved, "resolved_limits": []}
    assert vertical.qualify_article33_power(c875_resolution=tampered,
        requested_power="RESOURCES_AND_ADMINISTRATION", operation="ADMIN_RESOURCES",
        jurisdiction="jurisdiction:lab-review")["reason"] == "ARTICLE_33_C875_CONSTRAINT_PROJECTION_INVALID"


def test_article51_c875_resolves_jurisdictions_separately_and_never_unions_rights(tmp_path):
    source = _c875_lab_inputs(tmp_path=tmp_path, rights=["READ_SOURCE"],
        operation="READ_SOURCE", jurisdiction="jurisdiction:lab-source")
    destination = _c875_lab_inputs(tmp_path=tmp_path, rights=["RECEIVE_DESTINATION"],
        operation="RECEIVE_DESTINATION", jurisdiction="jurisdiction:lab-destination")
    result = vertical.resolve_c875_reciprocal_jurisdictions(
        source_request=source, destination_request=destination)
    assert result["status"] == "CANDIDATE_JURISDICTIONS_RESOLVED_SEPARATELY_NOT_ACTIVE"
    assert result["scope_projection"]["source"]["rights"] == ["READ_SOURCE"]
    assert result["scope_projection"]["destination"]["rights"] == ["RECEIVE_DESTINATION"]
    assert result["rights_union_performed"] is False
    assert result["authority_transferred"] is False
    assert result["precedence_assigned"] is False
    assert result["conflict_status"] == "REQUIRES_APPLICABLE_CONTEXTUAL_POLICY"

    from obsidia_governance_cli_v1 import dispatch_command
    cli = dispatch_command("c875-jurisdiction-pair", payload={
        "source_request": source, "destination_request": destination})
    assert cli["status"] == result["status"]
    assert cli["execution_authorized"] is False
    assert cli["readonly"] is True

    same_scope = vertical.resolve_c875_reciprocal_jurisdictions(
        source_request=source,
        destination_request=_c875_lab_inputs(tmp_path=tmp_path, rights=["RECEIVE_DESTINATION"],
            operation="RECEIVE_DESTINATION", jurisdiction="jurisdiction:lab-source"))
    assert same_scope["status"] == "HOLD"
    assert "C875_RECIPROCAL_JURISDICTIONS_NOT_DISTINCT" in same_scope["blockers"]

    unresolved = vertical.resolve_c875_reciprocal_jurisdictions(
        source_request={**source, "mandate_records": []}, destination_request=destination)
    assert unresolved["status"] == "HOLD"
    assert unresolved["resolved_endpoint_count"] == 1
    assert unresolved["rights_union_performed"] is False


def test_article55_ter_c875_to_native_hold_runs_only_in_lab(tmp_path):
    operation = "INSUFFICIENT_EVIDENCE"
    c875 = _c875_lab_inputs(tmp_path=tmp_path, rights=[operation], operation=operation)
    report = jurisdiction.receive_external_report(report_id="report:hold-lab",
        source_ref="party:external", source_kind="AFFECTED_THIRD_PARTY",
        jurisdiction_ref="jurisdiction:lab-review", content={"claim": "synthetic contradiction"},
        evidence_refs=["fixture:report-hash"], provenance={"origin": "synthetic-lab"})
    signal = jurisdiction.external_report_to_passive_signal(report)
    assert signal["status"] == "PASSIVE_REVIEW_REQUIRED"
    mission_id, mission_root, hold_root = _lab_native_mission(tmp_path)
    trigger = {"schema": "OBSIDIA_ARTICLE_55_SEXIES_TRIGGER_REVIEW_LAB_V1",
        "status": "LAB_TRIGGER_VERIFIED", "laboratory_only": True,
        "finding": "CONTRADICTION", "evidence_ref": "fixture:lab-trigger"}
    candidate = jurisdiction.prepare_scoped_active_hold_candidate(signal=signal,
        c875_inputs=c875, mission_id=mission_id, reason="lab contradiction",
        question_for_human="review fixture", native_hold_type=operation,
        evidence_refs=["fixture:lab-trigger"], trigger_review=trigger)
    opened = jurisdiction.open_scoped_active_hold_in_lab(candidate=candidate,
        c875_inputs=c875, mission_store_dir=mission_root,
        hold_store_dir=hold_root, laboratory=True)
    assert opened["status"] == "LAB_JURISDICTIONAL_HOLD_OPENED_NON_SOVEREIGN"
    assert opened["native_hold_opened"] is True
    assert opened["production_store_mutated"] is False
    assert opened["native_hold_receipt"]["current_state"] == "HELD"
    assert jurisdiction.open_scoped_active_hold_in_lab(candidate=candidate,
        c875_inputs=c875, mission_store_dir=mission_root,
        hold_store_dir=hold_root, laboratory=False)["native_hold_opened"] is False


def test_article55_quinquies_preserves_report_and_hash_linked_review_history(tmp_path):
    report = jurisdiction.receive_external_report(report_id="report:lab-1",
        source_ref="party:external", source_kind="AFFECTED_THIRD_PARTY",
        jurisdiction_ref="jurisdiction:lab-review", content={"claim": "synthetic issue"},
        evidence_refs=["fixture:unverified"], provenance={"origin": "synthetic-test"})
    assert report["status"] == "PASSIVE_REVIEW_REQUIRED"
    assert report["instruction_authority"] is False
    signal = jurisdiction.external_report_to_passive_signal(report)
    assert signal["status"] == "PASSIVE_REVIEW_REQUIRED"
    c875 = vertical.resolve_c875_mandate_chain(**_c875_lab_inputs(
        tmp_path=tmp_path, rights=["REVIEW_EXTERNAL_REPORT"],
        operation="REVIEW_EXTERNAL_REPORT"))
    routed = jurisdiction.route_external_report_for_review(report=report,
        c875_resolution=c875)
    assert routed["status"] == "ROUTED_TO_COMPETENT_REVIEW_CANDIDATE"
    qualified = jurisdiction.qualify_external_report(report=routed,
        fact_review_ref="review:facts", evidence_review_ref="review:evidence",
        causal_review_ref="review:causal", relevance_review_ref="review:relevance",
        competent_authority_ref="P1-CLOSURE-LAB-MANDATE", routing=routed["routing"])
    result = jurisdiction.dispose_external_report(report=qualified,
        outcome="IMPROVEMENT_PROPOSED", decision_ref="decision:candidate", c875_resolution=c875)
    assert result["status"] == "DISPOSITION_RECORDED_CANDIDATE"
    assert result["event_chain"][-1]["parent_event_sha256"] == result["event_chain"][-2]["event_sha256"]
    assert result["system_mutated"] is False
    assert jurisdiction.verify_external_report_history(result) is True
    tampered = json.loads(json.dumps(result))
    tampered["content"]["claim"] = "tampered"
    assert jurisdiction.verify_external_report_history(tampered) is False


def test_article73_internal_sigma_signal_uses_native_c875_review_route(tmp_path):
    operation = jurisdiction.ARTICLE73_REVIEW_OPERATION
    c875 = _c875_lab_inputs(tmp_path=tmp_path, rights=[operation], operation=operation)
    routed = jurisdiction.route_incident_review_to_sigma(
        incident_ref="incident:lab-article73",
        subject_ref="subject:lab-article73",
        evidence_refs=["sha256:" + "a" * 64],
        article73_c875_inputs=c875,
    )
    report = routed["article73_report"]
    assert routed["status"] == "INCIDENT_REVIEW_ROUTED_ADVISORY_ONLY"
    assert report["status"] == "ARTICLE73_REPORT_ROUTED_CANDIDATE"
    assert jurisdiction.verify_article73_internal_report(report) is True
    assert report["report"]["instruction_authority"] is False
    assert report["report"]["execution_authorized"] is False
    assert report["active_hold_opened"] is False
    tampered = json.loads(json.dumps(report))
    tampered["report"]["observation"]["proof_status"] = "AUTHENTICATED"
    assert jurisdiction.verify_article73_internal_report(tampered) is False
    tampered_event = json.loads(json.dumps(report))
    tampered_event["event_chain"][1]["event"] = "DECISION_AUTHORIZED"
    assert jurisdiction.verify_article73_internal_report(tampered_event) is False


def test_article73_internal_sigma_signal_holds_without_c875_operation_right(tmp_path):
    operation = jurisdiction.ARTICLE73_REVIEW_OPERATION
    c875 = _c875_lab_inputs(tmp_path=tmp_path, rights=["OTHER_OPERATION"],
                            operation=operation)
    routed = jurisdiction.route_incident_review_to_sigma(
        incident_ref="incident:lab-article73-denied",
        subject_ref="subject:lab-article73",
        evidence_refs=["sha256:" + "b" * 64],
        article73_c875_inputs=c875,
    )
    assert routed["status"] == "HOLD_ARTICLE73_REPORT_ROUTE"
    assert routed["execution_authorized"] is False


def test_g4q_c132_policy_resolver_rejects_caller_supplied_root_shape():
    candidate = {"schema": "P1_C132_RECOGNIZED_TRUST_POLICY_V1",
        "status": "CONSTITUENTLY_RECOGNIZED", "sovereign_activation": False,
        "policy_authentication": {"root_certificate_der_base64": "not-a-root"}}
    result = sigma.resolve_native_c132_trust_policy(candidate)
    assert result["status"] == "HOLD"
    assert result["reason"] == "CONSTITUENT_POLICY_AUTHENTICATION_SCHEMA_UNSUPPORTED"
    assert result["policy_admitted"] is False
    native_missing = sigma.native_c132_attestation_verifier({},
        {"challenge": {}, "bundle": {}})
    assert native_missing["status"] == "HOLD_C132_PINNED_TRUST_POLICY_UNAVAILABLE"
    lab_on_production = sigma.native_c132_attestation_verifier({},
        {"challenge": {}, "bundle": {}, "trust_policy_candidate": {
            "schema": "P1_C132_SYNTHETIC_LAB_POLICY_V1", "lab_only": True}})
    assert lab_on_production["status"] == "HOLD_PRODUCTION_CONSUMER_REJECTS_LAB_POLICY"


def test_transfer_basis_consumer_binds_context_and_holds_without_verifier():
    binding = {"source": "mandate:a", "destination": "mandate:b", "purpose": "p1"}
    proof = {"ref": "proof:lab"}
    no_verifier = vertical.verify_authenticated_transfer_basis(proof=proof,
        expected_binding=binding)
    assert no_verifier["status"] == "HOLD"
    verifier = lambda _proof: {"status": "VERIFIED_LAB_ONLY", "laboratory_only": True,
        "binding": binding, "proof_ref": "proof:lab", "verifier_ref": "verifier:synthetic"}
    reviewed = vertical.verify_authenticated_transfer_basis(proof=proof,
        expected_binding=binding, verifier=verifier, laboratory=True)
    assert reviewed["status"] == "VERIFIED_LAB_ONLY_NON_AUTHORIZING"
    assert reviewed["basis_content_interpreted"] is False
    assert reviewed["data_transferred"] is False
    caller_claim = vertical.verify_authenticated_transfer_basis(proof=proof,
        expected_binding=binding,
        verifier=lambda _proof: {"status": "VERIFIED_AUTHENTICATED_BASIS",
            "binding": binding, "proof_ref": "proof:lab", "verifier_ref": "caller:unrecognized",
            "native_contract_verified": True})
    assert caller_claim["status"] == "HOLD"
    assert caller_claim["reason"] == "LEGITIMATE_BASIS_VERIFIER_NOT_RECOGNIZED"
    wrong_binding = vertical.verify_authenticated_transfer_basis(proof=proof,
        expected_binding={**binding, "purpose": "other"}, verifier=verifier, laboratory=True)
    assert wrong_binding["status"] == "HOLD"


def test_priority_articles_29_31_32_keep_origin_identity_and_authority_separate(tmp_path):
    from scripts.obsidia_founder_genesis_candidate_v1 import (
        prepare_constituent_declaration, prepare_authority_mandate, resolve_authority_mandate,
    )

    c875 = _c875_lab_inputs(tmp_path=tmp_path, rights=["review"], operation="review")
    resolved = vertical.resolve_c875_mandate_chain(**c875)
    assert resolved["status"] == "CANDIDATE_CHAIN_RESOLVED_NOT_ACTIVE"
    assert resolved["authority_granted"] is False
    assert resolved["execution_authorized"] is False
    wrong_scope = vertical.resolve_c875_mandate_chain(**{
        **c875, "jurisdiction": "jurisdiction:other", "operation": "review"})
    assert wrong_scope["authority_granted"] is False
    assert "REQUESTED_MANDATE_NOT_FOUND_IN_C655_CANDIDATES" in wrong_scope["blockers"]

    declaration = prepare_constituent_declaration(
        declared_identity_id="FOUNDER-LAB", constitution_ref="V0.3-LAB",
        g4p_public_key_id="lab-public-key", constituent_scope="INITIAL_INTERNAL_AUTHORITY_DECLARATION",
        contract_version="candidate", source_ref="fixture:lab")
    assert declaration["authorizing"] is False
    mandate = prepare_authority_mandate(
        mandate_id="M-ARTICLE-31-LAB", holder_id="FOUNDER-LAB", function="constituent",
        jurisdiction="jurisdiction:lab", rights=["review"], duties=["record"],
        limits=["no_execution"], origin_authority_ref="declaration:lab",
        source_declaration_sha256="a" * 64, provenance_refs=["fixture:lab"],
        valid_from_utc="2026-01-01T00:00:00Z", expires_utc="2030-01-01T00:00:00Z")
    assert mandate["authorizing"] is False
    unresolved = resolve_authority_mandate(
        mandate, identity="FOUNDER-LAB", function="constituent",
        jurisdiction="jurisdiction:lab", operation="forbidden_execution",
        proof_state={"civil_identity_verified": True, "key_possession_fresh": True,
            "identity_key_binding_verified": True, "revocation_current": True,
            "registry_chain_verified": True, "operation_approval_verified": True})
    assert unresolved["status"] == "HOLD"
    assert unresolved["execution_authorized"] is False

    identity_only = {**c875, "g4q_evidence": {"issuer_policy_recognized": True,
        "identity_key_bound": True, "revocation_current": True, "laboratory_only": True},
        "genesis_transition": None, "origin_authority": None}
    identity_does_not_constitute = vertical.resolve_c875_mandate_chain(**identity_only)
    assert identity_does_not_constitute["authority_granted"] is False
    assert identity_does_not_constitute["execution_authorized"] is False


def test_priority_article_55_septies_external_authority_stays_in_its_jurisdiction():
    organization = jurisdiction.prepare_organization_jurisdiction(
        organization_ref="org:customer-lab", organization_jurisdiction="jurisdiction:customer-lab",
        functions=["suspend_local_operation"], rights=["suspend_local_operation"],
        duties=["record_scope"], limits=["no_global_override"])
    local = jurisdiction.evaluate_organization_decision(
        mandate=organization, operation="suspend_local_operation",
        target_jurisdiction="jurisdiction:customer-lab", affected_individual_ref=None,
        evidence_refs=["fixture:local-evidence"])
    assert local["status"] == "ORGANIZATION_SCOPE_MATCH_CANDIDATE_NOT_AUTHORIZED"
    assert local["decision_remains_with_organization"] is True
    assert local["execution_authorized"] is False
    global_attempt = jurisdiction.evaluate_organization_decision(
        mandate=organization, operation="suspend_local_operation",
        target_jurisdiction="jurisdiction:obsidia-global", affected_individual_ref=None,
        evidence_refs=["fixture:local-evidence"])
    assert global_attempt["status"] == "HOLD"
    assert global_attempt["reason"] == "ORGANIZATION_DECISION_OUTSIDE_OWN_JURISDICTION"


def test_priority_articles_77_78_84_bound_delegation_and_keep_duties(tmp_path):
    from scripts.obsidia_founder_genesis_candidate_v1 import prepare_authority_mandate
    from scripts.obsidia_p1_authority_registry_extension_v1 import validate_candidate_mandate

    parent = prepare_authority_mandate(
        mandate_id="M-ART77-PARENT", holder_id="actor:parent", function="manager",
        jurisdiction="jurisdiction:lab", rights=["review", "publish"], duties=["record", "supervise"],
        limits=["no_execution"], origin_authority_ref="authority:origin",
        source_declaration_sha256="b" * 64, provenance_refs=["fixture:parent"],
        delegable_rights=["review"], delegation_conditions=["same jurisdiction"],
        valid_from_utc="2026-01-01T00:00:00Z", expires_utc="2030-01-01T00:00:00Z")
    child = prepare_authority_mandate(
        mandate_id="M-ART77-CHILD", holder_id="actor:child", function="reviewer",
        jurisdiction="jurisdiction:lab", rights=["review"], duties=["record", "supervise"],
        limits=["no_execution"], origin_authority_ref=parent["mandate_id"],
        source_declaration_sha256="c" * 64, provenance_refs=["fixture:child"],
        parent_mandate=parent, delegation_conditions=["same jurisdiction"],
        valid_from_utc="2026-01-01T00:00:00Z", expires_utc="2030-01-01T00:00:00Z")
    assert child["rights"] == ["review"]
    assert child["duties"] == parent["duties"]
    assert child["parent_mandate_ref"] == parent["mandate_id"]
    assert validate_candidate_mandate(child)["valid"] is True
    with pytest.raises(ValueError, match="MANDATE_RIGHTS_NOT_DELEGABLE_BY_PARENT"):
        prepare_authority_mandate(
            mandate_id="M-ART77-ESCALATION", holder_id="actor:child", function="reviewer",
            jurisdiction="jurisdiction:lab", rights=["publish"], duties=["record"],
            limits=["no_execution"], origin_authority_ref=parent["mandate_id"],
            source_declaration_sha256="d" * 64, provenance_refs=["fixture:escalation"],
            parent_mandate=parent, delegation_conditions=[],
            valid_from_utc="2026-01-01T00:00:00Z", expires_utc="2030-01-01T00:00:00Z")


def test_priority_articles_79_80_82_83_keep_causal_contributions_without_liability_inference():
    contributions = [
        {"actor_ref": "actor:founder", "causal_role": "authority_and_rules",
         "evidence_refs": ["fixture:authority"]},
        {"actor_ref": "actor:architect", "causal_role": "contract_design",
         "evidence_refs": ["fixture:contract"]},
        {"actor_ref": "actor:admin", "causal_role": "habilitation",
         "evidence_refs": ["fixture:mandate"]},
        {"actor_ref": "actor:brody", "causal_role": "proposal",
         "evidence_refs": ["fixture:proposal"]},
        {"actor_ref": "actor:obsidure", "causal_role": "transformation",
         "evidence_refs": ["fixture:patch"]},
        {"actor_ref": "actor:sigma", "causal_role": "qualification",
         "evidence_refs": ["fixture:measurement"]},
        {"actor_ref": "actor:kx108", "causal_role": "decision",
         "evidence_refs": ["fixture:decision"]},
        {"actor_ref": "actor:executor", "causal_role": "execution",
         "evidence_refs": ["fixture:execution"]},
    ]
    trace = jurisdiction.prepare_transaction_causal_trace(
        transaction_binding={"proposal_id": "proposal:lab", "proposal_sha256": "a" * 64,
            "candidate_patch_sha256": "b" * 64, "batch_execution_id": "batch:lab",
            "child_execution_id": "child:lab", "execution_authority_hash": "c" * 64},
        contributions=contributions, unknown_stages=["post_effects"])
    assert trace["status"] == "TRANSACTION_BOUND_CAUSAL_TRACE_CANDIDATE"
    causal = trace["causal_record"]
    assert {row["actor_ref"] for row in causal["contributions"]} == {
        row["actor_ref"] for row in contributions}
    assert causal["delegator_erasure"] is False and causal["delegate_erasure"] is False
    assert causal["equal_allocation_assumed"] is False
    assert causal["hierarchy_wide_liability_assumed"] is False
    assert trace["legal_liability_determined"] is False
    assert trace["execution_authorized"] is False
    incomplete = jurisdiction.prepare_transaction_causal_trace(
        transaction_binding={"proposal_id": "proposal:lab"}, contributions=contributions,
        unknown_stages=[])
    assert incomplete["status"] == "HOLD"
    assert incomplete["reason"] == "CAUSAL_TRACE_TRANSACTION_BINDING_INCOMPLETE"


def test_g4q_c132_resolver_checks_pinned_signature_policy_lifetime_and_verifier_identity(monkeypatch):
    import base64
    import hashlib
    from datetime import datetime, timezone
    from cryptography import x509
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ed25519, rsa, padding
    from cryptography.hazmat.primitives import hashes
    from cryptography.x509.oid import NameOID
    from scripts import obsidia_p1_genesis_g4q_v1 as genesis

    now = datetime(2026, 12, 8, 12, tzinfo=timezone.utc)
    root_key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    root_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "P1 isolated resolver test")])
    root_cert = (x509.CertificateBuilder().subject_name(root_name).issuer_name(root_name)
        .public_key(root_key.public_key()).serial_number(x509.random_serial_number())
        .not_valid_before(datetime(2026, 1, 1)).not_valid_after(datetime(2027, 1, 1))
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(x509.KeyUsage(digital_signature=True, content_commitment=False,
            key_encipherment=False, data_encipherment=False, key_agreement=False,
            key_cert_sign=False, crl_sign=False, encipher_only=False, decipher_only=False), critical=True)
        .sign(root_key, algorithm=hashes.SHA256()))
    root_der = root_cert.public_bytes(serialization.Encoding.DER)
    root_hash = hashlib.sha256(root_der).hexdigest()
    original_pin = genesis.PINNED_G4Q_CONSTITUENT_ROOT_SHA256
    assert original_pin == "3482ccfe2d182d89ce7266a25387d0511c6c8e22ff9623ef2c04ca1cfa65e7a2"
    monkeypatch.setattr(genesis, "PINNED_G4Q_CONSTITUENT_ROOT_SHA256", root_hash)

    def make_policy(*, key=root_key, cert_der=root_der, schema="P1_C132_RECOGNIZED_TRUST_POLICY_V1",
                    issued="2026-12-01T00:00:00Z",
                    expires="2026-12-20T00:00:00Z"):
        body = {"schema": schema,
            "status": "CONSTITUENTLY_RECOGNIZED", "sovereign_activation": False,
            "policy_version": "lab-policy-v1", "verifiers": [{"verifier_id": "verifier:recognized",
                "machine_id": "machine:lab", "issuer_id": "issuer:lab",
                "scope": "TOOLING_BUILD_RULE_MEASUREMENTS", "certificate_der_sha256": "e" * 64,
                "independence_evidence_sha256": {"physical": "1" * 64,
                    "cryptographic": "2" * 64, "administrative": "3" * 64}}],
            "issuers": [{"issuer_id": "issuer:lab",
                    "public_key_der_or_raw_base64": base64.b64encode(
                        key.public_key().public_bytes(serialization.Encoding.DER,
                            serialization.PublicFormat.SubjectPublicKeyInfo)).decode("ascii")}]}
        payload = genesis._constituent_policy_auth_payload(body,
            root_der_sha256=hashlib.sha256(cert_der).hexdigest(), issued_utc=issued,
            expires_utc=expires, signature_algorithm=genesis.CONSTITUENT_POLICY_RSA_ALGORITHM)
        signing_input = genesis.CONSTITUENT_POLICY_AUTH_DOMAIN + genesis._canonical(payload)
        body["policy_authentication"] = {
            "schema": genesis.CONSTITUENT_POLICY_AUTH_SCHEMA,
            "root_certificate_der_base64": base64.b64encode(cert_der).decode("ascii"),
            "root_certificate_der_sha256": hashlib.sha256(cert_der).hexdigest(),
            "issued_utc": issued, "expires_utc": expires,
            "signature_algorithm": genesis.CONSTITUENT_POLICY_RSA_ALGORITHM,
            "signed_policy_sha256": hashlib.sha256(genesis._canonical(body)).hexdigest(),
            "signed_authentication_payload_sha256": hashlib.sha256(genesis._canonical(payload)).hexdigest(),
            "signature_base64": base64.b64encode(key.sign(signing_input, padding.PKCS1v15(), hashes.SHA256())).decode("ascii")}
        return body

    valid = make_policy()
    resolved = sigma.resolve_native_c132_trust_policy(valid, now=now)
    assert resolved["status"] == "CRYPTOGRAPHICALLY_VERIFIED_POLICY_CANDIDATE", resolved
    assert resolved["cryptographic_signature_valid"] is True
    assert resolved["policy_admitted"] is False and resolved["authorizing"] is False
    assert resolved["sovereign_activation"] is False

    bootstrap_policy = make_policy(schema="OBSIDIA_G4Q_BOOTSTRAP_POLICY_V1")
    bootstrap_resolved = sigma.resolve_native_c132_trust_policy(bootstrap_policy, now=now)
    assert bootstrap_resolved["cryptographic_signature_valid"] is True
    assert bootstrap_resolved["policy_admitted"] is False and bootstrap_resolved["authorizing"] is False

    altered = json.loads(json.dumps(valid))
    altered["policy_version"] = "altered-after-signing"
    assert sigma.resolve_native_c132_trust_policy(altered, now=now)["reason"] == (
        "CONSTITUENT_POLICY_SIGNED_BINDING_MISMATCH")

    altered_dates = json.loads(json.dumps(valid))
    altered_dates["policy_authentication"]["expires_utc"] = "2026-12-21T00:00:00Z"
    assert sigma.resolve_native_c132_trust_policy(altered_dates, now=now)["reason"] == (
        "CONSTITUENT_POLICY_SIGNED_BINDING_MISMATCH")

    expired = make_policy(expires="2026-12-07T00:00:00Z")
    assert sigma.resolve_native_c132_trust_policy(expired, now=now)["reason"] == (
        "CONSTITUENT_POLICY_AUTHENTICATION_STALE")

    other_key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    other_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "unrecognized lab root")])
    other_cert = (x509.CertificateBuilder().subject_name(other_name).issuer_name(other_name)
        .public_key(other_key.public_key()).serial_number(x509.random_serial_number())
        .not_valid_before(datetime(2026, 1, 1)).not_valid_after(datetime(2027, 1, 1))
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(x509.KeyUsage(digital_signature=True, content_commitment=False,
            key_encipherment=False, data_encipherment=False, key_agreement=False,
            key_cert_sign=False, crl_sign=False, encipher_only=False, decipher_only=False), critical=True)
        .sign(other_key, algorithm=hashes.SHA256())).public_bytes(serialization.Encoding.DER)
    unrecognized_root = make_policy(key=other_key, cert_der=other_cert)
    assert sigma.resolve_native_c132_trust_policy(unrecognized_root, now=now)["reason"] == (
        "CONSTITUENT_POLICY_ROOT_FINGERPRINT_MISMATCH")

    synthetic = {"schema": "P1_C132_SYNTHETIC_LAB_POLICY_V1", "lab_only": True}
    synthetic_resolution = sigma.resolve_native_c132_trust_policy(synthetic, now=now)
    assert synthetic_resolution["status"] == "VERIFIED_LAB_POLICY"
    production_rejects_lab = sigma.native_c132_attestation_verifier({}, {
        "challenge": {}, "bundle": {}, "trust_policy_candidate": synthetic})
    assert production_rejects_lab["status"] == "HOLD_PRODUCTION_CONSUMER_REJECTS_LAB_POLICY"

    policy_ok, reason, _ = sigma._validate_c132_trust_policy(
        {"verifier_id": "verifier:unrecognized", "machine_id": "machine:lab"},
        trust_policy=resolved["resolved_policy"], now=now)
    assert policy_ok is False and reason == "C132_VERIFIER_NOT_REGISTERED_IN_POLICY"

    caller_claim = {"schema": "P1_C132_RECOGNIZED_TRUST_POLICY_V1",
        "status": "CONSTITUENTLY_RECOGNIZED", "sovereign_activation": False,
        "policy_authentication": "VERIFIED_BY_PINNED_CONSTITUENT_ROOT",
        "native_policy_verification": {"cryptographic_signature_valid": True,
            "root_recognized": True, "policy_sha256": "f" * 64}}
    caller_result = sigma.resolve_native_c132_trust_policy(caller_claim, now=now)
    assert caller_result["cryptographic_signature_valid"] is False
    assert caller_result["policy_admitted"] is False and caller_result["authorizing"] is False
    assert genesis.PINNED_G4Q_CONSTITUENT_ROOT_SHA256 == root_hash
    monkeypatch.undo()
    assert genesis.PINNED_G4Q_CONSTITUENT_ROOT_SHA256 == original_pin
def test_articles43_and49_route_evidence_review_to_native_c875_without_finding_or_benefit(tmp_path):
    from copy import deepcopy
    from scripts import obsidia_constitutional_jurisdiction_v1 as jurisdiction

    anti_corruption = jurisdiction.prepare_article43_anti_corruption_review_candidate(
        incident_ref="incident:synthetic", reporter_ref="reporter:synthetic",
        source_ref="source:synthetic", jurisdiction_ref="jurisdiction:lab-review",
        evidence_refs=["fixture:synthetic-evidence"], provenance_refs=["fixture:synthetic-provenance"])
    assert anti_corruption["status"] == "ANTI_CORRUPTION_EVIDENCE_AND_COMPETENT_REVIEW_REQUIRED"
    assert anti_corruption["evidence_authenticated"] is False
    assert anti_corruption["finding_established"] is False
    assert anti_corruption["sanction_selected"] is False
    corruption_operation = "REVIEW_ANTI_CORRUPTION_EVIDENCE"
    corruption_route = jurisdiction.route_constitutional_review_to_c875(
        review_candidate=anti_corruption,
        c875_inputs=_c875_lab_inputs(tmp_path=tmp_path / "corruption",
            rights=[corruption_operation], operation=corruption_operation))
    assert corruption_route["status"] == "REVIEW_ROUTED_CANDIDATE_NOT_DECIDED"
    assert corruption_route["operation_ref"] == corruption_operation
    assert corruption_route["request_authenticated"] is False
    assert corruption_route["evidence_authenticated"] is False
    assert corruption_route["finding_established"] is False
    assert corruption_route["sanction_selected"] is False

    dimensions = {name: [f"fixture:{name.lower()}"] for name in (
        "LOGICAL", "ETHICAL", "ARCHITECTURAL", "CAUSAL", "HUMAN", "LEGAL",
        "FUNCTIONAL", "SECURITY", "INSTITUTIONAL", "EPISTEMIC")}
    benefit_review = jurisdiction.prepare_article49_independent_benefit_review_candidate(
        proposal_ref="proposal:synthetic", proposer_ref="actor:proposer",
        reviewer_ref="actor:reviewer", jurisdiction_ref="jurisdiction:lab-review",
        dimension_evidence_refs=dimensions)
    benefit_operation = "REVIEW_BENEFIT_COMPARISON"
    benefit_route = jurisdiction.route_constitutional_review_to_c875(
        review_candidate=benefit_review,
        c875_inputs=_c875_lab_inputs(tmp_path=tmp_path / "benefit",
            rights=[benefit_operation], operation=benefit_operation))
    assert benefit_route["status"] == "REVIEW_ROUTED_CANDIDATE_NOT_DECIDED"
    assert benefit_route["benefit_established"] is False
    assert benefit_route["proposal_accepted"] is False
    assert benefit_route["evidence_authenticated"] is False

    tampered = deepcopy(benefit_review)
    tampered["reviewer_ref"] = "actor:proposer"
    refused = jurisdiction.route_constitutional_review_to_c875(
        review_candidate=tampered,
        c875_inputs=_c875_lab_inputs(tmp_path=tmp_path / "tampered",
            rights=[benefit_operation], operation=benefit_operation))
    assert refused["status"] == "HOLD"
    assert refused["reason"] == "C875_ARTICLE49_CANDIDATE_INVALID"


def test_articles22_and57_route_each_typed_request_without_granting_rights(tmp_path):
    charter_types = (
        "UNIVERSAL", "INDIVIDUAL", "PROFESSIONAL", "ORGANIZATIONAL",
        "RESEARCH", "SENSITIVE_RESEARCH", "ADMINISTRATION", "CONSTITUENT",
    )
    charter_operation = "REVIEW_CHARTER_ACCEPTANCE"
    for charter_type in charter_types:
        candidate = jurisdiction.prepare_charter_acceptance_candidate(
            charter_ref=f"charter:{charter_type.lower()}", charter_version="version:lab-v1",
            charter_sha256="a" * 64, actor_ref="actor:synthetic",
            acting_function_ref="function:synthetic", jurisdiction_ref="jurisdiction:lab-review",
            rights=["right:review"], duties=["duty:authenticity"], limits=["limit:scope"],
            consequence_refs=["consequence:review"], acceptance_evidence_ref=None)
        assert candidate["status"] == "ACCEPTANCE_EVIDENCE_PENDING"
        assert candidate["acceptance_authenticated"] is False
        assert candidate["access_granted"] is False
        route = jurisdiction.route_constitutional_review_to_c875(
            review_candidate=candidate,
            c875_inputs=_c875_lab_inputs(tmp_path=tmp_path / charter_type.lower(),
                rights=[charter_operation], operation=charter_operation))
        assert route["status"] == "REVIEW_ROUTED_CANDIDATE_NOT_DECIDED"
        assert route["recognized_authority"] is False
        assert route["execution_authorized"] is False

    right_kinds = (
        "LIBERTE_COGNITIVE", "LIBERTE_CONVICTION", "CONFIDENTIALITE", "CONSENTEMENT",
        "INFORMATION", "CONTESTATION", "SUSPENSION", "CONTRIBUTION", "RECTIFICATION",
        "OUBLI", "PORTABILITE", "RETRAIT",
    )
    rights_operation = "REVIEW_INDIVIDUAL_RIGHTS_REQUEST"
    for right in right_kinds:
        request = jurisdiction.prepare_individual_rights_request(
            actor_ref="actor:synthetic", acting_function_ref="function:synthetic",
            jurisdiction_ref="jurisdiction:lab-review", request_kind=right,
            target_refs=[f"target:{right.lower()}"], evidence_refs=[])
        assert request["status"] == "REQUEST_RECORDED_CANDIDATE"
        assert request["entitlement_determined"] is False
        assert request["request_executed"] is False
        route = jurisdiction.route_constitutional_review_to_c875(
            review_candidate=request,
            c875_inputs=_c875_lab_inputs(tmp_path=tmp_path / right.lower(),
                rights=[rights_operation], operation=rights_operation))
        assert route["status"] == "REVIEW_ROUTED_CANDIDATE_NOT_DECIDED"
        assert route["entitlement_determined"] is False
        assert route["execution_authorized"] is False
