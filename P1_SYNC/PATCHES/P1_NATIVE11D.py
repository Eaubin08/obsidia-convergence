import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT / "P1_NATIVE09E.py"

MODULE = '''
from copy import deepcopy
from pathlib import Path
import hashlib

import obsidia_p1_engineering_projects_v1 as EP

from . import native_business_composition as BC
from . import native_business_persistence as BP
from . import native_business_qualification as BQ
from . import native_business_unified as BU
from . import native_business_acquis as BA

from .native_checkpoints import require

POLICY = "P1-NATIVE11D-DEPENDENCIES-1"

ORIGINAL_FINGERPRINTS = BP.fingerprints


def dependency_fingerprints():
    direct = ORIGINAL_FINGERPRINTS()

    inventory = BA.dependency_inventory()

    policy_sha = hashlib.sha256(
        Path(__file__).read_bytes()
        + Path(BA.__file__).read_bytes()
    ).hexdigest()

    return {
        key: BC.digest({
            "direct": value,
            "local_import_manifest": inventory[
                "manifest_sha256"
            ],
            "policy": policy_sha
        })
        for key, value in direct.items()
    }


def install_policy():
    BP.fingerprints = dependency_fingerprints


def dependency_state(s, q, e):
    inventory = BA.dependency_inventory()

    return {
        "policy": POLICY,
        "enforced": (
            BP.fingerprints
            is dependency_fingerprints
        ),
        "producer_count": len(
            BP.fingerprints()
        ),
        "manifest_sha256": inventory[
            "manifest_sha256"
        ],
        "local_file_count": inventory[
            "file_count"
        ],
        "coverage": "STATIC_LOCAL_IMPORTS_ONLY",
        "invalidation": "CONSERVATIVE_ALL_PRODUCERS",
        "dynamic_dependencies_proven": False,
        "external_dependencies_proven": False,
        "release": "HOLD"
    }


def generation_state(s, q, e, ref):
    current = BP.read(s, q, e, ref)

    state = current["state"]

    actual = BP.fingerprints()

    recorded = state.get(
        "producer_fingerprints", {}
    )

    changed = sorted(
        key for key in actual
        if actual[key] != recorded.get(key)
    )

    issues = BQ.validate_state(state)

    return {
        "ref": ref,
        "version": current["version"],
        "changed_producers": changed,
        "issues": issues,
        "status": (
            "HOLD_RECALCULATION_REQUIRED"
            if changed or issues
            else "CURRENT_ANALYTICAL_GENERATION"
        ),
        "authority": "NONE",
        "execution_authorized": False,
        "release": "HOLD"
    }


def reacquire(
    s, q, e, ref,
    expected, acquis_ref
):
    # Explicit migration of the source generation.
    # No historical acquisition is overwritten.
    migration = BU.migrate(
        s, q, e, ref, expected
    )

    state = migration["state"]

    BA.valid_state(state)

    acquired = BA.acquire(
        s, q, e,
        ref,
        migration["version"],
        acquis_ref
    )

    return {
        "migration": migration,
        "acquisition": acquired,
        "release": "HOLD"
    }


def receipt_binding(
    s, q, e,
    binding_ref,
    receipt_ref
):
    binding = BU.binding_state(
        s, q, e, binding_ref
    )

    receipt = BQ.read_receipt(
        s, q, e, receipt_ref
    )

    # Return the two genuine native records.
    # Do not infer identity or authority from
    # caller-provided reference strings.
    return {
        "binding": binding,
        "qualification_receipt": receipt,
        "binding_sha256": BC.digest(
            binding["binding"]
        ),
        "receipt_sha256": BC.digest(receipt),
        "status": "HOLD_RECEIPT_CORRELATION_REVIEW",
        "authenticated_execution_proof": False,
        "udip_authority_granted": False,
        "worker_started": False,
        "release": "HOLD"
    }


def confinement_probe(s, q, e):
    # Fixed trusted laboratory source.
    # No arbitrary caller-controlled execution.
    source = (
        "def increment(x):"
        + chr(10)
        + "    return x + 1"
        + chr(10)
    )

    cases = [
        {
            "nom": "positive",
            "expression": "increment(4)",
            "attendu": 5
        },
        {
            "nom": "zero",
            "expression": "increment(0)",
            "attendu": 1
        },
        {
            "nom": "negative",
            "expression": "increment(-2)",
            "attendu": -1
        }
    ]

    result = EP.run_sandbox_tests(
        source,
        cases,
        limite_s=15,
        confinement="wsl",
        exiger_separee=True
    )

    qualified = (
        result.get("status") == "ALL_PASS"
        and result.get(
            "observation_separee_uniquement"
        ) is True
        and len(result.get("results", []))
        == len(cases)
        and all(
            row.get("status") == "PASS"
            for row in result["results"]
        )
    )

    return {
        "status": (
            "LAB_CONFINEMENT_PROBE_PASS"
            if qualified
            else "HOLD_CONFINEMENT_QUALIFICATION"
        ),
        "native_result": result,
        "fixed_lab_candidate": True,
        "candidate_sha256": hashlib.sha256(
            source.encode("utf-8")
        ).hexdigest(),
        "separate_observation_required": True,
        "unconfined_fallback": False,
        "general_candidate_qualification": False,
        "independent_security_qualification": False,
        "authority": "NONE",
        "release": "HOLD"
    }


def frontier_state(s, q, e):
    return {
        "dependency_invalidation": (
            "STATIC_LOCAL_IMPORTS_ENFORCED"
            if BP.fingerprints
            is dependency_fingerprints
            else "NOT_ENFORCED"
        ),
        "external_dependency_attestation": "OPEN",
        "dynamic_dependency_attestation": "OPEN",
        "scheduler_worker_binding": "OPEN",
        "scheduler_automatic_start": False,
        "udip_receipt_consultation": "AVAILABLE",
        "udip_authentic_proof_resolution": "OPEN",
        "obsidure_confinement_probe": "AVAILABLE",
        "reunification_behavioral_qualification": "OPEN",
        "independent_qualification": False,
        "closure_allowed": False,
        "authority": "NONE",
        "release": "HOLD"
    }


OPS = {
    "patrimoine.dependances.politique.etat": (
        dependency_state,
        "LIRE", (), ()
    ),
    "patrimoine.composition.actualite": (
        generation_state,
        "LIRE", ("ref",), ()
    ),
    "patrimoine.acquis.actualiser": (
        reacquire,
        "PILOTER",
        ("ref", "expected", "acquis_ref"),
        ()
    ),
    "patrimoine.run.preuves.consulter": (
        receipt_binding,
        "LIRE",
        ("binding_ref", "receipt_ref"),
        ()
    ),
    "patrimoine.obsidure.confinement.qualifier": (
        confinement_probe,
        "PILOTER", (), ()
    ),
    "patrimoine.integration.execution.etat": (
        frontier_state,
        "LIRE", (), ()
    )
}
'''

