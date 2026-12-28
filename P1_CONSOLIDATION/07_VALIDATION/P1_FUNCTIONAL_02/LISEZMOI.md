# P1-FUNCTIONAL-02 — ce que cette campagne livre

Laboratoire. KX108 répond HOLD ; aucun effet réel, aucune allocation, aucun chantier modifié, aucun push.

> **Mise à jour du 29 décembre 2026 — 172 lots clos sur 172.** Le Fondateur a exécuté `finalite-qualifier --confirmer` : 5 cas sur 5, reçu `RECU_K1_FINALITE.json` lié à l'empreinte du module. Le texte ci-dessous décrit l'état du 28 décembre (169/172) ; il est gardé comme jalon, avec 163/172 avant lui. État courant : `ETAT_DES_LOTS.json`.

## En bref
- P1 fait avancer seul les missions qu'on lui confie, s'arrête à chaque accord humain, et reprend après un arrêt brutal.
- Les cinq décisions du Fondateur sont appliquées.
- **169 lots sur 172 sont clos.** Le PASS K1 du 28 décembre ne suffit pas pour les trois derniers (voir plus bas) ; une commande du Fondateur les ferme.
- Le pilote Obsidia a relevé 28 chantiers et attend une lecture. Il signale un conflit : `obsidia-convergence-canon` et `obsidia-ui-r03-rust` modifient différemment 54 mêmes fichiers.
- C26 (témoin externe) n'est pas qualifiée : aucun essai sur une seconde machine.

## Avant et après
| | FUNCTIONAL-01 | FUNCTIONAL-02 |
|---|---|---|
| Lots clos | 169 / 172 | 169 / 172 |
| Correctifs intégrés | 6 | 6 |
| Fonctions exercées par le service | 15 / 15 | 15 / 15 |
| Fonctions APPROFONDIES | 14 / 15 | 15 / 15 |
| Capacités APPROFONDIES | 25 / 27 | 25 / 27 |
| Intégralement qualifiées, autorisées en réel | 0, 0 | 0, 0 |
| Classes de besoins | 3 | 5 |
| Missions avancées sans appel manuel | non | oui |
| Commandes `fonctions` | 109 | 128 |
| Essais réussis, ignorés, en échec | 1 161, 23, 5 | 1 267, 23, 5 |
| Organisations simultanées mesurées | — | 6 |
| Débit mesuré | — | 9,0 à 5,7 étapes par seconde |
| Mémoire par travailleur | — | 39 Mo |
| Croissance de la base | — | environ 10 Ko par étape |

