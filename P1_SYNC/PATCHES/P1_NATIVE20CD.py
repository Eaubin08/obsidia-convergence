import ast
import sys
import os
import json
import hashlib
import shutil
import subprocess
import traceback
from pathlib import Path
from collections import defaultdict, Counter

sys.dont_write_bytecode = True

T = Path(sys.argv[1]).resolve()
SYNC = Path(sys.argv[2]).resolve()
ROOT = SYNC / "P1_SYNC"
CP = ROOT / "CHECKPOINTS"

DEST = ROOT / "RESTORATION" / "NATIVE20CD"

RESERVE = 3 * 1024**3
LIMIT = 128 * 1024**2

report = {
    "schema": "p1/native20cd/restoration/1",
    "status": "HOLD",
    "checks": [],
    "runtime_mutation": False,
    "execution_authorized": False,
    "native_integration": "OPEN",
    "release": "HOLD",
}

def check(name, condition):
    report["checks"].append({
        "name": name,
        "pass": bool(condition),
    })
    print("PASS" if condition else "FAIL", name)

    if not condition:
        raise AssertionError(name)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def load(path):
    return json.loads(
        path.read_text(encoding="utf-8-sig")
    )

def git(repo, *args):
    p = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        timeout=180,
        env={
            **os.environ,
            "GIT_OPTIONAL_LOCKS": "0",
        }
    )

    if p.returncode:
        raise RuntimeError(
            p.stderr.decode("utf-8", "replace")
        )

    return p.stdout

def save(path, data):
    if path.exists():
        if path.read_bytes() != data:
            raise RuntimeError(
                "RESTORATION_CONFLICT:" + str(path)
            )
        return

    if shutil.disk_usage(SYNC).free - len(data) < RESERVE:
        raise RuntimeError("DISK_RESERVE")

    path.parent.mkdir(
        parents=True, exist_ok=True
    )

    tmp = path.with_suffix(
        path.suffix + ".tmp"
    )

    tmp.write_bytes(data)
    os.replace(tmp, path)

def save_json(path, value):
    data = json.dumps(
        value,
        ensure_ascii=False,
        indent=2,
        sort_keys=True,
        default=str,
    ).encode("utf-8")

    save(path, data)

def snapshot_sources(local):
    return {
        row["path"]:
            sha((T / row["path"]).read_bytes())
        for row in local
    }

