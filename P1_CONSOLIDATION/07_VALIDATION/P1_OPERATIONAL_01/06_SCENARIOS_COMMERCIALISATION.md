# C22 : scénarios de commercialisation comparables

Aucun scénario n'est choisi ni recommandé ici. Aucun prix, aucun gain chiffré : les sources n'en donnent pas. Le détail par fonction est dans `05_MATRICE_OFFRES_C22.json`.

**Limite commune.** Tout est démontré en laboratoire, avec des organisations fictives. Aucune offre n'est vendable avant votre décision, et tout effet réel reste HOLD.

| | A. Gouverner | B. Diagnostic ponctuel | C. Gouverner puis optimiser | D. Construction bornée |
|---|---|---|---|---|
| Finalité | GOUVERNER | GOUVERNER et OPTIMISER, en lecture | GOUVERNER, OPTIMISER | les trois |
| Niveaux | 1 | 1 en appui, 2 | 1 et 2 | 1, 2 et 3 |
| Ce que l'organisation reçoit | responsabilités, mandats, missions, accords et preuves tenus à jour | un état initial, ses risques et des propositions mesurables | A, puis des propositions suivies dans le temps | C, plus de petits outils qualifiés en bac à sable |
| Engagement | continu | court, avec une fin nette | continu, par paliers | par outil, avec un périmètre écrit |
| Paliers employés | Observer à Préparer | Observer, Diagnostiquer, Proposer | Observer à Présenter | tous, jusqu'à Attendre la décision |
| Données confiées | organisation et processus | organisation, processus et mesures | les mêmes, renouvelées | les mêmes, plus les cas d'essai |
| Dépendance principale | tenue à jour par l'organisation | qualité des mesures fournies | répétition des mesures | WSL pour le bac à sable |
| Point fragile | valeur visible lentement | un diagnostic sans suite | mesures comparables difficiles | confinement non complet (Q05) |
| Ne pas promettre | conformité juridique, sécurité certifiée | un gain | un gain, une allocation automatique | un CRM, un ERP ou un système industriel complet |
| Qualification à obtenir d'abord | Q01 | Q01 si les données quittent l'organisation | Q01, Q06 | Q01, Q05, Q06 |

## Comment comparer

Quatre questions, sans pondération imposée :

1. Quelle offre un premier client peut-il arrêter sans dommage ?
2. Laquelle demande le moins de données confiées ?
3. Laquelle produit une preuve lisible par une personne non technique ?
4. Laquelle dépend le moins d'une qualification extérieure absente ?

## Modèles prêts à remplir

Dans `05_MATRICE_OFFRES_C22.json`, clé `modeles` : offre, périmètre d'intervention, responsabilités, restitution. Les champs réservés au Fondateur y sont vides. `fonctions offres verifier` refuse un prix ou une validation sans référence à votre décision.
