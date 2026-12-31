import sys
import json
import shutil
import hashlib
import tempfile
import traceback
import runpy
from pathlib import Path
from copy import deepcopy

T = Path(sys.argv[1]).resolve()
SYNC = Path(sys.argv[2]).resolve()
ROOT = SYNC / "P1_SYNC"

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
    "frontiers": {},
    "release": "HOLD",
    "execution_authorized": False,
    "runtime_mutation": False,
}

def check(name, condition):
    report["checks"].append({
        "name": name,
        "pass": bool(condition),
    })
    print("PASS" if condition else "FAIL", name)
    if not condition:
        raise AssertionError(name)

def digest_file(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def inventory():
    files = [
        T / "obsidia_p1_canonical_runtime_v1.py",
        *sorted(
            (T / "p1_heritage_integration").rglob("*.py")
        ),
    ]

    return {
        str(p.relative_to(T)): digest_file(p)
        for p in files
    }

def main():
    check(
        "disk_reserve",
        shutil.disk_usage(T).free > 4 * 1024**3
    )

    initial = inventory()

    import obsidia_p1_canonical_runtime_v1
    import obsidia_p1_client_service_v1 as S
    import obsidia_p1_scheduler_v1 as SCH
    import obsidia_p1_workflow_functions_v1 as WF

    from p1_heritage_integration import (
        native_business_composition as BC,
        native_business_persistence as BP,
        native_business_qualification as BQ,
        native_business_scheduler_consumer as SC,
        native_business_udip_bridge as UB,
        native_business_acquis as BA,
    )

    for name in (
        "NATIVE12",
        "NATIVE13",
        "NATIVE14",
        "NATIVE15B",
        "NATIVE15C",
        "NATIVE15D",
    ):
        previous = json.loads(
            (ROOT / "REPORTS" / (name + ".json"))
            .read_text(encoding="utf-8-sig")
        )

        check(
            name + "_acquired",
            previous["status"] in (
                "PASS", "CONSOLIDATED_PARTIAL"
            )
        )

    report["observations"]["operations"] = len(
        S.OPERATIONS
    )

    report["observations"]["producers"] = sorted(
        BC.PRODUCERS
    )

    check(
        "native_operations_preserved",
        len(S.OPERATIONS) >= 132
    )

    check(
        "native_producers_preserved",
        len(BC.PRODUCERS) >= 17
    )

    contract_path = (
        ROOT / "CHECKPOINTS" /
        "NATIVE15_CONTRACTS.json"
    )

    check(
        "native_contract_integrity",
        digest_file(contract_path).lower() ==
        "c063885b462246c4798526cc2e9bd1a0a6031cfacbec3a53cc1bdc4c3dbb0fbf"
    )

    contracts = json.loads(
        contract_path.read_text(encoding="utf-8-sig")
    )

    source = contracts["scheduler_fixtures"][0]["source"]

    fixtures = [
        p for p in (T / "tests").rglob("test_*.py")
        if "scheduler" in p.name
        and p.read_text(
            encoding="utf-8-sig"
        ).strip() == source.strip()
    ]

    check("exact_native_fixture", len(fixtures) == 1)

    lab = runpy.run_path(str(fixtures[0]))
    Banc = lab["Banc"]
    A, B = lab["A"], lab["B"]

    with tempfile.TemporaryDirectory(
        prefix="p1-native16-",
        dir=Path.home() / "Downloads"
    ) as td:

        db = Path(td)
        b = Banc(db, orgs=(A, B))

        try:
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

            BP.create(
                svc, q, e,
                ref="N16COMPOSITION",
                nodes=nodes,
                links=[]
            )

            saved = BP.read(
                svc, q, e,
                ref="N16COMPOSITION"
            )

            state = saved["state"]

            check(
                "composition_integrity",
                not BQ.validate_state(state)
            )

            check(
                "producer_fingerprints_current",
                state["producer_fingerprints"]
                == BP.fingerprints()
            )

            desc = SC.descriptor(
                "N16COMPOSITION",
                saved["version"],
                state,
                "U"
            )

            actual = SC.resolve(svc, A, desc)

            check(
                "resolved_value_integrity",
                BC.digest(actual)
                == desc["output_sha256"]
            )

            # Organisation reelle, non constante
            # injectee dans le consommateur.
            native_org = svc._org(e)["corps"]["organisation"]

            check(
                "organization_a_resolved",
                SC.resolve_organization(
                    svc, native_org
                ) == A
            )

            eb = svc.espace(B, "actor:ada")
            native_b = svc._org(eb)["corps"]["organisation"]

            check(
                "organization_b_resolved",
                SC.resolve_organization(
                    svc, native_b
                ) == B
            )

            try:
                SC.resolve(svc, B, desc)
            except S.Refus as exc:
                report["observations"][
                    "foreign_refusal"
                ] = exc.code

                check("foreign_composition_refused", True)
            else:
                check("foreign_composition_refused", False)

            encoded = SC.encode_descriptor(desc)

            workflow = {
                "etapes": [
                    {
                        "id": "e0",
                        "fonction": "besoin.traduire",
                        "entree": {"valeur": encoded},
                        "depend_de": [],
                    },
                    {
                        "id": "e1",
                        "fonction": "besoin.traduire",
                        "entree": {"valeur": encoded},
                        "depend_de": ["e0"],
                    },
                ]
            }

            # Mission native de reference :
            # entree analytique directe, sans transport.
            direct_workflow = {
                "etapes": [{
                    "id": "e0",
                    "fonction": "besoin.traduire",
                    "entree": {"valeur": actual},
                    "depend_de": [],
                }]
            }

            reference = b.mission(
                0, direct_workflow
            )

            b.vider()

            direct = e.lire(
                "mission", reference
            )["corps"]

            check(
                "direct_native_translation_completed",
                direct["etat"] == "TERMINEE"
            )

            expected = deepcopy(
                direct["resultats"]["e0"]["sortie"]
            )

            check(
                "direct_translation_concordant",
                expected["statut"]
                == "REPRESENTATIONS_CONCORDANTES"
            )

            mission = b.mission(1, workflow)

            check(
                "native_mandate_valid",
                not SCH.mandat(svc, e, mission)
            )

            check(
                "first_worker_tour",
                b.t.tour() is not None
            )

            partial = e.lire(
                "mission", mission
            )["corps"]

            check(
                "first_step_persisted",
                partial["resultats"]["e0"]["etat"]
                == "FAITE"
            )

            check(
                "second_step_not_executed",
                "e1" not in partial["resultats"]
            )

            first = deepcopy(
                partial["resultats"]["e0"]
            )

            check(
                "direct_and_consumed_results_equivalent",
                first["sortie"] == expected
            )

            report["observations"]["direct_result"] = expected

            report["observations"]["consumed_result"] = (
                first["sortie"]
            )

            report["observations"]["descriptor"] = desc

            # Fermeture apres la premiere etape.
            # Aucun reset de mission, aucune recreation.
            svc.fermer()

            b.s = S.Service(db, horloge=b.h)
            svc = b.s

            b.t = SCH.Travailleur(
                svc, "travailleur:reprise"
            )

            q = svc.operateur(A, "actor:ada")
            e = svc.espace(A, "actor:ada")

            recovered = e.lire(
                "mission", mission
            )["corps"]

            check(
                "restart_mission_exact_recovery",
                recovered == partial
            )

            check(
                "restart_composition_exact_recovery",
                BP.read(
                    svc, q, e,
                    ref="N16COMPOSITION"
                )["state"] == state
            )

            check(
                "restart_mandate_valid",
                not SCH.mandat(svc, e, mission)
            )

            b.vider()

            final = e.lire(
                "mission", mission
            )["corps"]

            check(
                "resumed_mission_completed",
                final["etat"] == "TERMINEE"
            )

            check(
                "first_step_not_reexecuted",
                final["resultats"]["e0"] == first
            )

            second = final["resultats"]["e1"]

            check(
                "second_step_completed",
                second["etat"] == "FAITE"
            )

            check(
                "second_worker_identity",
                second["travailleur"]
                == "travailleur:reprise"
            )

            check(
                "resumed_result_equivalent",
                second["sortie"] == expected
            )

            receipt = b(
                "ada",
                "ordonnanceur.recu",
                mission_ref=mission
            )

            check(
                "receipt_authority_unchanged",
                receipt["execution_authorized"] is False
            )

            check(
                "receipt_two_steps",
                len(receipt["etapes"]) == 2
            )

            bridge = svc.appeler(
                q,
                "patrimoine.scheduler.recu.analytique",
                {"mission_ref": mission}
            )["resultat"]

            check(
                "positive_scheduler_receipt_bridge",
                bridge["status"]
                == "ANALYTICAL_RECEIPT_CURRENT"
            )

            check(
                "bridge_two_consumed_results",
                len(bridge["consumed"]) == 2
            )

            check(
                "bridge_nonsovereign",
                bridge["execution_authorized"] is False
                and bridge["independent_proof"] is False
            )

            report["observations"][
                "native_receipt"
            ] = receipt

            report["observations"][
                "analytical_receipt"
            ] = bridge

            # Revision causale apres consommation.
            BP.revise(
                svc, q, e,
                ref="N16COMPOSITION",
                expected=saved["version"],
                changes={
                    "U": {
                        "constraints": {
                            "A": [{
                                "id": "limit",
                                "value": 15,
                                "satisfied": True,
                            }]
                        }
                    }
                }
            )

            revised = BP.read(
                svc, q, e,
                ref="N16COMPOSITION"
            )

            check(
                "composition_revision_advanced",
                revised["version"] > saved["version"]
            )

            stale = svc.appeler(
                q,
                "patrimoine.scheduler.recu.analytique",
                {"mission_ref": mission}
            )["resultat"]

            check(
                "historical_receipt_not_current",
                stale["status"] == "HOLD_RECEIPT_REVIEW"
            )

            check(
                "stale_receipt_explicit_reason",
                any(
                    x.get("reason")
                    == "N15_COMPOSITION_VERSION_CHANGED"
                    for x in stale["issues"]
                )
            )

            check(
                "historical_mission_preserved",
                e.lire(
                    "mission", mission
                )["corps"] == final
            )

            report["observations"][
                "stale_receipt"
            ] = stale

            check(
                "no_worker_incidents",
                not b.t.incidents
            )

        finally:
            b.s.fermer()

    dependencies = BA.dependency_inventory()

    report["observations"][
        "dependency_inventory"
    ] = dependencies

    report["frontiers"] = {
        "scheduler_persistent_consumption":
            "VERIFIED",
        "scheduler_clean_restart":
            "VERIFIED",
        "multi_organization_resolution":
            "VERIFIED_IN_TWO_ORGANIZATION_LAB",
        "direct_consumed_output_equivalence":
            "VERIFIED_ON_TESTED_COMPOSITION",
        "positive_scheduler_receipt":
            "VERIFIED",
        "stale_receipt_invalidation":
            "VERIFIED",
        "historical_result_preservation":
            "VERIFIED",
        "actual_consumed_input_receipt_hash":
            "NOT_ESTABLISHED",
        "scheduler_abrupt_process_death":
            "NOT_ESTABLISHED",
        "udip_authentic_business_proof_consumption":
            "NOT_ESTABLISHED",
        "lot05_lot06_physical_crash_atomicity":
            "NOT_ESTABLISHED",
        "scheduler_lot05_lot06_atomic_binding":
            "NOT_ESTABLISHED",
        "exhaustive_patrimonial_coverage":
            "NOT_ESTABLISHED",
        "independent_qualification":
            "NOT_ESTABLISHED",
    }

    check(
        "runtime_sources_unchanged",
        inventory() == initial
    )

    report["observations"][
        "source_manifest"
    ] = initial

    report["closure_allowed"] = False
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

    dest = ROOT / "REPORTS" / "NATIVE16.json"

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
