from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys


RUNTIME = Path(__file__).resolve().parents[2]
CLI = RUNTIME / "scripts" / "obsidia_p1_admin_cli_v1.py"


def _run(tmp_path: Path, operation: str, request: dict, output_name: str = "out.json"):
    request_path = tmp_path / f"{operation}.request.json"
    output_path = tmp_path / output_name
    request_path.write_text(json.dumps(request, default=lambda value: value.isoformat()), encoding="utf-8")
    completed = subprocess.run(
        [sys.executable, str(CLI), "constitution", "evaluate", "--operation", operation,
         "--request", str(request_path), "--output", str(output_path)],
        cwd=RUNTIME, capture_output=True, text=True, check=False,
    )
    return completed, output_path


def test_native_information_flow_consumer_returns_scoped_candidate(tmp_path):
    completed, output_path = _run(tmp_path, "information-flow", {
        "source_jurisdiction": "jurisdiction:lab-source",
        "destination_jurisdiction": "jurisdiction:lab-destination",
        "information_class": "GENERAL_ABSTRACTION",
        "purpose_ref": "purpose:lab-analysis",
        "flow_grant": "GRANTED",
        "source_obligations": "SATISFIED",
        "destination_entitlement": "entitlement:lab-reader",
        "source_specific_details_present": False,
        "anonymized": True,
    })

    assert completed.returncode == 0, completed.stdout + completed.stderr
    result = json.loads(output_path.read_text(encoding="utf-8"))
    assert result["status"] == "CANDIDATE_FLOW_WITHIN_SCOPE"
    assert result["anonymization_treated_as_sufficient"] is False
    assert result["persistent_learning_permitted"] is False
    assert result["execution_authorized"] is False


def test_native_external_report_consumer_preserves_non_authorizing_history(tmp_path):
    received, report_path = _run(tmp_path, "external-report-receive", {
        "report_id": "report:lab-1",
        "source_ref": "source:lab-user",
        "source_kind": "INDIVIDUAL",
        "jurisdiction_ref": "jurisdiction:lab-review",
        "content": {"summary_ref": "content:lab-summary"},
        "evidence_refs": ["evidence:lab-1"],
        "provenance": {"channel_ref": "channel:lab"},
    })
    assert received.returncode == 0, received.stdout + received.stderr
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["status"] == "PASSIVE_REVIEW_REQUIRED"
    assert report["instruction_authority"] is False
    assert report["authenticated_evidence"] is False

    verified, verified_path = _run(tmp_path, "external-report-verify", {"report": report}, "verified.json")
    assert verified.returncode == 0, verified.stdout + verified.stderr
    assert json.loads(verified_path.read_text(encoding="utf-8"))["verified"] is True

    report["report_payload"]["content"]["summary_ref"] = "content:tampered"
    rejected, rejected_path = _run(tmp_path, "external-report-verify", {"report": report}, "rejected.json")
    assert rejected.returncode == 2
    assert json.loads(rejected_path.read_text(encoding="utf-8"))["verified"] is False


def test_native_c875_review_route_consumes_article96_candidate_from_cli(tmp_path):
    sys.path.insert(0, str(RUNTIME))
    from scripts.obsidia_constitutional_jurisdiction_v1 import prepare_enhanced_traceability_candidate
    from scripts.obsidia_p1_admin_cli_v1 import main
    from test_p1_priority_closure_contracts import _c875_lab_inputs

    candidate = prepare_enhanced_traceability_candidate(
        operation_ref="operation:lab-audit", jurisdiction_ref="jurisdiction:lab-review",
        justification_ref="justification:lab-review", scope_refs=["scope:lab-audit"],
        proportionality_evidence_refs=["evidence:lab-proportionality"],
        reassessment_ref="review:lab-reassessment",
    )
    operation = "REVIEW_ENHANCED_TRACEABILITY"
    request = {"review_candidate": candidate,
               "c875_inputs": _c875_lab_inputs(tmp_path=tmp_path,
                   rights=[operation], operation=operation)}
    request_path = tmp_path / "article96-c875.request.json"
    output_path = tmp_path / "article96-c875.result.json"
    request_path.write_text(json.dumps(request, default=lambda value: value.isoformat()), encoding="utf-8")
    assert main(["constitution", "evaluate", "--operation", "c875-review-route",
                 "--request", str(request_path), "--output", str(output_path)]) == 0
    result = json.loads(output_path.read_text(encoding="utf-8"))
    assert result["status"] == "REVIEW_ROUTED_CANDIDATE_NOT_DECIDED"
    assert result["operation_ref"] == operation
    assert result["recognized_authority"] is False
    assert result["authorizing"] is False
    assert result["execution_authorized"] is False


