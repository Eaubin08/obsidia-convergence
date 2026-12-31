import sys
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT / "P1_NATIVE09E.py"

MODULE = '''
from copy import deepcopy
import obsidia_p1_client_service_v1 as S
import obsidia_p1_business_domains_v1 as DOM

from p1_heritage_integration import (
    native_business_proof_resolution as PR,
    native_business_composition as BC,
    native_business_scheduler_consumer as SC,
    native_business_persistence as BP,
)

def require(condition, code):
    if not condition:
        raise S.Refus(code, 409)

def resolve(s, q, e, binding_ref, receipt_ref):
    result = PR.resolve_analytical_proof(
        s, q, e, binding_ref, receipt_ref
    )

    proofs = result.get(
        "resolved_analytical_proofs", {}
    )

    if result.get("status") != "ANALYTICAL_PROOF_RESOLVED":
        return {
            "status": "HOLD_ANALYTICAL_PROOF",
            "proofs": {},
            "execution_proofs": {},
            "execution_authorized": False,
            "release": "HOLD",
        }

    require(
        receipt_ref in proofs,
        "N15C_PROOF_ABSENT"
    )

    proof = deepcopy(proofs[receipt_ref])
    claimed = proof.pop("proof_sha256", None)

    require(
        claimed == BC.digest(proof),
        "N15C_PROOF_HASH_INVALID"
    )

    require(
        proof.get("organization") == q.org,
        "N15C_FOREIGN_PROOF"
    )

    require(
        proof.get("actor") == q.acteur,
        "N15C_FOREIGN_ACTOR"
    )

    require(
        proof.get("proof_kind")
        == "ANALYTICAL_QUALIFICATION",
        "N15C_PROOF_KIND_INVALID"
    )

    require(
        proof.get("execution_authorized") is False
        and proof.get("authority") == "NONE",
        "N15C_AUTHORITY_INVALID"
    )

    proof["proof_sha256"] = claimed

    return {
        "status": "ANALYTICAL_PROOF_VERIFIED",
        "proofs": {receipt_ref: proof},
        "execution_proofs": {},
        "native_business_consumer":
            DOM.operer.__module__ + ".operer",
        "udip_execution_proof": "NOT_ESTABLISHED",
        "execution_authorized": False,
        "release": "HOLD",
    }

def scheduler_receipt(s, q, e, mission_ref):
    import obsidia_p1_scheduler_v1 as SCH

    receipt = SCH.recu(s, q, e, mission_ref)
    mission = e.lire("mission", mission_ref)

    consumed = []
    issues = []

    for step in mission["corps"]["workflow"]["etapes"]:
        value = step.get("entree", {}).get("valeur")

        if not isinstance(value, str):
            continue

        if not value.startswith(SC.MARKER):
            continue

        desc = SC.decode_descriptor(value)
        result = mission["corps"]["resultats"].get(
            step["id"]
        )

        if not result or result.get("etat") != "FAITE":
            issues.append({
                "step": step["id"],
                "reason": "STEP_NOT_COMPLETED",
            })
            continue

        try:
            SC.resolve(s, q.org, desc)
        except S.Refus as exc:
            issues.append({
                "step": step["id"],
                "reason": exc.code,
            })

        consumed.append({
            "step": step["id"],
            "descriptor": desc,
            "worker": result.get("travailleur"),
            "definition_sha256":
                result.get("definition_sha256"),
            "output_sha256":
                result.get("sortie_sha256"),
        })

    if not consumed:
        issues.append({
            "reason": "NO_ANALYTICAL_CONSUMPTION"
        })

    if receipt["etat"] != "TERMINEE":
        issues.append({
            "reason": "MISSION_NOT_COMPLETED"
        })

    return {
        "status": (
            "HOLD_RECEIPT_REVIEW"
            if issues else
            "ANALYTICAL_RECEIPT_CURRENT"
        ),
        "mission_ref": mission_ref,
        "mission_version": mission["version"],
        "native_receipt": receipt,
        "consumed": consumed,
        "issues": issues,
        "execution_authorized": False,
        "independent_proof": False,
        "lot05_lot06_atomicity": "NOT_ESTABLISHED",
        "release": "HOLD",
    }

def frontier(s, q, e):
    return {
        "scheduler_consumer": "CONNECTED",
        "analytical_proof_resolution": "AVAILABLE",
        "native_udip_business_consumer":
            DOM.operer.__module__ + ".operer",
        "udip_business_proof_consumption": "OPEN",
        "udip_execution_proof": "OPEN",
        "lot05_lot06_atomicity": "OPEN",
        "closure_allowed": False,
        "execution_authorized": False,
        "release": "HOLD",
    }

OPS = {
    "patrimoine.udip.preuves.analytiques.verifier": (
        resolve,
        "LIRE",
        {"binding_ref", "receipt_ref"},
        {"binding_ref", "receipt_ref"},
    ),
    "patrimoine.scheduler.recu.analytique": (
        scheduler_receipt,
        "LIRE",
        {"mission_ref"},
        {"mission_ref"},
    ),
    "patrimoine.integration.udip.etat": (
        frontier,
        "LIRE",
        set(),
        set(),
    ),
}
'''

