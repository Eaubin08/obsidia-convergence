# P1 — Noyau : travaux annoncés confrontés aux acquisitions réelles

Date : 24/12/2026. Rien n'est reconstruit dans le noyau ; les anciennes feuilles de route ne sont pas prises pour une preuve d'absence ; chaque annonce est confrontée au code et aux commits réels.

## Travaux annoncés

### N1 — Consolidation dans un runtime candidat réel (contrats de phase, relecture C132, routage POST, autorité commune de mutation et de récupération)

- **Acquis réels** : Consolidation P1 du 22/12 (commit 876c23c) : journal d'intention C2, fermeture KX108 PRE/POST, POST signé, identités machine RSA, amorçage administrateur fondateur, sans modifier KX108, Sigma ni Obsidure ; runtime de 56 fichiers à empreintes vérifiées ; qualification S34 sur ce runtime (D5 63, D6 16, D7 30, monde réel G4O 17).
- **Garanties existantes** : PRE canonique authentique exigé avant toute mutation (C2_SHARED_RESERVATION_REFUSED sinon) ; rollback natif refusé sans décision POST valide (quarantaine fermée) ; PRE ALLOW exige des mesures C132 indépendantes ; sans elles HOLD/RULELESS_VOTE_CANNOT_AUTHORIZE
- **Écart réel** : Le runtime consolidé est un runtime de LABORATOIRE ; aucun déploiement en production (hors périmètre). Les contrats de phase, la relecture C132 indépendante et l'autorité commune de récupération en production restent à la décision humaine et à l'infrastructure externe (mesures C132).
- **Dépendance de P1** : FORTE : P1 la consomme telle quelle
- **Action** : aucune (ne rien reconstruire)

### N2 — Réconciliation terminale autonome après redémarrage

- **Acquis réels** : La réconciliation terminale négative et la reprise du WAL K1 existent et sont qualifiées : `_reconcile_c2_negative_terminal_wal` (état RECONCILED/HOLD) et `_recover_c2_k1_wal_before_apply` dans obsidia_governed_apply_v0.py (lignes ~820-860, appel ligne 895) ; qualifications D6/D7 `K1_WAL_RECOVERED`.
- **Garanties existantes** : la récupération passe uniquement par le chemin authentifié de K1 ; tout non résolu donne HOLD ; dossier WAL symlink ou jonction refusé (C2_K1_WAL_DIRECTORY_UNSAFE)
- **Écart réel** : Précision importante : la récupération est exécutée AVANT LE PROCHAIN apply (appel à la ligne 895), pas par un processus qui se réveille seul au redémarrage. Ce qui manque est donc un DÉCLENCHEUR autonome, non la réconciliation elle-même.
- **Dépendance de P1** : MOYENNE : P1 n'applique rien en réel ; la reprise de mission P1 (F13) vérifie ses propres préconditions en nouveau processus
- **Action** : aucune dans P1 ; un déclencheur de démarrage relèverait du noyau/du service writer (décision et autorisation)

### N3 — Protection des registres contre la restauration (anti-rollback)

