import json

from scripts import obsidia_kx108_constitutional_input_contract_candidate_v1 as contract
from test_p1_priority_closure_contracts import _c875_lab_inputs


def _input():
    return {
        "schema": contract.STANDALONE_INPUT_SCHEMA,
        "evaluation_ref": "evaluation:d9-lab-001",
        "evaluated_at_utc": "2026-12-09T12:00:00Z",
        "transaction_ref": "transaction:d9-lab-001",
        "operation": {
            "transaction_ref": "transaction:d9-lab-001",
            "actor_ref": "actor:lab-reviewer",
            "function_ref": "function:reviewer",
            "jurisdiction_ref": "jurisdiction:lab-review",
            "operation_ref": "operation:REVIEW_REPORT",
            "scope_ref": "scope:lab-report-review",
        },
        "required_constraint_refs": ["constitution:article-33"],
        "required_evidence_refs": [],
        "native_inputs": {
            "g4q_policy": None, "g4q_evidence": None,
            "c655_database_path": None, "c655_receipts": [],
            "c675_request": None, "c675_receipt": None, "c675_public_key_path": None,
            "c132_trust_policy": None,
            "c132_measurement": None, "c132_challenge": None, "c132_bundle": None,
            "c132_replay_database_path": None,
        },
    }


def _lab_c875(tmp_path, *, rights=None, duties=None, limits=None,
              authority_family="FUNCTIONAL", principal_kind="INDIVIDUAL",
              identity="actor:lab-reviewer", function="function:reviewer",
              jurisdiction="jurisdiction:lab-review", operation="operation:REVIEW_REPORT",
              scope="scope:lab-report-review"):
    value = _c875_lab_inputs(tmp_path=tmp_path,
        rights=rights or [operation], operation=operation, authority_family=authority_family,
        identity=identity, jurisdiction=jurisdiction)
    value["genesis_transition"]["laboratory_only"] = True
    value["origin_authority"]["authority_ref"] = "authority:lab-origin"
    value["c655_registration_receipt_review"]["laboratory_only"] = True
    value["c675_anchor_verification"]["laboratory_only"] = True
    mandate_record = value["mandate_records"][0]
    mandate_record["mandate"]["function"] = function
    mandate_record["mandate"]["principal_kind"] = principal_kind
    value["function"] = function
    value["identity"] = identity
    value["jurisdiction"] = jurisdiction
    value["operation"] = operation
    if duties is not None:
        mandate_record["mandate"]["duties"] = list(duties)
    if limits is not None:
        mandate_record["mandate"]["limits"] = list(limits)
    from scripts.obsidia_p1_authority_registry_extension_v1 import validate_candidate_mandate
    mandate_record["mandate_sha256"] = validate_candidate_mandate(mandate_record["mandate"])["mandate_sha256"]
    value["c655_registration_receipt_review"]["mandate_sha256"] = mandate_record["mandate_sha256"]
    request_binding = value["c675_request"]["candidate_anchor_payload"]["authority_extension"]
    request_binding["mandate_sha256_by_id"]["P1-CLOSURE-LAB-MANDATE"] = mandate_record["mandate_sha256"]
    value["lab_operation_policy"] = {
        "laboratory_only": True,
        "operation_ref": operation,
        "jurisdiction_ref": jurisdiction,
        "scope_ref": scope,
        "required_constraint_refs": ["constitution:article-33"],
        "required_evidence_refs": [],
        "constraints": [{"constraint_ref":"constitution:article-33",
            "predicate":"OPERATION_IN_SCOPE","value":operation}],
        "required_duty_refs": [], "required_limit_refs": [], "prohibited_right_refs": [],
        "c132_required": False,
    }
    return value


def _bind_payload(payload, *, actor, function, jurisdiction, operation, scope):
    payload["operation"].update({"actor_ref": actor, "function_ref": function,
        "jurisdiction_ref": jurisdiction, "operation_ref": operation, "scope_ref": scope})
    return payload


