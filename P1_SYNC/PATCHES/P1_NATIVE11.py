import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT / "P1_NATIVE09E.py"

MODULE = '''
from copy import deepcopy

from . import native_business_composition as BC
from . import native_business_persistence as BP
from .native_checkpoints import require

import obsidia_p1_resources_v1 as RES
import obsidia_p1_functional_reunification_v1 as REU
import obsidia_p1_scheduler_v1 as SCH


POLICY_VERSION = "P1-NATIVE11-STRICT-1"

OBLIGATIONS = {
    "E01": "Integralite patrimoniale",
    "E02": "Classification multi-role",
    "E03": "Preservation comportement historique",
    "E04": "Ordonnancement global et local",
    "E05": "Proprietaires natifs",
    "E06": "Convergence effective",
    "E07": "Stabilisation fractale",
    "E08": "Qualification cumulative",
    "E09": "Capitalisation des acquis",
    "E10": "Local first",
    "E11": "Separation capacite autorite",
    "E12": "Continuite sessions machines agents",
    "E13": "Structures scientifiques",
    "E14": "Qualification producteurs consommateurs",
    "E15": "Separation des phases",
    "E16": "Amelioration des outils",
    "E17": "Mesures ressources temps cout",
    "E18": "Prevention des omissions"
}

GENRE = "patrimoine_qualification_native"


def semantic_refusal(value):
    if not isinstance(value, dict):
        return True

    if value.get("admissible") is False:
        return True

    if value.get("admissible_for_review") is False:
        return True

    if value.get("non_demontree"):
        return True

    if value.get("incomparable"):
        return True

    if value.get("contradictoire"):
        return True

    if value.get("insatisfaites"):
        return True

    if value.get("etat") == "INCONNUE":
        return True

    if value.get("execution_authorized") is True:
        return True

    if value.get("sovereign_authority_granted") is True:
        return True

    native = value.get("native_result")

    if isinstance(native, dict):
        if semantic_refusal(native):
            return True

    return False


def strict_registry():
    registry = {}

    for key, entry in BC.PRODUCERS.items():
        fn, module, name = entry

        def guarded(args, fn=fn, key=key):
            result = fn(deepcopy(args))

            if semantic_refusal(result):
                return {
                    "status": "HOLD_CONTRAT_METIER",
                    "native_result": result,
                    "producer": key,
                    "authority": "NONE",
                    "execution_authorized": False
                }

            return result

        registry[key] = (guarded, module, name)

    return registry


def evaluate(s, q, e, nodes, links):
    out = BC.compose(
        nodes,
        links,
        strict_registry()
    )

    out["policy_version"] = POLICY_VERSION
    out["qualification"] = "ANALYTICAL_ONLY"

    return out


def validate_state(state):
    issues = []

    for nid, row in state.get("results", {}).items():
        if row.get("nature") != (
            "RESULTAT_EFFECTIVEMENT_PRODUIT"
        ):
            issues.append({
                "node": nid,
                "reason": "RESULT_NOT_AVAILABLE"
            })
            continue

        value = row.get("value")

        if semantic_refusal(value):
            issues.append({
                "node": nid,
                "reason": "NATIVE_CONTRACT_HOLD"
            })

        if row.get("output_sha256") != BC.digest(value):
            issues.append({
                "node": nid,
                "reason": "OUTPUT_DIGEST_MISMATCH"
            })

        if row.get("inputs_sha256") != BC.digest(
            row.get("inputs")
        ):
            issues.append({
                "node": nid,
                "reason": "INPUT_DIGEST_MISMATCH"
            })

        for parent, sha in row.get(
            "dependencies", {}
        ).items():
            upstream = state["results"].get(parent)

            if (
                upstream is None
                or upstream.get("nature")
                != "RESULTAT_EFFECTIVEMENT_PRODUIT"
                or upstream.get("output_sha256") != sha
            ):
                issues.append({
                    "node": nid,
                    "reason": "DEPENDENCY_NOT_VERIFIED",
                    "dependency": parent
                })

    return issues


def inspect(s, q, e, ref):
    obj = BP.read(s, q, e, ref)
    state = obj["state"]

    issues = validate_state(state)

    current = BP.fingerprints()

    for node in state["nodes"]:
        producer = node["producer"]

        if current.get(producer) != state.get(
            "producer_fingerprints", {}
        ).get(producer):
            issues.append({
                "node": node["id"],
                "reason": "PRODUCER_VERSION_CHANGED"
            })

    return {
        "ref": ref,
        "version": obj["version"],
        "state_sha256": BC.digest(state),
        "policy_version": POLICY_VERSION,
        "issues": issues,
        "status": (
            "HOLD"
            if issues else "ANALYTICAL_REVIEW_AVAILABLE"
        ),
        "authority": "NONE",
        "execution_authorized": False,
        "qualification_independante": False,
        "release": "HOLD"
    }


def seal(s, q, e, ref, expected, receipt_ref):
    BP.identity(receipt_ref)

    result = inspect(s, q, e, ref)

    require(result["version"] == expected)

    result["schema"] = "p1/native11/review/1"

    old = e.trouver(GENRE, receipt_ref)

    if old:
        require(old["corps"] == result)

        return {
            "ref": receipt_ref,
            "version": old["version"],
            "review": old["corps"]
        }

    obj = e.ecrire(
        GENRE,
        receipt_ref,
        result,
        attendu=0
    )

    return {
        "ref": receipt_ref,
        "version": obj["version"],
        "review": result
    }


def read_receipt(s, q, e, ref):
    BP.identity(ref)

    obj = e.lire(GENRE, ref)

    return {
        "ref": ref,
        "version": obj["version"],
        "review": obj["corps"]
    }


def scheduler_review(s, q, e, mission_ref):
    # Reuse the native Scheduler consultation.
    # No worker launch, allocation or delegation.
    result = SCH.impact(
        s, q, e, mission_ref
    )

    return {
        "native_result": result,
        "worker_started": False,
        "authority": "NONE",
        "execution_authorized": False
    }


def scheduler_state(s, q, e):
    result = SCH.etat(s, q, e)

    return {
        "native_result": result,
        "worker_started": False,
        "authority": "NONE",
        "execution_authorized": False
    }


def completeness(s, q, e):
    # No obligation is closed by a caller assertion.
    # Preserve the full register even when evidence
    # is not yet attached.
    obligations = [
        {
            "id": k,
            "objective": v,
            "status": "A_QUALIFIER",
            "closure_authorized": False
        }
        for k, v in OBLIGATIONS.items()
    ]

    return {
        "schema": "p1/native11/completeness/1",
        "obligations": obligations,
        "producer_count": len(BC.PRODUCERS),
        "open_boundaries": [
            "SCHEDULER_WORKER_COMPOSITION_BINDING",
            "LOT05_LOT06_COMPOSITION_BINDING",
            "OBSIDURE_SEPARATE_CONFINEMENT",
            "PERSISTENT_STRUCTURAL_LEARNING",
            "UDIP_AUTHENTIC_PROOF_BINDING",
            "COMPLETE_REUNIFICATION_QUALIFICATION",
            "PRODUCER_TRANSITIVE_FINGERPRINTS",
            "LEGACY_COMPOSITION_ENTRYPOINT_POLICY",
            "GLOBAL_REGRESSION",
            "INDEPENDENT_QUALIFICATION"
        ],
        "status": "HOLD_COMPLETENESS",
        "authority": "NONE",
        "release": "HOLD"
    }


OPS = {
    "patrimoine.composition.evaluer_strict": (
        evaluate,
        "PILOTER",
        ("nodes", "links"),
        ()
    ),
    "patrimoine.composition.qualifier": (
        inspect,
        "LIRE",
        ("ref",),
        ()
    ),
    "patrimoine.composition.recu_qualification": (
        seal,
        "PILOTER",
        ("ref", "expected", "receipt_ref"),
        ()
    ),
    "patrimoine.composition.recu_qualification.lire": (
        read_receipt,
        "LIRE",
        ("ref",),
        ()
    ),
    "patrimoine.scheduler.etat": (
        scheduler_state,
        "LIRE",
        (),
        ()
    ),
    "patrimoine.scheduler.impact": (
        scheduler_review,
        "LIRE",
        ("mission_ref",),
        ()
    ),
    "patrimoine.completude.etat": (
        completeness,
        "LIRE",
        (),
        ()
    )
}
'''

