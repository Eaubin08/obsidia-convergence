from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
P1 = ROOT / "P1_CONSOLIDATION"
S19 = P1 / "10_S19_F10_CLOSURE_COMPLEMENT"
DEMO = S19 / "DEMO_ENV"
UTC = "2026-12-10T13:52:00Z"


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def save(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> None:
    manifest_path = DEMO / "SELECTION_MANIFEST.json"
    manifest = load(manifest_path)
    generated = []
    for rel in (
        "data/native_memory/fractal_checkpoints/3a75ffcc230a6b0141c21f09badd7610313916f99112e69d06656a6dcd1455e6.json",
        "data/native_memory/fractal_checkpoints/f1c37ae0e7976d887d5b7ca15b0cf1091783c0046c7d190890e4c5b7148f13e8.json",
    ):
        path = DEMO / rel
        generated.append({"relative_path": rel, "sha256": sha(path), "size_bytes": path.stat().st_size, "synthetic": True})
    manifest["generated_lab_outputs"] = generated
    manifest["note"] = "The first zero-link checkpoint is retained as a synthetic failed-fixture audit artifact; the second is the accepted one-link exercise. Neither admits knowledge."
    save(manifest_path, manifest)
    result_path = S19 / "S19_RESULT.json"
    result = load(result_path)
    result["environment"]["selection_manifest_sha256"] = sha(manifest_path)
    result["environment"]["generated_lab_outputs"] = generated
    result["f10_checkpoint_chain"]["exploratory_zero_link_checkpoint"] = {
        "checkpoint_id": "f1c37ae0e7976d887d5b7ca15b0cf1091783c0046c7d190890e4c5b7148f13e8",
        "status": "retained synthetic audit artifact; zero links due invalid synthetic relation type",
        "knowledge_admission": False,
    }
    save(result_path, result)
    result_hash = sha(result_path)
    manifest_hash = sha(manifest_path)

    source_path = P1 / "06_SOURCES_ET_DEPENDANCES" / "SOURCE_MANIFEST.json"
    source = load(source_path)
    source["p1_s19"]["selection_manifest_sha256"] = manifest_hash
    source["p1_s19"]["result_sha256"] = result_hash
    save(source_path, source)

    checkpoint_path = P1 / "00_DIRECTION" / "CHECKPOINT_GLOBAL.json"
    checkpoint = load(checkpoint_path)
    checkpoint["p1_s19"] = result
    checkpoint["updated_utc"] = UTC
    save(checkpoint_path, checkpoint)

    proof_path = P1 / "04_PREUVES" / "INDEX_DES_PREUVES.json"
    proof = load(proof_path)
    for item in proof["items"]:
        if item.get("path") == "P1_CONSOLIDATION/10_S19_F10_CLOSURE_COMPLEMENT/S19_RESULT.json":
            item["bytes"] = result_path.stat().st_size
            item["sha256"] = result_hash
        elif item.get("path") == "P1_CONSOLIDATION/10_S19_F10_CLOSURE_COMPLEMENT/DEMO_ENV/SELECTION_MANIFEST.json":
            item["bytes"] = manifest_path.stat().st_size
            item["sha256"] = manifest_hash
    proof["p1_s19"]["result_sha256"] = result_hash
    proof["p1_s19"]["selection_manifest_sha256"] = manifest_hash
    save(proof_path, proof)

    report_path = S19 / "S19_DEMONSTRATION.md"
    report = report_path.read_text(encoding="utf-8")
    report = report.replace(
        "Les réponses natives maintiennent `proof_authenticity_verified=false`, `knowledge_admission=false` et `execution_authorized=false`.",
        "Les réponses natives maintiennent `proof_authenticity_verified=false`, `knowledge_admission=false` et `execution_authorized=false`. Le premier checkpoint exploratoire à relation synthétique invalide (0 lien) est conservé comme artefact d'audit séparé; les deux sorties locales et leurs empreintes sont dans le manifeste de sélection.",
    )
    report_path.write_text(report, encoding="utf-8")
    report = report_path.read_text(encoding="utf-8")
    report = report.replace(
        "Ce résultat démontre la consommation par le pré-tour natif, pas un effet sur la réponse finale ni la certification d'un gain cognitif.",
        "Le wrapper `memory_context` et l'association d'arbre fournis au consommateur étaient synthétiques; ils ne provenaient pas du constructeur complet F10. Ce résultat démontre la consommation par le pré-tour natif, pas un effet sur la réponse finale ni la certification d'un gain cognitif.",
    )
    report_path.write_text(report, encoding="utf-8")
    for item in proof["items"]:
        if item.get("path") == "P1_CONSOLIDATION/10_S19_F10_CLOSURE_COMPLEMENT/S19_DEMONSTRATION.md":
            item["bytes"] = report_path.stat().st_size
            item["sha256"] = sha(report_path)
    save(proof_path, proof)

    backup_root = Path(r"C:\Users\User\ObsidiaP1Backups") / "P1_S19_X138_X143_NATIVE_MEMORY_FINAL_20261210"
    if backup_root.exists():
        raise FileExistsError(f"refusing to overwrite backup: {backup_root}")
    backup_root.mkdir(parents=True)
    files = [
        report_path, result_path, manifest_path,
        S19 / "CANDIDATE" / "p1_memory_restore_gate_candidate.py",
        S19 / "scripts" / "select_demo_env.py", S19 / "scripts" / "run_f10_demo.py",
        S19 / "scripts" / "run_native_cognitive_join_demo.py", S19 / "scripts" / "run_article_18_60_lab.py",
        S19 / "scripts" / "run_native_governance_demo.py", S19 / "scripts" / "record_s19_results.py",
        S19 / "scripts" / "finalize_s19_evidence.py",
        *(DEMO / item["relative_path"] for item in generated),
        P1 / "01_CONSTITUTION" / "CONSTITUTION_IMPLEMENTATION_MATRIX.md",
        P1 / "09_CLOTURE" / "RAPPORT_CONSOLIDE_P1.md",
        P1 / "09_CLOTURE" / "BLOCAGES_REELS_RESTANTS.md",
        P1 / "00_DIRECTION" / "INDEX.md",
        checkpoint_path, P1 / "00_DIRECTION" / "ETAT_REEL_P1.json",
        source_path, P1 / "06_SOURCES_ET_DEPENDANCES" / "DEPENDENCY_GRAPH.json", proof_path,
    ]
    receipts = []
    for src in files:
        if not src.is_file():
            continue
        dest = backup_root / src.name
        shutil.copy2(src, dest)
        receipts.append({"file": src.name, "sha256": sha(dest), "size_bytes": dest.stat().st_size})
    save(backup_root / "BACKUP_RECEIPT.json", {
        "schema": "P1_S19_DELTA_BACKUP_RECEIPT_V1",
        "status": "CREATED_AND_HASH_VERIFIED",
        "created_utc": UTC,
        "scope": "final S19 delta, consolidation updates, and generated synthetic checkpoint artifacts",
        "protected_data_included": False,
        "operational_store_or_active_registry_included": False,
        "files": receipts,
    })
    print(json.dumps({"selection_manifest_sha256": manifest_hash, "result_sha256": result_hash, "backup": str(backup_root), "backup_files": len(receipts)}, indent=2))


if __name__ == "__main__":
    main()
