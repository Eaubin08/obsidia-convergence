import ast
import sys
import os
import json
import hashlib
import shutil
import subprocess
from pathlib import Path

R = Path(sys.argv[1]).resolve()
S = Path(sys.argv[2]).resolve()
OUT = S / "P1_SYNC" / "CONVERGENCE_02"

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def load(name):
    return json.loads(
        (OUT / name).read_text(encoding="utf-8-sig")
    )

def git(repo, *args):
    result = subprocess.run(
        [
            "git", "-c", "core.fsmonitor=false",
            "-C", str(repo), *args
        ],
        capture_output=True,
        timeout=180,
        env={
            **os.environ,
            "GIT_OPTIONAL_LOCKS": "0",
            "GIT_TERMINAL_PROMPT": "0"
        }
    )

    if result.returncode:
        raise RuntimeError(
            result.stderr.decode("utf-8", "replace")
        )

    return result.stdout

def decode(raw):
    return raw.decode("utf-8-sig", "replace")

def require(ok, name):
    if not ok:
        raise RuntimeError(name)
    print("PASS", name)

report = load("00_CONVERGENCE_REPORT.json")

require(
    report["status"] == "STRUCTURAL_DOSSIERS_PARTIAL",
    "EXPECTED_PARTIAL_BASELINE"
)

require(
    shutil.disk_usage(S).free > 3 * 1024**3 + 32 * 1024**2,
    "DISK_RESERVE"
)

for row in report["manifest"]:
    require(
        sha((OUT / row["file"]).read_bytes())
        == row["sha256"],
        "PRESERVED_" + row["file"]
    )

data = load("01_STRUCTURAL_ENGINES.json")

require(
    len(data["engines"]) == 6,
    "SIX_EXISTING_ENGINES"
)

repo = Path(
    decode(
        git(R, "rev-parse", "--show-toplevel")
    ).strip()
)

before_head = git(repo, "rev-parse", "HEAD")

before_status = git(
    repo, "status", "--porcelain=v1", "-z"
)

print("\n=== EXISTING STRUCTURAL ENGINES ===")

for engine in data["engines"]:

    raw = (R / engine["path"]).read_bytes()

    require(
        sha(raw) == engine["sha256"],
        "ENGINE_" + engine["role"]
    )

    print("\n" + "=" * 70)
    print(engine["role"])
    print(engine["path"])
    print("=" * 70)
    print(engine["source"])

print("\n=== TARGETED HISTORICAL RECOVERY ===")

target = "obsidia_p1_native_reunification_v1.py"

candidates = []
errors = []
seen = set()

def collect(repository, oid, path, provenance):

    key = (str(repository), oid)

    if key in seen:
        return

    seen.add(key)

    size = int(
        decode(
            git(repository, "cat-file", "-s", oid)
        ).strip()
    )

    if size > 512 * 1024:
        errors.append({
            "path": path,
            "blob": oid,
            "reason": "SOURCE_SIZE_LIMIT"
        })
        return

    raw = git(
        repository, "cat-file", "blob", oid
    )

    source = decode(raw)

    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        errors.append({
            "path": path,
            "blob": oid,
            "reason": str(exc)
        })
        return

    functions = [
        {
            "name": node.name,
            "signature": ast.unparse(node.args),
            "line": node.lineno
        }
        for node in tree.body
        if isinstance(
            node,
            (ast.FunctionDef, ast.AsyncFunctionDef)
        )
    ]

    candidates.append({
        "repository": str(repository),
        "path": path,
        "blob": oid,
        "sha256": sha(raw),
        "provenance": provenance,
        "exact_filename": Path(path).name == target,
        "functions": functions,
        "source": source,
        "semantic_equivalence": "NOT_ESTABLISHED",
        "installed": False
    })

