import sys
import os
import ast
import json
import shutil
import hashlib
import tempfile
import traceback
import subprocess
from pathlib import Path

T = Path(sys.argv[1]).resolve()
SYNC = Path(sys.argv[2]).resolve()
ROOT = SYNC / "P1_SYNC"

target = (
    T / "p1_heritage_integration" /
    "native_business_scheduler_consumer.py"
)

runtime = T / "obsidia_p1_canonical_runtime_v1.py"

report = {
    "status": "HOLD",
    "checks": [],
    "release": "HOLD",
    "execution_authorized": False,
    "kx108_mutation": False,
}

base = None
candidate = None
installed = False

def check(name, condition):
    report["checks"].append({
        "name": name,
        "pass": bool(condition),
    })
    print("PASS" if condition else "FAIL", name)
    if not condition:
        raise AssertionError(name)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def atomic_write(path, data):
    fd, tmp = tempfile.mkstemp(
        prefix=".n17-",
        dir=path.parent
    )
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

def main():
    global base, candidate, installed

    check(
        "disk_reserve",
        shutil.disk_usage(T).free > 4 * 1024**3
    )

    previous = json.loads(
        (ROOT / "REPORTS" / "NATIVE16.json")
        .read_text(encoding="utf-8-sig")
    )

    check(
        "native16_acquired",
        previous["status"] == "PASS"
        and previous["passed"] == 43
    )

    check("consumer_exists", target.is_file())

    base = target.read_bytes()
    rt_sha = digest(runtime.read_bytes())
    source = base.decode("utf-8-sig")

    check(
        "native17_not_already_installed",
        "NATIVE17_CONSUMED_INPUT" not in source
    )

    tree = ast.parse(source)

    functions = {
        node.name: node
        for node in tree.body
        if isinstance(node, ast.FunctionDef)
    }

    check(
        "native_consumer_contract_present",
        {
            "guarded_execute",
            "guarded_translator",
            "resolve",
            "resolve_organization",
            "install_policy",
        } <= set(functions)
    )

    # Ajouter une observation locale de l'entree
    # exactement au point de consommation.
    #
    # La valeur est obtenue du resolveur existant,
    # jamais fournie par l'appelant comme preuve.

    translator = functions["guarded_translator"]
    lines = source.splitlines(keepends=True)

    body = "".join(
        lines[translator.lineno - 1:
              translator.end_lineno]
    )

    calls = [
        node
        for node in ast.walk(translator)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "ORIGINAL_TRANSLATOR"
    ]

    analytical_calls = [
        node for node in calls
        if node.args
        and not (
            isinstance(node.args[0], ast.Name)
            and node.args[0].id == "entree"
        )
    ]

    check(
        "unique_analytical_translation_call",
        len(analytical_calls) == 1
    )

    call = analytical_calls[0]

    # Encapsuler le premier argument du Translator
    # sans modifier sa valeur ni son type.
    start_line = call.args[0].lineno - 1
    end_line = call.args[0].end_lineno - 1

    check(
        "translator_argument_single_line",
        start_line == end_line
    )

    line = lines[start_line]

    raw = line.encode("utf-8")
    a = call.args[0].col_offset
    z = call.args[0].end_col_offset

    raw = (
        raw[:a]
        + b"_n17_observe_input("
        + raw[a:z]
        + b")"
        + raw[z:]
    )

    lines[start_line] = raw.decode("utf-8")

    source = "".join(lines)

    # Encapsuler l'execution gardee existante.
    # Les refus et controles NATIVE15B restent actifs.

    extension = '''

# NATIVE17_CONSUMED_INPUT
from contextvars import ContextVar as _N17ContextVar
from copy import deepcopy as _n17_copy

_N17_INPUT = _N17ContextVar(
    "native17_consumed_input",
    default=None
)

_N17_PREVIOUS_EXECUTE = guarded_execute

def _n17_observe_input(value):
    observation = _N17_INPUT.get()

    if observation is not None:
        require(
            observation["count"] == 0,
            "N17_MULTIPLE_CONSUMPTIONS"
        )

        observation["count"] += 1
        observation["input"] = _n17_copy(value)

    return value

def guarded_execute(self, mission, step, org):
    value = step.get("entree", {}).get("valeur")

    if not (
        isinstance(value, str)
        and value.startswith(MARKER)
    ):
        return _N17_PREVIOUS_EXECUTE(
            self, mission, step, org
        )

    observation = {"count": 0, "input": None}
    token = _N17_INPUT.set(observation)

    try:
        result = _N17_PREVIOUS_EXECUTE(
            self, mission, step, org
        )

        if not result.get("conforme"):
            return result

        require(
            observation["count"] == 1,
            "N17_CONSUMPTION_NOT_OBSERVED"
        )

        actual = observation["input"]

        require(
            isinstance(actual, dict)
            and "valeur" in actual,
            "N17_CONSUMED_INPUT_INVALID"
        )

        desc = decode_descriptor(value)

        require(
            BC.digest(actual["valeur"])
            == desc["output_sha256"],
            "N17_CONSUMED_VALUE_HASH_MISMATCH"
        )

        # Employer la fonction d'empreinte du
        # service natif pour son propre recu.
        result = dict(result)
        result["entree_sha256"] = S.sha(actual)

        return result

    except S.Refus as exc:
        return {
            "conforme": False,
            "raisons": [exc.code]
        }

    finally:
        _N17_INPUT.reset(token)
'''

    source += extension

    compile(source, str(target), "exec")

    candidate = source.encode("utf-8")

    check(
        "consumer_unchanged_before_install",
        target.read_bytes() == base
    )

    # Sauvegarde exacte du module precedent.
    backup = (
        ROOT / "CHECKPOINTS" /
        "NATIVE17A_CONSUMER_BEFORE.json"
    )

    backup.write_text(
        json.dumps({
            "path": str(target.relative_to(T)),
            "sha256": digest(base),
            "source": base.decode("utf-8-sig"),
        }, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    atomic_write(target, candidate)
    installed = True

    check(
        "candidate_installed",
        target.read_bytes() == candidate
    )

    # Reprendre NATIVE16 sans ecraser son rapport.
    qualification = (
        ROOT / "PATCHES" / "P1_NATIVE16.py"
    ).read_text(encoding="utf-8-sig")

    marker = '''            first = deepcopy(
                partial["resultats"]["e0"]
            )'''

    check(
        "native16_first_step_anchor",
        qualification.count(marker) == 1
    )

    addition = '''

            check(
                "actual_consumed_input_native_hash",
                first["entree_sha256"]
                == S.sha({"valeur": actual})
            )

            check(
                "transport_and_consumed_hash_distinct",
                first["entree_sha256"]
                != S.sha({"valeur": encoded})
            )

            check(
                "workflow_definition_hash_preserved",
                first["definition_sha256"]
                == S.sha(
                    partial["workflow"]["etapes"][0]
                )
            )
'''

    qualification = qualification.replace(
        marker, marker + addition, 1
    )

    marker = '''            second = final["resultats"]["e1"]'''

    check(
        "native16_second_step_anchor",
        qualification.count(marker) == 1
    )

    qualification = qualification.replace(
        marker,
        marker + '''

            check(
                "resumed_actual_input_hash",
                second["entree_sha256"]
                == S.sha({"valeur": actual})
            )

            check(
                "resumed_definition_hash_preserved",
                second["definition_sha256"]
                == S.sha(
                    final["workflow"]["etapes"][1]
                )
            )
''',
        1
    )

    marker = '''            check(
                "receipt_two_steps",
                len(receipt["etapes"]) == 2
            )'''

    check(
        "native16_receipt_anchor",
        qualification.count(marker) == 1
    )

    qualification = qualification.replace(
        marker,
        marker + '''

            check(
                "receipt_actual_input_hash_e0",
                receipt["etapes"]["e0"]["entree_sha256"]
                == S.sha({"valeur": actual})
            )

            check(
                "receipt_actual_input_hash_e1",
                receipt["etapes"]["e1"]["entree_sha256"]
                == S.sha({"valeur": actual})
            )
''',
        1
    )

    qualification = qualification.replace(
        '"NATIVE16.json"',
        '"NATIVE17A_QUALIFICATION.json"'
    )

    qualification = qualification.replace(
        '"actual_consumed_input_receipt_hash":\n'
        '            "NOT_ESTABLISHED"',
        '"actual_consumed_input_receipt_hash":\n'
        '            "VERIFIED_ON_TESTED_COMPOSITION"'
    )

    compile(
        qualification,
        "<native17a-qualification>",
        "exec"
    )

    proc = subprocess.run(
        [
            sys.executable,
            "-B",
            "-c",
            qualification,
            str(T),
            str(SYNC),
        ],
        cwd=T,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env={
            **os.environ,
            "PYTHONIOENCODING": "utf-8",
        },
        timeout=900
    )

    print(proc.stdout)
    print(proc.stderr)

    check(
        "integrated_qualification",
        proc.returncode == 0
    )

    qreport = json.loads(
        (
            ROOT / "REPORTS" /
            "NATIVE17A_QUALIFICATION.json"
        ).read_text(encoding="utf-8-sig")
    )

    check(
        "all_50_integrated_checks_pass",
        qreport["status"] == "PASS"
        and qreport["passed"] == 50
        and qreport["total"] == 50
    )

    check(
        "canonical_runtime_unchanged",
        digest(runtime.read_bytes()) == rt_sha
    )

    check(
        "candidate_integrity_preserved",
        target.read_bytes() == candidate
    )

    report["consumer_before_sha256"] = digest(base)
    report["consumer_after_sha256"] = digest(candidate)
    report["canonical_runtime_sha256"] = rt_sha
    report["integrated_checks"] = 50
    report["runtime_installed"] = True

    report["frontiers"] = {
        "actual_consumed_input_hash":
            "VERIFIED_ON_TESTED_COMPOSITION",
        "historical_receipts":
            "UNCHANGED_NOT_RETROACTIVELY_QUALIFIED",
        "udip_authentic_business_proof":
            "OPEN",
        "scheduler_lot05_lot06_atomic_binding":
            "OPEN",
        "abrupt_process_death":
            "OPEN",
    }

    report["status"] = "PASS"

try:
    main()

except Exception as exc:
    report["error_type"] = type(exc).__name__
    report["error"] = str(exc)
    traceback.print_exc()

    if installed:
        if target.read_bytes() == candidate:
            atomic_write(target, base)
            report["rollback"] = "EXACT"
            report["runtime_installed"] = False
        else:
            report["rollback"] = (
                "REFUSED_CONCURRENT_MODIFICATION"
            )

finally:
    report["passed"] = sum(
        x["pass"] for x in report["checks"]
    )

    report["total"] = len(report["checks"])

    dest = ROOT / "REPORTS" / "NATIVE17A.json"

    dest.write_text(
        json.dumps(
            report,
            indent=2,
            ensure_ascii=False
        ),
        encoding="utf-8"
    )

    print("REPORT=", dest)
    print("STATUS=", report["status"])
    print("CHECKS=", report["passed"], "/", report["total"])
    print("RELEASE=HOLD")

sys.exit(0 if report["status"] == "PASS" else 1)
