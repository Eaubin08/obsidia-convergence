# P1 — Dossier des décisions fondatrices : procédures concrètes

**Statut** : ce dossier transforme les dossiers déjà préparés en procédures utilisables. **Aucune décision n'est prise à votre place ; rien n'est installé, signé, ratifié ni activé.** KX108_ONLY ; K1_FOUNDER_REPLAY = PASS (déclaré par vous, non rejoué) ; FREEZE, RELEASE, VOIE_B = HOLD.

**Pour répondre** : une phrase par décision suffit (« D1 : option X, modèle M?, exploitant … »). Rien ne s'exécute avant cette phrase.

## Vue d'ensemble

| # | Décision | Dossier détaillé | Bloque |
|---|---|---|---|
| D1 | C22 — offres commerciales | `P1_DECISION_C22_COMMERCIAL_FR.md` | la commercialisation, pas la technique |
| D2 | C26 — modèle d'assurance anti-rollback | `P1_DECISION_C26_PORTABILITY_FR.md`, `P1_C26_C132_ARCHITECTURE_FR.md` | `ANTI_ROLLBACK_NOT_PROVEN` |
| D3 | C132 — vérificateur indépendant | `P1_C26_C132_ARCHITECTURE_FR.md` | les 124 SKIP natifs, tout PRE ALLOW authentique |
| D4 | Identité fondatrice | `P1_DECISION_IDENTITY_FR.md` | `G4Q = HOLD` |
| D5 | Ratification de la Constitution | `P1_DECISION_RATIFICATION_PROCEDURE_FR.md` | `CONSTITUTION_RATIFIED = FALSE` |
| D6 | Fautes, mesures et réhabilitation (articles 93 à 99) | `P1_FAULTS_RESPONSIBILITIES_FR.md` | toute mesure ou sanction |
| D7 | Confinement complet des candidats | `P1_OBSIDURE_CONFINEMENT_FR.md` | l'exécution de tout candidat arbitraire |
| D8 | Lancement de la qualification finale | `P1_FINAL_QUALIFICATION_PROCEDURE_FR.md` | la clôture de la qualification |

Ordre causal conseillé (extrait de la procédure unique des actes humains) : D2 et D5 (politique) → D4 (identité) → D3 (vérificateur) → D6 → D8. D1 et D7 sont indépendantes.

## D1 — C22 : offres commerciales

| | |
|---|---|
| **Ce qui existe** | Les trois niveaux du livre blanc (gouverner, comprendre et optimiser, construire), la matrice de 16 domaines, les métriques de valeur, les états de maturité. Offres : modèle et vérificateur (`fonctions offres modele | verifier | perimetre`). |
| **Ce qui est démontré** | Niveau 1 : gouvernance qualifiée en laboratoire (campagne longitudinale fictive, 78 étapes) ; niveau 2 : analyse et mesure comparative qualifiées en laboratoire ; niveau 3 : construction candidate testée en confinement partiel. Aucun effet réel chez un client. |
| **Ce qui reste à décider** | Segments (B2B, B2C, B2G), prix, conditions, durée, support, dates, niveau proposé en premier, allégations de gain. |

**Conséquences de chaque choix**

| Choix | Ce que cela déclenche | Ce que cela ne fait pas |
|---|---|---|
| Commencer par le niveau 1 seul | offres limitées à la gouvernance (organisation, délégations, audit) | ne promet ni optimisation chiffrée ni construction |
| Niveaux 1 et 2 | ajoute diagnostics et mesures comparables, à établir sur des parcours clients | le gain reste non démontré chez un client |
| Niveaux 1 à 3 | ajoute la construction bornée de candidats | construction réelle exclue : autorisation KX108 et confinement complet requis |
| Différer | aucune offre ; la technique continue | rien |

**Préconditions** : aucune ; la décision est commerciale. Toute promesse d'effet réel exige KX108 par opération et la levée de FREEZE/RELEASE, qui ne sont pas levés.

**Commandes exactes** (chemins ABSOLUS pour les zones natives) :

```powershell
python assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py fonctions offres modele --segment B2B --sortie C:\chemin\absolu\offres.json   # modèle à remplir (aucun prix prérempli)
python assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py fonctions offres verifier C:\chemin\absolu\offres.json   # vérifie la structure ; n'autorise rien
python assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py fonctions offres perimetre --domaine CRM   # périmètre honnête d'un domaine
```

**Preuves produites** : fichier d'offres vérifié (structure) ; aucune preuve commerciale n'est produite par P1.

**Récupération** : un fichier d'offres ne s'écrase jamais ; refaire un nouveau fichier ; aucune conséquence technique.

