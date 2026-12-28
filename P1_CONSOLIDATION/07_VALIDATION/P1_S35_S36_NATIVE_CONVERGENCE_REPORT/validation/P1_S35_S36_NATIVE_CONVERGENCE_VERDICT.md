# P1 S35/S36 - verdict technique

**Verdict: PARTIAL BUILD, qualification HOLD.** Les modifications sont dans le runtime canonique. FREEZE et RELEASE restent HOLD.

## Construit

- C2 transmet le meme ticket KX108 PRE deja consomme et verifie ses enregistrements de nonce avant de preparer le WAL.
- Le WAL K1 authentifie, enrichi d'une liaison C2, est durable avant ACT. La mutation et la restauration appellent l'ecriture K1 par handle Windows stable.
- Le chemin POST publie FINALIZING avant l'evaluation. POST ALLOW utilise les recus natifs de finalite K1. POST HOLD/BLOCK authentique permet la restauration uniquement apres verification des scelles et du resultat de rollback; un recu negatif C2 authentifie est ecrit et aucun COMMITTED positif n'est publie.
- Au demarrage, C2 delegue la recuperation d'un WAL PREPARED a K1. Un recu negatif authentifie deja publie peut etre reconcilie apres verification du POST, du rollback persiste et de l'etat preimage par handle stable. Un FINALIZING sans preuve valide reste en HOLD/quarantaine.
- 5 tests unitaires couvrent les barrieres de finalite et les refus/reprise fail-closed.

## Qualification mesuree

- Regression globale: **732 passed, 124 skipped, 146 subtests passed, 0 failed**.
- C2/D6/D7 cibles: **18 passed, 78 skipped, 0 failed**; les 78 cas C2/K1 sont bloques en amont par le PRE.
- Connexions S33/autorites: **67 passed**; noyau S33/D2, D5/D7/D8 et G4Q cibles: **39 passed**. Les 5 sources runtime epinglees du laboratoire D1 sont identiques aux empreintes courantes. La qualification D1 reste de laboratoire.
- Volume constitutionnel cible: **7 passed**; aucun statut constitutionnel promu.
- Rejeu des sept suites SKIP: **52 passed, 124 skipped**. Les **124/124 nodeids** du rapport S35-A sont apparies au JUnit actuel. Les skips sont conserves avec leurs motifs.

## Dependances et blocages

Le PRE canonique authentique est `HOLD / RULELESS_VOTE_CANNOT_AUTHORIZE`; les mesures C132 independantes requises sont absentes. Aucune cle experimentale, aucun faux ALLOW et aucun ACT reel n'ont ete introduits. Cela bloque la qualification physique Windows de C2, le replay D6/D7 de bout en bout et la levee legitime des 124 SKIP.

Le code de reconciliation d'un recu negatif apres interruption est raccorde, mais son cas de redemarrage Windows n'est pas qualifie physiquement. Les 13 demonstrations de remplacement et 6 assertions POST historiques n'ont donc pas ete rejouees individuellement.

Les resultats S33-D1/D2, D6/D7 et S35-A restent des niveaux de preuve experimentaux lorsqu'ils viennent de campagnes de laboratoire. Il n'y a pas d'attestation externe independante ni de demonstration anti-rollback globale.

## Etat final

**Construction locale: avancee. Qualification native globale: 732 PASS et 124 SKIP conditionnels. Qualification physique C2 et attestation independante: non demontrees. FREEZE = HOLD; RELEASE = HOLD.**

Le patch source est limite aux fichiers runtime C2/K1 directement touches et au nouveau test. Les deux fichiers C2 portaient deja des modifications WIP avant cette mission; leur patch depuis HEAD inclut ces modifications preexistantes, identifiees dans `BASELINE_WIP_SCOPE.txt`. Aucun commit/push/reset/stash n'a ete effectue.
