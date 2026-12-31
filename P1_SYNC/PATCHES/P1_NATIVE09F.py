import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT / "P1_NATIVE09E.py"

MODULE = '''
from .native_transaction import Continuity, L5, L6
from .native_operations import sid
from .native_checkpoints import require
from .native_lot06 import Adapter as BaseAdapter
from obsidia_p1_client_service_v1 import Refus


class Adapter(BaseAdapter):
    def mutate(self, command, actor, fn):
        require(command in (
            "operation-start",
            "operation-finish",
        ))
        require(actor == self.actor)
        return self.b.mutate(
            self.v, command,
            lambda d: fn(d["lot06"])
        )


def context(q, e, expected, key):
    b = Continuity(e)
    v, d = b.snapshot()
    require(v == expected)

    o = d["lot06"]["operations"][key]
    r = d["lot05"]["runs"][o["run"]]

    require(r["responsible_session"] == sid(q))
    require(
        L5.relation(
            d["lot05"],
            r["chantier_id"],
            sid(q)
        ) == "ACTIVE_HERE"
    )

    return b, v, o, r


def start(s, q, e, expected, key):
    b, v, o, r = context(q, e, expected, key)

    require(o["state"] == "PLANNED")
    require(o["action"] == "P1_PLAN")
    require(o["resources"] == [])
    require(o["expects"] == [])
    require(o["external"] is False)
    require(o["replay"] == "MANUAL")
    require(r["state"] == "RUNNING")

    try:
        return L6.operation_start(
            Adapter(b, v, sid(q)),
            o["run"],
            sid(q),
            o["intention"],
            o["action"],
            [],
            replay="MANUAL",
            external=False,
            planned=False
        )
    except (L5.Refused, L6.Refused) as exc:
        raise Refus("OPERATION_START_REFUSED", 409) from exc


def finish(s, q, e, expected, key, state, result):
    b, v, o, r = context(q, e, expected, key)

    require(o["state"] == "STARTED")
    require(state in (
        "FAILED",
        "INTERRUPTED",
        "UNKNOWN"
    ))
    require(isinstance(result, str))
    require(0 < len(result) <= 2048)

    try:
        return L6.operation_finish(
            Adapter(b, v, sid(q)),
            key,
            sid(q),
            state,
            result
        )
    except (L5.Refused, L6.Refused) as exc:
        raise Refus("OPERATION_FINISH_REFUSED", 409) from exc


def inspect(s, q, e, key):
    v, d = Continuity(e).snapshot()
    o = L6.operation_status(d["lot06"], key)

    return {
        "version": v,
        "operation": o,
        "authority": "NONE",
        "execution": "NOT_GRANTED",
        "automatic_replay": False
    }


OPS = {
    "patrimoine.operation.demarrer": (
        start, "PILOTER",
        ("expected", "key"), ()
    ),
    "patrimoine.operation.interrompre": (
        finish, "PILOTER",
        ("expected", "key", "state", "result"), ()
    ),
    "patrimoine.operation.etat": (
        inspect, "LIRE",
        ("key",), ()
    )
}
'''

TESTS = '''
            o = mut(
                "operation.planifier",
                rid=r,
                intention="native06 interruption lab"
            )
            key = o["id"]

            check("planned", o["state"] == "PLANNED")

            started = mut(
                "operation.demarrer",
                key=key
            )

            check(
                "native_started",
                started["state"] == "STARTED"
            )

            check(
                "duplicate_start_denied",
                denied("operation.demarrer", key=key)
            )

            check(
                "false_completion_denied",
                denied(
                    "operation.interrompre",
                    key=key,
                    state="COMPLETED",
                    result="unverified"
                )
            )

            stopped = mut(
                "operation.interrompre",
                key=key,
                state="INTERRUPTED",
                result="simulated interruption"
            )

            check(
                "native_interrupted",
                stopped["state"] == "INTERRUPTED"
            )

            status = call("operation.etat", key=key)

            check(
                "classification_preserved",
                status["operation"]["classification"]
                == "a_verifier"
            )

            check(
                "no_automatic_replay",
                status["automatic_replay"] is False
            )

            check(
                "uncertain_restart_denied",
                denied("operation.demarrer", key=key)
            )

            svc.fermer()
            svc = C.Service(db)
            a = svc.operateur(org, "actor:a")

            check(
                "persisted_interruption",
                call(
                    "operation.etat", key=key
                )["operation"]["state"] == "INTERRUPTED"
            )
'''

def build():
    if not BASE.is_file():
        raise RuntimeError("NATIVE09E_INSTALLER_MISSING")

    source = BASE.read_text(encoding="utf-8")

    import re

    source, count = re.subn(
        r"(?m)^MODULE=.*$",
        lambda _: "MODULE=" + json.dumps(MODULE),
        source,
        count=1
    )

    if count != 1:
        raise RuntimeError("MODULE_TEMPLATE_MISMATCH")

    replacements = {
        "native_lot06.py": "native_lot06_operations.py",
        "native_lot06 import OPS":
            "native_lot06_operations import OPS",
        "NATIVE09E": "NATIVE09F",
        "native09e": "native09f",
        "_NATIVE09D_OPS": "_NATIVE09E_OPS",
        "native09d_present": "native09e_present"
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
