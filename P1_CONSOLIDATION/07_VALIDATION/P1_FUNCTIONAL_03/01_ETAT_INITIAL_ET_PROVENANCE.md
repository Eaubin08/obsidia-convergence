# État initial et provenance

**Base** : commit local `649a380` (P1-RUNTIME-UNIFICATION-01), worktree `OBSIDIA_CONSOLIDATION_P1_TMP`, HEAD détaché. Aucun dépôt, aucune branche et aucun worktree n'a été créé.

| Campagne antérieure | Où est la preuve | État au départ |
|---|---|---|
| METADATA-01 à 05 | `P1_METADATA_01` … `P1_METADATA_05` | closes, non rouvertes |
| FUNCTIONAL-01 | `P1_FUNCTIONAL_01` | service persistant, organisations isolées |
| FUNCTIONAL-02 | `P1_FUNCTIONAL_02` | ordonnanceur, ressources, traducteur, 172 lots clos sur 172 |
| EXPLOITATION-01 à 06 | importées au commit `a95cbf4` | contrats métiers et compositions |
| RUNTIME-UNIFICATION-01 | `P1_RUNTIME_UNIFICATION_01` | un seul runtime ; 1 364 essais réussis, 23 ignorés, 5 échecs historiques |

Ces campagnes n'ont pas été refaites. Leurs essais, eux, ont été rejoués : voir `20_NON_REGRESSION.json`.

## Matrice différentielle

`02_MATRICE_DIFFERENTIELLE_ACQUIS.json` classe 45 capacités à la lecture du code de `649a380` : 22 acquises et qualifiées, 4 à raccorder, 6 à approfondir, 9 non démontrées, 4 hors périmètre.

**Écart à la consigne.** Le classement a précédé le code, mais le fichier a été écrit après deux modules neufs et une première retouche de `obsidia_p1_business_domains_v1.py`. La consigne demandait l'écrit d'abord. La matrice ne décrit que le commit de base ; elle n'a pas été ajustée ensuite.

## Origine des données

| Donnée | Origine |
|---|---|
| Relevé des chantiers Obsidia | **réelle**, lue dans Git et sur le disque le 29/12/2026, sans rien modifier |
| Entreprise, administration, industrie, atelier | **fictives** : personnes, commandes, machines, comptes |
| Logiciels HTTP et MCP | **fictifs**, mais lancés dans des processus séparés et réellement appelés |
| Décisions des missions fictives | prises par une personne **fictive** du laboratoire |
| Décision sur le pilote Obsidia | **aucune** : la demande attend le Fondateur |
