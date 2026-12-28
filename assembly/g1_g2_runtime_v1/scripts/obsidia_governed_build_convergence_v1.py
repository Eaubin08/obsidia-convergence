"""Convergence entrypoint for native Obsidure proposals -> Sigma -> KX108 PRE.

This module prepares and validates handoffs only. Sigma is advisory. KX108 PRE
uses the native decision-store entrypoint with persisted execution artifacts.
No approval is created, and no writer or POST operation is invoked here.
"""
from __future__ import annotations

import hashlib
import argparse
import json
import difflib
import contextlib
import io
import os
import re
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

RUNTIME_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_ROOT = RUNTIME_ROOT / "scripts"
for _import_root in (RUNTIME_ROOT, SCRIPTS_ROOT):
    if str(_import_root) not in sys.path:
        sys.path.insert(0, str(_import_root))

from scripts.obsidia_candidate_patch_v1 import (  # noqa: E402
    CandidatePatchSpec,
    _parse_candidate_patch_add_files,
    bind_candidate_to_objective,
    check_candidate_patch,
    load_candidate_patch_file,
)
from sigma.contracts import ToolingBuildState  # noqa: E402
from sigma.domains.tooling_build_agents import build_tooling_build_agents  # noqa: E402
from sigma.protocols import run_tooling_build_pipeline  # noqa: E402
from scripts.obsidia_build import is_protected  # noqa: E402


def _git(root: Path, *args: str) -> str:
    import subprocess

    result = subprocess.run(
        ["git", *args], cwd=root, capture_output=True, text=True, timeout=15
    )
    if result.returncode:
        raise RuntimeError(f"GIT_READ_FAILED:{args[0]}:{result.stderr.strip()[:300]}")
    return result.stdout.strip()


def canonical_repository_target(
    repo_root: str | Path, target_path: str,
) -> tuple[Path, str]:
    """Return the actual Git worktree root and one canonical repo-relative path.

    Callers often start in the nested portable runtime while PRE and execution
    contracts are anchored to the enclosing registered Git worktree. Preserve
    paths already rooted at the Git checkout and prefix runtime-local paths
    exactly once. CandidatePatchSpec, ledger child, PEC, and scope then share
    the same spelling.
    """
    supplied_root = Path(repo_root).resolve()
    git_root = Path(_git(supplied_root, "rev-parse", "--show-toplevel")).resolve()
    raw = str(target_path or "").replace("\\", "/")
    if not raw or raw.startswith("/") or "\\" in str(target_path):
        raise ValueError("NATIVE_TARGET_PATH_NOT_CANONICAL_RELATIVE")
    parts = Path(raw).parts
    if any(part in ("", ".", "..") for part in parts) or ":" in raw:
        raise ValueError("NATIVE_TARGET_PATH_TRAVERSAL")
    normalized = Path(*parts).as_posix()
    try:
        runtime_prefix = supplied_root.relative_to(git_root).as_posix()
    except ValueError as exc:
        raise ValueError("RUNTIME_ROOT_OUTSIDE_GIT_WORKTREE") from exc
    if runtime_prefix == ".":
        build_git_root = Path(_git(RUNTIME_ROOT, "rev-parse", "--show-toplevel")).resolve()
        try:
            runtime_prefix = RUNTIME_ROOT.resolve().relative_to(build_git_root).as_posix()
        except ValueError:
            runtime_prefix = "."
        if runtime_prefix != "." and not (git_root / runtime_prefix).is_dir():
            runtime_prefix = "."
    if runtime_prefix != "." and normalized != runtime_prefix and not normalized.startswith(runtime_prefix + "/"):
        direct = git_root / normalized
        nested = git_root / runtime_prefix / normalized
        if supplied_root != git_root or nested.exists() or not direct.exists():
            normalized = f"{runtime_prefix}/{normalized}"
    return git_root, normalized


def runtime_relative_target(repo_root: str | Path, canonical_path: str) -> str:
    """Map a canonical Git-root path back into the native runtime namespace."""
    root = Path(repo_root).resolve()
    build_git_root = Path(_git(RUNTIME_ROOT, "rev-parse", "--show-toplevel")).resolve()
    try:
        prefix = RUNTIME_ROOT.resolve().relative_to(build_git_root).as_posix()
    except ValueError:
        return canonical_path
    if (root / prefix).is_dir() and canonical_path.startswith(prefix + "/"):
        return canonical_path[len(prefix) + 1:]
    return canonical_path


def native_runtime_root(repo_root: str | Path) -> Path:
    root = Path(repo_root).resolve()
    build_git_root = Path(_git(RUNTIME_ROOT, "rev-parse", "--show-toplevel")).resolve()
    try:
        prefix = RUNTIME_ROOT.resolve().relative_to(build_git_root)
    except ValueError:
        return root
    nested = root / prefix
    return nested if nested.is_dir() else root


def _is_protected_canonical(path: str, repo_root: str | Path) -> bool:
    native_path = runtime_relative_target(repo_root, path)
    return is_protected(path) or is_protected(native_path)


def candidate_to_tooling_state(
    spec: CandidatePatchSpec,
    *,
    objective: str,
    repo_root: str | Path,
    session_id: str,
    execution_worktree_path: str | Path | None = None,
    human_approval_status: str = "UNKNOWN",
) -> tuple[ToolingBuildState, dict[str, Any]]:
    """Bind exact patch bytes and declared scope into the real Sigma contract."""
    root = Path(repo_root).resolve()
    observed_root = Path(execution_worktree_path).resolve() if execution_worktree_path else root
    check_ok, check_message = check_candidate_patch(spec, root)
    protected_files = [path for path in spec.files if _is_protected_canonical(path, root)]
    add_files = _parse_candidate_patch_add_files(spec.text)
    pre_hashes: dict[str, str | None] = {}
    operations: dict[str, str] = {}
    for rel in spec.files:
        target = (root / rel).resolve()
        try:
            target.relative_to(root)
        except ValueError as exc:
            raise ValueError(f"CANDIDATE_ESCAPES_REPO:{rel}") from exc
        pre_hashes[rel] = hashlib.sha256(target.read_bytes()).hexdigest() if target.is_file() else None
        operations[rel] = "CREATE" if rel in add_files else "UPDATE"
    base_sha = _git(observed_root, "rev-parse", "HEAD")
    branch_name = _git(observed_root, "rev-parse", "--abbrev-ref", "HEAD")
    isolation_evidence: list[dict[str, Any]] = []
    try:
        from scripts import obsidia_pre_execution_context as pre_context_contract
        worktrees = pre_context_contract._parse_worktree_list_porcelain(
            _git(observed_root, "worktree", "list", "--porcelain")
        )
        exec_path = observed_root
        main_entry = next((item for item in worktrees
                           if Path(item["worktree"]).resolve() == root), None)
        if main_entry is None and observed_root == root:
            main_entry = next((item for item in worktrees
                               if Path(item["worktree"]).resolve() != exec_path), None)
        if main_entry is None:
            isolation_evidence.append({"status": "ISOLATION_NOT_VERIFIED", "reason": "MAIN_WORKTREE_NOT_REGISTERED"})
        else:
            for rel in spec.files:
                observed_target = observed_root / rel
                target_sha = hashlib.sha256(observed_target.read_bytes()).hexdigest() if observed_target.is_file() else None
                if target_sha != pre_hashes.get(rel):
                    isolation_evidence.append({"status": "ISOLATION_NOT_VERIFIED",
                        "reason": "TARGET_PRE_FINGERPRINT_MISMATCH_BETWEEN_BUILD_AND_EXECUTION",
                        "target_path": rel})
                    continue
                if target_sha is None:
                    isolation_evidence.append({"status": "ISOLATION_NOT_VERIFIED", "reason": "TARGET_PRE_FINGERPRINT_UNAVAILABLE", "target_path": rel})
                    continue
                isolation_evidence.append(pre_context_contract.derive_isolation_evidence(
                    execution_worktree_path=exec_path,
                    branch_name=branch_name,
                    base_sha=base_sha,
                    target_path=rel,
                    target_pre_sha256=target_sha,
                    main_worktree_path=Path(main_entry["worktree"]),
                ))
    except Exception as exc:
        isolation_evidence.append({"status": "ISOLATION_NOT_VERIFIED", "reason": f"ISOLATION_EVIDENCE_ERROR:{type(exc).__name__}:{exc}"})
    isolation_verified = bool(isolation_evidence) and all(
        item.get("status") == "ISOLATION_VERIFIED" for item in isolation_evidence
    )
    manifest = json.dumps(
        {"files": list(spec.files), "sha256": spec.sha256, "mode": spec.mode},
        sort_keys=True,
        separators=(",", ":"),
    )
    state = ToolingBuildState(
        session_id=session_id,
        objective=bind_candidate_to_objective(objective, spec),
        base_sha=base_sha,
        manifest_hash=hashlib.sha256(manifest.encode("utf-8")).hexdigest(),
        diff_hash=spec.sha256,
        approved_scope=list(spec.files),
        actual_touched_files=[],
        new_files=[],
        deleted_files=[],
        protected_scope_status=(
            "VIOLATED" if protected_files else ("CLEAN" if check_ok else "UNKNOWN")
        ),
        human_approval_status=human_approval_status,
        obsidure_status="UNKNOWN",
        worktree_isolated=isolation_verified,
        branch_isolated=isolation_verified,
        auto_commit_disabled=True,
        auto_push_disabled=True,
        auto_merge_disabled=True,
        tests_results="UNKNOWN",
        gates_results="UNKNOWN",
        first_failure="" if check_ok else f"CANDIDATE_PATCH_CHECK:{check_message}",
        commit_status="NOT_COMMITTED",
        push_status="NOT_PUSHED",
        merge_status="NOT_MERGED",
        unknowns=[] if check_ok else ["CANDIDATE_PATCH_CHECK_FAILED"],
        risk_flags=["CANDIDATE_PATCH_UNAPPLIED"],
        decision_authority="KX108_ONLY",
    )
    binding = {
        "proposal_id": hashlib.sha256(
            f"{session_id}\0{spec.sha256}".encode("utf-8")
        ).hexdigest()[:24],
        "batch_id": session_id,
        "lot_id": hashlib.sha256(
            f"P1_LOT\0{session_id}\0{spec.sha256}".encode("utf-8")
        ).hexdigest()[:20],
        "session_id": session_id,
        "objective": objective,
        "candidate_patch_sha256": spec.sha256,
        "candidate_files": list(spec.files),
        "declared_files": list(spec.files),
        "operations": operations,
        "pre_sha256": pre_hashes,
        "dependencies": {"status": "NOT_DECLARED_BY_CANDIDATE_CONTRACT"},
        "evidence": {"status": "NOT_DECLARED_BY_CANDIDATE_CONTRACT"},
        "candidate_mode": spec.mode,
        "candidate_check": "PASS" if check_ok else "HOLD",
        "candidate_check_detail": check_message,
        "protected_files": protected_files,
        "base_sha": base_sha,
        "manifest_hash": state.manifest_hash,
        "isolation_evidence": isolation_evidence,
    }
    return state, binding


