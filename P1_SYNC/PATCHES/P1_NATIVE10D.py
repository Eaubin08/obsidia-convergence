import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT / "P1_NATIVE09E.py"

MODULE = '''
from copy import deepcopy

import obsidia_p1_functional_reunification_v1 as REU
import obsidia_p1_longitudinal_v1 as LONG
import obsidia_p1_engineering_projects_v1 as EP
import obsidia_p1_resources_v1 as RES
import obsidia_udip_composition_v1 as UDIP

from .native_checkpoints import require
from . import native_business_composition as BC


def envelope(value, admissible, reason):
    return {
        "status": (
            "RESULTAT_ANALYTIQUE"
            if admissible else "HOLD_METIER"
        ),
        "native_result": value,
        "reason": reason,
        "authority": "NONE",
        "execution_authorized": False
    }


def constraints(args):
    require(set(args) == {"constraints"})

    result = UDIP.compose_constraints(
        args["constraints"]
    )

    ok = (
        result.get("admissible") is True
        and not result.get("non_demontree")
        and not result.get("incomparable")
    )

    return envelope(
        result,
        ok,
        "CONSTRAINT_COMPOSITION"
    )


def reunification(args):
    require(
        set(args) <= {"contract", "decisions"}
        and "contract" in args
    )

    contract = deepcopy(args["contract"])

    REU.contrat(contract)

    result = REU.derouler(
        contract,
        args.get("decisions")
    )

    # The complete native dossier is preserved.
    # No automatic adoption or source modification.
    return {
        "status": "HOLD_REVUE_REUNIFICATION",
        "native_result": result,
        "authority": "NONE",
        "execution_authorized": False,
        "source_modification_authorized": False
    }


def classify(args):
    require(set(args) == {"inventory"})

    result = REU.classer(
        args["inventory"]
    )

    return {
        "status": "RESULTAT_ANALYTIQUE",
        "native_result": result,
        "authority": "NONE",
        "execution_authorized": False
    }


def compare(args):
    require(
        set(args) == {
            "inventory",
            "classification",
            "cases"
        }
    )

    result = REU.comparer(
        args["inventory"],
        args["classification"],
        args["cases"]
    )

    return {
        "status": "RESULTAT_ANALYTIQUE",
        "native_result": result,
        "authority": "NONE",
        "execution_authorized": False
    }


def proposal(args):
    require(
        set(args) == {
            "inventory",
            "comparison",
            "contract"
        }
    )

    REU.contrat(args["contract"])

    result = REU.proposer(
        args["inventory"],
        args["comparison"],
        args["contract"]
    )

    return {
        "status": "PROPOSITION_NON_AUTORISEE",
        "native_result": result,
        "authority": "NONE",
        "execution_authorized": False
    }


def codex3(args):
    require(
        set(args) == {
            "objective",
            "baseline_metrics",
            "projected_metrics",
            "constraints",
            "preserve"
        }
    )

    result = LONG.qualifier_codex3_revue(
        **args
    )

    ok = (
        result.get("disposition")
        == "CANDIDAT_ADMISSIBLE_POUR_REVUE"
    )

    return envelope(
        result,
        ok,
        "REVIEW_ONLY_NOT_QUALIFIED"
    )


def udip_review(args):
    required = {
        "request",
        "operation_name",
        "payload",
        "actor_ref",
        "organization_ref",
        "mandate",
        "dependency_states",
        "resolved_proofs"
    }

    require(set(args) == required)

    # Explicit mandate required: never substitute
    # the historical default laboratory mandate.
    require(isinstance(args["mandate"], dict))
    require(bool(args["mandate"]))

    result = LONG.traduire_udip_authentique(
        args["request"],
        operation_name=args["operation_name"],
        payload=args["payload"],
        actor_ref=args["actor_ref"],
        organization_ref=args["organization_ref"],
        mandate=args["mandate"],
        dependency_states=args["dependency_states"],
        resolved_proofs=args["resolved_proofs"]
    )

    # Caller-supplied proofs are not independently
    # authenticated by this adapter.
    return {
        "status": "HOLD_VERIFICATION_AUTORITE",
        "native_result": result,
        "authority": "NONE",
        "execution_authorized": False,
        "proof_origin": "CALLER_SUPPLIED"
    }


def obsidure_screen(args):
    require(set(args) == {"source"})
    require(isinstance(args["source"], str))

    require(
        len(args["source"].encode("utf-8"))
        <= 64000
    )

    problems = EP.static_screen(
        args["source"]
    )

    return envelope(
        {
            "problems": problems,
            "static_screen_pass": not problems,
            "sandbox_executed": False,
            "candidate_qualified": False
        },
        not problems,
        "STATIC_SCREEN_ONLY"
    )


def resource_conflicts(args):
    require(
        set(args) == {
            "org", "besoins", "plans", "at"
        }
    )

    result = RES.conflits(
        args["org"],
        args["besoins"],
        args["plans"],
        args["at"]
    )

    return {
        "status": "RESULTAT_ANALYTIQUE",
        "native_result": result,
        "allocation_authorized": False,
        "execution_authorized": False
    }


def resource_compare(args):
    require(
        set(args) == {
            "org", "besoins", "at", "candidats"
        }
    )

    result = RES.comparer(
        args["org"],
        args["besoins"],
        args["at"],
        args["candidats"]
    )

    return {
        "status": "RESULTAT_ANALYTIQUE",
        "native_result": result,
        "allocation_authorized": False,
        "execution_authorized": False
    }


def resource_estimate(args):
    require(set(args) == {"mesures"})

    result = RES.estimer(args["mesures"])

    return envelope(
        result,
        result.get("etat") == "ESTIMEE",
        "ESTIMATION_NOT_ALLOCATION"
    )


def register():
    # Keep historical producer keys available.
    # New strict variants are explicit.
    extra = {
        "UDIP_CONSTRAINTS_STRICT": (
            constraints,
            "obsidia_udip_composition_v1",
            "compose_constraints"
        ),
        "UDIP_REVIEW": (
            udip_review,
            "obsidia_p1_longitudinal_v1",
            "traduire_udip_authentique"
        ),
        "CODEX3_REVIEW": (
            codex3,
            "obsidia_p1_longitudinal_v1",
            "qualifier_codex3_revue"
        ),
        "OBSIDURE_STATIC_SCREEN": (
            obsidure_screen,
            "obsidia_p1_engineering_projects_v1",
            "static_screen"
        ),
        "REUNIFICATION_CLASSIFY": (
            classify,
            "obsidia_p1_functional_reunification_v1",
            "classer"
        ),
        "REUNIFICATION_COMPARE": (
            compare,
            "obsidia_p1_functional_reunification_v1",
            "comparer"
        ),
        "REUNIFICATION_PROPOSE": (
            proposal,
            "obsidia_p1_functional_reunification_v1",
            "proposer"
        ),
        "REUNIFICATION_COMPLETE_REVIEW": (
            reunification,
            "obsidia_p1_functional_reunification_v1",
            "derouler"
        ),
        "RESOURCES_CONFLICTS": (
            resource_conflicts,
            "obsidia_p1_resources_v1",
            "conflits"
        ),
        "RESOURCES_COMPARE": (
            resource_compare,
            "obsidia_p1_resources_v1",
            "comparer"
        ),
        "RESOURCES_ESTIMATE_STRICT": (
            resource_estimate,
            "obsidia_p1_resources_v1",
            "estimer"
        )
    }

    require(
        not set(extra) & set(BC.PRODUCERS)
    )

    BC.PRODUCERS.update(extra)


def review_status(s, q, e):
    return {
        "producer_count": len(BC.PRODUCERS),
        "native_reunification": "AVAILABLE",
        "udip": "REVIEW_ONLY",
        "codex3": "REVIEW_ONLY",
        "obsidure": "STATIC_SCREEN_ONLY",
        "resources": "PROPOSAL_ONLY",
        "scheduler_worker": "NOT_CONNECTED",
        "authority": "NONE",
        "execution_authorized": False,
        "release": "HOLD"
    }


register()

OPS = {
    "patrimoine.moteurs.qualification.etat": (
        review_status,
        "LIRE",
        (),
        ()
    )
}
'''

