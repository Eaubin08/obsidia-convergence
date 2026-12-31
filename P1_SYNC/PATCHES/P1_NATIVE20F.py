import ast
import sys
import os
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
CP = ROOT / "CHECKPOINTS"

REPORT = ROOT / "REPORTS/NATIVE20F.json"
BACKUP = CP / "NATIVE20F_BEFORE.json"

PKG = T / "p1_heritage_integration"
RT = T / "obsidia_p1_canonical_runtime_v1.py"

AGENTS = PKG / "native20_agents_engine.py"
INVENTORY = PKG / "native20_inventory_engine.py"
BRIDGE = PKG / "native_workstation_agents.py"

report = {
    "schema": "p1/native20f/1",
    "status": "HOLD",
    "checks": [],
    "release": "HOLD",
    "authority": "NONE",
    "execution_authorized": False,
    "kx108_mutation": False,
    "frontend_mutation": False,
}

changed = {}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def load(path):
    return json.loads(
        path.read_text(encoding="utf-8-sig")
    )

def check(name, ok):
    report["checks"].append({
        "name": name,
        "pass": bool(ok)
    })
    print("PASS" if ok else "FAIL", name)
    if not ok:
        raise AssertionError(name)

def atomic(path, data):
    fd, tmp = tempfile.mkstemp(
        prefix=".native20f-",
        dir=path.parent
    )
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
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
            indent=2,
            ensure_ascii=False
        ).encode("utf-8")
    )

def install(path, data):
    changed[path] = (
        path.read_bytes()
        if path.exists() else None
    )
    atomic(path, data)

def rollback():
    for path, old in reversed(
        list(changed.items())
    ):
        if old is None:
            path.unlink(missing_ok=True)
        else:
            atomic(path, old)

