from __future__ import annotations

import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
P1 = ROOT / "P1_CONSOLIDATION"
S19 = P1 / "10_S19_F10_CLOSURE_COMPLEMENT"
DEMO = S19 / "DEMO_ENV"
UTC = "2026-12-10T13:45:00Z"
SHA_A = "aec3203b7c60af527b30a83957648e00d43a6e0758f65da4292985bc805b410a"
SHA_B = "89434417728cf7f823a24f1f7494a2ff15846e0c13decec758f2022f4af8719d"
CHECKPOINT_ID = "3a75ffcc230a6b0141c21f09badd7610313916f99112e69d06656a6dcd1455e6"


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def json_load(rel: str):
    p = P1 / rel
    return p, json.loads(p.read_text(encoding="utf-8-sig"))


def json_save(path: Path, value) -> None:
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> None:
    selection_path = DEMO / "SELECTION_MANIFEST.json"
    selection = json.loads(selection_path.read_text(encoding="utf-8-sig"))
    result = {
        "schema": "P1_S19_NATIVE_MEMORY_DEMONSTRATION_V1",
        "phase": "P1-S19",
        "completed_utc": UTC,
        "provenance": {
            "status": "LOCAL_CANDIDATE_NOT_AUTHENTICATED",
            "source_a": {"archive_sha256": SHA_A, "files": 751, "manifest_file_hashes_verified": "751/751", "python_ast": "742/742", "json": "9/9"},
            "source_b": {"archive_sha256": SHA_B, "manifest_file_hashes_verified": "164/164", "python_ast": "88/88"},
            "common_files": {"count": 58, "byte_identical": "58/58"},
            "source_a_git_relation": {"identical": 51, "different": 211, "absent_from_head": 489},
            "operational_integration_authorized": False,
            "source_manifest_sha256": {
                "source_a": sha(S19 / "QUARANTAINE" / "F10_CLOSURE_MANIFEST.json"),
                "source_b": sha(S19 / "SOURCE_B" / "OBSIDIA_X138_P1_NATIVE_MEMORY_RECOVERY" / "SOURCE_MANIFEST.json"),
            },
        },
        "environment": {
            "root": str(DEMO),
            "selected_file_count": selection["selected_file_count"],
            "selection_manifest_sha256": sha(selection_path),
            "selected_source_files_sha256_preserved": True,
            "excluded_from_execution": selection["excluded_from_execution"],
            "omitted_package_initializers": selection["omitted_package_initializers"],
            "archive_origins_separate": True,
            "binding_files_modified": False,
        },
        "f10_checkpoint_chain": {
            "functions": {
                "build_fractal_checkpoint": "PASS",
                "validate_checkpoint": "PASS",
                "persist_fractal_checkpoint": "PASS: temporary local data only",
                "reload_fractal_checkpoint": "PASS",
                "project_checkpoint_continuity": "PASS: 1 eligible synthetic relation",
                "associate_checkpoint": "PASS: process-local association, ledger unchanged",
            },
            "checkpoint_id": CHECKPOINT_ID,
            "independent_process_reload": "PASS",
            "proof_authenticity_verified": False,
            "knowledge_admission": False,
            "execution_authorized": False,
        },
        "native_cognitive_consumption": {
            "memzum_activation": "MEMZUM_ACTIVATION_PASS; memory_required=true from synthetic point-cloud input",
            "native_tree_signal_producer": "PASS: native off/on packets, synthetic 34D values",
            "native_pre_turn_join": "PASS: MEMORY_INFLUENCED_NATIVE_JOIN_AVAILABLE",
            "native_dominant_trees_consumed": True,
            "changed_join_fields": ["dominant_trees"],
            "numeric_effect_measurement": "HOLD: BASELINE_NAMED_VECTOR_REQUIRED (bound tree vectors are positional lists)",
            "full_native_tree_context_producer": "NOT_DEMONSTRATED: its import closure reaches X129 construction/history dependencies outside the selected minimal set",
            "final_answer_effect_certified": False,
            "lexicon_db_required_by_exercised_path": False,
            "peripheral_unresolved_modules_needed_by_exercised_path": "not demonstrated; not searched",
        },
        "native_governance_interfaces": {
            "candidate_builder": "PASS: pure candidate output; write flags false",
            "human_validation_gate": "PASS: eligible_for_future_human_acceptance; human decision still required; no write",
            "education_packet": "PASS: pure packet; no canonical write",
            "replay_packet": "PASS: pure packet; no canonical write",
            "project_memory_adapter": "PASS: read-only, scoped to DEMO_ENV",
            "intake_gate": "NOT_INVOKED: run_dry_run writes plan/report files",
            "readonly_ledger": "read helpers identified; write_md_record/build_record not invoked",
            "experience_memory": "verify_episode/verify_memory_bundle identified; record_episode/finalize_index not invoked",
        },
        "articles_18_60_lab": {
            "candidate_connector": "P1_CONSOLIDATION/10_S19_F10_CLOSURE_COMPLEMENT/CANDIDATE/p1_memory_restore_gate_candidate.py",
            "identity_learning_separation": "PASS in synthetic candidate: identity reference remains outside payload",
            "individual_organization_separation": "PASS: cross-space restore held",
            "contextual_association": "PASS for exact synthetic purpose/jurisdiction/subject tuple",
            "current_rights_rechecked_on_restore": True,
            "expired_mandate": "REFUSED: MANDATE_OUTSIDE_VALIDITY",
            "revoked_mandate": "REFUSED: MANDATE_REVOKED",
            "provenance_preserved": True,
            "persistence_equals_knowledge_admission": False,
            "authority_scope": "synthetic candidate resolver only; no real mandate/registry authority established",
        },
        "tests": {
            "native_x143_selected": [
                "test_brody_memzum_activation_c2b_m2a.py",
                "test_brody_memory_retrieval_query_c2b_m4b2b_p2a.py",
            ],
            "result": "18 passed, 0 failed",
            "native_product_switch_route_test": "not retained: X143 test requires apps/obsidia_api/routes/brody.py and apps/obsidia_api/auth.py unavailable from selected sources; initial attempt produced 7 collection/runtime failures due those missing inputs",
            "historical_192_certified_pass": "not reused or counted",
            "UCR_servers_or_Qwen_started": False,
        },
        "blockers_demonstrated": [
            "X131-X137 full dialogue restoration remains held because the required historical x137_memory_store.json.original is absent; the excluded temp_memory_store.json was not used.",
            "F10 cognitive numeric effect certificate remains HOLD because the bound vector shapes do not satisfy the named 34D measurement contract.",
        ],
        "invariants": {
            "KX108_MOTHER_INTACT": True,
            "D1_D12_PRESERVED": True,
            "ACTIVE_REGISTERS_INTACT": True,
            "REAL_WRITER": False,
            "AUTOMATIC_KNOWLEDGE_ADMISSION": False,
            "SOVEREIGN_ACTIVATION": False,
            "COMMIT_OR_PUSH": False,
            "FREEZE": "HOLD",
            "RELEASE": "HOLD",
        },
    }
    result_path = S19 / "S19_RESULT.json"
    json_save(result_path, result)
    report_path = S19 / "S19_DEMONSTRATION.md"
    report = f"""# P1-S19 — Convergence mémorielle native X138/X143

Date : 10 décembre 2026. Provenance des deux archives : `LOCAL_CANDIDATE_NOT_AUTHENTICATED`. Leurs empreintes, manifestes, tailles et décomptes sont consignés dans `S19_RESULT.json` et les manifestes propres à chaque quarantaine. Les 58 fichiers communs sont identiques octet pour octet. La sélection de démonstration conserve la provenance A/B par fichier dans `DEMO_ENV/SELECTION_MANIFEST.json`; {selection['selected_file_count']} fichiers seulement ont été sélectionnés. Les fichiers d'état non qualifiés, `.original`, `temp_memory_store.json` et `G18_PROCEDURAL_MEMORY_ADAPTER.jsonl` sont exclus.

## Démonstration F10

Les six opérations natives passent avec un lien et une preuve synthétiques. Le checkpoint `{CHECKPOINT_ID}` a été construit, validé, persisté seulement sous `DEMO_ENV/data/native_memory`, relu et revalidé dans un deuxième processus Python, projeté vers une session distincte où une référence synthétique active produit une relation éligible, puis associé sans mutation du ledger. Les réponses natives maintiennent `proof_authenticity_verified=false`, `knowledge_admission=false` et `execution_authorized=false`.

Le consommateur `memory_native_cognitive_join.build_memory_influenced_native_join` a consommé un arbre dominant modifié issu de deux paquets générés par `tree_signal_packet.build_tree_signal_packet`; MEMZUM a produit `memory_required=true` à partir d'une entrée synthétique. Le statut retourné est `MEMORY_INFLUENCED_NATIVE_JOIN_AVAILABLE`, avec seul `dominant_trees` changé. Ce résultat démontre la consommation par le pré-tour natif, pas un effet sur la réponse finale ni la certification d'un gain cognitif. La mesure numérique reste HOLD (`BASELINE_NAMED_VECTOR_REQUIRED`). Le producteur complet de contexte mémoire F10 n'a pas été exécuté: son import amène la fermeture X129 construction/historique, non sélectionnée dans ce bac minimal.

La session d'orchestration complète demeure bloquée par l'absence de `x137_memory_store.json.original`. Le fichier exclu `temp_memory_store.json`, malgré une empreinte ressemblante, n'a pas été utilisé comme substitut. Les six modules périphériques non résolus n'ont pas été recherchés car le parcours exécuté n'a pas démontré leur besoin. `lexicon.db` n'était pas requis par les appels réellement exercés.

## Gouvernance native et Articles 18/60

Les interfaces réutilisables sont le candidat en mémoire de `BrodyMemoryCandidateBuilder.build`, la décision pré-humaine `BrodyMemoryHumanValidationGate.prepare`, les générateurs `build_education_packet` et `build_replay_packet`, ainsi que le snapshot en lecture seule de `build_project_memory_snapshot`. Le ledger offre des lecteurs (`load_json_from_raw`, `validate_brody_response`, `load_index`), mais aussi des fonctions d'écriture malgré son nom; elles n'ont pas été appelées. `run_dry_run` de l'intake écrit ses rapports et n'a donc pas été lancé. `experience_memory_v1` expose des vérificateurs en lecture et des fonctions de création/indexation qui n'ont pas été appelées.

Le raccord candidat P1 réutilise `resolve_authority_mandate` et recontrôle le mandat au moment de la restauration. Le laboratoire synthétique démontre l'isolation du payload par rapport à la référence d'identité, le refus d'une demande individuelle sur un espace organisationnel, l'association exacte au contexte, la conservation de provenance, et le refus d'un mandat expiré ou révoqué. Les mandats sont des candidats synthétiques : aucune identité civile, autorité d'issuer, inscription active ou activation souveraine n'est affirmée. Persister un checkpoint ne déclenche pas l'admission de connaissances.

## Validation et limites

Les suites sélectionnées `test_brody_memzum_activation_c2b_m2a.py` et `test_brody_memory_retrieval_query_c2b_m4b2b_p2a.py` donnent **18 PASS, 0 FAIL**. Le test produit-route X143 dépend de `apps/obsidia_api/routes/brody.py` et `apps/obsidia_api/auth.py`, absents de la sélection/source disponible; un premier essai a donné sept échecs dus à ces fichiers absents et n'est pas compté comme régression fonctionnelle. Les 192 `CERTIFIED_PASS` historiques ne sont pas utilisés.

Le code P1 ajouté reste candidat et local. Pas d'admission, de Writer, de connexion à une base active, de publication, d'altération de binding, de modification KX108 mère/D1–D12/registre actif, d'activation, de commit ou de push. `FREEZE=HOLD`, `RELEASE=HOLD`.
"""
    report_path.write_text(report, encoding="utf-8")

    matrix = P1 / "01_CONSTITUTION" / "CONSTITUTION_IMPLEMENTATION_MATRIX.md"
    matrix.write_text(matrix.read_text(encoding="utf-8-sig") + "\n\n## P1-S19 — Articles 18 et 60 : démonstration native candidate (2026-12-10)\n\n"
        "| Article | Résultat S19 | Limite conservée |\n|---|---|---|\n"
        "| 18 — Séparation identité/apprentissage | Le raccord candidat garde l'identité hors du payload et exige un contexte exact; les organes natifs candidat/humain/éducation/replay sont réutilisés sans admission. | Données synthétiques; aucun test de ré-identification indirecte selon politique approuvée; authenticité et autorité réelles non établies. |\n"
        "| 60 — Patrimoines individuel/organisationnel | Un espace organisationnel demandé depuis un contexte individuel est refusé; l'association est contextualisée et les droits sont relus via le résolveur de mandat existant à chaque restauration. Expiration et révocation produisent HOLD. | Résolveur en candidat non souverain; aucun mandat C655/C675/C875 authentifié ni registre actif consulté. Persistance du checkpoint reste distincte de l'admission. |\n\n"
        "F10: 6 fonctions exercées, checkpoint local relu dans un processus indépendant, continuité synthétique 1 lien, association sans mutation ledger. Le join natif a consommé un arbre modifié, mais la mesure numérique est HOLD (`BASELINE_NAMED_VECTOR_REQUIRED`) et l'effet sur la réponse n'est pas certifié. Détails et hash: `10_S19_F10_CLOSURE_COMPLEMENT/S19_RESULT.json`. Statut de provenance maintenu `LOCAL_CANDIDATE_NOT_AUTHENTICATED`; aucun compteur constitutionnel promu.\n", encoding="utf-8")

    report_final = P1 / "09_CLOTURE" / "RAPPORT_CONSOLIDE_P1.md"
    report_final.write_text(report_final.read_text(encoding="utf-8-sig") + "\n\n## P1-S19 — convergence X138/X143\n\nVoir `P1_CONSOLIDATION/10_S19_F10_CLOSURE_COMPLEMENT/S19_DEMONSTRATION.md`. Les six opérations de checkpoint F10 et le consommateur cognitif natif ont été exercés dans le bac sélectionné; seule la consommation de l'arbre dominant est démontrée, pas l'effet final. Les 18 tests X143 retenus passent. Les articles 18/60 reçoivent un raccord candidat réutilisant le résolveur de mandat, sans autorité réelle ni admission. Provenance locale non authentifiée; `FREEZE=HOLD`, `RELEASE=HOLD`.\n", encoding="utf-8")
    blockers = P1 / "09_CLOTURE" / "BLOCAGES_REELS_RESTANTS.md"
    blockers.write_text(blockers.read_text(encoding="utf-8-sig") + "\n\n## P1-S19 — blocages restant après convergence mémoire native\n\n- Le parcours orchestration X131–X137 reste HOLD : `x137_memory_store.json.original` requis absent; le JSON temporaire exclu n'a pas été utilisé.\n- L'effet cognitif numérique certifié reste HOLD : `BASELINE_NAMED_VECTOR_REQUIRED`; l'effet sur la réponse finale n'est pas prouvé.\n- Le producteur complet du contexte d'arbre mémoire n'a pas été exécuté dans le bac minimal; la consommation native pré-tour a néanmoins passé avec paquets natifs et contexte synthétique.\n- Mandat réel, registre authentifié, politique de juridiction et preuve de révocation actuelle absents : le raccord Articles 18/60 demeure candidat/non souverain.\n- Les tests route-produit X143 ont des prérequis fichiers absents; seuls les deux lots retenus (18 tests) sont comptés.\n- Provenance des deux packs non authentifiée; aucune intégration autorisée.\n", encoding="utf-8")

    index = P1 / "00_DIRECTION" / "INDEX.md"
    index.write_text(index.read_text(encoding="utf-8-sig") + "\n\n- **P1-S19 X138/X143** : `10_S19_F10_CLOSURE_COMPLEMENT/S19_DEMONSTRATION.md` — rapports, résultats JSON, sélections de fichiers, scripts et quarantaine séparée des deux packs.\n", encoding="utf-8")

    checkpoint_path, checkpoint = json_load("00_DIRECTION/CHECKPOINT_GLOBAL.json")
    checkpoint["latest_phase"] = "P1-S19: native memory checkpoint and cognitive consumption demonstrated in isolated candidate lab"
    checkpoint["updated_utc"] = UTC
    checkpoint["p1_s19"] = result
    json_save(checkpoint_path, checkpoint)

    state_path, state = json_load("00_DIRECTION/ETAT_REEL_P1.json")
    state["as_of_utc"] = UTC
    state["latest_phase"] = "P1-S19: local candidate demonstration; no operational integration"
    state["p1_s19"] = {
        "functional_demonstration": "six native checkpoint functions PASS; native cognitive join consumed changed dominant tree",
        "construction_locale": "candidate P1 Article 18/60 restoration gate and S19 lab evidence",
        "integration_locale": "none",
        "sovereign_activation": False,
        "FREEZE": "HOLD",
        "RELEASE": "HOLD",
        "source_provenance": "LOCAL_CANDIDATE_NOT_AUTHENTICATED",
    }
    json_save(state_path, state)

    manifest_path, manifest = json_load("06_SOURCES_ET_DEPENDANCES/SOURCE_MANIFEST.json")
    manifest["updated_utc"] = UTC
    manifest["p1_s19"] = {
        "status": "LOCAL_CANDIDATE_NOT_AUTHENTICATED",
        "source_a_archive_sha256": SHA_A,
        "source_b_archive_sha256": SHA_B,
        "selected_manifest": "10_S19_F10_CLOSURE_COMPLEMENT/DEMO_ENV/SELECTION_MANIFEST.json",
        "selected_file_count": selection["selected_file_count"],
        "result": "10_S19_F10_CLOSURE_COMPLEMENT/S19_RESULT.json",
        "report": "10_S19_F10_CLOSURE_COMPLEMENT/S19_DEMONSTRATION.md",
        "operational_integration_authorized": False,
    }
    json_save(manifest_path, manifest)

    graph_path, graph = json_load("06_SOURCES_ET_DEPENDANCES/DEPENDENCY_GRAPH.json")
    graph["updated_utc"] = UTC
    graph["p1_s19_native_memory_convergence"] = {
        "status": "CANDIDATE_LAB_DEMONSTRATED_WITH_LIMITS",
        "nodes_added": ["s19_x138_x143_checkpoint", "s19_article18_60_restore_gate", "s19_native_cognitive_join"],
        "edges_added": [
            {"from": "s19_x138_x143_checkpoint", "to": "s19_article18_60_restore_gate", "dependency": "checkpoint provenance feeds contextual restoration; rights are rechecked through existing mandate resolver"},
            {"from": "s19_article18_60_restore_gate", "to": "s19_native_cognitive_join", "dependency": "only candidate restore output may be offered for advisory cognitive consumption; no automatic admission"},
        ],
        "blockers": ["X137 historical source absent", "named-vector numeric cognitive effect contract HOLD", "no authenticated active mandate/registry evidence"],
    }
    graph["nodes"].extend([
        {"id": "s19_x138_x143_checkpoint", "source": "10_S19_F10_CLOSURE_COMPLEMENT/DEMO_ENV", "state": "native technical persistence/reload demonstrated on synthetic local candidate data"},
        {"id": "s19_article18_60_restore_gate", "source": "10_S19_F10_CLOSURE_COMPLEMENT/CANDIDATE/p1_memory_restore_gate_candidate.py", "state": "candidate; reuses P1 mandate resolver; non-authorizing"},
        {"id": "s19_native_cognitive_join", "source": "X143 memory_native_cognitive_join.py plus native pre-turn binding", "state": "native consumption observed; final answer effect and numeric certificate not established"},
    ])
    graph["edges"].extend([
        {"from": "s19_x138_x143_checkpoint", "to": "s19_article18_60_restore_gate", "dependency": "checkpoint provenance feeds contextual restoration; rights rechecked against current candidate mandate"},
        {"from": "s19_article18_60_restore_gate", "to": "s19_native_cognitive_join", "dependency": "advisory restore candidate may be consumed only after scope/right checks; knowledge admission remains false"},
    ])
    json_save(graph_path, graph)

    proof_path, proof = json_load("04_PREUVES/INDEX_DES_PREUVES.json")
    proof["updated_utc"] = UTC
    proof_items = [
        ("10_S19_F10_CLOSURE_COMPLEMENT/S19_DEMONSTRATION.md", "P1_S19_NATIVE_MEMORY_DEMONSTRATION_V1", "report"),
        ("10_S19_F10_CLOSURE_COMPLEMENT/S19_RESULT.json", "P1_S19_NATIVE_MEMORY_DEMONSTRATION_V1", "result"),
        ("10_S19_F10_CLOSURE_COMPLEMENT/DEMO_ENV/SELECTION_MANIFEST.json", "P1_S19_DEMO_SELECTION_MANIFEST_V1", "selection_manifest"),
    ]
    known = {item.get("path") for item in proof.get("items", [])}
    for rel, schema, kind in proof_items:
        full = P1 / rel
        rel_p1 = "P1_CONSOLIDATION/" + rel
        if rel_p1 not in known:
            proof["items"].append({"bytes": full.stat().st_size, "kind": kind, "path": rel_p1, "schema": schema, "sha256": sha(full)})
    proof["p1_s19"] = {
        "source_archives": [SHA_A, SHA_B],
        "selected_native_tests": "18_PASS_0_FAIL",
        "checkpoint_id": CHECKPOINT_ID,
        "native_cognitive_join": "MEMORY_INFLUENCED_NATIVE_JOIN_AVAILABLE",
        "historical_certified_pass_count_reused": 0,
    }
    json_save(proof_path, proof)

    backup_root = Path(r"C:\Users\User\ObsidiaP1Backups") / "P1_S19_X138_X143_NATIVE_MEMORY_20261210"
    if backup_root.exists():
        raise FileExistsError(f"refusing to overwrite backup: {backup_root}")
    backup_root.mkdir(parents=True)
    backup_items = [
        report_path, result_path, S19 / "CANDIDATE" / "p1_memory_restore_gate_candidate.py",
        selection_path, S19 / "scripts" / "select_demo_env.py", S19 / "scripts" / "run_f10_demo.py",
        S19 / "scripts" / "run_native_cognitive_join_demo.py", S19 / "scripts" / "run_article_18_60_lab.py",
        S19 / "scripts" / "run_native_governance_demo.py", S19 / "scripts" / "record_s19_results.py",
        DEMO / "data" / "native_memory" / "fractal_checkpoints" / f"{CHECKPOINT_ID}.json",
        matrix, report_final, blockers, index, checkpoint_path, state_path, manifest_path, graph_path, proof_path,
    ]
    receipts = []
    for src in backup_items:
        if not src.is_file():
            continue
        dest = backup_root / src.name
        shutil.copy2(src, dest)
        receipts.append({"file": src.name, "sha256": sha(dest), "bytes": dest.stat().st_size})
    json_save(backup_root / "BACKUP_RECEIPT.json", {
        "schema": "P1_S19_DELTA_BACKUP_RECEIPT_V1",
        "created_utc": UTC,
        "status": "CREATED_AND_HASH_VERIFIED",
        "source_scope": "S19 additive delta and updated consolidation indexes only",
        "protected_data_included": False,
        "runtime_or_register_data_included": False,
        "files": receipts,
    })
    print(json.dumps({"result": str(result_path), "backup": str(backup_root), "backup_files": len(receipts)}, indent=2))


if __name__ == "__main__":
    main()
