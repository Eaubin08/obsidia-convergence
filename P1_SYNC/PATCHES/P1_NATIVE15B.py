import sys
import json
import hashlib
import tempfile
import subprocess
import shutil
import traceback
import os
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
SYNC = Path(sys.argv[2]).resolve()

sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))

MODULE = r"""
from copy import deepcopy
from p1_heritage_integration import (
    native_business_composition as BC,
    native_business_persistence as BP,
    native_business_qualification as BQ,
)
import obsidia_p1_client_service_v1 as S

SCHEMA = "p1/native15/analytical-consumer/1"
import json

MARKER = "P1_ANALYTICAL_V1:"

def encode_descriptor(request):
    return MARKER + json.dumps(
        request,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
        allow_nan=False,
    )

def decode_descriptor(value):
    require(
        isinstance(value, str)
        and value.startswith(MARKER)
        and len(value) <= 4096,
        "N15_INVALID_TRANSPORT"
    )

    request = json.loads(value[len(MARKER):])

    require(
        isinstance(request, dict),
        "N15_INVALID_DESCRIPTOR"
    )

    require(
        encode_descriptor(request) == value,
        "N15_NONCANONICAL_TRANSPORT"
    )

    return request

ORIGINAL = S.Service._executer

def require(condition, code):
    if not condition:
        raise S.Refus(code, 409)

def descriptor(ref, version, state, node):
    require(
        node in state["results"],
        "N15_NODE_UNKNOWN"
    )
    row = state["results"][node]
    return {
        "schema": SCHEMA,
        "composition_ref": ref,
        "composition_version": version,
        "composition_sha256": BC.digest(state),
        "node": node,
        "output_sha256": BC.digest(row["value"]),
    }

def resolve_organization(service, context):
    if isinstance(context, str):
        require(
            context.startswith("org:"),
            "N15_INVALID_ORGANIZATION_REF"
        )
        return context

    require(
        isinstance(context, dict),
        "N15_INVALID_ORGANIZATION_CONTEXT"
    )

    expected = BC.digest(context)
    matches = []

    for ref in service.magasin.organisations("organisation"):
        e = service.espace(ref, "p1:analytical-consumer")

        native = service._org(e)
        organization = native["corps"]["organisation"]

        if BC.digest(organization) == expected:
            matches.append(ref)

    require(
        len(matches) == 1,
        "N15_ORGANIZATION_CONTEXT_NOT_UNIQUE"
    )

    print("N15_ORGANIZATION_RESOLVED=", matches[0])
    return matches[0]

def resolve(service, org, request):
    require(
        isinstance(request, dict),
        "N15_INVALID_DESCRIPTOR"
    )
    require(
        set(request) == {
            "schema", "composition_ref",
            "composition_version",
            "composition_sha256", "node",
            "output_sha256",
        },
        "N15_INVALID_DESCRIPTOR_FIELDS"
    )
    require(
        request["schema"] == SCHEMA,
        "N15_INVALID_SCHEMA"
    )

    ref = request["composition_ref"]
    BP.identity(ref)

    org = resolve_organization(service, org)

    e = service.espace(org, "p1:analytical-consumer")
    record = e.lire(BP.GENRE, ref)
    state = record["corps"]

    require(
        record["version"] == request["composition_version"],
        "N15_COMPOSITION_VERSION_CHANGED"
    )
    require(
        BC.digest(state) == request["composition_sha256"],
        "N15_COMPOSITION_HASH_CHANGED"
    )
    require(
        not BQ.validate_state(state),
        "N15_INVALID_COMPOSITION"
    )
    require(
        state["producer_fingerprints"] == BP.fingerprints(),
        "N15_PRODUCER_CHANGED"
    )
    require(
        request["node"] in state["results"],
        "N15_NODE_UNKNOWN"
    )

    row = state["results"][request["node"]]

    require(
        row["nature"] == "RESULTAT_EFFECTIVEMENT_PRODUIT",
        "N15_RESULT_UNAVAILABLE"
    )
    require(
        BC.digest(row["value"]) == request["output_sha256"],
        "N15_OUTPUT_HASH_CHANGED"
    )

    return deepcopy(row["value"])

from contextvars import ContextVar
import obsidia_p1_workflow_functions_v1 as WF

CONTEXT = ContextVar("p1_native15_consumer", default=None)
ORIGINAL_TRANSLATOR = WF.FONCTIONS["besoin.traduire"]

def guarded_translator(entree, contexte):
    active = CONTEXT.get()

    if active is None:
        return ORIGINAL_TRANSLATOR(entree, contexte)

    if contexte.get("mission_ref") != active["mission_ref"]:
        raise S.Refus("N15_MISSION_CONTEXT_MISMATCH", 409)

    value = entree.get("valeur")

    if value != active["descriptor"]:
        raise S.Refus("N15_DESCRIPTOR_CONTEXT_MISMATCH", 409)

    actual = resolve(
        active["service"],
        active["organization"],
        decode_descriptor(value),
    )

    result = ORIGINAL_TRANSLATOR(
        {**entree, "valeur": actual},
        contexte,
    )

    active["consumed"] = True
    active["consumed_sha256"] = BC.digest(actual)

    return result

def guarded_execute(self, mission, step, org):
    entree = step.get("entree", {})
    value = entree.get("valeur")

    if not isinstance(value, str) or not value.startswith(MARKER):
        return ORIGINAL(self, mission, step, org)

    token = None

    try:
        request = decode_descriptor(value)

        org_ref = resolve_organization(self, org)

        # Controle avant execution.
        resolve(self, org_ref, request)

        active = {
            "service": self,
            "organization": org_ref,
            "mission_ref": mission["mission_ref"],
            "descriptor": deepcopy(value),
            "consumed": False,
        }

        token = CONTEXT.set(active)

        # Definition native conservee strictement.
        result = ORIGINAL(self, mission, step, org)

        if result.get("conforme") is True:
            require(
                active["consumed"],
                "N15_CONSUMER_NOT_INVOKED"
            )

        return result

    except S.Refus as exc:
        print("N15_NATIVE_REFUS=", exc.code)
        return {
            "conforme": False,
            "raisons": [exc.code],
        }

    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        import traceback
        traceback.print_exc()
        return {
            "conforme": False,
            "raisons": [
                "N15_INVALID_ANALYTICAL_RECORD:"
                + str(exc)[:160]
            ],
        }

    finally:
        if token is not None:
            CONTEXT.reset(token)

def install_policy():
    if (
        S.Service._executer is guarded_execute
        and WF.FONCTIONS["besoin.traduire"]
            is guarded_translator
    ):
        return

    require(
        S.Service._executer is ORIGINAL,
        "N15_EXECUTION_HOOK_CONFLICT"
    )

    require(
        WF.FONCTIONS["besoin.traduire"]
            is ORIGINAL_TRANSLATOR,
        "N15_TRANSLATOR_HOOK_CONFLICT"
    )

    WF.FONCTIONS["besoin.traduire"] = guarded_translator
    S.Service._executer = guarded_execute

"""

