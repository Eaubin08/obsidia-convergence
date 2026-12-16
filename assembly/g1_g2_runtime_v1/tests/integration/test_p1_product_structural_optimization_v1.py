from __future__ import annotations

import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from obsidia_product_governed_execution_v1 import validate_mission_contract
from obsidia_product_structural_optimization_v1 import (
    analyze_structure, compare_candidates, consult_producer, evaluate_synthetic_effects,
    make_candidate, to_mission_candidate, validate_model, verify_candidate,
)


def model():
    return {"scope":"synthetic-org", "entities":[
        {"id":"t1","kind":"task","status":"BLOCKED","source_refs":["task-log"]},
        {"id":"t2","kind":"task","status":"READY","source_refs":["task-log"]},
        {"id":"r1","kind":"resource","availability":"UNAVAILABLE","source_refs":["inventory"]},
        {"id":"o1","kind":"responsibility","assignee":None,"source_refs":["org-chart"]},
    ],"relations":[{"kind":"DEPENDS_ON","source":"t1","target":"t2","source_ref":"workflow-v1"}],
        "facts":[{"subject":"budget","epistemic_state":"UNKNOWN"}]}


def candidate(cid, effects=None, constraints=None, preserve=None):
    return make_candidate(candidate_id=cid, objective="improve synthetic workflow", baseline={"duration":10},
        transformation={"kind":"reorder"}, resources=["r1"], dependencies=[], constraints=constraints or [],
        preserve=preserve or ["feature-A"], expected_effects=effects or {}, adverse_effects=[],
        validation_method="synthetic replay", provenance={"sources":["fixture-1"]})


def test_01_provenance_required_and_scope_bound():
    assert validate_model(model())["valid"]
    m=model(); m["relations"][0]["source_ref"]="workflow-v1"
    assert analyze_structure(m)["scope"] == "synthetic-org"
    m["entities"][0]["source_refs"]=[]
    findings=analyze_structure(m)["findings"]
    assert any(f["kind"]=="PROVENANCE_MISSING" and f["status"]=="UNVERIFIED_INSUFFICIENT_PROVENANCE" for f in findings)


def test_02_unknown_is_not_zero():
    result=analyze_structure(model())
    assert result["unknowns"][0]["subject"] == "budget"
    assert "value" not in result["unknowns"][0]


def test_03_contradictory_information_retained():
    m=model(); m["facts"]=[{"subject":"cost","epistemic_state":"CONTRADICTORY","sources":["s1","s2"]}]
    assert any(f["kind"]=="CONTRADICTORY_INFORMATION" for f in analyze_structure(m)["findings"])


def test_04_circular_dependency_detected_with_sources():
    m=model(); m["relations"] += [{"kind":"DEPENDS_ON","source":"t2","target":"t1","source_ref":"workflow-v2"}]
    finding=next(f for f in analyze_structure(m)["findings"] if f["kind"]=="DEPENDENCY_CYCLE")
    assert set(finding["sources"])=={"workflow-v1","workflow-v2"}


def test_05_unavailable_resource_detected():
    assert any(f["kind"]=="RESOURCE_UNAVAILABLE" for f in analyze_structure(model())["findings"])


def test_06_blocked_task_detected():
    assert any(f["kind"]=="TASK_BLOCKED" for f in analyze_structure(model())["findings"])


def test_07_similarity_is_not_proven_redundancy():
    m=model(); m["similarity_groups"]=[{"entities":["t1","t2"],"sources":["names"]}]
    finding=next(f for f in analyze_structure(m)["findings"] if f["kind"]=="POSSIBLE_REDUNDANCY")
    assert finding["status"]=="SUSPECTED_NOT_VERIFIED"


def test_08_consultative_proposal_and_unavailable_producer():
    p=consult_producer(producer="Brody",producer_version=None)
    assert p["status"]=="PRODUCER_UNAVAILABLE" and not p["authorizing"]
    q=consult_producer(producer="human",producer_version="1",callable_ref=lambda req:{"idea":"reorder"},request={"scope":"lab"})
    assert q["status"]=="PROPOSAL_RECEIVED" and not q["authorizing"]


def test_09_candidate_never_authorizes():
    c=candidate("c1")
    assert c["status"]=="CANDIDATE" and c["authorizing"] is False


def test_10_objective_preserved_through_mission_candidate():
    c=candidate("c2")
    mission=to_mission_candidate(c,tasks=["t1"],tools=[],skills=[],resources=["r1"],environment="isolated",
                                 acceptance=["pass"],resume_conditions=["source unchanged"])
    assert mission["mission"]["objective"]==c["objective"] and mission["status"]=="MISSION_CANDIDATE"


def test_11_candidates_are_distinct():
    a=candidate("a",{"duration":8}); b=candidate("b",{"duration":7})
    assert a["candidate_sha256"] != b["candidate_sha256"]


