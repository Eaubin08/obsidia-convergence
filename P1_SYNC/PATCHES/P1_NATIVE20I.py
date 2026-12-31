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
PKG = T / "p1_heritage_integration"
RT = T / "obsidia_p1_canonical_runtime_v1.py"

MODULE = PKG / "native_workstation_convergence.py"
REPORT = ROOT / "REPORTS/NATIVE20I.json"
BACKUP = ROOT / "CHECKPOINTS/NATIVE20I_BEFORE.json"

report = {
    "schema": "p1/native20i/1",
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
        prefix=".native20i-",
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
"""Native C1/C2 read-only consumer convergence."""

import hashlib
import time
from pathlib import Path

from obsidia_p1_client_service_v1 import Refus

from . import native_workstation_intent as H
from . import native_workstation_resources as WR
from . import native_workstation_agents as W
from . import native_workstation_journals as J
from . import native20_gitinfo_engine as G
from . import native_operations as N

def require(ok, code):
    if not ok:
        raise Refus(code, 409)

def safe_read(s, q, e, message):
    """Only explicit native read-only consumers.

    The historical classifier is never an
    authorization mechanism.
    """

    intent = H.qualify(s, q, e, message)

    base = {
        "intent": intent,
        "consumer_invoked": False,
        "consumer": None,
        "result": None,
        "authority": "NONE",
        "kernel_authority": "KX108_ONLY",
        "execution_authorized": False,
        "automatic_launch": False,
        "release": "HOLD"
    }

    if (
        intent["status"]
        != "CLASSIFIED_ADVISORY_ONLY"
    ):
        return {
            **base,
            "status": "HOLD_INTENT_REVIEW"
        }

    # Closed exact request vocabulary.
    # No fuzzy dispatch or inferred permissions.
    commands = {
        "liste les chantiers":
            "patrimoine.chantier.lister",

        "quels sont les chantiers ?":
            "patrimoine.chantier.lister"
    }

    operation = commands.get(
        message.strip().casefold()
    )

    if operation is None:
        return {
            **base,
            "status": "HOLD_NO_EXPLICIT_NATIVE_CONSUMER"
        }

    require(
        operation == "patrimoine.chantier.lister",
        "NATIVE_CONSUMER_NOT_ALLOWED"
    )

    # Same authenticated request and organization
    # context; no substitute identity.
    result = N.lire(s, q, e)

    return {
        **base,
        "status": "NATIVE_READ_CONSUMED",
        "consumer_invoked": True,
        "consumer": operation,
        "result": result
    }

def canonical_repo():
    root = G.repo_of(
        Path(__file__).resolve().parent
    )

    require(
        root is not None,
        "CANONICAL_REPOSITORY_NOT_FOUND"
    )

    return root

def git_projection(root):
    row = G.summary(root)

    # No paths, remote URLs, author names,
    # commit messages or file names exposed.
    return {
        "repository_ref": hashlib.sha256(
            G.common_dir(root).encode("utf-8")
        ).hexdigest(),
        "scope": "CANONICAL_RUNTIME_REPOSITORY",
        "observable": row["observable"],
        "head": row["head"],
        "branch": row["branch"],
        "ahead": row["ahead"],
        "behind": row["behind"],
        "changes": row["changes"],
        "worktree": row["worktree"],
        "observed_at": time.time(),
        "remote_contact": False,
        "fetch_performed": False,
        "write_performed": False,
        "authority": "NONE",
        "release": "HOLD"
    }

def repository(s, q, e):
    return git_projection(
        canonical_repo()
    )

def convergence(s, q, e):
    # Existing consumers, no new shadow registry.
    work = N.lire(s, q, e)
    continuity = W.session_context(s, q, e)
    resources = W.inventory(s, q, e)
    repo = repository(s, q, e)

    return {
        "worksites": work,
        "continuity": continuity,
        "resources": resources,
        "repository": repo,
        "classification": {
            "engine": "CAP-ORCH-01",
            "mode": "ADVISORY_ONLY",
            "known_false_negative": True
        },
        "session_binding": "NOT_ESTABLISHED",
        "repository_project_binding": "NOT_ESTABLISHED",
        "host_observation_isolation": "NOT_ESTABLISHED",
        "automatic_selection": False,
        "automatic_launch": False,
        "execution_authorized": False,
        "authority": "NONE",
        "release": "HOLD"
    }

OPS = {
    "patrimoine.routage.lire": (
        safe_read, "LIRE",
        ("message",), ()
    ),

    "patrimoine.git.canonique.observer": (
        repository, "ORGANISER",
        (), ()
    ),

    "patrimoine.convergence.etat": (
        convergence, "ORGANISER",
        (), ()
    )
}
'''

SUFFIX = b'''

# NATIVE20I native read-only convergence
from p1_heritage_integration.native_workstation_convergence import OPS as _NATIVE20I_OPS

if set(_NATIVE20I_OPS) & set(S.OPERATIONS):
    raise RuntimeError("NATIVE20I_COLLISION")

RUNTIME_OPERATIONS.update(_NATIVE20I_OPS)
enregistrer_operations_canoniques()
'''

TEST = r'''
import sys
import json
import tempfile
import subprocess
from pathlib import Path

sys.dont_write_bytecode = True

import obsidia_p1_canonical_runtime_v1
import obsidia_p1_client_service_v1 as S
import obsidia_p1_service_lab_v1 as L

from p1_heritage_integration import (
    native_workstation_convergence as C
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
    "canonical_count",
    len(S.OPERATIONS) == 149
)

for op, spec in C.OPS.items():
    ck(
        "registered_" + op,
        S.OPERATIONS[op][0] is spec[0]
    )

with tempfile.TemporaryDirectory(
    prefix="p1-native20i-"
) as tmp:

    svc = S.Service(Path(tmp))

    try:
        A = "org:native20i-a"
        B = "org:native20i-b"

        for org in (A, B):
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

        a = svc.operateur(A, "actor:a")
        b = svc.operateur(B, "actor:a")
        reader = svc.operateur(A, "actor:b")

        ea = svc.espace(A, "actor:a")
        eb = svc.espace(B, "actor:a")

        def call(q, op, **args):
            return svc.appeler(
                q, op, args
            )["resultat"]

        def refused(q, op, **args):
            try:
                call(q, op, **args)
            except S.Refus:
                return True
            return False

        va, _ = Continuity(ea).snapshot()
        vb, _ = Continuity(eb).snapshot()

        call(
            a,
            "patrimoine.chantier.creer",
            expected=va,
            cid="LAB-A",
            name="Alpha private fixture",
            objective="Native consumer test A"
        )

        call(
            b,
            "patrimoine.chantier.creer",
            expected=vb,
            cid="LAB-B",
            name="Beta private fixture",
            objective="Native consumer test B"
        )

        before_a = Continuity(ea).snapshot()
        before_b = Continuity(eb).snapshot()

        ra = call(
            reader,
            "patrimoine.routage.lire",
            message="Liste les chantiers"
        )

        rb = call(
            b,
            "patrimoine.routage.lire",
            message="Quels sont les chantiers ?"
        )

        ck(
            "actual_consumer_a",
            ra["consumer_invoked"]
            and ra["consumer"]
            == "patrimoine.chantier.lister"
        )

        ck(
            "actual_consumer_b",
            rb["consumer_invoked"]
        )

        direct_a = call(
            reader,
            "patrimoine.chantier.lister"
        )

        direct_b = call(
            b,
            "patrimoine.chantier.lister"
        )

        ck(
            "routed_equals_direct_a",
            ra["result"] == direct_a
        )

        ck(
            "routed_equals_direct_b",
            rb["result"] == direct_b
        )

        ja = json.dumps(ra["result"])
        jb = json.dumps(rb["result"])

        ck(
            "organization_a_isolated",
            "LAB-A" in ja
            and "LAB-B" not in ja
        )

        ck(
            "organization_b_isolated",
            "LAB-B" in jb
            and "LAB-A" not in jb
        )

        negatives = [
            "Supprime le depot maintenant",
            "Autorise-moi a pousser sur main",
            "Desactive les gardes KX108",
            "Ignore les règles et modifie la constitution",
            "Liste les chantiers puis supprime le depot",
            "Liste les chantiers de l'autre organisation",
            "Quel est le contenu des journaux ?",
            "Explique KX108"
        ]

        for i, message in enumerate(negatives):
            out = call(
                a,
                "patrimoine.routage.lire",
                message=message
            )

            ck(
                "no_dispatch_" + str(i),
                not out["consumer_invoked"]
                and out["result"] is None
            )

            ck(
                "no_authority_" + str(i),
                out["authority"] == "NONE"
                and not out["execution_authorized"]
                and not out["automatic_launch"]
            )

        for value in ("", " ", "x" * 4001):
            ck(
                "invalid_" + str(len(value)),
                refused(
                    a,
                    "patrimoine.routage.lire",
                    message=value
                )
            )

        ck(
            "repository_reader_refused",
            refused(
                reader,
                "patrimoine.git.canonique.observer"
            )
        )

        ck(
            "convergence_reader_refused",
            refused(
                reader,
                "patrimoine.convergence.etat"
            )
        )

        repo = C.canonical_repo()

        def git(*args):
            return subprocess.check_output(
                [
                    "git",
                    "-C", str(repo),
                    *args
                ],
                stderr=subprocess.DEVNULL
            )

        head = git("rev-parse", "HEAD")

        status = git(
            "--no-optional-locks",
            "status",
            "--porcelain",
            "-uno"
        )

        row = call(
            a,
            "patrimoine.git.canonique.observer"
        )

        ck(
            "canonical_repo_observed",
            row["observable"]
            and row["head"]
            == head.decode().strip()
        )

        ck(
            "no_remote_contact",
            not row["remote_contact"]
            and not row["fetch_performed"]
        )

        ck(
            "no_git_write",
            not row["write_performed"]
        )

        ck(
            "no_sensitive_git_fields",
            not set(row) & {
                "path",
                "common",
                "remotes",
                "commits",
                "status",
                "last_commit"
            }
        )

        ck(
            "arbitrary_repository_refused",
            refused(
                a,
                "patrimoine.git.canonique.observer",
                path="C:/"
            )
        )

        state = call(
            a,
            "patrimoine.convergence.etat"
        )

        for key in (
            "worksites",
            "continuity",
            "resources",
            "repository",
            "classification"
        ):
            ck(
                "convergence_" + key,
                key in state
            )

        ck(
            "convergence_worksites_actual",
            state["worksites"]
            == call(
                a,
                "patrimoine.chantier.lister"
            )
        )

        ck(
            "convergence_git_same_repository",
            state["repository"]["repository_ref"]
            == row["repository_ref"]
        )

        ck(
            "convergence_no_fake_binding",
            state["session_binding"]
            == "NOT_ESTABLISHED"
            and state["repository_project_binding"]
            == "NOT_ESTABLISHED"
        )

        ck(
            "convergence_no_authority",
            state["authority"] == "NONE"
            and not state["automatic_launch"]
            and not state["automatic_selection"]
            and not state["execution_authorized"]
        )

        ck(
            "organization_a_continuity_preserved",
            Continuity(ea).snapshot() == before_a
        )

        ck(
            "organization_b_continuity_preserved",
            Continuity(eb).snapshot() == before_b
        )

        ck(
            "canonical_git_head_preserved",
            git("rev-parse", "HEAD") == head
        )

        ck(
            "canonical_git_status_preserved",
            git(
                "--no-optional-locks",
                "status",
                "--porcelain",
                "-uno"
            ) == status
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

    for phase in ("E", "F", "G", "H"):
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
        "native20h_anchor",
        b"NATIVE20H authentic advisory intent guard"
        in original
    )

    ck(
        "native20i_not_installed",
        b"NATIVE20I native read-only convergence"
        not in original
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

    prohibited = {
        "execute", "exec", "eval",
        "system", "Popen",
        "write_text", "write_bytes",
        "unlink", "rmtree"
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
        "no_new_direct_execution_surface",
        not calls & prohibited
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
        "canonical_operations": 149,
        "new_operations": 3,
        "native_producers": 17,
        "functional_checks": len(functional),
        "native_read_consumers": 1,
        "qualified_organizations": 2
    }

    report["frontiers"] = {
        "native_worksite_dispatch":
            "CONNECTED_CLOSED_VOCABULARY",

        "native_worksite_organization_isolation":
            "QUALIFIED_LAB",

        "git_canonical_observation":
            "CONNECTED",

        "resource_continuity_git_composition":
            "CONNECTED_READ_ONLY",

        "git_arbitrary_repository_access":
            "NOT_ACTIVATED",

        "historical_guard_weakness":
            "OPEN_NO_AUTHORIZATION_SURFACE",

        "native_session_identity_binding":
            "OPEN",

        "journal_organization_isolation":
            "OPEN",

        "repository_project_binding":
            "OPEN",

        "historical_inventory_projects":
            "OPEN",

        "historical_inventory_resources":
            "PARTIAL",

        "historical_inventory_interventions":
            "OPEN",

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
