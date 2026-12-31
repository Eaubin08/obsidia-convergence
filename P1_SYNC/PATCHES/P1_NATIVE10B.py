import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT / "P1_NATIVE09E.py"

MODULE = '''
import hashlib
import json
from copy import deepcopy

import obsidia_domain_translator_v0 as DT
import obsidia_udip_composition_v1 as UDIP
import obsidia_p1_resources_v1 as RES
import obsidia_product_structural_optimization_v1 as OPT
import obsidia_p1_functional_reunification_v1 as REU
import obsidia_p1_longitudinal_v1 as LONG

from .native_checkpoints import require


def digest(value):
    return hashlib.sha256(
        json.dumps(
            value,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False
        ).encode("utf-8")
    ).hexdigest()


def bounded(value):
    require(
        len(json.dumps(
            value,
            ensure_ascii=False,
            allow_nan=False
        ).encode("utf-8")) <= 512000
    )


def translator(args):
    require(set(args) == {"request"})
    return DT.canonicalize_product_request(
        args["request"]
    )


def constraints(args):
    require(set(args) == {"constraints"})
    return UDIP.compose_constraints(
        args["constraints"]
    )


def estimation(args):
    require(set(args) == {"mesures"})
    return RES.estimer(args["mesures"])


def placement(args):
    require(set(args) == {"org", "besoins", "at"})
    return RES.placer(
        args["org"],
        args["besoins"],
        args["at"]
    )


def optimization(args):
    require(set(args) == {"model"})
    return OPT.analyze_structure(args["model"])


def reunification(args):
    require(set(args) == {"contract"})
    return REU.inventorier(args["contract"])


PRODUCERS = {
    "TRANSLATOR": (
        translator,
        "obsidia_domain_translator_v0",
        "canonicalize_product_request"
    ),
    "UDIP_CONSTRAINTS": (
        constraints,
        "obsidia_udip_composition_v1",
        "compose_constraints"
    ),
    "RESOURCES_ESTIMATE": (
        estimation,
        "obsidia_p1_resources_v1",
        "estimer"
    ),
    "RESOURCES_PLACE": (
        placement,
        "obsidia_p1_resources_v1",
        "placer"
    ),
    "OPTIMIZATION": (
        optimization,
        "obsidia_product_structural_optimization_v1",
        "analyze_structure"
    ),
    "REUNIFICATION_INVENTORY": (
        reunification,
        "obsidia_p1_functional_reunification_v1",
        "inventorier"
    )
}


def resolve(value, results, allowed):
    if isinstance(value, dict):
        if "$result" in value:
            require(set(value) == {"$result", "path"})

            ref = value["$result"]
            require(ref in allowed)
            require(ref in results)

            row = results[ref]

            require(
                row["nature"]
                == "RESULTAT_EFFECTIVEMENT_PRODUIT"
            )

            out = row["value"]

            require(isinstance(value["path"], list))
            require(len(value["path"]) <= 16)

            for part in value["path"]:
                require(isinstance(part, (str, int)))
                out = out[part]

            return deepcopy(out)

        return {
            k: resolve(v, results, allowed)
            for k, v in value.items()
        }

    if isinstance(value, list):
        return [
            resolve(v, results, allowed)
            for v in value
        ]

    return deepcopy(value)


def refs(value):
    if isinstance(value, dict):
        if "$result" in value:
            return {value["$result"]}

        out = set()

        for v in value.values():
            out.update(refs(v))

        return out

    if isinstance(value, list):
        out = set()

        for v in value:
            out.update(refs(v))

        return out

    return set()


def rejected(value):
    if not isinstance(value, dict):
        return False

    for key in ("status", "statut", "etat"):
        state = str(value.get(key, "")).upper()

        if any(
            marker in state
            for marker in (
                "HOLD",
                "REJECT",
                "REFUS",
                "INVALID",
                "ERROR",
                "ABSTENTION",
                "INCOMPATIBLE",
                "CONTRADICTION"
            )
        ):
            return True

    return False


def compose(nodes, links, producers=None):
    registry = PRODUCERS if producers is None else producers

    bounded(nodes)
    bounded(links)

    require(isinstance(nodes, list))
    require(isinstance(links, list))
    require(0 < len(nodes) <= 24)
    require(len(links) <= 96)

    by_id = {}

    for n in nodes:
        require(isinstance(n, dict))
        require(isinstance(n["id"], str))
        require(0 < len(n["id"]) <= 80)
        require(n["id"] not in by_id)
        require(n["producer"] in registry)
        require(isinstance(n["args"], dict))

        by_id[n["id"]] = n

    parents = {k: set() for k in by_id}

    for link in links:
        require(set(link) == {"from", "to", "type"})

        a, b = link["from"], link["to"]

        require(a in by_id and b in by_id)
        require(a != b)

        require(
            link["type"] == "DEPENDANCE_OBLIGATOIRE"
        )

        require(a not in parents[b])

        parents[b].add(a)

    for k, n in by_id.items():
        require(refs(n["args"]) <= parents[k])

    # Native structural qualification before execution.
    structural = LONG.composer_besoins_strict(
        [
            {
                "id": n["id"],
                "objectif": n["producer"],
                "domaine": "P1",
                "entrees": {},
                "sorties_attendues": {}
            }
            for n in nodes
        ],
        links
    )

    require(
        structural["status"] == "COMPOSE_COMPLET"
    )

    # Establish complete execution order before calling
    # any producer.
    pending = set(by_id)
    ordered = []

    while pending:
        ready = sorted(
            k for k in pending
            if parents[k] <= set(ordered)
        )

        require(bool(ready))

        ordered.extend(ready)
        pending.difference_update(ready)

    results = {}

    for k in ordered:
        n = by_id[k]

        blocked = [
            p for p in sorted(parents[k])
            if results[p]["nature"]
            != "RESULTAT_EFFECTIVEMENT_PRODUIT"
        ]

        if blocked:
            results[k] = {
                "nature": "RESULTAT_INDISPONIBLE",
                "reason": "UPSTREAM_HOLD",
                "blocked_by": blocked
            }
            continue

        try:
            args = resolve(
                n["args"],
                results,
                parents[k]
            )

            bounded(args)

            fn, module, name = registry[n["producer"]]

            output = fn(deepcopy(args))

            bounded(output)

            row = {
                "producer": module,
                "function": name,
                "inputs": args,
                "inputs_sha256": digest(args),
                "value": output,
                "output_sha256": digest(output),
                "dependencies": {
                    p: results[p]["output_sha256"]
                    for p in sorted(parents[k])
                }
            }

            if rejected(output):
                row["nature"] = "RESULTAT_REFUSE"
            else:
                row["nature"] = (
                    "RESULTAT_EFFECTIVEMENT_PRODUIT"
                )

            results[k] = row

        except (
            KeyError,
            TypeError,
            ValueError,
            IndexError,
            AttributeError
        ) as exc:
            results[k] = {
                "nature": "RESULTAT_INDISPONIBLE",
                "reason": type(exc).__name__
            }

    complete = all(
        r["nature"] == "RESULTAT_EFFECTIVEMENT_PRODUIT"
        for r in results.values()
    )

    return {
        "schema": "p1/native10/composition/1",
        "status": (
            "RESULTATS_PRODUITS"
            if complete else "HOLD_PARTIAL"
        ),
        "order": ordered,
        "results": results,
        "authority": "NONE",
        "execution_authorized": False,
        "qualification": "NOT_ESTABLISHED",
        "release": "HOLD"
    }


def catalog(s, q, e):
    return {
        "producers": {
            k: {
                "module": v[1],
                "function": v[2]
            }
            for k, v in PRODUCERS.items()
        },
        "authority": "NONE",
        "execution_authorized": False
    }


def evaluate(s, q, e, nodes, links):
    return compose(nodes, links)


OPS = {
    "patrimoine.moteurs.lister": (
        catalog,
        "LIRE",
        (),
        ()
    ),
    "patrimoine.composition.evaluer": (
        evaluate,
        "PILOTER",
        ("nodes", "links"),
        ()
    )
}
'''

