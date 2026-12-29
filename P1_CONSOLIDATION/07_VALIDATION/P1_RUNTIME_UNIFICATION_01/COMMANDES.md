# Commandes

Depuis `assembly/g1_g2_runtime_v1`. Code 0 : fait ; 2 : refus. Aucun effet réel.

## Exploiter

```
python obsidia_p1_cli_v1.py fonctions metiers catalogue
python obsidia_p1_cli_v1.py fonctions metiers traduire BESOIN.json
python obsidia_p1_cli_v1.py fonctions --base DOSSIER metiers parcours B --relecture-fictive
python obsidia_p1_cli_v1.py fonctions pilote observer --sortie RELEVE.json
python obsidia_p1_cli_v1.py fonctions pilote lancer --releve RELEVE.json
python obsidia_p1_cli_v1.py fonctions pilote etat --json
python obsidia_p1_cli_v1.py fonctions ordonnanceur demarrer --nombre 2 --heures 8
```

Parcours : A Obsidia, B commerciale, C industrielle, D administrative, E technique. Sans `--relecture-fictive`, la mission s'arrête à la décision d'une personne. `pilote lancer` révise la mission du laboratoire : une demande d'accord en attente y devient périmée.

## Rejouer

```
python -m pytest -q -p no:cacheprovider tests/integration/test_p1_unification01_domains_v1.py
python -m pytest -q -p no:cacheprovider tests/integration/test_p1_unification01_journeys_v1.py
python -m pytest -q -p no:cacheprovider tests/integration/test_p1_udip_exploitation_02_v1.py tests/integration/test_p1_udip_a04_a10_v1.py tests/integration/test_p1_udip_b02_b09_v1.py tests/integration/test_p1_udip_exp04_composition_v1.py tests/integration/test_p1_exploitation_05_v1.py tests/integration/test_p1_exploitation_06_v1.py
```

WSL doit être démarré avant les essais de construction et de réparation : à froid, le bac à sable répond trop tard. Les suites FUNCTIONAL et voisines sont nommées dans `ESSAIS.json`.

L'état (`MATRICE_15_27.json`, `GARANTIES.json`, `ORGANES.json`, `CONTRATS.json`) se recalcule avec `obsidia_p1_unification01_state_v1.construire()` ; un essai vérifie l'égalité.