TESTS = '''
            from copy import deepcopy

            from p1_heritage_integration import (
                native_business_composition as BC,
                native_business_persistence as BP,
                native_business_qualification as BQ,
                native_business_unified as BU,
                native_business_acquis as BA,
                native_business_dependencies as BD
            )

            good = {
                "A": [{
                    "id": "limit",
                    "value": 10,
                    "satisfied": True
                }]
            }

            nodes = [
                {
                    "id": "U",
                    "producer": "UDIP_CONSTRAINTS",
                    "args": {"constraints": good}
                },
                {
                    "id": "R",
                    "producer": "RESOURCES_ESTIMATE",
                    "args": {
                        "mesures": [
                            {
                                "duree_h": x,
                                "evidence_ref": "LAB-" + str(x)
                            }
                            for x in (1, 2, 3)
                        ]
                    }
                }
            ]

            links = [{
                "from": "U",
                "to": "R",
                "type": "DEPENDANCE_OBLIGATOIRE"
            }]

            old = call(
                "composition.creer",
                ref="LAB-N11D-SOURCE",
                nodes=nodes,
                links=links
            )

            old_hash = BC.digest(old["state"])

            old_fp = BP.fingerprints()

            acquired = call(
                "acquis.capitaliser",
                ref="LAB-N11D-SOURCE",
                expected=1,
                acquis_ref="LAB-N11D-OLD-ACQUIS"
            )

            check(
                "legacy_acquisition_created",
                acquired["version"] == 1
            )

            BD.install_policy()

            check(
                "dependency_policy_active",
                BP.fingerprints
                is BD.dependency_fingerprints
            )

            current_fp = BP.fingerprints()

            check(
                "all_producers_dependency_bound",
                len(current_fp) == 17
                and set(current_fp) == set(old_fp)
                and all(
                    current_fp[k] != old_fp[k]
                    for k in old_fp
                )
            )

            check(
                "dependency_fingerprints_deterministic",
                current_fp == BP.fingerprints()
            )

            policy = call(
                "dependances.politique.etat"
            )

            check(
                "static_dependency_scope_explicit",
                policy["enforced"]
                and policy["local_file_count"] >= 5
                and not policy[
                    "dynamic_dependencies_proven"
                ]
            )

            stale = call(
                "composition.actualite",
                ref="LAB-N11D-SOURCE"
            )

            check(
                "old_generation_invalidated",
                stale["status"]
                == "HOLD_RECALCULATION_REQUIRED"
                and len(
                    stale["changed_producers"]
                ) == 17
            )

            try:
                call(
                    "acquis.reutiliser",
                    ref="LAB-N11D-OLD-ACQUIS",
                    target_ref="LAB-N11D-STALE-REUSE"
                )
                refused = False
            except C.Refus:
                refused = True

            check(
                "stale_acquisition_refused",
                refused
            )

            migrated = call(
                "acquis.actualiser",
                ref="LAB-N11D-SOURCE",
                expected=1,
                acquis_ref="LAB-N11D-NEW-ACQUIS"
            )

            check(
                "migration_recalculates_all_nodes",
                migrated["migration"]["version"] == 2
                and migrated["migration"]["state"][
                    "recalculated"
                ] == ["R", "U"]
            )

            check(
                "new_acquisition_persisted",
                migrated["acquisition"]["version"] == 1
            )

            check(
                "historical_generation_preserved",
                BC.digest(
                    call(
                        "composition.lire",
                        ref="LAB-N11D-SOURCE",
                        version=1
                    )["state"]
                ) == old_hash
            )

            check(
                "historical_acquisition_preserved",
                call(
                    "acquis.lire",
                    ref="LAB-N11D-OLD-ACQUIS"
                ) == acquired
            )

            fresh = call(
                "composition.actualite",
                ref="LAB-N11D-SOURCE"
            )

            check(
                "migrated_generation_current",
                fresh["status"]
                == "CURRENT_ANALYTICAL_GENERATION"
            )

            measured = call(
                "acquis.ablation",
                ref="LAB-N11D-NEW-ACQUIS"
            )

            check(
                "new_policy_reuse_equivalent",
                measured["equivalent"]
                and measured["cold_calls"] == 2
                and measured["warm_calls"] == 0
            )

            # Simulate a changed manifest in memory.
            # No native source file is modified.
            original_inventory = BA.dependency_inventory

            def changed_inventory():
                result = deepcopy(
                    original_inventory()
                )

                result["manifest_sha256"] = BC.digest({
                    "previous": result[
                        "manifest_sha256"
                    ],
                    "lab_change": True
                })

                return result

            try:
                BA.dependency_inventory = changed_inventory

                check(
                    "manifest_change_invalidates_producers",
                    all(
                        BP.fingerprints()[key]
                        != current_fp[key]
                        for key in current_fp
                    )
                )

                changed = call(
                    "composition.actualite",
                    ref="LAB-N11D-SOURCE"
                )

                check(
                    "manifest_change_invalidates_generation",
                    changed["status"]
                    == "HOLD_RECALCULATION_REQUIRED"
                )

            finally:
                BA.dependency_inventory = original_inventory

            check(
                "original_manifest_restored",
                BP.fingerprints() == current_fp
            )

            binding = call(
                "run.composition.lier",
                rid=r,
                ref="LAB-N11D-SOURCE",
                expected=v(),
                composition_version=2,
                binding_ref="LAB-N11D-BINDING"
            )

            receipt = call(
                "composition.recu_qualification",
                ref="LAB-N11D-SOURCE",
                expected=2,
                receipt_ref="LAB-N11D-RECEIPT"
            )

            proof_view = call(
                "run.preuves.consulter",
                binding_ref="LAB-N11D-BINDING",
                receipt_ref="LAB-N11D-RECEIPT"
            )

            check(
                "native_receipt_and_binding_consulted",
                isinstance(
                    proof_view["qualification_receipt"],
                    dict
                )
                and proof_view["binding"]["binding"]
                == binding["binding"]
            )

            check(
                "receipt_not_promoted_to_authority",
                not proof_view[
                    "authenticated_execution_proof"
                ]
                and not proof_view[
                    "udip_authority_granted"
                ]
            )

            # Execute only the fixed native
            # confinement qualification probe.
            probe = call(
                "obsidure.confinement.qualifier"
            )

            print(
                "NATIVE_CONFINEMENT_PROBE=",
                json.dumps(
                    probe,
                    ensure_ascii=False,
                    default=str
                )
            )

            report["confinement_probe"] = probe

            check(
                "no_unconfined_fallback",
                probe["unconfined_fallback"] is False
            )

            check(
                "confinement_result_honestly_classified",
                probe["status"] in (
                    "LAB_CONFINEMENT_PROBE_PASS",
                    "HOLD_CONFINEMENT_QUALIFICATION"
                )
                and not probe[
                    "independent_security_qualification"
                ]
            )

            front = call(
                "integration.execution.etat"
            )

            check(
                "no_premature_frontier_closure",
                front["scheduler_worker_binding"]
                == "OPEN"
                and front[
                    "udip_authentic_proof_resolution"
                ] == "OPEN"
                and not front["closure_allowed"]
            )

            svc.fermer()
            svc = C.Service(db)
            a = svc.operateur(org, "actor:a")

            restored = call(
                "composition.actualite",
                ref="LAB-N11D-SOURCE"
            )

            check(
                "dependency_generation_survives_restart",
                restored["status"]
                == "CURRENT_ANALYTICAL_GENERATION"
            )

            check(
                "release_hold_preserved",
                front["release"] == "HOLD"
                and front["authority"] == "NONE"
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
            "native_business_dependencies.py",
        "native_lot06 import OPS":
            "native_business_dependencies import OPS",
        "NATIVE09E": "NATIVE11D",
        "native09e": "native11d",
        "_NATIVE09D_OPS": "_NATIVE11C_OPS",
        "native09d_present": "native11c_present"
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

    marker = (
        '    check("runtime_unchanged",'
        'rt.read_bytes()==base)'
    )

    if source.count(marker) != 1:
        raise RuntimeError(
            "INSTALLATION_MARKER_MISMATCH"
        )

    suffix = (
        chr(10)
        + "from p1_heritage_integration.native_business_dependencies "
        + "import install_policy as _NATIVE11D_POLICY"
        + chr(10)
        + "_NATIVE11D_POLICY()"
        + chr(10)
    ).encode("utf-8")

    compile(
        suffix,
        "<native11d-policy-suffix>",
        "exec"
    )

    source = source.replace(
        marker,
        "    suffix += "
        + repr(suffix)
        + chr(10)
        + marker,
        1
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
