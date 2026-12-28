# P1-R08 — Rapport de convergence verticale

## Résultat

R08 ajoute un consommateur commun qui compose les contrats candidats déjà présents pour le contexte constitutionnel, les mandats Genesis, la lecture de l’extension C655, les flux d’information mémoire et la trace transactionnelle. Il ne crée ni autorité ni permission. Toute qualification reste candidate, et l’admissibilité d’exécution reste exclusivement à KX108.

Les compteurs constitutionnels restent ceux de R07E : 105 dispositions, 25 `FUNCTIONALLY_DEMONSTRATED`, zéro `FORMALLY_PROVEN`. Aucun statut n’a progressé parce que les nouveaux tests sont synthétiques et n’établissent ni activation souveraine ni preuve externe.

## Mode de composition réalisé

`assembly/g1_g2_runtime_v1/scripts/obsidia_p1_vertical_convergence_v1.py` :

- `resolve_vertical_authority` transmet le contexte au validateur constitutionnel, puis agrège les blocages du résolveur Genesis de mandat. Un contexte privé/juridictionnel absent reste HOLD; le scope public anonyme est limité à l’ingestion non fiable et ne reçoit aucune permission.
- `resolve_c655_candidate_authority` lit l’extension C655 via `read_candidate_mandate` en lecture seule et conserve les états non enregistrés, non ancrés C675 et non consommés C875. Il ne transforme pas le registre candidat en registre actif.
- `qualify_native_memory_retrieval` valide les invariants de l’enveloppe de lecture seule native, applique `evaluate_information_flow`, et ne restitue aucun extrait mémoire.
- `build_transaction_evidence_spine` lie les événements fournis par `transaction_id` et `binding_sha256`. Toute étape absente est `ABSENT`; une étape dupliquée ou une liaison incohérente donne HOLD.
- La CLI P1 existante reçoit `transaction spine --events <json> --output <json>`; aucune CLI parallèle n’est créée.

## Mémoire fractale

La source historique authentique `G575_OBSIDURE_PC2_VERIFY/apps/obsidia_api/brody_obsidia_native_memory.py` expose `load_native_memory_index`, `query_native_memory` et `build_native_memory_retrieval_snapshot`. Elle est explicitement en lecture seule et ne décide ni n’écrit. Elle est un lecteur natif de mémoire projet, pas une implémentation de la hiérarchie fractale décrite dans les documents P2. Le runtime P1 ne contient pas cette source et les références historiques ne fournissent pas de contrat exécutable démontré pour la mémoire fractale hiérarchique. R08 ne copie pas ce lecteur et ne le rebaptise pas. Le raccordement livré consomme seulement son enveloppe authentique lorsqu’elle est fournie; le producteur fractal authentique, les espaces individuels/organisationnels et leur cycle de vie restent non raccordés.

Aucune base réelle, aucun index personnel et aucune mémoire protégée n’ont été lus ou modifiés. Les tests emploient uniquement une enveloppe synthétique.

## Registres et Genesis

Les modules Genesis existants distinguent déclaration non signée, preuves, mandat candidat, enregistrement et activation. Le résolveur requiert un mandat `ACTIVE`, des bornes temporelles, un reçu, un état C675/C875 positif et les preuves exigées; le module vertical ne modifie aucun de ces critères. La voie de lecture C655 est candidate et non mutatrice. Le reçu G4P acquis n’a pas été relancé ni consommé à nouveau.

## Chaîne transactionnelle

Le spine R08 ne prétend pas produire les événements manquants. Il enregistre les IDs et empreintes des événements fournis, signale les étapes absentes, et refuse les doublons ou les références à plusieurs transactions. Les validateurs R06 demeurent responsables de la cohérence sémantique complète entre proposition, approbation, mesures, C132 et contexte PRE. L’approbation humaine, l’attestation C132, le verdict PRE, le résultat Writer et POST restent absents tant qu’ils ne sont pas réellement produits.

## Portée constitutionnelle

Les structures communes soutiennent les obligations liées aux juridictions et preuves d’autorité, aux flux d’information et confidentialité, ainsi qu’à la traçabilité transactionnelle. Elles ne terminent pas les 49 dispositions prioritaires encore ouvertes. Aucune progression de maturité n’est revendiquée; la matrice complète de 105 lignes est dans `P1_R08_CONSTITUTION_IMPLEMENTATION_MATRIX.md`.

## État final attendu

- G4P : preuve acquise préservée; aucun défi ni nonce rejoué.
- Genesis/G4Q/C655/C675/C875 : état candidat ou preuve externe manquante; aucune activation.
- Sigma/C132 : règles non promues; aucun vérificateur indépendant ni attestation fabriqués.
- KX108 : autorité inchangée; aucun verdict synthétique.
- Writer/POST : inactifs; aucun changement d’ACL, service ou permission hôte.
- Freeze/release : `HOLD`.

## Validation de fin de passe

- `py -3 -m py_compile scripts/obsidia_p1_vertical_convergence_v1.py scripts/obsidia_p1_admin_cli_v1.py` : PASS.
- Tests ciblés depuis `assembly/g1_g2_runtime_v1` — R08 vertical, R07A constitution, Genesis/C655, Sigma Guard C132, R06 PRE : **37 PASS**.
- Aide de la nouvelle commande `transaction spine` : PASS.
- Manifeste de reprise : 110 entrées, aucun chemin disparu. SHA-256 du manifeste : `ba0994068b6530c339e8549b757f7665971969100121cf6e763204658f5e072f`. Les nouveaux fichiers R08 sont en dehors de l’instantané initial.
- Worktree d’exécution : inchangé et propre; HEAD `064c3e87192b84cb9d7bea2770ac70c83f8f8882`.
- Worktree de construction : branche `repair/p1-governed-build-convergence`, même HEAD; aucun commit ni push.

Commande de test exacte :

```powershell
Set-Location C:\Users\User\obsidia-convergence-p1-build-repair\assembly\g1_g2_runtime_v1
py -3 -m pytest tests/integration/test_p1_r08_vertical_convergence.py tests/integration/test_p1_r07a_constitution_connections_v1.py tests/integration/test_p1_genesis_g4q_convergence_v1.py tests/integration/test_sigma_guard_independent_attestation_v1.py tests/integration/test_p1_r06_transaction_convergence_v1.py -q
```

Fichiers R08 ajoutés : `P1_R08_WIP_MANIFEST.json`, `P1_R08_VERTICAL_CONVERGENCE_REPORT.md`, `P1_R08_AUTHORITY_DEPENDENCY_MATRIX.md`, `P1_R08_HUMAN_INTERVENTION_SEQUENCE.md`, `P1_R08_CONSTITUTION_IMPLEMENTATION_MATRIX.md`, `assembly/g1_g2_runtime_v1/scripts/obsidia_p1_vertical_convergence_v1.py`, `assembly/g1_g2_runtime_v1/tests/integration/test_p1_r08_vertical_convergence.py`. Le fichier existant `assembly/g1_g2_runtime_v1/scripts/obsidia_p1_admin_cli_v1.py` reçoit uniquement la commande candidate `transaction spine`.
