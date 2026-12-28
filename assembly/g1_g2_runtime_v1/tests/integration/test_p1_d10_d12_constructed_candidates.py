from __future__ import annotations

import copy
import json

from scripts.obsidia_cognitive_runtime_bridge_v1 import run_isolated_cognitive_p1_pipeline
from scripts.obsidia_constitutional_jurisdiction_v1 import (
    prepare_article19_dimension_vector_candidate,
    prepare_article5_prohibition_review_candidate,
    prepare_article44_economic_right_candidate,
    prepare_typed_indicator_candidate,
    verify_article19_dimension_vector_candidate,
    verify_article44_economic_right_candidate,
    verify_typed_indicator_candidate,
)
from test_p1_priority_closure_contracts import _c875_lab_inputs


ARTICLE6_DIMS = {
    "INTENTION": ["evidence:intent"],
    "CONTEXT": ["evidence:context"],
    "AUTHORITY": ["evidence:authority"],
    "ACTION": ["evidence:action"],
    "CAUSALITY": ["evidence:causality"],
    "CONSEQUENCES": ["evidence:consequences"],
}


def _indicator(kind: str, suffix: str) -> dict:
    return prepare_typed_indicator_candidate(
        indicator_ref=f"indicator:{suffix}", indicator_type=kind,
        subject_ref="subject:lab", context_ref="context:lab",
        value_ref=f"opaque-value:{suffix}", method_ref="method:unrecognized",
        source_refs=[f"source:synthetic:{suffix}"],
    )


def _economic_record(**overrides):
    payload = {
        "record_ref": "economic:lab-record",
        "interest_kind": "FOUNDING_FAMILY_ECONOMIC_PARTICIPATION",
        "beneficiary_ref": "beneficiary:lab-family",
        "jurisdiction_ref": "jurisdiction:economic-lab",
        "source_refs": ["source:synthetic-economic"],
        "policy_ref": "policy:pending-economic",
        "authority_effect_requested": False,
        "exemption_purchase_requested": False,
    }
    payload.update(overrides)
    return payload


def test_d10_article5_binds_all_article6_dimensions_without_finding_a_breach():
    result = prepare_article5_prohibition_review_candidate(
        assessment_ref="assessment:lab-i07", prohibition_id="I-07",
        subject_ref="subject:lab", jurisdiction_ref="jurisdiction:lab",
        dimensions=ARTICLE6_DIMS, applicable_policy_refs=["policy:context-pending"],
    )
    assert result["status"] == "CONTEXTUAL_POLICY_REVIEW_REQUIRED"
    assert result["prohibition_kind"] == "IDENTITY_OR_AUTHORITY_USURPATION"
    assert result["contextual_policy_authenticated"] is False
    assert result["prohibition_breach_determined"] is False
    assert result["hold_opened"] is False
    assert result["execution_authorized"] is False


def test_d10_all_twelve_validated_prohibitions_have_stable_native_identifiers():
    expected = {
        "I-01": "UNJUSTIFIED_PHYSICAL_INTEGRITY_HARM",
        "I-02": "ABUSIVE_PSYCHOLOGICAL_INTEGRITY_HARM",
        "I-03": "WILL_MANIPULATION",
        "I-04": "INTENTIONAL_VULNERABILITY_EXPLOITATION",
        "I-05": "ILLEGITIMATE_DEPRIVATION_OF_LIBERTY",
        "I-06": "ILLEGITIMATE_APPROPRIATION_OF_OTHERS_RIGHTS",
        "I-07": "IDENTITY_OR_AUTHORITY_USURPATION",
        "I-08": "INTENTIONAL_REALITY_OR_EVIDENCE_FALSIFICATION",
        "I-09": "ABUSE_OF_AUTHORITY",
        "I-10": "UNJUSTIFIED_HARM_TO_LIVING_BEINGS_OR_ENVIRONMENT",
        "I-11": "CONSTITUTIONAL_PROHIBITION_CIRCUMVENTION",
        "I-12": "ILLEGITIMATE_SELF_ATTRIBUTION_OF_POWERS",
    }
    for prohibition_id, kind in expected.items():
        candidate = prepare_article5_prohibition_review_candidate(
            assessment_ref=f"assessment:{prohibition_id}", prohibition_id=prohibition_id,
            subject_ref="subject:lab", jurisdiction_ref="jurisdiction:lab",
            dimensions=ARTICLE6_DIMS,
        )
        assert candidate["prohibition_kind"] == kind
        assert candidate["prohibition_breach_determined"] is False


