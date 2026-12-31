import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT / "P1_NATIVE09E.py"

MODULE = '''
import ast
import hashlib
import importlib.util
import sys
from pathlib import Path
from copy import deepcopy

import obsidia_p1_functional_reunification_v1 as REU
import obsidia_p1_longitudinal_v1 as LONG

from . import native_business_composition as BC
from . import native_business_persistence as BP
from . import native_business_qualification as BQ
from . import native_business_unified as BU
from .native_checkpoints import require

GENRE = "patrimoine_acquis_structurel"
POLICY = "P1-NATIVE11C-1"

ROOT = Path(__file__).resolve().parents[1]


def valid_state(state):
    require(
        state.get("policy_version") == BU.POLICY
    )

    require(not BQ.validate_state(state))

    require(
        state.get("producer_fingerprints")
        == BP.fingerprints()
    )

    require(
        len(state["results"]) == len(state["nodes"])
    )

    for node in state["nodes"]:
        nid = node["id"]
        row = state["results"][nid]

        require(
            row["nature"]
            == "RESULTAT_EFFECTIVEMENT_PRODUIT"
        )

        parents = {
            link["from"]
            for link in state["links"]
            if link["to"] == nid
        }

        require(
            set(row["dependencies"]) == parents
        )

        require(
            row["producer_key"] == node["producer"]
        )

    return state


def acquire(s, q, e, ref, expected, acquis_ref):
    BP.identity(acquis_ref)

    source = BP.read(s, q, e, ref)

    require(source["version"] == expected)

    state = valid_state(source["state"])

    body = {
        "schema": "p1/native11c/acquis/1",
        "source_ref": ref,
        "source_version": expected,
        "source_sha256": BC.digest(state),
        "state": deepcopy(state),
        "policy": POLICY,
        "authority": "NONE",
        "execution_authorized": False,
        "release": "HOLD"
    }

    BC.bounded(body)

    old = e.trouver(GENRE, acquis_ref)

    if old:
        require(old["corps"] == body)

        return {
            "ref": acquis_ref,
            "version": old["version"],
            "acquis": old["corps"]
        }

    saved = e.ecrire(
        GENRE, acquis_ref, body, attendu=0
    )

    return {
        "ref": acquis_ref,
        "version": saved["version"],
        "acquis": body
    }


def read_acquis(s, q, e, ref):
    BP.identity(ref)

    saved = e.lire(GENRE, ref)
    body = saved["corps"]

    require(
        BC.digest(body["state"])
        == body["source_sha256"]
    )

    return {
        "ref": ref,
        "version": saved["version"],
        "acquis": body
    }


def result_signature(state):
    return {
        nid: {
            "nature": row["nature"],
            "inputs_sha256": row.get("inputs_sha256"),
            "output_sha256": row.get("output_sha256"),
            "dependencies": row.get("dependencies")
        }
        for nid, row in state["results"].items()
    }


def reuse(s, q, e, ref, target_ref, changes=None):
    BP.identity(target_ref)

    require(
        e.trouver(BP.GENRE, target_ref) is None
    )

    acquis = read_acquis(s, q, e, ref)["acquis"]
    previous = valid_state(acquis["state"])

    nodes = deepcopy(previous["nodes"])
    links = deepcopy(previous["links"])

    changes = changes or {}

    require(isinstance(changes, dict))

    require(
        set(changes)
        <= {node["id"] for node in nodes}
    )

    seeds = []

    for node in nodes:
        nid = node["id"]

        if nid in changes:
            require(isinstance(changes[nid], dict))

            if node["args"] != changes[nid]:
                node["args"] = deepcopy(changes[nid])
                seeds.append(nid)

    state = BP.compute(
        nodes, links, previous, seeds
    )

    valid_state(state)

    state["acquis_provenance"] = {
        "ref": ref,
        "source_ref": acquis["source_ref"],
        "source_version": acquis["source_version"],
        "source_sha256": acquis["source_sha256"]
    }

    saved = BP.persist(
        e, target_ref, state, 0
    )

    saved["reuse_measurement"] = {
        "actual_producer_calls": sum(
            state["call_counts"].get(nid, 0)
            - previous["call_counts"].get(nid, 0)
            for nid in state["results"]
        ),
        "reused_nodes": state["reused"],
        "recalculated_nodes": state["recalculated"],
        "measurement_kind": "OBSERVED_RUNTIME_CALLS"
    }

    return saved


def ablation(s, q, e, ref):
    acquis = read_acquis(s, q, e, ref)["acquis"]
    previous = valid_state(acquis["state"])

    nodes = previous["nodes"]
    links = previous["links"]

    cold = BP.compute(
        deepcopy(nodes),
        deepcopy(links)
    )

    warm = BP.compute(
        deepcopy(nodes),
        deepcopy(links),
        deepcopy(previous),
        []
    )

    valid_state(cold)
    valid_state(warm)

    cold_calls = sum(cold["call_counts"].values())

    warm_calls = sum(
        warm["call_counts"].get(nid, 0)
        - previous["call_counts"].get(nid, 0)
        for nid in warm["results"]
    )

    equivalent = (
        result_signature(cold)
        == result_signature(warm)
    )

    return {
        "status": (
            "EQUIVALENT_OBSERVED_RESULTS"
            if equivalent
            else "HOLD_RESULT_DIVERGENCE"
        ),
        "equivalent": equivalent,
        "cold_calls": cold_calls,
        "warm_calls": warm_calls,
        "calls_avoided": (
            cold_calls - warm_calls
            if equivalent else None
        ),
        "cold_signature": result_signature(cold),
        "warm_signature": result_signature(warm),
        "measurement_kind": "OBSERVED_RUNTIME_CALLS",
        "authority": "NONE",
        "execution_authorized": False,
        "release": "HOLD"
    }


def reunification_structure(s, q, e, contract):
    BC.bounded(contract)

    require(isinstance(contract, dict))

    # Native structural stages only.
    # No execution of supplied source code.
    # Preserve the original native declaration.
    # contrat() returns a validation summary,
    # not a replacement declaration.
    c = deepcopy(contract)

    require(not c.get("cas"))

    validation = REU.contrat(c)

    require(
        validation["autorise_une_modification"]
        is False
    )

    inv = REU.inventorier(c)
    cla = REU.classer(inv)

    cmp = REU.comparer(inv, cla, {})
    prop = REU.proposer(inv, cmp, c)

    comp = REU.composer(inv, prop, {})

    ast.parse(comp["source"])

    represented = {
        uid
        for row in comp["provenance"]
        for uid in row["represente"]
    }

    all_units = set(inv["unites"])
    omitted = sorted(all_units - represented)

    result = {
        "status": "HOLD_QUALIFICATION_COMPORTEMENTALE",
        "inventory_count": len(all_units),
        "represented_count": len(represented),
        "unrepresented_units": omitted,
        "divergences": prop["decisions_humaines"],
        "excluded_units": comp["ecartees"],
        "composition": comp,
        "source_executed": False,
        "candidate_applied": False,
        "behavioral_qualification": "NOT_RUN",
        "authority": "NONE",
        "execution_authorized": False,
        "release": "HOLD"
    }

    BC.bounded(result)

    return result


def local_module_path(name):
    if not name:
        return None

    parts = name.split(".")

    candidates = [
        ROOT.joinpath(*parts).with_suffix(".py"),
        ROOT.joinpath(*parts, "__init__.py")
    ]

    for path in candidates:
        if path.is_file():
            return path.resolve()

    return None


def dependency_inventory():
    pending = []

    for key, entry in BC.PRODUCERS.items():
        fn, module, name = entry

        pending.append(module)
        pending.append(fn.__module__)

    pending.extend([
        BC.__name__,
        BP.__name__,
        BQ.__name__,
        BU.__name__,
        REU.__name__,
        LONG.__name__
    ])

    seen = set()
    files = {}
    external = set()
    dynamic = []
    unresolved_relative = []

    while pending:
        module = pending.pop()

        if module in seen:
            continue

        seen.add(module)

        require(len(seen) <= 4096)

        path = local_module_path(module)

        if path is None:
            external.add(module)
            continue

        raw = path.read_bytes()

        require(len(raw) <= 4 * 1024 * 1024)

        relative = path.relative_to(ROOT).as_posix()

        files[relative] = hashlib.sha256(
            raw
        ).hexdigest()

        tree = ast.parse(
            raw.decode("utf-8-sig")
        )

        package = (
            module
            if path.name == "__init__.py"
            else module.rpartition(".")[0]
        )

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                pending.extend(
                    alias.name
                    for alias in node.names
                )

            elif isinstance(node, ast.ImportFrom):
                name = node.module or ""

                if node.level:
                    try:
                        name = importlib.util.resolve_name(
                            "." * node.level + name,
                            package
                        )
                    except (ImportError, ValueError):
                        unresolved_relative.append({
                            "file": relative,
                            "line": node.lineno
                        })
                        continue

                if name:
                    pending.append(name)

                for alias in node.names:
                    child = (
                        name + "." + alias.name
                        if name else alias.name
                    )

                    if local_module_path(child):
                        pending.append(child)

            elif isinstance(node, ast.Call):
                func = node.func

                fname = (
                    func.id
                    if isinstance(func, ast.Name)
                    else func.attr
                    if isinstance(func, ast.Attribute)
                    else ""
                )

                if fname in (
                    "__import__",
                    "import_module",
                    "exec",
                    "eval",
                    "run_path",
                    "spec_from_file_location"
                ):
                    dynamic.append({
                        "file": relative,
                        "line": node.lineno,
                        "kind": fname
                    })

    manifest = {
        "files": dict(sorted(files.items())),
        "external_modules": sorted(external),
        "dynamic_sites": sorted(
            dynamic,
            key=lambda x: (
                x["file"], x["line"], x["kind"]
            )
        ),
        "unresolved_relative": unresolved_relative
    }

    return {
        "manifest": manifest,
        "manifest_sha256": BC.digest(manifest),
        "file_count": len(files),
        "coverage": "STATIC_LOCAL_IMPORTS_ONLY",
        "complete_transitive_proof": False,
        "release": "HOLD"
    }


def dependencies(s, q, e):
    return dependency_inventory()


def boundaries(s, q, e):
    return {
        "persistent_acquis": "CONNECTED",
        "runtime_ablation": "AVAILABLE",
        "historical_u48": "DECLARATIVE_NOT_MEASURED",
        "reunification_structure": "CONNECTED",
        "behavioral_qualification": "HOLD",
        "udip_authentic_proof_resolution": "OPEN",
        "obsidure_real_confinement": "OPEN",
        "scheduler_worker_binding": "OPEN",
        "transitive_fingerprint_enforcement": "OPEN",
        "dependency_inventory": "STATIC_AVAILABLE",
        "independent_qualification": False,
        "closure_allowed": False,
        "authority": "NONE",
        "execution_authorized": False,
        "release": "HOLD"
    }


OPS = {
    "patrimoine.acquis.capitaliser": (
        acquire, "PILOTER",
        ("ref", "expected", "acquis_ref"), ()
    ),
    "patrimoine.acquis.lire": (
        read_acquis, "LIRE", ("ref",), ()
    ),
    "patrimoine.acquis.reutiliser": (
        reuse, "PILOTER",
        ("ref", "target_ref"), ("changes",)
    ),
    "patrimoine.acquis.ablation": (
        ablation, "PILOTER", ("ref",), ()
    ),
    "patrimoine.reunification.composer_structure": (
        reunification_structure,
        "PILOTER", ("contract",), ()
    ),
    "patrimoine.dependances.inventorier": (
        dependencies, "LIRE", (), ()
    ),
    "patrimoine.integration.frontieres": (
        boundaries, "LIRE", (), ()
    )
}
'''

