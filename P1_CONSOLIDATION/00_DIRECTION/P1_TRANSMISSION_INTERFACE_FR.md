# P1 — Dossier unique de transmission au chantier interface

Dossier UNIQUE de transmission au chantier interface : permet à un autre agent de raccorder l'interface au produit natif P1 sans réimplémenter sa logique métier.

## 1. Références Git

- Dépôt canonique : `C:\Users\User\obsidia-convergence`
- **Référence de clôture** : `f68677980b586e49cae798db3acf86da6f7d24d5` (tag `p1-cloture-socle-natif-20261224`, promu dans `main` par le Fondateur).
- Étapes précédentes : `3fc0a88` = p1-achevement-fonctionnel-20261224 ; `3fb3dcc` = p1-coherence-canonique-20261224 ; `163c82d` = p1-skips-closed-20261224.
- Cette passe : tag p1-transmission-exploitation-20261224 (résoudre le commit par `git rev-parse p1-transmission-exploitation-20261224^{commit}` ; la sauvegarde est ObsidiaP1Backups\consolidation_20261222\p1-transmission-exploitation-20261224.bundle).
- `origin/main` : inchangé (8215e4d…) : rien n'a été poussé.
- Obtenir un dossier de lecture : `git -C C:\Users\User\obsidia-convergence worktree add --detach C:\Users\User\OBSIDIA_P1_INTERFACE_REF p1-cloture-socle-natif-20261224   (ne rien modifier dans ce dossier ; ne pas toucher aux autres worktrees)`.

## 2. Chemins exacts
- **point_d_entree_unique** : `assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py`
- **runtime** : `assembly\g1_g2_runtime_v1`
- **console_et_serveur** : `assembly\g1_g2_runtime_v1\apps\p1_governance_console`
- **serveur** : assembly\g1_g2_runtime_v1\apps\p1_governance_console\backend\server.py (application : backend\api.py)
- **reference_json** : `assembly\g1_g2_runtime_v1\apps\p1_governance_console\reference`
- **documents_canoniques** : `P1_CONSOLIDATION\00_DIRECTION`
- **scripts_de_demarrage** : assembly\g1_g2_runtime_v1\apps\p1_governance_console\scripts (START_P1_CONSOLE.ps1, STOP_P1_CONSOLE.ps1, CHECK_P1_CONSOLE.ps1, START_P1_PRODUCT.ps1)
- **sauvegardes** : `C:\Users\User\ObsidiaP1Backups\consolidation_20261222 (ne jamais supprimer)`

## 3. Environnement observé
- systeme : Windows 11 Pro
- python : 3.13.3
- fastapi_uvicorn : ['0.115.14', '0.46.0']
- wsl : Ubuntu (nécessaire seulement pour exécuter des tests de candidats en confinement)

