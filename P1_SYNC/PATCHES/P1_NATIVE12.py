import ast
import hashlib
import importlib
import inspect
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

from pathlib import Path
from datetime import datetime, timezone

START = time.monotonic()

SYNC = Path(__file__).resolve().parents[2]

REPO = (
    Path.home()
    / "OBSIDIA_CONSOLIDATION_P1_TMP"
)

RUNTIME = REPO / "assembly/g1_g2_runtime_v1"

REPORTS = SYNC / "P1_SYNC/REPORTS"
CHECKPOINTS = SYNC / "P1_SYNC/CHECKPOINTS"

REPORT = REPORTS / "NATIVE12.json"
MANIFEST = CHECKPOINTS / "NATIVE12_CANONICAL_MANIFEST.json"
RESUME = CHECKPOINTS / "NATIVE12_REPRISE.md"

LIMIT = 3 * 1024**3

sys.dont_write_bytecode = True
sys.path.insert(0, str(RUNTIME))

DATA = {
    "schema": "p1/native12/consolidation/1",
    "started_utc": datetime.now(
        timezone.utc
    ).isoformat(),
    "status": "RUNNING",
    "checks": [],
    "failures": [],
    "boundaries": [],
    "release": "HOLD",
    "freeze": "HOLD",
    "historical_campaigns_reopened": False,
    "historical_patches_reinstalled": False,
    "runtime_mutation_requested": False,
    "automatic_push": False
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(value):
    return sha(json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        default=str
    ).encode("utf-8"))


def check(name, condition, evidence=None):
    row = {
        "name": name,
        "status": "PASS" if condition else "FAIL"
    }

    if evidence is not None:
        row["evidence"] = evidence

    DATA["checks"].append(row)

    if not condition:
        DATA["failures"].append(row)

    print(
        row["status"],
        name,
        flush=True
    )

    return bool(condition)


def require(name, condition, evidence=None):
    if not check(name, condition, evidence):
        raise RuntimeError(name)


def git(repo, *args):
    p = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30
    )

    if p.returncode:
        raise RuntimeError(
            "GIT_ERROR:"
            + " ".join(args)
            + ":"
            + p.stderr[-500:]
        )

    return p.stdout.strip()


def atomic_json(path, value):
    path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    tmp = path.with_suffix(
        path.suffix + ".tmp"
    )

    tmp.write_text(
        json.dumps(
            value,
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
            default=str
        ),
        encoding="utf-8"
    )

    os.replace(tmp, path)


def file_hash(path):
    h = hashlib.sha256()

    with path.open("rb") as f:
        for chunk in iter(
            lambda: f.read(1024 * 1024),
            b""
        ):
            h.update(chunk)

    return h.hexdigest()


def source_inventory():
    result = {}

    paths = list(
        RUNTIME.glob("obsidia_*.py")
    )

    integration = (
        RUNTIME / "p1_heritage_integration"
    )

    paths.extend(
        integration.rglob("*.py")
    )

    for p in sorted(set(paths)):
        if not p.is_file():
            continue

        resolved = p.resolve()

        if not resolved.is_relative_to(
            RUNTIME.resolve()
        ):
            raise RuntimeError(
                "SOURCE_OUTSIDE_RUNTIME"
            )

        result[
            p.relative_to(RUNTIME).as_posix()
        ] = {
            "bytes": p.stat().st_size,
            "sha256": file_hash(p)
        }

    return result


