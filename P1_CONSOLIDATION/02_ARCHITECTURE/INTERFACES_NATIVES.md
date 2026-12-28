# Interfaces natives et consommateurs

- Genesis/G4P/G4Q/C655/C675/C875 : `scripts/obsidia_p1_genesis_g4q_v1.py`, `scripts/obsidia_founder_genesis_candidate_v1.py`, `scripts/obsidia_p1_authority_registry_extension_v1.py`, `scripts/obsidia_p1_vertical_convergence_v1.py`.
- Sigma/C132 : `sigma/{contracts,guard,protocols,domains/tooling_build_agents}.py`; tests d’attestation indépendante et mesures candidates.
- PRE/Writer/POST : `scripts/obsidia_pre_execution_context.py`, `scripts/obsidia_governed_writer_v1.py`, `scripts/obsidia_post_execution_disposition_v0.py`.
- OS0–OS4 / Obsidure : runtime `scripts/`, `periphery/agents/`, adapters OS4; OS3 authentique reste documenté comme dépendance source externe dans R07C.
- Mémoire fractale : contrat de consommation futur seulement; le code F10 PC2 n’est pas copié dans P1.

Les chemins d’import Python reposent sur `assembly/g1_g2_runtime_v1` comme racine de travail pour les suites existantes; la commande de régression de clôture doit fixer explicitement ce répertoire, sans installer une deuxième copie du runtime.


## Qualification contextuelle et transmissions

- C655 `read_candidate_mandate` / `resolve_c655_candidate_hat` : r?solution candidate de la qualification, droits effectifs, op?ration, ?ch?ance, r?f?rences probatoires et statut anti-rollback. C675 lie ces ?tats au snapshot; C875 compare le snapshot et refuse les divergences.
- OS0, OS1, OS2, OS3, OS4 : chaque parcours conserve le contexte candidat et d?taille la qualification sur succ?s candidat ou HOLD. OS3 bloque un fallback local si un contexte explicite n'est pas reconnu.
- Sigma/Guard : les mesures, attestations C132 et qualification de l'acteur restent s?par?es; un candidat d'autorit? ne devient pas attestation ind?pendante.
- PRE : `constitutional_qualification_binding.json` est joint au dossier de pr?paration et ? la demande non sign?e. Il est li? par empreinte, porte `consumed_by_kx108=false`, et ne change ni l'entr?e native du noyau ni l'autorit? KX108.
- Preuve : `describe_contextual_evidence_contract` et `prepare_contextual_evidence_intake` fournissent les exigences et la r?ception non v?rifi?e. Le producteur ou source et les drapeaux du caller ne font pas foi; l'admission de production attend le consommateur natif de confiance configur?.

## Raccordement Brody / PRE et limites de consommation

- `evaluate_native_update` relie maintenant la proposition Brody persistée, son empreinte exacte, la cible et son empreinte préalable, le patch candidat, le plan natif, le mandat C655 candidat, la juridiction, les limites, la qualification, l'échéance et les références probatoires dans `proposal_governance_binding.json`.
- `verify_proposal_governance_binding` vérifie le lien canonique et les empreintes transactionnelles avant la préparation PRE. Le sidecar est une provenance candidate; il ne reconnaît pas son émetteur, ne constitue pas une qualification Sigma, n'autorise pas l'exécution et n'est pas consommé sémantiquement par KX108.
- Le dossier PRE et la demande non signée portent le chemin et l'empreinte du sidecar. Le contrat souverain KX108 continue de recevoir les champs natifs existants (enveloppe, approbation validée, contexte PRE et traductions d'évidence/Sigma). Il ne reçoit pas les droits et limites C655 en tant que décision d'autorité. L'enveloppe hachée ne prouve donc pas cette consommation; une évolution du contrat souverain serait nécessaire avant toute consommation directe, et n'est pas appliquée ici.
- Les propositions produites sans couple contexte constitutionnel + requête C655 restent des propositions consultatives hors de ce raccordement. Lorsqu'un couple est fourni, la résolution C655 actuelle doit réussir avant la production du sidecar.

## Brody F10 et mémoire fractale

