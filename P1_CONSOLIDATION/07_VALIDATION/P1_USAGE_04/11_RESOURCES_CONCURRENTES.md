# LOT U36 — RESOURCES ET CONTRAINTES CONCURRENTES

- Implémentée dans `planifier_resources_concurrentes` (`obsidia_p1_complex_composition_v1.py`) via `obsidia_p1_resources_v1` (`placer`, `conflits`).
- Vérifie deux plans individuellement admissibles (`PROPOSE`) mais conjointement incompatibles sur la même ressource `r1` (`conflit_detecte = True` via `RES.conflits`).
- Refuse nativement tout besoin excédant la capacité observée (`BESOIN_SUPERIEUR_A_LA_CAPACITE`).
- `allocation_authority = "NONE"` (`RESOURCE_ALLOCATION_AUTHORITY = NONE`).