BRIDGE_SOURCE = r'''
"""Read-only workstation consumers; native continuity remains sovereign."""

import hashlib
import json
import math
import time

from obsidia_p1_client_service_v1 import Refus

import obsidia_p1_resource_holders_v1 as H

from . import native20_agents_engine as A
from . import native20_inventory_engine as I
from .native_transaction import Continuity
from .native_operations import sid

TOOLS = {"claude", "codex", "agy"}

def digest(value):
    return hashlib.sha256(
        json.dumps(
            value,
            sort_keys=True,
            ensure_ascii=True,
            allow_nan=False,
            separators=(",", ":")
        ).encode()
    ).hexdigest()

def require(ok, code):
    if not ok:
        raise Refus(code, 409)

def safe_time(value):
    if (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
        and value >= 0
    ):
        return value
    return None

def identity(tool, native_id):
    require(tool in TOOLS, "AGENT_TOOL_UNKNOWN")
    require(
        isinstance(native_id, str)
        and 0 < len(native_id) <= 512,
        "AGENT_SESSION_INVALID"
    )
    return digest({
        "tool": tool,
        "native_id": native_id,
        "host": H.poste()
    })

def project_card(card):
    tool = card.get("tool")
    native_id = card.get("id")

    return {
        "observation_ref": identity(
            tool, native_id
        ),
        "tool": tool,
        "updated_at": safe_time(
            card.get("updated_at")
        ),
        "source": "HISTORICAL_AGENT_ENGINE",
        "identity_status": "OBSERVED_NOT_AUTHENTICATED",
        "native_session_binding": "NOT_ESTABLISHED",
        "active_execution": "NOT_ESTABLISHED",
        "authority": "NONE",
    }

def cards():
    out = {}
    raw = A.list_sessions()

    require(
        isinstance(raw, list),
        "AGENT_OBSERVATION_INVALID"
    )

    for card in raw:
        if not isinstance(card, dict):
            continue

        if card.get("tool") not in TOOLS:
            continue

        if not isinstance(card.get("id"), str):
            continue

        if not 0 < len(card["id"]) <= 512:
            continue

        row = project_card(card)
        ref = row["observation_ref"]

        previous = out.get(ref)

        if (
            previous is None
            or (row["updated_at"] or 0)
            > (previous["updated_at"] or 0)
        ):
            out[ref] = row

    return sorted(
        out.values(),
        key=lambda x: (
            -(x["updated_at"] or 0),
            x["observation_ref"]
        )
    )

def observe(s, q, e):
    rows = cards()

    return {
        "scope": "LOCAL_HOST",
        "observed_at": time.time(),
        "total": len(rows),
        "sessions": rows[:200],
        "truncated": len(rows) > 200,
        "absence_means_inactive": False,
        "authority": "NONE",
        "execution_authorized": False,
        "release": "HOLD",
    }

def session_context(s, q, e):
    version, state = Continuity(e).snapshot()

    lot = state["lot05"]
    native = lot.get("sessions", {})

    require(
        isinstance(native, dict),
        "NATIVE_SESSION_SCHEMA_UNKNOWN"
    )

    current = sid(q)

    return {
        "continuity_version": version,
        "native_session_ref": current,
        "native_session_declared": current in native,
        "native_sessions_count": len(native),
        "observations": observe(s, q, e),
        "automatic_identity_merge": False,
        "automatic_registration": False,
        "automatic_worksite_selection": False,
        "authority": "NONE",
        "release": "HOLD",
    }

def inventory(s, q, e):
    native = H.etat(s, q, e)
    rows = cards()

    # Native Resources remains the sole capacity owner.
    # Historical observations are not declarations.
    counts = {
        tool: sum(
            x["tool"] == tool
            for x in rows
        )
        for tool in sorted(TOOLS)
    }

    return {
        "native_resources": native,
        "observed_agent_sessions": counts,
        "observed_agent_sessions_total": len(rows),
        "observation_is_capacity": False,
        "observation_is_mandate": False,
        "allocation_authority": "NONE",
        "execution_authorized": False,
        "release": "HOLD",
    }

def collections(s, q, e, declared):
    require(
        isinstance(declared, list)
        and len(declared) <= 100,
        "COLLECTIONS_INVALID"
    )

    require(
        all(isinstance(x, dict) for x in declared),
        "COLLECTIONS_INVALID"
    )

    # Historical collection classification is advisory.
    result = I.collections(declared)

    return {
        "collections": result,
        "source": "HISTORICAL_INVENTORY_ENGINE",
        "persisted": False,
        "authority": "NONE",
        "release": "HOLD",
    }

OPS = {
    "patrimoine.agents.observer": (
        observe, "ORGANISER", (), ()
    ),
    "patrimoine.agents.continuite": (
        session_context, "ORGANISER", (), ()
    ),
    "ressource.inventaire.local": (
        inventory, "ORGANISER", (), ()
    ),
    "patrimoine.collections.proposer": (
        collections, "ORGANISER",
        ("declared",), ()
    ),
}
'''

SUFFIX = b'''

# NATIVE20F historical agents and inventory
from p1_heritage_integration.native_workstation_agents import OPS as _NATIVE20F_OPS
if set(_NATIVE20F_OPS) & set(S.OPERATIONS):
    raise RuntimeError("NATIVE20F_COLLISION")
RUNTIME_OPERATIONS.update(_NATIVE20F_OPS)
enregistrer_operations_canoniques()
'''