def test_native_c875_review_route_refuses_escalated_traceability_candidate():
    from scripts.obsidia_constitutional_jurisdiction_v1 import route_constitutional_review_to_c875

    candidate = {
        "schema": "OBSIDIA_ENHANCED_TRACEABILITY_CANDIDATE_V1",
        "status": "REVIEW_REQUIRED_NOT_ENABLED",
        "operation_ref": "operation:lab-audit", "jurisdiction_ref": "jurisdiction:lab-review",
        "justification_ref": "justification:lab-review", "scope_refs": ["scope:lab-audit"],
        "proportionality_evidence_refs": ["evidence:lab-proportionality"],
        "reassessment_ref": "review:lab-reassessment", "identity_disclosure_basis_ref": None,
        "references_verified": False, "traceability_enabled": True, "identity_disclosed": False,
        "privacy_rights_removed": False, "candidate_only": True, "execution_authorized": False,
    }
    operation = "REVIEW_ENHANCED_TRACEABILITY"
    result = route_constitutional_review_to_c875(review_candidate=candidate, c875_inputs={
        "operation": operation, "jurisdiction": "jurisdiction:lab-review",
    })
    assert result["status"] == "HOLD"
    assert result["reason"] == "C875_TRACEABILITY_CANDIDATE_INVALID"


def test_native_c875_review_routes_articles57_and94_through_existing_cli(tmp_path):
    sys.path.insert(0, str(RUNTIME))
    from scripts import obsidia_constitutional_jurisdiction_v1 as native
    from scripts.obsidia_p1_admin_cli_v1 import main
    from test_p1_priority_closure_contracts import _c875_lab_inputs

    candidates = [
        (native.prepare_individual_rights_request(
            actor_ref="actor:lab-user", acting_function_ref="function:lab-user",
            jurisdiction_ref="jurisdiction:lab-review", request_kind="CONTESTATION",
            target_refs=["record:lab-target"], evidence_refs=["evidence:lab-contestation"]),
         "REVIEW_INDIVIDUAL_RIGHTS_REQUEST"),
        (native.prepare_serious_harm_response_candidate(
            event_ref="event:lab-serious-harm", jurisdiction_ref="jurisdiction:lab-review",
            evidence_refs=["evidence:lab-serious-harm"],
            victim_protection_ref="protection:lab-victim",
            lawful_preservation_basis_ref="basis:lab-review",
            competent_reporting_route_ref="route:lab-authority"),
         "REVIEW_SERIOUS_HARM_RESPONSE"),
    ]
    for index, (candidate, operation) in enumerate(candidates):
        request = {"review_candidate": candidate,
                   "c875_inputs": _c875_lab_inputs(tmp_path=tmp_path,
                       rights=[operation], operation=operation)}
        request_path = tmp_path / f"review-{index}.request.json"
        output_path = tmp_path / f"review-{index}.result.json"
        request_path.write_text(json.dumps(request, default=lambda value: value.isoformat()), encoding="utf-8")
        assert main(["constitution", "evaluate", "--operation", "c875-review-route",
                     "--request", str(request_path), "--output", str(output_path)]) == 0
        result = json.loads(output_path.read_text(encoding="utf-8"))
        assert result["status"] == "REVIEW_ROUTED_CANDIDATE_NOT_DECIDED"
        assert result["operation_ref"] == operation
        assert result["recognized_authority"] is False
        assert result["authorizing"] is False
        assert result["execution_authorized"] is False