TESTS = '''
            from p1_heritage_integration import native_business_udip_bridge as N
            from p1_heritage_integration import native_business_scheduler_consumer as SC
            import obsidia_p1_business_domains_v1 as DOM

            check(
                "native_udip_consumer_available",
                callable(DOM.operer)
            )

            check(
                "persistent_scheduler_consumer_available",
                callable(SC.resolve)
            )

            check(
                "bridge_operations_registered",
                all(k in C.OPERATIONS for k in N.OPS)
            )

            f = call("integration.udip.etat")

            check(
                "scheduler_connected",
                f["scheduler_consumer"] == "CONNECTED"
            )

            check(
                "execution_proof_not_invented",
                f["udip_execution_proof"] == "OPEN"
            )

            check(
                "atomicity_not_invented",
                f["lot05_lot06_atomicity"] == "OPEN"
            )

            check(
                "closure_refused",
                f["closure_allowed"] is False
            )

            check(
                "authority_unchanged",
                f["execution_authorized"] is False
            )

            check(
                "release_hold",
                f["release"] == "HOLD"
            )


            def expect_native_refusal(name, operation, **kwargs):
                try:
                    result = call(operation, **kwargs)
                except C.Refus as exc:
                    print("NATIVE_REFUS:", name, exc.code)
                    check(name, True)
                else:
                    print("UNEXPECTED_RESULT:", name, result)
                    check(name, False)

            expect_native_refusal(
                "missing_analytical_records_refused",
                "udip.preuves.analytiques.verifier",
                binding_ref="ABSENT",
                receipt_ref="ABSENT",
            )

            expect_native_refusal(
                "missing_scheduler_mission_refused",
                "scheduler.recu.analytique",
                mission_ref="mission:absente",
            )

'''

def build():
    if not BASE.is_file():
        raise RuntimeError("NATIVE09E_INSTALLER_MISSING")

    source = BASE.read_text(encoding="utf-8-sig")

    source, count = re.subn(
        r"(?m)^MODULE=.*$",
        lambda _: "MODULE=" + json.dumps(MODULE),
        source,
        count=1,
    )

    if count != 1:
        raise RuntimeError("MODULE_TEMPLATE_MISMATCH")

    replacements = {
        "native_lot06.py":
            "native_business_udip_bridge.py",
        "native_lot06 import OPS":
            "native_business_udip_bridge import OPS",
        "NATIVE09E": "NATIVE15C",
        "native09e": "native15c",
        "_NATIVE09D_OPS": "_NATIVE14_OPS",
        "native09d_present": "native14_present",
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

    source = source[:start] + TESTS + source[end:]

    source = source.replace(
        "except Exception as exc:\n    report[",
        "except Exception as exc:\n"
        "    import traceback\n"
        "    traceback.print_exc()\n"
        "    report[",
        1,
    )

    return compile(source, str(Path(__file__)), "exec")

if __name__ == "__main__":
    exec(build(), globals())
