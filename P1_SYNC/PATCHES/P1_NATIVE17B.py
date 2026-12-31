import sys
import os
import json
import hashlib
import shutil
import tempfile
import traceback
import subprocess
from pathlib import Path

T = Path(sys.argv[1]).resolve()
SYNC = Path(sys.argv[2]).resolve()
ROOT = SYNC / "P1_SYNC"

target = (
    T / "p1_heritage_integration" /
    "native_business_scheduler_consumer.py"
)

report = {
    "status": "HOLD",
    "checks": [],
    "release": "HOLD",
    "execution_authorized": False,
    "kx108_mutation": False,
}

base = None
candidate = None
installed = False

def check(name, condition):
    report["checks"].append({
        "name": name,
        "pass": bool(condition),
    })
    print("PASS" if condition else "FAIL", name)
    if not condition:
        raise AssertionError(name)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def atomic_write(path, data):
    fd, tmp = tempfile.mkstemp(
        prefix=".n17b-", dir=path.parent
    )
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

EXTENSION = r'''

# NATIVE17B_BUSINESS_PROVENANCE

from obsidia_p1_business_domains_v1 import (
    operation as _n17b_operation,
)

_N17B_PREVIOUS_EXECUTE = guarded_execute

N17B_PROOF_PREFIX = "analytique:"

def _n17b_validate_proofs(service, mission, step, org):
    entree = step.get("entree") or {}
    proofs = entree.get("preuves") or {}

    require(
        isinstance(proofs, dict),
        "N17B_PROOFS_INVALID"
    )

    analytical = {
        name: ref
        for name, ref in proofs.items()
        if isinstance(name, str)
        and name.startswith(N17B_PROOF_PREFIX)
    }

    if not analytical:
        return

    # Les preuves analytiques gardent leur propre
    # espace de noms. Elles ne remplacent jamais
    # une preuve metier exigee par le domaine.
    _, spec = _n17b_operation(
        entree["domaine"],
        entree["operation"],
        entree.get("pack")
    )

    require(
        not set(analytical)
        & set(spec["preuves_necessaires"]),
        "N17B_PROOF_KIND_COLLISION"
    )

    org_ref = org[
        "actor_assignment_extension"
    ]["organization_id"]

    require(
        resolve_organization(service, org)
        == org_ref,
        "N17B_ORGANIZATION_MISMATCH"
    )

    definitions = {
        t["id"]: t
        for t in mission["workflow"]["etapes"]
    }

    dependencies = set(step.get("depend_de") or [])

    for name, ref in analytical.items():

        require(
            isinstance(ref, str)
            and ref in dependencies,
            "N17B_PROOF_NOT_DIRECT_DEPENDENCY"
        )

        upstream = definitions.get(ref)

        require(
            upstream is not None
            and upstream["fonction"] == "besoin.traduire",
            "N17B_PRODUCER_INVALID"
        )

        encoded = upstream.get(
            "entree", {}
        ).get("valeur")

        require(
            isinstance(encoded, str)
            and encoded.startswith(MARKER),
            "N17B_DESCRIPTOR_REQUIRED"
        )

        desc = decode_descriptor(encoded)

        result = mission["resultats"].get(ref)

        require(
            result is not None
            and result.get("etat") == "FAITE",
            "N17B_UPSTREAM_NOT_COMPLETED"
        )

        actual = resolve(service, org_ref, desc)

        require(
            result.get("entree_sha256")
            == S.sha({"valeur": actual}),
            "N17B_CONSUMED_INPUT_HASH_INVALID"
        )

        require(
            result.get("definition_sha256")
            == S.sha(upstream),
            "N17B_DEFINITION_HASH_INVALID"
        )

        require(
            result.get("sortie_sha256")
            == S.sha(result.get("sortie")),
            "N17B_OUTPUT_HASH_INVALID"
        )

        require(
            isinstance(result.get("sortie"), dict)
            and result["sortie"].get("statut")
            == "REPRESENTATIONS_CONCORDANTES",
            "N17B_TRANSLATION_NOT_CONCORDANT"
        )

def guarded_execute(self, mission, step, org):
    if step.get("fonction") == "metier.operer":
        try:
            _n17b_validate_proofs(
                self, mission, step, org
            )
        except S.Refus as exc:
            return {
                "conforme": False,
                "raisons": [exc.code]
            }
        except (
            KeyError, TypeError, ValueError,
            AttributeError
        ):
            return {
                "conforme": False,
                "raisons": ["N17B_PROVENANCE_INVALID"]
            }

    # Le moteur natif conserve le dernier mot sur
    # les mandats, dependances et preuves metier.
    return _N17B_PREVIOUS_EXECUTE(
        self, mission, step, org
    )
'''

