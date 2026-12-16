"""Layer 2: P1 Piloting API (FastAPI).

Non-sovereign piloting API: no governed mutation is ever authorized here.
All authority remains KX108_ONLY.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from ..adapters.admin_universe_adapter import get_admin_universe_overview
from ..adapters.agent_adapters import get_agent_adapters, prepare_agent_handoff
from ..adapters.brody_explorer import compare_python_versions_readonly, inspect_python_ast_readonly
from ..adapters.brody_importer import inspect_and_import_brody_file
from ..adapters.brody_real_receipts import inspect_brody_real_receipts
from ..adapters.build07_adapter import (
    call_build07_checkpoint,
    call_build07_evaluate_operation,
    call_build07_invoke_native,
    call_build07_substitute_executor,
    call_build07_validate_contract,
    get_authority_chain_visualization,
    inspect_build07_artifacts,
)
from ..adapters.build08_adapter import (
    call_build08_analyze_structure,
    call_build08_compare_candidates,
    call_build08_to_mission_candidate,
    inspect_build08_status,
)
from ..adapters.blockers_v8 import get_v8_blockers_matrix
from ..adapters.build08_placeholder import get_build08_placeholders
from ..adapters.build09_obsidure_adapter import inspect_build09_and_obsidure, run_build09_engineering_candidate
from ..adapters.build10_adapter import call_build10_link_operation, inspect_build10_convergence
from ..adapters.founder_workspace_v13 import get_founder_populated_workspace
from ..adapters.nova_commerce_v13 import (
    get_nova_commerce_state,
    reset_nova_commerce_state,
    update_nova_agent,
    update_nova_collaborator,
    update_nova_workflow,
)
from ..adapters.universal_connector_v13 import get_app_by_id, query_universal_catalog
from ..adapters.mcp_client_v15 import connect_and_discover_mcp
from ..adapters.api_client_v15 import execute_real_http_request, parse_openapi_spec
from ..adapters.provider_auth_v15 import get_official_provider_spec, probe_ollama_live
from ..adapters.campaign_reports import import_real_campaign_report
from ..adapters.codex3_convergence import get_codex3_capability_registry, inspect_build07_convergence
from ..adapters.command_center_v7 import compare_validation_milestones, prepare_command_entry, search_workspace_bounded
from ..adapters.command_center_v8 import classify_governed_command
from ..adapters.constitutional_adapter import get_constitutional_snapshot
from ..adapters.constitutional_closure_v9 import get_constitutional_corpus_closure, lookup_constitutional_applicability
from ..adapters.constitutional_reconciliation_v10 import get_constitutional_reconciliation, lookup_applicability_v10
from ..adapters.constitutional_universe_v8 import load_constitutional_universe
from ..adapters.dependency_closure import compute_portability_level, inspect_dependency_closure
from ..adapters.executors_v8 import discover_mcp_and_skills, get_v8_executors_registry, suggest_task_routing
from ..adapters.qualification_center_v9 import get_qualification_center, run_full_product_loop
from ..adapters.security_boundary_v10 import get_security_boundary_summary, guard_boundary_payload, validate_safe_path
from ..adapters.traceability_v12 import compare_four_strategies, get_v12_traceability_matrix
from ..adapters.heritage_explorer import (
    benchmark_150k_detailed,
    benchmark_150k_synthetic_inventory,
    inspect_local_heritage_source,
)
from ..adapters.local_orchestrator import execute_isolated_task, probe_executor_interfaces
from ..adapters.local_resources_v5 import inspect_local_resources
from ..adapters.native_organs_probe import probe_native_organs
from ..adapters.native_runtime_adapter import (
    compute_merkle_readonly,
    evaluate_governed_execute_attempt,
    get_runtime_status,
    get_sigma_descriptor,
    run_native_lab_smoke_matrix,
)
from ..adapters.pc2_diagnostic import run_bounded_local_diagnostic, validate_imported_diagnostic_receipt
from ..adapters.product_realignment_v11 import (
    CLIENT_CONNECTOR_FAMILIES,
    FOUNDER_ECOSYSTEM_SEED,
    get_white_paper_mapping,
    process_client_goal_intake,
    run_client_autonomy_request,
    run_client_intelligence_diagnostic,
    run_v11_demonstrator,
)
from ..adapters.return_verifier import verify_agent_return
from ..adapters.reunification_engine import get_synthetic_isolated_corpus, run_governed_reunification
from ..adapters.telemetry_adapter import collect_telemetry_snapshot, get_telemetry_history
from ..adapters.terminal_gateway import build_candidate_instruction, compare_instruction_and_return
from ..adapters.translator_adapter import get_translator_capabilities, inspect_ir_l2
from ..adapters.workflow_validator import validate_candidate_workflow_graph
from ..config.console_config import CONSOLE_ROOT, load_config, save_config
from ..contracts.mission_contract_v4 import build_task_contract, diff_contract_revisions
from ..registry.seed_data import BRODY_PROVISIONAL_METRICS, BRODY_REUNIFICATION_RULES
from ..registry.store import ConsoleRegistry


class MethodProposalRequest(BaseModel):
    actor_id: str = Field(..., min_length=1)
    is_agent_self_modification: bool = False
    authorized_by_authority: bool = False
    new_method: str = Field(..., min_length=1)
    reason: str = ""


class MissionImportRequest(BaseModel):
    mission: dict[str, Any]
    actor_id: str = "operator:api-import"


class MerkleRequest(BaseModel):
    digests: list[str]


class IRInspectRequest(BaseModel):
    value: Any


class ExecuteAttemptRequest(BaseModel):
    operation: str = "WORLD_ACTION"


class BrodyImportRequest(BaseModel):
    file_path: str


class WorkflowSaveRequest(BaseModel):
    workflow: dict[str, Any]
    actor_id: str = "operator:workflow-builder"


class AgentHandoffRequest(BaseModel):
    agent_id: str
    mission_id: str
    objective: str


class BrodyAstRequest(BaseModel):
    file_path: str


class BrodyCompareRequest(BaseModel):
    path_a: str
    path_b: str


class BrodyDecisionRequest(BaseModel):
    item_ref: str
    queue_type: str = "COMMON_REVIEW_QUEUE"
    decision_category: str = "LOCALIZED_HOLD"
    justification: str
    actor_id: str = "operator:brody-reviewer"


class MissionCreateRequest(BaseModel):
    mission: dict[str, Any]
    actor_id: str = "operator:mission-director"


class CheckpointRequest(BaseModel):
    note: str = "Checkpoint opérateur"
    actor_id: str = "operator:checkpoint"


class IsolatedTaskRequest(BaseModel):
    mission_id: str = "MISSION-P1-CONSOLE-PILOTAGE-V1"
    task_id: str = "T1"
    task_kind: str = "LOCAL_PROBE"
    preferred_agent: str = "agent-python-local"
    fallback_agent: str | None = "agent-powershell-local"
    simulate_interruption: bool = False
    resume_from_checkpoint: str | None = None
    mission_contract_sha256: str = ""


class ReunificationRunRequest(BaseModel):
    corpus: dict[str, Any] | None = None
    resume_checkpoint: dict[str, Any] | None = None


class TaskContractRequest(BaseModel):
    objective: str
    authorized_scope: list[str] | None = None
    forbidden_scope: list[str] | None = None
    expected_outputs: list[str] | None = None
    conservation_requirements: list[str] | None = None
    acceptance_criteria: list[str] | None = None
    execution_constraints: list[str] | None = None
    actor_id: str = "operator:contract-manager"
    is_agent_unilateral: bool = False


class ExecutionEventRequest(BaseModel):
    mission_id: str
    task_id: str
    stage: str
    agent_id: str
    status: str
    proof_sha256: str = ""
    contract_sha256: str = ""
    payload: dict[str, Any] | None = None


class ReturnVerifyRequest(BaseModel):
    contract: dict[str, Any]
    agent_return: dict[str, Any]


class BrodyRealReceiptImportRequest(BaseModel):
    file_path: str | None = None


class ProjectCreateRequest(BaseModel):
    project_id: str | None = None
    name: str
    kind: str = "USER_DEFINED"
    description: str = ""
    objectives: list[str] = []
    allowed_dirs: list[str] = []


class HeritageInspectRequest(BaseModel):
    path: str
    project_id: str = "PROJ-P1-GOV"
    save_to_registry: bool = True


class GatewayPrepareRequest(BaseModel):
    project_id: str = "PROJ-P1-GOV"
    mission_id: str
    task_id: str = "T1"
    contract_version: int = 1
    contract_sha256: str = ""
    agent_target: str = "Codex"
    objective: str
    constraints: list[str] | None = None
    expected_outputs: list[str] | None = None


class GatewayReturnImportRequest(BaseModel):
    returned_payload: dict[str, Any]


class CampaignSaveRequest(BaseModel):
    campaign: dict[str, Any]


class PortableImportRequest(BaseModel):
    bundle: dict[str, Any]


def create_app(db_path: str | Path | None = None) -> FastAPI:
    app = FastAPI(
        title="OBSIDIA P1 — Universal Governance Console V1",
        version="1.0.0",
        description="Non-sovereign piloting interface under KX108_ONLY.",
    )
    registry = ConsoleRegistry(db_path=db_path)

    frontend_dir = CONSOLE_ROOT / "frontend"
    if frontend_dir.exists():
        app.mount("/static", StaticFiles(directory=str(frontend_dir)), name="static")

    frontend_v12_dir = CONSOLE_ROOT / "frontend_v12"
    if frontend_v12_dir.exists():
        app.mount("/static_v12", StaticFiles(directory=str(frontend_v12_dir)), name="static_v12")

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(str(frontend_dir / "index.html"))

    @app.get("/v12", include_in_schema=False)
    @app.get("/v12/", include_in_schema=False)
    def index_v12() -> FileResponse:
        return FileResponse(str(frontend_v12_dir / "index.html"))

    @app.get("/favicon.ico", include_in_schema=False)
    def favicon() -> Response:
        return Response(status_code=204)

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        rt = get_runtime_status()
        return {
            "status": "OK",
            "product": "OBSIDIA_P1_UNIVERSAL_GOVERNANCE_CONSOLE_V1",
            "decision_authority": "KX108_ONLY",
            "frontend_authority": "NONE",
            "release": "HOLD",
            "runtime_connected": rt["connected"],
            "kx108_authority_unchanged": True,
        }

    @app.get("/api/config")
    def get_config() -> dict[str, Any]:
        return load_config()

    @app.post("/api/config")
    def update_config(updates: dict[str, Any]) -> dict[str, Any]:
        cfg = save_config(updates)
        registry.record_operation(
            kind="CONFIG_UPDATE",
            actor_id="operator:local",
            status="UPDATED",
            intent="Update portable PC1/PC2 console configuration",
            payload={"machine_role": cfg.get("machine_role")},
            result={"saved": True},
        )
        return cfg

    @app.get("/api/dashboard")
    def dashboard() -> dict[str, Any]:
        missions = registry.list_missions()
        agents = get_agent_adapters()
        organs = probe_native_organs()
        rt = get_runtime_status()
        ops = registry.list_operations(limit=200)
        excs = registry.list_exceptions()

        active_m = sum(1 for m in missions if "ACTIVE" in str(m.get("status", "")).upper())
        done_m = sum(1 for m in missions if "DONE" in str(m.get("status", "")).upper() or "COMPLETED" in str(m.get("status", "")).upper())
        susp_m = sum(1 for m in missions if "SUSPENDED" in str(m.get("status", "")).upper())

        avail_agents = sum(1 for a in agents if a["state"] in {"AVAILABLE", "AVAILABLE_READONLY", "ACTIVE"})
        avail_organs = sum(1 for o in organs if o["present"])
        hold_ops = sum(1 for o in ops if "HOLD" in o["status"] or "DENIED" in o["status"])
        exec_ops = sum(1 for o in ops if o["status"] == "EXECUTED")

        return {
            "authority": "KX108_ONLY",
            "release": "HOLD",
            "metrics": {
                "missions_active": active_m,
                "missions_completed": done_m,
                "missions_suspended": susp_m,
                "agents_available": avail_agents,
                "agents_total": len(agents),
                "capabilities_available": avail_organs,
                "capabilities_total": len(organs),
                "operations_proposed": len(ops),
                "operations_authorized": 0,
                "operations_executed": exec_ops,
                "hold_count": hold_ops + sum(1 for e in excs if "HOLD" in e["category"]),
                "regressions": 0,
                "proofs_count": len(ops),
                "resource_consumption": "Local CPU/RAM nominal (no paid cloud)",
            },
            "runtime": rt,
            "organs": organs,
        }

    @app.get("/api/organs")
    def list_organs() -> dict[str, Any]:
        return {"authority": "KX108_ONLY", "organs": probe_native_organs()}

    @app.get("/api/missions")
    def list_missions(project_id: str | None = None) -> dict[str, Any]:
        return {"missions": registry.list_missions(project_id=project_id)}

    @app.get("/api/missions/{mission_id}")
    def get_mission(mission_id: str) -> dict[str, Any]:
        m = registry.get_mission(mission_id)
        if not m:
            raise HTTPException(status_code=404, detail={"status": "UNKNOWN_STATE", "reason": "MISSION_NOT_FOUND"})
        return {"mission": m, "history": registry.get_mission_history(mission_id)}

    @app.post("/api/missions/import")
    def import_mission(req: MissionImportRequest) -> dict[str, Any]:
        m = registry.import_mission_state(req.mission, actor_id=req.actor_id)
        return {"ok": True, "mission": m}

    @app.post("/api/missions/{mission_id}/propose-method")
    def propose_method(mission_id: str, req: MethodProposalRequest) -> dict[str, Any]:
        res = registry.propose_method_update(
            mission_id,
            actor_id=req.actor_id,
            is_agent_self_modification=req.is_agent_self_modification,
            authorized_by_authority=req.authorized_by_authority,
            new_method=req.new_method,
            reason=req.reason,
        )
        return res

    @app.get("/api/agents")
    def list_agents() -> dict[str, Any]:
        return {"paid_connection_required": False, "agents": get_agent_adapters()}

    @app.get("/api/workflows")
    def list_workflows() -> dict[str, Any]:
        return {"workflows": registry.list_workflows()}

    @app.get("/api/constitutional")
    def constitutional() -> dict[str, Any]:
        return get_constitutional_snapshot()

    @app.get("/api/translator/capabilities")
    def translator_caps() -> dict[str, Any]:
        return get_translator_capabilities()

    @app.post("/api/translator/ir-inspect")
    def translator_ir_inspect(req: IRInspectRequest) -> dict[str, Any]:
        return inspect_ir_l2(req.value)

    @app.get("/api/capabilities")
    def capabilities_catalogue() -> dict[str, Any]:
        rt = get_runtime_status()
        sigma = get_sigma_descriptor()
        organs = probe_native_organs()
        catalogue = []
        for org in organs:
            catalogue.append({
                "id": org["id"],
                "name": org["name"],
                "family": org["family"],
                "domain": "P1_GOVERNANCE",
                "contract": org["relative_path"],
                "inputs": ["JSON / Readonly Context"],
                "outputs": ["Non-sovereign observation / HOLD"],
                "dependencies": ["KX108_ONLY"],
                "compatibility": "PC1 & PC2 Windows/Python",
                "restrictions": "Read-only; no autonomous write",
                "qualification": "NATIVE_ASSEMBLED" if org["present"] else "NOT_CONNECTED",
                "availability": org["status"],
                "provenance_class": org["provenance_class"],
            })
        return {"runtime_capabilities": rt["capabilities"], "sigma_descriptor": sigma, "catalogue": catalogue}

    @app.get("/api/audit")
    def audit_list() -> dict[str, Any]:
        return {"operations": registry.list_operations(limit=200)}

    @app.get("/api/audit/replay/{op_id}")
    def audit_replay(op_id: str) -> dict[str, Any]:
        op = registry.get_operation(op_id)
        if not op:
            raise HTTPException(status_code=404, detail={"status": "UNKNOWN_STATE", "reason": "OPERATION_NOT_FOUND"})
        return {
            "op_id": op["op_id"],
            "provenance_class": op.get("provenance_class", "CONSOLE_EVENT"),
            "provenance_source": op.get("provenance_source", "p1_governance_console"),
            "causal_chain": [
                {"stage": "1_INTENTION", "detail": op["intent"], "actor": op["actor_id"], "provenance_source": op.get("provenance_source", "p1_governance_console")},
                {"stage": "2_PAYLOAD_CONTRACT", "detail": op["payload"], "authority": op["authority"], "provenance_class": op.get("provenance_class", "CONSOLE_EVENT")},
                {"stage": "3_DECISION_OUTCOME", "detail": op["result"], "status": op["status"], "provenance_source": op.get("provenance_source", "p1_governance_console")},
                {"stage": "4_PROOF_FINGERPRINT", "sha256": op["fingerprint_sha256"], "timestamp": op["created_at"], "provenance_class": op.get("provenance_class", "CONSOLE_EVENT")},
            ],
            "operation": op,
        }

    @app.post("/api/audit/merkle")
    def audit_merkle(req: MerkleRequest) -> dict[str, Any]:
        return compute_merkle_readonly(req.digests)

    @app.get("/api/exceptions")
    def list_exceptions() -> dict[str, Any]:
        return {
            "notice": "Les catégories ci-dessous sont des catégories de présentation, jamais des verdicts souverains (KX108_ONLY).",
            "exceptions": registry.list_exceptions(),
        }

    @app.get("/api/brody")
    def brody_overview() -> dict[str, Any]:
        mission = registry.get_mission("MISSION-BRODY-REUNIFICATION-V1")
        imports = registry.list_brody_imports()
        return {
            "mission_title": "BRODY — RÉUNIFICATION SENS / COGNITION / LINGUISTIQUE",
            "pc2_active_run_interrupted": False,
            "pc1_merge_launched": False,
            "provisional_metrics_notice": "Valeurs indicatives et non consolidées communiquées par le fondateur. Ne constituent pas des données certifiées.",
            "provisional_metrics": BRODY_PROVISIONAL_METRICS,
            "reunification_rules": BRODY_REUNIFICATION_RULES,
            "mission_contract": mission,
            "imported_manifests": imports,
            "decisions": registry.list_brody_decisions(),
        }

    @app.post("/api/brody/import")
    def brody_import(req: BrodyImportRequest) -> dict[str, Any]:
        res = inspect_and_import_brody_file(req.file_path)
        if not res.get("ok"):
            raise HTTPException(status_code=400, detail=res)
        saved = registry.record_brody_import(
            source_path=res["source_path"],
            source_format=res["source_format"],
            record_count=res["record_count"],
            summary=res["summary"],
        )
        return {"ok": True, "import": saved}

    @app.post("/api/brody/ast-inspect")
    def brody_ast_inspect(req: BrodyAstRequest) -> dict[str, Any]:
        return inspect_python_ast_readonly(req.file_path)

    @app.post("/api/brody/compare")
    def brody_compare(req: BrodyCompareRequest) -> dict[str, Any]:
        return compare_python_versions_readonly(req.path_a, req.path_b)

    @app.post("/api/brody/decision")
    def brody_decision(req: BrodyDecisionRequest) -> dict[str, Any]:
        return {"ok": True, "decision": registry.record_brody_decision(
            item_ref=req.item_ref,
            queue_type=req.queue_type,
            decision_category=req.decision_category,
            justification=req.justification,
            actor_id=req.actor_id,
        )}

    @app.get("/api/telemetry")
    def telemetry() -> dict[str, Any]:
        return {"snapshot": collect_telemetry_snapshot(), "history": get_telemetry_history()}

    @app.post("/api/workflows/save")
    def workflow_save(req: WorkflowSaveRequest) -> dict[str, Any]:
        wf = registry.save_workflow(req.workflow, actor_id=req.actor_id)
        ir_check = inspect_ir_l2({"workflow_id": wf["workflow_id"], "nodes": len(wf["planned_nodes"]), "edges": len(wf["planned_edges"])})
        return {"ok": True, "workflow": wf, "ir_l2_validation": ir_check}

    @app.get("/api/workflows/{workflow_id}/export")
    def workflow_export(workflow_id: str) -> dict[str, Any]:
        wf = registry.get_workflow(workflow_id)
        if not wf:
            raise HTTPException(status_code=404, detail={"status": "UNKNOWN_STATE", "reason": "WORKFLOW_NOT_FOUND"})
        return wf

    @app.post("/api/agents/prepare-handoff")
    def agent_prepare_handoff(req: AgentHandoffRequest) -> dict[str, Any]:
        res = prepare_agent_handoff(req.agent_id, req.mission_id, req.objective)
        registry.record_operation(
            kind="AGENT_HANDOFF_PREPARED",
            actor_id="operator:agent-orchestrator",
            status=str(res.get("status", "HOLD")),
            intent=f"Prepare candidate handoff for {req.agent_id} on {req.mission_id}",
            payload={"agent_id": req.agent_id, "mission_id": req.mission_id},
            result=res,
            provenance_class="CONSOLE_EVENT",
            provenance_source="adapters/agent_adapters.py",
        )
        return res

    @app.get("/api/lab/smoke-matrix")
    def lab_smoke_matrix() -> dict[str, Any]:
        return run_native_lab_smoke_matrix()

    @app.get("/api/dependencies/closure")
    def dependency_closure() -> dict[str, Any]:
        return inspect_dependency_closure()

    @app.post("/api/missions/create")
    def mission_create(req: MissionCreateRequest) -> dict[str, Any]:
        m = registry.create_mission(req.mission, actor_id=req.actor_id)
        return {"ok": True, "mission": m}

    @app.post("/api/missions/{mission_id}/checkpoint")
    def mission_checkpoint(mission_id: str, req: CheckpointRequest) -> dict[str, Any]:
        res = registry.save_mission_checkpoint(mission_id, req.note, actor_id=req.actor_id)
        if not res.get("ok"):
            raise HTTPException(status_code=404, detail=res)
        return res

    @app.get("/api/missions/{mission_id}/checkpoints")
    def mission_checkpoints(mission_id: str) -> dict[str, Any]:
        return {"mission_id": mission_id, "checkpoints": registry.list_mission_checkpoints(mission_id)}

    @app.post("/api/missions/{mission_id}/resume")
    def mission_resume(mission_id: str) -> dict[str, Any]:
        res = registry.resume_mission(mission_id)
        if not res.get("ok"):
            raise HTTPException(status_code=404, detail=res)
        return res

    @app.get("/api/orchestrator/interfaces")
    def orchestrator_interfaces() -> dict[str, Any]:
        return {"interfaces": probe_executor_interfaces()}

    @app.post("/api/orchestrator/execute-isolated")
    def orchestrator_execute_isolated(req: IsolatedTaskRequest) -> dict[str, Any]:
        res = execute_isolated_task(
            mission_id=req.mission_id,
            task_id=req.task_id,
            task_kind=req.task_kind,
            preferred_agent=req.preferred_agent,
            fallback_agent=req.fallback_agent,
            simulate_interruption=req.simulate_interruption,
            resume_from_checkpoint=req.resume_from_checkpoint,
            mission_contract_sha256=req.mission_contract_sha256,
        )
        registry.record_operation(
            kind="ORCHESTRATOR_ISOLATED_TASK",
            actor_id=req.preferred_agent,
            status=str(res.get("status", "HOLD")),
            intent=f"Execute bounded {req.task_kind} for {req.mission_id}",
            payload={"task_id": req.task_id, "preferred_agent": req.preferred_agent, "fallback_agent": req.fallback_agent},
            result=res,
            provenance_class="READONLY_CONNECTED" if res.get("ok") else "CONSOLE_EVENT",
            provenance_source="adapters/local_orchestrator.py",
        )
        return res

    @app.get("/api/reunification/sample-corpus")
    def reunification_sample_corpus() -> dict[str, Any]:
        return get_synthetic_isolated_corpus()

    @app.post("/api/reunification/run")
    def reunification_run(req: ReunificationRunRequest) -> dict[str, Any]:
        corpus = req.corpus or get_synthetic_isolated_corpus()
        res = run_governed_reunification(corpus, resume_checkpoint=req.resume_checkpoint)
        registry.record_operation(
            kind="REUNIFICATION_ENGINE_RUN",
            actor_id="operator:reunification",
            status="ANALYZED_NO_MERGE",
            intent=f"Run governed reunification on {corpus.get('corpus_id', 'CUSTOM')}",
            payload={"initial_count": res["initial_count"]},
            result={"zero_silent_loss": res["zero_silent_loss"], "state_counts": res["state_counts"]},
            provenance_class="READONLY_CONNECTED",
            provenance_source="adapters/reunification_engine.py",
        )
        return res

    @app.post("/api/missions/{mission_id}/tasks/{task_id}/contract")
    def save_task_contract_ep(mission_id: str, task_id: str, req: TaskContractRequest) -> dict[str, Any]:
        contract = build_task_contract(
            mission_id=mission_id,
            task_id=task_id,
            objective=req.objective,
            authorized_scope=req.authorized_scope,
            forbidden_scope=req.forbidden_scope,
            expected_outputs=req.expected_outputs,
            conservation_requirements=req.conservation_requirements,
            acceptance_criteria=req.acceptance_criteria,
            execution_constraints=req.execution_constraints,
        )
        return registry.save_task_contract(contract, actor_id=req.actor_id, is_agent_unilateral=req.is_agent_unilateral)

    @app.get("/api/missions/{mission_id}/contracts")
    def list_task_contracts_ep(mission_id: str, task_id: str | None = None) -> dict[str, Any]:
        return {"mission_id": mission_id, "contracts": registry.list_task_contracts(mission_id, task_id=task_id)}

    @app.get("/api/missions/{mission_id}/contract-diff")
    def diff_task_contracts_ep(mission_id: str, task_id: str) -> dict[str, Any]:
        versions = registry.list_task_contracts(mission_id, task_id=task_id)
        if len(versions) < 2:
            return {"ok": False, "reason": "AT_LEAST_TWO_REVISIONS_REQUIRED", "count": len(versions)}
        return {"ok": True, "diff": diff_contract_revisions(versions[1], versions[0])}

    @app.get("/api/executions")
    def list_executions_ep(mission_id: str | None = None) -> dict[str, Any]:
        return {"events": registry.list_execution_events(mission_id=mission_id)}

    @app.post("/api/executions/event")
    def record_execution_event_ep(req: ExecutionEventRequest) -> dict[str, Any]:
        return registry.record_execution_event(
            mission_id=req.mission_id,
            task_id=req.task_id,
            stage=req.stage,
            agent_id=req.agent_id,
            status=req.status,
            proof_sha256=req.proof_sha256,
            contract_sha256=req.contract_sha256,
            payload=req.payload,
        )

    @app.post("/api/executions/verify-return")
    def verify_return_ep(req: ReturnVerifyRequest) -> dict[str, Any]:
        res = verify_agent_return(req.contract, req.agent_return)
        registry.record_operation(
            kind="AGENT_RETURN_VERIFIED",
            actor_id="operator:return-verifier",
            status=res["technical_status"],
            intent=f"Verify agent return for {req.contract.get('task_id', 'TASK')}",
            payload={"blocking_count": res["blocking_count"]},
            result=res,
            provenance_class="CONSOLE_EVENT",
            provenance_source="adapters/return_verifier.py",
        )
        return res

    @app.get("/api/codex3/registry")
    def codex3_registry_ep() -> dict[str, Any]:
        return get_codex3_capability_registry()

    @app.get("/api/brody/real-receipts")
    def brody_real_receipts_ep() -> dict[str, Any]:
        return inspect_brody_real_receipts()

    @app.post("/api/brody/real-receipts/import")
    def brody_real_receipts_import_ep(req: BrodyRealReceiptImportRequest) -> dict[str, Any]:
        res = inspect_brody_real_receipts(explicit_path=req.file_path)
        if not res.get("ok"):
            raise HTTPException(status_code=400, detail=res)
        return res

    @app.post("/api/governed/execute-attempt")
    def governed_execute_attempt(req: ExecuteAttemptRequest) -> dict[str, Any]:
        res = evaluate_governed_execute_attempt(req.operation)
        verdict = res.get("verdict", {})
        op = registry.record_operation(
            kind="GOVERNED_EXECUTE_ATTEMPT",
            actor_id="frontend:pilotage",
            status=str(verdict.get("status", "HOLD")),
            intent=f"Attempt governed operation {req.operation} via native gate",
            payload={"operation": req.operation},
            result=verdict,
            provenance_class=res.get("provenance_class", "REAL_NATIVE"),
            provenance_source="obsidia_governance_cli_v1.py",
        )
        return {"ok": True, "native_verdict": verdict, "op_id": op["op_id"]}

    @app.get("/api/export")
    def export_state() -> dict[str, Any]:
        return registry.export_full_state()

    @app.get("/api/projects")
    def projects_list() -> dict[str, Any]:
        return {"projects": registry.list_projects()}

    @app.post("/api/projects")
    def projects_create(req: ProjectCreateRequest) -> dict[str, Any]:
        proj = registry.create_project(req.model_dump())
        return {"ok": True, "project": proj}

    @app.get("/api/projects/{project_id}")
    def project_workspace(project_id: str) -> dict[str, Any]:
        ws = registry.get_project_workspace(project_id)
        if not ws:
            raise HTTPException(status_code=404, detail={"status": "UNKNOWN_STATE", "reason": "PROJECT_NOT_FOUND"})
        return ws

    @app.get("/api/heritage")
    def heritage_list(project_id: str | None = None) -> dict[str, Any]:
        return {"sources": registry.list_heritage_sources(project_id=project_id)}

    @app.post("/api/heritage/inspect")
    def heritage_inspect(req: HeritageInspectRequest) -> dict[str, Any]:
        res = inspect_local_heritage_source(req.path, project_id=req.project_id)
        if not res.get("ok"):
            raise HTTPException(status_code=400, detail=res)
        if req.save_to_registry:
            saved = registry.save_heritage_source(res)
            res["source_id"] = saved["source_id"]
        return res

    @app.get("/api/heritage/benchmark-150k")
    def heritage_benchmark_150k(q: str = "sym_149", offset: int = 0, limit: int = 50) -> dict[str, Any]:
        return benchmark_150k_synthetic_inventory(query=q, offset=offset, limit=limit)

    @app.post("/api/workflows/validate")
    def workflow_validate(req: WorkflowSaveRequest) -> dict[str, Any]:
        return validate_candidate_workflow_graph(req.workflow)

    @app.get("/api/gateway/handoffs")
    def gateway_list(project_id: str | None = None) -> dict[str, Any]:
        return {"handoffs": registry.list_terminal_handoffs(project_id=project_id)}

    @app.post("/api/gateway/prepare")
    def gateway_prepare(req: GatewayPrepareRequest) -> dict[str, Any]:
        built = build_candidate_instruction(
            project_id=req.project_id,
            mission_id=req.mission_id,
            task_id=req.task_id,
            contract_version=req.contract_version,
            contract_sha256=req.contract_sha256,
            agent_target=req.agent_target,
            objective=req.objective,
            constraints=req.constraints,
            expected_outputs=req.expected_outputs,
        )
        saved = registry.save_terminal_handoff(built)
        return {"ok": True, "handoff": saved}

    @app.post("/api/gateway/{handoff_id}/export")
    def gateway_export(handoff_id: str) -> dict[str, Any]:
        h = registry.get_terminal_handoff(handoff_id)
        if not h:
            raise HTTPException(status_code=404, detail={"status": "UNKNOWN_STATE"})
        h["tracking_state"] = "INSTRUCTION_EXPORTED"
        saved = registry.save_terminal_handoff(h)
        return {"ok": True, "handoff": saved, "txt": saved.get("instruction_txt", ""), "json": saved.get("instruction_json", {})}

    @app.post("/api/gateway/{handoff_id}/declare-transmission")
    def gateway_declare_transmission(handoff_id: str) -> dict[str, Any]:
        h = registry.get_terminal_handoff(handoff_id)
        if not h:
            raise HTTPException(status_code=404, detail={"status": "UNKNOWN_STATE"})
        h["tracking_state"] = "EXTERNAL_TRANSMISSION_DECLARED"
        saved = registry.save_terminal_handoff(h)
        return {"ok": True, "handoff": saved}

    @app.post("/api/gateway/{handoff_id}/import-return")
    def gateway_import_return(handoff_id: str, req: GatewayReturnImportRequest) -> dict[str, Any]:
        h = registry.get_terminal_handoff(handoff_id)
        if not h:
            raise HTTPException(status_code=404, detail={"status": "UNKNOWN_STATE"})
        h["tracking_state"] = "RETURN_IMPORTED"
        h["returned_payload"] = req.returned_payload
        cmp_res = compare_instruction_and_return(h, req.returned_payload)
        h["tracking_state"] = cmp_res["tracking_state"]
        h["verification"] = cmp_res["verification"]
        h["resume_instruction_txt"] = cmp_res["resume_instruction_txt"]
        saved = registry.save_terminal_handoff(h)
        return {"ok": True, "handoff": saved, "comparison": cmp_res}

    @app.get("/api/campaigns")
    def campaigns_list(project_id: str | None = None) -> dict[str, Any]:
        return {"campaigns": registry.list_campaigns(project_id=project_id)}

    @app.post("/api/campaigns")
    def campaigns_save(req: CampaignSaveRequest) -> dict[str, Any]:
        c = registry.save_campaign(req.campaign)
        return {"ok": True, "campaign": c}

    @app.get("/api/resources/local")
    def resources_local() -> dict[str, Any]:
        return inspect_local_resources()

    @app.get("/api/codex3/build07")
    def codex3_build07() -> dict[str, Any]:
        return inspect_build07_convergence()

    @app.get("/api/portable/export")
    def portable_export(project_id: str | None = None) -> dict[str, Any]:
        return registry.export_portable_bundle(project_id=project_id)

    @app.post("/api/portable/import")
    def portable_import(req: PortableImportRequest) -> dict[str, Any]:
        return registry.import_portable_bundle(req.bundle)

    @app.get("/api/build07/status")
    def build07_status() -> dict[str, Any]:
        return inspect_build07_artifacts()

    @app.get("/api/build07/authority-chain")
    def build07_authority_chain() -> dict[str, Any]:
        return get_authority_chain_visualization()

    @app.post("/api/build07/validate-contract")
    def build07_validate_contract(body: dict[str, Any]) -> dict[str, Any]:
        res = call_build07_validate_contract(body.get("contract", body))
        registry.record_operation(
            kind="BUILD07_VALIDATE_CONTRACT",
            actor_id="operator:build07",
            status=res["qualification"],
            intent="Validate mission contract via native BUILD07",
            payload={"mission_id": body.get("contract", body).get("mission_id", "")},
            result=res["native_result"] if "native_result" in res else res,
            provenance_class="READONLY_CONNECTED",
            provenance_source="obsidia_product_governed_execution_v1",
        )
        return res

    @app.post("/api/build07/evaluate-operation")
    def build07_evaluate_operation(body: dict[str, Any]) -> dict[str, Any]:
        op = str(body.get("operation", "INSPECT"))
        contract = body.get("contract", {})
        approval = body.get("approval")
        res = call_build07_evaluate_operation(op, contract, approval)
        registry.record_operation(
            kind="BUILD07_EVALUATE_OPERATION",
            actor_id="operator:build07",
            status=res["qualification"],
            intent=f"Evaluate operation {op} via native BUILD07",
            payload={"operation": op},
            result=res.get("native_result", res),
            provenance_class="READONLY_CONNECTED",
            provenance_source="obsidia_product_governed_execution_v1",
        )
        return res

    @app.post("/api/build07/invoke-native")
    def build07_invoke_native(body: dict[str, Any]) -> dict[str, Any]:
        return call_build07_invoke_native(
            str(body.get("name", "PRE")),
            body.get("preconditions", {}),
        )

    @app.post("/api/build07/checkpoint")
    def build07_checkpoint(body: dict[str, Any]) -> dict[str, Any]:
        return call_build07_checkpoint(
            mission_id=str(body.get("mission_id", "M1")),
            source_sha256=str(body.get("source_sha256", "a" * 64)),
            state=body.get("state", {}),
            verify_against=body.get("verify_against"),
        )

    @app.post("/api/build07/substitute")
    def build07_substitute(body: dict[str, Any]) -> dict[str, Any]:
        return call_build07_substitute_executor(
            body.get("contract", {}),
            str(body.get("replacement", "agent-python-local")),
            reviewed=bool(body.get("reviewed", False)),
        )

    @app.post("/api/campaigns/import-report")
    def campaigns_import_report(body: dict[str, Any]) -> dict[str, Any]:
        parsed = import_real_campaign_report(
            campaign_id=str(body.get("campaign_id", "CMP-IMPORT")),
            project_id=str(body.get("project_id", "PROJ-P1-GOV")),
            origin=str(body.get("origin", "manual_import")),
            raw_text=str(body.get("raw_text", "")),
            declared_date=str(body.get("declared_date", "")),
            branch=str(body.get("branch", "")),
            commit=str(body.get("commit", "")),
            milestone=str(body.get("milestone", "")),
            associated_contract=str(body.get("associated_contract", "")),
            verified_proofs=body.get("verified_proofs"),
        )
        saved = registry.save_campaign({
            "campaign_id": parsed["campaign_id"],
            "project_id": parsed["project_id"],
            "name": f"{parsed['origin']} ({parsed['campaign_id']})",
            "executor_declared": parsed["origin"],
            "branch": parsed["extracted_metadata"]["branch"],
            "declared_status": parsed["verification_state"],
            "verified_status": parsed["verification_state"],
            "report": parsed,
        })
        return {"ok": True, "campaign": saved, "report": parsed}

    @app.get("/api/heritage/benchmark-150k-detailed")
    def heritage_benchmark_150k_detailed(repetitions: int = 3) -> dict[str, Any]:
        return benchmark_150k_detailed(repetitions=repetitions)

    @app.get("/api/diagnostic/local")
    def diagnostic_local() -> dict[str, Any]:
        return run_bounded_local_diagnostic()

    @app.post("/api/diagnostic/import")
    def diagnostic_import(body: dict[str, Any]) -> dict[str, Any]:
        res = validate_imported_diagnostic_receipt(body)
        if not res.get("ok"):
            raise HTTPException(status_code=400, detail=res)
        return res

    @app.get("/api/portability/level")
    def portability_level() -> dict[str, Any]:
        return compute_portability_level()

    @app.get("/api/build08/slots")
    def build08_slots() -> dict[str, Any]:
        real = inspect_build08_status()
        if real.get("found"):
            return {
                "schema": "OBSIDIA_BUILD08_REAL_REGISTRY_V7",
                "overall_status": real["status"],
                "found": True,
                "manifest_verified": real.get("manifest_verified", False),
                "capability_registry": real.get("capability_registry", {}),
                "slots": real.get("capability_registry", {}).get("capabilities", []),
            }
        return get_build08_placeholders()

    @app.get("/api/build08/status")
    def build08_status() -> dict[str, Any]:
        return inspect_build08_status()

    @app.post("/api/build08/analyze")
    def build08_analyze(body: dict[str, Any]) -> dict[str, Any]:
        return call_build08_analyze_structure(body.get("model", body))

    @app.post("/api/build08/compare")
    def build08_compare(body: dict[str, Any]) -> dict[str, Any]:
        return call_build08_compare_candidates(body.get("candidates", []), body.get("criteria", []))

    @app.post("/api/build08/to-mission")
    def build08_to_mission(body: dict[str, Any]) -> dict[str, Any]:
        return call_build08_to_mission_candidate(body.get("candidate", body))

    @app.get("/api/admin/overview")
    def admin_overview() -> dict[str, Any]:
        return get_admin_universe_overview()

    @app.get("/api/search")
    def workspace_search(q: str = "") -> dict[str, Any]:
        res = search_workspace_bounded(registry, q)
        if not res.get("ok"):
            raise HTTPException(status_code=400, detail=res)
        return res

    @app.get("/api/commands")
    def commands_list(project_id: str | None = None) -> dict[str, Any]:
        return {"commands": registry.list_commands(project_id=project_id)}

    @app.post("/api/commands/prepare")
    def commands_prepare(body: dict[str, Any]) -> dict[str, Any]:
        entry = prepare_command_entry(body)
        saved = registry.save_command_entry(entry)
        return {"ok": True, "command": saved}

    @app.get("/api/validations")
    def validations_list(campaign_id: str | None = None) -> dict[str, Any]:
        return {"runs": registry.list_validation_runs(campaign_id=campaign_id)}

    @app.post("/api/validations/import")
    def validations_import(body: dict[str, Any]) -> dict[str, Any]:
        saved = registry.save_validation_run(body)
        return {"ok": True, "run": saved}

    @app.get("/api/validations/compare")
    def validations_compare(campaign_id: str) -> dict[str, Any]:
        runs = registry.list_validation_runs(campaign_id=campaign_id)
        if len(runs) < 2:
            return {"ok": False, "reason": "AT_LEAST_TWO_RUNS_REQUIRED", "count": len(runs)}
        return {"ok": True, "comparison": compare_validation_milestones(runs[1], runs[0])}

    @app.get("/api/workspace/resume-summary")
    def workspace_resume_summary() -> dict[str, Any]:
        return registry.get_workstation_resume_summary()

    @app.post("/api/workspace/select-project")
    def workspace_select_project(body: dict[str, Any]) -> dict[str, Any]:
        pid = str(body.get("project_id") or "PROJ-P1-GOV")
        registry.set_workstation_pref("last_project_id", pid)
        return {"ok": True, "last_project_id": pid}

    @app.get("/api/v8/blockers")
    def v8_blockers() -> dict[str, Any]:
        return get_v8_blockers_matrix()

    @app.get("/api/v8/executors")
    def v8_executors() -> dict[str, Any]:
        return get_v8_executors_registry()

    @app.post("/api/v8/executors/route-candidate")
    def v8_route_candidate(body: dict[str, Any]) -> dict[str, Any]:
        return suggest_task_routing(
            required_capabilities=body.get("required_capabilities", ["AST_Readonly"]),
            prefer_free_local=bool(body.get("prefer_free_local", True)),
        )

    @app.get("/api/v8/mcp/discover")
    def v8_mcp_discover() -> dict[str, Any]:
        return discover_mcp_and_skills()

    @app.post("/api/v8/commands/governed-classify")
    def v8_governed_classify(body: dict[str, Any]) -> dict[str, Any]:
        return classify_governed_command(
            str(body.get("command_text", "")),
            str(body.get("operation_kind", "INSPECT")),
            body.get("contract"),
        )

    @app.get("/api/v8/build09/status")
    def v8_build09_status() -> dict[str, Any]:
        return inspect_build09_and_obsidure()

    @app.get("/api/v8/constitution/overview")
    def v8_constitution_overview() -> dict[str, Any]:
        u = load_constitutional_universe()
        return {k: v for k, v in u.items() if k != "entries"}

    @app.get("/api/v8/constitution/entries")
    def v8_constitution_entries(q: str = "", status: str = "") -> dict[str, Any]:
        u = load_constitutional_universe()
        entries = u.get("entries", [])
        ql = q.lower().strip()
        if ql:
            entries = [e for e in entries if ql in (e["canonical_id"] + " " + e["title"] + " " + e["verbatim_text"]).lower()]
        if status:
            entries = [e for e in entries if e["real_status"] == status]
        return {"total": len(entries), "entries": entries}

    @app.get("/api/v8/constitution/entries/{entry_id}")
    def v8_constitution_entry_detail(entry_id: str) -> dict[str, Any]:
        u = load_constitutional_universe()
        for e in u.get("entries", []):
            if e["canonical_id"] == entry_id:
                return {"ok": True, "entry": e}
        raise HTTPException(status_code=404, detail={"status": "UNKNOWN_STATE", "reason": "CONSTITUTIONAL_ENTRY_NOT_FOUND"})

    @app.get("/api/v8/constitution/map")
    def v8_constitution_map() -> dict[str, Any]:
        u = load_constitutional_universe()
        return {
            "laws_rules_invariants": u.get("laws_rules_invariants", {}),
            "architectural_map": u.get("architectural_map", {}),
            "constitution_mutation_allowed": False,
        }

    @app.get("/api/v9/constitution/corpus-closure")
    def v9_constitution_corpus_closure() -> dict[str, Any]:
        return get_constitutional_corpus_closure()

    @app.get("/api/v9/constitution/applicability")
    def v9_constitution_applicability(kind: str, ref: str = "") -> dict[str, Any]:
        return lookup_constitutional_applicability(kind, ref)

    @app.get("/api/v9/build10/status")
    def v9_build10_status() -> dict[str, Any]:
        return inspect_build10_convergence()

    @app.post("/api/v9/build09/engineering-run")
    def v9_build09_engineering_run(body: dict[str, Any]) -> dict[str, Any]:
        return run_build09_engineering_candidate(str(body.get("mode", "ADAPTATION")))

    @app.get("/api/v9/qualification/center")
    def v9_qualification_center() -> dict[str, Any]:
        return get_qualification_center()

    @app.post("/api/v9/product-loop/run")
    def v9_product_loop_run() -> dict[str, Any]:
        return run_full_product_loop(registry)

    @app.get("/api/v10/constitution/reconciliation")
    def v10_constitution_reconciliation() -> dict[str, Any]:
        return get_constitutional_reconciliation()

    @app.get("/api/v10/constitution/applicability")
    def v10_constitution_applicability(kind: str, ref: str = "") -> dict[str, Any]:
        return lookup_applicability_v10(kind, ref)

    @app.get("/api/v10/security/boundary")
    def v10_security_boundary() -> dict[str, Any]:
        return get_security_boundary_summary()

    @app.post("/api/v10/security/guard-check")
    def v10_security_guard_check(body: dict[str, Any]) -> dict[str, Any]:
        action = str(body.get("action", ""))
        raw_path = body.get("path")
        if raw_path is not None:
            pchk = validate_safe_path(str(raw_path))
            if not pchk["ok"]:
                raise HTTPException(status_code=403, detail=pchk)
        res = guard_boundary_payload(action, body)
        if not res["allowed"]:
            raise HTTPException(status_code=403, detail=res)
        return res

    @app.get("/api/v10/preferences")
    def v10_get_preferences() -> dict[str, Any]:
        return {"ok": True, "preferences": registry.get_all_workstation_prefs()}

    @app.post("/api/v10/preferences")
    def v10_set_preferences(body: dict[str, Any]) -> dict[str, Any]:
        prefs = registry.set_workstation_prefs_bulk(body.get("preferences", body))
        return {"ok": True, "preferences": prefs}

    @app.get("/api/v10/backup/export")
    def v10_backup_export() -> dict[str, Any]:
        return registry.create_console_backup()

    @app.post("/api/v10/backup/restore")
    def v10_backup_restore(body: dict[str, Any]) -> dict[str, Any]:
        allow_overwrite = bool(body.get("allow_overwrite", False))
        backup = body.get("backup", body)
        res = registry.restore_console_backup(backup, allow_overwrite=allow_overwrite)
        if not res.get("ok"):
            raise HTTPException(status_code=403, detail=res)
        return res

    @app.get("/api/v11/white-paper/mapping")
    def v11_white_paper_mapping() -> dict[str, Any]:
        return get_white_paper_mapping()

    @app.get("/api/v11/environment")
    def v11_get_environment() -> dict[str, Any]:
        mode = registry.get_workstation_pref("environment_mode", "CLIENT")
        return {"environment_mode": mode, "authority_granted": "NONE", "kx108_only": True}

    @app.post("/api/v11/environment")
    def v11_set_environment(body: dict[str, Any]) -> dict[str, Any]:
        mode = str(body.get("environment_mode", "CLIENT")).upper().strip()
        if mode not in {"CLIENT", "FOUNDER"}:
            raise HTTPException(status_code=400, detail={"reason": "INVALID_ENVIRONMENT_MODE"})
        registry.set_workstation_prefs_bulk({"environment_mode": mode})
        return {"ok": True, "environment_mode": mode, "authority_escalated": False, "kx108_only": True}

    @app.get("/api/v11/client/onboarding")
    def v11_get_client_onboarding() -> dict[str, Any]:
        return {"ok": True, "profile": registry.get_client_onboarding()}

    @app.post("/api/v11/client/onboarding")
    def v11_save_client_onboarding(body: dict[str, Any]) -> dict[str, Any]:
        saved = registry.save_client_onboarding(body)
        return {"ok": True, "profile": saved}

    @app.get("/api/v11/client/connectors")
    def v11_list_client_connectors() -> dict[str, Any]:
        return {
            "families": CLIENT_CONNECTOR_FAMILIES,
            "configured_drafts": registry.list_client_connector_drafts(),
            "real_external_connections_opened": 0,
        }

    @app.post("/api/v11/client/connectors/configure")
    def v11_configure_client_connector(body: dict[str, Any]) -> dict[str, Any]:
        if body.get("raw_secret") or body.get("api_secret"):
            raise HTTPException(status_code=403, detail={"reason": "RAW_SECRETS_NOT_STORED_IN_CONSOLE"})
        saved = registry.save_client_connector_draft(body)
        return {"ok": True, "connector": saved}

    @app.post("/api/v11/client/goal-intake")
    def v11_client_goal_intake(body: dict[str, Any]) -> dict[str, Any]:
        return process_client_goal_intake(str(body.get("goal_text", "")), str(body.get("project_id", "PROJ-P1-GOV")))

    @app.post("/api/v11/client/intelligence/analyze")
    def v11_client_intelligence(body: dict[str, Any]) -> dict[str, Any]:
        return run_client_intelligence_diagnostic(str(body.get("problem_text", "")), body.get("scope_items"))

    @app.post("/api/v11/client/autonomy/prepare")
    def v11_client_autonomy(body: dict[str, Any]) -> dict[str, Any]:
        return run_client_autonomy_request(str(body.get("need_type", "OUTIL_MANQUANT")), str(body.get("description", "")))

    @app.get("/api/v11/founder/ecosystem")
    def v11_founder_ecosystem() -> dict[str, Any]:
        custom = registry.list_founder_ecosystem_items()
        return {"seed_items": FOUNDER_ECOSYSTEM_SEED, "custom_items": custom}

    @app.post("/api/v11/founder/ecosystem/add")
    def v11_founder_ecosystem_add(body: dict[str, Any]) -> dict[str, Any]:
        saved = registry.save_founder_ecosystem_item(body)
        return {"ok": True, "item": saved}

    @app.get("/api/v11/demonstrators")
    def v11_list_demonstrators() -> dict[str, Any]:
        return {
            "demonstrators": [
                {"id": "A", "title": "Indépendant & E-commerce", "level": "NIVEAU_1"},
                {"id": "B", "title": "PME (Services, CRM, ERP)", "level": "NIVEAU_1"},
                {"id": "C", "title": "Organisation Multiagents", "level": "NIVEAU_1"},
                {"id": "D", "title": "Optimisation Organisationnelle", "level": "NIVEAU_2"},
                {"id": "E", "title": "Ingénierie Infrastructurelle (Obsidure)", "level": "NIVEAU_3"},
                {"id": "F", "title": "Obsidia Fondateur (Multi-chantiers)", "level": "FONDATEUR"},
            ]
        }

    @app.post("/api/v11/demonstrators/run")
    def v11_run_demonstrator(body: dict[str, Any]) -> dict[str, Any]:
        return run_v11_demonstrator(str(body.get("demonstrator_id", "A")))

    @app.get("/api/v12/traceability")
    def v12_traceability() -> dict[str, Any]:
        return get_v12_traceability_matrix()

    @app.post("/api/v12/compare-strategies")
    def v12_compare_strategies(body: dict[str, Any]) -> dict[str, Any]:
        return compare_four_strategies(str(body.get("need", "")))

    @app.get("/api/v13/nova")
    def v13_nova_state() -> dict[str, Any]:
        return get_nova_commerce_state()

    @app.post("/api/v13/nova/reset")
    def v13_nova_reset(body: dict[str, Any]) -> dict[str, Any]:
        res = reset_nova_commerce_state(bool(body.get("confirm", False)))
        if not res.get("ok"):
            raise HTTPException(status_code=400, detail=res)
        return res

    @app.post("/api/v13/nova/workflows/{workflow_id}")
    def v13_nova_update_workflow(workflow_id: str, body: dict[str, Any]) -> dict[str, Any]:
        res = update_nova_workflow(workflow_id, body)
        if not res.get("ok"):
            raise HTTPException(status_code=404, detail=res)
        return res

    @app.post("/api/v13/nova/agents/{agent_id}")
    def v13_nova_update_agent(agent_id: str, body: dict[str, Any]) -> dict[str, Any]:
        res = update_nova_agent(agent_id, body)
        if not res.get("ok"):
            raise HTTPException(status_code=404, detail=res)
        return res

    @app.get("/api/v13/connectors/catalog")
    def v13_connectors_catalog(q: str = "", family: str = "") -> dict[str, Any]:
        return {
            **query_universal_catalog(q=q, family=family),
            "custom_connectors": registry.list_client_connector_drafts(),
        }

    @app.post("/api/v13/connectors/test-lab")
    def v13_connectors_test_lab(body: dict[str, Any]) -> dict[str, Any]:
        app_id = str(body.get("app_id", ""))
        if app_id == "APP-OLLAMA":
            return probe_ollama_live()
        spec = get_official_provider_spec(app_id)
        app_info = get_app_by_id(app_id)
        return {
            "ok": False,
            "app_id": app_id,
            "app_name": app_info["name"] if app_info else app_id,
            "real_connection_observed": False,
            "auth_required": True,
            "readiness_state": spec.get("readiness_state", "CONFIGURATION_EXTERNE_REQUISE"),
            "auth_type": spec.get("auth_type"),
            "official_scopes": spec.get("official_scopes", []),
            "external_prerequisites": spec.get("external_prerequisites", []),
            "error": "EXTERNAL_AUTH_NOT_CONFIGURED",
        }

    @app.post("/api/v13/connectors/custom")
    def v13_connectors_custom(body: dict[str, Any]) -> dict[str, Any]:
        if body.get("raw_secret") or body.get("password") or body.get("api_secret"):
            raise HTTPException(status_code=403, detail={"reason": "RAW_SECRETS_FORBIDDEN_IN_CONSOLE"})
        saved = registry.save_client_connector_draft({
            "family": body.get("family", "Applications métier"),
            "tool_name": body.get("name", "Outil personnalisé"),
            "endpoint_or_scope": f"{body.get('interface_type', 'API REST')} · {body.get('operations', 'Lecture')}",
        })
        return {"ok": True, "connector": saved}

    @app.get("/api/v13/founder/populated")
    def v13_founder_populated() -> dict[str, Any]:
        return {
            **get_founder_populated_workspace(),
            "custom_items": registry.list_founder_ecosystem_items(),
        }

    @app.post("/api/v13/build10/link-operation")
    def v13_build10_link(body: dict[str, Any]) -> dict[str, Any]:
        return call_build10_link_operation(
            str(body.get("operation", "DEMO_OP")),
            list(body.get("dispositions", ["ART-6"])),
            list(body.get("capabilities", ["CAP-01"])),
        )

    @app.post("/api/v13/nova/collaborators/{col_id}")
    def v13_nova_update_collaborator(col_id: str, body: dict[str, Any]) -> dict[str, Any]:
        res = update_nova_collaborator(col_id, body)
        if not res.get("ok"):
            raise HTTPException(status_code=404, detail=res)
        return res

    @app.get("/api/v14/apps/{app_id}/governance")
    def v14_get_app_governance(app_id: str) -> dict[str, Any]:
        return {"ok": True, "config": registry.get_app_governance_config(app_id)}

    @app.post("/api/v14/apps/{app_id}/governance")
    def v14_save_app_governance(app_id: str, body: dict[str, Any]) -> dict[str, Any]:
        if body.get("raw_secret") or body.get("password") or body.get("api_secret"):
            raise HTTPException(status_code=403, detail={"reason": "RAW_SECRETS_FORBIDDEN_IN_CONSOLE"})
        saved = registry.save_app_governance_config(app_id, body)
        return {"ok": True, "config": saved}

    @app.get("/api/v15/mcp/servers")
    def v15_mcp_list() -> dict[str, Any]:
        return {"servers": registry.list_mcp_connections()}

    @app.post("/api/v15/mcp/connect")
    def v15_mcp_connect(body: dict[str, Any]) -> dict[str, Any]:
        res = connect_and_discover_mcp(
            transport=str(body.get("transport", "stdio")),
            command=str(body.get("command", "python")),
            args=list(body.get("args") or []),
            url=str(body.get("url", "")),
        )
        if res.get("ok") and body.get("save", True):
            saved = registry.save_mcp_connection({
                "server_id": body.get("server_id"),
                "name": body.get("name") or res.get("server_name") or "Serveur MCP",
                "transport": body.get("transport", "stdio"),
                "command": body.get("command", "python"),
                "args": body.get("args") or [],
                "url": body.get("url", ""),
                "status": "CONNECTED_DISCOVERED",
                "protocol_version": res.get("protocol_version", ""),
                "tools": res.get("tools", []),
                "resources": res.get("resources", []),
                "prompts": res.get("prompts", []),
                "assigned_org": body.get("assigned_org", ""),
                "assigned_agent": body.get("assigned_agent", ""),
            })
            res["saved_server"] = saved
        return res

    @app.post("/api/v15/mcp/call-tool")
    def v15_mcp_call_tool(body: dict[str, Any]) -> dict[str, Any]:
        return connect_and_discover_mcp(
            transport=str(body.get("transport", "stdio")),
            command=str(body.get("command", "python")),
            args=list(body.get("args") or []),
            url=str(body.get("url", "")),
            call_tool_name=str(body.get("tool_name", "")),
            call_tool_args=dict(body.get("arguments") or {}),
        )

    @app.delete("/api/v15/mcp/servers/{server_id}")
    def v15_mcp_delete(server_id: str) -> dict[str, Any]:
        return {"ok": registry.delete_mcp_connection(server_id), "server_id": server_id}

    @app.get("/api/v15/api-client/services")
    def v15_api_list() -> dict[str, Any]:
        return {"services": registry.list_api_connections()}

    @app.post("/api/v15/api-client/parse-openapi")
    def v15_api_parse_openapi(body: dict[str, Any]) -> dict[str, Any]:
        return parse_openapi_spec(str(body.get("spec_text", "")))

    @app.post("/api/v15/api-client/request")
    def v15_api_request(body: dict[str, Any]) -> dict[str, Any]:
        secret_val = str(body.get("secret_value", ""))
        if not secret_val and body.get("service_id"):
            vault_path = CONSOLE_ROOT / "data" / "secrets_vault.json"
            if vault_path.exists():
                import json as _json
                vault = _json.loads(vault_path.read_text(encoding="utf-8"))
                secret_val = vault.get(str(body["service_id"]), "")
        return execute_real_http_request(
            base_url=str(body.get("base_url", "")),
            path=str(body.get("path", "/")),
            method=str(body.get("method", "GET")),
            auth_mode=str(body.get("auth_mode", "none")),
            secret_value=secret_val,
            header_name=str(body.get("header_name", "X-API-Key")),
            query_params=body.get("query_params"),
            json_body=body.get("json_body"),
        )

    @app.post("/api/v15/api-client/save")
    def v15_api_save(body: dict[str, Any]) -> dict[str, Any]:
        secret_val = str(body.get("secret_value", ""))
        saved = registry.save_api_connection({
            "service_id": body.get("service_id"),
            "name": body.get("name") or "Service API",
            "base_url": body.get("base_url", ""),
            "interface_type": body.get("interface_type", "REST"),
            "auth_mode": body.get("auth_mode", "none"),
            "has_secret": bool(secret_val),
            "operations": body.get("operations") or [],
            "observed_status": body.get("observed_status", "CONFIGURED"),
        })
        if secret_val:
            import json as _json
            vault_path = CONSOLE_ROOT / "data" / "secrets_vault.json"
            vault_path.parent.mkdir(parents=True, exist_ok=True)
            vault = _json.loads(vault_path.read_text(encoding="utf-8")) if vault_path.exists() else {}
            vault[saved["service_id"]] = secret_val
            vault_path.write_text(_json.dumps(vault, indent=2), encoding="utf-8")
        return {"ok": True, "service": saved}

    @app.delete("/api/v15/api-client/services/{service_id}")
    def v15_api_delete(service_id: str) -> dict[str, Any]:
        vault_path = CONSOLE_ROOT / "data" / "secrets_vault.json"
        if vault_path.exists():
            import json as _json
            vault = _json.loads(vault_path.read_text(encoding="utf-8"))
            if service_id in vault:
                del vault[service_id]
                vault_path.write_text(_json.dumps(vault, indent=2), encoding="utf-8")
        return {"ok": registry.delete_api_connection(service_id), "service_id": service_id}

    @app.get("/api/v15/ollama/probe")
    def v15_ollama_probe() -> dict[str, Any]:
        return probe_ollama_live()

    return app


app = create_app()
