# Limites et conditions

## Ce que cette campagne ne prouve pas

- Les organisations, les personnes et leurs décisions sont fictives. Aucune organisation réelle n'a utilisé P1.
- Tout a tourné sur un seul poste. Ni autre machine, ni autre personne.
- Les gains sont à mesurer, estimés ou simulés. Aucun n'est constaté.
- Les arrêts essayés sont des arrêts de processus. Ni coupure de courant, ni panne de disque.
- Aucun niveau des 15 fonctions, 27 capacités ou 105 dispositions n'a été relevé.

## Limites du produit

| Sujet | Limite | Conséquence |
|---|---|---|
| Effacement | l'historique est immuable | aucune donnée personnelle admise ; effacer demande de supprimer la base |
| Identité | possession d'une clé de laboratoire | ne prouve pas l'identité civile |
| Base | SQLite, un seul écrivain à la fois | l'attente croît avec le nombre de processus (`11`) |
| Outils partagés | non arbitrés entre deux organisations | à déclarer et à gérer hors de P1 |
| Bac à sable | WSL, confinement non complet | outils construits à ne pas employer sur des données sensibles |
| Réécriture complète de la base | non détectable seul | un témoin extérieur est nécessaire (C26) |
| Paquet | contient des sources du noyau | ne pas le publier |
| Paquet | dépendances Python non incluses | les installer avant ; ce qui manque est nommé |

## Conservation Git

- Le pilote distingue maintenant le contenu vérifié et la simple correspondance de nom et de taille. La seconde est **non établie**, jamais « à l'abri ».
- Les fichiers non suivis n'ont pas été ouverts ni supprimés. Le détail est dans `02_CAPITALISATION_PILOTE.json`.

## Conditions pour aller plus loin

1. Vos décisions (`23`).
2. Des personnes et des machines extérieures (`22`).
3. K1 de nouveau rejouable (`04`).

FREEZE, RELEASE, VOIE_B et ECOM restent en HOLD. KX108 reste seul décideur.
