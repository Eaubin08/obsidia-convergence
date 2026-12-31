import ast
import sys
import os
import json
import hashlib
import shutil
import subprocess
from pathlib import Path
from collections import defaultdict, Counter
from datetime import datetime, timezone

R = Path(sys.argv[1]).resolve()
S = Path(sys.argv[2]).resolve()
SYNC = S / "P1_SYNC"
PRE = SYNC / "CONVERGENCE_01"
OUT = SYNC / "CONVERGENCE_02"

RESERVE = 3 * 1024**3
BUDGET = 128 * 1024**2

checks = []
manifest = []
written = 0

def ck(name, ok):
    checks.append({
        "name": name,
        "pass": bool(ok)
    })
    print("PASS" if ok else "FAIL", name)
    if not ok:
        raise RuntimeError(name)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def load(path):
    return json.loads(
        path.read_text(encoding="utf-8-sig")
    )

def git(repo, *args):
    result = subprocess.run(
        [
            "git", "-c", "core.fsmonitor=false",
            "-C", str(repo), *args
        ],
        capture_output=True,
        timeout=120,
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

def save(name, value):
    global written

    raw = json.dumps(
        value,
        ensure_ascii=False,
        indent=2
    ).encode("utf-8")

    ck(
        "BUDGET_" + name,
        written + len(raw) <= BUDGET
    )

    ck(
        "RESERVE_" + name,
        shutil.disk_usage(OUT).free
        > RESERVE + len(raw)
    )

    path = OUT / name
    tmp = path.with_suffix(".tmp")

    tmp.write_bytes(raw)
    tmp.replace(path)

    written += len(raw)

    manifest.append({
        "file": name,
        "bytes": len(raw),
        "sha256": sha(raw)
    })

def text(raw):
    return raw.decode("utf-8-sig", "replace")

def ast_hash(node):
    return sha(
        ast.dump(
            node,
            include_attributes=False
        ).encode("utf-8")
    )

ck("RUNTIME_PRESENT", R.is_dir())
ck("PREVIOUS_INDEX_PRESENT", PRE.is_dir())
ck("OUTPUT_ABSENT", not OUT.exists())

ck(
    "DISK_RESERVE",
    shutil.disk_usage(S).free > RESERVE + BUDGET
)

head = text(
    git(S, "rev-parse", "HEAD")
).strip()

ck(
    "CONVERGENCE01_BASELINE",
    head.startswith("6fef853")
)

previous = load(
    PRE / "00_CONVERGENCE_REPORT.json"
)

ck(
    "PREVIOUS_INDEX_COMPLETE",
    previous["status"] == "INDEX_COMPLETE"
)

for row in previous["manifest"]:
    path = PRE / row["file"]

    ck(
        "MANIFEST_" + row["file"],
        path.is_file()
        and sha(path.read_bytes()) == row["sha256"]
    )

native = load(PRE / "01_NATIVE_SOURCES.json")
operations = load(PRE / "02_CANONICAL_OPERATIONS.json")
historical = load(PRE / "03_HISTORICAL_DOCUMENTS.json")
constitution = load(PRE / "04_CONSTITUTIONAL_INDEX.json")
qualifications = load(PRE / "05_QUALIFICATION_INDEX.json")
chains = load(PRE / "07_CROSS_FUNCTIONAL_CHAINS.json")

ck("SOURCES_701", len(native["sources"]) == 701)
ck("FUNCTIONS_8860", len(native["functions"]) == 8860)
ck("OPERATIONS_155", len(operations) == 155)

runtime_repo = Path(
    text(
        git(R, "rev-parse", "--show-toplevel")
    ).strip()
)

before_head = git(runtime_repo, "rev-parse", "HEAD")

before_status = git(
    runtime_repo,
    "status", "--porcelain=v1", "-z"
)

for row in native["sources"]:
    path = R / row["path"]

    if not path.is_file():
        raise RuntimeError(
            "SOURCE_MISSING:" + row["path"]
        )

    if sha(path.read_bytes()) != row["sha256"]:
        raise RuntimeError(
            "SOURCE_CHANGED:" + row["path"]
        )

ck("ALL_INDEXED_SOURCE_HASHES", True)

OUT.mkdir()

# =====================================================
# 1. HISTORICAL STRUCTURAL ENGINES
# =====================================================

TARGETS = {
    "obsidia_product_constitutional_convergence_v1.py":
        "CONSTITUTIONAL_CONVERGENCE",

    "obsidia_p1_structural_obligations_v1.py":
        "STRUCTURAL_OBLIGATIONS",

    "obsidia_p1_unified_chains_v1.py":
        "UNIFIED_CHAINS",

    "obsidia_p1_functional_matrix_v1.py":
        "FUNCTIONAL_MATRIX",

    "obsidia_p1_native_reunification_v1.py":
        "NATIVE_REUNIFICATION",

    "obsidia_p1_joint_qualification_v1.py":
        "JOINT_QUALIFICATION",

    "obsidia_p1_chain_organs_v1.py":
        "CHAIN_ORGANS"
}

print("\n=== 1. STRUCTURAL ENGINE CONTRACTS ===")

engines = []
missing = []
declarations = []
explicit_refs = []

def literal_value(node):
    try:
        value = ast.literal_eval(node)

        # JSON-compatible values only.
        json.dumps(value, allow_nan=False)

        return True, value

    except Exception:
        return False, None

def references(value, prefix=()):
    if isinstance(value, dict):
        for key, child in value.items():
            yield from references(
                child,
                prefix + (str(key),)
            )

    elif isinstance(value, (list, tuple)):
        for i, child in enumerate(value):
            yield from references(
                child,
                prefix + (str(i),)
            )

    elif isinstance(value, str):
        yield prefix, value

for filename, role in TARGETS.items():

    matches = [
        row for row in native["sources"]
        if Path(row["path"]).name == filename
    ]

    if not matches:
        missing.append({
            "filename": filename,
            "role": role,
            "status": "NOT_FOUND_IN_LOCAL_INDEX"
        })
        continue

    for row in matches:
        path = R / row["path"]
        source = text(path.read_bytes())
        tree = ast.parse(source)

        engine = {
            "role": role,
            "path": row["path"],
            "sha256": row["sha256"],
            "functions": [],
            "imports": [],
            "declarations": [],
            "dynamic_declarations": [],
            "source": source
        }

        for node in tree.body:

            if isinstance(
                node, (ast.Import, ast.ImportFrom)
            ):
                engine["imports"].append({
                    "line": node.lineno,
                    "expression": ast.unparse(node)
                })

            elif isinstance(
                node,
                (ast.FunctionDef, ast.AsyncFunctionDef)
            ):
                engine["functions"].append({
                    "name": node.name,
                    "line": node.lineno,
                    "signature": ast.unparse(node.args),
                    "ast_sha256": ast_hash(node),
                    "source": ast.get_source_segment(
                        source, node
                    ),
                    "calls": sorted({
                        ast.unparse(x.func)
                        for x in ast.walk(node)
                        if isinstance(x, ast.Call)
                    })
                })

            elif isinstance(
                node, (ast.Assign, ast.AnnAssign)
            ):
                if isinstance(node, ast.Assign):
                    names = [
                        x.id for x in node.targets
                        if isinstance(x, ast.Name)
                    ]
                else:
                    names = (
                        [node.target.id]
                        if isinstance(node.target, ast.Name)
                        else []
                    )

                if node.value is None:
                    continue

                ok, value = literal_value(node.value)

                for name in names:
                    record = {
                        "engine": role,
                        "path": row["path"],
                        "name": name,
                        "line": node.lineno,
                        "ast_sha256": ast_hash(node)
                    }

                    if ok:
                        record["value"] = value

                        engine["declarations"].append(record)
                        declarations.append(record)

                        for location, ref in references(value):
                            explicit_refs.append({
                                "engine": role,
                                "path": row["path"],
                                "declaration": name,
                                "location": list(location),
                                "value": ref
                            })

                    else:
                        record["expression"] = ast.unparse(
                            node.value
                        )

                        engine[
                            "dynamic_declarations"
                        ].append(record)

        engines.append(engine)

        print(
            role,
            "| FUNCTIONS=", len(engine["functions"]),
            "| DECLARATIONS=", len(engine["declarations"]),
            "| DYNAMIC=", len(engine["dynamic_declarations"])
        )

save(
    "01_STRUCTURAL_ENGINES.json",
    {
        "engines": engines,
        "missing": missing,
        "execution_performed": False,
        "source_preservation": True
    }
)

# =====================================================
# 2. EXACT CONSTITUTIONAL DOCUMENT CONTENT
# =====================================================

print("\n=== 2. CONSTITUTIONAL SOURCE RECOVERY ===")

documents = []
document_errors = []

allowed_repos = {
    str(runtime_repo.resolve()),
    str(S.resolve())
}

for row in constitution["documents"]:

    try:
        repo = Path(row["repository"]).resolve()

        if str(repo) not in allowed_repos:
            raise RuntimeError(
                "UNEXPECTED_REPOSITORY"
            )

        raw = git(
            repo,
            "cat-file", "blob", row["blob"]
        )

        if sha(raw) != row["sha256"]:
            raise RuntimeError(
                "CONSTITUTIONAL_HASH_MISMATCH"
            )

        content = text(raw)
        lines = content.splitlines()

        candidates = []

        for candidate in row["candidate_entries"]:
            n = candidate["line"]

            if not 1 <= n <= len(lines):
                raise RuntimeError(
                    "INVALID_SOURCE_LINE"
                )

            line = lines[n - 1]

            if sha(line.encode("utf-8")) != (
                candidate["line_sha256"]
            ):
                raise RuntimeError(
                    "SOURCE_LINE_HASH_MISMATCH"
                )

            candidates.append({
                **candidate,
                "source_line": line
            })

        documents.append({
            "repository": str(repo),
            "path": row["path"],
            "commit": row["commit"],
            "blob": row["blob"],
            "sha256": row["sha256"],
            "content": content,
            "candidate_entries": candidates,
            "ratification": "NOT_INFERRED"
        })

    except Exception as exc:
        document_errors.append({
            "path": row["path"],
            "blob": row["blob"],
            "error": str(exc)
        })

save(
    "02_CONSTITUTIONAL_SOURCE_CONTENT.json",
    {
        "documents": documents,
        "errors": document_errors,
        "versions_merged": False,
        "ratification_inferred": False
    }
)

# =====================================================
# 3. EXACT REFERENCES AND NATIVE CONSUMERS
# =====================================================

print("\n=== 3. EXACT REFERENCE CORRESPONDENCE ===")

by_operation = {
    row["operation"]: row
    for row in operations
}

by_function = defaultdict(list)
by_qualified = defaultdict(list)
by_path = defaultdict(list)

for row in native["functions"]:
    by_function[
        row["name"].split(".")[-1]
    ].append(row)

    module = row["path"].removesuffix(".py").replace(
        "/", "."
    )

    by_qualified[
        module + "." + row["name"]
    ].append(row)

    by_path[row["path"]].append(row)

links = []
ambiguous = []
unresolved = []

def compact_function(row):
    return {
        "path": row["path"],
        "name": row["name"],
        "line": row["line"],
        "ast_sha256": row["ast_sha256"]
    }

for ref in explicit_refs:

    value = ref["value"]

    if value in by_operation:
        links.append({
            "source": ref,
            "relation": "EXACT_CANONICAL_OPERATION_REFERENCE",
            "target": by_operation[value],
            "semantic_equivalence": "NOT_INFERRED"
        })

    elif value in by_qualified:
        links.append({
            "source": ref,
            "relation": "EXACT_QUALIFIED_FUNCTION_REFERENCE",
            "targets": [
                compact_function(x)
                for x in by_qualified[value]
            ],
            "semantic_equivalence": "NOT_INFERRED"
        })

    elif value.replace("\\", "/") in by_path:
        links.append({
            "source": ref,
            "relation": "EXACT_SOURCE_PATH_REFERENCE",
            "target": value.replace("\\", "/"),
            "semantic_equivalence": "NOT_INFERRED"
        })

    elif value in by_function:
        ambiguous.append({
            "source": ref,
            "relation": "UNQUALIFIED_FUNCTION_NAME",
            "targets": [
                compact_function(x)
                for x in by_function[value]
            ]
        })

    else:
        unresolved.append(ref)

save(
    "03_EXPLICIT_STRUCTURAL_REFERENCES.json",
    {
        "exact_links": links,
        "ambiguous_links": ambiguous,
        "unresolved_literal_values": unresolved,
        "unresolved_means_missing": False
    }
)

# =====================================================
# 4. CANONICAL HANDLER SOURCE AND STATIC DEPENDENCIES
# =====================================================

print("\n=== 4. CANONICAL CONSUMER DEPENDENCIES ===")

handlers = []
handler_errors = []

def imports_of(tree):
    aliases = {}

    for node in tree.body:

        if isinstance(node, ast.Import):
            for alias in node.names:
                key = alias.asname or alias.name.split(".")[0]
                aliases[key] = alias.name

        elif isinstance(node, ast.ImportFrom):
            module = "." * node.level + (node.module or "")

            for alias in node.names:
                aliases[alias.asname or alias.name] = (
                    module + "." + alias.name
                )

    return aliases

for op in operations:

    try:
        path = Path(op["source_file"]).resolve()

        relative = path.relative_to(R).as_posix()

        source = text(path.read_bytes())
        tree = ast.parse(source)

        candidates = [
            node for node in ast.walk(tree)
            if isinstance(
                node,
                (ast.FunctionDef, ast.AsyncFunctionDef)
            )
            and node.lineno == op["source_line"]
        ]

        # inspect.getsourcelines can start at a decorator.
        if not candidates:
            candidates = [
                node for node in ast.walk(tree)
                if isinstance(
                    node,
                    (ast.FunctionDef, ast.AsyncFunctionDef)
                )
                and node.decorator_list
                and min(
                    x.lineno for x in node.decorator_list
                ) == op["source_line"]
            ]

        if len(candidates) != 1:
            raise RuntimeError(
                "HANDLER_AST_NOT_UNIQUE"
            )

        node = candidates[0]
        aliases = imports_of(tree)

        calls = []

        for call in ast.walk(node):

            if not isinstance(call, ast.Call):
                continue

            expression = ast.unparse(call.func)
            parts = expression.split(".")
            root = parts[0]

            target = None
            resolution = "DYNAMIC_OR_UNRESOLVED"

            if root in aliases:
                target = ".".join(
                    [aliases[root], *parts[1:]]
                )

                resolution = "STATIC_IMPORT_EXPRESSION"

            elif len(parts) == 1:
                local = [
                    x for x in by_path[relative]
                    if x["name"] == expression
                ]

                if len(local) == 1:
                    target = compact_function(local[0])
                    resolution = "LOCAL_NAME_CANDIDATE"

            calls.append({
                "line": call.lineno,
                "expression": expression,
                "target": target,
                "resolution": resolution,
                "runtime_invocation_proven": False
            })

        handlers.append({
            "operation": op["operation"],
            "module": op["module"],
            "handler": op["handler"],
            "path": relative,
            "line": node.lineno,
            "ast_sha256": ast_hash(node),
            "contract": op["contract"],
            "source": ast.get_source_segment(
                source, node
            ),
            "calls": calls
        })

    except Exception as exc:
        handler_errors.append({
            "operation": op["operation"],
            "error": str(exc)
        })

save(
    "04_CANONICAL_CONSUMER_DEPENDENCIES.json",
    {
        "handlers": handlers,
        "errors": handler_errors,
        "analysis": "STATIC_AST",
        "dynamic_call_graph_complete": False
    }
)

# =====================================================
# 5. CONSTITUTIONAL IDENTIFIERS AND PROVENANCE
# =====================================================

print("\n=== 5. CONSTITUTIONAL CORRESPONDENCE ===")

identifiers = defaultdict(list)

for doc in documents:
    for row in doc["candidate_entries"]:
        for identifier in row["identifiers"]:
            identifiers[identifier.upper()].append({
                "path": doc["path"],
                "blob": doc["blob"],
                "line": row["line"],
                "source_line": row["source_line"]
            })

structural_records = defaultdict(list)

for ref in explicit_refs:
    value = ref["value"].upper()

    if value in identifiers:
        structural_records[value].append(ref)

obligations = []

for identifier, origins in sorted(
    identifiers.items()
):
    obligations.append({
        "identifier": identifier,
        "document_origins": origins,
        "engine_literal_references":
            structural_records[identifier],
        "identity_status":
            "CANDIDATE_IDENTIFIER",
        "normative_status": "NOT_ADJUDICATED",
        "implementation_coverage":
            "NOT_ESTABLISHED",
        "closure": False
    })

save(
    "05_CONSTITUTIONAL_CORRESPONDENCE.json",
    {
        "entries": obligations,
        "unique_candidate_identifiers": len(obligations),
        "identifiers_with_engine_references": sum(
            bool(x["engine_literal_references"])
            for x in obligations
        ),
        "constitutional_entries_105_reconciled": False,
        "historical_versions_preserved": True
    }
)

# =====================================================
# 6. EXISTING QUALIFICATIONS
# =====================================================

print("\n=== 6. QUALIFICATION CORRESPONDENCE ===")

evidence = []
evidence_errors = []

for row in qualifications["reports"]:

    try:
        path = (S / row["path"]).resolve()

        path.relative_to(S)

        raw = path.read_bytes()

        if sha(raw) != row["sha256"]:
            raise RuntimeError(
                "QUALIFICATION_HASH_CHANGED"
            )

        data = json.loads(text(raw))

        evidence.append({
            "path": row["path"],
            "sha256": row["sha256"],
            "status": data.get("status"),
            "metrics": data.get("metrics"),
            "frontiers": data.get("frontiers"),
            "checks": data.get("checks"),
            "functional_checks":
                data.get("functional_checks"),
            "installed_files":
                data.get("installed_files"),
            "historical_status_preserved": True,
            "independent_review_inferred": False,
            "replayed": False
        })

    except Exception as exc:
        evidence_errors.append({
            "path": row["path"],
            "error": str(exc)
        })

save(
    "06_QUALIFICATION_CORRESPONDENCE.json",
    {
        "reports": evidence,
        "errors": evidence_errors,
        "historical_campaigns_reexecuted": False
    }
)

# =====================================================
# 7. TRANSVERSAL REUNIFICATION DOSSIERS
# =====================================================

print("\n=== 7. TRANSVERSAL CHAIN DOSSIERS ===")

chain_roles = {
    "CHAIN-01": [
        "CONSTITUTIONAL_CONVERGENCE",
        "STRUCTURAL_OBLIGATIONS",
        "CHAIN_ORGANS"
    ],
    "CHAIN-02": [
        "STRUCTURAL_OBLIGATIONS",
        "FUNCTIONAL_MATRIX",
        "UNIFIED_CHAINS"
    ],
    "CHAIN-03": [
        "UNIFIED_CHAINS",
        "CHAIN_ORGANS",
        "NATIVE_REUNIFICATION"
    ],
    "CHAIN-04": [
        "JOINT_QUALIFICATION",
        "CONSTITUTIONAL_CONVERGENCE",
        "CHAIN_ORGANS"
    ],
    "CHAIN-05": [
        "NATIVE_REUNIFICATION",
        "UNIFIED_CHAINS",
        "JOINT_QUALIFICATION"
    ],
    "CHAIN-06": [
        "FUNCTIONAL_MATRIX",
        "NATIVE_REUNIFICATION",
        "UNIFIED_CHAINS"
    ]
}

handler_map = {
    row["operation"]: row
    for row in handlers
}

dossiers = []

for chain in chains:

    roles = chain_roles.get(chain["id"], [])

    selected = [
        x for x in engines
        if x["role"] in roles
    ]

    explicit = [
        x for x in links
        if x["source"]["engine"] in roles
        and x["relation"]
        == "EXACT_CANONICAL_OPERATION_REFERENCE"
    ]

    exact_operations = sorted({
        x["target"]["operation"]
        for x in explicit
    })

    candidates = chain["candidate_operations"]

    dossiers.append({
        "id": chain["id"],
        "name": chain["name"],
        "historical_engines": [
            {
                "role": x["role"],
                "path": x["path"],
                "sha256": x["sha256"]
            }
            for x in selected
        ],
        "exact_operation_references":
            exact_operations,
        "lexical_candidate_operations":
            candidates,
        "handlers_available": [
            name for name in candidates
            if name in handler_map
        ],
        "missing_engine_roles": sorted(
            set(roles)
            - {x["role"] for x in selected}
        ),
        "composition_status": "TO_ESTABLISH",
        "chain_execution_performed": False,
        "authority_granted": False
    })

save(
    "07_TRANSVERSAL_REUNIFICATION_DOSSIERS.json",
    {
        "chains": dossiers,
        "role_assignment":
            "PROPOSED_ENGINE_TO_CHAIN_MAPPING",
        "new_runtime_registry_created": False
    }
)

# =====================================================
# 8. PRESERVATION AND REPORT
# =====================================================

print("\n=== 8. PRESERVATION ===")

for row in native["sources"]:
    path = R / row["path"]

    if sha(path.read_bytes()) != row["sha256"]:
        raise RuntimeError(
            "SOURCE_MUTATION:" + row["path"]
        )

ck("ALL_701_SOURCES_PRESERVED", True)

ck(
    "RUNTIME_HEAD_PRESERVED",
    git(runtime_repo, "rev-parse", "HEAD")
    == before_head
)

ck(
    "RUNTIME_STATUS_PRESERVED",
    git(
        runtime_repo,
        "status", "--porcelain=v1", "-z"
    ) == before_status
)

ck(
    "CANONICAL_HANDLER_ACCOUNTING",
    len(handlers) + len(handler_errors) == 155
)

ck(
    "CONSTITUTIONAL_DOCUMENT_ACCOUNTING",
    len(documents) + len(document_errors)
    == len(constitution["documents"])
)

ck(
    "QUALIFICATION_REPORT_ACCOUNTING",
    len(evidence) + len(evidence_errors)
    == len(qualifications["reports"])
)

for row in manifest:
    ck(
        "OUTPUT_HASH_" + row["file"],
        sha(
            (OUT / row["file"]).read_bytes()
        ) == row["sha256"]
    )

metrics = {
    "structural_engine_roles_expected": len(TARGETS),
    "structural_engine_roles_found": len({
        x["role"] for x in engines
    }),
    "structural_engine_files": len(engines),
    "structural_engine_functions": sum(
        len(x["functions"]) for x in engines
    ),
    "literal_declarations": len(declarations),
    "dynamic_declarations": sum(
        len(x["dynamic_declarations"])
        for x in engines
    ),
    "explicit_literal_references": len(explicit_refs),
    "exact_structural_links": len(links),
    "ambiguous_name_links": len(ambiguous),
    "unresolved_literal_values": len(unresolved),
    "constitutional_documents_recovered":
        len(documents),
    "constitutional_document_errors":
        len(document_errors),
    "constitutional_candidate_identifiers":
        len(obligations),
    "identifiers_with_engine_references": sum(
        bool(x["engine_literal_references"])
        for x in obligations
    ),
    "canonical_handlers_indexed": len(handlers),
    "canonical_handler_errors": len(handler_errors),
    "static_call_expressions": sum(
        len(x["calls"]) for x in handlers
    ),
    "qualification_reports_recovered": len(evidence),
    "qualification_report_errors": len(evidence_errors),
    "transversal_dossiers": len(dossiers)
}

status = (
    "STRUCTURAL_DOSSIERS_READY"
    if (
        not missing
        and not document_errors
        and not handler_errors
        and not evidence_errors
    )
    else "STRUCTURAL_DOSSIERS_PARTIAL"
)

report = {
    "schema": "p1/convergence02/1",
    "status": status,
    "baseline": head,
    "created_at": datetime.now(
        timezone.utc
    ).isoformat(),
    "metrics": metrics,
    "checks": checks,
    "manifest": list(manifest),
    "frontiers": {
        "constitutional_normative_reconciliation":
            "OPEN",
        "constitutional_entries_105_coverage":
            "NOT_ESTABLISHED",
        "historical_engine_execution":
            "NOT_PERFORMED",
        "dynamic_dependency_graph":
            "NOT_ESTABLISHED",
        "cross_functional_runtime_composition":
            "OPEN",
        "independent_qualification":
            "NOT_ESTABLISHED"
    },
    "runtime_mutation": False,
    "kx108_mutation": False,
    "frontend_mutation": False,
    "historical_rebuild": False,
    "global_closure": False,
    "release": "HOLD"
}

save("00_CONVERGENCE_REPORT.json", report)

print("\n=== CONVERGENCE_02 RESULT ===")

print(json.dumps(metrics, indent=2))

print("\n=== CHAIN DOSSIERS ===")

for row in dossiers:
    print(
        row["id"],
        "| ENGINES=", len(row["historical_engines"]),
        "| EXACT_OPS=", len(
            row["exact_operation_references"]
        ),
        "| CANDIDATE_OPS=", len(
            row["lexical_candidate_operations"]
        )
    )

print("STATUS=", status)
print("CHECKS=", sum(x["pass"] for x in checks))
print("OUTPUT_BYTES=", written)
print("RUNTIME_MUTATION=FALSE")
print("KX108_MUTATION=FALSE")
print("RELEASE=HOLD")

sys.exit(
    0 if status == "STRUCTURAL_DOSSIERS_READY"
    else 2
)
