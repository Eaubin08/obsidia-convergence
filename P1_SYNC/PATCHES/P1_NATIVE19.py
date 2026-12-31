import ast
import sys
import os
import json
import hashlib
import shutil
import inspect
import subprocess
import traceback
from pathlib import Path
from collections import defaultdict, Counter

sys.dont_write_bytecode = True

T = Path(sys.argv[1]).resolve()
SYNC = Path(sys.argv[2]).resolve()
ROOT = SYNC / "P1_SYNC"
OUT = ROOT / "CHECKPOINTS"

OUT.mkdir(parents=True, exist_ok=True)

report = {
    "schema": "p1/native19/audit/1",
    "status": "HOLD",
    "checks": [],
    "issues": [],
    "runtime_mutation": False,
    "closure_allowed": False,
    "execution_authorized": False,
    "release": "HOLD",
}

LIMIT = 3 * 1024**3
OUTPUT_LIMIT = 128 * 1024**2
written = 0

def check(name, condition):
    report["checks"].append({
        "name": name,
        "pass": bool(condition),
    })

    print("PASS" if condition else "FAIL", name)

    if not condition:
        raise AssertionError(name)

def issue(kind, **data):
    report["issues"].append({
        "kind": kind,
        **data,
    })

def digest(data):
    return hashlib.sha256(data).hexdigest()

def filehash(path):
    h = hashlib.sha256()

    with path.open("rb") as f:
        for chunk in iter(
            lambda: f.read(1024 * 1024),
            b""
        ):
            h.update(chunk)

    return h.hexdigest()

def git(root, *args):
    p = subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        timeout=180,
        env={
            **os.environ,
            "GIT_OPTIONAL_LOCKS": "0",
        },
    )

    if p.returncode:
        raise RuntimeError(
            p.stderr.decode("utf-8", "replace")
        )

    return p.stdout

def gittext(root, *args):
    return git(root, *args).decode(
        "utf-8", "replace"
    ).strip()

def save(name, value):
    global written

    data = json.dumps(
        value,
        ensure_ascii=False,
        indent=2,
        default=str,
        sort_keys=True,
    ).encode("utf-8")

    if written + len(data) > OUTPUT_LIMIT:
        raise RuntimeError("OUTPUT_LIMIT")

    if shutil.disk_usage(SYNC).free - len(data) < LIMIT:
        raise RuntimeError("DISK_RESERVE")

    path = OUT / name
    tmp = path.with_suffix(".tmp")

    tmp.write_bytes(data)
    os.replace(tmp, path)

    written += len(data)

    print(
        "SAVED", name,
        len(data),
        digest(data)
    )

    return {
        "path": str(path.relative_to(SYNC)),
        "sha256": digest(data),
        "bytes": len(data),
    }

def module_name(path):
    parts = Path(path).with_suffix("").parts

    if parts[-1] == "__init__":
        parts = parts[:-1]

    return ".".join(parts)

def functions(tree):
    rows = []

    class Visitor(ast.NodeVisitor):
        def __init__(self):
            self.stack = []

        def visit_ClassDef(self, node):
            self.stack.append(node.name)
            self.generic_visit(node)
            self.stack.pop()

        def visit_FunctionDef(self, node):
            name = ".".join(
                self.stack + [node.name]
            )

            rows.append({
                "name": name,
                "line": node.lineno,
                "end": node.end_lineno,
                "ast_sha256": digest(
                    ast.dump(
                        node,
                        include_attributes=False
                    ).encode("utf-8")
                ),
                "signature": ast.unparse(node.args),
                "calls": sorted({
                    ast.unparse(x.func)
                    for x in ast.walk(node)
                    if isinstance(x, ast.Call)
                }),
            })

            self.stack.append(node.name)
            self.generic_visit(node)
            self.stack.pop()

        visit_AsyncFunctionDef = visit_FunctionDef

    Visitor().visit(tree)

    return rows