## D2 — C26 : modèle d'assurance anti-rollback

| | |
|---|---|
| **Ce qui existe** | Vérificateur de témoin Ed25519 (`fonctions ancrage`), contrat C26, aucun témoin enregistré ; checkpoint et revue de témoin du registre C132 (`admin c132 …`) ; témoin expérimental à deux machines historique (G592), outillage RFC 3161 (G575), déclaration TPM D8. |
| **Ce qui est démontré** | Détection de restauration sur pièces de laboratoire ; refus d'un témoin altéré ; indépendance NON démontrée ; `ANTI_ROLLBACK_NOT_PROVEN`. |
| **Ce qui reste à décider** | Modèle (M1 autre machine, M2 témoin distant, M3 TPM, M4 combinaison, ou report), exploitant et support du témoin, clé publique, fréquence d'ancrage, règle de désaccord et de rupture de chaîne. |

**Conséquences de chaque choix**

| Choix | Ce que cela déclenche | Ce que cela ne fait pas |
|---|---|---|
| M1 — témoin sur l'autre machine | construire un client local ; témoignage croisé possible | ne résiste pas à la restauration simultanée des deux machines |
| M2 — témoin distant | client réseau ; exploitant à choisir ; effet sortant à autoriser | indépendance réelle seulement si l'exploitant est un tiers |
| M3 — TPM | votre autorisation propriétaire ; choix d'un emplacement NV (modifie l'état du TPM) ; client TPM | lié à UNE machine ; le fixe n'a pas été sondé |
| M4 — combinaison | règle de quorum et d'arbitrage | plus complexe et plus long à qualifier |
| Report | `ANTI_ROLLBACK_NOT_PROVEN` conservé ; transitions qui l'exigent en HOLD | aucune garantie anti-restauration |

**Préconditions** : décision écrite du modèle ; pour M3 seulement : autorisation propriétaire du TPM ; clé publique du témoin fournie par son support.

**Commandes exactes** (chemins ABSOLUS pour les zones natives) :

```powershell
python assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py fonctions ancrage contrat   # lit le contrat C26 (lecture)
python assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py fonctions ancrage fraicheur --etat C:\abs\etat.json --temoin-courant C:\abs\declaration.json --cle-publique-b64 <CLE_PUBLIQUE_BASE64>   # après décision seulement
python assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py fonctions ancrage enregistrer --etat C:\abs\etat.json --temoin C:\abs\declaration.json --cle-publique-b64 <CLE_PUBLIQUE_BASE64>   # après décision seulement
```

**Preuves produites** : journal d'ancres de P1 (ajout seul) ; reçus de qualification Q1 à Q4 de l'architecture C26/C132.

**Récupération** : perte du témoin : acte de transfert de rôle et rupture de chaîne consignée ; remplacement matériel du TPM : ré-ancrage humain ; compromission : révocation de la clé et réexamen des ancres postérieures.

## D3 — C132 : vérificateur indépendant

