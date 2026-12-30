# Continuité des missions et transmission (LOT U06)

- **Mécanisme** : `PiloteUsage` (`obsidia_p1_usage_pilot_v1.py`) persiste `chantier_actif`, `traductions` et `dossiers_transmission` dans `usage_state.json` (écriture atomique `.tmp` -> `replace`).
- **Dossier de transmission (`P1_USAGE_HANDOFF_V1`)** : conserve instruction originale, plan directeur, état réel, acquis, sources, checkpoint, limites, prochaine action et invariants (`envoi_automatique: false`).
- **Preuve** : `test_protection_chantier_actif_et_persistance` et `test_propositions_et_dossier_transmission_sans_application_auto` (PASS). Aucun run externe interrompu ni relancé automatiquement.
