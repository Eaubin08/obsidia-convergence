# Commandes à exécuter par le Fondateur, sur sa machine (clé K1 et enregistrement PRE locaux)

Ces commandes utilisent votre véritable magasin `%LOCALAPPDATA%\Obsidia` et votre clé K1. Elles ne copient ni n'affichent la clé. Elles ne modifient rien (lecture et revalidation).

1. Test qui revalide l'enregistrement PRE persisté `kxpre-37ca3e8f…` :
```
cd <dépôt>\assembly\g1_g2_runtime_v1
python -m pytest -q tests/integration/test_p1_admin_cli_v1.py::test_current_pre_status_revalidates_the_persisted_hold_and_build_approval -p no:cacheprovider
```
2. État PRE courant via la CLI P1 :
```
python assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py admin pre status
```
Si le test échoue sur votre machine, conservez la sortie : elle distingue enregistrement absent, clé absente et authenticité invalide.
