# PARCOURS FONDATEUR & VALIDATION NAVIGATEUR V14

## Espace Fondateur (`V14_FOUNDER_USER_JOURNEYS`)
- **CAS D — Fondateur** : ouverture d'un chantier dans `Campagnes & Machines`, préparation d'instruction candidate via `/api/gateway/prepare` (`Instruction préparée (non transmise)`), import de retour (`RAW_TEXT_PRESERVED`), consultation de preuve à la demande.

## Validation Navigateur (`V14_BROWSER_VALIDATION_REPORT`)
- **Commande exécutée** : `START_P1_CONSOLE.ps1 -Restart` + `playwright_v14_check.py 8410`
- **Résultat** : **`PLAYWRIGHT_V14_OK: Cases A-E verified, 0 errors`**
- **Captures avant V14** : `docs/screenshots_v12/`
- **Captures après V14** : `docs/screenshots_v14/` (`caseA_gmail.png`, `caseB_workflow.png`, `caseC_organisation.png`, `caseD_founder.png`, `caseE_optimize.png`)
