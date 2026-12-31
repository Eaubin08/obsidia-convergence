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
PKG = T / "p1_heritage_integration"
MODULE = PKG / "native_workstation_local.py"
REPORT = ROOT / "REPORTS/NATIVE20L.json"

report = {
    "schema": "p1/native20l/1",
    "status": "HOLD",
    "checks": [],
    "release": "HOLD"
}

installed = False

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def ck(name, ok):
    report["checks"].append({
        "name": name,
        "pass": bool(ok)
    })
    print("PASS" if ok else "FAIL", name)
    assert ok, name

def atomic(path, raw):
    fd, tmp = tempfile.mkstemp(
        prefix=".native20l-",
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

SOURCE = r'''
"""Local workstation observation.

This module is deliberately not registered as a
canonical service operation. Operating-system access
controls remain the local access boundary.
"""

import argparse
import json
import hashlib
import time
from pathlib import Path

from . import native20_agents_engine as A
from . import native20_inventory_engine as I
from . import native20_gitinfo_engine as G
from . import native20_machine_engine as M
from . import native_workstation_agents as W
from . import native_workstation_journals as J
from . import native_workstation_convergence as C

def boundary():
    return {
        "scope": "LOCAL_WORKSTATION",
        "authority": "NONE",
        "kernel_authority": "KX108_ONLY",
        "execution_authorized": False,
        "organization_access_granted": False,
        "external_identity_authenticated": False,
        "release": "HOLD"
    }

def sessions():
    rows = W.cards()

    return {
        **boundary(),
        "source": "HISTORICAL_AGENTS_ENGINE",
        "items": rows[:200],
        "total": len(rows),
        "truncated": len(rows) > 200
    }

def journal(observation_ref):
    card = J.resolve_card(observation_ref)
    events = A.session_log(card)

    return {
        **boundary(),
        "observation_ref": observation_ref,
        "summary": J.summarize(events),
        "raw_content_exported": False
    }

def subagents(observation_ref):
    card = J.resolve_card(observation_ref)
    rows = A.subagents(card)

    if not isinstance(rows, list):
        raise ValueError("SUBAGENT_SCHEMA_INVALID")

    return {
        **boundary(),
        "observation_ref": observation_ref,
        "observed_count": len(rows),
        "mandate": "NOT_ESTABLISHED"
    }

def repository():
    return {
        **boundary(),
        "repository": C.git_projection(
            C.canonical_repo()
        )
    }

def collections():
    rows = I.collections([])

    return {
        **boundary(),
        "source": "HISTORICAL_COLLECTIONS_ENGINE",
        "total": len(rows),
        "items": [
            {
                "observation_ref": hashlib.sha256(
                    str(row.get("path", "")).encode(
                        "utf-8"
                    )
                ).hexdigest(),
                "family": row.get("family"),
                "exists": row.get("exists"),
                "git": row.get("git"),
                "provenance": row.get("provenance")
            }
            for row in rows[:200]
        ],
        "truncated": len(rows) > 200,
        "paths_exported": False
    }

def adapters():
    ids = (
        "agent-claude",
        "agent-codex-parallel",
        "agent-agy",
        "agent-hermes",
        "agent-python-local"
    )

    rows = I.observed_adapters(
        [{"id": x} for x in ids]
    )

    return {
        **boundary(),
        "items": [
            {
                "id": row.get("id"),
                "state": row.get("state"),
                "qualification": "NOT_ESTABLISHED",
                "mandate": "NOT_ESTABLISHED"
            }
            for row in rows
        ]
    }

def inventory():
    return {
        **boundary(),
        "observed_at": time.time(),
        "sessions": sessions(),
        "machine": M.telemetry(),
        "repository": repository(),
        "collections": collections(),
        "adapters": adapters(),
        "historical_inventory_full_equivalence":
            "NOT_ESTABLISHED"
    }

def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "operation",
        choices=[
            "sessions",
            "journal",
            "subagents",
            "repository",
            "collections",
            "adapters",
            "inventory"
        ]
    )

    parser.add_argument(
        "--observation-ref"
    )

    args = parser.parse_args()

    functions = {
        "sessions": sessions,
        "journal": journal,
        "subagents": subagents,
        "repository": repository,
        "collections": collections,
        "adapters": adapters,
        "inventory": inventory
    }

    if args.operation in {
        "journal", "subagents"
    }:
        if not args.observation_ref:
            parser.error(
                "--observation-ref required"
            )

        result = functions[args.operation](
            args.observation_ref
        )
    else:
        result = functions[args.operation]()

    print(
        json.dumps(
            result,
            ensure_ascii=False,
            indent=2,
            allow_nan=False
        )
    )

if __name__ == "__main__":
    main()
'''

TEST = r'''
import json
from unittest.mock import patch

import obsidia_p1_canonical_runtime_v1
import obsidia_p1_client_service_v1 as S

from p1_heritage_integration import (
    native_workstation_local as L,
    native_workstation_inventory as I
)

checks = []

def ck(name, ok):
    checks.append({
        "name": name,
        "pass": bool(ok)
    })
    print("PASS" if ok else "FAIL", name)
    assert ok, name

ck(
    "canonical_count_preserved",
    len(S.OPERATIONS) == 155
)

for op, handler in I.REPLACE.items():
    if handler is I.host_hold:
        ck(
            "remote_boundary_preserved_" + op,
            S.OPERATIONS[op][0] is handler
        )

sessions = L.sessions()

ck(
    "historical_sessions_consumer",
    isinstance(sessions["items"], list)
)

ck(
    "session_observation_count",
    sessions["total"] >= len(
        sessions["items"]
    )
)

ck(
    "local_scope",
    sessions["scope"] == "LOCAL_WORKSTATION"
)

ck(
    "no_organization_access",
    not sessions["organization_access_granted"]
)

ck(
    "no_execution_authority",
    not sessions["execution_authorized"]
)

journal_count = 0
subagent_count = 0

for row in sessions["items"][:3]:
    ref = row["observation_ref"]

    result = L.journal(ref)

    ck(
        "real_journal_summary_" + str(journal_count),
        isinstance(result["summary"], dict)
        and not result["raw_content_exported"]
    )

    journal_count += 1

    result = L.subagents(ref)

    ck(
        "real_subagent_observation_" + str(subagent_count),
        result["observed_count"] >= 0
        and result["mandate"] == "NOT_ESTABLISHED"
    )

    subagent_count += 1

try:
    L.journal("invalid")
except Exception:
    ck("invalid_observation_ref_refused", True)
else:
    ck("invalid_observation_ref_refused", False)

repo = L.repository()

ck(
    "canonical_repository_observed",
    isinstance(repo["repository"], dict)
)

ck(
    "repository_no_execution",
    not repo["execution_authorized"]
)

collections = L.collections()

ck(
    "historical_collections_consumer",
    isinstance(collections["items"], list)
)

ck(
    "collection_paths_not_exported",
    all(
        "path" not in row
        for row in collections["items"]
    )
)

adapters = L.adapters()

ck(
    "historical_adapters_consumer",
    len(adapters["items"]) == 5
)

ck(
    "adapter_mandates_not_invented",
    all(
        row["mandate"] == "NOT_ESTABLISHED"
        for row in adapters["items"]
    )
)

# Composition test uses real historical consumers.
out = L.inventory()

ck(
    "local_inventory_composed",
    all(
        k in out for k in (
            "sessions",
            "machine",
            "repository",
            "collections",
            "adapters"
        )
    )
)

ck(
    "local_inventory_no_authority",
    out["authority"] == "NONE"
    and not out["execution_authorized"]
)

# Explicitly distinguish observed coverage
# from unavailable or empty observations.
metrics = {
    "observed_sessions": sessions["total"],
    "real_journals_read": journal_count,
    "real_subagent_queries": subagent_count,
    "observed_collections": collections["total"],
    "observed_adapters": len(adapters["items"]),
    "canonical_operations": 155,
    "host_service_operations_held": 6
}

print(
    "QUALIFICATION_JSON="
    + json.dumps(checks)
)

print(
    "METRICS_JSON="
    + json.dumps(metrics)
)
'''

try:
    ck(
        "disk_reserve",
        shutil.disk_usage(T).free > 4 * 1024**3
    )

    fingerprints = {}

    for phase in ("E", "F", "G", "H", "I", "J", "K"):
        previous = json.loads(
            (
                ROOT / f"REPORTS/NATIVE20{phase}.json"
            ).read_text(
                encoding="utf-8-sig"
            )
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

    ck(
        "new_module_absent",
        not MODULE.exists()
    )

    raw = SOURCE.encode("utf-8")

    compile(
        raw,
        str(MODULE),
        "exec"
    )

    ck("candidate_compilation", True)

    atomic(MODULE, raw)
    installed = True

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
        # Do not export arbitrary journal content
        # through exception messages.
        print(
            "FUNCTIONAL_SUBPROCESS_EXIT=",
            result.returncode
        )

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

        ck(
            "preserved_" + path.name,
            sha(path.read_bytes()) == expected
        )

    report["functional_checks"] = functional
    report["metrics"] = metrics

    report["installed_files"] = {
        str(MODULE): sha(
            MODULE.read_bytes()
        )
    }

    report["frontiers"] = {
        "local_historical_consumers":
            "CONNECTED",
        "service_observers":
            "HOLD",
        "work_association_consumption":
            "OPEN",
        "historical_resources_full":
            "OPEN",
        "historical_projects_full":
            "OPEN",
        "historical_interventions_full":
            "OPEN",
        "external_identity":
            "NOT_AUTHENTICATED",
        "c1_c2_global_closure": False
    }

    report["status"] = "PASS"

except Exception as exc:
    report["error"] = str(exc)
    traceback.print_exc()

    if installed:
        MODULE.unlink(missing_ok=True)
        report["rollback"] = "PERFORMED"

finally:
    report["passed"] = sum(
        x["pass"] for x in report["checks"]
    )

    report["total"] = len(report["checks"])

    report["runtime_mutation"] = (
        report["status"] == "PASS"
        and installed
    )

    report["canonical_registration_mutated"] = False
    report["kx108_mutation"] = False
    report["frontend_mutation"] = False

    atomic(
        REPORT,
        json.dumps(
            report,
            ensure_ascii=False,
            indent=2
        ).encode("utf-8")
    )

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

    print("RELEASE=HOLD")

sys.exit(
    0 if report["status"] == "PASS" else 1
)
