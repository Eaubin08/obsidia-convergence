import sys
import json
import hashlib
import shutil
import tempfile
import subprocess
import os
from pathlib import Path

R = Path(sys.argv[1]).resolve()
SYNC = Path(sys.argv[2]).resolve()
sys.path.insert(0, str(R))

import obsidia_p1_canonical_runtime_v1
import obsidia_p1_client_service_v1 as S

from p1_heritage_integration import (
    native_business_composition as BC,
    native_business_persistence as BP,
    native_persistent_composition as PC
)

RT = R / "obsidia_p1_canonical_runtime_v1.py"
TARGET = R / "p1_heritage_integration/native_product_analytical_bridge.py"
REPORT = SYNC / "P1_SYNC/REPORTS/CONVERGENCE05C.json"
BACKUP = SYNC / "P1_SYNC/CHECKPOINTS/CONVERGENCE05C_BEFORE.json"

report = {
    "status": "HOLD",
    "checks": [],
    "functional_checks": [],
    "installed_files": {},
    "kx108_mutation": False,
    "constitution_mutation": False,
    "release": "HOLD"
}

def ck(name, condition):
    report["checks"].append({
        "name": name,
        "pass": bool(condition)
    })
    print(("PASS " if condition else "FAIL ") + name)
    if not condition:
        raise RuntimeError(name)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def write(path, data):
    fd, name = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)