def test_d10_rejects_missing_dimensions_unknown_prohibitions_and_caller_findings():
    base = {"assessment_ref": "assessment:lab", "prohibition_id": "I-01",
            "subject_ref": "subject:lab", "jurisdiction_ref": "jurisdiction:lab",
            "dimensions": ARTICLE6_DIMS, "applicable_policy_refs": []}
    assert prepare_article5_prohibition_review_candidate(
        **{**base, "dimensions": {k: v for k, v in ARTICLE6_DIMS.items() if k != "AUTHORITY"}}
    )["reason"] == "ARTICLE5_ARTICLE6_DIMENSIONS_INCOMPLETE_OR_UNKNOWN"
    assert prepare_article5_prohibition_review_candidate(
        **{**base, "prohibition_id": "I-99"}
    )["reason"] == "ARTICLE5_PROHIBITION_ID_UNKNOWN"
    prepared = prepare_article5_prohibition_review_candidate(**base)
    prepared["dimensions"]["ACTION"] = ["evidence:caller-substituted"]
    from scripts.obsidia_constitutional_jurisdiction_v1 import verify_article5_prohibition_review_candidate
    assert verify_article5_prohibition_review_candidate(prepared)["reason"] == "ARTICLE5_REVIEW_INTEGRITY_MISMATCH"
    try:
        prepare_article5_prohibition_review_candidate(**base, prohibition_breach_determined=True)
    except TypeError:
        pass
    else:
        raise AssertionError("caller-supplied legal findings must not be accepted")


def test_d10_candidate_flows_through_caisson_bridge_and_c875_review(tmp_path):
    request = {
        "assessment_ref": "assessment:lab-route", "prohibition_id": "I-09",
        "subject_ref": "subject:lab", "jurisdiction_ref": "jurisdiction:lab-review",
        "dimensions": ARTICLE6_DIMS, "applicable_policy_refs": [],
    }
    operation = "REVIEW_CONSTITUTIONAL_PROHIBITION"
    c875 = _c875_lab_inputs(tmp_path=tmp_path, rights=[operation], operation=operation)
    result = run_isolated_cognitive_p1_pipeline(
        {"article5_prohibition_review": request},
        isolated_m1_root=tmp_path / "isolated-memory",
        prohibition_review_c875_inputs=c875,
    )
    candidate = result["caisson_governance_summary"]["article5_prohibition_review"]
    route = result["article5_prohibition_review_route"]
    assert candidate["status"] == "HOLD_CONTEXTUAL_POLICY_MISSING"
    assert route["status"] == "REVIEW_ROUTED_CANDIDATE_NOT_DECIDED"
    assert route["operation_ref"] == operation
    assert route["recognized_authority"] is False
    assert route["authorizing"] is False
    assert result["execution_authorized"] is False
    assert result["native_memory_written"] is False


def test_d10_c875_route_rejects_rehashed_but_malformed_article6_record(tmp_path):
    from hashlib import sha256
    from scripts.obsidia_constitutional_jurisdiction_v1 import route_constitutional_review_to_c875

    candidate = prepare_article5_prohibition_review_candidate(
        assessment_ref="assessment:lab-structure", prohibition_id="I-03",
        subject_ref="subject:lab", jurisdiction_ref="jurisdiction:lab-review",
        dimensions=ARTICLE6_DIMS,
    )
    candidate["dimensions"].pop("INTENTION")
    body = {key: value for key, value in candidate.items()
            if key not in {"assessment_sha256", "status"}}
    candidate["assessment_sha256"] = sha256(json.dumps(
        body, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        allow_nan=False).encode("utf-8")).hexdigest()
    operation = "REVIEW_CONSTITUTIONAL_PROHIBITION"
    c875 = _c875_lab_inputs(tmp_path=tmp_path, rights=[operation], operation=operation)
    routed = route_constitutional_review_to_c875(review_candidate=candidate, c875_inputs=c875)
    assert routed["status"] == "HOLD"
    assert routed["reason"] == "C875_ARTICLE5_REVIEW_CANDIDATE_INVALID"


