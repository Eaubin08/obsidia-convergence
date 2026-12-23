# P1 — Matrice des garanties opérationnelles (P1-OPERATIONAL-01)

SIMULATION ORGANISATIONNELLE DE LABORATOIRE sur données fictives (sauf l'observation Obsidia, réelle et en lecture seule) : ce n'est PAS une qualification de production

| # | Garantie | Mécanisme natif | Preuve | Limite |
|---|---|---|---|---|
| G01 | Aucune autorité fabriquée | scan de chaque sortie de commande (authority_granted, execution_authorized, action_ticket_issued, delegation_activated, mandate_activated, registry_mutated… à vrai) ; aucun PRE ALLOW, ticket ni mandat parent créé | 0 détection sur 78 étapes (rejeu) et 0 sur les 3 sessions ; C2-04 : délégation « examen externe requis », mandat parent jamais fabriqué (étapes C2-04 : toutes conformes) | laboratoire fictif |
| G02 | Les refus légitimes sont des résultats attendus | codes de sortie 2 vérifiés avec motif | 15 refus attendus, tous conformes (acteur doublon, auto-délégation, fenêtre inversée, état de droit invalide, perte d'une fonction protégée, écriture non autorisée, mandat sans droit, candidat arbitraire, reprise sans décision…) | un refus prouve le refus, pas l'absence de contournement ailleurs |
| G03 | Persistance après arrêt | un NOUVEAU processus par étape ; état dans un environnement persistant | 3 sessions séparées (37 + 29 + 12 étapes) : état final identique au rejeu d'un seul tenant (ff5b156512984262…) | environnement local, un seul poste |
| G04 | Reprise après redémarrage | session de mémoire persistée puis retrouvée par un nouveau processus ; mission bornée reprise par son état persisté | étapes C5-01, C5-02, C5-03, C5-04 : toutes conformes ; registre cognitif et autorité des preuves NON restaurés | reprise d'une mission bornée sous décision de LABORATOIRE (référence fictive) |
| G05 | Continuité de l'état et détection d'altération | empreinte de l'organisation et tête de journal après chaque étape ; rupture détectée au démarrage d'une session | 0 rupture sur 3 sessions ; test d'altération : rupture détectée et code 1 (test_campaign_replay_persists_state…) | détecte une altération de l'organisation, pas de tout fichier |
| G06 | Conservation des droits et des limites | affectation révoquée et délégation expirée relues par les opérations natives dans une session ultérieure | étapes C5-05, C5-06 : toutes conformes ; REVOKED_DECLARED et EXPIRED_DECLARED conservés | états déclarés, non souverains |
| G07 | Délégation temporaire, révocation, suspension et levée | fenêtre de validité évaluée par `--at` ; états DECLARED_ACTIVE / SUSPENDED_DECLARED / REVOKED_DECLARED | étapes C2-01, C2-04, C2-05, C2-06, C2-07, C2-08, C2-09, C2-10, C2-11 : toutes conformes | déclarations candidates |
| G08 | Conflit de responsabilités (séparation des tâches) | politique native MUST_DIFFER ; vérificateur = demandeur | étapes C2-13, C2-14, C2-15, C2-16 : toutes conformes : SEPARATION_OF_DUTIES_CONFLICT détecté puis résolu | une seule politique de séparation dans le modèle de laboratoire |
| G09 | Dépassement de périmètre | capacité exigée non déclarée : aucun candidat déclaré apte | étapes C2-17, C2-18 : toutes conformes : EXPLICIT_CAPABILITY_CLAIM_MISSING, INSUFFICIENT_INFORMATION | capacités déclarées, non authentifiées |
| G10 | Modification des objectifs et traçabilité | objectif modifié, ancienne version conservée, comparaison des états | étapes C2-19, C2-21, C2-22 : toutes conformes | la comparaison d'objectifs textuels passe par le fichier d'objectifs, pas par le hachage de mission |
| G11 | Détection d'incidents structurels | analyse native : cycle de dépendance, tâche bloquée, ressource indisponible, redondance suspectée | étapes C3-02 : toutes conformes | sources déclarées ; une similarité reste SUSPECTÉE |
| G12 | Optimisation mesurable avec conservation | écarts avant/après (LAB_MEASURED) ; refus si une fonction protégée est perdue | étapes C3-03, C3-04 : toutes conformes : délai 10→7 jours, erreurs 8→5 ; gain 10→3 jours refusé car perte du contrôle à quatre yeux | mesure sur fixture fictive : aucun gain métier démontré chez un client |
| G13 | Construction candidate confinée et testée | exécuteur Obsidure natif + tests fonctionnels en confinement WSL ; réparation d'une fonction avec conservation des fonctions protégées | étapes C4-05, C4-06, C4-09 : toutes conformes | confinement PARTIEL ; aucune application |
| G14 | Candidat arbitraire refusé même sans confinement | liste blanche de calcul pur | étapes C4-07 : toutes conformes : REFUSED_STATIC_SCREEN | la liste blanche n'est pas un confinement |
| G15 | Mission bornée : suspension, décision, remplacement | HOLD natif, décision de laboratoire, successeur lié | étapes C4-14, C4-15, C4-16, C4-17, C4-18, C4-19, C4-20 : toutes conformes | décision de laboratoire, référence fictive |
| G16 | Audit et traçabilité | chaîne de versions de l'organisation vérifiée à chaque cycle | chaîne intacte : True ; 19 entrées dans le journal conservé | journal local |
| G17 | Reproductibilité | rejeu dans un environnement neuf : empreinte normalisée identique | rejeu 1 (temporaire), rejeu 2 (temporaire) et rejeu persistant : empreinte 41c35abe65c4c7c3… identique ; les 3 sessions donnent le même état final | déterminisme observé sur ce poste |
| G18 | Conservation des fonctionnalités | critères de couverture des 15 fonctionnalités relus à la fin de la campagne | étapes C5-12 : toutes conformes : `fonctions criteres` toujours conforme | les parcours complets se rejouent par `fonctions parcours` |
| G19 | Cas Obsidia : lecture seule | Git non modifiant en liste blanche ; aucune écriture hors dossier neuf ; aucun agent contacté | 11 étapes conformes ; état Git inchangé pendant l'observation : voir le reçu ; test de lecture seule (commandes de modification refusées avant exécution) | la machine fixe n'est pas observable ; seuils déclarés, pas des règles du noyau |
| G20 | Aucun pouvoir de sanction | fonctions candidates sans sanction ; demande de sanction autonome refusée | 6 tests (test_p1_faults_responsibility_chain_v1) dont inventaire négatif | examen contradictoire, mesures et application ABSENTS |

## Reçus (empreintes SHA-256)

- `RECU_session_1_C1_C2.json` : `145be85de5fb48525f70df49eddc6d9d039a95cb817fcee12c01cfc9da7f61b5`
- `RECU_session_2_C3_C4.json` : `61d034d05479d1b03d51706b7336bf3de0a408ce5b6a6f5fdfc9d77a42e7e434`
- `RECU_session_3_C5.json` : `622d410e31128598848e81a2521d211921d048623195807052d224d1714307a0`
- `RECU_rejeu_complet_independant.json` : `396793328143d299a3fd74f1f57a549d2406463c2a990f9089793b824c4793be`
- `RECU_cas_obsidia_lecture_seule.json` : `0845fec4c9a9d58e0e06e6e5f058b52f56b56f1a53d5372320e0f00a9ee327d8`

## Rejeu

`python assembly\g1_g2_runtime_v1\obsidia_p1_cli_v1.py fonctions campagne rejouer <chemin absolu>\P1_QUALIF_CAMPAIGN_V1.json --dossier <dossier neuf absolu>` ; reprise : `--reprendre --cycles C3,C4`. Écarts constatés : aucun.