TESTS = '''
            from copy import deepcopy

            from p1_heritage_integration import (
                native_business_composition as BC,
                native_business_persistence as BP,
                native_business_unified as BU,
                native_business_acquis as BA
            )

            good = {
                "A": [{
                    "id": "limit",
                    "value": 10,
                    "satisfied": True
                }]
            }

            bad = deepcopy(good)

            bad["B"] = [{
                "id": "limit",
                "value": 20,
                "satisfied": True
            }]

            nodes = [
                {
                    "id": "U",
                    "producer": "UDIP_CONSTRAINTS",
                    "args": {"constraints": good}
                },
                {
                    "id": "R",
                    "producer": "RESOURCES_ESTIMATE",
                    "args": {
                        "mesures": [
                            {
                                "duree_h": x,
                                "evidence_ref": "LAB-" + str(x)
                            }
                            for x in (1, 2, 3)
                        ]
                    }
                }
            ]

            links = [{
                "from": "U",
                "to": "R",
                "type": "DEPENDANCE_OBLIGATOIRE"
            }]

            check(
                "native11b_policy_active",
                BC.compose is BU.strict_compose
                and BP.compute is BU.compute
            )

            created = call(
                "composition.creer",
                ref="LAB-N11C-SOURCE",
                nodes=nodes,
                links=links
            )

            check(
                "source_native_results",
                created["state"]["results"]["R"][
                    "value"
                ]["duree_h"] == 2
            )

            original_hash = BC.digest(
                created["state"]
            )

            acquired = call(
                "acquis.capitaliser",
                ref="LAB-N11C-SOURCE",
                expected=1,
                acquis_ref="LAB-N11C-ACQUIS"
            )

            check(
                "acquis_persisted",
                acquired["version"] == 1
                and acquired["acquis"]["source_sha256"]
                == original_hash
            )

            repeat = call(
                "acquis.capitaliser",
                ref="LAB-N11C-SOURCE",
                expected=1,
                acquis_ref="LAB-N11C-ACQUIS"
            )

            check(
                "acquisition_idempotent",
                repeat == acquired
            )

            measured = call(
                "acquis.ablation",
                ref="LAB-N11C-ACQUIS"
            )

            print(
                "ABLATION=",
                json.dumps(measured, default=str)
            )

            check(
                "cold_warm_output_equivalence",
                measured["equivalent"]
            )

            check(
                "actual_calls_measured",
                measured["cold_calls"] == 2
                and measured["warm_calls"] == 0
                and measured["calls_avoided"] == 2
            )

            reused = call(
                "acquis.reutiliser",
                ref="LAB-N11C-ACQUIS",
                target_ref="LAB-N11C-REUSE"
            )

            check(
                "persistent_reuse_without_recalculation",
                reused["version"] == 1
                and reused["reuse_measurement"][
                    "actual_producer_calls"
                ] == 0
            )

            check(
                "reuse_provenance_preserved",
                reused["state"]["acquis_provenance"][
                    "source_sha256"
                ] == original_hash
            )

            variation = call(
                "acquis.reutiliser",
                ref="LAB-N11C-ACQUIS",
                target_ref="LAB-N11C-VARIATION",
                changes={
                    "R": {
                        "mesures": [
                            {
                                "duree_h": x,
                                "evidence_ref": "VAR-" + str(x)
                            }
                            for x in (4, 5, 6)
                        ]
                    }
                }
            )

            check(
                "variation_selective_recalculation",
                variation["state"]["reused"] == ["U"]
                and variation["state"]["recalculated"]
                == ["R"]
                and variation["state"]["results"]["R"][
                    "value"
                ]["duree_h"] == 5
            )

            try:
                call(
                    "acquis.reutiliser",
                    ref="LAB-N11C-ACQUIS",
                    target_ref="LAB-N11C-INCOMPATIBLE",
                    changes={
                        "U": {"constraints": bad}
                    }
                )
                refused = False
            except C.Refus:
                refused = True

            check(
                "incompatible_acquis_transfer_refused",
                refused
            )

            e_lab = svc.espace(org, "actor:a")

            check(
                "refused_transfer_not_persisted",
                e_lab.trouver(
                    BP.GENRE,
                    "LAB-N11C-INCOMPATIBLE"
                ) is None
            )

            broken = deepcopy(created["state"])
            broken["results"]["R"]["dependencies"] = {}

            try:
                BA.valid_state(broken)
                refused = False
            except C.Refus:
                refused = True

            check(
                "missing_dependency_detected",
                refused
            )

            check(
                "original_generation_unchanged",
                BC.digest(
                    call(
                        "composition.lire",
                        ref="LAB-N11C-SOURCE",
                        version=1
                    )["state"]
                ) == original_hash
            )

            # Recover the exact historical NATIVE10D
            # laboratory contract without guessing
            # source schemas.
            import ast

            patch10d = (
                Path(__file__).resolve().parent
                / "P1_NATIVE10D.py"
            )

            require_source = patch10d.is_file()

            check(
                "historical_reunification_fixture_available",
                require_source
            )

            wrapper_tree = ast.parse(
                patch10d.read_text(
                    encoding="utf-8-sig"
                )
            )

            historical_tests = None

            for statement in wrapper_tree.body:
                if isinstance(statement, ast.Assign):
                    if any(
                        isinstance(t, ast.Name)
                        and t.id == "TESTS"
                        for t in statement.targets
                    ):
                        historical_tests = ast.literal_eval(
                            statement.value
                        )
                        break

            check(
                "historical_test_source_recovered",
                isinstance(historical_tests, str)
            )

            import textwrap

            fixture_tree = ast.parse(
                textwrap.dedent(historical_tests)
            )

            contracts = []

            for n in ast.walk(fixture_tree):
                if not isinstance(n, ast.Dict):
                    continue

                keys = {
                    k.value
                    for k in n.keys
                    if isinstance(k, ast.Constant)
                    and isinstance(k.value, str)
                }

                if not {
                    "sources",
                    "conditions_de_qualification",
                    "conditions_d_arret"
                }.issubset(keys):
                    continue

                try:
                    candidate = ast.literal_eval(n)
                except (ValueError, TypeError):
                    continue

                if isinstance(candidate, dict):
                    contracts.append(candidate)

            check(
                "historical_literal_contract_recovered",
                len(contracts) > 0
            )

            contract = deepcopy(contracts[0])

            # This pass is structural only.
            contract["cas"] = {}

            reunion = call(
                "reunification.composer_structure",
                contract=contract
            )

            check(
                "native_structural_composition_produced",
                reunion["inventory_count"] > 0
                and reunion["represented_count"] > 0
            )

            check(
                "candidate_not_executed_or_applied",
                reunion["source_executed"] is False
                and reunion["candidate_applied"] is False
                and reunion["behavioral_qualification"]
                == "NOT_RUN"
            )

            check(
                "native_unit_accounting",
                reunion["inventory_count"]
                == reunion["represented_count"]
                + len(reunion["unrepresented_units"])
            )

            dep = call(
                "dependances.inventorier"
            )

            dep2 = call(
                "dependances.inventorier"
            )

            check(
                "dependency_manifest_deterministic",
                dep["manifest_sha256"]
                == dep2["manifest_sha256"]
            )

            check(
                "dependency_inventory_nonempty",
                dep["file_count"] >= 5
            )

            check(
                "no_false_transitive_completeness",
                dep["complete_transitive_proof"] is False
            )

            front = call(
                "integration.frontieres"
            )

            check(
                "remaining_boundaries_explicit",
                front["scheduler_worker_binding"] == "OPEN"
                and front["obsidure_real_confinement"] == "OPEN"
                and not front["closure_allowed"]
            )

            svc.fermer()
            svc = C.Service(db)
            a = svc.operateur(org, "actor:a")

            restored = call(
                "acquis.lire",
                ref="LAB-N11C-ACQUIS"
            )

            check(
                "acquis_survives_restart",
                restored == acquired
            )

            after_restart = call(
                "acquis.ablation",
                ref="LAB-N11C-ACQUIS"
            )

            check(
                "reuse_measurement_survives_restart",
                after_restart["equivalent"]
                and after_restart["warm_calls"] == 0
            )

            check(
                "release_hold_preserved",
                front["release"] == "HOLD"
                and front["authority"] == "NONE"
                and not front["execution_authorized"]
            )
'''


