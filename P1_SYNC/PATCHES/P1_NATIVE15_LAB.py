import sys
import json
import tempfile
import runpy
import hashlib
import traceback
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
SYNC = Path(sys.argv[2]).resolve()

sys.path[:0] = [
    str(ROOT),
    str(ROOT / "scripts"),
    str(ROOT / "apps"),
    str(ROOT / "tests" / "integration"),
]

sys.dont_write_bytecode = True

report = {
    "jalon": "NATIVE15_LAB",
    "status": "HOLD",
    "checks": [],
    "source_mutation": False,
    "runtime_installed": False,
    "execution_authorized": False,
    "release": "HOLD",
}

def check(name, condition):
    report["checks"].append({
        "name": name,
        "pass": bool(condition),
    })
    print(("PASS " if condition else "FAIL ") + name)
    if not condition:
        raise AssertionError(name)

def digest(value):
    return hashlib.sha256(
        json.dumps(
            value,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    ).hexdigest()

def main():
    import obsidia_p1_canonical_runtime_v1
    import obsidia_p1_client_service_v1 as S
    import obsidia_p1_scheduler_v1 as SCH
    import obsidia_p1_workflow_functions_v1 as WF

    from p1_heritage_integration import (
        native_business_composition as BC,
        native_business_persistence as BP,
        native_business_qualification as BQ,
    )

    contracts = (
        SYNC / "P1_SYNC" / "CHECKPOINTS"
        / "NATIVE15_CONTRACTS.json"
    )

    check("contracts_present", contracts.is_file())

    check(
        "contracts_sha256",
        hashlib.sha256(contracts.read_bytes()).hexdigest()
        == "c063885b462246c4798526cc2e9bd1a0a6031cfacbec3a53cc1bdc4c3dbb0fbf"
    )

    data = json.loads(contracts.read_text(encoding="utf-8-sig"))
    fixture = data["scheduler_fixtures"][0]["source"]

    # Reutilisation du banc natif exact.
    candidates = [
        f for f in (ROOT / "tests").rglob("test_*.py")
        if "scheduler" in f.name
        and f.read_text(encoding="utf-8-sig").strip()
        == fixture.strip()
    ]

    check("native_scheduler_fixture", len(candidates) == 1)

    lab = runpy.run_path(str(candidates[0]))
    Banc = lab["Banc"]
    A = lab["A"]

    with tempfile.TemporaryDirectory(
        prefix="p1-native15-"
    ) as td:

        b = Banc(Path(td))
        svc = b.s
        q = svc.operateur(A, "actor:ada")
        e = svc.espace(A, "actor:ada")

        nodes = [{
            "id": "U",
            "producer": "UDIP_CONSTRAINTS",
            "args": {
                "constraints": {
                    "A": [{
                        "id": "limit",
                        "value": 10,
                        "satisfied": True,
                    }]
                }
            },
        }]

        created = BP.create(
            svc, q, e,
            ref="N15LAB",
            nodes=nodes,
            links=[],
        )

        saved = BP.read(svc, q, e, ref="N15LAB")
        state = saved["state"]

        check(
            "composition_native_valid",
            not BQ.validate_state(state)
        )

        check(
            "producer_fingerprints_current",
            state["producer_fingerprints"] == BP.fingerprints()
        )

        expected = digest(state)
        observed = []

        original = WF.FONCTIONS["besoin.traduire"]

        def consume(entree, contexte):
            current = BP.read(
                svc, q, e, ref="N15LAB"
            )["state"]

            if (
                digest(current) != expected
                or BQ.validate_state(current)
                or current["producer_fingerprints"]
                    != BP.fingerprints()
            ):
                raise S.Refus(
                    "NATIVE15_COMPOSITION_STALE", 409
                )

            result = current["results"]["U"]

            if result["nature"] != "RESULTAT_EFFECTIVEMENT_PRODUIT":
                raise S.Refus(
                    "NATIVE15_RESULT_NOT_AVAILABLE", 409
                )

            observed.append({
                "mission_ref": contexte.get("mission_ref"),
                "composition_sha256": expected,
                "result_sha256": digest(result["value"]),
            })

            # Le moteur historique recoit effectivement
            # la valeur produite, pas un resultat simule.
            translated = original(
                {**entree, "valeur": result["value"]},
                contexte,
            )
            observed[-1]["translator_result"] = translated
            report["observed"] = observed
            return translated

        try:
            WF.FONCTIONS["besoin.traduire"] = consume

            mission = b.mission(0, {
                "etapes": [{
                    "id": "e0",
                    "fonction": "besoin.traduire",
                    "entree": {"valeur": "N15LAB"},
                    "depend_de": [],
                }]
            })

            check(
                "native_mandate_valid",
                not SCH.mandat(svc, e, mission)
            )

            check(
                "native_worker_operation",
                b.t.tour() is not None
            )

            check(
                "analytical_result_consumed",
                len(observed) == 1
            )

            check(
                "mission_identity_matches",
                observed[0]["mission_ref"] == mission
            )

            receipt = b(
                "ada",
                "ordonnanceur.recu",
                mission_ref=mission,
            )

            check(
                "native_worker_receipt",
                receipt["etapes"]["e0"]["travailleur"]
                == "travailleur:essai"
            )

            report["observed"] = observed
            report["scheduler_receipt"] = receipt
            report["mission_before_completion"] = e.lire(
                "mission", mission
            )
            report["worker_incidents"] = b.t.incidents

            for _ in range(5):
                if receipt["etat"] == "TERMINEE":
                    break
                if b.t.tour() is None:
                    break
                receipt = b(
                    "ada",
                    "ordonnanceur.recu",
                    mission_ref=mission,
                )

            report["scheduler_receipt"] = receipt
            report["mission_final"] = e.lire(
                "mission", mission
            )
            report["worker_incidents"] = b.t.incidents

            print("MISSION_STATE=", receipt["etat"])
            print("STEP_STATE=", receipt["etapes"]["e0"])
            print("TRANSLATOR_RESULT=", observed[0].get(
                "translator_result"
            ))
            print("WORKER_INCIDENTS=", b.t.incidents)

            check(
                "native_mission_completed",
                receipt["etat"] == "TERMINEE"
            )

            check(
                "no_execution_authority",
                receipt["execution_authorized"] is False
            )

            report["observed"] = observed
            report["scheduler_receipt"] = receipt

        finally:
            WF.FONCTIONS["besoin.traduire"] = original
            svc.fermer()

    report["status"] = "LAB_PASS"

try:
    main()
except Exception as exc:
    report["error"] = repr(exc)
    traceback.print_exc()
finally:
    out = SYNC / "P1_SYNC" / "REPORTS" / "NATIVE15_LAB.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(
            report,
            indent=2,
            ensure_ascii=False,
            default=str,
        ),
        encoding="utf-8",
    )
    print("REPORT=", out)
    print("STATUS=", report["status"])
    print("RELEASE=HOLD")

sys.exit(0 if report["status"] == "LAB_PASS" else 1)
