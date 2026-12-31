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
REPORT = SYNC / "REPORTS/CONVERGENCE03.json"
BACKUP = SYNC / "CHECKPOINTS/CONVERGENCE03_BEFORE.json"

RT = R / "obsidia_p1_canonical_runtime_v1.py"
MODULE = R / "p1_heritage_integration/native_product_convergence.py"

checks = []
functional = []
changed = False

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))

def ck(name, ok):
    checks.append({"name": name, "pass": bool(ok)})
    print("PASS" if ok else "FAIL", name)
    if not ok:
        raise RuntimeError(name)

def atomic(path, raw):
    fd, tmp = tempfile.mkstemp(
        prefix=".p1-convergence-",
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

def write_json(path, value):
    atomic(
        path,
        json.dumps(
            value,
            ensure_ascii=False,
            indent=2
        ).encode("utf-8")
    )

ck("DISK_RESERVE",
   shutil.disk_usage(R).free > 3 * 1024**3 + 32 * 1024**2)

ck("REPORT_ABSENT", not REPORT.exists())
ck("BACKUP_ABSENT", not BACKUP.exists())
ck("MODULE_ABSENT", not MODULE.exists())

head = subprocess.check_output(
    ["git", "-C", str(S), "rev-parse", "HEAD"],
    text=True
).strip()

ck("SYNC_BASELINE", head.startswith("f481ff0"))

previous = load(
    SYNC / "CONVERGENCE_02/00_CONVERGENCE_REPORT.json"
)

ck(
    "PREVIOUS_DOSSIERS_PRESERVED",
    previous["status"] == "STRUCTURAL_DOSSIERS_PARTIAL"
)

for row in previous["manifest"]:
    path = SYNC / "CONVERGENCE_02" / row["file"]
    ck("DOSSIER_" + row["file"],
       sha(path.read_bytes()) == row["sha256"])

native = load(
    SYNC / "CONVERGENCE_01/01_NATIVE_SOURCES.json"
)

fingerprints = {
    row["path"]: row["sha256"]
    for row in native["sources"]
}

for path, digest in fingerprints.items():
    if sha((R / path).read_bytes()) != digest:
        raise RuntimeError("SOURCE_CHANGED:" + path)

ck("ALL_701_SOURCES_VERIFIED", len(fingerprints) == 701)

engines = load(
    SYNC / "CONVERGENCE_02/01_STRUCTURAL_ENGINES.json"
)

by_role = {
    e["role"]: e for e in engines["engines"]
}

for role in (
    "CONSTITUTIONAL_CONVERGENCE",
    "STRUCTURAL_OBLIGATIONS",
    "FUNCTIONAL_MATRIX",
    "UNIFIED_CHAINS",
    "CHAIN_ORGANS",
    "JOINT_QUALIFICATION"
):
    ck("ENGINE_" + role, role in by_role)

required = {
    "CONSTITUTIONAL_CONVERGENCE": {
        "validate_evidence_index",
        "link_operation"
    },
    "STRUCTURAL_OBLIGATIONS": {
        "conformite_des_phases",
        "f06",
        "controle",
        "etat"
    },
    "FUNCTIONAL_MATRIX": {
        "matrice"
    }
}

for role, names in required.items():
    tree = ast.parse(by_role[role]["source"])
    found = {
        n.name for n in tree.body
        if isinstance(n, ast.FunctionDef)
    }
    ck("CONTRACT_" + role, names <= found)

# ---------------------------------------------------
# Runtime peripheral adapter.
# No historical engine copied or reconstructed.
# ---------------------------------------------------

SOURCE = r'''
"""P1 constitutional and functional convergence.
Read-only native composition; no execution authority.
"""

from __future__ import annotations

import copy
import hashlib
import json

import obsidia_product_constitutional_convergence_v1 as C
import obsidia_p1_structural_obligations_v1 as O
import obsidia_p1_functional_matrix_v1 as F
import obsidia_p1_client_service_v1 as S

from . import native_workstation_bindings as B
from . import native_workstation_inventory as I
from .native_transaction import Continuity

from obsidia_p1_client_service_v1 import Refus


def boundary():
    return {
        "authority": "NONE",
        "kernel_authority": "KX108_ONLY",
        "execution_authorized": False,
        "constitutional_applicability": "NOT_EVALUATED",
        "constitutional_ratification": "NOT_INFERRED",
        "release": "HOLD"
    }


def digest(value):
    return hashlib.sha256(
        json.dumps(
            value,
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False
        ).encode("utf-8")
    ).hexdigest()


def require(ok, code):
    if not ok:
        raise Refus(code, 409)


def bounded(value, limit=512000):
    try:
        raw = json.dumps(
            value,
            ensure_ascii=False,
            allow_nan=False
        ).encode("utf-8")
    except (TypeError, ValueError):
        raise Refus("INVALID_CONVERGENCE_INPUT", 409)

    require(
        len(raw) <= limit,
        "CONVERGENCE_INPUT_TOO_LARGE"
    )


def constitutional_link(
    s, q, e,
    operation_id,
    constitutional_refs,
    dispositions,
    product_capabilities
):
    require(
        isinstance(operation_id, str)
        and operation_id in S.OPERATIONS,
        "UNKNOWN_CANONICAL_OPERATION"
    )

    require(
        isinstance(constitutional_refs, list)
        and len(constitutional_refs) <= 105
        and all(
            isinstance(x, str)
            and 0 < len(x) <= 200
            for x in constitutional_refs
        ),
        "INVALID_CONSTITUTIONAL_REFERENCES"
    )

    require(
        isinstance(dispositions, list)
        and len(dispositions) <= 105,
        "INVALID_DISPOSITION_INDEX"
    )

    require(
        isinstance(product_capabilities, list)
        and len(product_capabilities) <= 42,
        "INVALID_CAPABILITY_INDEX"
    )

    require(
        all(
            isinstance(x, dict)
            and isinstance(
                x.get("declared_constitutional_refs", []),
                list
            )
            and all(
                isinstance(v, str)
                for v in x.get(
                    "declared_constitutional_refs", []
                )
            )
            for x in product_capabilities
        ),
        "INVALID_CAPABILITY_REFERENCES"
    )

    bounded([
        constitutional_refs,
        dispositions,
        product_capabilities
    ])

    validation = C.validate_evidence_index(
        dispositions
    )

    require(
        validation["valid"] is True,
        "DISPOSITION_INDEX_REFUSED"
    )

    result = C.link_operation(
        operation={
            "operation_id": operation_id,
            "declared_constitutional_refs":
                copy.deepcopy(constitutional_refs)
        },
        dispositions=copy.deepcopy(dispositions),
        product_capabilities=copy.deepcopy(
            product_capabilities
        )
    )

    require(
        result.get("authorizing") is False,
        "UNEXPECTED_AUTHORITY"
    )

    return {
        **boundary(),
        "native_producer": C.__name__,
        "native_function": "link_operation",
        "producer_invoked": True,
        "operation_registered": True,
        "input_provenance": "CALLER_SUPPLIED",
        "source_references_authenticated": False,
        "validation": validation,
        "result": result,
        "result_sha256": digest(result)
    }


def obligations(s, q, e):
    result = {
        "phase_conformity":
            O.conformite_des_phases(),
        "control_relations":
            O.controle(),
        "f06":
            O.f06()
    }

    return {
        **boundary(),
        "native_producer": O.__name__,
        "producer_invoked": True,
        "scope": "CURRENT_GRAMMAR_AND_RELATION_ALGEBRA",
        "historical_decisions_modified": False,
        "historical_resource_search_replayed": False,
        "result": result,
        "result_sha256": digest(result)
    }


def functional_contract(s, q, e):
    rows = []

    for identifier, record in F.PREUVES.items():
        steps, trials, alterations, guarantee = record

        rows.append({
            "id": identifier,
            "chain_steps": list(steps),
            "organ_trials": list(trials),
            "campaign_alterations": list(alterations),
            "historical_guarantee_statement": guarantee,
            "current_qualification":
                "NOT_INFERRED_FROM_CONTRACT"
        })

    require(
        {x["id"] for x in rows}
        == set(range(1, 16))
        | {"C%02d" % i for i in range(1, 28)},
        "HISTORICAL_FUNCTIONAL_CONTRACT_INCOMPLETE"
    )

    return {
        **boundary(),
        "native_source": F.__name__,
        "historical_contract_consumed": True,
        "commercial_functions": 15,
        "technical_capabilities": 27,
        "rows": rows,
        "contract_sha256": digest(rows),
        "qualification_campaign_replayed": False
    }


def product_state(s, q, e):
    before = Continuity(e).snapshot()
    associations_before = B.state(e)

    # Consume current organization state.
    # No host discovery or historical lab execution.
    projects = B.projects(s, q, e)
    resources = I.resources(s, q, e)
    interventions = I.interventions(s, q, e)

    contract = functional_contract(s, q, e)
    controls = obligations(s, q, e)

    require(
        Continuity(e).snapshot() == before,
        "CONTINUITY_CHANGED_DURING_READ"
    )

    require(
        B.state(e) == associations_before,
        "ASSOCIATIONS_CHANGED_DURING_READ"
    )

    return {
        **boundary(),
        "scope": "CURRENT_ORGANIZATION",
        "status": "NATIVE_PRODUCT_REVIEW_COMPOSED",
        "continuity_version": before[0],
        "projects": projects,
        "resources": resources,
        "interventions": interventions,
        "functional_contract": contract,
        "structural_controls": controls,
        "consumed_producers": [
            B.__name__ + ".projects",
            I.__name__ + ".resources",
            I.__name__ + ".interventions",
            F.__name__ + ".PREUVES",
            O.__name__ + ".conformite_des_phases",
            O.__name__ + ".controle",
            O.__name__ + ".f06"
        ],
        "govern_build_optimize_execution":
            "NOT_PERFORMED",
        "global_qualification": "NOT_ESTABLISHED"
    }


OPS = {
    "produit.constitution.lier": (
        constitutional_link,
        "ORGANISER",
        (
            "operation_id",
            "constitutional_refs",
            "dispositions",
            "product_capabilities"
        ),
        ()
    ),
    "produit.obligations.etat": (
        obligations, "LIRE", (), ()
    ),
    "produit.contrat.fonctionnel": (
        functional_contract, "LIRE", (), ()
    ),
    "produit.convergence.etat": (
        product_state, "ORGANISER", (), ()
    )
}
'''

# Derive the exact operation tuple format from the
# already installed binding module, not from assumptions.

binding_path = R / (
    "p1_heritage_integration/"
    "native_workstation_bindings.py"
)

binding_tree = ast.parse(
    binding_path.read_text(encoding="utf-8-sig")
)

ops_node = None

for node in binding_tree.body:
    if isinstance(node, ast.Assign):
        if any(
            isinstance(t, ast.Name) and t.id == "OPS"
            for t in node.targets
        ):
            ops_node = node.value

ck("NATIVE_OPERATION_FORMAT_FOUND",
   isinstance(ops_node, ast.Dict))

sample = ops_node.values[0]

ck("NATIVE_OPERATION_TUPLE",
   isinstance(sample, ast.Tuple))

# Confirm required binding functions exist.
binding_functions = {
    node.name
    for node in binding_tree.body
    if isinstance(node, ast.FunctionDef)
}

# Some historical revisions name the state reader _state.
if "state" not in binding_functions:
    ck("BINDING_STATE_READER",
       "_state" in binding_functions)
    SOURCE = SOURCE.replace(
        "B.state(e)", "B._state(e)"
    )
else:
    ck("BINDING_STATE_READER", True)

ck("BINDING_PROJECT_CONSUMER",
   "projects" in binding_functions)

# Reuse native operation metadata shape, including
# collection types and any additional contract fields.
new_tree = ast.parse(SOURCE)

new_ops = next(
    n for n in new_tree.body
    if isinstance(n, ast.Assign)
    and any(
        isinstance(t, ast.Name) and t.id == "OPS"
        for t in n.targets
    )
)

ck("NATIVE_CONTRACT_ARITY",
   len(sample.elts) == 4)

for row in new_ops.value.values:
    ck("NEW_CONTRACT_ARITY",
       len(row.elts) == len(sample.elts))

    for i in (2, 3):
        model = sample.elts[i]
        value = row.elts[i]

        if isinstance(model, ast.List):
            row.elts[i] = ast.List(
                elts=value.elts,
                ctx=ast.Load()
            )
        elif isinstance(model, ast.Tuple):
            pass
        elif isinstance(model, ast.Set):
            row.elts[i] = (
                ast.Set(elts=value.elts)
                if value.elts else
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
                "UNSUPPORTED_NATIVE_CONTRACT_FORMAT"
            )

start = new_ops.lineno - 1
end = new_ops.end_lineno

lines = SOURCE.splitlines(keepends=True)

SOURCE = (
    "".join(lines[:start])
    + ast.unparse(new_ops)
    + "\n"
    + "".join(lines[end:])
)

# Reuse the canonical registration pattern.
APPEND = r'''

# CONVERGENCE03 historical product read consumers
from p1_heritage_integration import native_product_convergence as _CONV03

if set(_CONV03.OPS) & set(S.OPERATIONS):
    raise RuntimeError("CONVERGENCE03_OPERATION_COLLISION")

RUNTIME_OPERATIONS.update(_CONV03.OPS)
enregistrer_operations_canoniques()
'''

original = RT.read_bytes()

rt_source = original.decode("utf-8-sig")

# Verify canonical service alias before mutation.
rt_tree = ast.parse(rt_source)

aliases = {
    a.asname or a.name
    for n in rt_tree.body
    if isinstance(n, ast.Import)
    for a in n.names
    if a.name == "obsidia_p1_client_service_v1"
}

ck("CANONICAL_SERVICE_ALIAS", "S" in aliases)

ck("CANONICAL_REGISTRATION_PRESENT",
   "enregistrer_operations_canoniques" in rt_source)

candidate = original + APPEND.encode("utf-8")

compile(SOURCE, str(MODULE), "exec")
compile(candidate, str(RT), "exec")

ck("CANDIDATE_COMPILATION", True)

# ---------------------------------------------------
# Functional qualification in isolated temporary store.
# ---------------------------------------------------

TEST = r'''
import json
import copy
import tempfile
from pathlib import Path

import obsidia_p1_canonical_runtime_v1
import obsidia_p1_client_service_v1 as S
import obsidia_p1_service_lab_v1 as L

from p1_heritage_integration import native_product_convergence as P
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

ck("canonical_count_159", len(S.OPERATIONS) == 159)

for name, entry in P.OPS.items():
    ck(
        "registered_" + name,
        S.OPERATIONS[name][0] is entry[0]
    )

with tempfile.TemporaryDirectory(
    prefix="p1-convergence03-"
) as temp:

    svc = S.Service(Path(temp))

    try:
        org = "org:convergence03-a"
        foreign = "org:convergence03-b"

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
                "name": "Convergence laboratoire",
                "objective": "Qualification locale"
            }
        )

        before = Continuity(ea).snapshot()

        contract = call(
            reader,
            "produit.contrat.fonctionnel"
        )

        ck(
            "historical_15_functions",
            sum(
                isinstance(x["id"], int)
                for x in contract["rows"]
            ) == 15
        )

        ck(
            "historical_27_capabilities",
            sum(
                isinstance(x["id"], str)
                for x in contract["rows"]
            ) == 27
        )

        ck(
            "contract_no_inferred_qualification",
            all(
                x["current_qualification"]
                == "NOT_INFERRED_FROM_CONTRACT"
                for x in contract["rows"]
            )
        )

        obligations = call(
            reader,
            "produit.obligations.etat"
        )

        ck(
            "native_structural_controls_invoked",
            obligations["producer_invoked"]
            and "matrice" in obligations[
                "result"
            ]["phase_conformity"]
        )

        ck(
            "native_control_relation_result",
            "controles" in obligations[
                "result"
            ]["control_relations"]
        )

        ck(
            "f06_obligation_preserved",
            obligations["result"]["f06"]["id"]
            == "F-06"
        )

        args = {
            "operation_id":
                "patrimoine.chantier.lister",
            "constitutional_refs": [
                "LAB-DISPOSITION-01",
                "LAB-MISSING"
            ],
            "dispositions": [{
                "canonical_id":
                    "LAB-DISPOSITION-01",
                "status": "DOCUMENTED_ONLY",
                "source_refs": ["lab:fixture"]
            }],
            "product_capabilities": [{
                "id": "LAB-CAPABILITY",
                "declared_constitutional_refs": [
                    "LAB-DISPOSITION-01"
                ]
            }]
        }

        linked = call(
            a, "produit.constitution.lier", args
        )

        ck(
            "historical_linker_invoked",
            linked["producer_invoked"]
            and linked["result"]["status"]
            == "CANDIDATE_LINKAGE_ONLY"
        )

        ck(
            "explicit_disposition_link",
            linked["result"]["links"][0][
                "linkage_status"
            ] == "EXPLICIT_REFERENCE_FOUND"
        )

        ck(
            "unknown_disposition_preserved",
            linked["result"]["links"][1][
                "linkage_status"
            ] == "REFERENCE_UNRESOLVED"
        )

        ck(
            "no_constitutional_authority",
            linked["result"]["authorizing"] is False
            and linked["execution_authorized"] is False
            and linked["source_references_authenticated"]
                is False
        )

        invalid = copy.deepcopy(args)
        invalid["operation_id"] = "nonexistent.operation"

        refused(
            "unknown_operation_refused",
            lambda: call(
                a, "produit.constitution.lier", invalid
            )
        )

        invalid = copy.deepcopy(args)
        invalid["dispositions"] *= 2

        refused(
            "duplicate_disposition_refused",
            lambda: call(
                a, "produit.constitution.lier", invalid
            )
        )

        refused(
            "reader_linkage_refused",
            lambda: call(
                reader, "produit.constitution.lier", args
            )
        )

        state = call(
            a, "produit.convergence.etat"
        )

        foreign_state = call(
            other, "produit.convergence.etat"
        )

        ck(
            "product_native_composition",
            state["status"]
            == "NATIVE_PRODUCT_REVIEW_COMPOSED"
            and len(state["consumed_producers"]) == 7
        )

        ck(
            "organization_projects_consumed",
            any(
                x["id"] == "LAB-A"
                for x in state["projects"]["items"]
            )
        )

        ck(
            "organization_isolation",
            not any(
                x["id"] == "LAB-A"
                for x in foreign_state[
                    "projects"
                ]["items"]
            )
        )

        ck(
            "native_resources_consumed",
            isinstance(state["resources"], dict)
        )

        ck(
            "native_interventions_consumed",
            isinstance(state["interventions"], dict)
        )

        ck(
            "no_execution_authority",
            state["execution_authorized"] is False
            and state["kernel_authority"]
                == "KX108_ONLY"
        )

        ck(
            "continuity_preserved",
            Continuity(ea).snapshot() == before
        )

        ck(
            "release_hold",
            state["release"] == "HOLD"
        )

    finally:
        svc.fermer()

print("QUALIFICATION_JSON=" + json.dumps(checks))
'''

write_json(
    BACKUP,
    {
        "path": str(RT),
        "sha256": sha(original),
        "source_hex": original.hex(),
        "new_files": [str(MODULE)],
        "baseline": head
    }
)

status = "HOLD"
error = None
rollback = "NOT_REQUIRED"

try:
    atomic(MODULE, SOURCE.encode("utf-8"))
    changed = True

    atomic(RT, candidate)

    result = subprocess.run(
        [sys.executable, "-B", "-c", TEST],
        cwd=R,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
        env={
            **os.environ,
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONIOENCODING": "utf-8"
        }
    )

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
        "FUNCTIONAL_ALL_PASS",
        bool(functional)
        and all(x["pass"] for x in functional)
    )

    ck(
        "CANONICAL_APPEND_ONLY",
        RT.read_bytes() == candidate
    )

    for path, digest in fingerprints.items():
        source_path = R / path

        if source_path == RT:
            continue

        if sha(source_path.read_bytes()) != digest:
            raise RuntimeError(
                "HISTORICAL_SOURCE_CHANGED:" + path
            )

    ck("HISTORICAL_SOURCES_PRESERVED", True)

    status = "PASS"