MODULE = r"""
from copy import deepcopy

import obsidia_p1_client_service_v1 as S

from . import native_persistent_composition as PC
from . import native_business_composition as BC
from . import native_business_persistence as BP
from . import native_business_qualification as BQ
from . import native_business_scheduler_consumer as SC
from . import native_business_udip_bridge as UB

GENRE = "patrimoine_product_analytical_projection"

def require(value, code):
    if not value:
        raise S.Refus(code, 409)

def source(e, ref, expected):
    item, body = PC.current(e, ref)

    require(
        type(expected) is int
        and item["version"] == expected,
        "PRODUCT_SOURCE_VERSION_CHANGED"
    )

    PC.verify(body)

    require(
        body["composition"]["status"]
        == "CANDIDATE_READY_FOR_REVIEW",
        "PRODUCT_COMPOSITION_NOT_READY"
    )

    return item, body

def projection(e, ref, expected):
    item, body = source(e, ref, expected)

    return {
        "source_ref": ref,
        "source_version": item["version"],
        "source_sha256": BC.digest(body),
        "chain_sha256":
            body["composition"]["chain_sha256"],
        "worksite": body["worksite"],
        "constraints": {
            "P1_PRODUCT_INTEGRITY": [
                {
                    "id": "record_integrity",
                    "value": body["record_sha256"],
                    "satisfied": True
                },
                {
                    "id": "chain_identity",
                    "value":
                        body["composition"]["chain_sha256"],
                    "satisfied": True
                },
                {
                    "id": "review_readiness",
                    "value":
                        body["composition"]["status"],
                    "satisfied": True
                }
            ]
        }
    }

def create(
    s, q, e,
    ref, product_ref, product_version,
    analytical_ref
):
    BP.identity(ref)
    BP.identity(analytical_ref)

    require(
        not e.trouver(GENRE, ref),
        "PROJECTION_ALREADY_EXISTS"
    )

    require(
        not e.trouver(BP.GENRE, analytical_ref),
        "ANALYTICAL_REFERENCE_ALREADY_EXISTS"
    )

    item, body = source(
        e, product_ref, product_version
    )

    require(
        body["created_by_session"] == PC.N.sid(q),
        "PRODUCT_SOURCE_OWNER_REQUIRED"
    )

    projected = projection(
        e, product_ref, product_version
    )

    nodes = [{
        "id": "PRODUCT_INTEGRITY",
        "producer": "UDIP_CONSTRAINTS",
        "args": {
            "constraints": projected["constraints"]
        }
    }]

    BP.create(
        s, q, e,
        analytical_ref,
        nodes,
        []
    )

    saved = BP.read(
        s, q, e, analytical_ref
    )

    state = saved["state"]

    require(
        not BQ.validate_state(state),
        "PROJECTED_ANALYTICAL_STATE_INVALID"
    )

    desc = SC.descriptor(
        analytical_ref,
        saved["version"],
        state,
        "PRODUCT_INTEGRITY"
    )

    actual = SC.resolve(s, q.org, desc)

    require(
        actual ==
        state["results"]["PRODUCT_INTEGRITY"]["value"],
        "PROJECTED_VALUE_MISMATCH"
    )

    require(
        projection(
            e, product_ref, product_version
        ) == projected,
        "PRODUCT_SOURCE_CHANGED_DURING_PROJECTION"
    )

    record = {
        "schema": "p1/product-analytical-projection/1",
        "organization": q.org,
        "projection": projected,
        "descriptor": desc,
        "projection_scope": "INTEGRITY_CONSTRAINTS_ONLY",
        "authority": "NONE",
        "execution_authorized": False,
        "scheduler_consumption_proven": False,
        "cross_registry_atomicity": "NOT_ESTABLISHED",
        "release": "HOLD"
    }

    record["record_sha256"] = BC.digest(record)
    BC.bounded(record)

    e.ecrire(
        GENRE, ref, record, attendu=0
    )

    return read(s, q, e, ref)

def read(s, q, e, ref):
    BP.identity(ref)

    record = deepcopy(
        e.lire(GENRE, ref)["corps"]
    )

    claimed = record.pop("record_sha256")

    require(
        BC.digest(record) == claimed,
        "PROJECTION_INTEGRITY_INVALID"
    )

    require(
        record["organization"] == q.org,
        "FOREIGN_PROJECTION"
    )

    p = record["projection"]

    require(
        projection(
            e,
            p["source_ref"],
            p["source_version"]
        ) == p,
        "PRODUCT_PROJECTION_STALE"
    )

    desc = record["descriptor"]

    actual = SC.resolve(s, q.org, desc)

    record["record_sha256"] = claimed

    return {
        "status": "PRODUCT_ANALYTICAL_PROJECTION_CURRENT",
        "record": record,
        "resolved_value": actual,
        "transport": SC.encode_descriptor(desc),
        "execution_authorized": False,
        "release": "HOLD"
    }

def receipt(s, q, e, ref, mission_ref):
    current = read(s, q, e, ref)

    desc = current["record"]["descriptor"]

    native = UB.scheduler_receipt(
        s, q, e, mission_ref
    )

    require(
        native["status"] ==
        "ANALYTICAL_RECEIPT_CURRENT",
        "PRODUCT_SCHEDULER_RECEIPT_NOT_CURRENT"
    )

    mission = e.lire(
        "mission", mission_ref
    )["corps"]

    definitions = {
        t["id"]: t
        for t in mission["workflow"]["etapes"]
    }

    matched = []

    for row in native["consumed"]:
        if row["descriptor"] != desc:
            continue

        step = definitions[row["step"]]
        result = mission["resultats"][row["step"]]

        require(
            step["fonction"] == "besoin.traduire",
            "PRODUCT_CONSUMER_INVALID"
        )

        require(
            result["etat"] == "FAITE",
            "PRODUCT_CONSUMER_INCOMPLETE"
        )

        require(
            result["entree_sha256"] ==
            S.sha({
                "valeur": current["resolved_value"]
            }),
            "PRODUCT_CONSUMED_INPUT_INVALID"
        )

        require(
            result["definition_sha256"] ==
            S.sha(step),
            "PRODUCT_CONSUMED_DEFINITION_INVALID"
        )

        require(
            result["sortie_sha256"] ==
            S.sha(result["sortie"]),
            "PRODUCT_CONSUMED_OUTPUT_INVALID"
        )

        require(
            result["sortie"]["statut"] ==
            "REPRESENTATIONS_CONCORDANTES",
            "PRODUCT_TRANSLATION_NOT_CONCORDANT"
        )

        matched.append(row)

    require(
        bool(matched),
        "PRODUCT_PROJECTION_NOT_CONSUMED"
    )

    return {
        "status": "PRODUCT_INTEGRITY_PROJECTION_CONSUMED",
        "projection_ref": ref,
        "mission_ref": mission_ref,
        "consumed": matched,
        "native_receipt": native,
        "full_product_composition_consumed": False,
        "independent_proof": False,
        "execution_authorized": False,
        "release": "HOLD"
    }

OPS = {
    "produit.composition.analytique.projeter": (
        create, "PILOTER",
        (
            "ref", "product_ref",
            "product_version", "analytical_ref"
        ), ()
    ),
    "produit.composition.analytique.lire": (
        read, "LIRE", ("ref",), ()
    ),
    "produit.composition.analytique.recu": (
        receipt, "LIRE",
        ("ref", "mission_ref"), ()
    )
}
"""

