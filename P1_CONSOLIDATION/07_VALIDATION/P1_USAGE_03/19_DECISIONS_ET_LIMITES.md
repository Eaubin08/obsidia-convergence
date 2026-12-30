# LOT U30 — DÉCISIONS ET LIMITES

## 1. Décisions techniques retenues

1. **Réunification sans moteur parallèle** : ajout de `assembly/g1_g2_runtime_v1/obsidia_p1_unified_chains_v1.py` qui importe et chaîne les organes natifs existants (`obsidia_domain_translator_v0`, `obsidia_udip_contract_v1`, `obsidia_udip_packs_v1`, `obsidia_udip_composition_v1`, `obsidia_p1_resources_v1`, `obsidia_product_structural_optimization_v1`, `obsidia_p1_engineering_projects_v1`, `codex3_convergence`).
2. **Correction de contrat `Resources`** : lecture de `etat` (`PROPOSE`/`REFUSE`) retourné par `obsidia_p1_resources_v1.placer` et inclusion de `missions` / `mission_ref` dans les jeux de données de test.
3. **Correction de syntaxe du cas Parcours D** : fermeture du crochet dans l'expression passée à `verifier_equilibre_ressources`.

## 2. Limites conservées et documentées

- **Autorité d'exécution nulle** : toutes les chaînes retournent `execution_authorized = False` et `decision_authority = "KX108_ONLY"`.
- **Confinement WSL** : les réserves documentées lors de `DEPLOYMENT-02` sur `DESKTOP-SDOG0EL` (`WSL_SYSTEMCTL_DISPONIBLE = FALSE`) demeurent inchangées ; aucune modification WSL n'a été effectuée.
- **Périmètre pilote** : `PILOT_SCOPE = READ_AND_PROPOSE`.
- **Souveraineté** : `RELEASE = HOLD`, `VOIE_B = HOLD`, `ECOM = HOLD`, `C26_QUALIFIEE = FALSE`.
