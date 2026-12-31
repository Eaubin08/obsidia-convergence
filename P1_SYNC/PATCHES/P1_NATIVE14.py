import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT / "P1_NATIVE09E.py"

MODULE = '''
import obsidia_p1_scheduler_v1 as SCH

from . import native_business_composition as BC
from . import native_business_persistence as BP
from . import native_business_qualification as BQ
from . import native_business_unified as BU
from . import native_business_final_qualification as FQ

from .native_checkpoints import require

GENRE = "patrimoine_scheduler_binding"


def match_records(binding, receipt):
    b = binding.get("binding", {})
    r = receipt.get("review", {})

    identity = {
        "composition": b.get("composition"),
        "version": b.get("composition_version"),
        "sha256": b.get("composition_sha256")
    }

    matches = {
        "composition": (
            isinstance(identity["composition"], str)
            and bool(identity["composition"])
            and identity["composition"] == r.get("ref")
        ),
        "version": (
            type(identity["version"]) is int
            and identity["version"] > 0
            and identity["version"] == r.get("version")
        ),
        "sha256": (
            isinstance(identity["sha256"], str)
            and len(identity["sha256"]) == 64
            and all(
                c in "0123456789abcdef"
                for c in identity["sha256"]
            )
            and identity["sha256"]
            == r.get("state_sha256")
        )
    }

    valid = (
        all(matches.values())
        and binding.get("status")
        == "BOUND_FOR_ANALYTICAL_REVIEW"
        and r.get("status")
        == "ANALYTICAL_REVIEW_AVAILABLE"
        and not binding.get("issues")
        and not r.get("issues")
        and b.get("authority") == "NONE"
        and r.get("authority") == "NONE"
        and b.get("execution_authorized") is False
        and r.get("execution_authorized") is False
    )

    return {
        "status": (
            "ANALYTICAL_RECORDS_CORRELATED"
            if valid
            else "HOLD_RECORD_CORRELATION"
        ),
        "identity": identity,
        "matches": matches,
        "matched_records": int(valid),
        "binding_current": (
            binding.get("status")
            == "BOUND_FOR_ANALYTICAL_REVIEW"
        ),
        "authenticated_execution_proof": False,
        "udip_authority_granted": False,
        "worker_started": False,
        "release": "HOLD"
    }


def correlate(s, q, e, binding_ref, receipt_ref):
    binding = BU.binding_state(
        s, q, e, binding_ref
    )

    receipt = BQ.read_receipt(
        s, q, e, receipt_ref
    )

    return {
        **match_records(binding, receipt),
        "binding_ref": binding_ref,
        "receipt_ref": receipt_ref,
        "binding": binding,
        "receipt": receipt,
        "binding_sha256": BC.digest(binding),
        "receipt_sha256": BC.digest(receipt)
    }


def install_policy():
    # The canonical operation stores the original
    # callable directly. Update both references.
    import obsidia_p1_client_service_v1 as C
    import obsidia_p1_canonical_runtime_v1 as RT

    name = "patrimoine.run.preuves.correlier"

    old = FQ.OPS[name]

    replacement = (
        correlate,
        old[1],
        old[2],
        old[3]
    )

    FQ.correlate = correlate
    FQ.OPS[name] = replacement

    if name in RT.RUNTIME_OPERATIONS:
        RT.RUNTIME_OPERATIONS[name] = replacement

    if name in C.OPERATIONS:
        C.OPERATIONS[name] = replacement


def resolve_analytical_proof(
    s, q, e,
    binding_ref,
    receipt_ref
):
    correlation = correlate(
        s, q, e,
        binding_ref,
        receipt_ref
    )

    if (
        correlation["status"]
        != "ANALYTICAL_RECORDS_CORRELATED"
    ):
        return {
            "status": "HOLD_PROOF_RESOLUTION",
            "resolved_analytical_proofs": {},
            "resolved_udip_execution_proofs": {},
            "correlation": correlation,
            "release": "HOLD"
        }

    identity = correlation["identity"]

    proof = {
        "schema": "p1/native14/analytical-proof/1",
        "organization": q.org,
        "actor": q.acteur,
        "composition": identity["composition"],
        "version": identity["version"],
        "state_sha256": identity["sha256"],
        "binding_ref": binding_ref,
        "receipt_ref": receipt_ref,
        "receipt_sha256":
            correlation["receipt_sha256"],
        "binding_sha256":
            correlation["binding_sha256"],
        "proof_kind": "ANALYTICAL_QUALIFICATION",
        "execution_authorized": False,
        "authority": "NONE"
    }

    proof["proof_sha256"] = BC.digest(proof)

    return {
        "status": "ANALYTICAL_PROOF_RESOLVED",
        "resolved_analytical_proofs": {
            receipt_ref: proof
        },
        "resolved_udip_execution_proofs": {},
        "udip_mandate_verified": False,
        "release": "HOLD"
    }


def scheduler_link(
    s, q, e,
    ref,
    mission_ref,
    binding_ref,
    receipt_ref
):
    BP.identity(ref)

    # Read genuine mission and scheduling mandate.
    # No creation, delegation or execution here.
    mission = e.lire("mission", mission_ref)

    mandate = e.lire(
        "ordonnancement",
        mission_ref
    )

    require(
        mandate["corps"].get("etat") == "ACTIF"
    )

    correlation = correlate(
        s, q, e,
        binding_ref,
        receipt_ref
    )

    require(
        correlation["status"]
        == "ANALYTICAL_RECORDS_CORRELATED"
    )

    org = s._org(e)["corps"]["organisation"]

    # Reuse the native pilot authorization check.
    s._humain(q)
    s._pilote(q, org, mission_ref)

    # Native scheduler mandate validation.
    require(
        not SCH.mandat(
            s, e, mission_ref, mandate
        )
    )

    body = {
        "schema": "p1/native14/scheduler-link/1",
        "mission_ref": mission_ref,
        "mission_version": mission["version"],
        "mission_sha256": mission["sha"],
        "mandate_version": mandate["version"],
        "mandate_sha256": mandate["sha"],
        "binding_ref": binding_ref,
        "receipt_ref": receipt_ref,
        "composition": correlation["identity"],
        "organization": q.org,
        "actor": q.acteur,
        "authority": "NONE",
        "worker_started": False,
        "execution_authorized": False,
        "release": "HOLD"
    }

    previous = e.trouver(GENRE, ref)

    if previous:
        require(previous["corps"] == body)

        return {
            "ref": ref,
            "version": previous["version"],
            "link": previous["corps"]
        }

    saved = e.ecrire(
        GENRE, ref, body, attendu=0
    )

    return {
        "ref": ref,
        "version": saved["version"],
        "link": saved["corps"]
    }


def scheduler_link_state(s, q, e, ref):
    BP.identity(ref)

    saved = e.lire(GENRE, ref)
    body = saved["corps"]

    mission = e.lire(
        "mission", body["mission_ref"]
    )

    mandate = e.lire(
        "ordonnancement", body["mission_ref"]
    )

    correlation = correlate(
        s, q, e,
        body["binding_ref"],
        body["receipt_ref"]
    )

    issues = []

    if (
        mission["version"]
        != body["mission_version"]
        or mission["sha"]
        != body["mission_sha256"]
    ):
        issues.append("MISSION_CHANGED")

    if (
        mandate["version"]
        != body["mandate_version"]
        or mandate["sha"]
        != body["mandate_sha256"]
    ):
        issues.append("MANDATE_CHANGED")

    if SCH.mandat(
        s, e,
        body["mission_ref"],
        mandate
    ):
        issues.append("MANDATE_NOT_CURRENT")

    if (
        correlation["status"]
        != "ANALYTICAL_RECORDS_CORRELATED"
        or correlation["identity"]
        != body["composition"]
    ):
        issues.append("COMPOSITION_NOT_CURRENT")

    return {
        "ref": ref,
        "version": saved["version"],
        "link": body,
        "issues": issues,
        "status": (
            "HOLD_SCHEDULER_LINK"
            if issues
            else "SCHEDULER_ANALYTICAL_LINK_CURRENT"
        ),
        "worker_started": False,
        "execution_authorized": False,
        "release": "HOLD"
    }


def frontier(s, q, e):
    return {
        "receipt_correlation": "CONNECTED",
        "native_analytical_proof_resolution":
            "CONNECTED",
        "udip_execution_proof_resolution":
            "OPEN",
        "scheduler_mission_link":
            "AVAILABLE",
        "scheduler_worker_consumption":
            "OPEN",
        "automatic_execution": False,
        "independent_qualification": False,
        "closure_allowed": False,
        "authority": "NONE",
        "release": "HOLD"
    }


OPS = {
    "patrimoine.preuves.analytiques.resoudre": (
        resolve_analytical_proof,
        "LIRE",
        ("binding_ref", "receipt_ref"),
        ()
    ),
    "patrimoine.scheduler.composition.lier": (
        scheduler_link,
        "PILOTER",
        (
            "ref", "mission_ref",
            "binding_ref", "receipt_ref"
        ),
        ()
    ),
    "patrimoine.scheduler.composition.etat": (
        scheduler_link_state,
        "LIRE",
        ("ref",),
        ()
    ),
    "patrimoine.integration.preuves.etat": (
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
                native_business_final_qualification as FQ,
                native_business_proof_resolution as PR
            )

            PR.install_policy()

            check(
                "canonical_correlation_replaced",
                C.OPERATIONS[
                    "patrimoine.run.preuves.correlier"
                ][0] is PR.correlate
            )

            check(
                "strict_policy_preserved",
                BC.compose is BU.strict_compose
                and BP.compute is BU.compute
                and BP.fingerprints
                is BD.dependency_fingerprints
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

            for ref in (
                "LAB-N14-SOURCE",
                "LAB-N14-OTHER"
            ):
                call(
                    "composition.creer",
                    ref=ref,
                    nodes=nodes,
                    links=[]
                )

            binding = call(
                "run.composition.lier",
                rid=r,
                ref="LAB-N14-SOURCE",
                expected=v(),
                composition_version=1,
                binding_ref="LAB-N14-BINDING"
            )

            for source, receipt in (
                (
                    "LAB-N14-SOURCE",
                    "LAB-N14-RECEIPT"
                ),
                (
                    "LAB-N14-OTHER",
                    "LAB-N14-OTHER-RECEIPT"
                )
            ):
                call(
                    "composition.recu_qualification",
                    ref=source,
                    expected=1,
                    receipt_ref=receipt
                )

            correlated = call(
                "run.preuves.correlier",
                binding_ref="LAB-N14-BINDING",
                receipt_ref="LAB-N14-RECEIPT"
            )

            check(
                "positive_native_correlation_required",
                correlated["status"]
                == "ANALYTICAL_RECORDS_CORRELATED"
                and correlated["matched_records"] == 1
                and all(
                    correlated["matches"].values()
                )
            )

            report["positive_correlation"] = (
                correlated
            )

            print(
                "POSITIVE_CORRELATION=",
                correlated["status"]
            )

            mismatch = call(
                "run.preuves.correlier",
                binding_ref="LAB-N14-BINDING",
                receipt_ref="LAB-N14-OTHER-RECEIPT"
            )

            check(
                "foreign_receipt_refused",
                mismatch["status"]
                == "HOLD_RECORD_CORRELATION"
            )

            b = correlated["binding"]
            receipt = correlated["receipt"]

            for field, value in (
                ("ref", "OTHER"),
                ("version", 999),
                ("state_sha256", "0" * 64),
                ("status", "HOLD"),
                ("execution_authorized", True)
            ):
                altered = deepcopy(receipt)
                altered["review"][field] = value

                check(
                    "altered_receipt_refused_" + field,
                    PR.match_records(
                        b, altered
                    )["status"]
                    == "HOLD_RECORD_CORRELATION"
                )

            incomplete = deepcopy(receipt)
            incomplete["review"].pop(
                "state_sha256"
            )

            check(
                "incomplete_receipt_refused",
                PR.match_records(
                    b, incomplete
                )["status"]
                == "HOLD_RECORD_CORRELATION"
            )

            proof = call(
                "preuves.analytiques.resoudre",
                binding_ref="LAB-N14-BINDING",
                receipt_ref="LAB-N14-RECEIPT"
            )

            check(
                "native_analytical_proof_resolved",
                proof["status"]
                == "ANALYTICAL_PROOF_RESOLVED"
                and "LAB-N14-RECEIPT"
                in proof[
                    "resolved_analytical_proofs"
                ]
            )

            check(
                "proof_not_promoted_to_udip_authority",
                not proof[
                    "resolved_udip_execution_proofs"
                ]
                and not proof[
                    "udip_mandate_verified"
                ]
            )

            p = deepcopy(
                proof["resolved_analytical_proofs"][
                    "LAB-N14-RECEIPT"
                ]
            )

            fingerprint = p.pop("proof_sha256")

            check(
                "analytical_proof_fingerprint_valid",
                BC.digest(p) == fingerprint
            )

            try:
                call(
                    "scheduler.composition.lier",
                    ref="LAB-N14-SCHEDULER",
                    mission_ref="ABSENT-MISSION",
                    binding_ref="LAB-N14-BINDING",
                    receipt_ref="LAB-N14-RECEIPT"
                )
                refused = False
            except C.Refus:
                refused = True

            check(
                "scheduler_missing_mission_refused",
                refused
            )

            svc.fermer()
            svc = C.Service(db)
            a = svc.operateur(org, "actor:a")

            restored = call(
                "run.preuves.correlier",
                binding_ref="LAB-N14-BINDING",
                receipt_ref="LAB-N14-RECEIPT"
            )

            check(
                "positive_correlation_survives_restart",
                restored["status"]
                == "ANALYTICAL_RECORDS_CORRELATED"
                and restored["identity"]
                == correlated["identity"]
            )

            call(
                "composition.reviser",
                ref="LAB-N14-SOURCE",
                expected=1,
                changes={
                    "U": {
                        "constraints": {
                            "A": [{
                                "id": "limit",
                                "value": 15,
                                "satisfied": True
                            }]
                        }
                    }
                }
            )

            stale = call(
                "run.preuves.correlier",
                binding_ref="LAB-N14-BINDING",
                receipt_ref="LAB-N14-RECEIPT"
            )

            check(
                "stale_binding_refused",
                stale["status"]
                == "HOLD_RECORD_CORRELATION"
            )

            stale_proof = call(
                "preuves.analytiques.resoudre",
                binding_ref="LAB-N14-BINDING",
                receipt_ref="LAB-N14-RECEIPT"
            )

            check(
                "stale_proof_not_resolved",
                not stale_proof[
                    "resolved_analytical_proofs"
                ]
                and not stale_proof[
                    "resolved_udip_execution_proofs"
                ]
            )

            front = call(
                "integration.preuves.etat"
            )

            check(
                "no_worker_or_authority_fabricated",
                not front["automatic_execution"]
                and front["authority"] == "NONE"
                and not front["closure_allowed"]
                and front["release"] == "HOLD"
            )

            report["scheduler_positive_qualification"] = (
                "NOT_EXECUTED"
            )

            report["udip_execution_proof_resolution"] = (
                "OPEN"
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
            "native_business_proof_resolution.py",
        "native_lot06 import OPS":
            "native_business_proof_resolution import OPS",
        "NATIVE09E": "NATIVE14",
        "native09e": "native14",
        "_NATIVE09D_OPS": "_NATIVE13_OPS",
        "native09d_present": "native13_present"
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
        + "from p1_heritage_integration.native_business_proof_resolution "
        + "import install_policy as _NATIVE14_POLICY"
        + chr(10)
        + "_NATIVE14_POLICY()"
        + chr(10)
    ).encode("utf-8")

    compile(
        suffix,
        "<native14-policy-suffix>",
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
