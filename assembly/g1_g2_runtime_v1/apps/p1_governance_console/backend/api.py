"""Layer 2: P1 Piloting API (FastAPI).

Non-sovereign piloting API: no governed mutation is ever authorized here.
All authority remains KX108_ONLY.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from ..adapters.agent_adapters import get_agent_adapters
from ..adapters.brody_importer import inspect_and_import_brody_file
from ..adapters.constitutional_adapter import get_constitutional_snapshot
from ..adapters.native_organs_probe import probe_native_organs
from ..adapters.native_runtime_adapter import (
    compute_merkle_readonly,
    evaluate_governed_execute_attempt,
    get_runtime_status,
    get_sigma_descriptor,
)
from ..adapters.translator_adapter import get_translator_capabilities, inspect_ir_l2
from ..config.console_config import CONSOLE_ROOT, load_config, save_config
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

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(str(frontend_dir / "index.html"))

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
    def list_missions() -> dict[str, Any]:
        return {"missions": registry.list_missions()}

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

    return app


app = create_app()
