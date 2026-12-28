from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

from apps.obsidia_api.brody_desired_state_planner import DesiredTargetState
from periphery.agents.obsidure_repair_contract import RepairRequest
from scripts.obsidia_governed_build_convergence_v1 import evaluate_native_update
from scripts.obsidia_governed_build_convergence_v1 import canonical_repository_target, runtime_relative_target
from scripts.obsidia_tooling_build_rule_candidates_v1 import (
    build_tooling_build_qualification_dossier,
    evaluate_atomic_tooling_build_candidates,
    evaluate_tooling_build_candidates,
)
from sigma.contracts import RULE_CONTRACT_REGISTRY, ToolingBuildState
from sigma.protocols import run_tooling_build_pipeline


def test_nested_runtime_target_maps_to_one_git_relative_spelling():
    runtime_root = Path(__file__).resolve().parents[2]
    git_root, canonical = canonical_repository_target(
        runtime_root, "tests/integration/test_export_k1_missing_deps_stdlib_v1.py"
    )
    assert git_root == runtime_root.parents[1]
    assert canonical == (
        "assembly/g1_g2_runtime_v1/tests/integration/"
        "test_export_k1_missing_deps_stdlib_v1.py"
    )
    assert runtime_relative_target(git_root, canonical) == (
        "tests/integration/test_export_k1_missing_deps_stdlib_v1.py"
    )


def _init_isolated_repo(root: Path, target: str) -> None:
    commands = [
        ["git", "init", "-b", "repair/native-update-isolated"],
        ["git", "-c", "user.name=Isolated Test", "-c", "user.email=isolated@example.invalid", "add", target],
        ["git", "-c", "user.name=Isolated Test", "-c", "user.email=isolated@example.invalid", "commit", "-m", "isolated fixture"],
    ]
    for command in commands:
        subprocess.run(command, cwd=root, check=True, capture_output=True, timeout=20)


def test_native_brody_obsidure_update_reaches_sigma_and_pre_without_target_write(tmp_path: Path, monkeypatch):
    target_path = "periphery/existing_native_probe.py"
    target = tmp_path / target_path
    target.parent.mkdir(parents=True)
    original = (
        "class Calibrator:\r\n"
        "    def calibrate(self, value: str) -> str:\r\n"
        "        return \"OLD\"\r\n"
    )
    target.write_bytes(original.encode("utf-8"))
    original_sha = hashlib.sha256(target.read_bytes()).hexdigest()
    _init_isolated_repo(tmp_path, target_path)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "LocalAppData"))

    request = RepairRequest(
        origin="BRODY",
        objective="Set Calibrator.calibrate to return NEW in the bounded update fixture",
        failure_mode="SEMANTIC_REPAIR_REQUIRED",
        repo_targets=[target_path],
        summary="Explicit structured desired-state update",
    )
    desired = DesiredTargetState(
        path=target_path,
        classes=[{
            "name": "Calibrator",
            "methods": [{
                "name": "calibrate",
                "args": [{"name": "self", "annotation": ""}, {"name": "value", "annotation": "str"}],
                "returns": "str",
                "body": [{"kind": "RETURN", "expr": {"kind": "CONSTANT", "value": "NEW"}}],
            }],
        }],
    )

    result = evaluate_native_update(
        repair_request=request,
        desired_state=desired,
        repo_root=tmp_path,
        session_id="isolated-native-update-test",
    )

    native = result["obsidure_native"]
    pre = result["kx108_pre"]
    assert native["native_build_status"] == "REPAIR_PROPOSAL_READY"
    assert native["semantic_operations"] == ["MODIFY_METHOD"]
    assert native["native_primitives"] == ["MODIFY_METHOD"]
    assert native["target_pre_sha256"] == original_sha
    assert result["candidate_check"] == "PASS"
    assert result["operations"] == {target_path: "UPDATE"}
    assert result["candidate_files"] == [target_path]
    assert hashlib.sha256(result["candidate_patch"]["text"].encode()).hexdigest() == result["candidate_patch"]["sha256"]
    assert result["sigma"]["vote_count"] == 4
    # A standalone temporary repo has no registered main worktree, so native
    # isolation evidence correctly makes the active Guard fail closed.
    assert result["sigma"]["guard_gate_observed"] == "BLOCK"
    assert result["sigma"]["tooling_build_rule_candidates"]["sovereign_allow"] is False
    assert pre["native_entrypoint_called"] is True
    assert pre["native_result"]["reason"] == "PRE_BINDING_CONTEXT_FIELD_MISSING:approval_id"
    sigma_pre_dossier = json.loads(Path(pre["sigma_qualification_dossier_path"]).read_text(encoding="utf-8"))
    assert sigma_pre_dossier["native_rule_measurement_channel"]["status"] == "NOT_PROVIDED"
    assert sigma_pre_dossier["native_rule_measurement_channel"]["consumer_boundary"] == (
        "PRE_DOSSIER_TRACE_ONLY_NOT_A_KX108_KERNEL_INPUT"
    )
    assert pre["approval_request"]["status"] == "HOLD_PRE_CONTEXT_UNVERIFIED"
    assert pre["approval_request"]["interactive_command"] is None
    assert pre["writer_invoked"] is False
    assert pre["sovereign_allow"] is False
    assert target.read_bytes() == original.encode("utf-8")


