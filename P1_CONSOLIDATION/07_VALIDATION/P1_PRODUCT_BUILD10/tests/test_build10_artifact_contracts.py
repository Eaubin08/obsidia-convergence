import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
OUT = Path(__file__).resolve().parent.parent


def load(name):
    return json.loads((OUT / name).read_text(encoding="utf-8"))


def test_105_canonical_entries_and_99_plus_6_are_individually_present():
    data = load("CONSTITUTION_COVERAGE_MATRIX.json")
    assert data["total_entries"] == 105
    assert data["articles_count"] == 99
    assert data["dispositions_count"] == 6
    assert len({x["canonical_id"] for x in data["entries"]}) == 105
    assert all(x["source_text_segments"] for x in data["entries"])


def test_historical_disposition_statuses_are_not_promoted():
    data = load("CONSTITUTION_COVERAGE_MATRIX.json")
    assert all(x["newly_demonstrated"] is False for x in data["entries"])
    assert all(x["build10_status_change"] == "NONE" for x in data["entries"])
    assert all(x["source_text_hash_verified"] is True for x in data["entries"])
    assert all(x["historical_statuses"]["constitution_implementation_matrix"] for x in data["entries"])
    assert data["formal_proof_count_added"] == 0


def test_constitution_sources_match_canonical_manifest():
    data = load("CONSTITUTION_SOURCE_MANIFEST.json")
    constitution = data["canonical_constitution"]
    assert constitution["manifest_verified"] is True
    assert constitution["ratified"] is False


def test_decision_register_preserves_distinct_d1_d12_states():
    data = load("CONSTITUENT_DECISIONS_REGISTRY.json")
    assert data["count"] == 12
    assert "NO_SEPARATE_CONSTITUENT_ACT_REQUIRED" in data["decisions"][8]["status_in_source"]
    assert "CRYPTOGRAPHICALLY_VALID" in data["decisions"][9]["status_in_source"]
    assert data["D10_D12_authority_activated"] is False
    assert all(x["new_act_or_signature_created_by_BUILD10"] is False for x in data["decisions"])


def test_laws_rules_invariants_have_separate_counters_and_candidate_rules_stay_separate():
    data = load("LAWS_RULES_INVARIANTS_REGISTRY.json")
    assert data["counts"]["structural_laws"] == 3
    assert data["counts"]["native_rules"] == 3
    assert data["counts"]["mathematical_invariants"] == 5
    assert data["counts"]["BUILD07_runtime_invariants"] == 10
    assert len(data["candidate_c132_measurement_rules"]) == 9
    assert "not promoted" in data["separation_note"]


def test_architecture_map_does_not_claim_activation_or_new_jurisdiction():
    data = load("ARCHITECTURAL_JURISDICTION_MAP.json")
    assert len(data["layers"]) == 5
    assert {x["layer_id"] for x in data["layers"]} == {"OS0", "OS1", "OS2", "OS3", "OS4"}
    assert all(x["sources"] for x in data["layers"])
    assert all("authority" in x for x in data["layers"])
    assert "runtime_components" in data
    assert all(x["authority_activated"] is False for x in data["organs"])


def test_prior_build_capability_ids_are_retained():
    registry = load("P1_NATIVE_CAPABILITY_REGISTRY.json")
    ids = {x["id"] for x in registry["capabilities"]}
    assert "PRE_KX108_POST_BINDER_END_TO_END" in ids
    assert "MISSION_CONTRACT_VALIDATION" in ids
    assert "STRUCTURAL_ANALYSIS" in ids
    assert "ENGINEERING_CONTRACT_V1" in ids
    assert "CONSTITUTIONAL_EVIDENCE_LINKAGE" in ids


def test_non_bypass_report_distinguishes_replayed_and_uncovered_scenarios():
    data = load("CONSTITUTIONAL_NON_BYPASS_REPORT.json")
    assert data.get("suite_level_result") in (None, "PASS")
    assert len([x for x in data["scenarios"] if x["test_refs"]]) < len(data["scenarios"])
    assert any(x["status"] == "NOT_COVERED" for x in data["scenarios"])
    assert all(x["status"] in ("PENDING_REPLAY", "PASS_SUITE_REPLAYED") for x in data["scenarios"] if x["test_refs"])


def test_integrated_demonstrator_keeps_native_authority_holds():
    data = load("FULL_PRODUCT_DEMONSTRATOR_REPORT.json")
    assert data["client_real_effect"] is False
    assert data["key_results"]["native_preconditions"]["C132"] == "HOLD_MEASUREMENT_NOT_AUTHENTICATED"
    assert data["key_results"]["authorization"] == "NOT_GRANTED"
    assert data["key_results"]["integration"] == "NOT_APPLIED"
    assert data["invocations"]["PRE"] is False
    assert data["invocations"]["KX108"] is False
    assert data["invocations"]["POST"] is False
    assert data["invocations"]["Binder"] is False


def test_source_manifest_does_not_claim_absent_documents_as_present():
    data = load("CONSTITUTION_SOURCE_MANIFEST.json")
    absent = {x["path"]: x["status"] for x in data["absent_or_unavailable_named_sources"]}
    assert absent["PRODUCT_1_GOVERNANCE_DEFINITION.md"] == "NOT_FOUND_BY_EXACT_NAME_IN_WORKTREE"
    assert absent["PRODUCT_1_PERIMETRE_FONCTIONNEL_COMMERCIAL_2026-12-09.md"] == "NOT_FOUND_BY_EXACT_NAME_IN_WORKTREE"


def test_current_head_and_invariants_are_recorded_without_activation():
    data = load("FINAL_RECEIPT_BUILD10.json")
    assert data["invariants"]["KX108_ONLY"] is True
    assert data["invariants"]["CONSTITUTION_MUTATION"] is False
    assert data["invariants"]["NO_CLIENT_REAL_EFFECT"] is True
    assert data["invariants"]["FREEZE"] == "HOLD"
    assert data["authorizations"]["execution"] == "NOT_GRANTED"
