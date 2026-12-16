# P1 Product BUILD11 — rapport

## État

BUILD11 isole le rejeu natif sur `p1-native-build11`, basé sur le commit publié BUILD10 `f224592318bac54189c94895921a966f07b45749`. La branche native ne dépend plus de fichiers présents dans `frontend_v12` pour régénérer les artefacts BUILD10 : les cinq JSON AGY V8 requis sont gardés comme instantanés documentaires historiques, avec les octets et empreintes d'origine, et explicitement non canoniques. Le générateur BUILD10 les résout depuis le répertoire BUILD11 après vérification des empreintes.

Le générateur V8 des cinq instantanés n'a pas été retrouvé dans le commit V8 ni dans les livrables BUILD10 examinés. L'origine exacte et l'empreinte sont établies; leur autorité est documentaire seulement et leur propriétaire fonctionnel n'est pas résolu. Les sources constitutionnelles authentiques et leurs propres sources de provenance restent séparées.

## Régressions

Le rejeu historique exact après fermeture des fixtures et dépendances atteint **263 PASS, 5 FAIL, 21 erreurs, 50 sous-tests PASS**. Les 24 FAIL initiaux sont réduits à cinq sans changer les assertions : 12 tests authenticated-admin étaient dus au fixture BUILD05 manquant; les tests G4P et OS3 dépendaient de fichiers natifs absents; les tests S11 manquaient de leurs dépendances de test/Merkle. Ces groupes sont maintenant rejouables et passent. Les résultats détaillés sont dans `REGRESSION_REPLAY_FINAL.txt`.

Les quatre FAIL Sigma restent une divergence de version entre la branche native et le worktree concurrent : les changements Sigma WIP portent le canal de mesures C132 jusque dans PRE/KX108 et sont donc susceptibles d'affecter l'entrée du mécanisme souverain. Ils ne sont pas copiés ni fusionnés. Le cinquième FAIL PRE reçoit le HOLD authentique `RULELESS_VOTE_CANNOT_AUTHORIZE` au lieu du ALLOW attendu par le test. Les 21 erreurs de setup POST sont dépendantes d'une fixture PRE ALLOW qui ne se produit pas; elles restent des erreurs, pas des SKIP. Aucune règle PRE/KX108 ni assertion n'a été modifiée.

Le premier balayage global de `assembly/g1_g2_runtime_v1/tests` a donné 577 PASS, 56 FAIL et 75 erreurs, 146 sous-tests PASS. Ce balayage plus large comprend des suites hors campagne et ne remplace pas la suite historique ciblée. Son transcript complet a été trop volumineux pour être retenu en sortie console; ne pas en déduire une qualification générale. Le résultat ciblé reproductible est celui ci-dessus.

## Contrôles adversariaux BUILD11

Le précontrôle natif de ressources refuse les ressources non déclarées ou interdites et maintient HOLD sans mandat natif. Il s'agit d'un contrôle applicatif avant opération, pas d'une isolation du système d'exploitation. Ne revendique ni confinement effectif ni effet exécuté. La preuve et la limite sont détaillées dans `FORBIDDEN_RESOURCE_ENFORCEMENT_REPORT.json`.

Le parcours anti-rejeu réutilise le registre natif de nonces ticket (`ticket_store.reserve_ticket_nonce`) et l'ordre authentique de vérification PRE, nonce, marqueur d'usage et commit. Les tests laboratoire couvrent la répétition de nonce et de demande, la substitution de contexte, l'identifiant de reçu absent/invalidé et l'absence d'effet. Aucun ticket positif ni autorisation n'a été fabriqué. Le rejeu probatoire de reçu demeure une consultation en lecture seule, distincte de la répétition d'un effet.

## C132 et autorité

Neuf mesures/règles candidates sont définies dans les preuves historiques; aucune mesure indépendante recevable n'a été obtenue dans cette campagne. Restent les conditions d'émetteur/vérificateur admis, identité machine, fraîcheur/révocation, scope lié, preuve d'indépendance, provenance, intégrité, nonce durable et validation native. PRE demeure HOLD; EAH et binding authentifiés absents; aucun POST positif ni Binder positif revendiqué. Voir `C132_QUALIFICATION_REPORT.json` et la matrice des préconditions.

## Périmètre commercial

La matrice conserve les 15 fonctionnalités commerciales historiques et les trois dimensions du livre blanc. Les définitions de maturité sont évaluées séparément : définie, construite, raccordée, testée en laboratoire, qualifiée, ou bloquée par preuve, décision humaine ou dépendance. La couverture de tests n'est pas assimilée à la disponibilité commerciale. Le document de périmètre commercial daté 2026-12-09 n'est pas présent dans la base publiée inspectée et est déclaré manquant plutôt que reconstitué.

## Publication

État de publication, commit BUILD11, empreinte de tous les livrables, branche distante, liste de fichiers et vérification du rejeu propre sont consignés dans `FINAL_RECEIPT_BUILD11.json` et `NATIVE_CLEAN_REPLAY_REPORT.md`. Les sources constitutionnelles ne sont pas modifiées; aucune interface console n'est importée ou modifiée. Résultat final conservé : `NOT_GRANTED`, `NOT_APPLIED`, `FREEZE=HOLD`, `RELEASE=HOLD`, `VOIE_B=HOLD`.
