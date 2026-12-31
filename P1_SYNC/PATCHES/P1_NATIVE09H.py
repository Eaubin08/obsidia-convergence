import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT / "P1_NATIVE09E.py"

MODULE = '''
import hashlib
from pathlib import Path

from .native_transaction import Continuity, L5, L6
from .native_operations import sid
from .native_checkpoints import require, intent_ref
from .native_lot06 import Adapter as BaseAdapter
from .native_lot06_reconciliation import readiness
from obsidia_p1_client_service_v1 import Refus


class Adapter(BaseAdapter):
    def mutate(self, command, actor, fn):
        require(actor == self.actor)
        require(command == "receipt")
        return self.b.mutate(
            self.v, command,
            lambda d: fn(d["lot06"])
        )


def receipt_status(s, q, e, token):
    ref = intent_ref(q, token)
    obj = e.lire(
        "patrimoine_lot06_receipt",
        ref
    )["corps"]

    require(obj["actor"] == sid(q))

    p = Path(obj["path"])
    proof = obj.get("proof")

    if proof:
        state = (
            "VERIFIED"
            if L5.intact(proof)
            else "HOLD_INTEGRITY"
        )
    else:
        state = (
            "HOLD_ORPHAN"
            if p.exists()
            else "HOLD_NO_FILE"
        )

    return {
        "state": state,
        "run": obj["rid"],
        "receipt": obj.get("receipt"),
        "reference": proof,
        "closure": "HOLD",
        "authority": "NONE"
    }


def receipt(s, q, e, expected, rid, token, next_action):
    ref = intent_ref(q, token)
    b = Continuity(e)
    v, d = b.snapshot()

    r = d["lot05"]["runs"][rid]

    require(r["responsible_session"] == sid(q))
    require(
        L5.relation(
            d["lot05"],
            r["chantier_id"],
            sid(q)
        ) == "ACTIVE_HERE"
    )

    require(isinstance(next_action, str))
    require(0 < len(next_action) <= 2048)

    old = e.trouver(
        "patrimoine_lot06_receipt",
        ref
    )

    if old:
        obj = old["corps"]
        require(obj["rid"] == rid)
        require(obj["next_action"] == next_action)
        return receipt_status(s, q, e, token)

    require(v == expected)

    root = (
        Path.home()
        / "P1_NATIVE_EVIDENCE"
        / hashlib.sha256(
            q.org.encode()
        ).hexdigest()
    )

    root.mkdir(parents=True, exist_ok=True)

    out = root / ("lot06-receipt-" + ref + ".json")

    require(not out.exists())

    obj = {
        "actor": sid(q),
        "rid": rid,
        "path": str(out),
        "next_action": next_action,
        "version": v,
        "proof": None,
        "receipt": None
    }

    e.ecrire(
        "patrimoine_lot06_receipt",
        ref,
        obj,
        attendu=0
    )

    try:
        result = L6.receipt(
            Adapter(b, v, sid(q)),
            rid,
            sid(q),
            str(out),
            next_action,
            tests=[]
        )
    except (L5.Refused, L6.Refused) as exc:
        raise Refus(
            "LOT06_RECEIPT_PENDING_REVIEW",
            409
        ) from exc

    proof = L5.reference(out)

    require(L5.intact(proof))

    obj["proof"] = proof
    obj["receipt"] = result

    e.ecrire(
        "patrimoine_lot06_receipt",
        ref,
        obj,
        attendu=1
    )

    return receipt_status(s, q, e, token)


def closure(s, q, e, expected, rid):
    b = Continuity(e)
    v, d = b.snapshot()

    require(v == expected)

    r = d["lot05"]["runs"][rid]

    require(r["responsible_session"] == sid(q))
    require(
        L5.relation(
            d["lot05"],
            r["chantier_id"],
            sid(q)
        ) == "ACTIVE_HERE"
    )

    result = readiness(s, q, e, rid)

    return {
        **result,
        "transition_applied": False,
        "native_state": r["state"],
        "closure": "HOLD"
    }


OPS = {
    "patrimoine.run.recu.lot06": (
        receipt,
        "PILOTER",
        ("expected", "rid", "token", "next_action"),
        ()
    ),
    "patrimoine.run.recu.lot06.etat": (
        receipt_status,
        "LIRE",
        ("token",),
        ()
    ),
    "patrimoine.run.cloture.controler": (
        closure,
        "PILOTER",
        ("expected", "rid"),
        ()
    )
}
'''

TESTS = '''
            import uuid

            o = mut(
                "operation.planifier",
                rid=r,
                intention="lot06 final receipt lab"
            )

            key = o["id"]

            mut("operation.demarrer", key=key)

            mut(
                "operation.interrompre",
                key=key,
                state="UNKNOWN",
                result="effect not established"
            )

            cp = mut(
                "run.checkpoint",
                rid=r,
                token=uuid.uuid4().hex,
                summary="receipt qualification",
                next_action="verify"
            )

            mut(
                "operation.reconcilier",
                key=key,
                digest=cp["reference"]["sha256"]
            )

            token = uuid.uuid4().hex

            rec = mut(
                "run.recu.lot06",
                rid=r,
                token=token,
                next_action="qualification required"
            )

            check(
                "native_receipt_verified",
                rec["state"] == "VERIFIED"
            )

            doc = json.loads(
                Path(
                    rec["reference"]["path"]
                ).read_text(encoding="utf-8")
            )

            check(
                "native_lot06_schema",
                doc["schema"] == "lot06/receipt/1"
            )

            check(
                "receipt_partial",
                doc["receipt"]["etat"] == "PARTIAL"
            )

            check(
                "receipt_replay_idempotent",
                mut(
                    "run.recu.lot06",
                    rid=r,
                    token=token,
                    next_action="qualification required"
                )["reference"] == rec["reference"]
            )

            check(
                "conflicting_replay_denied",
                denied(
                    "run.recu.lot06",
                    rid=r,
                    token=token,
                    next_action="different intention"
                )
            )

            p = Path(rec["reference"]["path"])
            original = p.read_bytes()

            try:
                p.write_bytes(original + b"tampered")

                check(
                    "receipt_integrity_hold",
                    call(
                        "run.recu.lot06.etat",
                        token=token
                    )["state"] == "HOLD_INTEGRITY"
                )
            finally:
                p.write_bytes(original)

            before = v()

            result = mut(
                "run.cloture.controler",
                rid=r
            )

            check(
                "unresolved_closure_denied",
                result["closure"] == "HOLD"
                and key in result["unresolved"]
            )

            check(
                "no_false_transition",
                result["transition_applied"] is False
                and v() == before
            )

            svc.fermer()
            svc = C.Service(db)
            a = svc.operateur(org, "actor:a")

            check(
                "receipt_persisted",
                call(
                    "run.recu.lot06.etat",
                    token=token
                )["state"] == "VERIFIED"
            )

            check(
                "uncertainty_persisted",
                call(
                    "operation.etat",
                    key=key
                )["operation"]["outcome"] == "UNKNOWN"
            )

            check(
                "closure_hold_persisted",
                call(
                    "run.cloture.etat",
                    rid=r
                )["closure"] == "HOLD"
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
        count=1
    )

    if count != 1:
        raise RuntimeError("MODULE_TEMPLATE_MISMATCH")

    replacements = {
        "native_lot06.py":
            "native_lot06_receipts.py",
        "native_lot06 import OPS":
            "native_lot06_receipts import OPS",
        "NATIVE09E": "NATIVE09H",
        "native09e": "native09h",
        "_NATIVE09D_OPS": "_NATIVE09G_OPS",
        "native09d_present": "native09g_present"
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