def evaluate_candidate(
    spec: CandidatePatchSpec,
    *,
    objective: str,
    repo_root: str | Path,
    session_id: str,
    execution_worktree_path: str | Path | None = None,
    human_approval_status: str = "UNKNOWN",
    rule_measurements: list[Any] | None = None,
    expected_measurement_bindings: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Run the four existing Sigma agents and preserve their advisory status."""
    state, binding = candidate_to_tooling_state(
        spec,
        objective=objective,
        repo_root=repo_root,
        session_id=session_id,
        execution_worktree_path=execution_worktree_path,
        human_approval_status=human_approval_status,
    )
    votes = [agent.evaluate(state) for agent in build_tooling_build_agents()]
    envelope = run_tooling_build_pipeline(
        state,
        rule_measurements=rule_measurements,
        expected_measurement_bindings=expected_measurement_bindings,
    )
    from scripts.obsidia_tooling_build_rule_candidates_v1 import (
        build_tooling_build_qualification_dossier,
        evaluate_tooling_build_candidates,
    )

    candidate_rule_evaluation = evaluate_tooling_build_candidates(state)
    qualification_dossier = build_tooling_build_qualification_dossier(
        evidence={
            "session_id": state.session_id,
            "base_sha": state.base_sha,
            "manifest_hash": state.manifest_hash,
            "diff_hash": state.diff_hash,
            "scope": list(state.approved_scope),
            "protected_scope_status": state.protected_scope_status,
            "tests_results": state.tests_results,
            "gates_results": state.gates_results,
            "human_approval_status": state.human_approval_status,
            "worktree_isolated": state.worktree_isolated,
            "branch_isolated": state.branch_isolated,
            "commit_status": state.commit_status,
            "push_status": state.push_status,
            "merge_status": state.merge_status,
        },
        evaluation=candidate_rule_evaluation,
    )
    # Carry Sigma's separate measurement channel into the native PRE dossier
    # for traceability. It remains evidence context only; the KX108 PRE kernel
    # receives its unchanged native evidence contract and makes the verdict.
    import dataclasses as _dataclasses
    measurement_channel = envelope.raw_engine.get("rule_measurement_channel", {})
    qualification_dossier["native_rule_measurement_channel"] = {
        **measurement_channel,
        "measurement_records": [
            _dataclasses.asdict(item) if _dataclasses.is_dataclass(item) else dict(item)
            for item in (rule_measurements or [])
        ],
        "consumer_boundary": "PRE_DOSSIER_TRACE_ONLY_NOT_A_KX108_KERNEL_INPUT",
        "decision_authority": "KX108_ONLY",
        "authorizes_execution": False,
    }

    # Bind the actual candidate action to the existing Sigma/PRE evidence
    # dossier. This is descriptive provenance only: no identity, mandate,
    # approval, or permission is inferred from the agent or patch hashes.
    from scripts.obsidia_constitutional_jurisdiction_v1 import (
        build_action_effect_record,
        minimal_context_view,
        prepare_constitutional_context,
    )
    objective_hash = hashlib.sha256(objective.encode("utf-8")).hexdigest()
    candidate_context = prepare_constitutional_context({
        "actor_ref": "agent:p1_build_candidate_adapter",
        "declared_identity_ref": None,
        "identity_state": "NOT_REQUIRED",
        "identity_evidence_refs": [],
        "function_ref": "function:build_proposal",
        "active_hat_ref": "hat:proposal_only",
        "jurisdiction_ref": "jurisdiction:p1_candidate_build",
        "domain_ref": "domain:tooling_build",
        "requested_action_ref": "action:prepare_patch_candidate",
        "capability_ref": "capability:propose_only",
        "habilitation_ref": None,
        "provenance_ref": f"sha256:{spec.sha256}",
        "information_class": "WORK_PRODUCT",
        "purpose_ref": f"sha256:{objective_hash}",
        "obligation_refs": ["obligation:scope_bounded", "obligation:preserve_kx108"],
        "limit_refs": ["limit:no_approval", "limit:no_execution", "limit:no_writer"],
        "competent_authority_ref": None,
        "evidence_refs": [f"sha256:{spec.sha256}", f"sha256:{state.base_sha}"],
    }, required_scope="TOOLING_BUILD_PROPOSAL")
    candidate_minimal_context = minimal_context_view({
        "actor_ref": candidate_context.get("actor_ref"),
        "active_function": candidate_context.get("function_ref"),
        "jurisdiction_ref": candidate_context.get("jurisdiction_ref"),
        "purpose_ref": candidate_context.get("purpose_ref"),
        "transaction_ref": f"transaction:{session_id}",
    })
    action_effect = build_action_effect_record(
        actor_ref="agent:p1_build_candidate_adapter",
        action_ref=f"action:patch:{spec.sha256}",
        declared_intent_ref=f"intent:sha256:{objective_hash}",
        direct_effect_refs=[f"target:{path}" for path in spec.files],
        indirect_effect_refs=[],
        evidence_refs=[f"sha256:{spec.sha256}", f"sha256:{state.base_sha}"],
        necessity_state="UNKNOWN", proportionality_state="UNASSESSED",
    )
    constitutional_evidence = {
        "context": candidate_context,
        "minimal_context_check": candidate_minimal_context,
        "action_effect_record": action_effect,
        "consumer_boundary": "SIGMA_QUALIFICATION_DOSSIER_AND_PRE_PROVENANCE_ONLY",
        "independent_identity_verified": False,
        "mandate_registered": False,
        "execution_authorized": False,
        "writer_invoked": False,
    }
    qualification_dossier["constitutional_candidate_context"] = constitutional_evidence

    binding["sigma"] = {
        "status": "SIGMA_ADVISORY_ONLY",
        "vote_count": len(votes),
        "agent_ids": [vote.agent_id for vote in votes],
        "proposed_verdicts": [vote.proposed_verdict for vote in votes],
        "guard_gate_observed": getattr(envelope, "x108_gate", "UNKNOWN"),
        "rule_measurement_channel": envelope.raw_engine.get("rule_measurement_channel", {
            "status": "NOT_PROVIDED", "measurement_count": 0,
            "separate_from_agent_votes": True, "authorizes_execution": False,
        }),
        "tooling_build_rule_candidates": candidate_rule_evaluation,
        "tooling_build_rule_qualification_dossier": qualification_dossier,
        "decision_authority": "KX108_ONLY",
        "execution_authorized": False,
    }
    binding["constitutional_evidence"] = constitutional_evidence
    binding["kx108_pre"] = {
        "status": "PRE_CONTEXT_REQUIRED",
        "entrypoint": "scripts.obsidia_governed_execution_driver_v0.run_governed_execution",
        "required": [
            "persisted ExecutionEnvelope",
            "batch_execution_id and child_execution_id",
            "verified PreExecutionContext and exact PRE file hashes",
            "persisted HumanApproval bound to the exact execution authority hash",
            "authenticated KX108 decision store and nonce/freshness checks",
        ],
        "submitted": False,
    }
    binding["writer_post"] = {"status": "PREPARED_NOT_INVOKED", "submitted": False}
    binding["sovereign_allow"] = False
    binding["founder_approval"] = "NOT_SYNTHESIZED"
    return binding


def _prepare_native_pre_dossier(
    *, spec: CandidatePatchSpec, source_path: Path, proposal_id: str,
    proposal_sha256: str, proposal_path: Path, repo_root: Path, session_id: str,
    execution_worktree_path: str | Path | None = None,
    sigma_qualification: dict[str, Any] | None = None,
    constitutional_context_binding: dict[str, Any] | None = None,
    proposal_governance_binding: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Use native ledger, selector, envelope and PRE decision-store contracts.

    The evidence envelope is real and persisted outside the worktree. No
    approval is created. The native PRE entrypoint is called with the exact
    envelope bindings and absent authority evidence, so it must refuse before
    the KX108 kernel and before any decision record can be persisted.
    """
    from scripts import obsidia_batch_execution as execution
    from scripts import obsidia_batch_selector as selector
    from scripts import obsidia_branching_ledger as ledger
    from scripts import obsidia_kx108_decision_store as decision_store
    from scripts import obsidia_pre_execution_context as pre_context_contract
    from scripts import obsidia_test_contract as test_contracts
    from scripts.obsidia_create_pre_contract_v0 import prepare_create_target_pre_evidence

    local_app_data = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    dossier_id = uuid.uuid4().hex
    dossier_root = local_app_data / "Obsidia" / "p1_native_pre" / dossier_id
    ledger_dir = dossier_root / "ledger"
    selector_dir = dossier_root / "selector"
    execution_dir = dossier_root / "execution"
    pre_context_dir = dossier_root / "pre_context"
    decision_dir = dossier_root / "decisions"
    execution_root = Path(execution_worktree_path).resolve() if execution_worktree_path else repo_root.resolve()

    if proposal_governance_binding is not None:
        proposal_binding_review = verify_proposal_governance_binding(
            proposal_governance_binding, proposal_id=proposal_id,
            proposal_sha256=proposal_sha256, candidate_patch_sha256=spec.sha256)
        if proposal_binding_review.get("status") != "LOCAL_INTEGRITY_VERIFIED_CANDIDATE":
            return {"status": "HOLD_PROPOSAL_GOVERNANCE_BINDING_INVALID",
                    "reason": proposal_binding_review.get("reason"),
                    "proposal_governance_binding_valid": False,
                    "execution_authorized": False,
                    "writer_invoked": False}

    sigma_qualification_path = dossier_root / "sigma_tooling_build_qualification.json"
    if sigma_qualification is not None:
        dossier_root.mkdir(parents=True, exist_ok=True)
        sigma_qualification_path.write_text(
            json.dumps(sigma_qualification, indent=2, ensure_ascii=False), encoding="utf-8"
        )

    qualification_binding_path = None
    if constitutional_context_binding is not None:
        # PRE dossier retains the full candidate qualification envelope and
        # its provenance alongside Sigma inputs. This is traceability only;
        # it is explicitly not consumed as KX108 authority or an approval.
        qualification_binding = {
            "schema": "OBSIDIA_PRE_CONTEXTUAL_QUALIFICATION_BINDING_CANDIDATE_V1",
            "binding": constitutional_context_binding,
            "candidate_only": True,
            "authority_recognized": False,
            "execution_authorized": False,
            "consumed_by_kx108": False,
        }
        qualification_binding["binding_sha256"] = hashlib.sha256(json.dumps(
            qualification_binding, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False).encode("utf-8")).hexdigest()
        qualification_binding_path = dossier_root / "constitutional_qualification_binding.json"
        dossier_root.mkdir(parents=True, exist_ok=True)
        qualification_binding_path.write_text(
            json.dumps(qualification_binding, indent=2, ensure_ascii=False), encoding="utf-8")

    governance_binding_path = None
    if proposal_governance_binding is not None:
        # Preserve the proposal-to-context link through PRE. The sidecar is
        # integrity-bound provenance only: it is not issuer authentication,
        # Sigma qualification, a KX108 input decision, or permission.
        governance_binding_path = dossier_root / "proposal_governance_binding.json"
        dossier_root.mkdir(parents=True, exist_ok=True)
        governance_binding_path.write_text(
            json.dumps(proposal_governance_binding, indent=2, ensure_ascii=False),
            encoding="utf-8")

    operation = "CREATE_TARGET_FROM_SOURCE" if spec.files[0] in _parse_candidate_patch_add_files(spec.text) else "UPDATE_TARGET_FROM_SOURCE"
    source_hash = hashlib.sha256(source_path.read_bytes()).hexdigest()
    target_path = spec.files[0]
    create_pre = None
    if operation == "CREATE_TARGET_FROM_SOURCE":
        create_pre = prepare_create_target_pre_evidence(
            worktree_root=repo_root,
            operation_type=operation,
            target_path=target_path,
            source_content_sha256=source_hash,
            is_protected=lambda path: _is_protected_canonical(path, repo_root),
        )

    registered = ledger.register_filesystem_source(
        source_path=source_path,
        target_path=target_path,
        target_domain="tooling_build",
        reason="Obsidure native proposal; PRE-only convergence intake",
        provenance_refs={
            "operation_type": operation,
            "operation_reason": "Native Obsidure proposal consumed by CandidatePatchSpec",
            "obsidure_proposal_id": proposal_id,
            "candidate_patch_sha256": spec.sha256,
            "candidate_source_sha256": source_hash,
        },
        expected_content_sha256=source_hash,
        repo_root=repo_root,
        ledger_dir=ledger_dir,
    )
    entry_id = registered.get("ledger_entry_id")
    if not entry_id:
        return {"status": "HOLD_NATIVE_LEDGER_REGISTRATION", "registration": registered,
                "dossier_root": str(dossier_root), "create_pre": create_pre}

    batch = selector.propose_batch(
        objective=f"Obsidure native PRE intake {session_id}",
        max_batch_size=1,
        ledger_dir=ledger_dir,
        selector_dir=selector_dir,
        candidate_entry_ids=[entry_id],
    )
    if batch.get("status") != selector.BATCH_PROPOSED or int(batch.get("selected_count") or 0) != 1:
        return {"status": "HOLD_NATIVE_BATCH_SELECTION", "registration": registered,
                "batch": batch, "dossier_root": str(dossier_root), "create_pre": create_pre}

    check = test_contracts.build_check(
        check_id="obsidure_candidate_source_compile",
        check_type=test_contracts.CHECK_TYPE_SUBPROCESS,
        argv=[sys.executable, "-m", "py_compile", str(source_path)],
        cwd_policy="REPO_ROOT",
        expected_exit_code=0,
        required=True,
        timeout_seconds=60,
        target_path=target_path,
    )
    contract = test_contracts.build_test_contract(
        contract_id=f"native-{dossier_id}",
        candidate_entry_id=entry_id,
        batch_id=batch["batch_id"],
        target_path=target_path,
        checks=[check],
    )
    verified_pre_context = None
    pre_context_capture: dict[str, Any] = {
        "status": "NOT_CAPTURED",
        "reason": "PRE_CONTEXT_CAPTURE_NOT_ATTEMPTED",
    }
    try:
        worktrees = _git(repo_root, "worktree", "list", "--porcelain")
        entries: list[dict[str, str]] = []
        current: dict[str, str] = {}
        for line in worktrees.splitlines():
            if line.startswith("worktree "):
                if current:
                    entries.append(current)
                current = {"worktree": line[len("worktree "):].strip()}
            elif line.startswith("branch "):
                current["branch"] = line[len("branch "):].replace("refs/heads/", "", 1).strip()
        if current:
            entries.append(current)
        main_entry = next((item for item in entries
                           if Path(item["worktree"]).resolve() == repo_root.resolve()), None)
        if main_entry is None and execution_root == repo_root.resolve():
            main_entry = next((item for item in entries
                               if Path(item["worktree"]).resolve() != execution_root), None)
        target_before = (execution_root / target_path).resolve()
        build_target = (repo_root / target_path).resolve()
        target_pre_sha256 = (
            hashlib.sha256(target_before.read_bytes()).hexdigest()
            if target_before.is_file() and not target_before.is_symlink() and not target_before.is_junction()
            else None
        )
        build_target_sha256 = (
            hashlib.sha256(build_target.read_bytes()).hexdigest()
            if build_target.is_file() and not build_target.is_symlink() and not build_target.is_junction()
            else None
        )
        if operation == "CREATE_TARGET_FROM_SOURCE":
            pre_context_capture = {
                "status": "CREATE_PRE_CONTRACT_REQUIRED",
                "reason": "EXISTING_TARGET_PRE_CONTEXT_DOES_NOT_ATTEST_ABSENCE",
            }
        elif main_entry is None:
            pre_context_capture = {"status": "ISOLATION_NOT_VERIFIED", "reason": "MAIN_WORKTREE_NOT_REGISTERED"}
        elif target_pre_sha256 is None or build_target_sha256 != target_pre_sha256:
            pre_context_capture = {"status": "ISOLATION_NOT_VERIFIED", "reason": "TARGET_PRE_FINGERPRINT_UNAVAILABLE"}
        else:
            base_sha = _git(execution_root, "rev-parse", "HEAD")
            repository_identity = _git(execution_root, "rev-parse", "--show-toplevel")
            test_contract_hash = test_contracts.compute_test_contract_hash(contract)
            isolation_main_root = (repo_root if execution_root != repo_root.resolve()
                                   else Path(main_entry["worktree"]).resolve())
            pre_context_capture = pre_context_contract.create_pre_execution_context(
                execution_worktree_path=execution_root,
                branch_name=_git(execution_root, "rev-parse", "--abbrev-ref", "HEAD"),
                base_sha=base_sha,
                main_worktree_path=isolation_main_root,
                repository_identity=repository_identity,
                target_path=target_path,
                target_pre_sha256=target_pre_sha256,
                source_kind=registered.get("source_kind") or "FILESYSTEM_FILE",
                source_repository_identity=registered.get("source_repository_identity") or repository_identity,
                source_commit=registered.get("source_git_commit_sha") or "",
                source_blob_sha=registered.get("source_git_blob_sha") or "",
                source_path=str(source_path.resolve()),
                source_sha256=source_hash,
                operation=operation,
                approved_scope=[target_path],
                protected_scope_status="CLEAN" if not _is_protected_canonical(target_path, repo_root) else "VIOLATED",
                test_contract_hash=test_contract_hash,
                store_dir=pre_context_dir,
            )
            if pre_context_capture.get("status") == pre_context_contract.STATUS_STORED:
                verified_pre_context = pre_context_capture.get("record")
    except Exception as exc:
        pre_context_capture = {
            "status": "ISOLATION_NOT_VERIFIED",
            "reason": f"PRE_CONTEXT_CAPTURE_ERROR:{type(exc).__name__}:{exc}",
        }
    prepared = execution.prepare_execution(
        batch_id=batch["batch_id"],
        ledger_dir=ledger_dir,
        selector_dir=selector_dir,
        execution_dir=execution_dir,
        repo_root=execution_root,
        test_contract=contract,
        pre_execution_context=(
            {
                "context_id": verified_pre_context["context_id"],
                "context_record_hash": verified_pre_context["context_record_hash"],
            }
            if verified_pre_context else None
        ),
        pre_execution_context_dir=pre_context_dir,
    )
    batch_execution_id = prepared.get("batch_execution_id")
    envelope = execution._load_execution(batch_execution_id, execution_dir) if batch_execution_id else None
    if not isinstance(envelope, dict) or not envelope.get("integrity_verified"):
        return {"status": "HOLD_NATIVE_EXECUTION_ENVELOPE", "registration": registered,
                "batch": batch, "envelope_prepare": prepared, "dossier_root": str(dossier_root),
                "create_pre": create_pre}
    child = next((item for item in envelope.get("children", [])
                  if item.get("candidate_entry_id") == entry_id), None)
    if child is None:
        return {"status": "HOLD_NATIVE_EXECUTION_CHILD_MISSING", "envelope": envelope,
                "dossier_root": str(dossier_root), "create_pre": create_pre}

    # Unsigned request only. The canonical HumanApproval record is assembled
    # later by the interactive CLI from this exact request and the persisted
    # envelope; no identity, approval, or signature is inferred here.
    request_created = datetime.now(timezone.utc)
    context_verified = bool(
        verified_pre_context
        and envelope.get("pre_execution_context_id") == verified_pre_context.get("context_id")
        and envelope.get("pre_execution_context_record_hash") == verified_pre_context.get("context_record_hash")
        and pre_context_contract.verify_pre_execution_context_record(verified_pre_context)[0]
    )
    request_body = {
        "schema": "OBSIDIA_BUILD_PRE_APPROVAL_REQUEST_V1",
        "status": "UNSIGNED_AWAITING_HUMAN_REVIEW" if context_verified else "HOLD_PRE_CONTEXT_UNVERIFIED",
        "approval_request_id": "apreq-" + uuid.uuid4().hex,
        "proposal_id": proposal_id,
        "proposal_sha256": proposal_sha256,
        "proposal_path": str(proposal_path.resolve()),
        "batch_execution_id": batch_execution_id,
        "child_execution_id": child.get("child_execution_id"),
        "candidate_patch_sha256": spec.sha256,
        "candidate_patch_path": str((dossier_root / "candidate.patch").resolve()),
        "candidate_scope": list(spec.files),
        "candidate_scope_hash": envelope.get("candidate_scope_hash"),
        "execution_authority_hash": envelope.get("execution_authority_hash"),
        "pre_execution_context_id": envelope.get("pre_execution_context_id"),
        "pre_execution_context_record_hash": envelope.get("pre_execution_context_record_hash"),
        "pre_execution_context_status": pre_context_capture.get("status"),
        "pre_execution_context_reason": pre_context_capture.get("reason"),
        "target_path": target_path,
        "target_pre_sha256": child.get("target_pre_sha256"),
        "candidate_source_sha256": source_hash,
        "requester_identity": "NOT_AUTHENTICATED",
        "nonce": uuid.uuid4().hex,
        "created_at": request_created.isoformat(),
        "expires_at": (request_created + timedelta(minutes=20)).isoformat(),
        "decision_authority": "KX108_ONLY",
        "founder_approval": "NOT_REQUIRED_FOR_BUILD_REVIEW; NOT_SYNTHESIZED",
        "approval_authentication": "NATIVE_HUMAN_INTERACTION_AND_STRUCTURAL_HASH; NO_CRYPTOGRAPHIC_SIGNATURE_FIELD_IN_ACTIVE_BUILD_SCHEMA",
        "execution_authorized": False,
    }
    if constitutional_context_binding is not None:
        request_body["constitutional_context_binding"] = constitutional_context_binding
        request_body["constitutional_context_consumed_by_kx108"] = False
    if proposal_governance_binding is not None:
        request_body["proposal_governance_binding_path"] = str(governance_binding_path)
        request_body["proposal_governance_binding_sha256"] = proposal_governance_binding.get("binding_sha256")
        request_body["proposal_governance_binding_consumed_by_kx108"] = False
    request_body["request_sha256"] = hashlib.sha256(
        json.dumps(request_body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    approval_request_path = dossier_root / "approval_request.json"
    approval_request_path.parent.mkdir(parents=True, exist_ok=True)
    (dossier_root / "candidate.patch").write_bytes(spec.text.encode("utf-8"))
    approval_request_path.write_text(
        json.dumps(request_body, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # These are values read from the persisted native envelope. Missing human
    # approval and PRE context stay absent; no identity or signature is inferred.
    pre_binding = {
        "batch_execution_id": batch_execution_id,
        "child_execution_id": child.get("child_execution_id"),
        "execution_authority_hash": envelope.get("execution_authority_hash"),
        "approval_id": None,
        "pre_execution_context_id": envelope.get("pre_execution_context_id"),
        "pre_execution_context_record_hash": envelope.get("pre_execution_context_record_hash"),
        "test_contract_hash": envelope.get("test_contract_hash"),
        "kx108_input_translation_hash": None,
    }
    native_pre = decision_store.run_and_persist_kx108_pre_execution_decision(
        {}, pre_binding,
        store_dir=decision_dir,
        execution_dir=execution_dir,
        pre_execution_context_dir=pre_context_dir,
        repo_root=execution_root,
    )
    native_pre_classification = native_pre.get("classification") or (
        "REFUSED_BEFORE_KERNEL" if int(native_pre.get("kx108_kernel_call_count", 0) or 0) == 0
        else "NATIVE_RESULT_NOT_YET_AUTHENTICATED"
    )
    return {
        "status": "NATIVE_PRE_ENTRYPOINT_REFUSED_BEFORE_KERNEL",
        "dossier_root": str(dossier_root),
        "registration": {"status": registered.get("status"), "ledger_entry_id": entry_id,
                          "source_sha256": registered.get("source_content_sha256")},
        "batch": {k: batch.get(k) for k in ("batch_id", "status", "selected_count", "batch_hash")},
        "execution_envelope": {
            "batch_execution_id": batch_execution_id,
            "child_execution_id": child.get("child_execution_id"),
            "execution_authority_hash": envelope.get("execution_authority_hash"),
            "test_contract_hash": envelope.get("test_contract_hash"),
            "target_path": child.get("target_path"),
            "target_pre_sha256": child.get("target_pre_sha256"),
            "source_content_sha256": child.get("source_content_sha256"),
            "operation_type": child.get("operation_type"),
            "integrity_verified": envelope.get("integrity_verified"),
        },
        "pre_context": pre_context_capture,
        "constitutional_context_binding": constitutional_context_binding,
        "constitutional_context_consumed_by_kx108": False,
        "constitutional_qualification_binding_path": (
            str(qualification_binding_path) if qualification_binding_path else None),
        "proposal_governance_binding_path": (
            str(governance_binding_path) if governance_binding_path else None),
        "proposal_governance_binding_sha256": (
            proposal_governance_binding.get("binding_sha256")
            if proposal_governance_binding else None),
        "create_pre": create_pre,
        "sigma_qualification_dossier_path": str(sigma_qualification_path) if sigma_qualification else None,
        "approval_request": {
            "status": request_body["status"],
            "path": str(approval_request_path),
            "approval_request_id": request_body["approval_request_id"],
            "request_sha256": request_body["request_sha256"],
            "nonce": request_body["nonce"],
            "expires_at": request_body["expires_at"],
            "approval_created": False,
            "signature_present": False,
        "interactive_command": (
                f'python scripts/obsidia_build_pre_approval_cli_v1.py '
                f'--request "{approval_request_path}" '
                f'--execution-dir "{execution_dir}"'
        ) if request_body["status"] == "UNSIGNED_AWAITING_HUMAN_REVIEW" else None,
        "pre_context": pre_context_capture,
        },
        "pre_binding_available": {key: bool(value) for key, value in pre_binding.items()},
        "scope": [target_path],
        "pre_fingerprints": {
            "candidate_source_sha256": source_hash,
            "target_pre_sha256": child.get("target_pre_sha256"),
            "candidate_patch_sha256": spec.sha256,
        },
        "requester_identity": "NOT_AUTHENTICATED",
        "authenticity_evidence": {
            "execution_envelope_integrity": bool(envelope.get("integrity_verified")),
            "human_approval": "MISSING_NOT_SYNTHESIZED",
            "pre_execution_context": "VERIFIED_NATIVE_CONTEXT" if context_verified else "MISSING_NOT_SYNTHESIZED",
            "kx108_input_translation": "MISSING_NOT_SYNTHESIZED",
            "founder_approval": "NOT_SYNTHESIZED",
        },
        "native_entrypoint": "run_and_persist_kx108_pre_execution_decision",
        "native_entrypoint_called": True,
        "native_result_classification": native_pre_classification,
        "native_authenticated_verdict": bool(native_pre.get("native_authenticated_verdict")),
        "native_result": native_pre,
        "kernel_call_count": int(native_pre.get("kx108_kernel_call_count", 0) or 0),
        "decision_record_persisted": bool(native_pre.get("decision_record_id")),
        "approval_created": False,
        "writer_invoked": False,
        "target_mutated": False,
        "sovereign_allow": False,
        "writer_post": {
            "status": "NOT_READY_PRE_REFUSED",
            "governed_driver": "scripts.obsidia_governed_apply_v0.run_governed_content_apply",
            "governed_writer_invoked": False,
            "post_evidence": "NOT_CREATED",
            "disposition": "NOT_CLASSIFIED_PRE_BLOCKED",
        },
    }


def verify_proposal_governance_binding(binding: dict[str, Any], *, proposal_id: str,
                                       proposal_sha256: str,
                                       candidate_patch_sha256: str) -> dict[str, Any]:
    """Check local proposal/context linkage without recognizing authority.

    This verifies only canonical bytes and transaction references. It does not
    prove the issuer, current C655 state, Sigma qualification, or KX108 use.
    """
    if type(binding) is not dict or binding.get("schema") != \
            "OBSIDIA_BRODY_PROPOSAL_GOVERNANCE_BINDING_CANDIDATE_V1":
        return {"status": "HOLD", "reason": "PROPOSAL_GOVERNANCE_BINDING_SCHEMA_INVALID",
                "authorizing": False}
    unsigned = {k: v for k, v in binding.items() if k != "binding_sha256"}
    expected_hash = hashlib.sha256(json.dumps(
        unsigned, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False).encode("utf-8")).hexdigest()
    matches = (
        binding.get("binding_sha256") == expected_hash
        and binding.get("proposal_id") == proposal_id
        and binding.get("proposal_sha256") == proposal_sha256
        and binding.get("candidate_patch_sha256") == candidate_patch_sha256
        and binding.get("candidate_only") is True
        and binding.get("issuer_authenticated_by_binding") is False
        and binding.get("qualification_is_execution_permission") is False
        and binding.get("consumed_by_sigma") is False
        and binding.get("consumed_by_kx108") is False
        and binding.get("execution_authorized") is False
    )
    return {"status": "LOCAL_INTEGRITY_VERIFIED_CANDIDATE" if matches else "HOLD",
            "reason": None if matches else "PROPOSAL_CONTEXT_HASH_OR_TRANSACTION_BINDING_MISMATCH",
            "binding_sha256": expected_hash if matches else None,
            "authority_recognized": False, "execution_authorized": False,
            "consumed_by_kx108": False, "authorizing": False}


def evaluate_patch_file(
    patch_path: str | Path,
    *,
    objective: str,
    repo_root: str | Path,
    session_id: str,
) -> dict[str, Any]:
    spec = load_candidate_patch_file(patch_path, repo_root)
    return evaluate_candidate(
        spec,
        objective=objective,
        repo_root=repo_root,
        session_id=session_id,
    )


def _native_patch_spec(
    *, target_path: str, candidate_path: Path, repo_root: Path
) -> CandidatePatchSpec:
    """Translate exact Obsidure proposal bytes into the existing patch contract."""
    target = (repo_root / target_path).resolve()
    target.relative_to(repo_root)
    new_bytes = candidate_path.read_bytes()
    new_text = new_bytes.decode("utf-8")
    if target.is_file():
        old_bytes = target.read_bytes()
        old_text = old_bytes.decode("utf-8")
        if old_text.replace("\r\n", "\n").replace("\r", "\n") == new_text.replace("\r\n", "\n").replace("\r", "\n"):
            raise ValueError("OBSIDURE_UPDATE_HAS_NO_CONTENT_CHANGE")
        newline = "\r\n" if b"\r\n" in old_bytes else "\n"
        normalized_new = new_text.replace("\r\n", "\n").replace("\r", "\n")
        new_text_for_diff = normalized_new.replace("\n", newline)
        diff_lines = list(difflib.unified_diff(
            old_text.splitlines(),
            new_text_for_diff.splitlines(),
            fromfile=f"a/{target_path}",
            tofile=f"b/{target_path}",
            lineterm="",
        ))
        body = (
            "\n".join(diff_lines[:3]) + "\n"
            + "".join(line + newline for line in diff_lines[3:])
        )
        patch_text = f"diff --git a/{target_path} b/{target_path}\n{body}"
    else:
        lines = new_text.splitlines()
        patch = [
            f"diff --git a/{target_path} b/{target_path}\n",
            "new file mode 100644\n",
            "--- /dev/null\n",
            f"+++ b/{target_path}\n",
            f"@@ -0,0 +1,{len(lines)} @@\n",
        ]
        patch.extend("+" + line + "\n" for line in lines)
        if new_text and not new_text.endswith("\n"):
            patch.append("\\ No newline at end of file\n")
        patch_text = "".join(patch)
    patch_bytes = patch_text.encode("utf-8")
    return CandidatePatchSpec(
        source_path=str(candidate_path.resolve()),
        text=patch_text,
        sha256=hashlib.sha256(patch_bytes).hexdigest(),
        files=(target_path,),
    )


def evaluate_native_update(
    *,
    repair_request: Any,
    desired_state: Any,
    repo_root: str | Path,
    session_id: str,
    constitutional_context: dict[str, Any] | None = None,
    c655_authority_request: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run the historical Brody desired-state and Obsidure repair rails.

    The caller must supply a structured DesiredTargetState. No code is inferred
    from free text. The existing target is read-only; generated bytes are
    isolated under LOCALAPPDATA and then passed through CandidatePatchSpec,
    the four Sigma agents, and the native PRE entrypoint.
    """
    import json as _json
    from apps.obsidia_api.brody_code_state import analyze_python_code_state
    from apps.obsidia_api.brody_desired_state_planner import (
        DesiredTargetState,
        plan_desired_state,
    )
    from periphery.agents.obsidure_native_decomposer import compile_native_deltas_to_plan
    from periphery.agents.obsidure_native_repair_proposal import build_native_repair_proposal
    from periphery.agents.obsidure_native_semantic_compiler import compile_semantic_operations
    from periphery.agents.obsidure_repair_contract import (
        FailureMode,
        RepairRequest,
        validate_repair_proposal,
    )

    supplied_root = Path(repo_root).resolve()
    if not session_id.strip():
        raise ValueError("NATIVE_UPDATE_SESSION_REQUIRED")
    constitutional_binding = None
    if constitutional_context is not None or c655_authority_request is not None:
        if constitutional_context is None or c655_authority_request is None:
            return {"status": "HOLD", "reason": "PRE_CONTEXT_AND_C655_REQUEST_MUST_BE_PAIRED",
                    "candidate_artifacts_created": False, "governed_writer_invoked": False,
                    "execution_authorized": False}
        try:
            from scripts.obsidia_os_authority_bindings_v1 import bind_native_layer_context
            native_binding = bind_native_layer_context(os_id="OS0",
                context_input=constitutional_context,
                required_scope="NATIVE_UPDATE_TRANSACTION_CANDIDATE",
                c655_authority_request=c655_authority_request)
        except Exception as exc:
            return {"status": "HOLD", "reason": "NATIVE_UPDATE_CONTEXT_BINDING_FAILED",
                    "detail": type(exc).__name__, "candidate_artifacts_created": False,
                    "governed_writer_invoked": False, "execution_authorized": False}
        if native_binding.get("status") != "OS_CONTEXT_BOUND_NOT_AUTHORIZING":
            return {"status": "HOLD",
                    "reason": native_binding.get("reason", "NATIVE_UPDATE_CONTEXT_HOLD"),
                    "constitutional_context_binding": native_binding,
                    "candidate_artifacts_created": False, "governed_writer_invoked": False,
                    "execution_authorized": False}
        authority = native_binding.get("c655_authority_candidate") or {}
        if authority.get("operation_ref") != "UPDATE_TARGET_FROM_SOURCE":
            return {"status": "HOLD", "reason": "NATIVE_UPDATE_C655_OPERATION_MISMATCH",
                    "c655_authority_candidate": authority, "candidate_artifacts_created": False,
                    "governed_writer_invoked": False, "execution_authorized": False}
        context_digest = hashlib.sha256(json.dumps(native_binding, sort_keys=True,
            separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()
        constitutional_binding = {"status": native_binding["status"], "os_id": "OS0",
            "context_binding_sha256": context_digest,
            "context_scope": native_binding["constitutional_context"].get("scope"),
            "c655_mandate_ref": authority.get("mandate_ref"),
            "c655_mandate_sha256": authority.get("mandate_sha256"),
            "c655_lifecycle_head_sha256": authority.get("lifecycle_head_sha256"),
            "c655_identity_ref": authority.get("identity_ref"),
            "c655_function_ref": authority.get("function_ref"),
            "c655_jurisdiction_ref": authority.get("jurisdiction_ref"),
            "c655_operation_ref": authority.get("operation_ref"),
            "c655_rights": list(authority.get("rights", [])),
            "c655_duties": list(authority.get("duties", [])),
            "c655_limits": list(authority.get("limits", [])),
            "effective_qualification": native_binding.get("effective_qualification"),
            "authority_recognized": False, "execution_authorized": False,
            "candidate_only": True, "consumed_by_kx108": False}
    if isinstance(repair_request, dict):
        repair_request = RepairRequest(**repair_request)
    if not isinstance(repair_request, RepairRequest):
        raise TypeError("NATIVE_REPAIR_REQUEST_REQUIRED")
    if isinstance(desired_state, dict):
        desired_state = DesiredTargetState(**desired_state)
    if not isinstance(desired_state, DesiredTargetState):
        raise TypeError("BRODY_DESIRED_TARGET_STATE_REQUIRED")

    try:
        root, target_path = canonical_repository_target(supplied_root, str(desired_state.path or ""))
    except ValueError as exc:
        raise ValueError("NATIVE_UPDATE_TARGET_PATH_UNSAFE:" + str(exc)) from exc
    native_target_path = runtime_relative_target(root, target_path)
    desired_state.path = native_target_path
    target = (root / target_path).resolve()
    target.relative_to(root)
    if not target.is_file() or target.is_symlink() or target.is_junction():
        return {"status": "HOLD_NATIVE_UPDATE_TARGET_UNAVAILABLE", "target_path": target_path,
                "sovereign_allow": False, "governed_writer_invoked": False}

    base_bytes = target.read_bytes()
    base_sha256 = hashlib.sha256(base_bytes).hexdigest()
    try:
        source_text = base_bytes.decode("utf-8")
    except UnicodeDecodeError:
        return {"status": "HOLD_NATIVE_UPDATE_SOURCE_NOT_UTF8", "target_path": target_path,
                "sovereign_allow": False, "governed_writer_invoked": False}
    if repair_request.repo_targets:
        declared_targets = {
            canonical_repository_target(supplied_root, str(path))[1]
            for path in repair_request.repo_targets
        }
        if target_path not in declared_targets:
            raise ValueError("REPAIR_REQUEST_TARGET_SCOPE_MISMATCH")
    repair_request.origin = "BRODY"
    repair_request.objective = repair_request.objective or "Bounded native semantic update"
    repair_request.failure_mode = FailureMode.SEMANTIC_REPAIR_REQUIRED
    repair_request.repo_targets = [native_target_path]
    repair_request.target_excerpts = {native_target_path: source_text[:4000]}

    current = analyze_python_code_state(native_target_path, source_text)
    operations = plan_desired_state(current, desired_state)
    deltas = compile_semantic_operations(operations)
    plan = compile_native_deltas_to_plan(
        request_id=repair_request.request_id,
        spec_id="BRODY_DESIRED_STATE_PLANNER_V1",
        objective=repair_request.objective,
        deltas=deltas,
    )
    build = build_native_repair_proposal(
        plan, request=repair_request, repo_root=native_runtime_root(root), confidence="HIGH"
    )
    if build.status != "REPAIR_PROPOSAL_READY" or build.proposal is None:
        return {
            "status": "HOLD_NATIVE_REPAIR_PROPOSAL_NOT_READY",
            "native_build_status": build.status,
            "errors": list(build.errors),
            "execution": build.execution,
            "target_path": target_path,
            "target_pre_sha256": base_sha256,
            "sovereign_allow": False,
            "governed_writer_invoked": False,
        }
    proposal = build.proposal
    violations = validate_repair_proposal(proposal)
    if violations:
        return {"status": "HOLD_NATIVE_REPAIR_PROPOSAL_INVALID", "violations": violations,
                "target_path": target_path, "sovereign_allow": False,
                "governed_writer_invoked": False}
    if len(proposal.candidate_files) != 1:
        raise ValueError("NATIVE_UPDATE_SINGLE_TARGET_REQUIRED")
    candidate = proposal.candidate_files[0]
    if candidate.path != native_target_path or candidate.change_kind != "MODIFY":
        raise ValueError("NATIVE_REPAIR_PROPOSAL_NOT_EXACT_UPDATE")
    if candidate.base_sha256 != base_sha256:
        raise ValueError("NATIVE_UPDATE_PRE_FINGERPRINT_MISMATCH")
    if hashlib.sha256(target.read_bytes()).hexdigest() != base_sha256:
        raise ValueError("NATIVE_UPDATE_TARGET_DRIFT_AFTER_PROPOSAL")

    proposal_governance_binding = None
    if constitutional_binding is not None:
        governance_body = {
            "schema": "OBSIDIA_BRODY_PROPOSAL_GOVERNANCE_BINDING_CANDIDATE_V1",
            "proposal_id": proposal.proposal_id,
            "request_id": proposal.request_id,
            "proposal_sha256": hashlib.sha256(
                _json.dumps(proposal.to_dict(), sort_keys=True, separators=(",", ":"),
                            ensure_ascii=False).encode("utf-8")).hexdigest(),
            "target_path": target_path,
            "target_pre_sha256": base_sha256,
            "candidate_source_sha256": hashlib.sha256(candidate.full_content.encode("utf-8")).hexdigest(),
            "semantic_operation_refs": [operation.kind for operation in operations],
            "native_plan_id": plan.plan_id,
            "candidate_file_count": len(proposal.candidate_files),
            "constitutional_context_binding": constitutional_binding,
            "qualification_state": (constitutional_binding.get("effective_qualification") or {}).get("state"),
            "qualification_expires_utc": (constitutional_binding.get("effective_qualification") or {}).get("expires_utc"),
            "qualification_rights": list((constitutional_binding.get("effective_qualification") or {}).get("rights", [])),
            "qualification_restrictions": list(constitutional_binding.get("c655_limits", [])),
            "jurisdiction_ref": constitutional_binding.get("c655_jurisdiction_ref"),
            "evidence_refs": list((constitutional_binding.get("effective_qualification") or {}).get("evidence_refs", [])),
            "missing_evidence": list((constitutional_binding.get("effective_qualification") or {}).get("missing_evidence", [])),
            "candidate_only": True,
            "issuer_authenticated_by_binding": False,
            "qualification_is_execution_permission": False,
            "consumed_by_sigma": False,
            "consumed_by_kx108": False,
            "execution_authorized": False,
        }
        proposal_governance_binding = {
            **governance_body,
            "binding_sha256": hashlib.sha256(_json.dumps(
                governance_body, sort_keys=True, separators=(",", ":"),
                ensure_ascii=False).encode("utf-8")).hexdigest(),
        }

    local_app_data = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    proposal_root = local_app_data / "Obsidia" / "native_update_candidates" / proposal.proposal_id
    candidate_path = (proposal_root / Path(target_path)).resolve()
    candidate_path.relative_to(proposal_root.resolve())
    candidate_path.parent.mkdir(parents=True, exist_ok=False)
    candidate_path.write_bytes(candidate.full_content.encode("utf-8"))
    proposal_path = proposal_root / "repair_proposal.json"
    proposal_path.write_text(
        _json.dumps(proposal.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8"
    )
    proposal_sha256 = hashlib.sha256(proposal_path.read_bytes()).hexdigest()
    if proposal_governance_binding is not None:
        # Bind to the exact persisted proposal serialization as well as the
        # candidate file and patch; never alter the native proposal contract.
        proposal_governance_binding["proposal_sha256"] = proposal_sha256
        unsigned_governance = {k: v for k, v in proposal_governance_binding.items()
                               if k != "binding_sha256"}
        proposal_governance_binding["binding_sha256"] = hashlib.sha256(_json.dumps(
            unsigned_governance, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False).encode("utf-8")).hexdigest()
        governance_path = proposal_root / "proposal_governance_binding.json"
        governance_path.write_text(_json.dumps(proposal_governance_binding, indent=2,
                                                ensure_ascii=False), encoding="utf-8")

    spec = _native_patch_spec(target_path=target_path, candidate_path=candidate_path, repo_root=root)
    if proposal_governance_binding is not None:
        proposal_governance_binding["candidate_patch_sha256"] = spec.sha256
        unsigned_governance = {k: v for k, v in proposal_governance_binding.items()
                               if k != "binding_sha256"}
        proposal_governance_binding["binding_sha256"] = hashlib.sha256(_json.dumps(
            unsigned_governance, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False).encode("utf-8")).hexdigest()
        governance_path = proposal_root / "proposal_governance_binding.json"
        governance_path.write_text(_json.dumps(proposal_governance_binding, indent=2,
                                                ensure_ascii=False), encoding="utf-8")
    patch_path = proposal_root / "candidate.patch"
    patch_path.write_bytes(spec.text.encode("utf-8"))
    binding = evaluate_candidate(spec, objective=repair_request.objective,
                                 repo_root=root, session_id=session_id)
    binding["candidate_patch"] = {
        "mode": spec.mode,
        "sha256": spec.sha256,
        "files": list(spec.files),
        "text": spec.text,
        "artifact_path": str(patch_path),
    }
    binding["obsidure_native"] = {
        "status": "NATIVE_BRODY_OBSIDURE_UPDATE_PROPOSAL_CONSUMED",
        "request_id": repair_request.request_id,
        "proposal_id": proposal.proposal_id,
        "proposal_sha256": proposal_sha256,
        "proposal_path": str(proposal_root / "repair_proposal.json"),
        "native_build_status": build.status,
        "native_plan_id": plan.plan_id,
        "semantic_operations": [operation.kind for operation in operations],
        "native_primitives": [step.primitive for step in plan.steps],
        "candidate_source_path": str(candidate_path),
        "candidate_source_sha256": hashlib.sha256(candidate_path.read_bytes()).hexdigest(),
        "candidate_patch_sha256": spec.sha256,
        "candidate_patch_path": str(patch_path),
        "candidate_files": list(spec.files),
        "mode": spec.mode,
        "target_pre_sha256": base_sha256,
        "proposal_only": True,
        "repository_write": False,
        "execution_authorized": False,
        "constitutional_context_binding_sha256": (
            constitutional_binding.get("context_binding_sha256") if constitutional_binding else None),
        "proposal_governance_binding_sha256": (
            proposal_governance_binding.get("binding_sha256")
            if proposal_governance_binding else None),
        "proposal_governance_binding_path": (
            str(proposal_root / "proposal_governance_binding.json")
            if proposal_governance_binding else None),
    }
    binding["kx108_pre"] = _prepare_native_pre_dossier(
        spec=spec, source_path=candidate_path, proposal_id=proposal.proposal_id,
        proposal_sha256=proposal_sha256, proposal_path=proposal_path,
        repo_root=root, session_id=session_id,
        sigma_qualification=(binding.get("sigma") or {}).get("tooling_build_rule_qualification_dossier"),
        constitutional_context_binding=constitutional_binding,
        proposal_governance_binding=proposal_governance_binding,
    )
    binding["constitutional_context_binding"] = constitutional_binding
    binding["proposal_governance_binding"] = proposal_governance_binding
    pre_dossier = binding["kx108_pre"]
    binding["writer_post"] = dict(pre_dossier.get("writer_post") or {})
    binding["post_handoff"] = {
        "status": "AWAITING_GOVERNED_PRE_AND_DISPOSITION",
        "governed_driver": "scripts.obsidia_governed_apply_v0.run_governed_content_apply",
        "post_decision_entrypoint": "scripts.obsidia_kx108_decision_store.run_and_persist_kx108_post_execution_decision",
        "governed_writer_invoked": False,
        "post_decision_invoked": False,
        "post_evidence": None,
        "test_results": None,
        "disposition_result": None,
    }
    return binding


def evaluate_native_objective(
    objective: str,
    *,
    repo_root: str | Path,
    session_id: str,
    target_path: str | None = None,
) -> dict[str, Any]:
    """Run the historical Obsidure CLI in offline mode and hand its proposal on.

    Obsidure remains the proposal producer. Its native CREATE output is converted
    from the exact sandbox bytes; existing targets are accepted only if Obsidure
    itself emits a changed update proposal. Legacy semantic-repair notices hold.
    """
    root = Path(repo_root).resolve()
    if not objective.strip() or not session_id.strip():
        raise ValueError("NATIVE_OBSIDURE_OBJECTIVE_AND_SESSION_REQUIRED")
    module_root = Path(__file__).resolve().parent.parent
    requested_path = target_path or (
        "periphery/agents/obsidure_candidate_"
        + hashlib.sha256(f"{session_id}:{uuid.uuid4()}".encode()).hexdigest()[:16]
        + ".py"
    )
    try:
        root, requested_path = canonical_repository_target(root, requested_path)
    except ValueError as exc:
        raise ValueError("NATIVE_OBSIDURE_TARGET_PATH_UNSAFE:" + str(exc)) from exc
    native_target_path = runtime_relative_target(root, requested_path)
    native_objective = f"{objective.rstrip()} Target file: {native_target_path}."

    from periphery.agents import agent_obsidure as native_agent
    from scripts import obsidure_cli as native_cli

    proposals_dir = Path(native_agent.PROPOSALS_DIR)
    prior_proposals = set(proposals_dir.glob("*/proposal.json")) if proposals_dir.exists() else set()
    old_requests = native_agent._REQUESTS_OK, native_agent._requests
    output = io.StringIO()
    error_output = io.StringIO()
    original_argv = sys.argv
    try:
        # This historical agent explicitly supports local offline fallback.
        # Disable the optional HTTP client so no network endpoint is activated.
        native_agent._REQUESTS_OK = False
        native_agent._requests = None
        sys.argv = [
            str(module_root / "scripts" / "obsidure_cli.py"),
            "--objective", native_objective,
            "--api", "http://127.0.0.1:9",
            "--quiet",
        ]
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(error_output):
            cli_status = native_cli.main()
    finally:
        sys.argv = original_argv
        native_agent._REQUESTS_OK, native_agent._requests = old_requests

    new_proposals = sorted(
        (set(proposals_dir.glob("*/proposal.json")) - prior_proposals),
        key=lambda path: path.stat().st_mtime_ns,
    ) if proposals_dir.exists() else []
    selected: tuple[Path, dict, dict] | None = None
    for proposal_path in reversed(new_proposals):
        try:
            proposal = json.loads(proposal_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        patch = next((item for item in (proposal.get("patches") or [])
                      if isinstance(item, dict) and item.get("path") == native_target_path), None)
        if patch:
            selected = proposal_path, proposal, patch
            break
    if cli_status != 0 or selected is None:
        return {
            "status": "HOLD_NATIVE_OBSIDURE_PROPOSAL_UNAVAILABLE",
            "native_cli_exit": cli_status,
            "reason": "NO_NEW_PROPOSAL_FOR_REQUESTED_TARGET",
            "stdout": output.getvalue()[-1000:],
            "stderr": error_output.getvalue()[-1000:],
            "sovereign_allow": False,
            "governed_writer_invoked": False,
        }

    proposal_path, proposal, patch = selected
    action = str(patch.get("action") or "").upper()
    source_value = patch.get("sandbox_path")
    if not source_value:
        return {"status": "HOLD_NATIVE_PROPOSAL_SOURCE_MISSING", "action": action,
                "sovereign_allow": False, "governed_writer_invoked": False}
    source_path = Path(source_value).resolve()
    try:
        source_path.relative_to(root)
    except ValueError:
        raise ValueError("NATIVE_OBSIDURE_SOURCE_ESCAPES_WORKTREE")

    if action == "SEMANTIC_REPAIR_REQUIRED":
        return {
            "status": "HOLD_NATIVE_UPDATE_NOT_PRODUCED",
            "reason": "OBSIDURE_NATIVE_ROUTE_DECLARED_SEMANTIC_REPAIR_REQUIRED",
            "proposal_id": proposal.get("proposal_id"),
            "proposal_path": str(proposal_path),
            "candidate_source_path": str(source_path),
            "candidate_files": [requested_path],
            "native_action": action,
            "sovereign_allow": False,
            "governed_writer_invoked": False,
        }
    if action not in {"CREATE_PYTHON_PERIPHERAL", "UPDATE", "UPDATE_PYTHON_PERIPHERAL"}:
        return {"status": "HOLD_NATIVE_PROPOSAL_ACTION_UNSUPPORTED", "native_action": action,
                "proposal_id": proposal.get("proposal_id"),
                "sovereign_allow": False, "governed_writer_invoked": False}

    spec = _native_patch_spec(target_path=requested_path, candidate_path=source_path, repo_root=root)
    binding = evaluate_candidate(
        spec,
        objective=native_objective,
        repo_root=root,
        session_id=session_id,
        sigma_qualification=(binding.get("sigma") or {}).get("tooling_build_rule_qualification_dossier"),
    )
    binding["obsidure_native"] = {
        "status": "NATIVE_PROPOSAL_CONSUMED",
        "cli": str(module_root / "scripts" / "obsidure_cli.py"),
        "proposal_id": proposal.get("proposal_id"),
        "proposal_sha256": hashlib.sha256(proposal_path.read_bytes()).hexdigest(),
        "proposal_path": str(proposal_path),
        "native_action": action,
        "native_target_path": native_target_path,
        "candidate_source_sha256": hashlib.sha256(source_path.read_bytes()).hexdigest(),
        "candidate_patch_sha256": spec.sha256,
        "candidate_patch_path": str(proposal_path.parent / "candidate.patch"),
        "candidate_files": list(spec.files),
        "mode": spec.mode,
        "network_enabled": False,
        "proposal_only": True,
        "execution_authorized": False,
    }
    binding["candidate_patch"] = {
        "mode": spec.mode,
        "sha256": spec.sha256,
        "files": list(spec.files),
        "text": spec.text,
        "artifact_path": str(proposal_path.parent / "candidate.patch"),
    }
    (proposal_path.parent / "candidate.patch").write_bytes(spec.text.encode("utf-8"))
    binding["kx108_pre"] = _prepare_native_pre_dossier(
        spec=spec,
        source_path=source_path,
        proposal_id=str(proposal.get("proposal_id") or ""),
        proposal_sha256=hashlib.sha256(proposal_path.read_bytes()).hexdigest(),
        proposal_path=proposal_path,
        repo_root=root,
        session_id=session_id,
    )
    # Expose the existing governed handoff and POST evidence slots to callers.
    # This is a transmission descriptor only: the governed driver, writer and
    # POST decision path remain uninvoked until an authentic PRE/apply outcome.
    pre_dossier = binding["kx108_pre"]
    binding["writer_post"] = dict(pre_dossier.get("writer_post") or {})
    binding["post_handoff"] = {
        "status": "AWAITING_GOVERNED_PRE_AND_DISPOSITION",
        "governed_driver": "scripts.obsidia_governed_apply_v0.run_governed_content_apply",
        "post_decision_entrypoint": "scripts.obsidia_kx108_decision_store.run_and_persist_kx108_post_execution_decision",
        "governed_writer_invoked": False,
        "post_decision_invoked": False,
        "pre_decision_record_id": pre_dossier.get("native_result", {}).get("decision_record_id"),
        "post_evidence": None,
        "test_results": None,
        "disposition_result": None,
        "required_post_binding_fields": [
            "pre_decision_record_id",
            "execution_authority",
            "target_post_fingerprint",
            "post_test_results",
            "disposition",
        ],
        "reason": "PRE_REFUSED_BEFORE_KERNEL; NO_APPLY_OR_POST_EVIDENCE_EXISTS",
    }
    return binding


def prepare_transaction_from_native_obsidure_proposal(
    *, proposal_path: str | Path, repo_root: str | Path, session_id: str,
    execution_worktree_path: str | Path | None = None,
    constitutional_context: dict[str, Any] | None = None,
    c655_authority_request: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Prepare a fresh candidate transaction from persisted native Obsidure bytes.

    The source proposal is revalidated against the current target pre-fingerprint.
    This creates only candidate artifacts, native ledger/envelope/context records
    and an unsigned approval request; it never writes the target or invokes Writer.
    """
    proposal_file = Path(proposal_path).resolve(strict=True)
    constitutional_binding = None
    if constitutional_context is not None or c655_authority_request is not None:
        if constitutional_context is None or c655_authority_request is None:
            return {"status": "HOLD", "reason": "PRE_CONTEXT_AND_C655_REQUEST_MUST_BE_PAIRED",
                    "candidate_artifacts_created": False, "writer_invoked": False,
                    "execution_authorized": False}
        try:
            from scripts.obsidia_os_authority_bindings_v1 import bind_native_layer_context
            constitutional_binding = bind_native_layer_context(os_id="OS0",
                context_input=constitutional_context,
                required_scope="KX108_PRE_TRANSACTION_CANDIDATE",
                c655_authority_request=c655_authority_request)
        except Exception as exc:
            return {"status": "HOLD", "reason": "PRE_CONSTITUTIONAL_CONTEXT_BINDING_FAILED",
                    "detail": type(exc).__name__, "candidate_artifacts_created": False,
                    "writer_invoked": False, "execution_authorized": False}
        if constitutional_binding.get("status") != "OS_CONTEXT_BOUND_NOT_AUTHORIZING":
            return {"status": "HOLD",
                    "reason": constitutional_binding.get("reason", "PRE_CONTEXT_BINDING_HOLD"),
                    "constitutional_context_binding": constitutional_binding,
                    "candidate_artifacts_created": False, "writer_invoked": False,
                    "execution_authorized": False}
        context_digest = hashlib.sha256(json.dumps(constitutional_binding, sort_keys=True,
            separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()
        constitutional_binding = {"status": constitutional_binding["status"],
            "os_id": "OS0", "context_binding_sha256": context_digest,
            "context_scope": constitutional_binding["constitutional_context"].get("scope"),
            "c655_mandate_ref": (constitutional_binding.get("c655_authority_candidate") or {}).get("mandate_ref"),
            "c655_mandate_sha256": (constitutional_binding.get("c655_authority_candidate") or {}).get("mandate_sha256"),
            "c655_lifecycle_head_sha256": (constitutional_binding.get("c655_authority_candidate") or {}).get("lifecycle_head_sha256"),
            "c655_identity_ref": (constitutional_binding.get("c655_authority_candidate") or {}).get("identity_ref"),
            "c655_function_ref": (constitutional_binding.get("c655_authority_candidate") or {}).get("function_ref"),
            "c655_jurisdiction_ref": (constitutional_binding.get("c655_authority_candidate") or {}).get("jurisdiction_ref"),
            "c655_operation_ref": (constitutional_binding.get("c655_authority_candidate") or {}).get("operation_ref"),
            "c655_rights": list((constitutional_binding.get("c655_authority_candidate") or {}).get("rights", [])),
            "c655_duties": list((constitutional_binding.get("c655_authority_candidate") or {}).get("duties", [])),
            "c655_limits": list((constitutional_binding.get("c655_authority_candidate") or {}).get("limits", [])),
            "effective_qualification": constitutional_binding.get("effective_qualification"),
            "authority_recognized": False, "execution_authorized": False,
            "candidate_only": True, "consumed_by_kx108": False}
    proposal = json.loads(proposal_file.read_text(encoding="utf-8"))
    proposal_hash = hashlib.sha256(proposal_file.read_bytes()).hexdigest()
    proposal_id = proposal.get("proposal_id")
    candidates = proposal.get("candidate_files")
    if not isinstance(proposal_id, str) or not isinstance(candidates, list) or len(candidates) != 1:
        raise ValueError("NATIVE_OBSIDURE_SINGLE_CANDIDATE_PROPOSAL_REQUIRED")
    candidate = candidates[0]
    if candidate.get("change_kind") != "MODIFY" or not isinstance(candidate.get("full_content"), str):
        raise ValueError("NATIVE_OBSIDURE_UPDATE_CONTENT_REQUIRED")

    supplied_root = Path(repo_root).resolve()
    root, target_path = canonical_repository_target(supplied_root, str(candidate.get("path") or ""))
    target = (root / target_path).resolve()
    target.relative_to(root)
    if not target.is_file() or target.is_symlink() or target.is_junction():
        raise ValueError("NATIVE_OBSIDURE_TARGET_NOT_REGULAR_FILE")
    current_sha = hashlib.sha256(target.read_bytes()).hexdigest()
    if current_sha != candidate.get("base_sha256"):
        raise ValueError("NATIVE_OBSIDURE_TARGET_PRE_FINGERPRINT_MISMATCH")

    local_app_data = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    source_root = local_app_data / "Obsidia" / "native_update_candidates" / ("p1-r06-" + uuid.uuid4().hex)
    source_path = (source_root / target_path).resolve()
    source_path.relative_to(source_root.resolve())
    source_path.parent.mkdir(parents=True, exist_ok=False)
    source_path.write_bytes(candidate["full_content"].encode("utf-8"))
    source_sha = hashlib.sha256(source_path.read_bytes()).hexdigest()
    spec = _native_patch_spec(target_path=target_path, candidate_path=source_path, repo_root=root)
    if spec.sha256 == "" or spec.files != (target_path,):
        raise ValueError("NATIVE_CANDIDATE_PATCH_SPEC_BINDING_INVALID")

    binding = evaluate_candidate(
        spec, objective=str(proposal.get("rationale") or "Native Obsidure bounded UPDATE"),
        repo_root=root, session_id=session_id,
        execution_worktree_path=execution_worktree_path,
        human_approval_status="UNKNOWN",
    )
    binding["candidate_patch"] = {
        "mode": spec.mode, "sha256": spec.sha256, "files": list(spec.files),
        "text": spec.text, "artifact_path": str(source_root / "candidate.patch"),
    }
    patch_path = source_root / "candidate.patch"
    patch_path.write_bytes(spec.text.encode("utf-8"))
    proposal_governance_binding = None
    if constitutional_binding is not None:
        governance_body = {
            "schema": "OBSIDIA_BRODY_PROPOSAL_GOVERNANCE_BINDING_CANDIDATE_V1",
            "proposal_id": proposal_id,
            "request_id": proposal.get("request_id"),
            "proposal_sha256": proposal_hash,
            "target_path": target_path,
            "target_pre_sha256": current_sha,
            "candidate_source_sha256": source_sha,
            "candidate_patch_sha256": spec.sha256,
            "semantic_operation_refs": ["UPDATE"],
            "constitutional_context_binding": constitutional_binding,
            "qualification_state": (constitutional_binding.get("effective_qualification") or {}).get("state"),
            "qualification_expires_utc": (constitutional_binding.get("effective_qualification") or {}).get("expires_utc"),
            "qualification_rights": list((constitutional_binding.get("effective_qualification") or {}).get("rights", [])),
            "qualification_restrictions": list(constitutional_binding.get("c655_limits", [])),
            "jurisdiction_ref": constitutional_binding.get("c655_jurisdiction_ref"),
            "evidence_refs": list((constitutional_binding.get("effective_qualification") or {}).get("evidence_refs", [])),
            "missing_evidence": list((constitutional_binding.get("effective_qualification") or {}).get("missing_evidence", [])),
            "candidate_only": True,
            "issuer_authenticated_by_binding": False,
            "qualification_is_execution_permission": False,
            "consumed_by_sigma": False,
            "consumed_by_kx108": False,
            "execution_authorized": False,
        }
        proposal_governance_binding = {
            **governance_body,
            "binding_sha256": hashlib.sha256(json.dumps(
                governance_body, sort_keys=True, separators=(",", ":"),
                ensure_ascii=False).encode("utf-8")).hexdigest(),
        }
        governance_path = source_root / "proposal_governance_binding.json"
        governance_path.write_text(json.dumps(proposal_governance_binding, indent=2,
                                               ensure_ascii=False), encoding="utf-8")
    binding["obsidure_native"] = {
        "status": "NATIVE_OBSIDURE_PROPOSAL_REUSED_FOR_FRESH_TRANSACTION",
        "producer": proposal.get("engine"), "request_id": proposal.get("request_id"),
        "proposal_id": proposal_id, "proposal_path": str(proposal_file),
        "proposal_sha256": proposal_hash, "candidate_source_path": str(source_path),
        "candidate_source_sha256": source_sha, "candidate_patch_path": str(patch_path),
        "candidate_patch_sha256": spec.sha256, "target_path": target_path,
        "target_pre_sha256": current_sha, "approved_scope": list(spec.files),
        "semantic_operations": ["UPDATE"], "proposal_only": True,
        "repository_write": False, "execution_authorized": False,
        "proposal_governance_binding_path": (
            str(source_root / "proposal_governance_binding.json")
            if proposal_governance_binding else None),
        "proposal_governance_binding_sha256": (
            proposal_governance_binding.get("binding_sha256")
            if proposal_governance_binding else None),
    }
    binding["kx108_pre"] = _prepare_native_pre_dossier(
        spec=spec, source_path=source_path, proposal_id=proposal_id,
        proposal_sha256=proposal_hash, proposal_path=proposal_file,
        repo_root=root, session_id=session_id,
        execution_worktree_path=execution_worktree_path,
        sigma_qualification=(binding.get("sigma") or {}).get("tooling_build_rule_qualification_dossier"),
        constitutional_context_binding=constitutional_binding,
        proposal_governance_binding=proposal_governance_binding,
    )
    binding["constitutional_context_binding"] = constitutional_binding
    binding["proposal_governance_binding"] = proposal_governance_binding
    pre_dossier = binding["kx108_pre"]
    binding["writer_post"] = dict(pre_dossier.get("writer_post") or {})
    binding["transaction_identity"] = {
        "proposal_id": proposal_id, "proposal_sha256": proposal_hash,
        "batch_execution_id": (pre_dossier.get("execution_envelope") or {}).get("batch_execution_id"),
        "child_execution_id": (pre_dossier.get("execution_envelope") or {}).get("child_execution_id"),
        "approval_id": None,
        "pre_context_id": ((pre_dossier.get("pre_context") or {}).get("record") or {}).get("context_id"),
        "pre_context_record_hash": ((pre_dossier.get("pre_context") or {}).get("record") or {}).get("context_record_hash"),
        "execution_authority_hash": (pre_dossier.get("execution_envelope") or {}).get("execution_authority_hash"),
        "candidate_patch_sha256": spec.sha256,
        "target_pre_sha256": current_sha,
    }
    from scripts.obsidia_constitutional_jurisdiction_v1 import prepare_transaction_causal_trace
    sigma_dossier_hash = hashlib.sha256(json.dumps(
        binding.get("sigma", {}).get("tooling_build_rule_qualification_dossier", {}),
        sort_keys=True, separators=(",", ":"), ensure_ascii=False,
    ).encode("utf-8")).hexdigest()
    binding["causal_trace"] = prepare_transaction_causal_trace(
        transaction_binding={**binding["transaction_identity"],
            "proposal_sha256": proposal_hash,
            "candidate_patch_sha256": spec.sha256},
        contributions=[
            {"actor_ref": "agent:obsidure", "causal_role": "PROPOSAL_PREPARED",
             "evidence_refs": [f"sha256:{proposal_hash}", f"sha256:{source_sha}"]},
            {"actor_ref": "agent:sigma:aggregate4", "causal_role": "ADVISORY_QUALIFICATION",
             "evidence_refs": [f"sha256:{sigma_dossier_hash}"]},
        ],
        unknown_stages=[
            "HUMAN_APPROVAL_NOT_RECORDED", "C132_INDEPENDENT_ATTESTATION_MISSING",
            "KX108_PRE_RESULT_NOT_AUTHENTICATED", "WRITER_NOT_INVOKED",
            "POST_NOT_OCCURRED", "TARGET_EFFECTS_NOT_OBSERVED",
        ],
    )
    trace_root = Path(str(pre_dossier.get("dossier_root") or "")).resolve()
    expected_trace_root = (local_app_data / "Obsidia" / "p1_native_pre").resolve()
    trace_path = trace_root / "constitutional_causal_trace.json"
    try:
        trace_root.relative_to(expected_trace_root)
        if not trace_root.is_dir() or trace_root.is_symlink() or trace_path.exists():
            raise ValueError("CAUSAL_TRACE_DOSSIER_TARGET_INVALID_OR_EXISTS")
        trace_bytes = json.dumps(binding["causal_trace"], sort_keys=True,
                                 indent=2, ensure_ascii=False).encode("utf-8")
        trace_path.write_bytes(trace_bytes)
        binding["causal_trace_artifact"] = {
            "status": "CANDIDATE_TRACE_SIDECAR_STORED",
            "path": str(trace_path),
            "sha256": hashlib.sha256(trace_bytes).hexdigest(),
            "included_in_kx108_kernel_input": False,
        }
    except (OSError, ValueError):
        binding["causal_trace_artifact"] = {
            "status": "TRACE_SIDECAR_NOT_STORED",
            "reason": "CANDIDATE_DOSSIER_PATH_UNAVAILABLE_OR_UNSAFE",
            "included_in_kx108_kernel_input": False,
        }
    binding["transaction_status"] = "CANDIDATE_PREPARED_AWAITING_FRESH_HUMAN_APPROVAL_AND_NATIVE_EVIDENCE"
    binding["approval_id"] = None
    binding["writer_invoked"] = False
    binding["target_mutated"] = False
    binding["post_decision_invoked"] = False
    return binding


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Inspect and qualify an Obsidure candidate patch; no APPLY or authority."
    )
    parser.add_argument("--patch", help="Exact UTF-8 unified diff")
    parser.add_argument("--native-proposal", help="Persisted native Obsidure repair_proposal.json")
    parser.add_argument("--objective")
    parser.add_argument("--session-id", required=True)
    parser.add_argument("--repo-root", default=str(RUNTIME_ROOT))
    parser.add_argument("--execution-worktree", help="Registered, clean execution worktree; observed read-only")
    args = parser.parse_args(argv)
    try:
        if bool(args.patch) == bool(args.native_proposal):
            raise ValueError("PROVIDE_EXACTLY_ONE_OF_PATCH_OR_NATIVE_PROPOSAL")
        if args.native_proposal:
            result = prepare_transaction_from_native_obsidure_proposal(
                proposal_path=args.native_proposal, repo_root=args.repo_root,
                session_id=args.session_id, execution_worktree_path=args.execution_worktree)
        else:
            if not args.objective:
                raise ValueError("OBJECTIVE_REQUIRED_WITH_PATCH")
            result = evaluate_patch_file(args.patch, objective=args.objective,
                                         repo_root=args.repo_root, session_id=args.session_id)
    except Exception as exc:  # fail closed at the CLI boundary
        result = {
            "status": "HOLD",
            "reason": f"{type(exc).__name__}:{exc}",
            "sovereign_allow": False,
            "governed_writer_invoked": False,
        }
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
    return 0 if (result.get("candidate_check") == "PASS" or
                 result.get("transaction_status", "").startswith("CANDIDATE_PREPARED")) else 2


if __name__ == "__main__":
    raise SystemExit(main())
