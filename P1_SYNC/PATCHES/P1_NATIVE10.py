import ast
import hashlib
import json
import shutil
import sys
from pathlib import Path

ROOT = (
    Path.home()
    / "OBSIDIA_CONSOLIDATION_P1_TMP"
    / "assembly"
    / "g1_g2_runtime_v1"
)

SYNC = Path(__file__).resolve().parents[2]

REPORT = (
    SYNC / "P1_SYNC" / "REPORTS"
    / "NATIVE10.json"
)

CONTRACTS = (
    SYNC / "P1_SYNC" / "CHECKPOINTS"
    / "NATIVE10_CONTRACTS.json"
)

TARGETS = {
    "TRANSLATOR": [
        "obsidia_domain_translator_v0.py"
    ],
    "UDIP": [
        "obsidia_udip_contract_v1.py",
        "obsidia_udip_composition_v1.py"
    ],
    "OBSIDURE": [
        "obsidia_p1_engineering_projects_v1.py"
    ],
    "RESOURCES": [
        "obsidia_p1_resources_v1.py",
        "obsidia_product_structural_optimization_v1.py"
    ],
    "REUNIFICATION": [
        "obsidia_p1_functional_reunification_v1.py"
    ],
    "SCHEDULER": [
        "obsidia_p1_scheduler_v1.py"
    ],
    "COMPOSITION": [
        "obsidia_p1_unified_chains_v1.py",
        "obsidia_p1_complex_composition_v1.py",
        "obsidia_p1_longitudinal_v1.py"
    ],
    "CANONICAL": [
        "obsidia_p1_canonical_runtime_v1.py",
        "obsidia_p1_client_service_v1.py"
    ],
    "CODEX3": [
        "apps/p1_governance_console/adapters/"
        "codex3_convergence.py"
    ]
}

SKIP = {
    ".git", "__pycache__", ".venv", "venv",
    "node_modules", ".pytest_cache"
}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

def inspect(path, family):
    raw = path.read_bytes()
    source = raw.decode("utf-8-sig")
    tree = ast.parse(source)

    functions = []
    imports = []
    calls = set()

    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            imports.extend(x.name for x in n.names)

        elif isinstance(n, ast.ImportFrom):
            imports.append(
                "." * n.level + (n.module or "")
            )

        elif isinstance(n, ast.Call):
            calls.add(ast.unparse(n.func))

    for n in tree.body:
        if isinstance(
            n, (ast.FunctionDef, ast.AsyncFunctionDef)
        ):
            functions.append({
                "name": n.name,
                "signature": ast.unparse(n.args),
                "line": n.lineno,
                "source": ast.get_source_segment(
                    source, n
                )
            })

        elif isinstance(n, ast.ClassDef):
            for m in n.body:
                if isinstance(
                    m,
                    (ast.FunctionDef, ast.AsyncFunctionDef)
                ):
                    functions.append({
                        "name": n.name + "." + m.name,
                        "signature": ast.unparse(m.args),
                        "line": m.lineno,
                        "source": ast.get_source_segment(
                            source, m
                        )
                    })

    return {
        "family": family,
        "path": path.relative_to(ROOT).as_posix(),
        "sha256": sha(raw),
        "bytes": len(raw),
        "imports": sorted(set(imports)),
        "calls": sorted(calls),
        "functions": functions
    }

def main():
    if not ROOT.is_dir():
        raise RuntimeError("RUNTIME_NOT_FOUND")

    if shutil.disk_usage(ROOT).free < 3 * 1024**3:
        raise RuntimeError("DISK_RESERVE")

    sys.path.insert(0, str(ROOT))

    import obsidia_p1_canonical_runtime_v1
    import obsidia_p1_client_service_v1 as C

    import os

    index = {}

    for directory, dirs, names in os.walk(ROOT):
        dirs[:] = [
            d for d in dirs if d not in SKIP
        ]

        for name in names:
            if name.endswith(".py"):
                p = Path(directory) / name
                index.setdefault(name, []).append(p)

    files = []
    missing = []
    alternatives = []

    for family, names in TARGETS.items():
        for name in names:
            direct = ROOT / name

            if direct.is_file():
                files.append(inspect(direct, family))
                continue

            candidates = index.get(
                Path(name).name, []
            )

            if len(candidates) == 1:
                files.append(
                    inspect(candidates[0], family)
                )
            elif candidates:
                alternatives.append({
                    "family": family,
                    "requested": name,
                    "candidates": [
                        p.relative_to(ROOT).as_posix()
                        for p in candidates
                    ]
                })
            else:
                missing.append({
                    "family": family,
                    "requested": name
                })

    operations = []

    for name, contract in sorted(
        C.OPERATIONS.items()
    ):
        f, right, required, optional = contract

        operations.append({
            "operation": name,
            "module": f.__module__,
            "function": f.__qualname__,
            "right": right,
            "required": list(required),
            "optional": list(optional)
        })

    graph = []

    for producer in files:
        module = Path(producer["path"]).stem

        for consumer in files:
            if producer is consumer:
                continue

            if any(
                module == imp.split(".")[-1]
                for imp in consumer["imports"]
            ):
                graph.append({
                    "producer": producer["path"],
                    "consumer": consumer["path"],
                    "relation": "STATIC_IMPORT"
                })

    unchanged = all(
        sha((ROOT / f["path"]).read_bytes())
        == f["sha256"]
        for f in files
    )

    if not unchanged:
        raise RuntimeError("SOURCE_CHANGED_DURING_SCAN")

    contracts = {
        "schema": "p1/native10/contracts/1",
        "files": files,
        "operations": operations,
        "relations": graph,
        "missing_at_requested_paths": missing,
        "ambiguous_candidates": alternatives
    }

    encoded = json.dumps(
        contracts, ensure_ascii=False
    ).encode("utf-8")

    if len(encoded) > 16 * 1024**2:
        raise RuntimeError("CONTRACT_EXPORT_LIMIT")

    write(CONTRACTS, contracts)

    report = {
        "status": "INVENTORY_COMPLETE",
        "release": "HOLD",
        "families": {
            family: {
                "files": sum(
                    f["family"] == family
                    for f in files
                ),
                "functions": sum(
                    len(f["functions"])
                    for f in files
                    if f["family"] == family
                )
            }
            for family in TARGETS
        },
        "files": len(files),
        "functions": sum(
            len(f["functions"]) for f in files
        ),
        "registered_operations": len(operations),
        "static_relations": len(graph),
        "missing": missing,
        "ambiguous": alternatives,
        "source_unchanged": unchanged,
        "runtime_installation": False,
        "functional_qualification": "NOT_RUN",
        "contracts_sha256": sha(
            CONTRACTS.read_bytes()
        )
    }

    write(REPORT, report)
    print(json.dumps(report, ensure_ascii=False))

if __name__ == "__main__":
    main()
