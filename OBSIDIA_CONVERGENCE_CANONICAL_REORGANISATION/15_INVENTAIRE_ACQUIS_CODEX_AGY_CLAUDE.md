# 15 — Acquis des Codex, d'AGY et de Claude

L'attribution vient des branches, des rapports et des signatures de commit. Quand la source ne la donne pas, c'est écrit.

| Origine | Acquis relevant de P1 | Preuve | Dans la réunion |
|---|---|---|---|
| Codex 1 | Traducteur : grammaire, lois de formation, apprentissage structurel, modèles d'application, représentation binaire | Branche `codex1/…` (`be9a9ba`), `P1_TRANSLATOR_CODEX1_*` | Oui |
| Codex 2 | Lois génériques, contraintes persistantes, reverse tinygrad, MLIR, LLVM, WASM | Branche `codex2/…` (`ad9df68`), `candidate/codex2_tinygrad_reverse/` | Oui |
| Codex 3 | BUILD07 à BUILD09 : exécution gouvernée, optimisation, ingénierie ; sept capacités natives raccordées en lecture | `P1_PRODUCT_BUILD07` à `09`, `docs/CODEX3_CONVERGENCE_REPORT.md` | Oui |
| AGY | Console de gouvernance, versions successives jusqu'à V15 ; contrat d'intégration ; instantanés V8 | `P1_AGY_INTEGRATION_CONTRACT.md`, `origin/p1-governance-console-v1` | Oui |
| Claude | Consolidation du 22 au 24/12, porte unique, 27 fonctions, interface UI-R02 à R08 | 146 commits portent une mention Claude depuis `origin/main` | Oui |
| Non attribué | Rails G1 à G4O, R06 à R08, BUILD01 à 06, 10 et 11, S1 à S36 | La source ne nomme pas toujours l'auteur | Oui |

## Travaux récupérés pendant cette mission

634 fichiers (50,7 Mo) n'existaient dans **aucun** commit. Ils se trouvaient seulement dans l'espace `obsidia-convergence-p1-build-repair` :

- les livraisons BUILD01 à BUILD06 ;
- des campagnes du traducteur Codex 1 ;
- la réunification du 13/12 et la clôture fonctionnelle ;
- des preuves IR L2, OS3 et S35-S36.

28 fichiers n'ont pas été repris. La liste, les empreintes et les raisons sont dans `donnees/patrimoine_repris.json`.

## Validations formelles

25 fichiers Lean sont conservés, copies comprises :

- **Frontière du langage du noyau** : `contracts/`, trois fichiers. C'est la base de C24.
- **Codex 2** : `candidate/codex2_tinygrad_reverse/references/formal/`. Le relevé du 15/12 indique Lean 4.36.0.
- **Codex 1** : lois de formation, grammaire et composition, dans `P1_CONSOLIDATION/07_VALIDATION/`.

Ces preuves portent sur des **modèles** : grammaire, types, conversions. Elles ne prouvent pas que le runtime leur est conforme. Elles n'ont pas été recompilées pendant cette mission.

## Travaux AGY hors de P1

`Desktop/AGY_REPRISE` et `AGY_CHECKPOINTS` concernent Brody X138. `CAPABILITY_PILOT/parallel_agy2` concerne les capacités générales. Ils ne sont ni copiés ni modifiés.
