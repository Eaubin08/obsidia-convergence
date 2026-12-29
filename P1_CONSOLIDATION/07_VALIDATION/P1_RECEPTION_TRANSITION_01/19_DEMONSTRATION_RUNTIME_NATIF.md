# Démonstration autonome sur le runtime natif (LOT R07)

Toutes les sorties ci-dessous ont été observées directement sur le runtime natif `assembly/g1_g2_runtime_v1` (aucune simulation parallèle, `OBSIDIA_PILOT_MODE = READ_AND_PROPOSE`, `KX108_ONLY = TRUE`).

## 1. Vérification matérielle et logicielle de la machine

```powershell
powershell -ExecutionPolicy Bypass -File P1_CONSOLIDATION/07_VALIDATION/P1_RECEPTION_TRANSITION_01/13_DIAGNOSTIC_MACHINE.ps1 -Role Complet
```
Sortie observée (`DESKTOP-Q5MD7J7`, 2026-12-29T21:10:32Z) :
- `python_version`: `3.13.3` (`python_ok`: `true`)
- `cryptography_ok`: `true`, `git_ok`: `true`, `wsl_systemd_ok`: `true`, `outils_confinement_wsl`: `true`
- `compatible_temoin`: `true`, `compatible_runtime_base`: `true`, `compatible_bac_a_sable`: `true`
- `memoire_libre_mo`: `3234.7`, `disque_libre_go`: `130.68`

## 2. État de la base et intégrité du service natif

```powershell
python .\obsidia_p1_cli_v1.py fonctions maintenance etat
```
Sortie observée :
- `schema_de_la_base`: `1`, `schema_du_runtime`: `2`, `integre`: `true`, `historique_protege`: `true`
- `organisations`: `1`, `compteur`: `20`, `tete`: `24dfb4fb1fb770ca9953d2d62b2d8579fc79958ccecceeb9491525b92f8434c0`
- `restauration`: `null`

## 3. Catalogue métier natif (lecture & propositions)

```powershell
python .\obsidia_p1_cli_v1.py fonctions metiers catalogue
```
Premier domaine observé : `E01_obsidia_org` (« Organisation Obsidia (pilote lecture & propositions) », `version: 1.0.0`, opération `OBSERVER_CHANTIERS`, mandat `mandat:e01:lecture_seule`, contraintes `lecture_seule_stricte`).

## 4. Capacité de construction confinée et gouvernée (Obsidure)

Vérifiée par `tests/integration/test_p1_reception_transition01_v1.py` :
- Candidat inconnu avec cas `NON_SEPAREE` (`exiger_separee=True`) -> refusé (`QUALIFICATION_LIMITEE_NON_SEPAREE`).
- Candidat inconnu avec cas `SEPAREE` -> `ALL_PASS`, `observation_separee_uniquement: true`.
- Limite `TasksMax=96` éprouvée en charge faible et bornée.
- Arrêt propre du service (`Service.fermer()`) libérant les places de session sans perte de journal ni atteinte aux autres instances.
