import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT / "P1_NATIVE09E.py"

MODULE = '''
from copy import deepcopy
import hashlib
from pathlib import Path

from . import native_business_composition as BC
from . import native_business_persistence as BP
from . import native_business_qualification as BQ
from .native_checkpoints import require
from .native_transaction import Continuity, L5, L6
from .native_operations import sid

POLICY = "P1-NATIVE11B-UNIFIED-1"
GENRE = "patrimoine_composition_binding"

ORIGINAL_COMPOSE = BC.compose
ORIGINAL_FINGERPRINTS = BP.fingerprints
ORIGINAL_COMPUTE = BP.compute

ORIGINAL_PRODUCERS = dict(BC.PRODUCERS)


def guarded(fn, key):
    def invoke(args):
        result = fn(deepcopy(args))

        if BQ.semantic_refusal(result):
            return {
                "status": "HOLD_CONTRAT_METIER",
                "native_result": result,
                "producer": key,
                "authority": "NONE",
                "execution_authorized": False
            }

        return result

    return invoke


def strict_compose(nodes, links, producers=None):
    registry = (
        BC.PRODUCERS
        if producers is None else producers
    )

    protected = {
        key: (guarded(fn, key), module, name)
        for key, (fn, module, name)
        in registry.items()
    }

    result = ORIGINAL_COMPOSE(
        nodes, links, protected
    )

    result["policy_version"] = POLICY

    return result


def fingerprints():
    native = ORIGINAL_FINGERPRINTS()

    policy_hash = hashlib.sha256(
        Path(__file__).read_bytes()
        + Path(BQ.__file__).read_bytes()
        + Path(BC.__file__).read_bytes()
        + Path(BP.__file__).read_bytes()
    ).hexdigest()

    return {
        key: BC.digest({
            "native": value,
            "policy": policy_hash
        })
        for key, value in native.items()
    }


def compute(nodes, links, previous=None, seeds=None):
    seeds = set(seeds or [])

    if previous is not None:
        if previous.get("policy_version") != POLICY:
            seeds.update(n["id"] for n in nodes)

        for nid, row in previous.get(
            "results", {}
        ).items():
            if row.get("nature") != (
                "RESULTAT_EFFECTIVEMENT_PRODUIT"
            ):
                seeds.add(nid)
                continue

            if BQ.semantic_refusal(
                row.get("value")
            ):
                seeds.add(nid)

            if row.get("output_sha256") != BC.digest(
                row.get("value")
            ):
                seeds.add(nid)

            if row.get("inputs_sha256") != BC.digest(
                row.get("inputs")
            ):
                seeds.add(nid)

        for issue in BQ.validate_state(previous):
            if issue.get("node"):
                seeds.add(issue["node"])

    result = ORIGINAL_COMPUTE(
        nodes,
        links,
        previous,
        list(seeds)
    )

    result["policy_version"] = POLICY

    return result


def install_policy():
    # Rebind direct imports of the original composition
    # function in the persistence module.
    for name, value in list(vars(BP).items()):
        if value is ORIGINAL_COMPOSE:
            setattr(BP, name, strict_compose)

    BC.compose = strict_compose
    BP.fingerprints = fingerprints
    BP.compute = compute


def policy_state(s, q, e):
    return {
        "policy_version": POLICY,
        "producer_count": len(BC.PRODUCERS),
        "legacy_entrypoints_protected": (
            BC.compose is strict_compose
            and BP.compute is compute
        ),
        "historical_generations_rewritten": False,
        "policy_fingerprint_count": len(
            BP.fingerprints()
        ),
        "authority": "NONE",
        "execution_authorized": False,
        "release": "HOLD"
    }


def migrate(s, q, e, ref, expected):
    old = BP.read(s, q, e, ref)

    require(old["version"] == expected)

    state = old["state"]

    if (
        state.get("policy_version") == POLICY
        and not BQ.validate_state(state)
        and state.get("producer_fingerprints")
        == BP.fingerprints()
    ):
        return {
            "ref": ref,
            "version": expected,
            "migration_applied": False,
            "state": state
        }

    result = compute(
        state["nodes"],
        state["links"],
        state,
        [n["id"] for n in state["nodes"]]
    )

    persisted = BP.persist(
        e, ref, result, expected
    )

    persisted["migration_applied"] = True

    return persisted


def run_context(q, e, rid):
    version, data = Continuity(e).snapshot()

    run = data["lot05"]["runs"][rid]

    require(
        run["responsible_session"] == sid(q)
    )

    require(
        L5.relation(
            data["lot05"],
            run["chantier_id"],
            sid(q)
        ) == "ACTIVE_HERE"
    )

    return version, data, run


def bind(
    s, q, e, rid, ref,
    expected, composition_version,
    binding_ref
):
    BP.identity(binding_ref)

    version, data, run = run_context(
        q, e, rid
    )

    require(version == expected)
    require(run["state"] == "RUNNING")

    composition = BP.read(s, q, e, ref)

    require(
        composition["version"]
        == composition_version
    )

    state = composition["state"]

    require(
        state.get("policy_version") == POLICY
    )

    require(not BQ.validate_state(state))

    require(
        state.get("producer_fingerprints")
        == BP.fingerprints()
    )

    body = {
        "schema": "p1/native11b/binding/1",
        "run": rid,
        "chantier": run["chantier_id"],
        "session": sid(q),
        "continuity_version": version,
        "composition": ref,
        "composition_version": composition_version,
        "composition_sha256": BC.digest(state),
        "policy_version": POLICY,
        "authority": "NONE",
        "execution_authorized": False,
        "release": "HOLD"
    }

    existing = e.trouver(GENRE, binding_ref)

    if existing:
        require(existing["corps"] == body)

        return {
            "ref": binding_ref,
            "version": existing["version"],
            "binding": existing["corps"]
        }

    saved = e.ecrire(
        GENRE, binding_ref, body, attendu=0
    )

    return {
        "ref": binding_ref,
        "version": saved["version"],
        "binding": body
    }


def binding_state(s, q, e, ref):
    BP.identity(ref)

    saved = e.lire(GENRE, ref)
    body = saved["corps"]

    version, data = Continuity(e).snapshot()

    issues = []

    run = data["lot05"]["runs"].get(
        body["run"]
    )

    if run is None:
        issues.append("RUN_MISSING")
    else:
        if run["responsible_session"] != body[
            "session"
        ]:
            issues.append("RESPONSIBLE_SESSION_CHANGED")

        if run["chantier_id"] != body["chantier"]:
            issues.append("CHANTIER_CHANGED")

        if run["state"] != "RUNNING":
            issues.append("RUN_NOT_RUNNING")

        if L5.relation(
            data["lot05"],
            run["chantier_id"],
            body["session"]
        ) != "ACTIVE_HERE":
            issues.append("SESSION_NOT_ACTIVE_HERE")

    composition = BP.read(
        s, q, e, body["composition"]
    )

    if composition["version"] != body[
        "composition_version"
    ]:
        issues.append("COMPOSITION_VERSION_CHANGED")

    state = composition["state"]

    if BC.digest(state) != body[
        "composition_sha256"
    ]:
        issues.append("COMPOSITION_DIGEST_CHANGED")

    if BQ.validate_state(state):
        issues.append("COMPOSITION_NOT_ADMISSIBLE")

    if state.get("producer_fingerprints") != (
        BP.fingerprints()
    ):
        issues.append("PRODUCER_VERSION_CHANGED")

    operations = [
        L6.operation_status(
            data["lot06"], key
        )
        for key, op in data["lot06"][
            "operations"
        ].items()
        if op["run"] == body["run"]
    ]

    return {
        "ref": ref,
        "version": saved["version"],
        "binding": body,
        "continuity_version": version,
        "operations": operations,
        "issues": issues,
        "status": (
            "HOLD_BINDING"
            if issues
            else "BOUND_FOR_ANALYTICAL_REVIEW"
        ),
        "worker_started": False,
        "automatic_execution": False,
        "authority": "NONE",
        "execution_authorized": False,
        "release": "HOLD"
    }


OPS = {
    "patrimoine.composition.politique.etat": (
        policy_state, "LIRE", (), ()
    ),
    "patrimoine.composition.migrer": (
        migrate, "PILOTER",
        ("ref", "expected"), ()
    ),
    "patrimoine.run.composition.lier": (
        bind, "PILOTER",
        (
            "rid", "ref", "expected",
            "composition_version", "binding_ref"
        ),
        ()
    ),
    "patrimoine.run.composition.etat": (
        binding_state, "LIRE", ("ref",), ()
    )
}
'''

