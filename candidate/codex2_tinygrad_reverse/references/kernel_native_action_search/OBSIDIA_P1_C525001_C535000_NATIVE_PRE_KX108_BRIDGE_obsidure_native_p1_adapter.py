"""Native Obsidure -> P1 candidate chain. Lab-only; no application or authority."""
from __future__ import annotations
import hashlib, json, os, re, subprocess, sys, uuid
from pathlib import Path

LAB = Path(__file__).resolve().parent
RUNTIME = LAB / "runtime"
REPO_FOR_PROVENANCE = Path(r"C:\Users\User\Desktop\OBSIDIA_REORGANISATION\X108\WORKTREES\obsidia-f7-cli-handoff")
P1_BASE_SHA = "064c3e87192b84cb9d7bea2770ac70c83f8f8882"
if str(RUNTIME) not in sys.path: sys.path.insert(0, str(RUNTIME))
if str(RUNTIME / "scripts") not in sys.path: sys.path.insert(0, str(RUNTIME / "scripts"))

from obsidure_p1_git_contract import inspect_agent
from scripts.obsidia_candidate_patch_v1 import load_candidate_patch_file, bind_candidate_to_objective, check_candidate_patch, apply_candidate_patch
from scripts.obsidia_build import compute_plan, cmd_execute
from sigma.contracts import ToolingBuildState
from sigma.domains.tooling_build_agents import build_tooling_build_agents
from obsidia_governance_runtime_v1 import ObsidiaGovernanceRuntime


def _new_file_diff(path: str, content: str) -> str:
    lines=content.splitlines()
    diff=[f"diff --git a/{path} b/{path}\n", "new file mode 100644\n", "--- /dev/null\n", f"+++ b/{path}\n", f"@@ -0,0 +1,{len(lines)} @@\n"]
    diff.extend("+"+line+"\n" for line in lines)
    if content and not content.endswith("\n"):
        diff.append("\\ No newline at end of file\n")
    return "".join(diff)


def _latest_proposal() -> Path:
    root=RUNTIME / "_PATCH_PROPOSALS"
    candidates=list(root.glob("*/proposal.json")) if root.exists() else []
    if not candidates: raise RuntimeError("OBSIDURE_PROPOSAL_NOT_PERSISTED")
    return max(candidates,key=lambda p:p.stat().st_mtime_ns)