- L'orchestrateur Brody authentique disponible sur PC1 est référencé dans `SOURCE_MANIFEST.json`; il ne démontre pas la présence du producteur F10 persistant.
- Le module natif `persistent_fractal_memory.py` et ses six fonctions `build_fractal_checkpoint`, `validate_checkpoint`, `persist_fractal_checkpoint`, `reload_fractal_checkpoint`, `project_checkpoint_continuity`, `associate_checkpoint` restent absents de PC1. P1 ne fournit aucun substitut de persistance.
- Lorsqu'il sera intégré, le consommateur mémoire devra conserver référence, contexte, empreinte et temporalité historiques, puis reconsulter C655/C675/C875 pour tout usage exigeant un état actuel. Une référence mémorisée ne certifie rien.

## Preuves et anti-retour-arrière

- Les seize types de preuve conservent leurs contrats producteurs/consommateurs. Les mécanismes locaux disponibles sont la réception typée non vérifiée, la vérification cryptographique avec clé fournie comme donnée non reconnue, les reçus de mandat C655, les engagements et preuves Merkle C675, les journaux locaux C132 append-only, leur chaîne de hashes, leur racine Merkle et l'export de checkpoints.
- L'interface de reçu témoin C132 vérifie signature, temps et continuité contre la référence locale; une clé publique passée en entrée ne reconnaît pas le témoin. Une preuve locale ou un reçu signé non reconnu conserve `EXTERNAL_ANCHOR_PENDING` et `ANTI_ROLLBACK_NOT_PROVEN`.
- Producteurs externes encore nécessaires selon le type : challenge email/téléphone et réponse du titulaire; assertions signées d'employeur/organisation; certificateur civil ou municipal; autorité d'horodatage; vérificateur indépendant C132; témoin d'ancrage et compteur protégé. Aucun de ces producteurs n'est simulé.


## Collecte F10 preparee - procedure PC2 unique

Depot source attendu: `C:\Users\Aubin\source\obsidia-brody-f10x29-isolated-20261121`.
Module: `x138-ucr25-integration-canonique\exact_canonical_copy\brody\linguistic\f10_foundations\native_forge\x138_x144_integration\live_memory\persistent_fractal_memory.py`.
Consommateur: `x138-ucr25-integration-canonique\exact_canonical_copy\brody\orchestration\session_orchestrator.py`.
Fonctions requises: `build_fractal_checkpoint`, `validate_checkpoint`, `persist_fractal_checkpoint`, `reload_fractal_checkpoint`, `project_checkpoint_continuity`, `associate_checkpoint`.
Branche, commit et SHA-256 source ne sont pas connus sur PC1. Les dependances directes seront relevees par AST dans le depot source; les imports dynamiques ne sont pas inferes.

Commande unique a executer sur la machine qui contient ce depot, seulement si l'integration F10 est planifiee:

```powershell
& 'C:\Users\User\obsidia-convergence-p1-build-repair\P1_CONSOLIDATION\06_SOURCES_ET_DEPENDANCES\RECUPERER_BRODY_F10_CIBLE.ps1' -Repository 'C:\Users\Aubin\source\obsidia-brody-f10x29-isolated-20261121' -OutputDirectory (Join-Path $env:USERPROFILE 'Documents\ObsidiaP1_F10_Transfer')
```

Le ZIP cible uniquement le producteur, le consommateur nomme, les imports Python directs et les `__init__.py` decouverts. Il contient provenance Git et SHA-256. Le script exclut secrets, cles, bases, registres actifs, donnees memoire personnelles et USB; il s'arrete si un import direct ressemble a une donnee protegee. Aucune collecte n'a ete lancee pendant cette passe.

## KX108 - proposition minimale de contrat constitutionnel

Les contrats natifs ne suffisent pas actuellement a rendre les restrictions C655/C875 semantiquement opposables a l'execution. `ToolingBuildState` transporte des champs BUILD generiques (`approved_scope`, fichiers, unknowns, contradictions, risk flags); Sigma/Guard recoit des mesures liees et PRE conserve un sidecar constitutionnel lie par empreinte. Ces mecanismes transportent une reference et protegent son integrite, mais ne resolvent ni ne qualifient le mandat effectif, sa qualification contextuelle, sa juridiction, ses restrictions ou son statut de revocation dans le verdict KX108. Le sidecar PRE actuel indique `consumed_by_kx108=false`. Un hash ne prouve pas une consommation semantique.