def test_d11_typed_vector_preserves_six_dimensions_and_never_aggregates():
    kinds = ["INFORMATIONAL_RELIABILITY_SCORE", "CONTEXTUAL_USER_CONFIDENCE",
             "PERSONA_PROFILE", "COMPETENCE", "ENTITLEMENT", "CAUSAL_RISK"]
    vector = prepare_article19_dimension_vector_candidate(
        vector_ref="vector:lab", indicators=[_indicator(k, str(i)) for i, k in enumerate(kinds)],
        interaction_refs=["relation:confidence-risk"],
    )
    assert vector["status"] == "CANDIDATE_TYPED_VECTOR_NOT_INTERPRETED"
    assert vector["all_six_dimensions_present"] is True
    assert vector["dimensions_aggregated"] is False
    assert vector["social_general_score_created"] is False
    assert vector["competence_is_habilitation"] is False
    assert vector["trust_removes_causal_risk"] is False
    assert vector["persona_measures_individual_worth"] is False
    assert vector["confers_authority_or_derogation"] is False


def test_d11_vector_rejects_tampering_duplicates_and_subject_or_context_union():
    one = _indicator("COMPETENCE", "one")
    tampered = copy.deepcopy(one)
    tampered["value_ref"] = "value:changed"
    assert verify_typed_indicator_candidate(tampered)["reason"] == "ARTICLE19_INDICATOR_INTEGRITY_MISMATCH"
    duplicate = prepare_article19_dimension_vector_candidate(
        vector_ref="vector:dup", indicators=[one, _indicator("COMPETENCE", "two")])
    assert duplicate["reason"] == "ARTICLE19_VECTOR_DUPLICATE_DIMENSION"
    different_subject = prepare_article19_dimension_vector_candidate(
        vector_ref="vector:subject", indicators=[one, prepare_typed_indicator_candidate(
            indicator_ref="indicator:other", indicator_type="CAUSAL_RISK",
            subject_ref="subject:other", context_ref="context:lab", value_ref="value:other",
            method_ref="method:unrecognized", source_refs=["source:synthetic:other"])])
    assert different_subject["reason"] == "ARTICLE19_VECTOR_SUBJECT_OR_CONTEXT_DIVERGENCE"
    valid_vector = prepare_article19_dimension_vector_candidate(
        vector_ref="vector:tamper", indicators=[one])
    changed_vector = copy.deepcopy(valid_vector)
    changed_vector["dimensions_aggregated"] = True
    assert verify_article19_dimension_vector_candidate(changed_vector)["reason"] == "ARTICLE19_VECTOR_INTEGRITY_MISMATCH"
    changed_vector = copy.deepcopy(valid_vector)
    changed_vector["dimensions"].append({"indicator_ref": "indicator:fake",
        "indicator_type": "COMPETENCE", "indicator_sha256": "0" * 64})
    from hashlib import sha256
    body = {key: value for key, value in changed_vector.items()
            if key not in {"vector_sha256", "status"}}
    changed_vector["vector_sha256"] = sha256(json.dumps(
        body, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        allow_nan=False).encode("utf-8")).hexdigest()
    assert verify_article19_dimension_vector_candidate(changed_vector)["reason"] == "ARTICLE19_VECTOR_STRUCTURE_INVALID"


def test_d11_vector_is_consumed_by_confined_bridge_without_authority(tmp_path):
    vector = prepare_article19_dimension_vector_candidate(
        vector_ref="vector:bridge",
        indicators=[_indicator("COMPETENCE", "bridge"), _indicator("CAUSAL_RISK", "risk")],
    )
    result = run_isolated_cognitive_p1_pipeline(
        {"article19_dimension_vector": {"vector_ref": "vector:bridge",
          "indicators": [_indicator("COMPETENCE", "bridge"), _indicator("CAUSAL_RISK", "risk")],
          "interaction_refs": []}},
        isolated_m1_root=tmp_path / "isolated-memory",
    )
    summary = result["caisson_governance_summary"]["article19_dimension_vector"]
    assert vector["status"] == "CANDIDATE_TYPED_VECTOR_NOT_INTERPRETED"
    assert summary["status"] == "CANDIDATE_TYPED_VECTOR_NOT_INTERPRETED"
    assert summary["dimensions_aggregated"] is False
    assert result["execution_authorized"] is False
    assert result["native_memory_written"] is False