def test_standalone_lab_evaluation_is_deterministic_and_non_authorizing(tmp_path):
    payload = _input()
    c875 = _lab_c875(tmp_path)
    one = contract.evaluate_laboratory_resolution(payload, c875_inputs=c875)
    two = contract.evaluate_laboratory_resolution(payload, c875_inputs=c875)
    assert one["status"] == "LAB_CONSTRAINTS_SATISFIED_NON_AUTHORIZING"
    assert one["evaluation_sha256"] == two["evaluation_sha256"]
    assert contract.verify_standalone_result(one)["status"] == "RESULT_INTEGRITY_VERIFIED_NON_AUTHORIZING"
    assert one["consumed_by_kx108"] is False
    assert one["execution_authorized"] is False
    assert one["act_emitted"] is False
    assert contract.build_sigma_tooling_build_binding(one)["status"] == "HOLD"
    assert contract.build_pre_admissibility_binding(one, operation=payload["operation"])["status"] == "HOLD"


def test_standalone_rejects_caller_assertions_and_operation_substitution(tmp_path):
    payload = _input()
    forged = dict(payload, recognized=True)
    assert contract.validate_standalone_input(forged)["reason"] == "STANDALONE_INPUT_FIELDS_INVALID"
    mismatched_transaction = json.loads(json.dumps(payload))
    mismatched_transaction["operation"]["transaction_ref"] = "transaction:other"
    assert contract.validate_standalone_input(mismatched_transaction)["reason"] == "STANDALONE_TRANSACTION_BINDING_MISMATCH"
    c875 = _lab_c875(tmp_path)
    c875["operation"] = "operation:OTHER"
    held = contract.evaluate_laboratory_resolution(payload, c875_inputs=c875)
    assert held["status"] == "HOLD_LOCALIZED"
    assert held["execution_authorized"] is False


def test_standalone_lab_preserves_expiration_revocation_and_scope_refusals(tmp_path):
    payload = _input()
    expired = _lab_c875(tmp_path)
    expired["mandate_records"][0]["effective_status"] = "EXPIRED"
    expired_result = contract.evaluate_laboratory_resolution(payload, c875_inputs=expired)
    assert expired_result["status"] == "LAB_MANDATE_EXPIRED"

    revoked = _lab_c875(tmp_path)
    revoked["mandate_records"][0]["effective_status"] = "REVOKED"
    revoked_result = contract.evaluate_laboratory_resolution(payload, c875_inputs=revoked)
    assert revoked_result["status"] == "LAB_MANDATE_REVOKED"

    restricted = _lab_c875(tmp_path)
    record = restricted["mandate_records"][0]
    record["mandate"]["rights"] = ["operation:OTHER"]
    record["effective_rights"] = ["operation:OTHER"]
    from scripts.obsidia_p1_authority_registry_extension_v1 import validate_candidate_mandate
    record["mandate_sha256"] = validate_candidate_mandate(record["mandate"])["mandate_sha256"]
    restricted["c655_registration_receipt_review"]["mandate_sha256"] = record["mandate_sha256"]
    extension = restricted["c675_request"]["candidate_anchor_payload"]["authority_extension"]
    extension["mandate_sha256_by_id"]["P1-CLOSURE-LAB-MANDATE"] = record["mandate_sha256"]
    extension["effective_rights_by_mandate_id"]["P1-CLOSURE-LAB-MANDATE"] = ["operation:OTHER"]
    denied = contract.evaluate_laboratory_resolution(payload, c875_inputs=restricted)
    assert denied["status"] == "LAB_RESTRICTION_APPLIES"
    assert denied["execution_authorized"] is False


def test_result_tampering_and_local_journal_divergence_are_detected(tmp_path, monkeypatch):
    monkeypatch.setattr(contract, "_STANDALONE_CANDIDATE_ROOT", tmp_path)
    payload = _input()
    result = contract.evaluate_laboratory_resolution(payload, c875_inputs=_lab_c875(tmp_path))
    tampered = json.loads(json.dumps(result))
    tampered["constraints"]["satisfied"].append("forged:constraint")
    assert contract.verify_standalone_result(tampered)["reason"] == "STANDALONE_RESULT_INTEGRITY_FAILURE"
    journal = tmp_path / "evaluation.jsonl"
    assert contract.append_evaluation_journal(str(journal), result)["journal_written"] is True
    assert contract.verify_evaluation_journal(str(journal))["status"] == "JOURNAL_CHAIN_VALID_LOCAL_ONLY"
    lines = journal.read_text(encoding="utf-8").splitlines()
    record = json.loads(lines[0])
    record["status"] = "forged"
    journal.write_text(json.dumps(record) + "\n", encoding="utf-8")
    assert contract.verify_evaluation_journal(str(journal))["status"] == "HOLD_JOURNAL_CHAIN_DIVERGENCE"


