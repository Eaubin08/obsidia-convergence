# Recherche de suffisance IR — corpus applicatif et Reverse (2026-12-15)

## Résultat actuel

La campagne préserve strictement l'alphabet historique de 12 tokens. Elle ne démontre ni sa suffisance universelle ni l'irréductibilité d'une primitive supplémentaire. Le graphe d'application reste un contrat candidat P1, non une grammaire historique canonique.

Les profils totalisent **137,804 descripteurs bruts** de catégories différentes. Ce total n'est ni un nombre de capacités uniques, ni un nombre de profils Reverse qualifiés. Les sources et empreintes des corpus sont dans `IR_CORPUS_INDEX.json`.

## Trois niveaux séparés

1. **Alphabet** : 12 primitives historiques; aucune extension.
2. **Grammaire candidate** : node kind, source reference, epistemic status, payload JSON, relation typée, endpoints, causality status et source-model digest. Le vérificateur renforcé valide désormais ces champs, les identités déterministes et, lorsque le modèle est fourni, la reprojection exacte.
3. **Compléments natifs** : types, GUID, signatures, annotations, ETW descriptors et autres champs industriels restent explicitement dans le payload/source model. Leur présence ne prouve pas qu'ils sont des sémantiques intrinsèques de l'alphabet.

## Corpus et portée

- COM: 391/397 accessibles inspectés; 10,147 types, 60,095 méthodes, 27,284 variables/propriétés; 6 refus natifs conservés. Aucun serveur activé.
- WinMD: 20/20 fichiers, 6,630 types, 30,263 méthodes; aucune activation.
- GObject/GI: 21 namespaces, 33 types et 560 méthodes; aucune invocation.
- ETW: 1,224 fournisseurs, 6 manifestes, 2,792 descripteurs; aucune session live.
- D-Bus: un appel de laboratoire allowlisté; liens d'association harness/ordre explicitement non causaux, sans serial/reply-serial ni horodatage individuel.
- AT-SPI: les bindings sont disponibles; aucun registre/app accessible dans l'environnement WSLg observé, donc pas de profil d'application.

Les descripteurs sont exploités par familles, pas vérifiés individuellement comme capacités. Les caps d'inspection historiques et refus restent tracés.

## Constat sur suffisance et minimalité

Les contre-exemples montrent que les tokens seuls ne distinguent pas certains cas (valeur égale de type différent, deux entités homonymes, référence contre copie, déclaration contre invocation). Le graphe les préserve actuellement au moyen de l'identité, du typage, du payload, des relations et des statuts épistémiques. Cela établit un besoin de fidélité du **modèle composé**, pas l'irréductibilité d'un nouveau token: encodage, grammaire et sémantique doivent être définis avant toute conclusion.

`FLOW` n'est pas assimilé à toute relation. Containment, implementation, dependency, reference, order, correlation et causality demandent des domaines et preuves différents.

## D-Bus observé

Le synthétique démontre CALL, RETURN, EVENT et STATE dans le même scénario. Le graphe relie les traces par `LAB_HARNESS_ASSOCIATED_*` et capture order, tous avec `causality=NOT_ASSERTED`. Ces liens ne sont pas des corrélations natives de message; aucun serial D-Bus n'est revendiqué.

## Reverse

Un hash détecte une modification interne; il n'établit ni authenticité, ni fidélité. Une reprojection exacte contre le modèle fourni établit la fidélité de la projection testée à cet input, pas la provenance du modèle. La restauration de source, projection structurelle, fidélité relationnelle et inversion causale restent des catégories distinctes. Les obligations formelles les détaillent.

## Qualification de cette passe

Les contre-tests du vérificateur et du graphe D-Bus sont ajoutés aux suites d'application. Les campagnes antérieures 130/130, 8/8 et 61/61 restent des résultats historiques séparés; seul le JUnit nouvellement produit sera compté comme actuel. Aucun test ne prouve une suffisance universelle.

## Conclusion et limites

Les données disponibles mettent d'abord en évidence des lacunes de schéma, de grammaire, de système de types, de modèle relationnel, d'adaptateur et de contrat de fidélité. Aucune primitive candidate (ENTITY, TYPE, RELATION, STRUCTURE, OPERATION, CONSTRAINT, REFERENCE, LIFECYCLE, SYNC, TRANSFORM) n'est déclarée irréductible. Le statut demeure **RESEARCH OPEN** jusqu'à définition formelle de la grammaire et confrontation avec le corpus indépendant Codex 2.

KX108 et Kernel Language ne sont pas traités dans cette recherche. `KX108_ONLY`, `FREEZE=HOLD`, `RELEASE=HOLD`.

## Additional integration evidence

New cross-family targeted regression: **70/70 PASS**, 0 failures, 0 errors, 0 skips.

GTK 4 targeted APT simulation: 13 packages, 20.21 MiB installed estimate, 5.09 MiB download estimate; not installed.
