"""Layer 4: Persistent SQLite Registry for missions, operations, states, and proofs.

Survives restarts and supports portable export/import between PC1 and PC2.
Never holds sovereign execution authority (KX108_ONLY).
"""
from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..config.console_config import load_config
from .seed_data import compute_sha256, get_seed_exceptions, get_seed_missions, get_seed_workflows


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ConsoleRegistry:
    """SQLite-backed non-sovereign registry for P1 Governance Console."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        if db_path is None:
            cfg = load_config()
            db_path = cfg["paths"]["database_path"]
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()
        self._ensure_seed_data()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS missions (
                    mission_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    status TEXT NOT NULL,
                    provenance_class TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    fingerprint_sha256 TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS mission_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    mission_id TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    fingerprint_sha256 TEXT NOT NULL,
                    actor_id TEXT NOT NULL,
                    change_note TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS operations_ledger (
                    op_id TEXT PRIMARY KEY,
                    kind TEXT NOT NULL,
                    actor_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    authority TEXT NOT NULL,
                    intent TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    result_json TEXT NOT NULL,
                    fingerprint_sha256 TEXT NOT NULL,
                    provenance_class TEXT NOT NULL DEFAULT 'CONSOLE_EVENT',
                    provenance_source TEXT NOT NULL DEFAULT 'p1_governance_console',
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS brody_imports (
                    import_id TEXT PRIMARY KEY,
                    source_path TEXT NOT NULL,
                    source_format TEXT NOT NULL,
                    record_count INTEGER NOT NULL,
                    fingerprint_sha256 TEXT NOT NULL,
                    summary_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS workflows (
                    workflow_id TEXT PRIMARY KEY,
                    payload_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS exceptions_log (
                    id TEXT PRIMARY KEY,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS brody_decisions (
                    decision_id TEXT PRIMARY KEY,
                    item_ref TEXT NOT NULL,
                    queue_type TEXT NOT NULL,
                    decision_category TEXT NOT NULL,
                    justification TEXT NOT NULL,
                    actor_id TEXT NOT NULL,
                    fingerprint_sha256 TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS mission_checkpoints (
                    checkpoint_id TEXT PRIMARY KEY,
                    mission_id TEXT NOT NULL,
                    note TEXT NOT NULL,
                    actor_id TEXT NOT NULL,
                    state_json TEXT NOT NULL,
                    fingerprint_sha256 TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS task_contracts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    mission_id TEXT NOT NULL,
                    task_id TEXT NOT NULL,
                    contract_version INTEGER NOT NULL,
                    contract_sha256 TEXT NOT NULL,
                    actor_id TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS execution_events (
                    event_id TEXT PRIMARY KEY,
                    mission_id TEXT NOT NULL,
                    task_id TEXT NOT NULL,
                    stage TEXT NOT NULL,
                    agent_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    proof_sha256 TEXT NOT NULL,
                    contract_sha256 TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS projects (
                    project_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS heritage_sources (
                    source_id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    source_format TEXT NOT NULL,
                    availability TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS terminal_handoffs (
                    handoff_id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    mission_id TEXT NOT NULL,
                    task_id TEXT NOT NULL,
                    agent_target TEXT NOT NULL,
                    tracking_state TEXT NOT NULL,
                    instruction_sha256 TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS campaigns (
                    campaign_id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS commands_registry (
                    command_id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    command_type TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS validation_runs (
                    run_id TEXT PRIMARY KEY,
                    campaign_id TEXT NOT NULL,
                    milestone TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS workstation_prefs (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS client_onboarding (
                    profile_id TEXT PRIMARY KEY,
                    payload_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS client_connectors (
                    connector_id TEXT PRIMARY KEY,
                    family TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS founder_ecosystem (
                    item_id TEXT PRIMARY KEY,
                    payload_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS app_governance_configs (
                    app_id TEXT PRIMARY KEY,
                    payload_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS mcp_connections (
                    server_id TEXT PRIMARY KEY,
                    payload_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS api_connections (
                    service_id TEXT PRIMARY KEY,
                    payload_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS product_states (
                    state_key TEXT PRIMARY KEY,
                    payload_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )
            cols = {r[1] for r in conn.execute("PRAGMA table_info(operations_ledger)").fetchall()}
            if "provenance_class" not in cols:
                conn.execute("ALTER TABLE operations_ledger ADD COLUMN provenance_class TEXT NOT NULL DEFAULT 'CONSOLE_EVENT'")
            if "provenance_source" not in cols:
                conn.execute("ALTER TABLE operations_ledger ADD COLUMN provenance_source TEXT NOT NULL DEFAULT 'p1_governance_console'")
            m_cols = {r[1] for r in conn.execute("PRAGMA table_info(missions)").fetchall()}
            if "project_id" not in m_cols:
                conn.execute("ALTER TABLE missions ADD COLUMN project_id TEXT NOT NULL DEFAULT 'PROJ-P1-GOV'")

    def _ensure_seed_data(self) -> None:
        now = _utc_now()
        with self._connect() as conn:
            count = conn.execute("SELECT COUNT(*) FROM missions").fetchone()[0]
            if count == 0:
                for m in get_seed_missions():
                    payload_str = json.dumps(m, ensure_ascii=False)
                    proj_id = "PROJ-BRODY" if "BRODY" in m["mission_id"] else ("PROJ-TRAD-UNIV" if "TRADUCTION" in m["mission_id"] else "PROJ-P1-GOV")
                    conn.execute(
                        "INSERT INTO missions (mission_id, title, status, provenance_class, version, fingerprint_sha256, payload_json, updated_at, project_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (
                            m["mission_id"],
                            m["title"],
                            m["status"],
                            m["provenance_class"],
                            m["version"],
                            m["fingerprint_sha256"],
                            payload_str,
                            now,
                            proj_id,
                        ),
                    )
                    conn.execute(
                        "INSERT INTO mission_history (mission_id, version, fingerprint_sha256, actor_id, change_note, payload_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (
                            m["mission_id"],
                            m["version"],
                            m["fingerprint_sha256"],
                            "SYSTEM_SEED",
                            "Initial contract registration",
                            payload_str,
                            now,
                        ),
                    )
                for wf in get_seed_workflows():
                    conn.execute(
                        "INSERT OR IGNORE INTO workflows VALUES (?, ?, ?)",
                        (wf["workflow_id"], json.dumps(wf, ensure_ascii=False), now),
                    )
                for exc in get_seed_exceptions():
                    conn.execute(
                        "INSERT OR IGNORE INTO exceptions_log VALUES (?, ?, ?)",
                        (exc["id"], json.dumps(exc, ensure_ascii=False), now),
                    )
                self._record_operation_conn(
                    conn,
                    op_id="OP-SEED-001",
                    kind="CONSOLE_BOOTSTRAP",
                    actor_id="system:p1-console",
                    status="RECORDED_READONLY",
                    authority="KX108_ONLY",
                    intent="Initialize P1 Universal Governance Console local registry",
                    payload={"schema": "OBSIDIA_P1_CONSOLE_BOOTSTRAP_V1"},
                    result={"execution_authorized": False, "target_mutated": False, "release": "HOLD"},
                )

            p_count = conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0]
            if p_count == 0:
                ref_projects = [
                    {"project_id": "PROJ-P1-GOV", "name": "P1 Gouvernance", "kind": "REFERENCE_CANDIDATE", "description": "Espace de référence P1 (console non souveraine, KX108_ONLY)", "objectives": ["Pilotage gouverné"], "allowed_dirs": [], "repos": ["obsidia-convergence"]},
                    {"project_id": "PROJ-TRAD-UNIV", "name": "Traducteur universel", "kind": "REFERENCE_DOCUMENTARY", "description": "Référence documentaire Codex 1/2 (IR L2, OS Trad, OS Reverse — lecture seule)", "objectives": ["Observation contrats IR"], "allowed_dirs": [], "repos": ["obsidia-convergence"]},
                    {"project_id": "PROJ-BRODY", "name": "Brody", "kind": "REFERENCE_DOCUMENTARY", "description": "Référence documentaire Brody (campagne PC2 active intacte)", "objectives": ["Réunification sans perte"], "allowed_dirs": [], "repos": []},
                    {"project_id": "PROJ-OBSIDURE", "name": "Obsidure", "kind": "REFERENCE_DOCUMENTARY", "description": "Référence documentaire Obsidure (R9/R10/C278 lecture seule)", "objectives": ["Inspection propositions"], "allowed_dirs": [], "repos": []},
                    {"project_id": "PROJ-MEMOIRE", "name": "Mémoire", "kind": "REFERENCE_DOCUMENTARY", "description": "Référence documentaire Mémoire constitutionnelle (lecture seule)", "objectives": ["Traçabilité"], "allowed_dirs": [], "repos": []},
                ]
                for rp in ref_projects:
                    rp["provenance_class"] = "REFERENCE_DOCUMENTARY"
                    conn.execute(
                        "INSERT INTO projects VALUES (?, ?, ?, ?, ?)",
                        (rp["project_id"], rp["name"], rp["kind"], json.dumps(rp, ensure_ascii=False), now),
                    )

    def verifier_empreinte(self, op_id: str) -> dict[str, Any]:
        """Recalcule l'empreinte d'un reçu à partir de ce qui est réellement enregistré. Lecture seule."""
        with self._connect() as conn:
            r = conn.execute("SELECT * FROM operations_ledger WHERE op_id = ?", (op_id,)).fetchone()
        if r is None:
            return {"valide": False, "raison": "OPERATION_NOT_FOUND"}
        try:
            entry = {k: r[k] for k in ("op_id", "kind", "actor_id", "status", "authority", "intent", "provenance_class", "provenance_source", "created_at")}
            entry["payload"], entry["result"] = json.loads(r["payload_json"]), json.loads(r["result_json"])
        except (ValueError, TypeError):
            return {"valide": False, "raison": "RECU_ILLISIBLE", "enregistree": r["fingerprint_sha256"]}
        fp = compute_sha256(entry)
        return {"valide": fp == r["fingerprint_sha256"], "recalculee": fp, "enregistree": r["fingerprint_sha256"]}

    def _record_operation_conn(
        self,
        conn: sqlite3.Connection,
        *,
        op_id: str,
        kind: str,
        actor_id: str,
        status: str,
        authority: str,
        intent: str,
        payload: Any,
        result: Any,
        provenance_class: str = "CONSOLE_EVENT",
        provenance_source: str = "p1_governance_console",
    ) -> dict[str, Any]:
        now = _utc_now()
        entry = {
            "op_id": op_id,
            "kind": kind,
            "actor_id": actor_id,
            "status": status,
            "authority": authority,
            "intent": intent,
            "payload": payload,
            "result": result,
            "provenance_class": provenance_class,
            "provenance_source": provenance_source,
            "created_at": now,
        }
        fp = compute_sha256(entry)
        conn.execute(
            "INSERT OR REPLACE INTO operations_ledger (op_id, kind, actor_id, status, authority, intent, payload_json, result_json, fingerprint_sha256, provenance_class, provenance_source, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                op_id,
                kind,
                actor_id,
                status,
                authority,
                intent,
                json.dumps(payload, ensure_ascii=False),
                json.dumps(result, ensure_ascii=False),
                fp,
                provenance_class,
                provenance_source,
                now,
            ),
        )
        entry["fingerprint_sha256"] = fp
        return entry

    def record_operation(
        self,
        *,
        kind: str,
        actor_id: str,
        status: str,
        intent: str,
        payload: Any,
        result: Any,
        authority: str = "KX108_ONLY",
        provenance_class: str = "CONSOLE_EVENT",
        provenance_source: str = "p1_governance_console",
    ) -> dict[str, Any]:
        op_id = f"OP-{uuid.uuid4().hex[:10].upper()}"
        with self._connect() as conn:
            return self._record_operation_conn(
                conn,
                op_id=op_id,
                kind=kind,
                actor_id=actor_id,
                status=status,
                authority=authority,
                intent=intent,
                payload=payload,
                result=result,
                provenance_class=provenance_class,
                provenance_source=provenance_source,
            )

    def list_missions(self, project_id: str | None = None) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if project_id:
                rows = conn.execute(
                    "SELECT payload_json, project_id FROM missions WHERE project_id = ? ORDER BY updated_at DESC",
                    (project_id,),
                ).fetchall()
            else:
                rows = conn.execute("SELECT payload_json, project_id FROM missions ORDER BY updated_at DESC").fetchall()
            out = []
            for r in rows:
                d = json.loads(r["payload_json"])
                d.setdefault("project_id", r["project_id"])
                out.append(d)
            return out

    def get_mission(self, mission_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT payload_json FROM missions WHERE mission_id = ?", (mission_id,)).fetchone()
            return json.loads(row["payload_json"]) if row else None

    def get_mission_history(self, mission_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT version, fingerprint_sha256, actor_id, change_note, created_at FROM mission_history WHERE mission_id = ? ORDER BY version DESC",
                (mission_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def import_mission_state(self, mission_payload: dict[str, Any], actor_id: str = "operator:import") -> dict[str, Any]:
        mission_id = str(mission_payload.get("mission_id") or f"MISSION-IMPORT-{uuid.uuid4().hex[:6].upper()}")
        now = _utc_now()
        existing = self.get_mission(mission_id)
        version = (existing["version"] + 1) if existing else int(mission_payload.get("version", 1))
        normalized = {
            "mission_id": mission_id,
            "title": str(mission_payload.get("title") or mission_id),
            "status": str(mission_payload.get("status") or "IMPORTED_READONLY"),
            "provenance_class": str(mission_payload.get("provenance_class") or "IMPORTED_STATE"),
            "decision_authority": "KX108_ONLY",
            "release_authorized": False,
            "merge_execution_authorized": False,
            "version": version,
            "objective": str(mission_payload.get("objective") or "Imported mission state"),
            "finality": str(mission_payload.get("finality") or "Non-sovereign imported state"),
            "scope": str(mission_payload.get("scope") or "Declared in imported manifest"),
            "method": str(mission_payload.get("method") or "Read-only observation"),
            "phases": mission_payload.get("phases", []),
            "constraints": mission_payload.get("constraints", ["KX108_ONLY"]),
            "invariants": mission_payload.get("invariants", ["KX108_AUTHORITY = UNCHANGED"]),
            "success_criteria": mission_payload.get("success_criteria", []),
            "competent_authorities": mission_payload.get("competent_authorities", ["KX108_SOVEREIGN_GATE"]),
            "enabled_agents": mission_payload.get("enabled_agents", []),
            "authorized_resources": mission_payload.get("authorized_resources", []),
            "closure_conditions": mission_payload.get("closure_conditions", []),
            "rules": mission_payload.get("rules", []),
        }
        fp = compute_sha256(normalized)
        normalized["fingerprint_sha256"] = fp
        payload_str = json.dumps(normalized, ensure_ascii=False)
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO missions (mission_id, title, status, provenance_class, version, fingerprint_sha256, payload_json, updated_at, project_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (mission_id, normalized["title"], normalized["status"], normalized["provenance_class"], version, fp, payload_str, now, str(mission_payload.get("project_id") or "PROJ-P1-GOV")),
            )
            conn.execute(
                "INSERT INTO mission_history (mission_id, version, fingerprint_sha256, actor_id, change_note, payload_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (mission_id, version, fp, actor_id, "Imported mission state", payload_str, now),
            )
            self._record_operation_conn(
                conn,
                op_id=f"OP-IMP-{uuid.uuid4().hex[:8].upper()}",
                kind="MISSION_STATE_IMPORT",
                actor_id=actor_id,
                status="RECORDED_READONLY",
                authority="KX108_ONLY",
                intent=f"Import mission state {mission_id}",
                payload={"mission_id": mission_id, "version": version},
                result={"fingerprint_sha256": fp, "execution_authorized": False},
            )
        return normalized

    def create_mission(self, payload: dict[str, Any], actor_id: str = "operator:mission-director") -> dict[str, Any]:
        mission_id = str(payload.get("mission_id") or f"MISSION-{uuid.uuid4().hex[:6].upper()}")
        now = _utc_now()
        phases = payload.get("phases") or [{"id": "P1", "name": "Initialisation", "status": "PENDING"}]
        tasks = payload.get("tasks") or [
            {"task_id": "T1", "phase_id": "P1", "title": "Collecte & Lecture", "agent": "agent-python-local", "tool": "ast_readonly", "depends_on": [], "status": "PENDING", "result": None}
        ]
        normalized = {
            "mission_id": mission_id,
            "title": str(payload.get("title") or mission_id),
            "status": "CANDIDATE_ACTIVE",
            "provenance_class": "CONSOLE_EVENT",
            "decision_authority": "KX108_ONLY",
            "release_authorized": False,
            "merge_execution_authorized": False,
            "version": 1,
            "objective": str(payload.get("objective") or "Mission candidate créée depuis la console"),
            "finality": str(payload.get("finality") or "Pilotage gouverné sans autorité souveraine frontend"),
            "scope": str(payload.get("scope") or "Périmètre borné"),
            "method": str(payload.get("method") or "Décomposition en tâches -> Checkpoints -> Garde KX108"),
            "phases": phases,
            "tasks": tasks,
            "conservation_criteria": payload.get("conservation_criteria") or ["NO_SILENT_DROP", "PROVENANCE_PRESERVED"],
            "constraints": payload.get("constraints") or ["KX108_ONLY", "NO_UNILATERAL_AGENT_EDIT"],
            "invariants": ["KX108_ONLY = TRUE", "RELEASE = HOLD"],
            "success_criteria": payload.get("success_criteria") or ["Preuves SHA-256 complètes"],
            "competent_authorities": payload.get("competent_authorities") or ["KX108_SOVEREIGN_GATE"],
            "enabled_agents": payload.get("enabled_agents") or ["agent-python-local", "agent-powershell-local"],
            "authorized_resources": payload.get("authorized_resources") or ["isolated_workspace"],
            "closure_conditions": payload.get("closure_conditions") or ["Validation KX108"],
            "rules": payload.get("rules") or [],
        }
        fp = compute_sha256(normalized)
        normalized["fingerprint_sha256"] = fp
        payload_str = json.dumps(normalized, ensure_ascii=False)
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO missions (mission_id, title, status, provenance_class, version, fingerprint_sha256, payload_json, updated_at, project_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (mission_id, normalized["title"], normalized["status"], normalized["provenance_class"], 1, fp, payload_str, now, str(payload.get("project_id") or "PROJ-P1-GOV")),
            )
            conn.execute(
                "INSERT INTO mission_history (mission_id, version, fingerprint_sha256, actor_id, change_note, payload_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (mission_id, 1, fp, actor_id, "Mission candidate created", payload_str, now),
            )
            self._record_operation_conn(
                conn,
                op_id=f"OP-MC-{uuid.uuid4().hex[:8].upper()}",
                kind="MISSION_CREATED",
                actor_id=actor_id,
                status="CANDIDATE_NON_SOVEREIGN",
                authority="KX108_ONLY",
                intent=f"Create candidate mission {mission_id}",
                payload={"mission_id": mission_id, "tasks_count": len(tasks)},
                result={"fingerprint_sha256": fp, "execution_authorized": False},
                provenance_class="CONSOLE_EVENT",
                provenance_source="mission_director_v3",
            )
        return normalized

    def save_mission_checkpoint(self, mission_id: str, note: str, actor_id: str = "operator:checkpoint") -> dict[str, Any]:
        mission = self.get_mission(mission_id)
        if not mission:
            return {"ok": False, "status": "UNKNOWN_STATE", "reason": "MISSION_NOT_FOUND"}
        cp_id = f"CP-{uuid.uuid4().hex[:8].upper()}"
        now = _utc_now()
        fp = compute_sha256({"mission_id": mission_id, "version": mission["version"], "note": note, "tasks": mission.get("tasks", [])})
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO mission_checkpoints VALUES (?, ?, ?, ?, ?, ?, ?)",
                (cp_id, mission_id, note, actor_id, json.dumps(mission, ensure_ascii=False), fp, now),
            )
            self._record_operation_conn(
                conn,
                op_id=f"OP-CP-{uuid.uuid4().hex[:8].upper()}",
                kind="MISSION_CHECKPOINT",
                actor_id=actor_id,
                status="CHECKPOINT_SAVED",
                authority="KX108_ONLY",
                intent=f"Save checkpoint {cp_id} for {mission_id}",
                payload={"mission_id": mission_id, "checkpoint_id": cp_id},
                result={"fingerprint_sha256": fp},
                provenance_class="CONSOLE_EVENT",
                provenance_source="mission_director_v3",
            )
        return {"ok": True, "checkpoint_id": cp_id, "mission_id": mission_id, "fingerprint_sha256": fp, "created_at": now}

    def list_mission_checkpoints(self, mission_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT checkpoint_id, mission_id, note, actor_id, fingerprint_sha256, created_at FROM mission_checkpoints WHERE mission_id = ? ORDER BY created_at DESC",
                (mission_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def resume_mission(self, mission_id: str, actor_id: str = "operator:resume") -> dict[str, Any]:
        mission = self.get_mission(mission_id)
        if not mission:
            return {"ok": False, "status": "UNKNOWN_STATE", "reason": "MISSION_NOT_FOUND"}
        checkpoints = self.list_mission_checkpoints(mission_id)
        last_cp = checkpoints[0]["checkpoint_id"] if checkpoints else "INITIAL_STATE"
        mission["status"] = "RESUMED_CANDIDATE"
        mission["version"] = int(mission.get("version", 1)) + 1
        mission.pop("fingerprint_sha256", None)
        fp = compute_sha256(mission)
        mission["fingerprint_sha256"] = fp
        now = _utc_now()
        payload_str = json.dumps(mission, ensure_ascii=False)
        with self._connect() as conn:
            conn.execute(
                "UPDATE missions SET status = ?, version = ?, fingerprint_sha256 = ?, payload_json = ?, updated_at = ? WHERE mission_id = ?",
                (mission["status"], mission["version"], fp, payload_str, now, mission_id),
            )
            conn.execute(
                "INSERT INTO mission_history (mission_id, version, fingerprint_sha256, actor_id, change_note, payload_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (mission_id, mission["version"], fp, actor_id, f"Resumed from checkpoint {last_cp}", payload_str, now),
            )
        op = self.record_operation(
            kind="MISSION_RESUMED",
            actor_id=actor_id,
            status="RESUMED_NON_SOVEREIGN",
            intent=f"Resume mission {mission_id} from {last_cp}",
            payload={"mission_id": mission_id, "checkpoint_id": last_cp},
            result={"fingerprint_sha256": fp, "execution_authorized": False},
            provenance_class="CONSOLE_EVENT",
            provenance_source="mission_director_v3",
        )
        return {"ok": True, "resumed_from": last_cp, "mission": mission, "op_id": op["op_id"]}

    def propose_method_update(
        self,
        mission_id: str,
        *,
        actor_id: str,
        is_agent_self_modification: bool,
        authorized_by_authority: bool,
        new_method: str,
        reason: str,
    ) -> dict[str, Any]:
        mission = self.get_mission(mission_id)
        if not mission:
            return {"accepted": False, "status": "HOLD", "reason": "MISSION_NOT_FOUND"}
        # Constitutional invariant: An agent cannot modify its own mission contract without authorization.
        if is_agent_self_modification and not authorized_by_authority:
            op = self.record_operation(
                kind="MISSION_METHOD_UPDATE_ATTEMPT",
                actor_id=actor_id,
                status="DENIED_KX108_ONLY",
                intent=f"Agent attempted self-modification of {mission_id}",
                payload={"mission_id": mission_id, "new_method": new_method},
                result={"accepted": False, "reason": "AGENT_CANNOT_MODIFY_OWN_CONTRACT_WITHOUT_AUTHORIZATION"},
            )
            return {
                "accepted": False,
                "status": "DENIED",
                "reason": "AGENT_CANNOT_MODIFY_OWN_CONTRACT_WITHOUT_AUTHORIZATION",
                "authority": "KX108_ONLY",
                "op_id": op["op_id"],
            }

        mission["method"] = new_method
        mission["version"] = int(mission.get("version", 1)) + 1
        mission.pop("fingerprint_sha256", None)
        fp = compute_sha256(mission)
        mission["fingerprint_sha256"] = fp
        now = _utc_now()
        payload_str = json.dumps(mission, ensure_ascii=False)
        with self._connect() as conn:
            conn.execute(
                "UPDATE missions SET version = ?, fingerprint_sha256 = ?, payload_json = ?, updated_at = ? WHERE mission_id = ?",
                (mission["version"], fp, payload_str, now, mission_id),
            )
            conn.execute(
                "INSERT INTO mission_history (mission_id, version, fingerprint_sha256, actor_id, change_note, payload_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (mission_id, mission["version"], fp, actor_id, reason or "Authorized method update", payload_str, now),
            )
        op = self.record_operation(
            kind="MISSION_METHOD_VERSIONED",
            actor_id=actor_id,
            status="RECORDED_NON_SOVEREIGN",
            intent=f"Update method for {mission_id} to v{mission['version']}",
            payload={"mission_id": mission_id, "version": mission["version"]},
            result={"fingerprint_sha256": fp, "execution_authorized": False},
        )
        return {"accepted": True, "status": "VERSIONED_NON_SOVEREIGN", "mission": mission, "op_id": op["op_id"]}

    def list_workflows(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT payload_json FROM workflows").fetchall()
            return [json.loads(r["payload_json"]) for r in rows]

    def list_exceptions(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT payload_json FROM exceptions_log").fetchall()
            return [json.loads(r["payload_json"]) for r in rows]

    def list_operations(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT op_id, kind, actor_id, status, authority, intent, payload_json, result_json, fingerprint_sha256, provenance_class, provenance_source, created_at FROM operations_ledger ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["payload"] = json.loads(d.pop("payload_json"))
                d["result"] = json.loads(d.pop("result_json"))
                out.append(d)
            return out

    def get_operation(self, op_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            r = conn.execute(
                "SELECT op_id, kind, actor_id, status, authority, intent, payload_json, result_json, fingerprint_sha256, provenance_class, provenance_source, created_at FROM operations_ledger WHERE op_id = ?",
                (op_id,),
            ).fetchone()
            if not r:
                return None
            d = dict(r)
            d["payload"] = json.loads(d.pop("payload_json"))
            d["result"] = json.loads(d.pop("result_json"))
            return d

    def record_brody_import(
        self,
        *,
        source_path: str,
        source_format: str,
        record_count: int,
        summary: dict[str, Any],
    ) -> dict[str, Any]:
        import_id = f"BRODY-IMP-{uuid.uuid4().hex[:8].upper()}"
        now = _utc_now()
        fp = compute_sha256({"source_path": source_path, "source_format": source_format, "record_count": record_count, "summary": summary})
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO brody_imports VALUES (?, ?, ?, ?, ?, ?, ?)",
                (import_id, source_path, source_format, record_count, fp, json.dumps(summary, ensure_ascii=False), now),
            )
            self._record_operation_conn(
                conn,
                op_id=f"OP-BR-{uuid.uuid4().hex[:8].upper()}",
                kind="BRODY_MANIFEST_IMPORT",
                actor_id="operator:brody-importer",
                status="IMPORTED_READONLY",
                authority="KX108_ONLY",
                intent=f"Import Brody {source_format} artifact from {source_path}",
                payload={"import_id": import_id, "record_count": record_count},
                result={"fingerprint_sha256": fp, "merge_triggered": False},
                provenance_class="IMPORTED_FILE",
                provenance_source=source_path,
            )
        return {
            "import_id": import_id,
            "source_path": source_path,
            "source_format": source_format,
            "record_count": record_count,
            "fingerprint_sha256": fp,
            "summary": summary,
            "created_at": now,
        }

    def list_brody_imports(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM brody_imports ORDER BY created_at DESC").fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["summary"] = json.loads(d.pop("summary_json"))
                out.append(d)
            return out

    def save_workflow(self, workflow_payload: dict[str, Any], actor_id: str = "operator:workflow-builder") -> dict[str, Any]:
        wf_id = str(workflow_payload.get("workflow_id") or f"WF-CANDIDATE-{uuid.uuid4().hex[:6].upper()}")
        now = _utc_now()
        normalized = {
            "workflow_id": wf_id,
            "name": str(workflow_payload.get("name") or wf_id),
            "provenance_class": "CANDIDATE_BUILDER",
            "decision_authority": "KX108_ONLY",
            "planned_nodes": workflow_payload.get("planned_nodes", []),
            "planned_edges": workflow_payload.get("planned_edges", []),
            "executed_trace": workflow_payload.get("executed_trace", []),
            "exceptions": workflow_payload.get("exceptions", []),
            "retries": int(workflow_payload.get("retries", 0)),
        }
        fp = compute_sha256(normalized)
        normalized["fingerprint_sha256"] = fp
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO workflows VALUES (?, ?, ?)",
                (wf_id, json.dumps(normalized, ensure_ascii=False), now),
            )
            self._record_operation_conn(
                conn,
                op_id=f"OP-WF-{uuid.uuid4().hex[:8].upper()}",
                kind="WORKFLOW_CANDIDATE_SAVED",
                actor_id=actor_id,
                status="CANDIDATE_NON_SOVEREIGN",
                authority="KX108_ONLY",
                intent=f"Save candidate workflow {wf_id}",
                payload={"workflow_id": wf_id, "nodes": len(normalized["planned_nodes"]), "edges": len(normalized["planned_edges"])},
                result={"fingerprint_sha256": fp, "execution_authorized": False},
                provenance_class="CONSOLE_EVENT",
                provenance_source="workflow_builder_v2",
            )
        return normalized

    def get_workflow(self, workflow_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT payload_json FROM workflows WHERE workflow_id = ?", (workflow_id,)).fetchone()
            return json.loads(row["payload_json"]) if row else None

    def record_brody_decision(
        self,
        *,
        item_ref: str,
        queue_type: str,
        decision_category: str,
        justification: str,
        actor_id: str = "operator:brody-reviewer",
    ) -> dict[str, Any]:
        decision_id = f"BR-DEC-{uuid.uuid4().hex[:8].upper()}"
        now = _utc_now()
        fp = compute_sha256({
            "item_ref": item_ref,
            "queue_type": queue_type,
            "decision_category": decision_category,
            "justification": justification,
            "actor_id": actor_id,
        })
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO brody_decisions VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (decision_id, item_ref, queue_type, decision_category, justification, actor_id, fp, now),
            )
            self._record_operation_conn(
                conn,
                op_id=f"OP-BD-{uuid.uuid4().hex[:8].upper()}",
                kind="BRODY_DECISION_RECORDED",
                actor_id=actor_id,
                status="RECORDED_NON_SOVEREIGN",
                authority="KX108_ONLY",
                intent=f"Classify {item_ref} into {queue_type} ({decision_category})",
                payload={"decision_id": decision_id, "item_ref": item_ref, "queue_type": queue_type},
                result={"fingerprint_sha256": fp, "merge_executed": False},
                provenance_class="CONSOLE_EVENT",
                provenance_source="brody_reunification_console",
            )
        return {
            "decision_id": decision_id,
            "item_ref": item_ref,
            "queue_type": queue_type,
            "decision_category": decision_category,
            "justification": justification,
            "actor_id": actor_id,
            "fingerprint_sha256": fp,
            "created_at": now,
        }

    def list_brody_decisions(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM brody_decisions ORDER BY created_at DESC").fetchall()
            return [dict(r) for r in rows]

    def save_task_contract(
        self,
        contract: dict[str, Any],
        *,
        actor_id: str = "operator:contract-manager",
        is_agent_unilateral: bool = False,
    ) -> dict[str, Any]:
        mission_id = str(contract["mission_id"])
        task_id = str(contract["task_id"])
        with self._connect() as conn:
            latest = conn.execute(
                "SELECT contract_version, payload_json FROM task_contracts WHERE mission_id = ? AND task_id = ? ORDER BY contract_version DESC LIMIT 1",
                (mission_id, task_id),
            ).fetchone()
            if latest and is_agent_unilateral:
                return {
                    "ok": False,
                    "status": "DENIED",
                    "reason": "AGENT_CANNOT_MODIFY_TASK_CONTRACT_UNILATERALLY",
                    "decision_authority": "KX108_ONLY",
                }
            next_ver = (int(latest["contract_version"]) + 1) if latest else int(contract.get("contract_version", 1))
            contract["contract_version"] = next_ver
            from ..contracts.mission_contract_v4 import compute_contract_sha256
            contract["contract_sha256"] = compute_contract_sha256(contract)
            now = _utc_now()
            conn.execute(
                "INSERT INTO task_contracts (mission_id, task_id, contract_version, contract_sha256, actor_id, payload_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (mission_id, task_id, next_ver, contract["contract_sha256"], actor_id, json.dumps(contract, ensure_ascii=False), now),
            )
            return {"ok": True, "contract": contract}

    def list_task_contracts(self, mission_id: str, task_id: str | None = None) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if task_id:
                rows = conn.execute(
                    "SELECT payload_json FROM task_contracts WHERE mission_id = ? AND task_id = ? ORDER BY contract_version DESC",
                    (mission_id, task_id),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT payload_json FROM task_contracts WHERE mission_id = ? ORDER BY task_id, contract_version DESC",
                    (mission_id,),
                ).fetchall()
            return [json.loads(r["payload_json"]) for r in rows]

    def record_execution_event(
        self,
        *,
        mission_id: str,
        task_id: str,
        stage: str,
        agent_id: str,
        status: str,
        proof_sha256: str = "",
        contract_sha256: str = "",
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        from ..contracts.mission_contract_v4 import EXECUTION_EVENT_STAGES
        if stage not in EXECUTION_EVENT_STAGES:
            return {"ok": False, "status": "HOLD_INVALID_STAGE", "reason": f"Unknown stage: {stage}"}
        # Section 7 invariant: No SUCCESS state without a corresponding 64-hex proof
        if status.upper() == "SUCCESS" and len(proof_sha256.strip()) != 64:
            return {
                "ok": False,
                "status": "HOLD_SUCCESS_WITHOUT_PROOF_FORBIDDEN",
                "reason": "Aucun état SUCCESS sans preuve SHA-256 correspondante.",
                "decision_authority": "KX108_ONLY",
            }
        ev_id = f"EV-{uuid.uuid4().hex[:8].upper()}"
        now = _utc_now()
        pl = payload or {}
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO execution_events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (ev_id, mission_id, task_id, stage, agent_id, status, proof_sha256, contract_sha256, json.dumps(pl, ensure_ascii=False), now),
            )
        return {
            "ok": True,
            "event": {
                "event_id": ev_id,
                "mission_id": mission_id,
                "task_id": task_id,
                "stage": stage,
                "agent_id": agent_id,
                "status": status,
                "proof_sha256": proof_sha256,
                "contract_sha256": contract_sha256,
                "payload": pl,
                "created_at": now,
            },
        }

    def list_execution_events(self, mission_id: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if mission_id:
                rows = conn.execute(
                    "SELECT * FROM execution_events WHERE mission_id = ? ORDER BY created_at DESC LIMIT ?",
                    (mission_id, limit),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM execution_events ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["payload"] = json.loads(d.pop("payload_json"))
                out.append(d)
            return out

    def list_projects(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT payload_json FROM projects ORDER BY updated_at DESC").fetchall()
            return [json.loads(r["payload_json"]) for r in rows]

    def create_project(self, payload: dict[str, Any]) -> dict[str, Any]:
        pid = str(payload.get("project_id") or f"PROJ-{uuid.uuid4().hex[:6].upper()}")
        now = _utc_now()
        proj = {
            "project_id": pid,
            "name": str(payload.get("name") or pid),
            "kind": str(payload.get("kind") or "USER_DEFINED"),
            "description": str(payload.get("description") or ""),
            "objectives": payload.get("objectives") or [],
            "reference_sources": payload.get("reference_sources") or [],
            "allowed_dirs": payload.get("allowed_dirs") or [],
            "repos": payload.get("repos") or [],
            "provenance_class": "CONSOLE_EVENT",
            "updated_at": now,
        }
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO projects VALUES (?, ?, ?, ?, ?)",
                (pid, proj["name"], proj["kind"], json.dumps(proj, ensure_ascii=False), now),
            )
        return proj

    def get_project_workspace(self, project_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT payload_json FROM projects WHERE project_id = ?", (project_id,)).fetchone()
            if not row:
                return None
            proj = json.loads(row["payload_json"])
        return {
            "project": proj,
            "missions": self.list_missions(project_id=project_id),
            "heritage_sources": self.list_heritage_sources(project_id=project_id),
            "terminal_handoffs": self.list_terminal_handoffs(project_id=project_id),
            "campaigns": self.list_campaigns(project_id=project_id),
        }

    def save_heritage_source(self, source: dict[str, Any]) -> dict[str, Any]:
        sid = str(source.get("source_id") or f"SRC-{uuid.uuid4().hex[:8].upper()}")
        pid = str(source.get("project_id") or "PROJ-P1-GOV")
        now = _utc_now()
        entry = {**source, "source_id": sid, "project_id": pid, "created_at": now}
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO heritage_sources VALUES (?, ?, ?, ?, ?, ?, ?)",
                (sid, pid, str(entry.get("name", sid)), str(entry.get("format", "FILE")), str(entry.get("availability", "SOURCE_DETECTED")), json.dumps(entry, ensure_ascii=False), now),
            )
        return entry

    def list_heritage_sources(self, project_id: str | None = None) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if project_id:
                rows = conn.execute("SELECT payload_json FROM heritage_sources WHERE project_id = ? ORDER BY created_at DESC", (project_id,)).fetchall()
            else:
                rows = conn.execute("SELECT payload_json FROM heritage_sources ORDER BY created_at DESC").fetchall()
            return [json.loads(r["payload_json"]) for r in rows]

    def save_terminal_handoff(self, handoff: dict[str, Any]) -> dict[str, Any]:
        hid = str(handoff.get("handoff_id") or f"HND-{uuid.uuid4().hex[:8].upper()}")
        pid = str(handoff.get("project_id") or "PROJ-P1-GOV")
        now = _utc_now()
        entry = {**handoff, "handoff_id": hid, "project_id": pid, "updated_at": now}
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO terminal_handoffs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    hid,
                    pid,
                    str(entry.get("mission_id", "")),
                    str(entry.get("task_id", "")),
                    str(entry.get("agent_target", "")),
                    str(entry.get("tracking_state", "INSTRUCTION_PREPARED")),
                    str(entry.get("instruction_sha256", "")),
                    json.dumps(entry, ensure_ascii=False),
                    now,
                ),
            )
        return entry

    def get_terminal_handoff(self, handoff_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT payload_json FROM terminal_handoffs WHERE handoff_id = ?", (handoff_id,)).fetchone()
            return json.loads(row["payload_json"]) if row else None

    def list_terminal_handoffs(self, project_id: str | None = None) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if project_id:
                rows = conn.execute("SELECT payload_json FROM terminal_handoffs WHERE project_id = ? ORDER BY updated_at DESC", (project_id,)).fetchall()
            else:
                rows = conn.execute("SELECT payload_json FROM terminal_handoffs ORDER BY updated_at DESC").fetchall()
            return [json.loads(r["payload_json"]) for r in rows]

    def save_campaign(self, campaign: dict[str, Any]) -> dict[str, Any]:
        cid = str(campaign.get("campaign_id") or f"CMP-{uuid.uuid4().hex[:6].upper()}")
        pid = str(campaign.get("project_id") or "PROJ-P1-GOV")
        now = _utc_now()
        entry = {**campaign, "campaign_id": cid, "project_id": pid, "updated_at": now}
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO campaigns VALUES (?, ?, ?, ?, ?)",
                (cid, pid, str(entry.get("name", cid)), json.dumps(entry, ensure_ascii=False), now),
            )
        return entry

    def list_campaigns(self, project_id: str | None = None) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if project_id:
                rows = conn.execute("SELECT payload_json FROM campaigns WHERE project_id = ? ORDER BY updated_at DESC", (project_id,)).fetchall()
            else:
                rows = conn.execute("SELECT payload_json FROM campaigns ORDER BY updated_at DESC").fetchall()
            return [json.loads(r["payload_json"]) for r in rows]

    def export_portable_bundle(self, project_id: str | None = None) -> dict[str, Any]:
        bundle = {
            "schema": "OBSIDIA_P1_PORTABLE_BUNDLE_V5",
            "schema_version": "5.0",
            "exported_at": _utc_now(),
            "authority": "KX108_ONLY",
            "release": "HOLD",
            "projects": self.list_projects() if not project_id else [p for p in self.list_projects() if p["project_id"] == project_id],
            "missions": self.list_missions(project_id=project_id),
            "workflows": self.list_workflows(),
            "campaigns": self.list_campaigns(project_id=project_id),
            "heritage_sources": self.list_heritage_sources(project_id=project_id),
            "terminal_handoffs": self.list_terminal_handoffs(project_id=project_id),
            "operations": self.list_operations(limit=500),
        }
        bundle["bundle_sha256"] = compute_sha256(bundle)
        return bundle

    def import_portable_bundle(self, bundle: dict[str, Any]) -> dict[str, Any]:
        if bundle.get("schema") != "OBSIDIA_P1_PORTABLE_BUNDLE_V5" or bundle.get("schema_version") != "5.0":
            return {"ok": False, "status": "SCHEMA_VERSION_MISMATCH", "conflicts": []}

        existing_projects = {p["project_id"] for p in self.list_projects()}
        existing_missions = {m["mission_id"] for m in self.list_missions()}
        conflicts: list[dict[str, str]] = []
        imported_projects = 0
        imported_missions = 0

        for p in bundle.get("projects", []):
            pid = p.get("project_id")
            if pid in existing_projects:
                conflicts.append({"kind": "PROJECT", "id": str(pid), "action": "SKIPPED_NO_OVERWRITE"})
            else:
                self.create_project(p)
                imported_projects += 1

        for m in bundle.get("missions", []):
            mid = m.get("mission_id")
            if mid in existing_missions:
                conflicts.append({"kind": "MISSION", "id": str(mid), "action": "SKIPPED_NO_OVERWRITE"})
            else:
                self.import_mission_state(m, actor_id="portable:import")
                imported_missions += 1

        return {
            "ok": True,
            "status": "IMPORTED_WITH_CONFLICTS" if conflicts else "IMPORTED_CLEAN",
            "imported_projects": imported_projects,
            "imported_missions": imported_missions,
            "conflicts": conflicts,
        }

    def save_command_entry(self, entry: dict[str, Any]) -> dict[str, Any]:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO commands_registry VALUES (?, ?, ?, ?, ?)",
                (entry["command_id"], entry["project_id"], entry["command_type"], json.dumps(entry, ensure_ascii=False), entry["created_at"]),
            )
        return entry

    def list_commands(self, project_id: str | None = None) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if project_id:
                rows = conn.execute("SELECT payload_json FROM commands_registry WHERE project_id = ? ORDER BY created_at DESC", (project_id,)).fetchall()
            else:
                rows = conn.execute("SELECT payload_json FROM commands_registry ORDER BY created_at DESC").fetchall()
            return [json.loads(r["payload_json"]) for r in rows]

    def save_validation_run(self, run: dict[str, Any]) -> dict[str, Any]:
        rid = str(run.get("run_id") or f"VAL-{uuid.uuid4().hex[:8].upper()}")
        now = _utc_now()
        entry = {
            "run_id": rid,
            "campaign_id": str(run.get("campaign_id") or "CMP-P1"),
            "milestone": str(run.get("milestone") or "V7"),
            "new_tests": int(run.get("new_tests", 0)),
            "historical_replayed": int(run.get("historical_replayed", 0)),
            "passed": int(run.get("passed", 0)),
            "failed": int(run.get("failed", 0)),
            "skipped": int(run.get("skipped", 0)),
            "duration_s": float(run.get("duration_s", 0.0)),
            "scope": str(run.get("scope") or "p1_governance_console"),
            "scenarios": run.get("scenarios") or [],
            "proofs": run.get("proofs") or [],
            "blockers": run.get("blockers") or [],
            "created_at": now,
        }
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO validation_runs VALUES (?, ?, ?, ?, ?)",
                (rid, entry["campaign_id"], entry["milestone"], json.dumps(entry, ensure_ascii=False), now),
            )
        return entry

    def list_validation_runs(self, campaign_id: str | None = None) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if campaign_id:
                rows = conn.execute("SELECT payload_json FROM validation_runs WHERE campaign_id = ? ORDER BY created_at DESC", (campaign_id,)).fetchall()
            else:
                rows = conn.execute("SELECT payload_json FROM validation_runs ORDER BY created_at DESC").fetchall()
            return [json.loads(r["payload_json"]) for r in rows]

    def set_workstation_pref(self, key: str, value: str) -> None:
        with self._connect() as conn:
            conn.execute("INSERT OR REPLACE INTO workstation_prefs VALUES (?, ?, ?)", (key, value, _utc_now()))

    def get_workstation_pref(self, key: str, default: str = "") -> str:
        with self._connect() as conn:
            row = conn.execute("SELECT value FROM workstation_prefs WHERE key = ?", (key,)).fetchone()
            return str(row["value"]) if row else default

    def get_workstation_resume_summary(self) -> dict[str, Any]:
        last_project = self.get_workstation_pref("last_project_id", "PROJ-P1-GOV")
        last_mission = self.get_workstation_pref("last_mission_id", "")
        last_view = self.get_workstation_pref("last_view", "dashboard")
        theme = self.get_workstation_pref("theme", "dark")
        return {
            "last_project_id": last_project,
            "last_mission_id": last_mission,
            "last_view": last_view,
            "theme": theme,
            "campaigns": self.list_campaigns()[:10],
            "latest_instructions": self.list_terminal_handoffs()[:5],
            "latest_commands": self.list_commands()[:5],
            "latest_operations": self.list_operations(limit=8),
            "latest_heritage": self.list_heritage_sources()[:5],
            "blockers": self.list_exceptions(),
        }

    def get_all_workstation_prefs(self) -> dict[str, str]:
        with self._connect() as conn:
            rows = conn.execute("SELECT key, value FROM workstation_prefs").fetchall()
            return {str(r["key"]): str(r["value"]) for r in rows}

    def set_workstation_prefs_bulk(self, prefs: dict[str, Any]) -> dict[str, str]:
        allowed_keys = {
            "theme", "last_project_id", "last_mission_id", "last_view",
            "favorites_json", "nav_history_json", "filters_json", "environment_mode",
        }
        now = _utc_now()
        with self._connect() as conn:
            for k, v in prefs.items():
                if k in allowed_keys:
                    val = json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else str(v)
                    conn.execute("INSERT OR REPLACE INTO workstation_prefs VALUES (?, ?, ?)", (k, val, now))
        return self.get_all_workstation_prefs()

    def create_console_backup(self) -> dict[str, Any]:
        """Bounded backup of console-owned SQLite tables only (no secrets, no external campaigns)."""
        bundle = self.export_portable_bundle()
        prefs = self.get_all_workstation_prefs()
        payload = {
            "schema": "OBSIDIA_P1_CONSOLE_BACKUP_V10",
            "schema_version": 10,
            "created_at": _utc_now(),
            "bounded_to_console": True,
            "secrets_included": False,
            "preferences": prefs,
            "bundle": bundle,
        }
        payload["backup_sha256"] = compute_sha256(payload["bundle"])
        return payload

    def restore_console_backup(self, backup: dict[str, Any], allow_overwrite: bool = False) -> dict[str, Any]:
        """Restore console backup with schema check and unauthorized overwrite protection."""
        if backup.get("schema") != "OBSIDIA_P1_CONSOLE_BACKUP_V10" or int(backup.get("schema_version", 0)) != 10:
            return {"ok": False, "status": "REFUSED_INCOMPATIBLE_SCHEMA"}
        bundle = backup.get("bundle")
        if not isinstance(bundle, dict):
            return {"ok": False, "status": "REFUSED_MALFORMED_BACKUP"}
        expected_sha = compute_sha256(bundle)
        if backup.get("backup_sha256") and backup.get("backup_sha256") != expected_sha:
            return {"ok": False, "status": "REFUSED_CHECKSUM_MISMATCH"}

        existing_missions = {m["mission_id"] for m in self.list_missions()}
        incoming_missions = {m.get("mission_id") for m in bundle.get("missions", []) if m.get("mission_id")}
        overlap = sorted(existing_missions.intersection(incoming_missions))
        if overlap and not allow_overwrite:
            return {
                "ok": False,
                "status": "REFUSED_UNAUTHORIZED_OVERWRITE",
                "conflicting_missions": overlap,
            }
        res = self.import_portable_bundle(bundle)
        if isinstance(backup.get("preferences"), dict):
            self.set_workstation_prefs_bulk(backup["preferences"])
        return {"ok": True, "status": "BACKUP_RESTORED", "import_result": res}

    def export_full_state(self) -> dict[str, Any]:
        return self.export_portable_bundle()

    def save_client_onboarding(self, profile: dict[str, Any]) -> dict[str, Any]:
        pid = str(profile.get("profile_id") or "CLIENT-DEFAULT")
        now = _utc_now()
        entry = {
            "profile_id": pid,
            "org_name": str(profile.get("org_name") or ""),
            "activity_type": str(profile.get("activity_type") or ""),
            "objectives": str(profile.get("objectives") or ""),
            "services": profile.get("services") or [],
            "collaborators": profile.get("collaborators") or [],
            "softwares": profile.get("softwares") or [],
            "agents": profile.get("agents") or [],
            "resources": profile.get("resources") or [],
            "business_rules": profile.get("business_rules") or [],
            "permissions_draft": profile.get("permissions_draft") or [],
            "first_processes": profile.get("first_processes") or [],
            "state": "LOCAL_CANDIDATE_DRAFT_NOT_NATIVE_AUTHORIZED",
            "updated_at": now,
        }
        with self._connect() as conn:
            conn.execute("INSERT OR REPLACE INTO client_onboarding VALUES (?, ?, ?)", (pid, json.dumps(entry, ensure_ascii=False), now))
        return entry

    def get_client_onboarding(self, profile_id: str = "CLIENT-DEFAULT") -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT payload_json FROM client_onboarding WHERE profile_id = ?", (profile_id,)).fetchone()
            return json.loads(row["payload_json"]) if row else None

    def save_client_connector_draft(self, item: dict[str, Any]) -> dict[str, Any]:
        cid = str(item.get("connector_id") or f"CONN-{uuid.uuid4().hex[:8].upper()}")
        now = _utc_now()
        entry = {
            "connector_id": cid,
            "family": str(item.get("family") or "API"),
            "tool_name": str(item.get("tool_name") or ""),
            "endpoint_or_scope": str(item.get("endpoint_or_scope") or ""),
            "connection_state": "CANDIDATE_DRAFT_NOT_CONNECTED",
            "secrets_stored": False,
            "updated_at": now,
        }
        with self._connect() as conn:
            conn.execute("INSERT OR REPLACE INTO client_connectors VALUES (?, ?, ?, ?)", (cid, entry["family"], json.dumps(entry, ensure_ascii=False), now))
        return entry

    def list_client_connector_drafts(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT payload_json FROM client_connectors ORDER BY updated_at DESC").fetchall()
            return [json.loads(r["payload_json"]) for r in rows]

    def save_founder_ecosystem_item(self, item: dict[str, Any]) -> dict[str, Any]:
        iid = str(item.get("id") or f"ECO-{uuid.uuid4().hex[:6].upper()}")
        now = _utc_now()
        entry = {
            "id": iid,
            "name": str(item.get("name") or iid),
            "category": str(item.get("category") or "CHANTIER"),
            "status": str(item.get("status") or "DECLARED_CANDIDATE"),
            "authority": str(item.get("authority") or "HOLD"),
            "environment": str(item.get("environment") or "FOUNDER"),
            "provenance": str(item.get("provenance") or "FOUNDER_WORKSPACE_ENTRY"),
            "runtime_connected": bool(item.get("runtime_connected", False)),
            "updated_at": now,
        }
        with self._connect() as conn:
            conn.execute("INSERT OR REPLACE INTO founder_ecosystem VALUES (?, ?, ?)", (iid, json.dumps(entry, ensure_ascii=False), now))
        return entry

    def list_founder_ecosystem_items(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT payload_json FROM founder_ecosystem ORDER BY updated_at DESC").fetchall()
            return [json.loads(r["payload_json"]) for r in rows]

    def save_app_governance_config(self, app_id: str, cfg: dict[str, Any], environment: str = "CLIENT") -> dict[str, Any]:
        now = _utc_now()
        scoped_id = f"{environment}:{app_id}"
        entry = {
            "app_id": app_id,
            "environment": environment,
            "app_name": str(cfg.get("app_name") or app_id),
            "account_instance": str(cfg.get("account_instance") or ""),
            "selected_capabilities": cfg.get("selected_capabilities") or [],
            "allowed_users": str(cfg.get("allowed_users") or ""),
            "service": str(cfg.get("service") or ""),
            "mission_scope": str(cfg.get("mission_scope") or ""),
            "restrictions": str(cfg.get("restrictions") or ""),
            "duration": str(cfg.get("duration") or "Temporaire (30 jours)"),
            "responsibility": str(cfg.get("responsibility") or ""),
            "auth_mechanism": str(cfg.get("auth_mechanism") or "OAuth2 borné (non connecté)"),
            "state": "CANDIDATE_CONFIG_NOT_CONNECTED",
            "secrets_stored": False,
            "updated_at": now,
        }
        with self._connect() as conn:
            conn.execute("INSERT OR REPLACE INTO app_governance_configs VALUES (?, ?, ?)", (scoped_id, json.dumps(entry, ensure_ascii=False), now))
        return entry

    def get_app_governance_config(self, app_id: str, environment: str = "CLIENT") -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT payload_json FROM app_governance_configs WHERE app_id = ?", (f"{environment}:{app_id}",)).fetchone()
            return json.loads(row["payload_json"]) if row else None

    def save_mcp_connection(self, srv: dict[str, Any]) -> dict[str, Any]:
        sid = str(srv.get("server_id") or f"MCP-{uuid.uuid4().hex[:8].upper()}")
        now = _utc_now()
        entry = {
            "server_id": sid,
            "environment": str(srv.get("environment") or "CLIENT"),
            "name": str(srv.get("name") or sid),
            "transport": str(srv.get("transport") or "stdio"),
            "command": str(srv.get("command") or ""),
            "args": srv.get("args") or [],
            "url": str(srv.get("url") or ""),
            "status": str(srv.get("status") or "CONNECTED_DISCOVERED"),
            "protocol_version": str(srv.get("protocol_version") or ""),
            "tools": srv.get("tools") or [],
            "resources": srv.get("resources") or [],
            "prompts": srv.get("prompts") or [],
            "auth_mode": str(srv.get("auth_mode") or "none"),
            "header_name": str(srv.get("header_name") or "Authorization"),
            "selected_tools": srv.get("selected_tools", [tool.get("name") for tool in (srv.get("tools") or []) if isinstance(tool, dict)]),
            "has_secret": bool(srv.get("has_secret", False)),
            "assigned_org": str(srv.get("assigned_org") or ""),
            "assigned_agent": str(srv.get("assigned_agent") or ""),
            "updated_at": now,
        }
        with self._connect() as conn:
            conn.execute("INSERT OR REPLACE INTO mcp_connections VALUES (?, ?, ?)", (sid, json.dumps(entry, ensure_ascii=False), now))
        return entry

    def list_mcp_connections(self, environment: str | None = None) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT payload_json FROM mcp_connections ORDER BY updated_at DESC").fetchall()
            items = [json.loads(r["payload_json"]) for r in rows]
            return items if environment is None else [item for item in items if item.get("environment", "CLIENT") == environment]

    def delete_mcp_connection(self, server_id: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM mcp_connections WHERE server_id = ?", (server_id,))
            return cur.rowcount > 0

    def save_api_connection(self, svc: dict[str, Any]) -> dict[str, Any]:
        sid = str(svc.get("service_id") or f"API-{uuid.uuid4().hex[:8].upper()}")
        now = _utc_now()
        entry = {
            "service_id": sid,
            "environment": str(svc.get("environment") or "CLIENT"),
            "name": str(svc.get("name") or sid),
            "base_url": str(svc.get("base_url") or ""),
            "interface_type": str(svc.get("interface_type") or "REST"),
            "auth_mode": str(svc.get("auth_mode") or "none"),
            "header_name": str(svc.get("header_name") or "X-API-Key"),
            "has_secret": bool(svc.get("has_secret", False)),
            "operations": svc.get("operations") or [],
            "observed_status": str(svc.get("observed_status") or "CONFIGURED"),
            "updated_at": now,
        }
        with self._connect() as conn:
            conn.execute("INSERT OR REPLACE INTO api_connections VALUES (?, ?, ?)", (sid, json.dumps(entry, ensure_ascii=False), now))
        return entry

    def list_api_connections(self, environment: str | None = None) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT payload_json FROM api_connections ORDER BY updated_at DESC").fetchall()
            items = [json.loads(r["payload_json"]) for r in rows]
            return items if environment is None else [item for item in items if item.get("environment", "CLIENT") == environment]

    def delete_api_connection(self, service_id: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM api_connections WHERE service_id = ?", (service_id,))
            return cur.rowcount > 0

    def get_product_state(self, state_key: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT payload_json FROM product_states WHERE state_key = ?", (state_key,)).fetchone()
            return json.loads(row["payload_json"]) if row else None

    def save_product_state(self, state_key: str, payload: dict[str, Any]) -> dict[str, Any]:
        now = _utc_now()
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO product_states VALUES (?, ?, ?)",
                (state_key, json.dumps(payload, ensure_ascii=False), now),
            )
        return {"state_key": state_key, "updated_at": now}

    def list_product_states(self, prefix: str = "") -> list[tuple[str, dict[str, Any]]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT state_key, payload_json FROM product_states WHERE substr(state_key, 1, ?) = ? ORDER BY state_key",
                (len(prefix), prefix),
            ).fetchall()
            return [(str(row["state_key"]), json.loads(row["payload_json"])) for row in rows]
