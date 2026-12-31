import sys
import os
import ast
import json
import hashlib
import shutil
import tempfile
import subprocess
import traceback
from pathlib import Path

sys.dont_write_bytecode = True

T = Path(sys.argv[1]).resolve()
SYNC = Path(sys.argv[2]).resolve()
ROOT = SYNC / "P1_SYNC"
PKG = T / "p1_heritage_integration"

LOCAL = PKG / "native_workstation_local.py"
ENGINE = PKG / "native20_inventory_full_engine.py"
MODULE = PKG / "native_workstation_composed.py"

REPORT = ROOT / "REPORTS/NATIVE20M.json"
BACKUP = ROOT / "CHECKPOINTS/NATIVE20M_BEFORE.json"

report = {
    "schema": "p1/native20m/1",
    "status": "HOLD",
    "checks": [],
    "release": "HOLD"
}

changed = {}

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def load(path):
    return json.loads(
        path.read_text(encoding="utf-8-sig")
    )

def ck(name, ok):
    report["checks"].append({
        "name": name,
        "pass": bool(ok)
    })
    print("PASS" if ok else "FAIL", name)
    assert ok, name

def atomic(path, raw):
    fd, tmp = tempfile.mkstemp(
        prefix=".native20m-",
        dir=path.parent
    )
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

def save(path, data):
    atomic(
        path,
        json.dumps(
            data,
            ensure_ascii=False,
            indent=2
        ).encode("utf-8")
    )

