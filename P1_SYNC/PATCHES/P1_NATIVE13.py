import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT / "P1_NATIVE09E.py"

MODULE = '''
import ast
import hashlib

from copy import deepcopy

import obsidia_p1_functional_reunification_v1 as REU
import obsidia_p1_engineering_projects_v1 as EP

from . import native_business_composition as BC
from . import native_business_persistence as BP
from . import native_business_qualification as BQ
from . import native_business_unified as BU
from . import native_business_acquis as BA
from . import native_business_dependencies as BD

from .native_checkpoints import require

GENRE = "patrimoine_reunification_qualification"


def qualified_observations(result, cases):
    expected = {case["nom"] for case in cases}

    rows = result.get("results", [])

    return (
        bool(expected)
        and len(expected) == len(cases)
        and result.get("status") == "ALL_PASS"
        and result.get("load_error") is None
        and result.get(
            "observation_separee_uniquement"
        ) is True
        and len(rows) == len(cases)
        and {row.get("name") for row in rows}
        == expected
        and all(
            row.get("status") == "PASS"
            and row.get("observation") == "SEPAREE"
            for row in rows
        )
    )


def execute_cases(source, cases):
    require(isinstance(source, str))
    require(len(source.encode("utf-8")) <= 64000)
    require(isinstance(cases, list))
    require(1 <= len(cases) <= 24)

    result = EP.run_sandbox_tests(
        source,
        cases,
        limite_s=15,
        confinement="wsl",
        exiger_separee=True
    )

    source_sha = hashlib.sha256(
        source.encode("utf-8")
    ).hexdigest()

    return {
        "source_sha256": source_sha,
        "cases_sha256": BC.digest(cases),
        "native_result": result,
        "qualified": (
            qualified_observations(result, cases)
            and result.get("candidat_sha256")
            == source_sha
        ),
        "unconfined_fallback": False
    }


def lab_contract():
    return {
        "sources": [
            {
                "ref": "LAB-A",
                "version": "1",
                "perimetre": "laboratoire",
                "fichiers": {
                    "calc.py": (
                        "def increment(x):"
                        + chr(10)
                        + "    return x + 1"
                        + chr(10)
                    )
                },
                "preuves": []
            },
            {
                "ref": "LAB-B",
                "version": "1",
                "perimetre": "laboratoire",
                "fichiers": {
                    "calc.py": (
                        "def double(x):"
                        + chr(10)
                        + "    return x * 2"
                        + chr(10)
                    )
                },
                "preuves": []
            }
        ],
        "proteger": ["increment", "double"],
        "cas": {
            "increment": [
                {
                    "nom": "increment-positive",
                    "expression": "increment(4)",
                    "attendu": 5
                },
                {
                    "nom": "increment-negative",
                    "expression": "increment(-2)",
                    "attendu": -1
                }
            ],
            "double": [
                {
                    "nom": "double-positive",
                    "expression": "double(4)",
                    "attendu": 8
                },
                {
                    "nom": "double-negative",
                    "expression": "double(-2)",
                    "attendu": -4
                }
            ]
        },
        "conditions_de_qualification": [
            "Observations separees",
            "Conservation des fonctions"
        ],
        "conditions_d_arret": [
            "Absence de confinement",
            "Observation manquante",
            "Comportement divergent"
        ]
    }


def qualify_contract(contract):
    BC.bounded(contract)

    c = deepcopy(contract)

    REU.contrat(c)

    inv = REU.inventorier(c)

    require(len(inv["unites"]) <= 12)

    cla = REU.classer(inv)

    # Structural comparison only.
    # All executable cases pass through execute_cases.
    comparison = REU.comparer(inv, cla, {})

    prop = REU.proposer(inv, comparison, c)

    comp = REU.composer(inv, prop, {})

    ast.parse(comp["source"])

    represented = {
        uid
        for row in comp["provenance"]
        for uid in row["represente"]
    }

    units = inv["unites"]

    missing = sorted(set(units) - represented)

    observations = []
    composed_cases = []
    uncovered = []
    missing_dependencies = []

    for uid, unit in sorted(units.items()):

        if unit.get("absentes"):
            missing_dependencies.append(uid)

        if unit["genre"] != "FONCTION":
            continue

        name = unit["nom"]

        cases = c.get("cas", {}).get(name, [])

        target = comp["noms"].get(uid)

        if not cases or not target:
            uncovered.append(uid)
            continue

        original_source = REU._module(inv, uid)

        original = execute_cases(
            original_source,
            cases
        )

        observations.append({
            "unit": uid,
            "original_name": name,
            "composed_name": target,
            "observation": original
        })

        for case in cases:
            expression = ast.parse(
                case["expression"],
                mode="eval"
            )

            for node in ast.walk(expression):
                if (
                    isinstance(node, ast.Name)
                    and node.id == name
                ):
                    node.id = target

            composed_cases.append({
                **deepcopy(case),
                "nom": (
                    str(len(composed_cases))
                    + "-"
                    + case["nom"]
                ),
                "expression": ast.unparse(
                    expression
                )
            })

    composed = (
        execute_cases(
            comp["source"],
            composed_cases
        )
        if composed_cases
        else None
    )

    protected_missing = sorted(
        set(c.get("proteger", []))
        - {
            units[uid]["nom"]
            for uid in represented
        }
    )

    qualified = (
        bool(observations)
        and all(
            row["observation"]["qualified"]
            for row in observations
        )
        and composed is not None
        and composed["qualified"]
        and not missing
        and not uncovered
        and not missing_dependencies
        and not protected_missing
    )

    result = {
        "status": (
            "QUALIFIED_ON_OBSERVED_CASES"
            if qualified
            else "HOLD_BEHAVIORAL_QUALIFICATION"
        ),
        "contract_sha256": BC.digest(c),
        "inventory_count": len(units),
        "represented_count": len(represented),
        "unrepresented_units": missing,
        "uncovered_functions": uncovered,
        "missing_dependencies": missing_dependencies,
        "protected_missing": protected_missing,
        "open_divergences": prop[
            "decisions_humaines"
        ],
        "composition": comp,
        "original_observations": observations,
        "composed_observation": composed,
        "case_count": len(composed_cases),
        "candidate_applied": False,
        "general_equivalence_proven": False,
        "independent_security_qualification": False,
        "authority": "NONE",
        "execution_authorized": False,
        "release": "HOLD"
    }

    BC.bounded(result)

    return result


def qualify_lab(s, q, e, ref):
    BP.identity(ref)

    existing = e.trouver(GENRE, ref)

    if existing:
        return {
            "ref": ref,
            "version": existing["version"],
            "qualification": existing["corps"]
        }

    # Fixed trusted laboratory corpus only.
    # No arbitrary caller-controlled source.
    result = qualify_contract(lab_contract())

    result["scope"] = "FIXED_LAB_CORPUS"

    saved = e.ecrire(
        GENRE,
        ref,
        result,
        attendu=0
    )

    return {
        "ref": ref,
        "version": saved["version"],
        "qualification": result
    }


def read_qualification(s, q, e, ref):
    BP.identity(ref)

    saved = e.lire(GENRE, ref)

    return {
        "ref": ref,
        "version": saved["version"],
        "qualification": saved["corps"]
    }


def correlate(s, q, e, binding_ref, receipt_ref):

    binding = BU.binding_state(
        s, q, e, binding_ref
    )

    receipt = BQ.read_receipt(
        s, q, e, receipt_ref
    )

    b = binding.get("binding", {})

    # Explicit native records only.
    # A missing identity field is never inferred.
    candidates = [
        receipt,
        receipt.get("receipt", {}),
        receipt.get("recu", {}),
        receipt.get("qualification", {})
    ]

    fields = (
        "composition_ref",
        "composition_version",
        "composition_sha256"
    )

    matched = []

    for candidate in candidates:
        if not isinstance(candidate, dict):
            continue

        if all(
            b.get(field) is not None
            and candidate.get(field) == b[field]
            for field in fields
        ):
            matched.append(candidate)

    current = (
        binding.get("status")
        == "BOUND_FOR_ANALYTICAL_REVIEW"
    )

    return {
        "status": (
            "ANALYTICAL_RECORDS_CORRELATED"
            if current and matched
            else "HOLD_RECORD_CORRELATION"
        ),
        "binding_ref": binding_ref,
        "receipt_ref": receipt_ref,
        "binding_current": current,
        "identity_fields": list(fields),
        "matched_records": len(matched),
        "binding": binding,
        "receipt": receipt,
        "binding_sha256": BC.digest(binding),
        "receipt_sha256": BC.digest(receipt),
        "authenticated_execution_proof": False,
        "udip_authority_granted": False,
        "worker_started": False,
        "release": "HOLD"
    }


def frontier(s, q, e):
    result = BD.frontier_state(s, q, e)

    return {
        **result,
        "strict_behavioral_lab": "CONNECTED",
        "persistent_behavioral_receipts": "CONNECTED",
        "receipt_identity_control": "AVAILABLE",
        "scheduler_worker_binding": "OPEN",
        "udip_authentic_proof_resolution": "OPEN",
        "closure_allowed": False,
        "release": "HOLD"
    }


OPS = {
    "patrimoine.reunification.qualifier_laboratoire": (
        qualify_lab,
        "PILOTER",
        ("ref",),
        ()
    ),
    "patrimoine.reunification.qualification.lire": (
        read_qualification,
        "LIRE",
        ("ref",),
        ()
    ),
    "patrimoine.run.preuves.correlier": (
        correlate,
        "LIRE",
        ("binding_ref", "receipt_ref"),
        ()
    ),
    "patrimoine.integration.qualifications.etat": (
        frontier,
        "LIRE",
        (),
        ()
    )
}
'''

