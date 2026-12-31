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
RT = T / "obsidia_p1_canonical_runtime_v1.py"

MODULE = PKG / "native_workstation_inventory.py"
REPORT = ROOT / "REPORTS/NATIVE20J.json"
BACKUP = ROOT / "CHECKPOINTS/NATIVE20J_BEFORE.json"

report = {
    "schema": "p1/native20j/1",
    "status": "HOLD",
    "checks": [],
    "release": "HOLD",
    "authority": "NONE",
    "execution_authorized": False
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
        prefix=".native20j-",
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
"""Organization-scoped native inventory.

Historical host observers are preserved, but are
not an organization authorization mechanism.
"""

import copy
from obsidia_p1_client_service_v1 import Refus

import obsidia_p1_resource_holders_v1 as H

from . import native_operations as N
from . import native_workstation_agents as W
from .native_transaction import Continuity

def require(ok, code):
    if not ok:
        raise Refus(code, 409)

def boundary():
    return {
        "authority": "NONE",
        "kernel_authority": "KX108_ONLY",
        "execution_authorized": False,
        "automatic_selection": False,
        "automatic_launch": False,
        "release": "HOLD"
    }

def host_hold(*args, **kwargs):
    # Refusal occurs before historical host
    # discovery, file reads or subprocess calls.
    raise Refus(
        "HOST_OBSERVATION_BINDING_REQUIRED",
        403
    )

def resources(s, q, e):
    native = H.etat(s, q, e)

    return {
        **boundary(),
        "scope": "CURRENT_ORGANIZATION",
        "native_resources": native,
        "host_inventory": "HOLD",
        "host_sessions_read": False,
        "external_models_queried": False,
        "allocation_authority": "NONE"
    }

def projects(s, q, e):
    version, document = Continuity(e).snapshot()

    lot = document["lot05"]
    chantiers = lot["chantiers"]
    runs = lot.get("runs", {})

    require(
        isinstance(chantiers, dict)
        and isinstance(runs, dict),
        "INVENTORY_NATIVE_SCHEMA_INVALID"
    )

    items = []

    for cid, chantier in sorted(chantiers.items()):
        require(
            isinstance(chantier, dict),
            "INVENTORY_CHANTIER_INVALID"
        )

        items.append({
            "id": cid,
            "declared": True,
            "native_record": copy.deepcopy(chantier),
            "provenance": "LOT05_NATIVE_REGISTRY",
            "repository_binding": "NOT_ESTABLISHED",
            "external_session_binding": "NOT_ESTABLISHED"
        })

    return {
        **boundary(),
        "scope": "CURRENT_ORGANIZATION",
        "version": version,
        "items": items,
        "native_run_count": len(runs),
        "native_session": N.sid(q),
        "native_worksites": N.lire(s, q, e),
        "unattached_repos": [],
        "host_discovery_performed": False
    }

def interventions(s, q, e):
    version, document = Continuity(e).snapshot()

    operations = document["lot06"].get(
        "operations", {}
    )

    require(
        isinstance(operations, dict),
        "INVENTORY_OPERATIONS_INVALID"
    )

    rows = []

    attention = {
        "FAILED",
        "INTERRUPTED",
        "UNKNOWN"
    }

    unresolved_schema = 0

    for key, operation in sorted(
        operations.items()
    ):
        require(
            isinstance(operation, dict),
            "INVENTORY_OPERATION_INVALID"
        )

        status = operation.get(
            "status",
            operation.get("state")
        )

        if status is None:
            unresolved_schema += 1
            continue

        if status not in attention:
            continue

        rows.append({
            "id": key,
            "kind": "NATIVE_OPERATION_REVIEW",
            "status": status,
            "source": "LOT06_NATIVE_REGISTRY",
            "run_ref": operation.get("run"),
            "authority": "NONE",
            "automatic_replay": False
        })

    return {
        **boundary(),
        "scope": "CURRENT_ORGANIZATION",
        "version": version,
        "items": rows,
        "native_operations_observed":
            len(operations),
        "unresolved_schema_count":
            unresolved_schema,
        "coverage": "LOT06_OPERATION_REVIEW_ONLY",
        "host_journals_read": False,
        "external_interventions": "NOT_ESTABLISHED"
    }

def convergence(s, q, e):
    before = Continuity(e).snapshot()

    p = projects(s, q, e)
    i = interventions(s, q, e)
    r = resources(s, q, e)

    after = Continuity(e).snapshot()

    require(
        before == after,
        "INVENTORY_CONTINUITY_CHANGED"
    )

    return {
        **boundary(),
        "scope": "CURRENT_ORGANIZATION",
        "projects": p,
        "worksites": p["native_worksites"],
        "resources": r,
        "interventions": i,
        "continuity": {
            "version": before[0],
            "native_session": N.sid(q),
            "session_declared": (
                N.sid(q)
                in before[1]["lot05"].get(
                    "sessions", {}
                )
            )
        },
        "host_observation": "HOLD",
        "session_binding": "NOT_ESTABLISHED",
        "repository_project_binding":
            "NOT_ESTABLISHED",
        "classification": {
            "engine": "CAP-ORCH-01",
            "mode": "ADVISORY_ONLY"
        }
    }

def session_context(s, q, e):
    version, document = Continuity(e).snapshot()

    sessions = document["lot05"].get(
        "sessions", {}
    )

    return {
        **boundary(),
        "scope": "CURRENT_ORGANIZATION",
        "version": version,
        "native_session": N.sid(q),
        "native_session_declared":
            N.sid(q) in sessions,
        "native_session_count": len(sessions),
        "external_session_binding":
            "NOT_ESTABLISHED",
        "host_sessions_read": False
    }

OPS = {
    "patrimoine.inventory.resources": (
        resources, "ORGANISER", (), ()
    ),
    "patrimoine.inventory.projects": (
        projects, "ORGANISER", (), ()
    ),
    "patrimoine.inventory.interventions": (
        interventions, "ORGANISER", (), ()
    )
}

# Existing operation names and argument contracts
# are retained by the canonical registration layer.

REPLACE = {
    "patrimoine.agents.observer": host_hold,
    "patrimoine.agents.journal.synthese": host_hold,
    "patrimoine.agents.sousagents.observer": host_hold,
    "patrimoine.agents.adaptateurs.observer": host_hold,
    "patrimoine.collections.proposer": host_hold,
    "patrimoine.git.canonique.observer": host_hold,
    "patrimoine.agents.continuite": session_context,
    "ressource.inventaire.local": resources,
    "patrimoine.poste.etat": convergence,
    "patrimoine.convergence.etat": convergence
}
'''

SUFFIX = b'''

# NATIVE20J organization inventory boundary
from p1_heritage_integration import native_workstation_inventory as _NATIVE20J

if set(_NATIVE20J.OPS) & set(S.OPERATIONS):
    raise RuntimeError("NATIVE20J_COLLISION")

for _op, _handler in _NATIVE20J.REPLACE.items():
    if _op not in RUNTIME_OPERATIONS:
        raise RuntimeError("NATIVE20J_OWNER_MISSING:" + _op)
    _previous = RUNTIME_OPERATIONS[_op]
    RUNTIME_OPERATIONS[_op] = (_handler, *_previous[1:])

RUNTIME_OPERATIONS.update(_NATIVE20J.OPS)
enregistrer_operations_canoniques()
'''

TEST = r'''
import sys
import json
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.dont_write_bytecode = True

import obsidia_p1_canonical_runtime_v1
import obsidia_p1_client_service_v1 as S
import obsidia_p1_service_lab_v1 as L

from p1_heritage_integration import (
    native_workstation_inventory as I,
    native_workstation_agents as W,
    native_workstation_journals as J,
    native_workstation_convergence as C,
    native20_agents_engine as A,
    native20_inventory_engine as HI,
    native20_gitinfo_engine as G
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

ck(
    "canonical_operation_count",
    len(S.OPERATIONS) == 152
)

for op, handler in I.REPLACE.items():
    ck(
        "replacement_" + op,
        S.OPERATIONS[op][0] is handler
    )

for op, spec in I.OPS.items():
    ck(
        "registered_" + op,
        S.OPERATIONS[op][0] is spec[0]
    )

with tempfile.TemporaryDirectory(
    prefix="p1-native20j-"
) as tmp:

    svc = S.Service(Path(tmp))

    try:
        org_a = "org:native20j-a"
        org_b = "org:native20j-b"

        for org in (org_a, org_b):
            L.etablir(svc, org)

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

            svc.fixer_quotas(
                org,
                requetes_par_minute=100000,
                missions_ouvertes=100,
                executions_par_heure=100000
            )

        a = svc.operateur(org_a, "actor:a")
        b = svc.operateur(org_b, "actor:a")
        reader = svc.operateur(org_a, "actor:b")

        ea = svc.espace(org_a, "actor:a")
        eb = svc.espace(org_b, "actor:a")

        def call(q, op, **args):
            return svc.appeler(
                q, op, args
            )["resultat"]

        def refusal(q, op, **args):
            try:
                call(q, op, **args)
            except S.Refus as exc:
                return str(exc)
            return None

        for q, e, cid in (
            (a, ea, "LAB-A"),
            (b, eb, "LAB-B")
        ):
            version, _ = Continuity(e).snapshot()

            call(
                q,
                "patrimoine.chantier.creer",
                expected=version,
                cid=cid,
                name=cid,
                objective="Native inventory fixture"
            )

            version, _ = Continuity(e).snapshot()

            call(
                q,
                "patrimoine.session.declarer",
                expected=version
            )

        before_a = Continuity(ea).snapshot()
        before_b = Continuity(eb).snapshot()

        # Tripwires: any accidental host-wide
        # discovery makes the test fail.
        forbidden = AssertionError(
            "HOST_OBSERVER_INVOKED"
        )

        with patch.object(
            A, "list_sessions",
            side_effect=forbidden
        ) as sessions, patch.object(
            A, "session_log",
            side_effect=forbidden
        ) as journals, patch.object(
            A, "subagents",
            side_effect=forbidden
        ) as subagents, patch.object(
            G, "summary",
            side_effect=forbidden
        ) as git, patch.object(
            HI, "collections",
            side_effect=forbidden
        ) as collections:

            for q in (a, b):
                blocked = {
                    "patrimoine.agents.observer": {},
                    "patrimoine.agents.journal.synthese": {
                        "observation_ref": "a" * 64
                    },
                    "patrimoine.agents.sousagents.observer": {
                        "observation_ref": "a" * 64
                    },
                    "patrimoine.agents.adaptateurs.observer": {},
                    "patrimoine.collections.proposer": {
                        "declared": []
                    },
                    "patrimoine.git.canonique.observer": {}
                }

                for op, args in blocked.items():
                    result = refusal(q, op, **args)

                    ck(
                        "host_access_refused_" + op,
                        result is not None
                        and "HOST_OBSERVATION_BINDING_REQUIRED"
                        in result
                    )

            pa = call(
                a,
                "patrimoine.inventory.projects"
            )

            pb = call(
                b,
                "patrimoine.inventory.projects"
            )

            ck(
                "project_a_native",
                any(
                    x["id"] == "LAB-A"
                    for x in pa["items"]
                )
            )

            ck(
                "project_b_native",
                any(
                    x["id"] == "LAB-B"
                    for x in pb["items"]
                )
            )

            ck(
                "project_a_isolation",
                "LAB-B" not in json.dumps(pa)
            )

            ck(
                "project_b_isolation",
                "LAB-A" not in json.dumps(pb)
            )

            ck(
                "project_native_source",
                pa["native_worksites"]
                == call(
                    a,
                    "patrimoine.chantier.lister"
                )
            )

            for q, e in ((a, ea), (b, eb)):
                rr = call(
                    q,
                    "patrimoine.inventory.resources"
                )

                ck(
                    "resources_native_scope",
                    rr["scope"]
                    == "CURRENT_ORGANIZATION"
                )

                ck(
                    "resources_no_allocation",
                    rr["allocation_authority"]
                    == "NONE"
                )

                ck(
                    "resources_native_consumer",
                    "native_resources" in rr
                )

                ir = call(
                    q,
                    "patrimoine.inventory.interventions"
                )

                ck(
                    "intervention_native_count",
                    ir["native_operations_observed"]
                    == len(
                        Continuity(e).snapshot()[1]
                        ["lot06"].get(
                            "operations", {}
                        )
                    )
                )

                ck(
                    "interventions_no_fabricated_rows",
                    ir["items"] == []
                )

                sc = call(
                    q,
                    "patrimoine.agents.continuite"
                )

                ck(
                    "session_native_declared",
                    sc["native_session_declared"]
                )

                ck(
                    "session_no_fake_external_binding",
                    sc["external_session_binding"]
                    == "NOT_ESTABLISHED"
                )

                for op in (
                    "patrimoine.poste.etat",
                    "patrimoine.convergence.etat"
                ):
                    out = call(q, op)

                    ck(
                        "composed_" + op,
                        all(
                            k in out for k in (
                                "projects",
                                "resources",
                                "interventions",
                                "continuity"
                            )
                        )
                    )

                    ck(
                        "composed_no_authority_" + op,
                        out["authority"] == "NONE"
                        and not out["execution_authorized"]
                        and not out["automatic_launch"]
                        and not out["automatic_selection"]
                    )

                    ck(
                        "composed_host_hold_" + op,
                        out["host_observation"] == "HOLD"
                    )

                routed = call(
                    q,
                    "patrimoine.routage.lire",
                    message="Liste les chantiers"
                )

                ck(
                    "previous_native_dispatch_preserved",
                    routed["consumer_invoked"]
                    and routed["result"]
                    == call(
                        q,
                        "patrimoine.chantier.lister"
                    )
                )

            for op in I.OPS:
                ck(
                    "reader_refused_" + op,
                    refusal(reader, op) is not None
                )

            for name, observer in (
                ("sessions", sessions),
                ("journals", journals),
                ("subagents", subagents),
                ("git", git),
                ("collections", collections)
            ):
                ck(
                    "no_host_read_" + name,
                    observer.call_count == 0
                )

        ck(
            "continuity_a_preserved",
            Continuity(ea).snapshot() == before_a
        )

        ck(
            "continuity_b_preserved",
            Continuity(eb).snapshot() == before_b
        )

    finally:
        svc.fermer()

print(
    "QUALIFICATION_JSON="
    + json.dumps(checks)
)
'''

def main():
    ck(
        "disk_reserve",
        shutil.disk_usage(T).free > 4 * 1024**3
    )

    fingerprints = {}

    for phase in ("E", "F", "G", "H", "I"):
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

    ck(
        "new_module_absent",
        not MODULE.exists()
    )

    ck(
        "backup_absent",
        not BACKUP.exists()
    )

    original = RT.read_bytes()

    ck(
        "native20i_anchor",
        b"NATIVE20I native read-only convergence"
        in original
    )

    candidates = {
        MODULE: SOURCE.encode("utf-8"),
        RT: original + SUFFIX
    }

    for path, raw in candidates.items():
        compile(
            raw,
            str(path),
            "exec",
            dont_inherit=True
        )

    ck("candidate_compilation", True)

    tree = ast.parse(SOURCE)

    forbidden = {
        "list_sessions",
        "session_log",
        "subagents",
        "summary",
        "discover",
        "Popen",
        "system",
        "execute",
        "write_text",
        "write_bytes"
    }

    calls = {
        n.func.attr
        if isinstance(n.func, ast.Attribute)
        else n.func.id
        for n in ast.walk(tree)
        if isinstance(n, ast.Call)
        and isinstance(
            n.func,
            (ast.Attribute, ast.Name)
        )
    }

    ck(
        "no_direct_host_observer_calls",
        not calls & forbidden
    )

    save(
        BACKUP,
        {
            "path": str(RT),
            "sha256": sha(original),
            "source_hex": original.hex(),
            "new_files": [str(MODULE)]
        }
    )

    for path, raw in candidates.items():
        changed[path] = (
            path.read_bytes()
            if path.exists() else None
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
            "QUALIFICATION_JSON="
        )):
            print(line)

    if result.returncode:
        print(result.stderr[-8000:])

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

    report["functional_checks"] = functional

    ck(
        "functional_all_pass",
        bool(functional)
        and all(
            x["pass"] for x in functional
        )
    )

    ck(
        "canonical_append_only",
        RT.read_bytes() == original + SUFFIX
    )

    for name, expected in fingerprints.items():
        path = Path(name)

        if path != RT:
            ck(
                "preserved_" + path.name,
                sha(path.read_bytes()) == expected
            )

    report["installed_files"] = {
        str(path): sha(path.read_bytes())
        for path in candidates
    }

    report["metrics"] = {
        "canonical_operations": 152,
        "new_operations": 3,
        "existing_operations_reconnected": 10,
        "host_operations_held": 6,
        "native_producers": 17,
        "functional_checks": len(functional),
        "qualified_organizations": 2
    }

    report["frontiers"] = {
        "organization_inventory":
            "NATIVE_CONNECTED",

        "projects":
            "LOT05_NATIVE_CONNECTED",

        "resources":
            "NATIVE_HOLDER_REGISTRY_CONNECTED",

        "interventions":
            "LOT06_PARTIAL_CONNECTED",

        "host_observer_boundary":
            "TESTED_FAIL_CLOSED",

        "historical_engines":
            "PRESERVED",

        "host_access_restoration":
            "OPEN",

        "external_session_identity":
            "OPEN",

        "repository_project_binding":
            "OPEN",

        "historical_inventory_full_equivalence":
            "NOT_ESTABLISHED",

        "positive_nonempty_interventions":
            "NOT_QUALIFIED",

        "global_host_isolation":
            "NOT_ESTABLISHED",

        "independent_qualification":
            "OPEN",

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
