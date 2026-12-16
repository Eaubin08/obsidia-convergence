# Liaison formelle/runtime - portee actuelle

Les preuves Lean anterieures et les quatre lemmes BitVec parametres sont preserves dans leurs fichiers sources et journaux. Ils qualifient les modeles Lean et les theoremes de bibliotheque correspondants. Aucun de ces theoremes ne consomme directement les graphes Tinygrad actifs ni ne prouve la conformite des adaptateurs, de MLIR, LLVM ou WASM.

Les obligations generees a partir des 37 projections sont enregistrees avec leurs types et leur domaine candidat. Les egalites polynomiales sur Z ne sont pas declarees compilees par Lean dans cette passe. Les profils booleens, conversions, effets, debordements et types racine divergents attendent des contrats adaptes.

Statut : preuves historiques preservees; obligations nouvelles extraites; liaison formelle au runtime non demontree.


## Capitalisation mathematique executable et formation partagee

Le normaliseur sparse represente le polynome nul de maniere canonique par la map vide; les cinq contre-exemples historiques du zero sont resolus. Le corpus donne 18 observations egales dans le modele polynomial candidat sur Z, regroupees en 15 paires types. Lean 4.36.0 a prouve 0 egalites generees depuis les AST extraits; axiomes inspectes: 0. Ces preuves portent sur le modele Int uniquement, pas sur la semantique native Tinygrad ni sur un transfert industriel.

Le moteur JSON Schema Codex 1 verifie en lecture seule (SHA-256 9e115163dd1eadf4be6ef963d64441ff8396abd0687c05b6dc76bb7976964bd7) a genere et valide 1861 plans de formation avant construction UOp. Les schemas expriment les choix operation/type/arite propres a UPat; aucune cardinalite ou contrainte applicative D-Bus n'est transplantee. Tinygrad a ensuite valide 163 temoins par ses APIs natives.

Les classes Z sont maintenant consommees par le normaliseur et capitalisees dans l'index du registre IR existant. Aucun nouveau transfert natif n'est selectionne; les six profils historiques sont preserves. Les operations Bool, bitwise, conversion et domaines natifs non interpretes restent explicitement ouverts.