def test_12_comparison_partial_and_no_universal_weight():
    result=compare_candidates([candidate("a",{"duration":8}),candidate("b",{})],criteria=[{"id":"duration","origin":"lab-protocol"},{"id":"cost"}])
    assert result["candidates"][1]["criteria"]["duration"]["status"]=="UNKNOWN"
    assert result["ranking"] is None


def test_13_missing_weight_is_not_invented():
    result=compare_candidates([candidate("a",{"quality":2})],criteria=[{"id":"quality","origin":"operator"}])
    assert result["candidates"][0]["criteria"]["quality"]["weight"] is None


def test_14_unknown_metric_remains_unknown():
    row=compare_candidates([candidate("a")],criteria=[{"id":"latency"}])["candidates"][0]
    assert row["criteria"]["latency"]["status"]=="UNKNOWN"


def test_15_non_negotiable_constraint_blocks_candidate():
    c=candidate("bad",{"duration":1},constraints=[{"id":"preserve","non_negotiable":True,"satisfied":False}])
    row=compare_candidates([c],criteria=[])["candidates"][0]
    assert not row["admissible_for_review"]


def test_16_projection_distinct_from_lab_measurement():
    result=evaluate_synthetic_effects(baseline={"metrics":{"duration":10}},projected={"metrics":{"duration":5}},
        measured={"metrics":{"duration":6},"preserved":["f"]},required_preserve=["f"])
    assert result["projected"]["metrics"]["duration"]==5 and result["measured_lab"]["metrics"]["duration"]==6


def test_17_variants_preserved():
    result=evaluate_synthetic_effects(baseline={},projected={},measured={"metrics":{},"preserved":["variant-a","variant-b"]},required_preserve=["variant-a","variant-b"])
    assert not result["lost_preserved"]


def test_18_functional_loss_detected():
    result=evaluate_synthetic_effects(baseline={},projected={},measured={"metrics":{"speed":1},"preserved":[]},required_preserve=["feature"])
    assert result["integration_status"]=="REJECTED_CONSERVATION_VIOLATION"


def test_19_mission_candidate_uses_build07_contract():
    c=candidate("mission")
    result=to_mission_candidate(c,tasks=[],tools=[],skills=[],resources=[],environment="lab",acceptance=[],resume_conditions=[])
    assert validate_mission_contract(result["mission"])["valid"]


def test_20_build07_effect_invariant_retained():
    c=candidate("safe")
    m=to_mission_candidate(c,tasks=[],tools=[],skills=[],resources=[],environment="lab",acceptance=[],resume_conditions=[])["mission"]
    assert m["effect_policy"]=="NO_CLIENT_REAL_EFFECT" and m["authorization"]=="NOT_GRANTED"


def test_21_before_after_metric_protocol_retained():
    r=evaluate_synthetic_effects(baseline={"metrics":{"calls":5},"protocol":"v1"},projected={},
      measured={"metrics":{"calls":2},"preserved":[],"protocol":"v1"},required_preserve=[])
    assert r["delta"]["calls"]==-3 and r["evidence_class"]=="LAB_MEASURED"


def test_22_regression_is_not_hidden_by_improvement():
    r=evaluate_synthetic_effects(baseline={"metrics":{"speed":10,"quality":8}},projected={},
      measured={"metrics":{"speed":4,"quality":6},"preserved":["quality"]},required_preserve=["quality"])
    assert r["delta"]=={"speed":-6,"quality":-2}


def test_23_conservation_violation_rejected():
    c=candidate("loss",{"speed":99},constraints=[{"id":"retain-feature","non_negotiable":True,"satisfied":False}])
    assert compare_candidates([c],criteria=[])["candidates"][0]["incompatible_constraints"]==["retain-feature"]


def test_24_no_producer_interface_means_unavailable():
    assert consult_producer(producer="Sigma",producer_version="unknown")["status"]=="PRODUCER_UNAVAILABLE"


def test_25_agy_contract_shape_is_machine_readable():
    c=candidate("agy")
    assert {"candidate_id","objective","transformation","preserve","expected_effects"}.issubset(c)


def test_26_no_activation_and_invariants():
    c=candidate("never-auto")
    assert c["status"]=="CANDIDATE" and c["authorizing"] is False


def test_27_native_post_rejects_missing_pre_binding_without_allow_fixture(tmp_path):
    import obsidia_kx108_decision_store as decision_store
    result=decision_store.run_and_persist_kx108_post_execution_decision(
        tooling_build_state_kwargs={}, binding_context={}, kx108_pre_decision_record_id="",
        execution_dir=tmp_path / "exec", pre_decision_store_dir=tmp_path / "pre",
        post_decision_store_dir=tmp_path / "post")
    assert result["status"]=="REJECTED"
    assert result["kx108_kernel_call_count"]==0


def test_28_candidate_contract_hash_detects_tampering():
    c=candidate("integrity")
    assert verify_candidate(c)["valid"]
    c["objective"]="silently changed"
    assert verify_candidate(c)["reason"]=="CANDIDATE_HASH_MISMATCH"
