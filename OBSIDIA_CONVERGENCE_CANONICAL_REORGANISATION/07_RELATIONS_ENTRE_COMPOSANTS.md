# 07 — Relations entre composants

Une relation d'usage n'est jamais une relation d'appartenance.

| Source | Relation | Cible | Preuve |
|---|---|---|---|
| Rails G4, C2, reçus | **appartient à** | P1 | `obsidia_governance_runtime_v1` les importe |
| Hôte Rust, `frontend_product` | **appartient à** | Interface | Branches UI-R03 à UI-R08 |
| P1 | **utilise** | Sigma, Obsidure, IR L2 | Importations |
| PRE | **dépend de** | C132, accord humain | `precondition_status` ; sans eux : HOLD |
| Écriture gouvernée | **dépend de** | PRE authentique et ticket | Refus `C2_SHARED_RESERVATION_REFUSED` |
| Interface | **communique avec** | Service P1 | `host/src/p1.rs` |
| Interface | **communique avec** | Porte unique P1 | `host/src/socle.rs` |
| Interface | **expose** | Brody, Obsidure, KX108, traducteur | `host/src/organes.json` |
| Interface | **référence** | Jarvis, Universal World Graph, World Physique | `cartographie.json` |
| POST | **vérifie** | Effet obtenu | `obsidia_post_execution_disposition_v0` |
| Rejeu canonique | **vérifie** | Reçus | `obsidia_canonical_receipt_replay_v1` |
| KX108 | **gouverne** | Toute exécution | `KX108_ONLY` |
| Constitution candidate | **gouverne** | Juridictions, mandats | Non ratifiée : effet de laboratoire seulement |
| Ligne de commande P1 | **dépend de** | Registre et référentiels de la console | Dépendance à l'envers (01, 09) |

Le relevé complet compte 371 modules : `donnees/dependances_runtime.json`. Il est statique. Il montre qui importe ou nomme qui, pas ce qui est exécuté.