| | |
|---|---|
| **Ce qui existe** | `admin verifier prepare | measurement-challenge | measurement-review | register`, `admin sigma collect`, `admin c132 checkpoint-export | witness-request | witness-review` : préparation et revue, jamais reconnaissance. |
| **Ce qui est démontré** | Mesures locales authentiques ; revue d'une attestation fournie ; `witness_recognized = false` ; les 124 parcours conditionnels restent des SKIP natifs (qualifiés par remplacement en laboratoire, jamais « levés »). |
| **Ce qui reste à décider** | Qui est reconnu comme vérificateur indépendant, selon quels critères (juridiction, conflits d'intérêts, mandat, révocation) — décision constituante 7 ; témoin C675 — décision 5. |

**Conséquences de chaque choix**

| Choix | Ce que cela déclenche | Ce que cela ne fait pas |
|---|---|---|
| Reconnaître un vérificateur tiers | ouvre la voie à des attestations fraîches et à un PRE ALLOW authentique | ne reconnaît rien à lui seul : il faut aussi la politique racine |
| Ne reconnaître personne | C132/PRE restent en HOLD | aucune autorisation réelle possible |
| Le Fondateur se déclare vérificateur | IMPOSSIBLE : l'opérateur évalué ne peut pas être vérificateur indépendant | — |

**Préconditions** : politique constituante adoptée (D5) ; un tiers distinct ; défi frais ; contexte PRE prêt.

**Commandes exactes** (chemins ABSOLUS pour les zones natives) :

```powershell
python assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py admin verifier measurement-challenge --help   # lire les paramètres avant tout usage
python assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py admin c132 witness-request --help
```

**Preuves produites** : attestation signée du vérificateur, mandat, indépendance, période, révocation (produites par le TIERS, jamais par P1).

**Récupération** : attestation expirée ou révoquée : retour à HOLD ; aucune autorisation n'est conservée.

## D4 — Identité fondatrice

| | |
|---|---|
| **Ce qui existe** | Possession cryptographique locale établie (K1 PASS déclaré ; acte D10-D12 signé) ; politique racine G4Q à l'état de candidat. |
| **Ce qui est démontré** | Signatures valides ; `root_recognized = false` ; identité civile non attestée ; admission G4Q = HOLD. |
| **Ce qui reste à décider** | Émetteur civil à reconnaître et périmètre de reconnaissance ; ou différer. |

**Conséquences de chaque choix**

| Choix | Ce que cela déclenche | Ce que cela ne fait pas |
|---|---|---|
| Reconnaître un émetteur civil | l'émetteur fournit attestation, liaison identité-clé signée, chaîne publique, révocation courante | l'attestation civile n'est pas une nomination (article 32) |
| Différer | `G4Q = HOLD` | — |

**Préconditions** : politique constituante ; revue juridique si requise (D5).

**Commandes exactes** (chemins ABSOLUS pour les zones natives) :

```powershell
python assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py fonctions fondateur k1-etat   # état K1 et provenance (lecture)
python assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py admin status
python assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py admin founder g4q-policy-verify-candidate --policy C:\Users\User\OBSIDIA_CONSOLIDATION_P1_TMP\P1_CONSOLIDATION\03_AUTORITES\G4Q_CONSTITUENT_ROOT_SIGNED_POLICY_CANDIDATE.json
```

**Preuves produites** : vérification de signature de la politique candidate : `cryptographic_signature_valid = true`, `root_recognized = false`.

**Récupération** : une reconnaissance se révoque par la politique de cycle de vie (décision 3) ; aucune clé privée n'est jamais copiée.

## D5 — Ratification de la Constitution

| | |
|---|---|
| **Ce qui existe** | Constitution V0.3 candidate ; D1-D8 de principe closes ; acte D10-D12 signé ; procédure R0-R9 préparée. |
| **Ce qui est démontré** | Rien n'est ratifié ; aucune commande de P1 ne ratifie. |
| **Ce qui reste à décider** | Forme de l'acte, texte et hash exacts, conseil juridique, décisions constituantes 1 à 8 et les 22 dispositions à décision requise. |

**Conséquences de chaque choix**

| Choix | Ce que cela déclenche | Ce que cela ne fait pas |
|---|---|---|
| Ratifier après avis juridique | acte constituant humain sur le hash exact ; P1 enregistre l'acte | n'active rien, ne reconnaît aucune racine, n'autorise aucune exécution |
| Différer | `CONSTITUTION_RATIFIED = FALSE` | — |

**Préconditions** : texte figé et hash ; avis juridique daté ; décisions constituantes matérialisées ; dossiers frais (nonce neuf) pour toute signature.

**Commandes exactes** (chemins ABSOLUS pour les zones natives) :

```powershell
python assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py admin status   # contrôle d'état
python assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py admin founder signature-prepare --declaration C:\abs\declaration.json --constitution C:\abs\constitution.docx --output C:\abs\dossier_NEUF.json   # étape R3, après décision
python assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py admin founder signature-verify --declaration … --constitution … --package … --replay-db C:\abs\rejeu.db --output C:\abs\verif_NEUF.json   # étape R6
```

**Preuves produites** : dossier de signature, paquet signé, reçu de vérification (`cryptographic_signature_valid`), acte de ratification (hors CLI).

**Récupération** : un nonce consommé ne se réutilise jamais ; un dossier expiré se recommence ; l'acte lui-même relève de votre processus constituant.

## D6 — Fautes, mesures et réhabilitation (articles 93 à 99)

| | |
|---|---|
| **Ce qui existe** | Qualification candidate des faits, contexte, causalité, refus de toute sanction autonome (6 tests) ; aucun examen contradictoire, aucune mesure, aucune application. |
| **Ce qui est démontré** | Les fonctions candidates ; l'absence de régime de sanctions (test d'inventaire négatif). |
| **Ce qui reste à décider** | E1 régimes de protection renforcée (art. 93) ; E2 régimes de réhabilitation (art. 95) ; E3 forme de l'examen contradictoire ; E4 autorité compétente ; E5 catalogue de mesures par domaine ; E6 avis juridique. |

**Conséquences de chaque choix**