- **Acquis réels** : Détection de restauration CÔTÉ P1 : `ancrage fraicheur` (C26) avec témoin Ed25519 ; CÔTÉ NOYAU : refus des lignes de registre invalides, jamais de réparation automatique (obsidia_governed_write_capability_v1, ligne ~216 : « le registre JSONL n'est pas un magasin anti-rollback authentifié ») ; l'état est déclaré ANTI_ROLLBACK_NOT_PROVEN par la console d'administration.
- **Garanties existantes** : lignes déjà COMMITTED conservées, réservation concurrente rejetée (DECISION_ALREADY_USED) dans un même registre ; aucun anti-rejeu global multi-registres démontré (S35-A)
- **Écart réel** : Aucun mécanisme n'empêche aujourd'hui qu'on restaure un ancien état complet de disque. D8 (12/12, déclaré par le Fondateur) : primitives de compteur TPM disponibles, aucun emplacement défini, autorisation propriétaire absente. Voir P1_C26_ASSURANCE_MODELS_FR.md.
- **Dépendance de P1** : FORTE pour l'assurance de fraîcheur ; limite assumée et affichée
- **Action** : décision du Fondateur (modèle d'assurance) avant toute construction ; rien d'installé

### N4 — Confinement complet

- **Acquis réels** : Confinement structurel des chemins (relative_to sur chemins résolus : obsidia_batch_execution, obsidia_content_apply, obsidia_governed_apply, obsidia_bounded_mission_v0) ; unité de travail Git isolée (worktree) pour les missions bornées ; confinement Linux par espaces de noms + prlimit sous WSL (obsidia_translation_composition_v1.qualify_wsl_gdb_strace_lab_profile), réutilisé dans P1 pour les tests de candidats.
- **Garanties existantes** : refus des cibles protégées, hors dépôt, symlinks et jonctions ; aucune application de candidat : check-only (git apply --check)
- **Écart réel** : Pas de confinement Windows natif (jeton restreint, objet Job, AppContainer) ; le writer isolé OS n'est qu'un contrat préparatoire (OS_ISOLATION_PRECONDITIONS=NOT_MET). Détail : P1_OBSIDURE_CONFINEMENT_FR.md.
- **Dépendance de P1** : FORTE pour tout candidat exécuté
- **Action** : limites documentées ; exécution de candidat refusée sans confinement par défaut

### N5 — Raccordement Writer V1

- **Acquis réels** : obsidia_governed_writer_v1 : « contrat préparatoire du writer Windows isolé » (aucun service OS installé, aucun canal IPC actif, aucun secret provisionné) ; obsidia_governed_write_capability_v1 ; la zone `admin writer` produit des PLANS (preflight, isolation-candidate, account-plan, deploy-plan, ipc-plan, acl-verify, restore-plan).
- **Garanties existantes** : la CLI d'administration n'invoque jamais le writer gouverné (limite d'autorité documentée) ; séquence transactionnelle bornée validée en logique, sans prétendre prouver l'isolation par ACL Windows
- **Écart réel** : Le writer réel (compte OS distinct, ACL, IPC authentifié) n'est ni installé ni raccordé : c'est une décision d'autorisation et une opération sur le système Windows, hors périmètre.
- **Dépendance de P1** : NULLE pour les fonctions P1 actuelles (aucun effet réel client : NO_CLIENT_REAL_EFFECT = TRUE)
- **Action** : aucune ; décision humaine requise avant tout déploiement

## Dépendances réelles de P1 envers le noyau et leurs garanties

| Garantie du noyau | Utilisée par | Preuve |
|---|---|---|
| KX108 seule autorité de décision (KX108_ONLY) | toutes les fonctions P1 (drapeaux decision_authority dans les sorties) | drapeaux d'autorité des sorties JSON ; invariants testés |
| HOLD par défaut ; exécution réelle non libérée | gouvernance execute ; build ; apply | obsidia_governance_cli_v1 execute → G1_G2_EXECUTION_NOT_RELEASED (vérifié le 24/12) |
| PRE canonique authentique avant mutation | chaîne build/apply (hors fonctions P1 de laboratoire) | C2_SHARED_RESERVATION_REFUSED (obsidia_governed_apply_v0:1145,1190) ; G4O réel 17/17 |
| Rollback natif refusé sans décision POST valide ; quarantaine fermée | qualification G4E/G4H/G4I équivalents | test_g4o_on_s34_world.py ; test_effective_restoration_is_distinct_from_quarantine |
| Récupération du WAL K1 authentifiée avant l'apply suivant | reprise après faute | _recover_c2_k1_wal_before_apply ; D6/D7 K1_WAL_RECOVERED |
| Décisions PRE/POST authentifiées (HMAC K1, clé du Fondateur jamais exportée) | fondateur k1-etat ; binder | K1_FOUNDER_REPLAY = PASS (déclaré par le Fondateur, 24/12) |
| Sigma consultatif | admin sigma ; gouvernance sigma-* | SIGMA_AUTHORITY = CONSULTATIVE_ONLY |
| Obsidure : exécuteur natif en mémoire, patch check-only | projet preparer | BUILD09 ; tests F9 ; applied = faux dans toutes les sorties |

## Synthèse
- Déjà acquis : N1 (en laboratoire) ; N2 (réconciliation et reprise WAL ; déclencheur au prochain apply)
- Partiellement acquis : N4 (confinement structurel + espaces de noms Linux)
- Non acquis et hors de P1 : N3 anti-rollback (décision du Fondateur d'abord) ; N5 writer réel (autorisation et système Windows)
- Aucune construction n'a été faite dans le noyau. KX108_AUTHORITY = UNCHANGED.