def test_production_path_fails_closed_without_trust_configuration():
    payload = _input()
    result = contract.evaluate_constitutional_admissibility(payload)
    assert result["status"] == "EVIDENCE_INSUFFICIENT"
    assert result["execution_authorized"] is False
    assert result["consumed_by_kx108"] is False
    assert result["act_emitted"] is False
    assert result["evaluation_sha256"] == contract.evaluate_constitutional_admissibility(payload)["evaluation_sha256"]


def test_standalone_d9_consumes_c675_timestamp_candidate_without_admitting_it(tmp_path, monkeypatch):
    import hashlib
    from scripts import obsidia_p1_authority_registry_extension_v1 as extension
    from scripts.obsidia_p1_genesis_g4q_v1 import C675_ROOT
    from test_p1_s11_native_mandate_lifecycle import _mandate, _native_c655, _stage_native_candidate

    monkeypatch.setattr(extension, "G4Q_LAB_ROOT", tmp_path)
    c655 = extension._native_module("d9_timestamp_c655", C675_ROOT / "src" / "g4q_lab_registry.py")
    db = tmp_path / "d9-timestamp-c655.sqlite"
    registry, admin_key = _native_c655(db, c655)
    mandate = _mandate("M-D9-RFC3161-C675")
    _stage_native_candidate(db, registry, admin_key, mandate)
    c675_request = extension.prepare_c675_anchor_request(db, "P1-D9-RFC3161-LAB")
    subject = tmp_path / "c675-seal.json"
    subject.write_bytes(extension.canonical(c675_request["merkle_seal"]))
    token = tmp_path / "invalid.tsr"
    ca_bundle = tmp_path / "unrecognized-ca.pem"
    tsa_chain = tmp_path / "unrecognized-chain.pem"
    token.write_bytes(b"not an RFC3161 response")
    ca_bundle.write_text("unrecognized", encoding="ascii")
    tsa_chain.write_text("unrecognized", encoding="ascii")

    payload = _input()
    proof_ref = "sha256:" + hashlib.sha256(token.read_bytes()).hexdigest()
    payload["required_evidence_refs"] = [proof_ref]
    payload["native_inputs"].update({
        "c655_database_path": str(db),
        "c675_request": c675_request,
        "c675_timestamp_proof": {
            "evidence_ref": proof_ref,
            "token_path": str(token),
            "subject_path": str(subject),
            "subject_sha256": hashlib.sha256(subject.read_bytes()).hexdigest(),
            "tsa_ca_bundle_path": str(ca_bundle),
            "tsa_chain_path": str(tsa_chain),
            "trust_policy_ref": "policy:tsa-not-recognized",
            "c675_anchor_ref": c675_request["request_sha256"],
        },
    })

    result = contract.evaluate_constitutional_admissibility(payload)
    dependency = next(item for item in result["dependencies"] if item["component"] == "C675_TIMESTAMP")
    assert dependency["status"] == "HOLD"
    assert result["status"] == "EVIDENCE_INSUFFICIENT"
    assert any("REQUIRED_EVIDENCE_NOT_VERIFIED" in item for item in result["constraints"]["insufficient_evidence"])
    assert result["consumed_by_kx108"] is False
    assert result["execution_authorized"] is False
    assert result["act_emitted"] is False


