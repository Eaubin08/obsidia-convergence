import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT / "P1_NATIVE09E.py"

MODULE = '''
import hashlib
import importlib
import json
import re
from copy import deepcopy
from pathlib import Path

from .native_checkpoints import require
from .native_business_composition import (
    compose, PRODUCERS, digest, bounded
)

from obsidia_p1_canonical_runtime_v1 import (
    valider_graphe_generique
)

GENRE = "patrimoine_composition_native"


def identity(ref):
    require(isinstance(ref, str))
    require(
        re.fullmatch(
            r"[A-Za-z0-9_-]{1,80}", ref
        ) is not None
    )


def fingerprints():
    result = {}

    for name, (_, module, function) in PRODUCERS.items():
        mod = importlib.import_module(module)
        path = Path(mod.__file__)

        result[name] = {
            "module": module,
            "function": function,
            "sha256": hashlib.sha256(
                path.read_bytes()
            ).hexdigest()
        }

    return result


def affected_nodes(nodes, links, seeds):
    known = {n["id"] for n in nodes}

    require(set(seeds) <= known)

    affected = set(seeds)
    queue = list(seeds)

    while queue:
        cur = queue.pop(0)

        for link in links:
            if link["from"] != cur:
                continue

            if link["to"] not in affected:
                affected.add(link["to"])
                queue.append(link["to"])

    return affected


def validate_graph(nodes, links):
    bounded(nodes)
    bounded(links)

    require(isinstance(nodes, list))
    require(isinstance(links, list))
    require(0 < len(nodes) <= 24)
    require(len(links) <= 96)

    for node in nodes:
        identity(node["id"])

        require(
            set(node) == {"id", "producer", "args"}
        )

        require(node["producer"] in PRODUCERS)
        require(isinstance(node["args"], dict))

    val = valider_graphe_generique(
        [
            {
                "id": n["id"],
                "entrees": n["args"]
            }
            for n in nodes
        ],
        links
    )

    require(val["valide"] is True)


def compute(nodes, links, previous=None, seeds=None):
    validate_graph(nodes, links)

    current_fp = fingerprints()

    previous = previous or {}
    old_results = previous.get("results", {})
    old_fp = previous.get("producer_fingerprints", {})

    if seeds is None:
        seeds = {n["id"] for n in nodes}
    else:
        seeds = set(seeds)

    # A changed producer invalidates its consumers.
    for n in nodes:
        p = n["producer"]

        if current_fp[p] != old_fp.get(p):
            seeds.add(n["id"])

        if n["id"] not in old_results:
            seeds.add(n["id"])

        elif old_results[n["id"]]["nature"] != (
            "RESULTAT_EFFECTIVEMENT_PRODUIT"
        ):
            seeds.add(n["id"])

    affected = affected_nodes(
        nodes, links, seeds
    )

    # Reuse the NATIVE10B evaluator.
    # Cached outputs are admitted only when their
    # actual resolved inputs remain identical.
    calls = {}
    reused = set()
    actual_calls = set()

    registry = {}

    for node in nodes:
        nid = node["id"]
        producer = node["producer"]

        fn, module, function = PRODUCERS[producer]

        def handler(
            args,
            nid=nid,
            fn=fn
        ):
            old = old_results.get(nid)

            if nid not in affected:
                require(old is not None)

                require(
                    old["nature"] ==
                    "RESULTAT_EFFECTIVEMENT_PRODUIT"
                )

                require(
                    old["inputs_sha256"] == digest(args)
                )

                require(
                    old["output_sha256"]
                    == digest(old["value"])
                )

                reused.add(nid)

                return deepcopy(old["value"])

            calls[nid] = calls.get(nid, 0) + 1
            actual_calls.add(nid)

            return fn(args)

        registry[nid] = (
            handler, module, function
        )

    projected = [
        {
            "id": n["id"],
            "producer": n["id"],
            "args": deepcopy(n["args"])
        }
        for n in nodes
    ]

    out = compose(
        projected, links, registry
    )

    results = out["results"]

    # Every current result belongs to this generation.
    # Blocked nodes never expose a previous output.
    for nid, row in results.items():
        if row["nature"] != (
            "RESULTAT_EFFECTIVEMENT_PRODUIT"
        ):
            row["usable"] = False
        else:
            row["usable"] = True

        row["producer_key"] = next(
            n["producer"]
            for n in nodes
            if n["id"] == nid
        )

    totals = dict(previous.get("call_counts", {}))

    for node in nodes:
        nid = node["id"]

        totals[nid] = (
            totals.get(nid, 0)
            + calls.get(nid, 0)
        )

    return {
        "schema": "p1/native10/composition-state/1",
        "nodes": deepcopy(nodes),
        "links": deepcopy(links),
        "producer_fingerprints": current_fp,
        "results": results,
        "order": out["order"],
        "affected": sorted(affected),
        "recalculated": sorted(actual_calls),
        "reused": sorted(reused),
        "call_counts": totals,
        "status": out["status"],
        "qualification": "NOT_ESTABLISHED",
        "authority": "NONE",
        "execution_authorized": False,
        "release": "HOLD"
    }


def persist(e, ref, body, expected):
    bounded(body)

    require(
        len(json.dumps(
            body,
            ensure_ascii=False
        ).encode("utf-8")) <= 512000
    )

    obj = e.ecrire(
        GENRE,
        ref,
        body,
        attendu=expected
    )

    return {
        "ref": ref,
        "version": obj["version"],
        "sha": obj["sha"],
        "state": body
    }


def create(s, q, e, ref, nodes, links):
    identity(ref)

    require(
        not e.trouver(GENRE, ref)
    )

    body = compute(nodes, links)

    return persist(e, ref, body, 0)


def read(s, q, e, ref, version=None):
    identity(ref)

    obj = e.lire(GENRE, ref, version)

    return {
        "ref": ref,
        "version": obj["version"],
        "sha": obj["sha"],
        "state": obj["corps"]
    }


def revise(s, q, e, ref, expected, changes):
    identity(ref)

    require(type(expected) is int)

    obj = e.lire(GENRE, ref)

    require(obj["version"] == expected)

    old = obj["corps"]

    require(isinstance(changes, dict))
    require(0 < len(changes) <= 24)

    bounded(changes)

    nodes = deepcopy(old["nodes"])
    by_id = {n["id"]: n for n in nodes}

    require(set(changes) <= set(by_id))

    seeds = set()

    for nid, args in changes.items():
        require(isinstance(args, dict))

        if args != by_id[nid]["args"]:
            by_id[nid]["args"] = deepcopy(args)
            seeds.add(nid)

    body = compute(
        nodes,
        old["links"],
        previous=old,
        seeds=seeds
    )

    return persist(
        e, ref, body, expected
    )


def impact(s, q, e, ref, nodes):
    identity(ref)

    require(isinstance(nodes, list))

    obj = e.lire(GENRE, ref)
    body = obj["corps"]

    affected = affected_nodes(
        body["nodes"],
        body["links"],
        nodes
    )

    known = {n["id"] for n in body["nodes"]}

    return {
        "version": obj["version"],
        "affected": sorted(affected),
        "preserved": sorted(known - affected),
        "authority": "NONE",
        "execution_authorized": False
    }


OPS = {
    "patrimoine.composition.creer": (
        create,
        "PILOTER",
        ("ref", "nodes", "links"),
        ()
    ),
    "patrimoine.composition.lire": (
        read,
        "LIRE",
        ("ref",),
        ("version",)
    ),
    "patrimoine.composition.reviser": (
        revise,
        "PILOTER",
        ("ref", "expected", "changes"),
        ()
    ),
    "patrimoine.composition.impact": (
        impact,
        "LIRE",
        ("ref", "nodes"),
        ()
    )
}
'''

