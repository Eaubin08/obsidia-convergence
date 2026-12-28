# BUILD07 — gouvernance des missions et contrôle des effets

Le module natif `obsidia_product_governed_execution_v1.py` ajoute la validation de contrats, le contrôle d'opérations, un point d'invocation conditionnel, des checkpoints liés aux sources et une substitution d'exécutant sans transfert d'autorité.

## Statut

BUILD07 a été construit et validé sur ses contrats et démonstrateurs synthétiques. Aucun effet client réel n'est possible par cette couche. Les registres C655/C675 et les étapes KX108_PRE, Binder, KX108_POST ne sont appelés que par leurs chemins canoniques existants et sous leurs préconditions; le démonstrateur BUILD07 s'arrête avant toute approbation ou effet.

Le constat BUILD06 est intégré : son seam de soumission ne connecte ni PRE, KX108, POST ni Binder. Le rapport BUILD06 confirme aussi l'absence d'appel à ces composants. Le présent adaptateur ne transforme pas les reçus BUILD06 en autorité.

## Contrats natifs et résultats

| Composant | Implémentation et contrat | Raccordement BUILD07 | Invocation observée / résultat |
|---|---|---|---|
| PRE | `scripts/obsidia_governed_execution_driver_v0.py`; préparation vérifiée, exécution exige autorisation humaine exacte puis adaptateur KX108_PRE | Couche d'appel conditionnelle, aucune décision injectée | Non invoqué : démonstrateur sans EAH et approbation. HOLD documentaire |
| KX108 | `scripts/obsidia_kx108_decision_store.py`, adaptateur PRE et `scripts/obsidia_governed_apply_v0.py`; KX108 seul décide | Préconditions transmises sans modifier KX108 | Pas d'appel décisionnel dans la démo; préconditions absentes. Test unitaire de refus conservé |
| POST | `scripts/obsidia_post_execution_disposition_v0.py`; exige record POST lié à PRE et résultat d'exécution | Appel seulement après chemin canonique | Non invoqué, aucune exécution préalable |
| Binder | Reconstruction/validation des reçus dans `scripts/obsidia_canonical_receipt_replay_v1.py`; ce n'est pas une autorité de décision | Aucun verdict Binder fabriqué | Non invoqué, étape inaccessible sans reçu canonique |
| Mandats / délégations | API BUILD02 et `obsidia_product_mission_delegation_review_v1.py`; candidat explicite, examen de délégation | Contrat exige scope/agent et refuse activation locale | Tests BUILD06 pertinents rejoués; aucune activation |
| S22/C655 | `scripts/obsidia_p1_authority_registry_extension_v1.py`, évaluation contextualisée LAB_ONLY et contrôles mandat | Appel uniquement en présence de préconditions qualifiées | BUILD06 observait `UNQUALIFIED_HOLD`; artefact de cette campagne décrit le refus natif |
| Registres / provenance / effets | Extensions C655/C675/C875, ledger/PEC et contrôles C2/D1/D2 des scripts canoniques | source hash obligatoire aux checkpoints; effets interdits dans BUILD07 | Sources conservées dans le scénario isolé; aucune écriture client |

## Périmètre réalisé

Contrat de mission versionné; agent, outils, skills, ressources, environnement isolé, scope, provenance et politique d'effets; refus des opérations non autorisées; reprise vérifiée contre le checkpoint et le hash source; substitution proposée après revue sans transfert d'autorité; interface programmatique utilisée par AGY. Continuité et preuves restent non souveraines. Aucun changement de console graphique.

## Limites de validation

La campagne BUILD07 n'a pas créé d'identité externe qualifiée ni d'EAH autorisé. En conséquence, un appel PRE/KX108/POST/Binder complet était interdit par les préconditions natives; son absence est un résultat, non une invocation simulée. La démo teste raccordement conditionnel et conservation des refus sans contourner KX108. FREEZE, RELEASE et VOIE_B restent HOLD.