TESTS = '''
            from copy import deepcopy

            from p1_heritage_integration import (
                native_business_composition as BC,
                native_business_persistence as BP,
                native_business_unified as BU,
                native_business_dependencies as BD,
                native_business_final_qualification as FQ
            )

            check(
                "native_dependency_policy_preserved",
                BP.fingerprints
                is BD.dependency_fingerprints
            )

            check(
                "native_strict_policy_preserved",
                BC.compose is BU.strict_compose
                and BP.compute is BU.compute
            )

            cases = [{
                "nom": "case1",
                "expression": "f(1)",
                "attendu": 2
            }]

            positive = {
                "status": "ALL_PASS",
                "load_error": None,
                "observation_separee_uniquement": True,
                "results": [{
                    "name": "case1",
                    "status": "PASS",
                    "observation": "SEPAREE"
                }]
            }

            check(
                "complete_observation_accepted",
                FQ.qualified_observations(
                    positive, cases
                )
            )

            empty = deepcopy(positive)
            empty["results"] = []

            check(
                "missing_observation_refused",
                not FQ.qualified_observations(
                    empty, cases
                )
            )

            duplicate = deepcopy(positive)

            duplicate["results"].append(
                deepcopy(duplicate["results"][0])
            )

            check(
                "duplicate_observation_refused",
                not FQ.qualified_observations(
                    duplicate, cases
                )
            )

            nonseparate = deepcopy(positive)

            nonseparate["results"][0][
                "observation"
            ] = "NON_SEPAREE"

            check(
                "nonseparate_observation_refused",
                not FQ.qualified_observations(
                    nonseparate, cases
                )
            )

            failed = deepcopy(positive)

            failed["results"][0][
                "status"
            ] = "FAIL"

            check(
                "failed_observation_refused",
                not FQ.qualified_observations(
                    failed, cases
                )
            )

            check(
                "empty_case_set_not_qualified",
                not FQ.qualified_observations(
                    positive, []
                )
            )

            result = call(
                "reunification.qualifier_laboratoire",
                ref="LAB-NATIVE13-QUALIFICATION"
            )

            qual = result["qualification"]

            report["behavioral_qualification"] = qual

            print(
                "BEHAVIORAL_QUALIFICATION=",
                json.dumps(
                    qual,
                    ensure_ascii=False,
                    default=str
                )
            )

            check(
                "behavioral_receipt_persisted",
                result["version"] == 1
            )

            check(
                "all_original_units_accounted",
                qual["inventory_count"]
                == qual["represented_count"]
                + len(
                    qual["unrepresented_units"]
                )
            )

            check(
                "behavioral_cases_present",
                qual["case_count"] == 4
                and len(
                    qual["original_observations"]
                ) == 2
            )

            check(
                "no_false_behavioral_qualification",
                (
                    qual["status"]
                    == "QUALIFIED_ON_OBSERVED_CASES"
                ) == (
                    all(
                        x["observation"]["qualified"]
                        for x in qual[
                            "original_observations"
                        ]
                    )
                    and qual[
                        "composed_observation"
                    ]["qualified"]
                    and not qual[
                        "unrepresented_units"
                    ]
                    and not qual[
                        "uncovered_functions"
                    ]
                    and not qual[
                        "missing_dependencies"
                    ]
                    and not qual[
                        "protected_missing"
                    ]
                )
            )

            check(
                "candidate_not_applied",
                not qual["candidate_applied"]
                and not qual[
                    "general_equivalence_proven"
                ]
            )

            repeated = call(
                "reunification.qualifier_laboratoire",
                ref="LAB-NATIVE13-QUALIFICATION"
            )

            check(
                "behavioral_receipt_idempotent",
                repeated == result
            )

            good = {
                "A": [{
                    "id": "limit",
                    "value": 10,
                    "satisfied": True
                }]
            }

            nodes = [{
                "id": "U",
                "producer": "UDIP_CONSTRAINTS",
                "args": {"constraints": good}
            }]

            source = call(
                "composition.creer",
                ref="LAB-N13-SOURCE",
                nodes=nodes,
                links=[]
            )

            other = call(
                "composition.creer",
                ref="LAB-N13-OTHER",
                nodes=nodes,
                links=[]
            )

            binding = call(
                "run.composition.lier",
                rid=r,
                ref="LAB-N13-SOURCE",
                expected=v(),
                composition_version=1,
                binding_ref="LAB-N13-BINDING"
            )

            receipt = call(
                "composition.recu_qualification",
                ref="LAB-N13-SOURCE",
                expected=1,
                receipt_ref="LAB-N13-RECEIPT"
            )

            other_receipt = call(
                "composition.recu_qualification",
                ref="LAB-N13-OTHER",
                expected=1,
                receipt_ref="LAB-N13-OTHER-RECEIPT"
            )

            correlated = call(
                "run.preuves.correlier",
                binding_ref="LAB-N13-BINDING",
                receipt_ref="LAB-N13-RECEIPT"
            )

            report["native_record_correlation"] = (
                correlated
            )

            print(
                "NATIVE_RECORD_CORRELATION=",
                json.dumps(
                    correlated,
                    ensure_ascii=False,
                    default=str
                )
            )

            check(
                "native_records_resolved",
                isinstance(
                    correlated["binding"], dict
                )
                and isinstance(
                    correlated["receipt"], dict
                )
            )

            mismatch = call(
                "run.preuves.correlier",
                binding_ref="LAB-N13-BINDING",
                receipt_ref="LAB-N13-OTHER-RECEIPT"
            )

            check(
                "foreign_composition_receipt_not_accepted",
                mismatch["status"]
                == "HOLD_RECORD_CORRELATION"
            )

            check(
                "analytical_receipt_not_execution_authority",
                not correlated[
                    "authenticated_execution_proof"
                ]
                and not correlated[
                    "udip_authority_granted"
                ]
            )

            svc.fermer()
            svc = C.Service(db)
            a = svc.operateur(org, "actor:a")

            restored = call(
                "reunification.qualification.lire",
                ref="LAB-NATIVE13-QUALIFICATION"
            )

            check(
                "behavioral_receipt_survives_restart",
                restored == result
            )

            front = call(
                "integration.qualifications.etat"
            )

            check(
                "no_premature_closure",
                not front["closure_allowed"]
                and front[
                    "scheduler_worker_binding"
                ] == "OPEN"
                and front[
                    "udip_authentic_proof_resolution"
                ] == "OPEN"
                and front["release"] == "HOLD"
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
            "native_business_final_qualification.py",
        "native_lot06 import OPS":
            "native_business_final_qualification import OPS",
        "NATIVE09E": "NATIVE13",
        "native09e": "native13",
        "_NATIVE09D_OPS": "_NATIVE11D_OPS",
        "native09d_present": "native11d_present"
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
