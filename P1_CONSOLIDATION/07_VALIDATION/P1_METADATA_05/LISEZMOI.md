# P1-METADATA-05 — fin de la réunification

Les trois Codex fonctionnent ensemble en laboratoire. 163 lots sur 172 sont clos. Les 9 autres attendent quatre décisions du Fondateur. Aucun correctif n'est appliqué, aucune empreinte canonique n'est modifiée, KX108 répond HOLD.

Commande d'entrée : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions reunification dossier`

## Décisions à prendre
| Décision | Lots | Recommandation |
|---|---|---|
| Finalité négative | 3 | Appliquer le correctif, puis rejouer vous-même la qualification du 23/12, K1 compris |
| Obsidure | 2 | Reconnaître la version présente : elle ne perd aucune fonction. Le HOLD global reste, à cause d'Ecom |
| GObject | 3 | Liste déclarée : quatre espaces par défaut, les autres nommés à chaque appel |
| Relations de contrôle | 1 | Garder l'ancien registre comme archive : succession et atteignabilité sont deux contrats différents |

Options, conséquences et commandes : `fonctions reunification arbitrages`.

## Les quatre correctifs
| Correctif | Actuel : réussis / échoués | Candidat : réussis / échoués | Limite |
|---|---|---|---|
| Rejeu R8 | 19 / 22 | 41 / 0 | Aucun producteur réel de reçu V2 dans P1. Sans heure d'exécution dans le reçu, la réponse est INCOMPLETE |
| Finalité négative | 4 / 10 | 14 / 0 | Clé et montage de laboratoire |
| F-06, statut d'invocation | 29 / 4 | 33 / 0 | Comparaison au modèle Lean sur un tableau fini : ce n'est pas une preuve du programme |
| Analyseur Codex 2 | 15 / 6 | 21 / 0 | Du code auparavant refusé atteint le bac à sable, dont les règles ne changent pas |

Réunis dans une copie du runtime, ils ne provoquent aucune régression fonctionnelle (`CANDIDAT_LABORATOIRE.json`). Les essais qui constatent le défaut actuel y changent, comme attendu ; ils seront à adapter si vous appliquez.

Bruit de mesure pendant cette comparaison, laissé visible dans le fichier : un essai D-Bus a dépassé son délai WSL des deux côtés, puis a réussi une fois relancé seul ; un essai de mesure de durée a échoué dans la copie actuelle seulement, et réussit dans le runtime réel.

Le correctif de rejeu remplace celui de METADATA-04, qui ne couvrait pas les autorisations d'une autre demande, périmées ou postérieures.

## Ce qui a été qualifié en laboratoire
- **Mission conjointe** : une même mission traverse les trois chaînes ; 6 altérations sur 6 arrêtées au bon endroit, 0 autorisation. Codex 2 n'intervient pas dans GOUVERNER.
- **Relations de contrôle** : 806 paires comparées à LLVM, 0 écart.
- **Resources** (acquisition nouvelle, pas du patrimoine) : estimation, planification, conflits, comparaison, révision. Le plan est bon, pas optimal. Rien n'est alloué.
- **Matrices**, règle inchangée depuis METADATA-04 :

| Niveau | 15 fonctions, avant → après | 27 capacités, avant → après |
|---|---|---|
| Approfondie | 8 → 14 | 13 → 25 |
| Éprouvée | 4 → 1 | 11 → 1 |
| Exercée | 3 → 0 | 2 → 0 |
| Non exercée | 0 → 0 | 1 → 1 (C27, actes humains) |

« Approfondie » veut dire : au moins deux contre-épreuves et deux contextes sains. Cela ne veut pas dire qualifiée intégralement, ni prête pour un client : ce nombre est zéro.

## Défauts trouvés et corrigés dans le code de laboratoire
- L'analyse des relations de contrôle ne lisait pas les `switch` sur plusieurs lignes ni les `invoke` : un effet non gardé pouvait paraître gardé. La commande `controle` est corrigée aussi.
- La vérification des offres acceptait un champ inconnu, par exemple un prix écrit sous un autre nom. Il est maintenant refusé.

## Limite constatée, non corrigée
L'organe natif des remontées externes accepte un signalement sans preuve ; il reste passif et n'autorise rien.

## Lire la non-régression
| Classe | Contenu |
|---|---|
| Défaut corrigé | relations de contrôle, champs d'offre |
| Correctif candidat | les quatre ci-dessus, Obsidure, GObject |
| Garantie démontrée en laboratoire | arrêts de la mission conjointe, 26 contre-épreuves, 13 contrôles Resources |
| Garantie non exercée | C27, effet réel, API client |
| Incompatibilité historique | 4 essais R8/R12, déjà en échec avant METADATA |
| Précondition absente | clé du poste dans la copie de laboratoire ; 124 SKIP historiques, non rouverts |
| Décision humaine | les quatre décisions, Ecom, F-06, Resources, constitution, offres, témoin externe |

Les totaux des suites sont dans `RECU.json`.

## Fichiers
- `DOSSIER_FINAL_REUNIFICATION.json` : dossier complet ; `PLAN_P1_FUNCTIONAL.md` : la suite
- `LOTS_ET_DECISIONS.json`, `CORRECTIFS.json`, `MATRICE_15_27.json` (avec une fiche par fonction)
- `ATTESTATION_ECOM.json` (HOLD conservé), `GOBJECT_EXPOSITION.json`, `RELATIONS_DE_CONTROLE.json`, `RESSOURCES.json`
- `MISSION_CONJOINTE.json`, `PROFONDEUR_FONCTIONS.json`, `CANDIDAT_LABORATOIRE.json`, `EPREUVE_*/`