**Evolution minimale proposee, non appliquee:** ajouter au contrat d'entree natif un objet versionne `constitutional_admissibility_context` avec references immuables liees: identite/casquette; juridiction, fonction, operation et perimetre; mandats C655 et recus d'enregistrement; qualification et restrictions effectives; snapshot/extension et cycle de vie; requete et preuve C675; resolution C875 et empreinte de ses entrees; politique G4Q reconnue; references probatoires, intervalle de validite, revocation et source temporelle. L'adaptateur doit construire cet objet depuis les consommateurs natifs, non depuis les assertions du caller. La liaison PRE couvre l'objet canonique complet.

Le noyau doit valider le schema et re-resoudre/consommer ces elements par les verificateurs natifs autorises avant toute decision. Reference seule, hash seul, statut candidat, preuve synthetique, racine non reconnue ou contexte expire ne valent pas admission. Absence, expiration, divergence ou verificateur non reconnu conduisent a HOLD; contradiction de portee ou interdiction applicable conduit au refus defini par le contrat natif. Aucun champ fourni par le caller ne porte ALLOW. KX108 conserve seul l'autorite et la decision finale. Sigma, Guard, l'adaptateur PRE, C655, C675 et C875 ne peuvent ni produire ni remplacer ce verdict.

Points d'integration d'une evolution gouvernee: `sigma/contracts.py` (type d'entree/version), `scripts/obsidia_kx108_pre_execution_evidence_adapter_v0.py` (objet lie), `scripts/obsidia_kx108_decision_store.py` (persistance/verif de liaison), puis GuardX108/pipeline Sigma si le contrat exige une validation avant appel du noyau. Aucun noyau KX108 n'a ete modifie. Cette proposition n'autorise pas son implementation; une evolution contractuelle gouvernee et des tests fail-closed sont requis.

### Specification executable de la proposition KX108 (candidate, non consommee)

`scripts/obsidia_kx108_constitutional_input_contract_candidate_v1.py` materialise la forme minimale de l'objet versionne propose, sans modifier `ToolingBuildState`, Guard ou le noyau. L'entree fermee lie transaction et operation (acteur, fonction, juridiction, operation, perimetre), mandat et recu C655, droits/devoirs/limites effectifs, etat de qualification, operations permises, snapshot et tete de cycle de vie, preuve et continuite C675, resolution et entrees C875, politique G4Q et snapshot de revocation, references probatoires et intervalle temporel avec source d'horloge. Les objets exigeant une reference ou une empreinte imposent un schema ferme; les assertions de l'appelant telles que `recognized=true` sont rejetees.

La sortie `CANDIDATE_INPUT_STRUCTURALLY_COMPLETE_NOT_CONSUMED` ne verifie que la structure et la liaison locale par empreinte. Le consommateur n'authentifie pas les emetteurs, ne re-resout pas C655/C675/C875, n'admet aucune politique et ne fournit aucun verdict; `consumed_by_kx108=false`, `authorization=null`, et `decision_authority=KX108_ONLY` sont fixes. Un adaptateur PRE peut preparer cette representation apres resolution native, mais aucun adaptateur ne peut remplacer les controles ou la decision du noyau. La modification du contrat natif reste soumise au processus de changement gouverne.

### Pont natif des regles contextuelles vers le bridge candidat

`run_isolated_cognitive_p1_pipeline` accepte maintenant `contextual_rule_request` et appelle le consommateur S9 existant. L'entree est liee au contexte de l'operation (acteur, juridiction, action, perimetre), puis CJR verifie l'integrite du contrat, sa juridiction, ses preconditions et son cycle de vie. Un refus intervient avant l'ingestion Caisson. En mode `laboratory`, le resultat reste `LAB_MATCH_NON_SOVEREIGN`; en mode `production`, une origine sans reconnaissance conduit a HOLD. Dans les deux cas, le bridge ne confere aucun droit, ne qualifie pas souverainement la regle et n'autorise pas l'execution. Ce raccordement generique met le contrat candidat sur un chemin effectivement appele; il ne demontre pas chacune des 78 applications contextuelles.

### Delta de construction en volume - Article 73

Le producteur de signal interne est invoque automatiquement lorsqu'un signal interdit est effectivement detecte par le Caisson, si les entrees de resolution C875 correspondantes sont fournies. Le rapport est lie a la revue, au mandat et a la juridiction; sans droit d'operation valide le parcours reste HOLD. Le resultat prouve le routage consultatif candidat, pas l'authenticite de l'evidence, l'ouverture d'un HOLD, une decision, ni une action. Le detail de maturite et les compteurs independants est consigne dans la section S16 de la matrice.
