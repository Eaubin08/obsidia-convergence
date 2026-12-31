import sys
import ast
import json
import hashlib
import shutil
import subprocess
from pathlib import Path

R = Path(sys.argv[1]).resolve()
S = Path(sys.argv[2]).resolve()
SYNC = S / "P1_SYNC"

sys.path.insert(0, str(R))

import obsidia_p1_canonical_runtime_v1
import obsidia_p1_client_service_v1 as SERVICE

from p1_heritage_integration import (
    native_business_composition as BC,
    native_business_persistence as BP,
    native_product_analytical_bridge as BRIDGE
)

REPORT = SYNC / "REPORTS/CONVERGENCE05C_FINAL.json"

report = {
    "status": "HOLD",
    "checks": [],
    "functional_checks": [],
    "runtime_mutation": False,
    "kx108_mutation": False,
    "release": "HOLD"
}

def ck(name, ok):
    report["checks"].append({
        "name": name,
        "pass": bool(ok)
    })
    print("PASS" if ok else "FAIL", name)
    if not ok:
        raise RuntimeError(name)

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))

def embedded(path, name):
    tree = ast.parse(path.read_text(encoding="utf-8-sig"))
    values = [
        n.value.value
        for n in tree.body
        if isinstance(n, ast.Assign)
        and isinstance(n.value, ast.Constant)
        and isinstance(n.value.value, str)
        and any(
            isinstance(t, ast.Name) and t.id == name
            for t in n.targets
        )
    ]
    ck("embedded_" + name, len(values) == 1)
    return values[0]