except Exception as exc:
    error = repr(exc)
    print("ERROR=", error)

    if changed:
        # Refuse to overwrite an unrelated concurrent edit.
        if RT.read_bytes() == candidate:
            atomic(RT, original)
        elif RT.read_bytes() != original:
            rollback = "CONCURRENT_CHANGE_REVIEW_REQUIRED"

        if MODULE.exists():
            if MODULE.read_bytes() == SOURCE.encode("utf-8"):
                MODULE.unlink()
            else:
                rollback = "CONCURRENT_CHANGE_REVIEW_REQUIRED"

        if rollback != "CONCURRENT_CHANGE_REVIEW_REQUIRED":
            rollback = "PERFORMED"

report = {
    "schema": "p1/convergence03/1",
    "status": status,
    "baseline": head,
    "created_at": datetime.now(timezone.utc).isoformat(),
    "checks": checks,
    "functional_checks": functional,
    "error": error,
    "rollback": rollback,
    "installed_files": (
        {
            str(RT): sha(RT.read_bytes()),
            str(MODULE): sha(MODULE.read_bytes())
        }
        if status == "PASS" else {}
    ),
    "metrics": {
        "canonical_operations":
            159 if status == "PASS" else None,
        "new_read_consumers":
            4 if status == "PASS" else 0,
        "commercial_contract_entries": 15,
        "technical_contract_entries": 27,
        "historical_sources_reconstructed": 0
    },
    "frontiers": {
        "constitutional_105_entries":
            "NOT_RECONCILED",
        "constitutional_input_authentication":
            "NOT_ESTABLISHED",
        "historical_functional_matrix_execution":
            "NOT_PERFORMED",
        "govern_build_optimize_joint_chain":
            "NOT_CONNECTED_BY_THIS_PATCH",
        "independent_qualification":
            "NOT_ESTABLISHED"
    },
    "runtime_mutation": status == "PASS",
    "kx108_mutation": False,
    "frontend_mutation": False,
    "constitution_mutation": False,
    "release": "HOLD"
}

write_json(REPORT, report)

print("STATUS=", status)
print("INSTALLER_CHECKS=",
      sum(x["pass"] for x in checks), "/", len(checks))
print("FUNCTIONAL_CHECKS=", len(functional))
print("ROLLBACK=", rollback)
print("RELEASE=HOLD")

sys.exit(0 if status == "PASS" else 1)

