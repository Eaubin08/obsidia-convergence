import ast
import os
import re
import sys
import json
import hashlib
import shutil
import subprocess
from pathlib import Path
from collections import Counter
from datetime import datetime, timezone

R = Path(sys.argv[1]).resolve()
S = Path(sys.argv[2]).resolve()
SYNC = S / "P1_SYNC"
OUT = SYNC / "CONVERGENCE_01"

MAX_OUTPUT = 128 * 1024**2
RESERVE = 3 * 1024**3

def require(ok, code):
    if not ok:
        raise RuntimeError(code)
    print("PASS", code)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def load(path):
    return json.loads(
        path.read_text(encoding="utf-8-sig")
    )

def git(repo, *args):
    p = subprocess.run(
        [
            "git", "-c", "core.fsmonitor=false",
            "-C", str(repo), *args
        ],
        capture_output=True,
        env={
            **os.environ,
            "GIT_OPTIONAL_LOCKS": "0",
            "GIT_TERMINAL_PROMPT": "0"
        },
        timeout=120
    )
    if p.returncode:
        raise RuntimeError(
            p.stderr.decode("utf-8", "replace")
        )
    return p.stdout

def decode(raw):
    return raw.decode("utf-8-sig", "replace")

require(R.is_dir(), "RUNTIME_PRESENT")
require(S.is_dir(), "SYNC_PRESENT")
require(
    shutil.disk_usage(S).free > RESERVE + MAX_OUTPUT,
    "DISK_RESERVE"
)

resume_inventory = None
attempts = SYNC / "CONVERGENCE_ATTEMPTS"

if OUT.exists():
    import datetime as datetime_module

    partial = OUT / "01_NATIVE_SOURCES.json"

    require(
        partial.is_file(),
        "PARTIAL_INVENTORY_PRESENT"
    )

    require(
        not (OUT / "00_CONVERGENCE_REPORT.json").exists(),
        "PREVIOUS_ATTEMPT_INCOMPLETE"
    )

    resume_inventory = load(partial)

    require(
        len(resume_inventory["sources"]) == 701,
        "PARTIAL_SOURCE_COUNT"
    )

    require(
        len(resume_inventory["functions"]) == 8860,
        "PARTIAL_FUNCTION_COUNT"
    )

    # Verify all indexed Python files before reuse.
    for row in resume_inventory["sources"]:
        path = R / row["path"]

        require(
            path.is_file()
            and sha(path.read_bytes()) == row["sha256"],
            "RESUME_INTEGRITY_" + row["path"]
        )

    # Refuse reuse if the Python file set changed.
    current_paths = set()

    for folder, dirs, files in os.walk(R):
        dirs[:] = [
            d for d in dirs
            if d not in {
                ".git", "__pycache__", ".venv",
                "venv", "node_modules", ".pytest_cache"
            }
        ]

        for name in files:
            path = Path(folder) / name

            if name.endswith(".py") and not path.is_symlink():
                current_paths.add(
                    path.relative_to(R).as_posix()
                )

    require(
        current_paths == {
            row["path"]
            for row in resume_inventory["sources"]
        },
        "RESUME_SOURCE_SET_PRESERVED"
    )

    attempts.mkdir(exist_ok=True)

    archived = attempts / (
        "CONVERGENCE_01_ATTEMPT_"
        + datetime_module.datetime.now().strftime(
            "%Y%m%d_%H%M%S_%f"
        )
    )

    OUT.rename(archived)
    print("PREVIOUS_ATTEMPT_PRESERVED=", archived)

require(
    not OUT.exists(),
    "CONVERGENCE_OUTPUT_ABSENT"
)

baseline = load(
    SYNC / "REPORTS/NATIVE20N.json"
)

require(
    baseline["status"] == "PASS",
    "NATIVE20N_BASELINE"
)

head = decode(
    git(S, "rev-parse", "HEAD")
).strip()

require(
    head.startswith("e51c0f8"),
    "EXPECTED_SYNC_BASELINE"
)

fingerprints = {}

