# PLAN DE RÉUNIFICATION DE BRODY PROPOSÉ PAR P1 (Livrable Principal)

## 1. Sources réelles observées (`OBSERVE_PAR_OPERATEUR`)
- Dépôt local : `C:\Users\User\OBSIDIA_X138_BRODY` (branche `obsidia/x138-native-convergence-20261215`, commit `f72f421ef3a428151978ff427e16ee8e231fae6a`).
- 20 sous-modules observés dans `brody/` (`adapters`, `agents`, `cognition`, `composition`, `context`, `core`, `graph`, `ir`, `kernel`, `learning`, `linguistic`, `math`, `memory`, `methods`, `monde`, `orchestration`, `reasoning`, `voice`, `workflow`, `world`) et rapports `_runtime_wiring_preflight` (`P43`, `P51`, `P55`).

## 2. Résultats produits par P1 (`PRODUIT_PAR_P1`)
- **Formalisation** : `PRODUCT_REQUEST_CANDIDATE` (`brody-reunif-01`).
- **Graphe métier `brody:reunif:01`** : `OBS_BRODY -> CARTO_CAPACITES -> RELATIONS_REUNIF -> OPT_SCENARIOS -> PLAN_RESOURCES -> PROP_GOUVERNANCE`, avec branche indépendante `SEPARATION_EDUCATION` préservée (`SEPARE_NON_MELANGE`).
- **Scénarios d'optimisation** :
  1. `S1_REUTILISATION_MAX` : réutilisation maximale des modules existants.
  2. `S2_FERMETURE_CRITIQUE` : fermeture prioritaire des surfaces non raccordées (`P43`).
  3. `S3_PROGRESSIVE_SANS_PERTURBATION` : raccordement progressif en lecture seule sans interrompre les chantiers actifs.
- **Plan Resources** : `PROPOSE` (`suppositions = ["t_b"]`, `allocation_authority = NONE`).

## 3. Ordre de raccordement recommandé (`PRODUIT_PAR_P1` + `OBSERVE_PAR_OPERATEUR`)
1. Préserver `SEPARATION_EDUCATION` hors périmètre de fusion.
2. Raccorder le socle `kernel` + `ir` + `core` en lecture seule selon les cartes `P43`/`P51`.
3. Raccorder `orchestration` + `workflow` + `adapters` sans supprimer de capacités sur similarité nominale.
4. Soumettre chaque étape de raccordement à validation humaine (`KX108_ONLY = TRUE`, `RELEASE = HOLD`).
