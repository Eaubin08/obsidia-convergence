import sys
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT / "P1_NATIVE09E.py"

MODULE = r"""
from copy import deepcopy

import obsidia_p1_client_service_v1 as S
import obsidia_p1_scheduler_v1 as SCH

from . import native_business_composition as BC
from . import native_business_persistence as BP
from . import native_business_udip_bridge as UB
from . import native_lot06_operations as LO

GENRE = "patrimoine_scheduler_continuity"
SCHEMA = "p1/native17c/scheduler-continuity/1"

def require(condition, code):
    if not condition:
        raise S.Refus(code, 409)

def snapshot(s, q, e, expected, key, mission_ref):
    b, version, operation, run = LO.context(
        q, e, expected, key
    )

    mission = e.lire("mission", mission_ref)

    require(
        mission["corps"]["etat"] == "TERMINEE",
        "N17C_MISSION_NOT_COMPLETED"
    )

    org = s._org(e)["corps"]["organisation"]

    s._humain(q)
    s._pilote(q, org, mission_ref)

    receipt = UB.scheduler_receipt(
        s, q, e, mission_ref
    )

    require(
        receipt["status"]
        == "ANALYTICAL_RECEIPT_CURRENT",
        "N17C_RECEIPT_NOT_CURRENT"
    )

    require(
        receipt["execution_authorized"] is False,
        "N17C_AUTHORITY_INVALID"
    )

    require(
        bool(receipt["consumed"]),
        "N17C_NO_ANALYTICAL_CONSUMPTION"
    )

    return {
        "schema": SCHEMA,
        "organization": q.org,
        "actor": q.acteur,
        "operation_key": key,
        "continuity_version": version,
        "operation_sha256": BC.digest(operation),
        "run_sha256": BC.digest(run),
        "mission_ref": mission_ref,
        "mission_version": mission["version"],
        "mission_sha256": BC.digest(mission["corps"]),
        "receipt_sha256": BC.digest(receipt),
        "receipt": deepcopy(receipt),
        "authority": "NONE",
        "execution_authorized": False,
        "automatic_replay": False,
        "cross_registry_atomicity": "NOT_ESTABLISHED",
        "release": "HOLD",
    }

def bind(s, q, e, ref, expected, key, mission_ref):
    BP.identity(ref)

    body = snapshot(
        s, q, e, expected, key, mission_ref
    )

    BC.bounded(body)

    previous = e.trouver(GENRE, ref)

    if previous is not None:
        require(
            previous["corps"] == body,
            "N17C_BINDING_CONFLICT"
        )

        return {
            "ref": ref,
            "version": previous["version"],
            "binding": previous["corps"],
            "status": "EXISTING_IDENTICAL_BINDING",
            "release": "HOLD",
        }

    # Verifier une seconde fois les versions
    # avant le CAS du nouvel objet natif.
    current = snapshot(
        s, q, e, expected, key, mission_ref
    )

    require(
        current == body,
        "N17C_SOURCE_CHANGED"
    )

    saved = e.ecrire(
        GENRE, ref, body, attendu=0
    )

    return {
        "ref": ref,
        "version": saved["version"],
        "binding": saved["corps"],
        "status": "SCHEDULER_CONTINUITY_BOUND",
        "release": "HOLD",
    }

def read(s, q, e, ref):
    BP.identity(ref)

    record = e.lire(GENRE, ref)
    body = record["corps"]

    require(
        body["organization"] == q.org,
        "N17C_ORGANIZATION_MISMATCH"
    )

    require(
        BC.digest(body["receipt"])
        == body["receipt_sha256"],
        "N17C_RECEIPT_HASH_INVALID"
    )

    issues = []

    try:
        current = snapshot(
            s, q, e,
            body["continuity_version"],
            body["operation_key"],
            body["mission_ref"]
        )

        if current != body:
            issues.append("SOURCE_STATE_CHANGED")

    except S.Refus as exc:
        issues.append(exc.code)

    return {
        "ref": ref,
        "version": record["version"],
        "binding": deepcopy(body),
        "status": (
            "HOLD_BINDING_REVIEW"
            if issues else
            "SCHEDULER_CONTINUITY_CURRENT"
        ),
        "issues": issues,
        "operation_completed_by_binding": False,
        "execution_authorized": False,
        "cross_registry_atomicity": "NOT_ESTABLISHED",
        "release": "HOLD",
    }

def frontier(s, q, e):
    return {
        "scheduler_receipt_binding": "AVAILABLE",
        "native_continuity_registry": "PRESERVED",
        "binding_storage": "NATIVE_CAS",
        "automatic_operation_completion": False,
        "automatic_replay": False,
        "cross_registry_atomicity": "NOT_ESTABLISHED",
        "independent_qualification": False,
        "closure_allowed": False,
        "execution_authorized": False,
        "release": "HOLD",
    }

OPS = {
    "patrimoine.scheduler.continuite.lier": (
        bind, "PILOTER",
        {"ref", "expected", "key", "mission_ref"},
        {"ref", "expected", "key", "mission_ref"},
    ),
    "patrimoine.scheduler.continuite.lire": (
        read, "LIRE",
        {"ref"}, {"ref"},
    ),
    "patrimoine.integration.continuite.etat": (
        frontier, "LIRE", set(), set(),
    ),
}
"""

TESTS = r"""
            from p1_heritage_integration import (
                native_scheduler_continuity as N
            )

            check(
                "scheduler_continuity_operations",
                all(k in C.OPERATIONS for k in N.OPS)
            )

            f = call("integration.continuite.etat")

            check(
                "native_cas_binding_available",
                f["binding_storage"] == "NATIVE_CAS"
            )

            check(
                "native_registry_preserved",
                f["native_continuity_registry"]
                == "PRESERVED"
            )

            check(
                "no_automatic_completion",
                f["automatic_operation_completion"]
                is False
            )

            check(
                "no_automatic_replay",
                f["automatic_replay"] is False
            )

            check(
                "no_invented_atomicity",
                f["cross_registry_atomicity"]
                == "NOT_ESTABLISHED"
            )

            check(
                "authority_unchanged",
                f["execution_authorized"] is False
            )

            check(
                "closure_refused",
                f["closure_allowed"] is False
            )

            check(
                "release_hold",
                f["release"] == "HOLD"
            )

            try:
                call(
                    "scheduler.continuite.lire",
                    ref="ABSENT"
                )
            except C.Refus as exc:
                print("NATIVE_REFUS", exc.code)
                check(
                    "missing_binding_refused",
                    exc.code == "OBJET_INCONNU"
                )
            else:
                check("missing_binding_refused", False)

            try:
                call(
                    "scheduler.continuite.lier",
                    ref="N17CABSENT",
                    expected=0,
                    key="ABSENT",
                    mission_ref="mission:absente"
                )
            except C.Refus as exc:
                print("NATIVE_REFUS", exc.code)
                check("unresolved_binding_refused", True)
            else:
                check("unresolved_binding_refused", False)
"""

def build():
    source = BASE.read_text(encoding="utf-8-sig")

    source, count = re.subn(
        r"(?m)^MODULE=.*$",
        lambda _: "MODULE=" + json.dumps(MODULE),
        source,
        count=1
    )

    assert count == 1

    replacements = {
        "native_lot06.py":
            "native_scheduler_continuity.py",
        "native_lot06 import OPS":
            "native_scheduler_continuity import OPS",
        "NATIVE09E": "NATIVE17C",
        "native09e": "native17c",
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
        1
    )

    return compile(
        source,
        str(Path(__file__).resolve()),
        "exec"
    )

if __name__ == "__main__":
    exec(build(), globals())
