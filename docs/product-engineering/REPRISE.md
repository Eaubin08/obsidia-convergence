# Reprendre le chantier P1 (état au 18 décembre 2026)

## Où est le travail
- Worktree : `C:\Users\User\obsidia-p1-product-engineering` — branche `p1-product-engineering` (aucun envoi vers GitHub, aucune fusion dans `main`).
- Sauvegardes de la branche : fichiers `*.bundle` dans `C:\Users\User\ObsidiaP1Backups\` (restauration : `git clone <fichier>.bundle` puis `git checkout p1-product-engineering`).
- Frontend : `assembly/g1_g2_runtime_v1/apps/p1_governance_console/frontend_product/` (React, TypeScript, Vite).
- Serveur : `.../p1_governance_console/backend/` (FastAPI). Adaptateurs vers les modules natifs : `.../adapters/`.

## Lancer le produit
```powershell
& "C:\Users\User\obsidia-p1-product-engineering\assembly\g1_g2_runtime_v1\apps\p1_governance_console\scripts\START_P1_PRODUCT.ps1" -Restart
```
Ouvrir **http://localhost:8413/product/** (avec `localhost`, pas `127.0.0.1` : l'adresse de retour Google est `localhost`).
Le script reconstruit le frontend (`npm run build`) puis démarre le serveur sur 127.0.0.1:8413 ; l'identifiant du processus est dans `data/product_console.pid`.

## Deux espaces séparés
Client et Fondateur ont chacun leur organisation (Fondateur : « Obsidia », vierge), leurs processus, leurs missions et leurs connexions (GitHub, Gmail). Le serveur reçoit l'espace par l'en-tête `X-Obsidia-Environment`. Cet en-tête organise les données ; **ce n'est pas une frontière de sécurité** (le serveur n'écoute que sur la boucle locale).

## Tests
```powershell
cd ...\p1_governance_console
python -m pytest tests/test_p1_governance_console.py tests/test_workflow_run_v16.py tests/test_gmail_connector_v16.py tests/test_cli_obsidia_p1.py -q
```
Parcours navigateur (base temporaire isolée, ports 8430 et 8445, jamais la base de travail) : voir `tests/product_frontend_e2e_v16.cjs` (création) puis `tests/product_resume_e2e_v16.cjs` (après redémarrage du serveur sur la même base). Le script officiel `START_PRODUCT_LABS.ps1` utilise le port 8414 ; s'il est occupé, reproduire ses étapes sur d'autres ports avec `OBSIDIA_P1_CONFIG` pointant vers une base temporaire.

## Terminal
`cli/obsidia.cmd` : `sante`, `etat`, `connexions`, `organisation`, `processus liste|lancer`, `github depots`, `gmail messages`, `noyau`, `demande`, `preuves racine` (voir `cli/README.md`). Même API, aucun pouvoir en plus ; refuse tout serveur non local.

## Sauvegarde des données du produit
Page **Sécurité** : télécharger / restaurer. Le fichier contient organisations, personnes, processus, missions, délégations, historiques de lancement ; jamais de secret, de jeton ni d'état de connexion (GitHub, Gmail à reconnecter sur une autre machine).

## Invariants
`KX108_ONLY=TRUE` · `FRONTEND_AUTHORITY=NONE` · `KX108_AUTHORITY=UNCHANGED` · `SIGMA_AUTHORITY=CONSULTATIVE_ONLY` · `CONSTITUTION_MUTATION=FALSE` · `NO_CLIENT_REAL_EFFECT=TRUE` · `FREEZE=HOLD` · `RELEASE=HOLD` · `VOIE_B=HOLD`.

## Ce qui reste ouvert
- Aucun ALLOW réel possible : le noyau répond HOLD (« exécution non libérée »). C'est la réalité du noyau assemblé, non un défaut d'interface.
- Mandats : seuls des candidats sont préparés ; ni activation ni révocation (contrats gouvernés séparés).
- `check_patch_candidate` (BUILD09) n'est pas exposé : il lit des fichiers sur disque.
- Le dépôt GitHub public `obsidia-convergence` contient, sur certaines branches, les sources du noyau K1 : décision de visibilité à prendre par le propriétaire.
- Gmail : client Google en mode test (réautorisation possible tous les 7 jours).