def test_tooling_build_candidates_hold_unknowns_block_violations_and_never_authorize():
    unknown = ToolingBuildState(
        approved_scope=["periphery/x.py"], protected_scope_status="CLEAN",
        tests_results="UNKNOWN", gates_results="UNKNOWN", human_approval_status="UNKNOWN",
        base_sha="a" * 40, manifest_hash="b" * 64, diff_hash="c" * 64,
        worktree_isolated=True, branch_isolated=True, obsidure_status="CLEAN",
        decision_authority="KX108_ONLY",
    )
    held = evaluate_tooling_build_candidates(unknown)
    assert held["status"] == "CANDIDATE_HOLD"
    assert held["sovereign_allow"] is False

    clean = ToolingBuildState(
        approved_scope=["periphery/x.py"], protected_scope_status="CLEAN",
        tests_results="PASS", gates_results="PASS", human_approval_status="APPROVED",
        base_sha="a" * 40, manifest_hash="b" * 64, diff_hash="c" * 64,
        worktree_isolated=True, branch_isolated=True, obsidure_status="CLEAN",
        decision_authority="KX108_ONLY", commit_status="NOT_COMMITTED",
        push_status="NOT_PUSHED", merge_status="NOT_MERGED",
    )
    review = evaluate_tooling_build_candidates(clean)
    assert review["status"] == "CANDIDATE_REVIEW_READY"
    assert review["sovereign_allow"] is False
    # Candidate readiness does not change the active guard's ruleless refusal.
    active_gate = run_tooling_build_pipeline(clean).x108_gate
    assert getattr(active_gate, "value", active_gate) == "HOLD"

    violation = ToolingBuildState(
        approved_scope=["periphery/x.py"], protected_scope_status="VIOLATED",
        tests_results="PASS", gates_results="PASS", human_approval_status="APPROVED",
        base_sha="a" * 40, manifest_hash="b" * 64, diff_hash="c" * 64,
        worktree_isolated=True, branch_isolated=True, obsidure_status="CLEAN",
        decision_authority="KX108_ONLY", commit_status="COMMITTED",
    )
    blocked = evaluate_tooling_build_candidates(violation)
    assert blocked["status"] == "CANDIDATE_BLOCK"
    assert blocked["sovereign_allow"] is False