def historical_reports():
    names = [
        "NATIVE08",
        "NATIVE09",
        "NATIVE09B",
        "NATIVE09C",
        "NATIVE09D",
        "NATIVE09E",
        "NATIVE09F",
        "NATIVE09G",
        "NATIVE09H",
        "NATIVE10B",
        "NATIVE10C",
        "NATIVE10D",
        "NATIVE11",
        "NATIVE11B",
        "NATIVE11C",
        "NATIVE11D"
    ]

    result = {}
    operations = set()

    for name in names:
        path = REPORTS / (name + ".json")

        if not path.is_file():
            result[name] = {
                "status": "REPORT_NOT_FOUND"
            }
            continue

        try:
            body = json.loads(
                path.read_text(
                    encoding="utf-8-sig"
                )
            )
        except (ValueError, OSError):
            result[name] = {
                "status": "REPORT_UNREADABLE"
            }
            continue

        checks = body.get("checks", [])

        if not isinstance(checks, list):
            checks = []

        ops = body.get("operations", [])

        if isinstance(ops, list):
            operations.update(
                x for x in ops
                if isinstance(x, str)
            )

        result[name] = {
            "status": body.get(
                "status", "UNKNOWN"
            ),
            "checks": len(checks),
            "release": body.get("release"),
            "sha256": file_hash(path),
            "operations": ops
        }

    return result, operations


def module_functions(module):
    result = []

    for name, value in vars(module).items():
        if not inspect.isfunction(value):
            continue

        if value.__module__ != module.__name__:
            continue

        result.append({
            "name": name,
            "signature": str(
                inspect.signature(value)
            )
        })

    return sorted(
        result,
        key=lambda x: x["name"]
    )