TESTS = '''
            from p1_heritage_integration.native_business_qualification import (
                semantic_refusal,
                validate_state,
                OBLIGATIONS
            )

            from copy import deepcopy

            bad = {
                "A": [{
                    "id": "limit",
                    "value": 10,
                    "satisfied": True
                }],
                "B": [{
                    "id": "limit",
                    "value": 20,
                    "satisfied": True
                }]
            }

            good = {
                "A": [{
                    "id": "limit",
                    "value": 10,
                    "satisfied": True
                }]
            }

            measurements = [
                {
                    "duree_h": x,
                    "evidence_ref": "LAB-" + str(x)
                }
                for x in (1, 2, 3)
            ]

            nodes = [
                {
                    "id": "U",
                    "producer": "UDIP_CONSTRAINTS",
                    "args": {"constraints": bad}
                },
                {
                    "id": "R",
                    "producer": "RESOURCES_ESTIMATE",
                    "args": {"mesures": measurements}
                }
            ]

            links = [{
                "from": "U",
                "to": "R",
                "type": "DEPENDANCE_OBLIGATOIRE"
            }]

            strict = call(
                "composition.evaluer_strict",
                nodes=nodes,
                links=links
            )

            check(
                "legacy_udip_semantic_refusal",
                strict["results"]["U"]["nature"]
                == "RESULTAT_REFUSE"
            )

            check(
                "legacy_downstream_blocked",
                strict["results"]["R"]["reason"]
                == "UPSTREAM_HOLD"
            )

            positive_nodes = deepcopy(nodes)
            positive_nodes[0]["args"] = {
                "constraints": good
            }

            positive = call(
                "composition.evaluer_strict",
                nodes=positive_nodes,
                links=links
            )

            check(
                "positive_native_chain",
                positive["status"] == "RESULTATS_PRODUITS"
                and positive["results"]["R"]["value"][
                    "duree_h"
                ] == 2
            )

            check(
                "strict_policy_attached",
                positive["policy_version"]
                == "P1-NATIVE11-STRICT-1"
            )

            unknown = call(
                "composition.evaluer_strict",
                nodes=[{
                    "id": "R",
                    "producer": "RESOURCES_ESTIMATE",
                    "args": {"mesures": []}
                }],
                links=[]
            )

            check(
                "unknown_estimate_not_usable",
                unknown["results"]["R"]["nature"]
                == "RESULTAT_REFUSE"
            )

            check(
                "authority_claim_refused",
                semantic_refusal({
                    "execution_authorized": True
                })
            )

            stored = call(
                "composition.creer",
                ref="LAB-N11-LEGACY",
                nodes=nodes,
                links=links
            )

            review = call(
                "composition.qualifier",
                ref="LAB-N11-LEGACY"
            )

            check(
                "legacy_generation_review_hold",
                review["status"] == "HOLD"
                and any(
                    x["reason"] == "NATIVE_CONTRACT_HOLD"
                    for x in review["issues"]
                )
            )

            receipt = call(
                "composition.recu_qualification",
                ref="LAB-N11-LEGACY",
                expected=1,
                receipt_ref="LAB-N11-RECEIPT"
            )

            check(
                "hold_receipt_persisted",
                receipt["version"] == 1
                and receipt["review"]["status"] == "HOLD"
            )

            repeated = call(
                "composition.recu_qualification",
                ref="LAB-N11-LEGACY",
                expected=1,
                receipt_ref="LAB-N11-RECEIPT"
            )

            check(
                "receipt_idempotent",
                repeated == receipt
            )

            revised = call(
                "composition.reviser",
                ref="LAB-N11-LEGACY",
                expected=1,
                changes={
                    "U": {"constraints": good}
                }
            )

            check(
                "native_chain_revision",
                revised["version"] == 2
                and revised["state"]["recalculated"]
                == ["R", "U"]
            )

            current = call(
                "composition.qualifier",
                ref="LAB-N11-LEGACY"
            )

            check(
                "corrected_generation_review",
                current["status"]
                == "ANALYTICAL_REVIEW_AVAILABLE"
                and not current["issues"]
            )

            old = call(
                "composition.recu_qualification.lire",
                ref="LAB-N11-RECEIPT"
            )

            check(
                "historical_hold_preserved",
                old["review"]["version"] == 1
                and old["review"]["status"] == "HOLD"
            )

            tampered = deepcopy(revised["state"])
            tampered["results"]["R"]["value"][
                "duree_h"
            ] = 99

            check(
                "tampered_output_detected",
                any(
                    x["reason"] == "OUTPUT_DIGEST_MISMATCH"
                    for x in validate_state(tampered)
                )
            )

            broken = deepcopy(revised["state"])
            broken["results"]["R"]["dependencies"][
                "U"
            ] = "0" * 64

            check(
                "dependency_tampering_detected",
                any(
                    x["reason"]
                    == "DEPENDENCY_NOT_VERIFIED"
                    for x in validate_state(broken)
                )
            )

            try:
                call(
                    "composition.recu_qualification",
                    ref="LAB-N11-LEGACY",
                    expected=1,
                    receipt_ref="LAB-N11-STALE"
                )
                stale_denied = False
            except C.Refus:
                stale_denied = True

            check(
                "stale_receipt_denied",
                stale_denied
            )

            import inspect as pyinspect

            try:
                call("scheduler.etat")
                missing_org_denied = False
            except C.Refus as exc:
                if str(exc) != "OBJET_INCONNU":
                    raise
                missing_org_denied = True

            check(
                "scheduler_missing_organisation_denied",
                missing_org_denied
            )

            import obsidia_p1_scheduler_v1 as SCH

            e_lab = svc.espace(org, "actor:a")

            import runpy
            from pathlib import Path

            fixture_path = (
                Path(C.__file__).resolve().parent
                / "tests"
                / "integration"
                / "test_p1_product_organization_assignments_v1.py"
            )

            if not fixture_path.is_file():
                raise RuntimeError(
                    "HISTORICAL_ORGANISATION_FIXTURE_MISSING"
                )

            historical = runpy.run_path(
                str(fixture_path)
            )

            snapshot = historical["c1"]()
            extension = historical["extension"](snapshot)

            organisation = {
                "company_model_snapshot": snapshot,
                "actor_assignment_extension": extension
            }

            # Validate through the historical native profile.
            profile = historical["profile"](
                ext=extension,
                snapshot=snapshot,
                at=svc._at()
            )

            print(
                "HISTORICAL_PROFILE_STATUS=",
                profile.get("status")
            )

            actifs = svc._actifs(organisation)

            check(
                "historical_native_assignment_profile",
                isinstance(actifs, set)
                and profile.get("status") not in (
                    None,
                    "INVALID",
                    "HOLD_INVALID_OR_UNBOUND"
                )
            )

            e_lab.ecrire(
                "organisation",
                "organisation",
                {"organisation": organisation},
                attendu=0
            )

            check(
                "scheduler_organisation_provisioned",
                svc._org(e_lab)["corps"][
                    "organisation"
                ] == organisation
            )

            native_scheduler = SCH.etat(
                svc, a, e_lab
            )

            scheduler = call("scheduler.etat")

            check(
                "native_scheduler_consultation",
                scheduler["worker_started"] is False
                and "native_result" in scheduler
                and scheduler["authority"] == "NONE"
            )

            check(
                "scheduler_native_result_available",
                isinstance(native_scheduler, dict)
                and isinstance(
                    scheduler["native_result"], dict
                )
            )

            comp = call("completude.etat")

            check(
                "all_18_obligations_present",
                len(comp["obligations"]) == 18
                and {
                    x["id"] for x in comp["obligations"]
                } == set(OBLIGATIONS)
            )

            check(
                "premature_closure_prevented",
                comp["status"] == "HOLD_COMPLETENESS"
                and all(
                    x["closure_authorized"] is False
                    for x in comp["obligations"]
                )
            )

            svc.fermer()
            svc = C.Service(db)
            a = svc.operateur(org, "actor:a")

            restored = call(
                "composition.recu_qualification.lire",
                ref="LAB-N11-RECEIPT"
            )

            check(
                "qualification_receipt_restart",
                restored == old
            )

            check(
                "release_hold_preserved",
                current["execution_authorized"] is False
                and current["qualification_independante"]
                is False
                and comp["release"] == "HOLD"
            )
'''