def imports(tree):
    result = []

    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for alias in n.names:
                result.append({
                    "module": alias.name,
                    "alias": alias.asname,
                    "level": 0,
                })

        elif isinstance(n, ast.ImportFrom):
            result.append({
                "module": n.module or "",
                "names": [
                    a.name for a in n.names
                ],
                "level": n.level,
            })

    return result

def analyze(path, data):
    try:
        tree = ast.parse(data, filename=path)

        return {
            "path": path,
            "sha256": digest(data),
            "bytes": len(data),
            "module": module_name(path),
            "functions": functions(tree),
            "imports": imports(tree),
            "parse": "PASS",
        }

    except (
        SyntaxError,
        UnicodeError,
        ValueError
    ) as exc:

        issue(
            "SOURCE_PARSE_FAILED",
            path=path,
            error=str(exc)
        )

        return {
            "path": path,
            "sha256": digest(data),
            "bytes": len(data),
            "functions": [],
            "imports": [],
            "parse": "FAILED",
        }

def local_sources():
    rows = []

    excluded = {
        ".git", ".venv", "venv",
        "__pycache__", "node_modules",
        ".pytest_cache",
    }

    for directory, dirs, files in os.walk(
        T, followlinks=False
    ):
        dirs[:] = [
            d for d in dirs
            if d not in excluded
            and not (
                Path(directory) / d
            ).is_symlink()
        ]

        for name in sorted(files):
            if not name.endswith(".py"):
                continue

            p = Path(directory) / name

            if p.is_symlink():
                issue(
                    "SYMLINK_NOT_SCANNED",
                    path=str(p)
                )
                continue

            rel = p.relative_to(T).as_posix()

            if p.stat().st_size > 8 * 1024**2:
                issue(
                    "SOURCE_SIZE_LIMIT",
                    path=rel
                )
                continue

            rows.append(
                analyze(rel, p.read_bytes())
            )

    return sorted(
        rows, key=lambda x: x["path"]
    )

def runtime_hashes():
    result = {}

    for directory, dirs, files in os.walk(
        T, followlinks=False
    ):
        dirs[:] = [
            d for d in dirs
            if d not in {
                ".git", ".venv", "venv",
                "__pycache__", "node_modules",
                ".pytest_cache",
            }
            and not (
                Path(directory) / d
            ).is_symlink()
        ]

        for name in files:
            p = Path(directory) / name

            if name.endswith(".py") and not p.is_symlink():
                result[
                    p.relative_to(T).as_posix()
                ] = filehash(p)

    return result

