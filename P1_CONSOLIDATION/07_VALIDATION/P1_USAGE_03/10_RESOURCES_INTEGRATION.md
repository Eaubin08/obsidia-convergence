# LOT U24 — RESOURCES ET RAISONNEMENT SUR LES MOYENS

## 1. Sources natives mobilisées

- `assembly/g1_g2_runtime_v1/obsidia_p1_resources_v1.py` : `fenetres`, `placer`, `conflits`.

## 2. Comportement vérifié

- **Placement nominal (Parcours A)** : avec `missions`, `tasks`, `dependencies` et `resource_observations` mesurées, `RES.placer(org_res, besoins_res, at)` produit un plan candidat `etat == "PROPOSE"` avec calcul de `plan_sha256` et `borne_inferieure_h`.
- **Refus natif sur capacité insuffisante (Parcours G)** : une demande dépassant la capacité observée (`5.0 > 2.0`) produit un refus explicite contenant `BESOIN_SUPERIEUR_A_LA_CAPACITE`.

## 3. Limites et invariants

- `RESOURCE_ALLOCATION_AUTHORITY = NONE`.
- `Resources` reste strictement consultatif : il propose un placement ou signale un conflit/refus sans jamais allouer, déplacer ou arrêter un processus réel.