TEST = r'''
import sys
import json
import tempfile
import hashlib
from pathlib import Path

sys.dont_write_bytecode = True

import obsidia_p1_canonical_runtime_v1
import obsidia_p1_client_service_v1 as S
import obsidia_p1_resource_holders_v1 as H

from p1_heritage_integration import (
    native_workstation_agents as W
)

from p1_heritage_integration.native_transaction import (
    Continuity
)

checks = []

def ck(name, ok):
    checks.append({
        "name": name,
        "pass": bool(ok)
    })
    print("PASS" if ok else "FAIL", name)
    assert ok, name

for name in (
    "_claude", "_codex", "_agy",
    "list_sessions", "session_log",
    "usage", "digest", "subagents",
    "discover_native_id", "redact"
):
    ck(
        "historical_agent_" + name,
        callable(getattr(W.A, name))
    )

for name in (
    "collections", "inside",
    "observed_adapters"
):
    ck(
        "historical_inventory_" + name,
        callable(getattr(W.I, name))
    )

ck(
    "native_resources_owner",
    H.OPERATIONS["ressource.etat"][0]
    is H.etat
)

ck(
    "canonical_operation_count",
    len(S.OPERATIONS) == 141
)

for op in W.OPS:
    ck(
        "registered_" + op,
        op in S.OPERATIONS
    )

# Controlled fixtures qualify the bridge without
# pretending to be observed production sessions.
fixtures = [
    {
        "tool": "claude",
        "id": "test-claude-001",
        "updated_at": 100,
        "title": "PRIVATE_TEST_TITLE",
        "objective": "PRIVATE_TEST_OBJECTIVE",
        "cwd": "PRIVATE_TEST_PATH",
    },
    {
        "tool": "claude",
        "id": "test-claude-001",
        "updated_at": 200,
    },
    {
        "tool": "codex",
        "id": "test-codex-001",
        "updated_at": 150,
    },
    {
        "tool": "agy",
        "id": "test-agy-001",
        "updated_at": 120,
    },
    {
        "tool": "unknown",
        "id": "test-unknown-001",
    }
]

original = W.A.list_sessions

try:
    W.A.list_sessions = lambda: fixtures

    rows = W.cards()

    ck("fixture_deduplication", len(rows) == 3)

    # Qualify the recovered historical inventory functions.
    with tempfile.TemporaryDirectory(
        prefix="p1-native20f-inventory-"
    ) as directory:

        home = Path(directory)
        desktop = home / "Desktop"
        desktop.mkdir()

        declared = home / "declared"
        declared.mkdir()

        old_home = W.I.HOME

        try:
            W.I.HOME = home

            collections = W.I.collections([
                {
                    "id": "test-declared",
                    "path": str(declared)
                }
            ])

            ck(
                "historical_collection_declared",
                any(
                    x.get("id") == "test-declared"
                    and x.get("exists") is True
                    for x in collections
                )
            )

            ck(
                "historical_collection_discovery",
                isinstance(W.I.collections([]), list)
            )

            ck(
                "historical_inside_exact",
                W.I.inside(
                    str(declared),
                    str(declared)
                )
            )

            ck(
                "historical_inside_nested",
                W.I.inside(
                    str(declared / "child"),
                    str(declared)
                )
            )

            ck(
                "historical_inside_outside",
                not W.I.inside(
                    str(home / "other"),
                    str(declared)
                )
            )

        finally:
            W.I.HOME = old_home

    adapters = W.I.observed_adapters([
        {"agent_id": "agent-claude"},
        {"agent_id": "agent-codex-parallel"},
        {"agent_id": "agent-agy"},
        {"agent_id": "agent-python-local"},
    ])

    ck(
        "historical_adapter_observation",
        len(adapters) == 4
    )

    ck(
        "historical_adapter_agent_dependency",
        adapters[0]["observed_sessions"] == 2
        and adapters[1]["observed_sessions"] == 1
        and adapters[2]["observed_sessions"] == 1
    )

    ck(
        "historical_adapter_no_mandate",
        all(
            x["mandate_provenance"] == "NON_DECLARE"
            and not x["lifecycle"]["habilite"]
            for x in adapters[:3]
        )
    )

    ck(
        "latest_observation_preserved",
        rows[0]["updated_at"] == 200
    )

    ck(
        "unknown_agent_rejected",
        all(x["tool"] in W.TOOLS for x in rows)
    )

    ck(
        "private_fields_not_exported",
        "PRIVATE_TEST" not in json.dumps(rows)
    )

    ck(
        "raw_native_id_not_exported",
        "test-claude-001" not in json.dumps(rows)
    )

    ck(
        "observed_not_authenticated",
        all(
            x["identity_status"]
            == "OBSERVED_NOT_AUTHENTICATED"
            for x in rows
        )
    )

    ck(
        "observed_not_bound",
        all(
            x["native_session_binding"]
            == "NOT_ESTABLISHED"
            for x in rows
        )
    )

    ck(
        "cross_tool_identity_distinct",
        W.identity("claude", "same-id")
        != W.identity("codex", "same-id")
    )

    ck(
        "stable_observation_identity",
        W.identity("claude", "same-id")
        == W.identity("claude", "same-id")
    )

    ck(
        "invalid_time_not_fabricated",
        W.safe_time(float("nan")) is None
        and W.safe_time(True) is None
    )

    with tempfile.TemporaryDirectory(
        prefix="p1-native20f-"
    ) as db:

        svc = S.Service(Path(db))

        try:
            org = "org:native20f"

            svc.inscrire(
                org,
                "principal:a",
                "actor:a",
                ["LIRE", "ORGANISER", "PILOTER"]
            )

            svc.inscrire(
                org,
                "principal:b",
                "actor:b",
                ["LIRE"]
            )

            a = svc.operateur(org, "actor:a")
            b = svc.operateur(org, "actor:b")

            # NATIVE20F_FIX01: establish the native organization.
            import obsidia_p1_service_lab_v1 as L

            L.etablir(svc, org)

            svc.fixer_quotas(
                org,
                requetes_par_minute=100000,
                missions_ouvertes=100,
                executions_par_heure=100000
            )

            e = svc.espace(org, "actor:a")

            ck(
                "native_organization_initialized",
                svc._org(e)["corps"]["organisation"]
                is not None
            )

            def call(q, op, **args):
                return svc.appeler(
                    q, op, args
                )["resultat"]

            def denied(q, op, **args):
                try:
                    call(q, op, **args)
                except S.Refus:
                    return True
                return False

            before = Continuity(e).snapshot()

            result = call(
                a, "patrimoine.agents.observer"
            )

            ck(
                "native_agent_observation",
                result["total"] == 3
            )

            ck(
                "agent_observation_no_authority",
                result["authority"] == "NONE"
                and not result["execution_authorized"]
            )

            ck(
                "reader_agent_observation_refused",
                denied(
                    b,
                    "patrimoine.agents.observer"
                )
            )

            ctx = call(
                a, "patrimoine.agents.continuite"
            )

            ck(
                "native_continuity_consumed",
                ctx["continuity_version"] == before[0]
            )

            ck(
                "no_automatic_identity_merge",
                not ctx["automatic_identity_merge"]
                and not ctx["automatic_registration"]
            )

            ck(
                "no_automatic_worksite_selection",
                not ctx["automatic_worksite_selection"]
            )

            ck(
                "continuity_observation_nonmutating",
                Continuity(e).snapshot() == before
            )

            call(
                a,
                "patrimoine.session.declarer",
                expected=before[0]
            )

            declared = Continuity(e).snapshot()

            ctx = call(
                a, "patrimoine.agents.continuite"
            )

            ck(
                "declared_native_session_visible",
                ctx["native_session_declared"]
            )

            ck(
                "declared_and_observed_distinct",
                ctx["observations"]["total"] == 3
                and ctx["native_sessions_count"] >= 1
            )

            ck(
                "native_session_preserved",
                Continuity(e).snapshot() == declared
            )

            native = call(a, "ressource.etat")

            result = call(
                a, "ressource.inventaire.local"
            )

            ck(
                "native_resource_inventory_consumed",
                result["native_resources"]["ressources"]
                == native["ressources"]
            )

            ck(
                "agent_counts_by_tool",
                result["observed_agent_sessions"]
                == {
                    "agy": 1,
                    "claude": 1,
                    "codex": 1
                }
            )

            ck(
                "inventory_no_capacity_injection",
                not result["observation_is_capacity"]
                and not result["observation_is_mandate"]
            )

            ck(
                "inventory_no_allocation",
                result["allocation_authority"] == "NONE"
                and not result["execution_authorized"]
            )

            ck(
                "reader_inventory_refused",
                denied(
                    b,
                    "ressource.inventaire.local"
                )
            )

            collections = call(
                a,
                "patrimoine.collections.proposer",
                declared=[]
            )

            ck(
                "historical_collections_consumed",
                isinstance(
                    collections["collections"], list
                )
                and not collections["persisted"]
            )

            ck(
                "malformed_collection_refused",
                denied(
                    a,
                    "patrimoine.collections.proposer",
                    declared="invalid"
                )
            )

            ck(
                "all_observations_nonmutating",
                Continuity(e).snapshot() == declared
            )

        finally:
            svc.fermer()

finally:
    W.A.list_sessions = original

# Real historical discovery, without exporting logs.
real = W.cards()

ck(
    "real_agent_discovery_completed",
    isinstance(real, list)
)

ck(
    "real_observations_non_authoritative",
    all(
        x["authority"] == "NONE"
        and x["active_execution"] == "NOT_ESTABLISHED"
        for x in real
    )
)

counts = {
    tool: sum(
        x["tool"] == tool
        for x in real
    )
    for tool in sorted(W.TOOLS)
}

print(
    "OBSERVATION_COUNTS="
    + json.dumps(counts)
)

print(
    "QUALIFICATION_JSON="
    + json.dumps(checks)
)
'''

