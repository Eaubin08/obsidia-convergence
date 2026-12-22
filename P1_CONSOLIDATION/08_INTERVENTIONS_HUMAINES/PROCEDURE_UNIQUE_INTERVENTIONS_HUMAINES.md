# Etat operationnel courant - 13 decembre 2026

> Mise a jour placee avant le dossier historique, conserve apres cet en-tete. Sources: CHECKPOINT_GLOBAL.json et recus S21-S35. Aucun acte operatoire n'est lance.

## Situation verifiee

- Reunification locale: **472/472** (S35-A 223; B1 10; B2A-B2G 177; B2H1-Q 22; B2H2A 40).
- Regression native: **732 PASS, 124 SKIP, 146 sous-tests PASS, 0 echec**. Les 124 scenarios sont qualifies en sandbox S34/S35-A; matrice: P1_CONSOLIDATION/07_VALIDATION/P1_S35_S36_SKIP_RECONCILIATION_124.json; ils ne sont pas un backlog et ne sont pas reconstruits.
- Dispositions: **105/105 fonctionnellement demontrees**, aucune restante non demontree dans le recu S31; **0 preuve formelle**, constitution non ratifiee, aucune activation.
- S33: D1 **93/93 laboratoire** (P1_CONSOLIDATION/07_VALIDATION/P1_REUNIFICATION_20261213/SOURCE_ARCHIVES/P1_CONVERGENCE_FINAL_HISTORICAL_INPUT.zip::P1_S33_D1_NATIVE_BINDING_LAB.zip); hashes runtime: P1_CONSOLIDATION/07_VALIDATION/P1_S33_NATIVE_RECONCILIATION_CURRENT.json. D2 **15/15**: P1_CONSOLIDATION/07_VALIDATION/P1_S33_D2_NATIVE_INTAKE_20261213_191735_616086/RESULT.json; recu authorizing=false, external_independence_verified=false. Raccordements natifs cibles **106 PASS**.
- Invariants: KX108_ONLY; FREEZE=HOLD; RELEASE=HOLD; admission civile G4Q=HOLD.

## Actes humains deja realises

| Acte | Preuve et portee |
|---|---|
| Principes D1-D8 valides par le fondateur | 08_INTERVENTIONS_HUMAINES/DECISIONS_CONSTITUANTES_P1.md. Decisions de principe closes; cela ne vaut ni ratification generale, ni reconnaissance de racine, ni admission G4Q. Ne pas les reposer. |
| D9 | Le checkpoint S22 indique qu'aucun acte constituant separe n'est requis par les sources examinees; ne pas en inventer un. |
| Acte D10-D12 signe personnellement | P1_CONSOLIDATION/14_D10_D12_SIGNATURE_CLOSURE/d10_d12_verification_receipt.json et ARTEFACTS_SHA256.json. Signature cryptographique valide sur hash/scope exact; nonce candidat consomme. Recu: constituent_authority_qualified=false, authority_registered=false, authority_activated=false, authorizing=false. Verification RSA hors machine rapportee par le fondateur, non rejouee ici. Ne pas refaire cette signature. |
| Politique racine G4Q candidate signee | P1_CONSOLIDATION/03_AUTORITES/G4Q_CONSTITUENT_ROOT_SIGNED_POLICY_CANDIDATE.json. Verification CLI actuelle: signature valide, mais root_recognized=false, authorizing=false, sovereign_activation=false. Signature de candidat != confiance reconnue. |
| Genesis/T98B historiques | T98B/T99/T100 conserves dans l'index. T99 atteste l'ancien hash/scope; nonce consomme et dossier T98B expire. Reutilisation historique seulement. |

## Preuves disponibles et limites

- G4P PC2 historique: recu hashe dans P1_CONSOLIDATION/04_PREUVES/INDEX_DES_PREUVES.json; verification fraiche a la date d'origine. Identite du verificateur et fraicheur presente non etablies; ne satisfait pas G4Q courant.
- D2 External Intake, S33, 124 sandbox, 472/472 et 105 dispositions: preuves reutilisables de qualification/intake aux scopes consignes; pas des preuves d'identite civile, reconnaissance souveraine ou independance externe.
- Politique racine G4Q: signature valide au hash candidat; racine non reconnue.
- D8 materiel: P1_CONSOLIDATION/07_VALIDATION/P1_D8_HARDWARE_QUALIFICATION_S32_20261212.json est une declaration du fondateur, non re-sondee. Aucun slot NV selectionne/ecrit; anti-rollback non demontre.

## Manques reels

1. Materialiser la politique d'autorite selon les decisions deja prises: racine/scopes/cycle de vie, acteurs C655/C675/C132 et modele anti-rollback. Ne pas rouvrir D1-D12.
2. Emetteur civil reconnu: attestation actuelle d'identite, FounderKeyBinding signe, chaine/certificat public et RevocationSnapshot signe/courant sous politique reconnue.
3. Autorite/registre: registrar C655 reconnu et recu authentique; publication C675 signee avec temoin/continuite reconnus; resolution C875 sur le meme snapshot.
4. C132 independant: attestation fraiche signee par verificateur reconnu, avec mandat, independance, scope, contexte, revocation et anti-rejeu. Les tests ne sont pas cette attestation.
5. Anti-rollback independant: temoin monotone reconnu ou materiel qualifie, etat independant et recu de continuite.
6. Qualification informatique conditionnelle: E2E Windows C2, concurrence et interruption/reprise sous PRE ALLOW authentique. HOLD/QUARANTINE ne prouvent pas un rollback reussi.

## Commandes PowerShell actuellement utilisables

Consultation et verification de candidat seulement; elles ne signent pas, n'emettent pas de challenge, n'admettent pas de preuve et ne modifient pas de registre. Executees pendant cette actualisation.

```powershell
$ErrorActionPreference = 'Stop'
$repo = 'C:\Users\User\obsidia-convergence-p1-build-repair'
$runtime = Join-Path $repo 'assembly\g1_g2_runtime_v1'
$policy = Join-Path $repo 'P1_CONSOLIDATION\03_AUTORITES\G4Q_CONSTITUENT_ROOT_SIGNED_POLICY_CANDIDATE.json'
Set-Location -LiteralPath $runtime
python .\scripts\obsidia_p1_admin_cli_v1.py status
if ($LASTEXITCODE -ne 0) { throw 'P1 status failed; stop and preserve state.' }
python .\scripts\obsidia_p1_admin_cli_v1.py founder g4q-policy-verify-candidate --policy $policy
if ($LASTEXITCODE -ne 0) { throw 'Policy candidate check failed; stop and preserve state.' }
```

La verification retourne cryptographic_signature_valid=true, root_recognized=false, authorizing=false. founder g4q-verify peut verifier cryptographiquement des pieces recues; une cle publique entree en argument reste non reconnue sans politique de confiance. Aucun CLI P1 ne delivre une identite civile, ne nomme un tiers independant ou ne ratifie une constitution. g4q-admit, trust register, pre submit, Writer et toute emission de challenge sont exclus ici.

## Procedure unique, ordre causal minimal

| Ordre | Acteur, acte, preconditions | Commande/arrets |
|---|---|---|
| 0. Controle | Operateur PC1 consulte status et hashes; conserve stores anti-rejeu et registres intacts. | Commandes de lecture ci-dessus. Divergence = HOLD. |
| 1. Materialiser | Fondateur precise politique d'autorite et roles selon principes valides; choisit le modele anti-rollback. | Ne pas redecider D1-D12. Politique signee existante non a re-signer. Payload change = revue et dossier/nonce frais; aucun nonce consomme reutilise. |
| 2. Revue legale, si requise | Conseil competent examine portee, entite, juridictions et forme d'actes; texte/hash exact requis. | Avis externe date et scope. Aucun CLI ne rend un avis juridique. |
| 3. Identite civile | Emetteur independant reconnu fournit attestation, FounderKeyBinding signe, chaine et revocation courante. | Acte hors runtime. Puis controle local; signature valide seule n'etablit pas reconnaissance. |
| 4. Reconnaissance | Fondateur/autorite constituante formalise l'acte de confiance et reconnait l'emetteur selon procedure retenue. | Aucun g4q-admit ni mutation pendant preparation. Emetteur/scope non reconnu = HOLD. |
| 5. C655 puis C675/C875 | Registrar reconnu emet mandat/evenement; publisher/temoin reconnu signe et ancre l'etat exact; C875 resout le meme snapshot. | Recus labo non souverains. Divergence/fork/stale/signer inconnu = HOLD. |
| 6. C132 | Tiers distinct, contexte PRE pret: challenge frais, mesure, attestation signee et preuves d'independance. | Challenge seulement lorsque consommateur/politique/prerequis sont prets. Aucun test synthetique ni nonce rejoue. |
| 7. Anti-rollback | Temoin monotone independant ou materiel qualifie produit recu courant lie au checkpoint. | Modele accepte a l'etape 1; etat hors sauvegarde restaurable. Ne pas reset TPM ni ecrire slot NV ici. Sans recu: ANTI_ROLLBACK_NOT_PROVEN. |
| 8. Qualification S36 | Verification native, C875/Sigma puis PRE KX108; apres PRE ALLOW authentique seulement, qualification Windows C2 E2E/concurrence/interruption. | Aucun pre submit lance ici. PRE autre qu'ALLOW arrete avant Writer; quarantaine n'est pas rollback demontre. |
| 9. Production distincte | Fondateur et autorites legales accomplissent ratification/autorisation propres au deploiement seulement si demande. | Ne modifie pas les qualifications. FREEZE/RELEASE restent HOLD jusqu'a acte distinct. |

