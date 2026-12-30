# GUIDE D'UTILISATION DU FONDATEUR (Commandes réellement exécutées)

Depuis `C:\Users\User\OBSIDIA_CONSOLIDATION_P1_TMP\assembly\g1_g2_runtime_v1` :

1. **Démarrer / lister les opérations** :
   ```powershell
   python obsidia_p1_cli_v1.py fonctions service operations
   ```
2. **Soumettre un besoin** :
   ```powershell
   python obsidia_p1_cli_v1.py fonctions --base C:\Users\User\.obsidia_p1_lab service appeler besoin.soumettre --organisation org:alpha --acteur actor:ada --entree besoin.json
   ```
3. **Consulter une mission** :
   ```powershell
   python obsidia_p1_cli_v1.py fonctions --base C:\Users\User\.obsidia_p1_lab service appeler mission.lire --organisation org:alpha --acteur actor:ada --champ mission_ref=brody:reunif:01
   ```
4. **Consulter ses résultats** :
   ```powershell
   python obsidia_p1_cli_v1.py fonctions --base C:\Users\User\.obsidia_p1_lab service appeler resultat.lire --organisation org:alpha --acteur actor:ada --champ mission_ref=brody:reunif:01 --champ etape=PROP_GOUVERNANCE
   ```
5. **Consulter ses propositions / lister les résultats** :
   ```powershell
   python obsidia_p1_cli_v1.py fonctions --base C:\Users\User\.obsidia_p1_lab service appeler resultat.lister --organisation org:alpha --acteur actor:ada --champ mission_ref=brody:reunif:01
   ```
6. **Fermer proprement** : chaque commande CLI ouvre puis ferme automatiquement l'instance `Service` ; pour un démon, `svc.fermer()`.
7. **Reprendre une mission** :
   ```powershell
   python obsidia_p1_cli_v1.py fonctions --base C:\Users\User\.obsidia_p1_lab service appeler mission.reprendre --organisation org:alpha --acteur actor:ada --champ mission_ref=brody:reunif:01
   ```
8. **Soumettre un besoin complémentaire** : relancer `appeler besoin.soumettre` avec `--entree besoin_complementaire.json` sur la même `--base`.