SOURCE = r'''
"""Composition of recovered Inventory functions.

Historical functions are executed with explicit inputs.
No organization operation receives unrestricted host access.
"""

import copy
import hashlib
import json
import os
import time
import types
from pathlib import Path

from . import native20_inventory_full_engine as E
from . import native20_inventory_engine as I
from . import native_workstation_local as L
from . import native_workstation_bindings as B
from . import native_workstation_inventory as NI
from .native_transaction import Continuity

class RegistryView:
    def __init__(
        self,
        projects=(),
        mcp=(),
        api=(),
        ecosystem=()
    ):
        self.projects = copy.deepcopy(list(projects))
        self.mcp = copy.deepcopy(list(mcp))
        self.api = copy.deepcopy(list(api))
        self.ecosystem = copy.deepcopy(list(ecosystem))

    def list_projects(self):
        return copy.deepcopy(self.projects)

    def list_mcp_connections(self, environment=None):
        return [
            copy.deepcopy(x)
            for x in self.mcp
            if environment is None
            or x.get("environment") == environment
        ]

    def list_api_connections(self):
        return copy.deepcopy(self.api)

    def list_founder_ecosystem_items(self):
        return copy.deepcopy(self.ecosystem)

class NoHostPath:
    def __truediv__(self, value):
        return self

    def read_text(self, *args, **kwargs):
        raise OSError("HOST_CONFIG_NOT_AVAILABLE")

def invoke(
    name,
    args,
    *,
    executable_presence=None,
    versions=None,
    models=(),
    skills=(),
    hooks=(),
    disks=()
):
    """Reuse exact historical function code with scoped inputs."""

    original = getattr(E, name)

    namespace = dict(original.__globals__)

    namespace.update(
        HOME=NoHostPath(),
        versions=lambda: dict(versions or {}),
        ollama_models=lambda endpoint: copy.deepcopy(
            list(models)
        ),
        _skills=lambda: copy.deepcopy(list(skills)),
        _hooks=lambda: copy.deepcopy(list(hooks)),
        shutil=types.SimpleNamespace(
            which=lambda exe: (
                exe
                if (executable_presence or {}).get(exe)
                else None
            )
        ),
        machine=types.SimpleNamespace(
            disks=lambda: copy.deepcopy(list(disks))
        )
    )

    fn = types.FunctionType(
        original.__code__,
        namespace,
        original.__name__,
        original.__defaults__,
        original.__closure__
    )

    return fn(*copy.deepcopy(args))

def resource_rows(
    registry,
    native=(),
    sessions=(),
    machines=(),
    executable_presence=None,
    versions=None,
    models=(),
    skills=(),
    hooks=()
):
    rows = invoke(
        "resources",
        (
            registry,
            "LOCAL_ENDPOINT_NOT_CONTACTED",
            list(native),
            list(sessions),
            list(machines)
        ),
        executable_presence=executable_presence,
        versions=versions,
        models=models,
        skills=skills,
        hooks=hooks
    )

    # Availability and qualification remain distinct.
    for row in rows:
        row["allocation_authority"] = "NONE"
        row["execution_authorized"] = False
        row["observation_scope"] = "SUPPLIED_INPUTS"

        # False presence is only meaningful if the
        # corresponding executable was actually checked.
        if row["id"].startswith("cli:"):
            cid = row["id"].split(":", 1)[1]

            exe = next(
                (
                    c[3] for c in E.CLIS
                    if c[0] == cid
                ),
                None
            )

            if exe not in (executable_presence or {}):
                row["available"] = None
                row["provenance"] = "NOT_OBSERVED"
                row["limits"] = "Executable not checked"

    return rows

def project_rows(
    registry,
    links,
    repos=(),
    sessions=(),
    terminals=(),
    missions=()
):
    result = invoke(
        "projects",
        (
            registry,
            links,
            list(repos),
            list(sessions),
            list(terminals),
            list(missions)
        )
    )

    result["authority"] = "NONE"
    result["execution_authorized"] = False

    return result

def intervention_rows(
    registry,
    terminals=(),
    sessions=(),
    approvals=(),
    missions=(),
    governed=(),
    machines=(),
    seen=None,
    disks=()
):
    return invoke(
        "interventions",
        (
            registry,
            list(terminals),
            list(sessions),
            list(approvals),
            list(missions),
            list(governed),
            list(machines),
            dict(seen or {})
        ),
        disks=disks
    )

def collection_graph(rows):
    """One object, multiple classification relationships."""

    objects = {}
    relations = set()

    for row in rows:
        ref = row["observation_ref"]

        obj = objects.setdefault(
            ref,
            {
                "observation_ref": ref,
                "families": [],
                "observations": []
            }
        )

        obj["observations"].append(
            copy.deepcopy(row)
        )

        family = row.get("family")

        if family is not None:
            relations.add((ref, family))

            if family not in obj["families"]:
                obj["families"].append(family)

    return {
        "objects": list(objects.values()),
        "relations": [
            {
                "object_ref": ref,
                "family": family
            }
            for ref, family in sorted(relations)
        ],
        "source_rows": len(rows),
        "unique_objects": len(objects),
        "classification_relations": len(relations),
        "source_observations_preserved": sum(
            len(x["observations"])
            for x in objects.values()
        ) == len(rows)
    }

def match_associations(
    associations,
    session_rows,
    collection_rows,
    repository_row
):
    """Match observations without granting host access."""

    observations = {}

    def add(kind, ref, row):
        if not isinstance(ref, str) or not ref:
            return

        digest = hashlib.sha256(
            (kind + "\0" + ref).encode("utf-8")
        ).hexdigest()

        observations.setdefault(
            (kind, digest),
            []
        ).append(copy.deepcopy(row))

    for row in session_rows:
        add(
            "SESSION",
            row.get("observation_ref"),
            row
        )

    for row in collection_rows:
        add(
            "COLLECTION",
            row.get("observation_ref"),
            row
        )

    if repository_row:
        add(
            "REPOSITORY",
            repository_row.get("repository_ref"),
            repository_row
        )

    result = []

    for association in associations:
        if association["status"] != "DECLARED":
            continue

        key = (
            association["kind"],
            association["resource_ref"]
        )

        matches = observations.get(key, [])

        result.append({
            "binding_ref": association["id"],
            "cid": association["cid"],
            "kind": association["kind"],
            "status": (
                "OBSERVATION_MATCHED"
                if matches
                else "OBSERVATION_NOT_MATCHED"
            ),
            "observations": copy.deepcopy(matches),
            "external_identity_authenticated": False,
            "host_read_authorized": False,
            "authority": "NONE"
        })

    return result

def local_composition(associations=()):
    """Host-side consumer only; no service registration."""

    sessions = L.sessions()
    collections = L.collections()
    repo = L.repository()
    adapters = L.adapters()

    return {
        **L.boundary(),
        "sessions": sessions,
        "collections": collection_graph(
            collections["items"]
        ),
        "repository": repo,
        "adapters": adapters,
        "work_association_matches": match_associations(
            associations,
            sessions["items"],
            collections["items"],
            repo["repository"]
        )
    }

def native_intervention_projection(e):
    """Read actual LOT06 states without inventing KX108 verdicts."""

    version, doc = Continuity(e).snapshot()
    operations = doc["lot06"]["operations"]

    rows = []

    for key, op in operations.items():
        state = op.get("state", op.get("status"))

        if state not in {
            "FAILED",
            "INTERRUPTED",
            "UNKNOWN"
        }:
            continue

        rows.append({
            "id": key,
            "kind": "NATIVE_OPERATION_REVIEW",
            "state": state,
            "source": "LOT06_NATIVE_REGISTRY",
            "run_ref": op.get("run"),
            "authority": "NONE",
            "automatic_replay": False
        })

    return {
        "version": version,
        "items": rows,
        "authority": "NONE",
        "execution_authorized": False
    }
'''