Le fondateur peut formaliser parametres, designer registrar interne, demander les pieces, relire recus et signer un payload nouveau exact si necessaire avec dossier frais. Il ne peut pas etre son propre verificateur C132 independant. Un tiers est indispensable pour identite civile/lien de cle et attestation C132; un temoin externe est requis si ce modele anti-rollback est retenu. Production seulement: ratification applicable, validation juridique finale, autorisation explicite et tout futur changement FREEZE/RELEASE.

KX108_ONLY; FREEZE=HOLD; RELEASE=HOLD.

---
# Procédure unique de reprise et des actes restants — P1-S3

## État d'exécution

> **Décisions D1–D8 :** les huit principes sont validés par le fondateur. Les questions historiques ne doivent pas être reposées. La suite concerne seulement la matérialisation des actes, la réception des preuves et la configuration des acteurs réels; cela ne vaut pas ratification générale ni autorisation d’exécution. Lire la procédure opérationnelle minimale actualisée en fin de document.

**Ne pas déclencher les actes humains aujourd'hui.** Le bootstrap des autorités et les interfaces natives de confiance ne sont pas prêts. Cette procédure est ordonnée et reprenable; elle ne suppose pas que l'ordre G4P, Genesis, G4Q, C655, C675, C875, Sigma, C132 soit à lui seul un graphe valide. Les états restent `KX108_AUTHORITY=UNCHANGED`, `CONSTITUTION_RATIFIED=FALSE`, `G4Q=HOLD`, `LEGAL_VALIDATION=PENDING`, `FREEZE=HOLD`, `RELEASE=HOLD`.

La note [CHAINE_CAUSALE_ET_PREUVES_P1.md](../03_AUTORITES/CHAINE_CAUSALE_ET_PREUVES_P1.md) fixe le graphe causal, les champs exigés par contrats et les preuves présentes/manquantes. La liste exacte des parcours conditionnels est [PARCOURS_CONDITIONNELS_C132.json](../07_VALIDATION/PARCOURS_CONDITIONNELS_C132.json).

## Étape 0 — Reprise PC1 et checkpoint documentaire

**Machine/acteur :** PC1, opérateur du dépôt. **Acte :** consulter l'état et vérifier la configuration candidate. **Préconditions :** accès au checkout de construction; ne pas basculer vers le worktree d'exécution. **Commandes :**

```powershell
$ErrorActionPreference = 'Stop'
$entry = 'C:\Users\User\obsidia-convergence-p1-build-repair\P1_CONSOLIDATION\00_DIRECTION\p1_entrypoint.ps1'
& $entry -Mode Check
if ($LASTEXITCODE -ne 0) { throw 'Checkpoint precondition failed; stop and preserve state.' }
& $entry -Mode Evidence
if ($LASTEXITCODE -ne 0) { throw 'Evidence consultation failed; stop.' }
& $entry -Mode Blockers
if ($LASTEXITCODE -ne 0) { throw 'Blocker consultation failed; stop.' }
& $entry -Mode Resume
if ($LASTEXITCODE -ne 0) { throw 'Resume inspection failed; stop.' }
```

**Résultat/preuve :** états, empreintes et blocages natifs imprimés; aucun registre ni autorité écrit. **Arrêt :** branche/HEAD/empreinte/lock différents ou commande non-PASS. **Reprise :** conserver la sortie et résoudre l'écart sur la branche de construction avant toute étape dépendante.

## Étape 1 — Sauvegarde candidate et checkpoint Git sélectif, PC1

**Acteur :** opérateur PC1, seulement après revue locale. **Acte :** préparer un paquet exportable qui exclut clés privées, secrets, bases et registres anti-rejeu actifs, données protégées et worktree d'exécution. Il n'est pas créé automatiquement pendant cette procédure.

À l'exécution, sélectionner uniquement les chemins publics/documentaires et sources voulus depuis `06_SOURCES_ET_DEPENDANCES/SOURCE_MANIFEST.json`, contrôler chaque destination résolue sous le nouveau dossier de sauvegarde hors du runtime, vérifier SHA-256 avant/après, puis produire un manifeste signé ou horodaté par l'opérateur. Exclure les catégories « registre actif/protégé », stores SQLite/replay, secrets, clés, données d'identité privées et tout élément dont le statut d'export n'est pas `exportable`. Ne jamais restaurer une base anti-rejeu depuis la sauvegarde.

**Commandes de checkpoint sans commit :**

```powershell
$repo = 'C:\Users\User\obsidia-convergence-p1-build-repair'
Set-Location -LiteralPath $repo
git status --short
git diff --binary --output="$repo\P1_CONSOLIDATION\09_CLOTURE\checkpoint-tracked-diff.patch" -- assembly/g1_g2_runtime_v1 P1_CONSOLIDATION
git diff --check
git rev-parse HEAD
git branch --show-current
```

Le patch ne contient pas les fichiers non suivis; les prendre en compte uniquement via la liste approuvée/exportable du manifeste. Examiner le patch avant conservation. Ne pas exécuter `git add`, commit, reset, clean, checkout destructif ou push.

**Sorties :** copie externe de sources/preuves autorisées avec manifeste, patch temporaire revu et identité HEAD/branche. **Arrêt :** chemin protégé, secret, hash inattendu ou destination hors dossier. **Reprise :** reprendre l'export depuis le manifeste courant sans restaurer aucun état actif.

## Étape 2 — Actes de matérialisation et avis juridique, PC1

**Machine/acteur :** PC1 pour préparer/importer les pièces publiques; fondateur/constituant seulement pour les actes d'authentification constituante requis; émetteurs et conseil juridique dans leurs domaines. **Acte :** matérialiser les principes D1–D8 déjà validés au moyen des actes, politiques, configurations et preuves authentiques indiqués dans la section opérationnelle actualisée en fin de document. Ne pas redemander les principes, et ne pas assimiler cette étape à la ratification générale de V0.3.

**Préconditions :** contrats natifs et artefacts historiques consultables; preuves externes conservées séparément. **Commande technique :** aucune commande P1 ne prend une décision humaine ni ne reconnaît d'elle-même la racine. Déposer les actes réellement produits en create-only avec hashes et provenance, sans secret. **Résultat :** paquet public vérifiable, encore HOLD jusqu'à reconnaissance et consommation par les contrats natifs. **Arrêt :** pièce, juridiction, signature légitime ou acteur d'émission absent. **Reprise :** compléter à partir du dernier checkpoint sans rejouer nonce ni réutiliser une signature.

## Étape 3 — Reconnaître l'issuer et l'autorité de vérification, acteur compétent indépendant

**Machine/acteur :** registre/politique reconnu par l'acte constituant; issuer civil compétent; vérificateur indépendant. **Acte :** reconnaître la racine/issuer et ses scopes, nommer l'autorité d'inscription G4Q/C655 et le vérificateur C132; établir les critères de révocation, de séparation et de preuve de provenance.

**Préconditions :** étape 2 ratifiée selon la procédure légale. **Commande :** aucune CLI locale ne peut créer la confiance ou l'enregistrement; exiger l'acte signé selon le mécanisme de l'autorité source et conserver le document public. **Résultat :** politique versionnée, chaîne de confiance publique, preuve de nomination et contrats d'acceptation. **Arrêt :** auto-déclaration, clé fournie seule, scope absent, autorité non indépendante ou issuer non reconnu. **Reprise :** corriger l'acte de reconnaissance sans muter les registres candidats.

## Étape 4 — Consulter G4P historique et Genesis, PC1

**Machine/acteur :** PC1, opérateur. **Acte :** consulter, hasher et maintenir ensemble les entrées déjà préservées : reçu G4P historique, T93, signature humaine T98B, package, reçu T99, T100. T95→T100 préserve la preuve originale et sa provenance par hash.

**Résultat :** preuve G4P « historiquement vérifiée/fraîche à sa vérification »; provenance machine source non authentifiée et fraîcheur actuelle non établie; T98B valide seulement pour son hash/scope et sa fenêtre d'origine, nonce consommé. **Commande :** point d'entrée `-Mode Evidence` à l'Étape 0. Ne pas émettre de challenge neuf ni signer. **Arrêt/reprise :** hash divergent ou pièce absente; conserver l'original, reprendre seulement la consultation.

