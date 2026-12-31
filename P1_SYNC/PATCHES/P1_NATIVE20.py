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

report = {
    "schema": "p1/native20/functional-reunification/1",
    "status": "HOLD",
    "checks": [],
    "runtime_mutation": False,
    "automatic_restoration": False,
    "closure_allowed": False,
    "execution_authorized": False,
    "release": "HOLD",
}

LIMIT = 128 * 1024**2
RESERVE = 3 * 1024**3
written = 0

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

def digest(value):
    return sha(json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":")
    ).encode("utf-8"))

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
        },
    )

    if p.returncode:
        raise RuntimeError(
            p.stderr.decode("utf-8", "replace")
        )

    return p.stdout

def save(name, value):
    global written

    data = json.dumps(
        value,
        ensure_ascii=False,
        indent=2,
        default=str,
        sort_keys=True,
    ).encode("utf-8")

    if written + len(data) > LIMIT:
        raise RuntimeError("OUTPUT_LIMIT")

    if shutil.disk_usage(SYNC).free - len(data) < RESERVE:
        raise RuntimeError("DISK_RESERVE")

    path = CP / name
    tmp = path.with_suffix(".tmp")

    tmp.write_bytes(data)
    os.replace(tmp, path)

    written += len(data)

    print("SAVED", name, len(data), sha(data))

    return {
        "path": str(path.relative_to(SYNC)),
        "sha256": sha(data),
        "bytes": len(data),
    }

def index_ast(data):
    tree = ast.parse(data)
    result = {}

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

            h = sha(ast.dump(
                node,
                include_attributes=False
            ).encode("utf-8"))

            result[(name, h)] = node

            self.stack.append(node.name)
            self.generic_visit(node)
            self.stack.pop()

        visit_AsyncFunctionDef = visit_FunctionDef

    Visitor().visit(tree)

    return tree, result

def body_hash(node):
    # Correspondance du corps uniquement.
    # Ne constitue pas une equivalence semantique.
    return sha(ast.dump(
        ast.Module(
            body=node.body,
            type_ignores=[]
        ),
        include_attributes=False
    ).encode("utf-8"))

def shape(node):
    return {
        "signature": ast.unparse(node.args),
        "async": isinstance(
            node, ast.AsyncFunctionDef
        ),
        "decorators": [
            ast.unparse(x)
            for x in node.decorator_list
        ],
        "returns": (
            ast.unparse(node.returns)
            if node.returns else None
        ),
        "calls": sorted({
            ast.unparse(x.func)
            for x in ast.walk(node)
            if isinstance(x, ast.Call)
        }),
        "raises": sorted({
            ast.unparse(x.exc)
            for x in ast.walk(node)
            if isinstance(x, ast.Raise)
            and x.exc is not None
        }),
        "return_expressions": sorted({
            ast.unparse(x.value)
            for x in ast.walk(node)
            if isinstance(x, ast.Return)
            and x.value is not None
        }),
        "body_sha256": body_hash(node),
    }

def compare(old, new):
    a = shape(old)
    b = shape(new)

    ac = set(a["calls"])
    bc = set(b["calls"])

    union = ac | bc

    similarity = (
        len(ac & bc) / len(union)
        if union else 1.0
    )

    return {
        "signature_equal":
            a["signature"] == b["signature"],
        "async_equal":
            a["async"] == b["async"],
        "decorators_equal":
            a["decorators"] == b["decorators"],
        "return_annotation_equal":
            a["returns"] == b["returns"],
        "body_equal":
            a["body_sha256"] == b["body_sha256"],
        "call_similarity": round(similarity, 4),
        "removed_calls": sorted(ac - bc),
        "added_calls": sorted(bc - ac),
        "removed_returns": sorted(
            set(a["return_expressions"])
            - set(b["return_expressions"])
        ),
        "added_returns": sorted(
            set(b["return_expressions"])
            - set(a["return_expressions"])
        ),
        "removed_raises": sorted(
            set(a["raises"]) - set(b["raises"])
        ),
        "added_raises": sorted(
            set(b["raises"]) - set(a["raises"])
        ),
    }

