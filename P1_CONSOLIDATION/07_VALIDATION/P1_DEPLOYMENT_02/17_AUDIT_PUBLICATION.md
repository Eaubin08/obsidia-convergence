# Audit de publication Git (LOT 07)

- **Clés privées / DPAPI / jetons / secrets** : **AUCUN** dans `P1_CONSOLIDATION/07_VALIDATION/P1_DEPLOYMENT_02/` (contrôle vérifié ; les 18 preuves publiques dans `Downloads` ont `has_priv=False`).
- **Bases de données et sauvegardes sensibles** : **NON INCLUSES** (`PHYSIQUE_LAB/service/service.db`, `ROLLBACK_LAB/service/service.db`, `SAUVEGARDE_COMPTEUR_0`, `SAUVEGARDE_COMPTEUR_2` restent exclusivement locales).
- **Paquet runtime protégé (`P1_runtime_b54acc7.zip`)** : **NON INCLUS** dans Git (contient des sources du noyau).
- **Sources du noyau (`imports/`) et `main`** : **INCHANGÉS**.