TEST = '\nimport sys\nimport json\nimport tempfile\nfrom pathlib import Path\nfrom copy import deepcopy\nfrom datetime import datetime, timezone\n\nT = Path(sys.argv[1])\nSYNC = Path(sys.argv[2])\n\nsys.path[:0] = [\n    str(T),\n    str(T / "apps"),\n    str(T / "scripts"),\n    str(T / "tests" / "integration"),\n]\n\nimport obsidia_p1_canonical_runtime_v1\nimport obsidia_p1_client_service_v1 as S\nimport obsidia_p1_service_lab_v1 as L\nimport obsidia_p1_scheduler_v1 as SCH\nimport obsidia_p1_business_domains_v1 as DOM\n\nfrom p1_heritage_integration import (\n    native_business_scheduler_consumer as SC,\n    native_business_persistence as BP,\n)\n\nchecks = []\n\ndef check(name, value):\n    if not value:\n        raise AssertionError(name)\n    checks.append(name)\n    print("PASS", name)\n\nA = "org:n17b-alpha"\nB = "org:n17b-beta"\nSTOCK = "mandat:e02:reservation_stock"\n\nwith tempfile.TemporaryDirectory(\n    prefix="p1-native17b-",\n    dir=Path.home() / "Downloads"\n) as td:\n\n    clock = L.Horloge(\n        datetime(\n            2026, 12, 29, 10,\n            tzinfo=timezone.utc\n        )\n    )\n\n    svc = S.Service(\n        Path(td),\n        horloge=clock\n    )\n\n    try:\n        for org in (A, B):\n            L.etablir(\n                svc, org,\n                missions_en_plus=8,\n                mandats={\n                    "actor:ada": [STOCK],\n                }\n            )\n\n            svc.fixer_quotas(\n                org,\n                requetes_par_minute=100000,\n                missions_ouvertes=100,\n                executions_par_heure=100000\n            )\n\n        q = svc.operateur(A, "actor:ada")\n        e = svc.espace(A, "actor:ada")\n\n        def call(op, **kw):\n            return svc.appeler(\n                q, op, kw\n            )["resultat"]\n\n        def create_composition():\n            BP.create(\n                svc, q, e,\n                ref="N17BANALYTICAL",\n                nodes=[{\n                    "id": "U",\n                    "producer": "UDIP_CONSTRAINTS",\n                    "args": {\n                        "constraints": {\n                            "A": [{\n                                "id": "limit",\n                                "value": 10,\n                                "satisfied": True,\n                            }]\n                        }\n                    }\n                }],\n                links=[]\n            )\n\n            saved = BP.read(\n                svc, q, e,\n                ref="N17BANALYTICAL"\n            )\n\n            return saved, SC.descriptor(\n                "N17BANALYTICAL",\n                saved["version"],\n                saved["state"],\n                "U"\n            )\n\n        saved, desc = create_composition()\n        encoded = SC.encode_descriptor(desc)\n\n        check(\n            "analytical_composition_resolved",\n            SC.resolve(svc, A, desc) is not None\n        )\n\n        native_org = svc._org(e)[\n            "corps"\n        ]["organisation"]\n\n        check(\n            "native_business_mandate",\n            DOM.mandat(\n                native_org,\n                S.iso(clock()),\n                STOCK,\n                "actor:ada"\n            ) is not None\n        )\n\n        def workflow(\n            value=encoded,\n            actor="actor:ada",\n            proof_ref="analytical",\n            include_analytical=True\n        ):\n            proofs = {\n                "etat_stock_initial": "stock",\n                "mandat_commercial": "$mandat",\n            }\n\n            deps = ["stock"]\n\n            if include_analytical:\n                proofs[\n                    "analytique:qualification"\n                ] = proof_ref\n                deps.append("analytical")\n\n            return {\n                "etapes": [\n                    {\n                        "id": "stock",\n                        "fonction": "logiciel.lire",\n                        "entree": {\n                            "format": "CSV_BYTES",\n                            "contenu": "sku,qty\\nS1,10\\n",\n                        },\n                        "depend_de": [],\n                    },\n                    {\n                        "id": "analytical",\n                        "fonction": "besoin.traduire",\n                        "entree": {\n                            "valeur": value\n                        },\n                        "depend_de": [],\n                    },\n                    {\n                        "id": "business",\n                        "fonction": "metier.operer",\n                        "acteur": actor,\n                        "entree": {\n                            "domaine": "E02",\n                            "operation":\n                                "RESERVER_RESSOURCE",\n                            "donnees": {\n                                "sku": "S1",\n                                "quantite": 2,\n                                "unite": "boites",\n                                "commande_ref": "C1",\n                            },\n                            "constats": {\n                                "registre_stock_labo":\n                                    "stock"\n                            },\n                            "preuves": proofs,\n                        },\n                        "depend_de": deps,\n                    },\n                ]\n            }\n\n        worker = SCH.Travailleur(\n            svc, "travailleur:n17b"\n        )\n\n        def mission(i, w):\n            ref = "mission:lot-" + str(i)\n\n            try:\n                call(\n                    "mission.creer",\n                    mission_ref=ref,\n                    workflow=w\n                )\n            except S.Refus as exc:\n                print(\n                    "MISSION_CREATION_REFUS",\n                    ref,\n                    exc.code,\n                    repr(exc.detail),\n                    flush=True\n                )\n                raise\n\n            call(\n                "ordonnanceur.confier",\n                mission_ref=ref\n            )\n\n            return ref\n\n        def run(ref):\n            for _ in range(20):\n                current = e.lire(\n                    "mission", ref\n                )["corps"]\n\n                if current["etat"] in (\n                    "TERMINEE",\n                    "BLOQUEE",\n                    "REFUSEE",\n                    "ANNULEE"\n                ):\n                    return current\n\n                if worker.tour() is None:\n                    break\n\n            return e.lire(\n                "mission", ref\n            )["corps"]\n\n        # Parcours metier de reference.\n        ref = mission(\n            0,\n            workflow(include_analytical=False)\n        )\n\n        baseline = run(ref)\n\n        print(\n            "BASELINE",\n            json.dumps(baseline, default=str)\n        )\n\n        check(\n            "native_business_baseline_completed",\n            baseline["etat"] == "TERMINEE"\n        )\n\n        # Parcours raccorde.\n        ref = mission(1, workflow())\n        completed = run(ref)\n\n        print(\n            "INTEGRATED",\n            json.dumps(completed, default=str)\n        )\n\n        check(\n            "integrated_business_mission_completed",\n            completed["etat"] == "TERMINEE"\n        )\n\n        rows = completed["resultats"]\n\n        check(\n            "actual_analytical_step_completed",\n            rows["analytical"]["etat"] == "FAITE"\n        )\n\n        check(\n            "actual_business_step_completed",\n            rows["business"]["etat"] == "FAITE"\n        )\n\n        business = rows["business"]["sortie"]\n\n        check(\n            "native_udip_translation",\n            business["statut"]\n            == "UDIP_TRANSLATED_CANDIDATE"\n        )\n\n        check(\n            "native_verified_identity",\n            business["identite"]\n            == "VERIFIED_IN_LOCAL_REGISTRY"\n        )\n\n        check(\n            "native_mandate_preserved",\n            business["mandat"]["porte_par"]\n            == "actor:ada"\n        )\n\n        check(\n            "native_analytical_proof_consumed",\n            business["preuves"][\n                "analytique:qualification"\n            ] == rows["analytical"]["sortie_sha256"]\n        )\n\n        check(\n            "native_stock_proof_preserved",\n            business["preuves"][\n                "etat_stock_initial"\n            ] == rows["stock"]["sortie_sha256"]\n        )\n\n        check(\n            "analytical_proof_not_execution_authority",\n            business["execution_autorisee"] is False\n        )\n\n        check(\n            "business_data_preserved",\n            business["donnees"]\n            == baseline["resultats"][\n                "business"\n            ]["sortie"]["donnees"]\n        )\n\n        # Un resultat ordinaire ne peut pas etre\n        # presente comme preuve analytique native.\n        ref = mission(\n            2,\n            workflow(value={"fake": True})\n        )\n\n        fake = run(ref)\n\n        check(\n            "ordinary_result_not_analytical_proof",\n            fake["resultats"].get(\n                "business", {}\n            ).get("etat") != "FAITE"\n            and "N17B_DESCRIPTOR_REQUIRED"\n            in json.dumps(fake)\n        )\n\n        # Le raccordement ne confere aucun mandat.\n        try:\n            mission(\n                3,\n                workflow(actor="actor:noe")\n            )\n        except S.Refus as exc:\n            print("MANDATE_REFUS", exc.code, exc.detail)\n\n            check(\n                "missing_business_mandate_refused",\n                "MANDAT_METIER_ABSENT"\n                in str(exc.detail)\n            )\n        else:\n            check(\n                "missing_business_mandate_refused",\n                False\n            )\n\n        # Validation du refus sur preuve alteree,\n        # sans modifier le stockage natif.\n        altered = deepcopy(completed)\n\n        altered["resultats"]["analytical"][\n            "entree_sha256"\n        ] = "0" * 64\n\n        step = next(\n            t for t in altered["workflow"]["etapes"]\n            if t["id"] == "business"\n        )\n\n        try:\n            SC._n17b_validate_proofs(\n                svc, altered, step, native_org\n            )\n        except S.Refus as exc:\n            check(\n                "altered_input_proof_refused",\n                exc.code\n                == "N17B_CONSUMED_INPUT_HASH_INVALID"\n            )\n        else:\n            check(\n                "altered_input_proof_refused",\n                False\n            )\n\n        # Revision de la composition apres\n        # production : le resultat reste historique.\n        BP.revise(\n            svc, q, e,\n            ref="N17BANALYTICAL",\n            expected=saved["version"],\n            changes={\n                "U": {\n                    "constraints": {\n                        "A": [{\n                            "id": "limit",\n                            "value": 15,\n                            "satisfied": True,\n                        }]\n                    }\n                }\n            }\n        )\n\n        try:\n            SC._n17b_validate_proofs(\n                svc, completed, step, native_org\n            )\n        except S.Refus as exc:\n            check(\n                "stale_analytical_proof_refused",\n                exc.code\n                == "N15_COMPOSITION_VERSION_CHANGED"\n            )\n        else:\n            check(\n                "stale_analytical_proof_refused",\n                False\n            )\n\n        check(\n            "historical_business_result_preserved",\n            e.lire(\n                "mission", "mission:lot-1"\n            )["corps"] == completed\n        )\n\n        print(\n            "N17B_QUALIFICATION=" +\n            json.dumps({\n                "checks": checks,\n                "business_result": business,\n                "analytical_result":\n                    rows["analytical"],\n                "execution_authorized": False,\n            }, default=str)\n        )\n\n    finally:\n        svc.fermer()\n'

