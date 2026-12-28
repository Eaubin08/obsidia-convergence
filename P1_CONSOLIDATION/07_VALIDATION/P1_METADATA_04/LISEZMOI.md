# P1-METADATA-04 : fermeture de la réunification et profondeur des chaînes

Départ : `f5ce497`. Date : 28/12/2026. Commit candidat local : ni push, ni fusion, ni promotion. KX108 reste la seule autorité ; `FREEZE`, `RELEASE` et `VOIE_B` restent en HOLD. Aucun fichier canonique, aucune empreinte et aucune loi n'ont été modifiés.

## En bref

| Mesure | METADATA-03 | METADATA-04 |
|---|---|---|
| Lots non qualifiés dont le sort est réglé | 0 sur 109 | 100 sur 109 |
| Lots encore ouverts | 109 | 9 (décision du Fondateur) |
| Acquisitions historiques récupérées en plus | | 1 : projection textuelle LLVM |
| Périodes d'organisation enchaînées | 1 | 5, et 15 altérations arrêtées sur 15 |
| Compositions construites à partir de fonctions natives | 0 | 4, qualifiées en bac à sable |
| Correctifs candidats éprouvés, non appliqués | 1, sans essai dédié | 4, avec essai dédié |
| Fonctions ou capacités intégralement qualifiées | 0 | 0 |
| Commandes de la zone `fonctions` | 89 | 97 |

« Fermé » veut dire : plus rien à récupérer et sort motivé. Ce n'est ni une qualification, ni une autorisation.

## Lots (`FERMETURE_DES_LOTS.json`, `DIFFERENTIEL.json`)

Chaque ancienne version est contrôlée dans les deux sens : l'ancienne suite contre P1, puis l'ancienne version à la place de l'actuelle contre la suite d'aujourd'hui. Sur les 14 versions placées ainsi, aucun essai actuel ne passe seulement avec l'ancienne. Cinq d'entre elles ne permettent même pas de charger la suite actuelle : pour elles, la comparaison repose sur le code et sur l'ancienne suite.

- **Acquisition récupérée** : `obsidia_p1_llvm_text_projection_v1.py`. Elle lit blocs, branchements et valeurs dans un texte LLVM, sans outil LLVM. La version actuelle vérifie le texte avec LLVM mais dépend de cet outil. Les deux restent séparées. Le corps historique est inchangé, et un test le contrôle.
- **36 symboles restants** : 24 outils de campagne, 4 sondes, 3 doublons, 5 éléments remplacés. Aucun n'est une fonction du runtime.
- **Reprise au calme** (`REPRISE_AU_CALME.json`) : les essais d'abord attribués aux outils du poste ont été relancés seuls. Ils passent, ou échouent parce que P1 qualifie aujourd'hui davantage de profils et déclare ses refus. C'était la charge du poste, pas un défaut.
- **Lots ouverts** : les 9 restants attendent tous une décision du Fondateur.

## Correctifs candidats (tous NON appliqués)

| Candidat | Version actuelle | Candidat | Suites natives |
|---|---|---|---|
| Finalité négative C2/K1 | 4 réussis, 8 échecs | 12 sur 12 | 22 réussis des deux côtés |
| Rejeu : effet déclaré sans ALLOW | 8 réussis, 4 échecs | 12 sur 12 | 49 réussis, 4 échecs des deux côtés |
| F-06 : invocation non réalisée | 9 réussis, 2 échecs | 11 sur 11 | 23 réussis, 1 délai dépassé des deux côtés |
| Analyseur Codex 2 : lambda en argument | 5 réussis, 3 échecs | 8 sur 8 | 10 réussis des deux côtés |

- **Finalité négative** : aujourd'hui, le fichier est restauré mais le reçu scellé manque, et l'opération suivante reste bloquée. La version de Codex 1 passe aussi 12 sur 12 : le correctif rend une garantie qui existait.
- **R8/R12** : trois des quatre échecs viennent d'un durcissement légitime, les anciens reçus d'essai n'étant pas signés. Le quatrième cache un vrai défaut : le rejeu répond `VERIFIED` à un reçu qui déclare un effet sans ALLOW de KX108. Les quatre tests historiques restent rouges : ils n'ont pas été assouplis. Les nouvelles chaînes ne sont pas touchées, car elles s'arrêtent avant toute exécution.
- **Analyseur** : défaut trouvé pendant cette campagne. Du code valide était refusé, jamais accepté à tort.

## F-06 et relations de contrôle