def main():
    require(
        "runtime_exists",
        RUNTIME.is_dir()
    )

    require(
        "disk_reserve",
        shutil.disk_usage(RUNTIME).free
        >= LIMIT + 512 * 1024**2
    )

    before = source_inventory()

    DATA["runtime_git"] = {
        "head": git(REPO, "rev-parse", "HEAD"),
        "branch": git(
            REPO,
            "branch",
            "--show-current"
        ),
        "status_before": git(
            REPO,
            "status",
            "--porcelain"
        )
    }

    DATA["sync_git"] = {
        "head": git(SYNC, "rev-parse", "HEAD"),
        "branch": git(
            SYNC,
            "branch",
            "--show-current"
        )
    }

    import obsidia_p1_canonical_runtime_v1 as RT
    import obsidia_p1_client_service_v1 as C

    from p1_heritage_integration import (
        native_business_composition as BC,
        native_business_persistence as BP,
        native_business_engines as BE,
        native_business_qualification as BQ,
        native_business_unified as BU,
        native_business_acquis as BA,
        native_business_dependencies as BD
    )

    import obsidia_p1_scheduler_v1 as SCH
    import obsidia_p1_functional_reunification_v1 as REU
    import obsidia_p1_longitudinal_v1 as LONG
    import obsidia_p1_engineering_projects_v1 as EP

    modules = [
        BC, BP, BE, BQ, BU, BA, BD,
        SCH, REU, LONG, EP
    ]

    require(
        "strict_composition_active",
        BC.compose is BU.strict_compose
    )

    require(
        "strict_persistence_active",
        BP.compute is BU.compute
        and BP.compose is BU.strict_compose
    )

    require(
        "dependency_invalidation_active",
        BP.fingerprints
        is BD.dependency_fingerprints
    )

    require(
        "all_17_producers_present",
        len(BC.PRODUCERS) == 17
    )

    fp = BP.fingerprints()

    require(
        "producer_fingerprints_complete",
        set(fp) == set(BC.PRODUCERS)
    )

    require(
        "producer_fingerprints_stable",
        fp == BP.fingerprints()
    )

    history, declared_ops = historical_reports()

    DATA["historical_reports"] = history

    DATA["historical_pass_checks"] = sum(
        row.get("checks", 0)
        for row in history.values()
        if row["status"] == "PASS"
    )

    DATA["historical_missing_reports"] = [
        name for name, row in history.items()
        if row["status"] in (
            "REPORT_NOT_FOUND",
            "REPORT_UNREADABLE"
        )
    ]

    check(
        "native11_series_reports_pass",
        all(
            history[name]["status"] == "PASS"
            for name in (
                "NATIVE11",
                "NATIVE11B",
                "NATIVE11C",
                "NATIVE11D"
            )
        )
    )

    missing_ops = sorted(
        declared_ops - set(C.OPERATIONS)
    )

    check(
        "historically_declared_operations_present",
        not missing_ops,
        missing_ops
    )

    operations = {}

    for name, contract in sorted(
        C.OPERATIONS.items()
    ):
        handler, right, required, optional = (
            contract
        )

        operations[name] = {
            "module": handler.__module__,
            "function": handler.__name__,
            "signature": str(
                inspect.signature(handler)
            ),
            "right": right,
            "required": list(required),
            "optional": list(optional)
        }

    DATA["operation_count"] = len(
        operations
    )

    DATA["patrimoine_operation_count"] = sum(
        name.startswith("patrimoine.")
        for name in operations
    )

    producers = {}

    for key, entry in sorted(
        BC.PRODUCERS.items()
    ):
        handler, module, function = entry

        producers[key] = {
            "declared_module": module,
            "declared_function": function,
            "actual_handler_module":
                handler.__module__,
            "actual_handler":
                handler.__name__,
            "signature": str(
                inspect.signature(handler)
            ),
            "fingerprint": fp[key]
        }

    DATA["producer_count"] = len(producers)

    deps = BA.dependency_inventory()

    check(
        "dependency_inventory_available",
        deps["file_count"] > 0
    )

    DATA["dependency_inventory"] = deps

    syntax_failures = []

    for relative in before:
        path = RUNTIME / relative

        try:
            ast.parse(
                path.read_text(
                    encoding="utf-8-sig"
                ),
                filename=str(path)
            )
        except (SyntaxError, UnicodeError) as exc:
            syntax_failures.append({
                "file": relative,
                "error": str(exc)
            })

    check(
        "canonical_sources_parse",
        not syntax_failures,
        syntax_failures
    )

    # ------------------------------------------------
    # Integrated regression on an isolated native store
    # ------------------------------------------------

    with tempfile.TemporaryDirectory(
        prefix="p1-native12-"
    ) as temp:

        db = Path(temp) / "native12.sqlite"

        svc = C.Service(db)

        org = "org:native12-lab"

        try:
            svc.inscrire(
                org,
                "principal:a",
                "actor:a",
                ["LIRE", "PILOTER", "ORGANISER"]
            )

            svc.inscrire(
                org,
                "principal:reader",
                "actor:reader",
                ["LIRE"]
            )

            actor = svc.operateur(
                org, "actor:a"
            )

            reader = svc.operateur(
                org, "actor:reader"
            )

            def call(op, **kwargs):
                return svc.appeler(
                    actor,
                    "patrimoine." + op,
                    kwargs
                )["resultat"]

            def refused(fn):
                try:
                    fn()
                except C.Refus:
                    return True

                return False

            good = {
                "A": [{
                    "id": "limit",
                    "value": 10,
                    "satisfied": True
                }]
            }

            bad = {
                **good,
                "B": [{
                    "id": "limit",
                    "value": 20,
                    "satisfied": True
                }]
            }

            def nodes(constraints, values):
                return [
                    {
                        "id": "U",
                        "producer": "UDIP_CONSTRAINTS",
                        "args": {
                            "constraints": constraints
                        }
                    },
                    {
                        "id": "R",
                        "producer":
                            "RESOURCES_ESTIMATE",
                        "args": {
                            "mesures": [
                                {
                                    "duree_h": x,
                                    "evidence_ref":
                                        "LAB-" + str(x)
                                }
                                for x in values
                            ]
                        }
                    }
                ]

            links = [{
                "from": "U",
                "to": "R",
                "type": "DEPENDANCE_OBLIGATOIRE"
            }]

            created = call(
                "composition.creer",
                ref="N12-SOURCE",
                nodes=nodes(good, [1, 2, 3]),
                links=links
            )

            state = created["state"]

            check(
                "integrated_native_composition",
                state["results"]["R"][
                    "value"
                ]["duree_h"] == 2
            )

            check(
                "integrated_state_integrity",
                not BQ.validate_state(state)
            )

            check(
                "integrated_dependency_fingerprints",
                state["producer_fingerprints"]
                == BP.fingerprints()
            )

            original_hash = BC.digest(state)

            receipt = call(
                "composition.recu_qualification",
                ref="N12-SOURCE",
                expected=1,
                receipt_ref="N12-RECEIPT"
            )

            check(
                "qualification_receipt_produced",
                isinstance(receipt, dict)
                and bool(receipt)
            )

            acquired = call(
                "acquis.capitaliser",
                ref="N12-SOURCE",
                expected=1,
                acquis_ref="N12-ACQUIS"
            )

            check(
                "integrated_acquisition",
                acquired["acquis"][
                    "source_sha256"
                ] == original_hash
            )

            ablation = call(
                "acquis.ablation",
                ref="N12-ACQUIS"
            )

            DATA["integrated_ablation"] = ablation

            check(
                "integrated_ablation_equivalent",
                ablation["equivalent"]
                and ablation["cold_calls"] == 2
                and ablation["warm_calls"] == 0
            )

            reuse = call(
                "acquis.reutiliser",
                ref="N12-ACQUIS",
                target_ref="N12-REUSE"
            )

            check(
                "integrated_persistent_reuse",
                reuse["reuse_measurement"][
                    "actual_producer_calls"
                ] == 0
            )

            revised = call(
                "composition.reviser",
                ref="N12-SOURCE",
                expected=1,
                changes={
                    "R": {
                        "mesures": [
                            {
                                "duree_h": x,
                                "evidence_ref":
                                    "VAR-" + str(x)
                            }
                            for x in (4, 5, 6)
                        ]
                    }
                }
            )

            check(
                "integrated_causal_revision",
                revised["version"] == 2
                and revised["state"][
                    "recalculated"
                ] == ["R"]
                and revised["state"][
                    "reused"
                ] == ["U"]
                and revised["state"]["results"][
                    "R"
                ]["value"]["duree_h"] == 5
            )

            check(
                "stale_generation_write_refused",
                refused(lambda: call(
                    "composition.reviser",
                    ref="N12-SOURCE",
                    expected=1,
                    changes={
                        "U": {
                            "constraints": bad
                        }
                    }
                ))
            )

            rejected = call(
                "composition.reviser",
                ref="N12-SOURCE",
                expected=2,
                changes={
                    "U": {
                        "constraints": bad
                    }
                }
            )

            check(
                "contradiction_refused",
                rejected["state"]["results"][
                    "U"
                ]["nature"] == "RESULTAT_REFUSE"
            )

            check(
                "consumer_blocked_after_refusal",
                rejected["state"]["results"][
                    "R"
                ].get("reason") == "UPSTREAM_HOLD"
                and not rejected["state"][
                    "results"
                ]["R"]["usable"]
            )

            check(
                "refused_generation_not_capitalized",
                refused(lambda: call(
                    "acquis.capitaliser",
                    ref="N12-SOURCE",
                    expected=3,
                    acquis_ref="N12-BAD-ACQUIS"
                ))
            )

            check(
                "readonly_actor_cannot_write",
                refused(lambda: svc.appeler(
                    reader,
                    "patrimoine.composition.creer",
                    {
                        "ref": "N12-READONLY",
                        "nodes": nodes(
                            good, [1, 2, 3]
                        ),
                        "links": links
                    }
                ))
            )

            org2 = "org:native12-other"

            svc.inscrire(
                org2,
                "principal:b",
                "actor:b",
                ["LIRE"]
            )

            actor2 = svc.operateur(
                org2, "actor:b"
            )

            check(
                "organization_isolation",
                refused(lambda: svc.appeler(
                    actor2,
                    "patrimoine.acquis.lire",
                    {"ref": "N12-ACQUIS"}
                ))
            )

            check(
                "historical_generation_immutable",
                BC.digest(call(
                    "composition.lire",
                    ref="N12-SOURCE",
                    version=1
                )["state"]) == original_hash
            )

            # Exercise the genuine native confinement
            # path once, with its fixed lab candidate.

            probe = call(
                "obsidure.confinement.qualifier"
            )

            DATA["confinement_probe"] = probe

            check(
                "confinement_no_fallback",
                probe["unconfined_fallback"]
                is False
            )

            check(
                "confinement_no_false_authority",
                probe["authority"] == "NONE"
                and not probe[
                    "independent_security_qualification"
                ]
            )

            DATA["confinement_lab_pass"] = (
                probe["status"]
                == "LAB_CONFINEMENT_PROBE_PASS"
            )

            frontier = call(
                "integration.execution.etat"
            )

            DATA["native_frontiers"] = frontier

            check(
                "execution_boundaries_preserved",
                not frontier["closure_allowed"]
                and not frontier[
                    "scheduler_automatic_start"
                ]
                and frontier["release"] == "HOLD"
            )

            svc.fermer()

            svc = C.Service(db)

            actor = svc.operateur(
                org, "actor:a"
            )

            restored = call(
                "acquis.lire",
                ref="N12-ACQUIS"
            )

            check(
                "persistent_acquisition_restart",
                restored == acquired
            )

            check(
                "persistent_receipt_restart",
                isinstance(call(
                    "composition.recu_qualification.lire",
                    ref="N12-RECEIPT"
                ), dict)
            )

            check(
                "persistent_refusal_restart",
                call(
                    "composition.lire",
                    ref="N12-SOURCE"
                )["state"]["results"]["U"][
                    "nature"
                ] == "RESULTAT_REFUSE"
            )

        finally:
            svc.fermer()

        lab_bytes = sum(
            p.stat().st_size
            for p in Path(temp).rglob("*")
            if p.is_file()
        )

        DATA["laboratory_disk_bytes"] = lab_bytes

        check(
            "laboratory_disk_limit",
            lab_bytes <= LIMIT
        )

    # ------------------------------------------------
    # Mechanical coverage matrix: 18 obligations
    # ------------------------------------------------

    passed = {
        row["name"]
        for row in DATA["checks"]
        if row["status"] == "PASS"
    }

    definitions = [
        (
            "E01",
            "Integralite patrimoniale",
            [],
            "Inventaire exhaustif multi-sources non etabli"
        ),
        (
            "E02",
            "Classification contextuelle multi-role",
            [],
            "Qualification globale des roles non etablie"
        ),
        (
            "E03",
            "Conservation des comportements historiques",
            ["historical_generation_immutable"],
            "Equivalence comportementale globale ouverte"
        ),
        (
            "E04",
            "Ordonnancement global et local",
            ["integrated_causal_revision"],
            "Travailleur Scheduler non raccorde"
        ),
        (
            "E05",
            "Proprietaires natifs des mecanismes",
            ["all_17_producers_present"],
            "Matrice exhaustive des proprietaires ouverte"
        ),
        (
            "E06",
            "Convergence native",
            [
                "strict_composition_active",
                "strict_persistence_active"
            ],
            "Frontieres Scheduler et UDIP ouvertes"
        ),
        (
            "E07",
            "Stabilisation fractale",
            ["producer_fingerprints_stable"],
            "Stabilisation multi-echelles non qualifiee"
        ),
        (
            "E08",
            "Qualification cumulative",
            ["native11_series_reports_pass"],
            "Regression exhaustive et independante ouverte"
        ),
        (
            "E09",
            "Capitalisation des acquis",
            [
                "integrated_acquisition",
                "integrated_ablation_equivalent",
                "persistent_acquisition_restart"
            ],
            "Demonstration limitee aux producteurs testes"
        ),
        (
            "E10",
            "Local-first",
            ["laboratory_disk_limit"],
            "Qualification multi-machines non executee"
        ),
        (
            "E11",
            "Separation capacite et autorite",
            [
                "readonly_actor_cannot_write",
                "execution_boundaries_preserved"
            ],
            "Qualification independante de la frontiere ouverte"
        ),
        (
            "E12",
            "Persistance sessions agents machines",
            [
                "persistent_acquisition_restart",
                "persistent_receipt_restart"
            ],
            "Reprise distribuee multi-machines ouverte"
        ),
        (
            "E13",
            "Structures scientifiques",
            [],
            "Raccordement exhaustif des metriques et oracles ouvert"
        ),
        (
            "E14",
            "Qualification producteur consommateur",
            [
                "integrated_native_composition",
                "consumer_blocked_after_refusal"
            ],
            "Couverture des 17 producteurs non exhaustive"
        ),
        (
            "E15",
            "Separation des phases",
            ["execution_boundaries_preserved"],
            "Application exhaustive du plan directeur ouverte"
        ),
        (
            "E16",
            "Amelioration des outils en usage",
            [],
            "Mesures Tooling longitudinales non consolidees ici"
        ),
        (
            "E17",
            "Mesures ressources temps cout",
            [
                "integrated_ablation_equivalent",
                "laboratory_disk_limit"
            ],
            "Mesures temps cout ressources globales ouvertes"
        ),
        (
            "E18",
            "Prevention mecanique des omissions",
            [
                "historically_declared_operations_present",
                "execution_boundaries_preserved"
            ],
            "Exhaustivite patrimoniale non demontree"
        )
    ]

    obligations = []

    for ident, title, evidence, remaining in definitions:

        observed = [
            name for name in evidence
            if name in passed
        ]

        obligations.append({
            "id": ident,
            "title": title,
            "status": (
                "PARTIAL_EVIDENCE"
                if observed
                else "NOT_ESTABLISHED_BY_THIS_PASS"
            ),
            "observed_checks": observed,
            "required_checks": evidence,
            "remaining_boundary": remaining,
            "closed": False
        })

    DATA["obligations"] = obligations

    DATA["obligation_count"] = len(obligations)

    DATA["obligations_closed"] = 0

    DATA["boundaries"] = [
        {
            "id": "B01",
            "mechanism": "Scheduler",
            "status": "OPEN",
            "reason": "Worker composition binding absent"
        },
        {
            "id": "B02",
            "mechanism": "UDIP",
            "status": "OPEN",
            "reason": "Authentic proof resolution absent"
        },
        {
            "id": "B03",
            "mechanism": "Reunification",
            "status": "OPEN",
            "reason": "General behavioral qualification absent"
        },
        {
            "id": "B04",
            "mechanism": "Dependencies",
            "status": "PARTIAL",
            "reason": "Static local imports only"
        },
        {
            "id": "B05",
            "mechanism": "Obsidure",
            "status": (
                "LAB_PASS_ONLY"
                if DATA["confinement_lab_pass"]
                else "HOLD"
            ),
            "reason": "No independent security qualification"
        },
        {
            "id": "B06",
            "mechanism": "LOT05/LOT06",
            "status": "PARTIAL",
            "reason": "Cross-registry atomicity not established"
        },
        {
            "id": "B07",
            "mechanism": "Patrimoine",
            "status": "OPEN",
            "reason": "Exhaustive source coverage not established"
        }
    ]

    after = source_inventory()

    check(
        "runtime_source_integrity_preserved",
        before == after
    )

    check(
        "runtime_head_preserved",
        git(REPO, "rev-parse", "HEAD")
        == DATA["runtime_git"]["head"]
    )

    check(
        "runtime_branch_preserved",
        git(REPO, "branch", "--show-current")
        == DATA["runtime_git"]["branch"]
    )

    check(
        "runtime_worktree_status_preserved",
        git(REPO, "status", "--porcelain")
        == DATA["runtime_git"]["status_before"]
    )

    manifest = {
        "schema": "p1/native12/canonical-manifest/1",
        "runtime_head": DATA["runtime_git"]["head"],
        "source_count": len(after),
        "sources": after,
        "operations": operations,
        "producers": producers,
        "modules": {
            module.__name__: {
                "path": str(
                    Path(module.__file__).resolve()
                ),
                "sha256": file_hash(
                    Path(module.__file__)
                ),
                "functions": module_functions(
                    module
                )
            }
            for module in modules
        },
        "dependency_inventory": deps,
        "historical_reports": history,
        "obligations": obligations,
        "boundaries": DATA["boundaries"],
        "release": "HOLD"
    }

    manifest["manifest_sha256"] = digest(
        manifest
    )

    atomic_json(MANIFEST, manifest)

    DATA["manifest_sha256"] = manifest[
        "manifest_sha256"
    ]

    DATA["source_count"] = len(after)

    DATA["status"] = (
        "CONSOLIDATED_PARTIAL"
        if not DATA["failures"]
        else "BLOCKED_REGRESSION"
    )

    DATA["closure_allowed"] = False

    lines = [
        "# P1 — NATIVE12 — Checkpoint canonique",
        "",
        "Statut : " + DATA["status"],
        "Release : HOLD",
        "",
        "## Runtime",
        "",
        "- HEAD : " + DATA["runtime_git"]["head"],
        "- Operations : " + str(len(operations)),
        "- Producteurs : " + str(len(producers)),
        "- Sources inventoriees : " + str(len(after)),
        "- Manifeste : " + DATA["manifest_sha256"],
        "",
        "## Obligations",
        ""
    ]

    for item in obligations:
        lines.append(
            "- "
            + item["id"]
            + " : "
            + item["status"]
            + " — "
            + item["remaining_boundary"]
        )

    lines.extend([
        "",
        "## Frontieres restantes",
        ""
    ])

    for item in DATA["boundaries"]:
        lines.append(
            "- "
            + item["mechanism"]
            + " : "
            + item["status"]
            + " — "
            + item["reason"]
        )

    lines.extend([
        "",
        "## Reprise",
        "",
        "Ne pas reinstaller les patches NATIVE08-11D.",
        "Ne pas rouvrir les campagnes historiques.",
        "Traiter uniquement les ecarts documentes.",
        "Ne pas confondre consolidation et qualification globale.",
        "Aucune promotion de release.",
        ""
    ])

    RESUME.write_text(
        "\n".join(lines),
        encoding="utf-8"
    )


