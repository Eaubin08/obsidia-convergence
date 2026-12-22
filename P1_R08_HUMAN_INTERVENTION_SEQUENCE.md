# P1-R08 — Séquence des interventions humaines

Ce dossier regroupe les étapes qui ne peuvent pas être fabriquées par le code. Les commandes ci-dessous sont celles déjà exposées par la CLI P1/R06. Les valeurs entre chevrons sont à remplacer par des chemins et identifiants réels; aucune commande de signature, d’enregistrement souverain ou d’activation n’est inventée ici.

## 0. Préservation et préparation

**Autorité :** opérateur du worktree de construction. **Machine :** PC1, selon l’environnement déclaré. **Effet :** observation seulement.

```powershell
Set-Location C:\Users\User\obsidia-convergence-p1-build-repair
git status --short --untracked-files=all
py -3 assembly\g1_g2_runtime_v1\scripts\obsidia_p1_admin_cli_v1.py status
```

Consulter le diff/WIP et approuver un périmètre transactionnel exact. Ne pas supprimer ou réinitialiser le WIP. Le producteur R06 exige un nouveau contexte propre et une nouvelle proposition; ne pas soumettre le dossier R06 qui était `HOLD_PRE_CONTEXT_UNVERIFIED`.

## 1. Acte constituant et preuves d’identité

**Autorité :** fondateur pour la déclaration et la constitution des autorités; certificateur civil externe uniquement pour sa propre certification. **Effet :** préparer une déclaration candidate, sans signature ni autorisation.

```powershell
py -3 assembly\g1_g2_runtime_v1\scripts\obsidia_p1_admin_cli_v1.py founder genesis
py -3 assembly\g1_g2_runtime_v1\scripts\obsidia_p1_admin_cli_v1.py founder prepare --identity <identite-declaree> --constitution-ref OBSIDIA-CONSTITUTION-V0.3-CANDIDATE --key-id <identifiant-cle-publique-G4P> --scope <perimetre-constituant> --contract-version <version-native> --source-ref <reference-declaration> --output <declaration-candidate.json>
```

Le reçu G4P PC2 déjà acquis est conservé. Ne pas lancer `founder g4p-prepare` ni `founder g4p-verify` avec son nonce consommé. Les preuves civiles existantes doivent être vérifiées selon leur propre certificat et période; l’existence du document ne crée pas une liaison identité–clé.

Préparer la liaison G4Q uniquement avec les entrées réellement produites :

```powershell
py -3 assembly\g1_g2_runtime_v1\scripts\obsidia_p1_admin_cli_v1.py founder g4q-prepare --declaration <declaration-candidate.json> --g4p-receipt <recu-G4P-existant.json> --g4p-receipt-sha256 6261864f7b0480ec129f634fdd72073d2646f3433f9eab9aa5a5c4e9bbdd26fe --output <dossier-G4Q-candidate>
```

La commande exacte de production d’une signature de déclaration n’est pas exposée par cette CLI et doit rester une opération du fondateur avec le dispositif autorisé. Une signature non vérifiée ne qualifie ni l’identité ni le mandat. Il faut ensuite le certificat civil authentique, la reconnaissance de l’émetteur, une révocation fraîche, et la liaison identité–clé vérifiable G4Q. Ne pas enregistrer un ancrage sans preuve satisfaisant le contrat du registraire.

## 2. Constitution et enregistrement des mandats

**Autorité :** autorité constituante fondateur pour définir origine, fonction, juridiction, droits, devoirs et limites; registraire désigné et qualifié pour l’enregistrement prévu par contrat.

Après production de la déclaration réelle, préparer chaque mandat avec la commande existante :

```powershell
py -3 assembly\g1_g2_runtime_v1\scripts\obsidia_p1_admin_cli_v1.py founder mandate-prepare --mandate-id <id-mandat> --holder <titulaire> --function <fonction> --jurisdiction <juridiction> --origin-authority-ref <origine> --declaration <declaration-verifiee.json> --right <droit-borne> --duty <devoir> --limit <limite> --delegable-right <droit-delegable-si-autorise> --delegation-condition <condition> --evidence-ref <preuve> --output <mandat-candidate.json>
```

