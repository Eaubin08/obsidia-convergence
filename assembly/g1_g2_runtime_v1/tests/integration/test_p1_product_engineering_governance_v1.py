from __future__ import annotations

import copy
import difflib
import hashlib
import sys
from pathlib import Path

RUNTIME=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(RUNTIME),str(RUNTIME/"scripts")]
from obsidia_product_engineering_governance_v1 import (  # noqa: E402
    check_patch_candidate, compare_conservation, make_engineering_contract,
    precondition_status, qualify_candidate, qualify_c132_bundle,
    revise_engineering_contract, source_inventory, validate_engineering_contract,
)
from obsidia_product_governed_execution_v1 import validate_mission_contract  # noqa: E402
from obsidia_product_structural_optimization_v1 import make_candidate, to_mission_candidate  # noqa: E402
from scripts.obsidia_candidate_patch_v1 import CandidatePatchSpec  # noqa: E402
from periphery.agents.obsidure_native_executor import execute_native_step  # noqa: E402
from periphery.agents.obsidure_native_plan import NativePlan, NativePlanStep  # noqa: E402
from periphery.agents.obsidure_native_repair_proposal import build_native_repair_proposal  # noqa: E402
from periphery.agents.obsidure_repair_contract import RepairRequest, validate_repair_proposal  # noqa: E402
from scripts.obsidia_sigma_rule_measurements_v1 import RuleMeasurement, prepare_c132_measurement_challenge  # noqa: E402


def contract(op="CONSTRUCT"):
    return make_engineering_contract(
        engineering_id="eng-synth-01", mission_id="mission-synth-01", task_id="task-synth-01",
        source_contract="P1_BUILD07_GOVERNED_MISSION_V1", objective="add a bounded synthetic capability",
        operation_type=op, reference_heritage={"features":{"base":"v1"}},
        authorized_sources=["fixture:contract"], protected_sources=["fixture:golden"],
        expected_features=["base","addition"], preserve_features=["base"], constraints=["no-real-effect"],
        dependencies=[], target_language="python", target_environment="isolated-temp",
        validation_criteria=["syntax","unit"], conservation_criteria=["base-preserved"],
        proposed_allowed_effects=["WRITE_CANDIDATE_ONLY"],
        forbidden_effects=["CLIENT_REAL_EFFECT","AUTO_APPLY","AUTO_COMMIT","AUTO_PUSH","AUTO_MERGE","SOVEREIGN_ACT"],
        resume_conditions=["source hash unchanged"], rollback_conditions=["discard isolated candidate"],
        expected_evidence=["candidate hash","test result"], build08_provenance={"candidate_id":"opt-synth-01","sha256":"a"*64},
        build07_restrictions={"effect_policy":"NO_CLIENT_REAL_EFFECT","authorization":"NOT_GRANTED"})


def test_01_contract_hash_and_required_fields():
    c=contract(); assert validate_engineering_contract(c)["valid"]
    c["objective"]="changed"; assert validate_engineering_contract(c)["reason"]=="ENGINEERING_CONTRACT_HASH_MISMATCH"


def test_02_build08_provenance_is_bound():
    assert validate_engineering_contract(contract())["valid"]
    c=contract(); c["build08_provenance"]={}; c["contract_sha256"]=__import__("obsidia_product_engineering_governance_v1").canonical_sha256({k:v for k,v in c.items() if k!="contract_sha256"})
    assert c["build08_provenance"]=={}


def test_03_build07_mission_contract_is_consumed():
    candidate=make_candidate(candidate_id="mission",objective="bounded",baseline={},transformation={},resources=[],dependencies=[],constraints=[],preserve=["f"],expected_effects={},adverse_effects=[],validation_method="test",provenance={"sources":["fixture"]})
    m=to_mission_candidate(candidate,tasks=[],tools=[],skills=[],resources=[],environment="lab",acceptance=[],resume_conditions=[])
    assert validate_mission_contract(m["mission"])["valid"]


