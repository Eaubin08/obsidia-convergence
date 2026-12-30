# LOT U25 — GOUVERNANCE UNIVERSELLE

## 1. Chaîne complète vérifiée (Parcours A & D)

1. **Codex 1** (`canonicalize_product_request`) : formalise la demande.
2. **Codex 2 / UDIP** (`translate_udip_operation` avec `PACK_E01_OBSIDIA`) : produit l'opération gouvernée en portée `READ_AND_PROPOSE`.
3. **Resources** (`placer`) : vérifie les fenêtres et la faisabilité sans autorité d'allocation.
4. **Codex 3** (`get_codex3_capability_registry`) : expose le registre des capacités.
5. **Service** (`mission.creer`, `mission.avancer`, `approbation.lire`, `approbation.decider`) : applique les contrôles de mandat et droits (`DROIT_ABSENT:APPROUVER` si acteur non habilité).

## 2. Invariants souverains

- `KX108_ONLY = TRUE`
- `KX108_MUTATION = FALSE`
- `RELEASE = HOLD`
- `VOIE_B = HOLD`
- `ECOM = HOLD`
