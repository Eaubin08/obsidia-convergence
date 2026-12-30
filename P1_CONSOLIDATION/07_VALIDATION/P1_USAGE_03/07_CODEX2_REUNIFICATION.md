# LOT U21 — RÉUNIFICATION DU CODEX 2

## 1. Sources natives mobilisées

- `assembly/g1_g2_runtime_v1/obsidia_udip_contract_v1.py` : `translate_udip_operation`, `canonical_sha256`.
- `assembly/g1_g2_runtime_v1/obsidia_udip_packs_v1.py` : `PACK_E01_OBSIDIA`.
- `assembly/g1_g2_runtime_v1/obsidia_udip_composition_v1.py` : `compose_constraints`.

## 2. Raccordement effectif

- Le Codex 2 reçoit la sortie canonique du Codex 1 et l'empreinte `canonical_sha256(c1)` dans `resolved_proofs` pour produire l'opération UDIP (`PROPOSER_RACCORD` en `READ_AND_PROPOSE`).
- `compose_constraints` compose des contraintes multi-domaines (`d1`, `d2`) et détecte nativement les contradictions (`contradictoire` non vide en cas de conflit sur un même `id`/`scope` avec valeurs distinctes).

## 3. Limites et invariants

- Aucun passage automatique vers l'exécution : `execution_authorized = False`.
- Les contradictions ne sont jamais masquées ni résolues de force.