def main():
    global base, candidate, installed

    check(
        "disk_reserve",
        shutil.disk_usage(T).free > 4 * 1024**3
    )

    previous = json.loads(
        (ROOT / "REPORTS" / "NATIVE17A.json")
        .read_text(encoding="utf-8-sig")
    )

    check(
        "native17a_acquired",
        previous["status"] == "PASS"
    )

    contracts = (
        ROOT / "CHECKPOINTS" /
        "NATIVE17B_CONTRACTS.json"
    )

    check(
        "exact_contract_integrity",
        digest(contracts.read_bytes())
        == "db57bb90c09ae93e2f3d44f0201331fb29943091b963c5fedd12622f6e277721"
    )

    data = json.loads(
        contracts.read_text(encoding="utf-8-sig")
    )

    for f in data["files"]:
        check(
            "source_integrity:" + f["path"],
            digest(
                (T / f["path"]).read_bytes()
            ) == f["sha256"]
        )

    runtime = T / "obsidia_p1_canonical_runtime_v1.py"
    rt_sha = digest(runtime.read_bytes())

    base = target.read_bytes()

    check(
        "native17a_consumer_present",
        b"NATIVE17_CONSUMED_INPUT" in base
    )

    check(
        "native17b_not_already_installed",
        b"NATIVE17B_BUSINESS_PROVENANCE" not in base
    )

    backup = (
        ROOT / "CHECKPOINTS" /
        "NATIVE17B_CONSUMER_BEFORE.json"
    )

    backup.write_text(
        json.dumps({
            "path": str(target.relative_to(T)),
            "sha256": digest(base),
            "source": base.decode("utf-8-sig"),
        }, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    candidate = base + EXTENSION.encode("utf-8")

    compile(candidate, str(target), "exec")
    compile(TEST, "<native17b-lab>", "exec")

    check(
        "consumer_unchanged_before_install",
        target.read_bytes() == base
    )

    atomic_write(target, candidate)
    installed = True

    proc = subprocess.run(
        [
            sys.executable,
            "-B",
            "-c",
            TEST,
            str(T),
            str(SYNC),
        ],
        cwd=T,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env={
            **os.environ,
            "PYTHONIOENCODING": "utf-8",
        },
        timeout=900
    )

    print(proc.stdout)
    print(proc.stderr)

    check(
        "native_business_integration_pass",
        proc.returncode == 0
    )

    evidence = [
        line.split("=", 1)[1]
        for line in proc.stdout.splitlines()
        if line.startswith("N17B_QUALIFICATION=")
    ]

    check(
        "qualification_evidence_present",
        len(evidence) == 1
    )

    report["qualification"] = json.loads(
        evidence[0]
    )

    check(
        "canonical_runtime_unchanged",
        digest(runtime.read_bytes()) == rt_sha
    )

    check(
        "candidate_integrity_preserved",
        target.read_bytes() == candidate
    )

    report["consumer_before_sha256"] = digest(base)
    report["consumer_after_sha256"] = digest(candidate)
    report["runtime_installed"] = True

    report["frontiers"] = {
        "native_udip_analytical_consumption":
            "VERIFIED_ON_TESTED_WORKFLOW",
        "analytical_qualification_receipt_consumption":
            "OPEN",
        "udip_execution_proof":
            "NOT_ESTABLISHED",
        "scheduler_lot05_lot06_atomic_binding":
            "OPEN",
        "independent_qualification":
            "OPEN",
    }

    report["status"] = "PASS"

try:
    main()

except Exception as exc:
    report["error_type"] = type(exc).__name__
    report["error"] = str(exc)
    traceback.print_exc()

    if installed:
        if target.read_bytes() == candidate:
            atomic_write(target, base)
            report["rollback"] = "EXACT"
            report["runtime_installed"] = False
        else:
            report["rollback"] = (
                "REFUSED_CONCURRENT_MODIFICATION"
            )

finally:
    report["passed"] = sum(
        x["pass"] for x in report["checks"]
    )

    report["total"] = len(report["checks"])

    dest = ROOT / "REPORTS" / "NATIVE17B.json"

    dest.write_text(
        json.dumps(
            report,
            indent=2,
            ensure_ascii=False,
            default=str
        ),
        encoding="utf-8"
    )

    print("REPORT=", dest)
    print("STATUS=", report["status"])
    print("INSTALLATION_CHECKS=",
          report["passed"], "/", report["total"])

    print(
        "FUNCTIONAL_CHECKS=",
        len(
            report.get(
                "qualification", {}
            ).get("checks", [])
        )
    )

    print("RELEASE=HOLD")

sys.exit(0 if report["status"] == "PASS" else 1)
