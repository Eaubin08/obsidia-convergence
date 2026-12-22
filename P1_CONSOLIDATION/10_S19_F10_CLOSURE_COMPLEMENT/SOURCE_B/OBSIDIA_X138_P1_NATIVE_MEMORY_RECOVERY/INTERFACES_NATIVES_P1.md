# Interfaces natives P1

## Producteurs

- `live_session_memory.py` : état de session et contexte de continuité.
- `persistent_fractal_memory.py` : construction, validation, persistance, restauration, projection et association de checkpoints.
- `brody.memory.fractal` : validation des liens fractals avec preuve.
- `brody.memory.ars_ard` : snapshot et projection des relations temporelles/symboliques.
- `multidimensional_memory.py` : projection multidimensionnelle.
- `automatic_fractal_activation.py` / `automatic_tree_bindings.py` : activation et rattachement automatique, avec limites déclarées.

## Consommateurs

- `memory_native_cognitive_join.py` : assemble le contexte mémoire pour le tour cognitif.
- `memory_tree_consumption.py` : transforme les associations d'arbres en contexte bounded.
- `individual_navigation.py` : navigation à portée individuelle.
- `session_orchestrator.py` : consomme le join et publie des signaux advisory.
- `brody.memory`/`brody.cognition` : organes historiques réutilisés.

## Interfaces historiques

Les six fonctions historiques sont toujours canoniques dans la construction avancée et ne sont pas remplacées par un alias vide. Elles vivent dans `persistent_fractal_memory.py` aux lignes consignées dans `MATRICE_CAPACITES_MEMORIELLES.json`.

`F10`, `ARS/ARD`, `Sigma`, `Kernel Router` et `KX108` apparaissent comme producteurs/consommateurs de signaux ou frontières. Seul `KX108_ONLY` est autorité de décision. Les signaux mémoire sont advisory et ne doivent ni émettre un acte, ni muter le kernel, ni promouvoir une connaissance sans preuve/admission.

## Contrats de sécurité

Les bindings et manifestes inspectés déclarent `readonly`, `advisory_only`, `memory_write=false`, `emits_act=false`, `decision_authority=KX108_ONLY` et `FREEZE=HOLD`. Les champs doivent être vérifiés au runtime PC1 ; leur présence textuelle n'est pas une preuve d'exécution.

## Interfaces non disponibles ou non prouvées

- source Git individuelle de la copie avancée ;
- transfert frais inter-processus sur PC1 ;
- révocation de mandat propagée à tous les consommateurs ;
- séparation organisationnelle complète et confidentialité inter-juridictions testées de bout en bout ;
- admission automatique de connaissances ; les manifestes la maintiennent désactivée.