TESTS = '''
            from copy import deepcopy

            from p1_heritage_integration import (
                native_business_composition as BC,
                native_business_persistence as BP,
                native_business_unified as BU
            )

            bad = {
                "A": [{
                    "id": "limit",
                    "value": 10,
                    "satisfied": True
                }],
                "B": [{
                    "id": "limit",
                    "value": 20,
                    "satisfied": True
                }]
            }

            good = {
                "A": [{
                    "id": "limit",
                    "value": 10,
                    "satisfied": True
                }]
            }

            nodes = [
                {
                    "id": "U",
                    "producer": "UDIP_CONSTRAINTS",
                    "args": {"constraints": bad}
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

            # Preserve a genuine legacy generation
            # before activating the unified policy.
            legacy = call(
                "composition.creer",
                ref="LAB-N11B-LEGACY",
                nodes=nodes,
                links=links
            )

            check(
                "historical_generation_created",
                legacy["version"] == 1
            )

            historical_sha = BC.digest(
                legacy["state"]
            )

            BU.install_policy()

            policy = call(
                "composition.politique.etat"
            )

            check(
                "unified_policy_active",
                policy["legacy_entrypoints_protected"]
                and policy["producer_count"] == 17
            )

            check(
                "all_producers_policy_fingerprinted",
                policy["policy_fingerprint_count"] == 17
            )

            evaluated = call(
                "composition.evaluer",
                nodes=nodes,
                links=links
            )

            check(
                "legacy_evaluation_now_strict",
                evaluated["results"]["U"]["nature"]
                == "RESULTAT_REFUSE"
            )

            check(
                "legacy_evaluation_downstream_hold",
                evaluated["results"]["R"]["reason"]
                == "UPSTREAM_HOLD"
            )

            created = call(
                "composition.creer",
                ref="LAB-N11B-STRICT",
                nodes=nodes,
                links=links
            )

            import inspect

            print(
                "PERSISTENCE_COMPUTE_SOURCE=",
                inspect.getsource(BU.ORIGINAL_COMPUTE)
            )

            print(
                "PERSISTENT_CREATION_DIAGNOSTIC=",
                json.dumps({
                    "policy_version": created["state"].get(
                        "policy_version"
                    ),
                    "results": created["state"]["results"],
                    "call_counts": created["state"].get(
                        "call_counts"
                    )
                }, ensure_ascii=False, default=str)
            )

            check(
                "persistent_creation_now_strict",
                created["state"]["results"]["U"][
                    "nature"
                ] == "RESULTAT_REFUSE"
                and created["state"]["policy_version"]
                == BU.POLICY
            )

            migrated = call(
                "composition.migrer",
                ref="LAB-N11B-LEGACY",
                expected=1
            )

            check(
                "legacy_migration_new_generation",
                migrated["version"] == 2
                and migrated["migration_applied"]
            )

            check(
                "legacy_migration_blocks_refusal",
                migrated["state"]["results"]["U"][
                    "nature"
                ] == "RESULTAT_REFUSE"
            )

            historical = call(
                "composition.lire",
                ref="LAB-N11B-LEGACY",
                version=1
            )

            check(
                "historical_generation_immutable",
                BC.digest(historical["state"])
                == historical_sha
            )

            revised = call(
                "composition.reviser",
                ref="LAB-N11B-STRICT",
                expected=1,
                changes={
                    "U": {"constraints": good}
                }
            )

            check(
                "corrected_chain_native_results",
                revised["version"] == 2
                and revised["state"]["results"]["R"][
                    "value"
                ]["duree_h"] == 2
            )

            check(
                "revision_policy_preserved",
                revised["state"]["policy_version"]
                == BU.POLICY
            )

            reviewed = call(
                "composition.qualifier",
                ref="LAB-N11B-STRICT"
            )

            check(
                "positive_generation_review",
                reviewed["status"]
                == "ANALYTICAL_REVIEW_AVAILABLE"
            )

            repeat = call(
                "composition.migrer",
                ref="LAB-N11B-STRICT",
                expected=2
            )

            check(
                "migration_idempotent_when_current",
                repeat["version"] == 2
                and not repeat["migration_applied"]
            )

            binding = call(
                "run.composition.lier",
                rid=r,
                ref="LAB-N11B-STRICT",
                expected=v(),
                composition_version=2,
                binding_ref="LAB-N11B-BINDING"
            )

            check(
                "active_run_composition_bound",
                binding["version"] == 1
                and binding["binding"]["run"] == r
            )

            bound = call(
                "run.composition.etat",
                ref="LAB-N11B-BINDING"
            )

            check(
                "binding_integrity_verified",
                bound["status"]
                == "BOUND_FOR_ANALYTICAL_REVIEW"
                and not bound["issues"]
            )

            duplicate = call(
                "run.composition.lier",
                rid=r,
                ref="LAB-N11B-STRICT",
                expected=v(),
                composition_version=2,
                binding_ref="LAB-N11B-BINDING"
            )

            check(
                "binding_idempotent",
                duplicate == binding
            )

            operation = mut(
                "operation.planifier",
                rid=r,
                intention="review bound composition"
            )

            bound = call(
                "run.composition.etat",
                ref="LAB-N11B-BINDING"
            )

            check(
                "lot06_native_operation_visible",
                len(bound["operations"]) == 1
                and bound["operations"][0]["id"]
                == operation["id"]
            )

            try:
                call(
                    "run.composition.lier",
                    rid=r,
                    ref="LAB-N11B-LEGACY",
                    expected=v(),
                    composition_version=2,
                    binding_ref="LAB-N11B-REFUSED"
                )
                refused = False
            except C.Refus:
                refused = True

            check(
                "refused_composition_binding_denied",
                refused
            )

            changed = call(
                "composition.reviser",
                ref="LAB-N11B-STRICT",
                expected=2,
                changes={
                    "U": {"constraints": bad}
                }
            )

            check(
                "revision_refusal_propagated",
                changed["version"] == 3
                and changed["state"]["results"]["U"][
                    "nature"
                ] == "RESULTAT_REFUSE"
            )

            stale = call(
                "run.composition.etat",
                ref="LAB-N11B-BINDING"
            )

            check(
                "stale_binding_invalidated",
                stale["status"] == "HOLD_BINDING"
                and "COMPOSITION_VERSION_CHANGED"
                in stale["issues"]
                and "COMPOSITION_NOT_ADMISSIBLE"
                in stale["issues"]
            )

            try:
                call(
                    "composition.migrer",
                    ref="LAB-N11B-STRICT",
                    expected=2
                )
                stale_denied = False
            except C.Refus:
                stale_denied = True

            check(
                "stale_migration_denied",
                stale_denied
            )

            svc.fermer()
            svc = C.Service(db)
            a = svc.operateur(org, "actor:a")

            restored = call(
                "run.composition.etat",
                ref="LAB-N11B-BINDING"
            )

            check(
                "binding_survives_restart",
                restored["binding"] == binding["binding"]
                and restored["status"] == "HOLD_BINDING"
            )

            check(
                "no_authority_or_execution_granted",
                restored["execution_authorized"] is False
                and restored["worker_started"] is False
                and restored["automatic_execution"] is False
                and restored["release"] == "HOLD"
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
            "native_business_unified.py",
        "native_lot06 import OPS":
            "native_business_unified import OPS",
        "NATIVE09E": "NATIVE11B",
        "native09e": "native11b",
        "_NATIVE09D_OPS": "_NATIVE11_OPS",
        "native09d_present": "native11_present"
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

    # Install the unified policy only after the
    # historical generation has been qualified.
    marker = (
        "    check(\"runtime_unchanged\","
        "rt.read_bytes()==base)"
    )

    if source.count(marker) != 1:
        raise RuntimeError(
            "INSTALLATION_MARKER_MISMATCH"
        )

    policy_suffix = (
        chr(10)
        + "from p1_heritage_integration.native_business_unified "
        + "import install_policy as _NATIVE11B_POLICY"
        + chr(10)
        + "_NATIVE11B_POLICY()"
        + chr(10)
    ).encode("utf-8")

    compile(
        policy_suffix,
        "<native11b-policy-suffix>",
        "exec"
    )

    source = source.replace(
        marker,
        "    suffix += "
        + repr(policy_suffix)
        + chr(10)
        + marker,
        1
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