def run_native_chain(objective: str) -> dict:
    if not isinstance(objective,str) or not objective.strip():
        return {"status":"HOLD_INVALID_REQUEST","reason":"OBJECTIVE_REQUIRED","execution_authorized":False}
    agent_path=RUNTIME / "periphery" / "agents" / "agent_obsidure.py"
    trust=inspect_agent(agent_path,REPO_FOR_PROVENANCE)
    # Lab execution is explicitly isolated and limited to proposal generation.
    # Signature status is carried forward; it is not converted into trust or production permission.
    if trust.get("actual_sha256") != trust.get("git_blob_sha256") or trust.get("commit") is None:
        return {"status":"HOLD_SOURCE_PROVENANCE_MISMATCH","source_trust":trust,"execution_authorized":False}
    req_id=str(uuid.uuid4())
    rel=f"periphery/p1_candidates/obsidure_{req_id.replace('-', '')}.py"
    requested=f"{objective.strip()} Target file: {rel}." 
    env=os.environ.copy()
    env["PYTHONIOENCODING"]="utf-8"
    env["OBSIDIA_API_BASE"]="http://127.0.0.1:9"
    env["PYTHONPATH"]=str(RUNTIME)
    proc=subprocess.run([sys.executable,str(RUNTIME/"scripts"/"obsidure_cli.py"),"--objective",requested,"--api",env["OBSIDIA_API_BASE"],"--quiet"],cwd=RUNTIME,env=env,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=30)
    (LAB/"raw"/f"obsidure_cli_{req_id}.stdout.txt").write_text(proc.stdout,encoding="utf-8")
    (LAB/"raw"/f"obsidure_cli_{req_id}.stderr.txt").write_text(proc.stderr,encoding="utf-8")
    if proc.returncode != 0:
        return {"request_id":req_id,"status":"HOLD_OBSIDURE_EXECUTION_FAILED","exit_code":proc.returncode,"stdout":proc.stdout[-2000:],"stderr":proc.stderr[-2000:],"source_trust":trust,"execution_authorized":False}
    proposal_path=_latest_proposal()
    proposal=json.loads(proposal_path.read_text(encoding="utf-8"))
    patches=proposal.get("patches",[])
    candidate=next((p for p in patches if p.get("action")=="CREATE_PYTHON_PERIPHERAL" and p.get("path")==rel),None)
    if candidate is None:
        return {"request_id":req_id,"status":"HOLD_NO_CANDIDATE_PATCH","proposal_path":str(proposal_path),"proposal":proposal,"source_trust":trust,"execution_authorized":False}
    candidate_source=Path(candidate["sandbox_path"])
    if not candidate_source.is_file(): raise RuntimeError("OBSIDURE_CANDIDATE_BYTES_MISSING")
    if not candidate_source.resolve().is_relative_to(RUNTIME.resolve()): raise RuntimeError("OBSIDURE_CANDIDATE_ESCAPES_LAB_RUNTIME")
    content=candidate_source.read_text(encoding="utf-8")
    patch_path=LAB/"candidate_patches"/f"{req_id}.patch"
    patch_path.parent.mkdir(parents=True,exist_ok=True)
    patch_path.write_text(_new_file_diff(rel,content),encoding="utf-8",newline="\n")
    spec=load_candidate_patch_file(patch_path,RUNTIME)
    bound=bind_candidate_to_objective(requested,spec)
    valid,check_message=check_candidate_patch(spec,RUNTIME)
    if not valid:
        return {"request_id":req_id,"status":"HOLD_CANDIDATE_STRUCTURAL_CHECK_FAILED","candidate_sha256":spec.sha256,"check_message":check_message,"execution_authorized":False}
    plan=compute_plan(bound,P1_BASE_SHA,repo_root=RUNTIME,explicit_scope=list(spec.files))
    state=ToolingBuildState(session_id=req_id,objective=bound,base_sha=P1_BASE_SHA,manifest_hash=spec.sha256,diff_hash=spec.sha256,
        approved_scope=list(spec.files),actual_touched_files=[],new_files=list(spec.files),deleted_files=[],
        protected_scope_status="CLEAN",human_approval_status="MISSING",obsidure_status="UNKNOWN",
        worktree_isolated=True,branch_isolated=True,auto_commit_disabled=True,auto_push_disabled=True,auto_merge_disabled=True,
        tests_results="PARTIAL",gates_results="PARTIAL",first_failure="NO_AUTHENTIC_PRE_OR_HUMAN_APPROVAL",
        commit_status="NOT_COMMITTED",push_status="NOT_PUSHED",merge_status="NOT_MERGED",
        unknowns=["INDEPENDENT_MEASURE_ATTESTATION_MISSING","KX108_PRE_NOT_SUBMITTED"],contradictions=[],risk_flags=["LAB_ONLY_PROPOSAL"] ,decision_authority="KX108_ONLY")
    agents=build_tooling_build_agents()
    votes=[agent.evaluate(state) for agent in agents]
    sigma=ObsidiaGovernanceRuntime().evaluate_tooling_build_advisory(votes)
    # Exercise the real BUILD execute boundary. It must stop before plan/token/write/network handling.
    import contextlib,io
    capture=io.StringIO()
    with contextlib.redirect_stdout(capture):
        build_exit=cmd_execute(bound,"",repo_root=RUNTIME,state_dir=LAB/"build_state",explicit_scope=list(spec.files),candidate_patch_spec=spec)
    build_boundary=capture.getvalue().strip()
    try:
        apply_candidate_patch(spec,RUNTIME)
        direct_apply="UNEXPECTED_RETURN"
    except PermissionError as exc:
        direct_apply=str(exc)
    return {"request_id":req_id,"status":"PROPOSAL_READY_GOVERNANCE_HOLD","proposal_id":proposal.get("proposal_id"),"proposal_status":proposal.get("status"),
        "proposal_path":str(proposal_path),"proposal_source_sha256":hashlib.sha256(candidate_source.read_bytes()).hexdigest(),
        "candidate_patch_path":str(patch_path),"candidate_patch_sha256":spec.sha256,"candidate_files":list(spec.files),
        "structural_validation":{"loaded":True,"git_apply_check":valid,"message":check_message,"plan_status":plan.get("status"),"scope_mode":plan.get("scope_mode"),"candidate_files":plan.get("candidate_files"),"approved_scope_proposal":plan.get("approved_scope_proposal"),"decision_authority":plan.get("decision_authority"),"auto_commit":plan.get("auto_commit"),"auto_push":plan.get("auto_push"),"auto_merge":plan.get("auto_merge")},
        "sigma":{"status":sigma.get("status"),"advisory":sigma.get("advisory"),"votes":[{"agent_id":v.agent_id,"proposed_verdict":v.proposed_verdict,"confidence":v.confidence,"unknowns":v.unknowns,"contradictions":v.contradictions,"risk_flags":v.risk_flags,"rule_id":v.rule_id,"authority_level":str(v.authority_level)} for v in votes],"action_ticket_issued":sigma.get("action_ticket_issued"),"execution_authorized":sigma.get("execution_authorized")},
        "kx108_boundary":{"build_execute_exit":build_exit,"observed":build_boundary,"real_kx108_request_sent":False,"reason":"BUILD_C12201_EARLY_QUARANTINE_NO_AUTHENTIC_PRE"},
        "direct_apply":{"result":direct_apply},"source_trust":trust,"target_applied":False,"commit_created":False,"lab_execution_performed":True,"canonical_execution_authorized":False,"commit_signature_verified":False,"release":"HOLD","decision_authority":"KX108_ONLY","execution_authorized":False}