try:
    ck("report_absent", not REPORT.exists())

    ck(
        "disk_reserve",
        shutil.disk_usage(R).free >
        3 * 1024**3 + 128 * 1024**2
    )

    head = subprocess.check_output(
        ["git", "-C", str(S), "rev-parse", "HEAD"],
        text=True
    ).strip()

    ck("sync_baseline", head.startswith("fefbe53"))

    ck("canonical_count_169", len(SERVICE.OPERATIONS) == 169)
    ck("native_producers_17", len(BC.PRODUCERS) == 17)

    previous = load(
        SYNC / "REPORTS/CONVERGENCE05C.json"
    )

    ck(
        "previous_partial_pass",
        previous["status"] == "PARTIAL_PASS"
    )

    for path, digest in previous["installed_files"].items():
        ck(
            "preserved_" + Path(path).name,
            sha(Path(path)) == digest
        )

    fingerprints = BP.fingerprints()

    test = embedded(
        SYNC / "PATCHES/P1_CONVERGENCE_05B.py",
        "TEST"
    )

    # Reuse the positive native fixture without replaying
    # historical qualification campaigns.

    tree = ast.parse(test)

    candidates = []

    for node in ast.walk(tree):

        if not isinstance(node, ast.Assign):
            continue

        value = node.value

        if not isinstance(value, ast.Call):
            continue

        if not isinstance(value.func, ast.Name):
            continue

        if value.func.id != "call":
            continue

        if not any(
            isinstance(a, ast.Constant)
            and a.value == "produit.composition.conserver"
            for a in value.args
        ):
            continue

        candidates.append(node)

    ck("positive_fixture_found", bool(candidates))

    node = min(candidates, key=lambda n: n.lineno)

    ck(
        "fixture_arguments_available",
        len(node.value.args) == 3
    )

    actor = ast.unparse(node.value.args[0])
    arguments = ast.unparse(node.value.args[2])

    ck(
        "fixture_result_available",
        len(node.targets) == 1
        and isinstance(node.targets[0], ast.Name)
    )

    result_name = node.targets[0].id

    extension = r'''
from p1_heritage_integration import (
    native_product_analytical_bridge as AB,
    native_business_persistence as AP,
    native_business_scheduler_consumer as AS
)

from copy import deepcopy

product_args = deepcopy(__ARGS__)
product_ref = product_args["ref"]

product_item, product_body = AB.PC.current(
    e, product_ref
)

product_version = product_item["version"]

projection_args = {
    "ref": "P1-FINAL-PROJECTION",
    "product_ref": product_ref,
    "product_version": product_version,
    "analytical_ref": "P1-FINAL-ANALYTICAL"
}

projected = call(
    __ACTOR__,
    "produit.composition.analytique.projeter",
    projection_args
)

ck(
    "positive_projection_created",
    projected["status"] ==
    "PRODUCT_ANALYTICAL_PROJECTION_CURRENT"
)

record = projected["record"]

ck(
    "actual_product_reference_preserved",
    record["projection"]["source_ref"] == product_ref
)

ck(
    "actual_product_version_preserved",
    record["projection"]["source_version"] ==
    product_version
)

ck(
    "actual_product_chain_preserved",
    record["projection"]["chain_sha256"] ==
    product_body["composition"]["chain_sha256"]
)

descriptor = record["descriptor"]

resolved = AS.resolve(
    svc,
    __ACTOR__.org,
    descriptor
)

ck(
    "native_scheduler_resolution_positive",
    resolved == projected["resolved_value"]
)

reloaded = call(
    __ACTOR__,
    "produit.composition.analytique.lire",
    {"ref": projection_args["ref"]}
)

ck(
    "projection_persistence_exact",
    reloaded == projected
)

ck(
    "projection_no_authority",
    record["authority"] == "NONE"
    and record["execution_authorized"] is False
)

ck(
    "no_false_worker_consumption",
    record["scheduler_consumption_proven"] is False
)

refused(
    "duplicate_projection_refused",
    lambda: call(
        __ACTOR__,
        "produit.composition.analytique.projeter",
        projection_args
    )
)

stale_args = deepcopy(projection_args)
stale_args.update(
    ref="P1-FINAL-STALE",
    analytical_ref="P1-FINAL-STALE-ANALYTICAL",
    product_version=product_version + 1
)

refused(
    "stale_product_projection_refused",
    lambda: call(
        __ACTOR__,
        "produit.composition.analytique.projeter",
        stale_args
    )
)

ck(
    "stale_projection_no_analytical_write",
    not e.trouver(
        AP.GENRE,
        stale_args["analytical_ref"]
    )
)

print("POSITIVE_PROJECTION_JSON=" + json.dumps({
    "projection_ref": projection_args["ref"],
    "source_version": product_version,
    "descriptor": descriptor,
    "resolved_value_sha256": AB.BC.digest(resolved),
    "worker_consumption": "NOT_YET_ESTABLISHED"
}, ensure_ascii=False))
'''

    extension = extension.replace(
        "__ARGS__", arguments
    ).replace(
        "__ACTOR__", actor
    )

    lines = test.splitlines(keepends=True)

    indent = " " * node.col_offset

    insertion = "\n" + "\n".join(
        indent + line if line else ""
        for line in extension.splitlines()
    ) + "\n"

    lines.insert(node.end_lineno, insertion)

    test = "".join(lines)

    # Adapt only the expected operation count.
    ck(
        "baseline_test_count_anchor",
        test.count("len(S.OPERATIONS) == 166") == 1
    )

    test = test.replace(
        "len(S.OPERATIONS) == 166",
        "len(S.OPERATIONS) == 169",
        1
    ).replace(
        '"canonical_count_166"',
        '"canonical_count_169"',
        1
    )

    compile(test, "<05C-positive-qualification>", "exec")

    ck("positive_qualification_compilation", True)

    proc = subprocess.run(
        [
            sys.executable,
            "-B", "-X", "utf8",
            "-c", test, str(R)
        ],
        cwd=R,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=180
    )

    print(proc.stdout)
    print(proc.stderr)

    for line in proc.stdout.splitlines():

        if line.startswith("QUALIFICATION_JSON="):
            report["functional_checks"] = json.loads(
                line.split("=", 1)[1]
            )

        if line.startswith("POSITIVE_PROJECTION_JSON="):
            report["positive_projection"] = json.loads(
                line.split("=", 1)[1]
            )

    ck("functional_exit", proc.returncode == 0)

    ck(
        "all_functional_checks",
        bool(report["functional_checks"])
        and all(
            x["pass"]
            for x in report["functional_checks"]
        )
    )

    ck(
        "positive_projection_evidence",
        "positive_projection" in report
    )

    ck(
        "producer_fingerprints_preserved",
        BP.fingerprints() == fingerprints
    )

    for path, digest in previous["installed_files"].items():
        ck(
            "final_preservation_" + Path(path).name,
            sha(Path(path)) == digest
        )

    report["status"] = "PROJECTION_QUALIFIED"
    report["metrics"] = {
        "canonical_operations": 169,
        "native_producers": 17,
        "new_operations": 0,
        "historical_engines_reconstructed": 0
    }

    report["frontiers"] = {
        "positive_projection": "QUALIFIED",
        "native_scheduler_resolution": "QUALIFIED",
        "actual_worker_consumption": "OPEN",
        "positive_mission_binding": "OPEN",
        "cross_registry_atomicity": "OPEN",
        "full_product_composition_consumption": "OPEN"
    }

except Exception as exc:
    report["error"] = repr(exc)
    print("ERROR=", repr(exc))

finally:
    REPORT.write_text(
        json.dumps(
            report,
            indent=2,
            ensure_ascii=False
        ),
        encoding="utf-8"
    )

    print("STATUS=", report["status"])
    print("CHECKS=", len(report["checks"]))
    print("FUNCTIONAL_CHECKS=", len(report["functional_checks"]))
    print("RUNTIME_MUTATION=FALSE")
    print("KX108_MUTATION=FALSE")
    print("RELEASE=HOLD")

sys.exit(
    0 if report["status"] == "PROJECTION_QUALIFIED"
    else 1
)
