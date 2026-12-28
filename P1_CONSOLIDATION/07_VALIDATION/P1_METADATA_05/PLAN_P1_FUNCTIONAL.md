# P1-FUNCTIONAL — plan de la phase suivante

La série METADATA est terminée côté technique. Ce plan part de ce qui fonctionne et de ce qui manque réellement. Il n'ouvre aucune nouvelle campagne de métadonnées.

## Ce qui est disponible
- Trois chaînes en laboratoire : GOUVERNER, CONSTRUIRE, OPTIMISER, utilisables ensemble (`fonctions reunification conjointe`).
- Une CLI de 103 commandes, avec refus explicites et sorties scellées.
- Aucun effet réel : KX108 répond HOLD.

## Ce qui manque
| Manque confirmé | Fonctions touchées |
|---|---|
| API client authentifiée, isolation entre clients, quotas | 12, C11, C18 |
| Approbation humaine reliée à un ticket natif | 6, 11, C04 |
| Reprise d'une mission par un client, de bout en bout | 13, C13, C18 |
| Orchestration réelle des workflows | 7 |
| Témoin exploité hors de ce poste | 15, C26 |
| Contenu des offres | C22 |
| Essai avec une organisation réelle | toutes |

## Lots proposés, dans l'ordre
| Lot | Contenu | Terminé quand | Dépend de |
|---|---|---|---|
| F0 | Appliquer les correctifs que vous retenez, puis rejouer les qualifications touchées | les suites natives sont vertes et K1 est rejoué par vous | vos décisions |
| F1 | Service local à identités vérifiées, qui appelle les mêmes fonctions que la CLI | deux clients fictifs ne voient jamais les données l'un de l'autre | — |
| F2 | Demande, présentation à l'approbation, réponse, reprise | une mission s'arrête, attend, puis reprend sans rien perdre ; un refus l'arrête | F1 |
| F3 | Workflows et capacité : durées mesurées, plan révisé quand une ressource change | le plan est relu sans conflit sur des durées réelles | F1, adoption de Resources |
| F4 | Témoin externe | un retour en arrière est détecté par une autre machine | choix de l'exploitant |
| F5 | Pilote avec une organisation volontaire, en lecture et propositions seulement | la valeur est mesurée avec elle ; aucun effet réel | F1, F2, cadre juridique |

F1 peut commencer sans attendre les autres décisions. F0 est recommandé en premier : le runtime actuel garde les quatre défauts tant que rien n'est appliqué.

## Hors plan
Voie Ecom (HOLD), ratification de la constitution, prix et conditions : décisions du Fondateur. Interface Rust, archives, Brody et UWG : chantiers indépendants.
