import ast
import sys
import os
import json
import hashlib
import subprocess
import traceback
from pathlib import Path

T = Path(sys.argv[1]).resolve()
SYNC = Path(sys.argv[2]).resolve()
PATCH = Path(sys.argv[3]).resolve()
ROOT = SYNC / "P1_SYNC"
CP = ROOT / "CHECKPOINTS"

REPORT = ROOT / "REPORTS" / "NATIVE20E.json"
RECOVERY = ROOT / "REPORTS" / "NATIVE20E_RESUME.json"

RT = T / "obsidia_p1_canonical_runtime_v1.py"
HOLDER = T / "obsidia_p1_resource_holders_v1.py"
PKG = T / "p1_heritage_integration"

ENGINE = PKG / "native20_machine_engine.py"
ROUTER = PKG / "native20_router_engine.py"
BRIDGE = PKG / "native_workstation_resources.py"

report = {
    "schema": "p1/native20e/resume/1",
    "status": "HOLD",
    "checks": [],
    "runtime_mutation": False,
    "execution_authorized": False,
    "release": "HOLD",
}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def load(path):
    return json.loads(
        path.read_text(encoding="utf-8-sig")
    )

def check(name, condition):
    report["checks"].append({
        "name": name,
        "pass": bool(condition),
    })

    print("PASS" if condition else "FAIL", name)

    if not condition:
        raise AssertionError(name)

def save(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(data, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )
    os.replace(tmp, path)

def main():
    tree = ast.parse(
        PATCH.read_text(encoding="utf-8-sig")
    )

    constants = {}

    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    if target.id in (
                        "BRIDGE_SOURCE",
                        "SUFFIX",
                        "TEST",
                    ):
                        constants[target.id] = (
                            ast.literal_eval(node.value)
                        )

    check(
        "original_patch_constants",
        set(constants) == {
            "BRIDGE_SOURCE",
            "SUFFIX",
            "TEST",
        }
    )

    contracts = load(
        CP / "NATIVE20_INTEGRATION_CONTRACTS.json"
    )

    native = {
        Path(row["path"]).name: row
        for row in contracts["native_contracts"]
    }

    before = RT.read_bytes()
    suffix = constants["SUFFIX"]

    check(
        "native20e_registration_present_once",
        before.count(suffix) == 1
        and before.endswith(suffix)
    )

    baseline = before[:-len(suffix)]

    check(
        "canonical_baseline_exact",
        sha(baseline) == native[RT.name]["sha256"]
    )

    check(
        "resource_owner_exact",
        sha(HOLDER.read_bytes())
        == native[HOLDER.name]["sha256"]
    )

    check(
        "all_installed_modules_present",
        all(
            p.is_file()
            for p in (ENGINE, ROUTER, BRIDGE)
        )
    )

    manifest = load(
        ROOT / "RESTORATION" /
        "NATIVE20CD" / "MANIFEST.json"
    )

    restored = {}

    for row in manifest:
        path = SYNC / row["restored_path"]
        data = path.read_bytes()

        check(
            "historical_integrity_" + path.name,
            sha(data) == row["source_sha256"]
        )

        restored[path.name] = data

    check(
        "machine_engine_exact",
        ENGINE.read_bytes() == restored["machine.py"]
    )

    check(
        "bridge_exact",
        BRIDGE.read_bytes()
        == constants["BRIDGE_SOURCE"].encode("utf-8")
    )

    source = restored["pilot_router_v16.py"].decode(
        "utf-8-sig"
    )

    names = {
        "_plain", "pick_tool",
        "_domain", "_amount", "_items"
    }

    nodes = [
        n for n in ast.parse(source).body
        if isinstance(n, ast.FunctionDef)
        and n.name in names
    ]

    check(
        "historical_router_functions_complete",
        {n.name for n in nodes} == names
    )

    expected_router = (
        "import re\nimport unicodedata\n\n"
        + "\n\n".join(
            ast.get_source_segment(source, n)
            for n in nodes
        )
        + "\n"
    ).encode("utf-8")

    check(
        "router_engine_exact",
        ROUTER.read_bytes() == expected_router
    )

    paths = [RT, HOLDER, ENGINE, ROUTER, BRIDGE]

    snapshot = {
        str(p): sha(p.read_bytes())
        for p in paths
    }

    for p in paths:
        compile(
            p.read_bytes(),
            str(p),
            "exec",
            dont_inherit=True
        )

    check("installed_sources_compile", True)

    test = subprocess.run(
        [
            sys.executable,
            "-B",
            "-c",
            constants["TEST"],
        ],
        cwd=T,
        env={
            **os.environ,
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONIOENCODING": "utf-8",
        },
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=180
    )

    print(test.stdout)

    if test.stderr:
        print(test.stderr)

    check(
        "functional_qualification_exit",
        test.returncode == 0
    )

    line = next(
        x for x in test.stdout.splitlines()
        if x.startswith("QUALIFICATION_JSON=")
    )

    functional = json.loads(
        line.split("=", 1)[1]
    )

    report["functional_checks"] = functional

    check(
        "all_functional_checks_pass",
        bool(functional)
        and all(x["pass"] for x in functional)
    )

    check(
        "installed_sources_unchanged",
        snapshot == {
            str(p): sha(p.read_bytes())
            for p in paths
        }
    )

    report["metrics"] = {
        "canonical_operations": 137,
        "new_registered_operations": 2,
        "historical_machine_modules_installed": 1,
        "historical_router_functions_installed": 5,
        "functional_checks": len(functional),
    }

    report["installed_files"] = snapshot

    report["frontiers"] = {
        "machine_telemetry": "QUALIFIED",
        "native_resource_observer": "CONNECTED",
        "routing_selection": "QUALIFIED",
        "routing_intent_guard": "OPEN",
        "routing_execution": "NOT_ACTIVATED",
        "agent_session_persistence": "OPEN",
        "inventory_integration": "OPEN",
        "independent_qualification": "OPEN",
    }

    report["installation"] = (
        "PREEXISTING_VERIFIED"
    )

    report["status"] = "PASS"

try:
    main()

except Exception as exc:
    report["error"] = str(exc)
    traceback.print_exc()

finally:
    report["passed"] = sum(
        x["pass"] for x in report["checks"]
    )

    report["total"] = len(report["checks"])

    save(RECOVERY, report)

    if report["status"] == "PASS":
        previous = REPORT.with_name(
            "NATIVE20E_PREVIOUS_ATTEMPT.json"
        )

        if REPORT.exists() and not previous.exists():
            previous.write_bytes(
                REPORT.read_bytes()
            )

        save(REPORT, report)

    print("STATUS=", report["status"])

    print(
        "RECOVERY_CHECKS=",
        report["passed"], "/", report["total"]
    )

    print(
        "FUNCTIONAL_CHECKS=",
        len(report.get("functional_checks", []))
    )

    print(
        "METRICS=",
        json.dumps(report.get("metrics", {}))
    )

    print("RUNTIME_MUTATION=FALSE")
    print("RELEASE=HOLD")

sys.exit(
    0 if report["status"] == "PASS" else 1
)