def build():
    if not BASE.is_file():
        raise RuntimeError(
            "NATIVE09E_INSTALLER_MISSING"
        )

    source = BASE.read_text(
        encoding="utf-8-sig"
    )

    source, count = re.subn(
        r"(?m)^MODULE=.*$",
        lambda _: "MODULE=" + json.dumps(MODULE),
        source,
        count=1
    )

    if count != 1:
        raise RuntimeError(
            "MODULE_TEMPLATE_MISMATCH"
        )

    replacements = {
        "native_lot06.py":
            "native_business_acquis.py",
        "native_lot06 import OPS":
            "native_business_acquis import OPS",
        "NATIVE09E": "NATIVE11C",
        "native09e": "native11c",
        "_NATIVE09D_OPS": "_NATIVE11B_OPS",
        "native09d_present": "native11b_present"
    }

    for old, new in replacements.items():
        source = source.replace(old, new)

    start = source.index(
        '            o=mut("operation.planifier"'
    )

    end = source.index(
        "        finally: svc.fermer()",
        start
    )

    source = (
        source[:start]
        + TESTS
        + source[end:]
    )

    source = source.replace(
        "except Exception as exc:\n"
        "    report[",
        "except Exception as exc:\n"
        "    import traceback\n"
        "    traceback.print_exc()\n"
        "    report[",
        1
    )

    return compile(
        source,
        str(Path(__file__).resolve()),
        "exec"
    )


if __name__ == "__main__":
    exec(build(), globals())
