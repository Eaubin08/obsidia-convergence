"""Layer 2: P1 Piloting API (FastAPI).

Non-sovereign piloting API: no governed mutation is ever authorized here.
All authority remains KX108_ONLY.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any
import re
import uuid
from datetime import datetime, timezone
from contextvars import ContextVar
import hashlib
import hmac
import ipaddress
import json
import time
from urllib.parse import parse_qs

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from ..adapters.admin_universe_adapter import get_admin_universe_overview
from ..adapters.guide_v16 import ask_guide, guide_status, run_local_task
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
    create_empty_nova_organization,
    create_nova_agent,
    create_nova_collaborator,
    create_nova_workflow,
    get_nova_commerce_state,
    reset_nova_commerce_state,
    update_nova_agent,
    update_nova_collaborator,
    update_nova_organization,
    update_nova_workflow,
)
from ..adapters.nova_composition_v16 import RELATION_RULES, create_relation as create_company_relation, inventory as company_inventory, snapshot as company_snapshot
from ..adapters.universal_connector_v13 import get_app_by_id, query_universal_catalog
from ..adapters.mcp_client_v15 import connect_and_discover_mcp
from ..adapters.api_client_v15 import SUPPORTED_AUTH_MODES, execute_real_http_request, parse_openapi_spec, validate_api_destination
from ..adapters.secret_store_v16 import delete_secret, get_secret, put_secret
from ..adapters.github_connector_v16 import github_get, list_repositories as github_list_repositories, read_repository_file as github_read_repository_file
from ..adapters.github_connector_v16 import list_branches as github_list_branches, repository_tree as github_repository_tree, valid_ref as github_valid_ref
from ..adapters.gmail_connector_v16 import (
    GMAIL_READONLY_SCOPE, REQUESTED_SCOPES, build_authorization_url as build_gmail_authorization_url,
    exchange_code as exchange_gmail_code, gmail_get, new_pkce_pair, new_state,
    refresh_access_token as refresh_gmail_token, revoke_google_token,
    MAX_BODY_CHARS,
    extract_text_body,
    is_self_sent,
)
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
from ..adapters.qualification_center_v10 import get_qualification_center, run_full_product_loop
from ..adapters.build11_adapter import inspect_build11_convergence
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
from ..adapters import build_journey_v16 as build_journey
from ..adapters import build_misc_v16 as build_misc
from ..adapters.build_profiles_v16 import organization_assignments, organization_completeness, resource_admission, workflow_structure_analysis
from ..adapters.native_runtime_adapter import (
    compute_merkle_readonly,
    evaluate_governed_execute_attempt,
    evaluate_sigma_tooling_advisory,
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


class IntentTryRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


class SaveResultRequest(BaseModel):
    kind: str = Field(min_length=1, max_length=40)
    title: str = Field(min_length=1, max_length=200)
    summary: str = Field(min_length=1, max_length=2000)
    details: dict[str, Any] = Field(default_factory=dict)


class SealRequest(BaseModel):
    items: list[str] = Field(min_length=1, max_length=200)
    expected_root: str | None = Field(default=None, max_length=64)


class SigmaConsultRequest(BaseModel):
    domain: str = Field(min_length=1, max_length=40)
    payload: dict[str, Any] = Field(default_factory=dict)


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


_PRODUCT_ENV: ContextVar[str] = ContextVar("obsidia_product_environment", default="CLIENT")


def create_app(db_path: str | Path | None = None, founder_access: Any = None) -> FastAPI:
    """`founder_access` (FounderAccess) active la séparation côté service et le poste de travail ; sans lui, le comportement historique est inchangé."""
    app = FastAPI(
        title="OBSIDIA P1 — Universal Governance Console V1",
        version="1.0.0",
        description="Non-sovereign piloting interface under KX108_ONLY.",
    )
    registry = ConsoleRegistry(db_path=db_path)

    # Espace courant (CLIENT ou FOUNDER), fourni par l'en-tête X-Obsidia-Environment de chaque requête.
    class _EnvironmentHeader:
        def __init__(self, inner):
            self.inner = inner

        async def __call__(self, scope, receive, send):
            if scope["type"] == "http":
                raw = dict(scope.get("headers") or []).get(b"x-obsidia-environment", b"").decode("latin-1").strip().upper()
                token = _PRODUCT_ENV.set(raw if raw in {"CLIENT", "FOUNDER"} else "CLIENT")
                try:
                    await self.inner(scope, receive, send)
                finally:
                    _PRODUCT_ENV.reset(token)
            else:
                await self.inner(scope, receive, send)

    app.add_middleware(_EnvironmentHeader)
    secret_vault_path = registry.db_path.parent / "secrets_vault.json"

    from contextlib import contextmanager

    @contextmanager
    def environment_scope(value: str):
        token = _PRODUCT_ENV.set(value)
        try:
            yield
        finally:
            _PRODUCT_ENV.reset(token)

    def active_org_key(environment: str) -> str:
        return "nova_active_organization_id" if environment == "CLIENT" else f"nova_active_organization_id_{environment}"

    def org_environment(state: dict[str, Any]) -> str:
        return "FOUNDER" if state.get("environment") == "FOUNDER" else "CLIENT"

    def active_nova() -> tuple[str, dict[str, Any]]:
        environment = _PRODUCT_ENV.get()
        key = active_org_key(environment)
        organization_id = registry.get_product_state(key)
        if environment == "FOUNDER" and (not isinstance(organization_id, str) or not organization_id):
            # Organisation propre au Fondateur : vierge, jamais la démonstration NOVA.
            organization_id = "ORG-FOUNDER"
            if registry.get_product_state("nova_organization_ORG-FOUNDER") is None:
                founder_state = create_empty_nova_organization("Obsidia", organization_id)
                founder_state["environment"] = "FOUNDER"
                founder_state["is_synthetic_demo"] = False
                registry.save_product_state("nova_organization_ORG-FOUNDER", founder_state)
            registry.save_product_state(key, organization_id)
        if founder_access is not None and (not isinstance(organization_id, str) or not organization_id):
            # Environnement réel : organisation Client vierge ; la démonstration NOVA se charge explicitement (/api/client/demo).
            organization_id = "ORG-CLIENT"
            registry.save_product_state(key, organization_id)
        if founder_access is not None and organization_id == "ORG-CLIENT" and registry.get_product_state("nova_organization_ORG-CLIENT") is None:
            client_state = create_empty_nova_organization("Mon organisation", organization_id)
            client_state["environment"] = "CLIENT"
            registry.save_product_state("nova_organization_ORG-CLIENT", client_state)
        if not isinstance(organization_id, str) or not organization_id:
            organization_id = "NOVA"
            registry.save_product_state(key, organization_id)
        state = registry.get_product_state(f"nova_organization_{organization_id}")
        if state is None and organization_id == "NOVA":
            state = get_nova_commerce_state()
            state["organization_id"] = "NOVA"
            state["is_synthetic_demo"] = True
            registry.save_product_state("nova_organization_NOVA", state)
        if state is None or org_environment(state) != environment:
            raise HTTPException(status_code=404, detail={"reason": "ACTIVE_ORGANIZATION_NOT_FOUND"})
        return organization_id, state

    def nova_organization_summaries() -> list[dict[str, Any]]:
        environment = _PRODUCT_ENV.get()
        return [
            {
                "organization_id": state.get("organization_id", key.removeprefix("nova_organization_")),
                "name": (state.get("company") or {}).get("name", "Organisation"),
                "is_synthetic_demo": bool(state.get("is_synthetic_demo", False)),
            }
            for key, state in registry.list_product_states("nova_organization_")
            if isinstance(state, dict) and org_environment(state) == environment
        ]

    def product_environment(value: Any) -> str:
        environment = str(value or "CLIENT").upper()
        if environment not in {"CLIENT", "FOUNDER"}:
            raise HTTPException(status_code=422, detail={"reason": "INVALID_PRODUCT_ENVIRONMENT"})
        return environment

    def github_connection_key(environment: str) -> str:
        return f"github_connection_{environment}"

    def github_token_binding(environment: str) -> tuple[str, str, str]:
        return (f"github-token-{environment}", "https://api.github.com", "github_fine_grained_pat")

    def github_token(environment: str) -> str:
        connection = registry.get_product_state(github_connection_key(environment)) or {}
        if connection.get("status") != "AUTHENTICATED_READ_ONLY":
            raise HTTPException(status_code=409, detail={"reason": "GITHUB_ACCOUNT_NOT_AUTHENTICATED"})
        sid, destination, auth_mode = github_token_binding(environment)
        try:
            token = get_secret(sid, destination, auth_mode, secret_vault_path)
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail={"reason": "GITHUB_TOKEN_STORE_UNAVAILABLE"}) from exc
        if not token:
            registry.save_product_state(github_connection_key(environment), {"status": "REAUTHORIZATION_REQUIRED", "login": connection.get("login", "")})
            raise HTTPException(status_code=401, detail={"reason": "GITHUB_TOKEN_REAUTHENTICATION_REQUIRED"})
        return token

    def github_capability_ids(environment: str) -> set[str]:
        connection = registry.get_product_state(github_connection_key(environment)) or {}
        login = str(connection.get("login") or "")
        if connection.get("status") != "AUTHENTICATED_READ_ONLY" or not login:
            return set()
        return {f"GITHUB:{login}/LIST_REPOSITORIES", f"GITHUB:{login}/READ_REPOSITORY_CONTENTS"}

    def github_public_connection(environment: str) -> dict[str, Any]:
        connection = registry.get_product_state(github_connection_key(environment)) or {"status": "NOT_CONNECTED"}
        return {"environment": environment, "connection": connection,
                "connected": connection.get("status") == "AUTHENTICATED_READ_ONLY",
                "capabilities": sorted(github_capability_ids(environment))}

    def gmail_config_key(environment: str) -> str:
        return f"gmail_oauth_config_{environment}"

    def gmail_connection_key(environment: str) -> str:
        return f"gmail_oauth_connection_{environment}"

    def gmail_config(environment: str) -> dict[str, Any]:
        return registry.get_product_state(gmail_config_key(environment)) or {}

    def gmail_tokens_binding(environment: str, client_id: str) -> tuple[str, str, str]:
        return (f"gmail-oauth-tokens-{environment}", f"gmail:{environment}:{client_id}", "google_gmail_tokens")

    def gmail_client_secret(environment: str, client_id: str) -> str:
        try:
            return get_secret(f"gmail-oauth-client-{environment}", f"google-oauth:{client_id}", "google_oauth_client_secret", secret_vault_path)
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail={"reason": "GOOGLE_CLIENT_SECRET_UNAVAILABLE"}) from exc

    def gmail_redirect_uri(request: Request) -> str:
        hostname = (request.url.hostname or "").lower().strip("[]").rstrip(".")
        if hostname not in {"localhost", "127.0.0.1", "::1"} or request.url.scheme != "http":
            raise HTTPException(status_code=403, detail={"reason": "GMAIL_OAUTH_REQUIRES_LOCAL_LOOPBACK_ORIGIN"})
        peer = request.client.host if request.client else ""
        try:
            if not ipaddress.ip_address(peer).is_loopback:
                raise HTTPException(status_code=403, detail={"reason": "GMAIL_OAUTH_REQUIRES_LOCAL_LOOPBACK_CLIENT"})
        except ValueError as exc:
            raise HTTPException(status_code=403, detail={"reason": "GMAIL_OAUTH_REQUIRES_LOCAL_LOOPBACK_CLIENT"}) from exc
        port = request.url.port or 80
        return f"http://localhost:{port}/api/v16/gmail/oauth/callback"

    def gmail_public_connection(environment: str, request: Request) -> dict[str, Any]:
        config = gmail_config(environment)
        connection = registry.get_product_state(gmail_connection_key(environment)) or {}
        return {
            "environment": environment,
            "configured": bool(config.get("client_id")),
            "client_id": config.get("client_id", ""),
            "client_secret_configured": bool(config.get("client_secret_configured")),
            "redirect_uri": gmail_redirect_uri(request),
            "connection": connection,
            "connected": connection.get("status") == "AUTHENTICATED_READ_ONLY",
            "requested_scopes": list(REQUESTED_SCOPES),
            "read_only_scope": GMAIL_READONLY_SCOPE,
        }

    def gmail_capability_ids(environment: str) -> set[str]:
        connection = registry.get_product_state(gmail_connection_key(environment)) or {}
        if connection.get("status") != "AUTHENTICATED_READ_ONLY" or GMAIL_READONLY_SCOPE not in connection.get("scopes", []):
            return set()
        account = str(connection.get("email_address") or "")
        if "@" not in account:
            return set()
        return {f"GMAIL:{account}/PROFILE", f"GMAIL:{account}/LIST_MESSAGES", f"GMAIL:{account}/READ_MESSAGE_METADATA"}

    def gmail_tokens(environment: str, *, refresh: bool = True) -> tuple[dict[str, Any], dict[str, Any]]:
        config = gmail_config(environment)
        connection = registry.get_product_state(gmail_connection_key(environment)) or {}
        client_id = str(config.get("client_id") or "")
        if not client_id or connection.get("status") != "AUTHENTICATED_READ_ONLY":
            raise HTTPException(status_code=409, detail={"reason": "GMAIL_ACCOUNT_NOT_AUTHENTICATED"})
        secret = gmail_client_secret(environment, client_id)
        sid, binding, mode = gmail_tokens_binding(environment, client_id)
        try:
            raw = get_secret(sid, binding, mode, secret_vault_path)
            tokens = json.loads(raw)
        except Exception as exc:
            raise HTTPException(status_code=503, detail={"reason": "GMAIL_TOKEN_STORE_UNAVAILABLE"}) from exc
        if not isinstance(tokens, dict) or not tokens.get("refresh_token"):
            connection["status"] = "REAUTHORIZATION_REQUIRED"
            registry.save_product_state(gmail_connection_key(environment), connection)
            raise HTTPException(status_code=401, detail={"reason": "GMAIL_REAUTHORIZATION_REQUIRED"})
        if refresh and float(tokens.get("expires_at", 0)) <= time.time() + 60:
            try:
                fresh = refresh_gmail_token(client_id=client_id, client_secret=secret, refresh_token=tokens["refresh_token"])
            except RuntimeError as exc:
                reason = str(exc)
                if "invalid_grant" in reason:
                    connection["status"] = "REAUTHORIZATION_REQUIRED"
                    connection["reason"] = "GOOGLE_REFRESH_TOKEN_REJECTED"
                    registry.save_product_state(gmail_connection_key(environment), connection)
                    raise HTTPException(status_code=401, detail={"reason": "GMAIL_REAUTHORIZATION_REQUIRED"}) from exc
                raise HTTPException(status_code=503, detail={"reason": "GOOGLE_TOKEN_REFRESH_TEMPORARILY_UNAVAILABLE"}) from exc
            tokens["access_token"] = fresh.get("access_token", "")
            tokens["expires_at"] = time.time() + int(fresh.get("expires_in", 3600))
            if fresh.get("scope"):
                tokens["scopes"] = str(fresh["scope"]).split()
            put_secret(sid, binding, mode, json.dumps(tokens, separators=(",", ":")), secret_vault_path)
        return tokens, connection

    frontend_dir = CONSOLE_ROOT / "frontend"
    if frontend_dir.exists():
        app.mount("/static", StaticFiles(directory=str(frontend_dir)), name="static")

    frontend_v12_dir = CONSOLE_ROOT / "frontend_v12"
    if frontend_v12_dir.exists():
        app.mount("/static_v12", StaticFiles(directory=str(frontend_v12_dir)), name="static_v12")

    product_frontend_dir = CONSOLE_ROOT / "frontend_product" / "dist"
    if product_frontend_dir.exists():
        app.mount("/product-assets", StaticFiles(directory=str(product_frontend_dir)), name="product-assets")

        @app.get("/product", include_in_schema=False)
        @app.get("/product/", include_in_schema=False)
        @app.get("/product/{product_path:path}", include_in_schema=False)
        def product_index() -> FileResponse:
            return FileResponse(str(product_frontend_dir / "index.html"))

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
        if founder_access is not None:
            from .workstation.inventory import observed_adapters
            return {"paid_connection_required": False, "agents": observed_adapters(get_agent_adapters())}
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
            "integrite": registry.verifier_empreinte(op_id),
            "causal_chain": [
                {"stage": "1_INTENTION", "detail": op["intent"], "actor": op["actor_id"], "provenance_source": op.get("provenance_source", "p1_governance_console")},
                {"stage": "2_PAYLOAD_CONTRACT", "detail": op["payload"], "authority": op["authority"], "provenance_class": op.get("provenance_class", "CONSOLE_EVENT")},
                {"stage": "3_DECISION_OUTCOME", "detail": op["result"], "status": op["status"], "provenance_source": op.get("provenance_source", "p1_governance_console")},
                {"stage": "4_PROOF_FINGERPRINT", "sha256": op["fingerprint_sha256"], "timestamp": op["created_at"], "provenance_class": op.get("provenance_class", "CONSOLE_EVENT")},
            ],
            "operation": op,
        }

    @app.get("/api/v16/kx108/status")
    def v16_kx108_status() -> dict[str, Any]:
        status = get_runtime_status()
        return {"connected": status.get("connected", False), "provenance_class": status.get("provenance_class"),
                "capabilities": status.get("capabilities", {}), "decision_authority": "KX108_ONLY", "frontend_authority": "NONE", "read_only": True}

    @app.post("/api/v16/sigma/tooling-advisory")
    def v16_sigma_tooling_advisory(body: dict[str, Any]) -> dict[str, Any]:
        votes = body.get("votes")
        if not isinstance(votes, list):
            raise HTTPException(status_code=422, detail={"reason": "SIGMA_TOOLING_QUORUM_INVALID"})
        res = evaluate_sigma_tooling_advisory(votes)
        result = res.get("result", {})
        if result.get("status") != "SIGMA_ADVISORY_ONLY":
            raise HTTPException(status_code=422, detail={"reason": str(result.get("reason") or "SIGMA_ADVISORY_HOLD")})
        advisory = result.get("advisory", {})
        op = registry.record_operation(
            kind="SIGMA_TOOLING_ADVISORY",
            actor_id="frontend:pilotage",
            status="ADVISORY_ONLY",
            intent="Sigma tooling_build advisory over four caller-supplied, unattested votes",
            payload={"vote_count": len(votes), "agents": [str(v.get("agent_id", ""))[:100] for v in votes if isinstance(v, dict)]},
            result=result,
            provenance_class=res.get("provenance_class", "REAL_NATIVE"),
            provenance_source="obsidia_governance_cli_v1.py:sigma-tooling",
        )
        return {"ok": True, "advisory": advisory, "execution_authorized": False, "action_ticket_issued": False, "target_mutated": False,
                "input_provenance": result.get("input_provenance", "CALLER_SUPPLIED_UNATTESTED"), "op_id": op["op_id"], "decision_authority": "KX108_ONLY"}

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
        candidate = dict(req.campaign)
        project_id = str(candidate.get("project_id") or "")
        if not project_id or not registry.get_project_workspace(project_id):
            raise HTTPException(status_code=422, detail={"reason": "CAMPAIGN_PROJECT_MUST_EXIST"})
        resources = candidate.get("resources") or []
        executors = candidate.get("assigned_executor_ids") or []
        if not isinstance(resources, list) or len(resources) > 100 or any(not isinstance(item, str) for item in resources) or len(set(resources)) != len(resources):
            raise HTTPException(status_code=422, detail={"reason": "CAMPAIGN_RESOURCE_IDS_INVALID"})
        available_resources = {str(item.get("id")) for item in registry.list_founder_ecosystem_items() if item.get("environment") == "FOUNDER"}
        if any(item not in available_resources for item in resources):
            raise HTTPException(status_code=422, detail={"reason": "CAMPAIGN_RESOURCE_MUST_BE_AN_EXISTING_FOUNDER_RESOURCE"})
        observed_executors = {str(item.get("agent_id")): item for item in get_agent_adapters()}
        if not isinstance(executors, list) or len(executors) > 50 or any(not isinstance(item, str) or item not in observed_executors for item in executors) or len(set(executors)) != len(executors):
            raise HTTPException(status_code=422, detail={"reason": "CAMPAIGN_EXECUTOR_MUST_BE_AN_OBSERVED_ADAPTER"})
        candidate["resources"] = resources
        candidate["assigned_executor_ids"] = executors
        candidate["assignment_state"] = "CANDIDATE_ONLY"
        candidate["executor_observations"] = {item: observed_executors[item].get("state", "UNKNOWN") for item in executors}
        c = registry.save_campaign(candidate)
        return {"ok": True, "campaign": c}

    @app.get("/api/resources/local")
    def resources_local() -> dict[str, Any]:
        return inspect_local_resources()

    @app.get("/api/v16/resources")
    def v16_resources(environment: str = "CLIENT") -> dict[str, Any]:
        scope = product_environment(environment)
        items = [item for item in registry.list_founder_ecosystem_items() if item.get("environment") == scope]
        return {"environment": scope, "resources": items}

    @app.post("/api/v16/resources")
    def v16_resource_create(body: dict[str, Any]) -> dict[str, Any]:
        scope = product_environment(body.get("environment"))
        name = str(body.get("name", "")).strip()
        kind = str(body.get("kind", "")).strip()
        if not name or not kind or len(name) > 160 or len(kind) > 80:
            raise HTTPException(status_code=422, detail={"reason": "RESOURCE_NAME_AND_KIND_REQUIRED"})
        item = registry.save_founder_ecosystem_item({
            "name": name,
            "category": kind,
            "environment": scope,
            "status": "CONFIGURATION_CANDIDATE",
            "provenance": "USER_PROVIDED_REFERENCE",
            "runtime_connected": False,
        })
        return {"ok": True, "resource": item, "environment": scope}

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
        campaign_id = str(body.get("campaign_id", "CMP-IMPORT"))
        existing = next((c for c in registry.list_campaigns() if c.get("campaign_id") == campaign_id), {})
        parsed = import_real_campaign_report(
            campaign_id=campaign_id,
            project_id=str(body.get("project_id") or existing.get("project_id") or "PROJ-P1-GOV"),
            origin=str(body.get("origin") or body.get("source_agent") or "manual_import"),
            raw_text=str(body.get("raw_text", "")),
            declared_date=str(body.get("declared_date", "")),
            branch=str(body.get("branch", "")),
            commit=str(body.get("commit", "")),
            milestone=str(body.get("milestone", "")),
            associated_contract=str(body.get("associated_contract", "")),
            verified_proofs=body.get("verified_proofs"),
        )
        saved = registry.save_campaign({
            **existing,
            "campaign_id": parsed["campaign_id"],
            "project_id": parsed["project_id"],
            "name": existing.get("name") or f"{parsed['origin']} ({parsed['campaign_id']})",
            "last_report_origin": parsed["origin"],
            "last_report_verification": parsed["verification_state"],
            "reports": [*(existing.get("reports") or []), parsed],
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

    @app.get("/api/v11/build11/status")
    def v11_build11_status() -> dict[str, Any]:
        return inspect_build11_convergence()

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
        organization_id, state = active_nova()
        return {**get_nova_commerce_state(state), "active_organization_id": organization_id, "organizations": nova_organization_summaries()}

    @app.post("/api/v13/nova")
    def v13_nova_update_organization(body: dict[str, Any]) -> dict[str, Any]:
        for field in ("name", "activity", "add_service", "add_business_rule"):
            value = body.get(field)
            if value is not None and (not isinstance(value, str) or len(value) > 500):
                raise HTTPException(status_code=422, detail={"reason": "INVALID_ORGANIZATION_FIELD", "field": field})
        organization_id, state = active_nova()
        updated = update_nova_organization(state, body)
        registry.save_product_state(f"nova_organization_{organization_id}", state)
        return {"ok": True, "organization": updated, "active_organization_id": organization_id}

    @app.post("/api/v13/nova/organizations")
    def v13_nova_create_organization(body: dict[str, Any]) -> dict[str, Any]:
        name = str(body.get("name", "")).strip()
        if not name or len(name) > 160:
            raise HTTPException(status_code=422, detail={"reason": "ORGANIZATION_NAME_REQUIRED_OR_TOO_LONG"})
        organization_id = f"ORG-{uuid.uuid4().hex[:10].upper()}"
        state = create_empty_nova_organization(name, organization_id)
        state["environment"] = _PRODUCT_ENV.get()
        registry.save_product_state(f"nova_organization_{organization_id}", state)
        registry.save_product_state(active_org_key(_PRODUCT_ENV.get()), organization_id)
        return {"ok": True, "organization": state, "active_organization_id": organization_id, "organizations": nova_organization_summaries()}

    @app.post("/api/v13/nova/organizations/{organization_id}/select")
    def v13_nova_select_organization(organization_id: str) -> dict[str, Any]:
        state = registry.get_product_state(f"nova_organization_{organization_id}")
        if state is None or org_environment(state) != _PRODUCT_ENV.get():
            raise HTTPException(status_code=404, detail={"reason": "ORGANIZATION_NOT_FOUND"})
        registry.save_product_state(active_org_key(_PRODUCT_ENV.get()), organization_id)
        return {"ok": True, "active_organization_id": organization_id, "organization": state}

    @app.post("/api/v13/nova/collaborators")
    def v13_nova_create_collaborator(body: dict[str, Any]) -> dict[str, Any]:
        name = str(body.get("name", "")).strip()
        role = str(body.get("role", "")).strip()
        service = str(body.get("service", "")).strip()
        if not name or not role or not service or any(len(value) > 160 for value in (name, role, service)):
            raise HTTPException(status_code=422, detail={"reason": "COLLABORATOR_NAME_ROLE_SERVICE_REQUIRED_OR_TOO_LONG"})
        organization_id, state = active_nova()
        if not any(str(item.get("id")) == service or str(item.get("name", "")).casefold() == service.casefold() for item in state.get("services", []) if isinstance(item, dict)):
            raise HTTPException(status_code=422, detail={"reason": "COLLABORATOR_SERVICE_NOT_IN_ACTIVE_ORGANIZATION"})
        collaborator = create_nova_collaborator(name, role, service, state)
        registry.save_product_state(f"nova_organization_{organization_id}", state)
        return {"ok": True, "collaborator": collaborator, "organization_id": organization_id}

    @app.post("/api/v13/nova/agents")
    def v13_nova_create_agent(body: dict[str, Any]) -> dict[str, Any]:
        values = {key: str(body.get(key, "")).strip() for key in ("name", "role", "objective", "restrictions")}
        if not values["name"] or not values["role"] or not values["objective"] or any(len(value) > 1000 for value in values.values()):
            raise HTTPException(status_code=422, detail={"reason": "AGENT_NAME_ROLE_OBJECTIVE_REQUIRED_OR_FIELD_TOO_LONG"})
        organization_id, state = active_nova()
        agent = create_nova_agent(values["name"], values["role"], values["objective"], values["restrictions"], state)
        registry.save_product_state(f"nova_organization_{organization_id}", state)
        return {"ok": True, "agent": agent, "organization_id": organization_id}

    @app.post("/api/v13/nova/workflows")
    def v13_nova_create_workflow(body: dict[str, Any]) -> dict[str, Any]:
        name = str(body.get("name", "")).strip()
        objective = str(body.get("objective", "")).strip()
        if not name or len(name) > 160 or len(objective) > 1000:
            raise HTTPException(status_code=422, detail={"reason": "WORKFLOW_NAME_REQUIRED_OR_FIELD_TOO_LONG"})
        organization_id, state = active_nova()
        workflow = create_nova_workflow(name, objective, state)
        registry.save_product_state(f"nova_organization_{organization_id}", state)
        return {"ok": True, "workflow": workflow, "organization_id": organization_id}

    @app.post("/api/v13/nova/reset")
    def v13_nova_reset(body: dict[str, Any]) -> dict[str, Any]:
        if body.get("confirm") is not True:
            raise HTTPException(status_code=400, detail={"reason": "CONFIRMATION_REQUIRED"})
        if _PRODUCT_ENV.get() != "CLIENT":
            raise HTTPException(status_code=422, detail={"reason": "NOVA_DEMO_RESET_CLIENT_ONLY"})
        state = get_nova_commerce_state()
        state["organization_id"] = "NOVA"
        state["is_synthetic_demo"] = True
        registry.save_product_state("nova_organization_NOVA", state)
        registry.save_product_state("nova_active_organization_id", "NOVA")
        return {"ok": True, "status": "NOVA_DEMO_RESET", "state": state}

    @app.post("/api/v13/nova/workflows/{workflow_id}")
    def v13_nova_update_workflow(workflow_id: str, body: dict[str, Any]) -> dict[str, Any]:
        organization_id, state = active_nova()
        candidate = dict(body)
        if "graph_nodes" in body or "graph_edges" in body:
            nodes = body.get("graph_nodes", [])
            edges = body.get("graph_edges", [])
            if not isinstance(nodes, list) or not isinstance(edges, list) or len(nodes) > 100 or len(edges) > 500:
                raise HTTPException(status_code=422, detail={"reason": "INVALID_WORKFLOW_GRAPH_SIZE_OR_SHAPE"})
            node_fields = ("node_id", "label", "capability_id", "agent_id", "responsible", "condition", "inputs", "outputs")
            safe_nodes: list[dict[str, str]] = []
            node_ids: set[str] = set()
            available_agents = {str(agent.get("id")) for agent in state.get("agents", [])}
            available_collaborators = {str(person.get("id")) for person in state.get("collaborators", [])}
            available_capabilities = {
                *(
                    f"MCP:{server.get('name')}/{tool.get('name')}"
                    for server in registry.list_mcp_connections(_PRODUCT_ENV.get())
                    for tool in server.get("tools", [])
                    if tool.get("name") in server.get("selected_tools", [item.get("name") for item in server.get("tools", [])])
                ),
                *(f"API:{service.get('name')}/{operation.get('method')} {operation.get('path')}" for service in registry.list_api_connections(_PRODUCT_ENV.get()) for operation in service.get("operations", [])),
                *gmail_capability_ids(_PRODUCT_ENV.get()),
                *github_capability_ids(_PRODUCT_ENV.get()),
            }
            for node in nodes:
                if not isinstance(node, dict):
                    raise HTTPException(status_code=422, detail={"reason": "WORKFLOW_NODE_MUST_BE_AN_OBJECT"})
                safe = {field: str(node.get(field) or "").strip() for field in node_fields}
                if not safe["node_id"] or safe["node_id"] in node_ids or not safe["label"]:
                    raise HTTPException(status_code=422, detail={"reason": "WORKFLOW_NODE_ID_AND_LABEL_MUST_BE_UNIQUE_AND_PRESENT"})
                if any(len(value) > 2000 for value in safe.values()):
                    raise HTTPException(status_code=422, detail={"reason": "WORKFLOW_NODE_FIELD_TOO_LONG"})
                if safe["agent_id"] and safe["agent_id"] not in available_agents:
                    raise HTTPException(status_code=422, detail={"reason": "WORKFLOW_AGENT_NOT_IN_ACTIVE_ORGANIZATION"})
                if safe["responsible"] and safe["responsible"] not in available_collaborators:
                    raise HTTPException(status_code=422, detail={"reason": "WORKFLOW_RESPONSIBLE_MUST_BE_AN_ORGANIZATION_COLLABORATOR"})
                if safe["capability_id"] and safe["capability_id"] not in available_capabilities:
                    raise HTTPException(status_code=422, detail={"reason": "WORKFLOW_CAPABILITY_NOT_DISCOVERED_IN_CLIENT_ENVIRONMENT"})
                node_ids.add(safe["node_id"])
                safe_nodes.append(safe)
            edge_fields = ("edge_id", "source", "target", "condition")
            safe_edges: list[dict[str, str]] = []
            edge_ids: set[str] = set()
            for edge in edges:
                if not isinstance(edge, dict):
                    raise HTTPException(status_code=422, detail={"reason": "WORKFLOW_EDGE_MUST_BE_AN_OBJECT"})
                safe = {field: str(edge.get(field) or "").strip() for field in edge_fields}
                if not safe["edge_id"] or safe["edge_id"] in edge_ids or safe["source"] not in node_ids or safe["target"] not in node_ids or safe["source"] == safe["target"]:
                    raise HTTPException(status_code=422, detail={"reason": "WORKFLOW_EDGE_ENDPOINTS_AND_ID_MUST_BE_VALID"})
                if any(len(value) > 2000 for value in safe.values()):
                    raise HTTPException(status_code=422, detail={"reason": "WORKFLOW_EDGE_FIELD_TOO_LONG"})
                edge_ids.add(safe["edge_id"])
                safe_edges.append(safe)
            candidate["graph_nodes"] = safe_nodes
            candidate["graph_edges"] = safe_edges
            candidate["steps"] = [node["label"] for node in safe_nodes]
            candidate["tools"] = list(dict.fromkeys(node["capability_id"] for node in safe_nodes if node["capability_id"]))
            candidate["agents"] = list(dict.fromkeys(node["agent_id"] for node in safe_nodes if node["agent_id"]))
        res = update_nova_workflow(workflow_id, candidate, state)
        if not res.get("ok"):
            raise HTTPException(status_code=404, detail=res)
        registry.save_product_state(f"nova_organization_{organization_id}", state)
        return res

    @app.post("/api/v13/nova/agents/{agent_id}")
    def v13_nova_update_agent(agent_id: str, body: dict[str, Any]) -> dict[str, Any]:
        organization_id, state = active_nova()
        if "usable_tools" in body:
            tools = body["usable_tools"]
            available = {
                *(f"MCP:{server.get('name')}/{tool.get('name')}" for server in registry.list_mcp_connections(_PRODUCT_ENV.get()) for tool in server.get("tools", []) if tool.get("name") in server.get("selected_tools", [item.get("name") for item in server.get("tools", [])])),
                *(f"API:{service.get('name')}/{operation.get('method')} {operation.get('path')}" for service in registry.list_api_connections(_PRODUCT_ENV.get()) for operation in service.get("operations", [])),
                *gmail_capability_ids(_PRODUCT_ENV.get()),
                *github_capability_ids(_PRODUCT_ENV.get()),
            }
            if not isinstance(tools, list) or len(tools) > 100 or any(not isinstance(tool, str) or tool not in available for tool in tools):
                raise HTTPException(status_code=422, detail={"reason": "AGENT_TOOL_MUST_BE_A_DISCOVERED_CLIENT_CAPABILITY"})
        res = update_nova_agent(agent_id, body, state)
        if not res.get("ok"):
            raise HTTPException(status_code=404, detail=res)
        registry.save_product_state(f"nova_organization_{organization_id}", state)
        return res

    @app.get("/api/v13/connectors/catalog")
    def v13_connectors_catalog(q: str = "", family: str = "", environment: str = "CLIENT") -> dict[str, Any]:
        scope = product_environment(environment)
        result = query_universal_catalog(q=q, family=family)
        gmail = gmail_config(scope)
        gmail_connection = registry.get_product_state(gmail_connection_key(scope)) or {}
        github_connection = registry.get_product_state(github_connection_key(scope)) or {}
        for provider in result.get("apps", []):
            if provider.get("app_id") == "APP-GITHUB":
                provider["readiness_state"] = "AUTHENTICATED_READ_ONLY" if github_connection.get("status") == "AUTHENTICATED_READ_ONLY" else "TOKEN_CONFIGURATION_REQUIRED"
                provider["real_connection_observed"] = github_connection.get("status") == "AUTHENTICATED_READ_ONLY"
                continue
            if provider.get("app_id") != "APP-GMAIL":
                if provider.get("app_id") == "APP-OLLAMA":
                    probe = probe_ollama_live()
                    provider["readiness_state"] = "LOCAL_SERVICE_REACHABLE_READ_ONLY" if probe.get("ok") else "LOCAL_SERVICE_NOT_REACHABLE"
                    provider["real_connection_observed"] = bool(probe.get("ok"))
                    provider["observed_models_count"] = probe.get("models_count", 0)
                continue
            if gmail_connection.get("status") == "AUTHENTICATED_READ_ONLY":
                provider["readiness_state"] = "AUTHENTICATED_READ_ONLY"
                provider["real_connection_observed"] = True
            elif gmail_connection.get("status") == "REAUTHORIZATION_REQUIRED":
                provider["readiness_state"] = "REAUTHORIZATION_REQUIRED"
            elif gmail.get("client_id") and gmail.get("client_secret_configured"):
                provider["readiness_state"] = "USER_CONSENT_REQUIRED"
            else:
                provider["readiness_state"] = "OAUTH_CONFIGURATION_REQUIRED"
        return {**result, "custom_connectors": registry.list_client_connector_drafts()}

    @app.get("/api/v16/github/connection")
    def v16_github_connection(environment: str = "CLIENT") -> dict[str, Any]:
        return github_public_connection(product_environment(environment))

    @app.post("/api/v16/github/connect")
    def v16_github_connect(body: dict[str, Any]) -> dict[str, Any]:
        environment = product_environment(body.get("environment"))
        token = str(body.get("token") or "").strip()
        if len(token) < 20 or len(token) > 512 or any(char in token for char in "\r\n\x00"):
            raise HTTPException(status_code=422, detail={"reason": "GITHUB_FINE_GRAINED_TOKEN_INVALID"})
        try:
            account = github_get(token, "/user")
            login = str(account.get("login") or "") if isinstance(account, dict) else ""
            if not login:
                raise RuntimeError("GITHUB_AUTHENTICATED_ACCOUNT_ID_MISSING")
            repositories, has_more = github_list_repositories(token, 1)
        except RuntimeError as exc:
            raise HTTPException(status_code=502, detail={"reason": str(exc)}) from exc
        sid, destination, auth_mode = github_token_binding(environment)
        try:
            put_secret(sid, destination, auth_mode, token, secret_vault_path)
        except Exception as exc:
            raise HTTPException(status_code=503, detail={"reason": "WINDOWS_DPAPI_SECRET_STORE_UNAVAILABLE"}) from exc
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        registry.save_product_state(github_connection_key(environment), {
            "status": "AUTHENTICATED_READ_ONLY", "login": login,
            "account_id": int(account.get("id") or 0), "account_type": str(account.get("type") or "User"),
            "connected_at": now, "last_verified_at": now,
            "repository_count_observed": len(repositories), "repositories_more_available": has_more,
            "authentication_method": "FINE_GRAINED_PERSONAL_ACCESS_TOKEN",
            "permissions": "Provider-enforced; token value is never returned",
        })
        return {"ok": True, **github_public_connection(environment), "account": {"login": login, "id": int(account.get("id") or 0), "type": str(account.get("type") or "User")},
                "repositories": repositories, "has_more": has_more, "observed_from_github": True, "read_only": True}

    @app.post("/api/v16/github/reuse")
    def v16_github_reuse(body: dict[str, Any]) -> dict[str, Any]:
        """Réutilise le jeton GitHub de l'autre espace (même personne), sans jamais l'afficher."""
        target = product_environment(body.get("environment"))
        source = product_environment(body.get("from_environment"))
        if target == source:
            raise HTTPException(status_code=422, detail={"reason": "GITHUB_REUSE_SAME_ENVIRONMENT"})
        if body.get("confirm") is not True:
            raise HTTPException(status_code=422, detail={"reason": "GITHUB_REUSE_CONFIRMATION_REQUIRED"})
        return v16_github_connect({"environment": target, "token": github_token(source)})

    @app.get("/api/v16/github/repositories")
    def v16_github_repositories(environment: str = "CLIENT", page: int = 1) -> dict[str, Any]:
        scope = product_environment(environment)
        if page < 1 or page > 100:
            raise HTTPException(status_code=422, detail={"reason": "GITHUB_REPOSITORY_PAGE_INVALID"})
        token = github_token(scope)
        try:
            repositories, has_more = github_list_repositories(token, page)
        except RuntimeError as exc:
            raise HTTPException(status_code=502, detail={"reason": str(exc)}) from exc
        return {"ok": True, "environment": scope, "repositories": repositories, "page": page, "has_more": has_more,
                "read_only": True, "observed_from_github": True}

    @app.get("/api/v16/github/repositories/{owner}/{repo}/branches")
    def v16_github_branches(owner: str, repo: str, environment: str = "CLIENT") -> dict[str, Any]:
        scope = product_environment(environment)
        token = github_token(scope)
        try:
            return {"ok": True, "environment": scope, "repository": f"{owner}/{repo}", **github_list_branches(token, owner, repo), "read_only": True}
        except RuntimeError as exc:
            raise HTTPException(status_code=502, detail={"reason": str(exc)}) from exc

    @app.get("/api/v16/github/repositories/{owner}/{repo}/tree")
    def v16_github_tree(owner: str, repo: str, ref: str, environment: str = "CLIENT") -> dict[str, Any]:
        scope = product_environment(environment)
        if not github_valid_ref(ref):
            raise HTTPException(status_code=422, detail={"reason": "GITHUB_REF_INVALID"})
        token = github_token(scope)
        try:
            return {"ok": True, "environment": scope, "repository": f"{owner}/{repo}", **github_repository_tree(token, owner, repo, ref), "read_only": True}
        except RuntimeError as exc:
            raise HTTPException(status_code=502, detail={"reason": str(exc)}) from exc

    @app.get("/api/v16/github/repositories/{owner}/{repo}/contents")
    def v16_github_repository_contents(owner: str, repo: str, environment: str = "CLIENT", path: str = "", ref: str = "") -> dict[str, Any]:
        scope = product_environment(environment)
        if not owner or not repo or len(owner) > 100 or len(repo) > 100 or len(path) > 512 or ".." in path.split("/") or (ref and not github_valid_ref(ref)):
            raise HTTPException(status_code=422, detail={"reason": "GITHUB_REPOSITORY_PATH_INVALID"})
        token = github_token(scope)
        try:
            result = github_read_repository_file(token, owner, repo, path, ref)
        except RuntimeError as exc:
            raise HTTPException(status_code=502, detail={"reason": str(exc)}) from exc
        return {"ok": True, "environment": scope, "repository": f"{owner}/{repo}", "file": result,
                "read_only": True, "observed_from_github": True}

    # ---- Exécution de processus : lecture seule uniquement, côté serveur ----
    def workflow_execution_order(nodes: list[dict[str, Any]], edges: list[dict[str, Any]]) -> list[dict[str, Any]]:
        ids = [str(n.get("node_id")) for n in nodes]
        by_id = {str(n.get("node_id")): n for n in nodes}
        indegree = {i: 0 for i in ids}
        outgoing: dict[str, list[str]] = {i: [] for i in ids}
        for edge in edges:
            s, d = str(edge.get("source")), str(edge.get("target"))
            if s in by_id and d in by_id:
                outgoing[s].append(d)
                indegree[d] += 1
        ready = [i for i in ids if indegree[i] == 0]
        ordered: list[str] = []
        while ready:
            current = ready.pop(0)
            ordered.append(current)
            for nxt in outgoing[current]:
                indegree[nxt] -= 1
                if indegree[nxt] == 0:
                    ready.append(nxt)
        if len(ordered) != len(ids):
            raise HTTPException(status_code=422, detail={"reason": "WORKFLOW_HAS_A_LOOP"})
        return [by_id[i] for i in ordered]

    def run_readonly_step(node: dict[str, Any], environment: str, allowed: set[str]) -> dict[str, Any]:
        capability = str(node.get("capability_id") or "")
        base = {"node_id": str(node.get("node_id")), "label": str(node.get("label") or ""), "capability_id": capability}
        if not capability:
            return {**base, "status": "SKIPPED", "message": "Étape sans outil : rien à exécuter.", "lines": []}
        if capability not in allowed or not capability.startswith(("GITHUB:", "GMAIL:")):
            return {**base, "status": "NOT_AVAILABLE", "message": "Cet outil ne peut pas encore être lancé depuis un processus.", "lines": []}
        if capability.startswith("GMAIL:"):
            # Confidentialité : seul un NOMBRE est conservé dans l'historique, jamais d'objet, d'expéditeur ni d'extrait.
            if capability.endswith("/READ_MESSAGE_METADATA"):
                return {**base, "status": "NOT_AVAILABLE", "message": "La lecture des objets et expéditeurs n’est pas conservée dans l’historique d’un processus. Utilisez le panneau Gmail pour la consulter.", "lines": []}
            try:
                tokens, _ = gmail_tokens(environment)
                if capability.endswith("/PROFILE"):
                    profile = gmail_get(tokens["access_token"], "users/me/profile")
                    return {**base, "status": "OK", "message": f"Gmail a répondu : la boîte contient {int(profile.get('messagesTotal', 0))} message(s). Aucun contenu n’est conservé.", "lines": []}
                listed = gmail_get(tokens["access_token"], "users/me/messages", {"maxResults": 10})
                count = len(listed.get("messages") or [])
                return {**base, "status": "OK", "message": f"Gmail a répondu : {count} message(s) récent(s) trouvé(s) (10 au plus). Aucun objet ni expéditeur n’est conservé dans l’historique.", "lines": []}
            except HTTPException as exc:
                reason = exc.detail.get("reason") if isinstance(exc.detail, dict) else str(exc.detail)
                return {**base, "status": "FAILED", "message": f"Gmail n’est pas utilisable : {reason}", "lines": []}
            except RuntimeError as exc:
                return {**base, "status": "FAILED", "message": f"Gmail a refusé ou n’a pas répondu : {exc}", "lines": []}
        try:
            token = github_token(environment)
            if capability.endswith("/LIST_REPOSITORIES"):
                repositories: list[dict[str, Any]] = []
                has_more = False
                for page_number in range(1, 6):  # 5 pages de 100 au plus
                    page_items, has_more = github_list_repositories(token, page_number)
                    repositories.extend(page_items)
                    if not has_more:
                        break
                private_count = sum(1 for r in repositories if r.get("private"))
                public_count = len(repositories) - private_count
                lines = [f"{r.get('full_name')} ({'privé' if r.get('private') else 'public'})" for r in repositories[:100]]
                more = " Il y en a encore d’autres (500 lus au maximum)." if has_more else ""
                return {**base, "status": "OK",
                        "message": f"GitHub a répondu : {len(repositories)} dépôt(s), dont {private_count} privé(s) et {public_count} public(s).{more}",
                        "lines": lines}
            spec = str(node.get("inputs") or "").strip()
            repo_part, _, path = spec.partition(":")
            owner, _, repo = repo_part.strip().partition("/")
            if not owner or not repo or ".." in path.split("/") or len(path) > 512:
                return {**base, "status": "NEEDS_INPUT", "message": "Indiquez dans « Entrées » le dépôt sous la forme propriétaire/nom ou propriétaire/nom:chemin.", "lines": []}
            result = github_read_repository_file(token, owner.strip(), repo.strip(), path.strip())
            if result.get("entries") is not None:
                lines = [f"{'dossier' if e.get('type') == 'dir' else 'fichier'} · {e.get('name')}" for e in result["entries"][:12]]
                return {**base, "status": "OK", "message": f"GitHub a répondu : {owner}/{repo} · {path.strip() or 'racine'}.", "lines": lines}
            content = str(result.get("content") or "")
            return {**base, "status": "OK", "message": f"GitHub a répondu : {owner}/{repo} · {path.strip()}.", "lines": content[:600].splitlines()[:12]}
        except HTTPException as exc:
            reason = exc.detail.get("reason") if isinstance(exc.detail, dict) else str(exc.detail)
            return {**base, "status": "FAILED", "message": f"GitHub n’est pas utilisable : {reason}", "lines": []}
        except RuntimeError as exc:
            return {**base, "status": "FAILED", "message": f"GitHub a refusé ou n’a pas répondu : {exc}", "lines": []}

    @app.post("/api/v16/workflows/{workflow_id}/run")
    def v16_run_workflow(workflow_id: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        environment = product_environment((body or {}).get("environment", "CLIENT"))
        env_token = _PRODUCT_ENV.set(environment)  # le corps de la requête fait foi pour cette exécution
        try:
            organization_id, state = active_nova()
        finally:
            _PRODUCT_ENV.reset(env_token)
        workflow = next((w for w in state.get("workflows", []) if isinstance(w, dict) and str(w.get("id")) == workflow_id), None)
        if workflow is None:
            raise HTTPException(status_code=404, detail={"reason": "WORKFLOW_NOT_FOUND"})
        nodes = [n for n in workflow.get("graph_nodes", []) if isinstance(n, dict)]
        if not nodes:
            raise HTTPException(status_code=422, detail={"reason": "WORKFLOW_HAS_NO_STEPS"})
        allowed = github_capability_ids(environment) | gmail_capability_ids(environment)
        started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        steps = [run_readonly_step(n, environment, allowed) for n in workflow_execution_order(nodes, [e for e in workflow.get("graph_edges", []) if isinstance(e, dict)])]
        failed = any(s["status"] == "FAILED" for s in steps)
        executed = sum(1 for s in steps if s["status"] == "OK")
        outcome = "FAILED" if failed else ("COMPLETED" if executed and all(s["status"] in {"OK", "SKIPPED"} for s in steps) else "INCOMPLETE")
        run = {"run_id": f"RUN-{int(time.time() * 1000)}", "workflow_id": workflow_id, "workflow_name": str(workflow.get("name") or ""),
               "organization_id": organization_id, "environment": environment, "started_at": started, "outcome": outcome,
               "steps": steps, "mode": "READ_ONLY", "real_client_effect": False, "authority": "NONE"}
        key = f"workflow_runs_{environment}"
        history = registry.get_product_state(key) or []
        if not isinstance(history, list):
            history = []
        registry.save_product_state(key, ([run] + history)[:30])
        return {"ok": True, "run": run}

    @app.post("/api/v16/workflows/{workflow_id}/analysis")
    def v16_workflow_analysis(workflow_id: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        environment = product_environment((body or {}).get("environment", "CLIENT"))
        with environment_scope(environment):
            _, state = active_nova()
        workflow = next((w for w in state.get("workflows", []) if isinstance(w, dict) and str(w.get("id")) == workflow_id), None)
        if workflow is None:
            raise HTTPException(status_code=404, detail={"reason": "WORKFLOW_NOT_FOUND"})
        result = workflow_structure_analysis(workflow)
        analysis = result.get("analysis") or {}
        return {"environment": environment, "workflow_id": workflow_id, "connected": result["connected"], "error": result.get("error"),
                "status": analysis.get("status"), "findings": analysis.get("findings", []), "unknowns": analysis.get("unknowns", []),
                "labels": result.get("labels", {}), "authorizing": False, "read_only": True, "decision_authority": "KX108_ONLY"}

    @app.post("/api/v16/build11/resource-admission")
    def v16_build11_resource_admission(body: dict[str, Any]) -> dict[str, Any]:
        restricted = body.get("restricted_resources") or []
        if not isinstance(restricted, list) or not all(isinstance(x, str) for x in restricted):
            raise HTTPException(status_code=422, detail={"reason": "RESTRICTED_RESOURCES_MUST_BE_A_LIST_OF_TEXT"})
        res = resource_admission(body.get("contract"), body.get("resource_id"), restricted)
        result = res["result"]
        op = registry.record_operation(
            kind="BUILD11_RESOURCE_ADMISSION", actor_id="frontend:pilotage", status=str(result.get("status", "HOLD")),
            intent="BUILD11 application preflight for a mission resource request",
            payload={"resource_id": str(body.get("resource_id", ""))[:200], "restricted_count": len(restricted)}, result=result,
            provenance_class=res.get("provenance_class", "REAL_NATIVE"), provenance_source="obsidia_product_resource_admission_v1",
        )
        return {"ok": True, "result": result, "op_id": op["op_id"], "connected": res["connected"], "decision_authority": "KX108_ONLY"}

    # --- Approbations du Fondateur : confirmation humaine au terminal ---------------------------
    # Ce n'est PAS une signature cryptographique et cela n'autorise rien : le noyau KX108 reste
    # seul décideur. Le code à retaper n'est jamais renvoyé par la liste (seulement par /challenge,
    # utilisé par le terminal). Application locale : ce n'est pas une frontière de sécurité.
    def _approvals_key(scope: str) -> str:
        return f"founder_approvals_{scope}"

    def _approvals_load(scope: str) -> list[dict[str, Any]]:
        import datetime as _dt
        items = registry.get_product_state(_approvals_key(scope)) or []
        items = [i for i in items if isinstance(i, dict)] if isinstance(items, list) else []
        now = _dt.datetime.now(_dt.timezone.utc).isoformat()
        for item in items:
            if item.get("status") == "PENDING" and str(item.get("expires_at", "")) < now:
                item["status"] = "EXPIRED"
        return items

    def _approval_public(item: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in item.items() if k != "nonce"}

    def _approval_require_founder(environment: str) -> str:
        scope = product_environment(environment)
        if scope != "FOUNDER":
            raise HTTPException(status_code=403, detail={"reason": "APPROVALS_FOUNDER_ONLY"})
        return scope

    @app.post("/api/v16/approvals")
    def v16_approval_create(body: dict[str, Any]) -> dict[str, Any]:
        import datetime as _dt, hashlib as _hl, secrets as _sec
        scope = _approval_require_founder(str(body.get("environment", "")))
        subject = str(body.get("subject") or "").strip()
        details = str(body.get("details") or "").strip()
        if not subject or len(subject) > 200 or len(details) > 1500:
            raise HTTPException(status_code=422, detail={"reason": "APPROVAL_SUBJECT_REQUIRED_OR_TOO_LONG"})
        now = _dt.datetime.now(_dt.timezone.utc)
        item = {"id": f"APR-{_sec.token_hex(4).upper()}", "subject": subject, "details": details,
                "subject_sha256": _hl.sha256(f"{subject}\n{details}".encode("utf-8")).hexdigest(),
                "nonce": _sec.token_hex(3).upper(), "status": "PENDING",
                "created_at": now.isoformat(), "expires_at": (now + _dt.timedelta(hours=24)).isoformat(),
                "method": "TERMINAL_CONFIRMATION", "cryptographic_signature": False, "authority": "NONE",
                "real_client_effect": False}
        items = _approvals_load(scope)
        registry.save_product_state(_approvals_key(scope), ([item] + items)[:100])
        return {"ok": True, "approval": _approval_public(item)}

    @app.get("/api/v16/approvals")
    def v16_approval_list(environment: str = "FOUNDER") -> dict[str, Any]:
        scope = _approval_require_founder(environment)
        return {"environment": scope, "approvals": [_approval_public(i) for i in _approvals_load(scope)],
                "cryptographic_signature": False, "authority": "NONE"}

    @app.get("/api/v16/approvals/{approval_id}/challenge")
    def v16_approval_challenge(approval_id: str, environment: str = "FOUNDER") -> dict[str, Any]:
        scope = _approval_require_founder(environment)
        item = next((i for i in _approvals_load(scope) if i.get("id") == approval_id), None)
        if item is None:
            raise HTTPException(status_code=404, detail={"reason": "APPROVAL_NOT_FOUND"})
        if item.get("status") != "PENDING":
            raise HTTPException(status_code=409, detail={"reason": f"APPROVAL_NOT_PENDING_{item.get('status')}"})
        return {"id": item["id"], "subject": item["subject"], "details": item["details"],
                "subject_sha256": item["subject_sha256"], "nonce": item["nonce"], "expires_at": item["expires_at"]}

    @app.post("/api/v16/approvals/{approval_id}/confirm")
    def v16_approval_confirm(approval_id: str, body: dict[str, Any]) -> dict[str, Any]:
        import datetime as _dt, hmac as _hmac
        scope = _approval_require_founder(str(body.get("environment", "")))
        decision = str(body.get("decision") or "").upper()
        if decision not in {"APPROVE", "REFUSE"}:
            raise HTTPException(status_code=422, detail={"reason": "APPROVAL_DECISION_INVALID"})
        items = _approvals_load(scope)
        item = next((i for i in items if i.get("id") == approval_id), None)
        if item is None:
            raise HTTPException(status_code=404, detail={"reason": "APPROVAL_NOT_FOUND"})
        if item.get("status") != "PENDING":
            raise HTTPException(status_code=409, detail={"reason": f"APPROVAL_NOT_PENDING_{item.get('status')}"})
        verb = "APPROUVER" if decision == "APPROVE" else "REFUSER"
        expected = f"{verb} {item['nonce']}"
        if not _hmac.compare_digest(str(body.get("typed") or "").strip().encode("utf-8"), expected.encode("utf-8")):
            raise HTTPException(status_code=403, detail={"reason": "APPROVAL_CONFIRMATION_TEXT_MISMATCH"})
        with environment_scope(scope):
            _, org_state = active_nova()
        founder = next((c for c in org_state.get("collaborators", []) if isinstance(c, dict) and "fondateur" in str(c.get("role", "")).lower()), None)
        item["status"] = "CONFIRMED" if decision == "APPROVE" else "REFUSED"
        item["decided_at"] = _dt.datetime.now(_dt.timezone.utc).isoformat()
        item["decided_by"] = str(founder.get("name")) if founder else "Fondateur (non déclaré dans l’organisation)"
        registry.save_product_state(_approvals_key(scope), items[:100])
        registry.record_operation(kind="FOUNDER_TERMINAL_APPROVAL", actor_id="terminal:founder", status=item["status"],
                                  intent="Confirmation humaine au terminal (non cryptographique, n'autorise rien)",
                                  payload={"approval_id": item["id"], "subject_sha256": item["subject_sha256"]},
                                  result={"status": item["status"], "authority": "NONE", "cryptographic_signature": False},
                                  provenance_class="REAL_NATIVE", provenance_source="p1_product_terminal_approval")
        return {"ok": True, "approval": _approval_public(item)}

    @app.post("/api/v16/missions/run-local")
    def v16_mission_run_local(body: dict[str, Any]) -> dict[str, Any]:
        return {**run_local_task(str(body.get("instruction") or "")), "actions": False}

    @app.get("/api/v16/guide/status")
    def v16_guide_status() -> dict[str, Any]:
        return {**guide_status(), "authority": "NONE", "actions": False}

    @app.post("/api/v16/guide/ask")
    def v16_guide_ask(body: dict[str, Any]) -> dict[str, Any]:
        history = body.get("history") if isinstance(body.get("history"), list) else []
        return {**ask_guide(str(body.get("question") or ""), history, str(body.get("page") or ""), corpus=founder_access is None or _PRODUCT_ENV.get() == "FOUNDER"), "actions": False}

    # --- Missions du projet (Fondateur) : ce qui est à faire, en cours, à contrôler ------------------
    # Déclaratif : un statut est posé par l'utilisateur, il n'atteste rien et n'autorise rien.
    MISSION_STATUSES = ("TODO", "DOING", "REVIEW", "DONE", "ARCHIVED")

    def _missions_key(scope: str) -> str:
        return f"founder_missions_{scope}"

    def _missions_load(scope: str) -> list[dict[str, Any]]:
        items = registry.get_product_state(_missions_key(scope)) or []
        return [i for i in items if isinstance(i, dict)] if isinstance(items, list) else []

    def _mission_founder(environment: str) -> str:
        scope = product_environment(environment)
        if scope != "FOUNDER":
            raise HTTPException(status_code=403, detail={"reason": "MISSIONS_FOUNDER_ONLY"})
        return scope

    @app.get("/api/v16/missions")
    def v16_missions_list(environment: str = "FOUNDER") -> dict[str, Any]:
        scope = _mission_founder(environment)
        return {"environment": scope, "missions": [m for m in _missions_load(scope) if m.get("status") != "ARCHIVED"],
                "statuses": list(MISSION_STATUSES), "declarative": True, "authority": "NONE"}

    @app.post("/api/v16/missions")
    def v16_mission_create(body: dict[str, Any]) -> dict[str, Any]:
        import secrets as _sec
        scope = _mission_founder(str(body.get("environment", "")))
        title = str(body.get("title") or "").strip()
        details = str(body.get("details") or "").strip()
        owner = str(body.get("owner") or "").strip()
        if not title or len(title) > 160 or len(details) > 2000 or len(owner) > 120:
            raise HTTPException(status_code=422, detail={"reason": "MISSION_TITLE_REQUIRED_OR_TOO_LONG"})
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        mission = {"id": f"MIS-{_sec.token_hex(3).upper()}", "title": title, "details": details, "owner": owner,
                   "status": "TODO", "handoff_id": "", "created_at": now, "updated_at": now, "authority": "NONE"}
        registry.save_product_state(_missions_key(scope), ([mission] + _missions_load(scope))[:300])
        return {"ok": True, "mission": mission}

    @app.post("/api/v16/missions/{mission_id}")
    def v16_mission_update(mission_id: str, body: dict[str, Any]) -> dict[str, Any]:
        scope = _mission_founder(str(body.get("environment", "")))
        items = _missions_load(scope)
        mission = next((m for m in items if m.get("id") == mission_id), None)
        if mission is None:
            raise HTTPException(status_code=404, detail={"reason": "MISSION_NOT_FOUND"})
        if "status" in body:
            if body["status"] not in MISSION_STATUSES:
                raise HTTPException(status_code=422, detail={"reason": "MISSION_STATUS_INVALID"})
            mission["status"] = body["status"]
        for key, limit in (("title", 160), ("details", 2000), ("owner", 120), ("handoff_id", 80)):
            if key in body:
                value = str(body[key] or "").strip()
                if len(value) > limit or (key == "title" and not value):
                    raise HTTPException(status_code=422, detail={"reason": "MISSION_FIELD_INVALID"})
                mission[key] = value
        mission["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        registry.save_product_state(_missions_key(scope), items)
        return {"ok": True, "mission": mission}

    @app.get("/api/v16/workflows/{workflow_id}/runs")
    def v16_workflow_runs(workflow_id: str, environment: str = "CLIENT") -> dict[str, Any]:
        scope = product_environment(environment)
        history = registry.get_product_state(f"workflow_runs_{scope}") or []
        return {"environment": scope, "runs": [r for r in history if isinstance(r, dict) and r.get("workflow_id") == workflow_id]}

    @app.post("/api/v16/convergence/try-intent")
    def convergence_try_intent(request: IntentTryRequest, environment: str = "FOUNDER") -> dict[str, Any]:
        """Essai en lecture seule de CAP-ORCH-01 (garde d'intention) : classe un message, n'exécute rien. Fondateur seulement."""
        from ..adapters.convergence_runner_v16 import run_capability
        if product_environment(environment) != "FOUNDER":
            raise HTTPException(status_code=403, detail={"reason": "CONVERGENCE_FOUNDER_ONLY"})
        result = run_capability("CAP-ORCH-01", message=request.message)
        if result is None:
            return {"available": False, "reason": "CAP_ORCH_01_UNAVAILABLE", "read_only": True, "authority": "NONE"}
        return {"available": True, "result": result, "limit": "Ne détecte pas tous les contournements : n'est pas une barrière de sécurité.",
                "read_only": True, "authority": "NONE"}

    @app.post("/api/v16/convergence/ask")
    def convergence_ask(request: IntentTryRequest, environment: str = "FOUNDER") -> dict[str, Any]:
        """Interroge la mémoire d'Obsidia par la chaîne mémoire -> contexte -> voix (3 capacités reprises). Lecture seule, Fondateur seulement."""
        from ..adapters.convergence_runner_v16 import ask_chain
        if product_environment(environment) != "FOUNDER":
            raise HTTPException(status_code=403, detail={"reason": "CONVERGENCE_FOUNDER_ONLY"})
        return ask_chain(request.message)

    def _founder_capability(cap_id: str, environment: str, **kwargs: Any) -> dict[str, Any]:
        """Lance une capacité reprise (liste blanche, processus isolé, lecture seule). Fondateur seulement."""
        from ..adapters.convergence_runner_v16 import run_capability
        if product_environment(environment) != "FOUNDER":
            raise HTTPException(status_code=403, detail={"reason": "CONVERGENCE_FOUNDER_ONLY"})
        result = run_capability(cap_id, **kwargs)
        if result is None:
            return {"available": False, "reason": f"{cap_id.replace('-', '_')}_UNAVAILABLE", "read_only": True, "authority": "NONE"}
        return {"available": True, "result": result, "read_only": True, "authority": "NONE", "kernel_authority": "KX108_ONLY"}

    @app.post("/api/v16/convergence/seal")
    def convergence_seal(request: SealRequest, environment: str = "FOUNDER") -> dict[str, Any]:
        """CAP-PROV-01 : scelle une liste d'éléments dans une racine Merkle (et la compare à une racine attendue). Ne décide rien."""
        return _founder_capability("CAP-PROV-01", environment, items=request.items, expected_root=request.expected_root)

    @app.post("/api/v16/convergence/sigma")
    def convergence_sigma(request: SigmaConsultRequest, environment: str = "FOUNDER") -> dict[str, Any]:
        """CAP-SIG-01 : avis Sigma CONSULTATIF sur un domaine. N'autorise rien : seul KX108 décide."""
        return _founder_capability("CAP-SIG-01", environment, domain=request.domain, payload=request.payload)

    @app.get("/api/v16/convergence/proofs")
    def convergence_proofs(environment: str = "FOUNDER") -> dict[str, Any]:
        """CAP-LEAN-01 : contrôle textuel des preuves Lean du noyau (pas une compilation)."""
        return _founder_capability("CAP-LEAN-01", environment)

    SAVED_RESULTS_KEY = "convergence_saved_results"
    SAVED_RESULTS_MAX = 200

    @app.post("/api/v16/convergence/saved")
    def convergence_save_result(request: SaveResultRequest, environment: str = "FOUNDER") -> dict[str, Any]:
        """Garde un résultat d'outil dans l'historique du produit (texte seulement, 200 maximum). N'agit sur rien d'extérieur."""
        if product_environment(environment) != "FOUNDER":
            raise HTTPException(status_code=403, detail={"reason": "CONVERGENCE_FOUNDER_ONLY"})
        details = json.loads(json.dumps(request.details, ensure_ascii=False, default=str))
        if len(json.dumps(details, ensure_ascii=False)) > 20000:
            raise HTTPException(status_code=422, detail={"reason": "DETAILS_TOO_LARGE"})
        items = (registry.get_product_state(SAVED_RESULTS_KEY) or {}).get("items", [])
        entry = {"id": f"res-{uuid.uuid4().hex[:10]}", "saved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "kind": request.kind,
                 "title": request.title, "summary": request.summary, "details": details, "authority": "NONE"}
        registry.save_product_state(SAVED_RESULTS_KEY, {"items": ([entry] + items)[:SAVED_RESULTS_MAX]})
        return {"saved": True, "entry": entry, "read_only": False, "authority": "NONE", "real_effect": False}

    @app.get("/api/v16/convergence/saved")
    def convergence_saved(environment: str = "FOUNDER") -> dict[str, Any]:
        if product_environment(environment) != "FOUNDER":
            raise HTTPException(status_code=403, detail={"reason": "CONVERGENCE_FOUNDER_ONLY"})
        return {"items": (registry.get_product_state(SAVED_RESULTS_KEY) or {}).get("items", []), "authority": "NONE"}

    @app.delete("/api/v16/convergence/saved/{entry_id}")
    def convergence_unsave(entry_id: str, environment: str = "FOUNDER") -> dict[str, Any]:
        if product_environment(environment) != "FOUNDER":
            raise HTTPException(status_code=403, detail={"reason": "CONVERGENCE_FOUNDER_ONLY"})
        items = (registry.get_product_state(SAVED_RESULTS_KEY) or {}).get("items", [])
        kept = [i for i in items if i.get("id") != entry_id]
        registry.save_product_state(SAVED_RESULTS_KEY, {"items": kept})
        return {"removed": len(items) - len(kept)}

    @app.post("/api/v16/convergence/pilot")
    def convergence_pilot(request: IntentTryRequest, environment: str = "FOUNDER") -> dict[str, Any]:
        """Piloter : une phrase en français -> le bon outil reconnu (lecture seule, rien d'exécuté). Fondateur seulement."""
        from ..adapters.pilot_router_v16 import pilot
        from ..adapters.worksites_v16 import board
        if product_environment(environment) != "FOUNDER":
            raise HTTPException(status_code=403, detail={"reason": "CONVERGENCE_FOUNDER_ONLY"})
        return pilot(request.message, worksites=lambda: board(_missions_load("FOUNDER")))

    GOVERNED_KEY = "convergence_governed_actions"

    @app.post("/api/v16/convergence/govern")
    def convergence_govern(body: dict[str, Any], environment: str = "FOUNDER") -> dict[str, Any]:
        """Parcours gouverné d'une action proposée sur un chantier : la porte KX108 décide (HOLD aujourd'hui), l'action reste suspendue. Journal gardé."""
        if product_environment(environment) != "FOUNDER":
            raise HTTPException(status_code=403, detail={"reason": "CONVERGENCE_FOUNDER_ONLY"})
        from ..adapters.governed_path_v16 import govern
        from ..adapters.worksites_v16 import board as _board
        site = next((i for i in _board(_missions_load("FOUNDER"))["items"] if i.get("id") == str(body.get("site_id") or "")), None)
        if site is None:
            raise HTTPException(status_code=404, detail={"reason": "WORKSITE_NOT_FOUND"})
        result = govern(site, str(body.get("action") or ""), str(body.get("effect") or ""), evaluate_governed_execute_attempt)
        if not result.get("ok"):
            raise HTTPException(status_code=422, detail={"reason": result.get("reason")})
        op = registry.record_operation(kind="GOVERNED_ACTION_PROPOSAL", actor_id="founder:pilot", status=result["status"],
                                       intent=f"Action proposée sur le chantier {site['id']} (passée par la porte KX108)",
                                       payload={"site_id": site["id"], "effect": result["effect"], "action_sha256": result["seal"]},
                                       result={"status": result["status"], "suspended": result["suspended"], "target_mutated": False},
                                       provenance_class="REAL_NATIVE", provenance_source="p1_product_governed_path")
        result["op_id"] = op["op_id"]
        items = (registry.get_product_state(GOVERNED_KEY) or {}).get("items", [])
        registry.save_product_state(GOVERNED_KEY, {"items": ([result] + items)[:200]})
        return result

    @app.get("/api/v16/convergence/governed")
    def convergence_governed(site_id: str = "", environment: str = "FOUNDER") -> dict[str, Any]:
        if product_environment(environment) != "FOUNDER":
            raise HTTPException(status_code=403, detail={"reason": "CONVERGENCE_FOUNDER_ONLY"})
        items = (registry.get_product_state(GOVERNED_KEY) or {}).get("items", [])
        if site_id:
            items = [i for i in items if i.get("site_id") == site_id]
        return {"items": items, "authority": "NONE"}

    @app.post("/api/v16/convergence/compile-preview")
    def convergence_compile_preview(body: dict[str, Any], environment: str = "FOUNDER") -> dict[str, Any]:
        """CAP-OBS-03 : aperçu du code qu'Obsidure produirait pour une classe simple. Rien n'est écrit ni appliqué."""
        if product_environment(environment) != "FOUNDER":
            raise HTTPException(status_code=403, detail={"reason": "CONVERGENCE_FOUNDER_ONLY"})
        import re as _re
        path = str(body.get("path") or "").strip().replace("\\", "/")
        cls = str(body.get("class_name") or "").strip()
        if not _re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_/]{0,80}\.py", path) or ".." in path or path.startswith("/"):
            raise HTTPException(status_code=422, detail={"reason": "PATH_INVALID", "hint": "Chemin relatif se terminant par .py, par exemple periphery/exemple.py"})
        if not _re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,60}", cls):
            raise HTTPException(status_code=422, detail={"reason": "CLASS_NAME_INVALID"})
        defaults = {"str": "", "int": 0, "float": 0.0, "bool": False}
        ops: list[dict[str, Any]] = [{"kind": "CREATE_MODULE", "target_path": path, "payload": {"docstring": str(body.get("docstring") or "")[:300]}},
                                     {"kind": "ADD_CLASS", "target_path": path, "payload": {"name": cls}}]
        for f in (body.get("fields") or [])[:10]:
            name, ann = str(f.get("name") or "").strip(), str(f.get("annotation") or "str")
            if not _re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,60}", name) or ann not in defaults:
                raise HTTPException(status_code=422, detail={"reason": "FIELD_INVALID"})
            ops.append({"kind": "ADD_FIELD", "target_path": path, "payload": {"class_name": cls, "name": name, "annotation": ann, "default_expr": {"kind": "CONSTANT", "value": defaults[ann]}}})
        return _founder_capability("CAP-OBS-03", environment, operations=ops)

    @app.get("/api/v16/convergence/next")
    def convergence_next(site_id: str = "", environment: str = "FOUNDER") -> dict[str, Any]:
        """Que faire ensuite : une réponse par chantier (quoi, avec quel outil, où). Même texte dans l'interface et dans le terminal. Conseil seulement."""
        if product_environment(environment) != "FOUNDER":
            raise HTTPException(status_code=403, detail={"reason": "CONVERGENCE_FOUNDER_ONLY"})
        from ..adapters.next_step_v16 import advise
        from ..adapters.worksites_v16 import board as _board
        items = _board(_missions_load("FOUNDER"))["items"]
        if site_id:
            items = [i for i in items if i.get("id") == site_id]
            if not items:
                raise HTTPException(status_code=404, detail={"reason": "WORKSITE_NOT_FOUND"})
        return {"items": [advise(i) for i in items], "authority": "NONE", "read_only": True}

    LAB_PENDING: dict[str, Any] = {}

    @app.post("/api/v16/lab/plan")
    def lab_plan(body: dict[str, Any], environment: str = "FOUNDER") -> dict[str, Any]:
        """Geste de laboratoire, temps 1 : montre ce qui va se passer, ne fait rien. Fondateur seulement."""
        if product_environment(environment) != "FOUNDER":
            raise HTTPException(status_code=403, detail={"reason": "CONVERGENCE_FOUNDER_ONLY"})
        from ..adapters.lab_actions_v16 import plan
        result = plan(str(body.get("kind") or ""), dict(body.get("params") or {}), LAB_PENDING)
        if not result.get("ok"):
            raise HTTPException(status_code=422, detail={"reason": result.get("reason")})
        return result

    @app.post("/api/v16/lab/run")
    def lab_run(body: dict[str, Any], environment: str = "FOUNDER") -> dict[str, Any]:
        """Geste de laboratoire, temps 2 : exécute APRÈS confirmation (jeton à usage unique). Dépôt de laboratoire seulement ; ni commit ni push."""
        if product_environment(environment) != "FOUNDER":
            raise HTTPException(status_code=403, detail={"reason": "CONVERGENCE_FOUNDER_ONLY"})
        from ..adapters.lab_actions_v16 import run
        result = run(str(body.get("confirm_token") or ""), LAB_PENDING)
        if result.get("executed"):
            op = registry.record_operation(kind="LAB_ACTION", actor_id="founder:pilot", status="DONE" if result["ok"] else "FAILED",
                                           intent="Geste de laboratoire confirmé par le Fondateur (OBSIDIA_UNIFIED seulement)",
                                           payload={"kind": result["kind"], "seal": result.get("seal")}, result={"exit_code": result["exit_code"], "committed": False, "pushed": False},
                                           provenance_class="REAL_NATIVE", provenance_source="p1_product_lab_action")
            result["op_id"] = op["op_id"]
        if not result.get("ok") and not result.get("executed"):
            raise HTTPException(status_code=422, detail={"reason": result.get("reason")})
        return result

    # --- Atelier : conversation avec Brody (lecture seule) et espace de travail réel d'Obsidure -------------------------
    from ..adapters.convergence_runner_v16 import unified_root as unified_root_path
    ATELIER_KEY = "atelier_conversation"

    def _atelier_key(scope: str) -> str:
        import re as _r
        if _r.fullmatch(r"c-[a-f0-9]{6,16}", scope or ""):
            return f"assistant_conv_{scope[2:]}"
        # Un espace de travail garde sa propre conversation avec Brody et avec Obsidure ; les moteurs interrogés et leurs règles restent les mêmes.
        if _r.fullmatch(r"(brody|obsidure)-[a-z0-9]{4,16}", scope or ""):
            return f"{ATELIER_KEY}_{scope.replace('-', '_')}"
        return ATELIER_KEY if scope in ("", "all") else f"{ATELIER_KEY}_{scope if scope in ('brody', 'obsidure') else 'all'}"
    WS_PENDING: dict[str, Any] = {}

    def _founder_only(environment: str) -> None:
        if product_environment(environment) != "FOUNDER":
            raise HTTPException(status_code=403, detail={"reason": "CONVERGENCE_FOUNDER_ONLY"})

    @app.get("/api/v16/atelier/conversation")
    def atelier_conversation(environment: str = "FOUNDER", scope: str = "all") -> dict[str, Any]:
        _founder_only(environment)
        return {"messages": (registry.get_product_state(_atelier_key(scope)) or {}).get("messages", []), "authority": "NONE"}

    @app.delete("/api/v16/atelier/conversation")
    def atelier_clear(environment: str = "FOUNDER", scope: str = "all") -> dict[str, Any]:
        _founder_only(environment)
        registry.save_product_state(_atelier_key(scope), {"messages": []})
        return {"cleared": True}

    @app.post("/api/v16/atelier/say")
    def atelier_say(body: dict[str, Any], environment: str = "FOUNDER") -> dict[str, Any]:
        """Un tour de conversation : Brody natif d'abord ; sans preuves, secours Qwen appuyé sur la mémoire (non attesté) ; une demande de classe est confiée à Obsidure (aperçu, rien n'est écrit). Gardée."""
        _founder_only(environment)
        from ..adapters.convergence_runner_v16 import run_capability
        text = str(body.get("message") or "").strip()[:2000]
        if not text:
            raise HTTPException(status_code=422, detail={"reason": "MESSAGE_REQUIRED"})
        scope = str(body.get("scope") or "all")
        akey = _atelier_key(scope)
        if akey.startswith(f"{ATELIER_KEY}_brody_"):
            scope = "brody"
        espace = ""
        if akey.startswith(f"{ATELIER_KEY}_obsidure_"):
            scope, espace = "obsidure", scope.split("-", 1)[1]
        messages = (registry.get_product_state(akey) or {}).get("messages", [])
        history = [m["text"] for m in messages if m.get("role") == "user"][-8:]
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        import re as _re
        from ..adapters.convergence_runner_v16 import ask_chain
        plan_out: dict[str, Any] | None = None
        form = None
        m_cls = _re.search(r"\bclasse\s+([A-Za-z_][A-Za-z0-9_]*)", text, _re.IGNORECASE)
        if scope != "brody" and m_cls and _re.search(r"\b(cr[ée]e|crée|ajoute|fais|fabrique|construis|g[ée]n[èe]re|[ée]cris)\b", text, _re.IGNORECASE):
            cls = m_cls.group(1)
            m_path = _re.search(r"([A-Za-z0-9_][A-Za-z0-9_/\\]*\.py)", text)
            path = (m_path.group(1).replace("\\", "/") if m_path else f"src/{cls.lower()}.py")
            fields: list[dict[str, str]] = []
            m_f = _re.search(r"\b(?:avec|champs?|attributs?)\s*:?\s*(.+?)(?:\s+dans\s+\S+\.py|$)", text, _re.IGNORECASE)
            if m_f:
                for part in _re.split(r"\s*(?:,|;|\bet\b)\s*", m_f.group(1).strip(" ."))[:10]:
                    name, _, ann = part.strip().partition(":")
                    name = _re.sub(r"[^A-Za-z0-9_]", "", name.strip().lower())
                    if name and name not in {"un", "une", "des", "les", "le", "la", "champ", "champs"}:
                        fields.append({"name": name, "annotation": ann.strip() if ann.strip() in ("str", "int", "float", "bool") else "str"})
            form = {"path": path, "class_name": cls, "docstring": f"Classe {cls}.", "fields": fields}
        if scope != "brody" and not form:
            m_ch = _re.search(r"\bchamp\s+([A-Za-z_][A-Za-z0-9_]*)(?::(str|int|float|bool))?\s+(?:[àa]|au|[àa] la|de|dans)\s+(?:la\s+classe\s+)?([A-Za-z_][A-Za-z0-9_]*)", text, _re.IGNORECASE)
            m_fn = _re.search(r"\bfonction\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(([^)]*)\)(?:\s*(?:->|retourne)\s*([A-Za-z_][A-Za-z0-9_]*))?", text, _re.IGNORECASE)
            m_p = _re.search(r"([A-Za-z0-9_][A-Za-z0-9_/\\]*\.py)", text)
            verb = _re.search(r"\b(cr[ée]e|ajoute|fais|fabrique|construis|g[ée]n[èe]re|[ée]cris)\b", text, _re.IGNORECASE)
            if verb and m_ch:
                form = {"kind": "champ", "path": (m_p.group(1).replace("\\", "/") if m_p else f"src/{m_ch.group(3).lower()}.py"), "class_name": m_ch.group(3),
                        "fields": [{"name": m_ch.group(1), "annotation": (m_ch.group(2) or "str").lower()}]}
            elif verb and m_fn:
                args_spec = []
                for part in [x for x in _re.split(r"\s*,\s*", m_fn.group(2).strip()) if x]:
                    n, _, ann = part.partition(":")
                    args_spec.append({"name": n.strip(), "annotation": ann.strip() if ann.strip() in ("str", "int", "float", "bool") else "str"})
                ret = (m_fn.group(3) or "str").lower()
                form = {"kind": "fonction", "path": (m_p.group(1).replace("\\", "/") if m_p else "src/outils.py"), "name": m_fn.group(1), "args": args_spec,
                        "returns": ret if ret in ("str", "int", "float", "bool") else "str", "returns_arg": (args_spec[0]["name"] if args_spec else "")}
        extra_reply = None
        if scope not in ("brody", "obsidure") and not form:
            from ..adapters import skills_chat_v16 as sk
            hit = sk.detect(text)
            if hit and hit[0] == "invariants":
                lines = [f"- {a} ({b})" for a, b in sk.INVARIANTS]
                extra_reply = {"role": "brody", "ok": True, "status": "SKILL_INVARIANTS", "engines": ["Skill obsidia-invariants"], "at": now, "text": "Règles qui valent pour tout Obsidia :\n" + "\n".join(lines)}
            elif hit and hit[0] == "noyau":
                res = evaluate_governed_execute_attempt(hit[1]["operation"])
                v = res.get("verdict", {})
                op = registry.record_operation(kind="GOVERNED_EXECUTE_ATTEMPT", actor_id="founder:chat", status=str(v.get("status", "HOLD")), intent=f"Demande au noyau depuis le chat : {hit[1]['operation']}",
                                               payload={"operation": hit[1]["operation"]}, result=v, provenance_class=res.get("provenance_class", "REAL_NATIVE"), provenance_source="obsidia_governance_cli_v1.py")
                extra_reply = {"role": "brody", "ok": True, "status": "KERNEL_" + str(v.get("status", "HOLD")), "engines": ["Noyau KX108 (porte réelle)"], "at": now,
                               "text": f"Demande « {hit[1]['operation']} » transmise au noyau.\nRéponse : {v.get('status')} — {v.get('reason')}\nAction autorisée : {'oui' if v.get('execution_authorized') else 'non'} · cible modifiée : {'oui' if v.get('target_mutated') else 'non'}\nTrace : {op['op_id']} (seul KX108 décide ; HOLD n'est pas une panne)."}
            elif hit and hit[0] == "traces":
                ops = registry.list_operations(limit=8)
                extra_reply = {"role": "brody", "ok": True, "status": "TRACES", "engines": ["Journal des opérations"], "at": now,
                               "text": "Dernières traces :\n" + "\n".join(f"- {o.get('created_at', '')[:19]} · {o.get('kind')} · {o.get('status')} · {o.get('op_id')}" for o in ops)}
            elif hit and hit[0] == "capacites":
                from ..adapters import stack_v16 as _st
                cl = _st.capabilities()
                ok = [c for c in cl if (c.get("failed") or 0) == 0]
                extra_reply = {"role": "brody", "ok": True, "status": "CAPABILITIES", "engines": ["Capacités"], "at": now,
                               "text": f"{len(cl)} capacités construites, {len(ok)} sans échec de test, {sum(1 for c in cl if c['usable_in_p1'])} utilisables dans l'interface.\n" + "\n".join(f"- {c['id']} : {c['passed']} tests réussis, {c['failed']} en échec, {c['aside']} mis à part" for c in cl[:30]) + "\n(Dites « Rejoue les tests de CAP-XXX » pour en relancer une.)"}
            elif hit and hit[0] == "mission":
                tgt = {"qwen": "Qwen", "codex": "Codex", "claude": "Claude", "agy": "AGY"}.get(hit[1]["target"], "Codex")
                projects = registry.list_projects()
                proj = next((p_ for p_ in projects if p_.get("name") == "Atelier Fondateur"), None) or registry.create_project({"name": "Atelier Fondateur", "description": "Missions confiées depuis le chat"})
                pid = proj.get("project_id")
                import re as _r2
                mid = "M-CHAT-" + uuid.uuid4().hex[:4].upper()
                prepared = gateway_prepare(GatewayPrepareRequest(project_id=pid, mission_id=mid, agent_target=tgt, objective=hit[1]["objective"]))["handoff"]
                if tgt == "Qwen":
                    _chain = ask_chain(hit[1]["objective"], limit=3)
                    _ex = "\n".join(f"- {x.get('title')}: {str(x.get('excerpt') or '')[:300]}" for x in (_chain.get("results") or [])) or "(aucun extrait trouvé)"
                    q = run_local_task((prepared.get("instruction_txt") or "") + "\n\nEXTRAITS DE LA MÉMOIRE D'OBSIDIA (seule source permise ; si elle ne suffit pas, dis-le au lieu d'inventer) :\n" + _ex + sk.RESPONSE_FORMAT)
                    if q.get("ok"):
                        gateway_declare_transmission(prepared["handoff_id"])
                        imp = gateway_import_return(prepared["handoff_id"], GatewayReturnImportRequest(returned_payload=sk.extract_return_payload(str(q.get("answer")))))
                        ver = imp["comparison"]["verification"]
                        finds = "\n".join(f"  ! {f['detail']}" for f in ver.get("findings", [])) or "  (aucun problème bloquant détecté)"
                        extra_reply = {"role": "brody", "ok": True, "status": "SKILL_MISSION_QWEN", "engines": ["Skill obsidia-mission", "Qwen local", "Skill obsidia-controle-retour"], "at": now, "handoff_id": prepared["handoff_id"],
                                       "text": f"Mission {mid} confiée à Qwen (local). Réponse de Qwen :\n{str(q.get('answer'))[:1500]}\n\nContrôle d'Obsidia ({imp['handoff']['tracking_state']}) :\n{finds}\nCe n'est pas une validation : la décision finale appartient au noyau KX108."}
                    else:
                        extra_reply = {"role": "brody", "ok": False, "engines": [], "at": now, "text": "Qwen n'a pas répondu (" + str(q.get("reason")) + "). La consigne est préparée (mission " + mid + ")."}
                else:
                    extra_reply = {"role": "brody", "ok": True, "status": "SKILL_MISSION", "engines": ["Skill obsidia-mission"], "at": now, "handoff_id": prepared["handoff_id"],
                                   "text": f"Mission {mid} préparée pour {tgt}. Copiez la consigne ci-dessous dans l'outil de {tgt}, puis revenez ici avec : « Voici le retour de l'IA : … » (collez sa réponse).\n\n" + str(prepared.get("instruction_txt") or "")}
            elif hit and hit[0] == "retour":
                mine = [m_["handoff_id"] for m_ in messages if m_.get("handoff_id")]
                h = next((x for hid in reversed(mine) if (x := registry.get_terminal_handoff(hid)) and x.get("tracking_state") in ("INSTRUCTION_PREPARED", "INSTRUCTION_EXPORTED", "EXTERNAL_TRANSMISSION_DECLARED")), None)
                if h is None:
                    extra_reply = {"role": "brody", "ok": False, "engines": [], "at": now, "text": "Aucune mission confiée depuis cette conversation n'attend de retour (je ne touche jamais aux missions des autres pages). Confiez d'abord un travail ici : « Confie à Codex : <objectif> »."}
                else:
                    gateway_declare_transmission(h["handoff_id"])
                    imp = gateway_import_return(h["handoff_id"], GatewayReturnImportRequest(returned_payload=sk.extract_return_payload(hit[1]["text"])))
                    ver = imp["comparison"]["verification"]
                    finds = "\n".join(f"  ! {f['detail']}" for f in ver.get("findings", [])) or "  (aucun problème bloquant détecté)"
                    extra_reply = {"role": "brody", "ok": True, "status": "SKILL_RETURN_CHECK", "engines": ["Skill obsidia-controle-retour"], "at": now,
                                   "text": f"Retour lu pour la mission {h.get('mission_id')} ({imp['handoff']['tracking_state']}). Contrôle :\n{finds}\nCe n'est pas une validation : la décision finale appartient au noyau KX108."}
        if extra_reply is None and scope != "brody" and not form:
            from ..adapters.atelier_router_v16 import detect_lab, match_worksite, wants_worksites
            from ..adapters.worksites_v16 import board as _board_, summary_text as _summary
            from ..adapters.next_step_v16 import advise as _advise
            from ..adapters.pilot_router_v16 import pilot as _pilot, pick_tool as _pick
            caps_dir = unified_root_path() / "capabilities"
            cap_dirs = [d.name for d in caps_dir.iterdir() if d.is_dir()] if caps_dir.is_dir() else []
            lab = detect_lab(text, cap_dirs)
            items = _board_(_missions_load("FOUNDER"))["items"]
            site = match_worksite(text, items)
            if lab:
                try:
                    planned = lab_plan({"kind": lab[0], "params": lab[1]}, environment)
                    extra_reply = {"role": "brody", "ok": True, "status": "LAB_PLAN", "engines": ["Geste de laboratoire"], "at": now, "lab": planned,
                                   "text": "Voici ce que je ferais (rien n'est lancé tant que vous n'avez pas confirmé) :\n- " + "\n- ".join(planned["lines"])}
                except HTTPException as exc:
                    extra_reply = {"role": "brody", "ok": False, "engines": [], "at": now, "text": "Je ne peux pas préparer ce geste : " + str((exc.detail or {}).get("reason") if isinstance(exc.detail, dict) else exc.detail)}
            elif scope in ("brody", "obsidure"):
                extra_reply = None
            elif site is not None and wants_worksites(text):
                adv = _advise(site)
                extra_reply = {"role": "brody", "ok": True, "status": "WORKSITE_ADVICE", "engines": ["Chantiers"], "at": now, "text": "\n".join(adv["text"])}
            elif wants_worksites(text):
                summary, lines = _summary(_board_(_missions_load("FOUNDER")))
                extra_reply = {"role": "brody", "ok": True, "status": "WORKSITES", "engines": ["Chantiers"], "at": now, "text": summary + "\n" + "\n".join(lines[:8]) + "\n(Dites le nom d'un chantier pour savoir quoi faire dessus.)"}
            elif _pick(text) in ("proofs", "seal", "sigma"):
                piloted = _pilot(text)
                extra_reply = {"role": "brody", "ok": True, "status": "TOOL_" + piloted["tool"].upper(), "engines": [piloted["label"]], "at": now,
                               "text": piloted["answer"] + ("\n" + "\n".join(piloted.get("details") or []) if piloted.get("details") else "")}
        if extra_reply is not None:
            reply = extra_reply
        elif form:
            try:
                plan_out = workspace_plan(form, environment, espace)
                reply = {"role": "brody", "ok": True, "status": "OBSIDURE_PLAN", "engines": ["Obsidure (CAP-OBS-03)"], "at": now, "form": form, "plan": plan_out,
                         "text": f"J'ai demandé à Obsidure de préparer « {form.get('kind', 'classe')} » ({form['path']}). Le code est ci-dessous : rien n'est écrit tant que vous n'avez pas cliqué sur « Appliquer »."}
            except HTTPException as exc:
                reply = {"role": "brody", "ok": False, "engines": [], "at": now, "text": "Obsidure ne peut pas préparer ceci : " + str((exc.detail or {}).get("reason") if isinstance(exc.detail, dict) else exc.detail)}
        elif scope == "obsidure":
            reply = {"role": "brody", "ok": False, "engines": [], "at": now, "text": "Ici, on construit avec Obsidure. Dites par exemple : « Crée une classe Client avec nom, age:int dans src/client.py », « Ajoute un champ email à Client dans src/client.py », « Ajoute une fonction total(a:int, b:int) -> int », ou « Rejoue les tests de CAP-OBS-03 ». Pour discuter, allez dans l'espace Brody."}
        else:
            r = run_capability("CAP-BRD-06:converse", message=text, history=history)
            if not r or not r.get("ok"):
                reply = {"role": "brody", "text": "Brody n'a pas pu répondre (" + str((r or {}).get("reason") or "capacité indisponible") + ").", "ok": False, "engines": [], "at": now}
            elif r.get("status") == "SUCCESS":
                reply = {"role": "brody", "text": r["answer"], "ok": True, "status": r.get("status"), "engines": r.get("engines", []), "at": now}
            else:
                # Brody natif manque de preuves : secours Qwen, appuyé sur les fiches de la mémoire, clairement marqué non attesté.
                chain = ask_chain(text, limit=3)
                excerpts = "\n".join(f"- {x.get('title')}: {str(x.get('excerpt') or '')[:300]}" for x in (chain.get("results") or []))
                q = run_local_task("Tu es l'assistant de l'Atelier Obsidia. Réponds en français simple et court. Si la question porte sur Obsidia, appuie-toi UNIQUEMENT sur les extraits de mémoire ci-dessous ; "
                                   "s'ils ne suffisent pas, dis-le et propose une piste. Si c'est une conversation ordinaire, réponds naturellement.\n\nExtraits :\n" + (excerpts or "(aucun)") + "\n\nMessage : " + text)
                if q.get("ok"):
                    reply = {"role": "brody", "ok": True, "status": "FALLBACK_QWEN", "engines": r.get("engines", []), "at": now, "fallback": "qwen",
                             "sources": [x.get("source_ref") for x in (chain.get("results") or [])],
                             "text": str(q.get("answer")) + "\n\n[Brody natif : preuves insuffisantes. Réponse de secours rédigée par Qwen, non attestée.]"}
                else:
                    reply = {"role": "brody", "ok": True, "status": r.get("status"), "engines": r.get("engines", []), "at": now, "text": r["answer"] + "\n\n[Qwen indisponible pour le secours.]"}
        messages = (messages + [{"role": "user", "text": text, "at": now}, reply])[-60:]
        registry.save_product_state(akey, {"messages": messages})
        if akey.startswith("assistant_conv_"):
            idx = (registry.get_product_state("assistant_index") or {}).get("items", [])
            cid = akey[len("assistant_conv_"):]
            for entry in idx:
                if entry.get("id") == cid and entry.get("title") == "Nouvelle conversation":
                    entry["title"] = text[:60]
            registry.save_product_state("assistant_index", {"items": idx})
        return {"reply": reply, "authority": "NONE", "read_only": True, "real_effect": False}

    @app.get("/api/v16/assistant/guide")
    def assistant_guide(environment: str = "FOUNDER") -> dict[str, Any]:
        """Conseils du jour du Fondateur (P1 appliqué à lui-même) : calculés sur l'état réel, conseil seulement."""
        _founder_only(environment)
        from ..adapters import stack_v16
        from ..adapters import workspace_v16 as ws
        from ..adapters.guide_today_v16 import recommendations
        from ..adapters.worksites_v16 import board as _board
        try:
            wstate = ws.state()
        except Exception:  # noqa: BLE001
            wstate = None
        comps = stack_v16.components(wstate, guide_status(), evaluate_governed_execute_attempt("WORLD_ACTION"))
        pending = sum(1 for a in _approvals_load("FOUNDER") if a.get("status") == "PENDING")
        recs = recommendations(_board(_missions_load("FOUNDER"))["items"], comps, stack_v16.capabilities(), pending, wstate)
        return {"items": recs, "authority": "NONE", "read_only": True}

    @app.get("/api/v16/assistant/conversations")
    def assistant_conversations(environment: str = "FOUNDER") -> dict[str, Any]:
        _founder_only(environment)
        return {"items": (registry.get_product_state("assistant_index") or {}).get("items", []), "authority": "NONE"}

    @app.post("/api/v16/assistant/conversations")
    def assistant_new(environment: str = "FOUNDER") -> dict[str, Any]:
        _founder_only(environment)
        cid = uuid.uuid4().hex[:10]
        items = (registry.get_product_state("assistant_index") or {}).get("items", [])
        entry = {"id": cid, "title": "Nouvelle conversation", "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        registry.save_product_state("assistant_index", {"items": ([entry] + items)[:50]})
        return {"conversation": entry, "scope": f"c-{cid}"}

    @app.delete("/api/v16/assistant/conversations/{cid}")
    def assistant_delete(cid: str, environment: str = "FOUNDER") -> dict[str, Any]:
        _founder_only(environment)
        items = [i for i in (registry.get_product_state("assistant_index") or {}).get("items", []) if i.get("id") != cid]
        registry.save_product_state("assistant_index", {"items": items})
        registry.save_product_state(f"assistant_conv_{cid}", {"messages": []})
        return {"removed": cid}

    @app.get("/api/v16/stack/status")
    def stack_status(environment: str = "FOUNDER") -> dict[str, Any]:
        """État réel de toute la pile Obsidia (mesuré à chaque appel) et de chaque capacité. Lecture seule, Fondateur."""
        _founder_only(environment)
        from ..adapters import stack_v16
        from ..adapters import workspace_v16 as ws
        try:
            wstate = ws.state()
        except Exception:  # noqa: BLE001 - l'état de l'espace de travail ne doit pas bloquer le tableau
            wstate = None
        kernel = evaluate_governed_execute_attempt("WORLD_ACTION")
        return {"components": stack_v16.components(wstate, guide_status(), kernel), "capabilities": stack_v16.capabilities(), "authority": "NONE", "read_only": True}

    @app.post("/api/v16/atelier/qwen")
    def atelier_qwen(body: dict[str, Any], environment: str = "FOUNDER") -> dict[str, Any]:
        """Secours : Qwen local répond quand Brody n'a pas assez de preuves (conversation libre). Non attesté, texte seulement."""
        _founder_only(environment)
        text = str(body.get("message") or "").strip()[:2000]
        if not text:
            raise HTTPException(status_code=422, detail={"reason": "MESSAGE_REQUIRED"})
        r = run_local_task("Réponds en français, simplement, à ce message de l'utilisateur. Tu es un assistant de secours : Brody n'a pas trouvé de preuve dans la mémoire d'Obsidia. "
                           "Dis clairement que ta réponse n'est pas tirée de la mémoire d'Obsidia.\n\nMessage : " + text)
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        reply = ({"role": "qwen", "text": str(r.get("answer")), "ok": True, "at": now} if r.get("ok")
                 else {"role": "qwen", "text": "Qwen n'a pas répondu (" + str(r.get("reason")) + ").", "ok": False, "at": now})
        akey = _atelier_key(str(body.get("scope") or "all"))
        messages = ((registry.get_product_state(akey) or {}).get("messages", []) + [reply])[-60:]
        registry.save_product_state(akey, {"messages": messages})
        return {"reply": reply, "authority": "NONE", "attested": False}

    def _dans(espace: str) -> Any:
        from ..adapters import workspace_v16 as ws
        if espace and not ws.ESPACE_OK.fullmatch(espace):
            raise HTTPException(status_code=422, detail={"reason": "WORKSPACE_ID_INVALID"})
        return ws.dans(espace)

    @app.get("/api/v16/workspace")
    def workspace_state(environment: str = "FOUNDER", espace: str = "") -> dict[str, Any]:
        _founder_only(environment)
        from ..adapters import workspace_v16 as ws
        with _dans(espace):
            return {**ws.state(), "authority": "NONE", "pushed": False, "espace": espace}

    @app.get("/api/v16/workspace/file")
    def workspace_file(path: str, environment: str = "FOUNDER", espace: str = "") -> dict[str, Any]:
        _founder_only(environment)
        from ..adapters import workspace_v16 as ws
        try:
            with _dans(espace):
                text = ws.read_source(path)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail={"reason": str(exc)})
        if text is None:
            raise HTTPException(status_code=404, detail={"reason": "FILE_NOT_FOUND"})
        return {"path": path, "text": text[:40000]}

    @app.post("/api/v16/workspace/plan")
    def workspace_plan(body: dict[str, Any], environment: str = "FOUNDER", espace: str = "") -> dict[str, Any]:
        """Temps 1 : Obsidure prépare le fichier en mémoire et le montre. Rien n'est écrit."""
        _founder_only(environment)
        from ..adapters import workspace_v16 as ws
        from ..adapters.convergence_runner_v16 import run_capability
        with _dans(espace):
            try:
                path, ops, mode = ws.build_ops(body)
                ws.ensure()
                current = ws.read_source(path)
                if mode == "new" and current is not None:
                    raise ValueError(f"{path} existe déjà dans l'espace de travail : choisissez un autre nom.")
                if mode == "edit" and current is None:
                    raise ValueError(f"{path} n'existe pas encore dans l'espace de travail : créez d'abord la classe.")
                if mode == "any" and current is None:
                    ops = [{"kind": "CREATE_MODULE", "target_path": path, "payload": {"docstring": "Module créé avec Obsidure."}}] + ops
            except ValueError as exc:
                raise HTTPException(status_code=422, detail={"reason": str(exc)})
        r = run_capability("CAP-OBS-03:apply", operations=ops, sources={path: current} if current is not None else {})
        if not r or not r.get("ok"):
            raise HTTPException(status_code=422, detail={"reason": f"Obsidure refuse : {(r or {}).get('reason') or (r or {}).get('errors') or 'indisponible'}"})
        token = uuid.uuid4().hex[:20]
        for k in list(WS_PENDING)[:-9]:
            WS_PENDING.pop(k, None)
        WS_PENDING[token] = {"files": r["files"], "at": time.time(), "espace": espace}
        with _dans(espace):
            racine = str(ws.root())
        return {"files": r["files"], "confirm_token": token, "written": False, "root": racine, "espace": espace, "authority": "NONE"}

    @app.post("/api/v16/workspace/apply")
    def workspace_apply(body: dict[str, Any], environment: str = "FOUNDER", espace: str = "") -> dict[str, Any]:
        """Temps 2 : après votre confirmation, écrit dans l'espace de travail (et seulement là), contrôle, montre les différences."""
        _founder_only(environment)
        from ..adapters import workspace_v16 as ws
        entry = WS_PENDING.get(str(body.get("confirm_token") or ""))
        if entry and entry.get("espace", "") != espace:  # un plan préparé dans un espace ne s'applique jamais dans un autre
            raise HTTPException(status_code=409, detail={"reason": "PLAN_D_UN_AUTRE_ESPACE"})
        WS_PENDING.pop(str(body.get("confirm_token") or ""), None)
        if not entry or time.time() - entry["at"] > 900:
            raise HTTPException(status_code=422, detail={"reason": "Confirmation absente ou expirée : refaites « Voir le code »."})
        with _dans(espace):
            try:
                written = ws.write_files(entry["files"])
            except ValueError as exc:
                raise HTTPException(status_code=422, detail={"reason": str(exc)})
            checks, etat = ws.check(), ws.state()
        op = registry.record_operation(kind="WORKSPACE_APPLY", actor_id="founder:atelier", status="DONE" if checks["compiles"] else "CHECK_FAILED",
                                       intent="Obsidure écrit dans l'espace de travail après confirmation du Fondateur (Voie A, laboratoire)",
                                       payload={"files": written, "espace": espace or "general"}, result={"compiles": checks["compiles"], "pushed": False},
                                       provenance_class="REAL_NATIVE", provenance_source="p1_product_workspace")
        return {"written": written, "checks": checks, "state": etat, "op_id": op["op_id"], "authority": "NONE", "pushed": False}

    @app.post("/api/v16/workspace/keep")
    def workspace_keep(body: dict[str, Any], environment: str = "FOUNDER", espace: str = "") -> dict[str, Any]:
        _founder_only(environment)
        from ..adapters import workspace_v16 as ws
        with _dans(espace):
            return {**ws.keep(str(body.get("message") or "")), "state": ws.state()}

    @app.post("/api/v16/workspace/undo")
    def workspace_undo(environment: str = "FOUNDER", espace: str = "") -> dict[str, Any]:
        _founder_only(environment)
        from ..adapters import workspace_v16 as ws
        with _dans(espace):
            ws.undo()
            return {"ok": True, "state": ws.state()}

    # --- Organes natifs (BUILD 06) : lecture seule, processus isolés, aucun effet ----------------------------------------------
    @app.get("/api/v16/organes/{organe}")
    def organe_lire(organe: str, environment: str = "FOUNDER") -> dict[str, Any]:
        """Ce qu'un organe dit de lui-même : catalogue du traducteur, état de l'index mémoire, contrat du compilateur Obsidure."""
        _founder_only(environment)
        from ..adapters import organes_v16 as org
        if organe == "translator":
            return org.catalogue()
        cap = {"memoire": "CAP-MEM-01:status", "obsidure": "CAP-OBS-03:describe"}.get(organe)
        if not cap:
            raise HTTPException(status_code=404, detail={"reason": "ORGANE_INCONNU"})
        return org.capacite(cap)

    @app.post("/api/v16/organes/{organe}")
    def organe_appeler(organe: str, body: dict[str, Any], environment: str = "FOUNDER") -> dict[str, Any]:
        """Appel réel en lecture seule. Une action reconnue par JarJar est décrite, jamais lancée."""
        _founder_only(environment)
        from ..adapters import organes_v16 as org
        if organe == "jarvis":
            return org.capacite("CAP-JRV-01", message=str(body.get("message") or "")[:2000])
        if organe in ("translator", "reverse"):
            return org.traduire(str(body.get("source_format") or ""), str(body.get("target_format") or ""), str(body.get("source") or ""), str(body.get("source_ref") or ""), organe == "reverse")
        raise HTTPException(status_code=404, detail={"reason": "ORGANE_INCONNU"})

    @app.post("/api/v16/convergence/work")
    def convergence_work(body: dict[str, Any], environment: str = "FOUNDER") -> dict[str, Any]:
        """Obsidia travaille d'abord sur un chantier (capacités reprises) ; Qwen local seulement si demandé. Lecture seule, non attesté."""
        if product_environment(environment) != "FOUNDER":
            raise HTTPException(status_code=403, detail={"reason": "CONVERGENCE_FOUNDER_ONLY"})
        from ..adapters.worksite_work_v16 import work_on
        from ..adapters.worksites_v16 import board as _board
        site = next((i for i in _board(_missions_load("FOUNDER"))["items"] if i.get("id") == str(body.get("site_id") or "")), None)
        if site is None:
            raise HTTPException(status_code=404, detail={"reason": "WORKSITE_NOT_FOUND"})
        return work_on(site, qwen=run_local_task if body.get("with_qwen") else None)

    @app.get("/api/v16/convergence/worksites")
    def convergence_worksites(environment: str = "FOUNDER") -> dict[str, Any]:
        """Mes chantiers : missions actives du Fondateur reliées aux capacités du dépôt de réunification (lecture seule)."""
        from ..adapters.worksites_v16 import board
        if product_environment(environment) != "FOUNDER":
            raise HTTPException(status_code=403, detail={"reason": "CONVERGENCE_FOUNDER_ONLY"})
        return board(_missions_load("FOUNDER"))

    @app.get("/api/v16/convergence")
    def v16_convergence(environment: str = "FOUNDER") -> dict[str, Any]:
        """Avancement de la convergence (dépôt OBSIDIA_UNIFIED). Lecture seule : aucun chemin n'est fourni par l'appelant."""
        import csv as _csv
        import os as _os
        scope = product_environment(environment)
        if scope != "FOUNDER":
            raise HTTPException(status_code=403, detail={"reason": "CONVERGENCE_FOUNDER_ONLY"})
        base = Path(_os.environ.get("OBSIDIA_UNIFIED_PATH") or (Path.home() / "OBSIDIA_UNIFIED"))
        registry_file = base / "registry" / "CAPABILITIES.csv"
        if not registry_file.is_file():
            return {"available": False, "reason": "OBSIDIA_UNIFIED_NOT_FOUND", "read_only": True, "authority": "NONE"}
        with registry_file.open(encoding="utf-8", newline="") as handle:
            rows = list(_csv.DictReader(handle))
        capabilities = []
        for row in rows:
            entry = {"id": row["capability_id"], "name": row["capability"], "domain": row["domain"], "status": row["unified_status"],
                     "owner": row["proposed_owner"], "notes": row["notes"], "sources": [x.strip() for x in row["source_ref"].split(";") if x.strip()]}
            folder = next(iter((base / "capabilities").glob(f"{row['capability_id']}_*")), None) if (base / "capabilities").is_dir() else None
            status_file = folder / "STATUS.json" if folder else None
            if status_file and status_file.is_file():
                try:
                    data = json.loads(status_file.read_text(encoding="utf-8"))
                    entry["tests"] = {"passed": int(data.get("passed", 0)), "failed": int(data.get("failed", 0)),
                                      "set_aside": [d.get("test", "").split("::")[-1] for d in data.get("deselected", [])], "when": str(data.get("when", ""))[:10]}
                except (ValueError, OSError):
                    pass
            capabilities.append(entry)
        counts: dict[str, int] = {}
        for entry in capabilities:
            counts[entry["status"]] = counts.get(entry["status"], 0) + 1
        snapshots = len(list((base / "sources").glob("*/MANIFEST.json"))) if (base / "sources").is_dir() else 0
        return {"available": True, "counts": counts, "capabilities": capabilities, "snapshots": snapshots, "read_only": True, "authority": "NONE"}

    @app.get("/api/v16/capability-matrix")
    def v16_capability_matrix() -> dict[str, Any]:
        import csv as _csv
        path = Path(__file__).resolve().parents[1] / "reference" / "CAPABILITY_MATURITY_MATRIX.csv"
        if not path.is_file():
            raise HTTPException(status_code=404, detail={"reason": "CAPABILITY_MATRIX_NOT_FOUND"})
        raw = path.read_bytes()
        with path.open(encoding="utf-8-sig", newline="") as handle:
            rows = [{k: (v or "").strip() for k, v in row.items()} for row in _csv.DictReader(handle)]
        counts: dict[str, int] = {}
        for row in rows:
            counts[row.get("status_in_P1", "")] = counts.get(row.get("status_in_P1", ""), 0) + 1
        return {"source": "obsidia-preuves/P1_GOUVERNANCE/data/CAPABILITY_MATURITY_MATRIX.csv", "sha256": hashlib.sha256(raw).hexdigest(),
                "status_date": "2026-12-17", "production_authorization": "HOLD", "counts": counts, "capabilities": rows, "read_only": True}

    @app.get("/api/v16/projects")
    def v16_projects(environment: str = "CLIENT") -> dict[str, Any]:
        scope = product_environment(environment)
        projects = registry.get_product_state("p1_client_projects") or [] if scope == "CLIENT" else registry.list_projects()
        return {"environment": scope, "projects": projects}

    @app.post("/api/v16/projects")
    def v16_client_project_create(body: dict[str, Any]) -> dict[str, Any]:
        environment = product_environment(body.get("environment"))
        if environment != "CLIENT":
            raise HTTPException(status_code=403, detail={"reason": "FOUNDER_PROJECTS_USE_FOUNDER_PROJECT_WORKSPACE"})
        name = str(body.get("name") or "").strip()
        objective = str(body.get("objective") or "").strip()
        if not name or len(name) > 160 or len(objective) > 1000:
            raise HTTPException(status_code=422, detail={"reason": "CLIENT_PROJECT_NAME_AND_VALID_OBJECTIVE_REQUIRED"})
        projects = registry.get_product_state("p1_client_projects") or []
        if not isinstance(projects, list):
            projects = []
        project = {"project_id": f"P1C-{uuid.uuid4().hex[:12].upper()}", "name": name,
                   "objective": objective, "environment": "CLIENT", "status": "CANDIDATE",
                   "authority": "NONE", "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        projects.insert(0, project)
        registry.save_product_state("p1_client_projects", projects)
        return {"ok": True, "project": project}

    @app.post("/api/v16/github/associate")
    def v16_github_associate(body: dict[str, Any]) -> dict[str, Any]:
        environment = product_environment(body.get("environment"))
        project_id = str(body.get("project_id") or "").strip()
        owner = str(body.get("owner") or "").strip()
        repo = str(body.get("repo") or "").strip()
        if not project_id or not owner or not repo:
            raise HTTPException(status_code=422, detail={"reason": "GITHUB_PROJECT_AND_REPOSITORY_REQUIRED"})
        if environment == "CLIENT":
            projects = registry.get_product_state("p1_client_projects") or []
            workspace = next((item for item in projects if isinstance(item, dict) and item.get("project_id") == project_id), None)
        else:
            workspace = registry.get_project_workspace(project_id)
        if not workspace:
            raise HTTPException(status_code=404, detail={"reason": "PROJECT_NOT_FOUND_IN_ENVIRONMENT"})
        token = github_token(environment)
        from urllib.parse import quote
        try:
            remote = github_get(token, f"/repos/{quote(owner, safe='')}/{quote(repo, safe='')}")
        except RuntimeError as exc:
            raise HTTPException(status_code=502, detail={"reason": str(exc)}) from exc
        relation = {"project_id": project_id, "repository_id": int(remote.get("id") or 0),
                    "full_name": str(remote.get("full_name") or f"{owner}/{repo}"),
                    "private": bool(remote.get("private")), "html_url": str(remote.get("html_url") or ""),
                    "default_branch": str(remote.get("default_branch") or ""),
                    "relation_state": "OBSERVED_CANDIDATE", "source": "GITHUB_REST_API",
                    "observed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        key = f"github_project_links_{environment}"
        links = registry.get_product_state(key) or []
        if not isinstance(links, list):
            links = []
        links = [item for item in links if not (item.get("project_id") == project_id and item.get("repository_id") == relation["repository_id"])]
        links.append(relation)
        registry.save_product_state(key, links)
        return {"ok": True, "relation": relation, "authority": "NONE", "read_only": True}

    @app.get("/api/v16/github/project-links")
    def v16_github_project_links(environment: str = "CLIENT") -> dict[str, Any]:
        scope = product_environment(environment)
        return {"environment": scope, "links": registry.get_product_state(f"github_project_links_{scope}") or []}

    @app.delete("/api/v16/github/connection")
    def v16_github_disconnect(environment: str = "CLIENT") -> dict[str, Any]:
        scope = product_environment(environment)
        sid, _, _ = github_token_binding(scope)
        delete_secret(sid, secret_vault_path)
        registry.save_product_state(github_connection_key(scope), {"status": "DISCONNECTED", "disconnected_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
        return {"ok": True, "status": "DISCONNECTED", "environment": scope,
                "provider_revocation_required_in_github_settings": True}

    @app.get("/api/v16/gmail/connection")
    def v16_gmail_connection(request: Request, environment: str = "CLIENT") -> dict[str, Any]:
        return gmail_public_connection(product_environment(environment), request)

    @app.get("/api/v16/gmail/capabilities")
    def v16_gmail_capabilities(environment: str = "CLIENT") -> dict[str, Any]:
        scope = product_environment(environment)
        connection = registry.get_product_state(gmail_connection_key(scope)) or {}
        ids = gmail_capability_ids(scope)
        labels = {"PROFILE": "Vérifier le profil Gmail", "LIST_MESSAGES": "Consulter les messages Gmail", "READ_MESSAGE_METADATA": "Lire les en-têtes et aperçus Gmail"}
        return {"environment": scope, "available": bool(ids), "account": connection.get("email_address") if ids else None,
                "capabilities": [{"id": capability_id, "label": labels.get(capability_id.rsplit("/", 1)[-1], capability_id), "read_only": True}
                                  for capability_id in sorted(ids)]}

    @app.post("/api/v16/gmail/config")
    def v16_gmail_save_config(request: Request, body: dict[str, Any]) -> dict[str, Any]:
        environment = product_environment(body.get("environment"))
        redirect_uri = gmail_redirect_uri(request)
        client_id = str(body.get("client_id") or "").strip()
        client_secret_value = str(body.get("client_secret") or "").strip()
        if not client_id or len(client_id) > 256 or not client_id.endswith(".apps.googleusercontent.com"):
            raise HTTPException(status_code=422, detail={"reason": "GOOGLE_WEB_OAUTH_CLIENT_ID_REQUIRED"})
        old = gmail_config(environment)
        connection = registry.get_product_state(gmail_connection_key(environment)) or {}
        if old.get("client_id") and old["client_id"] != client_id and connection.get("status") == "AUTHENTICATED_READ_ONLY":
            raise HTTPException(status_code=409, detail={"reason": "REVOKE_EXISTING_GMAIL_CONNECTION_BEFORE_CHANGING_OAUTH_CLIENT"})
        secret_configured = bool(old.get("client_secret_configured"))
        if client_secret_value:
            if len(client_secret_value) < 12 or len(client_secret_value) > 512:
                raise HTTPException(status_code=422, detail={"reason": "GOOGLE_WEB_OAUTH_CLIENT_SECRET_INVALID_LENGTH"})
            try:
                put_secret(f"gmail-oauth-client-{environment}", f"google-oauth:{client_id}", "google_oauth_client_secret", client_secret_value, secret_vault_path)
            except RuntimeError as exc:
                known = {"OS_SECRET_STORE_UNAVAILABLE", "OS_SECRET_STORE_OPERATION_FAILED", "SECRET_VAULT_UNREADABLE", "LEGACY_PLAINTEXT_VAULT_MIGRATION_REQUIRED"}
                reason = str(exc) if str(exc) in known else "SECRET_STORE_WRITE_FAILED"
                raise HTTPException(status_code=503, detail={"reason": reason}) from exc
            except OSError as exc:
                raise HTTPException(status_code=503, detail={"reason": "SECRET_VAULT_WRITE_FAILED"}) from exc
            secret_configured = True
        elif old.get("client_id") != client_id:
            secret_configured = False
        if not secret_configured:
            raise HTTPException(status_code=422, detail={"reason": "GOOGLE_WEB_OAUTH_CLIENT_SECRET_REQUIRED"})
        try:
            registry.save_product_state(gmail_config_key(environment), {
                "client_id": client_id,
                "client_secret_configured": True,
                "configured_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            })
        except Exception as exc:
            raise HTTPException(status_code=503, detail={"reason": "GOOGLE_OAUTH_CONFIGURATION_REGISTRY_WRITE_FAILED"}) from exc
        return {"ok": True, **gmail_public_connection(environment, request)}

    GMAIL_OAUTH_SAFE_REASONS = {"invalid_client", "invalid_grant", "unauthorized_client", "insufficient_scope", "GOOGLE_TOKEN_EXCHANGE_FAILED",
                                "GMAIL_READ_FAILED", "GMAIL_READONLY_SCOPE_NOT_GRANTED", "GOOGLE_REFRESH_TOKEN_NOT_ISSUED_REAUTHORIZE_WITH_CONSENT",
                                "GOOGLE_ACCESS_TOKEN_MISSING", "GMAIL_PROFILE_EMAIL_MISSING"}

    @app.post("/api/v16/gmail/authorize")
    def v16_gmail_authorize(request: Request, body: dict[str, Any]) -> dict[str, Any]:
        environment = product_environment(body.get("environment"))
        config = gmail_config(environment)
        client_id = str(config.get("client_id") or "")
        if not client_id or not config.get("client_secret_configured"):
            raise HTTPException(status_code=409, detail={"reason": "GOOGLE_OAUTH_CONFIGURATION_REQUIRED"})
        redirect_uri = gmail_redirect_uri(request)
        state = new_state()
        verifier, challenge = new_pkce_pair()
        state_hash = hashlib.sha256(state.encode("ascii")).hexdigest()
        pending_key = f"gmail_oauth_pending_{state_hash}"
        pending_id = f"gmail-oauth-pending-{state_hash}"
        pending_binding = f"google-oauth-pending:{environment}:{client_id}:{redirect_uri}"
        try:
            put_secret(pending_id, pending_binding, "google_oauth_pending", json.dumps({"code_verifier": verifier}), secret_vault_path)
        except Exception as exc:
            raise HTTPException(status_code=503, detail={"reason": "WINDOWS_DPAPI_SECRET_STORE_UNAVAILABLE"}) from exc
        registry.save_product_state(pending_key, {
            "environment": environment,
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "created_at": time.time(),
            "state_hash": state_hash,
            "pending_id": pending_id,
            "pending_binding": pending_binding,
        })
        return {
            "ok": True,
            "authorization_url": build_gmail_authorization_url(client_id, redirect_uri, state, challenge),
            "redirect_uri": redirect_uri,
            "expires_in_seconds": 600,
            "requested_scopes": list(REQUESTED_SCOPES),
        }

    @app.post("/api/v16/gmail/oauth/callback")
    async def v16_gmail_oauth_callback(request: Request) -> Response:
        # Google form_post keeps the authorization code out of the callback URL and access logs.
        callback_uri = gmail_redirect_uri(request)
        body_bytes = await request.body()
        if len(body_bytes) > 8192 or request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/x-www-form-urlencoded":
            raise HTTPException(status_code=415, detail={"reason": "GOOGLE_OAUTH_FORM_POST_REQUIRED"})
        form = parse_qs(body_bytes.decode("utf-8", errors="strict"), keep_blank_values=False, max_num_fields=16)
        state_values = form.get("state", [])
        if len(state_values) != 1 or len(state_values[0]) > 256:
            raise HTTPException(status_code=400, detail={"reason": "GOOGLE_OAUTH_STATE_INVALID"})
        state = state_values[0]
        state_hash = hashlib.sha256(state.encode("utf-8")).hexdigest()
        pending_key = f"gmail_oauth_pending_{state_hash}"
        pending = registry.get_product_state(pending_key)
        if not pending or not hmac.compare_digest(str(pending.get("state_hash", "")), state_hash):
            raise HTTPException(status_code=400, detail={"reason": "GOOGLE_OAUTH_STATE_EXPIRED_OR_INVALID"})
        if time.time() - float(pending.get("created_at", 0)) > 600:
            registry.save_product_state(pending_key, {"expired": True})
            delete_secret(str(pending["pending_id"]), secret_vault_path)
            raise HTTPException(status_code=400, detail={"reason": "GOOGLE_OAUTH_STATE_EXPIRED"})
        issuer = (form.get("iss") or [""])[0]
        if issuer and issuer != "https://accounts.google.com":
            raise HTTPException(status_code=400, detail={"reason": "GOOGLE_OAUTH_ISSUER_INVALID"})
        env = product_environment(pending.get("environment"))
        cfg = gmail_config(env)
        if str(pending.get("redirect_uri", "")) != callback_uri:
            raise HTTPException(status_code=400, detail={"reason": "GOOGLE_OAUTH_REDIRECT_URI_MISMATCH"})
        if cfg.get("client_id") != pending.get("client_id"):
            raise HTTPException(status_code=400, detail={"reason": "GOOGLE_OAUTH_CLIENT_CHANGED"})
        pending_id, pending_binding = str(pending["pending_id"]), str(pending["pending_binding"])
        try:
            pending_value = json.loads(get_secret(pending_id, pending_binding, "google_oauth_pending", secret_vault_path))
        except Exception as exc:
            raise HTTPException(status_code=503, detail={"reason": "GOOGLE_OAUTH_CALLBACK_STATE_UNAVAILABLE"}) from exc
        # Consume the one-time state and encrypted PKCE verifier before exchange to prevent replay.
        registry.save_product_state(pending_key, {"consumed": True, "environment": env})
        delete_secret(pending_id, secret_vault_path)
        if form.get("error"):
            return RedirectResponse(f"/product/connections?tab=apps&provider=APP-GMAIL&gmail_oauth=denied&environment={env}", status_code=303, headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})
        code_values = form.get("code", [])
        if len(code_values) != 1 or len(code_values[0]) > 4096:
            raise HTTPException(status_code=400, detail={"reason": "GOOGLE_OAUTH_CODE_INVALID"})
        client_secret_value = gmail_client_secret(env, str(cfg["client_id"]))
        access_token = ""
        try:
            token_payload = exchange_gmail_code(
                code=code_values[0], client_id=str(cfg["client_id"]), client_secret=client_secret_value,
                redirect_uri=str(pending["redirect_uri"]), verifier=str(pending_value["code_verifier"]),
            )
            access_token = str(token_payload.get("access_token") or "")
            if not access_token:
                raise RuntimeError("GOOGLE_ACCESS_TOKEN_MISSING")
            scopes = str(token_payload.get("scope") or "").split()
            if GMAIL_READONLY_SCOPE not in scopes:
                raise RuntimeError("GMAIL_READONLY_SCOPE_NOT_GRANTED")
            refresh_token = str(token_payload.get("refresh_token") or "")
            if not refresh_token:
                old_state = registry.get_product_state(gmail_connection_key(env)) or {}
                old_sid, old_binding, old_mode = gmail_tokens_binding(env, str(cfg["client_id"]))
                try:
                    old_tokens = json.loads(get_secret(old_sid, old_binding, old_mode, secret_vault_path)) if old_state.get("status") == "AUTHENTICATED_READ_ONLY" else {}
                except Exception:
                    old_tokens = {}
                refresh_token = str(old_tokens.get("refresh_token") or "")
            if not refresh_token:
                raise RuntimeError("GOOGLE_REFRESH_TOKEN_NOT_ISSUED_REAUTHORIZE_WITH_CONSENT")
            profile = gmail_get(access_token, "users/me/profile")
            email = str(profile.get("emailAddress") or "")
            if "@" not in email:
                raise RuntimeError("GMAIL_PROFILE_EMAIL_MISSING")
        except RuntimeError as exc:
            if access_token:
                try:
                    revoke_google_token(access_token)
                except Exception:
                    pass
            reason = str(exc).split(":", 1)[-1]
            outcome = "denied" if reason == "access_denied" else "failed"
            safe_reason = reason if reason in GMAIL_OAUTH_SAFE_REASONS else "unknown"
            print(f"[GMAIL_OAUTH] callback failed: {safe_reason}", flush=True)
            return RedirectResponse(f"/product/connections?tab=apps&provider=APP-GMAIL&gmail_oauth={outcome}&reason={safe_reason}&environment={env}", status_code=303, headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})
        except Exception:
            print("[GMAIL_OAUTH] callback failed: unexpected", flush=True)
            if access_token:
                try:
                    revoke_google_token(access_token)
                except Exception:
                    pass
            return RedirectResponse(f"/product/connections?tab=apps&provider=APP-GMAIL&gmail_oauth=failed&reason=unexpected&environment={env}", status_code=303, headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})
        tokens = {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "expires_at": time.time() + int(token_payload.get("expires_in", 3600)),
            "scopes": scopes,
        }
        sid, binding, mode = gmail_tokens_binding(env, str(cfg["client_id"]))
        try:
            put_secret(sid, binding, mode, json.dumps(tokens, separators=(",", ":")), secret_vault_path)
        except Exception:
            try:
                revoke_google_token(refresh_token or access_token)
            except Exception:
                pass
            return RedirectResponse(f"/product/connections?tab=apps&provider=APP-GMAIL&gmail_oauth=storage_failed&environment={env}", status_code=303, headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        registry.save_product_state(gmail_connection_key(env), {
            "status": "AUTHENTICATED_READ_ONLY",
            "email_address": email,
            "messages_total": int(profile.get("messagesTotal", 0)),
            "threads_total": int(profile.get("threadsTotal", 0)),
            "scopes": scopes,
            "connected_at": now,
            "last_verified_at": now,
        })
        return RedirectResponse(f"/product/connections?tab=apps&provider=APP-GMAIL&gmail_oauth=connected&environment={env}", status_code=303, headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})

    @app.post("/api/v16/gmail/verify")
    def v16_gmail_verify(body: dict[str, Any]) -> dict[str, Any]:
        environment = product_environment(body.get("environment"))
        tokens, connection = gmail_tokens(environment)
        try:
            profile = gmail_get(tokens["access_token"], "users/me/profile")
        except RuntimeError as exc:
            raise HTTPException(status_code=502, detail={"reason": str(exc)}) from exc
        email = str(profile.get("emailAddress") or "")
        if email.casefold() != str(connection.get("email_address", "")).casefold():
            connection["status"] = "ACCOUNT_CHANGED_REVIEW_REQUIRED"
            registry.save_product_state(gmail_connection_key(environment), connection)
            raise HTTPException(status_code=409, detail={"reason": "GMAIL_ACCOUNT_IDENTITY_CHANGED"})
        connection.update({
            "last_verified_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "messages_total": int(profile.get("messagesTotal", 0)),
            "threads_total": int(profile.get("threadsTotal", 0)),
        })
        registry.save_product_state(gmail_connection_key(environment), connection)
        return {"ok": True, "connection": connection, "observed_from_google": True, "read_only": True}

    @app.get("/api/v16/gmail/messages")
    def v16_gmail_messages(environment: str = "CLIENT", q: str = "", page_token: str = "", max_results: int = 10) -> dict[str, Any]:
        scope = product_environment(environment)
        if len(q) > 200 or len(page_token) > 4096 or max_results < 1 or max_results > 20:
            raise HTTPException(status_code=422, detail={"reason": "GMAIL_READ_QUERY_LIMIT_INVALID"})
        tokens, _ = gmail_tokens(scope)
        params: dict[str, Any] = {"maxResults": max_results}
        if q:
            params["q"] = q
        if page_token:
            params["pageToken"] = page_token
        try:
            listed = gmail_get(tokens["access_token"], "users/me/messages", params)
            messages = []
            for item in (listed.get("messages") or [])[:max_results]:
                message_id = str(item.get("id") or "")
                if not message_id or len(message_id) > 256:
                    continue
                details = gmail_get(tokens["access_token"], f"users/me/messages/{message_id}", {
                    "format": "metadata", "metadataHeaders": ["From", "Subject", "Date"],
                })
                headers = {str(h.get("name", "")).lower(): str(h.get("value", "")) for h in (details.get("payload") or {}).get("headers", [])}
                messages.append({
                    "id": message_id,
                    "thread_id": str(details.get("threadId") or item.get("threadId") or ""),
                    "from": headers.get("from", ""),
                    "subject": headers.get("subject", "(sans objet)"),
                    "date": headers.get("date", ""),
                    "snippet": str(details.get("snippet") or ""),
                })
        except RuntimeError as exc:
            raise HTTPException(status_code=502, detail={"reason": str(exc)}) from exc
        return {
            "ok": True,
            "environment": scope,
            "messages": messages,
            "next_page_token": listed.get("nextPageToken"),
            "result_size_estimate": int(listed.get("resultSizeEstimate", len(messages))),
            "read_only": True,
            "real_gmail_api": True,
        }

    @app.get("/api/v16/gmail/messages/{message_id}/text")
    def v16_gmail_message_text(message_id: str, environment: str = "FOUNDER") -> dict[str, Any]:
        """Corps d'un mail que le Fondateur s'est envoyé à lui-même. Lecture seule ; rien n'est stocké."""
        scope = product_environment(environment)
        if scope != "FOUNDER":
            raise HTTPException(status_code=403, detail={"reason": "GMAIL_BODY_FOUNDER_ONLY"})
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", message_id):
            raise HTTPException(status_code=422, detail={"reason": "GMAIL_MESSAGE_ID_INVALID"})
        tokens, _ = gmail_tokens(scope)
        try:
            profile = gmail_get(tokens["access_token"], "users/me/profile")
            details = gmail_get(tokens["access_token"], f"users/me/messages/{message_id}", {"format": "full"})
        except RuntimeError as exc:
            raise HTTPException(status_code=502, detail={"reason": str(exc)}) from exc
        payload = details.get("payload") or {}
        headers = {str(h.get("name", "")).lower(): str(h.get("value", "")) for h in payload.get("headers", [])}
        if not is_self_sent(headers, str(profile.get("emailAddress") or "")):
            raise HTTPException(status_code=403, detail={"reason": "GMAIL_BODY_ONLY_FOR_MAIL_SENT_TO_SELF"})
        text = extract_text_body(payload)
        return {"ok": True, "environment": scope, "id": message_id, "date": headers.get("date", ""),
                "subject": headers.get("subject", ""), "text": text[:MAX_BODY_CHARS], "chars": len(text),
                "truncated": len(text) > MAX_BODY_CHARS, "stored": False, "read_only": True}

    @app.delete("/api/v16/gmail/connection")
    def v16_gmail_revoke(request: Request, environment: str = "CLIENT") -> dict[str, Any]:
        scope = product_environment(environment)
        config = gmail_config(scope)
        connection = registry.get_product_state(gmail_connection_key(scope)) or {}
        client_id = str(config.get("client_id") or "")
        sid, binding, mode = gmail_tokens_binding(scope, client_id) if client_id else ("", "", "")
        try:
            raw = get_secret(sid, binding, mode, secret_vault_path) if sid else ""
            tokens = json.loads(raw) if raw else {}
            token = str(tokens.get("refresh_token") or tokens.get("access_token") or "")
            if token:
                revoke_google_token(token)
        except Exception as exc:
            raise HTTPException(status_code=502, detail={"reason": "GOOGLE_REVOCATION_FAILED_CONNECTION_RETAINED"}) from exc
        if sid:
            delete_secret(sid, secret_vault_path)
        registry.save_product_state(gmail_connection_key(scope), {"status": "DISCONNECTED", "revoked_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
        return {"ok": True, "status": "DISCONNECTED", "revocation_attempted": bool(token), "environment": scope}

    @app.post("/api/v13/connectors/test-lab")
    def v13_connectors_test_lab(body: dict[str, Any]) -> dict[str, Any]:
        app_id = str(body.get("app_id", ""))
        if app_id == "APP-OLLAMA":
            result = probe_ollama_live()
            return {**result, "app_id": app_id, "provider_connector_built": True,
                    "readiness_state": "LOCAL_SERVICE_REACHABLE_READ_ONLY" if result.get("ok") else "LOCAL_SERVICE_NOT_REACHABLE",
                    "real_connection_observed": bool(result.get("ok")), "read_only": True}
        if app_id == "APP-GITHUB":
            environment = product_environment(body.get("environment", "CLIENT"))
            state = registry.get_product_state(github_connection_key(environment)) or {}
            if state.get("status") != "AUTHENTICATED_READ_ONLY":
                return {"ok": False, "app_id": app_id, "provider_connector_built": True,
                        "real_connection_observed": False, "readiness_state": "TOKEN_CONFIGURATION_REQUIRED",
                        "error": "GITHUB_ACCOUNT_NOT_AUTHENTICATED", "environment": environment}
            token = github_token(environment)
            try:
                account = github_get(token, "/user")
                repositories, has_more = github_list_repositories(token, 1)
            except RuntimeError as exc:
                raise HTTPException(status_code=502, detail={"reason": str(exc)}) from exc
            login = str(account.get("login") or "")
            if login.casefold() != str(state.get("login", "")).casefold():
                raise HTTPException(status_code=409, detail={"reason": "GITHUB_ACCOUNT_IDENTITY_CHANGED"})
            return {"ok": True, "app_id": app_id, "provider_connector_built": True,
                    "real_connection_observed": True, "readiness_state": "AUTHENTICATED_READ_ONLY",
                    "environment": environment, "account": login,
                    "repositories_observed": len(repositories), "has_more": has_more,
                    "observed_from_github": True, "read_only": True}
        if app_id == "APP-GMAIL":
            environment = product_environment(body.get("environment", "CLIENT"))
            connection = registry.get_product_state(gmail_connection_key(environment)) or {}
            if connection.get("status") != "AUTHENTICATED_READ_ONLY":
                return {"ok": False, "app_id": app_id, "provider_connector_built": True,
                        "real_connection_observed": False, "readiness_state": "USER_CONSENT_REQUIRED" if gmail_config(environment).get("client_secret_configured") else "OAUTH_CONFIGURATION_REQUIRED",
                        "error": "GMAIL_ACCOUNT_NOT_AUTHENTICATED", "environment": environment}
            tokens, _ = gmail_tokens(environment)
            try:
                profile = gmail_get(tokens["access_token"], "users/me/profile")
            except RuntimeError as exc:
                raise HTTPException(status_code=502, detail={"reason": str(exc)}) from exc
            email = str(profile.get("emailAddress") or "")
            if email.casefold() != str(connection.get("email_address", "")).casefold():
                raise HTTPException(status_code=409, detail={"reason": "GMAIL_ACCOUNT_IDENTITY_CHANGED"})
            return {"ok": True, "app_id": app_id, "provider_connector_built": True,
                    "real_connection_observed": True, "readiness_state": "AUTHENTICATED_READ_ONLY",
                    "environment": environment, "account": email, "read_only": True,
                    "observed_from_google": True}
        spec = get_official_provider_spec(app_id)
        app_info = get_app_by_id(app_id)
        return {
            "ok": False,
            "app_id": app_id,
            "app_name": app_info["name"] if app_info else app_id,
            "real_connection_observed": False,
            "auth_required": True,
            "provider_connector_built": bool(spec.get("connector_built", False)),
            "generic_http_client_available": bool(spec.get("generic_http_client_available", True)),
            "readiness_state": spec.get("readiness_state", "CONFIGURATION_EXTERNE_REQUISE"),
            "auth_type": spec.get("auth_type"),
            "official_scopes": spec.get("official_scopes", []),
            "scope_status": spec.get("scope_status", "NOT_DOCUMENTED"),
            "official_docs_url": spec.get("official_docs_url", ""),
            "external_prerequisites": spec.get("external_prerequisites", []),
            "error": "PROVIDER_SPECIFIC_CONNECTOR_NOT_IMPLEMENTED",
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
        organization_id, state = active_nova()
        service = body.get("service")
        if service is not None and not any(str(item.get("id")) == str(service) or str(item.get("name", "")).casefold() == str(service).casefold() for item in state.get("services", []) if isinstance(item, dict)):
            raise HTTPException(status_code=422, detail={"reason": "COLLABORATOR_SERVICE_NOT_IN_ACTIVE_ORGANIZATION"})
        res = update_nova_collaborator(col_id, body, state)
        if not res.get("ok"):
            raise HTTPException(status_code=404, detail=res)
        registry.save_product_state(f"nova_organization_{organization_id}", state)
        return res

    @app.get("/api/v16/composition")
    def v16_composition(environment: str = "CLIENT") -> dict[str, Any]:
        scope = product_environment(environment)
        with environment_scope(scope):
            organization_id, state = active_nova()
        api_services = registry.list_api_connections(scope)
        mcp_servers = registry.list_mcp_connections(scope)
        resources = [item for item in registry.list_founder_ecosystem_items() if item.get("environment") == scope]
        objects = company_inventory(state, api_services, mcp_servers, resources, sorted(gmail_capability_ids(scope) | github_capability_ids(scope)))
        saved = state.get("company_model_relations") or []
        relations = [item for item in saved if item.get("environment") == scope]
        model = company_snapshot(organization_id, objects, relations)
        return {
            "environment": scope,
            "organization_id": organization_id,
            "available": True,
            "objects": objects,
            "relations": relations,
            "relation_rules": {key: {"from": sorted(source), "to": sorted(target)} for key, (source, target) in RELATION_RULES.items()},
            "company_model": model,
            "authority": "KX108_ONLY",
            "relations_are_candidate_claims": True,
        }

    @app.get("/api/v16/organization/completeness")
    def v16_organization_completeness(environment: str = "CLIENT") -> dict[str, Any]:
        scope = product_environment(environment)
        with environment_scope(scope):
            organization_id, state = active_nova()
        api_services = registry.list_api_connections(scope)
        mcp_servers = registry.list_mcp_connections(scope)
        resources = [item for item in registry.list_founder_ecosystem_items() if item.get("environment") == scope]
        objects = company_inventory(state, api_services, mcp_servers, resources, sorted(gmail_capability_ids(scope) | github_capability_ids(scope)))
        saved = [item for item in (state.get("company_model_relations") or []) if item.get("environment") == scope]
        model = company_snapshot(organization_id, objects, saved)
        result = organization_completeness(model)
        return {"environment": scope, "organization_id": organization_id, "organization_name": (state.get("company") or {}).get("name", ""),
                "connected": result["connected"], "profile": result["profile"], "error": result.get("error"), "object_count": len(objects), "relation_count": len(saved),
                "authority": "KX108_ONLY", "read_only": True, "grants_authority": False}

    @app.get("/api/v16/organization/assignments")
    def v16_organization_assignments(environment: str = "CLIENT") -> dict[str, Any]:
        scope = product_environment(environment)
        with environment_scope(scope):
            organization_id, state = active_nova()
        api_services = registry.list_api_connections(scope)
        mcp_servers = registry.list_mcp_connections(scope)
        resources = [item for item in registry.list_founder_ecosystem_items() if item.get("environment") == scope]
        objects = company_inventory(state, api_services, mcp_servers, resources, sorted(gmail_capability_ids(scope) | github_capability_ids(scope)))
        saved = [item for item in (state.get("company_model_relations") or []) if item.get("environment") == scope]
        model = company_snapshot(organization_id, objects, saved)
        result = organization_assignments(model, organization_id, state, time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime()))
        profile = result.get("profile") or {}
        return {"environment": scope, "organization_id": organization_id, "connected": result["connected"], "error": result.get("error"), "people": result.get("people", []),
                "diagnostic_counts": profile.get("diagnostic_counts", {}), "status": profile.get("status"),
                "authority": "KX108_ONLY", "read_only": True, "grants_authority": False,
                "mandate_activated": bool(profile.get("mandate_activated", False)), "identity_authenticated": bool(profile.get("identity_authenticated", False))}

    # ---- BUILD03/04/05 : déclarations guidées et parcours administratif en lecture seule ----
    JOURNEY_OPERATIONS = {"overview", "structure", "missions", "delegations", "impacts", "project-change", "review"}

    def build_scope(environment: Any) -> tuple[str, str, dict[str, Any], dict[str, Any]]:
        scope = product_environment(environment)
        with environment_scope(scope):
            organization_id, state = active_nova()
        records = state.setdefault("build_records", build_journey.empty_records())
        for key, default in build_journey.empty_records().items():
            records.setdefault(key, default)
        return scope, organization_id, state, records

    def save_build_state(organization_id: str, state: dict[str, Any]) -> None:
        registry.save_product_state(f"nova_organization_{organization_id}", state)

    def iso_date(value: Any, field: str) -> str:
        text = str(value or "").strip()
        try:
            parsed = datetime.fromisoformat(text if "T" in text else text + "T00:00:00+00:00")
        except ValueError as exc:
            raise HTTPException(status_code=422, detail={"reason": f"{field.upper()}_DATE_INVALID"}) from exc
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S+00:00")

    def person_by_id(state: dict[str, Any], person_id: Any) -> dict[str, Any]:
        person = next((p for p in state.get("collaborators") or [] if isinstance(p, dict) and str(p.get("id")) == str(person_id)), None)
        if person is None:
            raise HTTPException(status_code=422, detail={"reason": "PERSON_NOT_IN_ACTIVE_ORGANIZATION"})
        return person

    @app.get("/api/v16/build/records")
    def v16_build_records(environment: str = "CLIENT") -> dict[str, Any]:
        scope, organization_id, state, records = build_scope(environment)
        units_by_name = {str(s.get("name", "")).casefold(): str(s["id"]) for s in state.get("services") or [] if isinstance(s, dict) and s.get("id")}
        people = [{"id": str(p["id"]), "name": p.get("name", ""), "role": p.get("role", ""), "service": p.get("service", ""), "unit_ref": units_by_name.get(str(p.get("service", "")).casefold()),
                   "assignment_start": records["assignment_starts"].get(str(p["id"]))} for p in state.get("collaborators") or [] if isinstance(p, dict) and p.get("id")]
        units = [{"id": str(s["id"]), "name": s.get("name", "")} for s in state.get("services") or [] if isinstance(s, dict) and s.get("id")]
        return {"environment": scope, "organization_id": organization_id, "missions": records["missions"], "delegations": records["delegations"], "transitions": records["transitions"],
                "people": people, "units": units, "transition_kinds": build_journey.TRANSITION_KINDS, "authority": "KX108_ONLY", "grants_authority": False}

    @app.post("/api/v16/build/missions")
    def v16_build_mission(body: dict[str, Any]) -> dict[str, Any]:
        scope, organization_id, state, records = build_scope(body.get("environment"))
        title = str(body.get("title") or "").strip()
        if not title or len(title) > 160:
            raise HTTPException(status_code=422, detail={"reason": "MISSION_TITLE_REQUIRED_OR_TOO_LONG"})
        requester, lead = person_by_id(state, body.get("requester_id")), person_by_id(state, body.get("lead_id"))
        unit_ref = str(body.get("unit_ref") or "") or None
        if unit_ref and unit_ref not in {str(s.get("id")) for s in state.get("services") or [] if isinstance(s, dict)}:
            raise HTTPException(status_code=422, detail={"reason": "UNIT_NOT_IN_ACTIVE_ORGANIZATION"})
        record = {"mission_ref": f"MIS-{uuid.uuid4().hex[:8].upper()}", "title": title, "requester_id": str(requester["id"]), "lead_id": str(lead["id"]), "unit_ref": unit_ref,
                  "declared_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        records["missions"].append(record)
        save_build_state(organization_id, state)
        return {"ok": True, "mission": record, "grants_authority": False}

    @app.post("/api/v16/build/delegations")
    def v16_build_delegation(body: dict[str, Any]) -> dict[str, Any]:
        scope, organization_id, state, records = build_scope(body.get("environment"))
        mission_ref = str(body.get("mission_ref") or "")
        if mission_ref not in {m["mission_ref"] for m in records["missions"]}:
            raise HTTPException(status_code=422, detail={"reason": "MISSION_NOT_DECLARED"})
        assignor, delegatee = person_by_id(state, body.get("assignor_id")), person_by_id(state, body.get("delegatee_id"))
        if assignor["id"] == delegatee["id"]:
            raise HTTPException(status_code=422, detail={"reason": "DELEGATION_REQUIRES_TWO_DIFFERENT_PEOPLE"})
        scope_lines = [str(s).strip() for s in (body.get("scope") or []) if str(s).strip()][:20]
        if not scope_lines:
            raise HTTPException(status_code=422, detail={"reason": "DELEGATION_SCOPE_REQUIRED"})
        record = {"delegation_ref": f"DEL-{uuid.uuid4().hex[:8].upper()}", "mission_ref": mission_ref, "assignor_id": str(assignor["id"]), "delegatee_id": str(delegatee["id"]), "scope": scope_lines,
                  "expires_utc": iso_date(body["expires_utc"], "expires") if body.get("expires_utc") else None}
        records["delegations"].append(record)
        save_build_state(organization_id, state)
        return {"ok": True, "delegation": record, "grants_authority": False, "delegation_activated": False}

    @app.post("/api/v16/build/transitions")
    def v16_build_transition(body: dict[str, Any]) -> dict[str, Any]:
        scope, organization_id, state, records = build_scope(body.get("environment"))
        kind = str(body.get("transition_kind") or "")
        if kind not in build_journey.TRANSITION_KINDS:
            raise HTTPException(status_code=422, detail={"reason": "TRANSITION_KIND_NOT_SUPPORTED"})
        person = person_by_id(state, body.get("person_id"))
        target = str(body.get("target_unit_ref") or "") or None
        if kind == "TRANSFER_ASSIGNMENT" and target not in {str(s.get("id")) for s in state.get("services") or [] if isinstance(s, dict)}:
            raise HTTPException(status_code=422, detail={"reason": "TRANSFER_REQUIRES_A_TARGET_SERVICE"})
        if not body.get("effective_at"):
            raise HTTPException(status_code=422, detail={"reason": "TRANSITION_EFFECTIVE_DATE_REQUIRED"})
        if body.get("assignment_start"):
            records["assignment_starts"][str(person["id"])] = iso_date(body["assignment_start"], "assignment_start")
        if str(person["id"]) not in records["assignment_starts"]:
            raise HTTPException(status_code=422, detail={"reason": "ASSIGNMENT_START_DATE_REQUIRED"})
        record = {"transition_ref": f"TR-{uuid.uuid4().hex[:8].upper()}", "transition_kind": kind, "person_id": str(person["id"]), "target_unit_ref": target if kind == "TRANSFER_ASSIGNMENT" else None,
                  "effective_at_utc": iso_date(body["effective_at"], "effective")}
        records["transitions"].append(record)
        save_build_state(organization_id, state)
        return {"ok": True, "transition": record, "applied": False, "grants_authority": False}

    @app.delete("/api/v16/build/records/{kind}/{ref}")
    def v16_build_delete(kind: str, ref: str, environment: str = "CLIENT") -> dict[str, Any]:
        scope, organization_id, state, records = build_scope(environment)
        keys = {"missions": "mission_ref", "delegations": "delegation_ref", "transitions": "transition_ref"}
        if kind not in keys:
            raise HTTPException(status_code=404, detail={"reason": "RECORD_KIND_UNKNOWN"})
        before = len(records[kind])
        records[kind] = [r for r in records[kind] if r.get(keys[kind]) != ref]
        if kind == "missions":
            records["delegations"] = [d for d in records["delegations"] if d.get("mission_ref") != ref]
        if len(records[kind]) == before:
            raise HTTPException(status_code=404, detail={"reason": "RECORD_NOT_FOUND"})
        save_build_state(organization_id, state)
        return {"ok": True, "deleted": ref}

    @app.post("/api/v16/build/journey")
    def v16_build_journey(body: dict[str, Any]) -> dict[str, Any]:
        scope, organization_id, state, records = build_scope(body.get("environment"))
        operation = str(body.get("operation") or "overview")
        if operation not in JOURNEY_OPERATIONS:
            raise HTTPException(status_code=422, detail={"reason": "JOURNEY_OPERATION_NOT_EXPOSED"})
        api_services = registry.list_api_connections(scope)
        mcp_servers = registry.list_mcp_connections(scope)
        resources = [item for item in registry.list_founder_ecosystem_items() if item.get("environment") == scope]
        objects = company_inventory(state, api_services, mcp_servers, resources, sorted(gmail_capability_ids(scope) | github_capability_ids(scope)))
        saved = [item for item in (state.get("company_model_relations") or []) if item.get("environment") == scope]
        model = company_snapshot(organization_id, objects, saved)
        refs = [str(x) for x in (body.get("transition_refs") or [])]
        selected = [t for t in records["transitions"] if t["transition_ref"] in refs]
        now = datetime.now(timezone.utc)
        at = max([now] + [datetime.fromisoformat(t["effective_at_utc"]) for t in selected])
        try:
            bundle = build_journey.build_bundle(model, organization_id, state, records)
        except (ValueError, TypeError, KeyError) as exc:
            raise HTTPException(status_code=422, detail={"reason": "ADMIN_DATA_INVALID", "message": str(exc)[:200]}) from exc
        params: dict[str, Any] = {}
        if operation in {"project-change", "impacts"} and refs:
            params["transition_refs"] = refs
            if operation == "impacts":
                params["changed_actor_refs"] = sorted({t["person_id"] for t in selected})
        outcome = build_journey.run(bundle, organization_id, operation, at.strftime("%Y-%m-%dT%H:%M:%S+00:00"), mission=body.get("mission_ref") or None, actor=body.get("actor_ref") or None,
                                    unit=body.get("unit_ref") or None, parameters=params)
        if not outcome["ok"]:
            raise HTTPException(status_code=422, detail={"reason": outcome["code"], "message": outcome["detail"]})
        labels = {str(p["id"]): p.get("name", "") for p in state.get("collaborators") or [] if isinstance(p, dict) and p.get("id")}
        labels.update({str(s["id"]): s.get("name", "") for s in state.get("services") or [] if isinstance(s, dict) and s.get("id")})
        labels.update({m["mission_ref"]: m["title"] for m in records["missions"]})
        return {"environment": scope, "operation": operation, "reference_time_utc": at.strftime("%Y-%m-%dT%H:%M:%S+00:00"), "result": outcome["result"], "labels": labels,
                "read_only": True, "grants_authority": False, "mandate_activated": False, "decision_authority": "KX108_ONLY"}

    @app.post("/api/v16/build06/lab-demo")
    def v16_build06_lab_demo(body: dict[str, Any] | None = None) -> dict[str, Any]:
        scope, organization_id, state, records = build_scope((body or {}).get("environment"))
        objects = company_inventory(state, registry.list_api_connections(scope), registry.list_mcp_connections(scope),
                                    [i for i in registry.list_founder_ecosystem_items() if i.get("environment") == scope], sorted(gmail_capability_ids(scope) | github_capability_ids(scope)))
        model = company_snapshot(organization_id, objects, [i for i in (state.get("company_model_relations") or []) if i.get("environment") == scope])
        try:
            bundle = build_journey.build_bundle(model, organization_id, state, records)
        except (ValueError, TypeError, KeyError) as exc:
            raise HTTPException(status_code=422, detail={"reason": "ADMIN_DATA_INVALID", "message": str(exc)[:200]}) from exc
        res = build_misc.lab_demonstration(bundle, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
        report = res.get("report") or {}
        return {"environment": scope, "connected": res["connected"], "error": res.get("error"), "scenario_count": report.get("scenario_count"),
                "scenarios": [{k: s.get(k) for k in ("scenario", "observed_status", "identity")} for s in report.get("scenarios", [])],
                "identity_statuses_observed": report.get("identity_statuses_observed", []),
                "guarantees": {k: report.get(k) for k in ("organization_recognized", "externally_verified_identity", "authority_granted", "permission_granted", "delegation_activated",
                                                           "mandate_activated", "registry_mutated", "execution_authorized", "synthetic_keys_persisted", "credential_or_session_token_exported")},
                "synthetic": True, "decision_authority": "KX108_ONLY"}

    @app.get("/api/v16/build09/preconditions")
    def v16_build09_preconditions() -> dict[str, Any]:
        res = build_misc.engineering_preconditions()
        return {"connected": res["connected"], "error": res.get("error"), "status": res["status"], "operation_types": res["operation_types"], "labels": build_misc.OPERATION_LABELS, "authority": "KX108_ONLY"}

    @app.post("/api/v16/build09/contract")
    def v16_build09_contract(body: dict[str, Any]) -> dict[str, Any]:
        def lines(value: Any) -> list[str]:
            return [str(x).strip() for x in (value or []) if str(x).strip()][:50] if isinstance(value, list) else []
        objective = str(body.get("objective") or "").strip()
        if not objective:
            raise HTTPException(status_code=422, detail={"reason": "ENGINEERING_OBJECTIVE_REQUIRED"})
        fields = {"engineering_id": f"ENG-{uuid.uuid4().hex[:8].upper()}", "mission_id": str(body.get("mission_id") or "").strip(), "objective": objective,
                  "operation_type": str(body.get("operation_type") or "CONSTRUCT"), "authorized_sources": lines(body.get("authorized_sources")),
                  "protected_sources": lines(body.get("protected_sources")), "preserve_features": lines(body.get("preserve_features")),
                  "validation_criteria": lines(body.get("validation_criteria")), "target_environment": str(body.get("target_environment") or "").strip()}
        res = build_misc.engineering_contract(fields)
        record = registry.record_operation(kind="BUILD09_ENGINEERING_CONTRACT", actor_id="frontend:pilotage", status="CONTRACT_VALID" if (res.get("validation") or {}).get("valid") else "CONTRACT_INVALID",
                                           intent="BUILD09 engineering contract prepared (never applied)", payload={"engineering_id": fields["engineering_id"], "operation_type": fields["operation_type"]},
                                           result=res.get("validation") or {}, provenance_class=res.get("provenance_class", "REAL_NATIVE"), provenance_source="obsidia_product_engineering_governance_v1")
        return {"connected": res["connected"], "error": res.get("error"), "contract": res["contract"], "validation": res["validation"], "op_id": record["op_id"],
                "applied": False, "authority": "NON_SOVEREIGN", "decision_authority": "KX108_ONLY"}

    @app.post("/api/v16/build09/contract/revise")
    def v16_build09_revise(body: dict[str, Any]) -> dict[str, Any]:
        contract = body.get("contract")
        changes = body.get("changes")
        if not isinstance(contract, dict) or not isinstance(changes, dict):
            raise HTTPException(status_code=422, detail={"reason": "CONTRACT_AND_CHANGES_REQUIRED"})
        res = build_misc.engineering_revision(contract, changes)
        return {"connected": res["connected"], "error": res.get("error"), "status": res.get("status"), "reason": res.get("reason"), "contract": res["contract"], "validation": res["validation"], "applied": False, "decision_authority": "KX108_ONLY"}

    @app.get("/api/v16/build10/dispositions")
    def v16_build10_dispositions() -> dict[str, Any]:
        entries = build_misc.constitution_entries()
        return {"found": bool(entries), "count": len(entries), "entries": [{k: e.get(k) for k in ("canonical_id", "article_number", "title", "status")} for e in entries],
                "constitutional_meaning_evaluated": False, "authority": "NONE"}

    @app.post("/api/v16/build10/link")
    def v16_build10_link(body: dict[str, Any]) -> dict[str, Any]:
        op_id = str(body.get("op_id") or "")
        refs = body.get("refs")
        if not isinstance(refs, list) or not refs or len(refs) > 20 or not all(isinstance(r, str) for r in refs):
            raise HTTPException(status_code=422, detail={"reason": "CONSTITUTIONAL_REFS_REQUIRED_MAX_20"})
        if not registry.get_operation(op_id):
            raise HTTPException(status_code=404, detail={"reason": "OPERATION_NOT_FOUND"})
        res = build_misc.link_to_constitution(op_id, refs)
        linkage = res.get("linkage") or {}
        if res["connected"]:
            registry.record_operation(kind="BUILD10_CONSTITUTIONAL_LINKAGE", actor_id="frontend:pilotage", status=str(linkage.get("status", "UNKNOWN")),
                                      intent="BUILD10 explicit constitutional references linked to a trace (applicability not evaluated)", payload={"op_id": op_id, "refs": refs},
                                      result={"status": linkage.get("status"), "linkage_sha256": linkage.get("linkage_sha256")}, provenance_class="REAL_NATIVE", provenance_source="obsidia_product_constitutional_convergence_v1")
        return {"connected": res["connected"], "error": res.get("error"), "linkage": linkage, "authorizing": False, "constitutional_applicability": "NOT_EVALUATED", "decision_authority": "KX108_ONLY"}

    # ---- Sauvegarde et restauration du produit (organisations, processus, déclarations, historiques) ----
    # Exclut volontairement : secrets, états de connexion (GitHub, Gmail), jetons, états OAuth en cours.
    BACKUP_SCHEMA = "OBSIDIA_P1_PRODUCT_BACKUP_V16"
    BACKUP_PREFIXES = ("nova_organization_", "nova_active_organization_id", "p1_client_projects", "github_project_links_", "workflow_runs_")

    def backup_digest(entries: list[dict[str, Any]]) -> str:
        return hashlib.sha256(json.dumps(entries, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()

    @app.get("/api/v16/backup/export")
    def v16_backup_export() -> dict[str, Any]:
        seen: dict[str, Any] = {}
        for prefix in BACKUP_PREFIXES:
            for key, value in registry.list_product_states(prefix):
                seen[key] = value
        entries = [{"key": key, "value": seen[key]} for key in sorted(seen)]
        organizations = [e for e in entries if e["key"].startswith("nova_organization_") and isinstance(e["value"], dict)]
        return {"schema": BACKUP_SCHEMA, "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "secrets_included": False, "connection_states_included": False,
                "counts": {"entries": len(entries), "organizations": len(organizations), "workflows": sum(len(o["value"].get("workflows") or []) for o in organizations),
                           "collaborators": sum(len(o["value"].get("collaborators") or []) for o in organizations)},
                "entries": entries, "backup_sha256": backup_digest(entries)}

    @app.post("/api/v16/backup/restore")
    def v16_backup_restore(body: dict[str, Any]) -> dict[str, Any]:
        if body.get("confirm") is not True:
            raise HTTPException(status_code=400, detail={"reason": "CONFIRMATION_REQUIRED"})
        backup = body.get("backup")
        if not isinstance(backup, dict) or backup.get("schema") != BACKUP_SCHEMA or not isinstance(backup.get("entries"), list):
            raise HTTPException(status_code=422, detail={"reason": "BACKUP_FORMAT_INVALID"})
        entries = backup["entries"]
        if len(entries) > 2000 or len(json.dumps(entries, ensure_ascii=False)) > 16 * 1024 * 1024:
            raise HTTPException(status_code=422, detail={"reason": "BACKUP_TOO_LARGE"})
        if backup.get("backup_sha256") != backup_digest(entries):
            raise HTTPException(status_code=422, detail={"reason": "BACKUP_INTEGRITY_MISMATCH"})
        for entry in entries:
            key = entry.get("key") if isinstance(entry, dict) else None
            if not isinstance(key, str) or not key.startswith(BACKUP_PREFIXES) or "oauth" in key or len(key) > 200:
                raise HTTPException(status_code=422, detail={"reason": "BACKUP_KEY_NOT_ALLOWED", "key": str(key)[:80]})
            if key.startswith("nova_active_organization_id") and not (isinstance(entry.get("value"), str) and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", entry["value"])):
                raise HTTPException(status_code=422, detail={"reason": "BACKUP_ACTIVE_ORGANIZATION_INVALID"})
        for entry in entries:
            registry.save_product_state(entry["key"], entry["value"])
        op = registry.record_operation(kind="PRODUCT_BACKUP_RESTORED", actor_id="frontend:pilotage", status="RESTORED", intent="Product backup restored (organizations, processes, declarations, histories)",
                                       payload={"entries": len(entries), "backup_sha256": backup["backup_sha256"]}, result={"restored": len(entries), "secrets_touched": False, "connections_touched": False},
                                       provenance_class="CONSOLE_EVENT", provenance_source="p1_governance_console")
        return {"ok": True, "restored": len(entries), "secrets_touched": False, "connections_touched": False, "op_id": op["op_id"]}

    @app.post("/api/v16/composition/relations")
    def v16_composition_create_relation(body: dict[str, Any]) -> dict[str, Any]:
        scope = product_environment(body.get("environment"))
        with environment_scope(scope):
            organization_id, state = active_nova()
        relation_kind = str(body.get("relation_kind") or "")
        source_id = str(body.get("from_record_id") or "")
        target_id = str(body.get("to_record_id") or "")
        rule = RELATION_RULES.get(relation_kind)
        if not rule:
            raise HTTPException(status_code=422, detail={"reason": "COMPANY_MODEL_RELATION_KIND_NOT_SUPPORTED"})
        api_services = registry.list_api_connections(scope)
        mcp_servers = registry.list_mcp_connections(scope)
        resources = [item for item in registry.list_founder_ecosystem_items() if item.get("environment") == scope]
        objects = company_inventory(state, api_services, mcp_servers, resources, sorted(gmail_capability_ids(scope) | github_capability_ids(scope)))
        by_id = {item["record_id"]: item for item in objects}
        source, target = by_id.get(source_id), by_id.get(target_id)
        if not source or not target:
            raise HTTPException(status_code=422, detail={"reason": "RELATION_ENDPOINT_MUST_BE_AN_EXISTING_SCOPED_OBJECT"})
        if source["kind"] not in rule[0] or target["kind"] not in rule[1]:
            raise HTTPException(status_code=422, detail={"reason": "RELATION_ENDPOINT_TYPES_NOT_ADMITTED", "relation_kind": relation_kind, "from_kind": source["kind"], "to_kind": target["kind"]})
        saved = state.setdefault("company_model_relations", [])
        if any(item.get("environment") == scope and item.get("relation_kind") == relation_kind and item.get("from_record_id") == source_id and item.get("to_record_id") == target_id for item in saved):
            raise HTTPException(status_code=409, detail={"reason": "RELATION_ALREADY_EXISTS"})
        native_relation = create_company_relation(organization_id, f"REL-{uuid.uuid4().hex[:16].upper()}", source_id, target_id, relation_kind)
        candidate = {**native_relation, "environment": scope, "candidate_state": "CANDIDATE", "source_label": source["label"], "target_label": target["label"]}
        saved.append(candidate)
        registry.save_product_state(f"nova_organization_{organization_id}", state)
        model = company_snapshot(organization_id, objects, saved)
        return {"ok": True, "relation": candidate, "company_model": model, "authorizes_action": False}

    @app.delete("/api/v16/composition/relations/{relation_id}")
    def v16_composition_delete_relation(relation_id: str, environment: str = "CLIENT") -> dict[str, Any]:
        scope = product_environment(environment)
        with environment_scope(scope):
            organization_id, state = active_nova()
        saved = state.get("company_model_relations") or []
        found = next((item for item in saved if item.get("relation_id") == relation_id), None)
        if not found:
            raise HTTPException(status_code=404, detail={"reason": "RELATION_NOT_FOUND"})
        if found.get("environment") != scope or found.get("candidate_state") != "CANDIDATE":
            raise HTTPException(status_code=403, detail={"reason": "RELATION_OUTSIDE_SCOPE_OR_NOT_A_CANDIDATE"})
        state["company_model_relations"] = [item for item in saved if item.get("relation_id") != relation_id]
        registry.save_product_state(f"nova_organization_{organization_id}", state)
        return {"ok": True, "deleted_relation_id": relation_id, "candidate_only": True}

    @app.get("/api/v14/apps/{app_id}/governance")
    def v14_get_app_governance(app_id: str, environment: str = "CLIENT") -> dict[str, Any]:
        scope = product_environment(environment)
        return {"ok": True, "config": registry.get_app_governance_config(app_id, scope)}

    @app.post("/api/v14/apps/{app_id}/governance")
    def v14_save_app_governance(app_id: str, body: dict[str, Any]) -> dict[str, Any]:
        if body.get("raw_secret") or body.get("password") or body.get("api_secret"):
            raise HTTPException(status_code=403, detail={"reason": "RAW_SECRETS_FORBIDDEN_IN_CONSOLE"})
        scope = product_environment(body.get("environment"))
        saved = registry.save_app_governance_config(app_id, body, scope)
        return {"ok": True, "config": saved}

    @app.get("/api/v15/mcp/servers")
    def v15_mcp_list(environment: str = "CLIENT") -> dict[str, Any]:
        return {"servers": registry.list_mcp_connections(product_environment(environment))}

    @app.post("/api/v15/mcp/connect")
    def v15_mcp_connect(body: dict[str, Any]) -> dict[str, Any]:
        environment = product_environment(body.get("environment"))
        transport = str(body.get("transport", "stdio")).lower().strip()
        server_id = str(body.get("server_id") or f"MCP-{uuid.uuid4().hex[:8].upper()}")
        url = str(body.get("url", "")).strip()
        auth_mode = str(body.get("auth_mode", "none")) if transport != "stdio" else "none"
        secret_value = str(body.get("secret_value", ""))
        all_existing = next((s for s in registry.list_mcp_connections() if s["server_id"] == server_id), None)
        if all_existing and all_existing.get("environment", "CLIENT") != environment:
            raise HTTPException(status_code=403, detail={"reason": "MCP_CONFIGURATION_BELONGS_TO_OTHER_ENVIRONMENT"})
        existing = next((s for s in registry.list_mcp_connections(environment) if s["server_id"] == server_id), None)
        header_name = str(body.get("header_name") or (existing or {}).get("header_name") or "Authorization")
        if transport == "stdio" and secret_value:
            raise HTTPException(status_code=422, detail={"reason": "STDIO_AUTHENTICATION_NOT_SUPPORTED"})
        if transport != "stdio" and auth_mode not in SUPPORTED_AUTH_MODES:
            raise HTTPException(status_code=422, detail={"reason": "UNSUPPORTED_MCP_AUTH_MODE"})
        if transport != "stdio" and auth_mode == "none" and secret_value:
            raise HTTPException(status_code=422, detail={"reason": "SECRET_NOT_ALLOWED_WITHOUT_AUTHENTICATION"})
        if transport != "stdio" and auth_mode != "none" and not secret_value:
            if existing and existing.get("url") == url and existing.get("auth_mode") == auth_mode and existing.get("has_secret"):
                try:
                    secret_value = get_secret(server_id, url, auth_mode, secret_vault_path)
                except RuntimeError as exc:
                    raise HTTPException(status_code=423, detail={"reason": str(exc)}) from exc
            else:
                raise HTTPException(status_code=422, detail={"reason": "MCP_AUTHENTICATION_SECRET_REQUIRED"})
        if secret_value:
            try:
                put_secret(server_id, url, auth_mode, secret_value, secret_vault_path)
            except RuntimeError as exc:
                raise HTTPException(status_code=503, detail={"reason": str(exc)}) from exc
        elif transport != "stdio" and auth_mode == "none":
            try:
                delete_secret(server_id, secret_vault_path)
            except RuntimeError as exc:
                raise HTTPException(status_code=423, detail={"reason": str(exc)}) from exc
        res = connect_and_discover_mcp(
            transport=transport,
            command=str(body.get("command", "python")),
            args=list(body.get("args") or []),
            url=url,
            auth_mode=auth_mode,
            secret_value=secret_value,
            header_name=header_name,
        )
        if res.get("ok") and body.get("save", True):
            saved = registry.save_mcp_connection({
                "server_id": server_id,
                "environment": environment,
                "name": body.get("name") or res.get("server_name") or "Serveur MCP",
                "transport": transport,
                "command": body.get("command", "python"),
                "args": body.get("args") or [],
                "url": url,
                "status": "CONNECTED_DISCOVERED",
                "protocol_version": res.get("protocol_version", ""),
                "tools": res.get("tools", []),
                "selected_tools": body.get("selected_tools") if isinstance(body.get("selected_tools"), list) else [tool.get("name") for tool in res.get("tools", [])],
                "resources": res.get("resources", []),
                "prompts": res.get("prompts", []),
                "auth_mode": auth_mode,
                "header_name": header_name,
                "has_secret": bool(secret_value or (existing and existing.get("has_secret"))) if auth_mode != "none" else False,
                "assigned_org": body.get("assigned_org", ""),
                "assigned_agent": body.get("assigned_agent", ""),
            })
            res["saved_server"] = saved
        elif body.get("save", True):
            saved = registry.save_mcp_connection({
                "server_id": server_id,
                "environment": environment,
                "name": body.get("name") or "Serveur MCP",
                "transport": transport,
                "command": body.get("command", "python"),
                "args": body.get("args") or [],
                "url": url,
                "status": "CONNECTION_FAILED_CANDIDATE",
                "protocol_version": "",
                "tools": [],
                "resources": [],
                "prompts": [],
                "auth_mode": auth_mode,
                "header_name": header_name,
                "has_secret": bool(secret_value or (existing and existing.get("has_secret"))) if auth_mode != "none" else False,
                "assigned_org": body.get("assigned_org", ""),
                "assigned_agent": body.get("assigned_agent", ""),
            })
            res["saved_server"] = saved
        return res

    @app.post("/api/v15/mcp/servers/{server_id}/selection")
    def v15_mcp_select_tools(server_id: str, body: dict[str, Any]) -> dict[str, Any]:
        environment = product_environment(body.get("environment"))
        server = next((s for s in registry.list_mcp_connections(environment) if s["server_id"] == server_id), None)
        if not server:
            raise HTTPException(status_code=404, detail={"reason": "MCP_SERVER_NOT_FOUND_IN_ENVIRONMENT"})
        if server.get("status") != "CONNECTED_DISCOVERED":
            raise HTTPException(status_code=409, detail={"reason": "MCP_SERVER_MUST_BE_CONNECTED_BEFORE_SELECTING_TOOLS"})
        requested = body.get("selected_tools")
        if not isinstance(requested, list) or any(not isinstance(name, str) for name in requested):
            raise HTTPException(status_code=422, detail={"reason": "SELECTED_TOOLS_MUST_BE_A_LIST_OF_NAMES"})
        discovered = {str(tool.get("name")) for tool in server.get("tools", []) if isinstance(tool, dict)}
        if not set(requested).issubset(discovered):
            raise HTTPException(status_code=422, detail={"reason": "SELECTION_CONTAINS_UNDISCOVERED_MCP_TOOL"})
        saved = registry.save_mcp_connection({**server, "selected_tools": list(dict.fromkeys(requested))})
        return {"ok": True, "server": saved, "selected_count": len(saved["selected_tools"])}

    @app.post("/api/v15/mcp/call-tool")
    def v15_mcp_call_tool(body: dict[str, Any]) -> dict[str, Any]:
        if body.get("lab_authorized") is not True:
            raise HTTPException(status_code=403, detail={"reason": "EXPLICIT_LAB_INVOCATION_REQUIRED"})
        server_id = str(body.get("server_id") or "")
        environment = product_environment(body.get("environment"))
        server = next((s for s in registry.list_mcp_connections(environment) if s["server_id"] == server_id), None)
        if not server or server.get("status") != "CONNECTED_DISCOVERED":
            raise HTTPException(status_code=404, detail={"reason": "DISCOVERED_MCP_SERVER_REQUIRED"})
        tool_name = str(body.get("tool_name", ""))
        tool = next((t for t in server.get("tools", []) if t.get("name") == tool_name), None)
        if not tool:
            raise HTTPException(status_code=403, detail={"reason": "TOOL_NOT_DISCOVERED_ON_SAVED_SERVER"})
        selected_tools = server.get("selected_tools", [item.get("name") for item in server.get("tools", [])])
        if tool_name not in selected_tools:
            raise HTTPException(status_code=403, detail={"reason": "MCP_TOOL_NOT_SELECTED_FOR_THIS_ENVIRONMENT"})
        arguments = dict(body.get("arguments") or {})
        try:
            import jsonschema
            jsonschema.validate(arguments, tool.get("input_schema") or {"type": "object"})
        except Exception as exc:
            raise HTTPException(status_code=422, detail={"reason": "MCP_TOOL_ARGUMENTS_DO_NOT_MATCH_SCHEMA", "detail": str(exc)}) from exc
        auth_mode = str(server.get("auth_mode", "none"))
        secret_value = ""
        if server.get("has_secret"):
            try:
                secret_value = get_secret(server_id, server["url"], auth_mode, secret_vault_path)
            except RuntimeError as exc:
                raise HTTPException(status_code=423, detail={"reason": str(exc)}) from exc
        return connect_and_discover_mcp(
            transport=server["transport"],
            command=server.get("command", "python"),
            args=list(server.get("args") or []),
            url=server.get("url", ""),
            call_tool_name=tool_name,
            call_tool_args=arguments,
            auth_mode=auth_mode,
            secret_value=secret_value,
            header_name=server.get("header_name", "Authorization"),
        )

    @app.delete("/api/v15/mcp/servers/{server_id}")
    def v15_mcp_delete(server_id: str, environment: str = "CLIENT") -> dict[str, Any]:
        scope = product_environment(environment)
        server = next((s for s in registry.list_mcp_connections() if s["server_id"] == server_id), None)
        if server and server.get("environment", "CLIENT") != scope:
            raise HTTPException(status_code=403, detail={"reason": "MCP_CONFIGURATION_BELONGS_TO_OTHER_ENVIRONMENT"})
        try:
            delete_secret(server_id, secret_vault_path)
        except RuntimeError as exc:
            raise HTTPException(status_code=423, detail={"reason": str(exc)}) from exc
        return {"ok": registry.delete_mcp_connection(server_id), "server_id": server_id}

    @app.get("/api/v15/api-client/services")
    def v15_api_list(environment: str = "CLIENT") -> dict[str, Any]:
        return {"services": registry.list_api_connections(product_environment(environment))}

    @app.post("/api/v15/api-client/parse-openapi")
    def v15_api_parse_openapi(body: dict[str, Any]) -> dict[str, Any]:
        return parse_openapi_spec(str(body.get("spec_text", "")))

    @app.post("/api/v15/api-client/request")
    def v15_api_request(body: dict[str, Any]) -> dict[str, Any]:
        environment = product_environment(body.get("environment"))
        service_id = str(body.get("service_id") or "")
        if not service_id:
            raise HTTPException(status_code=400, detail={"reason": "SAVED_SERVICE_REQUIRED"})
        service = next((s for s in registry.list_api_connections(environment) if s["service_id"] == service_id), None)
        if not service:
            raise HTTPException(status_code=404, detail={"reason": "API_SERVICE_NOT_FOUND"})
        configured = validate_api_destination(service["base_url"])
        requested = validate_api_destination(str(body.get("base_url") or service["base_url"]))
        if not configured.get("ok") or not requested.get("ok") or configured["base_url"] != requested["base_url"]:
            raise HTTPException(status_code=403, detail={"reason": "REQUEST_DESTINATION_DIFFERS_FROM_SAVED_SERVICE"})
        method = str(body.get("method", "GET")).upper().strip()
        path = str(body.get("path", "/"))
        declared_operation = next((
            op for op in service.get("operations", [])
            if isinstance(op, dict) and str(op.get("method", "")).upper() == method and str(op.get("path", "")) == path
        ), None)
        if not declared_operation:
            raise HTTPException(status_code=403, detail={"reason": "OPERATION_NOT_DECLARED_IN_SAVED_SERVICE"})
        query_params = body.get("query_params") or {}
        if not isinstance(query_params, dict):
            raise HTTPException(status_code=422, detail={"reason": "QUERY_PARAMETERS_MUST_BE_AN_OBJECT"})
        declared_by_location = {
            (str(parameter.get("in")), str(parameter.get("name"))): parameter
            for parameter in declared_operation.get("parameters", [])
            if isinstance(parameter, dict) and parameter.get("in") in {"query", "header"} and parameter.get("name")
        }
        declared_query = {name: p for (location, name), p in declared_by_location.items() if location == "query"}
        declared_headers = {name: p for (location, name), p in declared_by_location.items() if location == "header"}
        if any(str(key) not in declared_query for key in query_params):
            raise HTTPException(status_code=422, detail={"reason": "QUERY_PARAMETER_NOT_DECLARED_FOR_OPERATION"})
        if any(parameter.get("required") and name not in query_params for name, parameter in declared_query.items()):
            raise HTTPException(status_code=422, detail={"reason": "REQUIRED_QUERY_PARAMETER_MISSING"})
        request_headers = body.get("request_headers") or {}
        if not isinstance(request_headers, dict):
            raise HTTPException(status_code=422, detail={"reason": "REQUEST_HEADERS_MUST_BE_AN_OBJECT"})
        if any(str(key) not in declared_headers for key in request_headers):
            raise HTTPException(status_code=422, detail={"reason": "HEADER_NOT_DECLARED_FOR_OPERATION"})
        if any(parameter.get("required") and name not in request_headers for name, parameter in declared_headers.items()):
            raise HTTPException(status_code=422, detail={"reason": "REQUIRED_HEADER_MISSING"})
        json_body = body.get("json_body")
        if json_body is not None:
            schema = declared_operation.get("request_schema")
            if not isinstance(schema, dict):
                raise HTTPException(status_code=422, detail={"reason": "REQUEST_BODY_SCHEMA_NOT_DECLARED"})
            try:
                import jsonschema
                jsonschema.validate(json_body, schema)
            except Exception as exc:
                raise HTTPException(status_code=422, detail={"reason": "REQUEST_BODY_DOES_NOT_MATCH_DECLARED_SCHEMA", "detail": str(exc)}) from exc
        auth_mode = str(service.get("auth_mode", "none"))
        try:
            secret_val = get_secret(service_id, service["base_url"], auth_mode, secret_vault_path) if service.get("has_secret") else ""
        except RuntimeError as exc:
            raise HTTPException(status_code=423, detail={"reason": str(exc)}) from exc
        return execute_real_http_request(
            base_url=service["base_url"],
            path=path,
            method=method,
            auth_mode=auth_mode,
            secret_value=secret_val,
            header_name=str(service.get("header_name") or "X-API-Key"),
            query_params=query_params,
            json_body=json_body,
            lab_authorized=body.get("lab_authorized") is True,
            extra_headers={str(k): str(v) for k, v in request_headers.items()},
        )

    @app.post("/api/v15/api-client/save")
    def v15_api_save(body: dict[str, Any]) -> dict[str, Any]:
        environment = product_environment(body.get("environment"))
        secret_val = str(body.get("secret_value", ""))
        destination = validate_api_destination(str(body.get("base_url", "")))
        if not destination.get("ok"):
            raise HTTPException(status_code=422, detail={"reason": destination.get("error")})
        auth_mode = str(body.get("auth_mode", "none"))
        if auth_mode not in SUPPORTED_AUTH_MODES:
            raise HTTPException(status_code=422, detail={"reason": "UNSUPPORTED_AUTH_MODE"})
        if auth_mode == "none" and secret_val:
            raise HTTPException(status_code=422, detail={"reason": "SECRET_NOT_ALLOWED_WITHOUT_AUTHENTICATION"})
        if auth_mode != "none" and not secret_val and not body.get("service_id"):
            raise HTTPException(status_code=422, detail={"reason": "AUTHENTICATION_SECRET_REQUIRED"})
        operations = body.get("operations") or []
        if not isinstance(operations, list):
            raise HTTPException(status_code=422, detail={"reason": "OPERATIONS_MUST_BE_A_LIST"})
        all_existing = next((s for s in registry.list_api_connections() if s["service_id"] == str(body.get("service_id") or "")), None)
        if all_existing and all_existing.get("environment", "CLIENT") != environment:
            raise HTTPException(status_code=403, detail={"reason": "API_CONFIGURATION_BELONGS_TO_OTHER_ENVIRONMENT"})
        existing = next((s for s in registry.list_api_connections(environment) if s["service_id"] == str(body.get("service_id") or "")), None)
        retain_secret = bool(existing and existing.get("has_secret") and not secret_val and existing.get("base_url") == destination["base_url"] and existing.get("auth_mode") == auth_mode)
        saved = registry.save_api_connection({
            "service_id": body.get("service_id"),
            "environment": environment,
            "name": body.get("name") or "Service API",
            "base_url": destination["base_url"],
            "interface_type": body.get("interface_type", "REST"),
            "auth_mode": auth_mode,
            "header_name": str(body.get("header_name") or (existing or {}).get("header_name") or "X-API-Key"),
            "has_secret": bool(secret_val) or retain_secret,
            "operations": operations,
            "observed_status": body.get("observed_status", "CONFIGURED"),
        })
        try:
            if secret_val:
                put_secret(saved["service_id"], saved["base_url"], auth_mode, secret_val, secret_vault_path)
            elif not retain_secret:
                delete_secret(saved["service_id"], secret_vault_path)
        except RuntimeError as exc:
            saved["has_secret"] = False
            registry.save_api_connection(saved)
            raise HTTPException(status_code=503, detail={"reason": str(exc), "configuration_saved": True, "credential_saved": False}) from exc
        return {"ok": True, "service": saved}

    @app.delete("/api/v15/api-client/services/{service_id}")
    def v15_api_delete(service_id: str, environment: str = "CLIENT") -> dict[str, Any]:
        scope = product_environment(environment)
        service = next((s for s in registry.list_api_connections() if s["service_id"] == service_id), None)
        if service and service.get("environment", "CLIENT") != scope:
            raise HTTPException(status_code=403, detail={"reason": "API_CONFIGURATION_BELONGS_TO_OTHER_ENVIRONMENT"})
        try:
            delete_secret(service_id, secret_vault_path)
        except RuntimeError as exc:
            raise HTTPException(status_code=423, detail={"reason": str(exc)}) from exc
        return {"ok": registry.delete_api_connection(service_id), "service_id": service_id}

    @app.get("/api/v15/ollama/probe")
    def v15_ollama_probe() -> dict[str, Any]:
        return probe_ollama_live()

    from .workstation import install_workstation
    install_workstation(app, registry, founder_access, _PRODUCT_ENV.get, environment_scope)
    return app


def _configured_founder_access() -> Any:
    """Clé locale du Fondateur, désignée au lancement par OBSIDIA_FOUNDER_ACCESS_FILE."""
    import os
    path = os.environ.get("OBSIDIA_FOUNDER_ACCESS_FILE", "").strip()
    if not path:
        return None
    from .workstation.access import FounderAccess
    return FounderAccess.from_file(path)


app = create_app(founder_access=_configured_founder_access())
