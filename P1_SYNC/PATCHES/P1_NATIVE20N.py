import sys
import os
import json
import hashlib
import shutil
import tempfile
import subprocess
from pathlib import Path

T = Path(sys.argv[1]).resolve()
ROOT = Path(sys.argv[2]).resolve() / "P1_SYNC"
PKG = T / "p1_heritage_integration"
RT = T / "obsidia_p1_canonical_runtime_v1.py"
MOD = PKG / "native_workstation_connected.py"
REPORT = ROOT / "REPORTS/NATIVE20N.json"
BACKUP = ROOT / "CHECKPOINTS/NATIVE20N_BEFORE.json"

report = {
    "schema": "p1/native20n/1",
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
        prefix=".native20n-",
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
"""Canonical consumption of explicitly published observations.

No service operation performs host discovery.
Publication is a local maintenance operation, not a
canonical organization operation or KX108 authorization.
"""

import copy
import hashlib
import json
import time

from obsidia_p1_client_service_v1 import Refus

from . import native_workstation_bindings as B
from . import native_workstation_inventory as I
from . import native_workstation_composed as C
from . import native_workstation_local as L
from .native_transaction import Continuity

GENRE = "patrimoine_host_observations"
REF = "registre"

MAX_AGE = 900

def require(ok, code):
    if not ok:
        raise Refus(code, 409)

def digest(kind, ref):
    return hashlib.sha256(
        (kind + "\0" + ref).encode("utf-8")
    ).hexdigest()

def state(e):
    obj = e.trouver(GENRE, REF)

    if obj is None:
        return 0, {
            "schema": "p1/host-observations/1",
            "items": {}
        }

    body = obj["corps"]

    require(
        body.get("schema") == "p1/host-observations/1"
        and isinstance(body.get("items"), dict),
        "HOST_PROJECTION_SCHEMA_INVALID"
    )

    return obj["version"], copy.deepcopy(body)

def publish_local(
    e,
    expected,
    binding_ref,
    observation_ref,
    include_journal=False,
    include_subagents=False
):
    """Explicit local publication into one native space.

    Not exposed through canonical operations.
    Local OS access remains the trust boundary.
    """

    bv, bindings = B.state(e)
    item = bindings["items"].get(binding_ref)

    require(
        item is not None
        and item["status"] == "DECLARED",
        "HOST_BINDING_NOT_ACTIVE"
    )

    require(
        item["resource_ref"]
        == digest(item["kind"], observation_ref),
        "HOST_REFERENCE_MISMATCH"
    )

    version, body = state(e)

    require(
        type(expected) is int
        and version == expected,
        "HOST_PROJECTION_VERSION_CHANGED"
    )

    kind = item["kind"]
    payload = {}

    if kind == "SESSION":
        rows = [
            row for row in L.sessions()["items"]
            if row["observation_ref"] == observation_ref
        ]

        require(
            len(rows) == 1,
            "HOST_SESSION_NOT_UNIQUE"
        )

        row = rows[0]

        payload["session"] = {
            k: row.get(k)
            for k in (
                "observation_ref",
                "tool",
                "updated_at",
                "source",
                "identity_status"
            )
        }

        if include_journal:
            payload["journal"] = L.journal(
                observation_ref
            )["summary"]

        if include_subagents:
            payload["subagents"] = {
                "observed_count": L.subagents(
                    observation_ref
                )["observed_count"],
                "mandate": "NOT_ESTABLISHED"
            }

    elif kind == "REPOSITORY":
        row = L.repository()["repository"]

        require(
            row["repository_ref"] == observation_ref,
            "HOST_REPOSITORY_MISMATCH"
        )

        payload["repository"] = {
            k: row.get(k)
            for k in (
                "repository_ref",
                "observable",
                "head",
                "ahead",
                "behind",
                "changes",
                "observed_at"
            )
        }

    elif kind == "COLLECTION":
        rows = [
            row for row in L.collections()["items"]
            if row["observation_ref"] == observation_ref
        ]

        require(bool(rows), "HOST_COLLECTION_UNKNOWN")

        payload["collection"] = C.collection_graph(rows)

    elif kind == "AGENT":
        rows = [
            row for row in L.adapters()["items"]
            if row["id"] == observation_ref
        ]

        require(
            len(rows) == 1,
            "HOST_ADAPTER_UNKNOWN"
        )

        payload["adapter"] = copy.deepcopy(rows[0])

    else:
        raise Refus(
            "HOST_OBSERVATION_KIND_UNSUPPORTED",
            409
        )

    require(
        B.state(e) == (bv, bindings),
        "HOST_BINDING_CHANGED"
    )

    body["items"][binding_ref] = {
        "binding_ref": binding_ref,
        "binding_digest": item["resource_ref"],
        "binding_kind": kind,
        "published_at": time.time(),
        "payload": payload,
        "provenance": "LOCAL_OS_PUBLICATION",
        "external_identity_authenticated": False,
        "execution_authorized": False
    }

    require(
        len(json.dumps(body).encode("utf-8")) <= 512000,
        "HOST_PROJECTION_LIMIT"
    )

    e.ecrire(
        GENRE,
        REF,
        body,
        attendu=version
    )

    return {
        "status": "HOST_PROJECTION_PUBLISHED",
        "version": version + 1,
        "authority": "NONE",
        "execution_authorized": False
    }

def current(e):
    before = B.state(e)
    pv, projections = state(e)
    now = time.time()

    rows = []

    for key, binding in before[1]["items"].items():
        if binding["status"] != "DECLARED":
            continue

        projection = projections["items"].get(key)

        if projection is None:
            continue

        if (
            projection["binding_digest"]
            != binding["resource_ref"]
            or projection["binding_kind"]
            != binding["kind"]
        ):
            continue

        age = now - projection["published_at"]

        if not 0 <= age <= MAX_AGE:
            continue

        rows.append({
            "binding_ref": key,
            "cid": binding["cid"],
            "kind": binding["kind"],
            "payload": copy.deepcopy(
                projection["payload"]
            )
        })

    require(
        B.state(e) == before,
        "HOST_BINDING_CHANGED"
    )

    require(
        state(e) == (pv, projections),
        "HOST_PROJECTION_CHANGED"
    )

    return rows

def envelope(items):
    return {
        **I.boundary(),
        "scope": "CURRENT_ORGANIZATION",
        "items": items,
        "host_discovery_performed": False,
        "host_live_read_performed": False,
        "external_identity_authenticated": False,
        "observation_mode": "PUBLISHED_PROJECTIONS"
    }

def select(e, field):
    return [
        {
            "binding_ref": row["binding_ref"],
            "cid": row["cid"],
            "observation": row["payload"][field]
        }
        for row in current(e)
        if field in row["payload"]
    ]

def agents(s, q, e):
    return envelope(select(e, "session"))

def adapters(s, q, e):
    return envelope(select(e, "adapter"))

def collections(s, q, e, declared):
    require(
        declared == [],
        "HOST_ARBITRARY_COLLECTION_ACCESS_REFUSED"
    )

    return envelope(select(e, "collection"))

def repository(s, q, e):
    return envelope(select(e, "repository"))

def session_projection(e, observation_ref, field):
    rows = [
        row for row in current(e)
        if row["kind"] == "SESSION"
        and row["payload"].get(
            "session", {}
        ).get("observation_ref") == observation_ref
        and field in row["payload"]
    ]

    require(
        bool(rows),
        "HOST_PROJECTION_NOT_AVAILABLE"
    )

    return envelope([
        {
            "binding_ref": row["binding_ref"],
            "cid": row["cid"],
            "observation": row["payload"][field]
        }
        for row in rows
    ])

def journal(s, q, e, observation_ref):
    return session_projection(
        e, observation_ref, "journal"
    )

def subagents(s, q, e, observation_ref):
    return session_projection(
        e, observation_ref, "subagents"
    )

def projects(s, q, e):
    result = B.projects(s, q, e)
    observations = current(e)

    for row in result["items"]:
        row["published_observations"] = [
            x for x in observations
            if x["cid"] == row["id"]
        ]

    return result

def resources(s, q, e):
    result = I.resources(s, q, e)

    result["published_adapters"] = select(
        e, "adapter"
    )

    result["published_sessions"] = select(
        e, "session"
    )

    result["allocation_authority"] = "NONE"

    return result

def interventions(s, q, e):
    result = I.interventions(s, q, e)
    native = C.native_intervention_projection(e)

    require(
        result["version"] == native["version"],
        "INTERVENTION_VERSION_CHANGED"
    )

    require(
        {x["id"] for x in result["items"]}
        == {x["id"] for x in native["items"]},
        "INTERVENTION_PROJECTION_DIVERGENCE"
    )

    result["native_projection"] = native

    return result

def convergence(s, q, e):
    before = Continuity(e).snapshot()
    bv = B.state(e)
    pv = state(e)

    result = B.convergence(s, q, e)

    result["projects"] = projects(s, q, e)
    result["resources"] = resources(s, q, e)
    result["interventions"] = interventions(s, q, e)
    result["published_observations"] = envelope(
        current(e)
    )

    require(
        Continuity(e).snapshot() == before,
        "CONTINUITY_CHANGED"
    )

    require(
        B.state(e) == bv and state(e) == pv,
        "OBSERVATION_CONTEXT_CHANGED"
    )

    return result

REPLACE = {
    "patrimoine.agents.observer": agents,
    "patrimoine.agents.journal.synthese": journal,
    "patrimoine.agents.sousagents.observer": subagents,
    "patrimoine.agents.adaptateurs.observer": adapters,
    "patrimoine.collections.proposer": collections,
    "patrimoine.git.canonique.observer": repository,
    "patrimoine.inventory.projects": projects,
    "patrimoine.inventory.resources": resources,
    "patrimoine.inventory.interventions": interventions,
    "ressource.inventaire.local": resources,
    "patrimoine.poste.etat": convergence,
    "patrimoine.convergence.etat": convergence
}
'''

SUFFIX = r'''

# NATIVE20N scoped published observation consumers
from p1_heritage_integration import native_workstation_connected as _NATIVE20N

for _op, _handler in _NATIVE20N.REPLACE.items():
    if _op not in RUNTIME_OPERATIONS:
        raise RuntimeError("NATIVE20N_MISSING_OPERATION:" + _op)
    _previous = RUNTIME_OPERATIONS[_op]
    RUNTIME_OPERATIONS[_op] = (_handler, *_previous[1:])

enregistrer_operations_canoniques()
'''

TEST = r'''
import json
import tempfile
from pathlib import Path
from unittest.mock import patch

import obsidia_p1_canonical_runtime_v1
import obsidia_p1_client_service_v1 as S
import obsidia_p1_service_lab_v1 as Lab

from p1_heritage_integration import (
    native_workstation_connected as C,
    native_workstation_bindings as B,
    native_workstation_local as L
)

from p1_heritage_integration.native_transaction import Continuity

checks = []

def ck(name, ok):
    checks.append({"name": name, "pass": bool(ok)})
    print("PASS" if ok else "FAIL", name)
    assert ok, name

def call(s, q, op, args=None):
    return s.appeler(q, op, args or {})["resultat"]

def refuse(name, fn):
    try:
        fn()
    except S.Refus:
        ck(name, True)
    else:
        ck(name, False)

ck("canonical_count_preserved", len(S.OPERATIONS) == 155)

for op, handler in C.REPLACE.items():
    ck("connected_" + op, S.OPERATIONS[op][0] is handler)

with tempfile.TemporaryDirectory() as tmp:
    svc = S.Service(Path(tmp))

    for org in ("org:native20n-a", "org:native20n-b"):
        Lab.etablir(svc, org)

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

    org = "org:native20n-a"
    a = svc.operateur(org, "actor:a")
    reader = svc.operateur(org, "actor:b")
    b = svc.operateur("org:native20n-b", "actor:a")
    ea = svc.espace(org, "actor:a")

    def v():
        return Continuity(ea).snapshot()[0]

    call(svc, a, "patrimoine.chantier.creer", {
        "expected": v(),
        "cid": "LAB-A",
        "name": "Native20N",
        "objective": "Scoped observation qualification"
    })

    call(svc, a, "patrimoine.session.declarer", {
        "expected": v()
    })

    call(svc, a, "patrimoine.chantier.selectionner", {
        "expected": v(),
        "cid": "LAB-A"
    })

    before = Continuity(ea).snapshot()

    sessions = L.sessions()["items"]
    collections = L.collections()["items"]
    repo = L.repository()["repository"]
    adapters = L.adapters()["items"]

    ck("real_session_available", bool(sessions))
    ck("real_collection_available", bool(collections))
    ck("real_repository_available", repo["observable"])
    ck("real_adapter_available", bool(adapters))

    ref = sessions[0]["observation_ref"]

    specs = [
        ("session-a", "SESSION", ref),
        (
            "collection-a",
            "COLLECTION",
            collections[0]["observation_ref"]
        ),
        (
            "repo-a",
            "REPOSITORY",
            repo["repository_ref"]
        ),
        (
            "agent-a",
            "AGENT",
            adapters[0]["id"]
        )
    ]

    for i, (key, kind, value) in enumerate(specs):
        call(
            svc, a,
            "patrimoine.rattachement.declarer",
            {
                "expected": i,
                "binding_ref": key,
                "cid": "LAB-A",
                "kind": kind,
                "resource_ref": value,
                "label": key
            }
        )

    ck(
        "declaration_does_not_publish",
        call(
            svc, a,
            "patrimoine.agents.observer"
        )["items"] == []
    )

    refuse(
        "journal_before_publication_refused",
        lambda: call(
            svc, a,
            "patrimoine.agents.journal.synthese",
            {"observation_ref": ref}
        )
    )

    for i, (key, kind, value) in enumerate(specs):
        out = C.publish_local(
            ea, i, key, value,
            include_journal=(kind == "SESSION"),
            include_subagents=(kind == "SESSION")
        )

        ck(
            "real_publication_" + key,
            out["status"] == "HOST_PROJECTION_PUBLISHED"
        )

    def forbidden(*args, **kwargs):
        raise AssertionError("UNEXPECTED_HOST_READ")

    with patch.object(L, "sessions", forbidden), \
         patch.object(L, "journal", forbidden), \
         patch.object(L, "subagents", forbidden), \
         patch.object(L, "repository", forbidden), \
         patch.object(L, "collections", forbidden), \
         patch.object(L, "adapters", forbidden):

        operations = [
            ("patrimoine.agents.observer", {}),
            (
                "patrimoine.agents.journal.synthese",
                {"observation_ref": ref}
            ),
            (
                "patrimoine.agents.sousagents.observer",
                {"observation_ref": ref}
            ),
            ("patrimoine.agents.adaptateurs.observer", {}),
            ("patrimoine.collections.proposer", {"declared": []}),
            ("patrimoine.git.canonique.observer", {})
        ]

        for op, args in operations:
            result = call(svc, a, op, args)

            ck(
                "real_projection_consumed_" + op,
                bool(result["items"])
                and not result["execution_authorized"]
            )

        ck(
            "foreign_observation_isolation",
            call(
                svc, b,
                "patrimoine.agents.observer"
            )["items"] == []
        )

        refuse(
            "foreign_journal_refused",
            lambda: call(
                svc, b,
                "patrimoine.agents.journal.synthese",
                {"observation_ref": ref}
            )
        )

        refuse(
            "reader_refused",
            lambda: call(
                svc, reader,
                "patrimoine.agents.observer"
            )
        )

        refuse(
            "arbitrary_collection_refused",
            lambda: call(
                svc, a,
                "patrimoine.collections.proposer",
                {"declared": [{"path": "C:\\"}]}
            )
        )

        p = call(
            svc, a,
            "patrimoine.inventory.projects"
        )

        ck(
            "persistent_projects_consume_observations",
            len(
                p["items"][0]["published_observations"]
            ) == 4
        )

        r = call(
            svc, a,
            "patrimoine.inventory.resources"
        )

        ck(
            "persistent_resources_consume_observations",
            len(r["published_adapters"]) == 1
            and len(r["published_sessions"]) == 1
        )

        result = call(
            svc, a,
            "patrimoine.convergence.etat"
        )

        ck(
            "canonical_convergence_consumes_observations",
            len(
                result["published_observations"]["items"]
            ) == 4
        )

        ck(
            "continuity_preserved",
            Continuity(ea).snapshot() == before
        )

        call(
            svc, a,
            "patrimoine.rattachement.revoquer",
            {
                "expected": 4,
                "binding_ref": "session-a"
            }
        )

        ck(
            "revoked_observation_hidden",
            call(
                svc, a,
                "patrimoine.agents.observer"
            )["items"] == []
        )

        refuse(
            "revoked_journal_refused",
            lambda: call(
                svc, a,
                "patrimoine.agents.journal.synthese",
                {"observation_ref": ref}
            )
        )

        refuse(
            "revoked_publication_refused",
            lambda: C.publish_local(
                ea, 4, "session-a", ref
            )
        )

    snapshot = C.state(ea)
    bindings = B.state(ea)

    svc.fermer()

    svc = S.Service(Path(tmp))
    ea = svc.espace(org, "actor:a")
    a = svc.operateur(org, "actor:a")

    ck("restart_projection_exact", C.state(ea) == snapshot)
    ck("restart_bindings_exact", B.state(ea) == bindings)

    ck(
        "restart_revocation_preserved",
        call(
            svc, a,
            "patrimoine.agents.observer"
        )["items"] == []
    )

    ck(
        "restart_other_projections_preserved",
        len(C.current(ea)) == 3
    )

    svc.fermer()

print("QUALIFICATION_JSON=" + json.dumps(checks))
'''

def main():
    ck("disk_reserve", shutil.disk_usage(T).free > 4 * 1024**3)

    fingerprints = {}

    for phase in "EFGHIJKLM":
        previous = load(ROOT / f"REPORTS/NATIVE20{phase}.json")

        ck("baseline_native20" + phase, previous["status"] == "PASS")

        fingerprints.update(previous["installed_files"])

    for name, expected in fingerprints.items():
        path = Path(name)
        ck("integrity_" + path.name, sha(path.read_bytes()) == expected)

    ck("new_module_absent", not MOD.exists())
    ck("backup_absent", not BACKUP.exists())

    old = RT.read_bytes()

    ck(
        "native20k_anchor",
        b"NATIVE20K" in old
    )

    candidate = old + SUFFIX.encode("utf-8")

    compile(candidate, str(RT), "exec")
    compile(SOURCE, str(MOD), "exec")

    ck("candidate_compilation", True)

    save(BACKUP, {
        "path": str(RT),
        "sha256": sha(old),
        "source_hex": old.hex(),
        "new_files": [str(MOD)]
    })

    for path, raw in (
        (MOD, SOURCE.encode("utf-8")),
        (RT, candidate)
    ):
        changed[path] = (
            path.read_bytes()
            if path.exists()
            else None
        )
        atomic(path, raw)

    result = subprocess.run(
        [sys.executable, "-B", "-c", TEST],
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
        print(result.stderr[-4000:])

    ck("functional_exit", result.returncode == 0)

    functional = json.loads(next(
        line.split("=", 1)[1]
        for line in result.stdout.splitlines()
        if line.startswith("QUALIFICATION_JSON=")
    ))

    ck(
        "functional_all_pass",
        bool(functional)
        and all(x["pass"] for x in functional)
    )

    ck("canonical_append_only", RT.read_bytes() == candidate)

    for name, expected in fingerprints.items():
        path = Path(name)

        if path != RT:
            ck(
                "preserved_" + path.name,
                sha(path.read_bytes()) == expected
            )

    report["functional_checks"] = functional

    report["installed_files"] = {
        str(path): sha(path.read_bytes())
        for path in (RT, MOD)
    }

    report["metrics"] = {
        "canonical_operations": 155,
        "native_producers": 17,
        "connected_existing_consumers": 12,
        "published_observer_consumers": 6,
        "qualified_publication_kinds": 4,
        "qualified_organizations": 2
    }

    report["frontiers"] = {
        "persistent_binding_consumption": "QUALIFIED_LAB",
        "canonical_projection_consumption": "QUALIFIED_LAB",
        "host_publication": "LOCAL_OS_TRUST_ONLY",
        "external_identity_authenticated": False,
        "independent_host_authorization": "NOT_ESTABLISHED",
        "native_lot06_nonempty_interventions": "OPEN",
        "historical_inventory_full_canonical_equivalence": "OPEN",
        "c1_c2_global_closure": False
    }

    report["status"] = "PASS"

try:
    main()

except Exception as exc:
    report["error"] = str(exc)

    for path, old in reversed(list(changed.items())):
        if old is None:
            path.unlink(missing_ok=True)
        else:
            atomic(path, old)

    if changed:
        report["rollback"] = "PERFORMED"

finally:
    report["passed"] = sum(x["pass"] for x in report["checks"])
    report["total"] = len(report["checks"])
    report["runtime_mutation"] = report["status"] == "PASS"
    report["kx108_mutation"] = False
    report["frontend_mutation"] = False

    save(REPORT, report)

    print("STATUS=", report["status"])
    print("INSTALLER_CHECKS=", report["passed"], "/", report["total"])
    print("FUNCTIONAL_CHECKS=", len(report.get("functional_checks", [])))
    print("METRICS=", json.dumps(report.get("metrics", {})))
    print("RUNTIME_MUTATION=", report["runtime_mutation"])
    print("RELEASE=HOLD")

sys.exit(0 if report["status"] == "PASS" else 1)