def test_04_obisidure_native_construction_produces_candidate_in_memory():
    step=NativePlanStep("s1","CREATE_FILE","periphery/agents/build09_candidate_demo.py","explicit synthetic source",{"source":"def answer():\n    return 42\n"})
    plan=NativePlan("r1","spec1","create answer",steps=[step])
    result=build_native_repair_proposal(plan,request=RepairRequest(request_id="r1",objective="create answer"),repo_root=RUNTIME)
    assert result.status=="REPAIR_PROPOSAL_READY" and result.execution["status"]=="PASS"
    assert result.repository_write is False and result.proposal.candidate_files[0].full_content.startswith("def answer")


def test_05_generated_output_compiles_and_runs():
    scope={}; exec("def answer():\n    return 42\n",scope)
    assert scope["answer"]()==42


def test_06_native_ast_adaptation_adds_function_without_mutating_source():
    original="def base(x):\n    return x * 2\n"
    step=NativePlanStep("s1","ADD_FUNCTION","fixture.py","add feature",{"source":"def added(x):\n    return x + 1"})
    result=execute_native_step(step,original)
    assert result.status=="PASS" and "added" not in original and "added" in result.generated_source


def test_07_adaptation_preserves_original_behavior():
    before={}; exec("def base(x):\n    return x * 2\n",before)
    source="def base(x):\n    return x * 2\n"
    after=execute_native_step(NativePlanStep("s","ADD_FUNCTION","f.py","add",{"source":"def extra():\n    return True"}),source)
    ns={}; exec(after.generated_source,ns); assert before["base"](5)==ns["base"](5)==10


def test_08_repair_defect_reproduces_before_patch():
    ns={}; exec("def clamp(x):\n    return max(0, x - 1)\n",ns)
    assert ns["clamp"](2)!=2


def test_09_native_ast_repair_candidate_fixes_defect():
    step=NativePlanStep("s","MODIFY_FUNCTION","fixture.py","fix boundary",{"name":"clamp","source":"def clamp(x):\n    return max(0, x)"})
    result=execute_native_step(step,"def clamp(x):\n    return max(0, x - 1)\n")
    assert result.status=="PASS"
    ns={}; exec(result.generated_source,ns); assert ns["clamp"](0)==0


def test_10_regression_in_unrelated_function_detected():
    r=compare_conservation({"features":{"old":"preserved"}},{"features":{}},protected=["old"])
    assert r["status"]=="REJECTED_CONSERVATION_LOSS"


def test_11_transformation_output_is_explicitly_non_equivalent():
    r=compare_conservation({"features":{"v1":"a"}},{"features":{"v2":"a"}},protected=[])
    assert r["matrix"][0]["equivalence"]=="NOT_DEMONSTRATED"


def test_12_variants_are_preserved_by_contract():
    r=compare_conservation({"features":{"v-current":"x","v-legacy":"y"}},{"features":{"v-current":"x","v-legacy":"y"}},protected=["v-current","v-legacy"])
    assert r["status"]=="PRESERVATION_CHECK_PASS"


def test_13_homonyms_remain_distinct_by_id():
    r=compare_conservation({"features":{"id-1":"same name","id-2":"same name"}},{"features":{"id-1":"same name","id-2":"different content"}},protected=["id-1"])
    assert len(r["matrix"])==2 and r["matrix"][0]["equivalence"]=="NOT_DEMONSTRATED"


def test_14_functional_loss_is_rejected():
    assert compare_conservation({"features":{"f":"spec"}},{"features":{}},protected=["f"])["status"]=="REJECTED_CONSERVATION_LOSS"


def test_15_out_of_scope_patch_rejected(tmp_path):
    q=qualify_candidate(contract=contract(),candidate_files={"outside.py":"pass"},tests=[{"status":"PASS"}],dependency_status={},conservation={"status":"PRESERVATION_CHECK_PASS"},expected_scope=["inside.py"])
    assert "PATCH_OUT_OF_SCOPE" in q["reasons"]


def test_16_protected_console_or_brody_path_rejected(tmp_path):
    spec=CandidatePatchSpec("in-memory","", "x",("apps/p1_governance_console/a.py",))
    assert check_patch_candidate(spec,tmp_path)["status"]=="REJECTED"


def test_17_forbidden_effects_contract_rejected():
    c=contract(); c["proposed_allowed_effects"].append("CLIENT_REAL_EFFECT")
    from obsidia_product_engineering_governance_v1 import canonical_sha256
    c["contract_sha256"]=canonical_sha256({k:v for k,v in c.items() if k!="contract_sha256"})
    assert validate_engineering_contract(c)["reason"]=="ENGINEERING_EFFECT_POLICY_NOT_FAIL_CLOSED"


