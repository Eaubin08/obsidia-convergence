import ast
import sys
import os
import json
import hashlib
import shutil
import tempfile
import subprocess
from pathlib import Path
from datetime import datetime, timezone

R = Path(sys.argv[1]).resolve()
S = Path(sys.argv[2]).resolve()
SYNC = S / "P1_SYNC"

RT = R / "obsidia_p1_canonical_runtime_v1.py"
PACKAGE = R / "p1_heritage_integration"
MODULE = PACKAGE / "native_constitutional_reconciliation.py"
REGISTRY = PACKAGE / "native_constitutional_evidence.json"

REPORT = SYNC / "REPORTS/CONVERGENCE04.json"
BACKUP = SYNC / "CHECKPOINTS/CONVERGENCE04_BEFORE.json"
DOSSIER = SYNC / "CHECKPOINTS/CONVERGENCE04_CONSTITUTION.json"

checks = []
functional = []
installed = {}

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False
    ).encode("utf-8")

def load(path):
    return json.loads(
        path.read_text(encoding="utf-8-sig")
    )

def ck(name, ok):
    checks.append({
        "name": name,
        "pass": bool(ok)
    })
    print("PASS" if ok else "FAIL", name)

    if not ok:
        raise RuntimeError(name)

def atomic(path, raw):
    fd, tmp = tempfile.mkstemp(
        prefix=".p1-convergence04-",
        dir=path.parent
    )

    try:
        with os.fdopen(fd, "wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())

        os.replace(tmp, path)

    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

def save(path, value):
    atomic(
        path,
        json.dumps(
            value,
            ensure_ascii=False,
            indent=2
        ).encode("utf-8")
    )

def run(code, timeout=300):
    return subprocess.run(
        [sys.executable, "-B", "-c", code],
        cwd=R,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        env={
            **os.environ,
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONIOENCODING": "utf-8"
        }
    )

ck("DISK_RESERVE",
   shutil.disk_usage(R).free > 3 * 1024**3 + 64 * 1024**2)

for path in (
    MODULE, REGISTRY, REPORT, BACKUP, DOSSIER
):
    ck("ABSENT_" + path.name, not path.exists())

head = subprocess.check_output(
    ["git", "-C", str(S), "rev-parse", "HEAD"],
    text=True
).strip()

ck("SYNC_BASELINE", head.startswith("6f4b457"))

previous = load(
    SYNC / "REPORTS/CONVERGENCE03.json"
)

ck("CONVERGENCE03_PASS", previous["status"] == "PASS")

native = load(
    SYNC / "CONVERGENCE_01/01_NATIVE_SOURCES.json"
)

fingerprints = {
    str((R / x["path"]).resolve()): x["sha256"]
    for x in native["sources"]
}

fingerprints.update(previous["installed_files"])

for path, digest in fingerprints.items():
    if sha(Path(path).read_bytes()) != digest:
        raise RuntimeError(
            "SOURCE_CHANGED:" + path
        )

ck("PREVIOUS_RUNTIME_PRESERVED", True)

# =====================================================
# 1. Recover the actual structured constitutional index.
# =====================================================

print("\n=== CONSTITUTIONAL SOURCE RECOVERY ===")

names = {
    "constitutional_reconciliation_v10.py",
    "constitutional_closure_v9.py",
    "constitutional_universe_v8.py",
    "constitutional_adapter.py",
    "build_p1_constitution_mapping_candidate.py",
    "obsidia_constitutional_jurisdiction_v1.py"
}

allowed_statuses = {
    "DOCUMENTED_ONLY",
    "CONTRACT_DEFINED",
    "IMPLEMENTED_NOT_CONNECTED",
    "CONNECTED_NOT_DEMONSTRATED",
    "FUNCTIONALLY_DEMONSTRATED",
    "FORMALLY_PROVEN",
    "EXTERNAL_DEPENDENCY",
    "CONSTITUENT_DECISION_REQUIRED"
}

sources = []
candidates = []
diagnostics = []

def inspect_value(value, origin, location="$", depth=0):
    if depth > 16:
        return

    if isinstance(value, list):

        if (
            len(value) == 105
            and all(isinstance(x, dict) for x in value)
        ):
            ids = [
                x.get("canonical_id")
                for x in value
            ]

            if (
                all(
                    isinstance(x, str) and x
                    for x in ids
                )
                and len(set(ids)) == 105
                and all(
                    isinstance(x.get("source_refs"), list)
                    and bool(x["source_refs"])
                    and x.get("status") in allowed_statuses
                    for x in value
                )
            ):
                candidates.append({
                    "origin": origin,
                    "location": location,
                    "entries": value,
                    "sha256": sha(canonical(value))
                })

            else:
                diagnostics.append({
                    "origin": origin,
                    "location": location,
                    "reason": "105_ROWS_SCHEMA_NOT_CONFIRMED",
                    "keys": sorted({
                        str(k)
                        for x in value
                        for k in x
                    })
                })

        for i, child in enumerate(value):
            if isinstance(child, (list, dict)):
                inspect_value(
                    child,
                    origin,
                    location + "/" + str(i),
                    depth + 1
                )

    elif isinstance(value, dict):

        for key, child in value.items():
            if isinstance(child, (list, dict)):
                inspect_value(
                    child,
                    origin,
                    location + "/" + str(key),
                    depth + 1
                )

# Existing constitutional Python sources only.
# Do not execute arbitrary historical module entry points.

for row in native["sources"]:

    path = R / row["path"]

    if path.name not in names:
        continue

    raw = path.read_bytes()
    source = raw.decode("utf-8-sig")
    tree = ast.parse(source)

    origin = {
        "path": row["path"],
        "sha256": sha(raw),
        "kind": "NATIVE_SOURCE"
    }

    declarations = []
    functions = []

    for node in tree.body:

        if isinstance(node, ast.FunctionDef):
            functions.append({
                "name": node.name,
                "signature": ast.unparse(node.args)
            })

        if isinstance(node, (ast.Assign, ast.AnnAssign)):

            if node.value is None:
                continue

            try:
                value = ast.literal_eval(node.value)

                # Only portable structured declarations.
                canonical(value)

            except Exception:
                continue

            declarations.append({
                "line": node.lineno,
                "target": ast.unparse(node).split("=")[0].strip()
            })

            inspect_value(
                value,
                origin,
                "line:" + str(node.lineno)
            )

    sources.append({
        **origin,
        "functions": functions,
        "declarations": declarations
    })

    print("SOURCE=", row["path"])

# Reuse recovered constitutional documents.
# JSON documents retain their exact historical contents.

documents = load(
    SYNC / "CONVERGENCE_02/02_CONSTITUTIONAL_SOURCE_CONTENT.json"
)

for row in documents["documents"]:

    if not row["path"].lower().endswith(".json"):
        continue

    try:
        value = json.loads(row["content"])
    except (ValueError, TypeError):
        continue

    inspect_value(
        value,
        {
            "path": row["path"],
            "blob": row["blob"],
            "commit": row["commit"],
            "sha256": row["sha256"],
            "kind": "HISTORICAL_DOCUMENT"
        }
    )

# Reuse constitutional structured artifacts already
# present beside the identified constitutional adapters.

directories = {
    (R / row["path"]).parent
    for row in sources
}

seen_files = set()

for directory in directories:

    for path in directory.glob("*.json"):

        if path in seen_files:
            continue

        seen_files.add(path)

        name = path.name.lower()

        if not any(
            x in name
            for x in (
                "constitution",
                "disposition",
                "evidence",
                "reconciliation"
            )
        ):
            continue

        if path.stat().st_size > 8 * 1024**2:
            continue

        raw = path.read_bytes()

        try:
            value = json.loads(raw.decode("utf-8-sig"))
        except (ValueError, UnicodeError):
            continue

        inspect_value(
            value,
            {
                "path": path.relative_to(R).as_posix(),
                "sha256": sha(raw),
                "kind": "NATIVE_STRUCTURED_ARTIFACT"
            }
        )

unique = {}

for row in candidates:

    digest = row["sha256"]

    if digest not in unique:
        unique[digest] = {
            "entries": row["entries"],
            "sha256": digest,
            "origins": []
        }

    unique[digest]["origins"].append({
        "origin": row["origin"],
        "location": row["location"]
    })


# FIX02: BUILD10 complementary constitutional matrices.
# Reconcile identity, preserve both complete records.

comparison = load(
    SYNC / "CHECKPOINTS/CONVERGENCE04_COMPARISON.json"
)

expected = {
    "CONSTITUTION_ARTICLE_NATIVE_MAPPING.json":
        "928d85ff1e54faa3a5506ffc77e52a8c458c1f29",
    "CONSTITUTION_COVERAGE_MATRIX.json":
        "696763b598c66a01a4a38e3da0a288c064cb8941"
}

recovered = {}

for item in unique.values():
    for provenance in item["origins"]:
        origin = provenance["origin"]
        name = Path(origin["path"]).name

        if name in expected:
            if origin.get("blob") != expected[name]:
                continue

            if origin.get("commit") != comparison["source_commit"]:
                continue

            recovered[name] = item

ck("BUILD10_SOURCE_PAIR", len(recovered) == 2)

mapping = recovered[
    "CONSTITUTION_ARTICLE_NATIVE_MAPPING.json"
]

coverage = recovered[
    "CONSTITUTION_COVERAGE_MATRIX.json"
]

ck(
    "RECOVERED_MAPPING_DIGEST",
    mapping["sha256"] == comparison["mapping_sha256"]
)

ck(
    "RECOVERED_COVERAGE_DIGEST",
    coverage["sha256"] == comparison["coverage_sha256"]
)

A = {
    row["canonical_id"]: row
    for row in mapping["entries"]
}

B = {
    row["canonical_id"]: row
    for row in coverage["entries"]
}

entries = comparison["entries"]

ck(
    "JOINED_DIGEST",
    sha(canonical(entries)) == comparison["joined_sha256"]
)

ck(
    "JOINED_IDENTITIES",
    len(entries) == 105
    and {row["canonical_id"] for row in entries}
        == set(A) == set(B)
)

for row in entries:
    identifier = row["canonical_id"]

    ck(
        "LOSSLESS_" + identifier,
        row["historical_native_mapping"] == A[identifier]
        and row["historical_coverage"] == B[identifier]
        and row["status"] == A[identifier]["status"]
        and row["status"] == B[identifier]["status"]
        and row["source_refs"] == A[identifier]["source_refs"]
        and row["source_refs"] == B[identifier]["source_refs"]
    )

merged = {
    "entries": entries,
    "sha256": sha(canonical(entries)),
    "origins": mapping["origins"] + coverage["origins"]
}

unique = {merged["sha256"]: merged}

print("CONSTITUTIONAL_SOURCE_FILES=", len(sources))
print("STRUCTURED_CANDIDATES=", len(candidates))
print("DISTINCT_REFERENTIALS=", len(unique))

dossier = {
    "schema": "p1/convergence04/constitutional-recovery/1",
    "sources": sources,
    "referentials": list(unique.values()),
    "diagnostics": diagnostics,
    "automatic_version_merging": False,
    "ratification_inferred": False
}

save(DOSSIER, dossier)

if len(unique) != 1:

    status = (
        "HOLD_REFERENTIAL_NOT_RECOVERED"
        if not unique
        else "HOLD_MULTIPLE_CONSTITUTIONAL_VERSIONS"
    )

    save(
        REPORT,
        {
            "schema": "p1/convergence04/1",
            "status": status,
            "checks": checks,
            "metrics": {
                "distinct_referentials": len(unique),
                "constitutional_sources": len(sources)
            },
            "runtime_mutation": False,
            "kx108_mutation": False,
            "constitution_mutation": False,
            "release": "HOLD"
        }
    )

    print("\n=== EXACT CONSTITUTIONAL INTERFACES ===")

    for row in sources:
        print(json.dumps(row, ensure_ascii=False))

    print("\n=== STRUCTURED CANDIDATE DIAGNOSTICS ===")

    for row in diagnostics:
        print(json.dumps(row, ensure_ascii=False))

    print("STATUS=", status)
    print("RUNTIME_MUTATION=FALSE")
    sys.exit(2)

selected = next(iter(unique.values()))

entries = selected["entries"]

ck("EXACT_105_ENTRIES", len(entries) == 105)

registry = {
    "schema": "p1/constitutional-evidence-snapshot/1",
    "entries": entries,
    "entries_sha256": selected["sha256"],
    "origins": selected["origins"],
    "provenance": "RECOVERED_HISTORICAL_REFERENTIAL",
    "founder_signature_verified": False,
    "ratification_inferred": False
}

registry_raw = canonical(registry)

ck("REGISTRY_SIZE",
   len(registry_raw) <= 16 * 1024**2)

# =====================================================
# 2. Connect historical evidence to canonical service.
# =====================================================

SOURCE = r'''
"""Read-only consumption of the recovered constitutional evidence index."""

import json
import hashlib
import copy
from pathlib import Path

import obsidia_p1_client_service_v1 as S
import obsidia_product_constitutional_convergence_v1 as C

from . import native_product_convergence as P

REGISTRY_SHA256 = "__REGISTRY_SHA256__"

def evidence():
    path = Path(__file__).with_name(
        "native_constitutional_evidence.json"
    )

    raw = path.read_bytes()

    P.require(
        hashlib.sha256(raw).hexdigest()
        == REGISTRY_SHA256,
        "CONSTITUTIONAL_EVIDENCE_INTEGRITY_FAILURE"
    )

    data = json.loads(raw)

    validation = C.validate_evidence_index(
        data["entries"]
    )

    P.require(
        validation["valid"] is True
        and validation["unique_ids"] == 105,
        "CONSTITUTIONAL_REFERENTIAL_INVALID"
    )

    return data


def referential(s, q, e):
    data = evidence()

    return {
        **P.boundary(),
        "status": "HISTORICAL_REFERENTIAL_CONSUMED",
        "entries": copy.deepcopy(data["entries"]),
        "entries_count": 105,
        "entries_sha256": data["entries_sha256"],
        "origins": data["origins"],
        "integrity_verified": True,
        "founder_signature_verified": False,
        "historical_statuses_preserved": True,
        "current_qualification_inferred": False
    }


def linkage(s, q, e, operation_id, constitutional_refs):

    P.require(
        isinstance(operation_id, str)
        and operation_id in S.OPERATIONS,
        "UNKNOWN_CANONICAL_OPERATION"
    )

    P.require(
        isinstance(constitutional_refs, list)
        and len(constitutional_refs) <= 105
        and all(
            isinstance(x, str)
            and 0 < len(x) <= 200
            for x in constitutional_refs
        ),
        "INVALID_CONSTITUTIONAL_REFERENCES"
    )

    data = evidence()

    result = C.link_operation(
        operation={
            "operation_id": operation_id,
            "declared_constitutional_refs":
                constitutional_refs
        },
        dispositions=data["entries"],
        product_capabilities=[]
    )

    P.require(
        result["authorizing"] is False,
        "UNEXPECTED_AUTHORITY"
    )

    return {
        **P.boundary(),
        "result": result,
        "evidence_sha256": data["entries_sha256"],
        "dispositions_from_installed_referential": True,
        "operation_references_from_caller": True,
        "applicability_verified": False,
        "capability_correspondence": "NOT_ESTABLISHED",
        "founder_signature_verified": False
    }


def convergence(s, q, e):

    current = P.product_state(s, q, e)
    data = evidence()

    counts = {}

    for row in data["entries"]:
        status = row["status"]
        counts[status] = counts.get(status, 0) + 1

    current["constitutional_evidence"] = {
        "entries": 105,
        "entries_sha256": data["entries_sha256"],
        "historical_status_distribution": counts,
        "integrity_verified": True,
        "founder_signature_verified": False,
        "normative_coverage": "NOT_ESTABLISHED"
    }


    current["constitutional_evidence"][
        "native_mapping_entries"
    ] = sum(
        "historical_native_mapping" in row
        for row in data["entries"]
    )

    current["constitutional_evidence"][
        "coverage_entries"
    ] = sum(
        "historical_coverage" in row
        for row in data["entries"]
    )

    current["constitutional_evidence"][
        "reconciliation"
    ] = "LOSSLESS_BY_CANONICAL_ID"

    current["consumed_producers"].append(
        C.__name__ + ".validate_evidence_index"
    )

    current["constitutional_functional_composition"] = (
        "REFERENTIAL_AND_NATIVE_PRODUCT_STATE"
    )

    return current


OPS = {
    "produit.constitution.referentiel": (
        referential, "LIRE", (), ()
    ),
    "produit.constitution.liaison.native": (
        linkage, "ORGANISER",
        ("operation_id", "constitutional_refs"), ()
    )
}

REPLACE = {
    "produit.convergence.etat": convergence
}
'''

SOURCE = SOURCE.replace(
    "__REGISTRY_SHA256__",
    sha(registry_raw)
)

# Preserve the exact canonical operation metadata shape.

tree = ast.parse(
    (PACKAGE / "native_product_convergence.py")
    .read_text(encoding="utf-8-sig")
)

model = next(
    n.value.values[0]
    for n in tree.body
    if isinstance(n, ast.Assign)
    and any(
        isinstance(t, ast.Name) and t.id == "OPS"
        for t in n.targets
    )
)

new_tree = ast.parse(SOURCE)

ops = next(
    n for n in new_tree.body
    if isinstance(n, ast.Assign)
    and any(
        isinstance(t, ast.Name) and t.id == "OPS"
        for t in n.targets
    )
)

ck("NATIVE_CONTRACT_ARITY", len(model.elts) == 4)

for row in ops.value.values:

    for i in (2, 3):

        template = model.elts[i]
        values = row.elts[i].elts

        if isinstance(template, ast.Tuple):
            continue

        if isinstance(template, ast.List):
            row.elts[i] = ast.List(
                elts=values,
                ctx=ast.Load()
            )

        elif isinstance(template, ast.Set):
            row.elts[i] = (
                ast.Set(elts=values)
                if values else
                ast.Call(
                    func=ast.Name(
                        id="set", ctx=ast.Load()
                    ),
                    args=[],
                    keywords=[]
                )
            )

        elif (
            isinstance(template, ast.Call)
            and isinstance(template.func, ast.Name)
            and template.func.id == "set"
        ):
            row.elts[i] = (
                ast.Set(elts=values)
                if values else
                ast.Call(
                    func=ast.Name(
                        id="set", ctx=ast.Load()
                    ),
                    args=[],
                    keywords=[]
                )
            )

        else:
            raise RuntimeError(
                "UNKNOWN_OPERATION_METADATA_SHAPE"
            )

lines = SOURCE.splitlines(keepends=True)

SOURCE = (
    "".join(lines[:ops.lineno - 1])
    + ast.unparse(ops)
    + "\n"
    + "".join(lines[ops.end_lineno:])
)

APPEND = r'''

# CONVERGENCE04 historical constitutional evidence consumption
from p1_heritage_integration import native_constitutional_reconciliation as _CONV04

if set(_CONV04.OPS) & set(S.OPERATIONS):
    raise RuntimeError("CONVERGENCE04_OPERATION_COLLISION")

for _op, _handler in _CONV04.REPLACE.items():
    if _op not in RUNTIME_OPERATIONS:
        raise RuntimeError("CONVERGENCE04_REPLACEMENT_MISSING")
    _previous = RUNTIME_OPERATIONS[_op]
    RUNTIME_OPERATIONS[_op] = (_handler, *_previous[1:])

RUNTIME_OPERATIONS.update(_CONV04.OPS)
enregistrer_operations_canoniques()
'''

original = RT.read_bytes()
candidate = original + APPEND.encode("utf-8")
module_raw = SOURCE.encode("utf-8")

compile(SOURCE, str(MODULE), "exec")
compile(candidate, str(RT), "exec")

ck("COMPILATION", True)

# =====================================================
# 3. Qualification of actual native consumption.
# =====================================================

TEST = r'''
import json
import copy
import tempfile
from pathlib import Path

import obsidia_p1_canonical_runtime_v1
import obsidia_p1_client_service_v1 as S
import obsidia_p1_service_lab_v1 as L

from p1_heritage_integration import native_constitutional_reconciliation as C
from p1_heritage_integration.native_transaction import Continuity

checks = []

def ck(name, ok):
    checks.append({"name": name, "pass": bool(ok)})
    print("PASS" if ok else "FAIL", name)
    if not ok:
        raise AssertionError(name)

def refused(name, fn):
    try:
        fn()
    except S.Refus:
        ck(name, True)
        return
    ck(name, False)

ck("canonical_count_161", len(S.OPERATIONS) == 161)

for name, entry in C.OPS.items():
    ck(
        "registered_" + name,
        S.OPERATIONS[name][0] is entry[0]
    )

ck(
    "native_product_consumer_reconnected",
    S.OPERATIONS["produit.convergence.etat"][0]
    is C.convergence
)

data = C.evidence()

ck("105_entries_consumed", len(data["entries"]) == 105)

with tempfile.TemporaryDirectory(
    prefix="p1-convergence04-"
) as temp:

    svc = S.Service(Path(temp))

    try:
        org = "org:convergence04-a"
        foreign = "org:convergence04-b"

        for organization in (org, foreign):

            L.etablir(svc, organization)

            svc.inscrire(
                organization,
                "principal:a",
                "actor:a",
                ["LIRE", "ORGANISER", "PILOTER"]
            )

            svc.inscrire(
                organization,
                "principal:b",
                "actor:b",
                ["LIRE"]
            )

            svc.fixer_quotas(
                organization,
                requetes_par_minute=100000,
                missions_ouvertes=100,
                executions_par_heure=100000
            )

        a = svc.operateur(org, "actor:a")
        reader = svc.operateur(org, "actor:b")
        other = svc.operateur(foreign, "actor:a")

        ea = svc.espace(org, "actor:a")

        def call(q, op, args=None):
            return svc.appeler(
                q, op, args or {}
            )["resultat"]

        v, _ = Continuity(ea).snapshot()

        call(
            a,
            "patrimoine.chantier.creer",
            {
                "expected": v,
                "cid": "LAB-A",
                "name": "Constitution laboratoire",
                "objective": "Native consumption"
            }
        )

        before = Continuity(ea).snapshot()

        index = call(
            reader,
            "produit.constitution.referentiel"
        )

        ck(
            "historical_records_exact",
            index["entries"] == data["entries"]
        )


        ck(
            "native_mapping_105_preserved",
            sum(
                "historical_native_mapping" in row
                for row in index["entries"]
            ) == 105
        )

        ck(
            "coverage_105_preserved",
            sum(
                "historical_coverage" in row
                for row in index["entries"]
            ) == 105
        )

        ck(
            "historical_identity_preserved",
            all(
                row["canonical_id"]
                == row["historical_native_mapping"]["canonical_id"]
                == row["historical_coverage"]["canonical_id"]
                for row in index["entries"]
            )
        )

        ck(
            "historical_status_not_overwritten",
            all(
                row["status"]
                == row["historical_native_mapping"]["status"]
                == row["historical_coverage"]["status"]
                for row in index["entries"]
            )
        )

        ck(
            "integrity_verified",
            index["integrity_verified"] is True
        )

        ck(
            "no_founder_signature_claim",
            index["founder_signature_verified"] is False
        )

        ck(
            "historical_status_preservation",
            index["historical_statuses_preserved"] is True
        )

        ids = [
            x["canonical_id"]
            for x in index["entries"]
        ]

        args = {
            "operation_id":
                "patrimoine.chantier.lister",
            "constitutional_refs": ids
        }

        linked = call(
            a,
            "produit.constitution.liaison.native",
            args
        )

        ck(
            "all_105_references_resolved",
            len(linked["result"]["links"]) == 105
            and all(
                x["linkage_status"]
                == "EXPLICIT_REFERENCE_FOUND"
                for x in linked["result"]["links"]
            )
        )

        ck(
            "native_evidence_not_caller_records",
            [
                x["disposition_record"]
                for x in linked["result"]["links"]
            ] == data["entries"]
        )

        ck(
            "no_normative_applicability_claim",
            linked["applicability_verified"] is False
        )

        ck(
            "no_execution_authority",
            linked["result"]["authorizing"] is False
            and linked["execution_authorized"] is False
        )

        missing = copy.deepcopy(args)
        missing["constitutional_refs"] = [
            "__UNKNOWN_CONSTITUTIONAL_REFERENCE__"
        ]

        ck(
            "unknown_reference_not_invented",
            call(
                a,
                "produit.constitution.liaison.native",
                missing
            )["result"]["links"][0]["linkage_status"]
            == "REFERENCE_UNRESOLVED"
        )

        invalid = copy.deepcopy(args)
        invalid["operation_id"] = "unknown.operation"

        refused(
            "unknown_operation_refused",
            lambda: call(
                a,
                "produit.constitution.liaison.native",
                invalid
            )
        )

        refused(
            "reader_linkage_refused",
            lambda: call(
                reader,
                "produit.constitution.liaison.native",
                args
            )
        )

        state = call(
            a, "produit.convergence.etat"
        )

        other_state = call(
            other, "produit.convergence.etat"
        )

        ck(
            "constitutional_product_composition",
            state["constitutional_evidence"]["entries"]
            == 105
        )


        ck(
            "product_consumes_both_constitutional_views",
            state["constitutional_evidence"][
                "native_mapping_entries"
            ] == 105
            and state["constitutional_evidence"][
                "coverage_entries"
            ] == 105
        )

        ck(
            "status_accounting_105",
            sum(
                state["constitutional_evidence"][
                    "historical_status_distribution"
                ].values()
            ) == 105
        )

        ck(
            "functional_contract_preserved",
            state["functional_contract"][
                "commercial_functions"
            ] == 15
            and state["functional_contract"][
                "technical_capabilities"
            ] == 27
        )

        ck(
            "organization_state_preserved",
            any(
                x["id"] == "LAB-A"
                for x in state["projects"]["items"]
            )
        )

        ck(
            "foreign_organization_isolated",
            not any(
                x["id"] == "LAB-A"
                for x in other_state["projects"]["items"]
            )
        )

        ck(
            "continuity_preserved",
            Continuity(ea).snapshot() == before
        )

        ck(
            "release_hold",
            state["release"] == "HOLD"
        )

        # Test altered integrity expectation without
        # modifying the installed evidence file.

        digest = C.REGISTRY_SHA256

        try:
            C.REGISTRY_SHA256 = "0" * 64

            refused(
                "altered_integrity_expectation_refused",
                C.evidence
            )

        finally:
            C.REGISTRY_SHA256 = digest

        ck(
            "integrity_restored",
            len(C.evidence()["entries"]) == 105
        )

    finally:
        svc.fermer()

print("QUALIFICATION_JSON=" + json.dumps(checks))
'''

save(
    BACKUP,
    {
        "path": str(RT),
        "source_hex": original.hex(),
        "sha256": sha(original),
        "new_files": [
            str(MODULE), str(REGISTRY)
        ],
        "baseline": head
    }
)

status = "HOLD"
error = None
rollback = "NOT_REQUIRED"

try:

    ck(
        "RUNTIME_UNCHANGED_BEFORE_INSTALL",
        RT.read_bytes() == original
    )

    atomic(REGISTRY, registry_raw)
    installed[REGISTRY] = registry_raw

    atomic(MODULE, module_raw)
    installed[MODULE] = module_raw

    atomic(RT, candidate)
    installed[RT] = candidate

    result = run(TEST)

    print(result.stdout)

    if result.stderr:
        print(result.stderr)

    ck("FUNCTIONAL_EXIT", result.returncode == 0)

    functional = json.loads(next(
        line.split("=", 1)[1]
        for line in result.stdout.splitlines()
        if line.startswith("QUALIFICATION_JSON=")
    ))

    ck(
        "ALL_FUNCTIONAL_CHECKS",
        bool(functional)
        and all(x["pass"] for x in functional)
    )

    for path, digest in fingerprints.items():

        source = Path(path)

        if source == RT:
            continue

        if sha(source.read_bytes()) != digest:
            raise RuntimeError(
                "SOURCE_CHANGED:" + path
            )

    ck("HISTORICAL_SOURCES_PRESERVED", True)

    ck(
        "CANONICAL_APPEND_ONLY",
        RT.read_bytes() == candidate
    )

    ck(
        "EVIDENCE_INTEGRITY",
        REGISTRY.read_bytes() == registry_raw
    )

    status = "PASS"

except Exception as exc:

    error = repr(exc)
    print("ERROR=", error)

    rollback = "PERFORMED"

    for path, raw in reversed(list(installed.items())):

        if not path.exists():
            rollback = "CONCURRENT_CHANGE_REVIEW_REQUIRED"
            continue

        if path.read_bytes() != raw:
            rollback = "CONCURRENT_CHANGE_REVIEW_REQUIRED"
            continue

        if path == RT:
            atomic(RT, original)
        else:
            path.unlink()

report = {
    "schema": "p1/convergence04/1",
    "status": status,
    "baseline": head,
    "created_at": datetime.now(
        timezone.utc
    ).isoformat(),
    "checks": checks,
    "functional_checks": functional,
    "error": error,
    "rollback": rollback,
    "installed_files": (
        {
            str(path): sha(path.read_bytes())
            for path in installed
        }
        if status == "PASS" else {}
    ),
    "metrics": {
        "constitutional_entries_consumed":
            105 if status == "PASS" else 0,
        "canonical_operations":
            161 if status == "PASS" else None,
        "commercial_functions": 15,
        "technical_capabilities": 27,
        "new_canonical_consumers":
            2 if status == "PASS" else 0
    },
    "frontiers": {
        "founder_signature_verification":
            "NOT_ESTABLISHED",
        "constitutional_applicability":
            "NOT_ESTABLISHED",
        "operation_to_capability_correspondence":
            "NOT_ESTABLISHED",
        "requirements_18_correspondence":
            "OPEN",
        "lots_26_correspondence":
            "OPEN",
        "govern_build_optimize_execution":
            "NOT_PERFORMED",
        "independent_qualification":
            "NOT_ESTABLISHED"
    },
    "runtime_mutation": status == "PASS",
    "kx108_mutation": False,
    "constitution_mutation": False,
    "frontend_mutation": False,
    "release": "HOLD"
}

save(REPORT, report)

print("\n=== CONVERGENCE_04 RESULT ===")
print(json.dumps(report["metrics"], indent=2))
print("STATUS=", status)
print("INSTALLER_CHECKS=",
      sum(x["pass"] for x in checks), "/", len(checks))
print("FUNCTIONAL_CHECKS=", len(functional))
print("ROLLBACK=", rollback)
print("KX108_MUTATION=FALSE")
print("CONSTITUTION_MUTATION=FALSE")
print("RELEASE=HOLD")

sys.exit(0 if status == "PASS" else 1)