for phase in "EFGHIJKLMN":
    data = load(
        SYNC / f"REPORTS/NATIVE20{phase}.json"
    )

    require(
        data["status"] == "PASS",
        "BASELINE_NATIVE20" + phase
    )

    fingerprints.update(
        data["installed_files"]
    )

for name, expected in fingerprints.items():
    path = Path(name)

    require(
        path.is_file()
        and sha(path.read_bytes()) == expected,
        "INTEGRITY_" + path.name
    )

runtime_repo = Path(
    decode(
        git(R, "rev-parse", "--show-toplevel")
    ).strip()
)

before_head = decode(
    git(runtime_repo, "rev-parse", "HEAD")
).strip()

before_status = git(
    runtime_repo,
    "status", "--porcelain=v1", "-z"
)

OUT.mkdir()

written = 0

def save(name, data):
    global written

    raw = json.dumps(
        data,
        ensure_ascii=False,
        indent=2
    ).encode("utf-8")

    require(
        written + len(raw) <= MAX_OUTPUT,
        "OUTPUT_BUDGET_" + name
    )

    require(
        shutil.disk_usage(OUT).free
        > RESERVE + len(raw),
        "OUTPUT_RESERVE_" + name
    )

    path = OUT / name
    path.write_bytes(raw)

    written += len(raw)

    return {
        "file": name,
        "bytes": len(raw),
        "sha256": sha(raw)
    }

manifest = []

FAMILIES = {
    "CONSTITUTION": (
        "constitution", "invariant",
        "fondatrice", "constitutional",
        "ratification"
    ),
    "AUTHORITY": (
        "kx108", "authority", "autorite",
        "mandat", "c132", "c655",
        "c675", "c875", "binder"
    ),
    "EXECUTION": (
        "execution", "writer", "rollback",
        "pre_execution", "post_execution"
    ),
    "ORGANIZATION": (
        "organisation", "organization",
        "identite", "identity", "roles",
        "habilitation"
    ),
    "TRANSLATOR_UDIP": (
        "translator", "udip",
        "transformation", "composition"
    ),
    "CONTINUITY": (
        "scheduler", "continuity",
        "continuite", "lot05", "lot06",
        "checkpoint", "reconciliation"
    ),
    "RESOURCES": (
        "resource", "ressource",
        "machine", "quota", "allocation"
    ),
    "AGENTS": (
        "agent", "routing", "routage",
        "workstation", "inventory",
        "session", "intervention"
    ),
    "EVIDENCE": (
        "preuve", "proof", "evidence",
        "oracle", "qualification", "audit"
    ),
    "PRODUCT": (
        "functional", "operational",
        "product", "perimetre", "commercial",
        "pilot", "pilote"
    ),
    "SIGMA": (
        "sigma", "periphery", "peripherie"
    )
}

def classify(value):
    value = value.casefold()

    return [
        family
        for family, tokens in FAMILIES.items()
        if any(token in value for token in tokens)
    ] or ["UNCLASSIFIED"]

print("\n=== 1. INVENTAIRE DES SOURCES NATIVES ===")

if resume_inventory is not None:
    sources = resume_inventory["sources"]
    functions = resume_inventory["functions"]
    parse_errors = resume_inventory["parse_errors"]
    print("PASS NATIVE_INVENTORY_REUSED")
