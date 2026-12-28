# 11 — Essais et régressions

Essais du 28/12/2026, dans des copies jetables et un environnement vide. La clé K1 du Fondateur n'a pas été lue ni utilisée.

## Résultats

| Suite | Réussis | Échecs | Ignorés | Lecture |
|---|---:|---:|---:|---|
| Noyau P1 (9 lots) | 1 548 | 37 | 161 | Voir ci-dessous |
| Console P1 (20 fichiers d’essais) | | | | En cours au moment de ce commit ; résultat ajouté ensuite |
| Hôte Rust | 87 | 0 | 1 | |
| Interface : types et construction | Réussi | 0 | | |

Les essais du noyau ont porté sur la réunion `393eef9`. Les commits suivants n'ajoutent que des fichiers de patrimoine et de documentation, et ne modifient aucun code.

## Les 37 échecs du noyau

| Groupe | Nombre | Sur le socle d'origine | Cause |
|---|---:|---|---|
| Historiques G4E, G4H, G4I et Binder | 16 | Échec connu et conservé | Contrat renforcé depuis ; voir `P1_GUARANTEE_BRIDGE_16_V1.json` |
| Traducteur et modèles d'application | 17 | Même échec, rejoué | WSL répond en 18 s pour un délai de 5 s ; GCC et `logman` trop lents ; LLVM absent du poste |
| Navigateur d'essai | 1 | Non rejoué | Navigateur Playwright non installé |
| Décision PRE enregistrée | 1 | Même échec, rejoué | La décision vit dans le profil du Fondateur, absent de l'environnement d'essai |
| Référence des fonctions | 1 | Même échec, rejoué | Elle contient un chemin propre au poste. Dans la réunion, elle ignore aussi les commandes ajoutées par R08 |
| Inventaire d'API | 1 | **Réussi** | Écart dû à la réunion |

## Écart dû à la réunion

**Aucune régression de comportement n'a été trouvée. Un écart documentaire existe** : `test_api_inventory_matches_the_real_sources`. Le dossier de transmission du 24/12 décrit 222 routes, alors que l'interface R08 porte ce nombre à 264. Aucune route n'est perdue. La requalification est prévue à l'étape B1.

## Non vérifié

- Les parcours complets dans un navigateur.
- L'installation du paquet de livraison.
- Les essais ignorés, qui demandent notamment des attestations indépendantes.
- Le traducteur avec un poste peu chargé, WSL démarré et LLVM installé.
