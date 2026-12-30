# LOT U20 — RÉUNIFICATION DU CODEX 1

## 1. Sources natives mobilisées

- `assembly/g1_g2_runtime_v1/obsidia_domain_translator_v0.py` : `canonicalize_product_request`, `translate_domain_observation`.
- `assembly/g1_g2_runtime_v1/obsidia_p1_unified_chains_v1.py` : `ApprentissageStructurelPersistant` (avec pont vers `obsidia_codex2.native_constraint_learning` lorsqu'il est présent).

## 2. Comportement vérifié

- **Canonicalisation** : toute requête produit une structure canonique exploitable par le Codex 2 (`translate_udip_operation`).
- **Abstention native** : une observation de domaine inconnu (`{"domain": "inconnu"}`) retourne `status == "HOLD"` sans inventer de résultat.
- **Apprentissage structurel persistant (Parcours F)** :
  - Premier passage sur un motif : statut `NOUVEL_ACQUIS_PERSISTE`, calcul d'empreinte et persistance.
  - Second passage sur un besoin distinct partageant le même motif : statut `REUTILISE_DEPUIS_ACQUIS` avec `provenance_originale` pointant vers le premier besoin.

## 3. Limites et invariants

- Aucune autorité décisionnelle n'est accordée au Codex 1.
- Aucun corpus historique n'est ré-entraîné.
