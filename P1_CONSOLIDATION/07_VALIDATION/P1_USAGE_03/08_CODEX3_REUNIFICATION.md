# LOT U22 — RÉUNIFICATION DU CODEX 3

## 1. Sources natives mobilisées

- `apps/p1_governance_console/adapters/codex3_convergence.py` : `get_codex3_capability_registry`.
- `assembly/g1_g2_runtime_v1/obsidia_p1_client_service_v1.py` : contrôle des droits et refus natifs (`Refus`, ex. `DROIT_ABSENT:APPROUVER`).

## 2. Séparation stricte des niveaux

- **Capacité** : exposée par le registre natif du Codex 3.
- **Qualification** : vérifiée en laboratoire via Obsidure (`observation_separee_uniquement = True`) et les contrôles de droits du Service.
- **Autorisation / Application** : exclusivement réservées à `KX108` (`decision_authority = "KX108_ONLY"`, `execution_authorized = False`).

## 3. Limites et invariants

- Le Codex 3 ne devient jamais une autorité souveraine.
- Aucun `PRE ALLOW` artificiel n'est produit.