else:
    sources = []
    functions = []
    parse_errors = []

    for folder, dirs, files in os.walk(R):
        dirs[:] = [
            d for d in dirs
            if d not in {
                ".git", "__pycache__", ".venv",
                "venv", "node_modules", ".pytest_cache"
            }
        ]

        for name in sorted(files):
            if not name.endswith(".py"):
                continue

            path = Path(folder) / name

            if path.is_symlink():
                continue

            relative = path.relative_to(R).as_posix()
            raw = path.read_bytes()
            source = decode(raw)

            sources.append({
                "path": relative,
                "sha256": sha(raw),
                "bytes": len(raw),
                "families": classify(relative)
            })

            try:
                tree = ast.parse(source)
            except SyntaxError as exc:
                parse_errors.append({
                    "path": relative,
                    "line": exc.lineno,
                    "error": exc.msg
                })
                continue

            class Visitor(ast.NodeVisitor):
                def __init__(self):
                    self.scope = []

                def visit_ClassDef(self, node):
                    self.scope.append(node.name)
                    self.generic_visit(node)
                    self.scope.pop()

                def visit_FunctionDef(self, node):
                    qualified = ".".join(
                        self.scope + [node.name]
                    )

                    calls = sorted({
                        ast.unparse(x.func)
                        for x in ast.walk(node)
                        if isinstance(x, ast.Call)
                    })

                    functions.append({
                        "path": relative,
                        "name": qualified,
                        "line": node.lineno,
                        "ast_sha256": sha(
                            ast.dump(
                                node,
                                include_attributes=False
                            ).encode("utf-8")
                        ),
                        "signature": ast.unparse(node.args),
                        "families": classify(
                            relative + " " + qualified
                        ),
                        "call_expressions": calls,
                        "qualification": "NOT_INFERRED"
                    })

                    self.scope.append(node.name)
                    self.generic_visit(node)
                    self.scope.pop()

                visit_AsyncFunctionDef = visit_FunctionDef

            Visitor().visit(tree)


manifest.append(save(
    "01_NATIVE_SOURCES.json",
    {
        "sources": sources,
        "functions": functions,
        "parse_errors": parse_errors
    }
))

print("NATIVE_FILES=", len(sources))
print("NATIVE_FUNCTIONS=", len(functions))

print("\n=== 2. OPERATIONS CANONIQUES EFFECTIVES ===")

probe = r"""
import json
import inspect
import traceback
import obsidia_p1_canonical_runtime_v1
import obsidia_p1_client_service_v1 as S

def serialize(value):
    if value is None or isinstance(
        value, (str, int, float, bool)
    ):
        return value

    if isinstance(value, (tuple, list)):
        return [serialize(x) for x in value]

    if isinstance(value, dict):
        return {
            str(k): serialize(v)
            for k, v in value.items()
        }

    if isinstance(value, (set, frozenset)):
        return sorted(
            [serialize(x) for x in value],
            key=str
        )

    if callable(value):
        return {
            "kind": "CALLABLE",
            "module": getattr(
                value, "__module__", None
            ),
            "name": getattr(
                value, "__qualname__",
                type(value).__name__
            )
        }

    return {
        "kind": "UNSERIALIZED_OBJECT",
        "type": type(value).__name__
    }

rows = []

for name, entry in sorted(S.OPERATIONS.items()):
    fn = entry[0]

    errors = []

    try:
        source_file = inspect.getsourcefile(fn)
    except Exception as exc:
        source_file = None
        errors.append(
            "SOURCE_FILE:" + type(exc).__name__
        )

    try:
        source_line = inspect.getsourcelines(fn)[1]
    except Exception as exc:
        source_line = None
        errors.append(
            "SOURCE_LINE:" + type(exc).__name__
        )

    rows.append({
        "operation": name,
        "module": getattr(
            fn, "__module__", "UNKNOWN"
        ),
        "handler": getattr(
            fn, "__qualname__",
            type(fn).__name__
        ),
        "source_file": source_file,
        "source_line": source_line,
        "contract": serialize(list(entry[1:])),
        "introspection_errors": errors
    })

print("OPERATIONS_JSON=" + json.dumps(rows))
"""

result = subprocess.run(
    [sys.executable, "-B", "-c", probe],
    cwd=R,
    capture_output=True,
    text=True,
    encoding="utf-8",
    errors="replace",
    timeout=120,
    env={
        **os.environ,
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONIOENCODING": "utf-8"
    }
)

if result.returncode != 0:
    print("CANONICAL_PROBE_STDOUT:")
    print(result.stdout[-12000:])
    print("CANONICAL_PROBE_STDERR:")
    print(result.stderr[-12000:])

require(
    result.returncode == 0,
    "CANONICAL_IMPORT"
)