def test_native_c875_review_routes_charter_acceptance_and_conflict_without_binding(tmp_path):
    sys.path.insert(0, str(RUNTIME))
    from scripts import obsidia_constitutional_jurisdiction_v1 as native
    from scripts.obsidia_p1_admin_cli_v1 import main
    from test_p1_priority_closure_contracts import _c875_lab_inputs

    candidates = [
        (native.prepare_charter_acceptance_candidate(
            charter_ref="charter:lab-org", charter_version="version:lab-v1",
            charter_sha256="a" * 64, actor_ref="actor:lab-user",
            acting_function_ref="function:lab-user", jurisdiction_ref="jurisdiction:lab-review",
            rights=["right:lab-read"], duties=["duty:lab-confidentiality"],
            limits=["limit:no-write"], consequence_refs=["consequence:review"],
            acceptance_evidence_ref="evidence:unverified-assent"),
         "REVIEW_CHARTER_ACCEPTANCE"),
        (native.prepare_charter_compatibility_candidate(
            charter_ref="charter:lab-org", jurisdiction_ref="jurisdiction:lab-review",
            declared_right_refs=["right:lab-read"],
            excluded_fundamental_right_refs=["constitutional-right:confidentialite"],
            potential_invariant_derogation_refs=[]),
         "REVIEW_CHARTER_COMPATIBILITY"),
    ]
    for index, (candidate, operation) in enumerate(candidates):
        request = {"review_candidate": candidate,
                   "c875_inputs": _c875_lab_inputs(tmp_path=tmp_path,
                       rights=[operation], operation=operation)}
        request_path = tmp_path / f"charter-{index}.request.json"
        output_path = tmp_path / f"charter-{index}.result.json"
        request_path.write_text(json.dumps(request, default=lambda value: value.isoformat()), encoding="utf-8")
        assert main(["constitution", "evaluate", "--operation", "c875-review-route",
                     "--request", str(request_path), "--output", str(output_path)]) == 0
        result = json.loads(output_path.read_text(encoding="utf-8"))
        assert result["status"] == "REVIEW_ROUTED_CANDIDATE_NOT_DECIDED"
        assert result["operation_ref"] == operation
        assert result["recognized_authority"] is False
        assert result["authorizing"] is False
        assert result["execution_authorized"] is False


def test_native_consumer_rejects_contract_mismatch_and_does_not_overwrite(tmp_path):
    mismatch, output_path = _run(tmp_path, "individual-rights", {
        "actor_ref": "actor:lab",
        "acting_function_ref": "function:lab",
        "jurisdiction_ref": "jurisdiction:lab",
        "unexpected": True,
    })
    assert mismatch.returncode == 2
    assert "NATIVE_CONTRACT_INPUT_MISMATCH" in mismatch.stdout
    assert not output_path.exists()

    positive, protected_path = _run(tmp_path, "information-flow", {
        "source_jurisdiction": "jurisdiction:lab-source",
        "destination_jurisdiction": "jurisdiction:lab-destination",
        "information_class": "GENERAL_ABSTRACTION",
        "purpose_ref": "purpose:lab-analysis",
        "flow_grant": "GRANTED",
        "source_obligations": "SATISFIED",
        "destination_entitlement": "entitlement:lab-reader",
        "source_specific_details_present": False,
        "anonymized": True,
    }, "protected.json")
    assert positive.returncode == 0
    original = protected_path.read_bytes()
    collision, _ = _run(tmp_path, "information-flow", {
        "source_jurisdiction": "jurisdiction:lab-source",
        "destination_jurisdiction": "jurisdiction:lab-destination",
        "information_class": "GENERAL_ABSTRACTION",
        "purpose_ref": "purpose:lab-analysis",
        "flow_grant": "GRANTED",
        "source_obligations": "SATISFIED",
        "destination_entitlement": "entitlement:lab-reader",
        "source_specific_details_present": False,
        "anonymized": True,
    }, protected_path.name)
    assert collision.returncode == 2
    assert protected_path.read_bytes() == original


def test_doctrine_cli_keeps_boundary_candidate_non_authorizing(tmp_path):
    completed, output_path = _run(tmp_path, "doctrine-boundary", {
        "actor_id": "actor:lab-founder",
        "actor_role": "FOUNDER",
        "requested_action": "EXECUTE_WRITE",
        "target_domain": "domain:lab",
        "independently_authenticated": True,
        "has_verified_kx108_pre": True,
        "target_scope": "scope:lab",
        "mandate_scope": ["scope:lab"],
    })

    assert completed.returncode == 0, completed.stdout + completed.stderr
    result = json.loads(output_path.read_text(encoding="utf-8"))
    assert result["verdict"] == "DOCTRINE_ADMISSIBLE_PENDING_KX108"
    assert result["caller_claims_are_proof"] is False
    assert result["execution_authorized"] is False
    assert result["decision_authority"] == "KX108_ONLY"

    blocked, blocked_path = _run(tmp_path, "doctrine-boundary", {
        "actor_id": "actor:lab-agent",
        "actor_role": "AGENT",
        "requested_action": "GRANT_AUTHORITY",
        "target_domain": "domain:lab",
        "self_granted_permission": True,
    }, "blocked.json")
    assert blocked.returncode == 2
    assert json.loads(blocked_path.read_text(encoding="utf-8"))["status"] == "BLOCK"