def family(path):
    p = path.lower()

    rules = [
        ("KX108_PROTECTED", (
            "kx108", "x108"
        )),
        ("AUTHORITY_SECURITY", (
            "authority", "security", "auth",
            "mandat", "proof", "guard",
            "permission", "identity"
        )),
        ("SCHEDULER_CONTINUITY", (
            "scheduler", "continuity",
            "lot05", "lot06", "transaction",
            "checkpoint", "rollback"
        )),
        ("TRANSLATOR_UDIP", (
            "translator", "udip", "domain",
            "composition", "business"
        )),
        ("PATRIMONY", (
            "heritage", "patrimoine",
            "inventory", "reunification"
        )),
        ("RESOURCES", (
            "resource", "quota", "machine",
            "allocation"
        )),
        ("AGENTS_ROUTING", (
            "agent", "router", "routing",
            "brody", "model"
        )),
        ("INTERFACE_TOOLING", (
            "console", "frontend", "ui_",
            "cli", "tooling"
        )),
    ]

    return [
        label for label, terms in rules
        if any(term in p for term in terms)
    ] or ["UNCLASSIFIED"]

def source_text(data, node):
    import tokenize
    import io

    encoding, _ = tokenize.detect_encoding(
        io.BytesIO(data).readline
    )

    text = data.decode(encoding)

    start = min(
        [node.lineno] +
        [x.lineno for x in node.decorator_list]
    )

    return "\n".join(
        text.splitlines()[
            start - 1:node.end_lineno
        ]
    )