def historical_inventory(repo, prefix):
    refs = gittext(
        repo,
        "for-each-ref",
        "--format=%(refname)",
        "refs/heads",
        "refs/remotes",
        "refs/tags",
    ).splitlines()

    refs = sorted(set(refs + ["HEAD"]))

    print("HISTORICAL_REFS", len(refs))

    blobs = {}
    documents = {}
    ref_rows = []

    for ref in refs:
        tree = git(
            repo,
            "ls-tree", "-r", "-z",
            ref, "--", prefix
        )

        count = 0

        for raw in tree.split(b"\0"):
            if not raw:
                continue

            header, rawpath = raw.split(b"\t", 1)
            mode, kind, oid = header.split()

            if kind != b"blob":
                continue

            path = rawpath.decode(
                "utf-8", "replace"
            )

            oid = oid.decode("ascii")

            if path.endswith(".py"):
                row = blobs.setdefault(
                    oid, {
                        "paths": set(),
                        "refs": set(),
                    }
                )

                row["paths"].add(path)
                row["refs"].add(ref)
                count += 1

            elif path.lower().endswith(
                (".md", ".json", ".txt",
                 ".yaml", ".yml", ".toml",
                 ".lean", ".tla", ".rs")
            ):
                row = documents.setdefault(
                    oid, {
                        "paths": set(),
                        "refs": set(),
                    }
                )

                row["paths"].add(path)
                row["refs"].add(ref)

        ref_rows.append({
            "ref": ref,
            "python_entries": count,
        })

    result = []
    skipped = []

    for index, (oid, metadata) in enumerate(
        sorted(blobs.items()), 1
    ):
        size = int(
            gittext(repo, "cat-file", "-s", oid)
        )

        if size > 8 * 1024**2:
            skipped.append({
                "blob": oid,
                "reason": "SOURCE_SIZE_LIMIT",
                "paths": sorted(metadata["paths"]),
            })
            continue

        data = git(
            repo, "cat-file", "blob", oid
        )

        path = sorted(metadata["paths"])[0]

        row = analyze(path, data)

        row["git_blob"] = oid
        row["historical_paths"] = sorted(
            metadata["paths"]
        )
        row["historical_refs"] = sorted(
            metadata["refs"]
        )

        result.append(row)

        if index % 100 == 0:
            print(
                "HISTORICAL_SCAN",
                index, "/", len(blobs)
            )

    return {
        "refs": ref_rows,
        "python_blobs": result,
        "skipped": skipped,
        "other_artifacts": [
            {
                "git_blob": oid,
                "paths": sorted(row["paths"]),
                "refs": sorted(row["refs"]),
                "qualification":
                    "CONTENT_NOT_QUALIFIED",
            }
            for oid, row in sorted(
                documents.items()
            )
        ],
        "coverage": "AVAILABLE_REF_TIPS_ONLY",
        "all_historical_commits_scanned": False,
    }

def classify_path(path):
    parts = Path(path).parts
    name = Path(path).name.lower()

    if (
        "tests" in parts
        or name.startswith("test_")
    ):
        return "TEST"

    if (
        "fixtures" in parts
        or "fixture" in name
    ):
        return "FIXTURE"

    return "IMPLEMENTATION_OR_TOOL"

def correspondence(local, historical):
    by_hash = defaultdict(list)
    by_name = defaultdict(list)

    for row in local:
        for fn in row["functions"]:
            item = {
                "path": row["path"],
                "function": fn["name"],
                "ast_sha256": fn["ast_sha256"],
            }

            by_hash[
                fn["ast_sha256"]
            ].append(item)

            by_name[
                (
                    Path(row["path"]).name,
                    fn["name"]
                )
            ].append(item)

    matrix = []

    for row in historical["python_blobs"]:
        for fn in row["functions"]:
            exact = by_hash.get(
                fn["ast_sha256"], []
            )

            same_name = []

            for path in row["historical_paths"]:
                same_name.extend(
                    by_name.get(
                        (
                            Path(path).name,
                            fn["name"]
                        ),
                        []
                    )
                )

            if exact:
                status = "EXACT_AST_PRESENT"
                candidates = exact

            elif same_name:
                status = "DIVERGENT_REVIEW"
                candidates = same_name

            else:
                status = "NO_DIRECT_MATCH"
                candidates = []

            matrix.append({
                "historical_blob": row["git_blob"],
                "historical_paths":
                    row["historical_paths"],
                "historical_function": fn["name"],
                "historical_ast_sha256":
                    fn["ast_sha256"],
                "role": classify_path(row["path"]),
                "status": status,
                "candidates": candidates,
                "semantic_equivalence":
                    "NOT_ESTABLISHED",
            })

    return matrix