## Étape 5 — Preuves identité-clé et révocation G4Q, issuer externe puis import PC1

**Acteur :** issuer civil reconnu, puis opérateur PC1. **Acte externe :** produire l'attestation civile, le `FounderKeyBinding` pour `FOUNDER-ETIENNE` et le certificat G4P existant, le certificat/chaîne de l'issuer et le `RevocationSnapshot` signé. Contrat exact des objets/champs dans `03_AUTORITES/CHAINE_CAUSALE_ET_PREUVES_P1.md`. **Aucun commandement de génération d'issuer n'est prescrit** : il dépend du système légitime de l'issuer.

**Préconditions :** étape 3, contrat consommateur G4Q versionné et accepté, mécanisme natif émettant le nonce/audience/scopes et enregistrant son anti-rejeu. Ce mécanisme de challenge G4Q/trust root n'est pas actuellement disponible; donc ne pas demander ou générer les objets maintenant.

À readiness complète, l'issuer signe les octets exacts selon son contrat, avec périodes valides; PC1 reçoit les fichiers originaux, note la provenance de transfert et les hashes avant parsing dans un dossier de réception create-only. La commande candidate existante `founder g4q-verify --binding ... --revocation ... --issuer-public-key ... --expected-nonce ...` ne vaut pas validation G4Q: une clé explicite retourne un issuer non fiable. **Ne la traiter comme succès que si un futur consommateur natif policy-recognized est livré et si son rapport confirme chaque champ, chaîne, révocation, période, nonce et politique.**

**Preuve produite :** originaux reçus, reçu d'import, résultats de signature/chaîne/politique et hashes. **Destination :** `P1_CONSOLIDATION/04_PREUVES/received/<event-id>/`, append-only, après création par l'opérateur. **Arrêt :** expiration, mismatch, issuer non reconnu, nonce consommé ou statut cryptographique non fiable. **Reprise :** préserver l'entrée et demander un nouvel objet à l'issuer; ne jamais réutiliser un nonce.

## Étape 6 — Nouvelle possession G4P uniquement si un contrat l'exige

**Machine/acteur :** PC1, et machine distincte du vérificateur pour un challenge frais; opérateur humain du certificat. **Acte :** consulter la preuve historique existante et appliquer T95→T100; ne pas signer. Le reçu existant (hash `6261864f…dd26fe`) garde sa provenance non authentifiée, sa fraîcheur au moment historique et son absence de fraîcheur actuelle.

Un nouveau G4P n'est requis que si un contrat ratifié l'exige et si l'interface de provenance machine/anti-rollback est prête. Immédiatement avant la fenêtre, vérifier l'état et le contrat, puis utiliser le producteur natif `founder g4p-prepare --output <chemin-create-only> --ttl-seconds <30..3600>` et la vérification native sur la machine distincte. Ces actes émettent un vrai nonce et ne doivent pas apparaître dans les étapes préparatoires. Le résultat G4P n'établit ni identité civile, ni autorité constituée, ni inscription/activation. **Arrêt/reprise :** expiration ou nonce consommé = conserver l'évidence et recommencer seulement après readiness intégrale avec nouveau challenge légitime; ne jamais réutiliser.

## Étape 7 — Terminer et exercer C655 → C675 → C875, PC1

**Acteurs :** registrar nommé, producteurs/consommateurs natifs C655/C675/C875, opérateur PC1. **Acte :** versionner et accepter un contrat de mandat C655 comprenant fonction, juridiction, devoirs, limites, parent/délégation, provenance; faire signer/émettre le reçu par le registrar reconnu; ancrer au C675 l'état C655 et le hash de toute l'extension; résoudre et vérifier le mandat par le consommateur C875; conserver les reçus liés.

**État actuel :** le producteur local stocke l'extension hors état hashé C655, C675 n'ancre pas son hash, C875 n'a pas de résolveur de mandat et l'API native de registrar est indisponible. Il n'existe donc aucune commande honnête aujourd'hui pour ces actes. Les implémenter et accepter leurs tests/contrats en candidat après les étapes 2–3, avant toute signature de mandat; ensuite seulement préparer les commandes exactes depuis la syntaxe publiée par ces contrats. **Arrêt :** un seul des trois liens absent, reçu non signé, hash divergent, registre candidat utilisé comme souverain. **Reprise :** reprendre au premier acte non réalisé avec mêmes reçus; ne jamais créer de registre concurrent.

## Étape 8 — Qualification des mesures Sigma et attestation C132, PC1 + acteur indépendant

**Préconditions :** autorité de politique et règles de qualification nommées; collecteur mesure candidat lié à un contexte/EAH/PRE immuables; confiance d'issuer, révocation et registre de nonce anti-rollback C132 natifs reconnus; vérificateur indépendant satisfaisant les trois domaines physique, cryptographique et administratif; procédure de transfert prête. Ces préconditions ne sont pas encore réunies.

**Acte :** owner qualifie chaque règle candidate conformément à la politique; collecteur natif rassemble mesure/proposition/patch/scope/batch/PRE. L'opérateur n'exécute `verifier measurement-challenge --measurement ... --execution-authority-hash ... --pre-context-id ... --pre-context-record-hash ... --output ...` qu'après la readiness précédente et immédiatement avant envoi au vérificateur. Celui-ci retourne le bundle C132 signé exactement lié au nonce, contexte, mesure et dates; PC1 vérifie avec le consommateur natif de confiance, révocation et replay store non restaurable. La commande actuelle ne produit que `CRYPTOGRAPHICALLY_VALID_UNTRUSTED` et `NATIVE_AUTHORITY_REGISTRAR_UNAVAILABLE`; ne pas la présenter comme preuve indépendante valide.

**Sorties :** mesure et intégrité, challenge, attestation indépendante, rapport de confiance/revocation/replay, décision distincte de qualification Sigma. **Arrêt :** incohérence d'un hash/scope, issuer non reconnu, révocation expirée, attestation auto-produite, dépendance PRE non liée. **Reprise :** nouveau challenge après correction, jamais réutilisation de nonce; aucun vote sans règle qualifiée.

## Étape 9 — PRE, puis éventuel Writer/POST

**Machine/acteur :** PC1, seulement après étapes requises. **Préconditions :** chaîne d'autorité exigée par l'opération résolue, règle candidate qualifiée, mesures et attestation C132 reconnues, EAH/context exacts, approval/test result et préconditions transactionnelles valides. **Acte :** exécuter le PRE natif; seul le verdict frais KX108 propre à l'opération décide. Si HOLD, arrêter. Si ALLOW et autorisation explicite, l'opérateur habilité peut conduire Writer selon les permissions déjà établies; POST recueille les événements/effets réels et leurs reçus. Aucun Writer réel, mutation d'hôte ou activation Sigma/Voie B n'est autorisé par cette procédure de préparation.

**Sorties :** reçus PRE, autorisation, Writer et POST corrélés par références/empreintes. **Arrêt :** verdict absent, HOLD, mismatch, permission manquante ou effet non observable. **Reprise :** nouveau PRE pour nouvelle opération/contexte; ne pas recycler l'ALLOW précédent.

## Étape 10 — Régression des 124 parcours et clôture technique candidate

**Machine/acteur :** PC1, opérateur. **Préconditions :** tous les contrats/preuves dont dépendent les 124 parcours sont admissibles et leur condition C132 satisfaite. Vérifier la liste dans `PARCOURS_CONDITIONNELS_C132.json`. **Commande :**

```powershell
$entry = 'C:\Users\User\obsidia-convergence-p1-build-repair\P1_CONSOLIDATION\00_DIRECTION\p1_entrypoint.ps1'
& $entry -Mode Check
if ($LASTEXITCODE -ne 0) { throw 'Preconditions/manifest mismatch; stop.' }
& $entry -Mode Regression
if ($LASTEXITCODE -ne 0) { throw 'Integrated runtime regression failed; preserve log and stop.' }
```

Le runner rejoue la suite entière runtime dans le venv verrouillé, conserve le journal et n'active pas d'autorité. Ne pas relancer tant que préconditions absentes. **Résultat :** bilan séparant PASS, FAIL/ERROR techniques, refus HOLD légitimes, SKIP conditionnels, dépendances souveraines et externes; mise à jour des références/checkpoint. **Arrêt :** toute régression ou preuve incohérente. **Reprise :** corriger à la source ou traiter le premier blocage, puis reprendre avec un nouveau run identifié.

## PC2 et acteur externe — regroupement

**PC2 n'est pas requis pour la clôture technique candidate actuelle.** Aucune collecte Brody F10 ou `obsidure_synth_session.py` ne sera programmée. Si une décision/contrat futur les rend indispensables, une seule requête PC2 et une seule fenêtre réuniront tous les fichiers authentiques, imports, manifeste/hash d'origine, provenance/licence, contrats et tests consommateurs. Aucun transfert intermédiaire.

