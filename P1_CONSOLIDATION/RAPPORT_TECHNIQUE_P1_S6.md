# OBSIDIA P1-S6 — rapport technique

## État de reprise

Point de départ : checkpoint S5 dans `00_DIRECTION/CHECKPOINT_GLOBAL.json`, branche `repair/p1-governed-build-convergence`, HEAD `064c3e87192b84cb9d7bea2770ac70c83f8f8882`. Les changements S6 touchent les seuls contrôles locaux C132 et C875 ainsi que leurs tests d’intégration. Les sources historiques, les preuves G4P/Genesis et les registres actifs n’ont pas été réécrits.

## Raccordements appliqués

### C655 / C675 / C875

C875 compare maintenant les empreintes exactes de tous les mandats reçus avec la map complète signée par C675, son nombre d’éléments, l’empreinte de l’extension et sa version. Il refuse les jeux d’enregistrements mélangés, les fenêtres de mandat invalides ou futures, une révocation/suspension explicitement déclarée et un mandat `ACTIVE` sans état de révocation vérifié. Chaque résolution produit une empreinte déterministe de ses entrées.

Le parcours S5 continue d’utiliser le registre natif C655 et le publisher natif C675 dans un laboratoire jetable. Le test confirme l’état complet initial, puis constate que l’ajout d’un mandat invalide l’ancrage antérieur pour l’état courant. La signature historique demeure vérifiable, mais ne rend pas cet ancrage actuel.

Le contrat local ne définit pas d’événement souverain de révocation de mandat, ni de consommateur de sa preuve. Les opérations du publisher C675 ne constituent pas une politique de révocation de mandat. Un état révoqué explicite est refusé; l’absence d’un contrat de révocation ne peut pas être traitée comme « non révoqué ». Les actes `ACTIVE` restent bloqués tant qu’une telle preuve n’est pas définie et reconnue.

### C132

Le registre candidat interdit les mises à jour et suppressions ordinaires des entrées consommées et événements, impose un numéro d’événement séquentiel et vérifie que chaque événement correspond à la ligne anti-rejeu liée (nonce haché, certificat, challenge et date). Le checkpoint vérifie la chaîne, la tête, les comptes et la racine Merkle. L’export est create-only et ne remplace jamais un fichier existant.

Le contrôle retourne les trois états distincts : `LOCAL_INTEGRITY_VERIFIED`, `EXTERNAL_ANCHOR_PENDING`, `ANTI_ROLLBACK_NOT_PROVEN`. Un reçu signé fourni de l’extérieur peut être vérifié cryptographiquement et comparé au checkpoint exact. Une clé fournie par l’appelant reste non reconnue; cette interface ne simule ni témoin indépendant ni matériel sécurisé.

Une base SQLite complète, ses triggers, ses chaînes de hashes et ses exports peuvent tous être restaurés ensemble. Ils détectent des altérations locales courantes, mais ne prouvent pas la résistance à la restauration d’une ancienne copie. Cette garantie exige un témoin indépendant reconnu dont l’état monotone est préservé hors de cette copie, ou un composant matériel répondant à cette exigence et une preuve authentifiée de son état.

## G4Q, Sigma, PRE, Writer et POST

Le contrat G4Q demeure fermé tant que la racine constituante n’est pas reconnue et configurée. Aucun chemin CLI ne transforme une clé fournie en racine. Le dossier fondateur distingue racine interne, émetteur civil, registrar C655, publisher/témoin C675, vérificateur indépendant C132 et autorité d’exécution.

Les neuf règles Sigma restent candidates. Aucun vote, statut candidat ou succès de test ne les promeut. Le chemin PRE authentique est documenté; cette passe n’appelle pas KX108 et n’invente pas d’approbation. Writer et POST restent désactivés.

## Résultats de validation S6

- Intégrations concernées : **22 PASS, 0 échec/erreur**.
- Commande depuis `assembly/g1_g2_runtime_v1` : `python -m pytest -q tests/integration/test_p1_genesis_g4q_convergence_v1.py tests/integration/test_p1_s4_authority_chain_v1.py`.
- Journal : `07_VALIDATION/P1_S6_TARGETED_REGRESSION_67b407b9d226409f90bc8be43b2bd113.log`.
- Les comptes globaux S5 restent les derniers comptes globaux : P1 **427 PASS / 5 SKIP**, runtime **485 PASS / 130 SKIP**. Aucune régression globale n’a été relancée; les 124 parcours C132 restent conditionnels.
- Aucune signature humaine, ratification, promotion, fusion, publication souveraine, mutation de registre réel ou activation n’a été exécutée.

## Blocages réels et prochaine décision

Les contrôles locaux de cohérence et d’intégrité déterminés par les contrats sont construits. Restent : décision constituante et configuration de la racine, politique d’admission, preuve civile d’un émetteur reconnu, autorité d’origine C655, reconnaissance du publisher C675, définition/reconnaissance du contrat de révocation C655, vérificateur indépendant C132, ancrage anti-rollback externe ou matériel, validation juridique et autorisation PRE KX108.

Le prochain acte utile du fondateur est la revue du tableau `DECISIONS_FONDATEUR_A_TRANCHER.md`. Les preuves qui doivent provenir d’un issuer, d’un vérificateur ou d’un service externe sont détaillées dans `PREUVES_EXTERNES_A_OBTENIR.md`. PC2 n’est pas nécessaire à ces raccordements.

État : `FREEZE=HOLD`, `RELEASE=HOLD`, `KX108_AUTHORITY=UNCHANGED`, `SIGMA_POLICY=UNCHANGED`, `CONSTITUTION_RATIFIED=FALSE`, `G4Q=HOLD`, `LEGAL_VALIDATION=PENDING`.
