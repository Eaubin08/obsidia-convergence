# Contrat d'intégration AGY BUILD09

Contrat additif aux registres BUILD07/08. API native: `obsidia_product_engineering_governance_v1`.

- `make_engineering_contract` / `validate_engineering_contract`: version, hash canonique, opération, périmètre, sources, fonctionnalités, contraintes, validation, conservation, effets, preuves et provenance BUILD08/07.
- `revise_engineering_contract`: nouvelle révision candidate liée par le hash parent.
- `check_patch_candidate`: délègue à CandidatePatchSpec et `git apply --check`; aucun apply.
- `source_inventory`: SHA256 des sources observées.
- `compare_conservation`: matrice d'identifiants, préservation et perte protégée; équivalence reste NOT_DEMONSTRATED.
- `qualify_candidate`: syntaxe, scope, dépendances, résultats de tests et conservation; résultat technique seulement.
- `qualify_c132_bundle` / `precondition_status`: enveloppe les statuts natifs sans les remplacer.

Les moteurs Obsidure produisent des sources candidates par NativePlan et RepairProposal; AGY transmet les sources explicites et garde le lien de mission. Tout patch reste non appliqué avant le workflow natif EAH/PRE/KX108. POST et Binder ne sont disponibles qu'après exécution éligible et reçu canonique. Le registre conserve indisponibilité, HOLD et preuve absente comme tels.