| Choix | Ce que cela déclenche | Ce que cela ne fait pas |
|---|---|---|
| Décider E1 et E2 seulement | les régimes candidats deviennent constituants (après ratification) | aucune mesure n'est applicable sans E3 à E5 |
| Décider E3 à E5 | P1 pourra proposer des mesures avec garanties | l'application reste hors P1 (KX108, Writer) |
| Ne rien décider | P1 n'a aucun pouvoir de sanction ; il qualifie seulement | — |

**Préconditions** : D4 et D5 (autorité reconnue) pour toute décision réelle ; législations et contrats applicables par domaine (article 99).

**Commandes exactes** (chemins ABSOLUS pour les zones natives) :

```powershell
python -m pytest -q -p no:cacheprovider tests/integration/test_p1_faults_responsibility_chain_v1.py   # depuis assembly\g1_g2_runtime_v1, environnement isolé
```

**Preuves produites** : 6 tests verts ; l'inventaire négatif échoue si une fonction de sanction apparaît sans décision.

**Récupération** : aucune mesure n'est appliquée : rien à récupérer ; l'historique est conservé par construction.

## D7 — Confinement complet des candidats

| | |
|---|---|
| **Ce qui existe** | Confinement WSL partiel (espaces de noms, limites de ressources, tmpfs) ; refus par défaut sans confinement ; `--sans-confinement` limité au calcul pur. |
| **Ce qui est démontré** | Réseau coupé, disques Windows invisibles, écritures non persistantes (sondes réelles) ; PAS de filtrage d'appels système, système Linux lisible, noyau WSL2 partagé. |
| **Ce qui reste à décider** | Mécanisme d'un confinement complet : machine virtuelle jetable, conteneur ou confinement Windows natif. |

**Conséquences de chaque choix**

| Choix | Ce que cela déclenche | Ce que cela ne fait pas |
|---|---|---|
| Machine virtuelle jetable | isolation forte ; coût de mise en place et de qualification | dépend de la virtualisation disponible |
| Conteneur | plus léger | partage le noyau |
| Confinement Windows natif | pas de WSL | à écrire et qualifier |
| Garder l'état actuel | candidats de confiance seulement, tests en confinement partiel | aucun candidat arbitraire |

**Préconditions** : décision du mécanisme ; qualification indépendante du mécanisme choisi.

**Commandes exactes** (chemins ABSOLUS pour les zones natives) :

```powershell
python assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py fonctions projet preparer NOM --cible C --source-fichier F --tests CAS.json   # confinement WSL (défaut)
```

**Preuves produites** : reçus de projet (`projet resultats`) ; sonde de non-persistance (test).

**Récupération** : le confinement actuel reste utilisable ; aucun changement n'est irréversible.

## D8 — Lancement de la qualification finale

| | |
|---|---|
| **Ce qui existe** | Procédure Q0-Q11 et rejeux conditionnels (`P1_FINAL_QUALIFICATION_PROCEDURE_FR.md`) ; campagne longitudinale rejouable (`P1_QUALIF_CAMPAIGN_V1.json`). |
| **Ce qui est démontré** | Rien n'est lancé : une qualification partielle n'est jamais présentée comme finale. |
| **Ce qui reste à décider** | Quand déclarer les décisions suffisantes pour rejouer, et dans quel ordre. |

**Conséquences de chaque choix**

| Choix | Ce que cela déclenche | Ce que cela ne fait pas |
|---|---|---|
| Lancer après D2, D4, D5 et D3 | rejeux conditionnels activés | D3 sans vérificateur reste HOLD |
| Lancer maintenant sans ces décisions | Q0 à Q9 seulement ; les rejeux conditionnels restent non applicables | la qualification finale reste incomplète |

**Préconditions** : espace disque suffisant (≈ 2 Go par copie) ; environnement isolé ; K1 réservé à vous.

**Commandes exactes** (chemins ABSOLUS pour les zones natives) :

```powershell
python assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py fonctions reste
python assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py fonctions campagne rejouer C:\Users\User\OBSIDIA_CONSOLIDATION_P1_TMP\assembly\g1_g2_runtime_v1\apps\p1_governance_console\reference\P1_QUALIF_CAMPAIGN_V1.json --dossier C:\Users\User\ObsidiaP1Qualification\rejeu_NOUVEAU
python assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py fonctions fondateur k1-rejouer --confirmer   # VOUS SEUL
```

**Preuves produites** : reçus de campagne (empreintes normalisées), journaux de qualification, reçu canonique mis à jour.

**Récupération** : toute étape se rejoue ; les reçus ne s'écrasent jamais ; sauvegardes dans `ObsidiaP1Backups` (jamais supprimées).