def test_c675_signer_recognition_binds_policy_id_to_public_key(tmp_path):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    key = Ed25519PrivateKey.generate().public_key()
    key_der = key.public_bytes(serialization.Encoding.DER,
        serialization.PublicFormat.SubjectPublicKeyInfo)
    fingerprint = __import__("hashlib").sha256(key_der).hexdigest()
    public_path = tmp_path / "witness.pem"
    public_path.write_bytes(key.public_bytes(serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo))
    policy = {"c675_witnesses":[{"signer_id":"witness:independent","status":"RECOGNIZED",
        "public_key_sha256":fingerprint}]}
    assert contract._policy_c675_signer_ids(policy, str(public_path)) == {"witness:independent"}
    policy["c675_witnesses"][0]["public_key_sha256"] = "0" * 64
    assert contract._policy_c675_signer_ids(policy, str(public_path)) == set()


def test_s9_contextual_rule_executes_through_d9_and_native_c655_c675_c875(tmp_path):
    rule = {
        "rule_id": "lab:article-57:review-context", "version": "1.0.0",
        "constitutional_refs": ["article:57"],
        "jurisdiction_ref": "jurisdiction:lab-review",
        "applicable_scope": "scope:lab-report-review",
        "preconditions": [
            {"field": "risk", "op": "EQ", "value": "elevated"},
            {"field": "review_basis", "op": "PRESENT"},
        ],
        "rights": ["right:contest"],
        "duties": ["duty:review-before-effect"],
        "limits": ["limit:no-execution", "limit:no-authority"],
        "origin_authority_ref": "authority:lab-pending",
        "effect": "REQUIRE_REVIEW",
    }
    payload = _input()
    context = {"risk": "elevated", "review_basis": "basis:lab", "actor": "actor:lab-reviewer"}
    c875 = _lab_c875(tmp_path,
        rights=["operation:REVIEW_REPORT", "right:contest"],
        duties=["duty:review-before-effect"],
        limits=["limit:no-execution", "limit:no-authority"])
    c875["origin_authority"]["authority_ref"] = "authority:lab-pending"

    compiled = contract.compile_contextual_rule_constraint_rows(
        rule, operation_ref=payload["operation"]["operation_ref"])
    assert compiled["status"] == "D9_RULE_CONSTRAINTS_COMPILED_CANDIDATE"
    assert compiled["policy_authenticated"] is False
    result = contract.evaluate_contextual_rule_laboratory(
        payload, rule=rule, rule_context=context, c875_inputs=c875)
    assert result["status"] == "LAB_CONSTRAINTS_SATISFIED_NON_AUTHORIZING"
    assert result["contextual_rule_review"]["status"] == "LAB_MATCH_NON_SOVEREIGN"
    assert result["native_resolution"]["status"] == "CANDIDATE_CHAIN_RESOLVED_NOT_ACTIVE"
    assert contract.verify_standalone_result(result)["status"] == "RESULT_INTEGRITY_VERIFIED_NON_AUTHORIZING"
    assert result["execution_authorized"] is False
    assert result["consumed_by_kx108"] is False
    assert contract.build_pre_admissibility_binding(result,
        operation=payload["operation"])["status"] == "HOLD"


def test_d9_rule_lab_binds_context_and_rejects_lifecycle_or_mandate_mismatch(tmp_path):
    rule = {
        "rule_id": "lab:article-70:charter-review", "version": "1.0.0",
        "constitutional_refs": ["article:70"],
        "jurisdiction_ref": "jurisdiction:lab-review",
        "applicable_scope": "scope:lab-report-review",
        "preconditions": [{"field": "charter_version", "op": "PRESENT"}],
        "rights": ["right:contest"], "duties": ["duty:review-before-effect"],
        "limits": ["limit:no-execution"], "origin_authority_ref": "authority:lab-origin",
        "effect": "REQUIRE_REVIEW",
    }
    payload = _input()
    context = {"charter_version": "charter:v1"}
    c875 = _lab_c875(tmp_path, rights=["operation:REVIEW_REPORT", "right:contest"],
        duties=["duty:review-before-effect"], limits=["limit:no-execution"])
    mismatched_context = {**context, "actor_ref": "actor:attacker"}
    held = contract.evaluate_contextual_rule_laboratory(
        payload, rule=rule, rule_context=mismatched_context, c875_inputs=c875)
    assert held["status"] == "LAB_HOLD_LOCALIZED"
    assert held["causes"][0]["code"] == "D9_CONTEXTUAL_RULE_CONTEXT_BINDING_MISMATCH"
    assert held["execution_authorized"] is False

    failed_condition = contract.evaluate_contextual_rule_laboratory(
        payload, rule=rule, rule_context={}, c875_inputs=c875)
    assert failed_condition["status"] == "LAB_HOLD_LOCALIZED"
    assert failed_condition["contextual_rule_review"]["reason"] == "CONTEXT_RULE_PRECONDITION_FAILED"

    missing_duty = _lab_c875(tmp_path, rights=["operation:REVIEW_REPORT", "right:contest"],
        duties=[], limits=["limit:no-execution"])
    denied = contract.evaluate_contextual_rule_laboratory(
        payload, rule=rule, rule_context=context, c875_inputs=missing_duty)
    assert denied["status"] == "LAB_CONSTITUTIONAL_CONSTRAINTS_UNSATISFIED"
    assert "CONSTRAINT_UNSATISFIED" in " ".join(denied["constraints"]["unsatisfied"])
    assert denied["execution_authorized"] is False