try:
    main()

except Exception as exc:
    import traceback

    traceback.print_exc()

    DATA["status"] = "BLOCKED"

    DATA["error"] = {
        "type": type(exc).__name__,
        "message": str(exc)
    }

finally:
    DATA["elapsed_s"] = round(
        time.monotonic() - START, 3
    )

    DATA["pass_count"] = sum(
        row["status"] == "PASS"
        for row in DATA["checks"]
    )

    DATA["fail_count"] = len(
        DATA["failures"]
    )

    atomic_json(REPORT, DATA)

    print(
        json.dumps({
            "status": DATA["status"],
            "pass": DATA["pass_count"],
            "fail": DATA["fail_count"],
            "historical_pass_checks": DATA.get(
                "historical_pass_checks"
            ),
            "operations": DATA.get(
                "operation_count"
            ),
            "patrimoine_operations": DATA.get(
                "patrimoine_operation_count"
            ),
            "producers": DATA.get(
                "producer_count"
            ),
            "sources": DATA.get(
                "source_count"
            ),
            "obligations": DATA.get(
                "obligation_count"
            ),
            "obligations_closed": DATA.get(
                "obligations_closed"
            ),
            "confinement_lab_pass": DATA.get(
                "confinement_lab_pass"
            ),
            "manifest_sha256": DATA.get(
                "manifest_sha256"
            ),
            "elapsed_s": DATA["elapsed_s"],
            "release": "HOLD"
        }, ensure_ascii=False),
        flush=True
    )

sys.exit(
    0 if DATA["status"]
    == "CONSOLIDATED_PARTIAL"
    else 1
)
