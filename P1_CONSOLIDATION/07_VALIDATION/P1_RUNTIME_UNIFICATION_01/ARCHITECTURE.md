# Runtime P1 réunifié : architecture réelle

Un seul service, une seule base, un seul ordonnanceur. Ce qui vient d'EXPLOITATION y entre comme **étapes de mission**, pas comme système à côté.

```
besoin (5 classes)                                obsidia_p1_need_translation_v1
  └─ contrat métier : étapes, rôles, `operation`  obsidia_p1_business_workflow_v1
       └─ représentation intermédiaire, puis workflow natif
            └─ mission persistante                obsidia_p1_client_service_v1 + obsidia_p1_service_store_v1
                 └─ ordonnanceur (baux, reprise)  obsidia_p1_scheduler_v1
                      └─ étapes                   obsidia_p1_workflow_functions_v1
                           ├─ étapes natives : outils, processus, besoins, Obsidure
                           └─ étapes métiers      obsidia_p1_business_domains_v1
                                ├─ opérations et domaines   obsidia_udip_contract_v1, obsidia_udip_packs_v1
                                └─ contraintes et graphe    obsidia_udip_composition_v1
                 └─ accord d'une personne → proposition → porte KX108 : HOLD
```

## Qui fait foi

| Sujet | Référence unique |
| --- | --- |
| Organisations, identités, responsabilités, mandats | organisation native versionnée |
| Missions, workflows, accords, preuves, journal | service et son magasin |
| Ordonnancement, reprise, réservations | ordonnanceur natif |
| Ressources | porteurs natifs, consultatifs |
| Traduction | traducteur natif, cinq classes |
| Domaines et opérations métiers | registre issu d'EXPLOITATION |
| Décision | KX108 |

## Les sept étapes métiers

| Étape | Rôle |
| --- | --- |
| `logiciel.lire` | lire ce qu'un logiciel a exporté ; SQL en lecture seule, en mémoire |
| `metier.operer` | traduire une opération avec l'identité, le mandat et les preuves du service |
| `metier.contraindre` | évaluer des règles typées, ramener les unités, composer plusieurs domaines |
| `composition.qualifier` | vérifier que chaque opération vient bien de son étape, qualifier l'ensemble |
| `sigma.aviser` | avis consultatif |
| `capacite.rechercher` | essayer les capacités présentes sur un exemple avant d'en construire une |
| `proposition.presenter` | présenter à une personne ; accord toujours exigé |

## Trois règles du raccordement

1. **Un mandat ne se déclare pas.** Il est tenu par une affectation active et datée, ou transmis par une délégation. Il est relu à la création, avant l'exécution et après chaque changement d'organisation.
2. **Une preuve est une étape faite.** Nommer une étape qui n'a pas abouti est refusé.
3. **Une contrainte se calcule.** « Satisfaite » n'est jamais lu dans l'entrée.

Dépendances, bases ouvertes et rôle de chaque module : `ORGANES.json`, relu dans le code. Une base durable existe dans un seul organe du runtime. EXP-04 et les campagnes conservées ouvrent des bases jetables pour leurs propres essais.