def extract_functions(tree):
    result = []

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

            result.append({
                "name": name,
                "signature": ast.unparse(node.args),
                "line": node.lineno,
                "ast_sha256": sha(
                    ast.dump(
                        node,
                        include_attributes=False
                    ).encode("utf-8")
                ),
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

    return result

def extract_imports(tree):
    rows = []

    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                rows.append({
                    "module": a.name,
                    "level": 0,
                    "names": [],
                })

        elif isinstance(n, ast.ImportFrom):
            rows.append({
                "module": n.module or "",
                "level": n.level,
                "names": [
                    a.name for a in n.names
                ],
            })

    return rows

def classify_effects(tree):
    # Indices statiques conservateurs.
    # Aucune autorisation deduite de ces indices.

    effects = set()

    for n in ast.walk(tree):
        if not isinstance(n, ast.Call):
            continue

        call = ast.unparse(n.func).lower()

        if any(x in call for x in (
            "subprocess", "popen",
            "os.system", "create_subprocess"
        )):
            effects.add("PROCESS_EXECUTION")

        if any(x in call for x in (
            "unlink", "rmtree", "remove",
            "write_text", "write_bytes",
            "replace", "rename", "mkdir",
            "chmod", "chown"
        )):
            effects.add("FILESYSTEM_MUTATION")

        if any(x in call for x in (
            "requests.", "httpx.",
            "urlopen", "socket.",
            "urllib."
        )):
            effects.add("NETWORK_ACCESS")

        if any(x in call for x in (
            "terminate", "kill",
            "shutdown", "restart"
        )):
            effects.add("PROCESS_CONTROL")

        if any(x in call for x in (
            "eval", "exec", "import_module",
            "__import__"
        )):
            effects.add("DYNAMIC_EXECUTION")

    return sorted(effects)

SELECTED = {
    "backend/workstation/machine.py": "C1_RESOURCES",
    "backend/workstation/inventory.py": "C1_RESOURCES",
    "backend/workstation/agents.py": "C2_AGENTS",
    "adapters/pilot_router_v16.py": "C2_AGENTS",
}

def main():
    check(
        "disk_reserve",
        shutil.disk_usage(SYNC).free
            > RESERVE + LIMIT
    )

    n19 = load(
        ROOT / "REPORTS" / "NATIVE19.json"
    )

    n20 = load(
        ROOT / "REPORTS" / "NATIVE20.json"
    )

    check(
        "native19_acquired",
        n19["status"] == "PASS"
    )

    check(
        "native20_ab_acquired",
        n20["status"] == "PASS"
    )

    for name, item in n20["artifacts"].items():
        path = SYNC / item["path"]

        check(
            "native20_integrity_" + name,
            sha(path.read_bytes())
                == item["sha256"]
        )

    local = load(
        CP / "NATIVE19_LOCAL_SOURCES.json"
    )

    historical = load(
        CP / "NATIVE19_HISTORICAL_INVENTORY.json"
    )

    dossiers = load(
        CP / "NATIVE20_FUNCTIONAL_DOSSIERS.json"
    )

    runtime = load(
        CP / "NATIVE19_RUNTIME_MATRIX.json"
    )

    repo = Path(
        n19["runtime_repository"]
    )

    head = git(
        repo, "rev-parse", "HEAD"
    )

    worktree = git(
        repo, "status", "--porcelain=v1",
        "-z", "--untracked-files=normal"
    )

    before = snapshot_sources(local)

    check(
        "runtime_matches_native19",
        all(
            before[row["path"]]
                == row["sha256"]
            for row in local
        )
    )

    hist_index = {
        row["git_blob"]: row
        for row in historical["python_blobs"]
    }

    local_index = {
        row["path"]: row
        for row in local
    }

    selected_dossiers = defaultdict(list)

    for d in dossiers:
        for path in d["historical_paths"]:
            for suffix, block in SELECTED.items():
                if path.endswith("/" + suffix):
                    selected_dossiers[path].append(d)

    check(
        "all_target_modules_identified",
        all(
            any(
                p.endswith("/" + suffix)
                for p in selected_dossiers
            )
            for suffix in SELECTED
        )
    )

    manifest = []
    total_bytes = 0

    # Conserver toutes les variantes historiques.
    # Ne pas choisir arbitrairement la plus longue
    # ou la plus recente.

    for path, group in sorted(
        selected_dossiers.items()
    ):
        block = next(
            label
            for suffix, label in SELECTED.items()
            if path.endswith("/" + suffix)
        )

        variants = defaultdict(set)

        for d in group:
            for origin in d["provenances"]:
                if path in origin["paths"]:
                    variants[
                        origin["blob"]
                    ].add(d["id"])

        for oid, ids in sorted(variants.items()):
            data = git(
                repo, "cat-file", "blob", oid
            )

            check(
                "historical_blob_" + oid[:12],
                sha(data)
                    == hist_index[oid]["sha256"]
            )

            tree = ast.parse(
                data, filename=path
            )

            compile(
                data,
                path,
                "exec",
                dont_inherit=True
            )

            functions = extract_functions(tree)

            hashes = {
                x["ast_sha256"]
                for x in functions
            }

            represented = [
                d for d in group
                if d["id"] in ids
            ]

            check(
                "variant_functions_" + oid[:12],
                all(
                    d["historical_ast_sha256"]
                        in hashes
                    for d in represented
                )
            )

            relative = Path(path).relative_to(
                n19["runtime_prefix"]
            )

            target = (
                DEST / block / oid / relative
            )

            total_bytes += len(data)

            if total_bytes > LIMIT:
                raise RuntimeError(
                    "RESTORATION_OUTPUT_LIMIT"
                )

            save(target, data)

            check(
                "restored_source_exact_" + oid[:12],
                target.read_bytes() == data
            )

            local_row = local_index.get(
                relative.as_posix()
            )

            local_hashes = {
                x["ast_sha256"]
                for x in (
                    local_row["functions"]
                    if local_row else []
                )
            }

            manifest.append({
                "block": block,
                "historical_path": path,
                "git_blob": oid,
                "source_sha256": sha(data),
                "restored_path": str(
                    target.relative_to(SYNC)
                ),
                "historical_refs":
                    hist_index[oid]["historical_refs"],
                "dossier_ids": sorted(ids),
                "functions": functions,
                "imports": extract_imports(tree),
                "static_effect_indicators":
                    classify_effects(tree),
                "exact_local_functions": sum(
                    x["ast_sha256"] in local_hashes
                    for x in functions
                ),
                "local_destination_exists":
                    local_row is not None,
                "compilation": "PASS",
                "import_execution": "NOT_PERFORMED",
                "native_owner": "UNRESOLVED",
                "native_integration": "OPEN",
                "automatic_activation": False,
            })

    covered = {
        d["id"]
        for group in selected_dossiers.values()
        for d in group
    }

    recovered = {
        identity
        for row in manifest
        for identity in row["dossier_ids"]
    }

    check(
        "all_selected_dossiers_recovered",
        covered == recovered
    )

    # Resolution statique des imports.
    # Les modules externes et dynamiques restent ouverts.

    module_index = defaultdict(list)

    for row in local:
        parts = Path(
            row["path"]
        ).with_suffix("").parts

        module_index[
            ".".join(parts)
        ].append(row["path"])

    dependencies = []

    for row in manifest:
        for imp in row["imports"]:
            name = imp["module"]

            matches = [
                p
                for module, paths
                in module_index.items()
                if name and (
                    module == name
                    or module.endswith("." + name)
                )
                for p in paths
            ]

            root_name = name.split(".")[0]

            if imp["level"]:
                state = "RELATIVE_IMPORT_REVIEW"

            elif root_name in getattr(
                sys, "stdlib_module_names", set()
            ):
                state = "STDLIB_DECLARED"

            elif len(matches) == 1:
                state = "LOCAL_CANDIDATE"

            elif len(matches) > 1:
                state = "AMBIGUOUS_LOCAL_CANDIDATES"

            else:
                state = "EXTERNAL_OR_UNRESOLVED"

            dependencies.append({
                "blob": row["git_blob"],
                "source": row["historical_path"],
                "import": imp,
                "state": state,
                "local_candidates": matches,
                "resolved_at_runtime": False,
            })

    # Rechercher les proprietaires deja enregistres.
    # Les noms ne constituent que des pistes.

    owner_candidates = []

    for block, terms in {
        "C1_RESOURCES": (
            "resource", "ressource",
            "machine", "quota", "inventaire"
        ),
        "C2_AGENTS": (
            "agent", "session",
            "model", "modele", "rout"
        ),
    }.items():

        operations = [
            op for op in runtime["operations"]
            if any(
                term in op["operation"].lower()
                for term in terms
            )
        ]

        owner_candidates.append({
            "block": block,
            "registered_operation_candidates":
                operations,
            "owner_resolution": "OPEN",
            "authority": "NONE",
        })

    save_json(
        DEST / "MANIFEST.json",
        manifest
    )

    save_json(
        DEST / "DEPENDENCIES.json",
        dependencies
    )

    save_json(
        DEST / "NATIVE_OWNER_CANDIDATES.json",
        owner_candidates
    )

    check(
        "all_restored_modules_compile",
        all(
            row["compilation"] == "PASS"
            for row in manifest
        )
    )

    check(
        "runtime_sources_unchanged",
        snapshot_sources(local) == before
    )

    check(
        "runtime_head_unchanged",
        git(
            repo, "rev-parse", "HEAD"
        ) == head
    )

    check(
        "runtime_worktree_unchanged",
        git(
            repo, "status", "--porcelain=v1",
            "-z", "--untracked-files=normal"
        ) == worktree
    )

    report["metrics"] = {
        "target_source_units":
            len(selected_dossiers),
        "historical_module_variants":
            len(manifest),
        "unique_dossiers_recovered":
            len(recovered),
        "restored_module_bytes":
            total_bytes,
        "function_occurrences_in_modules":
            sum(
                len(row["functions"])
                for row in manifest
            ),
        "dependencies":
            dict(Counter(
                x["state"]
                for x in dependencies
            )),
        "canonical_operations":
            len(runtime["operations"]),
        "native_producers":
            len(runtime["producers"]),
        "active_runtime_modules_installed": 0,
    }

    report["frontiers"] = {
        "whole_module_source_recovery":
            "VERIFIED",
        "source_compilation":
            "VERIFIED",
        "historical_variant_selection":
            "OPEN",
        "runtime_dependency_resolution":
            "OPEN",
        "native_owner_resolution":
            "OPEN",
        "functional_equivalence":
            "OPEN",
        "native_activation":
            "NOT_PERFORMED",
    }

    report["status"] = "PASS"

    for owner in owner_candidates:
        print(
            "OWNER_CANDIDATES",
            owner["block"],
            [
                x["operation"]
                for x in owner[
                    "registered_operation_candidates"
                ]
            ]
        )

    for row in manifest:
        print(
            "RESTORED_MODULE",
            row["block"],
            row["historical_path"],
            row["git_blob"][:12],
            "FUNCTIONS", len(row["functions"]),
            "DOSSIERS", len(row["dossier_ids"]),
            "EFFECTS", row[
                "static_effect_indicators"
            ]
        )

except_marker = None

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

    dest = ROOT / "REPORTS" / "NATIVE20CD.json"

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

    print("RUNTIME_MUTATION=FALSE")
    print("NATIVE_INTEGRATION=OPEN")
    print("RELEASE=HOLD")

sys.exit(
    0 if report["status"] == "PASS" else 1
)
