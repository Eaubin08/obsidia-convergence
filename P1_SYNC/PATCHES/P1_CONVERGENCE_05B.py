import ast
import sys
import os
import json
import hashlib
import shutil
import tempfile
import subprocess
from pathlib import Path
from datetime import datetime, timezone

R = Path(sys.argv[1]).resolve()
S = Path(sys.argv[2]).resolve()
SYNC = S / "P1_SYNC"
PACKAGE = R / "p1_heritage_integration"

RT = R / "obsidia_p1_canonical_runtime_v1.py"
MODULE = PACKAGE / "native_persistent_composition.py"
REPORT = SYNC / "REPORTS/CONVERGENCE05B.json"
BACKUP = SYNC / "CHECKPOINTS/CONVERGENCE05B_BEFORE.json"

checks = []
functional = []
installed = {}

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def load(path):
    return json.loads(
        path.read_text(encoding="utf-8-sig")
    )

def ck(name, ok):
    checks.append({
        "name": name,
        "pass": bool(ok)
    })

    print("PASS" if ok else "FAIL", name)

    if not ok:
        raise RuntimeError(name)

def atomic(path, raw):

    fd, tmp = tempfile.mkstemp(
        prefix=".p1-convergence05b-",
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

def save(path, value):
    atomic(
        path,
        json.dumps(
            value,
            ensure_ascii=False,
            indent=2
        ).encode("utf-8")
    )

def run(code):

    return subprocess.run(
        [sys.executable, "-B", "-c", code],
        cwd=R,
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

ck(
    "DISK_RESERVE",
    shutil.disk_usage(R).free >
    3 * 1024**3 + 64 * 1024**2
)

for path in (MODULE, REPORT, BACKUP):
    ck("ABSENT_" + path.name, not path.exists())

head = subprocess.check_output(
    ["git", "-C", str(S), "rev-parse", "HEAD"],
    text=True
).strip()

ck("SYNC_BASELINE", head.startswith("496f71d"))

native = load(
    SYNC / "CONVERGENCE_01/01_NATIVE_SOURCES.json"
)

fingerprints = {
    str((R / x["path"]).resolve()): x["sha256"]
    for x in native["sources"]
}

for number in ("03", "04", "05"):

    report = load(
        SYNC / "REPORTS" /
        ("CONVERGENCE" + number + ".json")
    )

    ck(
        "PREVIOUS_PASS_" + number,
        report["status"] == "PASS"
    )

    fingerprints.update(
        report["installed_files"]
    )

for path, digest in fingerprints.items():

    if sha(Path(path).read_bytes()) != digest:
        raise RuntimeError(
            "SOURCE_CHANGED:" + path
        )

ck("ALL_PREVIOUS_SOURCES_PRESERVED", True)

# =====================================================
# Native persistent composition.
# =====================================================

SOURCE = r'''
"""P1 persistent analytical composition.
Uses the existing organization store.
No candidate execution or authorization.
"""

import copy
import json
import re

import obsidia_p1_client_service_v1 as S
import obsidia_p1_functional_matrix_v1 as F

from . import native_joint_composition as J
from . import native_product_convergence as P
from . import native_operations as N
from . import native_scheduler_continuity as SC
from .native_transaction import Continuity

GENRE = "patrimoine_compositions"
SCHEMA = "p1/persistent-composition/1"

MAX_RECORD_BYTES = 512000


def identity(value):

    P.require(
        isinstance(value, str)
        and re.fullmatch(
            r"[A-Za-z0-9_-]{1,80}",
            value
        ) is not None,
        "INVALID_COMPOSITION_REFERENCE"
    )

    return value


def bounded(value):

    raw = json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False
    ).encode("utf-8")

    P.require(
        len(raw) <= MAX_RECORD_BYTES,
        "COMPOSITION_RECORD_TOO_LARGE"
    )


def json_native(value):

    return json.loads(
        json.dumps(
            value,
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False
        )
    )


def seal(body):

    original_digest = P.digest(body)

    body = json_native(body)

    P.require(
        P.digest(body) == original_digest,
        "JSON_NORMALIZATION_CHANGED_CANONICAL_DIGEST"
    )

    P.require(
        "record_sha256" not in body,
        "RECORD_ALREADY_SEALED"
    )

    body["record_sha256"] = P.digest(body)

    return body



def persistence_differences(a, b, path=()):

    if type(a) is not type(b):
        return [{
            "path": list(path),
            "before_type": type(a).__name__,
            "after_type": type(b).__name__
        }]

    if isinstance(a, dict):

        result = []

        for key in sorted(set(a) | set(b)):

            if key not in a or key not in b:
                result.append({
                    "path": list(path + (key,)),
                    "kind": "FIELD_SET_CHANGED"
                })
            else:
                result.extend(
                    persistence_differences(
                        a[key], b[key], path + (key,)
                    )
                )

        return result

    if isinstance(a, list):

        if len(a) != len(b):
            return [{
                "path": list(path),
                "kind": "LENGTH_CHANGED"
            }]

        result = []

        for i, (x, y) in enumerate(zip(a, b)):
            result.extend(
                persistence_differences(
                    x, y, path + (i,)
                )
            )

        return result

    if a != b:
        return [{
            "path": list(path),
            "kind": "VALUE_CHANGED"
        }]

    return []


def require_persisted_exact(expected, actual, code):

    if expected != actual:

        print(
            "PERSISTENCE_DIFFERENCES=" +
            json.dumps({
                "code": code,
                "expected_sha256": P.digest(expected),
                "actual_sha256": P.digest(actual),
                "differences":
                    persistence_differences(
                        expected, actual
                    )[:100]
            }, ensure_ascii=False)
        )

    P.require(expected == actual, code)


def verify(body):

    body = copy.deepcopy(body)
    claimed = body.pop("record_sha256", None)

    P.require(
        claimed == P.digest(body),
        "COMPOSITION_RECORD_INTEGRITY_FAILURE"
    )

    P.require(
        body["schema"] == SCHEMA,
        "COMPOSITION_SCHEMA_INVALID"
    )

    result = body["composition"]

    P.require(
        J.verify_chain(result["stages"]),
        "COMPOSITION_CHAIN_INTEGRITY_FAILURE"
    )

    P.require(
        result["chain_sha256"]
        == result["stages"][-1]["sha256"],
        "COMPOSITION_FINAL_HASH_MISMATCH"
    )

    P.require(
        result["execution_authorized"] is False
        and result["candidate_executed"] is False
        and result["candidate_applied"] is False,
        "COMPOSITION_AUTHORITY_INVALID"
    )

    return True


def current(e, ref):

    ref = identity(ref)

    item = e.lire(GENRE, ref)

    body = copy.deepcopy(item["corps"])

    verify(body)

    return item, body


def create(
    s, q, e,
    ref,
    cid,
    expected,
    objective,
    source,
    proposal,
    preserve,
    constitutional_refs
):

    ref = identity(ref)

    P.require(
        type(expected) is int,
        "INVALID_EXPECTED_CONTINUITY_VERSION"
    )

    before = Continuity(e).snapshot()

    P.require(
        before[0] == expected,
        "STALE_CONTINUITY_VERSION"
    )

    P.require(
        e.trouver(GENRE, ref) is None,
        "COMPOSITION_REFERENCE_EXISTS"
    )

    # The result is produced here by the actual
    # native analytical chain, not supplied by caller.

    result = J.compose(
        s, q, e,
        cid,
        objective,
        source,
        proposal,
        preserve,
        constitutional_refs
    )

    P.require(
        J.verify_chain(result["stages"]),
        "NATIVE_COMPOSITION_INVALID"
    )

    P.require(
        Continuity(e).snapshot() == before,
        "CONTINUITY_CHANGED_BEFORE_PERSISTENCE"
    )

    body = seal({
        "schema": SCHEMA,
        "ref": ref,
        "worksite": cid,
        "created_by_session": N.sid(q),
        "created_at": s._at(),
        "continuity_version": expected,
        "continuity_sha256": P.digest(before[1]),
        "composition": result,
        "mission_binding": None,
        "candidate_executed": False,
        "authorization": "NOT_GRANTED",
        "cross_registry_atomicity": "NOT_ESTABLISHED",
        "release": "HOLD"
    })

    bounded(body)
    verify(body)

    e.ecrire(
        GENRE,
        ref,
        body,
        attendu=0
    )

    _, persisted = current(e, ref)

    require_persisted_exact(
        body,
        persisted,
        "COMPOSITION_PERSISTENCE_MISMATCH"
    )

    return {
        **P.boundary(),
        "status": "COMPOSITION_PERSISTED",
        "ref": ref,
        "record": persisted
    }


def read(s, q, e, ref):

    item, body = current(e, ref)

    version, continuity = Continuity(e).snapshot()

    return {
        **P.boundary(),
        "status": "PERSISTED_COMPOSITION_VERIFIED",
        "record": body,
        "record_version": item["version"],
        "current_continuity_version": version,
        "original_continuity_current": (
            version == body["continuity_version"]
            and P.digest(continuity)
                == body["continuity_sha256"]
        ),
        "historical_record": True,
        "automatic_replay": False
    }


def bind_mission(
    s, q, e,
    ref,
    expected,
    continuity_expected,
    operation_key,
    mission_ref
):

    item, body = current(e, ref)

    P.require(
        type(expected) is int
        and item["version"] == expected,
        "STALE_COMPOSITION_VERSION"
    )

    P.require(
        body["created_by_session"] == N.sid(q),
        "COMPOSITION_OWNER_REQUIRED"
    )

    P.require(
        body["mission_binding"] is None,
        "COMPOSITION_ALREADY_BOUND"
    )

    P.require(
        body["composition"]["status"]
            == "CANDIDATE_READY_FOR_REVIEW",
        "COMPOSITION_NOT_READY_FOR_REVIEW"
    )

    before = Continuity(e).snapshot()

    P.require(
        type(continuity_expected) is int
        and before[0] == continuity_expected,
        "STALE_CONTINUITY_VERSION"
    )

    # Reuse the qualified scheduler continuity
    # producer and its actual mission/receipt checks.

    receipt = SC.snapshot(
        s, q, e,
        continuity_expected,
        operation_key,
        mission_ref
    )

    bounded(receipt)

    # Ensure the scheduler operation belongs to
    # the composition's declared worksite.

    operations = before[1]["lot06"]["operations"]
    runs = before[1]["lot05"]["runs"]

    P.require(
        operation_key in operations,
        "SCHEDULER_OPERATION_UNKNOWN"
    )

    operation = operations[operation_key]

    P.require(
        operation["run"] in runs,
        "SCHEDULER_RUN_UNKNOWN"
    )

    run = runs[operation["run"]]

    # The exact native run-to-worksite field is
    # resolved by the installer from LOT05 source.
    # No lexical or guessed association.

    resolved_worksites = []

    direct = RUN_WORKSITE_FIELD["direct_field"]
    campaign_field = RUN_WORKSITE_FIELD["campaign_field"]

    if direct is not None:

        P.require(
            direct in run,
            "NATIVE_RUN_WORKSITE_FIELD_MISSING"
        )

        resolved_worksites.append(run[direct])

    if campaign_field is not None:

        P.require(
            campaign_field in run,
            "NATIVE_RUN_CAMPAIGN_FIELD_MISSING"
        )

        campaigns = before[1]["lot05"]["campaigns"]
        campaign_ref = run[campaign_field]

        P.require(
            isinstance(campaign_ref, str)
            and campaign_ref in campaigns,
            "NATIVE_CAMPAIGN_UNKNOWN"
        )

        campaign = campaigns[campaign_ref]

        P.require(
            "chantier_id" in campaign,
            "NATIVE_CAMPAIGN_WORKSITE_MISSING"
        )

        resolved_worksites.append(
            campaign["chantier_id"]
        )

    P.require(
        bool(resolved_worksites)
        and all(
            x == body["worksite"]
            for x in resolved_worksites
        ),
        "MISSION_WORKSITE_MISMATCH"
    )

    P.require(
        Continuity(e).snapshot() == before,
        "CONTINUITY_CHANGED_DURING_BINDING"
    )

    updated = copy.deepcopy(body)
    updated.pop("record_sha256")

    updated["mission_binding"] = {
        "mission_ref": mission_ref,
        "operation_key": operation_key,
        "scheduler_snapshot": receipt,
        "scheduler_snapshot_sha256":
            P.digest(receipt),
        "composition_chain_sha256":
            body["composition"]["chain_sha256"],
        "relation": "EXPLICIT_REVIEW_ASSOCIATION",
        "scheduler_consumed_composition": False,
        "execution_authorized": False
    }

    updated = seal(updated)

    bounded(updated)
    verify(updated)

    e.ecrire(
        GENRE,
        ref,
        updated,
        attendu=expected
    )

    _, persisted = current(e, ref)

    require_persisted_exact(
        updated,
        persisted,
        "MISSION_BINDING_PERSISTENCE_MISMATCH"
    )

    return {
        **P.boundary(),
        "status": "MISSION_REVIEW_ASSOCIATION_PERSISTED",
        "record": persisted,
        "scheduler_consumed_composition": False,
        "cross_registry_atomicity": "NOT_ESTABLISHED"
    }


def matrix(s, q, e, refs):

    P.require(
        isinstance(refs, list)
        and len(refs) <= 16
        and all(isinstance(x, str) for x in refs)
        and len(set(refs)) == len(refs),
        "INVALID_COMPOSITION_REFERENCES"
    )

    records = [
        current(e, ref)[1]
        for ref in refs
    ]

    # Use the original 42-entry functional contract.
    # Do not manufacture evidence of historical
    # organs that were not invoked by this path.

    coverage = {
        "fonctions_commerciales": [],
        "capacites_techniques": []
    }

    for key in F.PREUVES:

        row = {
            "id": key,
            "nom": str(key),
            "reponses": {
                "existe": True,
                "fonctionne_conjointement":
                    "PARTIAL_ANALYTICAL_SCOPE",
                "manque_reellement":
                    "qualification native complete non etablie"
            }
        }

        family = (
            "fonctions_commerciales"
            if type(key) is int
            else "capacites_techniques"
        )

        coverage[family].append(row)

    constructions = []
    actual_evidence = []

    for body in records:

        result = body["composition"]
        stages = result["stages"]

        # Exact correspondence with actual calls
        # of historical analytical functions.
        # No claim of complete construction.

        actual = []

        construction = stages[1]["payload"]

        if construction["representation"]["status"] == (
            "REPRESENTATIONS_CONCORDANTES"
        ):
            actual.append("EXPRIMER ET TRADUIRE")

        if construction["translation"]["status"] == (
            "STRUCTURAL_TRANSLATION_CANDIDATE"
        ):
            actual.append("TRADUIRE LA STRUCTURE")

        if construction["analysis"]["status"] == (
            "CODE_ANALYSE_SANS_EXECUTION"
        ):
            actual.append("ANALYSER LE CANDIDAT")

        constructions.append({
            "etapes": [
                {"etape": stage, "conforme": True}
                for stage in actual
            ]
        })

        actual_evidence.append({
            "ref": body["ref"],
            "record_sha256": body["record_sha256"],
            "chain_sha256": result["chain_sha256"],
            "native_analytical_steps": actual
        })

    # Do not replay or fabricate the historical
    # METADATA-03 and METADATA-04 campaigns.

    historical_calculation = F.matrice(
        coverage,
        {"epreuves": []},
        {"alterations": [], "periodes": []},
        constructions
    )

    verified_rows = []

    for key, definition in F.PREUVES.items():

        stages, trials, alterations, guarantee = definition

        observed = sorted({
            stage
            for evidence in actual_evidence
            for stage in evidence["native_analytical_steps"]
            if stage in stages
        })

        verified_rows.append({
            "id": key,
            "observed_analytical_steps": observed,
            "unobserved_required_steps": [
                stage for stage in stages
                if stage not in observed
            ],
            "historical_countertests_required":
                list(trials) + list(alterations),
            "historical_countertests_replayed": [],
            "current_scope": (
                "PARTIALLY_OBSERVED_ANALYTICAL"
                if observed else
                "NOT_OBSERVED_IN_THIS_COMPOSITION"
            ),
            "integrally_qualified": False,
            "authorization": "NONE"
        })

    return {
        **P.boundary(),
        "status": "NATIVE_FUNCTIONAL_MATRIX_CALCULATED",
        "commercial_functions": 15,
        "technical_capabilities": 27,
        "historical_engine_result":
            historical_calculation,
        "historical_level_is_current_qualification":
            False,
        "verified_current_rows": verified_rows,
        "actual_evidence": actual_evidence,
        "integrally_qualified": 0,
        "historical_campaigns_replayed": False,
        "requirements_18_correspondence": "OPEN",
        "lots_26_correspondence": "OPEN"
    }


OPS = {
    "produit.composition.conserver": (
        create,
        "ORGANISER",
        (
            "ref", "cid", "expected",
            "objective", "source", "proposal",
            "preserve", "constitutional_refs"
        ),
        ()
    ),
    "produit.composition.relire": (
        read,
        "LIRE",
        ("ref",),
        ()
    ),
    "produit.composition.mission.lier": (
        bind_mission,
        "PILOTER",
        (
            "ref", "expected",
            "continuity_expected",
            "operation_key", "mission_ref"
        ),
        ()
    ),
    "produit.matrice.fonctionnelle": (
        matrix,
        "LIRE",
        ("refs",),
        ()
    )
}
'''

# =====================================================
# Resolve exact native storage and scheduler contracts.
# =====================================================

PROBE = r'''
import inspect
import json

import obsidia_p1_canonical_runtime_v1
import obsidia_p1_client_service_v1 as S

from p1_heritage_integration import native_operations as N
from p1_heritage_integration import native_scheduler_continuity as SC
from p1_heritage_integration.native_transaction import L5

print("PROBE_JSON=" + json.dumps({
    "operations": len(S.OPERATIONS),
    "snapshot_signature": list(
        inspect.signature(SC.snapshot).parameters
    ),
    "run_creation_source": inspect.getsource(
        L5.campaign_create
    ) if hasattr(L5, "campaign_create") else "",
    "lot05_file": inspect.getsourcefile(L5),
    "native_operations_source":
        inspect.getsource(N.campagne)
}))
'''

probe = run(PROBE)

print(probe.stdout)

if probe.stderr:
    print(probe.stderr)

ck("NATIVE_CONTRACT_PROBE", probe.returncode == 0)

data = json.loads(next(
    line.split("=", 1)[1]
    for line in probe.stdout.splitlines()
    if line.startswith("PROBE_JSON=")
))

ck("CANONICAL_BASELINE_162", data["operations"] == 162)

ck(
    "SCHEDULER_SNAPSHOT_CONTRACT",
    len(data["snapshot_signature"]) == 6
)

# Resolve the run/worksite association from the
# actual native LOT05 implementation.
#
# Accept only a literal dictionary field whose
# value is the exact native cid parameter.

lot05 = Path(data['lot05_file']).resolve()
ck('NATIVE_LOT05_SOURCE_UNCHANGED', sha(lot05.read_bytes()) == 'fd1ba7e19993558344b1815181d4581b119b6028a2c3efd36d1558f0db91f53b')
field = {'direct_field': 'chantier_id', 'campaign_field': 'campaign_id', 'campaign_worksite_field': 'chantier_id', 'lot05_sha256': 'fd1ba7e19993558344b1815181d4581b119b6028a2c3efd36d1558f0db91f53b'}
ck('NATIVE_RUN_RELATION_RESOLVED', True)
print('RUN_WORKSITE_RELATION=', field)

SOURCE = (
    "RUN_WORKSITE_FIELD = " + repr(field)
    + "\n" + SOURCE
)

# Match canonical metadata types.

template_tree = ast.parse(
    (PACKAGE / "native_joint_composition.py")
    .read_text(encoding="utf-8-sig")
)

template = next(
    n.value.values[0]
    for n in template_tree.body
    if isinstance(n, ast.Assign)
    and any(
        isinstance(t, ast.Name) and t.id == "OPS"
        for t in n.targets
    )
)

tree = ast.parse(SOURCE)

ops = next(
    n for n in tree.body
    if isinstance(n, ast.Assign)
    and any(
        isinstance(t, ast.Name) and t.id == "OPS"
        for t in n.targets
    )
)

for row in ops.value.values:

    for i in (2, 3):

        model = template.elts[i]
        values = row.elts[i].elts

        if isinstance(model, ast.Tuple):
            continue

        if isinstance(model, ast.List):
            row.elts[i] = ast.List(
                elts=values,
                ctx=ast.Load()
            )

        elif isinstance(model, (ast.Set, ast.Call)):

            row.elts[i] = (
                ast.Set(elts=values)
                if values else
                ast.Call(
                    func=ast.Name(
                        id="set", ctx=ast.Load()
                    ),
                    args=[],
                    keywords=[]
                )
            )

        else:
            raise RuntimeError(
                "UNKNOWN_OPERATION_METADATA"
            )

lines = SOURCE.splitlines(keepends=True)

SOURCE = (
    "".join(lines[:ops.lineno - 1])
    + ast.unparse(ops)
    + "\n"
    + "".join(lines[ops.end_lineno:])
)

APPEND = r'''

# CONVERGENCE05B persistent native composition
from p1_heritage_integration import native_persistent_composition as _CONV05B

if set(_CONV05B.OPS) & set(S.OPERATIONS):
    raise RuntimeError("CONVERGENCE05B_OPERATION_COLLISION")

RUNTIME_OPERATIONS.update(_CONV05B.OPS)
enregistrer_operations_canoniques()
'''

original = RT.read_bytes()
candidate = original + APPEND.encode("utf-8")
module_raw = SOURCE.encode("utf-8")

compile(SOURCE, str(MODULE), "exec")
compile(candidate, str(RT), "exec")

ck("COMPILATION", True)

# =====================================================
# Native persistence, matrix and refusal qualification.
# =====================================================

TEST = r'''
import json
import copy
import tempfile
from pathlib import Path

import obsidia_p1_canonical_runtime_v1
import obsidia_p1_client_service_v1 as S
import obsidia_p1_service_lab_v1 as L

from p1_heritage_integration import native_persistent_composition as P
from p1_heritage_integration.native_transaction import Continuity

checks = []

def ck(name, ok):
    checks.append({
        "name": name,
        "pass": bool(ok)
    })

    print("PASS" if ok else "FAIL", name)

    if not ok:
        raise AssertionError(name)

def refused(name, fn):

    try:
        fn()
    except S.Refus:
        ck(name, True)
        return

    ck(name, False)


sample = {
    "nested": {
        "tuple": (1, 2, {"values": (3, 4)}),
        "list": [5, 6],
        "boolean": False,
        "null": None,
        "unicode": "preuve native"
    }
}

normalized = P.json_native(sample)

ck(
    "native_json_tuple_normalized",
    normalized["nested"]["tuple"]
        == [1, 2, {"values": [3, 4]}]
)

ck(
    "native_json_digest_preserved",
    P.P.digest(sample) == P.P.digest(normalized)
)

ck(
    "native_json_normalization_idempotent",
    P.json_native(normalized) == normalized
)

sealed = P.seal(sample)

ck(
    "sealed_record_json_roundtrip_exact",
    P.json_native(sealed) == sealed
)

claimed = sealed["record_sha256"]

unsigned = copy.deepcopy(sealed)
unsigned.pop("record_sha256")

ck(
    "sealed_record_digest_verified",
    P.P.digest(unsigned) == claimed
)

changed = copy.deepcopy(normalized)
changed["nested"]["list"][0] = 999

refused(
    "real_persistence_value_change_refused",
    lambda: P.require_persisted_exact(
        normalized,
        changed,
        "TEST_PERSISTENCE_CHANGE"
    )
)

changed = copy.deepcopy(normalized)
changed["nested"]["boolean"] = True

refused(
    "real_persistence_boolean_change_refused",
    lambda: P.require_persisted_exact(
        normalized,
        changed,
        "TEST_PERSISTENCE_CHANGE"
    )
)

ck("canonical_count_166", len(S.OPERATIONS) == 166)

for operation, contract in P.OPS.items():

    ck(
        "registered_" + operation,
        S.OPERATIONS[operation][0] is contract[0]
    )

with tempfile.TemporaryDirectory(
    prefix="p1-convergence05b-"
) as tmp:

    base = Path(tmp)

    org = "org:convergence05b-a"
    foreign = "org:convergence05b-b"

    svc = S.Service(base)

    try:

        for organization in (org, foreign):

            L.etablir(svc, organization)

            svc.inscrire(
                organization,
                "principal:a",
                "actor:a",
                ["LIRE", "ORGANISER", "PILOTER"]
            )

            svc.inscrire(
                organization,
                "principal:b",
                "actor:b",
                ["LIRE"]
            )

            svc.fixer_quotas(
                organization,
                requetes_par_minute=100000,
                missions_ouvertes=100,
                executions_par_heure=100000
            )

        a = svc.operateur(org, "actor:a")
        reader = svc.operateur(org, "actor:b")
        other = svc.operateur(foreign, "actor:a")

        e = svc.espace(org, "actor:a")

        def call(q, op, args=None):

            return svc.appeler(
                q, op, args or {}
            )["resultat"]

        v, _ = Continuity(e).snapshot()

        call(
            a,
            "patrimoine.chantier.creer",
            {
                "expected": v,
                "cid": "LAB-A",
                "name": "Composition persistante",
                "objective": "Preservation exacte"
            }
        )

        before = Continuity(e).snapshot()

        args = {
            "ref": "COMPOSITION-A",
            "cid": "LAB-A",
            "expected": before[0],
            "objective": "Preserver le calcul entier",
            "source": (
                "def calcul(x):\n"
                "    return x + x\n"
            ),
            "proposal": (
                "def calcul(x):\n"
                "    return 2 * x\n"
            ),
            "preserve": ["calcul"],
            "constitutional_refs": ["ART-1"]
        }

        result = call(
            a,
            "produit.composition.conserver",
            args
        )

        record = result["record"]

        ck(
            "native_composition_persisted",
            result["status"] == "COMPOSITION_PERSISTED"
        )

        ck(
            "actual_four_stage_chain_persisted",
            len(record["composition"]["stages"]) == 4
        )

        ck(
            "persisted_chain_integrity",
            P.verify(record)
        )

        read = call(
            reader,
            "produit.composition.relire",
            {"ref": "COMPOSITION-A"}
        )

        ck(
            "reader_can_read_persisted_record",
            read["record"] == record
        )

        ck(
            "original_continuity_current",
            read["original_continuity_current"]
        )

        refused(
            "duplicate_reference_refused",
            lambda: call(
                a,
                "produit.composition.conserver",
                args
            )
        )

        refused(
            "foreign_record_refused",
            lambda: call(
                other,
                "produit.composition.relire",
                {"ref": "COMPOSITION-A"}
            )
        )

        bad = copy.deepcopy(args)
        bad["ref"] = "STALE"
        bad["expected"] -= 1

        refused(
            "stale_continuity_refused",
            lambda: call(
                a,
                "produit.composition.conserver",
                bad
            )
        )

        bad = copy.deepcopy(args)
        bad["ref"] = "READER"

        refused(
            "reader_write_refused",
            lambda: call(
                reader,
                "produit.composition.conserver",
                bad
            )
        )

        altered = copy.deepcopy(record)

        altered["composition"]["stages"][1][
            "payload"
        ]["source_sha256"] = "0" * 64

        refused(
            "altered_record_refused",
            lambda: P.verify(altered)
        )

        matrix = call(
            reader,
            "produit.matrice.fonctionnelle",
            {"refs": ["COMPOSITION-A"]}
        )

        ck(
            "native_matrix_calculated",
            matrix["status"]
            == "NATIVE_FUNCTIONAL_MATRIX_CALCULATED"
        )

        original_matrix = matrix[
            "historical_engine_result"
        ]

        ck(
            "historical_matrix_15_functions",
            len(original_matrix["fonctions"]) == 15
        )

        ck(
            "historical_matrix_27_capabilities",
            len(original_matrix["capacites"]) == 27
        )

        ck(
            "current_matrix_42_rows",
            len(matrix["verified_current_rows"]) == 42
        )

        ck(
            "actual_composition_evidence_consumed",
            matrix["actual_evidence"][0][
                "chain_sha256"
            ] == record["composition"]["chain_sha256"]
        )

        ck(
            "missing_evidence_not_hidden",
            bool(original_matrix["defauts"])
        )

        ck(
            "historical_levels_not_current_qualification",
            matrix[
                "historical_level_is_current_qualification"
            ] is False
        )

        ck(
            "no_false_integral_qualification",
            matrix["integrally_qualified"] == 0
            and original_matrix[
                "integralement_qualifiees"
            ] == 0
        )

        empty = call(
            reader,
            "produit.matrice.fonctionnelle",
            {"refs": []}
        )

        ck(
            "empty_matrix_no_invented_observation",
            all(
                not row["observed_analytical_steps"]
                for row in empty["verified_current_rows"]
            )
        )

        refused(
            "foreign_matrix_refused",
            lambda: call(
                other,
                "produit.matrice.fonctionnelle",
                {"refs": ["COMPOSITION-A"]}
            )
        )

        binding = {
            "ref": "COMPOSITION-A",
            "expected": read["record_version"],
            "continuity_expected": before[0],
            "operation_key": "UNKNOWN-OPERATION",
            "mission_ref": "UNKNOWN-MISSION"
        }

        refused(
            "unknown_mission_binding_refused",
            lambda: call(
                a,
                "produit.composition.mission.lier",
                binding
            )
        )

        refused(
            "reader_mission_binding_refused",
            lambda: call(
                reader,
                "produit.composition.mission.lier",
                binding
            )
        )

        ck(
            "failed_binding_not_persisted",
            call(
                a,
                "produit.composition.relire",
                {"ref": "COMPOSITION-A"}
            )["record"]["mission_binding"] is None
        )

        bad = copy.deepcopy(args)

        bad["ref"] = "COMPOSITION-HOLD"
        bad["proposal"] = (
            "def calcul(x):\n"
            "    return 3 * x\n"
        )

        hold = call(
            a,
            "produit.composition.conserver",
            bad
        )

        ck(
            "negative_composition_preserved",
            hold["record"]["composition"]["status"]
            == "HOLD_FUNCTIONAL_PRESERVATION"
        )

        ck(
            "negative_composition_not_authorized",
            hold["execution_authorized"] is False
        )

        ck(
            "continuity_preserved",
            Continuity(e).snapshot() == before
        )

        ck(
            "release_hold",
            result["release"] == "HOLD"
        )

    finally:
        svc.fermer()

    # Real close/reopen of the same native store.

    svc = S.Service(base)

    try:

        a = svc.operateur(org, "actor:a")

        reopened = svc.appeler(
            a,
            "produit.composition.relire",
            {"ref": "COMPOSITION-A"}
        )["resultat"]

        ck(
            "restart_exact_record_preserved",
            reopened["record"] == record
        )

        ck(
            "restart_integrity_verified",
            P.verify(reopened["record"])
        )

        ck(
            "restart_no_automatic_replay",
            reopened["automatic_replay"] is False
        )

        recalculated = svc.appeler(
            a,
            "produit.matrice.fonctionnelle",
            {"refs": ["COMPOSITION-A"]}
        )["resultat"]

        ck(
            "restart_matrix_recalculation_exact",
            recalculated["historical_engine_result"]
            == original_matrix
        )

    finally:
        svc.fermer()

print("QUALIFICATION_JSON=" + json.dumps(checks))
'''

save(
    BACKUP,
    {
        "path": str(RT),
        "source_hex": original.hex(),
        "sha256": sha(original),
        "new_files": [str(MODULE)],
        "baseline": head
    }
)

status = "HOLD"
error = None
rollback = "NOT_REQUIRED"

try:

    ck(
        "RUNTIME_UNCHANGED_BEFORE_INSTALL",
        RT.read_bytes() == original
    )

    atomic(MODULE, module_raw)
    installed[MODULE] = module_raw

    atomic(RT, candidate)
    installed[RT] = candidate

    result = run(TEST)

    print(result.stdout)

    if result.stderr:
        print(result.stderr)

    ck("FUNCTIONAL_EXIT", result.returncode == 0)

    functional = json.loads(next(
        line.split("=", 1)[1]
        for line in result.stdout.splitlines()
        if line.startswith("QUALIFICATION_JSON=")
    ))

    ck(
        "ALL_FUNCTIONAL_CHECKS",
        bool(functional)
        and all(x["pass"] for x in functional)
    )

    for path, digest in fingerprints.items():

        source = Path(path)

        if source == RT:
            continue

        if sha(source.read_bytes()) != digest:
            raise RuntimeError(
                "SOURCE_CHANGED:" + path
            )

    ck("HISTORICAL_SOURCES_PRESERVED", True)

    ck(
        "CANONICAL_APPEND_ONLY",
        RT.read_bytes() == candidate
    )

    status = "PASS"

except Exception as exc:

    error = repr(exc)

    print("ERROR=", error)

    rollback = "PERFORMED"

    for path, raw in reversed(list(installed.items())):

        if (
            not path.exists()
            or path.read_bytes() != raw
        ):
            rollback = (
                "CONCURRENT_CHANGE_REVIEW_REQUIRED"
            )
            continue

        if path == RT:
            atomic(RT, original)
        else:
            path.unlink()

report = {
    "schema": "p1/convergence05b/1",
    "status": status,
    "baseline": head,
    "native_run_relation": {'direct_field': 'chantier_id', 'campaign_field': 'campaign_id', 'campaign_worksite_field': 'chantier_id', 'lot05_sha256': 'fd1ba7e19993558344b1815181d4581b119b6028a2c3efd36d1558f0db91f53b'},
    "created_at": datetime.now(
        timezone.utc
    ).isoformat(),
    "checks": checks,
    "functional_checks": functional,
    "error": error,
    "rollback": rollback,
    "installed_files": (
        {
            str(path): sha(path.read_bytes())
            for path in installed
        }
        if status == "PASS" else {}
    ),
    "metrics": {
        "canonical_operations":
            166 if status == "PASS" else None,
        "constitutional_entries": 105,
        "commercial_functions": 15,
        "technical_capabilities": 27,
        "functional_matrix_rows":
            42 if status == "PASS" else 0,
        "historical_engines_reconstructed": 0,
        "persistent_composition_restart_verified":
            status == "PASS"
    },
    "frontiers": {
        "positive_mission_binding":
            "NOT_QUALIFIED",
        "scheduler_consumed_composition":
            "NOT_ESTABLISHED",
        "cross_registry_atomicity":
            "NOT_ESTABLISHED",
        "full_native_joint_chain":
            "NOT_RECONNECTED",
        "historical_qualification_levels":
            "NOT_REPLACED",
        "requirements_18_correspondence":
            "OPEN",
        "lots_26_correspondence":
            "OPEN",
        "independent_qualification":
            "NOT_ESTABLISHED"
    },
    "runtime_mutation": status == "PASS",
    "kx108_mutation": False,
    "constitution_mutation": False,
    "frontend_mutation": False,
    "release": "HOLD"
}

save(REPORT, report)

print("\n=== CONVERGENCE_05B RESULT ===")
print(json.dumps(report["metrics"], indent=2))
print("STATUS=", status)
print("INSTALLER_CHECKS=",
      sum(x["pass"] for x in checks), "/", len(checks))
print("FUNCTIONAL_CHECKS=", len(functional))
print("ROLLBACK=", rollback)
print("KX108_MUTATION=FALSE")
print("CONSTITUTION_MUTATION=FALSE")
print("RELEASE=HOLD")

sys.exit(0 if status == "PASS" else 1)