TEST = r"""
import sys
import json
import tempfile
from pathlib import Path

sys.path.insert(0, sys.argv[1])

import obsidia_p1_canonical_runtime_v1
import obsidia_p1_client_service_v1 as S
import obsidia_p1_service_lab_v1 as L

from p1_heritage_integration import (
    native_product_analytical_bridge as B,
    native_business_composition as BC,
    native_business_persistence as BP,
    native_business_qualification as BQ,
    native_business_scheduler_consumer as SC
)

checks = []

def ck(name, condition):
    checks.append({
        "name": name,
        "pass": bool(condition)
    })
    print(("PASS " if condition else "FAIL ") + name)
    assert condition, name

def refused(name, fn):
    try:
        fn()
    except S.Refus:
        ck(name, True)
    else:
        ck(name, False)

ck("canonical_count_169", len(S.OPERATIONS) == 169)

ck(
    "bridge_operations_registered",
    all(
        S.OPERATIONS[k][0] is v[0]
        for k, v in B.OPS.items()
    )
)

ck("original_producers_preserved", len(BC.PRODUCERS) == 17)

with tempfile.TemporaryDirectory(
    prefix="p1-convergence05c-"
) as td:

    svc = S.Service(Path(td))

    try:
        org = "org:convergence05c"
        L.etablir(svc, org)

        svc.inscrire(
            org, "principal:a", "actor:a",
            ["LIRE", "ORGANISER", "PILOTER"]
        )

        svc.inscrire(
            org, "principal:b", "actor:b",
            ["LIRE"]
        )

        q = svc.operateur(org, "actor:a")
        reader = svc.operateur(org, "actor:b")
        e = svc.espace(org, "actor:a")

        def call(actor, op, args):
            return svc.appeler(
                actor, op, args
            )["resultat"]

        args = {
            "ref": "PROJECTION-A",
            "product_ref": "ABSENT",
            "product_version": 1,
            "analytical_ref": "ANALYTICAL-A"
        }

        refused(
            "missing_product_source_refused",
            lambda: call(
                q,
                "produit.composition.analytique.projeter",
                args
            )
        )

        ck(
            "no_analytical_record_after_missing_source",
            not e.trouver(BP.GENRE, "ANALYTICAL-A")
        )

        refused(
            "reader_projection_refused",
            lambda: call(
                reader,
                "produit.composition.analytique.projeter",
                args
            )
        )

        refused(
            "missing_projection_refused",
            lambda: call(
                q,
                "produit.composition.analytique.lire",
                {"ref": "ABSENT"}
            )
        )

        refused(
            "missing_consumption_receipt_refused",
            lambda: call(
                q,
                "produit.composition.analytique.recu",
                {
                    "ref": "ABSENT",
                    "mission_ref": "mission:absente"
                }
            )
        )

        ck(
            "no_false_projection_persisted",
            not e.trouver(B.GENRE, "PROJECTION-A")
        )

    finally:
        svc.fermer()

print("QUALIFICATION_JSON=" + json.dumps(checks))
"""

base = None
installed = False
suffix = b"""
# CONVERGENCE05C - product analytical projection
from p1_heritage_integration import native_product_analytical_bridge as _CONV05C
if set(_CONV05C.OPS) & set(S.OPERATIONS):
    raise RuntimeError("CONVERGENCE05C_OPERATION_COLLISION")
RUNTIME_OPERATIONS.update(_CONV05C.OPS)
enregistrer_operations_canoniques()
"""