La fonction 2 (traduction d'intentions) n'avait qu'un contexte sain ; ses cinq classes lui en donnent cinq. La règle des niveaux n'a pas changé.

## Pourquoi pas 172
L'essai K1 lancé par le Fondateur vérifie l'enregistrement PRE avec sa clé. Il ne charge **aucun** des modules corrigés : il ne dit donc rien de leur finalité, qui est l'objet des trois lots. Il n'écrit pas non plus de reçu. La commande ci-dessous relance cet essai, y ajoute les cas de finalité du module présent (clé éphémère, copie isolée) et écrit un reçu lié à l'empreinte du module. La clé du Fondateur ne signe rien.

```
python obsidia_p1_cli_v1.py fonctions fondateur finalite-qualifier --confirmer
```

## Charge et pannes
Un poste, étapes légères, un passage par mesure. Rien n'est extrapolé.

| Organisations | Missions | Étapes | Travailleurs | Étapes par seconde | Attente médiane |
|---|---|---|---|---|---|
| 1 | 3 | 9 | 1 | 9,0 | 0,6 s |
| 2 | 8 | 32 | 2 | 7,1 | 1,0 s |
| 4 | 24 | 120 | 2 | 6,9 | 6,4 s |
| 6 | 48 | 240 | 3 | 5,7 | 15,4 s |

À chaque palier : tout est terminé, chaque étape prise une fois, aucune donnée d'une autre organisation. Le débit baisse avec le nombre de missions.

| Panne | Résultat | Reprise |
|---|---|---|
| Travailleur tué pendant l'étape, ou après le résultat et avant l'écriture | mission terminée par un autre | 3,4 s, avec un bail de 3 s (60 s par défaut) |
| Ressource retirée puis rendue | arrêt, puis fin | 0,4 s |
| Quota épuisé puis relevé | arrêt, puis fin | 10,3 s, dont 10 s d'attente voulue |
| Dépendance annulée | l'aval attend une personne, le reste continue | décision humaine |
| État incomplet | quarantaine de la seule mission touchée | restauration |
| Preuve altérée | détectée | 0,3 s par restauration |

Stratégies : `EQUITABLE` sert les missions prioritaires en 1,0 s (médiane) contre 2,8 à 3,0 s pour `ANCIENNETE` et `COURTE`, et partage le poste entre organisations (53 % contre 100 % pour la première servie). Elle reste le choix par défaut. Aucune différence de durée totale n'est démontrée. Une stratégie qui sauterait l'accord, le mandat ou la qualification n'existe pas : elle est refusée.

## Traducteur
- **Réunification** : corpus annoté de 27 unités, 11 rapprochements justes sur 11, aucun faux. Corpus réel de 94 unités (Codex 1, P1, Codex 2) : 27 identiques, 2 contrats différents, 2 inconnus, 2 décisions attendues ; il n'est pas annoté, donc sa justesse n'est pas affirmée.
- **Workflow métier** : une demande organisationnelle et un outil métier menés jusqu'au bout, puis adaptés à un besoin modifié.
- Le reste est refusé (`CLASSE_NON_COUVERTE`). Aucune universalité n'est déclarée.

## Pilote Obsidia
Le dépôt était identique avant et après la lecture. Quatre propositions attendent, sans classement : nommer un responsable par chantier actif, relire ensemble les deux chantiers en conflit, mettre à l'abri 48 fichiers modifiés non commités (`obsidia-convergence`, `obsidia-convergence-p1-build-repair`), relire neuf chantiers sans apport propre. Durées, objectifs et responsables sont inconnus : aucun calendrier ni priorité n'est proposé. Aucun gain économique n'est établi.

```
python obsidia_p1_cli_v1.py fonctions pilote etat --json
```

## Essais
1 267 réussis, 23 ignorés, 5 échecs, tous antérieurs : quatre R8/R12 et un ancien décompte de la console. Aucun essai antérieur n'a changé de résultat.
- Huit essais avaient d'abord échoué et 37 été ignorés parce que WSL démarrait ; ils réussissent WSL actif (`relances` dans `ESSAIS.json`).
- Trois assertions de FUNCTIONAL-01 ont été adaptées : l'adoption de Resources (décision 1), la parité CLI/API pour deux champs datés, et la comparaison du contrat, qui exige maintenant que les anciennes opérations restent compatibles au lieu d'être les seules.
- Lean : 6 sources sur 6 recompilées (4.36.0), sans `sorry` ni axiome ajouté. La preuve porte sur le modèle, pas sur le programme.

## Limites
- Exécution « au moins une fois », avec un seul résultat retenu.
- Qui tient le compte du poste peut réécrire la base ; seul un témoin sur une autre machine le révélerait.
- Pas de TLS, pas d'hébergement, identité de laboratoire.
- Un accord ne vaut plus dès que l'organisation change, même pour une raison sans rapport : prudent, mais cela redemande des accords.
- Constitution : 105 entrées, statuts inchangés, non ratifiée.

## Ce qui reste au Fondateur
1. Lancer `finalite-qualifier`.
2. Lire les propositions du pilote et y répondre.
3. Choisir une machine et une personne pour le témoin (`TEMOIN.md`).
4. Choisir un relecteur extérieur (`SECURITE.md`).
5. Dire si ce commit candidat est promu.

## Fichiers
| Fichier | Contenu |
|---|---|
| `RECU.json` | reçu consolidé, empreintes |
| `DECISIONS_FONDATEUR.json` | cinq décisions et rapport K1, sans signature |
| `ETAT_DES_LOTS.json`, `RECU_REUNIFICATION.json` | 172 lots, bilan de la réunification |
| `CONTRATS.json` | Resources, ordonnanceur (transitions, concurrence, reprise), traducteur, opérations |
| `TRADUCTIONS.json` | campagnes et comparaison des cinq classes |
| `CHARGE_ET_CONTINUITE.json` | charge, stratégies, pannes |
| `SECURITE.md`, `TEMOIN.md` | dossier du relecteur ; contrat et déclaration du témoin |
| `PILOTE_OBSIDIA.json` | relevé, conflits, propositions, valeur mesurée |
| `MATRICE_15_27.json`, `GARANTIES.json` | niveaux, garanties, 105 entrées |
| `ESSAIS.json` | chaque essai et son résultat |
| `PLAN_P1_FUNCTIONAL_03.md` | suite proposée |

Commandes : section P1-FUNCTIONAL-02 de `P1_CONSOLIDATION/00_DIRECTION/P1_CLI_GUIDE_FR.md`.