TEST = r'''
import json
import hashlib
import time
from unittest.mock import patch

import obsidia_p1_canonical_runtime_v1
import obsidia_p1_client_service_v1 as S

from p1_heritage_integration import (
    native_workstation_composed as C,
    native_workstation_local as L,
    native_workstation_inventory as NI,
    native20_inventory_full_engine as E
)

checks = []

def ck(name, ok):
    checks.append({
        "name": name,
        "pass": bool(ok)
    })
    print("PASS", name) if ok else print("FAIL", name)
    assert ok, name

ck("canonical_count", len(S.OPERATIONS) == 155)

for op, handler in NI.REPLACE.items():
    if handler is NI.host_hold:
        ck(
            "service_boundary_" + op,
            S.OPERATIONS[op][0] is handler
        )

adapters = L.adapters()

ck("adapter_count", len(adapters["items"]) == 5)

for row in adapters["items"]:
    ck(
        "adapter_identity_" + row["id"],
        row["id"] in {
            "agent-claude",
            "agent-codex-parallel",
            "agent-agy",
            "agent-hermes",
            "agent-python-local"
        }
    )

    ck(
        "adapter_state_" + row["id"],
        row["state"] in {
            "INSTALLE",
            "INTROUVABLE"
        }
    )

    ck(
        "adapter_no_mandate_" + row["id"],
        row["mandate"] == "NOT_ESTABLISHED"
    )

ck(
    "python_interpreter_observed",
    next(
        x for x in adapters["items"]
        if x["id"] == "agent-python-local"
    )["state"] == "INSTALLE"
)

collections = L.collections()

graph = C.collection_graph(
    collections["items"]
)

ck(
    "all_collection_rows_preserved",
    graph["source_observations_preserved"]
)

ck(
    "all_collection_relations_preserved",
    graph["classification_relations"]
    == len({
        (x["observation_ref"], x["family"])
        for x in collections["items"]
        if x["family"] is not None
    })
)

multi = C.collection_graph([
    {
        "observation_ref": "x",
        "family": "brody"
    },
    {
        "observation_ref": "x",
        "family": "physique"
    }
])

ck("one_object_two_families", multi["unique_objects"] == 1)
ck("two_relations", multi["classification_relations"] == 2)
ck("two_observations", multi["source_rows"] == 2)

registry = C.RegistryView(
    projects=[
        {
            "project_id": "LAB-A",
            "name": "Brody"
        },
        {
            "project_id": "LAB-B",
            "name": "P1"
        }
    ],
    mcp=[
        {
            "server_id": "mcp-lab",
            "name": "MCP lab",
            "environment": "FOUNDER",
            "status": "ERROR"
        }
    ],
    api=[
        {
            "service_id": "api-lab",
            "name": "API lab"
        }
    ],
    ecosystem=[
        {
            "item_id": "tool-lab",
            "name": "Tool lab"
        }
    ]
)

resources = C.resource_rows(
    registry,
    native=[
        {
            "id": "native-lab",
            "name": "Native lab",
            "usable_in_p1": True,
            "status": "LAB"
        }
    ],
    sessions=[
        {
            "tool": "claude",
            "model": "model-lab"
        }
    ],
    machines=[
        {
            "id": "machine-lab",
            "name": "Machine lab",
            "local": True,
            "available": True
        }
    ],
    executable_presence={
        "python": True,
        "claude": True
    },
    models=[
        {
            "name": "local-model-lab"
        }
    ],
    skills=[
        {
            "id": "skill:lab",
            "name": "Skill lab",
            "provider": "Lab",
            "description": "",
            "location": ""
        }
    ],
    hooks=[
        {
            "id": "hook:lab",
            "name": "Hook lab",
            "provider": "Lab",
            "description": "",
            "location": ""
        }
    ]
)

by_id = {x["id"]: x for x in resources}

for ref in (
    "cli:python",
    "model:remote:model-lab",
    "model:ollama:local-model-lab",
    "mcp:mcp-lab",
    "api:api-lab",
    "declared:tool-lab",
    "native:native-lab",
    "machine:machine-lab",
    "skill:lab",
    "hook:lab"
):
    ck("historical_resource_" + ref, ref in by_id)

ck(
    "unknown_not_false",
    all(
        x["available"] is None
        for x in resources
        if x["id"].startswith("cli:")
        and x["provenance"] == "NOT_OBSERVED"
    )
)

ck(
    "resources_no_allocation",
    all(
        x["allocation_authority"] == "NONE"
        and not x["execution_authorized"]
        for x in resources
    )
)

projects = C.project_rows(
    registry,
    {
        "LAB-A": {
            "repos": ["C:\\Lab\\Brody"]
        },
        "LAB-B": {
            "repos": ["C:\\Lab\\P1"]
        }
    },
    repos=[
        {
            "path": "C:\\Lab\\Brody",
            "observable": True
        },
        {
            "path": "C:\\Lab\\P1",
            "observable": True
        },
        {
            "path": "C:\\Lab\\Loose",
            "observable": True
        }
    ],
    sessions=[
        {
            "id": "session-a",
            "cwd": "C:\\Lab\\Brody",
            "live": True,
            "updated_at": 1
        },
        {
            "id": "session-b",
            "cwd": "C:\\Lab\\P1",
            "live": False,
            "updated_at": 2
        }
    ],
    missions=[
        {
            "project_id": "LAB-A"
        }
    ]
)

pa, pb = projects["items"]

ck("historical_projects", len(projects["items"]) == 2)
ck("project_a_session", pa["sessions"] == 1)
ck("project_b_session", pb["sessions"] == 1)
ck("project_a_active", pa["active"] == 1)
ck("project_b_inactive", pb["active"] == 0)
ck("project_a_mission", pa["missions"] == 1)
ck("unattached_repo_preserved", len(projects["unattached_repos"]) == 1)

now = time.time()

interventions = C.intervention_rows(
    registry,
    terminals=[
        {
            "id": "terminal-lab",
            "title": "Terminal lab",
            "label": "Claude",
            "state": "FAILED",
            "ended_at": now,
            "exit_code": 1,
            "alive": False
        }
    ],
    approvals=[
        {
            "id": "approval-lab",
            "status": "PENDING",
            "subject": "Lab approval"
        }
    ],
    missions=[
        {
            "id": "mission-lab",
            "status": "REVIEW",
            "title": "Lab mission"
        }
    ],
    governed=[
        {
            "id": "governed-lab",
            "decision": "HOLD"
        }
    ],
    machines=[
        {
            "id": "remote-lab",
            "name": "Remote lab",
            "local": False,
            "available": False
        }
    ],
    disks=[
        {
            "observable": True,
            "kind": "fixed",
            "percent": 96,
            "mount": "LAB:"
        }
    ]
)

kinds = {x["kind"] for x in interventions}

for kind in (
    "ECHEC_SESSION",
    "APPROBATION",
    "MISSION_A_CONTROLER",
    "OPERATION_HOLD",
    "CONNEXION",
    "MACHINE_INDISPONIBLE",
    "STOCKAGE"
):
    ck("historical_intervention_" + kind, kind in kinds)

ck(
    "hold_not_failure",
    next(
        x for x in interventions
        if x["kind"] == "OPERATION_HOLD"
    )["level"] == "info"
)

def binding(kind, ref, status="DECLARED"):
    return {
        "id": "binding-" + kind.lower(),
        "cid": "LAB-A",
        "kind": kind,
        "status": status,
        "resource_ref": hashlib.sha256(
            (kind + "\0" + ref).encode("utf-8")
        ).hexdigest()
    }

sessions = L.sessions()

ck("real_sessions_available", bool(sessions["items"]))

session = sessions["items"][0]

repo = L.repository()["repository"]

ck("real_repository_available", repo["observable"])

bindings = [
    binding(
        "SESSION",
        session["observation_ref"]
    ),
    binding(
        "REPOSITORY",
        repo["repository_ref"]
    )
]

if collections["items"]:
    bindings.append(
        binding(
            "COLLECTION",
            collections["items"][0]["observation_ref"]
        )
    )

matches = C.match_associations(
    bindings,
    sessions["items"],
    collections["items"],
    repo
)

ck(
    "real_observation_matching",
    len(matches) == len(bindings)
    and all(
        x["status"] == "OBSERVATION_MATCHED"
        for x in matches
    )
)

ck(
    "matching_no_authority",
    all(
        not x["host_read_authorized"]
        and not x["external_identity_authenticated"]
        for x in matches
    )
)

revoked = dict(bindings[0], status="REVOKED")

ck(
    "revoked_binding_not_consumed",
    C.match_associations(
        [revoked],
        sessions["items"],
        collections["items"],
        repo
    ) == []
)

unmatched = binding("SESSION", "nonexistent")

ck(
    "missing_observation_not_invented",
    C.match_associations(
        [unmatched],
        sessions["items"],
        collections["items"],
        repo
    )[0]["status"] == "OBSERVATION_NOT_MATCHED"
)

print(
    "QUALIFICATION_JSON="
    + json.dumps(checks)
)

print(
    "METRICS_JSON="
    + json.dumps({
        "observed_sessions": sessions["total"],
        "collection_rows": graph["source_rows"],
        "unique_collections": graph["unique_objects"],
        "classification_relations": graph["classification_relations"],
        "adapters_valid_state": len(adapters["items"]),
        "historical_resource_rows_lab": len(resources),
        "historical_project_rows_lab": len(projects["items"]),
        "historical_intervention_rows_lab": len(interventions),
        "real_observation_matches": len(matches),
        "canonical_operations": 155,
        "host_service_operations_held": 6
    })
)
'''