**Acteurs externes réellement requis :** issuer civil/revocation reconnu pour G4Q; organisme de vérification C132 indépendant et approuvé; conseil juridique; autorités de constitution/registrar/anchor dont les rôles sont définis par décision. Un acteur ne peut pas se substituer à l'autre.

## Conditions de reprise globales

Conserver tous les originaux, résultats et journaux. Ne jamais copier/exporter une clé privée, restaurer un ancien store anti-rejeu, rejouer un nonce ou écraser une preuve. Les registres actifs et secrets sont sauvegardés séparément selon leurs règles, ou non exportés. Aucun commit n'est fait sans autorisation ultérieure explicite. Le dossier `P1_CONSOLIDATION` reste la référence de reprise unique.

## Pr?paration technique P1-S4 (aucun acte humain ? ex?cuter maintenant)

Les commandes candidate sont raccord?es ? la CLI native pour recevoir et examiner les preuves/mandats: `founder g4q-admit`, `founder mandate-registration-request`, `founder mandate-stage`, `founder mandate-anchor-request`, `founder mandate-anchor-verify` et `founder mandate-chain-resolve`. La consultation et r?gression reprennent par `P1_CONSOLIDATION/00_DIRECTION/p1_entrypoint.ps1 -Mode Resume`, `-Mode Evidence`, `-Mode Blockers`, `-Mode P1Regression` ou `-Mode Regression`. Ces options sont candidates et ne cr?ent ni signature, challenge G4P r?el, publication C675 ni activation.

Ne pas ex?cuter la s?quence d'admission souveraine avant l'acte constituant reconnaissant les racines et autorit?s, la disponibilit? du publisher C675 ?tendu, et la pr?paration du consommateur C132 de production. Les preuves synth?tiques utilis?es en tests sont hors proc?dure d'admission et ne doivent jamais ?tre import?es dans le registre r?el. Les actions PC1/PC2 et l'acteur externe ne sont pas regroup?s ici en nouvelles demandes: aucun acte humain n'est n?cessaire pour le travail local aujourd'hui.

## Addendum P1-S5 — procédure révisée des décisions, preuves et ancrages

Cet addendum remplace les affirmations S4 antérieures indiquant que le publisher C675 étendu, le staging natif C655 ou le consommateur C875 seraient absents. Ces mécanismes candidats ont été raccordés et exercés en laboratoire. Leur disponibilité ne constitue ni une inscription souveraine, ni une reconnaissance de signataire, ni une preuve externe.

### A. État des décisions

D1–D8 sont validées au niveau du principe. Les décisions de principe ne constituent ni signature, ni ratification générale, ni reconnaissance opérationnelle. Consulter `DECISIONS_CONSTITUANTES_P1.md` pour leur portée et les actes de matérialisation restant; aucune des huit questions historiques n'est à redemander.

### B. Vérification des préconditions sur PC1

**Machine :** PC1, branche `repair/p1-governed-build-convergence`, checkout de construction. **Acteur :** opérateur, puis constituant selon la décision. **Commande de reprise/consultation :**

```powershell
$entry = 'C:\Users\User\obsidia-convergence-p1-build-repair\P1_CONSOLIDATION\00_DIRECTION\p1_entrypoint.ps1'
& $entry -Mode Check
if ($LASTEXITCODE -ne 0) { throw 'Préconditions invalides; arrêter et conserver les preuves.' }
& $entry -Mode Resume
```

Le contrôle valide la référence et l'environnement candidat; `Resume` rapporte les états existants. Il n'émet ni nonce réel, ni signature, ni mutation de registre.

### C. G4Q et preuves civiles

Après qu'une politique constituante versionnée et reconnue existe, l'émetteur civil indépendant produit directement l'attestation, la chaîne publique, le `FounderKeyBinding` et le `RevocationSnapshot` selon le contrat G4Q. L'opérateur PC1 reçoit les octets originaux dans un emplacement create-only, consigne provenance et empreintes, puis invoque le consommateur natif G4Q avec sa configuration de confiance admise. Il vérifie séparément signature/chaîne, reconnaissance de politique, révocation, fenêtres, liaison, anti-rejeu et références Genesis/G4P. Si le consommateur n'identifie pas explicitement la politique reconnue, arrêter; la simple vérification cryptographique ne vaut pas admission.

**Sorties :** originaux conservés, reçu d'import, rapport G4Q et empreintes. **Arrêt :** politique absente, issuer non reconnu, révocation absente/expirée, incohérence de chaîne, nonce déjà consommé. **Reprise :** obtenir une nouvelle preuve de son producteur légitime; ne jamais réutiliser un nonce.

### D. C655 → C675 → C875

Le code candidat utilise `founder mandate-stage` pour le staging d'extension; l'API native de démonstration `stage_candidate_mandate_with_native_event_lab` n'accepte qu'un registre temporaire de laboratoire, une approbation synthétique isolée et un nonce synthétique. Le test a exercé son événement natif append-only; ce chemin n'est pas une procédure d'inscription souveraine. Le contrat C655 souverain reste conditionné à l'autorité d'origine reconnue et à sa décision d'enregistrement.

`founder mandate-anchor-request` prépare l'extension complète à signer dans le champ `execution_context` du véritable publisher `G4QExternalStateAnchorCandidate.publish_anchor`; la commande ne publie pas. L'API `publish_c675_mandate_anchor_candidate` n'est exercée dans cette procédure que sur environnement lab explicitement isolé. Pour toute opération future reconnue, utiliser le publisher sous son autorisation native et son nonce neuf, vérifier la chaîne C675 et l'état courant du C655, puis exécuter `founder mandate-anchor-verify --config <configuration-admise> --db <registre-admis> ...`. Le résolveur `founder mandate-chain-resolve` consomme la référence C655/C675 et conserve HOLD si l'historique, le snapshot, l'extension, la provenance, la révocation ou la juridiction divergent.

**Résultats attendus :** réception, validation et staging restent explicitement candidats avant reconnaissance; ancrage et mandat ne deviennent authentiques que si le contrat souverain, le signataire reconnu, la chaîne et les préconditions de mandat sont tous satisfaits. **Arrêt/reprise :** toute divergence ou absence d'autorité d'origine arrête la transition; reprendre au dernier reçu vérifié sans rejouer son nonce.

### E. Anti-rejeu et preuve de continuité

Le registre local C132 écrit atomiquement les consommations et une chaîne hashée/Merkle. Ce journal détecte corruption interne, troncature ou fork; sa base complète peut être restaurée avec l'historique, il ne prouve donc pas la résistance au rollback. `prepare_external_checkpoint_request()` prépare un objet non publié demandant stockage indépendant et compteur monotone; `verify_c132_external_checkpoint_receipt()` vérifie la signature et compare l'état, mais une clé passée par l'appelant demeure non reconnue. Le verdict `anti_rollback_proven` reste toujours faux dans cette configuration.

La continuation après configuration exige un témoin indépendant reconnu par une politique admise ou un composant matériel doté d'un état monotone non restaurable, une preuve signée liant namespace/compteur/head Merkle, une vérification d'intégrité et une vérification de continuité entre reçus. Une copie de SQLite, un fichier latéral, une sauvegarde restaurable, une chaîne locale de hashes et MERKLE_SEAL local ne satisfont pas cette condition. Aucun checkpoint réel, registre anti-rejeu réel ou service matériel n'est invoqué ici. Si le témoin manque, arrêter le parcours dépendant et garder C132/PRE en HOLD.

### F. Actes, acteurs et PC2

Les principes D1–D8 étant validés, le fondateur/constituant n’a plus de décision de principe à prendre dans ce dossier; seuls les actes authentiques de matérialisation qui lui reviennent sont à accomplir ultérieurement selon la procédure actualisée. L’émetteur civil, le vérificateur indépendant et le témoin produisent chacun leurs preuves dans leur domaine. Le conseil juridique traite séparément ses sept axes. PC2 n’est pas requis pour cette séquence.
## Reprise apr?s P1-S6

Pour les d?cisions du fondateur, les preuves externes et la reprise ordonn?e, consulter les livrables racine `P1_CONSOLIDATION/DECISIONS_FONDATEUR_A_TRANCHER.md`, `PREUVES_EXTERNES_A_OBTENIR.md` et `PROCEDURE_REPRISE_P1_S7.md`. C132 distingue d?sormais `LOCAL_INTEGRITY_VERIFIED`, `EXTERNAL_ANCHOR_PENDING` et `ANTI_ROLLBACK_NOT_PROVEN`.


## Addendum P1-S9 ? r?gle contextuelle candidate

