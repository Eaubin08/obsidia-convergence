import ast
import sys
import os
import json
import shutil
import hashlib
import tempfile
import traceback
import subprocess
from pathlib import Path

T = Path(sys.argv[1]).resolve()
SYNC = Path(sys.argv[2]).resolve()
ROOT = SYNC / "P1_SYNC"

report = {
    "status": "HOLD",
    "checks": [],
    "release": "HOLD",
    "runtime_mutation": False,
    "execution_authorized": False,
    "kx108_mutation": False,
}

def check(name, condition):
    report["checks"].append({
        "name": name,
        "pass": bool(condition),
    })
    print("PASS" if condition else "FAIL", name)
    if not condition:
        raise AssertionError(name)

def inventory():
    files = [
        T / "obsidia_p1_canonical_runtime_v1.py"
    ]

    files += sorted(
        (T / "p1_heritage_integration")
        .rglob("*.py")
    )

    return {
        str(p.relative_to(T)):
            hashlib.sha256(p.read_bytes()).hexdigest()
        for p in files
    }

def extract(path, name):
    tree = ast.parse(
        path.read_text(encoding="utf-8-sig")
    )

    nodes = [
        n for n in tree.body
        if isinstance(n, ast.Assign)
        and any(
            isinstance(t, ast.Name)
            and t.id == name
            for t in n.targets
        )
    ]

    assert len(nodes) == 1

    return ast.literal_eval(nodes[0].value)