def registered_runtime():
    sys.path[:0] = [
        str(T),
        str(T / "apps"),
        str(T / "scripts"),
    ]

    import obsidia_p1_canonical_runtime_v1
    import obsidia_p1_client_service_v1 as S

    from p1_heritage_integration import (
        native_business_composition as BC,
        native_business_acquis as BA,
    )

    ops = []

    for name, spec in sorted(
        S.OPERATIONS.items()
    ):
        fn, right, required, permitted = spec

        source = inspect.getsourcefile(fn)

        ops.append({
            "operation": name,
            "handler": fn.__qualname__,
            "module": fn.__module__,
            "source": source,
            "source_sha256":
                filehash(Path(source))
                if source and Path(source).is_file()
                else None,
            "right": right,
            "required": sorted(required),
            "permitted": sorted(permitted),
            "registered": True,
            "functional_qualification":
                "EVIDENCE_MAPPING_REQUIRED",
        })

    producers = []

    for name, spec in sorted(
        BC.PRODUCERS.items()
    ):
        fn, module, function = spec

        producers.append({
            "producer": name,
            "wrapper": fn.__qualname__,
            "wrapper_module": fn.__module__,
            "declared_module": module,
            "declared_function": function,
            "registered": True,
            "executed_by_native19": False,
        })

    return {
        "operations": ops,
        "producers": producers,
        "dependencies":
            BA.dependency_inventory(),
    }

def evidence_inventory():
    rows = []

    for p in sorted(
        (ROOT / "REPORTS").glob("*.json")
    ):
        try:
            d = json.loads(
                p.read_text(
                    encoding="utf-8-sig"
                )
            )

            rows.append({
                "report": p.name,
                "sha256": filehash(p),
                "status": d.get("status"),
                "checks": d.get("checks", []),
                "passed": d.get("passed"),
                "total": d.get("total"),
                "operations": d.get(
                    "operations", []
                ),
                "frontiers": d.get(
                    "frontiers", {}
                ),
                "release": d.get("release"),
                "source": "EXISTING_REPORT",
                "independently_replayed": False,
            })

        except Exception as exc:
            issue(
                "REPORT_UNREADABLE",
                path=str(p),
                error=str(exc)
            )

    return rows

def map_operations(runtime, evidence):
    for op in runtime["operations"]:
        name = op["operation"]

        matches = []

        for ev in evidence:
            declared = ev["operations"]

            if (
                isinstance(declared, list)
                and name in declared
            ):
                matches.append({
                    "report": ev["report"],
                    "status": ev["status"],
                    "sha256": ev["sha256"],
                    "relationship":
                        "OPERATION_DECLARED_IN_REPORT",
                })

        op["evidence_candidates"] = matches

        op["evidence_status"] = (
            "REPORT_REFERENCE_AVAILABLE"
            if matches else
            "NO_DIRECT_REPORT_REFERENCE"
        )

    return runtime

LOTS = [
    "Audit patrimonial initial",
    "Referentiel commun",
    "Discipline Git",
    "Organisation patrimoniale",
    "Gestion des chantiers",
    "Persistance et reprise",
    "Routage des modeles",
    "Gestion du contexte",
    "Agents hybrides et delegation Local-First",
    "Securite et autorite",
    "Ressources machines",
    "Controle deterministe",
    "Qualification native et convergence",
    "RTK",
    "Graphify",
    "Superpowers",
    "Ponytail",
    "Floorplan",
    "CLI-Anything",
    "Autres outils justifies",
    "Coordination Claude Codex AGY",
    "Allocation dynamique quotas modeles",
    "Synchronisation des configurations",
    "Interface Rust",
    "Surveillance et notifications",
    "Qualification globale et Freeze",
]

OBLIGATIONS = [
    "Integralite patrimoniale",
    "Classification multi-role",
    "Conservation du comportement historique",
    "Ordonnancement global et local",
    "Proprietaires natifs",
    "Convergence",
    "Stabilisation fractale",
    "Qualification cumulative",
    "Capitalisation",
    "Local-First",
    "Separation capacite autorite",
    "Persistance sessions agents machines",
    "Structures scientifiques",
    "Qualification producteurs consommateurs",
    "Separation des phases",
    "Amelioration des outils pendant usage",
    "Mesure ressources temps cout",
    "Prevention mecanique des omissions",
]