Omettre `--delegable-right` lorsque rien n’est délégable. N’ajouter les champs de validité et de mandat parent que si leur source réelle existe. Une sortie `CANDIDATE` n’est pas un mandat enregistré. La préparation, lecture candidate et demande d’ancrage C675 ne suffisent pas à rendre le mandat actif; le contrat C655/C675/C875 demande ses preuves natives et son reçu réel.

## 3. Propriétaire de politique Sigma

**Autorité :** véritable propriétaire de politique, déterminé par son mandat; aucune décision n’est créée par Codex ou par Sigma.

Préparer puis présenter le dossier :

```powershell
py -3 assembly\g1_g2_runtime_v1\scripts\obsidia_p1_admin_cli_v1.py sigma prepare --output <demande-Sigma.json>
py -3 assembly\g1_g2_runtime_v1\scripts\obsidia_p1_admin_cli_v1.py sigma review
```

Le propriétaire doit examiner les neuf règles précises, leur contrat et version, producteur/consommateur, mesures obligatoires, provenance, juridiction, preuves C132 et conditions de promotion. La décision signée ou attestée doit être fournie selon le contrat natif; ensuite seulement, la CLI peut valider l’artefact effectivement reçu :

```powershell
py -3 assembly\g1_g2_runtime_v1\scripts\obsidia_p1_admin_cli_v1.py sigma validate --approval <decision-reelle.json>
```

Ne pas appeler `sigma register` ou `sigma revoke` sans habilitation, approbation et contrat souverains requis. Une décision candidate n’autorise pas l’exécution.

## 4. Vérificateur C132 et isolation indépendante

**Autorité :** vérificateur indépendant réel, distinct des producteurs; mandat limité à `TOOLING_BUILD_RULE_MEASUREMENTS`. Il doit produire ses preuves d’identité, indépendance, mandat, révocation et clé.

```powershell
py -3 assembly\g1_g2_runtime_v1\scripts\obsidia_p1_admin_cli_v1.py verifier prepare --verifier-id <identite-reelle> --machine-id <machine-reelle> --scope TOOLING_BUILD_RULE_MEASUREMENTS --output <demande-verificateur.json>
```

Après preuve d’enregistrement reconnue et seulement pour une mesure rattachée à l’enveloppe transactionnelle exacte :

```powershell
py -3 assembly\g1_g2_runtime_v1\scripts\obsidia_p1_admin_cli_v1.py verifier measurement-challenge --measurement <mesure-authentique.json> --execution-authority-hash <EAH-exact> --pre-context-id <pre-context-id> --pre-context-record-hash <hash-contexte> --output <challenge.json>
py -3 assembly\g1_g2_runtime_v1\scripts\obsidia_p1_admin_cli_v1.py verifier measurement-review --measurement <mesure-authentique.json> --challenge <challenge.json> --bundle <attestation-signee-reelle.json> --replay-db <registre-anti-rejeu-autorise>
```

L’attestation doit être fraîche, signée, liée au défi/mesure/transaction, et vérifiée contre l’émetteur et la révocation. L’anti-rejeu durable doit être un magasin autorisé réel. PC1/PC2 peuvent attester ce qu’ils ont effectivement observé en laboratoire; ils ne démontrent pas l’indépendance d’un tiers, l’identité du service Writer, les ACL effectives d’un autre contexte ni un déploiement souverain.

L’observation système existante est :

```powershell
py -3 assembly\g1_g2_runtime_v1\scripts\obsidia_p1_admin_cli_v1.py writer preflight --target <cible> --repo-root <racine> --system-observation
```

Cette observation n’est pas une attestation d’isolation OS. Un futur provisionnement ou changement d’ACL devra être autorisé séparément et n’est pas couvert ici.

## 5. Nouvelle transaction Obsidure → PRE

**Autorité :** opérateur pour préparer; approbateur humain BUILD pour la demande exacte; KX108 seul pour le verdict PRE. Une approbation historique est non transférable.

