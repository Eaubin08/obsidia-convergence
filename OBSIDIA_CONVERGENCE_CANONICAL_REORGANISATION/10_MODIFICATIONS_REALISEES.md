# 10 — Modifications réalisées

Tout a été fait dans un espace isolé, sur la branche `convergence/reunification-canonique-20261228`.

| # | Modification | Effet |
|---|---|---|
| 1 | Réunion de `8b6c358` (interface) et de `9c102f2` (socle P1), avec les deux historiques | Noyau identique au socle, interface identique à R08, plus 21 fichiers de référence et de commande |
| 2 | Reprise de 634 fichiers P1 jamais enregistrés | Ajouts seulement ; empreintes relues dans Git, aucun écart |
| 3 | README remis à jour | Il annonçait qu'aucun code n'était importé |
| 4 | Ce dossier : 19 rapports, un schéma, deux outils, trois relevés | Documentation |

## Ce qui n'a pas changé

- KX108, Sigma, la Constitution et `imports/`.
- Le code de l'interface et celui du noyau.
- `main`, les autres branches et les autres espaces de travail.
- Aucun fichier supprimé, aucun fichier déplacé.

## Essayé, puis annulé

Le dossier de transmission du 24/12 décrit 222 routes et 52 adaptateurs. Avec R08, `api.py` en compte 264 et 67. Le mettre à jour aurait changé un dossier daté, scellé par empreintes et fondé sur un sondage réel. Il est donc resté tel quel. Le nouvel inventaire est dans `donnees/inventaire_api_apres_reunion.json`, et la requalification est prévue à l'étape B1.

## Revenir en arrière

Les deux parents restent accessibles par `ui-r08-final-stabilisation` et par l'étiquette `p1-operationnel-01-20261224`.
