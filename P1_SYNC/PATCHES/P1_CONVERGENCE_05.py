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
PACKAGE = R / "p1_heritage_integration"

RT = R / "obsidia_p1_canonical_runtime_v1.py"
MODULE = PACKAGE / "native_joint_composition.py"
REPORT = SYNC / "REPORTS/CONVERGENCE05.json"
BACKUP = SYNC / "CHECKPOINTS/CONVERGENCE05_BEFORE.json"

checks = []
functional = []
installed = {}

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def load(path):
    return json.loads(
        path.read_text(encoding="utf-8-sig")
    )

def ck(name, ok):
    checks.append({"name": name, "pass": bool(ok)})
    print("PASS" if ok else "FAIL", name)

    if not ok:
        raise RuntimeError(name)

def atomic(path, raw):
    fd, tmp = tempfile.mkstemp(
        prefix=".p1-convergence05-",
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

def run(code):
    return subprocess.run(
        [sys.executable, "-B", "-c", code],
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

ck(
    "DISK_RESERVE",
    shutil.disk_usage(R).free >
    3 * 1024**3 + 64 * 1024**2
)

for path in (MODULE, REPORT, BACKUP):
    ck("ABSENT_" + path.name, not path.exists())

head = subprocess.check_output(
    ["git", "-C", str(S), "rev-parse", "HEAD"],
    text=True
).strip()

ck("SYNC_BASELINE", head.startswith("c43aee1"))

native = load(
    SYNC / "CONVERGENCE_01/01_NATIVE_SOURCES.json"
)

fingerprints = {
    str((R / x["path"]).resolve()): x["sha256"]
    for x in native["sources"]
}

for number in ("03", "04"):

    report = load(
        SYNC / "REPORTS" /
        ("CONVERGENCE" + number + ".json")
    )

    ck(
        "PREVIOUS_PASS_" + number,
        report["status"] == "PASS"
    )

    fingerprints.update(
        report["installed_files"]
    )

for path, digest in fingerprints.items():

    if sha(Path(path).read_bytes()) != digest:
        raise RuntimeError(
            "SOURCE_CHANGED:" + path
        )

ck("ALL_PREVIOUS_SOURCES_PRESERVED", True)

# =====================================================
# 1. Verify the actual installed historical engines.
# =====================================================

engines = {
    "obsidia_p1_reunification_v1.py": {
        "representer",
        "induire",
        "analyser_code",
        "traduire_structure",
        "comparer_fonctions",
        "chaine_gouverner",
        "chaine_construire",
        "chaine_optimiser"
    },
    "obsidia_p1_chain_organs_v1.py": {
        "complexite"
    },
    "obsidia_p1_joint_qualification_v1.py": {
        "sceau",
        "besoin_de"
    },
    "obsidia_p1_functional_matrix_v1.py": {
        "matrice"
    },
    "obsidia_p1_unified_chains_v1.py": {
        "executer_chaine_gouvernance",
        "executer_chaine_construction",
        "executer_chaine_optimisation"
    }
}

engine_paths = {}

for filename, required in engines.items():

    candidates = [
        R / row["path"]
        for row in native["sources"]
        if Path(row["path"]).name == filename
    ]

    direct = R / filename

    if direct.exists() and direct not in candidates:
        candidates.append(direct)

    candidates = list(dict.fromkeys(candidates))

    ck(
        "ENGINE_UNAMBIGUOUS_" + filename,
        len(candidates) == 1
    )

    path = candidates[0]
    tree = ast.parse(
        path.read_text(encoding="utf-8-sig")
    )

    functions = {
        node.name
        for node in tree.body
        if isinstance(node, ast.FunctionDef)
    }

    ck(
        "ENGINE_CONTRACT_" + filename,
        required <= functions
    )

    engine_paths[filename] = {
        "path": str(path),
        "sha256": sha(path.read_bytes()),
        "required_functions": sorted(required)
    }

# =====================================================
# 2. Native analytical composition.
# =====================================================

SOURCE = r'''
"""P1 joint analytical composition.
Historical engines remain unchanged.
No candidate execution or authorization.
"""

import ast
import copy
import json

import obsidia_p1_client_service_v1 as S
import obsidia_p1_reunification_v1 as U
import obsidia_p1_chain_organs_v1 as O

from . import native_product_convergence as P
from . import native_constitutional_reconciliation as C
from .native_transaction import Continuity


def check_source(source):
    P.require(
        isinstance(source, str)
        and 0 < len(source) <= 16000,
        "SOURCE_SIZE_INVALID"
    )

    try:
        tree = ast.parse(source)
    except SyntaxError:
        raise S.Refus("INVALID_PYTHON_SOURCE", 409)

    P.require(
        sum(1 for _ in ast.walk(tree)) <= 1500,
        "SOURCE_AST_LIMIT"
    )

    # Restrict the analytical service to pure,
    # integer arithmetic candidate functions.
    # No arbitrary imports, calls or execution.

    P.require(
        bool(tree.body)
        and all(
            isinstance(n, ast.FunctionDef)
            for n in tree.body
        ),
        "PURE_FUNCTION_FRAGMENT_REQUIRED"
    )

    names = [n.name for n in tree.body]

    P.require(
        len(names) == len(set(names)),
        "DUPLICATE_FUNCTION_DEFINITION"
    )

    for node in tree.body:

        P.require(
            not node.decorator_list
            and node.returns is None
            and all(
                arg.annotation is None
                for arg in node.args.args
            ),
            "ANNOTATED_OR_DECORATED_FUNCTION_REFUSED"
        )

        try:
            U.expression_depuis_fonction(node)
        except U.ReunificationError:
            raise S.Refus(
                "FUNCTION_OUTSIDE_EXACT_FRAGMENT", 409
            )

    return tree


def representation(value, source_ref):

    result = U.representer(
        value,
        source_ref=source_ref,
        relations_derivees=256
    )

    P.require(
        result["status"]
        == "REPRESENTATIONS_CONCORDANTES",
        "NATIVE_REPRESENTATION_DIVERGENCE"
    )

    return {
        key: copy.deepcopy(result[key])
        for key in (
            "status",
            "source_ref",
            "valeur_sha256",
            "ir_sha256",
            "graphe_sha256",
            "termes",
            "relations",
            "relations_derivees"
        )
    }



def observation_differences(before, after, path=()):

    if type(before) is not type(after):
        return [{
            "path": list(path),
            "kind": "TYPE_CHANGED"
        }]

    if isinstance(before, dict):

        result = []

        for key in sorted(set(before) | set(after)):

            current = path + (key,)

            if key not in before:
                result.append({
                    "path": list(current),
                    "kind": "FIELD_ADDED"
                })

            elif key not in after:
                result.append({
                    "path": list(current),
                    "kind": "FIELD_REMOVED"
                })

            else:
                result.extend(
                    observation_differences(
                        before[key],
                        after[key],
                        current
                    )
                )

        return result

    if isinstance(before, list):

        if len(before) != len(after):
            return [{
                "path": list(path),
                "kind": "COLLECTION_SIZE_CHANGED"
            }]

        result = []

        for index, (a, b) in enumerate(
            zip(before, after)
        ):
            result.extend(
                observation_differences(
                    a, b, path + (index,)
                )
            )

        return result

    if before == after:
        return []

    return [{
        "path": list(path),
        "kind": "VALUE_CHANGED",
        "before": before,
        "after": after
    }]


def temporal_metadata_change(change):

    from datetime import datetime

    if change["kind"] != "VALUE_CHANGED":
        return False

    path = change["path"]

    if not path:
        return False

    # Only explicit observation timestamps.
    # No expiry, mandate, validity, quota,
    # resource capacity or authority exclusions.

    # H.etat returns {"a": s._at(), ...}.
    # Only the exact native consultation timestamp
    # and the explicit root observation timestamp
    # are accepted as temporal metadata.
    if tuple(path) not in {
        ("native_resources", "a"),
        ("observed_at",)
    }:
        return False

    a = change.get("before")
    b = change.get("after")

    if not isinstance(a, str):
        return False

    if not isinstance(b, str):
        return False

    try:
        ta = datetime.fromisoformat(
            a.replace("Z", "+00:00")
        )
        tb = datetime.fromisoformat(
            b.replace("Z", "+00:00")
        )

        return (
            ta.tzinfo is not None
            and tb.tzinfo is not None
            and tb >= ta
        )

    except ValueError:
        return False


def compare_observations(before, after):

    changes = observation_differences(
        before, after
    )

    temporal = []
    structural = []

    for change in changes:

        if temporal_metadata_change(change):
            temporal.append(change)
        else:
            structural.append(change)

    return {
        "before_sha256": P.digest(before),
        "after_sha256": P.digest(after),
        "exactly_identical": not changes,
        "temporal_changes": temporal,
        "structural_changes": structural,
        "structural_stability": not structural,
        "comparison_scope":
            "OBSERVATION_METADATA_AND_STRUCTURE",
        "allocation_authority": "NONE"
    }


def seal(stage, payload, previous=None):

    record = {
        "stage": stage,
        "previous_sha256": previous,
        "payload": payload,
        "execution_authorized": False
    }

    record["sha256"] = P.digest(record)

    return record


def verify_chain(stages):

    previous = None

    for stage in stages:

        record = copy.deepcopy(stage)
        claimed = record.pop("sha256", None)

        if (
            claimed != P.digest(record)
            or record["previous_sha256"] != previous
            or record["execution_authorized"] is not False
        ):
            return False

        previous = claimed

    return True



def current_product_state(s, q, e):

    result = C.convergence(s, q, e)

    # Consume the current registered producers,
    # rather than their historical inventory versions.
    producers = {
        "resources": "patrimoine.inventory.resources",
        "projects": "patrimoine.inventory.projects",
        "interventions": "patrimoine.inventory.interventions"
    }

    before = Continuity(e).snapshot()
    associations = P.B.state(e)

    for field, operation in producers.items():

        P.require(
            operation in S.OPERATIONS,
            "CANONICAL_PRODUCER_MISSING"
        )

        handler = S.OPERATIONS[operation][0]

        result[field] = handler(s, q, e)

    P.require(
        Continuity(e).snapshot() == before,
        "CONTINUITY_CHANGED_DURING_CANONICAL_READ"
    )

    P.require(
        P.B.state(e) == associations,
        "ASSOCIATIONS_CHANGED_DURING_CANONICAL_READ"
    )

    P.require(
        "published_adapters" in result["resources"]
        and "published_sessions" in result["resources"],
        "CONNECTED_RESOURCES_CONTRACT_MISSING"
    )

    result["canonical_inventory_producers"] = producers

    return result


def compose(
    s, q, e,
    cid,
    objective,
    source,
    proposal,
    preserve,
    constitutional_refs
):

    P.require(
        isinstance(cid, str)
        and 0 < len(cid) <= 80,
        "INVALID_WORKSITE"
    )

    P.require(
        isinstance(objective, str)
        and 0 < len(objective) <= 500,
        "INVALID_OBJECTIVE"
    )

    original_tree = check_source(source)
    proposal_tree = check_source(proposal)

    original_names = {
        n.name for n in original_tree.body
    }

    P.require(
        isinstance(preserve, list)
        and bool(preserve)
        and len(preserve) <= 32
        and all(
            isinstance(x, str)
            and x in original_names
            for x in preserve
        )
        and len(set(preserve)) == len(preserve),
        "INVALID_PRESERVATION_REQUIREMENTS"
    )

    # No original function may silently disappear
    # from the preservation contract.

    P.require(
        set(preserve) == original_names,
        "INCOMPLETE_PRESERVATION_CONTRACT"
    )

    P.require(
        isinstance(constitutional_refs, list)
        and bool(constitutional_refs),
        "CONSTITUTIONAL_REFERENCES_REQUIRED"
    )

    before = Continuity(e).snapshot()

    # -------------------------------------------------
    # GOUVERNER: actual current organization state.
    # -------------------------------------------------

    product = current_product_state(s, q, e)

    matches = [
        item for item in product["projects"]["items"]
        if item["id"] == cid
    ]

    P.require(
        len(matches) == 1,
        "WORKSITE_NOT_IN_CURRENT_ORGANIZATION"
    )

    constitutional = C.linkage(
        s, q, e,
        "produit.composition.analyser",
        constitutional_refs
    )

    P.require(
        all(
            link["linkage_status"]
            == "EXPLICIT_REFERENCE_FOUND"
            for link in constitutional["result"]["links"]
        ),
        "UNRESOLVED_CONSTITUTIONAL_REFERENCE"
    )

    initial_resources = copy.deepcopy(
        product["resources"]
    )

    initial_interventions = copy.deepcopy(
        product["interventions"]
    )

    governance = {
        "worksite": matches[0],
        "continuity_version": before[0],
        "resources_sha256":
            P.digest(product["resources"]),
        "canonical_inventory_producers":
            product["canonical_inventory_producers"],
        "connected_resources_consumed": True,

        "interventions_sha256":
            P.digest(product["interventions"]),
        "constitution_sha256":
            constitutional["evidence_sha256"],
        "constitutional_linkage_sha256":
            constitutional["result"]["linkage_sha256"],
        "functional_contract_sha256":
            product["functional_contract"]["contract_sha256"],
        "objective": objective,
        "preserve": preserve,
        "source_sha256": U.sha(source.encode("utf-8")),
        "proposal_sha256": U.sha(proposal.encode("utf-8")),
        "mandate_for_execution": "NOT_ESTABLISHED"
    }

    stages = [
        seal("GOUVERNER", governance)
    ]

    # -------------------------------------------------
    # CONSTRUIRE: consume governance output.
    # Candidate analysis only.
    # -------------------------------------------------

    need = {
        "governance_sha256": stages[-1]["sha256"],
        "worksite": cid,
        "objective": governance["objective"],
        "functions": governance["preserve"],
        "source_sha256": governance["source_sha256"]
    }

    represented = representation(
        need, "p1:convergence05:need"
    )

    translated = U.traduire_structure(source)

    P.require(
        translated["status"]
        == "STRUCTURAL_TRANSLATION_CANDIDATE",
        "NATIVE_TRANSLATION_REFUSED"
    )

    analyzed = U.analyser_code(
        source,
        source_ref="p1:convergence05:construction"
    )

    P.require(
        analyzed["status"]
        == "CODE_ANALYSE_SANS_EXECUTION"
        and analyzed["code_execute"] is False
        and analyzed["source_sha256"]
            == need["source_sha256"],
        "CONSTRUCTION_ANALYSIS_MISMATCH"
    )

    construction = {
        "need": need,
        "representation": represented,
        "translation": translated,
        "analysis": analyzed,
        "source_sha256": need["source_sha256"],
        "preserve": need["functions"],
        "status": "ANALYTICAL_CANDIDATE_ONLY",
        "candidate_executed": False
    }

    stages.append(
        seal(
            "CONSTRUIRE",
            construction,
            stages[-1]["sha256"]
        )
    )

    # -------------------------------------------------
    # OPTIMISER: consume exact construction baseline.
    # -------------------------------------------------

    P.require(
        U.sha(source.encode("utf-8"))
        == construction["source_sha256"],
        "CONSTRUCTION_BASELINE_CHANGED"
    )

    proposed = U.analyser_code(
        proposal,
        source_ref="p1:convergence05:optimization"
    )

    induced = U.induire([
        {
            "nodes": item["noeuds"],
            "relations": item["relations"],
            "primitives": item["primitives_candidates"]
        }
        for item in (analyzed, proposed)
    ])

    preservation = U.comparer_fonctions(
        source,
        proposal,
        construction["preserve"]
    )

    before_complexity = O.complexite(source)
    after_complexity = O.complexite(proposal)

    static_delta = {
        "nodes": proposed["noeuds"] - analyzed["noeuds"],
        "instructions":
            proposed["instructions"] - analyzed["instructions"]
    }

    preserved = not preservation["non_preservees"]

    optimization = {
        "construction_sha256": stages[-1]["sha256"],
        "baseline_sha256": construction["source_sha256"],
        "proposal_sha256": proposed["source_sha256"],
        "proposal_analysis": proposed,
        "structural_induction": induced,
        "functional_preservation": preservation,
        "complexity_before": before_complexity,
        "complexity_after": after_complexity,
        "static_delta": static_delta,
        "preservation_confirmed_in_native_model":
            preserved,
        "status": (
            "CANDIDATE_PRESERVATION_CONFIRMED"
            if preserved
            else "HOLD_FUNCTIONAL_PRESERVATION"
        ),
        "runtime_performance_measured": False,
        "candidate_executed": False
    }

    stages.append(
        seal(
            "OPTIMISER",
            optimization,
            stages[-1]["sha256"]
        )
    )

    # -------------------------------------------------
    # GOUVERNER: review actual preceding results.
    # -------------------------------------------------

    P.require(
        Continuity(e).snapshot() == before,
        "CONTINUITY_CHANGED_DURING_COMPOSITION"
    )

    final_state = current_product_state(s, q, e)

    P.require(
        final_state["constitutional_evidence"][
            "entries_sha256"
        ] == governance["constitution_sha256"],
        "CONSTITUTIONAL_EVIDENCE_CHANGED"
    )

    resource_comparison = compare_observations(
        initial_resources,
        final_state["resources"]
    )

    intervention_comparison = compare_observations(
        initial_interventions,
        final_state["interventions"]
    )

    observations_stable = (
        resource_comparison["structural_stability"]
        and intervention_comparison["structural_stability"]
    )

    if not observations_stable:

        # Emit paths and types, not raw resource values.
        for name, comparison in (
            ("resources", resource_comparison),
            ("interventions", intervention_comparison)
        ):
            print(
                "OBSERVATION_DIFFERENCES=" +
                json.dumps({
                    "family": name,
                    "structural_changes": [
                        {
                            "path": row["path"],
                            "kind": row["kind"]
                        }
                        for row in comparison[
                            "structural_changes"
                        ]
                    ]
                }, ensure_ascii=False)
            )


    review = {
        "optimization_sha256": stages[-1]["sha256"],
        "initial_governance_sha256": stages[0]["sha256"],
        "continuity_version": before[0],
        "constitution_sha256":
            governance["constitution_sha256"],
        "resource_comparison": resource_comparison,
        "intervention_comparison": intervention_comparison,
        "status": (
            "HOLD_OBSERVATION_CHANGED"
            if not observations_stable
            else "CANDIDATE_READY_FOR_REVIEW"
            if preserved
            else "HOLD_FUNCTIONAL_PRESERVATION"
        ),
        "real_execution": "NOT_REQUESTED",
        "authorization": "NOT_GRANTED",
        "candidate_applied": False
    }

    stages.append(
        seal(
            "GOUVERNER_SUITE",
            review,
            stages[-1]["sha256"]
        )
    )

    P.require(
        verify_chain(stages),
        "COMPOSITION_CHAIN_INTEGRITY_FAILURE"
    )

    return {
        **P.boundary(),
        "status": review["status"],
        "scope": "ANALYTICAL_COMPOSITION_ONLY",
        "stages": stages,
        "chain_sha256": stages[-1]["sha256"],
        "chain_integrity_verified": True,
        "candidate_executed": False,
        "candidate_applied": False,
        "native_execution_rails_invoked": False,
        "historical_full_chain_replayed": False,
        "persistent_mission_binding": "NOT_ESTABLISHED",
        "independent_qualification": "NOT_ESTABLISHED"
    }


OPS = {
    "produit.composition.analyser": (
        compose,
        "ORGANISER",
        (
            "cid",
            "objective",
            "source",
            "proposal",
            "preserve",
            "constitutional_refs"
        ),
        ()
    )
}
'''

# Preserve canonical metadata types.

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

ck("CANONICAL_CONTRACT_ARITY", len(model.elts) == 4)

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

        elif isinstance(template, (ast.Set, ast.Call)):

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
                "UNKNOWN_OPERATION_METADATA"
            )

lines = SOURCE.splitlines(keepends=True)

SOURCE = (
    "".join(lines[:ops.lineno - 1])
    + ast.unparse(ops)
    + "\n"
    + "".join(lines[ops.end_lineno:])
)

APPEND = r'''

# CONVERGENCE05 joint analytical native composition
from p1_heritage_integration import native_joint_composition as _CONV05

if set(_CONV05.OPS) & set(S.OPERATIONS):
    raise RuntimeError("CONVERGENCE05_OPERATION_COLLISION")

RUNTIME_OPERATIONS.update(_CONV05.OPS)
enregistrer_operations_canoniques()
'''

original = RT.read_bytes()
candidate = original + APPEND.encode("utf-8")
module_raw = SOURCE.encode("utf-8")

compile(SOURCE, str(MODULE), "exec")
compile(candidate, str(RT), "exec")

ck("COMPILATION", True)

# =====================================================
# 3. Positive and negative cross-functional qualification.
# =====================================================

TEST = r'''
import json
import copy
import tempfile
from pathlib import Path

import obsidia_p1_canonical_runtime_v1
import obsidia_p1_client_service_v1 as S
import obsidia_p1_service_lab_v1 as L

from p1_heritage_integration import native_joint_composition as J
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


sample = {
    "observed_at": "2026-12-31T10:00:00+00:00",
    "resources": [
        {
            "id": "LAB-CPU",
            "capacity": 4,
            "available": True
        }
    ],
    "mandate": {
        "expires_at": "2026-12-31T12:00:00+00:00"
    }
}

identical = J.compare_observations(
    sample, copy.deepcopy(sample)
)

ck(
    "identical_observation_verified",
    identical["exactly_identical"]
    and identical["structural_stability"]
)

changed = copy.deepcopy(sample)

changed["observed_at"] = (
    "2026-12-31T10:00:01+00:00"
)

temporal = J.compare_observations(sample, changed)

ck(
    "temporal_observation_change_distinguished",
    temporal["structural_stability"]
    and not temporal["exactly_identical"]
    and len(temporal["temporal_changes"]) == 1
)

changed["resources"][0]["capacity"] = 2

structural = J.compare_observations(sample, changed)

ck(
    "resource_capacity_change_detected",
    structural["structural_stability"] is False
)

changed = copy.deepcopy(sample)

changed["resources"][0]["available"] = False

ck(
    "resource_availability_change_detected",
    not J.compare_observations(
        sample, changed
    )["structural_stability"]
)

changed = copy.deepcopy(sample)

changed["mandate"]["expires_at"] = (
    "2026-12-31T13:00:00+00:00"
)

ck(
    "mandate_expiry_not_ignored",
    not J.compare_observations(
        sample, changed
    )["structural_stability"]
)

changed = copy.deepcopy(sample)
changed["resources"] = []

ck(
    "resource_removal_detected",
    not J.compare_observations(
        sample, changed
    )["structural_stability"]
)

changed = copy.deepcopy(sample)
changed["unknown_field"] = True

ck(
    "unknown_field_change_detected",
    not J.compare_observations(
        sample, changed
    )["structural_stability"]
)

changed = copy.deepcopy(sample)

changed["observed_at"] = (
    "2026-12-31T09:00:00+00:00"
)

ck(
    "backward_observation_time_detected",
    not J.compare_observations(
        sample, changed
    )["structural_stability"]
)


native_sample = {
    "native_resources": {
        "a": "2026-12-31T16:16:36Z",
        "ressources": {
            "LAB-CPU": {
                "declaree": 4,
                "observee": 4,
                "verifiee": True,
                "disponible": 3,
                "reservee": 1,
                "allouee": "NONE",
                "autorisee": False
            }
        }
    },
    "published_adapters": [],
    "published_sessions": []
}

later = copy.deepcopy(native_sample)
later["native_resources"]["a"] = (
    "2026-12-31T16:16:38Z"
)

comparison = J.compare_observations(
    native_sample, later
)

ck(
    "exact_native_consultation_timestamp",
    comparison["structural_stability"]
    and not comparison["exactly_identical"]
    and len(comparison["temporal_changes"]) == 1
    and comparison["temporal_changes"][0]["path"]
        == ["native_resources", "a"]
)

for field, value in (
    ("declaree", 8),
    ("observee", 2),
    ("verifiee", False),
    ("disponible", 0),
    ("reservee", 4),
    ("allouee", "GRANTED"),
    ("autorisee", True)
):

    changed = copy.deepcopy(later)

    changed["native_resources"]["ressources"][
        "LAB-CPU"
    ][field] = value

    ck(
        "native_resource_change_detected_" + field,
        not J.compare_observations(
            native_sample, changed
        )["structural_stability"]
    )

changed = copy.deepcopy(later)
changed["native_resources"]["a"] = (
    "2026-12-31T16:16:35Z"
)

ck(
    "native_timestamp_regression_refused",
    not J.compare_observations(
        native_sample, changed
    )["structural_stability"]
)

changed = copy.deepcopy(later)
changed["native_resources"]["a"] = "INVALID"

ck(
    "invalid_native_timestamp_refused",
    not J.compare_observations(
        native_sample, changed
    )["structural_stability"]
)

for field in (
    "published_adapters",
    "published_sessions"
):

    changed = copy.deepcopy(later)
    changed[field] = [{"ref": "LAB-NEW"}]

    ck(
        "publication_change_detected_" + field,
        not J.compare_observations(
            native_sample, changed
        )["structural_stability"]
    )

# An unrelated field named "a" must never be ignored.

unrelated = {
    "mandate": {
        "a": "2026-12-31T16:16:36Z"
    }
}

changed = copy.deepcopy(unrelated)
changed["mandate"]["a"] = (
    "2026-12-31T16:16:38Z"
)

ck(
    "unrelated_timestamp_not_excluded",
    not J.compare_observations(
        unrelated, changed
    )["structural_stability"]
)

ck("canonical_count_162", len(S.OPERATIONS) == 162)

ck(
    "native_composition_registered",
    S.OPERATIONS["produit.composition.analyser"][0]
    is J.compose
)

with tempfile.TemporaryDirectory(
    prefix="p1-convergence05-"
) as temp:

    svc = S.Service(Path(temp))

    try:
        org = "org:convergence05-a"
        foreign = "org:convergence05-b"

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
                "name": "Composition native",
                "objective": "Preservation exacte"
            }
        )

        before = Continuity(ea).snapshot()

        args = {
            "cid": "LAB-A",
            "objective": "Preserver le calcul entier",
            "source": (
                "def calcul(x):\n"
                "    return x + x\n"
            ),
            "proposal": (
                "def calcul(x):\n"
                "    return 2 * x\n"
            ),
            "preserve": ["calcul"],
            "constitutional_refs": ["ART-1"]
        }

        result = call(
            a,
            "produit.composition.analyser",
            args
        )

        stages = result["stages"]

        ck(
            "four_joint_stages",
            [x["stage"] for x in stages] == [
                "GOUVERNER",
                "CONSTRUIRE",
                "OPTIMISER",
                "GOUVERNER_SUITE"
            ]
        )

        ck(
            "governance_consumed_by_construction",
            stages[1]["payload"]["need"][
                "governance_sha256"
            ] == stages[0]["sha256"]
        )

        ck(
            "construction_consumed_by_optimization",
            stages[2]["payload"][
                "construction_sha256"
            ] == stages[1]["sha256"]
        )

        ck(
            "optimization_consumed_by_review",
            stages[3]["payload"][
                "optimization_sha256"
            ] == stages[2]["sha256"]
        )

        ck(
            "native_dual_representation",
            stages[1]["payload"]["representation"][
                "status"
            ] == "REPRESENTATIONS_CONCORDANTES"
        )

        ck(
            "native_structural_translation",
            stages[1]["payload"]["translation"][
                "status"
            ] == "STRUCTURAL_TRANSLATION_CANDIDATE"
        )

        ck(
            "native_code_reconstruction",
            stages[1]["payload"]["analysis"][
                "reconstruction_par_graphe"
            ] is True
        )

        ck(
            "native_induction",
            stages[2]["payload"]["structural_induction"][
                "status"
            ] == "FORME_INDUITE_CANDIDATE"
        )

        ck(
            "native_exact_preservation",
            stages[2]["payload"][
                "preservation_confirmed_in_native_model"
            ] is True
        )


        review = stages[3]["payload"]

        ck(
            "both_resource_observations_accounted",
            review["resource_comparison"][
                "before_sha256"
            ] == stages[0]["payload"][
                "resources_sha256"
            ]
        )

        ck(
            "both_intervention_observations_accounted",
            review["intervention_comparison"][
                "before_sha256"
            ] == stages[0]["payload"][
                "interventions_sha256"
            ]
        )


        ck(
            "canonical_connected_resources_consumed",
            stages[0]["payload"][
                "connected_resources_consumed"
            ] is True
            and stages[0]["payload"][
                "canonical_inventory_producers"
            ]["resources"]
                == "patrimoine.inventory.resources"
        )

        ck(
            "resource_structure_stable",
            review["resource_comparison"][
                "structural_stability"
            ] is True
        )

        ck(
            "intervention_structure_stable",
            review["intervention_comparison"][
                "structural_stability"
            ] is True
        )

        ck(
            "candidate_review_only",
            result["status"]
            == "CANDIDATE_READY_FOR_REVIEW"
        )

        ck(
            "native_chain_integrity",
            J.verify_chain(stages)
        )

        ck(
            "no_execution",
            result["candidate_executed"] is False
            and result["candidate_applied"] is False
            and result["execution_authorized"] is False
        )

        ck(
            "no_false_performance_claim",
            stages[2]["payload"][
                "runtime_performance_measured"
            ] is False
        )

        altered = copy.deepcopy(stages)
        altered[1]["payload"]["source_sha256"] = "0" * 64

        ck(
            "altered_chain_detected",
            J.verify_chain(altered) is False
        )

        bad = copy.deepcopy(args)

        bad["proposal"] = (
            "def calcul(x):\n"
            "    return 3 * x\n"
        )

        negative = call(
            a,
            "produit.composition.analyser",
            bad
        )

        ck(
            "functional_counterexample_hold",
            negative["status"]
            == "HOLD_FUNCTIONAL_PRESERVATION"
        )

        ck(
            "counterexample_not_authorized",
            negative["execution_authorized"] is False
        )

        bad = copy.deepcopy(args)
        bad["constitutional_refs"] = ["ART-UNKNOWN"]

        refused(
            "unknown_constitutional_ref_refused",
            lambda: call(
                a,
                "produit.composition.analyser",
                bad
            )
        )

        bad = copy.deepcopy(args)
        bad["preserve"] = []

        refused(
            "missing_preservation_contract_refused",
            lambda: call(
                a,
                "produit.composition.analyser",
                bad
            )
        )

        bad = copy.deepcopy(args)
        bad["source"] = "import os\n"

        refused(
            "arbitrary_module_refused",
            lambda: call(
                a,
                "produit.composition.analyser",
                bad
            )
        )

        refused(
            "foreign_worksite_refused",
            lambda: call(
                other,
                "produit.composition.analyser",
                args
            )
        )

        refused(
            "reader_composition_refused",
            lambda: call(
                reader,
                "produit.composition.analyser",
                args
            )
        )

        ck(
            "continuity_preserved",
            Continuity(ea).snapshot() == before
        )

        ck(
            "release_hold",
            result["release"] == "HOLD"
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
        "new_files": [str(MODULE)],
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

    status = "PASS"

except Exception as exc:

    error = repr(exc)
    print("ERROR=", error)

    rollback = "PERFORMED"

    for path, raw in reversed(list(installed.items())):

        if not path.exists() or path.read_bytes() != raw:
            rollback = "CONCURRENT_CHANGE_REVIEW_REQUIRED"
            continue

        if path == RT:
            atomic(RT, original)
        else:
            path.unlink()

report = {
    "schema": "p1/convergence05/1",
    "status": status,
    "baseline": head,
    "created_at": datetime.now(
        timezone.utc
    ).isoformat(),
    "checks": checks,
    "functional_checks": functional,
    "error": error,
    "rollback": rollback,
    "historical_engines": engine_paths,
    "installed_files": (
        {
            str(path): sha(path.read_bytes())
            for path in installed
        }
        if status == "PASS" else {}
    ),
    "metrics": {
        "canonical_operations":
            162 if status == "PASS" else None,
        "constitutional_entries": 105,
        "commercial_functions": 15,
        "technical_capabilities": 27,
        "analytical_composition_stages":
            4 if status == "PASS" else 0,
        "historical_engines_reconstructed": 0
    },
    "frontiers": {
        "full_native_govern_build_optimize_chain":
            "NOT_RECONNECTED",
        "historical_functional_matrix_calculation":
            "NOT_CONNECTED",
        "persistent_mission_binding":
            "NOT_ESTABLISHED",
        "native_scheduler_consumption":
            "NOT_ESTABLISHED",
        "independent_qualification":
            "NOT_ESTABLISHED",
        "requirements_18_correspondence": "OPEN",
        "lots_26_correspondence": "OPEN"
    },
    "runtime_mutation": status == "PASS",
    "kx108_mutation": False,
    "constitution_mutation": False,
    "frontend_mutation": False,
    "release": "HOLD"
}

save(REPORT, report)

print("\n=== CONVERGENCE_05 RESULT ===")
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