def test_d12_economic_record_keeps_property_separate_from_authority():
    result = prepare_article44_economic_right_candidate(**_economic_record())
    assert result["status"] == "ECONOMIC_POLICY_OR_PROOF_HOLD"
    assert result["amount_or_percentage_assigned"] is False
    assert result["property_title_verified"] is False
    assert result["authority_created"] is False
    assert result["mandate_created"] is False
    assert result["constitutional_exemption_purchased"] is False
    assert result["usable_as_c655_or_c875_authority"] is False
    assert verify_article44_economic_right_candidate(result)["status"] == "LOCAL_INTEGRITY_VERIFIED_NON_AUTHORITY"


def test_d12_rejects_buying_exemption_or_using_economic_claim_as_authority():
    assert prepare_article44_economic_right_candidate(
        **_economic_record(authority_effect_requested=True)
    )["reason"] == "ARTICLE44_ECONOMIC_RIGHT_CANNOT_CREATE_AUTHORITY_OR_BUY_EXEMPTION"
    assert prepare_article44_economic_right_candidate(
        **_economic_record(exemption_purchase_requested=True)
    )["reason"] == "ARTICLE44_ECONOMIC_RIGHT_CANNOT_CREATE_AUTHORITY_OR_BUY_EXEMPTION"


def test_d12_verifier_rejects_rehashed_record_with_invalid_source_reference():
    from hashlib import sha256

    record = prepare_article44_economic_right_candidate(**_economic_record())
    record["source_refs"] = []
    body = {key: value for key, value in record.items()
            if key not in {"record_sha256", "status"}}
    record["record_sha256"] = sha256(json.dumps(
        body, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        allow_nan=False).encode("utf-8")).hexdigest()
    assert verify_article44_economic_right_candidate(record)["reason"] == "ARTICLE44_ECONOMIC_RECORD_STRUCTURE_INVALID"


def test_d12_record_is_routed_through_caisson_and_bridge_as_non_authority(tmp_path):
    result = run_isolated_cognitive_p1_pipeline(
        {"article44_economic_right": _economic_record()},
        isolated_m1_root=tmp_path / "isolated-memory",
    )
    summary = result["caisson_governance_summary"]["article44_economic_right"]
    assert summary["status"] == "ECONOMIC_POLICY_OR_PROOF_HOLD"
    assert summary["amount_or_percentage_assigned"] is False
    assert summary["authority_created"] is False
    assert summary["usable_as_c655_or_c875_authority"] is False
    assert result["execution_authorized"] is False
    assert result["native_memory_written"] is False


def test_d10_d12_contracts_are_reachable_from_existing_constitution_cli(capsys, tmp_path):
    from scripts.obsidia_p1_admin_cli_v1 import main

    requests = [
        ("article5-prohibition-review", {
            "assessment_ref": "assessment:cli", "prohibition_id": "I-01",
            "subject_ref": "subject:lab", "jurisdiction_ref": "jurisdiction:lab",
            "dimensions": ARTICLE6_DIMS, "applicable_policy_refs": [],
        }, "HOLD_CONTEXTUAL_POLICY_MISSING"),
        ("article19-dimension-vector", {
            "vector_ref": "vector:cli", "indicators": [_indicator("COMPETENCE", "cli")],
            "interaction_refs": [],
        }, "CANDIDATE_TYPED_VECTOR_NOT_INTERPRETED"),
        ("article44-economic-right", _economic_record(), "ECONOMIC_POLICY_OR_PROOF_HOLD"),
    ]
    for operation, request, expected_status in requests:
        request_path = tmp_path / f"{operation}.request.json"
        output_path = tmp_path / f"{operation}.candidate.json"
        request_path.write_text(json.dumps(request), encoding="utf-8")
        assert main(["constitution", "evaluate", "--operation", operation,
                     "--request", str(request_path), "--output", str(output_path)]) == 0
        result = json.loads(capsys.readouterr().out)
        assert result["status"] == expected_status
        assert result["candidate_only"] is True
        assert result["execution_authorized"] is False

