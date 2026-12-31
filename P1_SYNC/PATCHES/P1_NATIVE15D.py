import sys
import json
import shutil
import hashlib
import tempfile
import traceback
from pathlib import Path

T = Path(sys.argv[1]).resolve()
SYNC = Path(sys.argv[2]).resolve()

sys.path[:0] = [
    str(T),
    str(T / "scripts"),
    str(T / "apps"),
    str(T / "tests" / "integration"),
]

report = {
    "status": "HOLD",
    "checks": [],
    "observations": {},
    "release": "HOLD",
    "execution_authorized": False,
    "runtime_mutation": False,
    "udip_positive_consumption": "NOT_ESTABLISHED",
    "cross_registry_atomicity": "NOT_ESTABLISHED",
}

def check(name, condition):
    report["checks"].append({
        "name": name,
        "pass": bool(condition),
    })
    print("PASS" if condition else "FAIL", name)
    if not condition:
        raise AssertionError(name)

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    check(
        "disk_reserve",
        shutil.disk_usage(T).free > 4 * 1024**3
    )

    import obsidia_p1_canonical_runtime_v1
    import obsidia_p1_client_service_v1 as C
    import obsidia_p1_business_domains_v1 as DOM

    from p1_heritage_integration import (
        native_transaction as NT,
        native_business_scheduler_consumer as SC,
        native_business_udip_bridge as UB,
    )

    rt = T / "obsidia_p1_canonical_runtime_v1.py"
    initial_sha = digest(rt)

    for name in ("NATIVE15B", "NATIVE15C"):
        data = json.loads(
            (SYNC / "P1_SYNC" / "REPORTS" /
             (name + ".json")).read_text(
                encoding="utf-8-sig"
            )
        )
        check(name + "_acquired", data["status"] == "PASS")

    required = {
        "patrimoine.operation.planifier",
        "patrimoine.operation.lister",
        "patrimoine.run.creer",
        "patrimoine.run.demarrer",
        "patrimoine.udip.preuves.analytiques.verifier",
        "patrimoine.scheduler.recu.analytique",
    }

    check(
        "native_operations_available",
        required <= set(C.OPERATIONS)
    )

    check("native_udip_available", callable(DOM.operer))
    check("native_consumer_available", callable(SC.resolve))

    report["observations"]["canonical_operations"] = len(
        C.OPERATIONS
    )

    with tempfile.TemporaryDirectory(
        prefix="p1-native15d-",
        dir=Path.home() / "Downloads"
    ) as td:

        db = Path(td) / "lab.db"
        svc = C.Service(db)

        org = "org:native15d"
        actor = "actor:a"

        try:
            svc.inscrire(
                org, "principal:a", actor,
                ["LIRE", "PILOTER", "ORGANISER"]
            )

            svc.inscrire(
                org, "principal:reader", "actor:reader",
                ["LIRE"]
            )

            svc.inscrire(
                "org:foreign",
                "principal:foreign",
                "actor:foreign",
                ["LIRE", "PILOTER", "ORGANISER"]
            )

            q = svc.operateur(org, actor)

            def call(op, **kw):
                return svc.appeler(
                    q, "patrimoine." + op, kw
                )["resultat"]

            def version():
                return call("chantier.lister")["version"]

            def mut(op, **kw):
                return call(op, expected=version(), **kw)

            def refused(name, fn):
                try:
                    fn()
                except C.Refus as exc:
                    report["observations"][name] = exc.code
                    print("REFUS", name, exc.code)
                    check(name, True)
                else:
                    check(name, False)

            mut(
                "chantier.creer",
                cid="N15D",
                name="Qualification integree",
                objective="Continuites natives LOT05 LOT06"
            )

            mut("session.declarer")
            mut("chantier.selectionner", cid="N15D")

            campaign = mut(
                "campagne.creer",
                cid="N15D",
                mission="Qualification fonctionnelle"
            )["id"]

            rid = mut(
                "run.creer",
                campaign=campaign,
                steps_total=3
            )["id"]

            mut("run.preparer", rid=rid)
            mut("run.demarrer", rid=rid)

            e = svc.espace(org, actor)
            continuity = NT.Continuity(e)

            before_v, before = continuity.snapshot()

            operation = mut(
                "operation.planifier",
                rid=rid,
                intention="Qualification analytique N15D"
            )

            key = operation["id"]

            check(
                "operation_planned",
                operation["state"] == "PLANNED"
            )

            after_v, after = continuity.snapshot()

            check(
                "native_version_advanced",
                after_v > before_v
            )

            check(
                "native_run_preserved",
                rid in after["lot05"]["runs"]
            )

            check(
                "native_operation_persisted",
                key in after["lot06"]["operations"]
            )

            check(
                "operation_bound_to_run",
                after["lot06"]["operations"][key]["run"] == rid
            )

            check(
                "lot05_registry_preserved",
                before["lot05"] == after["lot05"]
            )

            refused(
                "stale_continuity_version_refused",
                lambda: call(
                    "operation.planifier",
                    expected=before_v,
                    rid=rid,
                    intention="Stale operation"
                )
            )

            check(
                "stale_write_no_mutation",
                continuity.snapshot() == (after_v, after)
            )

            reader = svc.operateur(org, "actor:reader")

            refused(
                "readonly_actor_write_refused",
                lambda: svc.appeler(
                    reader,
                    "patrimoine.operation.planifier",
                    {
                        "expected": after_v,
                        "rid": rid,
                        "intention": "Unauthorized write"
                    }
                )
            )

            foreign = svc.operateur(
                "org:foreign", "actor:foreign"
            )

            refused(
                "foreign_run_read_refused",
                lambda: svc.appeler(
                    foreign,
                    "patrimoine.operation.lister",
                    {"rid": rid}
                )
            )

            check(
                "negative_paths_no_mutation",
                continuity.snapshot() == (after_v, after)
            )

            # Simuler une exception entre deux modifications
            # du document transactionnel commun.
            def interrupted(d):
                d["lot05"]["runs"][rid][
                    "n15d_interruption_probe"
                ] = True

                raise RuntimeError(
                    "N15D_INJECTED_INTERRUPTION"
                )

            try:
                continuity.mutate(
                    after_v,
                    "n15d-interruption-probe",
                    interrupted
                )
            except RuntimeError as exc:
                check(
                    "injected_interruption_observed",
                    str(exc) == "N15D_INJECTED_INTERRUPTION"
                )
            else:
                check("injected_interruption_observed", False)

            check(
                "interrupted_transaction_no_partial_write",
                continuity.snapshot() == (after_v, after)
            )

            report["observations"]["continuity_version"] = after_v
            report["observations"]["run_id"] = rid
            report["observations"]["operation_id"] = key

            svc.fermer()
            svc = C.Service(db)

            q = svc.operateur(org, actor)
            e = svc.espace(org, actor)

            recovered = NT.Continuity(e).snapshot()

            check(
                "restart_exact_continuity_recovery",
                recovered == (after_v, after)
            )

            rows = call(
                "operation.lister",
                rid=rid
            )["operations"]

            check(
                "restart_operation_identity_preserved",
                len(rows) == 1
                and rows[0]["id"] == key
            )

            check(
                "restart_no_automatic_replay",
                rows[0]["classification"]
                == "non_rejouable_automatiquement"
            )

            report["observations"]["recovered_operation"] = rows[0]

            frontier = call("integration.udip.etat")

            check(
                "udip_execution_proof_not_invented",
                frontier["udip_execution_proof"] == "OPEN"
            )

            check(
                "closure_not_granted",
                frontier["closure_allowed"] is False
            )

            check(
                "authority_not_granted",
                frontier["execution_authorized"] is False
            )

        finally:
            svc.fermer()

    check(
        "canonical_runtime_unchanged",
        digest(rt) == initial_sha
    )

    report["observations"]["runtime_sha256"] = initial_sha

    report["continuity_qualification"] = (
        "PERSISTENCE_AND_PRECOMMIT_EXCEPTION_VERIFIED"
    )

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

    dest = SYNC / "P1_SYNC" / "REPORTS" / "NATIVE15D.json"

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
    print("CHECKS=", report["passed"], "/", report["total"])
    print("RUNTIME_MUTATION=FALSE")
    print("RELEASE=HOLD")

sys.exit(0 if report["status"] == "PASS" else 1)