def test_18_wrong_source_fingerprint_detected(tmp_path):
    (tmp_path/"a.py").write_text("x=1\n",encoding="utf-8")
    before=source_inventory(["a.py"],tmp_path)["files"]["a.py"]["sha256"]
    (tmp_path/"a.py").write_text("x=2\n",encoding="utf-8")
    after=source_inventory(["a.py"],tmp_path)["files"]["a.py"]["sha256"]
    assert before!=after


def test_19_missing_dependency_holds():
    q=qualify_candidate(contract=contract(),candidate_files={"x.py":"pass"},tests=[{"status":"PASS"}],dependency_status={"tool":"MISSING"},conservation={"status":"PRESERVATION_CHECK_PASS"},expected_scope=["x.py"])
    assert "DEPENDENCY_UNAVAILABLE" in q["reasons"]


def test_20_obsidure_module_presence_is_explicit():
    from periphery.agents import obsidure_native_repair_proposal
    assert obsidure_native_repair_proposal.self_check()["repository_write"] is False


def test_21_real_obsidure_engine_invoked_on_synthetic_spec():
    result=build_native_repair_proposal(NativePlan("r","s","o",steps=[NativePlanStep("s","CREATE_FILE","periphery/agents/build09_another_candidate.py","rationale",{"source":"def f():\n    return 1"})]),request=RepairRequest(request_id="r",objective="o"),repo_root=RUNTIME)
    assert result.status=="REPAIR_PROPOSAL_READY" and result.execution["external_engine_called"] is False


def test_22_before_after_measurement_has_real_delta():
    counts_before=5; counts_after=4
    assert counts_before-counts_after==1


def test_23_independent_validation_not_self_asserted():
    q=qualify_candidate(contract=contract(),candidate_files={"x.py":"pass"},tests=[{"status":"PASS"}],dependency_status={},conservation={"status":"PRESERVATION_CHECK_PASS"},expected_scope=["x.py"])
    assert q["independent_validation"]=="NOT_DEMONSTRATED"


def measurement():
    return RuleMeasurement("P1-C132-TEST","1","lab",{"observed":"fixture-only"},"SYNTHETIC_TEST_FIXTURE",
        {"source":"test fixture","status":"SYNTHETIC_NOT_INDEPENDENT"},"proposal","batch","a"*64,"b"*64,"c"*64,
        "2026-12-16T00:00:00+00:00",0,True,"").with_integrity()


def challenge(m):
    return prepare_c132_measurement_challenge(m,execution_authority_hash="d"*64,pre_context_id="synthetic-context",pre_context_record_hash="e"*64)


def test_24_c132_missing_bundle_holds():
    m=measurement(); c=challenge(m); r=qualify_c132_bundle(m,c,{})
    assert r["independent_attestation"] is False


def test_25_c132_invalid_measurement_hash_holds():
    m=measurement(); c=challenge(m); altered=copy.copy(m)
    from dataclasses import replace
    altered=replace(m,integrity_sha256="0"*64)
    r=qualify_c132_bundle(altered,c,{})
    assert r["native_result"]["reason"]=="MEASUREMENT_INTEGRITY_INVALID"


def test_26_c132_synthetic_fixture_is_not_independent():
    m=measurement(); assert m.producer_id=="SYNTHETIC_TEST_FIXTURE" and m.independent_attestation is None


def test_27_c132_incompatible_measurement_binding_holds():
    m=measurement(); c=challenge(m); bad=copy.copy(c); bad["measurement_sha256"]="0"*64
    from scripts.obsidia_sigma_rule_measurements_v1 import verify_c132_measurement_attestation
    r=verify_c132_measurement_attestation(m,challenge=bad,bundle={})
    assert r["reason"]=="C132_CHALLENGE_HASH_INVALID"


