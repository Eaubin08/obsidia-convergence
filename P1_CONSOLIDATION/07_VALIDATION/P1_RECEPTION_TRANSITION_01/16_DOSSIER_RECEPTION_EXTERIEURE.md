# Dossier de réception contradictoire extérieure (LOT R06)

**Aucun tiers n'a encore effectué de relecture indépendante.** Ce dossier consolide les garanties et précise chaque intervention extérieure attendue.

## 1. Classification consolidée des garanties

| Catégorie | Éléments |
|---|---|
| **Démontrées (modèles / réception automatisée)** | F01, F03, F04, F05 + conformité finie Lean (`QUOTAS_ET_RETOUR.lean`, 243 + 64 cas) |
| **Éprouvées en laboratoire** | 37 garanties (`G01` à `G37`), dont `G27`–`G37` rejouées en Q02 et par AGY (35/35), plus 3 essais différentiels R02 (`exiger_separee=True`, `Service.fermer()`, `TasksMax=96`) |
| **Conditionnelles** | Confinement Obsidure (noyau WSL2 partagé : candidats inconnus refusés hors VM dédiée) ; arrêt brutal `SIGKILL` (places de session conservées jusqu'à 15 min) ; `NON_SEPAREE` (refusé pour candidat inconnu via `exiger_separee=True`) |
| **Non établies** | Raffinement formel complet modèle ↔ Python ; image complète disque sans témoin extérieur ; écoute TLS sur réseau réel multi-machines |
| **Dépendantes d'une intervention extérieure** | Relecture sécurité indépendante (Q01), témoin C26 sur machine physiquement et administrativement distincte, vérificateur C132 indépendant, relecture Lean, essai d'installation par une autre personne |
| **Dépendantes d'un acte fondateur** | Publication Git, identité civile/émetteur, reconnaissance racine candidate, reconnaissance témoin C26, reconnaissance vérificateur C132, ratification V0.3, choix confinement exploitation, périmètre du pilote |

## 2. Interventions extérieures requises

| Intervention | Qui | Sur quoi | Outil / Commande | Critère de réussite | Reçu |
|---|---|---|---|---|---|
| Relecture sécurité (Q01) | Examinateur indépendant | Copie du commit candidat | `pytest` + contre-épreuves `25_DOSSIER_EXAMINATEUR_INDEPENDANT.md` | Aucun contournement non documenté | Tableau signé + sorties |
| Témoin C26 | Tiers sur autre machine | `p1_temoin_portable_v1.py` | `11_PROTOCOLE_C26_MACHINE_EXTERNE.md` (essais 1 à 10) | Essai 3 (`ROLLBACK_SUSPECTE`) refusé | Sorties JSON + attestation d'indépendance |
| Vérificateur C132 | Tiers reconnu | Commit publié + `admin verifier` | `12_PROTOCOLE_C132_VERIFICATEUR.md` | Contre-épreuves HOLD + attestation fraîche signée | Verdict `measurement-review` + SHA-256 |
| Relecture formelle | Spécialiste Lean | `PREUVES/*.lean` vs Python | `lean +leanprover/lean4:v4.36.0` | Avis écrit sur portée et écarts | Rapport signé |
| Essai de transmission | Autre exploitant | Paquet `P1.zip` + guides | `14_PROCEDURE_INSTALLATION_RUNTIME.md` | Installation et cycle complet sans aide | Checklist `17_GUIDE_TRANSMISSION.md` |