TESTS = '''
            from p1_heritage_integration.native_business_engines import (
                constraints,
                resource_estimate,
                obsidure_screen
            )

            from p1_heritage_integration.native_business_composition import (
                PRODUCERS, compose
            )

            import obsidia_p1_functional_reunification_v1 as REU
            import obsidia_p1_resources_v1 as RES
            import obsidia_udip_composition_v1 as UDIP

            check(
                "seventeen_producers_registered",
                len(PRODUCERS) == 17
            )

            status = call(
                "moteurs.qualification.etat"
            )

            check(
                "qualification_boundaries_explicit",
                status["obsidure"] == "STATIC_SCREEN_ONLY"
                and status["scheduler_worker"]
                == "NOT_CONNECTED"
            )

            check(
                "historical_producers_preserved",
                all(k in PRODUCERS for k in (
                    "TRANSLATOR",
                    "UDIP_CONSTRAINTS",
                    "RESOURCES_ESTIMATE",
                    "RESOURCES_PLACE",
                    "OPTIMIZATION",
                    "REUNIFICATION_INVENTORY"
                ))
            )

            good = {
                "A": [{
                    "id": "limit",
                    "value": 10,
                    "satisfied": True
                }]
            }

            g = constraints({
                "constraints": good
            })

            check(
                "udip_native_positive",
                g["native_result"]
                == UDIP.compose_constraints(good)
                and g["status"] == "RESULTAT_ANALYTIQUE"
            )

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

            b = constraints({
                "constraints": bad
            })

            check(
                "udip_contradiction_hold",
                b["native_result"]["admissible"]
                is False
                and b["status"] == "HOLD_METIER"
            )

            unknown = constraints({
                "constraints": {
                    "A": [{
                        "id": "unknown",
                        "value": 10
                    }]
                }
            })

            check(
                "undemonstrated_constraint_hold",
                unknown["status"] == "HOLD_METIER"
            )

            unsatisfied = constraints({
                "constraints": {
                    "A": [{
                        "id": "limit",
                        "value": 10,
                        "satisfied": False
                    }]
                }
            })

            check(
                "unsatisfied_constraint_hold",
                unsatisfied["status"] == "HOLD_METIER"
            )

            measurements = [
                {
                    "duree_h": 1.0,
                    "evidence_ref": "LAB-A"
                },
                {
                    "duree_h": 2.0,
                    "evidence_ref": "LAB-B"
                },
                {
                    "duree_h": 3.0,
                    "evidence_ref": "LAB-C"
                }
            ]

            est = resource_estimate({
                "mesures": measurements
            })

            check(
                "resources_native_median",
                est["native_result"]
                == RES.estimer(measurements)
                and est["native_result"]["duree_h"] == 2.0
            )

            check(
                "unknown_resource_estimate_hold",
                resource_estimate({
                    "mesures": []
                })["status"] == "HOLD_METIER"
            )

            clean = obsidure_screen({
                "source": "def f(x): return x + 1"
            })

            check(
                "obsidure_static_positive",
                clean["native_result"][
                    "static_screen_pass"
                ] is True
            )

            unsafe = obsidure_screen({
                "source": "import os"
            })

            check(
                "obsidure_static_refusal",
                unsafe["status"] == "HOLD_METIER"
            )

            check(
                "static_screen_not_execution",
                clean["native_result"][
                    "sandbox_executed"
                ] is False
                and clean["native_result"][
                    "candidate_qualified"
                ] is False
            )

            contract = {
                "sources": [
                    {
                        "ref": "LAB-A",
                        "version": "1",
                        "perimetre": "lab",
                        "fichiers": {
                            "calc.py":
                            "def f(x): return x + 1"
                        },
                        "preuves": []
                    },
                    {
                        "ref": "LAB-B",
                        "version": "1",
                        "perimetre": "lab",
                        "fichiers": {
                            "calc.py":
                            "def f(x): return x + 1"
                        },
                        "preuves": []
                    }
                ],
                "conditions_de_qualification": [
                    "Conserver les sources"
                ],
                "conditions_d_arret": [
                    "Ne pas modifier les sources"
                ]
            }

            nodes = [
                {
                    "id": "INV",
                    "producer": "REUNIFICATION_INVENTORY",
                    "args": {"contract": contract}
                },
                {
                    "id": "CLA",
                    "producer": "REUNIFICATION_CLASSIFY",
                    "args": {
                        "inventory": {
                            "$result": "INV",
                            "path": []
                        }
                    }
                },
                {
                    "id": "CMP",
                    "producer": "REUNIFICATION_COMPARE",
                    "args": {
                        "inventory": {
                            "$result": "INV",
                            "path": []
                        },
                        "classification": {
                            "$result": "CLA",
                            "path": ["native_result"]
                        },
                        "cases": {}
                    }
                },
                {
                    "id": "PROP",
                    "producer": "REUNIFICATION_PROPOSE",
                    "args": {
                        "inventory": {
                            "$result": "INV",
                            "path": []
                        },
                        "comparison": {
                            "$result": "CMP",
                            "path": ["native_result"]
                        },
                        "contract": contract
                    }
                }
            ]

            links = [
                {
                    "from": a,
                    "to": b,
                    "type": "DEPENDANCE_OBLIGATOIRE"
                }
                for a, b in (
                    ("INV", "CLA"),
                    ("INV", "CMP"),
                    ("CLA", "CMP"),
                    ("INV", "PROP"),
                    ("CMP", "PROP")
                )
            ]

            inv = REU.inventorier(contract)
            cla = REU.classer(inv)
            cmp = REU.comparer(inv, cla, {})
            prop = REU.proposer(inv, cmp, contract)

            chain = call(
                "composition.evaluer",
                nodes=nodes,
                links=links
            )

            results = chain["results"]

            check(
                "native_inventory_equivalence",
                results["INV"]["value"] == inv
            )

            check(
                "native_classification_equivalence",
                results["CLA"]["value"][
                    "native_result"
                ] == cla
            )

            check(
                "native_comparison_equivalence",
                results["CMP"]["value"][
                    "native_result"
                ] == cmp
            )

            check(
                "native_proposal_equivalence",
                results["PROP"]["value"][
                    "native_result"
                ] == prop
            )

            check(
                "real_native_chain_propagation",
                results["CMP"]["inputs"]["inventory"]
                == inv
                and results["CMP"]["inputs"][
                    "classification"
                ] == cla
                and results["PROP"]["inputs"][
                    "comparison"
                ] == cmp
            )

            stored = call(
                "composition.creer",
                ref="LAB-NATIVE10D",
                nodes=nodes,
                links=links
            )

            check(
                "native_chain_persisted",
                stored["version"] == 1
                and stored["state"]["results"][
                    "PROP"
                ]["value"]["native_result"] == prop
            )

            blocked_nodes = [
                {
                    "id": "U",
                    "producer": "UDIP_CONSTRAINTS_STRICT",
                    "args": {"constraints": bad}
                },
                {
                    "id": "R",
                    "producer": "RESOURCES_ESTIMATE_STRICT",
                    "args": {"mesures": measurements}
                }
            ]

            blocked = compose(
                blocked_nodes,
                [{
                    "from": "U",
                    "to": "R",
                    "type": "DEPENDANCE_OBLIGATOIRE"
                }]
            )

            check(
                "native_business_hold_propagated",
                blocked["results"]["R"]["reason"]
                == "UPSTREAM_HOLD"
            )

            check(
                "all_authorities_preserved",
                status["execution_authorized"] is False
                and stored["state"][
                    "execution_authorized"
                ] is False
                and stored["state"]["release"] == "HOLD"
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
            "native_business_engines.py",
        "native_lot06 import OPS":
            "native_business_engines import OPS",
        "NATIVE09E": "NATIVE10D",
        "native09e": "native10d",
        "_NATIVE09D_OPS": "_NATIVE10C_OPS",
        "native09d_present": "native10c_present"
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

    # Include the traceback on a blocked run.
    source = source.replace(
        "except Exception as exc:\\n"
        "    report[",
        "except Exception as exc:\\n"
        "    import traceback\\n"
        "    traceback.print_exc()\\n"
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
