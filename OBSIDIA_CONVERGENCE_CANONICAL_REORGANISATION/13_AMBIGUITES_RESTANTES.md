# 13 — Ambiguïtés restantes

| # | Sujet | Constat | Proposition |
|---|---|---|---|
| 1 | World Government | Nommé dans la vision fondatrice. Aucun dossier, dépôt ni module trouvé | Le Fondateur précise s'il s'agit d'un chantier |
| 2 | Propriété du traducteur | P1 en utilise une partie ; les campagnes Codex vont au-delà | Garder P1 consommateur, chantier distinct |
| 3 | `sigma/` et `periphery/agents/` | Copies embarquées d'organes extérieurs | Ne pas les faire évoluer ici sans leur chantier |
| 4 | Instantanés AGY V8 | Origine établie, propriétaire fonctionnel non résolu (rapport BUILD11) | Garder comme documents |
| 5 | Routes V8 à V14 | 86 routes sans usage repéré | Décider après observation réelle |
| 6 | Outil de mesure modifié dans `obsidia-ui-r03-rust` | Un seul fichier, hors du produit | Le Fondateur dit s'il faut le garder |
| 7 | Avance locale de `main` | Faite le 28/12 par une autre session | À confirmer avant toute publication de `main` |

## Exposition interne, hors sources P1 et interface

Aucun secret, aucune clé et aucun jeton réel n'ont été trouvés. Trois fichiers de l'interface décrivent toutefois l'environnement du Fondateur et deviendraient publics :

| Fichier (`desktop_rust/host/src/`) | Contenu |
|---|---|
| `cartographie.json` | Noms de 36 dépôts GitHub, dont 32 privés |
| `patrimoine.json` | Extraits de la Vision fondatrice et de la Vision Oxygen, chemins du poste |
| `stack_native.json` | Description de la pile native, issue surtout de dépôts déjà publics |

L'interface en a besoin pour fonctionner. Ils figurent déjà dans l'historique : les retirer seulement de la dernière version ne suffirait pas à les cacher.
