# 17 — Raccord entre le backend et l'interface

L'interface atteint P1 par deux voies : le **service local** (`/api/…`) et la **porte unique** en ligne de commande (page Socle).

| Fonction du backend | Service local | Porte unique | Reste à raccorder |
|---|---|---|---|
| Préparer une mission | Oui | Oui | Reprendre la même opération jusqu'au reçu |
| Traduire une structure | Oui | `fonctions traducteurs` | Formats binaires, D3 |
| Organisation et missions | Oui | `organisation`, `fonctions` | |
| Avis Sigma | Oui | `gouvernance sigma-*`, `admin sigma` | |
| Demander à KX108 | Oui, réponse HOLD | `gouvernance execute` | |
| Préconditions C132, EAH, Binder | État affiché | `admin pre`, `admin c132` | Détail de chaque preuve |
| Lire PRE, POST, C2 | Non | Partiel | D1 |
| Admissibilité constitutionnelle | Non | Partiel, par script séparé | D2 |
| Reçus de demande | Oui | | |
| Reçus canoniques | Vérification seulement | `gouvernance r8-inspect` | Consultation d'un reçu complet |
| Merkle | Oui | `gouvernance merkle` | |
| Projets Obsidure | Oui | `fonctions projet` | M2 |
| Mémoire de session | Page Mémoire | `fonctions memoire` | Session réelle |
| Accord humain, signatures, K1 | Jamais lancé | Terminal, par la personne | Voulu |

## Routes sans usage repéré

Le service déclare 330 routes : 264 dans `backend/api.py`, les autres dans `backend/workstation/`. 86 ne sont citées nulle part dans l'interface actuelle : elles servent surtout les anciennes versions V8 à V14 et les essais. La recherche porte sur le texte des adresses : une adresse composée autrement peut lui échapper. **Aucune n'est supprimée.**

## Règle

Tout nouveau raccord est d'abord une lecture. L'interface transmet, affiche la réponse telle quelle et garde le motif d'un HOLD.