def main():
    ck(
        "disk_reserve",
        shutil.disk_usage(T).free > 4 * 1024**3
    )

    fingerprints = {}

    for phase in (
        "E", "F", "G", "H",
        "I", "J", "K", "L"
    ):
        previous = load(
            ROOT / f"REPORTS/NATIVE20{phase}.json"
        )

        ck(
            "baseline_native20" + phase,
            previous["status"] == "PASS"
        )

        fingerprints.update(
            previous["installed_files"]
        )

    for name, expected in fingerprints.items():
        path = Path(name)

        ck(
            "integrity_" + path.name,
            sha(path.read_bytes()) == expected
        )

    ck("new_engine_absent", not ENGINE.exists())
    ck("new_module_absent", not MODULE.exists())
    ck("backup_absent", not BACKUP.exists())

    contracts_path = (
        ROOT / "CHECKPOINTS"
        / "NATIVE20_INTEGRATION_CONTRACTS.json"
    )

    contracts = load(contracts_path)

    candidates = [
        x for x in contracts["historical_modules"]
        if x["path"].replace("\\", "/").endswith(
            "/inventory.py"
        )
    ]

    ck(
        "historical_inventory_unique",
        len(candidates) == 1
    )

    historical = candidates[0]["source"]
    tree = ast.parse(historical)

    names = {
        "resources",
        "projects",
        "interventions",
        "inside"
    }

    definitions = [
        node for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name in names
    ]

    ck(
        "historical_functions_complete",
        {x.name for x in definitions} == names
    )

    constants = []

    for node in tree.body:
        if isinstance(node, ast.Assign):
            targets = node.targets
        elif isinstance(node, ast.AnnAssign):
            targets = [node.target]
        else:
            continue

        if any(
            isinstance(t, ast.Name)
            and t.id in {
                "CLIS",
                "AGENT_SUPPORT"
            }
            for t in targets
        ):
            constants.append(node)

    ck(
        "historical_constants_complete",
        len(constants) == 2
    )

    engine = (
        "from __future__ import annotations\n"
        "import os, json, time, shutil\n"
        "from pathlib import Path\n"
        "from typing import Any\n"
        "from . import native20_agents_engine as agents\n"
        + "\n\n".join(
            ast.get_source_segment(
                historical,
                node
            )
            for node in constants + definitions
        )
        + "\n"
    )

    recovered_tree = ast.parse(engine)

    recovered = {
        x.name: ast.dump(
            x,
            include_attributes=False
        )
        for x in recovered_tree.body
        if isinstance(x, ast.FunctionDef)
    }

    for node in definitions:
        ck(
            "exact_ast_" + node.name,
            recovered[node.name] == ast.dump(
                node,
                include_attributes=False
            )
        )

    original = LOCAL.read_bytes()

    local = original.decode("utf-8")

    old = '[{"id": x} for x in ids]'
    new = '[{"id": x, "agent_id": x} for x in ids]'

    ck(
        "adapter_fix_unique_anchor",
        local.count(old) == 1
    )

    local = local.replace(old, new)

    updates = {
        LOCAL: local.encode("utf-8"),
        ENGINE: engine.encode("utf-8"),
        MODULE: SOURCE.encode("utf-8")
    }

    for path, raw in updates.items():
        compile(raw, str(path), "exec")

    ck("candidate_compilation", True)

    save(
        BACKUP,
        {
            "path": str(LOCAL),
            "sha256": sha(original),
            "source_hex": original.hex(),
            "new_files": [
                str(ENGINE),
                str(MODULE)
            ]
        }
    )

    for path, raw in updates.items():
        changed[path] = (
            path.read_bytes()
            if path.exists()
            else None
        )

        atomic(path, raw)

    result = subprocess.run(
        [
            sys.executable,
            "-B",
            "-c",
            TEST
        ],
        cwd=T,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
        env={
            **os.environ,
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONIOENCODING": "utf-8"
        }
    )

    for line in result.stdout.splitlines():
        if line.startswith((
            "PASS ",
            "FAIL ",
            "QUALIFICATION_JSON=",
            "METRICS_JSON="
        )):
            print(line)

    if result.returncode:
        print(result.stderr[-4000:])

    ck(
        "functional_exit",
        result.returncode == 0
    )

    functional = json.loads(
        next(
            line.split("=", 1)[1]
            for line in result.stdout.splitlines()
            if line.startswith(
                "QUALIFICATION_JSON="
            )
        )
    )

    metrics = json.loads(
        next(
            line.split("=", 1)[1]
            for line in result.stdout.splitlines()
            if line.startswith(
                "METRICS_JSON="
            )
        )
    )

    ck(
        "functional_all_pass",
        bool(functional)
        and all(
            x["pass"] for x in functional
        )
    )

    for name, expected in fingerprints.items():
        path = Path(name)

        if path != LOCAL:
            ck(
                "preserved_" + path.name,
                sha(path.read_bytes()) == expected
            )

    report["functional_checks"] = functional
    report["metrics"] = metrics

    report["installed_files"] = {
        str(path): sha(path.read_bytes())
        for path in updates
    }

    report["historical_source_sha256"] = sha(
        historical.encode("utf-8")
    )

    report["frontiers"] = {
        "adapter_projection":
            "CORRECTED_AND_QUALIFIED",
        "multiple_classifications":
            "PRESERVED",
        "historical_inventory_functions":
            "EXACT_AST_RECOVERED",
        "historical_resources":
            "CONTROLLED_INPUT_LAB",
        "historical_projects":
            "CONTROLLED_INPUT_LAB",
        "historical_interventions":
            "CONTROLLED_INPUT_LAB_NONEMPTY",
        "real_observation_matching":
            "QUALIFIED_WITH_LAB_BINDINGS",
        "persistent_binding_consumer":
            "OPEN",
        "native_lot06_nonempty_interventions":
            "OPEN",
        "canonical_inventory_consumption":
            "OPEN",
        "host_service_observers":
            "HOLD",
        "external_identity":
            "NOT_AUTHENTICATED",
        "c1_c2_global_closure": False
    }

    report["status"] = "PASS"

try:
    main()

except Exception as exc:
    report["error"] = str(exc)
    traceback.print_exc()

    for path, old in reversed(
        list(changed.items())
    ):
        if old is None:
            path.unlink(missing_ok=True)
        else:
            atomic(path, old)

    if changed:
        report["rollback"] = "PERFORMED"

finally:
    report["passed"] = sum(
        x["pass"] for x in report["checks"]
    )

    report["total"] = len(report["checks"])

    report["runtime_mutation"] = (
        report["status"] == "PASS"
        and bool(changed)
    )

    report["canonical_registration_mutated"] = False
    report["kx108_mutation"] = False
    report["frontend_mutation"] = False

    save(REPORT, report)

    print("STATUS=", report["status"])

    print(
        "INSTALLER_CHECKS=",
        report["passed"],
        "/",
        report["total"]
    )

    print(
        "FUNCTIONAL_CHECKS=",
        len(
            report.get("functional_checks", [])
        )
    )

    print(
        "METRICS=",
        json.dumps(
            report.get("metrics", {})
        )
    )

    print(
        "RUNTIME_MUTATION=",
        report["runtime_mutation"]
    )

    print("RELEASE=HOLD")

sys.exit(
    0 if report["status"] == "PASS" else 1
)