def test_session_candidate_matches_native_session_integrity_contract():
    state = ToolingBuildState(
        approved_scope=["assembly/g1_g2_runtime_v1/tests/example.py"],
        protected_scope_status="CLEAN", tests_results="PASS", gates_results="HOLD",
        human_approval_status="APPROVED", base_sha="a" * 40,
        manifest_hash="b" * 64, diff_hash="", worktree_isolated=True,
        branch_isolated=True, obsidure_status="REPAIR_PROPOSAL_READY",
        decision_authority="KX108_ONLY", commit_status="NOT_COMMITTED",
        push_status="NOT_PUSHED", merge_status="NOT_MERGED",
    )
    result = evaluate_tooling_build_candidates(state)
    by_id = {item["rule_id"]: item for item in result["rule_results"]}
    # SessionIntegrityAgent's real native contract does not require the
    # unrelated diff_hash/Obsidure labels; its PRE adapter verifies these
    # exact session bindings. A HOLD gate still keeps TestGate in HOLD.
    assert by_id["CAND_TB_SESSION_INTEGRITY_V1"]["status"] == "CANDIDATE_PASS"
    assert by_id["CAND_TB_TEST_GATE_V1"]["status"] == "HOLD"


def test_sigma_qualification_packet_stays_outside_active_registry():
    before = dict(RULE_CONTRACT_REGISTRY)
    dossier = build_tooling_build_qualification_dossier()
    assert dossier["status"] == "CANDIDATE_NOT_QUALIFIED_OR_PROMOTED"
    assert len(dossier["rules"]) == 4
    assert len(dossier["atomic_rules"]) == 9
    assert len(dossier["rule_registry_candidate_records"]) == 9
    assert all(record["qualification_state"] == "CANDIDATE_ONLY_NOT_REGISTERED"
               and record["canonical_state_established"] is False
               and record["canonical_rule_id"] is None
               for record in dossier["rule_registry_candidate_records"])
    assert all(not rule["registered_in_RULE_CONTRACT_REGISTRY"] for rule in dossier["rules"])
    assert all(rule["registered_in_RULE_CONTRACT_REGISTRY"] is False
               for rule in dossier["atomic_rules"])
    assert all(rule["rule_contract_compatible"] for rule in dossier["atomic_rules"])
    assert dossier["rule_contract_abi_semantic_gap"]["rule_contract_schema_change_needed"] is False
    assert dossier["rule_contract_abi_semantic_gap"]["separate_rule_measurement_channel_required"] is True
    assert "separate rule_measurements list" in dossier["rule_contract_abi_semantic_gap"]["minimum_remaining_integration_change"]
    assert dossier["ruleless_vote_guard_preserved"] is True
    assert dossier["sovereign_allow"] is False
    assert RULE_CONTRACT_REGISTRY == before


def test_tooling_build_aggregate4_counts_domain_agents_and_retains_meta_votes():
    state = ToolingBuildState(
        approved_scope=["assembly/g1_g2_runtime_v1/tests/example.py"],
        protected_scope_status="CLEAN", tests_results="PASS", gates_results="PASS",
        human_approval_status="APPROVED", base_sha="a" * 40,
        manifest_hash="b" * 64, diff_hash="c" * 64,
        worktree_isolated=True, branch_isolated=True, obsidure_status="CLEAN",
        decision_authority="KX108_ONLY", commit_status="NOT_COMMITTED",
        push_status="NOT_PUSHED", merge_status="NOT_MERGED",
    )
    decision = run_tooling_build_pipeline(state)
    raw = decision.raw_engine
    consensus = raw["consensus"]
    assert raw["vote_count"] == 14
    assert len(raw["agent_vote_details"]) == 14
    assert sum(v["domain"] == "tooling_build" for v in raw["agent_vote_details"]) == 4
    assert len(raw["proof_surface_agent_vote_details"]) == 4
    assert len(raw["non_proof_participant_details"]) == 10
    assert consensus["voters_expected"] == consensus["voters_observed"] == 4
    assert consensus["formal_result_status"] == "APPLIED_EXACTLY_4_VOTERS"
    assert getattr(decision.x108_gate, "value", decision.x108_gate) == "HOLD"
    assert decision.reason_code == "RULELESS_VOTE_CANNOT_AUTHORIZE"
