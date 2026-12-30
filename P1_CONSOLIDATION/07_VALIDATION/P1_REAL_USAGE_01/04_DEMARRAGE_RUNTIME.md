# M01 — DÉMARRAGE RÉEL DU PRODUIT

1. Dossier : `C:\Users\User\OBSIDIA_CONSOLIDATION_P1_TMP\assembly\g1_g2_runtime_v1`
2. Vérification des opérations exposées :
   ```powershell
   python obsidia_p1_cli_v1.py fonctions service operations
   ```
   Expose désormais `besoin.soumettre`, `resultat.enregistrer`, `resultat.lire` et `resultat.lister` grâce au raccordement de `obsidia_p1_canonical_runtime_v1` dans `scripts/obsidia_p1_service_cli_v1.py`.
3. Aucun serveur concurrent ni interface graphique supplémentaire créé.