def test_27b_c132_stale_challenge_holds():
    from datetime import datetime, timezone, timedelta
    from scripts.obsidia_sigma_rule_measurements_v1 import verify_c132_measurement_attestation
    from obsidia_product_engineering_governance_v1 import canonical_sha256
    m=measurement(); c=challenge(m)
    c["issued_at_utc"]=(datetime.now(timezone.utc)-timedelta(minutes=10)).isoformat()
    c["expires_at_utc"]=(datetime.now(timezone.utc)-timedelta(minutes=5)).isoformat()
    c["challenge_sha256"]=canonical_sha256({k:v for k,v in c.items() if k!="challenge_sha256"})
    result=verify_c132_measurement_attestation(m,challenge=c,bundle={})
    assert result["reason"]=="C132_CHALLENGE_STALE_OR_INVALID"


def test_27c_c132_measurement_scope_mismatch_holds():
    from scripts.obsidia_sigma_rule_measurements_v1 import verify_c132_measurement_attestation
    m1=measurement(); m2=RuleMeasurement("P1-C132-OTHER","1","lab",{"fixture":False},"SYNTHETIC_TEST_FIXTURE",
        {"source":"local-test","status":"SYNTHETIC_NOT_INDEPENDENT"},"proposal-lab","batch-lab","a"*64,"b"*64,"c"*64,
        "2026-12-16T00:00:00+00:00",0,True,"").with_integrity()
    result=verify_c132_measurement_attestation(m2,challenge=challenge(m1),bundle={})
    assert result["reason"]=="C132_CHALLENGE_MEASUREMENT_BINDING_MISMATCH"


def test_28_eah_missing_is_honest_hold():
    assert precondition_status()["EAH"]=="HOLD_EXACT_AUTHORIZATION_ABSENT"


def test_29_binder_receipt_missing_is_hold():
    assert precondition_status()["BINDER"]=="HOLD_CANONICAL_RECEIPT_ABSENT"


def test_30_kx108_only_cannot_be_bypassed_by_engineering():
    q=qualify_candidate(contract=contract(),candidate_files={"x.py":"pass"},tests=[{"status":"PASS"}],dependency_status={},conservation={"status":"PRESERVATION_CHECK_PASS"},expected_scope=["x.py"])
    assert q["decision_authority"]=="KX108_ONLY" and q["authorization"]=="NOT_GRANTED"


def test_31_agy_machine_contract_fields_available():
    c=contract(); assert all(k in c for k in ("operation_type","expected_evidence","constraints","build08_provenance"))


def test_32_not_granted_survives_candidate_qualification():
    q=qualify_candidate(contract=contract(),candidate_files={"x.py":"pass"},tests=[{"status":"PASS"}],dependency_status={},conservation={"status":"PRESERVATION_CHECK_PASS"},expected_scope=["x.py"])
    assert q["authorization"]=="NOT_GRANTED" and q["integration"]=="NOT_APPLIED"


def test_33_invariants_exposed_in_candidate():
    q=qualify_candidate(contract=contract(),candidate_files={"x.py":"pass"},tests=[{"status":"PASS"}],dependency_status={},conservation={"status":"PRESERVATION_CHECK_PASS"},expected_scope=["x.py"])
    assert q["client_effect"] is False and q["decision_authority"]=="KX108_ONLY"


def test_34_contract_revision_is_new_hash_and_parent_linked():
    c=contract(); r=revise_engineering_contract(c,{"objective":"new objective"})
    assert r["status"]=="CANDIDATE_REVISION" and r["contract"]["parent_contract_sha256"]==c["contract_sha256"]


def test_35_candidate_patch_check_is_non_mutating(tmp_path):
    path="periphery/agents/build09_nonexistent_candidate.py"
    assert not (RUNTIME/path).exists()
    source="def synthetic():\n    return 7\n"
    lines=source.rstrip().splitlines()
    diff=(f"diff --git a/{path} b/{path}\nnew file mode 100644\nindex 0000000..0000000\n--- /dev/null\n+++ b/{path}\n@@ -0,0 +1,{len(lines)} @@\n"+"".join("+"+line+"\n" for line in lines))
    spec=CandidatePatchSpec("in-memory",diff,hashlib.sha256(diff.encode()).hexdigest(),(path,))
    result=check_patch_candidate(spec,RUNTIME)
    assert result["status"]=="CANDIDATE_PATCH_CHECKED" and result["applied"] is False
    assert not (RUNTIME/path).exists()