ADDITION = r'''

        # NATIVE18: raccordement positif
        # dans le meme service et la meme organisation.

        import threading
        import concurrent.futures

        from p1_heritage_integration import (
            native_scheduler_continuity as NC,
            native_transaction as NT,
            native_business_composition as BC,
        )

        def pc(op, **kw):
            return call("patrimoine." + op, **kw)

        def version():
            return pc("chantier.lister")["version"]

        def mut(op, **kw):
            return pc(op, expected=version(), **kw)

        check(
            "native18_operations_available",
            all(k in S.OPERATIONS for k in NC.OPS)
        )

        mut(
            "chantier.creer",
            cid="N18-LAB",
            name="Native18",
            objective="Scheduler continuity"
        )

        mut("session.declarer")

        mut(
            "chantier.selectionner",
            cid="N18-LAB"
        )

        campaign = mut(
            "campagne.creer",
            cid="N18-LAB",
            mission="Integrated qualification"
        )["id"]

        rid = mut(
            "run.creer",
            campaign=campaign,
            steps_total=3
        )["id"]

        mut("run.preparer", rid=rid)
        mut("run.demarrer", rid=rid)

        operation = mut(
            "operation.planifier",
            rid=rid,
            intention="Bind native scheduler receipt"
        )

        key = operation["id"]

        check(
            "native_lot06_operation_planned",
            operation["state"] == "PLANNED"
        )

        continuity = NT.Continuity(e)

        cv, state = continuity.snapshot()

        check(
            "native_lot05_run_present",
            rid in state["lot05"]["runs"]
        )

        check(
            "native_lot06_operation_present",
            key in state["lot06"]["operations"]
        )

        args = {
            "ref": "N18BINDING",
            "expected": cv,
            "key": key,
            "mission_ref": "mission:lot-1",
        }

        bound = pc(
            "scheduler.continuite.lier",
            **args
        )

        check(
            "positive_scheduler_continuity_binding",
            bound["status"]
            == "SCHEDULER_CONTINUITY_BOUND"
        )

        body = bound["binding"]

        check(
            "binding_operation_identity",
            body["operation_key"] == key
        )

        check(
            "binding_continuity_version",
            body["continuity_version"] == cv
        )

        check(
            "binding_operation_integrity",
            body["operation_sha256"]
            == BC.digest(
                state["lot06"]["operations"][key]
            )
        )

        check(
            "binding_run_integrity",
            body["run_sha256"]
            == BC.digest(
                state["lot05"]["runs"][rid]
            )
        )

        check(
            "binding_mission_integrity",
            body["mission_sha256"]
            == BC.digest(completed)
        )

        check(
            "binding_receipt_integrity",
            body["receipt_sha256"]
            == BC.digest(body["receipt"])
        )

        check(
            "binding_nonsovereign",
            body["execution_authorized"] is False
            and body["authority"] == "NONE"
        )

        current = pc(
            "scheduler.continuite.lire",
            ref="N18BINDING"
        )

        check(
            "binding_current",
            current["status"]
            == "SCHEDULER_CONTINUITY_CURRENT"
        )

        replay = pc(
            "scheduler.continuite.lier",
            **args
        )

        check(
            "identical_binding_idempotent",
            replay["status"]
            == "EXISTING_IDENTICAL_BINDING"
            and replay["version"] == bound["version"]
        )

        check(
            "binding_does_not_mutate_continuity",
            continuity.snapshot() == (cv, state)
        )

        check(
            "binding_does_not_mutate_mission",
            e.lire(
                "mission", "mission:lot-1"
            )["corps"] == completed
        )

        def refuse(name, fn, expected=None):
            try:
                fn()
            except S.Refus as exc:
                print("REFUS", name, exc.code)

                check(
                    name,
                    expected is None
                    or exc.code == expected
                )
            else:
                check(name, False)

        refuse(
            "stale_continuity_version_refused",
            lambda: pc(
                "scheduler.continuite.lier",
                **{
                    **args,
                    "ref": "N18STALE",
                    "expected": cv - 1,
                }
            )
        )

        foreign = svc.operateur(B, "actor:ada")

        refuse(
            "foreign_binding_read_refused",
            lambda: svc.appeler(
                foreign,
                "patrimoine.scheduler.continuite.lire",
                {"ref": "N18BINDING"}
            ),
            "OBJET_INCONNU"
        )

        reader = svc.operateur(A, "actor:lin")

        refuse(
            "reader_binding_write_refused",
            lambda: svc.appeler(
                reader,
                "patrimoine.scheduler.continuite.lier",
                {**args, "ref": "N18READER"}
            )
        )

        # Deux tentatives concurrentes pour la
        # meme reference, dans le stockage natif.

        gate = threading.Barrier(2)

        def concurrent_bind():
            local_q = svc.operateur(
                A, "actor:ada"
            )

            gate.wait(timeout=20)

            try:
                result = svc.appeler(
                    local_q,
                    "patrimoine.scheduler.continuite.lier",
                    {**args, "ref": "N18RACE"}
                )["resultat"]

                return {
                    "status": result["status"],
                    "version": result["version"],
                    "binding": result["binding"],
                }

            except S.Refus as exc:
                return {
                    "status": "REFUSED",
                    "code": exc.code,
                }

        with concurrent.futures.ThreadPoolExecutor(
            max_workers=2
        ) as pool:

            futures = [
                pool.submit(concurrent_bind)
                for _ in range(2)
            ]

            outcomes = [
                f.result(timeout=90)
                for f in futures
            ]

        print(
            "CONCURRENT_BINDINGS",
            json.dumps(outcomes, default=str)
        )

        check(
            "one_binding_created",
            sum(
                x["status"]
                == "SCHEDULER_CONTINUITY_BOUND"
                for x in outcomes
            ) == 1
        )

        check(
            "concurrent_outcomes_bounded",
            all(
                x["status"] in (
                    "SCHEDULER_CONTINUITY_BOUND",
                    "EXISTING_IDENTICAL_BINDING",
                    "REFUSED"
                )
                for x in outcomes
            )
        )

        race = e.lire(
            NC.GENRE, "N18RACE"
        )

        check(
            "concurrent_binding_single_version",
            race["version"] == 1
        )

        check(
            "concurrent_binding_integrity",
            race["corps"] == body
        )

        check(
            "continuity_preserved_under_concurrency",
            continuity.snapshot() == (cv, state)
        )

        # Reprise propre du service avec
        # conservation des deux liaisons.

        saved_binding = e.lire(
            NC.GENRE, "N18BINDING"
        )

        svc.fermer()

        svc = S.Service(
            Path(td),
            horloge=clock
        )

        q = svc.operateur(A, "actor:ada")
        e = svc.espace(A, "actor:ada")

        check(
            "binding_exact_restart_recovery",
            e.lire(
                NC.GENRE, "N18BINDING"
            ) == saved_binding
        )

        check(
            "continuity_exact_restart_recovery",
            NT.Continuity(e).snapshot()
            == (cv, state)
        )

        check(
            "binding_current_after_restart",
            pc(
                "scheduler.continuite.lire",
                ref="N18BINDING"
            )["status"]
            == "SCHEDULER_CONTINUITY_CURRENT"
        )

        check(
            "mission_exact_restart_recovery",
            e.lire(
                "mission", "mission:lot-1"
            )["corps"] == completed
        )

        worker = SCH.Travailleur(
            svc, "travailleur:n18-reprise"
        )

        # Les tests NATIVE17B suivants verifieront
        # encore les refus de provenance et de mandat.
'''

AFTER_REVISION = r'''

        stale_binding = pc(
            "scheduler.continuite.lire",
            ref="N18BINDING"
        )

        check(
            "binding_invalidated_by_composition_revision",
            stale_binding["status"]
            == "HOLD_BINDING_REVIEW"
        )

        check(
            "stale_binding_explicit_reason",
            bool(stale_binding["issues"])
        )

        check(
            "historical_binding_immutable",
            e.lire(
                NC.GENRE, "N18BINDING"
            ) == saved_binding
        )

        check(
            "no_automatic_lot06_completion",
            NT.Continuity(e).snapshot()
            == (cv, state)
        )
'''

