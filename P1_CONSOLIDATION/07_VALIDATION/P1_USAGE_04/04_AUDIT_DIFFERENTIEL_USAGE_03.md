# LOT U31.1 — AUDIT DIFFÉRENTIEL USAGE-03

## Écarts identifiés et documentés

1. **Identité et mandat UDIP (`obsidia_p1_unified_chains_v1.py`)** :
   - `translate_udip_operation` recevait `actor_ref="fondateur"` (sans préfixe `actor:`, `acteur:` ou `principal:`) et `mandate["status"]="ACTIVE_CANDIDATE"` (au lieu de `DECLARED_ACTIVE` ou `VERIFIED_ACTIVE`).
   - Conséquence : les parcours A et C d'USAGE-03 retournaient tous deux `HOLD:UDIP_ACTOR_IDENTITY_INVALID`, produisant la **même empreinte de sortie UDIP** malgré des entrées distinctes.
   - Correction dans USAGE-04 (`traduire_udip_discriminant`) : passage de `actor:fondateur`, `DECLARED_ACTIVE`, `dependances_requises` (`git_readonly`, `bac_a_sable`) et `preuves_necessaires` (`sha256_observation`, `hash_contrat_build09`). Résultat : statut `UDIP_TRANSLATED_CANDIDATE` et empreintes distinctes pour des besoins distincts.
2. **Codex 3 (`get_codex3_capability_registry`)** :
   - `get_codex3_capability_registry()` n'est qu'une consultation de registre, pas une qualification.
   - Fermeture dans USAGE-04 (`qualifier_codex3_candidat`) : appel réel à `OPT.make_candidate`, `OPT.compare_candidates` et `OPT.to_mission_candidate` (plus `EP.create`/`EP.prepare` avec `EG.qualify_candidate`).
3. **Obsidure (`run_sandbox_tests`)** :
   - `run_sandbox_tests` qualifie un candidat déjà fourni.
   - Fermeture dans USAGE-04 (`construire_candidat_compose`) : génération du candidat depuis le besoin formalisé (vérifiée par variation de `code_sha256` lorsque le besoin varie) + contrat `EP.create` + exécution séparée `EP.run_sandbox_tests(..., exiger_separee=True)`.
4. **Attribution Codex 1 / Codex 2 (`native_constraint_learning.py`)** :
   - `stable_pattern_descriptor` et `stable_pattern_identity` proviennent du module `candidate/codex2_tinygrad_reverse/obsidia_codex2/native_constraint_learning.py` (patrimoine Codex 2) et restent attribués à Codex 2 sans déplacement arbitraire.
5. **`00_INSTRUCTION_INTEGRALE.md` d'USAGE-03** :
   - Ne contenait que 685 octets ; corrigé dans USAGE-04 avec conservation intégrale exacte.
