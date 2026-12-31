import ast
import json
import sys
import hashlib
import subprocess
from pathlib import Path

T = Path(sys.argv[1]).resolve()
S = Path(sys.argv[2]).resolve()
ROOT = S / "P1_SYNC"

def sha(b):
    return hashlib.sha256(b).hexdigest()

def load(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))

def git(*args):
    return subprocess.check_output(
        ["git", "-C", str(T), *args],
        stderr=subprocess.DEVNULL
    )

reports = [
    load(ROOT / f"REPORTS/NATIVE20{x}.json")
    for x in ("E", "F", "G")
]

fingerprints = {}

for report in reports:
    assert report["status"] == "PASS"
    fingerprints.update(report["installed_files"])

for path, expected in fingerprints.items():
    assert sha(Path(path).read_bytes()) == expected, path

print("PASS NATIVE20EFG_INTEGRITY")

before = git("status", "--porcelain=v1", "-uno")
head = git("rev-parse", "HEAD")

matches = list(
    ROOT.rglob("NATIVE19_HISTORICAL_INVENTORY.json")
)

assert len(matches) == 1, "NATIVE19_INDEX_NOT_UNIQUE"

index = load(matches[0])

blobs = index["python_blobs"]

if isinstance(blobs, dict):
    blobs = list(blobs.values())

targets = {
    "gitinfo.py",
    "convergence_runner_v16.py",
    "worksites_v16.py",
    "pilot_router_v16.py"
}

units = {}
owners = []

for row in blobs:
    paths = row.get("historical_paths", [])

    relevant = any(
        Path(path).name in targets
        or "intent" in Path(path).stem.lower()
        or "orchestr" in Path(path).stem.lower()
        or "capabilit" in Path(path).stem.lower()
        for path in paths
    )

    if not relevant:
        continue

    oid = row["git_blob"]

    if oid in units:
        continue

    raw = git("cat-file", "blob", oid)

    expected = row.get("sha256")

    if expected:
        assert sha(raw) == expected, oid

    source = raw.decode("utf-8-sig")

    tree = ast.parse(source)

    functions = [
        {
            "name": n.name,
            "line": n.lineno,
            "end": n.end_lineno
        }
        for n in ast.walk(tree)
        if isinstance(
            n,
            (ast.FunctionDef, ast.AsyncFunctionDef)
        )
    ]

    unit = {
        "blob": oid,
        "sha256": sha(raw),
        "paths": paths,
        "refs": row.get("historical_refs", []),
        "source": source,
        "functions": functions
    }

    units[oid] = unit

    if "CAP-ORCH-01" in source:
        owners.append({
            "blob": oid,
            "paths": paths,
            "matching_lines": [
                {"line": i, "text": line}
                for i, line in enumerate(
                    source.splitlines(), 1
                )
                if "CAP-ORCH-01" in line
            ]
        })

# Also inspect the existing native registry without
# importing or executing historical capability runners.
native = []

for path in T.glob("obsidia_p1*.py"):
    source = path.read_text(
        encoding="utf-8-sig"
    )

    if not any(
        marker in source
        for marker in (
            "CAP-ORCH-01",
            "intent_category",
            "ACTION_REQUEST",
            "AUTHORIZATION_REQUEST"
        )
    ):
        continue

    native.append({
        "path": str(path.relative_to(T)),
        "sha256": sha(path.read_bytes()),
        "source": source
    })

data = {
    "schema": "p1/native20h/contracts/1",
    "baseline_operations": 146,
    "historical_units": list(units.values()),
    "intent_guard_references": owners,
    "native_candidates": native,
    "runtime_mutation": False,
    "release": "HOLD"
}

dest = ROOT / "CHECKPOINTS/NATIVE20H_CONTRACTS.json"

payload = json.dumps(
    data,
    ensure_ascii=False,
    indent=2
).encode("utf-8")

assert len(payload) <= 64 * 1024**2

assert git("rev-parse", "HEAD") == head

assert git(
    "status", "--porcelain=v1", "-uno"
) == before

for path, expected in fingerprints.items():
    assert sha(Path(path).read_bytes()) == expected

dest.write_bytes(payload)

print("PASS RUNTIME_PRESERVED")

print("HISTORICAL_UNITS=", len(units))
print("INTENT_GUARD_REFERENCES=", len(owners))
print("NATIVE_CANDIDATES=", len(native))

for unit in units.values():
    print(
        "SOURCE=",
        unit["blob"],
        unit["paths"][:2]
    )

print("CONTRACTS_SHA256=", sha(payload))
print("CONTRACTS_BYTES=", len(payload))
print("RUNTIME_MUTATION=FALSE")
print("RELEASE=HOLD")