operations = json.loads(next(
    line.split("=", 1)[1]
    for line in result.stdout.splitlines()
    if line.startswith("OPERATIONS_JSON=")
))

require(
    len(operations) == 155,
    "CANONICAL_OPERATIONS_155"
)

for row in operations:
    row["families"] = classify(
        row["operation"] + " " + row["module"]
    )

manifest.append(save(
    "02_CANONICAL_OPERATIONS.json",
    operations
))

print("\n=== 3. PATRIMOINE GIT CONSTITUTIONNEL ===")

repos = list(dict.fromkeys([
    runtime_repo, S
]))

documents = []
seen = {}
skipped = []
refs_index = []

extensions = {
    ".md", ".txt", ".json", ".yaml",
    ".yml", ".toml", ".csv", ".rst",
    ".lean", ".tla"
}

for repo in repos:
    refs = decode(git(
        repo,
        "for-each-ref",
        "--format=%(objectname) %(refname)",
        "refs/heads",
        "refs/remotes",
        "refs/tags"
    )).splitlines()

    refs.append(
        decode(git(repo, "rev-parse", "HEAD")).strip()
        + " HEAD"
    )

    tips = {}

    for line in refs:
        commit, ref = line.split(" ", 1)
        tips.setdefault(commit, []).append(ref)

    refs_index.append({
        "repository": str(repo),
        "refs": refs,
        "unique_tips": len(tips)
    })

    for commit, aliases in tips.items():
        try:
            tree = git(
                repo, "ls-tree",
                "-r", "-z", commit
            )
        except RuntimeError as exc:
            skipped.append({
                "repository": str(repo),
                "ref": commit,
                "reason": str(exc)
            })
            continue

        for record in tree.split(b"\0"):
            if not record:
                continue

            meta, path_raw = record.split(b"\t", 1)
            mode, kind, oid = decode(meta).split()
            path = decode(path_raw)

            if kind != "blob":
                continue

            if Path(path).suffix.lower() not in extensions:
                continue

            families = classify(path)

            if families == ["UNCLASSIFIED"]:
                continue

            key = (str(repo), oid, path)

            if key in seen:
                seen[key]["refs"].extend(aliases)
                continue

            row = {
                "repository": str(repo),
                "commit": commit,
                "blob": oid,
                "path": path,
                "refs": list(aliases),
                "families": families,
                "content_review": "PENDING"
            }

            seen[key] = row
            documents.append(row)

    print(
        "REPO_INDEXED=",
        repo.name,
        "TIPS=", len(tips)
    )

for row in documents:
    row["refs"] = sorted(set(row["refs"]))

manifest.append(save(
    "03_HISTORICAL_DOCUMENTS.json",
    {
        "refs": refs_index,
        "documents": documents,
        "skipped": skipped,
        "scope": "LOCAL_GIT_REF_TIPS"
    }
))

print("\n=== 4. EXTRACTION CONSTITUTIONNELLE ===")

constitution = []
extraction_errors = []

pattern = re.compile(
    r"\b("
    r"(?:DECISION|DEC|LOI|LAW|REGLE|RULE|"
    r"INVARIANT|INV|OBLIGATION|DROIT|RIGHT|"
    r"COUCHE|LAYER|ORGANE|ORGAN)"
    r"[-_ :]*[A-Z]*\d{1,4}"
    r"|D\d{1,3}|E\d{2}|C\d{3,4}"
    r")\b",
    re.IGNORECASE
)

reviewed_blobs = set()