Préparer une nouvelle enveloppe via le producteur natif :

```powershell
py -3 assembly\g1_g2_runtime_v1\scripts\obsidia_governed_build_convergence_v1.py --native-proposal <proposition-Obsidure-native.json> --session-id <nouvelle-session> --repo-root <racine-autorisee>
py -3 assembly\g1_g2_runtime_v1\scripts\obsidia_build_pre_approval_cli_v1.py --request <approval_request.json> --execution-dir <repertoire-transaction>
```

N’ouvrir une revue humaine que si la demande indique `UNSIGNED_AWAITING_HUMAN_REVIEW` avec proposition, hashes, périmètre, conséquences, contexte et rollback liés. La commande CLI ne constitue pas une signature cryptographique. Si le contrat d’approbation présente une interaction humaine, l’humain examine puis répond dans cette interaction native; ne substituer aucun artefact antérieur.

Quand la nouvelle transaction possède les bindings complets, collecter ses mesures :

```powershell
py -3 assembly\g1_g2_runtime_v1\scripts\obsidia_p1_admin_cli_v1.py sigma collect --context-id <id> --context-record-hash <hash> --batch-execution-id <batch> --child-execution-id <enfant> --proposal-id <id> --proposal-hash <hash> --execution-dir <dir> --pre-context-dir <dir-contexte> --test-results-dir <resultats> --output <bundle> --approved-scope <chemin> --approval-id <approbation-neuve> --test-result-id <resultat-test> --approval-request <requete>
py -3 assembly\g1_g2_runtime_v1\scripts\obsidia_p1_admin_cli_v1.py pre submit --request <requete> --execution-dir <dir> --pre-context-dir <dir-contexte> --repo-root <racine> --approval-id <approbation-neuve> --sigma-bundle <bundle> --store <registre-decisions>
```

Les mesures inconnues restent UNKNOWN/HOLD. Un refus structurel avant noyau n’est pas un verdict. Seul un verdict natif authentifié KX108 peut satisfaire PRE; Sigma ne le remplace pas.

Pour enregistrer uniquement des événements réellement existants dans le spine R08 :

```powershell
py -3 assembly\g1_g2_runtime_v1\scripts\obsidia_p1_admin_cli_v1.py transaction spine --events <evenements-reels.json> --output <spine-candidate.json>
```

Chaque événement doit porter le même `transaction_id` et `binding_sha256`; les étapes absentes apparaissent explicitement `ABSENT`.

## 6. Writer et POST

**Autorité :** KX108 pour admissibilité PRE; activation Writer et toute mutation exigent les conditions opérationnelles et gouvernées correspondantes. Aucune intervention est requise dans cette passe, car le Writer demeure désactivé.

Il n’existe pas de commande CLI P1 publiée pour exécuter le Writer réel. Ne pas appeler `run_governed_content_apply` sans PRE KX108 authentifié `ALLOW`, isolation, scope, hashes, tests et rollback satisfaisants. POST réel ne peut être produit qu’après une écriture réelle autorisée; aucun reçu ne doit être préparé à la place.

## Ordre des dépendances

1. Déclaration fondatrice réelle et certification civile séparée.
2. Liaison G4Q vérifiable, reconnaissance de l’émetteur et preuve de révocation fraîche.
3. Constitution de mandats bornés; qualification/enregistrement/ancrage/consommation par autorités distinctes selon les contrats.
4. Décisions du propriétaire de politique sur les neuf règles.
5. Vérificateur C132 reconnu et indépendant, défi/attestation et anti-rejeu durable.
6. Observation et attestation d’isolation/identité Writer indépendantes.
7. Proposition native nouvelle, contexte valide, tests, mesures et approbation BUILD fraîche.
8. PRE natif KX108 pour cette enveloppe exacte.
9. Seulement après ALLOW authentifié et autres préconditions, Writer gouverné puis POST réel.

Chaque étape ne déverrouille que sa transition dépendante. Ni G4P, ni une décision Sigma, ni une approbation humaine ne donne une autorisation d’exécution en lieu et place de KX108.
