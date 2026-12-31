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

MODULE = PKG / "native_workstation_bindings.py"
REPORT = ROOT / "REPORTS/NATIVE20K.json"
BACKUP = ROOT / "CHECKPOINTS/NATIVE20K_BEFORE.json"

report = {
    "schema": "p1/native20k/1",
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
        prefix=".native20k-",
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
"""Persistent work associations, without execution authority."""

import re
import copy
import hashlib

from obsidia_p1_client_service_v1 import Refus

from . import native_operations as N
from . import native_workstation_inventory as I
from .native_transaction import Continuity

GENRE = "patrimoine_work_associations"
REF = "registre"

KINDS = {
    "SESSION",
    "AGENT",
    "REPOSITORY",
    "COLLECTION",
    "MACHINE",
    "TOOL"
}

def require(ok, code):
    if not ok:
        raise Refus(code, 409)

def identity(value):
    require(
        isinstance(value, str)
        and re.fullmatch(
            r"[A-Za-z0-9_-]{1,80}",
            value
        ) is not None,
        "WORK_ASSOCIATION_ID_INVALID"
    )
    return value

def boundary():
    return {
        **I.boundary(),
        "external_identity_authenticated": False,
        "host_read_authorized": False,
        "founder_key_required": False
    }

def state(e):
    obj = e.trouver(GENRE, REF)

    if obj is None:
        return 0, {
            "schema": "p1/work-associations/1",
            "items": {}
        }

    body = obj["corps"]

    require(
        body.get("schema")
        == "p1/work-associations/1"
        and isinstance(body.get("items"), dict),
        "WORK_ASSOCIATION_SCHEMA_INVALID"
    )

    return obj["version"], copy.deepcopy(body)

def persist(e, expected, body):
    import json

    require(
        len(
            json.dumps(
                body,
                ensure_ascii=False
            ).encode("utf-8")
        ) <= 512000,
        "WORK_ASSOCIATION_LIMIT"
    )

    e.ecrire(
        GENRE,
        REF,
        body,
        attendu=expected
    )

def declare(
    s, q, e,
    expected,
    binding_ref,
    cid,
    kind,
    resource_ref,
    label
):
    identity(binding_ref)
    identity(cid)

    require(
        kind in KINDS,
        "WORK_ASSOCIATION_KIND_INVALID"
    )

    require(
        isinstance(resource_ref, str)
        and 0 < len(resource_ref) <= 512
        and not any(
            ord(c) < 32
            for c in resource_ref
        ),
        "WORK_RESOURCE_REF_INVALID"
    )

    require(
        isinstance(label, str)
        and 0 < len(label) <= 200,
        "WORK_LABEL_INVALID"
    )

    continuity = Continuity(e).snapshot()

    require(
        cid in continuity[1]["lot05"]["chantiers"],
        "WORKSITE_UNKNOWN"
    )

    version, body = state(e)

    require(
        type(expected) is int
        and expected == version,
        "WORK_ASSOCIATION_VERSION_CHANGED"
    )

    require(
        binding_ref not in body["items"],
        "WORK_ASSOCIATION_ALREADY_EXISTS"
    )

    require(
        len(body["items"]) < 500,
        "WORK_ASSOCIATION_COUNT_LIMIT"
    )

    # No raw host path or external session ID
    # is exported by the association registry.
    resource_digest = hashlib.sha256(
        (kind + "\0" + resource_ref).encode("utf-8")
    ).hexdigest()

    body["items"][binding_ref] = {
        "id": binding_ref,
        "cid": cid,
        "kind": kind,
        "resource_ref": resource_digest,
        "label": label,
        "declared_by_session": N.sid(q),
        "status": "DECLARED",
        "provenance": "WORK_ASSOCIATION_DECLARATION",
        "external_identity_authenticated": False,
        "host_read_authorized": False
    }

    require(
        Continuity(e).snapshot() == continuity,
        "WORKSITE_CHANGED"
    )

    persist(e, version, body)

    return {
        **boundary(),
        "status": "WORK_ASSOCIATION_DECLARED",
        "binding_ref": binding_ref,
        "version": version + 1,
        "active_worksite_changed": False
    }

def revoke(s, q, e, expected, binding_ref):
    identity(binding_ref)

    version, body = state(e)

    require(
        type(expected) is int
        and expected == version,
        "WORK_ASSOCIATION_VERSION_CHANGED"
    )

    item = body["items"].get(binding_ref)

    require(
        item is not None,
        "WORK_ASSOCIATION_UNKNOWN"
    )

    require(
        item["status"] == "DECLARED",
        "WORK_ASSOCIATION_NOT_ACTIVE"
    )

    item["status"] = "REVOKED"
    item["revoked_by_session"] = N.sid(q)

    persist(e, version, body)

    return {
        **boundary(),
        "status": "WORK_ASSOCIATION_REVOKED",
        "binding_ref": binding_ref,
        "version": version + 1,
        "active_worksite_changed": False
    }

def listing(s, q, e, cid=None):
    version, body = state(e)

    if cid is not None:
        identity(cid)

        require(
            cid in Continuity(e).snapshot()[1]
            ["lot05"]["chantiers"],
            "WORKSITE_UNKNOWN"
        )

    items = [
        copy.deepcopy(item)
        for _, item in sorted(
            body["items"].items()
        )
        if cid is None or item["cid"] == cid
    ]

    return {
        **boundary(),
        "scope": "CURRENT_ORGANIZATION",
        "version": version,
        "items": items,
        "active_count": sum(
            item["status"] == "DECLARED"
            for item in items
        )
    }

def projects(s, q, e):
    result = I.projects(s, q, e)
    associations = listing(s, q, e)

    for item in result["items"]:
        item["work_associations"] = [
            row
            for row in associations["items"]
            if row["cid"] == item["id"]
            and row["status"] == "DECLARED"
        ]

    result["association_version"] = (
        associations["version"]
    )

    result["external_identity_authenticated"] = False
    result["host_read_authorized"] = False

    return result

def convergence(s, q, e):
    before = Continuity(e).snapshot()
    bindings_before = state(e)

    result = I.convergence(s, q, e)

    result["projects"] = projects(s, q, e)
    result["work_associations"] = listing(s, q, e)

    require(
        Continuity(e).snapshot() == before,
        "WORK_CONTINUITY_CHANGED"
    )

    require(
        state(e) == bindings_before,
        "WORK_ASSOCIATION_VERSION_CHANGED"
    )

    return result

OPS = {
    "patrimoine.rattachement.declarer": (
        declare,
        "ORGANISER",
        (
            "expected",
            "binding_ref",
            "cid",
            "kind",
            "resource_ref",
            "label"
        ),
        ()
    ),
    "patrimoine.rattachement.revoquer": (
        revoke,
        "ORGANISER",
        ("expected", "binding_ref"),
        ()
    ),
    "patrimoine.rattachement.lister": (
        listing,
        "ORGANISER",
        (),
        ("cid",)
    )
}

REPLACE = {
    "patrimoine.inventory.projects": projects,
    "patrimoine.poste.etat": convergence,
    "patrimoine.convergence.etat": convergence
}
'''

SUFFIX = b'''

# NATIVE20K persistent work associations
from p1_heritage_integration import native_workstation_bindings as _NATIVE20K

if set(_NATIVE20K.OPS) & set(S.OPERATIONS):
    raise RuntimeError("NATIVE20K_COLLISION")

for _op, _handler in _NATIVE20K.REPLACE.items():
    if _op not in RUNTIME_OPERATIONS:
        raise RuntimeError("NATIVE20K_OWNER_MISSING:" + _op)
    _previous = RUNTIME_OPERATIONS[_op]
    RUNTIME_OPERATIONS[_op] = (_handler, *_previous[1:])

RUNTIME_OPERATIONS.update(_NATIVE20K.OPS)
enregistrer_operations_canoniques()
'''

TEST = r'''
import sys
import json
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True

import obsidia_p1_canonical_runtime_v1
import obsidia_p1_client_service_v1 as S
import obsidia_p1_service_lab_v1 as L

from p1_heritage_integration import (
    native_workstation_bindings as B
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

ck("canonical_count", len(S.OPERATIONS) == 155)

for op, spec in B.OPS.items():
    ck(
        "registered_" + op,
        S.OPERATIONS[op][0] is spec[0]
    )

with tempfile.TemporaryDirectory(
    prefix="p1-native20k-"
) as tmp:

    svc = S.Service(Path(tmp))

    org_a = "org:native20k-a"
    org_b = "org:native20k-b"

    def contexts():
        return (
            svc.operateur(org_a, "actor:a"),
            svc.operateur(org_b, "actor:a"),
            svc.operateur(org_a, "actor:b"),
            svc.espace(org_a, "actor:a"),
            svc.espace(org_b, "actor:a")
        )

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

    D = "patrimoine.rattachement.declarer"
    R = "patrimoine.rattachement.revoquer"
    Q = "patrimoine.rattachement.lister"
    P = "patrimoine.inventory.projects"

    try:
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

        a, b, reader, ea, eb = contexts()

        for q, e, cid in (
            (a, ea, "LAB-A"),
            (a, ea, "LAB-B"),
            (b, eb, "LAB-C")
        ):
            v, _ = Continuity(e).snapshot()

            call(
                q,
                "patrimoine.chantier.creer",
                expected=v,
                cid=cid,
                name=cid,
                objective="Work association test"
            )

        v, _ = Continuity(ea).snapshot()

        call(
            a,
            "patrimoine.session.declarer",
            expected=v
        )

        v, _ = Continuity(ea).snapshot()

        call(
            a,
            "patrimoine.chantier.selectionner",
            expected=v,
            cid="LAB-A"
        )

        before_a = Continuity(ea).snapshot()
        before_b = Continuity(eb).snapshot()

        rows = [
            ("SESSION", "session-a", "LAB-A"),
            ("SESSION", "session-b", "LAB-B"),
            ("AGENT", "claude-shared", "LAB-A"),
            ("AGENT", "claude-shared", "LAB-B"),
            ("MACHINE", "machine-shared", "LAB-A"),
            ("MACHINE", "machine-shared", "LAB-B"),
            ("REPOSITORY", "repo-a", "LAB-A"),
            ("COLLECTION", "folder-b", "LAB-B"),
            ("TOOL", "python-shared", "LAB-B")
        ]

        for i, (kind, ref, cid) in enumerate(rows):
            out = call(
                a, D,
                expected=i,
                binding_ref="binding-" + str(i),
                cid=cid,
                kind=kind,
                resource_ref=ref,
                label=kind + "-" + str(i)
            )

            ck(
                "association_persisted_" + str(i),
                out["version"] == i + 1
            )

            ck(
                "no_authority_" + str(i),
                out["authority"] == "NONE"
                and not out["host_read_authorized"]
                and not out["execution_authorized"]
                and not out["founder_key_required"]
            )

        inventory = call(a, Q)

        ck(
            "all_associations_present",
            inventory["active_count"] == 9
        )

        by_id = {
            x["id"]: x
            for x in inventory["items"]
        }

        ck(
            "shared_agent",
            by_id["binding-2"]["resource_ref"]
            == by_id["binding-3"]["resource_ref"]
        )

        ck(
            "shared_machine",
            by_id["binding-4"]["resource_ref"]
            == by_id["binding-5"]["resource_ref"]
        )

        ck(
            "distinct_sessions",
            by_id["binding-0"]["resource_ref"]
            != by_id["binding-1"]["resource_ref"]
        )

        ck(
            "raw_external_ref_not_exported",
            "claude-shared"
            not in json.dumps(inventory)
        )

        ck(
            "organization_b_empty",
            call(b, Q)["items"] == []
        )

        ck(
            "organization_b_cannot_read_a",
            refused(b, Q, cid="LAB-A")
        )

        ck(
            "reader_refused",
            refused(reader, Q)
        )

        invalid = {
            "expected": 9,
            "binding_ref": "negative",
            "cid": "LAB-A",
            "kind": "SESSION",
            "resource_ref": "test",
            "label": "Negative"
        }

        ck(
            "foreign_worksite_refused",
            refused(
                b, D,
                **{**invalid, "expected": 0}
            )
        )

        ck(
            "stale_version_refused",
            refused(
                a, D,
                **{**invalid, "expected": 8}
            )
        )

        ck(
            "invalid_kind_refused",
            refused(
                a, D,
                **{**invalid, "kind": "AUTHORITY"}
            )
        )

        ck(
            "duplicate_refused",
            refused(
                a, D,
                **{
                    **invalid,
                    "binding_ref": "binding-0"
                }
            )
        )

        ck(
            "foreign_revocation_refused",
            refused(
                b, R,
                expected=0,
                binding_ref="binding-0"
            )
        )

        pa = call(a, P)

        ck(
            "projects_consume_associations",
            sum(
                len(x["work_associations"])
                for x in pa["items"]
            ) == 9
        )

        ck(
            "consultation_keeps_active_worksite",
            Continuity(ea).snapshot() == before_a
        )

        ck(
            "organization_b_unchanged",
            Continuity(eb).snapshot() == before_b
        )

        ck(
            "declaration_does_not_unlock_journal",
            refused(
                a,
                "patrimoine.agents.journal.synthese",
                observation_ref="a" * 64
            )
        )

        ck(
            "declaration_does_not_unlock_git",
            refused(
                a,
                "patrimoine.git.canonique.observer"
            )
        )

        out = call(
            a, R,
            expected=9,
            binding_ref="binding-0"
        )

        ck(
            "revocation_persisted",
            out["version"] == 10
        )

        ck(
            "revocation_removes_active_association",
            call(a, Q)["active_count"] == 8
        )

        ck(
            "revoked_record_preserved",
            any(
                x["id"] == "binding-0"
                and x["status"] == "REVOKED"
                for x in call(a, Q)["items"]
            )
        )

        ck(
            "repeat_revocation_refused",
            refused(
                a, R,
                expected=10,
                binding_ref="binding-0"
            )
        )

        final_state = call(a, Q)

        svc.fermer()
        svc = S.Service(Path(tmp))

        a, b, reader, ea, eb = contexts()

        ck(
            "restart_exact_associations",
            call(a, Q) == final_state
        )

        ck(
            "restart_continuity_preserved",
            Continuity(ea).snapshot() == before_a
        )

        ck(
            "restart_foreign_isolation",
            call(b, Q)["items"] == []
        )

        composed = call(
            a,
            "patrimoine.convergence.etat"
        )

        ck(
            "convergence_consumes_registry",
            composed["work_associations"]
            == final_state
        )

        ck(
            "convergence_no_execution",
            not composed["execution_authorized"]
            and composed["authority"] == "NONE"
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

    for phase in ("E", "F", "G", "H", "I", "J"):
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

    ck("new_module_absent", not MODULE.exists())
    ck("backup_absent", not BACKUP.exists())

    original = RT.read_bytes()

    ck(
        "native20j_anchor",
        b"NATIVE20J organization inventory boundary"
        in original
    )

    candidates = {
        MODULE: SOURCE.encode("utf-8"),
        RT: original + SUFFIX
    }

    for path, raw in candidates.items():
        compile(raw, str(path), "exec")

    ck("candidate_compilation", True)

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
        "canonical_operations": 155,
        "new_operations": 3,
        "native_producers": 17,
        "functional_checks": len(functional),
        "qualified_organizations": 2,
        "association_kinds": 6,
        "host_operations_held": 6
    }

    report["frontiers"] = {
        "work_association_registry":
            "NATIVE_CONNECTED",
        "resource_mutualization":
            "DECLARATIVE_ASSOCIATIONS_QUALIFIED",
        "restart":
            "QUALIFIED_LOCAL_LAB",
        "revocation":
            "WORK_ASSOCIATION_QUALIFIED",
        "external_identity":
            "NOT_AUTHENTICATED",
        "host_observer_restoration":
            "OPEN",
        "historical_inventory_full_equivalence":
            "NOT_ESTABLISHED",
        "positive_nonempty_interventions":
            "OPEN",
        "cross_registry_atomicity":
            "NOT_ESTABLISHED",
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