- **Modèle** : `EPREUVE_F06/PHASES_ET_NATURES.lean` couvre la phase « disponible », absente des théorèmes existants. Compilé avec Lean 4.36.0, avertissements en erreurs.
- **Programme** : il diffère du modèle sur 2 des 10 statuts, `AVAILABLE_NOT_INVOKED` et `EVENT_DECLARED`. La comparaison est exhaustive sur 20 cases ; ce n'est pas une preuve du programme.
- **Obligation constitutionnelle** : inchangée.
- **Contrôle** : succession, atteignabilité et chemin ont chacun leur contrat (`RELATIONS_DE_CONTROLE.json`). Usage : vérifier qu'un effet est toujours derrière son contrôle. L'ancien registre divergent n'est pas déclaré remplacé. Limite : les 39 fonctions LLVM réelles du dépôt n'ont qu'un bloc ; les branchements sont éprouvés sur un exemple écrit pour cela.

## Les trois chaînes

**GOUVERNER** (`CAMPAGNE_GOUVERNER.json`). Une organisation fictive traverse cinq périodes : établissement, remplacement, incident, réorganisation, départ. Six organes s'ajoutent à la chaîne existante : évolution de l'organisation, continuité des obligations, décisions internes et départs, incidents avec examen contradictoire, conservation des preuves, capacité. Certaines règles sont propres à ce laboratoire et marquées comme telles.

**OPTIMISER** (`PROPOSITIONS_OPTIMISER.json`). Cinq propositions pour une même fonction, sans classement :

| Proposition | Résultat |
|---|---|
| `ensemble` | plus rapide ; travail presque linéaire au lieu de quadratique ; plus de mémoire |
| `compteur` | plus rapide, mais `ensemble` fait mieux sur tous les critères |
| `compacte` | moins complexe, pas plus rapide |
| `tri` | refusée : change l'ordre du résultat |
| `sans-controle` | refusée : retire le contrôle des entrées |

Les durées varient avec la charge du poste ; la croissance est comptée en opérations et n'en dépend pas. L'organisation des tâches est aussi examinée : une dépendance redondante est retirée, une réorganisation qui perd l'ordre est refusée. Les durées de tâches y sont en partie supposées, et signalées.

**CONSTRUIRE** (`COMPOSITIONS_CONSTRUIRE.json`). Quatre candidats assemblés à partir de fonctions natives inchangées et de quelques lignes de liaison : ordonnanceur sous mandat, journal sans secret, simplification prouvée, trame binaire relue par deux moteurs. Les grands modules sont traduits par parties ; la borne native de l'IR n'est pas relevée. Rien n'est appliqué hors du bac à sable.

## Resources : une acquisition nouvelle

Aucune planification de capacité n'existait. `obsidia_p1_capacity_planning_v1.py` en propose un contrat **nouveau**, distinguant observation, estimation, planification, proposition, autorisation et application. Il ne va jamais au-delà de la proposition et n'alloue rien.

## Matrice des 15 fonctions et 27 capacités (`MATRICE_15_27.json`)

| Niveau | Sur 15 | Sur 27 |
|---|---|---|
| Approfondie (au moins deux contre-épreuves et plusieurs contextes) | 8 | 13 |
| Éprouvée (une contre-épreuve) | 4 | 11 |
| Exercée seulement | 3 | 2 |
| Non exercée | 0 | 1 (C27 : actes humains) |

## Décisions réservées au Fondateur (`OPTIONS_DE_DECISION.json`)

1. **Finalité négative C2/K1** : l'appliquer oblige à refaire la qualification du 23/12, dont la vérification K1 qui vous est réservée.
2. **Rejeu, F-06, analyseur** : appliquer ou non chacun des trois autres correctifs.
3. **F-06** : scinder l'obligation en preuve du modèle et conformité du programme.
4. **Obsidure** : recommandation, reconnaître la version présente. Restaurer l'ancienne permettrait l'envoi d'un texte vers un hôte distant.
5. **Attestation** : le contrat passe 13 cas sur 13 en laboratoire. Épingler seulement si la voie Ecom entre dans P1.
6. **GObject** : 36 espaces de noms installés contre 4 autorisés avant. Lire un espace charge sa bibliothèque native. Recommandation : une liste déclarée.
7. **Ancien registre de contrôle** : recommandation, le garder comme divergence ouverte.
8. **Resources** : adopter ou non le nouveau contrat.

## Ce qui n'a pas été fait

- Aucun correctif appliqué, aucune empreinte renouvelée, K1 non rejoué, 124 SKIP non rouverts.
- Aucune qualification commerciale, aucun essai avec une organisation réelle.
