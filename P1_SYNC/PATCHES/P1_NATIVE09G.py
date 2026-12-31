import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT / "P1_NATIVE09E.py"

MODULE = '''
from pathlib import Path
from .native_transaction import Continuity, L5, L6
from .native_operations import sid
from .native_checkpoints import require
from .native_lot06_operations import context
from .native_lot06 import Adapter as BaseAdapter
from obsidia_p1_client_service_v1 import Refus


class Adapter(BaseAdapter):
    def mutate(self, command, actor, fn):
        require(command == "operation-reconcile")
        require(actor == self.actor)
        return self.b.mutate(
            self.v, command,
            lambda d: fn(d["lot06"])
        )


def reconcile(s, q, e, expected, key, digest):
    b, v, o, r = context(q, e, expected, key)

    require(o["state"] in (
        "STARTED",
        "INTERRUPTED",
        "UNKNOWN"
    ))

    require(o["action"] == "P1_PLAN")
    require(o["resources"] == [])
    require(o["expects"] == [])
    require(o["replay"] == "MANUAL")

    matches = [
        p for p in r["checkpoints"]
        if p["sha256"] == digest
    ]

    require(len(matches) == 1)

    proof = matches[0]
    require(L5.intact(proof))
    require(Path(proof["path"]).is_file())

    try:
        return L6.operation_reconcile(
            Adapter(b, v, sid(q)),
            key,
            sid(q),
            o["run"],
            outcome="UNKNOWN",
            proof=proof["path"]
        )
    except (L5.Refused, L6.Refused) as exc:
        raise Refus(
            "RECONCILIATION_REFUSED", 409
        ) from exc


def readiness(s, q, e, rid):
    v, d = Continuity(e).snapshot()
    r = d["lot05"]["runs"][rid]

    operations = [
        L6.operation_status(d["lot06"], key)
        for key, o in d["lot06"]["operations"].items()
        if o["run"] == rid
    ]

    unresolved = [
        o["id"] for o in operations
        if o["classification"] != "realisee"
    ]

    invalid_proofs = [
        o["id"] for o in operations
        if o["classification"] == "realisee"
        and (
            not o.get("proof")
            or not L5.intact(o["proof"])
        )
    ]

    reasons = []

    if not operations:
        reasons.append("NO_OPERATIONS")

    if unresolved:
        reasons.append("UNRESOLVED_OPERATIONS")

    if invalid_proofs:
        reasons.append("INVALID_PROOFS")

    if not r["checkpoints"]:
        reasons.append("NO_CHECKPOINT")
    elif not L5.intact(r["checkpoints"][-1]):
        reasons.append("INVALID_CHECKPOINT")

    reasons.append(
        "INDEPENDENT_QUALIFICATION_NOT_ATTESTED"
    )

    return {
        "version": v,
        "run": rid,
        "operations": len(operations),
        "unresolved": unresolved,
        "invalid_proofs": invalid_proofs,
        "reasons": reasons,
        "closure": "HOLD",
        "authority": "NONE",
        "execution": "NOT_GRANTED"
    }


OPS = {
    "patrimoine.operation.reconcilier": (
        reconcile,
        "PILOTER",
        ("expected", "key", "digest"),
        ()
    ),
    "patrimoine.run.cloture.etat": (
        readiness,
        "LIRE",
        ("rid",),
        ()
    )
}
'''

TESTS = '''
            import uuid

            o = mut(
                "operation.planifier",
                rid=r,
                intention="native06 reconciliation lab"
            )

            key = o["id"]

            mut("operation.demarrer", key=key)

            mut(
                "operation.interrompre",
                key=key,
                state="INTERRUPTED",
                result="interrupted lab"
            )

            check(
                "missing_proof_denied",
                denied(
                    "operation.reconcilier",
                    key=key,
                    digest="0"*64
                )
            )

            cp = mut(
                "run.checkpoint",
                rid=r,
                token=uuid.uuid4().hex,
                summary="reconciliation evidence",
                next_action="verify"
            )

            check(
                "checkpoint_attached",
                cp["state"] == "ATTACHED_VERIFIED"
            )

            proof = cp["reference"]
            p = Path(proof["path"])
            original = p.read_bytes()

            try:
                p.write_bytes(original + b"tampered")

                check(
                    "tampered_proof_denied",
                    denied(
                        "operation.reconcilier",
                        key=key,
                        digest=proof["sha256"]
                    )
                )
            finally:
                p.write_bytes(original)

            rec = mut(
                "operation.reconcilier",
                key=key,
                digest=proof["sha256"]
            )

            check(
                "native_reconciled",
                rec["state"] == "RECONCILED"
            )

            check(
                "uncertainty_preserved",
                rec["outcome"] == "UNKNOWN"
            )

            check(
                "duplicate_reconciliation_denied",
                denied(
                    "operation.reconcilier",
                    key=key,
                    digest=proof["sha256"]
                )
            )

            check(
                "uncertain_replay_denied",
                denied(
                    "operation.demarrer",
                    key=key
                )
            )

            closure = call(
                "run.cloture.etat",
                rid=r
            )

            check(
                "closure_hold",
                closure["closure"] == "HOLD"
                and key in closure["unresolved"]
            )

            svc.fermer()
            svc = C.Service(db)
            a = svc.operateur(org, "actor:a")

            check(
                "persisted_reconciliation",
                call(
                    "operation.etat",
                    key=key
                )["operation"]["state"]
                == "RECONCILED"
            )

            check(
                "persisted_closure_hold",
                call(
                    "run.cloture.etat",
                    rid=r
                )["closure"] == "HOLD"
            )
'''


def build():
    if not BASE.is_file():
        raise RuntimeError(
            "NATIVE09E_INSTALLER_MISSING"
        )

    source = BASE.read_text(encoding="utf-8-sig")

    source, count = re.subn(
        r"(?m)^MODULE=.*$",
        lambda _: "MODULE=" + json.dumps(MODULE),
        source,
        count=1
    )

    if count != 1:
        raise RuntimeError("MODULE_TEMPLATE_MISMATCH")

    replacements = {
        "native_lot06.py":
            "native_lot06_reconciliation.py",
        "native_lot06 import OPS":
            "native_lot06_reconciliation import OPS",
        "NATIVE09E": "NATIVE09G",
        "native09e": "native09g",
        "_NATIVE09D_OPS": "_NATIVE09F_OPS",
        "native09d_present": "native09f_present"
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

    return compile(
        source,
        str(Path(__file__).resolve()),
        "exec"
    )


if __name__ == "__main__":
    exec(build(), globals())