def obligations_matrix():
    # Ne pas transformer une association
    # documentaire en preuve de cloture.

    candidates = {
        5: ["NATIVE09E", "NATIVE15D", "NATIVE18"],
        6: ["NATIVE15D", "NATIVE18"],
        10: ["NATIVE17B", "NATIVE18"],
        12: ["NATIVE11", "NATIVE14"],
        13: ["NATIVE12", "NATIVE16", "NATIVE18"],
    }

    lots = []

    for i, label in enumerate(LOTS, 1):
        reports = []

        for name in candidates.get(i, []):
            p = ROOT / "REPORTS" / (
                name + ".json"
            )

            if p.exists():
                reports.append({
                    "report": p.name,
                    "sha256": filehash(p),
                })

        lots.append({
            "id": f"LOT{i:02}",
            "label": label,
            "candidate_evidence": reports,
            "status": (
                "PARTIAL_EVIDENCE_AVAILABLE"
                if reports else
                "MAPPING_REQUIRED"
            ),
            "closed": False,
        })

    return {
        "lots": lots,
        "obligations": [
            {
                "id": f"E{i:02}",
                "label": label,
                "status": "EVIDENCE_MAPPING_REQUIRED",
                "closed": False,
            }
            for i, label in enumerate(
                OBLIGATIONS, 1
            )
        ],
        "closure_allowed": False,
    }

