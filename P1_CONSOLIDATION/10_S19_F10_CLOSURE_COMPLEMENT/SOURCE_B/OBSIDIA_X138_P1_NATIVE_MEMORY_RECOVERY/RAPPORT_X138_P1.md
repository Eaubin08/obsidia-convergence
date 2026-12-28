# Audit ciblé X138 — périmètre natif P1

Date d'audit : 2026-12-10. Régime : audit/export en lecture seule. `KX108_ONLY`, `FREEZE=HOLD`, `RELEASE=HOLD`.

## Verdict

La construction la plus avancée retrouvée est la copie exacte X138/X143 située sous `x143-ucr29-correction-preparation/exact_canonical_copy`, issue de la lignée X138–X144. Elle contient une chaîne native de mémoire nettement plus complète que le dépôt Git authentifiable, mais elle n'est pas elle-même un dépôt Git : sa provenance individuelle n'est donc pas authentifiée par commit.

Le dépôt Git authentifiable est `C:\Users\Aubin\source\obsidia-brody`, remote `https://github.com/Eaubin08/obsidia-x108-proofs.git`, branche `codex/brody-p6-r1-resource-audit-20261106`, commit `9962f2c06852cedbf5c3849b7684591963801b36`. Son arbre de travail est fortement modifié localement et ne contient pas les six fonctions historiques de checkpoint recherchées.

## Ce qui est réellement construit

Présent dans la copie native avancée :

- `persistent_fractal_memory.py` avec les six fonctions historiques : `build_fractal_checkpoint`, `validate_checkpoint`, `persist_fractal_checkpoint`, `reload_fractal_checkpoint`, `project_checkpoint_continuity`, `associate_checkpoint` ; elles sont présentes respectivement aux lignes 201, 216, 283, 396, 446 et 562 de la copie X143 inspectée.
- Checkpoint adressé par SHA-256, publication immuable sans écrasement, sauvegarde explicite, restauration et filtre de preuve intersession.
- `live_session_memory.py`, `memory_native_cognitive_join.py`, `multidimensional_memory.py`, `memory_tree_consumption.py`, `automatic_fractal_activation.py`, `automatic_tree_bindings.py`, `individual_navigation.py` et `individual_memory_point_cloud.py`.
- Organes historiques `brody.memory.fractal` et `brody.memory.ars_ard`, plus `swarm`, `memzum`, point cloud 21D et arbres cognitifs.
- Bindings JSON et manifestes T10/C07 originaux, avec hashes de fichiers annoncés par la construction.

## Ce qui est raccordé dans le code

Les rapports T10 déclarent le raccordement au tour normal et à l'orchestrateur, l'association ARS/ARD, la projection fractale, la continuité et la consommation de contexte. Le code de `session_orchestrator.py` importe la chaîne mémoire native et expose des résultats advisory.

Les rapports déclarent aussi `KX108_ONLY`, `readonly`, `memory_write=false`, `emits_act=false` pour la frontière de mémoire. Cela constitue une preuve de contrat et de câblage, pas une preuve d'activation souveraine.

## Ce qui est effectivement démontré

Les rapports UCR-25 à UCR-29 démontrent surtout des exécutions HTTP et des certifications de capacités Brody plus larges. UCR-28/UCR-29 déclarent des ablations mémoire `MEMORY_ON`/`MEMORY_OFF`, oubli d'un lien sans preuve et conservation d'un lien avec preuve. UCR-29 déclare `192/203` capacités `CERTIFIED_PASS`, `8` `CERTIFIED_HOLD`, `1` `CERTIFIED_FAIL`, `2` `CERTIFIED_PARTIAL`.

Ces chiffres ne doivent pas être extrapolés à une disponibilité P1 : les manifestes T10 eux-mêmes indiquent `functional_execution_verified=false`, `proof_authenticity_verified=false` ou `fresh_process_transfer_verified=false` pour plusieurs étapes. La construction est donc **construite et raccordée en code, partiellement démontrée par campagnes isolées, non authentifiée comme release Git canonique**.

## Couverture P1

| Capacité | État d'audit | Décision P1 |
|---|---|---|
| Conservation d'une mémoire | checkpoint explicite, SHA-256, immutabilité annoncés | indispensable, exporter |
| Restauration | reload + validation + intégrité | indispensable, exporter |
| Association identité/juridiction | `associate_checkpoint`, champs de session/gouvernance et frontières KX108 | indispensable, exporter avec contrat |
| Continuité cognitive | projection de continuité et join natif | indispensable, exporter |
| Séparation patrimoines cognitifs | espaces/identités et garde advisory présents ; séparation organisationnelle complète non prouvée | contrat + tests, ne pas déclarer complet |
| Réutilisation gouvernée | filtres de preuve, provenance, admission et accès fail-closed présents | indispensable, exporter |
| Oubli/révocation/restrictions | contrôles d'intégrité et oubli de liens sans preuve ; révocation de mandat n'est pas démontrée de bout en bout | exporter les contrats, HOLD sur opérationnel |
| Mémoire collective/procédurielle | `swarm`, `persistent_stigmergic_memory`, learning lifecycle | optionnel P1, future evolution |
| Sigma/Kernel Router/KX108 | signaux advisory et frontières référencées ; décision exclusive KX108 | dépendance de gouvernance, pas moteur mémoire |

## Manquants et risques

- Pas de provenance Git individuelle de la copie X138/X143.
- Aucun lancement de serveur ou test de ré-exécution n'a été effectué pendant cet audit afin de préserver le périmètre audit/export et d'éviter tout état actif.
- Les bases `data/native_memory`, checkpoints actifs, caches, replay states, clés/secrets et environnements virtuels sont exclus du transfert.
- La présence de fonctions de persistance ne prouve pas une continuité intersession fraîchement démontrée dans un environnement PC1.
- Les contrats de révocation de mandat, confidentialité inter-juridictions et séparation complète individuel/professionnel restent à revalider dans P1.

## Invariants observés

`KX108_ONLY` est explicitement référencé dans les rapports et code inspectés. `FREEZE=HOLD` et `AUTO_APPLY=False` sont déclarés dans UCR-28/UCR-29. Aucune source X138/Brody/KX108 n'a été modifiée par cet audit ; aucun commit, push ou Writer réel n'a été exécuté.
