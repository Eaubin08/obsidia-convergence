# Intégration AGY

AGY conserve la propriété du Command Center et poursuit V5. AGY peut consommer `obsidia_product_governed_execution_v1` comme couche de validation et de préparation non souveraine.

1. Construire un contrat complet avec `mission_id`, objectif, scope, agent, outils, skills, ressources, environnement, références de source et `effect_policy=NO_CLIENT_REAL_EFFECT`.
2. Appeler `validate_mission_contract` avant toute préparation.
3. Utiliser `evaluate_operation` pour INSPECT, PREPARE, VERIFY. RESUME exige les preuves de checkpoint et de source.
4. Raccorder un composant natif via `invoke_native` seulement avec ses préconditions observées. Transmettre son résultat verbatim, y compris les refus. Ne jamais fabriquer une approbation ou un verdict.
5. Laisser le driver natif existant imposer l'approbation humaine EAH exacte et KX108_ONLY. Ne pas appeler de mutation client depuis le Command Center.

Ce contrat n'accorde aucun droit d'activation métier ni d'autorité souveraine.
