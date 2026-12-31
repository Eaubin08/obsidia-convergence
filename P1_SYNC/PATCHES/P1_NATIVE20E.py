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

REPORT = ROOT / "REPORTS" / "NATIVE20E.json"
BACKUP = CP / "NATIVE20E_BEFORE.json"

PKG = T / "p1_heritage_integration"
ENGINE = PKG / "native20_machine_engine.py"
ROUTER = PKG / "native20_router_engine.py"
BRIDGE = PKG / "native_workstation_resources.py"

RT = T / "obsidia_p1_canonical_runtime_v1.py"
HOLDER = T / "obsidia_p1_resource_holders_v1.py"

report = {
    "schema": "p1/native20e/1",
    "status": "HOLD",
    "checks": [],
    "release": "HOLD",
    "authority": "NONE",
    "kx108_mutation": False,
    "frontend_mutation": False,
    "execution_authorized": False,
}

changed = {}
installed = False

def sha(b):
    return hashlib.sha256(b).hexdigest()

def check(name, condition):
    report["checks"].append({
        "name": name,
        "pass": bool(condition),
    })
    print("PASS" if condition else "FAIL", name)
    if not condition:
        raise AssertionError(name)

def atomic(path, data):
    fd, tmp = tempfile.mkstemp(
        prefix=".native20e-",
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

def write(path, data):
    changed[path] = (
        path.read_bytes()
        if path.exists() else None
    )
    atomic(path, data)

def rollback():
    for path, before in reversed(
        list(changed.items())
    ):
        if before is None:
            path.unlink(missing_ok=True)
        else:
            atomic(path, before)

def load(path):
    return json.loads(
        path.read_text(encoding="utf-8-sig")
    )

def extract(source, names):
    tree = ast.parse(source)
    rows = [
        n for n in tree.body
        if isinstance(n, ast.FunctionDef)
        and n.name in names
    ]
    assert {n.name for n in rows} == set(names)
    return "\n\n".join(
        ast.get_source_segment(source, n)
        for n in rows
    ) + "\n"

BRIDGE_SOURCE = r'''
"""Historical workstation observations; native resource owner retained."""

import math
import time

import obsidia_p1_resource_holders_v1 as H

from . import native20_machine_engine as M
from . import native20_router_engine as R

ORIGINAL_MEASURE = H.mesurer

def _number(value, low=0, high=None):
    if isinstance(value, bool):
        return False
    if not isinstance(value, (int, float)):
        return False
    return (
        math.isfinite(value)
        and value >= low
        and (high is None or value <= high)
    )

def snapshot():
    data = M.telemetry()
    mem = data["memory"]
    gpu = data["gpu"]

    if not _number(mem["total"], 1):
        raise ValueError("INVALID_MEMORY_TOTAL")

    if not _number(mem["used"], 0, mem["total"]):
        raise ValueError("INVALID_MEMORY_USED")

    if not _number(mem["percent"], 0, 100):
        raise ValueError("INVALID_MEMORY_PERCENT")

    cpu = data["cpu_percent"]

    if cpu is not None and not _number(cpu, 0, 100):
        raise ValueError("INVALID_CPU_PERCENT")

    if gpu["observable"]:
        if not _number(gpu["percent"], 0, 100):
            raise ValueError("INVALID_GPU_PERCENT")
    elif gpu["percent"] is not None:
        raise ValueError("INVALID_GPU_UNKNOWN")

    return data

def measure():
    # Keep every original native measurement.
    out = ORIGINAL_MEASURE()

    data = snapshot()

    # Memory is a physical quantity, not an authorization.
    free = (
        data["memory"]["total"]
        - data["memory"]["used"]
    )

    out["memoire-libre"] = {
        "valeur": round(free / 1e9, 2),
        "unite": "Go",
    }

    # CPU/GPU utilization is not allocatable capacity.
    # Do not inject percentages into the native planner.
    return out

def install():
    if H.mesurer is not ORIGINAL_MEASURE:
        raise RuntimeError("RESOURCE_OWNER_CONFLICT")
    H.mesurer = measure

def telemetry(s, q, e):
    return {
        "observation": snapshot(),
        "scope": "LOCAL_HOST",
        "source": "HISTORICAL_MACHINE_ENGINE",
        "observed_at": time.time(),
        "allocation_authority": "NONE",
        "execution_authorized": False,
        "release": "HOLD",
    }

def route(s, q, e, message):
    if not isinstance(message, str):
        raise ValueError("INVALID_MESSAGE")
    if not message.strip() or len(message) > 4000:
        raise ValueError("INVALID_MESSAGE_LENGTH")

    return {
        "tool_candidate": R.pick_tool(message),
        "status": "ROUTING_PROPOSAL_ONLY",
        "intent_qualification": "NOT_PERFORMED",
        "tool_invoked": False,
        "authority": "NONE",
        "execution_authorized": False,
        "release": "HOLD",
    }

OPS = {
    "ressource.telemetrie.locale": (
        telemetry, "ORGANISER", (), ()
    ),
    "patrimoine.routage.proposer": (
        route, "LIRE", ("message",), ()
    ),
}
'''

SUFFIX = b'''

# NATIVE20E historical workstation consumers
from p1_heritage_integration.native_workstation_resources import OPS as _NATIVE20E_OPS
from p1_heritage_integration.native_workstation_resources import install as _NATIVE20E_INSTALL
if set(_NATIVE20E_OPS) & set(S.OPERATIONS):
    raise RuntimeError("NATIVE20E_COLLISION")
_NATIVE20E_INSTALL()
RUNTIME_OPERATIONS.update(_NATIVE20E_OPS)
enregistrer_operations_canoniques()
'''

TEST = r'''
import sys
import json
import tempfile
import time
from pathlib import Path

sys.dont_write_bytecode = True

import obsidia_p1_canonical_runtime_v1
import obsidia_p1_client_service_v1 as S
import obsidia_p1_resource_holders_v1 as H

from p1_heritage_integration import (
    native_workstation_resources as W
)

checks = []

def ck(name, ok):
    checks.append({
        "name": name,
        "pass": bool(ok),
    })
    print("PASS" if ok else "FAIL", name)
    assert ok, name

ck("native_measurement_connected",
   H.mesurer is W.measure)

ck("native_observer_preserved",
   H.OPERATIONS["ressource.observer"][0]
   is H.observer)

ck("native_planner_preserved",
   H.OPERATIONS["ressource.planifier"][0]
   is H.planifier)

ck("registered_telemetry",
   "ressource.telemetrie.locale"
   in S.OPERATIONS)

ck("registered_routing",
   "patrimoine.routage.proposer"
   in S.OPERATIONS)

base = W.ORIGINAL_MEASURE()
actual = H.mesurer()

ck("original_measurements_preserved",
   set(base) <= set(actual))

ck("memory_physically_observed",
   actual["memoire-libre"]["valeur"] >= 0
   and actual["memoire-libre"]["unite"] == "Go")

ck("utilization_not_planner_capacity",
   "cpu_percent" not in actual
   and "gpu_percent" not in actual)

first = W.snapshot()
time.sleep(1.05)
second = W.snapshot()

ck("historical_memory_engine",
   second["memory"]["total"] > 0)

ck("historical_cpu_engine",
   second["cpu_percent"] is not None
   and 0 <= second["cpu_percent"] <= 100)

ck("gpu_unknown_preserved",
   second["gpu"]["observable"]
   or second["gpu"]["percent"] is None)

for message, expected in [
    ("Ou en sont mes chantiers ?", "worksites"),
    ("Montre les preuves Lean", "proofs"),
    ("Quel risque bancaire ?", "sigma"),
    ("Code : A ; B", "seal"),
    ("Que dit la memoire ?", "memory"),
]:
    ck("historical_router_" + expected,
       W.R.pick_tool(message) == expected)

with tempfile.TemporaryDirectory(
    prefix="p1-native20e-"
) as db:

    svc = S.Service(Path(db))

    try:
        org = "org:native20e"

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

        ref = "machine:native20e"

        call(
            a,
            "ressource.declarer",
            porteur_ref=ref,
            genre="MACHINE_LOCALE",
            ressources={
                "memoire-libre": {
                    "valeur": 1,
                    "unite": "Go",
                }
            },
        )

        obs = call(
            a,
            "ressource.observer",
            porteur_ref=ref,
        )

        ck("native_observer_consumes_engine",
           "memoire-libre" in obs["mesures"])

        e = svc.espace(org, "actor:a")
        record = e.lire("porteur", ref)

        ck("native_observation_persisted",
           record["corps"]["observation"]["mesures"]
           == obs["mesures"])

        telem = call(
            a, "ressource.telemetrie.locale"
        )

        ck("native_telemetry_operation",
           telem["scope"] == "LOCAL_HOST")

        ck("telemetry_no_authority",
           telem["allocation_authority"] == "NONE"
           and not telem["execution_authorized"])

        ck("telemetry_reader_refused",
           denied(
               b,
               "ressource.telemetrie.locale"
           ))

        proposal = call(
            b,
            "patrimoine.routage.proposer",
            message="Montre les preuves Lean",
        )

        ck("native_router_consumed",
           proposal["tool_candidate"] == "proofs")

        ck("routing_no_execution",
           proposal["tool_invoked"] is False
           and proposal["execution_authorized"] is False)

        proposal = call(
            a,
            "patrimoine.routage.proposer",
            message="Effectue un virement bancaire",
        )

        ck("action_never_invoked",
           proposal["tool_invoked"] is False
           and proposal["authority"] == "NONE")

        call(
            a,
            "ressource.declarer",
            porteur_ref="machine:remote20e",
            genre="MACHINE_DISTANTE",
            ressources={
                "memoire-libre": {
                    "valeur": 1,
                    "unite": "Go",
                }
            },
        )

        ck("remote_observation_refused",
           denied(
               a,
               "ressource.observer",
               porteur_ref="machine:remote20e"
           ))

        ck("native_operation_count",
           len(S.OPERATIONS) == 137)

    finally:
        svc.fermer()

print("QUALIFICATION_JSON=" + json.dumps(checks))
'''

def main():
    global installed

    check(
        "disk_reserve",
        shutil.disk_usage(T).free > 4 * 1024**3
    )

    check(
        "native20cd_pass",
        load(ROOT / "REPORTS" /
             "NATIVE20CD.json")["status"] == "PASS"
    )

    contracts = load(
        CP / "NATIVE20_INTEGRATION_CONTRACTS.json"
    )

    check(
        "contracts_complete",
        len(contracts["historical_modules"]) == 4
        and len(contracts["native_contracts"]) == 15
    )

    native = {
        Path(row["path"]).name: row
        for row in contracts["native_contracts"]
    }

    for path in (RT, HOLDER):
        check(
            "native_source_" + path.name,
            sha(path.read_bytes())
            == native[path.name]["sha256"]
        )

    manifest = load(
        ROOT / "RESTORATION" /
        "NATIVE20CD" / "MANIFEST.json"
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

    check(
        "installation_paths_free",
        all(
            not p.exists()
            for p in (ENGINE, ROUTER, BRIDGE)
        )
    )

    check(
        "registration_not_already_installed",
        b"NATIVE20E historical workstation"
        not in RT.read_bytes()
    )

    dep = subprocess.run(
        [
            sys.executable, "-B", "-c",
            "import psutil; print(psutil.__version__)"
        ],
        capture_output=True,
        text=True,
        timeout=30
    )

    check("psutil_available", dep.returncode == 0)

    machine = restored["machine.py"]

    router = (
        "import re\nimport unicodedata\n\n"
        + extract(
            restored["pilot_router_v16.py"].decode(
                "utf-8-sig"
            ),
            {
                "_plain", "pick_tool",
                "_domain", "_amount", "_items"
            }
        )
    ).encode("utf-8")

    original_rt = RT.read_bytes()

    candidates = {
        ENGINE: machine,
        ROUTER: router,
        BRIDGE: BRIDGE_SOURCE.encode("utf-8"),
        RT: original_rt + SUFFIX,
    }

    for path, data in candidates.items():
        compile(
            data, str(path), "exec",
            dont_inherit=True
        )

    check("all_candidates_compile", True)

    # Keep the canonical runtime backup before installation.
    atomic(
        BACKUP,
        json.dumps({
            "path": str(RT),
            "sha256": sha(original_rt),
            "source": original_rt.decode("utf-8-sig"),
            "source_hex": original_rt.hex(),
            "new_files": [
                str(ENGINE),
                str(ROUTER),
                str(BRIDGE),
            ],
        }, indent=2).encode("utf-8")
    )

    for path, data in candidates.items():
        write(path, data)

    installed = True

    test = subprocess.run(
        [sys.executable, "-B", "-c", TEST],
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
        timeout=180,
    )

    print(test.stdout)

    if test.stderr:
        print(test.stderr)

    check(
        "functional_qualification_exit",
        test.returncode == 0
    )

    line = next(
        x for x in test.stdout.splitlines()
        if x.startswith("QUALIFICATION_JSON=")
    )

    functional = json.loads(
        line.split("=", 1)[1]
    )

    report["functional_checks"] = functional

    check(
        "all_functional_checks_pass",
        bool(functional)
        and all(x["pass"] for x in functional)
    )

    check(
        "native_resource_owner_source_preserved",
        sha(HOLDER.read_bytes())
        == native[HOLDER.name]["sha256"]
    )

    check(
        "historical_machine_engine_exact",
        ENGINE.read_bytes() == machine
    )

    check(
        "canonical_runtime_append_only",
        RT.read_bytes() == original_rt + SUFFIX
    )

    report["metrics"] = {
        "canonical_operations": 137,
        "new_registered_operations": 2,
        "historical_machine_modules_installed": 1,
        "historical_router_functions_installed": 5,
        "functional_checks": len(functional),
    }

    report["installed_files"] = [
        {
            "path": str(p),
            "sha256": sha(p.read_bytes()),
        }
        for p in candidates
    ]

    report["frontiers"] = {
        "machine_telemetry": "QUALIFIED",
        "native_resource_observer": "CONNECTED",
        "routing_selection": "QUALIFIED",
        "routing_intent_guard": "OPEN",
        "routing_execution": "NOT_ACTIVATED",
        "agent_session_persistence": "OPEN",
        "inventory_integration": "OPEN",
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
        installed = False
        report["rollback"] = "PERFORMED"

finally:
    report["runtime_mutation"] = installed
    report["passed"] = sum(
        x["pass"] for x in report["checks"]
    )
    report["total"] = len(report["checks"])

    atomic(
        REPORT,
        json.dumps(
            report,
            indent=2,
            ensure_ascii=False
        ).encode("utf-8")
    )

    print("STATUS=", report["status"])
    print("INSTALLER_CHECKS=",
          report["passed"], "/", report["total"])
    print("FUNCTIONAL_CHECKS=",
          len(report.get("functional_checks", [])))
    print("RUNTIME_MUTATION=", installed)
    print("RELEASE=HOLD")

sys.exit(
    0 if report["status"] == "PASS" else 1
)