def test_article58_contextual_duties_are_consumed_from_c655_through_c875_and_d9(tmp_path):
    # These synthetic duties are selected by a lab charter for this operation;
    # the test does not create a universal user policy or legal obligation.
    duties = ["duty:no-identity-usurpation", "duty:no-falsified-evidence",
              "duty:respect-mandate-jurisdiction"]
    rule = {
        "rule_id": "lab:article58:bounded-review", "version": "1.0.0",
        "constitutional_refs": ["article:58"],
        "jurisdiction_ref": "jurisdiction:lab-review",
        "applicable_scope": "scope:lab-report-review",
        "preconditions": [{"field": "charter_version", "op": "PRESENT"}],
        "rights": [], "duties": duties, "limits": ["limit:no-execution"],
        "origin_authority_ref": "authority:lab-origin", "effect": "REQUIRE_REVIEW",
    }
    payload = _input()
    context = {"charter_version": "charter:synthetic-v1"}
    c875 = _lab_c875(tmp_path / "complete", duties=duties,
        limits=["limit:no-execution"])
    consumed = contract.evaluate_contextual_rule_laboratory(
        payload, rule=rule, rule_context=context, c875_inputs=c875)
    assert consumed["status"] == "LAB_CONSTRAINTS_SATISFIED_NON_AUTHORIZING"
    assert consumed["native_resolution"]["resolved_duties"] == duties
    assert consumed["constraints"]["unsatisfied"] == []
    assert consumed["execution_authorized"] is False
    assert consumed["writer_invoked"] is False
    assert consumed["registry_mutated"] is False

    missing = _lab_c875(tmp_path / "missing", duties=duties[:-1],
        limits=["limit:no-execution"])
    denied = contract.evaluate_contextual_rule_laboratory(
        payload, rule=rule, rule_context=context, c875_inputs=missing)
    assert denied["status"] == "LAB_CONSTITUTIONAL_CONSTRAINTS_UNSATISFIED"
    assert denied["constraints"]["unsatisfied"]
    assert denied["execution_authorized"] is False
    assert denied["writer_invoked"] is False


def test_d9_rule_qualification_predicate_uses_c655_state_not_caller_context(tmp_path):
    rule = {
        "rule_id": "lab:qualification:qualified-review", "version": "1.0.0",
        "constitutional_refs": ["article:58"],
        "jurisdiction_ref": "jurisdiction:lab-review",
        "applicable_scope": "scope:lab-report-review",
        "preconditions": [{"field": "qualification_state", "op": "IN", "value": ["QUALIFIED"]}],
        "rights": [], "duties": [], "limits": [],
        "origin_authority_ref": "authority:lab-origin", "effect": "REQUIRE_REVIEW",
    }
    payload = _input()
    c875 = _lab_c875(tmp_path)
    compiled = contract.compile_contextual_rule_constraint_rows(
        rule, operation_ref=payload["operation"]["operation_ref"])
    assert compiled["status"] == "D9_RULE_CONSTRAINTS_COMPILED_CANDIDATE"
    assert any(row["predicate"] == "QUALIFICATION_STATE_IN" for row in compiled["constraints"])
    result = contract.evaluate_contextual_rule_laboratory(
        payload, rule=rule, rule_context={"qualification_state": "QUALIFIED"}, c875_inputs=c875)
    # S9 sees the requested context; D9 independently checks the resolved C655
    # record, which remains UNQUALIFIED in this synthetic fixture.
    assert result["status"] == "LAB_CONSTITUTIONAL_CONSTRAINTS_UNSATISFIED"
    assert any("qualification" in ref for ref in result["constraints"]["unsatisfied"])
    assert result["execution_authorized"] is False