CRASH_CHILD = r'''
import sys
import os
import json
from pathlib import Path

T = Path(sys.argv[1])
db = Path(sys.argv[2])
mode = sys.argv[3]

sys.path[:0] = [
    str(T),
    str(T / "apps"),
    str(T / "scripts"),
]

import obsidia_p1_canonical_runtime_v1
import obsidia_p1_client_service_v1 as S

from p1_heritage_integration import (
    native_transaction as NT
)

org = "org:n18-crash"
actor = "actor:ada"

svc = S.Service(db)

if mode == "prepare":
    svc.inscrire(
        org,
        "principal:n18",
        actor,
        ["LIRE", "PILOTER", "ORGANISER"]
    )

q = svc.operateur(org, actor)
e = svc.espace(org, actor)

def pc(op, **kw):
    return svc.appeler(
        q, "patrimoine." + op, kw
    )["resultat"]

def mut(op, **kw):
    return pc(
        op,
        expected=pc("chantier.lister")["version"],
        **kw
    )

def snapshot():
    return NT.Continuity(e).snapshot()

if mode == "prepare":
    mut(
        "chantier.creer",
        cid="N18CRASH",
        name="Crash",
        objective="Native durability"
    )

    mut("session.declarer")

    mut(
        "chantier.selectionner",
        cid="N18CRASH"
    )

    c = mut(
        "campagne.creer",
        cid="N18CRASH",
        mission="Crash durability"
    )["id"]

    rid = mut(
        "run.creer",
        campaign=c,
        steps_total=2
    )["id"]

    mut("run.preparer", rid=rid)
    mut("run.demarrer", rid=rid)

    print(
        "N18_DATA=" +
        json.dumps({
            "rid": rid,
            "snapshot": snapshot()
        }),
        flush=True
    )

    svc.fermer()

elif mode == "crash_before":
    print(
        "N18_DATA=" +
        json.dumps({
            "snapshot": snapshot()
        }),
        flush=True
    )

    # Coupure brutale sans fermeture du service.
    os._exit(81)

elif mode == "crash_after":
    rid = sys.argv[4]

    result = mut(
        "operation.planifier",
        rid=rid,
        intention="Durable operation before crash"
    )

    print(
        "N18_DATA=" +
        json.dumps({
            "operation": result,
            "snapshot": snapshot()
        }),
        flush=True
    )

    # Coupure apres retour de l'ecriture native.
    os._exit(82)

elif mode == "read":
    print(
        "N18_DATA=" +
        json.dumps({
            "snapshot": snapshot()
        }),
        flush=True
    )

    svc.fermer()
'''

def run_child(code, args, expected=0):
    proc = subprocess.run(
        [
            sys.executable,
            "-B",
            "-c",
            code,
            *map(str, args),
        ],
        cwd=T,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env={
            **os.environ,
            "PYTHONIOENCODING": "utf-8",
        },
        timeout=1200
    )

    print(proc.stdout)
    print(proc.stderr)

    if proc.returncode != expected:
        raise RuntimeError(
            f"CHILD_EXIT:{proc.returncode}"
            f":EXPECTED:{expected}"
        )

    return proc.stdout

def decode(stdout, prefix):
    rows = [
        line[len(prefix):]
        for line in stdout.splitlines()
        if line.startswith(prefix)
    ]

    assert len(rows) == 1

    return json.loads(rows[0])