Aucun acte humain n'est n?cessaire pour la d?monstration de laboratoire S9. Pour pr?parer une r?gle future, utiliser l'interface existante depuis la racine `assembly/g1_g2_runtime_v1` :

```powershell
py -3.13 scripts/obsidia_p1_admin_cli_v1.py contextual-rule declare --rule <rule.json> --output <nouveau-candidat.json>
py -3.13 scripts/obsidia_p1_admin_cli_v1.py contextual-rule consume --rule <candidat.json> --context <contexte.json> --mode production --output <nouvelle-evaluation.json>
py -3.13 scripts/obsidia_p1_admin_cli_v1.py contextual-rule lifecycle --rule <candidat.json> --event-action CONTEST --event-ref <reference-evenement> --authority-ref <reference-autorite> --evidence <references.json> --output <nouvel-evenement.json>
```

Les sorties sont create-only. `HOLD` est attendu tant que l'autorit? d'origine n'est pas reconnue. Une sortie candidate n'est pas une promotion Sigma, une d?cision KX108, une autorisation d'ex?cution ou un acte souverain. Les commandes de production ne configurent aucune racine constituante; les d?cisions et preuves requises restent celles des ?tapes pr?c?dentes de cette proc?dure.


## P1-S10 — Ordre de mise en service gouvernée

### État préalable et consommation des preuves historiques

Sur PC1, les quatre originaux V0.3, les 105 dispositions, les artefacts G4P/Genesis T93/T95/T98B/T99/T100 et le registre anti-rejeu sont déjà référencés par empreinte dans `04_PREUVES/INDEX_DES_PREUVES.json`. T99 indique que le nonce de signature a été consommé; le dossier T98B est expiré, mais les originaux, paquet, reçu et transition T100 restent conservés. Une vérification historique peut les lire et comparer leurs empreintes; elle ne doit ni refaire une signature ni rejouer le nonce, et ne doit pas convertir la fraîcheur historique en fraîcheur actuelle ou en identité civile. Le reçu G4P rapporté PC2 n'authentifie pas à lui seul l'identité du vérificateur. PC2 n'est pas nécessaire pour préparer la suite; ne le solliciter que si une décision de confiance exige une provenance G4P authentifiée qui n'est pas disponible sur PC1.

### Ordre causal des actes et preuves

1. **PC1 → reprise locale, opérateur.** Exécuter `& $entry -Mode Check`, puis `& $entry -Mode Resume`; vérifier la branche, le HEAD, les empreintes des originaux et l'état anti-rejeu sans ouvrir ni restaurer le registre. Entrées : checkout et checkpoint. Sortie : rapport de préconditions. Arrêt si HEAD, source ou empreinte diverge. Reprise : sauvegarder l'état observé et reprendre depuis `CHECKPOINT_GLOBAL.json`; aucune suite n'est à relancer sans source exécutable modifiée.
2. **Constituant → matérialisation des décisions validées.** Ne pas re-trancher D1–D8. Fournir, faire signer ou reconnaître uniquement les actes et paramètres publics requis par la procédure actualisée; une ratification générale reste distincte et n’est pas effectuée par cette séquence.
3. **Conseil juridique qualifié, en parallèle avant tout usage réel.** Émettre un avis circonscrit aux sept axes de la section finale de ce dossier et aux juridictions/produits réels concernés. Entrée : V0.3 et matrice des 105 dispositions. Sortie : avis signé avec portée, date et limites. Cela ne vaut pas ratification. Arrêt de l'usage réel si l'avis manque ou révèle une condition non satisfaite.
4. **PC1 → préparer et fixer la racine G4Q après l'acte constituant.** Le constituant fournit le certificat public et l'acte/politique signée selon la représentation décidée; l'opérateur vérifie les empreintes et importe les octets publics dans un dossier create-only. Aucun secret privé n'est importé. La CLI `founder g4q-admit --evidence-package <paquet> --policy <politique> --expected-nonce <nonce-neuf-autorisé-par-la-procédure> --replay-db <registre-actif-admis> --output <nouveau-reçu>` n'est utilisable qu'après disponibilité et reconnaissance de la politique et lorsque le consommateur est prêt pour ce nonce. Ne pas exécuter maintenant et ne pas configurer une racine via un argument CLI arbitraire. Sortie : reçu G4Q vérifié et empreintes. Arrêt si racine/politique/issuer non reconnu. Reprise : corriger l'acte ou attendre l'autorité compétente, sans réutiliser de nonce.
5. **Issuer civil indépendant, puis PC1.** L'issuer reconnu remet l'attestation civile, la chaîne publique X.509, `FounderKeyBinding` signé et `RevocationSnapshot` signé/courant au format exact défini en `PREUVES_EXTERNES_A_OBTENIR.md`. L'opérateur PC1 calcule les hashes avant parsing et utilise `founder g4q-admit` seulement avec la politique admise et le nonce autorisé. Critère : signature/chaîne, scope/audience, liaison identité-clé, dates et révocation vérifiés séparément. Arrêt si issuer inconnu, preuve expirée ou révocation indisponible. Reprise : demander une pièce mise à jour à l'issuer; ne pas demander au fondateur de produire lui-même la certification civile. L'attestation civile établit l'identité, pas la nomination.
6. **PC1 → historique Genesis/G4P.** Comparer T93, T95, T98B, T99 et T100 aux empreintes déjà indexées; consommer les preuves historiques via le lecteur historique natif lorsqu'il est explicitement en mode consultation. Résultat attendu : validité cryptographique historique et références Genesis/G4P conservées avec limites distinctes. Arrêt si le lecteur exige un nonce neuf, mutation du store, renouvellement de signature ou assimile G4P à l'identité; ne pas poursuivre avec cette commande. La preuve G4P externe supplémentaire n'est requise que si la politique G4Q adoptée la rend explicitement obligatoire.
7. **Constituant/registrar reconnu, puis PC1 → mandat initial C655.** Le constituant définit les organes selon les articles établis; un acte distinct identifie chaque titulaire, fonction, juridiction, droits/devoirs/limites et durée. Le registrar reconnu valide et produit le reçu natif souverain d'enregistrement et de statut de révocation. PC1 prépare la demande avec `founder mandate-prepare --mandate-id <id> --holder <titulaire-vérifié> --function <fonction> --jurisdiction <juridiction> --origin-authority-ref <autorité-reconnue> --declaration <déclaration-vérifiée.json> --right <droit> --duty <devoir> --limit <limite> --valid-from-utc <début-signé> --expires-utc <fin-signée> --evidence-ref <preuve> --output <nouveau-mandat-candidat.json>` puis `founder mandate-registration-request --mandate <mandat.json> --genesis-transition <transition-vérifiée.json> --g4q-evidence <preuve-admise.json> --origin-authority <autorité-reconnue.json> --output <nouvelle-demande.json>`. Ces commandes préparent une demande; elles ne constituent pas une inscription. **Blocage technique actuel :** le contrat de production C655 de révocation opposable et son reçu reconnu ne sont pas disponibles. Aucun mandat ne peut être considéré actif avant correction/qualification de ce contrat et sa reconnaissance. Arrêt avant enregistrement souverain.
8. **Publisher/témoin reconnu, puis PC1 → C675/C875.** Après reçu C655, préparer l'ancrage complet : `founder mandate-anchor-request --db <registre-admis> --registry-id <identifiant-registre> --output <nouvelle-requête.json>`. Le publisher reconnu émet le reçu signé et le témoin indépendant prouve stockage/continuité. PC1 vérifie avec `founder mandate-anchor-verify --request <requête.json> --receipt <reçu.json> --signer-public-key <clé-publique-admise> --output <nouvelle-vérification.json> --config <configuration-admise> --db <registre-admis>`, puis résout avec `founder mandate-chain-resolve --db <registre-admis> --mandate-id <id> --anchor-request <requête.json> --anchor-verification <vérification.json> --g4q-evidence <preuve-admise.json> --genesis-transition <transition-vérifiée.json> --origin-authority <autorité-reconnue.json> --identity <identité-vérifiée> --function <fonction> --jurisdiction <juridiction> --operation <opération> --output <nouvelle-résolution.json>`. Stop si snapshot, mandat, hash, révocation, chaîne, juridiction ou continuité divergent. Un reçu `PUBLISHED_LAB_ONLY` n'est jamais importé comme ancrage souverain.
9. **Vérificateur C132 indépendant, puis PC1.** Après reconnaissance de son identité, mandat, indépendance et politique, l'acteur indépendant vérifie le contexte exact, les mesures Sigma et les preuves PRE, puis produit l'attestation C132 signée au format consommé. Pour l'anti-rollback, le témoin reconnu remet un reçu signé `OBSIDIA_C132_MONOTONIC_WITNESS_RECEIPT_V1` avec compteur monotone, namespace, head, racine Merkle et checkpoint. PC1 importe en create-only et vérifie signatures, révocation, fraîcheur et continuité. Arrêt si l'opérateur évalué est le seul vérificateur, si l'état monotone est restaurable, ou si compteur/hash régresse. Les 124 parcours C132 ne sont réactivés qu'après satisfaction effective de leurs préconditions.
10. **Sigma/KX108 PRE; Writer/POST seulement ensuite.** Qualification des règles candidates par leur procédure native, puis demande PRE liée à l'opération et aux preuves exactes. Seule une décision KX108 authentique peut ouvrir son opération autorisée. Writer puis POST ne démarrent que si leurs propres contrats, permissions déjà autorisées et préconditions sont satisfaits. Cette étape reste interdite dans la présente préparation; aucun résultat labo ne vaut approbation.

