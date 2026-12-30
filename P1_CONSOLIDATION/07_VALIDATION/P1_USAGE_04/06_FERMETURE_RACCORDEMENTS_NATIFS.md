# LOT U31 — FERMETURE DES RACCORDEMENTS NATIFS RÉSIDUELS

- **UDIP discriminant (`traduire_udip_discriminant`)** : appelle `canonicalize_product_request`, `REU.representer` et `translate_udip_operation` avec identité préfixée (`actor:fondateur`) et mandat `DECLARED_ACTIVE` -> retourne `UDIP_TRANSLATED_CANDIDATE` avec empreintes distinctes selon l'entrée.
- **Codex 3 (`qualifier_codex3_candidat`)** : dépasse la simple lecture de `get_codex3_capability_registry` en mobilisant `OPT.make_candidate`, `OPT.compare_candidates` et `OPT.to_mission_candidate`.
- **Obsidure (`construire_candidat_compose`)** : génère le code candidat depuis les paramètres du besoin, vérifie les contrats inter-composants, contractualise via `EP.create`, puis qualifie en bac à sable séparé via `EP.run_sandbox_tests(..., exiger_separee=True)`.
- **Attribution Codex 2** : `stable_pattern_descriptor` et `stable_pattern_identity` demeurent attribués à `candidate/codex2_tinygrad_reverse/obsidia_codex2/native_constraint_learning.py`.