TESTS = '''
            from p1_heritage_integration.native_business_composition import (
                compose, PRODUCERS, digest
            )

            from obsidia_p1_client_service_v1 import Refus

            catalog = call("moteurs.lister")

            check(
                "six_native_producers",
                len(catalog["producers"]) == 6
            )

            check(
                "catalog_no_authority",
                catalog["authority"] == "NONE"
            )

            # Test actual data propagation independently
            # from native business fixture semantics.
            invoked = []

            def producer_a(args):
                invoked.append("A")
                return {"value": args["x"] * 2}

            def producer_b(args):
                invoked.append("B")
                return {"value": args["x"] + 3}

            def producer_c(args):
                invoked.append("C")
                return {"value": args["x"]}

            lab = {
                "A": (producer_a, "LAB", "producer_a"),
                "B": (producer_b, "LAB", "producer_b"),
                "C": (producer_c, "LAB", "producer_c")
            }

            nodes = [
                {
                    "id": "A",
                    "producer": "A",
                    "args": {"x": 7}
                },
                {
                    "id": "B",
                    "producer": "B",
                    "args": {
                        "x": {
                            "$result": "A",
                            "path": ["value"]
                        }
                    }
                },
                {
                    "id": "C",
                    "producer": "C",
                    "args": {"x": 91}
                }
            ]

            links = [{
                "from": "A",
                "to": "B",
                "type": "DEPENDANCE_OBLIGATOIRE"
            }]

            out = compose(nodes, links, lab)

            check(
                "actual_output_propagated",
                out["results"]["B"]["inputs"]["x"] == 14
                and out["results"]["B"]["value"]["value"] == 17
            )

            check(
                "dependency_digest",
                out["results"]["B"]["dependencies"]["A"]
                == digest({"value": 14})
            )

            check(
                "independent_producer",
                out["results"]["C"]["value"]["value"] == 91
            )

            check(
                "all_producers_called_once",
                sorted(invoked) == ["A", "B", "C"]
            )

            invoked.clear()

            cycle = links + [{
                "from": "B",
                "to": "A",
                "type": "DEPENDANCE_OBLIGATOIRE"
            }]

            try:
                compose(nodes, cycle, lab)
                cycle_denied = False
            except Refus:
                cycle_denied = True

            check(
                "cycle_denied_before_execution",
                cycle_denied and not invoked
            )

            try:
                compose(nodes, [], lab)
                hidden_denied = False
            except Refus:
                hidden_denied = True

            check(
                "undeclared_dependency_denied",
                hidden_denied and not invoked
            )

            lab["A"] = (
                lambda args: {"status": "HOLD"},
                "LAB",
                "hold"
            )

            blocked = compose(nodes, links, lab)

            check(
                "upstream_hold_propagated",
                blocked["results"]["B"]["reason"]
                == "UPSTREAM_HOLD"
            )

            check(
                "blocked_consumer_not_called",
                "B" not in invoked
            )

            check(
                "independent_branch_preserved",
                blocked["results"]["C"]["value"]["value"]
                == 91
            )

            # Native producer equivalence.
            import obsidia_domain_translator_v0 as DT
            import obsidia_udip_composition_v1 as U
            import obsidia_p1_resources_v1 as R

            native_nodes = [
                {
                    "id": "T",
                    "producer": "TRANSLATOR",
                    "args": {"request": {}}
                },
                {
                    "id": "U",
                    "producer": "UDIP_CONSTRAINTS",
                    "args": {"constraints": {}}
                },
                {
                    "id": "R",
                    "producer": "RESOURCES_ESTIMATE",
                    "args": {"mesures": []}
                }
            ]

            native = call(
                "composition.evaluer",
                nodes=native_nodes,
                links=[]
            )

            check(
                "translator_native_equivalence",
                native["results"]["T"]["value"]
                == DT.canonicalize_product_request({})
            )

            check(
                "udip_native_equivalence",
                native["results"]["U"]["value"]
                == U.compose_constraints({})
            )

            check(
                "resources_native_equivalence",
                native["results"]["R"]["value"]
                == R.estimer([])
            )

            check(
                "no_execution_authority",
                native["execution_authorized"] is False
                and native["release"] == "HOLD"
            )

            check(
                "unknown_producer_denied",
                denied(
                    "composition.evaluer",
                    nodes=[{
                        "id": "X",
                        "producer": "ARBITRARY_EXECUTION",
                        "args": {}
                    }],
                    links=[]
                )
            )
'''


def build():
    if not BASE.is_file():
        raise RuntimeError("NATIVE09E_INSTALLER_MISSING")

    source = BASE.read_text(encoding="utf-8-sig")

    source, count = re.subn(
        r"(?m)^MODULE=.*$",
        lambda _: "MODULE=" + json.dumps(MODULE),
        source,
        count=1
    )

    if count != 1:
        raise RuntimeError("MODULE_TEMPLATE_MISMATCH")

    replacements = {
        "native_lot06.py":
            "native_business_composition.py",
        "native_lot06 import OPS":
            "native_business_composition import OPS",
        "NATIVE09E": "NATIVE10B",
        "native09e": "native10b",
        "_NATIVE09D_OPS": "_NATIVE09H_OPS",
        "native09d_present": "native09h_present"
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

    source = source[:start] + TESTS + source[end:]

    return compile(
        source,
        str(Path(__file__).resolve()),
        "exec"
    )


if __name__ == "__main__":
    exec(build(), globals())
