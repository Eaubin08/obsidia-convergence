# 01 — Cartographie actuelle

Relevé du 28/12/2026 sur la branche `convergence/reunification-canonique-20261228`.

Catégories : **A** natif de P1 · **B** interface · **C** transversal partagé · **D** organe extérieur utilisé par P1 · **E** adaptateur · **F** patrimoine et preuves · **G** chantier indépendant · **H** indéterminé.

## Dépôt

| Dossier | Fichiers | Taille | Catégorie | Contenu |
|---|---:|---:|---|---|
| `assembly/g1_g2_runtime_v1/` | 1 143 | 19 Mo | A, B, C, E | Le code vivant : noyau P1, console, interface, essais |
| `P1_CONSOLIDATION/` | 2 923 | 273 Mo | F | Direction, constitution, autorités, preuves, validations |
| `candidate/codex2_tinygrad_reverse/` | 746 avec `g1_g2` | 65 Mo | A, F | Campagne Codex 2 : lois structurelles et reverse |
| `candidate/g1_g2/` | | | F | Candidat historique G1-G2 |
| `imports/` | 310 | 6 Mo | F | Sources d'origine du noyau, jamais modifiées |
| `docs/` | 67 | 9 Mo | F | Doctrine, plans, politique de publication, ingénierie produit |
| `tools/application_model/` | 13 | 0,2 Mo | A | Outils de clôture des campagnes Codex 1 |
| Racine | 45 | | F | Rapports R06 à R08, définitions du produit |

## Intérieur de `assembly/g1_g2_runtime_v1/`

| Zone | Catégorie | Rôle |
|---|---|---|
| `obsidia_governance_runtime_v1.py`, `obsidia_governance_cli_v1.py` | A | Façade unique du runtime et sa ligne de commande |
| `obsidia_p1_cli_v1.py` | A | Porte unique de P1, neuf zones |
| `obsidia_product_*.py` | A | Produit P1 : organisation, missions, exécution gouvernée, optimisation, ingénierie |
| `obsidia_ir_*`, `obsidia_translation_composition_v1.py`, `*_adapter_v1.py` | A et C | Traduction structurelle (voir 04) |
| `kx108_*`, `c2_wal_*` | A | Lectures et journaux autour de KX108 |
| `obsidure_*`, `periphery/agents/` | A et D | Frontière avec Obsidure et partie d'Obsidure embarquée |
| `sigma/` | D, embarqué | Avis consultatifs et garde |
| `scripts/` | A | PRE, C132, écriture gouvernée, POST, reçus, mandats |
| `contracts/`, `candidate_artifacts/` | A | Contrats et artefacts signés candidats |
| `tests/`, `tools/` | A, F | 160 et 105 fichiers |
| `apps/p1_governance_console/` | B et E | Console, adaptateurs, interface (voir 03) |

## Doublons et versions historiques

| Élément | Constat | Décision |
|---|---|---|
| `frontend/`, `frontend_v12/` | Anciennes interfaces encore servies par `backend/api.py` | Gardées en place |
| Adaptateurs `*_v7` à `*_v16` | Générations successives, encore importées | Gardés |
| `candidate/`, `imports/`, `QUARANTAINE/` | Copies d'origine servant de preuve | Gardées, ne pas importer dans le runtime |
| Rapports `P1_R06*` à `P1_R08*` | Historiques, à la racine | Gardés (voir 09) |

## Dépendances croisées

Le noyau devrait ignorer la console. Trois fichiers font exception :

- `obsidia_p1_cli_v1.py` lance deux scripts de la console (`produit` et `qualification`).
- `scripts/obsidia_p1_functions_cli_v1.py` importe `registry/store.py` et `adapters/workflow_validator.py`, et lit six référentiels de `reference/`.
- `obsidia_product_engineering_governance_v1.py` cite seulement un chemin de périmètre.

Le détail module par module est dans `donnees/dependances_runtime.json`, régénérable avec `outils/cartographier_dependances.py`.
