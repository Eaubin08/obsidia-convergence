# 05 — Organes natifs externes

Aucun moteur n'a été importé, aucun dépôt déplacé, aucune campagne modifiée.

| Organe | Cat. | Relation avec P1 | Relation avec l'interface | Point de raccordement |
|---|---|---|---|---|
| KX108 | D | P1 **dépend de** lui ; il **gouverne** P1 | L'interface **expose** ses réponses | `obsidia_governance_cli_v1`, `scripts/obsidia_kx108_*` |
| Sigma | D | P1 **utilise** ses avis | Avis affichés comme consultatifs | `sigma/`, `admin sigma` |
| Obsidure | D | P1 **communique avec** lui | Proposition et espace confiné | `obsidure_governed_boundary_v1`, `periphery/agents/` |
| Brody | D | P1 **utilise** la revue de neutralité | Dialogue et lecture d'intention | `/api/v16/atelier/say`, `/api/v16/convergence/try-intent` |
| Mémoire native | D | Cycle de session démontré en laboratoire | Recherche et page Mémoire | `fonctions memoire` |
| Traducteur | C, D | P1 **utilise** la partie structurelle | Composition et rejeu | `adapters/organes_v16.py` |
| Reverse | D | Par IR L2 | Page dédiée | `obsidia_ir_l2_v1` |
| Jarvis | G | Aucune dépendance constatée | **Référence** | Page Jarvis |
| Universal World Graph | G | Aucune | **Référence** | Page dédiée |
| World Physique et Éducation | G | Aucune | **Référence** | Page du projet |
| World Government | H | Aucune | Cité comme élément non qualifié de la cartographie | Voir 13 |

Les autres chantiers recensés par l'interface (Capability Pilot, Builder, Studio, CSSA, Lean, GPS, DonorLab…) sont de catégorie G : ils sont décrits dans `desktop_rust/host/src/cartographie.json`, jamais intégrés.