def test_d9_resolves_multiple_laboratory_actor_families_from_c655_mandates(tmp_path):
    cases = [
        ("individual", "INDIVIDUAL", "INDIVIDUAL", "actor:lab-individual", "function:individual", "operation:REVIEW_INDIVIDUAL"),
        ("employee", "FUNCTIONAL", "INDIVIDUAL", "actor:lab-employee", "function:employee", "operation:REVIEW_EMPLOYEE"),
        ("employer-org", "ORGANIZATIONAL", "ORGANIZATION", "org:lab-employer", "function:employer", "operation:REVIEW_EMPLOYER"),
        ("administrator", "ADMINISTRATIVE", "INDIVIDUAL", "actor:lab-admin", "function:administrator", "operation:REVIEW_ADMIN"),
        ("agent", "TECHNICAL", "AGENT", "agent:lab-reviewer", "function:agent-reviewer", "operation:REVIEW_AGENT"),
        ("mandated-authority", "FUNCTIONAL", "EXTERNAL_INSTITUTION", "authority:lab-reviewer", "function:mandated-reviewer", "operation:REVIEW_MANDATE"),
    ]
    from scripts.obsidia_founder_genesis_candidate_v1 import AUTHORITY_FAMILIES, PRINCIPAL_KINDS
    for label, family, principal, actor, function, operation in cases:
        assert family in AUTHORITY_FAMILIES and principal in PRINCIPAL_KINDS
        jurisdiction = "jurisdiction:lab-" + label
        scope = "scope:lab-" + label
        rule = {"rule_id": "lab:actor:" + label, "version": "1.0.0",
            "constitutional_refs": ["article:58"], "jurisdiction_ref": jurisdiction,
            "applicable_scope": scope,
            "preconditions": [
                {"field": "authority_family", "op": "EQ", "value": family},
                {"field": "principal_kind", "op": "EQ", "value": principal},
            ],
            "rights": [], "duties": [], "limits": [],
            "origin_authority_ref": "authority:lab-origin", "effect": "RECORD_ONLY"}
        payload = _bind_payload(_input(), actor=actor, function=function,
            jurisdiction=jurisdiction, operation=operation, scope=scope)
        c875 = _lab_c875(tmp_path, authority_family=family, principal_kind=principal,
            identity=actor, function=function, jurisdiction=jurisdiction,
            operation=operation, scope=scope)
        result = contract.evaluate_contextual_rule_laboratory(payload, rule=rule,
            rule_context={"authority_family": family, "principal_kind": principal}, c875_inputs=c875)
        assert result["status"] == "LAB_CONSTRAINTS_SATISFIED_NON_AUTHORIZING", label
        assert result["native_resolution"]["resolved_identity"] == actor, label
        assert result["native_resolution"]["resolved_function"] == function, label
        assert result["execution_authorized"] is False, label


def test_d9_native_mandate_predicate_compiler_holds_on_non_string_values():
    malformed = {
        "rule_id": "lab:actor:malformed-family", "version": "1.0.0",
        "constitutional_refs": ["article:58"],
        "jurisdiction_ref": "jurisdiction:lab-review",
        "applicable_scope": "scope:lab-report-review",
        "preconditions": [{"field": "authority_family", "op": "EQ", "value": {"unexpected": "object"}}],
        "rights": [], "duties": [], "limits": [],
        "origin_authority_ref": "authority:lab-origin", "effect": "RECORD_ONLY",
    }
    result = contract.compile_contextual_rule_constraint_rows(
        malformed, operation_ref="operation:REVIEW_REPORT")
    assert result["status"] == "HOLD"
    assert result["reason"] == "D9_NATIVE_MANDATE_PREDICATE_NOT_DETERMINISTIC"
