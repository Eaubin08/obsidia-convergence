# Témoin externe (C26) : contrat et déclaration d'une machine

**C26 n'est pas qualifiée.** Tous les essais ont tourné sur un seul poste, avec des clés éphémères : un témoin sur la même machine n'est jamais indépendant. Aucun témoin n'a été installé, aucun port ouvert.

## Contrat
| Point | Règle |
|---|---|
| Reçu par le témoin | un numéro d'état, une empreinte, le couple précédent. Aucun nom, aucun contenu |
| Conservé | la suite de ses déclarations signées, chaînées |
| Vérifié par le témoin | numéro strictement croissant, continuité avec sa dernière déclaration |
| Réponses | déclaration signée ; ou `RETOUR_EN_ARRIERE`, `HISTORIQUE_DIVERGENT`, `CONTINUITE_ROMPUE`, `DEMANDE_ILLISIBLE`, `ETAT_DU_TEMOIN_ALTERE` |
| Verdicts côté P1 | `A_JOUR`, `CONTINU` : admissibles. `ROLLBACK_SUSPECTE`, `FORK_SUSPECT`, `INDETERMINE`, `INCONNU` : non |
| États | déclaré → reconnu → retiré, remplacé ou révoqué ; un seul témoin actif |
| Remplacement | avec la dernière déclaration de l'ancien : continuité démontrée. Sans elle : rupture écrite |
| Autorité | aucune. Il atteste, il n'autorise et ne bloque rien. Aucune clé fondatrice |

Machine, identité, rôle, capacité, autorisation et indépendance sont des faits distincts : la fiche déclare une machine et une clé, la reconnaissance donne un rôle, rien ne donne d'autorisation.

## Déclarer une machine témoin
Il faut une autre machine, Python 3.10 ou plus et `cryptography`. Les échanges sont des fichiers (clé USB, dossier partagé).

1. **Sur le témoin** : copier `p1_temoin_portable_v1.py`, puis `python p1_temoin_portable_v1.py initialiser --dossier D --id temoin:NOM > fiche.json`. La clé privée est créée là et n'en sort jamais.
2. **Sur le poste P1** : `fonctions temoin declarer fiche.json`, comparer la clé publique de vive voix, puis `fonctions temoin reconnaitre temoin:NOM`.
3. `fonctions temoin demande --sortie demande.json`, porter le fichier au témoin.
4. **Sur le témoin** : `python p1_temoin_portable_v1.py recevoir --dossier D --demande demande.json --sortie reponse.json`.
5. **Sur le poste P1** : `fonctions temoin enregistrer reponse.json --demande demande.json`.

Contrôle à tout moment : `derniere --dossier D --sortie r.json` sur le témoin, puis `fonctions temoin fraicheur --reponse r.json`.

## Ce qui qualifiera C26
Les cinq étapes sur une machine réellement distincte et tenue séparément, puis un retour en arrière simulé, une panne et un remplacement réussis dans ces conditions.