try:
    ck(
        "disk_reserve",
        shutil.disk_usage(R).free > 4 * 1024**3
    )

    ck("target_absent", not TARGET.exists())
    ck("report_absent", not REPORT.exists())
    ck("backup_absent", not BACKUP.exists())

    ck(
        "canonical_baseline_166",
        len(S.OPERATIONS) == 166
    )

    previous = json.loads(
        (SYNC / "P1_SYNC/REPORTS/CONVERGENCE05B.json")
        .read_text(encoding="utf-8-sig")
    )

    ck("previous_05B_pass", previous["status"] == "PASS")

    for path, digest in previous["installed_files"].items():
        f = Path(path)
        ck(
            "previous_source_" + f.name,
            f.is_file() and sha(f.read_bytes()) == digest
        )

    ck("producer_count_17", len(BC.PRODUCERS) == 17)

    original_fp = BP.fingerprints()

    base = RT.read_bytes()

    compile(MODULE, str(TARGET), "exec")
    compile(base + suffix, str(RT), "exec")
    compile(TEST, "<qualification>", "exec")

    ck("compilation", True)

    BACKUP.write_text(
        json.dumps({
            "runtime_sha256": sha(base),
            "runtime_source_hex": base.hex(),
            "new_file": str(TARGET)
        }),
        encoding="utf-8"
    )

    ck(
        "runtime_unchanged_before_install",
        RT.read_bytes() == base
    )

    write(TARGET, MODULE.encode("utf-8"))
    installed = True

    write(RT, base + suffix)

    proc = subprocess.run(
        [
            sys.executable, "-B", "-X", "utf8",
            "-c", TEST, str(R)
        ],
        cwd=R,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=180
    )

    print(proc.stdout)
    print(proc.stderr)

    for line in proc.stdout.splitlines():
        if line.startswith("QUALIFICATION_JSON="):
            report["functional_checks"] = json.loads(
                line.split("=", 1)[1]
            )

    ck("functional_exit", proc.returncode == 0)

    ck(
        "functional_checks",
        bool(report["functional_checks"])
        and all(
            x["pass"]
            for x in report["functional_checks"]
        )
    )

    ck("canonical_append_only", RT.read_bytes() == base + suffix)

    report["installed_files"] = {
        str(RT): sha(RT.read_bytes()),
        str(TARGET): sha(TARGET.read_bytes())
    }

    report["metrics"] = {
        "canonical_operations": 169,
        "existing_producers": 17,
        "new_global_producers": 0,
        "historical_engines_reconstructed": 0
    }

    report["frontiers"] = {
        "positive_product_projection": "TO_QUALIFY",
        "positive_worker_consumption": "TO_QUALIFY",
        "full_product_composition_consumption": "OPEN",
        "cross_registry_atomicity": "NOT_ESTABLISHED",
        "independent_qualification": "OPEN"
    }

    report["status"] = "PARTIAL_PASS"
    report["rollback"] = "NOT_REQUIRED"

except Exception as exc:
    report["error"] = repr(exc)

    if installed:
        if RT.read_bytes() == base + suffix:
            write(RT, base)

        if (
            RT.read_bytes() == base
            and TARGET.exists()
            and TARGET.read_bytes() == MODULE.encode("utf-8")
        ):
            TARGET.unlink()
            report["rollback"] = "PERFORMED"
        else:
            report["rollback"] = "CONCURRENT_MUTATION_REVIEW"

finally:
    REPORT.write_text(
        json.dumps(report, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    print("STATUS=", report["status"])
    print("INSTALLER_CHECKS=", len(report["checks"]))
    print("FUNCTIONAL_CHECKS=", len(report["functional_checks"]))
    print("ROLLBACK=", report.get("rollback", "NOT_REQUIRED"))
    print("KX108_MUTATION=FALSE")
    print("RELEASE=HOLD")

sys.exit(0 if report["status"] == "PARTIAL_PASS" else 1)