## 4. Démarrage
- **cli** : python assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py <zone> <commande> [options]  ·  `zones` liste les zones, `commandes` les commandes, `demo [--pause]` la démonstration
- **serveur_local** : cd assembly\g1_g2_runtime_v1\apps ; python p1_governance_console\backend\server.py --host 127.0.0.1 --port 8410   (port d'essai utilisé le 24/12 : 8499) ; arrêt : arrêter le processus que VOUS avez lancé (ou STOP_P1_CONSOLE.ps1)
- **isolation_pour_les_essais** : LOCALAPPDATA et APPDATA vers un dossier vide, variables OBSIDIA_* retirées, PYTHONUTF8=1, PYTHONDONTWRITEBYTECODE=1 (voir P1_FINAL_QUALIFICATION_PROCEDURE_FR.md §2)
- **sondage_reproductible_des_routes** : python -c "import urllib.request,json;b='http://127.0.0.1:8499';s=json.loads(urllib.request.urlopen(b+'/openapi.json').read());print(sorted(f'{m.upper()} {p}' for p,v in s['paths'].items() for m in v if m=='get' and '{' not in p))"  puis appeler UNIQUEMENT ces GET, en excluant les chemins contenant oauth, gmail, github, mcp, api-client, provider, connect, secret, terminal, agents/, orchestr, execute, run, start, stop ; ne JAMAIS appeler POST, PUT, PATCH ni DELETE

## 5. Préconditions
- Lire les avertissements du dossier de raccordement : inventaire statique ≠ enregistrement ≠ sondage ≠ qualification.
- Les zones natives (admin, gouvernance, organisation…) s'exécutent depuis le dossier du runtime : TOUT chemin passé en argument doit être ABSOLU (un chemin relatif donne un HOLD « fichier introuvable », vérifié le 24/12).
- Codes de sortie : 0 succès, 2 refus légitime (HOLD, REJECTED, BLOCK), 1 erreur, 3 refus d'export natif ; l'interface affiche le refus tel quel.
- La zone `produit` de la CLI exige le serveur local démarré.
- Exécuter un candidat de construction exige WSL ; sans WSL : refus. `--sans-confinement` n'accepte que du calcul pur.
- Une seule copie de 2 Go à la fois ; vérifier l'espace disque (≈99 % utilisé le 24/12).

## 6. Interdits pour l'interface
- Ne jamais réimplémenter la logique métier : appeler la CLI ou les routes.
- Ne jamais décider (FRONTEND_AUTHORITY = NONE) ni contourner un HOLD.
- Ne jamais appeler une route d'écriture ou de connecteur externe sans décision explicite de l'utilisateur.
- Ne jamais afficher « disponible » pour une route non sondée ou non qualifiée.
- Ne jamais lire, copier ou exposer la clé K1 ; ne jamais lancer le test K1.
- Ne jamais exécuter un candidat non confiné ; ne jamais présenter le confinement WSL comme complet.
- Ne pas toucher à OBSIDIA_UNIFIED ni à KX108, Sigma, Obsidure.

## 7. Limites connues
- Confinement des candidats PARTIEL (P1_OBSIDURE_CONFINEMENT_FR.md).
- Anti-rollback NON prouvé ; client de témoin non construit ; indépendance du témoin non établie.
- Constitution non ratifiée ; identité civile non attestée ; G4Q = HOLD.
- Les 124 SKIP natifs sont des SKIP ; 16 tests historiques conservés en échec (pont documenté).
- /product et /product/ répondent 404 : l'interface produit n'est pas servie dans cet état du dépôt.
- Les routes d'écriture (109) et 28 routes à paramètre ou connecteur n'ont pas été sondées.

## 8. Index des documents (avec empreintes SHA-256)


**B. Contrat des commandes**

| Fichier | Rôle | SHA-256 |
|---|---|---|
| `P1_CONSOLIDATION\00_DIRECTION\P1_FUNCTION_REFERENCE_FR.md` | Référence lisible : 62 commandes de la zone fonctions + 8 zones natives (110 commandes) | `da62cc3d31c9c836…` |
| `P1_CONSOLIDATION\00_DIRECTION\P1_FUNCTION_REFERENCE_V1.json` | Même référence, exploitable par programme (paramètres, résultats, préconditions, erreurs, preuves, effets, limites) | `266865938662896c…` |
| `assembly\g1_g2_runtime_v1\apps\p1_governance_console\reference\P1_FUNCTION_METADATA_V1.json` | Métadonnées rédigées de la zone fonctions | `8318109bd0dd78ef…` |
| `assembly\g1_g2_runtime_v1\apps\p1_governance_console\reference\P1_ZONES_METADATA_V1.json` | Contrats rédigés des zones natives | `a0c9ea835ea7f3af…` |

**C. Dossier de raccordement : fonctionnalités, fonctions, dispositions, routes, adaptateurs**

| Fichier | Rôle | SHA-256 |
|---|---|---|
| `P1_CONSOLIDATION\00_DIRECTION\P1_INTERFACE_CONNECTION_DOSSIER_FR.md` | 15 fonctionnalités, 27 fonctions, 105 dispositions, 222 routes (avec niveau de preuve), 52 adaptateurs | `75aa7eef0c1246de…` |
| `P1_CONSOLIDATION\00_DIRECTION\P1_INTERFACE_CONNECTION_DOSSIER_V1.json` | Même dossier, exploitable par programme | `d3a89b1ebfbef892…` |
| `assembly\g1_g2_runtime_v1\apps\p1_governance_console\reference\P1_API_INVENTORY_V1.json` | Inventaire statique des interfaces existantes | `95cdb758d48622f5…` |
| `assembly\g1_g2_runtime_v1\apps\p1_governance_console\reference\P1_CLI_ENTRYPOINTS.json` | Les 15 fonctionnalités et leurs commandes | `95a38624a7d7944d…` |
| `assembly\g1_g2_runtime_v1\apps\p1_governance_console\reference\CAPABILITY_MATURITY_MATRIX.csv` | Les 27 fonctions : maturité, preuves, limites | `1d054a0950db41f0…` |
| `assembly\g1_g2_runtime_v1\apps\p1_governance_console\reference\P1_CLI_ACTIVATION.json` | Tests reliés à chaque fonction | `6bfad1a143b2304d…` |

**D. Sécurité, noyau et limites**

| Fichier | Rôle | SHA-256 |
|---|---|---|
| `P1_CONSOLIDATION\00_DIRECTION\P1_OBSIDURE_CONFINEMENT_FR.md` | Confinement des candidats : mécanismes, limites (PARTIEL) | `097dbd9372094f14…` |
| `P1_CONSOLIDATION\00_DIRECTION\P1_KERNEL_DEPENDENCIES_FR.md` | Noyau : travaux annoncés confrontés aux acquisitions, dépendances de P1 | `020ce5c900c57c54…` |
| `assembly\g1_g2_runtime_v1\apps\p1_governance_console\reference\P1_GUARANTEE_BRIDGE_16_V1.json` | Pont des 16 garanties historiques | `061ffe4274fb1e66…` |
| `assembly\g1_g2_runtime_v1\apps\p1_governance_console\reference\P1_HISTORICAL_QUALIFICATION_RECOVERY_V1.json` | PASS d'origine des 16 tests | `e76dd22498d2c33e…` |
| `assembly\g1_g2_runtime_v1\apps\p1_governance_console\reference\P1_REMAINING_WORK_V1.json` | Ce qui reste : construction, décision, infrastructure | `b41d8fbfd689a6a0…` |

**E. Dossiers de décision du Fondateur**

| Fichier | Rôle | SHA-256 |
|---|---|---|
| `P1_CONSOLIDATION\00_DIRECTION\P1_DECISION_C22_COMMERCIAL_FR.md` | C22 : offres (trois niveaux du livre blanc, sans prix) | `17725bbe7a5ad36a…` |
| `P1_CONSOLIDATION\00_DIRECTION\P1_DECISION_C26_PORTABILITY_FR.md` | C26 : portabilité entre vos machines | `003d50e0565766ac…` |
| `P1_CONSOLIDATION\00_DIRECTION\P1_C26_ASSURANCE_MODELS_FR.md` | C26 : fiches des modèles M1 à M4 | `0ac691d48a836568…` |
| `P1_CONSOLIDATION\00_DIRECTION\P1_DECISION_IDENTITY_FR.md` | Identité : quatre notions distinctes | `9989fb8a3f08bb64…` |
| `P1_CONSOLIDATION\00_DIRECTION\P1_DECISION_RATIFICATION_PROCEDURE_FR.md` | Ratification : procédure préparée, non exécutée | `c704be85351c4cb1…` |
| `assembly\g1_g2_runtime_v1\apps\p1_governance_console\reference\P1_FOUNDER_QUALIFICATIONS_V1.json` | K1 : qualification réussie, provenance et limites | `47297c38f8931631…` |

**F. Qualification et reçu**

| Fichier | Rôle | SHA-256 |
|---|---|---|
| `P1_CONSOLIDATION\00_DIRECTION\P1_FINAL_QUALIFICATION_PROCEDURE_FR.md` | Procédure unique de qualification finale (non lancée) | `6069ccc598d59287…` |
| `P1_CONSOLIDATION\00_DIRECTION\P1_FINAL_QUALIFICATION_PROCEDURE_V1.json` | Mêmes étapes, exploitables par programme | `fd8b613d8203c462…` |
| `P1_CONSOLIDATION\00_DIRECTION\P1_FINAL_RECEIPT.json` | Reçu canonique (V13) | `e4ecd8ce3cb2cde5…` |
| `P1_CONSOLIDATION\00_DIRECTION\P1_CLI_GUIDE_FR.md` | Guide d'usage de la porte unique | `d8191274b648aa2b…` |
| `P1_CONSOLIDATION\00_DIRECTION\P1_FOUNDER_REPLAY_COMMANDS.md` | Procédure K1 (réservée au Fondateur) | `35619867ef727859…` |

**G. Phase d'achèvement opérationnel**

| Fichier | Rôle | SHA-256 |
|---|---|---|
| `P1_CONSOLIDATION\00_DIRECTION\P1_FOUNDER_DECISIONS_PROCEDURES_FR.md` | Décisions D1 à D8 : procédures concrètes | `e7658538148a9e6f…` |
| `P1_CONSOLIDATION\00_DIRECTION\P1_C26_C132_ARCHITECTURE_FR.md` | C26 et C132 distingués ; rôles portables ; procédures préparées | `eeea4688dc8f9780…` |
| `P1_CONSOLIDATION\00_DIRECTION\P1_FAULTS_RESPONSIBILITIES_FR.md` | Articles 89 à 99 : existant et absent | `1b5b47987ca72096…` |
| `P1_CONSOLIDATION\00_DIRECTION\P1_OPERATIONAL_GUARANTEES_MATRIX_FR.md` | 20 garanties opérationnelles avec preuve et limite | `664beee9c2c461a9…` |
| `P1_CONSOLIDATION\07_VALIDATION\P1_OPERATIONAL_01\MATRICE_GARANTIES_OPERATIONNELLES.json` | Même matrice, exploitable par programme | `4b3563622cb7a438…` |
| `P1_CONSOLIDATION\07_VALIDATION\P1_OPERATIONAL_01\RECU_rejeu_complet_independant.json` | Reçu du rejeu complet (78 étapes) | `396793328143d299…` |
| `P1_CONSOLIDATION\07_VALIDATION\P1_OPERATIONAL_01\RECU_cas_obsidia_lecture_seule.json` | Reçu du cas Obsidia en lecture seule | `0845fec4c9a9d58e…` |
| `assembly\g1_g2_runtime_v1\apps\p1_governance_console\reference\P1_QUALIF_CAMPAIGN_V1.json` | Scénario longitudinal fictif (rejouable) | `ce6584afbc817404…` |
| `assembly\g1_g2_runtime_v1\apps\p1_governance_console\reference\P1_OBSIDIA_CASE_V1.json` | Scénario du cas Obsidia (lecture seule) | `bdb316d51c611eaf…` |

Empreintes complètes dans `P1_TRANSMISSION_INTERFACE_V1.json`. Vérification : `python -c "import json,hashlib,pathlib;d=json.loads(pathlib.Path('P1_CONSOLIDATION/00_DIRECTION/P1_TRANSMISSION_INTERFACE_V1.json').read_text(encoding='utf-8'));print([x['chemin'] for x in d['index_des_documents'] if hashlib.sha256(pathlib.Path(x['chemin'].replace('\\','/')).read_bytes()).hexdigest()!=x['sha256']])"  → liste vide attendue`

## 9. Par où commencer

1. Lire `P1_INTERFACE_CONNECTION_DOSSIER_FR.md` (ce que P1 expose et avec quel niveau de preuve).
2. Lire `P1_FUNCTION_REFERENCE_FR.md` (comment appeler chaque commande).
3. Démarrer le serveur local et rejouer le sondage des routes (§4) pour confirmer l'état.
4. Raccorder l'interface en appelant P1, sans jamais décider à sa place.

KX108_ONLY ; FREEZE, RELEASE, VOIE_B = HOLD.
