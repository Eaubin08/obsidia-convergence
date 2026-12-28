# BUILD09 — ingénierie gouvernée et raccordement Obsidure

## Base et périmètre

HEAD au démarrage et constat final: `40cf8735af3cdd6d63a45d0f9dcadcef8d9da0f7`; branche `repair/p1-governed-build-convergence`. Aucun reset, clean, stash, commit, push ni restauration. Le worktree contenait déjà des modifications et ajouts concurrents, dont la console V7, Obsidure natif, `obsidia_build.py`, CandidatePatchSpec et le seam convergence. BUILD09 a ajouté deux modules et ses tests dans le runtime, ainsi que les artefacts du présent dossier; il n'a modifié aucun de ces WIP préexistants, aucune console, source Brody ni source du traducteur Codex.

## Patrimoine réutilisé

`OBSIDURE_REUSE_MATRIX.json` attribue propriétaire, contrat, dépendances, preuve, limites, hash local et état d'invocation. Le constructeur natif `build_native_repair_proposal` et le programme AST `execute_native_plan/execute_native_step` ont été réellement invoqués sur des plans et sources synthétiques. Le candidat a été validé par le contrat `RepairProposal`, puis construit en `CandidatePatchSpec`; le contrôle natif `git apply --check` a réussi. Le patch n'a pas été appliqué.

Le `NativePlan` actuel ne synthétise pas une spécification de source libre: le CREATE_FILE requiert le fragment explicite, MODIFY_FILE requiert décomposition, et VERIFY_TESTS n'est pas branché dans le programme executor. Le rail `apply_candidate_patch` est quarantiné par `HOLD_APPLY_CANDIDATE_PATCH_QUARANTINED_NO_PRE_AUTHORITY`. Le build CLI et `obsidia_governed_build_convergence_v1.py` ont été inspectés mais non exécutés; ce dernier et plusieurs modules adjacents sont des WIP locaux préexistants. Pas de second générateur ni de copie historique intégrée.

Les dossiers historiques P0/X108 et P1 C515–C595 sont présents dans Downloads. C525/C535 contiennent rapports et manifestes historiques; ils décrivent des PRE refusés avant KX108 kernel pour binding/champ manquant, jamais une autorisation positive. Leur parité C525 annoncée de 182 fichiers n'est pas considérée comme preuve de compatibilité actuelle et aucun runtime historique n'a été copié. Aucun dossier nommé P08 n'a été trouvé dans le listing Downloads ciblé.

## Six démonstrateurs

A. **Construction** — l'Obsidure natif a produit `summarize(items)` depuis un NativePlan avec source explicite. Proposal valide, syntaxe vérifiée, exécution locale donne `{"count":0,"empty":true}`. CandidatePatchSpec a vérifié l'ajout; aucun fichier cible ni source du dépôt n'a été créé.

B. **Adaptation** — `ADD_FUNCTION` via exécuteur AST ajoute un helper dans le texte candidat; sortie existante de normalize est identique avant/après et la nouvelle fonction passe.

C. **Réparation** — le défaut off-by-one est reproduit (`clamp_nonnegative(2)` retourne 1 au lieu de 2). `MODIFY_FUNCTION` natif produit le correctif candidat; tests zéro, positif et fonction stable passent, sans modification de source.

D. **Transformation** — conversion synthétique de deux variantes homonymes « Index » conserve leurs IDs et opérations. C'est un mapping JSON déterministe, pas une invocation du traducteur universel; l'équivalence comportementale reste non démontrée.

E. **Boucle BUILD08→BUILD07→BUILD09** — analyse sourcée d'une tâche bloquée, possibilité candidate, mission BUILD07, contrat BUILD09 lié aux hashes BUILD08, production Obsidure, tests et conservation. Qualification `TECHNICAL_CANDIDATE_READY_FOR_REVIEW`; autorisation `NOT_GRANTED`, intégration `NOT_APPLIED`.

F. **Préconditions natives** — préparation d'un challenge C132 par le module natif avec une mesure explicitement synthétique, puis invocation du vérificateur natif avec bundle vide. Statut `UNSIGNED_AWAITING_INDEPENDENT_C132_ATTESTATION`; `independent_attestation=false`. Aucun C132 positif n'a été fabriqué. PRE/KX108 ciblés en régression ont gardé HOLD; POST manquant-binding refuse avec compteur kernel zéro; Binder non atteint.

