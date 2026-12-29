# Réception de portabilité D03 (fixe)

- **État sur le fixe (`C:\Users\Aubin\P1_DEPLOYMENT_01_RUNTIME`)** : archive `P1_runtime_b54acc7.zip` (`0245c444db97816fd37455ea6d450baf169cb1875724f4c56cb314187caa3ae8`, `2 764` fichiers, version `p1-b54acc7b2872`, commit `b54acc7b2872d4a8f3b91a8594b8f0a799e60fc7`) installée et vérifiée **`CONFORME`**.
- **Travail restant** : exécuter les 3 suites de `13_REJEU_PORTABILITE.ps1` (`test_p1_reception_transition01_v1.py`, `test_p1_qualification02_transport_v1.py`, `test_p1_qualification02_restauration_v1.py`) sur le fixe **sans injecter les tests dans `C:\Users\Aubin\P1_DEPLOYMENT_01_RUNTIME`** (ce qui invaliderait son manifeste) et **sans modifier WSL, les services système ni le pare-feu**.
- **Procédure** : exécuter `10_REJEU_PORTABILITE_FIXE.ps1` sur le fixe ; rapatrier `Downloads\P1_D03_RETOUR_FIXE.zip`.
- **Statut** : `PRET_ATTENTE_EXECUTION_FIXE` (D03 n'est pas déclaré entièrement terminé avant réception effective du retour du fixe).
