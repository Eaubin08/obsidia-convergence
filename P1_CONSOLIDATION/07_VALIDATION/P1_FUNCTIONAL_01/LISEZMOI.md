# P1-FUNCTIONAL-01 — ce que cette campagne livre

Laboratoire et données fictives. KX108 répond HOLD ; aucun effet réel, aucune autorisation, aucun push.

## En bref
- Les sept décisions du Fondateur sont appliquées et essayées.
- 169 lots sur 172 sont clos. Les trois derniers (finalité négative) sont terminés techniquement ; ils attendent la requalification C2/K1 avec la clé du Fondateur.
- P1 dispose d'un service persistant : organisations isolées, missions, approbations humaines, plans. La CLI et l'API appellent les mêmes fonctions.
- Une mission de dix étapes traverse les trois finalités et reprend après redémarrage. Neuf altérations sur neuf s'arrêtent au bon endroit.

## Avant et après
| | METADATA-05 | FUNCTIONAL-01 |
|---|---|---|
| Correctifs dans le runtime | 0 | 6, plus la reconnaissance d'Obsidure |
| Lots clos | 163 / 172 | 169 / 172 |
| Essais ciblés des quatre correctifs | 67 / 109 | 109 / 109 |
| Fonctions utilisables par un service persistant | 0 / 15 | 15 / 15 |
| Commandes `fonctions` | 103 | 109 |
| Fonctions intégralement qualifiées | 0 | 0 |
| Fonctions autorisées en réel | 0 | 0 |

Les niveaux 15/27 sont repris tels quels de METADATA-05 : la règle n'a pas changé et aucun niveau n'a été relevé.

## Essais
1 161 réussis, 23 ignorés, 5 échecs, tous antérieurs à cette campagne :
- quatre viennent de l'incompatibilité historique R8/R12, visible avant et après ;
- un essai de la console attend un ancien décompte du registre des capacités (`3fc0a88` a changé le registre).

Les 124 SKIP n'ont pas été rouverts.

## Limites à connaître
- Le service est local : pas de chiffrement du transport, pas d'hébergement, émetteur d'identité de laboratoire.
- Aucun ordonnanceur ne tourne en fond : une mission avance quand on appelle `mission.avancer`.
- Le traducteur couvre trois classes de besoins structurés, pas le langage libre.
- L'optimisation de processus conserve fonctions et contrôles, mais **aucun gain de durée n'est démontré** : même au calme, les étendues mesurées se recouvrent.
- F-06 : le programme rejoint le modèle sur les cas essayés. Aucune preuve Lean n'a été recompilée pour cette campagne ; l'obligation d'origine reste ouverte.
- Resources : utilisé en laboratoire ; son adoption définitive reste à confirmer.
- Une personne qui réécrit tout le fichier de données n'est détectable que par un témoin extérieur (F4).

## Réservé au Fondateur
Depuis `assembly/g1_g2_runtime_v1` :

```
python obsidia_p1_cli_v1.py fonctions fondateur k1-etat
python obsidia_p1_cli_v1.py fonctions fondateur k1-rejouer --confirmer
```

Le PASS historique de K1 porte sur l'ancien module d'application. Il ne vaut pas pour le nouveau. Avec des clés de laboratoire, D6, D7, G4O et S35 (223/223) sont verts.

## Frontière KX108
`scripts/obsidia_governed_apply_v0.py` est la fonction d'application C2 de P1. Les copies du noyau dans `imports/` ne sont pas modifiées.

## Témoin `RESIDUAL_CARDINALITY_257.json`
Régénéré en mémoire, il est identique à l'octet près. C'est une sortie d'essai, pas une acquisition perdue ; il n'est ni versionné ni supprimé.

## Fichiers
| Fichier | Contenu |
|---|---|
| `RECU.json` | reçu final, empreintes comprises |
| `DECISIONS_FONDATEUR.json` | les sept décisions, sans signature |
| `ETAT_DES_LOTS.json` | sort des neuf derniers lots |
| `MATRICE_15_27.json` · `GARANTIES.json` | fonctions, capacités et garanties, avec leurs essais |
| `CONTRAT_DU_RUNTIME.json` | entrées, états conservés, erreurs, limites |
| `MISSIONS.json` | mission transversale, altérations, cinq périodes |
| `ESSAIS.json` · `EVOLUTION_DES_CONSTATS.json` | résultats et constats modifiés par les décisions |
| `PREPARATION_F4_F5.md` · `PLAN_P1_FUNCTIONAL_02.md` | suites proposées |