def main():
    check(
        "disk_reserve",
        shutil.disk_usage(T).free > LIMIT
        and shutil.disk_usage(SYNC).free
            > LIMIT + OUTPUT_LIMIT
    )

    n18 = json.loads(
        (
            ROOT / "REPORTS" / "NATIVE18.json"
        ).read_text(encoding="utf-8-sig")
    )

    check(
        "native18_acquired",
        n18["status"] == "PASS"
    )

    repo = Path(
        gittext(T, "rev-parse", "--show-toplevel")
    )

    prefix = T.relative_to(repo).as_posix()

    before = runtime_hashes()

    head = gittext(repo, "rev-parse", "HEAD")

    status = git(
        repo,
        "status",
        "--porcelain=v1",
        "-z",
        "--untracked-files=normal"
    )

    report["runtime_repository"] = str(repo)
    report["runtime_head"] = head
    report["runtime_prefix"] = prefix

    local = local_sources()

    check(
        "local_source_inventory_nonempty",
        bool(local)
    )

    artifacts = {}

    artifacts["local_sources"] = save(
        "NATIVE19_LOCAL_SOURCES.json",
        local
    )

    historical = historical_inventory(
        repo, prefix
    )

    check(
        "historical_inventory_nonempty",
        bool(historical["python_blobs"])
    )

    artifacts["historical"] = save(
        "NATIVE19_HISTORICAL_INVENTORY.json",
        historical
    )

    matrix = correspondence(
        local, historical
    )

    check(
        "historical_correspondence_nonempty",
        bool(matrix)
    )

    artifacts["correspondence"] = save(
        "NATIVE19_FUNCTION_CORRESPONDENCE.json",
        matrix
    )

    runtime = registered_runtime()

    check(
        "canonical_operations_baseline",
        len(runtime["operations"]) >= 135
    )

    check(
        "native_producers_baseline",
        len(runtime["producers"]) >= 17
    )

    evidence = evidence_inventory()

    runtime = map_operations(
        runtime, evidence
    )

    artifacts["runtime"] = save(
        "NATIVE19_RUNTIME_MATRIX.json",
        runtime
    )

    artifacts["evidence"] = save(
        "NATIVE19_EVIDENCE_INDEX.json",
        evidence
    )

    obligations = obligations_matrix()

    check(
        "all_lots_represented",
        len(obligations["lots"]) == 26
    )

    check(
        "all_obligations_represented",
        len(obligations["obligations"]) == 18
    )

    artifacts["obligations"] = save(
        "NATIVE19_LOTS_OBLIGATIONS.json",
        obligations
    )

    gaps = [
        row for row in matrix
        if row["status"] != "EXACT_AST_PRESENT"
        and row["role"] == "IMPLEMENTATION_OR_TOOL"
    ]

    # Une divergence syntaxique n'est pas
    # une perte fonctionnelle demontree.

    artifacts["gaps"] = save(
        "NATIVE19_REVIEW_QUEUE.json",
        {
            "implementation_candidates": gaps,
            "operations_without_direct_report": [
                op for op in runtime["operations"]
                if not op["evidence_candidates"]
            ],
            "skipped_historical_sources":
                historical["skipped"],
            "open_native18_frontiers":
                n18.get("frontiers", {}),
            "audit_issues": report["issues"],
            "confirmed_functional_losses": [],
            "semantic_review_required": True,
        }
    )

    counts = Counter(
        row["status"] for row in matrix
    )

    report["metrics"] = {
        "local_python_files": len(local),
        "local_functions": sum(
            len(x["functions"]) for x in local
        ),
        "historical_refs": len(
            historical["refs"]
        ),
        "historical_python_blobs": len(
            historical["python_blobs"]
        ),
        "historical_function_occurrences":
            len(matrix),
        "correspondence": dict(counts),
        "review_candidates": len(gaps),
        "canonical_operations": len(
            runtime["operations"]
        ),
        "native_producers": len(
            runtime["producers"]
        ),
        "reports_indexed": len(evidence),
        "other_historical_artifacts": len(
            historical["other_artifacts"]
        ),
        "lots": 26,
        "obligations": 18,
        "lots_closed_by_audit": 0,
        "obligations_closed_by_audit": 0,
    }

    report["artifacts"] = artifacts

    report["coverage"] = {
        "local_runtime_python": "SCANNED",
        "available_git_ref_tips": "SCANNED",
        "all_git_commits": "NOT_SCANNED",
        "external_repositories": "NOT_SCANNED",
        "external_archives": "NOT_SCANNED",
        "historical_non_python":
            "INDEXED_NOT_QUALIFIED",
        "semantic_equivalence":
            "NOT_ESTABLISHED",
        "global_patrimonial_completeness":
            "NOT_ESTABLISHED",
    }

    check(
        "runtime_sources_unchanged",
        runtime_hashes() == before
    )

    check(
        "runtime_head_unchanged",
        gittext(
            repo, "rev-parse", "HEAD"
        ) == head
    )

    check(
        "runtime_worktree_status_unchanged",
        git(
            repo,
            "status",
            "--porcelain=v1",
            "-z",
            "--untracked-files=normal"
        ) == status
    )

    report["status"] = "PASS"
    report["audit_disposition"] = (
        "INVENTORY_COMPLETE_WITHIN_SCANNED_SCOPE"
    )

    report["next_action"] = (
        "REVIEW_FUNCTIONAL_DIVERGENCES_AND_"
        "EXTEND_UNSCANNED_HERITAGE_SCOPE"
    )

try:
    main()

except Exception as exc:
    report["error"] = str(exc)
    report["error_type"] = type(exc).__name__
    traceback.print_exc()

finally:
    report["passed"] = sum(
        x["pass"] for x in report["checks"]
    )

    report["total"] = len(report["checks"])

    dest = ROOT / "REPORTS" / "NATIVE19.json"

    dest.write_text(
        json.dumps(
            report,
            indent=2,
            ensure_ascii=False,
            default=str
        ),
        encoding="utf-8"
    )

    print("REPORT=", dest)
    print("STATUS=", report["status"])

    print(
        "CHECKS=",
        report["passed"], "/", report["total"]
    )

    print(
        "METRICS=",
        json.dumps(
            report.get("metrics", {}),
            ensure_ascii=False
        )
    )

    print("ISSUES=", len(report["issues"]))
    print("OUTPUT_BYTES=", written)
    print("COMPLETENESS_ESTABLISHED=FALSE")
    print("RELEASE=HOLD")

sys.exit(
    0 if report["status"] == "PASS" else 1
)
