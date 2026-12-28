# BUILD05 ? commandes du CLI administratif local

Aide : `python .\assembly\g1_g2_runtime_v1\obsidia_product_admin_cli_v1.py --help`

Forme : `python .\assembly\g1_g2_runtime_v1\obsidia_product_admin_cli_v1.py <commande> --input .\P1_CONSOLIDATION\07_VALIDATION\P1_PRODUCT_BUILD05\BUILD05_DEMO_INPUT.json --at 2026-12-15T10:00:00Z --format json`

Commandes prises en charge : `overview`, `completeness`, `structure`, `units`, `actors`, `actor`, `roles`, `assignments`, `responsibilities`, `resources`, `missions`, `mission`, `tasks`, `delegations`, `dependencies`, `impacts`, `project-change`, `compare`, `eligibility`, `review`, `explain`, `evidence`, `replay`, `export`.

Filtres : `--organization`, `--actor`, `--unit`, `--mission`, `--resource`. Les transformations sont uniquement des projections d?clar?es (`--transition`); les demandes `review` restent des dossiers candidats. `export` demande un chemin explicite avec `--output` et refuse un fichier existant.

Parcours complet sous PowerShell : ` .\RUN_P1_ADMIN_DEMO.ps1 ` depuis la racine du d?p?t. Le script appelle r?ellement le CLI 20 fois en sous-processus et produit les journaux observ?s.

Codes de sortie : 0 succ?s documentaire; 2 erreur technique/contrat/param?tre; 3 refus fonctionnel ou incoh?rence. Aucun r?seau, chargement de code depuis les donn?es, ?criture registre, permission ou ex?cution.