TESTS = '''
            from p1_heritage_integration.native_business_persistence import (
                compute, affected_nodes, fingerprints
            )

            import obsidia_udip_composition_v1 as U
            import obsidia_p1_resources_v1 as R

            nodes = [
                {
                    "id": "U",
                    "producer": "UDIP_CONSTRAINTS",
                    "args": {"constraints": {}}
                },
                {
                    "id": "R",
                    "producer": "RESOURCES_ESTIMATE",
                    "args": {"mesures": []}
                },
                {
                    "id": "T",
                    "producer": "TRANSLATOR",
                    "args": {"request": {}}
                }
            ]

            links = []

            first = call(
                "composition.creer",
                ref="LAB-NATIVE10C",
                nodes=nodes,
                links=links
            )

            check(
                "first_generation",
                first["version"] == 1
            )

            state = first["state"]

            check(
                "all_initial_producers_called",
                state["call_counts"] == {
                    "U": 1, "R": 1, "T": 1
                }
            )

            check(
                "native_udip_output",
                state["results"]["U"]["value"]
                == U.compose_constraints({})
            )

            check(
                "native_resources_output",
                state["results"]["R"]["value"]
                == R.estimer([])
            )

            check(
                "producer_fingerprints",
                len(state["producer_fingerprints"]) == 6
                and all(
                    len(x["sha256"]) == 64
                    for x in state[
                        "producer_fingerprints"
                    ].values()
                )
            )

            check(
                "duplicate_creation_denied",
                denied(
                    "composition.creer",
                    ref="LAB-NATIVE10C",
                    nodes=nodes,
                    links=links
                )
            )

            im = call(
                "composition.impact",
                ref="LAB-NATIVE10C",
                nodes=["T"]
            )

            check(
                "impact_independent_nodes",
                im["affected"] == ["T"]
                and im["preserved"] == ["R", "U"]
            )

            # Transitive impact on a separate graph.
            test_nodes = [
                {"id": "A"},
                {"id": "B"},
                {"id": "C"},
                {"id": "D"}
            ]

            test_links = [
                {"from": "A", "to": "B"},
                {"from": "B", "to": "C"}
            ]

            check(
                "transitive_impact",
                affected_nodes(
                    test_nodes,
                    test_links,
                    ["A"]
                ) == {"A", "B", "C"}
            )

            second = call(
                "composition.reviser",
                ref="LAB-NATIVE10C",
                expected=1,
                changes={
                    "T": {
                        "request": {
                            "intent": "updated"
                        }
                    }
                }
            )

            new = second["state"]

            check(
                "second_generation",
                second["version"] == 2
            )

            check(
                "modified_inputs_persisted",
                next(
                    n for n in new["nodes"]
                    if n["id"] == "T"
                )["args"]["request"]["intent"]
                == "updated"
            )

            check(
                "changed_producer_recalculated",
                new["call_counts"]["T"] == 2
            )

            # Native refusals may require retry.
            # Successfully produced independent
            # results must be reused.
            for nid in ("U", "R"):
                if state["results"][nid]["nature"] == (
                    "RESULTAT_EFFECTIVEMENT_PRODUIT"
                ):
                    check(
                        "independent_reuse_" + nid,
                        new["call_counts"][nid] == 1
                        and nid in new["reused"]
                        and new["results"][nid]["value"]
                        == state["results"][nid]["value"]
                    )

            try:
                call(
                    "composition.reviser",
                    ref="LAB-NATIVE10C",
                    expected=1,
                    changes={
                        "T": {"request": {}}
                    }
                )
                stale_denied = False
            except C.Refus:
                stale_denied = True

            check(
                "stale_generation_denied",
                stale_denied
            )

            historical = call(
                "composition.lire",
                ref="LAB-NATIVE10C",
                version=1
            )

            check(
                "historical_generation_preserved",
                historical["state"] == state
            )

            check(
                "no_usable_refused_results",
                all(
                    row["usable"] == (
                        row["nature"] ==
                        "RESULTAT_EFFECTIVEMENT_PRODUIT"
                    )
                    for row in new["results"].values()
                )
            )

            svc.inscrire(
                org,
                "principal:reader",
                "actor:reader",
                ["LIRE"]
            )

            reader = svc.operateur(
                org, "actor:reader"
            )

            try:
                svc.appeler(
                    reader,
                    "patrimoine.composition.reviser",
                    {
                        "ref": "LAB-NATIVE10C",
                        "expected": 2,
                        "changes": {
                            "T": {"request": {}}
                        }
                    }
                )
                readonly_denied = False
            except C.Refus:
                readonly_denied = True

            check(
                "readonly_revision_denied",
                readonly_denied
            )

            svc.fermer()
            svc = C.Service(db)
            a = svc.operateur(org, "actor:a")

            restored = call(
                "composition.lire",
                ref="LAB-NATIVE10C"
            )

            check(
                "generation_persisted",
                restored["version"] == 2
                and restored["state"] == new
            )

            check(
                "no_execution_authority",
                restored["state"][
                    "execution_authorized"
                ] is False
                and restored["state"]["release"]
                == "HOLD"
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
            "native_business_persistence.py",
        "native_lot06 import OPS":
            "native_business_persistence import OPS",
        "NATIVE09E": "NATIVE10C",
        "native09e": "native10c",
        "_NATIVE09D_OPS": "_NATIVE10B_OPS",
        "native09d_present": "native10b_present"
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

    return compile(
        source,
        str(Path(__file__).resolve()),
        "exec"
    )


if __name__ == "__main__":
    exec(build(), globals())
