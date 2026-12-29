# Rapport final — P1-DEPLOYMENT-02

## 1. Ce qui est terminé
- Capitalisation complète de l'exercice physique D04 (`10/10` essais, `3/3` ancres historiques, divergence `INDETERMINE` documentée, 4 incidents conservés).
- Collecte et vérification SHA-256 des preuves dans `Downloads` (`8/8` empreintes de référence conformes, 2 doublons identifiés, `fiche_temoin_01.json` constatée absente sans reconstruction).
- Vérification finale en lecture seule des deux bases `PHYSIQUE_LAB` et `ROLLBACK_LAB` (`integrity=ok`, ancien témoin `REMPLACE`, successeur `REVOQUE`, `ACTIVE_WITNESSES = 0`).
- Préparation complète du rejeu D03 sur le fixe (`10_REJEU_PORTABILITE_FIXE.ps1`), dossier C132 (`11_DOSSIER_C132_RECEPTION.md`), matrice cumulative (`12_MATRICE_CUMULATIVE_P1.json`) et plan de sortie (`15_PLAN_SORTIE_LABORATOIRE.md`).

## 2. Ce qui est démontré
- `D04_FUNCTIONAL_TESTS = 10/10`
- `D04_PHYSICAL_SEPARATION = DEMONTREE` (portable + fixe)
- `HISTORICAL_ANCHORS = 3/3` (`0`, `2`, `3`)
- Installation du runtime `p1-b54acc7b2872` (`2 764` fichiers) `CONFORME` sur le portable et sur le fixe.

## 3. Ce qui reste à faire
- Exécuter `10_REJEU_PORTABILITE_FIXE.ps1` sur le fixe et rapatrier `Downloads\P1_D03_RETOUR_FIXE.zip` pour clôturer D03.
- Pousser `refs/conservation/p1-deployment-02` vers `refs/heads/p1-deployment-02` (Fondateur).

## 4. Ce qui relève d'une autorité extérieure
- `D04_ADMIN_INDEPENDENCE = NON_DEMONTREE`, `C26_QUALIFIEE = FALSE`, `C132` en attente d'un vérificateur tiers, relecture sécurité Q01, actes personnels du Fondateur (`13_ACTES_FONDATEUR_RESTANTS.md`).
- Invariants maintenus : `KX108_ONLY = TRUE`, `RELEASE = HOLD`, `VOIE_B = HOLD`, `ECOM = HOLD`.