def main():
    check(
        "disk_reserve",
        shutil.disk_usage(T).free > 4 * 1024**3
    )

    previous = load(
        ROOT / "REPORTS/NATIVE20E.json"
    )

    check(
        "native20e_pass",
        previous["status"] == "PASS"
    )

    # Reuse the qualified installation fingerprint.
    fingerprints = previous["installed_files"]

    check(
        "native20e_fingerprint_schema",
        isinstance(fingerprints, dict)
    )

    for name, expected in fingerprints.items():
        path = Path(name)

        check(
            "qualified_source_" + path.name,
            path.is_file()
            and sha(path.read_bytes()) == expected
        )

    check(
        "installation_paths_free",
        all(
            not x.exists()
            for x in (AGENTS, INVENTORY, BRIDGE)
        )
    )

    check(
        "registration_not_already_installed",
        b"NATIVE20F historical agents"
        not in RT.read_bytes()
    )

    manifest = load(
        ROOT / "RESTORATION/NATIVE20CD/MANIFEST.json"
    )

    restored = {}

    for row in manifest:
        path = SYNC / row["restored_path"]
        data = path.read_bytes()

        check(
            "historical_integrity_" + path.name,
            sha(data) == row["source_sha256"]
        )

        restored[path.name] = data

    agent_bytes = restored["agents.py"]

    inventory_source = restored[
        "inventory.py"
    ].decode("utf-8-sig")

    inventory_tree = ast.parse(
        inventory_source
    )

    names = {
        "collections",
        "inside",
        "observed_adapters",
    }

    nodes = [
        n for n in inventory_tree.body
        if isinstance(n, ast.FunctionDef)
        and n.name in names
    ]

    check(
        "inventory_functions_recovered",
        {n.name for n in nodes} == names
    )

    inventory_bytes = (
        "from __future__ import annotations\n"
        "import os\n"
        "import re\n"
        "import json\n"
        "import shutil\n"
        "import time\n"
        "from pathlib import Path\n"
        "from typing import Any\n"
        "from . import native20_agents_engine as agents\n\n"
        + 'HOME = Path.home()\n'
        + 'HINTS = {"physique": re.compile(r"world.?physi|obsidia_worlds", re.I), "mathematiques": re.compile(r"lean|millennium|proof|scientific", re.I), "corpus": re.compile(r"corpus|historical|recovery|archives", re.I), "brody": re.compile(r"brody", re.I),\n         "memoire": re.compile(r"memory|m[ée]moire|cognitive", re.I), "surfaces": re.compile(r"studio|workbench|jarvis|jarjar|console", re.I)}\n\n'
        + "\n\n".join(
            ast.get_source_segment(
                inventory_source, n
            )
            for n in nodes
        )
        + "\n"
    ).encode("utf-8")

    original_rt = RT.read_bytes()

    candidates = {
        AGENTS: agent_bytes,
        INVENTORY: inventory_bytes,
        BRIDGE: BRIDGE_SOURCE.encode("utf-8"),
        RT: original_rt + SUFFIX,
    }

    for path, data in candidates.items():
        compile(
            data,
            str(path),
            "exec",
            dont_inherit=True
        )

    check("all_candidates_compile", True)

    check(
        "backup_not_overwritten",
        not BACKUP.exists()
    )

    save(
        BACKUP,
        {
            "path": str(RT),
            "sha256": sha(original_rt),
            "source_hex": original_rt.hex(),
            "new_files": [
                str(AGENTS),
                str(INVENTORY),
                str(BRIDGE),
            ],
        }
    )

    for path, data in candidates.items():
        install(path, data)

    test = subprocess.run(
        [
            sys.executable,
            "-B",
            "-c",
            TEST
        ],
        cwd=T,
        env={
            **os.environ,
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONIOENCODING": "utf-8",
        },
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=240
    )

    # Do not publish arbitrary historical log content.
    for line in test.stdout.splitlines():
        if line.startswith((
            "PASS ",
            "FAIL ",
            "OBSERVATION_COUNTS=",
            "QUALIFICATION_JSON="
        )):
            print(line)

    if test.returncode != 0:
        print(
            "QUALIFICATION_SUBPROCESS_FAILED",
            test.returncode
        )
        print(test.stderr[-6000:])

    check(
        "functional_qualification_exit",
        test.returncode == 0
    )

    functional = json.loads(
        next(
            x.split("=", 1)[1]
            for x in test.stdout.splitlines()
            if x.startswith("QUALIFICATION_JSON=")
        )
    )

    counts = json.loads(
        next(
            x.split("=", 1)[1]
            for x in test.stdout.splitlines()
            if x.startswith("OBSERVATION_COUNTS=")
        )
    )

    report["functional_checks"] = functional

    check(
        "all_functional_checks_pass",
        bool(functional)
        and all(x["pass"] for x in functional)
    )

    check(
        "historical_agents_engine_exact",
        AGENTS.read_bytes() == agent_bytes
    )

    check(
        "canonical_runtime_append_only",
        RT.read_bytes() == original_rt + SUFFIX
    )

    for name, expected in fingerprints.items():
        path = Path(name)

        if path == RT:
            continue

        check(
            "previous_source_preserved_" + path.name,
            sha(path.read_bytes()) == expected
        )

    report["metrics"] = {
        "canonical_operations": 141,
        "new_registered_operations": 4,
        "native_producers": 17,
        "historical_agents_modules_installed": 1,
        "historical_inventory_functions_installed": 3,
        "functional_checks": len(functional),
        "observed_agent_session_counts": counts,
    }

    report["installed_files"] = {
        str(path): sha(path.read_bytes())
        for path in candidates
    }

    report["frontiers"] = {
        "agents_engine": "INSTALLED_EXACT",
        "agent_discovery": "CONNECTED",
        "agent_parser_fixture_qualification": "OPEN",
        "agent_log_content_consumption": "OPEN",
        "native_continuity_consultation": "CONNECTED",
        "observed_declared_identity_binding": "OPEN",
        "inventory_native_resources": "CONNECTED",
        "inventory_historical_functions": "PARTIAL",
        "inventory_external_dependencies": "OPEN",
        "routing_intent_guard": "OPEN",
        "independent_qualification": "OPEN",
    }

    report["status"] = "PASS"

try:
    main()

except Exception as exc:
    report["error"] = str(exc)
    traceback.print_exc()

    if changed:
        rollback()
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

    save(REPORT, report)

    print("STATUS=", report["status"])

    print(
        "INSTALLER_CHECKS=",
        report["passed"], "/", report["total"]
    )

    print(
        "FUNCTIONAL_CHECKS=",
        len(report.get("functional_checks", []))
    )

    print(
        "METRICS=",
        json.dumps(report.get("metrics", {}))
    )

    print(
        "RUNTIME_MUTATION=",
        report["runtime_mutation"]
    )

    print("RELEASE=HOLD")

sys.exit(
    0 if report["status"] == "PASS" else 1
)
