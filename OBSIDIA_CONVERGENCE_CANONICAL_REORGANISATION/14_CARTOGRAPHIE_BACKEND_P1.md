# 14 — Cartographie fonctionnelle du backend P1

États employés : **actif** (atteignable par une commande ou l'interface), **laboratoire** (construit et essayé, sur données synthétiques), **dormant** (construit, sans appelant produit), **absent**.

| Mécanisme | Modules | État réel | Ce qui manque |
|---|---|---|---|
| Intention et préparation | `obsidia_product_translator_v1`, `obsidia_product_governed_execution_v1` | Actif, lecture seule | Lien direct vers une proposition Obsidure |
| Traduction structurelle | `obsidia_translation_composition_v1`, `obsidia_product_structural_router_v1`, `obsidia_ir_l2_v1` | Actif, lecture seule | Neuf modules racine dormants (16) |
| Contrats universels | `contracts/`, `obsidia_os4_registry_*` | Actif pour OS4, laboratoire ailleurs | Un contrat d'opération unique |
| Composition des opérations | `obsidia_ir_operation_graph_v1`, `obsidia_industrial_operation_projection_v1` | Actif par le routeur | Passage du graphe à une opération gouvernée |
| Admissibilité constitutionnelle | `scripts/obsidia_kx108_constitutional_input_contract_candidate_v1` | Dormant | Aucun consommateur côté PRE |
| PRE | `scripts/obsidia_kx108_pre_execution_evidence_adapter_v0`, `obsidia_kx108_decision_store` | Laboratoire, commandes `admin pre` | ALLOW authentique : exige C132 |
| C132 | `scripts/obsidia_sigma_rule_measurements_v1` | Vérificateur construit | Attestation indépendante : absente |
| Accord humain (EAH) | `scripts/obsidia_build_pre_approval_cli_v1` | Construit, geste humain | Usage réel (H6) |
| Interfaces KX108 | `obsidia_governance_runtime_v1` | 30 méthodes, 7 atteignables | 23 accessibles seulement par les essais |
| Exécution de la façade | `execute()` | Répond toujours HOLD | Voulu : `RELEASE = HOLD` |
| Binder | `obsidure_r12_r8_outcome_v1`, `obsidia_governed_write_capability_v1` | Laboratoire | Une exécution admissible à relier |
| Écriture gouvernée | `obsidia_governed_execution_driver_v0`, `obsidia_governed_apply_v0` | Laboratoire | Commande unique de bout en bout |
| Service d'écriture V1 | `obsidia_governed_writer_v1` | Construit, sans exécution réelle | Hors de P1 par décision (N5) |
| POST, retour arrière | `obsidia_post_execution_disposition_v0`, `obsidia_governed_rollback_v0` | Laboratoire | Reprise sous PRE authentique |
| Reçus canoniques | `obsidia_canonical_receipt_envelope_v1`, `_replay_v1` | Laboratoire | Présentation des reçus réels dans l'interface |
| Traçabilité | `c2_write_intent_wal_v1`, `c2_wal_*` | Laboratoire | Relecture hors des essais |
| Preuves | `proofs/audit_merkle_readonly_4a1` | Actif (`gouvernance merkle`) | Témoin extérieur (C26) |
| Confinement | Espace confiné d'Obsidure, WSL | Partiel | Confinement complet : décision H9 |
| Adaptateurs métiers | `obsidia_domain_translator_v0`, `adapters/nova_*` | Données fictives | Sources réelles d'une organisation |

## Les 27 fonctions

- **Construites et qualifiées en bac à sable (8)** : C01, C02, C04, C05, C06, C14, C15, C21.
- **Construites, qualification partielle (15)** : C03, C08 à C13, C16 à C20, C23 à C25.
- **Non établies (4)** : C07 (attestation indépendante), C22 (offres), C26 (anti-retour arrière), C27 (ratification).

Source : `reference/CAPABILITY_MATURITY_MATRIX.csv`. Aucun statut n'a été changé ici.

## Lecture d'ensemble

Le backend possède presque toutes les pièces. Il manque surtout **la continuité** : chaque maillon a ses essais, mais aucune commande unique ne mène une même opération de l'intention au reçu. La fin de chaîne positive dépend ensuite d'une attestation que P1 ne peut pas produire lui-même.