for repository in dict.fromkeys([repo, S]):

    print("SEARCH_REPOSITORY=", repository)

    try:
        objects = decode(
            git(
                repository,
                "rev-list",
                "--objects",
                "--all"
            )
        ).splitlines()

    except Exception as exc:
        errors.append({
            "repository": str(repository),
            "reason": str(exc)
        })
        continue

    for line in objects:

        parts = line.split(" ", 1)

        if len(parts) != 2:
            continue

        oid, path = parts
        name = Path(path).name.casefold()

        if not name.endswith(".py"):
            continue

        if not (
            name == target
            or (
                "reunification" in name
                and (
                    "native" in name
                    or "p1" in name
                )
            )
        ):
            continue

        try:
            collect(
                repository,
                oid,
                path,
                "REACHABLE_GIT_OBJECT"
            )
        except Exception as exc:
            errors.append({
                "path": path,
                "blob": oid,
                "reason": str(exc)
            })

    # Recover exact historical paths even when rev-list
    # associates a blob with another filename.
    try:
        commits = decode(
            git(
                repository,
                "log",
                "--all",
                "--format=%H",
                "--",
                target,
                ":(glob)**/" + target
            )
        ).splitlines()

        for commit in dict.fromkeys(commits):

            tree = git(
                repository,
                "ls-tree", "-r", "-z", commit
            )

            for entry in tree.split(b"\0"):

                if not entry:
                    continue

                meta, path_raw = entry.split(b"\t", 1)
                mode, kind, oid = decode(meta).split()
                path = decode(path_raw)

                if kind != "blob":
                    continue

                if Path(path).name != target:
                    continue

                collect(
                    repository,
                    oid,
                    path,
                    "HISTORICAL_COMMIT:" + commit
                )

    except Exception as exc:
        errors.append({
            "repository": str(repository),
            "reason": str(exc)
        })

print("\n=== RECOVERY CANDIDATES ===")

for row in candidates:
    print(
        row["path"],
        "| BLOB=", row["blob"],
        "| EXACT=", row["exact_filename"],
        "| FUNCTIONS=", len(row["functions"])
    )

    if row["exact_filename"]:
        print(row["source"])

print("\n=== CONSTITUTIONAL DOCUMENT LOCATORS ===")

constitution = load(
    "02_CONSTITUTIONAL_SOURCE_CONTENT.json"
)

for row in constitution["documents"]:
    print(
        row["path"],
        "| BLOB=", row["blob"],
        "| SHA256=", row["sha256"]
    )

print("\n=== PRESERVATION ===")

require(
    git(repo, "rev-parse", "HEAD") == before_head,
    "RUNTIME_HEAD_PRESERVED"
)

require(
    git(
        repo, "status", "--porcelain=v1", "-z"
    ) == before_status,
    "RUNTIME_STATUS_PRESERVED"
)

exact = [
    row for row in candidates
    if row["exact_filename"]
]

recovery = {
    "schema": "p1/convergence02/recovery/1",
    "status": (
        "EXACT_HISTORICAL_SOURCE_FOUND"
        if exact else
        "EXACT_HISTORICAL_SOURCE_NOT_FOUND"
    ),
    "existing_engines": [
        {
            "role": x["role"],
            "path": x["path"],
            "sha256": x["sha256"]
        }
        for x in data["engines"]
    ],
    "candidates": candidates,
    "errors": errors,
    "metrics": {
        "existing_engines": 6,
        "historical_candidates": len(candidates),
        "exact_filename_candidates": len(exact),
        "recovery_errors": len(errors)
    },
    "historical_engine_installed": False,
    "historical_engine_executed": False,
    "runtime_mutation": False,
    "kx108_mutation": False,
    "release": "HOLD"
}

raw = json.dumps(
    recovery,
    ensure_ascii=False,
    indent=2
).encode("utf-8")

require(
    len(raw) <= 16 * 1024**2,
    "RECOVERY_OUTPUT_BUDGET"
)

destination = OUT / "08_TARGETED_ENGINE_RECOVERY.json"

require(
    not destination.exists(),
    "RECOVERY_OUTPUT_ABSENT"
)

tmp = destination.with_suffix(".tmp")
tmp.write_bytes(raw)
tmp.replace(destination)

print("\n=== RECOVERY RESULT ===")
print(json.dumps(recovery["metrics"], indent=2))
print("STATUS=", recovery["status"])
print("REPORT_SHA256=", sha(raw))
print("RUNTIME_MUTATION=FALSE")
print("RELEASE=HOLD")