def main():
    check(
        "disk_reserve",
        shutil.disk_usage(SYNC).free
            > RESERVE + LIMIT
    )

    n19 = load(
        ROOT / "REPORTS" / "NATIVE19.json"
    )

    check(
        "native19_acquired",
        n19["status"] == "PASS"
    )

    # Verifier toutes les matrices avant usage.

    for name, item in n19["artifacts"].items():
        path = SYNC / item["path"]

        check(
            "native19_integrity_" + name,
            path.is_file()
            and sha(path.read_bytes())
                == item["sha256"]
        )

    local = load(
        CP / "NATIVE19_LOCAL_SOURCES.json"
    )

    historical = load(
        CP / "NATIVE19_HISTORICAL_INVENTORY.json"
    )

    queue = load(
        CP / "NATIVE19_REVIEW_QUEUE.json"
    )

    runtime = load(
        CP / "NATIVE19_RUNTIME_MATRIX.json"
    )

    candidates = queue[
        "implementation_candidates"
    ]

    check(
        "review_queue_complete",
        len(candidates)
        == n19["metrics"]["review_candidates"]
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

    # Indexer les implementations locales exactes.

    local_nodes = {}
    local_by_name = defaultdict(list)
    local_by_body = defaultdict(list)
    local_by_hash = defaultdict(list)
    local_hashes = {}

    for row in local:
        path = T / row["path"]
        data = path.read_bytes()

        if sha(data) != row["sha256"]:
            raise RuntimeError(
                "LOCAL_SOURCE_CHANGED:" + row["path"]
            )

        local_hashes[row["path"]] = sha(data)

        if row["parse"] != "PASS":
            continue

        _, nodes = index_ast(data)

        for (name, h), node in nodes.items():
            key = (row["path"], name, h)

            local_nodes[key] = node

            local_by_name[
                name.split(".")[-1]
            ].append(key)

            local_by_body[
                body_hash(node)
            ].append(key)

            local_by_hash[h].append(key)

    check(
        "native19_local_sources_verified",
        len(local_hashes) == len(local)
    )

    # Deduplication par implementation AST,
    # identite fonctionnelle et signature.
    # Toutes les provenances sont conservees.

    groups = defaultdict(list)

    for row in candidates:
        key = (
            row["historical_function"],
            row["historical_ast_sha256"],
        )

        groups[key].append(row)

    check(
        "deduplication_no_occurrence_loss",
        sum(map(len, groups.values()))
            == len(candidates)
    )

    print("UNIQUE_IMPLEMENTATION_GROUPS", len(groups))

    hist_index = {
        row["git_blob"]: row
        for row in historical["python_blobs"]
    }

    registered = defaultdict(list)

    for op in runtime["operations"]:
        registered[
            op["handler"].split(".")[-1]
        ].append({
            "operation": op["operation"],
            "module": op["module"],
            "right": op["right"],
            "source": op["source"],
        })

    # Cache limite aux blobs effectivement examines.

    cache = {}
    cache_bytes = 0

    dossiers = []
    recovery = []
    counters = Counter()

    for index, ((name, h), rows) in enumerate(
        sorted(groups.items()), 1
    ):
        origin = rows[0]
        oid = origin["historical_blob"]

        if oid not in cache:
            data = git(
                repo, "cat-file", "blob", oid
            )

            check_hash = hist_index[oid]["sha256"]

            if sha(data) != check_hash:
                raise RuntimeError(
                    "HISTORICAL_BLOB_CHANGED:" + oid
                )

            if cache_bytes + len(data) > 32 * 1024**2:
                cache.clear()
                cache_bytes = 0

            tree, nodes = index_ast(data)

            cache[oid] = (data, tree, nodes)
            cache_bytes += len(data)

        data, tree, nodes = cache[oid]

        old = nodes.get((name, h))

        if old is None:
            raise RuntimeError(
                "HISTORICAL_FUNCTION_NOT_FOUND:"
                + oid + ":" + name
            )

        paths = sorted({
            p for row in rows
            for p in row["historical_paths"]
        })

        families = sorted({
            f for p in paths
            for f in family(p)
        })

        old_shape = shape(old)

        keys = set()

        # Recherche globale par corps identique,
        # nom terminal et candidats NATIVE19.

        keys.update(
            local_by_body.get(
                old_shape["body_sha256"], []
            )
        )

        keys.update(
            local_by_name.get(
                name.split(".")[-1], []
            )
        )

        for row in rows:
            for c in row["candidates"]:
                key = (
                    c["path"],
                    c["function"],
                    c["ast_sha256"],
                )

                if key in local_nodes:
                    keys.add(key)

        comparisons = []

        for key in sorted(keys):
            path, new_name, new_hash = key
            new = local_nodes[key]

            diff = compare(old, new)

            same_filename = any(
                Path(p).name == Path(path).name
                for p in paths
            )

            comparisons.append({
                "path": path,
                "function": new_name,
                "ast_sha256": new_hash,
                "same_filename": same_filename,
                "same_qualified_name":
                    new_name == name,
                **diff,
            })

        comparisons.sort(
            key=lambda c: (
                c["body_equal"],
                c["signature_equal"],
                c["same_filename"],
                c["same_qualified_name"],
                c["call_similarity"],
            ),
            reverse=True
        )

        exact = local_by_hash.get(h, [])

        equivalent_shape = [
            c for c in comparisons
            if c["body_equal"]
            and c["signature_equal"]
            and c["async_equal"]
            and c["decorators_equal"]
            and c["return_annotation_equal"]
        ]

        if exact:
            disposition = "EXACT_AST_PRESENT"

        elif equivalent_shape:
            disposition = (
                "RELOCATED_BODY_MATCH_REVIEW"
            )

        elif comparisons:
            disposition = (
                "EVOLVED_OR_HOMONYM_REVIEW"
            )

        else:
            disposition = (
                "ABSENT_DIRECT_IMPLEMENTATION"
            )

        protected = (
            "KX108_PROTECTED" in families
            or "AUTHORITY_SECURITY" in families
        )

        identity = digest({
            "function": name,
            "ast_sha256": h,
        })

        dossier = {
            "id": identity,
            "function": name,
            "historical_ast_sha256": h,
            "historical_paths": paths,
            "families": families,
            "occurrences": len(rows),
            "provenances": [
                {
                    "blob": row["historical_blob"],
                    "paths": row["historical_paths"],
                    "refs": hist_index[
                        row["historical_blob"]
                    ]["historical_refs"],
                    "native19_status":
                        row["status"],
                }
                for row in rows
            ],
            "historical_shape": old_shape,
            "disposition": disposition,
            "protected_review": protected,
            "candidate_count": len(comparisons),
            "candidates": comparisons[:12],
            "omitted_candidate_count":
                max(0, len(comparisons) - 12),
            "operation_name_candidates":
                registered.get(
                    name.split(".")[-1], []
                ),
            "semantic_equivalence":
                "NOT_ESTABLISHED",
            "functional_loss":
                "NOT_ESTABLISHED",
            "restoration_authorized": False,
        }

        dossiers.append(dossier)
        counters[disposition] += 1

        # Recuperation du code historique exact,
        # sans installation dans le runtime.

        if disposition != "EXACT_AST_PRESENT":
            recovery.append({
                "id": identity,
                "blob": oid,
                "source_file": hist_index[oid]["path"],
                "source_file_sha256": sha(data),
                "function": name,
                "ast_sha256": h,
                "source": source_text(data, old),
                "imports": hist_index[oid]["imports"],
                "families": families,
                "protected_review": protected,
                "destination": None,
                "installation": "NOT_PERFORMED",
            })

        if index % 100 == 0:
            print(
                "FUNCTIONAL_REVIEW",
                index, "/", len(groups)
            )

    check(
        "all_groups_discriminated",
        len(dossiers) == len(groups)
    )

    check(
        "all_provenances_preserved",
        sum(
            d["occurrences"]
            for d in dossiers
        ) == len(candidates)
    )

    check(
        "unique_dossier_identities",
        len({d["id"] for d in dossiers})
            == len(dossiers)
    )

    check(
        "no_automatic_restoration",
        all(
            not d["restoration_authorized"]
            for d in dossiers
        )
    )

    # Regrouper les fonctions par fichier historique.
    # Eviter la restauration fonction par fonction
    # quand plusieurs fonctions forment un moteur.

    units = defaultdict(list)

    for d in dossiers:
        for path in d["historical_paths"]:
            units[path].append(d["id"])

    families_index = defaultdict(set)

    for d in dossiers:
        for f in d["families"]:
            families_index[f].add(d["id"])

    priorities = {
        "KX108_PROTECTED": 0,
        "AUTHORITY_SECURITY": 1,
        "SCHEDULER_CONTINUITY": 2,
        "TRANSLATOR_UDIP": 3,
        "PATRIMONY": 4,
        "RESOURCES": 5,
        "AGENTS_ROUTING": 6,
        "INTERFACE_TOOLING": 7,
        "UNCLASSIFIED": 8,
    }

    def rank(d):
        return (
            min(
                priorities.get(f, 9)
                for f in d["families"]
            ),
            0 if d["disposition"]
                == "ABSENT_DIRECT_IMPLEMENTATION"
                else 1,
            -d["occurrences"],
            d["id"],
        )

    dossiers.sort(key=rank)

    repair_plan = {
        "families": {
            k: sorted(v)
            for k, v in families_index.items()
        },
        "historical_source_units": [
            {
                "path": path,
                "dossier_ids": sorted(set(ids)),
                "families": family(path),
                "native_destination":
                    "REQUIRES_OWNER_RESOLUTION",
            }
            for path, ids in sorted(units.items())
        ],
        "priority_order": [
            d["id"] for d in dossiers
        ],
        "protected_dossiers": [
            d["id"] for d in dossiers
            if d["protected_review"]
        ],
        "confirmed_functional_losses": [],
        "confirmed_superseded": [],
        "restoration_performed": [],
        "open_native18_frontiers":
            queue["open_native18_frontiers"],
        "global_closure_allowed": False,
    }

    artifacts = {}

    artifacts["dossiers"] = save(
        "NATIVE20_FUNCTIONAL_DOSSIERS.json",
        dossiers
    )

    artifacts["recovery_sources"] = save(
        "NATIVE20_RECOVERY_SOURCES.json",
        recovery
    )

    artifacts["repair_plan"] = save(
        "NATIVE20_REPAIR_PLAN.json",
        repair_plan
    )

    # Rapport compact pour reprise dans le chat.
    # Conserve toutes les familles et les principaux
    # groupes sources, sans recopier tout le code.

    by_id = {
        d["id"]: d for d in dossiers
    }

    source_summary = []

    for path, ids in units.items():
        selected = [
            by_id[x] for x in sorted(set(ids))
        ]

        source_summary.append({
            "path": path,
            "families": family(path),
            "unique_dossiers": len(selected),
            "dispositions": dict(Counter(
                d["disposition"]
                for d in selected
            )),
            "functions": [
                d["function"] for d in selected
            ],
        })

    source_summary.sort(
        key=lambda x: (
            -x["unique_dossiers"],
            x["path"],
        )
    )

    summary = {
        "unique_groups": len(dossiers),
        "historical_occurrences": len(candidates),
        "dispositions": dict(counters),
        "source_units": len(units),
        "families": {
            k: len(v)
            for k, v in families_index.items()
        },
        "source_summary": source_summary,
        "absent_direct_functions": [
            {
                "id": d["id"],
                "function": d["function"],
                "paths": d["historical_paths"],
                "families": d["families"],
            }
            for d in dossiers
            if d["disposition"]
                == "ABSENT_DIRECT_IMPLEMENTATION"
        ],
        "semantic_qualification": "OPEN",
        "release": "HOLD",
    }

    artifacts["summary"] = save(
        "NATIVE20_COMPACT_REVIEW.json",
        summary
    )

    # Verifier que le runtime n'a pas ete modifie.

    check(
        "runtime_sources_unchanged",
        all(
            sha((T / path).read_bytes()) == h
            for path, h in local_hashes.items()
        )
    )

    check(
        "runtime_head_unchanged",
        git(repo, "rev-parse", "HEAD") == head
    )

    check(
        "runtime_worktree_unchanged",
        git(
            repo, "status", "--porcelain=v1",
            "-z", "--untracked-files=normal"
        ) == worktree
    )

    report["metrics"] = {
        "input_occurrences": len(candidates),
        "unique_implementation_groups":
            len(dossiers),
        "duplicate_occurrences_consolidated":
            len(candidates) - len(dossiers),
        "dispositions": dict(counters),
        "historical_source_units": len(units),
        "recovered_source_functions":
            len(recovery),
        "protected_dossiers": sum(
            d["protected_review"]
            for d in dossiers
        ),
        "confirmed_functional_losses": 0,
        "restored_runtime_functions": 0,
        "canonical_operations":
            len(runtime["operations"]),
        "native_producers":
            len(runtime["producers"]),
    }

    report["artifacts"] = artifacts

    report["status"] = "PASS"

    report["disposition"] = (
        "FUNCTIONAL_DISCRIMINATION_COMPLETE"
        "_SEMANTIC_REVIEW_PENDING"
    )

    report["frontiers"] = {
        "source_recovery": "COMPLETE_FOR_QUEUE",
        "semantic_equivalence": "OPEN",
        "native_owner_resolution": "OPEN",
        "functional_restoration": "OPEN",
        "global_patrimonial_completeness": "OPEN",
        "cross_registry_atomicity":
            "NOT_ESTABLISHED",
        "independent_qualification": "OPEN",
    }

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

    dest = ROOT / "REPORTS" / "NATIVE20.json"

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

    print("OUTPUT_BYTES=", written)
    print("RUNTIME_MUTATION=FALSE")
    print("FUNCTIONAL_RESTORATION=OPEN")
    print("RELEASE=HOLD")

sys.exit(
    0 if report["status"] == "PASS" else 1
)
