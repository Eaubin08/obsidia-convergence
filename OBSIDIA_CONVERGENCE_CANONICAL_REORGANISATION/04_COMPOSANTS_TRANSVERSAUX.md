# 04 — Composants transversaux

Catégorie C : utilisés par plusieurs ensembles, sans appartenir à un seul.

| Composant | Utilisé par | Ce que P1 en détient | Règle |
|---|---|---|---|
| Représentation commune IR L2 (`obsidia_ir_l2_v1`) | P1, traducteur, Reverse, OS4 | Le pont structurel | Une représentation n'autorise rien |
| Composition de traductions (`obsidia_translation_composition_v1`) | P1, interface, campagnes Codex | Les adaptateurs et le catalogue | Lecture seule, pertes déclarées |
| Contrats OS4 et inter-langages (`contracts/`) | P1, Sigma, traducteur | Les contrats embarqués | Changement par version |
| Reçu canonique (`scripts/obsidia_canonical_receipt_*`) | P1, Obsidure, console | Format, vérification, rejeu | Un reçu constate, il n'autorise pas |
| Calcul Merkle (`proofs/`) | P1, mandats, console | Le calcul en lecture seule | Prouve l'intégrité, pas la vérité |
| Modèle d'organisation C1 (`periphery/company_model_v0`) | Organisation, mandats, interface | La copie de travail | Contrat d'origine inchangé |
| Registre local (`apps/.../registry/store.py`) | Console et ligne de commande P1 | Le journal local | À sortir de la console à terme (09) |
| Référentiels (`apps/.../reference/`) | Ligne de commande P1 et interface | 27 fonctions, parcours, reste à faire | Même remarque |

## Le traducteur universel

Le traducteur dépasse P1. Ce qui est rattaché à P1 : la traduction structurelle d'une demande, ses pertes et sa vérification. La recherche mathématique de Codex 1 et de Codex 2 (lois apprises, grammaires, reverse tinygrad) reste une source : elle est conservée ici, mais elle n'est pas une fonction du produit.
