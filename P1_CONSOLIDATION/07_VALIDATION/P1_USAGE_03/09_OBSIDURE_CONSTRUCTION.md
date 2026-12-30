# LOT U23 — OBSIDURE ET CONSTRUCTION UNIVERSELLE

## 1. Sources natives mobilisées

- `assembly/g1_g2_runtime_v1/obsidia_p1_engineering_projects_v1.py` : `run_sandbox_tests`.
- `assembly/g1_g2_runtime_v1/obsidia_p1_unified_chains_v1.py` : `executer_chaine_construction`.

## 2. Qualification substantielle exercée (Parcours C & D)

- Le candidat `verifier_equilibre_ressources(capacite_h, demandes)` calcule la charge couverte, identifie les tâches non couvertes et retourne l'admissibilité.
- Exécuté via `EP.run_sandbox_tests(..., limite_s=25, exiger_separee=True)` :
  - Statut retourné : `ALL_PASS`
  - `observation_separee_uniquement = True`
  - `execution_authorized = False`
- Dans le Parcours D, le constat d'optimisation (`TASK_BLOCKED`) alimente directement les cas de test soumis à Obsidure avant ouverture de mission dans `Service`.

## 3. Limites et invariants

- Aucun patch n'est appliqué à un dépôt réel sans autorisation souveraine.
- Aucun candidat n'est exécuté en production.