## C132, EAH, PRE, POST et Binder

`C132_MEASUREMENT_REQUIREMENTS.json` décrit les 9 contrats TOOLING_BUILD candidats, les champs RuleMeasurement, bindings de challenge (mesure, proposition, patch, scope, batch, EAH et PEC), identité/verifier/issuer, certificat et fraîcheur, révocation signée, éléments d'indépendance et consommation durable du nonce. Le trust-policy resolver et le verifier natif exigent une policy reconnue, une preuve d'indépendance à neuf clauses liée par signature, trois catégories physique/cryptographique/administrative, un certificat, une snapshot de révocation fraîche et un registre anti-rejeu durable. Aucun producteur indépendant reconnu n'a fourni de bundle; BUILD09 n'a collecté ni signé ni importé une preuve réelle. Les tests de challenge, mesure invalide, mismatch, challenge périmé et bundle absent restent des cas de laboratoire négatifs.

EAH exige un envelope et PEC canoniques, EAH recalculé identique, approbation humaine native liée exactement à cet EAH/scope, identité et mandat applicables et fraîcheur. PRE ne décide qu'après binding complet et C132 recevable; POST requiert une exécution réelle, PRE ALLOW canonique et les bindings EAH/approval/batch/child/test; Binder requiert un reçu canonique d'une telle exécution. La matrice fournit les préconditions et actions externes nécessaires. Aucun de ces HOLD n'a arrêté les constructions indépendantes.

Le complément BUILD08 des 22 SKIP est copié sans modification dans `BUILD07_SKIP_CLOSURE_MATRIX.json`: un PRE positif et 21 scénarios POST conditionnés par le fixture partagé. La cause exacte demeure PRE authentique `HOLD/RULELESS_VOTE_CANNOT_AUTHORIZE`, canal de mesure C132 `NOT_PROVIDED`, count 0. Le test négatif direct sans binding couvre le refus POST sans ALLOW; les 21 cas dépendants n'ont pas été réécrits dans cette campagne.

## Validation

Régression BUILD09/07/08, admin BUILD06, C655/S22, C132, PRE/POST et authenticité C357: **136 PASS, 22 SKIP, 0 FAIL**. Suites additionnelles Obsidure/provenance/réparation historique: **48 PASS, 0 SKIP, 0 FAIL**, plus 50 sous-tests. Total sur les deux commandes ciblées: **184 PASS, 22 SKIP, 0 FAIL**, 50 sous-tests PASS. Ventilation identifiée dans `TEST_REPORT.json` et sortie exacte dans `TEST_TRANSCRIPT.txt`. Ce n'est pas un rejeu global BUILD01–08.

Les qualificatifs syntaxe, tests et conservation sont techniques. L'indépendance de validation n'est pas démontrée par deux fonctions dans le même processus; la qualification indique explicitement `NOT_DEMONSTRATED`. Aucun résultat technique n'est un verdict KX108.

## État

KX108_ONLY, autorité KX108 inchangée, Sigma consultatif; aucune souveraineté Obsidure/Brody/frontend; aucun effet client; aucune activation. FREEZE, RELEASE et VOIE_B restent HOLD. Les preuves synthétiques sont identifiées comme telles.

Rejeu final reproductible exécuté via REPLAY_BUILD09.ps1: 184 passed, 22 skipped, 50 sous-tests passed, 0 failed en 7,87 s.

HEAD et concurrence: BUILD09 a commenc? sur 40cf8735af3cdd6d63a45d0f9dcadcef8d9da0f7. Le reflog final montre les commits V7 f062119 puis V8 01c0f4a de Command Center pendant la campagne; leurs diffs sont dans la console AGY. Ils ont ?t? pr?serv?s, non annul?s ni modifi?s par BUILD09. HEAD final observ?: 01c0f4acae1e721f5862b384e1e54799933a1285. Les tests BUILD09 ont ?t? rejou?s avant ces deux commits; les diffs observ?s ne contiennent que la console.
