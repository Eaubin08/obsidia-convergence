# PLAN DIRECTEUR P1-S — Consolidation et convergence

## Objet et règle de reprise

`P1_CONSOLIDATION` est l’index unique de reprise; les producteurs exécutables et les preuves restent dans leurs emplacements natifs. La branche de référence est `repair/p1-governed-build-convergence`, HEAD attendu `064c3e87192b84cb9d7bea2770ac70c83f8f8882`, runtime `assembly/g1_g2_runtime_v1`.

## Séquence

1. S1 réunifier les sources locales existantes et leurs provenances dans `SOURCE_MANIFEST.json`, sans déplacement ni suppression.
2. S2 publier le graphe réel des dépendances et la configuration candidate.
3. S3 consolider les interfaces Genesis/G4P/G4Q, registres C655/C675/C875, Sigma/C132, PRE/Writer/POST, OS0–OS4, Obsidure/Brody et mémoire.
4. S4 exécuter la régression intégrée du runtime P1 sur données synthétiques, sans rejouer les nonces ni accéder aux registres/secrets protégés.
5. S5 préparer une procédure humaine unique uniquement pour les actes réellement nécessaires, après stabilisation locale.
6. S6 publier état, blocages et checkpoint Git sélectif; aucun commit/freeze/release n’est effectué.

## État de départ protégé

Le worktree contient des modifications suivies et de nombreux fichiers non suivis avant cette passe. Ce WIP préexistant est conservé; voir `CHECKPOINT_GLOBAL.json` et les colonnes `tracked_state` du manifeste. Le worktree d’exécution distinct est hors périmètre et doit rester intact.

## Limites d’autorité invariantes

`KX108_AUTHORITY=UNCHANGED`; Constitution non ratifiée; G4Q, legal validation, freeze et release restent HOLD/PENDING. Aucun challenge réel, signature humaine, Writer réel, mutation canonique, activation Sigma ou Voie B n’est déclenché.

## Trois dimensions suivies séparément

La reprise P1 suit trois axes qui ne se remplacent pas : (A) traduction et raccordement constitutionnels, (B) gouvernance fonctionnelle des autorités, juridictions et transactions, et (C) fonctionnalités du Produit 1 accessibles aux organisations clientes. Les compteurs de maturité constitutionnelle ne sont pas utilisés pour compter les fonctionnalités produit. La matrice produit maintenue dans `P1_CONSOLIDATION/02_ARCHITECTURE/PRODUCT_1_CAPABILITY_MATRIX.md` distingue définition historique, implémentation native, raccordement, accès client, démonstration, construction manquante et dépendance externe.

Le Produit 1 doit laisser au client ses agents, logiciels et outils. Son parcours de référence est : demande client structurée → canonicalisation prudente → résolution des contrats/domaine applicables → avis Sigma lorsqu'il existe → préparation Obsidure si demandée → PRE/KX108 → Binder/exécuteur autorisé → POST, reçu, audit et replay. Les étapes non disponibles ou non qualifiées restent un HOLD localisé. La canonicalisation structurelle ne prouve ni le sens métier, ni l'identité, ni le mandat, ni l'authenticité d'une preuve, et ne donne aucun droit d'exécution.

À date, l'entrée CLI `product-intake` permet de préparer une demande client canonique déterministe en mode lecture seule. La spécification UDIP V0 et le pack `administration` récupérés dans la branche X108 indiquée par le manifeste restent respectivement SPEC_ONLY et SCAFFOLD_ONLY; ils ne sont pas comptés comme moteurs opérationnels. Les flux CSSA demeurent des références propres à leur domaine tant qu'une généralité contractuelle n'est pas démontrée.

## Source fonctionnelle et commerciale Produit 1 — référence actuelle