def build():
    if not BASE.is_file():
        raise RuntimeError(
            "NATIVE09E_INSTALLER_MISSING"
        )

    source = BASE.read_text(
        encoding="utf-8-sig"
    )

    source, count = re.subn(
        r"(?m)^MODULE=.*$",
        lambda _: "MODULE=" + json.dumps(MODULE),
        source,
        count=1
    )

    if count != 1:
        raise RuntimeError(
            "MODULE_TEMPLATE_MISMATCH"
        )

    replacements = {
        "native_lot06.py":
            "native_business_qualification.py",
        "native_lot06 import OPS":
            "native_business_qualification import OPS",
        "NATIVE09E": "NATIVE11",
        "native09e": "native11",
        "_NATIVE09D_OPS": "_NATIVE10D_OPS",
        "native09d_present": "native10d_present"
    }

    for old, new in replacements.items():
        source = source.replace(old, new)

    start = source.index(
        '            o=mut("operation.planifier"'
    )

    end = source.index(
        "        finally: svc.fermer()",
        start
    )

    source = (
        source[:start]
        + TESTS
        + source[end:]
    )

    source = source.replace(
        "except Exception as exc:\n"
        "    report[",
        "except Exception as exc:\n"
        "    import traceback\n"
        "    traceback.print_exc()\n"
        "    report[",
        1
    )

    return compile(
        source,
        str(Path(__file__).resolve()),
        "exec"
    )


if __name__ == "__main__":
    exec(build(), globals())
