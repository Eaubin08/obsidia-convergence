# P1 — Fermeture des 26 échecs (23/12/2026)

Bilan des 26 échecs : **8 fermés** (G4C 1, article 11 : 4, dispositions S30 : 1, décisions constituantes : 1, Playwright : 1), **14 requalifiés en monde réel** (G4E 10, G4H 3, G4I 1 : tests d'origine conservés, équivalents verts), **3 ouverts** (divergences de version du binder), **1 à rejouer par le Fondateur**. Total 26. Aucun test n'a été supprimé ni transformé en SKIP ; aucun moteur souverain modifié.

| Famille | Nombre | Cause établie | Traitement | État |
|---|---|---|---|---|
| G4C | 1 | La liaison POST exige que le contrat de test du PRE soit celui de l'enveloppe et de la liaison ; la fixture de novembre 2026 portait « synthetic ». | Fixture : le contrat de test du PRE est reporté dans l'enveloppe et la liaison. Assertions inchangées. | **Fermé** (9/9) |
| G4E / G4H / G4I | 14 | Les fixtures simulent PRE, ticket, WAL par des doubles ; la réservation C2 du 13/12 exige un PRE canonique authentique et un ticket émis par la fonction souveraine. Impossible sans fabriquer un ticket. | Tests d'origine **conservés tels quels** (toujours en échec dans le monde simulé). Les mêmes fautes sont rejouées au même endroit dans le monde réel S34 : `test_g4o_on_s34_world.py` (14 tests, 14 verts). | **Requalifié** (14/14 en monde réel) |
| Article 11 | 4 | `ARTICLE11_NATIVE_BRODY_CLAIM_ENGINE_MISSING` : le moteur de claims Brody du dossier `10_S19_F10_CLOSURE_COMPLEMENT/QUARANTAINE` n'était pas dans le candidat. | Dossier versé (755 fichiers, 11 Mo). Aucune disposition modifiée. | **Fermé** |
| Dispositions S30 | 1 | Même dépendance. | Même traitement. | **Fermé** |
| Décisions constituantes | 1 | Le test codait une expiration en dur au 20/12/2026 (`CONSTITUENT_POLICY_AUTHENTICATION_STALE` depuis cette date). | Expiration relative à l'horloge du test (+30 jours). Aucune règle de vérification changée. | **Fermé** (7/7) |
| Playwright | 1 | Chromium déjà installé ; l'isolation de `LOCALAPPDATA` le masquait. | Jonction vers le dossier des navigateurs dans `p1 qualification verifier`. | **Fermé** |
| Divergences de version du binder | 3 | Le replay durci du 25/11 exige un PRE authentifié par HMAC et cohérent avec son enveloppe canonique ; la fixture `r8_b3_fixture_upstream.py` (19/11) écrit un PRE à la main, sans authentifiant. | Non fermé : il faut produire le PRE de la fixture par le pipeline natif (réécriture de fixture), non réalisé. | **Ouvert** |
| Précondition du Fondateur | 1 | Relit votre enregistrement PRE et votre clé K1. | Commande préparée (`P1_FOUNDER_REPLAY_COMMANDS.md`). | **À rejouer par le Fondateur** |

Écart reconnu (G4E/G4H/G4I) : dans le monde réel, une faute POST après mutation appelle bien le rollback (une fois), mais le rollback natif **refuse sans décision POST valide** (`ROLLBACK_REFUSED_POST_DECISION_INVALID`) ; l'issue est donc la quarantaine fermée, pas la restauration que supposait le double. Cette règle est affirmée par `test_c2_pilot.py` lui-même. Les tests portés vérifient ce que le natif garantit : un seul appel au rollback, jamais d'éligibilité à la revue de commit, autorité KX108_ONLY, quarantaine si non restauré, observation G4I sans aucune autorité.