La définition publiée le 9 décembre 2026 est la référence de périmètre produit à conserver : [`PRODUCT_1_PERIMETRE_FONCTIONNEL_COMMERCIAL_2026-12-09.md`](https://github.com/Eaubin08/obsidia-convergence/blob/8215e4d475df5c70e7715f655bfb14eaf7d861c4/PRODUCT_1_PERIMETRE_FONCTIONNEL_COMMERCIAL_2026-12-09.md), commit `8215e4d475df5c70e7715f655bfb14eaf7d861c4`. Elle précise trois niveaux successifs : (1) gouvernance universelle des infrastructures, logiciels, agents et processus métier existants; (2) intelligence organisationnelle et optimisation métier, incluse à la première sortie avec profondeur de démonstration progressive; (3) autonomie infrastructurelle progressive, avec construction/réparation initiale bornée. La première sortie doit rendre les niveaux 1 et 2 accessibles dans un périmètre démontré et conserver la trajectoire du niveau 3; elle n'exige pas l'autonomie totale ni la reconstruction de chaque outil métier. Ces niveaux décrivent le produit et ne modifient ni la Constitution ni les autorités.

## Chemin critique constitutionnel courant

La fermeture reprend les mécanismes déterminés, sans fabriquer de règle pour les arbitrages D10–D12. L'article 5 laisse les limites des interdictions proposées à définir; l'article 19 laisse ses six dimensions comme séparation proposée et ne fournit pas les formules historiques exactes; l'article 44 laisse ouverts le régime économique et la transmission patrimoniale. Le dossier exact de séance est dans `P1_CONSOLIDATION/DECISIONS_FONDATEUR_A_TRANCHER.md`. En parallèle, la proposition d'évolution du contrat d'entrée KX108 reste standalone tant que le contrat mère n'est pas modifié par sa voie d'approbation; Brody F10 reste une dépendance spécifique à la démonstration mémoire, pas un prérequis aux autres opérations P1. Les statuts détaillés et l'ordre de reprise sont consignés dans `CHECKPOINT_GLOBAL.json`.

## Reprise au point de convergence C675/C875 ? validation locale close (2026-12-11)

La reprise du point existant ne r?v?le pas de d?faut de code de production dans la cha?ne C655 candidat ? publisher C675 natif ? contexte sign?, Merkle et preuve d'inclusion ? r?solution C875. Une validation d'int?gration suppl?mentaire fait ?voluer deux snapshots successifs en laboratoire : C675 v2 r?f?rence le pr?c?dent, porte un Merkle root distinct, v?rifie les deux inclusions, et devient l'ancrage courant accept? par C875. La v?rification C875 refuse ensuite le v1 devenu p?rim? contre les records v2. Les preuves synth?tiques restent non autorisantes.

R?sultats : **9 tests P1 cibl?s r?ussis**, incluant l'int?gration sur deux snapshots; **10 tests du publisher C675 natif r?ussis**, incluant rollback de version, fork, rejeu, restauration d'un ancien snapshot et fra?cheur. La r?solution C875 courante reste HOLD pour les ?l?ments d'autorit?, le re?u C655 reconnu, G4Q, Genesis et l'origine; ce HOLD ne contamine pas la v?rification locale du publisher/Merkle/C875. Aucun statut de disposition n'est promu.

L'anti-rollback ind?pendant demeure non d?montr?. Aucune admission civile, politique G4Q v3, autorit? C655 r?elle, ancre souveraine, registre actif ou Writer n'a ?t? activ?. Voir [le r?sultat cibl?](../07_VALIDATION/P1_C675_C875_CONVERGENCE_TARGETED_RESULT.json).

## Concordance factuelle avec le checkpoint global - 2026-12-13

Cette mise a jour reconcilie le plan original avec CHECKPOINT_GLOBAL.json et les recus historiques. Elle ne cree aucun jalon. Les constructions S5 et S6 sont deja presentes et ne sont pas reconstruites.

### Criteres originaux S1-S6

| Critere | Etat |
|---|---|
| S1 - sources et provenance | Livres dans SOURCE_MANIFEST.json; les sources historiques restent conservees. |
| S2 - graphe des dependances et configuration candidate | Livre; DEPENDENCY_GRAPH.json et la configuration candidate sont presents. |
| S3 - interfaces consolidees | Livre au niveau local consigne; les niveaux candidat, laboratoire et natif restent distingues. |
| S4 - regression integree sur donnees synthetiques | Livree: reference native 732 PASS, 124 SKIP historiques, 146 sous-tests PASS, 0 echec. |
| S5 - procedure unique pour les actes humains necessaires | Deja construite dans 08_INTERVENTIONS_HUMAINES/PROCEDURE_UNIQUE_INTERVENTIONS_HUMAINES.md. |
| S6 - checkpoint selectif, etat et blocages sans commit/freeze/release | Deja construit; le recu de sauvegarde delta est VERIFIED. Aucun commit, freeze ou release. |

Aucun critere de livrable original S1-S6 ne reste a construire. Les HOLD operationnels ne rouvrent pas S5 ou S6.

### Concordance des jalons historiques S5-S35

| Jalons | Etat retenu |
|---|---|
| S5-S6 | Constructions historiques preservees; aucune reconstruction. |
| S7 | PROCEDURE_REPRISE_P1_S7.md existe. Ses decisions humaines, preuves d autorite/C132 et preuve anti-rollback independante restent les gates deja prevues; la procedure elle-meme n est pas a reconstruire. |
| S8-S14 | Traductions, interfaces et integrations locales conservees selon leurs recus. |
| S15-S22 | Constructions et qualifications conservees a leurs niveaux historiques; CANDIDATE, LAB_ONLY et HOLD ne valent pas autorisation de production. |
| S23-S31 | Dispositions fonctionnelles historiques conservees; 105/105 FUNCTIONALLY_DEMONSTRATED ne constitue ni preuve formelle ni autorisation de production. |
| S32 | D8 conserve; aucune ecriture de slot NV et aucune demonstration physique anti-rollback ne sont etablies. |
| S33 | S33-D2 15/15 et les raccordements natifs documentes sont preserves; l'attestation externe independante reste distincte. |
| S34-S35 | Reunification fonctionnelle qualifiee a 472/472: S35-A 223, B1 10, B2A-B2G 177, B2H1-Q 22, B2H2A 40. Les 124 SKIP historiques restent clos et ne sont pas rejoues. |
| S36 (entree existante) | Construction logicielle locale C2/D6/D7 integree. Qualification Windows physique et reprise sous PRE authentique non demontrees. |

### Conditions restantes vers S36

**Interventions informatiques locales:** aucun defaut logiciel local supplementaire n'est etabli par les recus actuels. La qualification physique Windows C2, concurrence et interruption/reprise reste a executer lorsque le PRE authentique est disponible. Ne pas traiter HOLD ou QUARANTINE comme preuve de rollback.

**Interventions humaines indispensables:** designer/reconnaitre les autorites et la politique de confiance competentes; choisir le modele d'assurance anti-rollback accepte; accomplir toute ratification constitutionnelle, validation juridique et autorisation de production applicable.

**Preuves externes indispensables:** attestation C132 independante reconnue, chaine emetteur/certificats et preuve de revocation valides pour un PRE admissible; puis preuve d'un temoin monotone independant ou d'un materiel qualifie conforme au modele choisi.

Ces gates ne modifient pas le statut de qualification locale. KX108_ONLY; FREEZE=HOLD; RELEASE=HOLD.

## P1-OPERATIONAL (plan fixé par le Fondateur le 29/12/2026, non lancé)

O01 Définition des offres C22 ; O02 Entrée d'une organisation ; O03 Diagnostic initial ; O04 Exploitation progressive ; O05 Organisation pilote externe ; O06 Exploitation multi-organisations ; O07 Maintenance et évolution ; O08 Transmission et autonomie d'exploitation ; O09 Décision fondatrice de mise en exploitation.

Détail : [P1_OPERATIONAL_PLAN_FR.md](P1_OPERATIONAL_PLAN_FR.md). Conservation et incident K1 : [P1_CONSERVATION_ET_K1_20261229_FR.md](P1_CONSERVATION_ET_K1_20261229_FR.md).