report = {
    "jalon": "NATIVE15B",
    "status": "HOLD",
    "checks": [],
    "runtime_installed": False,
    "kx108_mutation": False,
    "execution_authorized": False,
    "release": "HOLD",
    "udip_execution_proof": "OPEN",
    "lot05_lot06_atomicity": "OPEN",
}

def check(name, condition):
    report["checks"].append({
        "name": name,
        "pass": bool(condition),
    })
    print(("PASS " if condition else "FAIL ") + name)
    if not condition:
        raise AssertionError(name)

def atomic_write(path, content):
    fd, name = tempfile.mkstemp(
        prefix=path.name + ".",
        dir=path.parent,
    )
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)

def sha_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    check(
        "disk_reserve",
        shutil.disk_usage(ROOT).free > 4 * 1024**3
    )

    lab = SYNC / "P1_SYNC/PATCHES/P1_NATIVE15_LAB.py"
    previous = SYNC / "P1_SYNC/REPORTS/NATIVE15_LAB.json"

    check("qualified_lab_present", lab.is_file())
    check(
        "qualified_lab_pass",
        json.loads(
            previous.read_text(encoding="utf-8-sig")
        )["status"] == "LAB_PASS"
    )

    runtimes = list(
        ROOT.rglob("obsidia_p1_canonical_runtime_v1.py")
    )
    check("unique_runtime", len(runtimes) == 1)

    rt = runtimes[0]
    sys.path.insert(0, str(rt.parent))

    target = (
        rt.parent / "p1_heritage_integration"
        / "native_business_scheduler_consumer.py"
    )

    check("target_absent", not target.exists())

    base = rt.read_bytes()
    report["runtime_before_sha256"] = sha_file(rt)

    compile(MODULE, str(target), "exec")

    suffix = b"""
# NATIVE15B persistent analytical consumer
from p1_heritage_integration.native_business_scheduler_consumer import install_policy as _NATIVE15B_POLICY
_NATIVE15B_POLICY()
"""

    compile(base + suffix, str(rt), "exec")

    test = r'''
import sys
import json
import tempfile
import runpy
from pathlib import Path
from copy import deepcopy

ROOT = Path(sys.argv[1])
SYNC = Path(sys.argv[2])
sys.path.insert(0, str(ROOT))

import obsidia_p1_canonical_runtime_v1
import obsidia_p1_client_service_v1 as S
import obsidia_p1_scheduler_v1 as SCH

from p1_heritage_integration import (
    native_business_scheduler_consumer as N,
    native_business_persistence as BP,
    native_business_qualification as BQ,
    native_business_composition as BC,
)

checks = []

def check(name, condition):
    checks.append({
        "name": name,
        "pass": bool(condition)
    })
    print(("PASS " if condition else "FAIL ") + name)
    if not condition:
        print("NATIVE15B_CHECKS=" + json.dumps(checks))
    assert condition, name

def refused(name, fn):
    try:
        fn()
    except S.Refus:
        check(name, True)
    else:
        check(name, False)

check(
    "persistent_hook_loaded",
    S.Service._executer is N.guarded_execute
)

contracts = json.loads(
    (SYNC / "P1_SYNC/CHECKPOINTS/NATIVE15_CONTRACTS.json")
    .read_text(encoding="utf-8-sig")
)

fixture = contracts["scheduler_fixtures"][0]["source"]

matches = [
    f for f in (ROOT / "tests").rglob("test_*.py")
    if "scheduler" in f.name
    and f.read_text(encoding="utf-8-sig").strip()
        == fixture.strip()
]

check("native_fixture", len(matches) == 1)

lab = runpy.run_path(str(matches[0]))
A = lab["A"]

with tempfile.TemporaryDirectory(
    prefix="p1-native15b-"
) as td:

    b = lab["Banc"](Path(td))
    svc = b.s
    q = svc.operateur(A, "actor:ada")
    e = svc.espace(A, "actor:ada")

    nodes = [{
        "id": "U",
        "producer": "UDIP_CONSTRAINTS",
        "args": {
            "constraints": {
                "A": [{
                    "id": "limit",
                    "value": 10,
                    "satisfied": True,
                }]
            }
        },
    }]

    BP.create(
        svc, q, e,
        ref="N15B",
        nodes=nodes,
        links=[],
    )

    saved = BP.read(svc, q, e, ref="N15B")
    state = saved["state"]

    d = N.descriptor(
        "N15B", saved["version"], state, "U"
    )

    native_context = svc._org(e)["corps"]["organisation"]

    check(
        "native_organization_context_resolution",
        N.resolve_organization(svc, native_context) == A
    )

    altered_context = deepcopy(native_context)
    altered_context["schema"] = "N15_ALTERED"

    refused(
        "altered_organization_context_refused",
        lambda: N.resolve_organization(svc, altered_context)
    )

    check(
        "native_value_resolution",
        N.resolve(svc, A, d)
        == state["results"]["U"]["value"]
    )

    for field, value in [
        ("schema", "invalid"),
        ("composition_sha256", "0" * 64),
        ("output_sha256", "0" * 64),
        ("composition_version", 999),
        ("node", "ABSENT"),
    ]:
        bad = deepcopy(d)
        bad[field] = value
        refused(
            "refused_" + field,
            lambda: N.resolve(svc, A, bad)
        )

    refused(
        "foreign_organization_refused",
        lambda: N.resolve(svc, "org:foreign", d)
    )

    def workflow(desc):
        return {
            "etapes": [{
                "id": "e0",
                "fonction": "besoin.traduire",
                "entree": {
                    "valeur": N.encode_descriptor(desc)
                },
                "depend_de": [],
            }]
        }

    def finish(mission):
        receipt = None
        for i in range(8):
            action = b.t.tour()
            print("WORKER_TOUR=", i, action)
            print("SCHEDULER_VIEW=", b.vue(mission))
            receipt = b(
                "ada",
                "ordonnanceur.recu",
                mission_ref=mission,
            )
            if receipt["etat"] in (
                "TERMINEE", "BLOQUEE",
                "REFUSEE", "ANNULEE"
            ):
                break
        return receipt

    check(
        "descriptor_transport_roundtrip",
        N.decode_descriptor(N.encode_descriptor(d)) == d
    )

    mission = b.mission(0, workflow(d))

    print(
        "MISSION_INITIAL=",
        json.dumps(
            e.lire("mission", mission)["corps"],
            ensure_ascii=False,
            default=str,
        )
    )

    print("SCHEDULER_INITIAL=", b.vue(mission))

    check(
        "native_mandate_valid",
        not SCH.mandat(svc, e, mission)
    )

    receipt = finish(mission)

    print("MISSION_STATE=", receipt["etat"])
    print("STEP_STATE=", receipt.get("etapes", {}).get("e0"))
    print("WORKER_INCIDENTS=", b.t.incidents)
    print(
        "MISSION_NATIVE=",
        json.dumps(
            e.lire("mission", mission)["corps"],
            ensure_ascii=False,
            default=str,
        )
    )

    check(
        "native_mission_completed",
        receipt["etat"] == "TERMINEE"
    )

    check(
        "native_step_completed",
        receipt["etapes"]["e0"]["etat"] == "FAITE"
    )

    check(
        "native_worker_identity",
        receipt["etapes"]["e0"]["travailleur"]
        == "travailleur:essai"
    )

    check(
        "native_authority_unchanged",
        receipt["execution_authorized"] is False
    )

    actual = e.lire("mission", mission)["corps"]

    check(
        "native_result_persisted",
        actual["resultats"]["e0"]["sortie"]["statut"]
        == "REPRESENTATIONS_CONCORDANTES"
    )

    # Revision native : le descripteur ancien
    # ne doit plus pouvoir alimenter un consommateur.
    BP.revise(
        svc, q, e,
        ref="N15B",
        expected=saved["version"],
        changes={
            "U": {
                "constraints": {
                    "A": [{
                        "id": "limit",
                        "value": 15,
                        "satisfied": True,
                    }]
                }
            }
        },
    )

    refused(
        "stale_generation_refused",
        lambda: N.resolve(svc, A, d)
    )

    bad_mission = b.mission(1, workflow(d))
    bad_receipt = finish(bad_mission)

    bad_native = e.lire("mission", bad_mission)["corps"]

    check(
        "stale_worker_refusal_reason",
        "N15_COMPOSITION_VERSION_CHANGED"
        in json.dumps(bad_native.get("arret"))
    )

    check(
        "stale_worker_step_not_completed",
        bad_receipt.get("etapes", {}).get("e0", {}).get("etat") != "FAITE"
    )

    check(
        "stale_worker_no_output",
        not bad_receipt.get("etapes", {}).get("e0", {}).get(
            "sortie_sha256"
        )
    )

    svc.fermer()

print("NATIVE15B_CHECKS=" + json.dumps(checks))
'''

    installed = False

    try:
        atomic_write(target, MODULE.encode("utf-8"))

        check(
            "runtime_unchanged_before_install",
            rt.read_bytes() == base
        )

        atomic_write(rt, base + suffix)
        installed = True

        proc = subprocess.run(
            [
                sys.executable, "-B", "-c", test,
                str(ROOT), str(SYNC),
            ],
            cwd=rt.parent,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=180,
        )

        print(proc.stdout)
        print(proc.stderr)

        report["qualification_stdout"] = proc.stdout
        report["qualification_stderr"] = proc.stderr

        for line in proc.stdout.splitlines():
            if line.startswith("NATIVE15B_CHECKS="):
                report["checks"].extend(
                    json.loads(line.split("=", 1)[1])
                )

        check(
            "fresh_process_qualification",
            proc.returncode == 0
        )

        report["runtime_after_sha256"] = sha_file(rt)
        report["module_sha256"] = sha_file(target)
        report["runtime_installed"] = True
        report["status"] = "PASS"

    except BaseException:
        if installed:
            if rt.read_bytes() == base + suffix:
                atomic_write(rt, base)
                report["rollback"] = "RESTORED"
            else:
                report["rollback"] = (
                    "CONCURRENT_MUTATION_DETECTED"
                )
                raise

        if (
            target.exists()
            and target.read_bytes()
                == MODULE.encode("utf-8")
        ):
            target.unlink()

        raise

try:
    main()
except Exception as exc:
    report["error"] = repr(exc)
    traceback.print_exc()
finally:
    out = SYNC / "P1_SYNC/REPORTS/NATIVE15B.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(
            report,
            indent=2,
            ensure_ascii=False,
            default=str,
        ),
        encoding="utf-8",
    )
    print("REPORT=", out)
    print("STATUS=", report["status"])
    print("RUNTIME_INSTALLED=", report["runtime_installed"])
    print("RELEASE=HOLD")

sys.exit(0 if report["status"] == "PASS" else 1)