for row in documents:
    if "CONSTITUTION" not in row["families"]:
        continue

    repo = Path(row["repository"])
    key = (str(repo), row["blob"])

    if key in reviewed_blobs:
        continue

    reviewed_blobs.add(key)

    try:
        size = int(decode(git(
            repo, "cat-file", "-s", row["blob"]
        )).strip())

        if size > 4 * 1024**2:
            extraction_errors.append({
                "path": row["path"],
                "blob": row["blob"],
                "reason": "DOCUMENT_SIZE_LIMIT"
            })
            continue

        raw = git(
            repo, "cat-file", "blob", row["blob"]
        )

        text = decode(raw)

        entries = []

        for n, line in enumerate(
            text.splitlines(), 1
        ):
            matches = sorted(set(
                m.group(0)
                for m in pattern.finditer(line)
            ))

            if matches:
                entries.append({
                    "line": n,
                    "identifiers": matches,
                    "line_sha256": sha(
                        line.encode("utf-8")
                    )
                })

        constitution.append({
            "repository": str(repo),
            "path": row["path"],
            "commit": row["commit"],
            "blob": row["blob"],
            "sha256": sha(raw),
            "bytes": len(raw),
            "candidate_entries": entries,
            "ratification": "NOT_INFERRED",
            "semantic_review": "REQUIRED"
        })

    except Exception as exc:
        extraction_errors.append({
            "path": row["path"],
            "blob": row["blob"],
            "reason": str(exc)
        })

manifest.append(save(
    "04_CONSTITUTIONAL_INDEX.json",
    {
        "documents": constitution,
        "errors": extraction_errors,
        "extraction_method": "LEXICAL_CANDIDATES_ONLY",
        "constitutional_coverage": "NOT_ESTABLISHED"
    }
))

print("\n=== 5. QUALIFICATIONS ET ACQUIS ===")

reports = []
report_errors = []

for path in sorted(
    (SYNC / "REPORTS").rglob("*.json")
):
    try:
        raw = path.read_bytes()

        if len(raw) > 16 * 1024**2:
            report_errors.append({
                "path": path.name,
                "reason": "REPORT_SIZE_LIMIT"
            })
            continue

        data = json.loads(decode(raw))

        if not isinstance(data, dict):
            continue

        reports.append({
            "path": path.relative_to(S).as_posix(),
            "sha256": sha(raw),
            "status": data.get("status"),
            "metrics": data.get("metrics"),
            "frontiers": data.get("frontiers"),
            "installer_checks": len(
                data.get("checks") or []
            ),
            "functional_checks": len(
                data.get("functional_checks") or []
            ),
            "families": classify(path.name)
        })

    except Exception as exc:
        report_errors.append({
            "path": path.name,
            "reason": str(exc)
        })

manifest.append(save(
    "05_QUALIFICATION_INDEX.json",
    {
        "reports": reports,
        "errors": report_errors,
        "historical_reports_replayed": False,
        "independent_qualification_inferred": False
    }
))

print("\n=== 6. MATRICE TRANSVERSALE ===")

matrix = []

for family in [
    *FAMILIES,
    "UNCLASSIFIED"
]:
    fs = [
        f for f in functions
        if family in f["families"]
    ]

    ops = [
        o for o in operations
        if family in o["families"]
    ]

    docs = [
        d for d in documents
        if family in d["families"]
    ]

    matrix.append({
        "family": family,
        "native_functions": len(fs),
        "native_source_files": len({
            f["path"] for f in fs
        }),
        "canonical_operations": [
            o["operation"] for o in ops
        ],
        "historical_documents": len(docs),
        "relationship_type": "LEXICAL_CANDIDATE",
        "functional_equivalence": "NOT_ESTABLISHED",
        "constitutional_coverage": "NOT_ESTABLISHED",
        "closure": False
    })

manifest.append(save(
    "06_TRANSVERSAL_MATRIX.json",
    matrix
))

print("\n=== 7. REPRISE DES CHAINES METIER ===")