### Commandes de sauvegarde PC1 (à exécuter seulement lors de l'acte de sauvegarde)

Le périmètre exact est dans `09_CLOTURE/P1_S10_BACKUP_SCOPE_CANDIDATE.json` (les fichiers exportables du manifeste, le checkpoint et l'état réel; registre anti-rejeu actif exclu). La commande suivante copie vers un nouveau dossier et compare le SHA-256 avant/après copie pour chaque fichier; si un hash existe dans `SOURCE_MANIFEST.json`, il vérifie aussi la source contre ce hash. Elle ne modifie pas les sources.

```powershell
$repo = 'C:\Users\User\obsidia-convergence-p1-build-repair'
$scope = Get-Content -LiteralPath (Join-Path $repo 'P1_CONSOLIDATION/09_CLOTURE/P1_S10_BACKUP_SCOPE_CANDIDATE.json') -Raw | ConvertFrom-Json
$manifest = Get-Content -LiteralPath (Join-Path $repo 'P1_CONSOLIDATION/06_SOURCES_ET_DEPENDANCES/SOURCE_MANIFEST.json') -Raw | ConvertFrom-Json
$stamp = [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssZ')
$destination = Join-Path $scope.destination_root ("P1_candidate_$stamp")
New-Item -ItemType Directory -Path $destination -ErrorAction Stop | Out-Null
foreach ($item in $scope.files) {
  $source = Join-Path $repo $item.path
  if (-not (Test-Path -LiteralPath $source -PathType Leaf)) { throw "SOURCE_MISSING: $($item.path)" }
  $sourceHash = (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash.ToLowerInvariant()
  $manifestEntry = $manifest.files | Where-Object { $_.path -eq $item.path } | Select-Object -First 1
  if ($manifestEntry.sha256 -and $sourceHash -ne $manifestEntry.sha256.ToLowerInvariant()) { throw "SOURCE_HASH_MISMATCH: $($item.path)" }
  $target = Join-Path $destination $item.path
  $parent = Split-Path -Parent $target
  New-Item -ItemType Directory -Path $parent -Force -ErrorAction Stop | Out-Null
  if (Test-Path -LiteralPath $target) { throw "DESTINATION_EXISTS: $target" }
  Copy-Item -LiteralPath $source -Destination $target -ErrorAction Stop
  $actual = (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant()
  if ($actual -ne $sourceHash) { throw "HASH_MISMATCH: $($item.path)" }
}
Write-Output "BACKUP_VERIFIED=$destination; FILES=$($scope.file_count)"
```

Ne pas inclure `constituent_signature_replay.sqlite` dans une sauvegarde exportable; conserver son emplacement actif, son État anti-rejeu et son empreinte séparément sans le restaurer. Toute autre base de registre active, clé, secret ou donnée protégée suit sa politique dédiée et ne rejoint pas l'archive documentaire. Les quatre originaux V0.3 et les preuves historiques restent dans le périmètre exportable avec hashes.

### Commit de référence (préparé, non exécuté)

La liste exacte est `09_CLOTURE/P1_S10_COMMIT_SCOPE_CANDIDATE.txt`; ses empreintes sont dans le JSON du même nom. Elle regroupe les chemins des phases P1 consignées et les preuves historiques exportables, exclut le registre anti-rejeu, les secrets et le WIP hors périmètre. Avant tout futur commit, revérifier branche/HEAD, étudier chaque diff préexistant et demander une autorisation explicite. Commande préparée, non exécutée : `git add --pathspec-from-file=P1_CONSOLIDATION/09_CLOTURE/P1_S10_COMMIT_SCOPE_CANDIDATE.txt`. Le scope doit être recalculé après toute modification; cette liste n'est pas une autorisation de commit.


## Collecte Brody F10 PC2 ? paquet unique, facultatif

PC2 n?est pas requis pour cl?turer le noyau technique P1. N?effectuer cette collecte que si l?interface m?moire fractale devient une d?pendance explicitement n?cessaire. Le module attendu n?est pas disponible sur PC1; branche, commit et SHA-256 sont donc inconnus avant lecture PC2.

La source de la commande est `06_SOURCES_ET_DEPENDANCES/RECUPERER_BRODY_F10_CIBLE.ps1`. Apr?s transfert de ce seul script sur PC2 sous `C:\Users\Aubin\Documents\P1_CONSOLIDATION\RECUPERER_BRODY_F10_CIBLE.ps1`, ex?cuter une seule commande PowerShell :

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "C:\Users\Aubin\Documents\P1_CONSOLIDATION\RECUPERER_BRODY_F10_CIBLE.ps1" -Repository "C:\Users\Aubin\source\obsidia-brody-f10x29-isolated-20261121" -OutputDirectory "C:\Users\Aubin\Documents\ObsidiaP1_F10_Transfer"
```

Le collecteur v?rifie le d?p?t et les deux sources attendues, d?couvre les imports Python directs du producteur, copie uniquement des fichiers `.py` et les `__init__.py` requis, compare les SHA-256 source/copie, puis cr?e un ZIP sans ?craser un dossier existant. Le manifeste inclus enregistre branche, commit, ?tat Git des deux sources, fichiers collect?s et empreintes. Il exclut les donn?es m?moire, registres, secrets et cl?s et s?arr?te si un secret apparent est d?tect?. Le ZIP et son re?u SHA-256 constituent un seul transfert PC2 vers PC1; ils doivent ?tre v?rifi?s avant toute int?gration. Aucune source runtime n?est remplac?e automatiquement.

## Mise à jour après validation des principes D1–D8

La validation de principe D1–D8 est acquise. Les étapes historiques qui demandaient de trancher ces principes sont closes; ne pas les répéter. Cette procédure reste préparatoire: aucune commande ci-dessous n’est exécutée par cette passe et les opérations restent HOLD jusqu’à la disponibilité de leurs entrées authentiques et préconditions natives.

### Ordre opérationnel minimal restant

1. **Constituant, sur PC1 — matérialiser D1–D3 dans un acte/politique public vérifiable.** Reprendre les preuves Genesis/G4P/T93–T100 et la certification civile déjà disponible; ne renouveler ni challenge ni signature historique. Joindre la clé publique/certificat retenu et la politique G4Q signée par le mécanisme légitime choisi. Le consommateur natif rejette actuellement toute racine non épinglée; ne pas injecter une racine par argument CLI. Sortie attendue: paquet de politique et références/empreintes publiques, pas une admission automatique. Arrêt si un acte ou format manque; reprendre sans toucher aux clés privées ni au registre anti-rejeu.
2. **Émetteur(s) civil(s) légitime(s) — produire seulement les pièces absentes.** Fournir attestation civile, chaîne publique, liaison identité-clé signée et état de révocation courant selon les contrats G4Q. Réutiliser la validation d’identité La Poste déjà obtenue si elle est consommable et suffisamment valide; elle n’est pas une liaison identité-clé. Importer les éléments publics en dossier create-only, minimiser les données personnelles et vérifier hashes, signatures, dates, scopes et révocation. Arrêt si l’émetteur/périmètre n’est pas reconnu.
3. **Constituant/autorité compétente, puis registrar C655 — établir chaque mandat nécessaire.** Émettre un acte de mandat borné (titulaire, fonction, juridiction, droits/devoirs, limites, durée, délégabilité), puis faire vérifier et enregistrer par C655 avec reçu opposable reconnu. Le staging/lab n’est jamais réutilisé comme état souverain. Arrêt en absence d’autorité d’origine reconnue.
4. **Publisher C675 et témoin indépendant — ancrer l’état.** Le publisher prépare/signe l’état C655 et son extension Merkle; le témoin atteste indépendamment la publication et la continuité. C875 vérifie mandat, snapshot, preuve d’inclusion, révocation et divergence. Sortie: reçu(s) vérifiables; aucun rôle d’autorité n’est conféré au publisher/témoin. Arrêt si témoin, signature ou continuité manquent.
5. **Vérificateur C132 indépendant — fournir l’attestation seulement si le parcours l’exige.** Vérifier les mesures exactes, le contexte et les critères D7, fournir mandat, preuve de séparation et attestation signée selon la politique admise. L’opérateur évalué ne peut remplacer ce vérificateur. Les 124 parcours restent conditionnels jusque-là.
6. **Témoin anti-rollback ou dispositif admissible — fournir l’état monotone.** Produire un reçu signé liant namespace, compteur, tête de chaîne, racine Merkle et checkpoint antérieur. Vérifier la clé et la chaîne de reçus contre la politique reconnue. Jusqu’à cette preuve, conserver `ANTI_ROLLBACK_NOT_PROVEN`; aucune copie locale ne la remplace.
7. **Après réception seulement — importer/consulter, puis qualification PRE.** Employer les commandes natives `founder g4q-admit`, `founder mandate-registration-request`, `founder mandate-anchor-verify`, `founder mandate-chain-resolve` et le consommateur C132 uniquement avec les chemins d’entrée préparés et les politiques reconnues. Les commandes de préparation n’accordent aucun statut souverain. Toute opération d’exécution suit ensuite son contrôle propre par KX108; aucun Writer/POST réel n’est inclus ici.

Les actes 1 à 3 se regroupent sur PC1 dès réception des artefacts civils; les productions d’attestation restent auprès de leurs émetteurs légitimes, le témoin auprès de son service indépendant, et le conseil juridique traite séparément ses sept axes. PC2 n’est pas requis pour cette séquence. Aucune ratification générale n’est demandée par cette procédure.

## G4Q constituent-root materialization (prepared, not executed)

Candidate DER: `03_AUTORITES/G4Q_CONSTITUENT_ROOT_CANDIDATE.der`; DER SHA-256 `3482ccfe2d182d89ce7266a25387d0511c6c8e22ff9623ef2c04ca1cfa65e7a2`; SPKI SHA-256 `574af12da7e5f5c4e2fd68f4ba0554ce9c5be456053226cc5f00a02c115f7312`. It is a self-issued RSA-3072 signing certificate, SHA256withRSA, KeyUsage digitalSignature, not a CA, valid 2026-11-19 19:09:10Z through 2027-11-19 19:19:10Z. It is suitable for direct policy signing but remains unpinned and unrecognized.

The D1-D8 act body is `03_AUTORITES/G4Q_CONSTITUENT_ROOT_POLICY_ACT_BODY_CANDIDATE.json`. The exact v2 dossier is `03_AUTORITES/G4Q_CONSTITUENT_ROOT_POLICY_SIGNATURE_DOSSIER_CANDIDATE.json`, issued `2026-12-09T09:22:10Z`, expires `2027-11-19T19:19:10Z`. Body SHA-256: `ad692ff005f534921962d571584700c2b661bd3a5df594c049b8e60771f69a70`. Signed-authentication payload SHA-256: `dead0c8c6635c74bdce5b5a0580c96d2a98c99633a161013492245f66a3808c4`. Exact signing bytes are `OBSIDIA-CONSTITUENT-POLICY-AUTHENTICATION-V2\0 || UTF8(canonical-json(payload))`; SHA-256: `0d0610450280884fd1418a443e6b6e446b035e9623b24b32508b61c1d49b2e46`. No signature was created.

Optional later human signing command (PC1, CurrentUser\My; does not export the private key). Run from the repository root only after reviewing the act. It refuses to overwrite a response file and checks the certificate DER before signing:

```powershell
$repo = 'C:\Users\User\obsidia-convergence-p1-build-repair'
$base = Join-Path $repo 'P1_CONSOLIDATION\03_AUTORITES'
$dossierPath = Join-Path $base 'G4Q_CONSTITUENT_ROOT_POLICY_SIGNATURE_DOSSIER_CANDIDATE.json'
$responsePath = Join-Path $base 'G4Q_CONSTITUENT_ROOT_POLICY_SIGNATURE_RESPONSE.json'
if (Test-Path -LiteralPath $responsePath) { throw 'Refusing to overwrite an existing signature response' }
$dossier = Get-Content -LiteralPath $dossierPath -Raw | ConvertFrom-Json
$thumb = '227AEFB3999E8963EC5639C3538DC3CA03D76510'
$cert = Get-Item -LiteralPath "Cert:\CurrentUser\My\$thumb"
if (-not $cert.HasPrivateKey -or $cert.Thumbprint -ne $thumb) { throw 'Expected existing founder key is unavailable' }
$now = [DateTimeOffset]::UtcNow
$issued = [DateTimeOffset]::Parse($dossier.issued_utc)
$expires = [DateTimeOffset]::Parse($dossier.expires_utc)
if ($now -lt $issued -or $now -ge $expires) { throw 'The signed-policy dossier is outside its validity window; prepare a new unsigned dossier' }
$sha = [System.Security.Cryptography.SHA256]::Create()
$derHash = ([BitConverter]::ToString($sha.ComputeHash($cert.RawData))).Replace('-', '').ToLowerInvariant()
$sha.Dispose()
if ($derHash -ne $dossier.root_certificate_der_sha256 -or $derHash -ne '3482ccfe2d182d89ce7266a25387d0511c6c8e22ff9623ef2c04ca1cfa65e7a2') { throw 'Certificate DER binding mismatch' }
$inputBytes = [Convert]::FromBase64String($dossier.signing_input_base64)
$rsa = [System.Security.Cryptography.X509Certificates.RSACertificateExtensions]::GetRSAPrivateKey($cert)
if ($null -eq $rsa) { throw 'The certificate has no RSA signing key' }
try {
  $signature = $rsa.SignData($inputBytes, [System.Security.Cryptography.HashAlgorithmName]::SHA256, [System.Security.Cryptography.RSASignaturePadding]::Pkcs1)
  $response = [ordered]@{
    schema = 'OBSIDIA_G4Q_CONSTITUENT_POLICY_SIGNATURE_RESPONSE_V1'
    signed_authentication_payload_sha256 = $dossier.signed_authentication_payload_sha256
    signing_input_sha256 = $dossier.signing_input_sha256
    certificate_der_sha256 = $dossier.certificate_der_sha256
    certificate_thumbprint_sha1 = $dossier.certificate_thumbprint_sha1
    signature_algorithm = 'RSASSA-PKCS1-v1_5-SHA256'
    signature_base64 = [Convert]::ToBase64String($signature)
  }
  $json = ($response | ConvertTo-Json -Depth 8) + "`n"
  $bytes = [System.Text.UTF8Encoding]::new($false).GetBytes($json)
  $stream = [System.IO.File]::Open($responsePath, [System.IO.FileMode]::CreateNew, [System.IO.FileAccess]::Write, [System.IO.FileShare]::None)
  try { $stream.Write($bytes, 0, $bytes.Length) } finally { $stream.Dispose() }
} finally { $rsa.Dispose() }
```

Import and verify the resulting policy candidate without pinning it:

```powershell
Set-Location 'C:\Users\User\obsidia-convergence-p1-build-repair\assembly\g1_g2_runtime_v1'
py -3 scripts\obsidia_p1_admin_cli_v1.py founder g4q-policy-import --dossier ..\..\P1_CONSOLIDATION\03_AUTORITES\G4Q_CONSTITUENT_ROOT_POLICY_SIGNATURE_DOSSIER_CANDIDATE.json --response ..\..\P1_CONSOLIDATION\03_AUTORITES\G4Q_CONSTITUENT_ROOT_POLICY_SIGNATURE_RESPONSE.json --output ..\..\P1_CONSOLIDATION\03_AUTORITES\G4Q_CONSTITUENT_ROOT_SIGNED_POLICY_CANDIDATE.json
py -3 scripts\obsidia_p1_admin_cli_v1.py founder g4q-policy-verify-candidate --policy ..\..\P1_CONSOLIDATION\03_AUTORITES\G4Q_CONSTITUENT_ROOT_SIGNED_POLICY_CANDIDATE.json
```

Expected pre-pin result is cryptographic verification only with `root_recognized=false` and `authorizing=false`. The current native pin slot is `scripts/obsidia_p1_genesis_g4q_v1.py:44`, presently `PINNED_G4Q_CONSTITUENT_ROOT_SHA256: str | None = None`. Pinning requires a separate reviewed and explicitly authorized native configuration change setting that slot to exactly `3482ccfe2d182d89ce7266a25387d0511c6c8e22ff9623ef2c04ca1cfa65e7a2`; no CLI-supplied pin is accepted. Do not edit the candidate config's `root_certificate_sha256: null` into an active config. Reverify the same signed policy through G4Q and C132 after that separate action. A policy signature does not itself admit G4Q/C132, constitute a mandate, ratify the Constitution, or authorize KX108 execution.

For civil G4Q admission, the still-absent external items are an issuer-recognized civil identity attestation with its public chain and current revocation status, plus a signed identity-key binding if no existing proof meets the native consumer contract. The civil issuer does not constitute the founder. The signed act keeps issuer and verifier lists empty. The certificate is present in CurrentUser\My and has a private key; no PC2 action is needed.

## S?quence unique de reprise apr?s S16

Aucune signature, admission, ratification ou activation n'a ?t? r?alis?e pendant S16. Ex?cuter uniquement apr?s les pr?conditions de gouvernance du checkpoint :

1. **Formalisation D10?D12 ? PC1, fondateur.** Revoir le texte de D10?D12 dans `DECISIONS_CONSTITUANTES_P1.md` et le dossier de signature d?di?. Utiliser uniquement `founder signature-prepare` avec une d?claration et la Constitution exactes pour pr?parer un dossier; faire signer par le dispositif du fondateur, puis importer avec `founder signature-import` et v?rifier avec `founder signature-verify`. La CLI exige `--declaration`, `--constitution`, `--output`, puis pour la pr?paration `--lifetime-seconds` optionnel; l'import exige `--dossier`, `--response`, `--output`; la v?rification exige `--package`, `--replay-db`, `--output`. Ne pas r?utiliser de challenge consomm? ni inclure de cl? priv?e dans les fichiers.
2. **F10 ? PC fixe, une seule collecte.** V?rifier sur la machine source le d?p?t r?el, son remote autoris?, la branche et le HEAD avant ex?cution. Depuis une copie PC1 du script `P1_CONSOLIDATION/06_SOURCES_ET_DEPENDANCES/RECUPERER_BRODY_F10_CIBLE.ps1`, ex?cuter une fois :

   ```powershell
   .\RECUPERER_BRODY_F10_CIBLE.ps1 -Repository '<racine r?elle du worktree Brody sur PC fixe>' -ExpectedOrigin '<URL origin v?rifi?e du d?p?t canonique>' -OutputDirectory '<nouveau dossier vide hors du d?p?t>'
   ```

   Contr?ler le re?u ZIP et le manifeste inclus. Le script r?cup?re le module F10, `session_orchestrator.py` et ses imports directs; arr?ter si le remote, le commit, une d?pendance ou un contr?le de secret ?choue. Transf?rer le seul ZIP r?sultant vers PC1 et v?rifier son re?u avant int?gration.
3. **Preuves/autorit?s externes ? regroup?es hors activation.** Obtenir aupr?s d'?metteurs civils reconnus les attestations et cha?ne/r?vocation n?cessaires ? G4Q, aupr?s des organisations leurs mandats et limites, et aupr?s d'un t?moin r?ellement ind?pendant les preuves d'ancrage courant. N'utiliser chaque preuve que dans son p?rim?tre et v?rifier la politique reconnue correspondante.
4. **Politiques imm?diates vs ult?rieures.** Avant tout parcours touchant une op?ration r?elle, faire ?tablir/authentifier les politiques sp?cifiques n?cessaires aux articles 21/42/58/93/95/99 et aux transitions. Les applications contextuelles sans usage r?el peuvent rester pr?par?es; aucun seuil ou contenu futur n'est pr?d?fini ici.
5. **Reprise locale.** Importer les preuves et sources par les consommateurs natifs, relire C655/C675/C875, revalider C132 et les conditions PRE. Arr?ter en HOLD en cas de divergence, expiration, conflit non r?solu ou preuve manquante. Aucun Writer r?el, mutation canonique, admission souveraine, FREEZE ou RELEASE n'est autoris? par cette proc?dure.

## P1-S17 ? collecte PC2 sans chemin de d?p?t pr?sum?

Copier `P1_CONSOLIDATION/06_SOURCES_ET_DEPENDANCES/RECUPERER_BRODY_F10_CIBLE.ps1` sur PC2 sous `%USERPROFILE%\Documents\P1_CONSOLIDATION\RECUPERER_BRODY_F10_CIBLE.ps1`. Dans une session PowerShell, ex?cuter cette commande unique :

```powershell
& "$env:USERPROFILE\Documents\P1_CONSOLIDATION\RECUPERER_BRODY_F10_CIBLE.ps1" -SearchRoots @("$env:USERPROFILE\source", "$env:USERPROFILE\Documents", "$env:USERPROFILE\Desktop", "$env:USERPROFILE\Downloads") -OutputDirectory "$env:USERPROFILE\Documents\ObsidiaP1_F10_Transfer"
```

La recherche est limit?e ? ces dossiers connus; elle s?lectionne un worktree Git contenant le producteur qui d?finit les six fonctions requises et un unique consommateur sous `brody/orchestration/session_orchestrator.py`. Si plusieurs candidats ou une d?pendance non suivie sont trouv?s, le script s'arr?te pour examen. Il capture remote, branche, commit, statut local, fichiers et empreintes source/copied. Comme aucun remote canonique n'est ?pingl? ? PC1, l'archive indique `RECORDED_NOT_AUTHENTICATED`: comparer `origin_remote` ? la r?f?rence canonique avant d'int?grer. L'archive n'embarque que les modules source et imports directs; pas de m?moire utilisateur, secrets, cl?s, registres ni bases runtime.

La commande peut ?chouer si le d?p?t a d?plac? l'API F10 ou le consommateur hors de leur contrat identifi?. Dans ce cas, conserver l'erreur et les chemins candidats; ne pas choisir une copie divergent par simple ressemblance.

## P1-S17 ? preuves externes et actes group?s

- **Fondateur, PC1 :** formaliser cryptographiquement D10?D12 avec le m?canisme de signature constituante existant; les d?cisions de conversation ne valent pas signature. D1?D8 restent intactes. Aucune signature n'est demand?e ou lanc?e pendant cette passe.
- **Autorit?s/proofs :** pour G4Q, r?utiliser toute preuve civile et liaison identit?-cl? ant?rieure qui satisfait le contrat; sinon, l'?metteur civil reconnu produit l'attestation et son ?tat de r?vocation. L'organisation concern?e produit le mandat de ressource de l'article 27. Un t?moin ind?pendant ou mat?riel qualifi? produit la preuve courante de l'article 52.
- **Politiques avant un premier usage gouvern? :** d?cision/authentification d'une politique pour l'op?ration, sa juridiction, le mandat et les preuves exig?es. Les politiques d'articles non utilis?s (notamment 21/42/58/93/95/99) peuvent attendre leur contexte d'emploi. Aucun seuil uniforme n'est fix?.
- **Arr?t commun :** identit?/mandat non reconnus, r?vocation p?rim?e, conflit non r?solu, t?moin absent l? o? exig?, ou contrat incompatible => HOLD local; pas d'admission souveraine, d'activation, de Writer ou de RELEASE.

## P1-S18 ? condition de reprise F10 avant int?gration

Ne pas importer la copie candidate dans Brody ou le runtime P1. Si l'int?gration F10 reste requise apr?s revue de provenance, demander en une seule collecte au mainteneur du d?p?t source : (1) le `LIVE_MEMORY_ORGAN_BINDINGS.json` original adjacent ? `live_session_memory.py`, avec SHA-256 ?gal au pin `e71832e53434d0e21eaec985883716521054aa8139dafbc1eb38569b3f6efe31`; (2) le closure de modules d'initialisation requis pour charger `brody.linguistic` et `brody.memory`, en commen?ant par les chemins manquants `brody/linguistic/lexical_corpus.py` et `brody/core/exceptions.py`; (3) le re?u Git sign? ou autre provenance authentifi?e liant ces fichiers et le manifeste au d?p?t, ? la branche et au commit. Comparer les sources locales non commit avant transfert et enregistrer les ?carts. Aucun binding ni re?u ne doit ?tre recr?? c?t? PC1. Apr?s admission de provenance, tester les six fonctions dans un environnement isol? sans donn?es personnelles; persister uniquement dans le r?pertoire temporaire pr?vu. N'int?grer qu'apr?s tests et revue de compatibilit? distincts.


## P1-S20 ? conditions humaines de qualification et d'int?gration m?morielle

Avant toute int?gration future des sources X138/X143, le mainteneur/autorit? l?gitime de la source doit reconna?tre l'origine historique et le lien d?p?t/commit/manifeste; l'autorit? P1 comp?tente doit ensuite autoriser explicitement les chemins, empreintes, base/HEAD et effets propos?s. Une signature nouvelle ne prouve pas l'origine historique de l'archive.

La consultation/r?utilisation r?elle exige les mandats et ?tats C655/C675/G4Q/Genesis courants reconnus ainsi que la politique propre ? la juridiction et ? l'op?ration. La r?utilisation d'apprentissage collectif exige en plus une r?gle reconnue et un examen de risque de r?-identification; retirer un nom n'?tablit pas l'anonymat.

D10?D12 ne sont pas sign?es dans leur port?e exacte. Si le fondateur veut les formaliser, utiliser un nouveau dossier et nonce du workflow natif apr?s relecture du payload canonique exact; ne pas r?utiliser le dossier T97 expir?/consomm? qui couvre une autre d?claration. Aucune d?marche n'est lanc?e par S20.
