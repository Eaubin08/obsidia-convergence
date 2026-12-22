# AUDIT DES INTERACTIONS FRONTEND V12/V13 (`V14_FRONTEND_INTERACTION_AUDIT`)

## Constats identifiés dans `frontend_v12/app.js`
1. **Ouverture automatique du tiroir technique (`openDrawer()`)** :
   - `.nova-sit-btn` (ligne 182) : ouvrait le tiroir JSON au lieu d'une fiche situation interactive.
   - `.cat-gov-btn` & `.cat-lab-btn` (lignes 377, 384) : ouvraient le tiroir JSON au lieu d'une fiche de configuration et gouvernance applicative.
   - `#op-ckpt-btn` (ligne 506) & `#opt-analyze-btn` (ligne 557) : ouvraient le tiroir JSON au lieu de présenter les constats/checkpoints dans le parcours.
   - `#fg-open-rec` (ligne 674) : ouvrait le tiroir JSON.
2. **Manque d'édition contextuelle en place** :
   - Collaborateurs non éditables individuellement (mandats/responsabilités).
   - Workflows affichés en cartes statiques sans éditeur d'étapes ni formulaire d'opération lié au workflow.
   - Espace Fondateur sans formulaire d'instruction/retour/checkpoint intégré dans la vue Campagnes.

## Correction V14 appliquée
- Création de `frontend_v12/presentation.js` : couche de présentation métier typée, zéro `JSON.stringify` dans les parcours ordinaires, zéro `openDrawer()` automatique.
- Preuves techniques (`Voir la preuve`, `Examiner le contrat`, `Afficher les détails techniques`) accessibles exclusivement sur action explicite.