chains = [
    {
        "id": "CHAIN-01",
        "name": "Identite et autorite",
        "families": [
            "CONSTITUTION", "ORGANIZATION",
            "AUTHORITY", "EVIDENCE"
        ]
    },
    {
        "id": "CHAIN-02",
        "name": "Besoin vers mission gouvernee",
        "families": [
            "PRODUCT", "TRANSLATOR_UDIP",
            "ORGANIZATION", "AUTHORITY"
        ]
    },
    {
        "id": "CHAIN-03",
        "name": "Mission vers execution",
        "families": [
            "CONTINUITY", "RESOURCES",
            "AUTHORITY", "EXECUTION",
            "EVIDENCE"
        ]
    },
    {
        "id": "CHAIN-04",
        "name": "Execution vers preuve et responsabilite",
        "families": [
            "EXECUTION", "EVIDENCE",
            "ORGANIZATION", "AUTHORITY"
        ]
    },
    {
        "id": "CHAIN-05",
        "name": "Interruption et reprise gouvernee",
        "families": [
            "CONTINUITY", "EXECUTION",
            "AUTHORITY", "EVIDENCE"
        ]
    },
    {
        "id": "CHAIN-06",
        "name": "Organisation pilote Obsidia",
        "families": [
            "ORGANIZATION", "RESOURCES",
            "AGENTS", "CONTINUITY",
            "AUTHORITY", "EVIDENCE"
        ]
    }
]

for chain in chains:
    chain["candidate_operations"] = sorted({
        op["operation"]
        for op in operations
        if set(op["families"])
        & set(chain["families"])
    })

    chain["status"] = "TO_QUALIFY"
    chain["execution_performed"] = False
    chain["authority_granted"] = False

manifest.append(save(
    "07_CROSS_FUNCTIONAL_CHAINS.json",
    chains
))

print("\n=== 8. CONTROLE DE PRESERVATION ===")

for name, expected in fingerprints.items():
    require(
        sha(Path(name).read_bytes()) == expected,
        "PRESERVED_" + Path(name).name
    )

require(
    decode(git(
        runtime_repo, "rev-parse", "HEAD"
    )).strip() == before_head,
    "RUNTIME_HEAD_PRESERVED"
)

require(
    git(
        runtime_repo,
        "status", "--porcelain=v1", "-z"
    ) == before_status,
    "RUNTIME_WORKTREE_STATUS_PRESERVED"
)

summary = {
    "schema": "p1/convergence01/1",
    "status": "INDEX_COMPLETE",
    "created_at": datetime.now(
        timezone.utc
    ).isoformat(),
    "baseline": head,
    "runtime_head": before_head,
    "metrics": {
        "native_sources": len(sources),
        "native_functions": len(functions),
        "native_parse_errors": len(parse_errors),
        "canonical_operations": len(operations),
        "historical_document_locations": len(documents),
        "constitutional_documents_indexed": len(
            constitution
        ),
        "constitutional_candidate_lines": sum(
            len(d["candidate_entries"])
            for d in constitution
        ),
        "qualification_reports": len(reports),
        "cross_functional_chains": len(chains),
        "families": len(matrix),
        "historical_index_errors": len(skipped),
        "constitutional_extraction_errors": len(
            extraction_errors
        ),
        "report_errors": len(report_errors)
    },
    "manifest": manifest,
    "limitations": [
        "Local Git ref tips only",
        "No exhaustive commit-history traversal",
        "No external archive or remote retrieval",
        "Lexical classification is not equivalence",
        "Constitutional ratification not inferred",
        "Historical qualifications not replayed",
        "Cross-functional chains not executed"
    ],
    "constitutional_coverage": "NOT_ESTABLISHED",
    "global_functional_closure": False,
    "runtime_source_mutation": False,
    "kx108_mutation": False,
    "frontend_mutation": False,
    "historical_rebuild": False,
    "release": "HOLD"
}

manifest_entry = save(
    "00_CONVERGENCE_REPORT.json",
    summary
)

print("\n=== CONVERGENCE_01 RESULT ===")

print(json.dumps(
    summary["metrics"],
    indent=2
))

print("\n=== TRANSVERSAL MATRIX ===")

for row in matrix:
    print(
        row["family"],
        "| FUNCTIONS=", row["native_functions"],
        "| OPS=", len(row["canonical_operations"]),
        "| DOCS=", row["historical_documents"]
    )

print("STATUS=INDEX_COMPLETE")
print("OUTPUT=", OUT)
print("OUTPUT_BYTES=", written)
print("RUNTIME_MUTATION=FALSE")
print("KX108_MUTATION=FALSE")
print("CONSTITUTIONAL_COVERAGE=NOT_ESTABLISHED")
print("RELEASE=HOLD")

