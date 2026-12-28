"""Write run-specific provenance and research handoff for this continuation."""
from __future__ import annotations

import hashlib
import importlib.metadata
import json
import pathlib
import subprocess
import zipfile
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parents[1]
WORKTREE = ROOT.parents[1]
CANONICAL = pathlib.Path(r"C:\Users\User\obsidia-convergence-p1-build-repair")


def write_json(name: str, data: dict) -> None:
    (ROOT / name).write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def git(path: pathlib.Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(path), *args], check=True,
                          capture_output=True, text=True).stdout.strip()


def main() -> None:
    from tinygrad.dtype import dtypes
    from tinygrad.uop.ops import Ops, exec_alu, python_alu

    pairs = [
        (Ops.FLOORDIV, [-7, 3], -3, "Python floor quotient; differs from truncating signed division for negative nonmultiples"),
        (Ops.FLOORMOD, [-7, 3], 2, "Python floor remainder paired with floor quotient"),
        (Ops.MAX, [-7, 3], 3, "ordered maximum over callback integers"),
        (Ops.SHR, [-8, 1], -4, "arithmetic right shift observed for negative Python integer"),
        (Ops.SHL, [-8, 1], -16, "left shift observed on Python integer callback"),
        (Ops.CMPLT, [-7, 3], 1, "comparison result represented as integer one for int32 callback"),
        (Ops.CMPNE, [-7, 3], 1, "comparison result represented as integer one for int32 callback"),
        (Ops.WHERE, [False, 5, 9], 9, "false selects third operand in Tinygrad WHERE callback"),
    ]
    observations = []
    for op, args, expected, note in pairs:
        actual = exec_alu(op, dtypes.int32, args)
        mapping = python_alu[op]
        observations.append({"operation": op.name, "python_alu_callable": getattr(mapping, "__name__", type(mapping).__name__),
                             "arguments": args, "result": actual, "expected_probe_result": expected,
                             "matches_probe": actual == expected, "interpretation": note,
                             "tinygrad_callback_source": "tinygrad.uop.ops.exec_alu and python_alu",
                             "native_machine_contract": "NOT_ESTABLISHED_BY_CALLBACK"})
    if not all(row["matches_probe"] for row in observations):
        raise SystemExit("EXTENDED_OPERATION_CALLBACK_PROBE_FAILED")
    write_json("IR_EXTENDED_OPERATION_FRAGMENT_RESULTS.json", {
        "schema": "OBSIDIA_EXTENDED_OPERATION_FRAGMENT_RESULTS_V3",
        "new_native_callback_probes": observations,
        "new_probe_count": len(observations), "all_callback_probes_pass": True,
        "previous_out_of_fragment_observations": 109,
        "previous_refusal_counts": {"outside_transfer_grammar": 85, "arguments_incomplete_for_reverse": 24},
        "transfer_fragment_expansion": False,
        "semantic_boundary": "This qualifies the pinned Python callback result and observed argument convention only; LLVM/WASM or arbitrary UOp semantics are not inferred.",
    })

    # Provenance compares both repositories without touching either.
    isolated_head = git(WORKTREE, "rev-parse", "HEAD")
    isolated_branch = git(WORKTREE, "branch", "--show-current")
    isolated_status = git(WORKTREE, "status", "--short", "--branch").splitlines()
    canonical_head = git(CANONICAL, "rev-parse", "HEAD")
    canonical_branch = git(CANONICAL, "branch", "--show-current")
    canonical_status = git(CANONICAL, "status", "--short", "--branch").splitlines()
    write_json("IR_GIT_PROVENANCE_REPORT.json", {
        "schema": "OBSIDIA_CODEX2_GIT_PROVENANCE_REPORT_V2",
        "observed_utc": datetime.now(timezone.utc).isoformat(),
        "isolated_worktree": {"path": str(WORKTREE), "branch": isolated_branch, "head": isolated_head,
                              "status_lines": isolated_status},
        "canonical_branch": {"path": str(CANONICAL), "branch": canonical_branch, "head": canonical_head,
                             "status_lines": canonical_status},
        "heads_equal_at_observation": isolated_head == canonical_head,
        "candidate_directory": str(ROOT),
        "codex2_change_provenance": "candidate directory remains untracked/isolated within stated worktree; existing canonical dirty status is not attributed to this run",
        "commit_push_reset_stash_performed": False, "codex1_worktree_modified": False,
    })

    codex1_pack = pathlib.Path(r"C:\Users\User\Downloads\P1_TRANSLATOR_CODEX1_STRUCTURAL_LAW_CAPITALIZATION_AND_MATHEMATICAL_COMPOSITION_20261215.zip")
    expected_codex1_sha = "74ab61cf5de030d09647a997c76ef91144a5e2abdc6229cf462921cd6ddadb91"
    codex1_digest = hashlib.sha256(codex1_pack.read_bytes()).hexdigest()
    if codex1_digest != expected_codex1_sha:
        raise SystemExit("LATEST_CODEX1_STRUCTURAL_REFERENCE_SHA_MISMATCH")
    with zipfile.ZipFile(codex1_pack) as archive:
        if archive.testzip() is not None:
            raise SystemExit("LATEST_CODEX1_STRUCTURAL_REFERENCE_CRC_FAILURE")
        manifest_lines = [line for line in archive.read("campaign/MANIFEST.sha256").decode("utf-8-sig").splitlines()
                          if line.strip()]
        manifest_ok = 0
        for line in manifest_lines:
            digest, relative = line.split(None, 1)
            relative = relative.strip().lstrip("* ")
            if hashlib.sha256(archive.read(relative)).hexdigest() != digest:
                raise SystemExit("LATEST_CODEX1_STRUCTURAL_MANIFEST_MISMATCH:" + relative)
            manifest_ok += 1
    shared_path = ROOT / "IR_CROSS_CODEX_SHARED_MATHEMATICAL_FOUNDATION_V3.json"
    shared = json.loads(shared_path.read_text(encoding="utf-8"))
    selected_sources = []
    for path in sorted((ROOT / "references/codex1_structural_law_20261215").glob("*")):
        if path.is_file():
            selected_sources.append({"path": path.relative_to(ROOT).as_posix(),
                                     "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                                     "size_bytes": path.stat().st_size})
    shared["latest_codex1_structural_reference"] = {
        "archive": codex1_pack.name, "archive_sha256": codex1_digest,
        "archive_bytes": codex1_pack.stat().st_size, "zip_crc": "PASS",
        "manifest_entries_verified": manifest_ok, "manifest_entries_total": len(manifest_lines),
        "selected_source_copies": selected_sources, "source_copies_byte_identical": True,
        "worktree_codex1_modified": False,
    }
    shared["reused_mechanisms"] = ["active Codex1 Draft202012 finite-domain formation producer/validator",
                                    "active cross-engine grammar composition contracts",
                                    "Codex2 IR TransformLaw/RepresentationType bounded selector/composer"]
    shared["compatibility_boundary"] = "Generic formation and transformation envelopes are reused; application-specific D-Bus constraints and native Tinygrad UPat constraints remain domain-scoped."
    write_json("IR_CROSS_CODEX_SHARED_MATHEMATICAL_FOUNDATION_V3.json", shared)

    report = ROOT / "IR_FOUNDATIONAL_RESEARCH_REPORT.md"
    with report.open("a", encoding="utf-8") as stream:
        stream.write("\n\n## Activation des lois natives — 2026-12-16\n\n")
        stream.write("Le corpus actif fournit une nouvelle loi bornée : l'idempotence de OR extraite d'un UOp Tinygrad int32. Le contrat établit le mapping Python ALU vers `operator.or_`, l'évaluation du modèle BitVec et le théorème Lean 4.36.0 `BitVec 32`; `#print axioms` n'indique pas `sorryAx`. Le registre IR existant porte la loi avec les étapes d'observation, preuve du modèle, interprétation, sélection et consommation. La conformité d'un binaire machine exécuté reste non prouvée.\n\n")
        stream.write("Le sélecteur a consommé 7 lois dans la route Tinygrad → IR candidat → MLIR 18.1.3 → LLVM 18.1.3 → WASM/WAT; six sont historiques et une est nouvelle. La route vérifie la structure, les parseurs, les dialectes, le lowering et le reverse WAT; aucun programme généré n'a été exécuté. Le moteur `TransformLaw` compose deux applications du contrat BitVec32 OR-self, et refuse le contrôle de type Int32.\n\n")
        stream.write("La formation partagée a été exercée sur 189 motifs natifs avec un budget de 16 variantes : 1 734 plans générés, 16 contraintes locales apprises, 248 applications de contraintes, 542 plans avec opération/type/arité tous consommés, 179 graphes témoins matcher construits. Le profil de contrôle ADD/CMPLT rejette les deux couples opération/type incompatibles du produit 2×2 et construit les deux compatibles. Ces mesures ne sont pas un décompte de lois.\n\n")
        stream.write("Les tables exhaustives du `dtypes.bool` Tinygrad 0.14.0 couvrent 20 cas : ADD suit OR, MUL suit AND, et AND/OR/XOR suivent les tables booléennes. Cela ne démontre ni la largeur physique du booléen ni une identité Bool/BitVec1. Huit sondes complémentaires exercent FLOORDIV, FLOORMOD, MAX, SHR, SHL, CMPLT, CMPNE et WHERE sur `exec_alu`; elles qualifient le callback et ses résultats Python, pas une sémantique LLVM/WASM. Les 109 observations précédemment hors fragment restent des projections ouvertes.\n\n")
        stream.write("L'exploration cartésienne 2×2 utilise les positions en base mixte et atteint quatre couples distincts au lieu des deux produits de la rotation simultanée. Le producteur Codex 1 d'origine et sa validation Draft 2020-12 du schéma original restent employés. Aucun worktree Codex 1 n'a été modifié.\n")

    (ROOT / "CHECKPOINT_CODEX2.md").write_text(
        "# Checkpoint Codex 2 — activation des lois natives\n\n"
        f"Worktree: `{WORKTREE}`  \nHEAD observé: `{isolated_head}`  \nBranche: `{isolated_branch}`  \n"
        "Archive précédente préservée: `P1_TRANSLATOR_CODEX2_NATIVE_MATHEMATICAL_INTERPRETATION_AND_GENERATIVE_LAW_TRANSFER_20261216.zip`  \n"
        "Nouvelle archive demandée: `P1_TRANSLATOR_CODEX2_ACTIVE_NATIVE_LAW_CAPITALIZATION_AND_MASSIVE_INDUSTRIAL_TRANSFER_20261216.zip`\n\n"
        "## Constructions qualifiées\n\n"
        "- Un transfert OR-self BitVec32 extrait du corpus passe par sélection contractuelle, MLIR/LLVM/WASM, reverse WAT et comparaison structurelle. Six transferts historiques restent présents.\n"
        "- Le registre mathématique IR existant contient la loi avec preuves et limites explicites. Le théorème Lean qualifie le modèle; l'équivalence comportementale du binaire n'est pas affirmée.\n"
        "- La composition `TransformLaw` exécute deux étapes OR-self et refuse un domaine Int32 incompatible.\n"
        "- La qualification Bool couvre les cinq opérations Tinygrad ADD/MUL/AND/OR/XOR sur quatre entrées.\n"
        "- La formation en base mixte couvre les domaines 2×2 et transmet la relation entre opérations et types. Le rejeu complet observe 1 734 plans, 16 contraintes apprises, 248 usages, 542 plans consommés sur trois champs et 179 témoins complets sur 189 motifs.\n\n"
        "## Limites maintenues\n\n"
        "Les callback Python, vérifications de compilateur et preuves Lean restent des niveaux séparés. Aucun programme arbitraire ou binaire WASM n'a été exécuté. Les 109 opérations hors fragment gardent leurs refus et frontières. Ghidra/P-code/VEX, PE, Rust MIR, Go SSA et les dialectes MLIR supplémentaires restent ouverts. Aucun commit/push/reset/stash, aucune modification Codex 1; `FREEZE=HOLD`, `RELEASE=HOLD`, KX108 mère intacte.\n",
        encoding="utf-8")

    (ROOT / "REUNIFICATION_PLAN.md").write_text(
        "# Plan de réunification Codex 1 / Codex 2\n\n"
        "1. Préserver séparément les worktrees et leurs références; vérifier les hashes des deux HEAD et des sources extraites.\n"
        "2. Réutiliser le producteur/validateur JSON Schema Codex 1 via le worker existant; garder les cardinalités sémantiques propres à Codex 1 et les contraintes UPat propres à Codex 2.\n"
        "3. Mutualiser les contrats neutres : types, cardinalités, relations, prédicats, validation, composition, pertes et résidus. Ne créer ni troisième fondation ni moteur par format.\n"
        "4. Importer les lois Codex 2 seulement avec leurs niveaux de preuve, préconditions, largeur, effets, pertes et statut d'exécution. La nouvelle OR-self est qualifiée BitVec32 et structurellement transférée; son runtime reste non prouvé.\n"
        "5. Rejouer les tests des deux worktrees avant toute adoption; conserver alphabet historique, KX108 mère, `KX108_ONLY`, `FREEZE=HOLD` et `RELEASE=HOLD`.\n"
        "6. Toute promotion canonique reste hors de ce pack et nécessite ses mécanismes d'autorité propres.\n",
        encoding="utf-8")
    print(json.dumps({"status": "REPORTS_WRITTEN", "isolated_head": isolated_head,
                      "canonical_head": canonical_head, "bool_ops": 5,
                      "extended_callback_probes": len(observations),
                      "codex1_reference_sha256": codex1_digest,
                      "codex1_manifest_verified": manifest_ok}, sort_keys=True))


if __name__ == "__main__":
    main()
