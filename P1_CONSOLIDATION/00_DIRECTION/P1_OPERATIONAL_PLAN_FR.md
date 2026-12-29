# P1-OPERATIONAL — plan directeur des neuf lots

Liste fixée par le Fondateur le 29/12/2026. **P1-OPERATIONAL-01 a préparé les neuf lots en laboratoire ; aucun n'est qualifié par un tiers ni autorisé.** État par lot : `07_VALIDATION/P1_OPERATIONAL_01/21_MATRICE_O01_O09.json`. Décisions attendues : `23_DECISIONS_FONDATEUR.md`, même dossier. Le tableau ci-dessous est celui du départ. Base : étiquette locale `p1-functional-03` (commit `549f340`).

## Trois choses à ne pas confondre

| | Ce que c'est | Qui conclut |
|---|---|---|
| Préparation opérationnelle | ces neuf lots : rendre P1 utilisable par une organisation | le travail préparé ici |
| Qualification indépendante | P1-QUALIFICATION, Q01 à Q09, non lancée | des personnes et machines extérieures |
| Autorisation de production | acte du Fondateur ; KX108 juge ensuite chaque opération | le Fondateur, puis KX108 |

Un lot O terminé ne vaut ni qualification, ni autorisation. METADATA, FUNCTIONAL et EXPLOITATION restent clos.

## Les neuf lots

« Acquis » veut dire : existe et a été essayé en laboratoire, avec des données fictives sauf mention contraire.

| Lot | Acquis natifs | Contrats disponibles | Dépend de | Reste à faire |
|---|---|---|---|---|
| **O01** Définition des offres C22 | trois niveaux du livre blanc ; vérificateur d'offre qui refuse un prix inventé | `P1_DECISION_C22_COMMERCIAL_FR.md`, `P1_COMMERCIAL_SCOPE_V1.json`, `fonctions offres perimetre, modele, verifier` | Fondateur | **décider** segments, premier niveau, prix, conditions, support, dates ; avis juridique |
| **O02** Entrée d'une organisation | organisations isolées, acteurs, droits, mandats ; entrée de demande scellée | `organisation.deposer`, `organisation.evoluer`, `fonctions service inscrire, confiance, quotas`, `fonctions intake` | O01 | parcours d'accueil unique ; preuve d'identité (aujourd'hui : possession d'une clé d'essai) ; accord sur les données confiées et leur retrait |
| **O03** Diagnostic initial | diagnostic, 14 domaines d'optimisation, besoin traduit en contrat, lecture seule | `fonctions diagnostic`, `metiers optimiser`, `metiers traduire`, connecteurs en lecture | O02 | premières données réelles ; mesure de départ relue par l'organisation ; modèle de compte rendu |
| **O04** Exploitation progressive | missions, accords humains, ordonnanceur sous mandat, reprise après arrêt réel | `mission.*`, `approbation.*`, `ordonnanceur.*`, `ressource.*`, `plan.*` | O03 | paliers écrits (lire, proposer, préparer) avec critères de passage et de retour ; tout effet réel reste HOLD |
| **O05** Organisation pilote externe | trois parcours fictifs (entreprise, administration, industrie) ; pilote Obsidia réel mais **interne** | parcours FUNCTIONAL-03 (`10` à `12`), dossier du pilote (`03`) | O01 à O04 | **une organisation volontaire**, un seul flux, un accord écrit, une durée, des critères d'arrêt |
| **O06** Exploitation multi-organisations | séparation par organisation, quotas, charge essayée par paliers sans fuite constatée | magasin du service, `CHARGE_ET_CONTINUITE.json` (FUNCTIONAL-02) | O05 | accès hors de ce poste, relecture de l'isolation (Q01), charge réelle, base au-delà de SQLite local si besoin |
| **O07** Maintenance et évolution | sauvegarde, restauration reconnue, organisation versionnée, évolution d'un outil construit, non-régression | `fonctions sauvegarde`, `organisation.evoluer`, `ordonnanceur.reconcilier` | O04 | **aucune migration de la base du service trouvée** ; procédure de mise à jour et de retour ; suivi des incidents et des correctifs |
| **O08** Transmission et autonomie d'exploitation | guide des 133 commandes, dossier de transmission, suppléance avec mandat propre | `P1_CLI_GUIDE_FR.md`, `P1_TRANSMISSION_INTERFACE_FR.md`, `P1_FUNCTION_REFERENCE_FR.md` | O07 | manuel d'exploitant court ; **essai mené par une autre personne, sans aide** ; installation sur un poste neuf |
| **O09** Décision fondatrice de mise en exploitation | procédures de ratification et de qualification finale écrites, non exécutées ; reçu K1 | `P1_DECISION_RATIFICATION_PROCEDURE_FR.md`, `P1_FINAL_QUALIFICATION_PROCEDURE_FR.md` | O01 à O08, et Q01 à Q09 selon la portée choisie | dossier de décision ; acte du Fondateur ; K1 de nouveau rejouable |

## Ordre proposé

1. **O01** d'abord : c'est surtout une décision.
2. **O02, O03 et O04** peuvent se préparer ensemble, sans organisation extérieure.
3. **O07 et O08** avant d'accueillir quelqu'un : il faut savoir réparer et transmettre.
4. **O05**, puis **O06**.
5. **O09** en dernier.

Avec cet ordre, la dépendance de O05 envers O07 et O08 est une recommandation, pas une contrainte du plan.

## Relations avec P1-QUALIFICATION

- Avant une organisation externe (O05) : Q01, relecture de sécurité, est fortement recommandée.
- Avant O06 : Q01 et Q05, isolation et confinement.
- Avant O09 : la portée choisie dit lesquels des lots Q sont exigés. Cette règle reste à décider.

## Invariants

KX108_ONLY = TRUE ; KX108_AUTHORITY = UNCHANGED ; CORE_FREEZE = PRESERVED ; FRONTEND_AUTHORITY = NONE ; SIGMA_AUTHORITY = CONSULTATIVE ; RESOURCES_ALLOCATION_AUTHORITY = NONE ; FREEZE = HOLD ; RELEASE = HOLD. Un seul runtime, aucun chantier d'interface.