def main():
    check(
        "disk_reserve",
        shutil.disk_usage(T).free > 4 * 1024**3
    )

    for name in (
        "NATIVE17A",
        "NATIVE17B",
        "NATIVE17C",
    ):
        previous = json.loads(
            (ROOT / "REPORTS" / (name + ".json"))
            .read_text(encoding="utf-8-sig")
        )

        check(
            name + "_acquired",
            previous["status"] == "PASS"
        )

    before = inventory()

    test = extract(
        ROOT / "PATCHES" / "P1_NATIVE17B.py",
        "TEST"
    )

    marker = '''        # Un resultat ordinaire ne peut pas etre'''

    check(
        "native17b_integration_anchor",
        test.count(marker) == 1
    )

    test = test.replace(
        marker,
        ADDITION + "\n" + marker,
        1
    )

    marker = '''        print(
            "N17B_QUALIFICATION=" +'''

    check(
        "native17b_final_anchor",
        test.count(marker) == 1
    )

    test = test.replace(
        marker,
        AFTER_REVISION + "\n" + marker,
        1
    )

    compile(test, "<native18-integrated>", "exec")

    stdout = run_child(
        test,
        [T, SYNC]
    )

    evidence = decode(
        stdout,
        "N17B_QUALIFICATION="
    )

    report["integrated_qualification"] = evidence

    check(
        "integrated_native18_qualification",
        len(evidence["checks"]) >= 40
    )

    check(
        "native17b_nonregression",
        {
            "native_analytical_proof_consumed",
            "missing_business_mandate_refused",
            "altered_input_proof_refused",
            "stale_analytical_proof_refused",
            "historical_business_result_preserved",
        } <= set(evidence["checks"])
    )

    # Qualification de destruction de processus
    # sur une base de laboratoire distincte.

    with tempfile.TemporaryDirectory(
        prefix="p1-native18-crash-",
        dir=Path.home() / "Downloads"
    ) as td:

        db = Path(td) / "lab"

        def child(mode, *args, expected=0):
            return decode(
                run_child(
                    CRASH_CHILD,
                    [T, db, mode, *args],
                    expected=expected
                ),
                "N18_DATA="
            )

        prepared = child("prepare")

        check(
            "crash_lab_prepared",
            bool(prepared["rid"])
        )

        before_crash = child(
            "crash_before",
            expected=81
        )

        check(
            "abrupt_exit_before_write_observed",
            before_crash["snapshot"]
            == prepared["snapshot"]
        )

        recovered = child("read")

        check(
            "prewrite_crash_exact_recovery",
            recovered["snapshot"]
            == prepared["snapshot"]
        )

        after_crash = child(
            "crash_after",
            prepared["rid"],
            expected=82
        )

        check(
            "abrupt_exit_after_native_write_observed",
            after_crash["operation"]["state"]
            == "PLANNED"
        )

        recovered = child("read")

        check(
            "committed_write_survives_abrupt_exit",
            recovered["snapshot"]
            == after_crash["snapshot"]
        )

        old_v, old_state = prepared["snapshot"]
        new_v, new_state = recovered["snapshot"]

        check(
            "crash_recovery_version_advanced",
            new_v > old_v
        )

        key = after_crash["operation"]["id"]

        check(
            "crash_recovery_operation_present",
            key in new_state["lot06"]["operations"]
        )

        check(
            "crash_recovery_run_preserved",
            new_state["lot05"]["runs"][
                prepared["rid"]
            ] == old_state["lot05"]["runs"][
                prepared["rid"]
            ]
        )

        check(
            "crash_recovery_no_duplicate_operation",
            len(new_state["lot06"]["operations"])
            == len(old_state["lot06"]["operations"]) + 1
        )

        report["crash_qualification"] = {
            "before_write_exit": 81,
            "after_write_exit": 82,
            "operation_key": key,
            "before_version": old_v,
            "after_version": new_v,
            "physical_power_loss": "NOT_TESTED",
            "mid_transaction_crash": "NOT_TESTED",
        }

    check(
        "runtime_sources_unchanged",
        inventory() == before
    )

    report["frontiers"] = {
        "positive_scheduler_continuity_binding":
            "VERIFIED_ON_TESTED_WORKFLOW",
        "concurrent_binding":
            "VERIFIED_ON_TESTED_REFERENCE",
        "binding_restart":
            "VERIFIED",
        "continuity_abrupt_process_exit":
            "VERIFIED_BEFORE_AND_AFTER_WRITE",
        "scheduler_mid_execution_crash":
            "OPEN",
        "cross_registry_atomicity":
            "NOT_ESTABLISHED",
        "physical_power_loss":
            "NOT_ESTABLISHED",
        "independent_qualification":
            "OPEN",
    }

    report["status"] = "PASS"

try:
    main()

except Exception as exc:
    report["error_type"] = type(exc).__name__
    report["error"] = str(exc)
    traceback.print_exc()

finally:
    report["passed"] = sum(
        x["pass"] for x in report["checks"]
    )

    report["total"] = len(report["checks"])

    dest = ROOT / "REPORTS" / "NATIVE18.json"

    dest.write_text(
        json.dumps(
            report,
            indent=2,
            ensure_ascii=False,
            default=str
        ),
        encoding="utf-8"
    )

    print("REPORT=", dest)
    print("STATUS=", report["status"])

    print(
        "CAMPAIGN_CHECKS=",
        report["passed"], "/", report["total"]
    )

    print(
        "INTEGRATED_CHECKS=",
        len(
            report.get(
                "integrated_qualification", {}
            ).get("checks", [])
        )
    )

    print("RUNTIME_MUTATION=FALSE")
    print("RELEASE=HOLD")

sys.exit(0 if report["status"] == "PASS" else 1)
